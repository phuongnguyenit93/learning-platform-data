# ChatMemory.CONVERSATION_ID and Advisor Context Parameters in Spring AI

## 1. Why Must a Question Carry a Conversation Identifier?

A language model does not automatically know which conversation the current request belongs to. If an application serves a chatbot to multiple users, the question “So what about the second approach?” only makes sense when the application reads the exact messages exchanged between the user and the assistant in **that specific conversation**. In Spring AI, the `conversationId` value typically acts as the key for `ChatMemory` to look up and update history.

Example:

```text
Conversation A
User:      I am looking for a way to store history with JDBC.
Assistant: You can use an appropriate ChatMemoryRepository.
User:      So which table does it store data in?

Conversation B
User:      I am using Vector Store to retrieve documents.
Assistant: Make sure to set a data-scope filter when searching.
User:      So which table does it store data in?
```

The final two questions are textually identical yet refer to two different topics. If the application retrieves history with the wrong key, the model can answer off-topic or accidentally disclose another user's content.

In the **SPRING_AI_MEMORY_ADVISORS** module, under the **Memory API** chapter, we learn how to use `ChatMemory`, `ChatMemoryRepository`, and Memory Advisors with `ChatClient` to manage history, constrain the context window, extend long-term retrieval with a Vector Store, and control privacy, cost, and consistency. The specific focus of this lesson is **`ChatMemory.CONVERSATION_ID` and how to pass context parameters to Advisors per call**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `conversationId`, Advisor parameters, prompt content, and data stored in a repository.
2. Explain why to use the `ChatMemory.CONVERSATION_ID` constant instead of hardcoding key names in multiple places.
3. Pass `conversationId` on each `ChatClient` request via `.advisors(spec -> spec.param(...))`.
4. Understand the Memory Advisor flow that uses this key to read history, assemble the prompt, invoke the model, and store the interaction turn.
5. Structure conversation identifiers safely for multiple users, multiple tenants, and concurrent requests.
6. Diagnose cases of “amnesia”, mixed conversations, duplicate history writes, or exceeding token limits.

## 2. Three Concepts to Separate from the Start

| Concept | Where It Is Used | Function | Sent to the Model by Default? |
| --- | --- | --- | --- |
| `conversationId` | Application and `ChatMemory` | Identifies an exchange thread for reading/writing history | No. It is a memory routing key; it only appears in the prompt if the application explicitly puts it there. |
| `ChatMemory.CONVERSATION_ID` | Spring AI API | Standard key constant for a Memory Advisor to locate the `conversationId` value in context parameters | The constant itself is not prompt content. |
| **Advisor parameter/context** | `ChatClient` and Advisor pipeline | Carries per-call metadata, such as the conversation ID | Not by default. The Advisor decides how to use it. |
| `UserMessage` / `SystemMessage` | Prompt sent to the model | Conveys the question and required instructions | Yes, when they are part of the constructed prompt. |
| `ChatMemoryRepository` | Storage layer | Saves and retrieves messages by key | No; only messages selected and added to the prompt reach the model. |

Specifically, the call:

```java
.advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID,
        conversationId
))
```

means **“provide this value to the Advisors for the current call”**. It is **not** equivalent to:

```java
.user("conversationId=" + conversationId + "; " + question)
```

In the second example, `conversationId` is merely a substring inside the user's utterance. A Memory Advisor should not rely on that string to locate the conversation store, and embedding the ID in text sent to the model also increases the risk of leaking internal metadata.

## 3. What Is the ChatMemory.CONVERSATION_ID Constant?

In the Spring AI API, `ChatMemory.CONVERSATION_ID` is the key used to pass the conversation identifier to memory-handling components. The standard usage is associating this constant with a concrete string value through `ChatClient`.

```java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "conversation-7f42";

String answer = chatClient.prompt()
        .user("Repeat the topic I just asked about.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
```

### Distinguishing Key Name and Key Value

