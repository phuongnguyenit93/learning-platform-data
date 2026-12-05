# Distinguishing Default Configuration from Per-Conversation Parameters

> **Chapter:** ChatClient Integration  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Context:** Managing conversation context with `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; integrating `VectorStore` semantic memory, controlling privacy, cost, and consistency.  
> **API Scope:** Spring AI **2.0.x** (e.g., 2.0.3), Spring Boot **4.1.x**, Java **17+**. Traditional memory APIs are marked deprecated starting in Spring AI 2.1.0; see Section 15.

## 1. The Problem: One ChatClient Serving Multiple Conversations

Suppose a tutoring application has one thousand learners. Every learner needs **the same response style**: English, polite, Java expertise, with `MessageChatMemoryAdvisor`. However, each learner has multiple distinct conversations, and memory must be looked up by **the exact conversation of each call**.

If you put `conversationId = "default"` into the shared configuration, learner A's requests can be written into the same memory that learner B is reading. That is a data isolation bug, not an AI model bug.

Conversely, creating a new `ChatClient` on every request just to bind a conversation ID makes the design cumbersome and clutters provider configuration, advisors, and dependency management. The proper approach in Spring AI is:

1. **Shared configuration** on `ChatClient.Builder`: model, stable system instructions, default model options, and the Advisor list.
2. **Per-request parameters** on `chatClient.prompt()`: the actual question, `conversationId`, template parameters, adjusted model options, and relevant business metadata.
3. **Conversation state** in `ChatMemoryRepository`, accessed by `ChatMemory` by ID; state does not live in a global field on `ChatClient`.

This lesson helps you distinguish these three layers, integrate Advisors properly, and verify two independent conversations while reusing the same `ChatClient` bean.

## 2. Three Configuration Layers Not to Confuse

| Layer | What Is Its Scope? | Where Is It Set? | Examples |
| --- | --- | --- | --- |
| **ChatClient defaults** | Baseline values for requests made by the built client | `ChatClient.Builder.defaultSystem(...)`, `defaultOptions(...)`, `defaultAdvisors(...)`, `defaultTools(...)` | Tutor answering in English; using memory advisor |
| **Per-request parameters** | Applies only to the `prompt().call()` or `prompt().stream()` being built | `.user(...)`, `.system(...)`, `.options(...)`, `.advisors(a -> a.param(...))` | New question; thread's conversation ID; selected language |
| **Per-conversation memory** | Persists across turns of the same conversation ID, subject to repository/retention | `ChatMemory` → `ChatMemoryRepository` | USER/ASSISTANT pairs remaining within the window |

**`ChatClient` is not itself a history store.** A client configured with `MessageChatMemoryAdvisor` can be shared across many requests; the advisor fetches and updates context from the repository based on each request's ID.

```mermaid
flowchart TD
    B["Application startup"] --> C["ChatClient bean<br/>defaultSystem + defaultAdvisors"]
    C --> A["Request A<br/>user=A, thread=1"]
    C --> D["Request B<br/>user=B, thread=4"]
    A --> AA["Advisor context<br/>CONVERSATION_ID = key-A1"]
    D --> BB["Advisor context<br/>CONVERSATION_ID = key-B4"]
    AA --> M["MessageChatMemoryAdvisor"]
    BB --> M
    M --> W["MessageWindowChatMemory"]
    W --> R[("ChatMemoryRepository")]
    R --> RA["Memory key-A1"]
    R --> RB["Memory key-B4"]
