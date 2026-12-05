# Passing a Conversation ID and Running a Two-Turn Conversation

## 1. Objectives of This Hands-on Lesson

In the **Setup** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, we will have a Spring AI application execute **two consecutive `ChatClient` calls sharing a single conversation ID**. The goal is to observe how conversation memory preserves information from the first turn so the model can answer the second turn.

Upon completion, you will be able to:

- Attach `MessageChatMemoryAdvisor` to `ChatClient` and configure `ChatMemory`.
- Pass `conversationId` through the **Advisor context** on **both** calls.
- Observe a response that uses information from the previous turn, even though the second-turn question does not repeat that information.
- Inspect the messages remaining in `ChatMemory` and distinguish **storing messages** from the model **answering correctly**.
- Explain why two different IDs create two isolated conversations and why a single fixed ID must never be shared across all users.
- Know how to adapt the example to `SessionAdvisors` in Spring AI 2.1+.

**Expected result:** in turn one the learner says “I am learning Java 17”; in turn two they ask “Which Java version am I learning?” under the same conversation ID. The model can recall **Java 17** because the Advisor re-supplies the previous content.

> Scope: this is an example illustrating how to pass an ID and use the Chat Memory window. To run it for real, the application needs a configured `ChatModel` with provider access. LLM response phrasing can vary; proof that messages were saved must be verified against memory/the repository, not solely from generated answers.

## 2. Understanding “Two Turns” in an Application

An interaction **turn** in this lesson consists of one user question and one assistant reply. We perform **two turns**, which typically produces **four messages**:

| Order | Role | Illustrative Content | Conversation ID |
| --- | --- | --- | --- |
| 1 | User | “I am learning Java 17. Greet me in one short sentence.” | `demo-001` |
| 2 | Assistant | “Hello, wishing you great success learning Java 17!” | `demo-001` |
| 3 | User | “Which Java version am I learning?” | `demo-001` |
| 4 | Assistant | “You are learning Java 17.” | `demo-001` |

The assistant response column is only an **example**. What matters is that **the second request never mentions “17”**. If the model still recalls it, that indicates information from turn one was included in turn two's prompt.

A standard language model does not maintain state across API calls on its own. Nor does `ChatClient` automatically remember earlier questions just because you reuse the same Java variable. Reading, injecting, and writing messages must be handled by **Advisor + ChatMemory**, or by **Session Memory** in the newer API.

```mermaid
sequenceDiagram
    autonumber
    participant U as Learner
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant L as LLM
    U->>C: Turn 1: "I am learning Java 17"
    C->>A: Request with conversationId=demo-001
    A->>M: Read messages for demo-001
    M-->>A: No prior messages yet
    A->>L: Turn 1 prompt
    L-->>A: Turn 1 reply
    A->>M: Save user + assistant
    A-->>C: Turn 1 reply
    C-->>U: Display
    U->>C: Turn 2: "Which Java version am I learning?"
    C->>A: Request with conversationId=demo-001
    A->>M: Read messages for demo-001
    M-->>A: Turn 1 user + assistant
    A->>L: Turn 1 + turn 2 question
    L-->>A: "Java 17" (expected)
    A->>M: Update memory for turn 2
    A-->>C: Turn 2 reply
    C-->>U: Display
```

## 3. What Role Does the Conversation ID Play?

`conversationId` is the **identifier key** telling Spring AI which conversation's memory to retrieve and update. It is not part of the question content, not a single model call ID, and not a secret token. One user can have multiple conversations; each conversation needs its own ID.

Minimum rules:

1. **Same conversation → same ID** for turns that need to share context.
2. **Different conversation → different ID** to avoid mixing messages.
3. **Pass the ID on every call through the Memory Advisor**, even when `ChatClient` is a singleton.
4. In multi-user applications, the server must verify that the ID belongs to the authenticated user; never blindly trust an ID sent by the client.

In the `ChatMemory` API, this parameter is placed in the **Advisor context**:

```java
String response = chatClient.prompt()
        .user("Which Java version am I learning?")
        .advisors(advisor -> advisor.param(
                ChatMemory.CONVERSATION_ID, conversationId
        ))
        .call()
        .content();
```