- `ChatMemory.CONVERSATION_ID`: the parameter name that Memory Advisors know to read. Using the constant avoids typos and reduces reliance on scattered string literals.
- `conversationId`: the concrete value determined by the application for each conversation, such as `conversation-7f42`.
- `ChatMemory`: the component that uses that ID to look up messages, logically equivalent to `chatMemory.get(conversationId)`.
- `ChatMemoryRepository`: how data is actually persisted and read behind `ChatMemory`.

Conceptual diagram:

```text
ChatMemory.CONVERSATION_ID  ->  "conversation-7f42"
        ^                             ^
   parameter name                   value
        \_____________________________/
                        |
              Advisor parameters
                        |
                 Memory Advisor
                        |
               ChatMemory.get(id)
                        |
            ChatMemoryRepository
```

Do not equate `conversationId` with a user's ID. One user can open multiple conversations; using only `userId` as the key would mix all of that user's unrelated topics into the same history.

## 4. Where Are Advisor Context Parameters Passed?

A `ChatClient` call carries at least two groups of information:

1. **Business content sent to the model**: system instructions, the current question, and selected reference data.
2. **Application control metadata**: conversation identifier, parameters needed by Advisors, instrumentation metadata, or retrieval policies.

The `.advisors(...)` API lets you configure parameters on a **single call**. In the example below, `ChatMemory.CONVERSATION_ID` will be used by the Memory Advisor as the key to read/write history:

```java
String answer = chatClient.prompt()
        .user("Explain MessageWindowChatMemory.")
        .advisors(advisor -> advisor.param(
                ChatMemory.CONVERSATION_ID,
                "thread-001"
        ))
        .call()
        .content();
```

Other Advisors can read their own supported parameters. For example, a custom application Advisor might use `app.traceId` to correlate logs or `app.knowledgeScope` to determine the document retrieval scope:

```java
String answer = chatClient.prompt()
        .user("Summarize documents related to ChatMemory.")
        .advisors(spec -> spec
                .param(ChatMemory.CONVERSATION_ID, conversationId)
                .param("app.traceId", traceId)
                .param("app.knowledgeScope", knowledgeScope))
        .call()
        .content();
```

**Note:** `app.traceId` and `app.knowledgeScope` above are **application-defined names**, not default parameters understood by every Spring AI Advisor. They only take effect when your application has an Advisor or handler configured to read them. Placing a parameter into context **does not automatically enable a feature** or turn the parameter into data persisted in `ChatMemory`.

### Parameter Scope Is Per-Call

A single `ChatClient` can be shared across many requests, but each request must supply the right ID:

```java
String reply(String conversationId, String question) {
    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID,
                    conversationId
            ))
            .call()
            .content();
}
```

Never take request A's ID and hardcode it into the shared client configuration used by all users. `ChatClient` is reused, whereas **conversation ID is per-request data**.

## 5. What Does the Memory Advisor Do with the Parameter?

With a Memory Advisor supporting `ChatMemory`, the typical logical flow is:

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant S as Service/API
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as ChatModel
    U->>S: Send question and threadId
    S->>S: Authenticate and check access permission
    S->>C: .user(question) + param(CONVERSATION_ID, id)
    C->>A: Pass request and Advisor context
    A->>A: Extract conversationId from context
    A->>M: get(conversationId)
    M->>R: Read conversation history
    R-->>M: Stored messages
    M-->>A: History per window policy
    A->>L: Prompt with history and new question
    L-->>A: Model response
    A->>M: Update messages to save
    M->>R: Persist memory state
    A-->>C: Result
    C-->>S: Response content
    S-->>U: Answer