```

### Two Different Kinds of “Defaults”

**Builder defaults** are configuration that *the application intentionally sets* when creating a client. **A Spring AI memory advisor's default conversation ID** is another matter: in Spring AI 2.0.x, there is no fallback ID provided by the framework. If you use a memory advisor and omit `ChatMemory.CONVERSATION_ID`, the call throws `IllegalArgumentException`.

Do not use `ChatMemory.DEFAULT_CONVERSATION_ID` or call `MessageChatMemoryAdvisor.builder(...).conversationId(...)` from older Spring AI examples: those APIs were removed in the 2.0.x branch.

## 3. Mapping Table: Shared Configuration or Per-Conversation Value?

| Component | Where Should It Be Declared? | Why? |
| --- | --- | --- |
| Baseline instruction “You are a Java tutor; answer clearly” | `defaultSystem(...)` on builder | Applies uniformly across requests |
| `MessageChatMemoryAdvisor` and `ChatMemory` | `defaultAdvisors(...)` / shared bean | Avoids repeating pipeline wiring everywhere |
| `maxMessages` and repository type | `MessageWindowChatMemory` bean | This is memory policy, not caller data |
| Model and default model options | Model config / `defaultOptions(...)` | Standardizes baseline capability and budget |
| `conversationId` | `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` **every call** | Isolates memory per conversation |
| Current question | `.user(message)` per request | Content changes on every turn |
| Permitted display language | Template parameter `.system(s -> s.param(...))` or server-side template selection | No need to build a new client |
| Creativity level for a special turn | `.options(...)` on request, after policy check | Can vary by task or service tier |
| Tool permitted for a single user | Select tool at request level after authorization | Do not widen default tool permissions to everyone |
| Vector Store tenant/conversation filter | Per-request retrieval parameters or scoped query config | Tenants must never be mixed in semantic memory |

When a request needs to adjust a defaulted setting, the corresponding per-request method can supply custom configuration. However, **override/merge rules** can differ across system prompts, model options, advisors, and tools; do not extrapolate from one to another. In particular, adding an Advisor per request does not necessarily remove default Advisors.

## 4. Creating a ChatClient with Default Configuration

With a Spring AI 2.0.x model starter on the classpath, Spring Boot provides `ChatClient.Builder` to create the client. Example:

```java
package com.example.learning;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LearningChatConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient learningChatClient(
            ChatClient.Builder builder, ChatMemory memory) {

        return builder
                .defaultSystem("""
                        You are a Java and Spring AI tutor.
                        Answer in English, clearly and with examples.
                        If you lack sufficient facts, state the limitation clearly.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

**Role of each bean:**

- `ChatMemoryRepository` is where messages are stored and retrieved; in Spring AI configuration it may auto-configure in-memory when no other repository is present. If survival across restarts is needed, replace it with JDBC or an appropriate backend.
- `ChatMemory` chooses a maximum window of **12 messages**; this number is not 12 tokens or 12 Q&A turns.
- `MessageChatMemoryAdvisor` is wired **once** into the `ChatClient` configuration, yet operates based on each request's ID.
- `defaultSystem` contains only shared instructions. **No specific learner's name, message, conversation ID, or secret** appears in this configuration.

The `ChatClient.Builder` provided by Spring Boot is a **prototype** bean per the documentation; you can inject it and call `build()` when initializing a `ChatClient` bean. In a service, retain the built `ChatClient` for reuse and create a fresh `prompt()` per call. Never store a shared in-progress request spec and mutate its contents from multiple threads.

> The example requires an appropriate model starter to supply `ChatClient.Builder`, such as `spring-ai-starter-model-openai` or another provider. You can compile and verify wiring without calling the model; calling a real provider requires configuring keys/connections and may incur cost.

## 5. Passing conversation ID for Each Request

Once you have a shared `ChatClient`, caller code only needs to pass conversation-specific data:

```java
String conversationId = "demo:student-a:thread-1";

String first = chatClient.prompt()
        .user("I am learning ChatMemoryRepository.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Which concept am I learning?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Both calls use **the same conversation ID**. `MessageChatMemoryAdvisor` reads that ID's history before invoking the model, then updates memory after the exchange. When sending a call with a different ID:

```java
String otherConversationId = "demo:student-b:thread-1";

String answer = chatClient.prompt()
        .user("What did I say I am learning?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, otherConversationId))
        .call()
        .content();
```

The memory of `otherConversationId` is a separate scope, even though all three calls share **one `ChatClient` and one `ChatMemoryRepository`**. The assistant must not know what learner A only said in A's thread when answering B's question, unless that information comes from another legitimate source.

### Why Pass It Inside `.advisors(...)`?

Spring AI uses `AdvisorSpec` to supply **context parameters** to the Advisor chain:

```java
// Simplified form of the advisor configuration API.
interface AdvisorSpec {
    AdvisorSpec param(String key, Object value);
    AdvisorSpec params(java.util.Map<String, Object> values);
    // Additional overloads exist to add Advisors to the chain.
}
```

`ChatMemory.CONVERSATION_ID` is a **key understood by the memory advisor**, not text to stuff into the user message. Using the properly defined key lets the Advisor fetch history from the repository and namespace each call separately.

**Mistake:** writing `.user("conversationId=" + id + "\\n" + question)` does not cause `MessageChatMemoryAdvisor` to partition memory by that ID. It is just text sent to the model; the advisor is still missing its mandatory parameter.

## 6. Service Example: Backend Determines the ID, Never Trust Client Data

In a multi-user application, a client might send a `threadId` via URL/JSON. The backend must resolve **the authenticated tenant and user**, check thread ownership, and construct the memory key. Never blindly trust a raw `conversationId` from the browser.

The following service example includes a thread ownership policy; `VerifiedIdentity` is created only after authentication, and `ConversationAccessPolicy` must be implemented against the application's ownership data:

```java
package com.example.learning;

import java.util.Objects;
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

record VerifiedIdentity(UUID tenantId, UUID userId) {}

interface ConversationAccessPolicy {
    // Throws if the thread does not belong to the exact tenant and user.
    void requireOwner(UUID tenantId, UUID userId, UUID threadId);
}

@Service
public class LearningChatService {

    private final ChatClient chatClient;
    private final ConversationAccessPolicy accessPolicy;

    public LearningChatService(
            ChatClient chatClient, ConversationAccessPolicy accessPolicy) {
        this.chatClient = chatClient;
        this.accessPolicy = accessPolicy;
    }

    public String ask(
            VerifiedIdentity identity, UUID threadId, String question) {

        Objects.requireNonNull(identity, "authenticated identity");
        Objects.requireNonNull(threadId, "threadId");
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question is empty");
        }

        // Must enforce authorization BEFORE loading memory.
        accessPolicy.requireOwner(
                identity.tenantId(), identity.userId(), threadId);

        // Example using internal UUIDs, avoiding emails/phone numbers in the ID.
        String memoryId = "t/" + identity.tenantId()
                + "/u/" + identity.userId()
                + "/c/" + threadId;

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, memoryId))
                .call()
                .content();
    }
}
```

**Intentional scope of the example:** you need a real bean implementing `ConversationAccessPolicy` backed by your production database and a controller obtaining `VerifiedIdentity` from authentication. Never construct `VerifiedIdentity` from a client-supplied `userId`. Only once the policy succeeds does the service proceed to read memory.

Avoid putting raw email addresses or personal details into conversation IDs, Redis/Cassandra keys, or logs. UUIDs are a structured example, yet **UUIDs do not replace authorization**; a user who learns someone else's ID must still be forbidden from reading or deleting that thread.

### Passing Per-Request Parameters Without Mixing

Each call to `chatClient.prompt()` builds its own request spec; the `memoryId` variable lives in the local scope of the `ask` method. Never use a field like:

```java
// Wrong: shared field mutated across HTTP requests.
private String currentConversationId;

// Request A sets field to "A", request B sets field to "B";
// when the advisor runs, request A may accidentally use B's ID.
```

Even with a distributed repository, a shared or overwritten ID can still leak memory. Authorization checks must run at **read, write, delete**, and vector-store retrieval boundaries.

## 7. Distinguishing Three Kinds of `param` in ChatClient

Spring AI has several methods named `param` that serve **different purposes**. This is a common source of confusion:

| Syntax | Where Does Data Go? | Goal |
| --- | --- | --- |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | **Advisor** context | Select memory by conversation |
| `.system(s -> s.param("language", "en"))` | **System prompt template** placeholder | Render system instructions |
| `.user(u -> u.param("topic", "Java"))` | **User prompt template** placeholder | Render user question/context |
| `.options(...)` | **Model request options** | Adjust temperature, model, or provider settings |

Example builder using a placeholder in default instructions:

```java
ChatClient client = builder
        .defaultSystem("""
                You are a technical tutor.
                Answer in {language}.
                """)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String result = client.prompt()
        .system(s -> s.param("language", "English"))
        .user("Explain the role of ChatMemoryRepository.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Here `language` is used to render the instruction, whereas `conversationId` is passed only to the Advisor to retrieve memory. **`.system(s -> s.param(...))` does not replace `.advisors(a -> a.param(...))`.** Likewise, writing `conversationId` into `.user(...)` does not replace the Advisor parameter.

Allow only language values from an application-controlled allowlist, such as English/Vietnamese. If you let users pass an arbitrary string as a system prompt parameter, they could accidentally or maliciously inject unauthorized instructions into the system role.

## 8. Model Defaults vs. Per-Call Custom Options

Settings like `temperature` and output token limits can generally be defaulted when building the client and adjusted per request. Illustrative example using the OpenAI provider on Spring AI 2.0.x:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;

// builder comes from Spring Boot or ChatClient.builder(chatModel).
ChatClient client = builder
        .defaultOptions(OpenAiChatOptions.builder()
                .temperature(0.2))
        .build();

// A more creative task needs per-request options.
String creative = client.prompt()
        .user("Give three fun examples of Java records.")
        .options(OpenAiChatOptions.builder()
                .temperature(0.7))
        .call()
        .content();
```

**Explanation:** temperature `0.2` is the baseline choice; the creative request explicitly sets `0.7`. Options are merged by the framework/model according to specific rules; inspect **the actual outgoing request** when setting multiple fields, as not all models/providers support the same set of properties. Note that Spring AI 2.0.x provides `defaultOptions(ChatOptions.Builder)` and `options(ChatOptions.Builder)` overloads; avoid mixing API signatures from other branches.

In multi-tenant systems, **do not let clients arbitrarily choose** models, temperatures, or token limits. The server must enforce cost ceilings and model permissions before building the prompt.

## 9. Mistake: Assigning a Single Default Conversation ID for the Whole Application

The following example hardcodes an ID in shared configuration:

```java
// Do not use in multi-user applications.
ChatClient unsafe = builder
        .defaultAdvisors(a -> a
                .advisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .param(ChatMemory.CONVERSATION_ID, "shared-chat"))
        .build();
```

When a request omits its own ID, it can fall back to `"shared-chat"` and read messages from another request. The fact that the framework **does not supply a default conversation ID** does not stop an application from creating an unsafe shared ID like this.

The right setup is to register the Advisor at the Builder level and **require providing the ID on every call**:

```java
ChatClient safe = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String answer = safe.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Other anti-patterns to avoid:

- **Only `.defaultAdvisors(memoryAdvisor)` without passing an ID:** throws `IllegalArgumentException` with Spring AI 2.0.x memory advisors.
- **Using `ChatMemory.DEFAULT_CONVERSATION_ID` or `builder.conversationId(...)`:** legacy APIs removed in this branch.
- **Creating a `new MessageWindowChatMemory` with its own RAM repository on every request:** loses context on the next request.
- **Calling `chatMemory.add(...)` manually after the Advisor already saved the turn:** duplicates messages, fills the window early, and wastes tokens.
- **Putting the ID inside user or system text:** does not make the memory advisor partition storage.
- **Reusing the same ID across multiple threads of one user:** topics, instructions, and access scopes can bleed together.

## 10. Default Advisors and Per-Request Added Advisors

When an Advisor is declared in `defaultAdvisors(...)`, it is part of the configuration for calls using that client. A request can pass **parameters** to the Advisor and also add other Advisors:

```java
ChatClient client = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user(userQuestion)
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, conversationId)
                .param("app.request-kind", "learning"))
        .call()
        .content();
```

Here `"app.request-kind"` is only an illustrative business key: on its own it **does not alter memory behavior** unless a custom Advisor reads that key. Do not abuse the Advisor context as long-term state storage; it belongs to **a single call**, whereas multi-turn memory belongs in the repository.

If you also add `QuestionAnswerAdvisor` or `VectorStoreChatMemoryAdvisor` for semantic retrieval:

```java
ChatClient clientWithRag = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                QuestionAnswerAdvisor.builder(vectorStore).build())
        .build();
```

That is **a different client configuration**; sharing the same `conversationId` does not mean the Vector Store automatically understands tenant permissions. Retrieval filter parameters must be passed/configured by the application according to each advisor's contract. Specifically:

- `MessageChatMemoryAdvisor` loads messages remaining inside the recency window by ID.
- `VectorStoreChatMemoryAdvisor` retrieves relevant messages by embeddings and similarity; it does not preserve conversation order.
- `QuestionAnswerAdvisor` retrieves documents for RAG; it is not a chat-memory storage mechanism.
- If two Advisors both inject a passage into the prompt, you can get **duplicate context and extra tokens**; measure and tune based on observed behavior.

An Advisor's `getOrder()` determines order on the request path; if you need to control memory reads, retrieval, and tool handling, inspect the names/orders of the instantiated Advisors. Do not assume appearance order in `defaultAdvisors(...)` is always execution order.

## 11. Streaming Still Requires Passing the ID Per Request

With `chatClient.prompt().stream()`, the same conversation ID data must still be placed into the Advisor context for every call:

```java
// Flux<String>, requires provider and streaming stack to be configured.
reactor.core.publisher.Flux<String> chunks = chatClient.prompt()
        .user("Explain MessageWindowChatMemory.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();
```

A token stream can complete, error, or be canceled by the client. Do not manually append each chunk into `ChatMemory` as a separate `AssistantMessage`. When you need to ensure a turn is written exactly once, understand how your version's memory advisor handles stream completion, retries, and cancellation.

Never use a global `currentConversationId` variable to pass across parallel streams: subscription time and data-read time can differ, mixing IDs. Every stream must carry its own scope and have authorization enforced before starting.

## 12. Testing Memory Partitioning Without Calling a Model

Before testing `ChatClient` against a real provider, you can verify **repository partitioning by conversation ID** completely standalone:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(10)
        .build();

String a = "tenant-a:user-1:thread-1";
String b = "tenant-a:user-2:thread-1";

memory.add(a, List.of(
        new UserMessage("I am learning about ChatClient."),
        new AssistantMessage("We will explore Advisors.")));

memory.add(b, List.of(
        new UserMessage("I am learning about Spring Data."),
        new AssistantMessage("We will explore Repository.")));

List<Message> historyA = memory.get(a);
List<Message> historyB = memory.get(b);

// A only has A's two messages; B only has B's two messages.
System.out.println(historyA.get(0).getText()); // I am learning about ChatClient.
System.out.println(historyB.get(0).getText()); // I am learning about Spring Data.
```

This directly tests `ChatMemory` and the repository: it **does not yet verify `ChatClient`'s `.advisors(a -> a.param(...))` path**. For integration tests, invoke through `ChatClient` with an appropriate fake/stub model or test provider, then inspect repository contents for A and B.

### Recommended Integration Test Matrix

| Test | How to Run | What to Confirm |
| --- | --- | --- |
| Mandatory ID | Call `ChatClient` with memory advisor but omit `CONVERSATION_ID` | Throws `IllegalArgumentException` before saving memory |
| Same ID, two turns | Call twice with ID A | Memory A holds two turns within window limit |
| Two IDs, one client | A and B alternate calls on shared `ChatClient` | Memories A and B remain independent |
| Two threads of one user | IDs A1 and A2 | Each thread has its own state |
| Changing `.user(...)` | Keep same ID, change question | New messages recorded under the right ID |
| Template parameter | Builder has `{language}`, each request gives valid language | System prompt renders properly without affecting conversation ID |
| Per-request model option | Change temperature in one request | Model gets expected config; other requests keep baseline |
| Thread read permission | User B submits A's thread ID | Access policy blocks before memory retrieval |
| Concurrent requests | Same ID, two concurrent requests | No lost update after applying synchronization controls |
| Shared ChatClient, multi-instance | Two instances share JDBC/NoSQL repo | Same ID reads right context after restart |
| With Vector Store | Two tenants have distinct vector metadata | Retrieval never returns another tenant's data |
| Stream cancellation | Cancel stream while model is responding | No incomplete message written or duplicate beyond policy |

**Suggested missing-ID error test with JUnit 5** (in a test with a `chatClient` configured with memory advisor and a stub model):

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

assertThrows(IllegalArgumentException.class, () ->
        chatClient.prompt()
                .user("Which section am I studying?")
                .call()
                .content());
```

This assertion tests the **mandatory ID** contract on Spring AI 2.0.x. Tests against real models can incur cost, so prefer fake/stub models and assert against the repository/Advisor context; LLM outputs are probabilistic and should not be used verbatim as the sole assertion.

## 13. Consistency, Security, and Cost When Sharing ChatClient

### 13.1. Data Separation Is the Application's Responsibility

`ChatMemory.CONVERSATION_ID` is merely a lookup key. Spring AI does not know whether that ID belongs to the right user. Therefore:

- Authenticate the principal and verify thread ownership in the service **before calling `ChatClient`**.
- Use distinct IDs per tenant/user/thread; IDs are generated and controlled on the backend.
- Enforce authorization when viewing, exporting, or deleting memory; never let clients freely call `findConversationIds()`.
- Avoid placing raw PII in IDs, logs, or tracing whenever possible; encrypt and enforce retention on the store.
- When using a vector store, apply tenant and conversation filters as appropriate, checking both retrieval results and deletion targets.

### 13.2. Concurrent Access to the Same Conversation

Reusing `ChatClient` does not mean repository operations are serialized. Two requests with the same ID can read the same old snapshot, call the model independently, and then update memory:

```text
A: get(id) -> old history -> call model -> saveAll(id, history + A)
B: get(id) -> old history -> call model -> saveAll(id, history + B)
                                      => turn A or B may be lost
```

With `MessageWindowChatMemory`, adding messages and trimming the window is a read–modify–write cycle. If your application requires strict conversation ordering, add per-conversation-ID serialization, optimistic locking/transactions, or a suitable coordination mechanism. An in-JVM `synchronized` lock is insufficient when running multiple instances.

### 13.3. Cost and Context Limits

Default model options, Advisor count, prompt length, and per-request overrides all affect cost. A `MessageWindowChatMemory` with `maxMessages=12` does not mean using at most 12 tokens. Long messages, tool definitions, and `VectorStore` chunks can still make a request very large.

Measure **model calls**, input/output tokens, message counts in memory, retrieval length, model/DB latency, and cost per tenant. Restrict arbitrary model/temperature/token-limit selection from untrusted clients; enforce quotas/caps on the server. Logging Advisors should likewise not dump full conversation history to observability systems.

## 14. Common Errors and Fixes

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| `IllegalArgumentException` calling memory Advisor | Omitted `ChatMemory.CONVERSATION_ID` or null ID | Pass ID from backend on **every** request |
| Two learners see each other's history | Used `"default"` or shared ID in builder config | Separate IDs by tenant/user/thread; verify ownership |
| Previous question forgotten | Created a fresh `ChatMemory`/in-memory repo per request or changed ID | Create shared memory bean and keep same ID per thread |
| Changed ID yet memory did not separate | Effective ID sent to advisor unchanged due to mutable field | Keep ID in request-local variable; inspect context and repo keys |
| Builder reports `conversationId(...)` does not exist | Copied example from older Spring AI | Drop legacy API; pass `.advisors(a -> a.param(...))` |
| Added ID in user prompt yet still fails | Confused prompt text with Advisor context | Use `AdvisorSpec.param` |
| Changed `.system(s -> s.param(...))` yet memory ignores ID | Confused template parameter with conversation ID | Distinguish the two `param` mechanisms |
| Double writes for one turn | Advisor already saved while service also calls `memory.add` | Pick a single place managing memory writes |
| Other requests affected by config | Shared mutable request spec/builder or current ID field | Build a fresh request via `chatClient.prompt()` |
| History lost after restart | Using `InMemoryChatMemoryRepository` | Use an appropriate persistent store and test restarts |
| Vector Store retrieval leaks another tenant's data | Missing filter/permission check | Apply per-user/tenant filters and test |
| Unexpected cost spike | Injecting large history/retrieval into prompt or uncapped model options | Enforce quotas, token budgets, Advisors, and logging limits |

## 15. Version Notes and References

This material uses **Spring AI 2.0.x** to practice `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor`. Starting in Spring AI **2.1.0**, these traditional memory APIs are marked **deprecated**, scheduled for removal in **3.0.0**; new applications on 2.1.x should study `SessionMemoryAdvisor`, `SessionTurnAdvisor`, and the corresponding session service.

The concept of shared defaults versus per-request data still applies: a client has defaults, while **session/conversation identity and the current request must be specified per call**. The specific key names and Advisors in Session Memory differ from the legacy API; do not migrate by merely renaming classes while ignoring the migration guide.

Official sources:

- [Spring AI 2.0 — ChatClient API, defaults, prompt options, and AdvisorSpec](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Chat Memory, mandatory conversation ID](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — Advisors API and default registration](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0 — Upgrade Notes, removing DEFAULT_CONVERSATION_ID and builder.conversationId](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.0.1 Javadoc — DefaultChatClientBuilder](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/DefaultChatClientBuilder.html)
- [Spring AI — Session Memory, ChatClient Integration in the new branch](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI — Current Chat Memory API and deprecation notice](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)

## 16. Applied Exercise

**Scenario:** A Java learning platform has three learners. Learner A opens two threads about ChatClient and Vector Store; Learner B opens one thread about JDBC. Everyone shares a single `ChatClient` with `MessageChatMemoryAdvisor` and `MessageWindowChatMemory`.

1. Create a `ChatMemory` bean with `maxMessages(8)` and a `ChatClient` bean with `defaultSystem(...)` and `defaultAdvisors(...)`. Explain why conversation ID is not placed in the bean.
2. Design three distinct memory keys for A/thread-1, A/thread-2, and B/thread-1. Explain the origin of tenant/user/thread IDs and the ownership verification step.
3. Send two turns to A/thread-1, one turn to A/thread-2, and one turn to B/thread-1. Record `chatMemory.get(id)` contents for each key to verify no history mixing.
4. Execute a call without `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, ...))`. Predict the exception on the 2.0.x branch.
5. Create a `defaultSystem` containing the `{language}` placeholder; pass `"English"` into `.system(s -> s.param(...))`, then explain the difference from `.advisors(a -> a.param(...))`.
6. Set a default model option and override the value in an authorized request. Verify the actual value sent to the model and how to ensure other requests stay unaffected.
7. Run two concurrent requests on the same thread; describe the lost-update scenario and the mechanism you would pick to control ordering.
8. Add `VectorStoreChatMemoryAdvisor` or `QuestionAnswerAdvisor`. Propose a tenant filtering mechanism and token budget covering memory plus retrieved documents.

**Success criteria:** accurately distinguish **ChatClient defaults**, **per-request parameters**, and **repository state**; pass a distinct conversation ID on every turn; never use a shared ID; distinguish template `param` from Advisor `param`; protect access, cost, and data in a multi-user environment.