`ChatMemory.CONVERSATION_ID` is the parameter key, while `conversationId` is the **value** chosen by the application. In versions that support it, `MemoryAdvisor.CONVERSATION_ID` is the corresponding key used by the Advisor. In this example, the ID must match across both turns.

What is **not equivalent**:

```java
// WRONG PURPOSE: putting the ID into the question text; does not supply the key to the Memory Advisor.
chatClient.prompt()
        .user("conversationId=demo-001; Which version am I learning?")
        .call()
        .content();

// WRONG PURPOSE: the second request does not automatically inherit the first request's Advisor context.
chatClient.prompt().user("Next question").call().content();
```

In Spring AI versions that require an explicit conversation ID, calling `MessageChatMemoryAdvisor` without `ChatMemory.CONVERSATION_ID` throws `IllegalArgumentException`. There is no default conversation ID that could accidentally be shared across all users.

## 4. Preparing a Spring AI Application

The main example below uses `ChatMemory`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor`. This structure fits when studying the components of the module or maintaining a Spring AI 1.x/2.0 project.

**Version note:** Spring AI **2.1.0** marks these Chat Memory APIs *deprecated*, scheduled for removal in **3.0.0**. New applications on 2.1+ should see how to use `SessionService` and `SessionAdvisors` in Section 10. Passing the ID still follows the same principle: “every request has one exact conversation ID.”

### 4.1. Prerequisites Before Running

- A Spring Boot project compatible with the chosen Spring AI version, running on a JDK supported by Spring Boot.
- Dependencies managed by the **same version** of the Spring AI BOM to avoid mixing modules from different generations.
- A successfully configured model provider, such as OpenAI via `spring-ai-starter-model-openai`, and your own valid API key.
- Network connectivity to the provider; two turns will make **two model calls** and may incur token charges.

In Maven, once the application imports the Spring AI BOM, the provider dependency looks like:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Example configuration in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

This value reads from the `OPENAI_API_KEY` environment variable. Never commit API keys to the repository. If using another provider, select the matching starter and properties. The Java example below only needs a `ChatModel` bean created by an appropriate starter.

In this lesson, the repository stores memory in RAM to keep testing simple. Data lives only while the process runs and is not suited for surviving restarts or storing full history.

## 5. Creating ChatMemory and Attaching the Advisor to ChatClient

Place the following configuration in your Spring Boot application:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

Explanation:

- `MessageWindowChatMemory` is a strategy for limiting recent messages, **not a lifetime history archive**.
- `maxMessages(20)` limits by **message count**, not turn count or token count. For a short conversation without tools, two turns easily fit in the window.
- When no repository is specified, the builder uses an in-memory repository for simple examples.
- `MessageChatMemoryAdvisor` reads and updates memory based on the conversation ID key received on **each request**.
- `ChatClient` can be shared across many conversations; the `conversationId` value separates the message groups.

**Separating roles:** `ChatMemory` selects and manages the messages kept as context; `ChatMemoryRepository` handles storing/reading those messages. Configuring a JDBC repository in a later step lets memory survive restarts, though it does not mean messages evicted from the window are retained in context.

## 6. Running the Two-Turn Conversation

We use a `CommandLineRunner` to run two turns automatically right after the Spring Boot application starts. Keep the **same ID** across both calls:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TwoTurnsDemo {

    @Bean
    CommandLineRunner runTwoTurns(ChatClient chatClient,
                                  ChatMemory chatMemory) {
        return args -> {
            // Create a new conversation for this demo run.
            String conversationId = "learning-" + UUID.randomUUID();

            System.out.println("conversationId = " + conversationId);

            // ===== TURN 1 =====
            String answer1 = chatClient.prompt()
                    .user("I am learning Java 17. " +
                          "Greet me in one short sentence.")
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID, conversationId))
                    .call()
                    .content();

            System.out.println("Assistant turn 1: " + answer1);

            // ===== TURN 2 =====
            // Same conversationId, without repeating "Java 17".
            String answer2 = chatClient.prompt()
                    .user("Which Java version am I learning? " +
                          "If you know, answer briefly.")
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID, conversationId))
                    .call()
                    .content();

            System.out.println("Assistant turn 2: " + answer2);

            List<Message> messages = chatMemory.get(conversationId);
            System.out.println("Messages in memory: " + messages.size());
        };
    }
}
```