```

The diagram shows the **logical relationships**. The exact ordering of adding the input message, writing the response, handling errors, and streaming can differ across Advisors or Spring AI versions. Inspect the implementation if your application requires transactional guarantees or capturing intermediate states.

### Key Points

- The Advisor receives `conversationId` via the **call's context**.
- `ChatMemory` uses that ID to read/write messages for a single conversation.
- The Advisor selects history and assembles it into the prompt; the model only sees the context sent to it.
- `ChatMemoryRepository` handles storage according to the configured implementation.
- Using the same ID on the next turn continues the conversation; a different ID reads a different history.
- The `ChatMemory.CONVERSATION_ID` constant **does not perform authentication/authorization** and **does not choose the repository type**.

## 6. Complete Example: ChatClient, ChatMemory, and MessageChatMemoryAdvisor

This snippet follows the **Spring AI 1.x** API family. It assumes appropriate dependencies are present and Spring Boot provides `ChatClient.Builder` via model configuration.

### 6.1. Configuring Repository, Memory, and Advisor

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatMemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("""
                        You are a Spring AI instructional assistant.
                        Explain in English, and avoid guessing when data is missing.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

Explanation:

- `InMemoryChatMemoryRepository` is suitable for single-process practice; data does not survive process termination and is not automatically shared across instances.
- `MessageWindowChatMemory` manages the conversation window; `maxMessages(12)` limits by message count, **not exchange turns or tokens**.
- `MessageChatMemoryAdvisor` attaches to `ChatClient` and adds history as role-typed messages.
- `defaultSystem(...)` sets the system instruction; do not equate this default instruction with a message persisted in the repository.
- This is the memory configuration, yet the **specific ID** must still be supplied on each call.

### 6.2. Service Passing conversationId in the Right Place

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LearningAssistantService {

    private final ChatClient chatClient;

    public LearningAssistantService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    // Only call after the business layer has verified access to conversationId.
    public String reply(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("conversationId is required");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("question is required");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }
}
```

The `null` or blank check only catches missing input. **It does not verify conversation ownership.** In real applications, the API/service layer must verify identity and permission for the ID before invoking this method.

### 6.3. Testing with Two Conversations

```java
service.reply("thread-A", "I want to store learning-advisor chatbot history.");
service.reply("thread-A", "So which ChatMemoryRepository should I choose?");

service.reply("thread-B", "So which ChatMemoryRepository should I choose?");
```

On the second turn of `thread-A`, the Advisor can fetch `thread-A` history and help the model understand the “learning-advisor chatbot” context. `thread-B` has a different ID, so it uses B's own history. If B has no prior context, the model may ask for clarification instead of inventing A's requirements.

## 7. Tracking a conversationId Across Multiple Turns

Assume an initially empty repository and a sufficiently large window. The following table describes expected outcomes in a normal successful call flow:

| Turn | `CONVERSATION_ID` Value | History Read by Advisor | New Content | Memory After Turn |
| --- | --- | --- | --- | --- |
| A1 | `thread-A` | Empty | User A1, Assistant A1 | A1 |
| A2 | `thread-A` | A1 | User A2, Assistant A2 | A1 + A2, if still in window |
| B1 | `thread-B` | Empty | User B1, Assistant B1 | B1, belonging only to B |
| A3 | `thread-A` | A1 + A2 (if retained) | User A3, Assistant A3 | A1 + A2 + A3 per window policy |

Note that “A1” in the table represents **a turn's message pair**, not a single message.

### Using ChatMemory to Inspect During Development

`ChatMemory` exposes ID-level operations. For example:

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import java.util.List;

class MemoryInspector {
    private final ChatMemory memory;

    MemoryInspector(ChatMemory memory) {
        this.memory = memory;
    }

    int countMessages(String conversationId) {
        List<Message> messages = memory.get(conversationId);
        return messages.size();
    }

    void clearConversation(String conversationId) {
        memory.clear(conversationId);
    }
}
```

In a practice environment, `memory.get(conversationId)` helps confirm whether messages were saved. However:

- Do not expose an API reading full history to clients without authorization checks.
- Do not log verbatim sensitive content just for debugging; log message counts, timestamps, and safely sanitized correlation IDs.
- `clear(id)` mutates data; only invoke it when the user has deletion permission or retention workflows allow it. If the system also maintains separate summaries or vector memories, handle deletion there according to policy.
- Do not call `memory.add(...)` manually for the same turn when an Advisor already manages writes, unless you have an explicit design preventing duplicate writes.

## 8. Choosing conversationId with Proper User and Tenant Scope

In real applications, an ID may arrive via URL or request body:

```http
POST /api/conversations/cc31f218/messages
Content-Type: application/json
Authorization: Bearer <access-token>

