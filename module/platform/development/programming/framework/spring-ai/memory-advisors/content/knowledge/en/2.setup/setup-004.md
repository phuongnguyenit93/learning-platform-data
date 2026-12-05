# Configuring `ChatClient.Builder` and the Initial `ChatMemory` Bean

## 1. Lesson Objectives

In this setup step, we build a Spring Boot application capable of holding multi-turn conversations with an AI model. The goal is not just calling the model successfully, but putting the necessary components in place so subsequent calls can reuse the context of the **exact same conversation**.

After this lesson, you will be able to:

- Receive the auto-configured `ChatClient.Builder` from Spring AI and use it to create a `ChatClient` bean.
- Initialize a `ChatMemory` bean using `MessageWindowChatMemory`, while understanding the role of `ChatMemoryRepository`.
- Connect `ChatMemory` to `ChatClient` through `MessageChatMemoryAdvisor`.
- Pass `conversationId` on each request, verify context retention, and isolate separate conversations.
- Recognize the limits of in-RAM memory, message windows, token costs, and data protection checkpoints.

The example scope focuses on the `ChatMemory` API of Spring AI 1.1.x/2.0.x to clarify initial setup. **Version note:** Starting in Spring AI **2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` have been marked *deprecated* and are scheduled for removal in 3.0.0; Spring AI recommends **Session Memory** for new projects. The end of the lesson points out the migration path. Do not mix code from both APIs in the same example.

## 2. Distinguishing the Components

Language models do not automatically remember content from an earlier HTTP request. If you want the question “What did I say my name is?” to have enough information to be answered, the application must load the relevant part of the conversation back into the next request.

| Component | Responsibility | Key Point to Remember |
| --- | --- | --- |
| `ChatModel` | Executes calls to the AI model | Auto-configured by Spring AI when a provider starter and valid credentials are present. |
| `ChatClient.Builder` | Builds `ChatClient`, configures default system prompts and advisors | Spring Boot may provide a `prototype`-scoped builder bean. |
| `ChatClient` | API for sending prompts and receiving responses | A single `ChatClient` bean can serve many conversations when the ID is passed correctly. |
| `ChatMemory` | Selects/retrieves/adds/clears messages for a `conversationId` | Defines the memory strategy, such as keeping only a sliding message window. |
| `ChatMemoryRepository` | Saves and reads messages at the storage layer | The in-memory implementation loses data when the application restarts. |
| `MessageChatMemoryAdvisor` | Injects relevant history into the prompt and records the exchange | Must be attached to `ChatClient` or to individual requests. |

Processing flow for one conversation turn:

```mermaid
flowchart TD
    A["HTTP request: conversationId + message"] --> B["ChatClient"]
    B --> C["MessageChatMemoryAdvisor"]
    C --> D["ChatMemory: fetch messages by conversationId"]
    D --> E["ChatMemoryRepository"]
    E --> D
    D --> C
    C --> F["ChatModel: call AI provider"]
    F --> C
    C --> G["ChatMemory: record turn exchange"]
    G --> E
    C --> H["Reply to user"]