Both `MemoryConfig` and `TwoTurnsDemo` are scanned by Spring Boot under the application's root package. Run `@SpringBootApplication` normally: Spring Boot creates the beans and then executes `CommandLineRunner`. You do not need two `ChatClient` instances, and you do **not** add history manually when using this Advisor.

### 6.1. Reading the Output

The output might look like:

```text
conversationId = learning-8c5e...  (different UUID on each run)
Assistant turn 1: Hello, enjoy learning Java 17!
Assistant turn 2: You are learning Java 17.
Messages in memory: 4
```

This is **illustrative** output, not a guaranteed verbatim transcript: the model may phrase answers differently. With two questions and two successful replies, no extra tool/system messages saved, and a window limit of 20, `chatMemory.get(id)` typically returns four messages.

Three things to observe:

1. **Turn one:** The Advisor finds empty memory for the new ID and updates messages when the response arrives.
2. **Turn two:** The Advisor finds turn one's messages because the ID matches; the new prompt includes the stored relevant context.
3. **After turn two:** `chatMemory.get(conversationId)` shows the messages currently inside the window. This count confirms storage state; it does **not** prove the LLM's reasoning quality.

To inspect the exact roles and text retained, you can add at the end of `runTwoTurns`:

```java
for (Message message : chatMemory.get(conversationId)) {
    System.out.printf("%s: %s%n",
            message.getMessageType(),
            message.getText());
}
```

If your project uses a model with tool calling, keep in mind that intermediate tool messages may not be fully preserved by the legacy ChatMemory Advisor. For multi-step tool workflows, explore Session Memory.

## 7. Changing the ID on Turn Two to Observe the Difference

Keep turn one as is, but use a **different** ID for turn two:

```java
String firstConversationId = "user-42:lesson-a";
String anotherConversationId = "user-42:lesson-b";

String greeting = chatClient.prompt()
        .user("I am learning Java 17. Say hello to me.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, firstConversationId))
        .call()
        .content();

String result = chatClient.prompt()
        .user("Which Java version am I learning?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, anotherConversationId))
        .call()
        .content();
```

The second call reads memory for `user-42:lesson-b`, **not** turn one of `user-42:lesson-a`. Without another source of information, the model **has no basis** to know the learner's Java version. The answer might be “I don't know yet,” or a guess; therefore, never rely on a single lucky response to conclude whether the system has memory.

Check directly:

```java
System.out.println(chatMemory.get(firstConversationId).size());
System.out.println(chatMemory.get(anotherConversationId).size());
```

Normally, after two successful requests, each ID holds its own user/assistant pair. Do not use these two fixed illustrative IDs for all users in a production application.

## 8. Moving Logic into a Service Instead of Writing Everything in a Runner

Once the two-turn test succeeds, encapsulate passing the ID in a service so callers do not forget the Advisor context:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LearningChatService {

    private final ChatClient chatClient;

    public LearningChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String authorizedConversationId, String question) {
        if (authorizedConversationId == null
                || authorizedConversationId.isBlank()) {
            throw new IllegalArgumentException("Missing conversationId");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId))
                .call()
                .content();
    }
}
```

The parameter name `authorizedConversationId` reminds us that **the layer calling the service must verify authorization** first. Checking for a non-blank string here is only input validation, **not authentication or authorization**. With Spring Security, this can be handled in the business layer as follows:

```text
authenticatedUser = securityContext.currentUser()
conversation = conversationRepository.findById(request.conversationId)
assert conversation.ownerId == authenticatedUser.id
answer = learningChatService.ask(conversation.id, request.question)
```

This is **pseudocode**, not built-in Spring AI APIs. An application can use a server-generated UUID and a record mapping `conversationId` to a user/tenant. What matters is that access rights are verified before using the ID to read or send conversation data.

### 8.1. Two Sequential HTTP Requests

Example API interaction:

```http
POST /api/conversations/9c7f.../messages
Content-Type: application/json

{"message":"I am learning Java 17."}
```

After receiving the response:

```http
POST /api/conversations/9c7f.../messages
Content-Type: application/json