{"question":"Please repeat the previous answer for me."}
```

**A conversation ID does not verify access permission.** The backend must validate the token/session and verify conversation ownership before using the ID to read history.

One way to structure this:

1. Backend authenticates the caller and resolves a trusted `userId` / `tenantId`.
2. Backend checks that `threadId` exists and the caller is permitted to read/write it.
3. Backend maps it to a unique internal memory key; for multi-tenant apps, a composite key or namespace ensures zero collisions.
4. Backend passes the internal key via `ChatMemory.CONVERSATION_ID`.
5. The Advisor reads/writes data strictly within the approved scope.

Example of a business class with a dedicated authorization step:

```java
// Business pseudocode: conversationAccess and memoryKeyFactory are
// application-implemented components, not Spring AI APIs.
String reply(AuthenticatedUser currentUser,
             String threadId,
             String question) {

    conversationAccess.assertCanUse(currentUser, threadId);
    String memoryId = memoryKeyFactory.forThread(
            currentUser.tenantId(),
            threadId
    );

    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID,
                    memoryId
            ))
            .call()
            .content();
}
```

This snippet illustrates **where authorization checks belong**; it cannot run standalone without implementing your application components. Do not assume an internal “namespaced” key alone is sufficient security: all read/write/delete paths, including Vector Store retrieval, must still obey access-control policies.

### How Do User ID, Session ID, and Conversation ID Differ?

| ID Type | Typically Identifies | Should It Be Used Directly as `conversationId`? |
| --- | --- | --- |
| `userId` | A user | Not when a user has multiple separate conversations. |
| `tenantId` | An organization / enterprise customer | Insufficient; all members of the tenant would share mixed history. |
| Login `sessionId` | An authentication session | Only suitable if business rules strictly want per-session memory and session-rotation rules are handled. |
| `threadId` / `conversationId` | A conversation thread | Suitable if unique, ownership-verified, and stably mapped. |
| `requestId` | A single specific request | Unsuitable for continuing a conversation if generated per turn. Use for tracing/idempotency. |

Guessable IDs do not necessarily leak data when authorization is enforced properly; nevertheless, use unpredictable IDs and **especially** enforce server-side authorization. Avoid placing raw emails, phone numbers, or sensitive information inside IDs whenever possible.

## 9. Advisor Parameters Are Neither Semantic Memory Nor Global Variables

Three metadata layers are easy to confuse:

- **Per-call Advisor parameters:** data accompanying one `ChatClient` call; e.g., `ChatMemory.CONVERSATION_ID`.
- **Persistent ChatMemory data:** messages per conversation, stored by the repository per policy.
- **Semantic memory in a Vector Store:** embedded snippets retrieved by meaning, usually carrying source, timestamp, tenant, and access-control metadata.

When you want to use the same conversation key for semantic retrieval, the application can supply the ID/scope to a custom Advisor or retrieval pipeline. However, passing `ChatMemory.CONVERSATION_ID` to `ChatClient` **does not automatically make a Vector Store save, read, or filter data by that ID**. That behavior must be explicitly designed and configured.

Example combined logic:

```mermaid
flowchart LR
    U[Authenticated request] --> V[Check permissions and map conversationId]
    V --> C[ChatClient: Advisor context]
    C --> M[Memory Advisor: ChatMemory by conversationId]
    C --> R[Separate Retrieval Advisor: scoped Vector Store]
    M --> P[Assemble appropriate context]
    R --> P
    P --> L[ChatModel]
    L --> O[Assistant response]
    O --> S[Memory Advisor saves messages by conversationId]
```

Summaries and vector search results are **reference data**. They do not automatically become system instructions or guaranteed facts. If multiple sources conflict, prioritize fresh, authoritative, and permitted facts.

## 10. Effect of the Message Window on ID-Scoped Data

`MessageWindowChatMemory` limits how many messages are retained per conversation according to its configuration. With `maxMessages(12)`, each turn typically has one `UserMessage` and one `AssistantMessage`, though other message types can exist; thus **12 messages does not strictly equal 6 turns or a fixed token budget**.

```text
conversationId = "thread-A"

