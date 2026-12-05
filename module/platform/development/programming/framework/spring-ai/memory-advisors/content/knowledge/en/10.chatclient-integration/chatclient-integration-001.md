# Registering Default Advisors with defaultAdvisors

## 1. Why Register Default Advisors?

Suppose you are building a programming tutor with Spring AI. A learner sends two messages:

1. “I am learning Java 21. Please explain very briefly.”
2. “Now give an example suitable for the Java version I am using.”

In the second message, the model must receive the fact **Java 21** again to have a basis for answering in the right context. A standalone `ChatModel` call typically does not automatically retain information from the previous request. The application needs a mechanism to read and include stored messages in the prompt. In Spring AI, `MessageChatMemoryAdvisor` performs that function when combined with `ChatMemory`.

In the **ChatClient Integration** chapter of the **SPRING_AI_MEMORY_ADVISORS** module, we will focus on the **`defaultAdvisors(...)`** method: registering Advisors right when building a `ChatClient`, so that every call created from that client passes through the same configured Advisor chain. This is the practical bridge between `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, window memory, and retrieval mechanisms such as a Vector Store. During implementation, you still need to control privacy, token cost, and consistency across conversations.

**After this lesson, you will be able to:**

- Distinguish between **ChatClient-level default** Advisors and **per-request** Advisors or parameters.
- Register `MessageChatMemoryAdvisor` using `defaultAdvisors(...)` across its common overloads.
- Explain why registering a default Advisor **does not mean** configuring a single shared `conversationId` for all users.
- Configure a `ChatClient` bean, invoke two turns with the same ID, and inspect the memory actually stored.
- Combine memory-management Advisors with RAG/Vector Store retrieval Advisors and understand the role of `getOrder()`.
- Recognize common mistakes such as missing Advisor registration, forgetting the ID, duplicate message writes, leaking sensitive information in logs, wrong Advisor ordering, and concurrency issues.
- Identify the replacement API using `SessionAdvisors` in Spring AI 2.1+.

> **Version scope:** the main hands-on code uses `ChatMemory` and `MessageChatMemoryAdvisor` from the Spring AI 1.x/2.x line. Spring AI 2.1.0 documentation marks `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` as *deprecated*, scheduled for removal in 3.0.0 in favor of **Session Memory**. The learning objectives around `defaultAdvisors(...)` still apply to Session Advisors; Section 11 covers how to transition.

## 2. Where Do Advisors Operate in ChatClient?

An Advisor is a component in the model invocation pipeline. It can inspect/modify the request, load information from memory or a document store, validate data, record state, and then observe the response when the model returns.

Example with `MessageChatMemoryAdvisor`:

```mermaid
sequenceDiagram
    autonumber
    participant U as Application
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant L as ChatModel/LLM
    U->>C: prompt().user(...).advisors(id).call()
    C->>A: Request + Advisor context
    A->>M: get(conversationId)
    M-->>A: Retained messages
    A->>L: Prompt with new message + selected memory
    L-->>A: Model response
    A->>M: add(conversationId, appropriate messages)
    A-->>C: Response processed by Advisor
    C-->>U: Answer content