{"message":"Which Java version am I learning?"}
```

This is a **protocol illustration**; `/api/conversations/.../messages` is an endpoint **your own application builds**, not a built-in Spring AI endpoint. The server extracts/validates the ID from the path, then calls `LearningChatService.ask(id, message)`. On web/mobile clients, the ID must be retained across the two HTTP requests; the server cannot guess that two separate requests belong to the same conversation without a trustworthy identifier.

## 9. Common Errors and How to Find the Root Cause

| Symptom | Possible Causes | How to Check / Fix |
| --- | --- | --- |
| Missing ID and `IllegalArgumentException` thrown | Forgot `.advisors(a -> a.param(...))` on a request | Pass the conversation ID **on every turn**; verify the exact key. |
| Turn two “forgets” Java 17 | ID changed, restarted while using RAM, evicted from window, or Advisor not attached | Print ID per turn, inspect `chatMemory.get(id)`, verify Advisor configuration. |
| All users see each other's data | Shared ID like `"default"` or trusting client IDs unchecked | Generate unique IDs per conversation and enforce server-side authorization. |
| Memory gone after restart | Using `InMemoryChatMemoryRepository` | Switch to a persistent repository when survival across restarts is required. |
| Data is stored but LLM still answers wrong | Model ignored, misunderstood, or got distracted by context | Inspect messages in memory, constructed prompt, token limits, and phrasing. |
| Errors when two concurrent requests share an ID | Interleaved reads/writes, conversation ordering conflicts | Serialize/order processing per conversation, especially with streaming/tools. |
| Cannot export full history from memory | `MessageWindowChatMemory` evicted older messages | Use a dedicated history store or Session Memory with an appropriate retention design. |
| Unexpected costs incurred | Old messages resent on every request | Bound the window, monitor tokens, avoid sending redundant data. |

For basic diagnostics, log **conversation ID, message length, and message count** at an observable level permitted by policy. Avoid logging verbatim prompts, API keys, or personal content in production logs unnecessarily.

### 9.1. Distinguishing Message Count from Token Count

A window holding 20 messages does not guarantee low cost. If one message contains a long code snippet, total prompt tokens can still be high. The input budget includes system instructions, the new user message, memory injected by the Advisor, and possibly RAG/tool content. As conversations grow, monitor actual token usage and consider summarization or selective retrieval instead of increasing `maxMessages` indefinitely.

## 10. Same Exercise on Session Memory (Spring AI 2.1+)

Starting in Spring AI **2.1.0**, **Session Memory** is the path forward replacing `ChatMemory`/`MessageChatMemoryAdvisor`. A session stores conversation events and builds an appropriate **view** to inject into the prompt, enabling turn-based windowing or compaction.

To use Session Memory in a Spring Boot project with a JDBC `DataSource`, the official documentation provides this starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

You need to configure a suitable JDBC DataSource and create the schema for your database. The starter lets Spring Boot auto-configure a `SessionService` bean. When using PostgreSQL/MySQL in development, you can enable `spring.ai.session.repository.jdbc.initialize-schema=always` per the docs, and **never apply it indiscriminately to a production database**. For testing without JDBC, the documentation also covers instantiating `DefaultSessionService` with `InMemorySessionRepository`.

Replace the earlier `MemoryConfig` with the configuration below in a **separate runnable setup**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.ai.session.SessionService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SessionConfig {

    @Bean
    ChatClient chatClient(ChatModel model, SessionService sessionService) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        SessionAdvisors.builder(sessionService).build()
                )
                .build();
    }
}
```

The imports `org.springframework.ai.session.advisor.SessionAdvisors` and `org.springframework.ai.session.SessionService` correspond to Spring AI 2.1.0. If using a different version, verify the APIs and dependencies in that exact version's documentation.

Two calls:

```java
String sessionId = "session-" + UUID.randomUUID();

String first = chatClient.prompt()
        .user("I am learning Java 17. Greet me in one sentence.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Which Java version am I learning?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

In these snippets, `UUID` is `java.util.UUID`. `SessionAdvisors.session(sessionId)` passes the ID into the Advisor context with the same purpose as `ChatMemory.CONVERSATION_ID` in the legacy API. A nonexistent session is created on first use within the Advisor mechanism. **Do not register both `MemoryConfig` and `SessionConfig` as two `ChatClient` beans for the same purpose** in the same demo.

Quick comparison:

| Legacy Chat Memory API | Session Memory 2.1+ |
| --- | --- |
| `MessageChatMemoryAdvisor.builder(memory).build()` | `SessionAdvisors.builder(sessionService).build()` |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | `.advisors(SessionAdvisors.session(id))` |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` |
| `MessageWindowChatMemory` limits message count | Session provides turn-based views/windows/filters and compaction |
| Repository stores memory messages | Repository stores session events |