```

**Distinction:** `ChatMemory` serves the current context needed by the model; by default, it is not a full history store for auditing or data export. A system requiring complete historical records should have an appropriate dedicated store.

## 3. Preparing the Project and Dependencies

Assume you already have a Spring Boot project compatible with the chosen Spring AI version, Java 17 or higher, and a model provider account. The examples use OpenAI for clarity; the memory configuration itself does not depend specifically on this provider.

With Gradle Groovy DSL, the dependencies for **Spring AI 1.1.8** can be written as follows (keeping the project's existing Spring Boot plugins and dependencies):

```groovy
dependencies {
    implementation platform('org.springframework.ai:spring-ai-bom:1.1.8')
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

In `src/main/resources/application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Set the `OPENAI_API_KEY` environment variable in the application runtime environment; never put real keys in source code, exercises, or Git. If using Maven, declare `org.springframework.ai:spring-ai-bom` in `dependencyManagement` and the corresponding starter in `dependencies`. Spring Boot and Spring AI versions must be chosen according to the release documentation's compatibility matrix; the 1.1.8 number here identifies the API branch of the example, not a requirement to upgrade or downgrade your existing project.

When the model starter is configured properly and the application has an appropriate `ChatModel`, Spring AI automatically supplies a `ChatClient.Builder` for injection. You normally **do not** need to declare a `ChatClient.Builder` bean yourself.

## 4. Declaring the `ChatMemory` and `ChatClient` Beans

Create `ChatConfiguration.java` in a package scanned by the application:

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultSystem("You are a Java learning assistant. Answer clearly, "
                        + "provide examples when needed, and do not fabricate information.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
```

In the standard configuration of this Spring AI branch, Spring Boot automatically creates an in-memory `ChatMemoryRepository` and can auto-create a default `ChatMemory` if the application has not provided one. The custom `ChatMemory` bean declared above replaces that default choice, allowing you to adjust `maxMessages(10)`. Do not declare another `ChatMemory` bean for the same purpose.

Line-by-line breakdown:

1. **`ChatMemoryRepository repository`:** Spring injects the message store. By default this is `InMemoryChatMemoryRepository`; when switching to JDBC or another store, most of the configuration above can remain unchanged.
2. **`MessageWindowChatMemory.builder()`:** creates a size-bounded memory. `maxMessages(10)` counts **messages**, not 10 question-answer pairs and not 10 tokens. Different versions may handle conversation turn boundaries differently; do not assume an exact number of retained turns.
3. **`ChatClient.Builder builder`:** the auto-configured builder containing defaults suitable for Spring Boot. Call `.build()` to obtain a `ChatClient` ready for use in controllers/services.
4. **`defaultSystem(...)`:** sets the baseline system instruction for every call made by this `ChatClient`. This is behavioral guidance, not a substitute for authorization or data validation.
5. **`defaultAdvisors(...)`:** registers the advisor to fetch history automatically before calling the model and update memory after receiving the response. Declaring a `ChatMemory` bean without attaching an advisor (or handling message retrieval/addition manually) is not enough to create multi-turn conversations.

### When Should You Declare the Repository Yourself?

If you want explicit control over the test store, you can declare the following bean **in the same configuration class**:

```java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.context.annotation.Bean;

@Bean
ChatMemoryRepository chatMemoryRepository() {
    return new InMemoryChatMemoryRepository();
}
```

This is an **alternative** to the auto-configured repository; there is no need to add it if the default already meets your needs. Nor should you call `new InMemoryChatMemoryRepository()` on every HTTP request: creating a new instance each time starts an empty store and loses the context you just accumulated.

## 5. Passing `conversationId` on Every Request

Create `ConversationController.java` to expose a test endpoint:

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/conversations")
public class ConversationController {

    private final ChatClient chatClient;

    public ConversationController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @PostMapping("/messages")
    public ChatReply send(@RequestBody ChatRequest request) {
        if (request == null
                || request.conversationId() == null
                || request.conversationId().isBlank()
                || request.message() == null
                || request.message().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "conversationId and message must not be blank"
            );
        }

        String answer = chatClient.prompt()
                .user(request.message())
                .advisors(advisor -> advisor.param(
                        ChatMemory.CONVERSATION_ID,
                        request.conversationId()
                ))
                .call()
                .content();

        return new ChatReply(answer);
    }

    public record ChatRequest(String conversationId, String message) {}
    public record ChatReply(String answer) {}
}
```

The most important line is `.advisors(advisor -> advisor.param(ChatMemory.CONVERSATION_ID, request.conversationId()))`. From Spring AI 1.0.8 onward and in newer branches, memory advisors **require** an explicit `conversationId`; omitting this parameter can throw an `IllegalArgumentException`. Do not use older examples that rely on `ChatMemory.DEFAULT_CONVERSATION_ID` or configuring `.conversationId(...)` on the advisor builder.

A singleton `ChatClient` remains safe for **context separation** as long as every request passes the right ID. The ID identifies the set of messages read/written, and should not be hardcoded into a shared `ChatClient`.

Example HTTP request:

```http
POST /api/conversations/messages
Content-Type: application/json

{
  "conversationId": "demo-minh",
  "message": "My name is Minh and I am learning Spring AI."
}
```

Continue with the **same** `conversationId`:

```http
POST /api/conversations/messages
Content-Type: application/json

{
  "conversationId": "demo-minh",
  "message": "What is my name and what technology am I learning?"
}
```

If the memory window still holds the first message, the model has the basis to answer “Minh” and “Spring AI”. Try changing `conversationId` to `demo-khac` and asking again: the new conversation must not inherit `demo-minh`’s information. Exact wording still depends on the model, so testing focuses on history isolation and the data fed into the prompt.

> **In production systems:** Never blindly trust a `conversationId` supplied by the client. The server must verify that the authenticated user is authorized to access that conversation; otherwise, merely guessing an ID exposes someone else's context. Avoid using a shared ID such as `default` across all users.

## 6. Inspecting Memory and Troubleshooting

You can temporarily inject `ChatMemory` into a service or internal check to inspect stored messages without querying the model again:

```java
// chatMemory is injected via the test class constructor.
var messages = chatMemory.get("demo-minh");
System.out.println("Stored messages: " + messages.size());