```

Key distinctions to keep in mind:

- **`ChatClient`** builds the call; it does not itself become a history store.
- **`ChatMemory`** manages retained messages by `conversationId`, optionally applying a window that limits the number of messages.
- **`ChatMemoryRepository`** is the storage/retrieval layer for memory messages, for example in RAM or JDBC/NoSQL.
- **`MessageChatMemoryAdvisor`** connects memory into the request/response lifecycle of `ChatClient`.
- **`defaultAdvisors(...)`** registers Advisors for the client to use in **subsequent calls**; it does not invoke the model at registration time.

Once a memory Advisor is registered, the application **does not need to manually call `chatMemory.get(id)` and append every message to the prompt** on every request. Manually concatenating history again can cause duplicate messages and waste tokens. `get(id)` remains useful for inspection or dedicated administrative features.

## 3. Distinguishing defaultAdvisors and advisors

`ChatClient.Builder` provides overloads of `defaultAdvisors(...)`. `ChatClientRequestSpec` provides `advisors(...)` for use on a specific request.

| Method | Where Called | Meaning |
| --- | --- | --- |
| `.defaultAdvisors(advisor1, advisor2)` | When building `ChatClient` | Registers Advisors used by default for requests from this client. |
| `.defaultAdvisors(List<Advisor>)` | When building `ChatClient` | Same meaning, but accepts a pre-built list of Advisors. |
| `.defaultAdvisors(spec -> spec.advisors(...))` | When building `ChatClient` | Configures Advisors via `AdvisorSpec`; can set default context parameters when values are genuinely shared. |
| `.advisors(advisor)` | On `chatClient.prompt()` | Adds/configures an Advisor for a specific request as supported by the API. |
| `.advisors(spec -> spec.param(key, value))` | On `chatClient.prompt()` | Puts data into **this request's Advisor context**, such as the conversation ID. |

Registering default Advisors is convenient when **every call from the client must go through the same middleware**. `advisors(...)` on a request is used for **per-request varying data** or Advisors needed on a single call only.

For memory Advisors, an important rule applies:

> **Register the Advisor at the client level; provide `conversationId` at the per-request level.** Do not turn a shared client into a single “default conversation”.

Standard configuration example:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
        )
        .build();

String answer = chatClient.prompt()
        .user("Which Java version am I learning?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`ChatMemory.CONVERSATION_ID` is the **key name** in the Advisor context; `conversationId` is the **value** for the current conversation. Putting the ID inside the `.user(...)` string or declaring a Java variable outside the request **does not replace** the `.advisors(a -> a.param(...))` call.

In current Spring AI versions, **every request using a memory Advisor must provide an explicit ID**. Missing this key throws an `IllegalArgumentException`. `ChatMemory.DEFAULT_CONVERSATION_ID` and `MessageChatMemoryAdvisor.Builder.conversationId(...)` have been removed from the API in newer versions.

## 4. Configuring Spring Boot with a Shared ChatClient

The following example assumes the Spring Boot project already has a `ChatModel` bean provided by the corresponding model starter; when running for real, valid provider settings and credentials must be configured. To focus on `defaultAdvisors(...)`, we use an **in-memory** repository. Later, it can be replaced with a JDBC or NoSQL repository when data needs to survive restarts.

### 4.1. Creating ChatMemory and ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient learningChatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
                .defaultSystem(
                        "You are a Java programming tutor. "
                      + "Explain in English with clear examples.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
```

In this example:

1. `MessageWindowChatMemory` has a maximum window of **12 messages**, not 12 turns and not 12,000 tokens.
2. No repository is passed to the builder, so the example defaults to storing **in RAM**. A restart will lose data without persistence.
3. `MessageChatMemoryAdvisor.builder(chatMemory).build()` creates **an Advisor** bound to that configured memory.
4. `.defaultAdvisors(...)` registers this Advisor on the client. After `.build()`, requests from the `ChatClient` bean will flow through that Advisor chain.
5. `.defaultSystem(...)` sets the **general system instruction** for the tutor; this is a different kind of setting from Advisors and from per-conversation information.

In an application that already auto-configures a `ChatMemory` or `ChatClient.Builder` bean, you can **reuse the existing bean** rather than declaring a second one. Before adding your own `@Bean`, check how many beans of each type the application has; if there are multiple `ChatClient` beans of the same type, use bean names/`@Qualifier` so services receive the right client. This document shows a standalone configuration option and does not require creating two duplicate memory beans for the same purpose.

### 4.2. Using a Persistent Repository

If the system has a `ChatMemoryRepository` bean created by a JDBC or MongoDB/Redis/Cassandra/Neo4j starter, you can replace the memory configuration with:

```java
@Bean
ChatMemory chatMemory(ChatMemoryRepository repository) {
    return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
}
```

This snippet requires importing `org.springframework.ai.chat.memory.ChatMemoryRepository`. Use **only one of the two** `chatMemory` bean declarations. `ChatClient` and `MessageChatMemoryAdvisor` stay unchanged because they depend on the **memory contract**, without needing to know where the repository stores data.

Switching the repository from RAM to JDBC allows **messages currently retained by memory** to survive restarts. However, `MessageWindowChatMemory` is still allowed to evict old messages when exceeding the window. To store the complete history, you need a separate history mechanism with explicit retention requirements.

## 5. Practice: Two Calls Through the Same Default Advisor

We execute two turns with the same `conversationId`, while the second message **does not repeat the fact about Java 21**.