Previously had: [U1, A1, U2, A2, U3, A3, U4, A4, U5, A5, ...]
Currently retained in memory: remaining messages per window policy
Prompt sent to model: only the messages selected/assembled by the Advisor
```

When a user asks about a decision from much earlier, the model may not see that detail because the message was evicted from the window. This is a **memory policy limit**, not necessarily an incorrect `CONVERSATION_ID`.

To tune this:

- Measure actual token counts for the question, system instructions, history, and retrieved documents.
- Choose a sensible message window; leave output headroom and overhead for tools/multimodal content if used.
- Consider summarization or long-term Vector Store retrieval with retention/deletion rules and authorization filters.
- Check repository behavior: data trimmed from active memory may no longer exist in a windowed strategy's store; do not assume an infinite history exists to recover from.
- Never treat changing `conversationId` as a way to “resize the window”; changing the ID normally means switching to **a different conversation**.

## 11. Common Mistakes When Passing Advisor Parameters

### 11.1. Passing the Wrong Key Name

```java
// Wrong if the Memory Advisor does not recognize your custom key name "conversationId":
.advisors(a -> a.param("conversationId", conversationId))
```

If an Advisor expects `ChatMemory.CONVERSATION_ID`, an arbitrary string may go unrecognized. Depending on the implementation, this causes an error, uses a fallback, or fails to load the right history.

**Write instead:**

```java
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
```

For application-specific parameter keys, define constants and keep providers and consuming Advisors consistent; do not assume Spring AI automatically understands custom keys.

### 11.2. Sharing One ID Across All Requests

```java
// Do not use in a multi-conversation system:
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, "default"))
```

If multiple users or topics share one key, their history lands in the same memory space. This can leak data or produce off-context answers.

The right approach is passing the ID of **an authorized conversation**, not choosing a hardcoded application-wide default value.

### 11.3. Omitting the ID on the Next Turn

If turn one uses `thread-A` but turn two accidentally uses `thread-B` or omits the ID, history will not continue. When the prior turn is missing, inspect each request's ID before concluding the model “forgot”.

Some Advisor configurations may fall back to a default ID if no parameter is supplied. Never build conversation isolation relying on that fallback assumption: **always pass the ID explicitly** and verify actual behavior in your running version.

### 11.4. Putting the ID in UserMessage Instead of Advisor Context

```java
// Putting the ID in the prompt is not how you configure memory:
.user("thread-A: " + question)
```

The model might read the text `thread-A`, but the memory API has no obligation to parse history from that string. The proper mechanism is `.advisors(spec -> spec.param(...))`.

### 11.5. Forgetting to Attach the Memory Advisor

You may pass the parameter properly while `ChatClient` lacks `MessageChatMemoryAdvisor` or an equivalent Advisor. In that case, the parameter does not automatically trigger memory reads/writes.

```java
// Passing param alone does not turn ChatClient into a memory-enabled system:
chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call();
```

Verify `.defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())` or the appropriate Advisor registration.

### 11.6. Duplicate Writes When the Advisor Already Saves Memory

If you call `chatMemory.add(conversationId, ...)` before/after `chatClient.prompt()` while the Memory Advisor also records the same messages, history can contain repeated turns. Designate **one component responsible for writes** and only add extra calls when backed by an explicit data design.

### 11.7. Confusing Request ID with Conversation ID

`requestId` is used for observability and retry deduplication; generating a new value per request as `conversationId` causes the system to always read an empty history. Conversely, reusing a fixed `conversationId` as a `requestId` fails to distinguish individual calls for idempotency.

### 11.8. Sending a Syntactically Valid ID Without Authorization

Any string can be well-formed yet still belong to someone else's conversation. Prevent IDOR with server-side authorization; verify tenant and owner before invoking Advisors. Do not treat UUID randomness or hiding IDs in metadata as complete access control.

## 12. Handling Concurrency, Errors, and Retries

Many consistency issues stem not from the `CONVERSATION_ID` key name, but from execution ordering.

### 12.1. Two Requests with the Same conversationId

Suppose A1 and A2 arrive nearly simultaneously:

```text
A1: get(thread-1) -> history H
A2: get(thread-1) -> history H
A1: model -> response-1
A2: model -> response-2
A2: saves first
A1: saves second
```

A2 may answer without having seen A1's question. Depending on how the repository saves data, the final ordering can also diverge from expectations. Simply sharing `conversationId` **does not automatically create a transaction spanning read → model call → write**.

For workflows requiring strict ordering, consider:

- A per-conversation queue or lock to serialize turns.
- Versions/checkpoints to detect requests based on stale history.
- Retry or conflict-resolution mechanisms suited to the business logic.
- Recording turn IDs and response status separately from transcript data when auditing is needed.

### 12.2. Model or Memory Write Errors

During a request, repository reads, provider timeouts, response saves, or stream interruptions can occur. Whether user input was already written, whether `AssistantMessage` is saved, and when writes occur depend on the Advisor/version and error handling.

Do not assume an unsuccessful call always leaves **zero changes** in the memory store. When strong guarantees are required, test and design turn states—such as `RECEIVED`, `GENERATING`, `COMPLETED`, `FAILED`—at the business layer; this is an illustrative model, not default Spring AI states.

### 12.3. Retries Causing Duplicates

If a client retries after a timeout, the same question may be written multiple times to one conversation. `ChatMemory.CONVERSATION_ID` only selects the right conversation; to distinguish two attempts of the same request, use a `requestId` or idempotency key checked at the business layer.

### 12.4. Streaming

When `ChatClient` returns a stream, tokens may reach the client before completion. Whether the Memory Advisor records the complete response, a partial response, or nothing after stream cancellation depends on concrete implementation behavior. Design observability and tests specifically for successful streams, client-canceled streams, and provider errors.

## 13. Cost, Security, and Data Protection

`conversationId` defines the queried data scope, so it directly affects privacy and cost:

| Concern | Risk | Recommended Control |
| --- | --- | --- |
| Wrong conversation | Another user's history injected into the prompt | Authenticate/authorize before calling, partition tenants, and check ownership. |
| Shared default ID | Mixing context across multiple requests | Always supply an explicit per-conversation ID. |
| Storing sensitive data | Tokens, personal info, or internal content retained too long | Filter data, enforce retention controls, read/delete permissions, and encrypt where appropriate. |
| Long history | High token usage, increased latency and cost | Message windows, token budgeting, summarization/selective retrieval. |
| Overly broad Vector Store retrieval | Cross-tenant/cross-conversation data may be surfaced | Apply metadata filters or equivalent authorization controls during retrieval. |
| Logging full Advisor context | Exposing internal IDs or control metadata | Log minimal metadata, mask/hash IDs as appropriate, never log secrets. |
| Multiple concurrent requests for the same ID | Out-of-order history | Serialize ordering, detect conflicts, and handle retries. |

Note that `conversationId` is not a secret or password; it is an internal data key. While internal keys should not be exposed unnecessarily, **data protection must rely on authentication and authorization**, not on keeping constant names or ID values secret.

When data must be deleted, clearing `ChatMemory` by ID does not necessarily delete summaries, backups, or Vector Store embeddings. Deletion policies must cover every place data is copied or indexed per system requirements.

## 14. Checklist for Debugging “The Assistant Forgot the Conversation”

When users report “the assistant forgot what I just said”, walk through diagnostic questions in exact data-flow order:

| Diagnostic Question | Expected Observation | Hint When Wrong |
| --- | --- | --- |
| Did the request specify the right `conversationId`? | Explicit and consistent ID across turns | New ID generated every turn, wrong request ID used, fallback, or mismatched namespace. |
| Was permission for that ID verified? | User/tenant accesses only authorized conversations | Authorization bug, mixed data, or leaked ID. |
| Does `ChatClient` have a Memory Advisor? | Advisor attached to the active client | Request ran through a client without memory. |
| Is the param key `ChatMemory.CONVERSATION_ID`? | Memory Advisor receives the expected value | Custom hardcoded key or omitted param. |
| What does `ChatMemory.get(id)` return? | Expected messages still in memory | Repository failure, wrong ID, restart, or window eviction. |
| What does the final context sent to the model contain? | Only the right conversation's history and current question | Another Advisor altered the prompt, duplicate assembly, or wrong messages selected. |
| Was the assistant response saved successfully? | Next turn has the matching message pair | Write failure, timeout, canceled stream, or retry. |
| Is the token budget sufficient? | Prompt not mis-truncated or exceeding context | Overly long messages; reduce or summarize context. |

For safe debugging, record request correlation IDs, read/write message counts, Advisor type, error codes, and latency. Never enable full prompt/response logging containing personal data in production just to troubleshoot.

## 15. Practice Lab: Controlling Context Across Three Conversations

Use the configuration from section 6 and run these steps with a learning-oriented repository.

### Step 1. First Turn of Conversation A

```java
service.reply("demo-A", "I am studying JDBC-backed ChatMemoryRepository.");
```

Expectation: no history exists for A before the call; after a successful turn, memory holds the appropriate messages for A.

### Step 2. Follow-Up Turn with the Same ID

```java
service.reply("demo-A", "So will this approach work after a restart?");
```

Expectation: the answer builds on the “JDBC repository” context if history was saved and injected into the prompt. Actual wording depends on the model, but the ID must route to the right memory.

### Step 3. Same Question, Different ID

```java
service.reply("demo-B", "So will this approach work after a restart?");
```

Expectation: does not fetch A's history. The model may ask what “this approach” refers to since B has no prior context.

### Step 4. Test Stopping and Restarting

With `InMemoryChatMemoryRepository`, restart the process and call `demo-A`. Previous history does not survive restarts. To achieve durable persistence, you need a `ChatMemoryRepository` suited to your deployment environment; changing the identifier alone will not solve this.

### Step 5. Inspect the Window

Send enough additional turns to `demo-A` to exceed `maxMessages(12)`. Use `memory.get("demo-A")` in internal test code to inspect remaining messages. Verify that history trimming is policy behavior, not an ID-switching bug.

### Step 6. Test Authorization and Concurrent Calls

- Simulate a user who does not own `demo-A` attempting to send that ID: the backend must reject it before any Advisor runs.
- Send two concurrent questions to `demo-A`: observe response ordering and actual history; decide if serialization is required.
- Retry a question with the same request ID: determine whether the system prevents duplicate writes if required by business rules.
- If a Vector Store is configured, test a semantic query with a different tenant metadata filter to verify data isolation.

### Self-Assessment Questions

1. Why is `ChatMemory.CONVERSATION_ID` safer for API consistency than writing raw key strings in multiple places?
2. How does `.advisors(a -> a.param(...))` differ from `.user("conversationId=...")`?
3. Does one `ChatClient` shared across 1,000 users require 1,000 separate `ChatClient` instances? What must differ on each call?
4. When `ChatMemory.get(id)` returns empty, what causes exist besides passing the wrong ID?
5. Does passing `ChatMemory.CONVERSATION_ID` alone enable semantic memory on a Vector Store?
6. Why can `conversationId` never replace authentication and authorization?
7. Why can two concurrent requests using the same ID still produce out-of-order history?
8. Which data locations must a system inspect when a user requests complete memory deletion?

## 16. Principles to Remember

In Spring AI, **`ChatMemory.CONVERSATION_ID` is the parameter key for passing the conversation identifier to Memory Advisors within the context of each `ChatClient` call**. The key's value determines which set of messages `ChatMemory` reads and writes, while `ChatMemoryRepository` determines physical storage.

Always pass the conversation ID explicitly, attach the right Memory Advisor, verify access permissions before calling, distinguish Advisor parameters from prompt content, and inspect history state before and after turns. As your application scales, manage windows and token budgets, prevent duplicate retries, coordinate concurrent requests on the same conversation, and keep privacy policies consistent across `ChatMemory`, summaries, and Vector Stores.