// Clear only when the user requested a reset and permissions have been verified.
chatMemory.clear("demo-minh");
```

These are context memory operations, not an API for managing full user history. Do not log raw message contents, API keys, or sensitive data in production logs.

| Symptom | Common Causes | How to Check |
| --- | --- | --- |
| Cannot inject `ChatClient.Builder` | Missing model starter or no matching `ChatModel` | Check dependencies, provider configuration, and startup auto-configuration errors. |
| Multiple `ChatModel` beans cause ambiguity | Application configures multiple providers/models | Explicitly select the model via proper bean configuration; when defining multiple builders, preserve Spring AI customizers/observability. |
| API call fails with missing conversation ID error | Parameter not passed to the memory advisor | Provide `ChatMemory.CONVERSATION_ID` on **every** call using the advisor. |
| Second turn does not remember the first turn | ID changed across requests; advisor not registered; repository recreated | Check `defaultAdvisors`, IDs, and bean lifecycles. |
| History lost after restart | Using the in-RAM repository | Switch to a persistent data store when survival across restarts is needed. |
| Older history forgotten in long sessions | `maxMessages` window exceeded | Adjust limits by message/token count and consider summarization or semantic memory. |
| Two users see each other's context | Shared ID or missing authorization checks | Bind conversations to authenticated identities and enforce server-side authorization. |

When a request consists of a `UserMessage` and an `AssistantMessage` reply, each typical turn consumes at least two messages in the window. System messages and tool-call loops follow their own rules; “remembering 5 turns” is only an estimate for `maxMessages(10)`, not a guarantee. Every time the advisor loads history, that history can also increase token count, latency, and model call cost.

### Hands-on Checklist

1. Start the application successfully with the starter and API key loaded from environment variables.
2. Confirm the application has the expected `ChatClient`, `ChatMemory`, and `ChatMemoryRepository` beans.
3. Send two requests with the same `conversationId`; verify the second turn receives context from the first turn.
4. Send a request with a different `conversationId`; verify no information leaks from the previous conversation.
5. Restart the application while using in-memory storage and confirm temporary data is gone; use this to distinguish ephemeral memory from persistent storage.
6. Practice `chatMemory.clear(id)` in a test environment with access control in mind.

## 7. From Initial Setup to Production Applications

**In-memory limitations:** The default repository stores data inside a single process's memory. Restarts, scaling to multiple instances, or routing requests to another instance can lose context or cause inconsistency. In production deployments, choose a shared, durable repository as needed, while accounting for TTL, data deletion rights, and retention policies.

**Privacy and reliability:** Conversation content may contain personal data, source code, or trade secrets. Store only what is necessary, govern retrieval/deletion, verify conversation ownership, and do not treat historical user text as instructions overriding the system prompt. Information “remembered” by the model can still be misinterpreted; the source of truth for business logic must reside in a trusted data system.

**Combining long-term memory:** `MessageWindowChatMemory` suits recent context. When a user has thousands of interactions, you can pair it with a `VectorStoreChatMemoryAdvisor` to retrieve semantically relevant excerpts. A vector store does not automatically replace a full history archive or an authorization layer.

**Choosing APIs for newer versions:** In Spring AI 2.1.0+, the `ChatMemory` family is gradually being replaced by Session Memory, featuring `SessionService`, `SessionRepository`, and session advisors. When starting a project on that branch, consult the [Migrating to Session Memory guide](https://docs.spring.io/spring-ai/reference/api/chat-memory.html#_migrating_to_session_memory) before choosing an API; the code in this lesson is kept to explain the `ChatClient.Builder` + `ChatMemory` architecture accurately for learning goals.

## References

- [Spring AI – Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): obtaining and configuring `ChatClient.Builder`, managing advisors.
- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, repositories, message window, conversation ID, and Session Memory migration.
- [Spring AI – Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): advisor ordering and configuration in the processing chain.
- [Spring AI – Upgrade Notes 1.0](https://docs.spring.io/spring-ai/reference/1.0/upgrade-notes.html): change requiring `conversationId` starting in 1.0.8.
- [Spring AI – Getting Started](https://docs.spring.io/spring-ai/reference/getting-started.html): BOM, starters, and dependency compatibility.