### 5.1. Writing a Service That Reuses the ChatClient Bean

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(ChatClient learningChatClient) {
        this.chatClient = learningChatClient;
    }

    public String ask(String authorizedConversationId, String question) {
        if (authorizedConversationId == null
                || authorizedConversationId.isBlank()) {
            throw new IllegalArgumentException("Missing conversation ID");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Invalid question");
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

The `ask` method **does not need to re-register `MessageChatMemoryAdvisor`**, because the Advisor was already attached when creating the `ChatClient` bean. The request only passes the `authorizedConversationId` value that varies per session.

The parameter named `authorizedConversationId` serves as a reminder that **the caller layer** must authenticate the user and verify conversation ownership. Checking for a non-blank string **is not an authorization check**. In a real product, the server should derive and verify the ID from the authenticated session or an owned conversation record.

### 5.2. Running Two Turns

You can run the example inside a `CommandLineRunner`:

```java
import java.util.UUID;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ConversationDemo {

    @Bean
    CommandLineRunner runConversation(LearningAssistant assistant,
                                      ChatMemory memory) {
        return args -> {
            String conversationId = "lesson-" + UUID.randomUUID();

            String first = assistant.ask(
                    conversationId,
                    "I am learning Java 21. Please greet me briefly.");

            String second = assistant.ask(
                    conversationId,
                    "Which Java version am I learning?");

            System.out.println("conversationId = " + conversationId);
            System.out.println("Turn 1: " + first);
            System.out.println("Turn 2: " + second);

            List<Message> retained = memory.get(conversationId);
            System.out.println("Retained messages: " + retained.size());
            for (Message message : retained) {
                System.out.printf("%s | %s%n",
                        message.getMessageType(), message.getText());
            }
        };
    }
}
```

An **illustrative** output, not a guaranteed provider transcript:

```text
conversationId = lesson-3d9c...
Turn 1: Hello! Wishing you great success learning Java 21.
Turn 2: You are learning Java 21.
Retained messages: 4
USER      | I am learning Java 21. Please greet me briefly.
ASSISTANT | Hello! Wishing you great success learning Java 21.
USER      | Which Java version am I learning?
ASSISTANT | You are learning Java 21.
```

With two normal user/assistant turns, no tool messages stored, and a window limit of 12 being plenty, memory typically holds **4 messages**. The model's response text may vary. More important than the answer text is **which messages `memory.get(conversationId)` contains**: that is the direct evidence that the Advisor wrote to memory.

### 5.3. Changing the Conversation ID on the Second Turn

Try:

```java
String firstId = "alice-lesson-" + UUID.randomUUID();
String secondId = "alice-other-" + UUID.randomUUID();

assistant.ask(firstId, "I am learning Java 21.");
String result = assistant.ask(
        secondId, "Which Java version am I learning?");
```

Here `MessageChatMemoryAdvisor` reads **the memory of `secondId`**, not `firstId`. The model has no basis from those two prompts to know that the user in the first conversation is learning Java 21. The model might guess an arbitrary version, so you need to **inspect each memory separately** to verify:

```java
System.out.println(memory.get(firstId).size());
System.out.println(memory.get(secondId).size());
```

This isolation is **logical separation by ID**, not automatic security. The server must still verify that the caller is authorized for that ID.

## 6. Three Ways to Register Default Advisors

`ChatClient.Builder` has several overloads; choose the one that fits the number of Advisors and your application's configuration structure.

### 6.1. Approach 1 — Passing One or More Advisors

```java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor)
        .build();
```

This is simple and clear for a single Advisor. When there are multiple Advisors:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                QuestionAnswerAdvisor.builder(vectorStore).build()
        )
        .build();
```

`QuestionAnswerAdvisor` comes from the RAG portion of Spring AI; it requires a `VectorStore` bean and its corresponding dependency. It searches for relevant documents to augment the prompt, whereas `MessageChatMemoryAdvisor` loads the retained conversation messages. Passing both Advisors together **does not automatically create a Vector Store** and does not turn chat history into embeddings.

### 6.2. Approach 2 — Passing List<Advisor>

```java
import java.util.List;
import org.springframework.ai.chat.client.advisor.api.Advisor;

List<Advisor> defaultAdvisors = List.of(
        MessageChatMemoryAdvisor.builder(chatMemory).build(),
        QuestionAnswerAdvisor.builder(vectorStore).build()
);

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(defaultAdvisors)
        .build();
```

This fits cases where the system constructs the Advisor list via configuration or a factory. Each Advisor requires valid beans/dependencies, and execution order depends on **`getOrder()`** rather than inferring order solely from the `List.of(...)` declaration order.

### 6.3. Approach 3 — Using Consumer<AdvisorSpec>

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(a -> a.advisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                QuestionAnswerAdvisor.builder(vectorStore).build()
        ))
        .build();
```

`AdvisorSpec` supports `advisors(...)`, `param(key, value)`, and `params(map)`. You can set a **truly shared** parameter when building the client. However, **do not** set a fixed conversation ID for a multi-user application:

```java
// AVOID in multi-user applications:
ChatClient unsafe = ChatClient.builder(chatModel)
        .defaultAdvisors(a -> a
                .advisors(MessageChatMemoryAdvisor.builder(chatMemory).build())
                .param(ChatMemory.CONVERSATION_ID, "default"))
        .build();
```

If all requests use `"default"`, they can share the exact same memory space. For conversation IDs, always **provide them from the authenticated request**.

## 7. Distinguishing Default Advisors from Per-Request Advisors

You can use a `ChatClient` that already has default memory attached and add another Advisor for a special query.

Example of a query that needs reference documents on a single request only:

```java
String answer = chatClient.prompt()
        .user("Based on the current documentation, explain ChatClient.")
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, conversationId)
                .advisors(QuestionAnswerAdvisor.builder(vectorStore).build()))
        .call()
        .content();
```

Here `ChatClient` already has the **default memory Advisor**, while `QuestionAnswerAdvisor` is declared on that specific call. Do not register the same `QuestionAnswerAdvisor` as a default and then add it again on every request without checking the effective Advisor chain: retrieval or content injection could be duplicated, increasing token count and latency.

When you need to permanently change the Advisor set for a business group, you can create a derived client using `chatClient.mutate()`:

```java
ChatClient clientForRag = chatClient.mutate()
        .defaultAdvisors(QuestionAnswerAdvisor.builder(vectorStore).build())
        .build();
```

`mutate()` returns a new builder based on the existing configuration, convenient for creating variants. **Verify the effective Advisor list** when adding/updating on a derived client to avoid duplicate or missing Advisors; do not assume a `mutate()` call automatically attaches conversation IDs to requests.

**Design principle:** use a `ChatClient` bean with fixed defaults per functional area; use the Advisor context for dynamic per-request data; split into separate clients/beans when different business workflows require distinctly different pipelines.

## 8. Advisor Execution Order: Do Not Confuse Registration Order with Precedence

When multiple Advisors coexist, Spring AI orders them by `Advisor.getOrder()`:

- A **lower `getOrder()` value** executes **earlier** on the request path.
- The Advisor chain behaves like a **stack**: the first Advisor on the request is the last Advisor on the response.
- If two Advisors have the same `getOrder()`, their relative execution order is not guaranteed.

```mermaid
flowchart TD
    IN["ChatClient Request"] --> A["Advisor A: low order"]
    A --> B["Advisor B: higher order"]
    B --> MODEL["Model"]
    MODEL --> B2["Advisor B: process response"]
    B2 --> A2["Advisor A: process response"]
    A2 --> OUT["Response returned to application"]
```

### 8.1. Memory and RAG Must Be Coordinated

Suppose the question is “Based on the documentation, explain the API we used the other day.” Conversation memory helps identify what “the API we used” refers to; RAG retrieves relevant documentation for the query. If you want results from memory to influence the RAG query, you must inspect **at what point** the RAG Advisor reads data from the request/context, the `getOrder()` values of both Advisors, and how the Advisor constructs the query. Simply putting both Advisors in the same list **does not guarantee** that RAG automatically rewrites the query based on history.

Several viable strategies exist:

1. The memory Advisor reads recent turns and places them into the request.
2. A dedicated query-rewriting step produces a standalone question from the conversation when needed.
3. RAG performs retrieval from `VectorStore` using the normalized query.
4. The model receives both conversation context and relevant documents.

Spring AI provides distinct Advisors for memory and retrieval; they must be **composed according to their actual behavior**, especially when there are multiple users or multiple data sources.

### 8.2. Note on ToolCallingAdvisor in Spring AI 2.1

In Spring AI 2.1, `ToolCallingAdvisor` has a default order of `Ordered.HIGHEST_PRECEDENCE + 300`; the legacy memory Advisor defaults to `Ordered.HIGHEST_PRECEDENCE + 200`. In the default configuration, memory sits **outside the tool-calling loop**, recording only the final user/assistant turn rather than automatically storing all intermediate tool-call messages.

This fits many `ChatMemoryRepository` implementations that do not support every type of tool message. If the application genuinely needs to store every tool step, look at **Session Memory** or an independent event history; do not merely change Advisor ordering and assume the legacy repository will automatically support all message types.

### 8.3. Specifying Order Only When Truly Needed

Spring AI exposes order configuration on many Advisor builders. For example, with the memory Advisor:

```java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .advisorOrder(Ordered.HIGHEST_PRECEDENCE + 200)
                .build();
```

This snippet requires importing `org.springframework.core.Ordered`. This only illustrates how to set an order; **there is no need to re-specify the order when using the default value**. When intentionally changing the order, verify the full Advisor chain and its impact on the request, response, tool calling, and message persistence.

## 9. Controlling Access, Cost, and Consistency

### 9.1. Passing IDs Safely Across Multi-User Applications

A single `ChatClient` is commonly reused across many HTTP requests, threads, and users. This is safe in terms of memory separation **only if** each request carries its own proper ID and the server has already checked permissions:

```text
request: POST /api/conversations/{id}/messages
  |
  +--> authenticate user/tenant from security context
  +--> load conversation {id} from business store
  +--> check conversation.owner == authenticatedUser
  +--> call LearningAssistant.ask(id, message)
  +--> return response
```

The flow above is **application pseudocode**, not an endpoint built into Spring AI. `conversationId` is a key for grouping messages, **not an access credential**. Hard-to-guess UUIDs reduce the chance of guessing IDs, but they do not replace ownership checks.

Do not place a shared ID into `defaultAdvisors` of a `ChatClient` bean used by all users. If multiple tenants share a repository, enforce authorization policies at the application layer and apply proper tenant/user filters when querying the Vector Store.

### 9.2. Do Not Write the Same Turn Twice

When `MessageChatMemoryAdvisor` already manages reads/writes, do not write code like the following in your service:

```java
// Do not do this alongside MessageChatMemoryAdvisor for the same turn.
chatMemory.add(conversationId, List.of(new UserMessage(question)));
String answer = chatClient.prompt().user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call().content();
chatMemory.add(conversationId, List.of(new AssistantMessage(answer)));
```

Because the Advisor already saves user/assistant messages, the code above risks **writing duplicate messages**, filling the window prematurely, and creating hard-to-control ordering. If you need to store full business history, create a **separate history store** and explicitly define write points, idempotency, and timeout/retry states.

### 9.3. Monitoring Token Cost

`defaultAdvisors` applies on every request, so even if the user asks a short question, the memory Advisor can still load previous messages and a RAG Advisor can append documents. A request's token budget is the sum:

```text
prompt_tokens ≈ system_prompt
              + current_user_message
              + chat_memory_from_advisor
              + retrieved_documents
              + tool_results
```

`MessageWindowChatMemory.maxMessages(12)` limits **the number of retained messages**; it does not guarantee total tokens stay below the context window. For production systems, measure actual tokens/request and latency, cap long inputs, and consider summarization or selective retrieval.

### 9.4. Protecting Data in Logs

`SimpleLoggerAdvisor` can log requests/responses for debugging:

```java
ChatClient debugClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                new SimpleLoggerAdvisor())
        .build();
```

This snippet requires importing `org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor`. When enabling debug logging, check **what data gets logged**, because prompts may contain personal messages, account details, and internal documents. In production, log only appropriate metadata; restrict trace access and scrub sensitive information rather than leaving verbatim prompt logging enabled unchecked.

### 9.5. Two Concurrent Requests in the Same Conversation

If requests A and B share the same ID, both read old memory, and then write results, ordering may interleave or one write may overwrite the other's newer state depending on the repository and transaction mechanism. `defaultAdvisors` does not automatically guarantee serialization per ID. When strict history consistency is required, design per-conversation queues/locks, handle retries idempotently, and test concurrency against real storage.

## 10. Common Errors When Registering defaultAdvisors

| Symptom | Common Cause | How to Diagnose |
| --- | --- | --- |
| Turn two cannot use context from turn one | Advisor not attached, a different client used, different ID used, or memory cleared/evicted past window. | Inspect the actual `ChatClient` bean, per-request `conversationId`, and `chatMemory.get(id)`. |
| Runtime `IllegalArgumentException` | Memory Advisor is active without `ChatMemory.CONVERSATION_ID`. | Pass the ID in `.advisors(a -> a.param(...))` on **every request**. |
| User A's data appears for user B | Using `"default"` or a shared ID; missing authorization check. | Generate IDs per conversation server-side, verify owner/tenant before use. |
| Unexpected token spike | Memory/RAG Advisors run by default and inject too much content. | Measure prompt tokens, tune window size and `topK`, limit long passages. |
| A message appears twice | Same Advisor registered multiple times, or service manually calls `add` while Advisor also writes. | Check the Advisor chain and all write paths into memory. |
| Configuration code changed but behavior did not | Service injects a different `ChatClient` bean or client was built earlier with old config. | Check DI wiring and where the client is built; restart the app after config changes. |
| Works standalone, breaks when adding RAG | Inappropriate Advisor order or query-rewriting flow. | Inspect `getOrder()`, actual prompt contents, and queries sent to Vector Store. |
| Data issues during tool calling | Legacy memory repository does not store all tool message types. | Check which message types must be saved; consider Session Memory and auditing. |
| Memory lost after restart | In-memory (RAM) repository. | Choose a persistent repository and keep the same ID; remember window eviction still applies. |

Do not evaluate memory solely by whether the model answers correctly once. The model might guess right by chance; conversely, it might answer incorrectly even when the information is present. **Memory state + actual prompt + model output** are the three sources of truth to cross-check when investigating issues.

## 11. Replacing MessageChatMemoryAdvisor with SessionAdvisors

Starting in Spring AI **2.1.0**, Session Memory is the replacement path for `ChatMemory`. A session manages an **event log**, produces appropriate views for prompts, and retains events according to storage rules. `SessionAdvisors.builder(sessionService).build()` creates the Advisors used to integrate sessions into `ChatClient`:

- `SessionMemoryAdvisor` handles loading the session view and recording messages associated with model call rounds.
- `SessionTurnAdvisor` tracks an entire `ChatClient` call turn, processes events after tool rounds, and coordinates compaction.

### 11.1. Configuring defaultAdvisors with Session Memory

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SessionAssistantConfiguration {

    @Bean
    ChatClient learningChatClient(ChatModel model,
                                  SessionService sessionService) {
        return ChatClient.builder(model)
                .defaultSystem(
                        "You are a Java tutor. Answer in English.")
                .defaultAdvisors(
                        SessionAdvisors.builder(sessionService).build()
                )
                .build();
    }
}
```

This example is for **an application with a standalone Session configuration**. Do not use both `AssistantConfiguration` (ChatMemory) and `SessionAssistantConfiguration` with the same bean name in a demo. `SessionService` must be configured, for example via Spring AI 2.1's JDBC Session starter when the application has an appropriate `DataSource`.

### 11.2. Passing a Distinct Session ID on Each Request

```java
String sessionId = "lesson-" + java.util.UUID.randomUUID();

String first = chatClient.prompt()
        .user("I am learning Java 21.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Which Java version am I learning?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`SessionAdvisors.session(sessionId)` passes the appropriate session key via the Advisor context. Sessions have no shared default ID; if the ID is missing, a request using session advisors fails rather than silently mixing users' data. As with ChatMemory, **the ID must be issued and authorized for the proper conversation**.

Comparison:

| Legacy Chat Memory Line | New Session Memory Line |
| --- | --- |
| `.defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())` | `.defaultAdvisors(SessionAdvisors.builder(sessionService).build())` |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | `.advisors(SessionAdvisors.session(id))` |
| `ChatMemory` | `SessionService` |
| `ChatMemoryRepository` | `SessionRepository` |
| `MessageWindowChatMemory` with `maxMessages` | Session view/filter/compaction as needed |
| Memory may keep only a message window | Session has an event log and selected views |

**Migration note:** legacy `ChatMemoryRepository` tables/collections do not automatically become `SessionRepository`. If you need to preserve old conversations during an upgrade, you must build a data migration plan or keep a separate business history store. Registering the new Session Advisors with `defaultAdvisors(...)` **does not automatically migrate data**.

## 12. Hands-On Exercises and Self-Check Questions

### Exercise 1 — Default Advisor Working Across Two Turns

Use `AssistantConfiguration` and `ConversationDemo`. Verify that the service does not create a memory Advisor on every call. Observe `memory.get(id)` after two turns and compare it with the model's answers.

**Success criteria:** the Advisor is registered **once on the builder**, yet both requests explicitly pass **the same conversation ID**; after two simple turns, memory typically holds 4 messages.

### Exercise 2 — Two Different Conversations on the Same ChatClient

Create two IDs A and B. A says “I am learning Java 17”, B says “I am learning Java 21”. Ask “Which version am I learning?” for each ID. Use `memory.get(A)` and `memory.get(B)` to verify isolation.

**Success criteria:** a single shared `ChatClient` does not mix information between the two conversations.

### Exercise 3 — Three Overloads of defaultAdvisors

Write the same configuration using: `defaultAdvisors(advisor)`, `defaultAdvisors(List<Advisor>)`, and `defaultAdvisors(spec -> spec.advisors(advisor))`. Explain similarities and differences in declaration style; verify that the effective Advisor chain has no duplicates.

**Success criteria:** understand that overloads are **registration mechanisms**, and do not determine the retention policy of `ChatMemory`.

### Exercise 4 — Combining RAG

Add `QuestionAnswerAdvisor` with a `VectorStore` containing relevant Spring AI documentation. Ask a question requiring both conversation context and document facts. Measure retrieved passage count, token count, latency, and observe the effect of Advisor ordering.

**Success criteria:** distinguish **messages from `ChatMemory`** from **documents from the Vector Store**; do not treat mere presence in the same pipeline as proof that RAG queries are always rewritten using history.

### Exercise 5 — Missing ID Error and Duplicate Registration

Try removing `.advisors(a -> a.param(...))` from a request and record the exception. Then register the same memory Advisor via two different paths, observe the result, and identify the risk of duplicate writes.

**Success criteria:** understand the mandatory ID, default Advisor scope, and consequences of duplicate configuration.

### Exercise 6 — Upgrading to Session Memory

In a Spring AI 2.1+ project, replace the Chat Memory configuration with `SessionAdvisors` and re-run two turns with the same ID. Read the active view from `SessionService` via its API and explain the difference from `MessageWindowChatMemory`.

**Success criteria:** still use `defaultAdvisors(...)` at the client level, session ID at the request level, and do not expect automatic data migration between the two repositories.

### Review Questions

1. When does `defaultAdvisors(...)` modify `ChatClient`, and does it automatically invoke the LLM?
2. Why is registering a default `MessageChatMemoryAdvisor` **not enough** to separate users?
3. Can you put `conversationId` inside `.user(...)` as a replacement for `AdvisorSpec.param(...)`?
4. If two Advisors have equal `getOrder()` values, is their execution order guaranteed?
5. Why should you not call `chatMemory.add(...)` manually when the Advisor already saves messages?
6. Does every turn through a memory Advisor always save all intermediate tool-call messages?
7. Does registering a RAG Advisor turn `ChatMemoryRepository` into a Vector Store?

## 13. Key Takeaways

- **`defaultAdvisors(...)`** registers Advisors used by default **for a `ChatClient`**. This centralizes memory/RAG/logging configuration without rebuilding Advisors on every call.
- **`.advisors(...)`** on each `prompt()` provides per-request parameters or Advisors; with Chat Memory, **`conversationId` must be passed explicitly on every call**.
- **`MessageChatMemoryAdvisor` + `ChatMemory`** maintain conversation context; `ChatMemoryRepository` is responsible for storing/reading messages; full history or survival across restarts is not guaranteed when using RAM.
- Advisor order depends on **`getOrder()`**; requests flow forward, responses flow backward. Always verify actual ordering when integrating memory, RAG, and tool calling.
- A shared `ChatClient` is safe only when the application **verifies conversation ID ownership**, restricts logging of sensitive data, and handles concurrent requests appropriately.
- With **Spring AI 2.1+**, `SessionAdvisors.builder(sessionService).build()` is the replacement path for legacy memory Advisors and is still registered via `defaultAdvisors(...)`.

### Official References

- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): overloads of `defaultAdvisors(...)`, `advisors(...)`, `mutate()`, and memory/RAG examples.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor chain mechanism, `getOrder()`, and request/response ordering.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `ChatMemory`, ID requirement, and window limits.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): interaction between `ToolCallingAdvisor` and memory Advisors.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): configuring `SessionAdvisors` with `defaultAdvisors(...)`, session IDs, and the tool loop.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API changes, conversation ID requirements, and the Session Memory upgrade path.