When upgrading a project already using legacy ChatMemory tables, **do not assume data automatically migrates to the Session Repository**. These are two different mechanisms and two different storage schemas.

## 11. Where Do Semantic Memory and Vector Store Fit In?

A two-turn exercise only needs **recent memory**; no Vector Store is needed because “Java 17” appeared in the very previous turn. However, in a conversation spanning hundreds of turns, initial facts may have fallen outside the window.

In that scenario, you can store **facts permitted for retention** in a Vector Store and retrieve relevant snippets into the prompt. In Spring AI, `VectorStoreChatMemoryAdvisor` is one option for semantic memory; when building RAG over documents, retrieval Advisors can also supply external data.

Three differences to remember:

- **Conversation ID:** isolates conversations so history is not accidentally loaded across chats.
- **Memory/Session:** retains and re-supplies relevant context according to application rules.
- **Vector Store:** assists with meaning-based retrieval, **does not guarantee** every old fact is matched, and **does not replace** sequential memory or an exact history archive.

If storing conversation data in a Vector Store, filter at minimum by user/tenant, verify permissions before injecting into prompts, store timestamps to handle changing facts, establish deletion policies, and avoid mistaking similarity results for authoritative evidence.

## 12. Self-Check Exercises

### Exercise 1 — Two Turns with the Same ID

Run `TwoTurnsDemo`. Identify the ID printed at the start of the run, the turn-two reply, and the number of messages remaining in memory. Change “Java 17” to “Java 21” in turn one and check whether turn two uses the updated fact.

**Pass criteria:** both requests share the same ID; the Java version is not repeated in the second question; after two turns, memory holds two message pairs when no other factor alters the window.

### Exercise 2 — Two Different IDs

Change the turn-two ID to a new ID. Compare the contents of `chatMemory.get(firstId)` and `chatMemory.get(secondId)`. Explain why the model no longer has a basis to know which Java version the user in the first conversation is learning.

**Pass criteria:** two independent message groups; no cross-contamination of user or conversation facts.

### Exercise 3 — Omitting the ID on Turn Two

Remove `.advisors(a -> a.param(...))` from a request using the Memory Advisor. Observe the exception type and explain why this mechanism requires an explicit identifier.

**Pass criteria:** understand that Advisor context is not automatically carried over from the previous request to the next.

### Exercise 4 — Exceeding the Window

Lower the limit to `maxMessages(4)`, run more than two turns, and ask again about a fact mentioned only in turn one. Use `chatMemory.get(id)` to verify which turn was evicted. Only draw conclusions about memory after observing actual stored state; a model may occasionally guess right by chance.

**Pass criteria:** distinguish data that once appeared from data still supplied in the prompt.

### Exercise 5 — Upgrading to Session

Switch to the `SessionAdvisors` configuration in Spring AI 2.1+, use the same ID across two turns, then try changing the ID on turn two. Compare behavior and explain the difference between **a session storing events** and **the view supplied to the model**.

## 13. Conclusion and Checklist

Before considering this lesson complete, verify for yourself:

- [ ] The application has a working `ChatModel` and a `ChatClient` attached to a memory/session Advisor.
- [ ] Every call passes the conversation ID in the Advisor context, not merely written inside the prompt text.
- [ ] Two turns meant to continue each other use the exact **same ID**.
- [ ] Two separate conversations use **different IDs** with server-side access control.
- [ ] You can inspect stored messages/events directly rather than relying solely on model answers.
- [ ] You understand the limits of in-RAM memory, message windows, and token costs.
- [ ] You know that Spring AI 2.1+ favors **Session Memory** for new applications.

**Key takeaway:** `ChatClient` executes calls, the **Advisor** governs how context is injected and updated, **memory/session** stores conversation state, and `conversationId` coordinates them accurately across requests.

### Official References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): the `ChatMemory`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` model and mandatory conversation ID passing.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): setting up `ChatClient` and Advisor parameters.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): Session Memory architecture, starters, and session lifecycle.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, passing session IDs, and concurrency limits.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API changes and conversation ID rules across version upgrades.
