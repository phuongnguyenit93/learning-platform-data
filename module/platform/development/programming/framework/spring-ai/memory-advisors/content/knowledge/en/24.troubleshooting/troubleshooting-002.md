# Missing conversationId or Using the Wrong Context Parameter Key

> **Chapter:** Troubleshooting  
> **Module:** `SPRING_AI_MEMORY_ADVISORS`  
> **Context:** Learning conversational context management in Spring AI using `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors; storing/retrieving messages, window limits, using `VectorStore` for semantic memory, and controlling privacy, cost, and consistency.  
> **Illustrated branch:** Spring AI **2.0.x**, Java **17+**. The Session Memory API from the 2.1.x branch has its own declarations and exceptions; see section 18.  
> **Key sign to remember:** with Spring AI 2.0.x `MessageChatMemoryAdvisor` or `VectorStoreChatMemoryAdvisor`, **every call** must pass `ChatMemory.CONVERSATION_ID` via `.advisors(a -> a.param(...))`; there is no safe default ID.

## 1. Symptoms: One Error With Multiple Causes

A Java tutor application has a `ChatClient` configured with `MessageChatMemoryAdvisor`. At runtime:

```java
String answer = chatClient.prompt()
        .user("Which topic am I studying?")
        .call()
        .content();
```

The call can throw `IllegalArgumentException` **before the model returns a result**, because the Memory Advisor needs to know which conversation's memory to read. In Spring AI 2.0.x, the `ChatMemory.CONVERSATION_ID` parameter is required and **there is no default conversation ID**.

However, in practice learners run into other manifestations too:

- No exception is thrown, yet the model **does not remember** the previous turn because the client changes the ID on every request.
- Memories of two learners **get mixed together** because they share a single ID such as `"default"`.
- The parameter appears to be passed, yet the Advisor still reports it missing because `"conversationId"` was used instead of the Spring AI constant.
- The `conversationId` variable was placed in `.system(...param(...))` or `.user(...param(...))`, so it never appears in the **Advisor context**.
- Older code fails to compile because `ChatMemory.DEFAULT_CONVERSATION_ID` or `MessageChatMemoryAdvisor.builder(...).conversationId(...)` no longer exists in newer versions.
- `MessageChatMemoryAdvisor` works, yet `VectorStoreChatMemoryAdvisor` fails to fetch memories because it uses the wrong ID or reads a different Vector Store/index.
- Streaming calls fail differently from `call()` because the code only attaches the parameter on one execution branch.

**Do not fix this by removing the Memory Advisor or setting one global ID for all users.** Identify the right storage layer, identity scheme, and conversation ownership.

### Expected Outcomes After This Lesson

1. Understand where `conversationId` is used and why it is indispensable.
2. Identify the **exact context key** in Spring AI 2.0.x.
3. Distinguish `AdvisorSpec.param`, `PromptSystemSpec.param`, `PromptUserSpec.param`, model options, and `ChatMemory.get`.
4. Fix broken code by symptom (compile errors, runtime errors, empty memory, mixed memory).
5. Attach the ID on **both call and stream**, without storing request IDs in a mutable singleton field.
6. Write unit/integration tests to ensure authorization, ordering, and conversation isolation.

## 2. Conversation ID Is a Memory Key, Not a Piece of the Prompt

LLMs generally have no persistent state across HTTP requests. When using Spring AI `ChatClient` with a memory Advisor:

1. The service obtains a **canonical conversation ID** after verifying the user's permission.
2. When the prompt runs, the Advisor reads the ID from the **Advisor context**.
3. `MessageChatMemoryAdvisor` uses the ID to fetch/write messages via `ChatMemory`.
4. `ChatMemoryRepository` stores snapshots under that same ID so subsequent turns read them back accurately.
5. `VectorStoreChatMemoryAdvisor` uses the ID to scope search and write semantic memories in the corresponding Vector Store.

```mermaid
sequenceDiagram
    actor User as Learner
    participant API as API/service
    participant Client as ChatClient
    participant Advisor as Memory Advisor
    participant Memory as ChatMemory/Repository
    participant Model as ChatModel
    User->>API: threadId + question
    API->>API: Authenticate + requireOwner(threadId)
    API->>Client: user(question) + advisors.param(CONVERSATION_ID, canonicalId)
    Client->>Advisor: ChatClientRequest.context()
    Advisor->>Memory: get(canonicalId)
    Memory-->>Advisor: messages of the right conversation
    Advisor->>Model: Prompt + memory
    Model-->>Advisor: Answer
    Advisor->>Memory: add(canonicalId, USER/ASSISTANT)
    Advisor-->>User: Response
```

**Rule:** each logical **thread** has one stable ID across turns, while distinct threads must have distinct IDs. A `requestId` used for retry deduplication is **not** a `conversationId`.

### 2.1. Distinguishing Easily Confused IDs

| Type | Lifecycle | Example | Pass as `ChatMemory.CONVERSATION_ID`? |
| --- | --- | --- | --- |
| `conversationId` | Multiple turns in one thread | `"conv-9f3..."` | **Yes** |
| `requestId` / `turnId` | One logical turn, kept across retries | `"req-b73..."` | **No**; separate key if needed |
| `attemptId` | One model/provider execution attempt | `"attempt-02"` | **No** |
| `threadId` from URL | External identifier, requires auth check | UUID in `/threads/{id}` | Only after backend maps to canonical ID |
| `userId` | One user, may have multiple threads | `"learner-42"` | Do not use userId alone if a user has multiple threads |
| `tenantId` | An organization/data space | `"school-7"` | No; only a partitioning/ACL component |

**Do not use the question as a key:** two people can ask the same question. **Do not generate a new ID on every question:** the model will always see a brand-new conversation. **Do not use a literal `"default"` for all learners:** risk of cross-user data access.

## 3. What Is the Right Key in Spring AI 2.0.x?

Official import:

```java
import org.springframework.ai.chat.memory.ChatMemory;
```

And use the constant:

```java
ChatMemory.CONVERSATION_ID
```

On the Spring AI 2.0.x branch, the string value of this constant is **`"chat_memory_conversation_id"`**. However, applications **should use the constant**, not hard-code the literal, to avoid typos and ease version upgrades.

Standard example:

```java
String conversationId = "conv-8a467"; // Illustrative ID only.

String content = chatClient.prompt()
        .user("What did I study previously?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Here:

- `.advisors(...)` configures the **AdvisorSpec for the current request**.
- `.param(String key, Object value)` places the value into the context map read by Advisors.
- `ChatMemory.CONVERSATION_ID` is the exact key recognized by memory Advisors.
- `conversationId` is the corresponding **value** and must be stable with clear ownership.

### 3.1. Right/Wrong Key Name Table

| Usage | Valid for 2.0.x memory Advisor? | Why? |
| --- | --- | --- |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` | **Correct** | Right key in the right context |
| `.advisors(a -> a.param("chat_memory_conversation_id", id))` | May work | Matches 2.0.x literal, but fragile/harder to migrate; use the constant |
| `.advisors(a -> a.param("conversationId", id))` | **Wrong** | Application-chosen key, not the memory key |
| `.advisors(a -> a.param("conversation_id", id))` | **Wrong** | Not the framework key |
| `.advisors(a -> a.param("threadId", id))` | **Wrong** | Advisor does not recognize this key |
| `.advisors(a -> a.param("CONVERSATION_ID", id))` | **Wrong** | Literal constant name, not the constant's value |
| `.advisors(a -> a.param("requestId", id))` | **Wrong for memory** | RequestId is a different concept |
| `.system(s -> s.param("conversationId", id))` | **Wrong for memory** | Only renders system prompt template variables |
| `.user(u -> u.param("conversationId", id))` | **Wrong for memory** | Only renders user prompt template variables |
| `.options(...)` | **Wrong for memory** | Model options are not Advisor context |

If a custom Advisor reads `"conversationId"`, it may work **on its own** but will not automatically supply the parameter to `MessageChatMemoryAdvisor`. Both components must agree on the context schema—never assume similar-looking keys are aliased by the framework.

### 3.2. Right Parameter Key, Wrong Value

Other cases to check:

```java
// Wrong: null -> memory advisor throws IllegalArgumentException.
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, null))

// Wrong design: changing ID every turn -> loses memory.
.advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, java.util.UUID.randomUUID().toString()))

// Wrong type: value must be a String, do not pass a raw UUID object.
.advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, java.util.UUID.randomUUID()))

// Security bug: shared literal across multiple users.
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, "default"))
```

`ChatMemory.CONVERSATION_ID` expects a **String conversation ID**. With a `UUID` object, some implementations can throw a cast error or report an invalid parameter; normalize it in the service beforehand. For empty/whitespace-only strings, do not rely on the memory Advisor for input validation instead of the API; use `String#isBlank()` and reject at the boundary.

## 4. Distinguishing Advisor Context, Prompt Templates, and Model Options

Spring AI has several methods named `param`, but they place data in **different places**.

| Layer | Method | Purpose | Supplies conversation ID to memory? |
| --- | --- | --- | --- |
| **Advisor context** | `.advisors(a -> a.param(key, value))` | Runtime parameters shared across Advisors | **Yes**, with the right key |
| **System prompt template** | `.system(s -> s.text(...).param(...))` | Substitutes `{...}` variables in system prompt | **No** |
| **User prompt template** | `.user(u -> u.text(...).param(...))` | Substitutes `{...}` variables in user prompt | **No** |
| **Model options** | `.options(...)` | Model, temperature, output limits... | **No** |
| **Direct memory API** | `chatMemory.add/get/clear(id)` | Manipulates memory store | Does not attach ID to `ChatClient.prompt()` |
| **Vector filter** | `SearchRequest.filterExpression(...)` | Scopes vector documents | Does not modify Advisor context |

A deceptive bug that looks like valid code:

```java
String answer = chatClient.prompt()
        .system(s -> s.text("You support thread {thread}.")
                .param("thread", conversationId))
        .user("What do you remember?")
        .call()
        .content();
```

The prompt contains the thread text, yet `MessageChatMemoryAdvisor` **still lacks the context key**. Fix by **keeping the prompt template if needed** and adding the Advisor parameter:

```java
String answer = chatClient.prompt()
        .system(s -> s.text("You support thread {thread}.")
                .param("thread", conversationId))
        .user("What do you remember?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

**Privacy recommendation:** there is no need to put the raw conversation ID into the prompt just so the model knows which thread it is in. Rendering IDs into system text usually wastes tokens, risks leaking metadata, and **does not enable memory**. Pass the ID into Advisor context only when the goal is selecting a conversation.

### 4.1. Why Adding Messages Manually Does Not Fix a Missing Param

```java
chatMemory.add(conversationId, new UserMessage("I am studying Spring AI"));

// Still fails if ChatClient has a memory advisor without the context param:
chatClient.prompt()
        .user("What am I studying?")
        .call()
        .content();
```

`chatMemory.add(id, ...)` writes data to memory. It **does not change the context** of a new `ChatClient.prompt()`. For the Advisor to read those written messages, you must still pass `ChatMemory.CONVERSATION_ID` on each call.

## 5. Fixing Basic ChatClient Configuration

Here is the baseline pattern with `MessageWindowChatMemory` and `MessageChatMemoryAdvisor`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .maxMessages(12)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

// This ID must be returned by the service after verifying ownership.
String conversationId = "conv-demo-001";

String answer = chatClient.prompt()
        .user("Explain ChatMemoryRepository.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`chatModel` in this example is an already configured bean/model authorized to call the provider. `"conv-demo-001"` is **for local demo only**; multi-user applications must use IDs verified by tenant, user, and thread.

**Two-layer configuration principle:**

- `.defaultAdvisors(...)` attaches the **Advisor implementation** to a reusable ChatClient.
- `.advisors(a -> a.param(...))` supplies **per-request values** when calling `prompt()`, without recreating memory or model.

Never put user A's conversation ID into the default configuration of a singleton ChatClient shared across all users, because user B's request could accidentally use that ID.

## 6. Fixing Issues with VectorStoreChatMemoryAdvisor

`VectorStoreChatMemoryAdvisor` uses `VectorStore` to retrieve memories semantically similar to the question. However, this Advisor **also requires a conversation ID** on every request in Spring AI 2.0.x.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.vectorstore.VectorStore;

ChatClient semanticClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                VectorStoreChatMemoryAdvisor.builder(memoryVectorStore)
                        .defaultTopK(6)
                        .build())
        .build();

String answer = semanticClient.prompt()
        .user("Which topic did I say I liked studying earlier?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

`memoryVectorStore` is a `VectorStore` configured for **semantic chat memory**, rather than assuming any vector database in the system holds chat memories. `canonicalConversationId` is authorization-checked by the service.

### 6.1. TOP_K Is Not CONVERSATION_ID

In Spring AI 2.0.x, `VectorStoreChatMemoryAdvisor.TOP_K` is a **separate key** controlling how many documents are retrieved, not the conversation ID:

```java
String answer = semanticClient.prompt()
        .user("Summarize what I studied.")
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, canonicalConversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 5))
        .call()
        .content();
```

Common mistakes:

```java
// Wrong: assigning the conversation ID to the TOP_K key.
.advisors(a -> a.param(
        VectorStoreChatMemoryAdvisor.TOP_K, canonicalConversationId))

// Wrong: passing TOP_K while omitting conversation ID.
.advisors(a -> a.param(VectorStoreChatMemoryAdvisor.TOP_K, 5))
```

`TOP_K` and `CONVERSATION_ID` serve two independent purposes. If only `TOP_K` is present, the Memory Advisor can still complain about a missing conversation ID. Passing a `String` to `TOP_K` can cause type or configuration errors during retrieval.

**Next diagnostic step:** if the keys are right yet semantic memory still returns no results, check the adapter/index, document `conversationId` metadata, embedding provider, search filters, `TOP_K`, and ingestion. **Do not drop the conversation filter or use a shared ID** just to make retrieval return more results.

### 6.2. Two Advisors Sharing an ID Without Sharing a Store

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(shortTermMemory).build(),
                VectorStoreChatMemoryAdvisor.builder(memoryVectorStore).build())
        .build();

String result = client.prompt()
        .user("What have I studied?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

The same `ChatMemory.CONVERSATION_ID` is passed via context to both Advisors, yet one reads a sequential snapshot from `ChatMemoryRepository` while the other retrieves semantically similar documents from `VectorStore`. The two stores can differ in retention, consistency, deletion behavior, and supported message types. **Do not assume finding vectors means short-term memory contains that data, or vice versa.**

## 7. Version Upgrades: Why Old Code Fails to Compile

Some older tutorials use APIs that no longer exist in Spring AI 2.0.x. Spring AI Upgrade Notes document changes directly affecting conversation IDs:

| Old code/symptom | Status in 2.0.x | Fix |
| --- | --- | --- |
| `ChatMemory.DEFAULT_CONVERSATION_ID` | Constant removed | Supply a properly scoped ID from your service |
| `MessageChatMemoryAdvisor.builder(memory).conversationId(id)` | Builder method `conversationId` removed | Pass ID on each `ChatClient` call |
| `VectorStoreChatMemoryAdvisor.builder(vectorStore).conversationId(id)` | Builder method removed | Use `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID,id))` |
| `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` | Key/constant relocated from older API | Import `ChatMemory.CONVERSATION_ID` |
| `BaseChatMemoryAdvisor.getConversationId(context, fallback)` | Signature with fallback changed | Use `getConversationId(context)` and ensure context has ID |
| `PromptChatMemoryAdvisor` | Removed in 2.0 branch | Replace with `MessageChatMemoryAdvisor` if appropriate |

### 7.1. Migration Example From Builder ID to Request Context

**Old — not Spring AI 2.0.x API:**

```java
// From an older version, DOES NOT compile on Spring AI 2.0.x.
ChatClient oldClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory)
                        .conversationId("my-thread")
                        .build())
        .build();

String answer = oldClient.prompt()
        .user("Hello")
        .call()
        .content();
```

**New — 2.0.x branch:**

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user("Hello")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Benefit: `ChatClient` can be shared across the application while **each request** selects its own memory scope. Putting the ID only on the builder made it awkward to isolate multiple conversations on the same client.

### 7.2. The New 2.1.x Model Is More Than a Class Rename

In Spring AI 2.1.x, traditional `ChatMemory`/`MessageChatMemoryAdvisor` APIs are marked deprecated in favor of **Session Memory**. Session Advisors have their own constants/shortcuts, such as `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY` or `SessionAdvisors.session(sessionId)`.

Subtle trap: according to current Session Memory docs, the session ID key shares the same string value `"chat_memory_conversation_id"`, but **Advisor types, lifecycle, and exceptions** can differ; a missing session ID can throw `IllegalStateException` instead of the `IllegalArgumentException` from traditional memory Advisors. **Do not assume merely swapping imports keeps every contract identical.** When upgrading, check the exact Javadoc tags and rewrite tests for Session Memory.

## 8. Diagnostic Workflow: Pinpoint the Bug Before Fixing

Do not change multiple settings at once. Follow a repeatable investigation path:

```mermaid
flowchart TD
    START["Memory error or forgetting reported"] --> BUILD{"Does it compile?"}
    BUILD -->|No| VERSION["Check Spring AI BOM/imports<br/>removed builder methods/constants"]
    BUILD -->|Yes| ERR{"IllegalArgumentException<br/>about conversation ID?"}
    ERR -->|Yes| KEY["Check exact<br/>ChatMemory.CONVERSATION_ID<br/>in Advisor context"]
    KEY --> VALUE{"Non-null/non-blank String<br/>and ownership verified?"}
    VALUE -->|No| FIX["Fix service ID and pass per-request"]
    VALUE -->|Yes| TRACE["Check custom Advisor<br/>overwriting key or wrong order"]
    ERR -->|No| ATTACHED{"Is Memory Advisor attached?"}
    ATTACHED -->|No| ADD["Register Message/Vector Memory Advisor"]
    ATTACHED -->|Yes| STABLE{"Is ID stable across turns?"}
    STABLE -->|No| ID["Stop generating a new UUID per question"]
    STABLE -->|Yes| STORE["Check right repo/index,<br/>instance, TTL, window, search filter"]
    TRACE --> TEST["Test context + memory per conversation"]
    FIX --> TEST
    ADD --> TEST
    ID --> TEST
    STORE --> TEST
```

### 8.1. Quick Symptom Triage Checklist

| Symptom | Check first | Do not do yet |
| --- | --- | --- |
| `IllegalArgumentException` before model call | Is `ChatMemory.CONVERSATION_ID` in Advisor context? | Remove Advisor from chain |
| `ClassCastException` or value error | Passing `UUID`/`Integer` instead of `String`? | Arbitrarily cast from request |
| Compile error `DEFAULT_CONVERSATION_ID` | Spring AI version and Upgrade Notes | Re-add a custom global constant |
| Compile error builder `conversationId` | Switched to per-request API yet? | Downgrade individual modules |
| Forgets previous turn, no exception | Changing ID, Advisor not attached, RAM backend restarted | Immediately raise `maxMessages` |
| User A sees User B's memory | Shared ID or overwritten by custom Advisor | Remove tenant filter to debug |
| Short-term memory works, vector retrieval fails | Metadata/index/filter/embedding/`TOP_K` | Run unscoped query |
| Only streaming fails | Does the `stream()` branch pass the Advisor param? | Call model twice to “verify” |

### 8.2. Minimal Diagnostic Record

When handling an incident, record controlled metadata:

```text
springAiVersion=2.0.x
chatClientMode=call|stream
memoryAdvisor=MessageChatMemoryAdvisor|VectorStoreChatMemoryAdvisor
conversationIdPresent=true|false
conversationIdType=String|UUID|null|other
conversationScopeVerified=true|false
repositoryKind=InMemory|JDBC|NoSQL|Vector
exceptionType=IllegalArgumentException|ClassCastException|...
```

Do not log raw IDs if they contain user/tenant identifiers or sensitive values. If correlation is needed, use a controlled hash/HMAC or separate trace ID, **never** print full prompts, message histories, or `ChatClientRequest.context()`.

## 9. Service Issuing Proper IDs From Verified Thread and Identity

To avoid copying `.advisors(a -> a.param(...))` inconsistently across controllers, wrap it in a shared service. Example:

```java
package com.example.learning.chat;

import java.util.Objects;
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

// ILLUSTRATIVE domain types, not Spring AI classes.
record VerifiedIdentity(String tenantId, String userId) {}

interface ConversationAccess {
    // Read ownership from real DB; never trust ID/role from request body.
    String requireOwnedConversationId(
            VerifiedIdentity identity, UUID threadId);
}

@Service
public final class LearningChatService {

    private final ChatClient chatClient;
    private final ConversationAccess access;

    public LearningChatService(
            ChatClient chatClient, ConversationAccess access) {
        this.chatClient = Objects.requireNonNull(chatClient);
        this.access = Objects.requireNonNull(access);
    }

    public String ask(
            VerifiedIdentity identity, UUID threadId, String question) {

        if (identity == null || threadId == null
                || question == null || question.isBlank()) {
            throw new IllegalArgumentException("Invalid chat request");
        }

        String id = access.requireOwnedConversationId(identity, threadId);
        if (id == null || id.isBlank()) {
            throw new IllegalStateException(
                    "Verified conversation ID is unavailable");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();
    }
}
```

**What this example guarantees:** ID issuance and verification logic lives in `ConversationAccess`, not scattered across controllers. The service will not accidentally mint a new ID when the user asks follow-up questions in an existing thread.

**What this snippet alone does not guarantee:** `ConversationAccess` must actually query the ownership source; `VerifiedIdentity` must come from the authentication layer; `ChatClient` must have the Memory Advisor attached; the memory store must be properly configured; and the app still needs retry/concurrency handling for simultaneous requests on the same thread.

### 9.1. Conversation ID Can Be a UUID, but Must Be Passed as String

```java
UUID conversationUuid = UUID.fromString(
        "5ce6eafa-2c8f-49ba-922b-7cc768d0ee97");

String conversationId = conversationUuid.toString();

chatClient.prompt()
        .user("Which lesson am I studying?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Calling `toString()` only solves the **data type**. If an unauthorized user supplies that UUID without an ownership check, the code remains insecure. A UUID is neither a bearer token nor permission to read memory.

## 10. Check Whether a Custom Advisor Overwrites Context

An application may pass the right key in the service yet **another Advisor modifies it** before the Memory Advisor reads it. Faulty example:

```java
// WRONG: a tracing Advisor overwrites the framework key.
ChatClientRequest changed = request.mutate()
        .context(ChatMemory.CONVERSATION_ID, requestId)
        .build();

return chain.nextCall(changed);
```

Here `requestId` is not a conversation ID. Both may be `String`s, so the bug **may not throw an exception**—memory may simply read a fresh/empty thread. If the ID collides with another thread, it becomes a severe data isolation incident.

### 10.1. Namespacing Custom Parameters

```java
public final class LearningContextKeys {
    private LearningContextKeys() {}

    public static final String REQUEST_ID =
            "com.example.learning.trace.request_id";

    public static final String VERIFIED_SCOPE =
            "com.example.learning.auth.scope_verified";
}
```

`REQUEST_ID` and `VERIFIED_SCOPE` are **application-defined** keys, not part of Spring AI. They do **not** replace `ChatMemory.CONVERSATION_ID`. And for authorization data, setting a flag like `scope_verified=true` cannot substitute for service-level permission checks.

### 10.2. Validating Before Forwarding Down the Chain

Inside a custom `CallAdvisor`, you can check:

```java
Object rawId = request.context()
        .get(ChatMemory.CONVERSATION_ID);

if (!(rawId instanceof String id) || id.isBlank()) {
    throw new IllegalArgumentException(
            "Chat conversation ID missing or invalid");
}

return chain.nextCall(request);
```

This is a **snippet inside an Advisor**, not a standalone class. It catches wrong types or blanks early with a clearer error, but **does not** verify whether the user owns the ID. For this guard to run **before** the default 2.0.x `MessageChatMemoryAdvisor`, assign an earlier `getOrder()`, or validate in the service before calling ChatClient.

## 11. JUnit: Reproducing Missing/Wrong Keys and Verifying the Fix

A good test should reproduce the **failure before calling a real model**. No API key is required: mock `ChatModel` with Mockito to test the ChatClient/Advisor pipeline.

### 11.1. Testing Missing ID and Wrong Key

```java
package com.example.learning.chat;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

class MissingConversationIdTest {

    private ChatClient client(ChatModel model) {
        ChatMemory memory = MessageWindowChatMemory.builder().build();
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }

    @Test
    void missingConversationIdFailsBeforeModel() {
        ChatModel model = mock(ChatModel.class);
        ChatClient client = client(model);

        assertThrows(IllegalArgumentException.class,
                () -> client.prompt()
                        .user("What am I studying?")
                        .call().content());

        verify(model, never()).call(any(Prompt.class));
    }

    @Test
    void wrongContextKeyAlsoFails() {
        ChatModel model = mock(ChatModel.class);
        ChatClient client = client(model);

        assertThrows(IllegalArgumentException.class,
                () -> client.prompt()
                        .user("Hello")
                        .advisors(a -> a.param("conversationId", "conv-A"))
                        .call().content());

        verify(model, never()).call(any(Prompt.class));
    }
}
```

These two tests distinguish **passing no param** from **passing a param under the wrong key**. Tests need not assert the exact exception message since wording can change across versions; verify the exception type and that the model was never called.

### 11.2. Testing the Right Key and Isolation Between Two Conversations

```java
package com.example.learning.chat;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ConversationIdIsolationTest {

    @Test
    void sameIdReusesHistoryAndDifferentIdStaysSeparate() {
        ChatModel model = mock(ChatModel.class);
        when(model.call(any(Prompt.class))).thenReturn(
                new ChatResponse(List.of(
                        new Generation(new AssistantMessage("Understood.")))));

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(10).build();
        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        client.prompt().user("U1-A")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "conv-A"))
                .call().content();
        client.prompt().user("U2-A")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "conv-A"))
                .call().content();
        client.prompt().user("U1-B")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "conv-B"))
                .call().content();

        List<String> aTexts = memory.get("conv-A").stream()
                .map(Message::getText).toList();
        List<String> bTexts = memory.get("conv-B").stream()
                .map(Message::getText).toList();

        assertEquals(List.of("U1-A", "Understood.", "U2-A", "Understood."),
                aTexts);
        assertEquals(List.of("U1-B", "Understood."), bTexts);
        verify(model, times(3)).call(any(Prompt.class));
    }
}
```

This test checks **memory directly** instead of a stochastic model response. It does not yet prove thread ownership or persistence across restarts; test at the service layer and against a real backend to guarantee those.

### 11.3. Silent Bug When Generating a New UUID Every Turn

```java
String first = UUID.randomUUID().toString();
String second = UUID.randomUUID().toString();
assertNotEquals(first, second);

memory.add(first, new UserMessage("U1"));
assertEquals(1, memory.get(first).size());
assertTrue(memory.get(second).isEmpty());
```

Place this snippet in a JUnit test importing `UUID`, `UserMessage`, and assertions. Each ID here is valid, so **no exception is necessarily thrown**; yet the second turn cannot read the first turn's memory.

## 12. Streaming: Errors May Surface Only on Subscribe

With `ChatClient.prompt().stream()`, Advisor parameters must be passed in the pipeline:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.chat.memory.ChatMemory;

Flux<String> chunks = chatClient.prompt()
        .user("Explain the role of ChatMemory.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .stream()
        .content();
```

A `Flux` typically executes only upon **subscription**, so:

- A `try/catch` around **Flux creation** may miss errors thrown at subscription time.
- In reactive tests, use `StepVerifier` to assert `onError` signals.
- Never call `subscribe()` to debug and then return the same `Flux` to the controller; two subscriptions on a cold source can trigger **two model calls**, causing duplicate memory writes.
- Never store `currentConversationId` in a mutable field on a singleton Advisor; multiple streams can run concurrently or subscribe late.
- If a stream errors/cancels after adding USER, ASSISTANT might not be written yet. That is a lifecycle/retry issue distinct from a missing key.

### 12.1. StepVerifier Checking Missing ID in Stream

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void missingIdInStreamProducesAnError() {
    Flux<String> chunks = client.prompt()
            .user("Hello")
            .stream()
            .content();

    StepVerifier.create(chunks)
            .expectError(IllegalArgumentException.class)
            .verify();
}
```

`client` in this example is a `ChatClient` wired with `MessageChatMemoryAdvisor` on 2.0.x and created in the test fixture; if a version emits a different exception type, verify the contract before changing the assertion.

### 12.2. Streaming Service Still Uses the Same Canonical ID

```java
public Flux<String> streamAnswer(
        VerifiedIdentity identity, UUID threadId, String question) {
    String id = access.requireOwnedConversationId(identity, threadId);
    if (id == null || id.isBlank()) {
        return Flux.error(new IllegalStateException(
                "Conversation is not accessible"));
    }
    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
            .stream()
            .content();
}
```

This is an additional method on `LearningChatService` from section 9; import `Flux` and validate `question`. If the thread is deleted between the ownership check and subscription start, the system also needs a write-time gate/version to stop stale requests from writing memory back.

## 13. Right ID Yet Still Forgetting: Investigating Beyond Context Keys

Once the right key and value are passed, **other** causes can still leave the assistant without context:

| Symptom | Likely cause | Appropriate check |
| --- | --- | --- |
| `chatMemory.get(id)` empty after turns | Memory Advisor missing; different ID; fresh repository | Inspect Advisor chain, issued ID, repository bean |
| Latest turn remains, older turns vanish | `maxMessages` and USER-boundary eviction | Test `MessageWindowChatMemory` policy |
| Memory lost after restart | Using `InMemoryChatMemoryRepository` | Switch to persistence when durability is required |
| Pod A remembers, pod B forgets | Separate JVM RAM | Use shared repository, check connection/namespace |
| Repository has data, model doesn't see it | Direct `ChatModel` call, or `ChatClient` missing Advisor | Inspect `Prompt` with a fake model |
| Memory has duplicate USER messages | Retry/stream error after `before()`; app also calls `add` | Add `requestId`/idempotency and per-conversation coordination |
| Text/roles reversed | Backend custom sort or bad serialization | Test repository `saveAll` replace + oldest-to-newest read |
| Vector memory fails to recall | Wrong index, metadata filter, embedding, `TOP_K` | Check authorized backend-specific search |
| Prompt has full history, model still wrong | Model capability, prompt instructions, token budget | Verify prompt first, then evaluate model separately |

### 13.1. Comparing Message Counts at the Right Source

```java
String id = access.requireOwnedConversationId(identity, threadId);

int beforeCount = chatMemory.get(id).size();

String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, id))
        .call()
        .content();

int afterCount = chatMemory.get(id).size();
```

Place this in a service or test using the exact `chatMemory` bean used by the Advisor. `afterCount` **need not equal `beforeCount + 2`**: the window may evict older turns, contain SYSTEM messages, or fail to save. Never log the full message list just to compare counts. With synthetic data, also check roles, text, and ordering.

### 13.2. Two Different Bugs Behind “Empty Memory”

**Bug A — ID changes per request:** the repository has data at `conv-001`, while the next call uses `conv-002`. The system behaves consistently for each key, but business logic is minting the wrong ID.

**Bug B — Right ID, wrong repository/Advisor:** the UI uses `conv-001`, while the API builds a `ChatClient` **without a Memory Advisor** or creates a fresh `InMemoryChatMemoryRepository` per request. Passing the right parameter still **cannot make history magically appear**.

To distinguish them, check `chatMemory.get(canonicalId)` and record minimal metadata: whether a memory advisor is attached, repository kind, before/after message counts, environment/instance name. Do not blame the model if the prompt never contained the needed context.

## 14. Security: The Right Key Does Not Mean Permission to Read the ID

A dangerous incident:

```text
Learner A owns conversationId C-A.
Learner B obtains C-A from a URL or log.
Controller trusts a client-sent map:
  {"chat_memory_conversation_id": "C-A"}
Controller forwards this map to ChatClient.
Memory Advisor reads/writes C-A memory under B's request.
```

`ChatMemory.CONVERSATION_ID` solves **using the right key name**, not **verifying ownership**.

### 14.1. Server-Side Rules

1. **Authenticate** user/tenant from a trusted mechanism, not a free-form string in JSON.
2. Read `threadId`, check **owner/ACL** against the conversation table.
3. Obtain the backend-managed **canonical conversation ID**.
4. Pass it via `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, canonicalId))`.
5. Never accept an arbitrary context map from the client and feed it into `AdvisorSpec.params(...)`.
6. If a thread is `DELETING/DELETED`, block reads, writes, and late completions.
7. Separate `requestId`, `tenantId`, and `documentScope` into their own owned fields/keys instead of overwriting conversation ID.

### 14.2. Application Context Keys

```java
public final class LearningContextKeys {
    private LearningContextKeys() {}

    public static final String REQUEST_ID =
            "com.example.learning.trace.request_id";

    public static final String RETRIEVAL_SCOPE =
            "com.example.learning.retrieval.scope_id";
}
```

Keys like `com.example.learning.*` are **application-defined**, not built-in Spring AI features. A key registry should document owner, type, allowed writers, and lifetime. A key named `"verified"` **does not automatically make data verified**.

### 14.3. Spotting Context Key Overwrites

Faulty code:

```java
// RequestId differs from conversationId, so never share the key!
ChatClientRequest changed = request.mutate()
        .context(ChatMemory.CONVERSATION_ID, requestId)
        .build();
return chain.nextCall(changed);
```

Because `requestId` is also a `String`, the Memory Advisor may accept it without a type error and **read a different thread**. That is why you must validate **the ID value and ownership**, not merely `context.containsKey(...)`.

A proper tracing custom Advisor should use:

```java
ChatClientRequest changed = request.mutate()
        .context(LearningContextKeys.REQUEST_ID, requestId)
        .build();
return chain.nextCall(changed);
```

Never place context in static fields or `ThreadLocal` to share across streaming requests. Data can leak across instances or become corrupted due to schedulers and late subscriptions.

## 15. Logging and Observability Without Leaking Conversations

When debugging, calling `System.out.println(request.context())` or enabling `SimpleLoggerAdvisor` without controls can leak sensitive data into logs:

- IDs containing usernames, tenants, or identifying information.
- Prompts augmented with memory, system instructions, or RAG data.
- Tool arguments and internal fields from ChatClient context.
- Cached answers and historical messages.

**Log minimally instead of dumping the whole map:**

```java
Object value = request.context().get(ChatMemory.CONVERSATION_ID);

boolean present = value != null;
boolean validString = value instanceof String;
boolean nonBlank = value instanceof String s && !s.isBlank();

logger.debug(
        "memory_context present={} typeValid={} nonBlank={} advisor={}",
        present, validString, nonBlank, getName());
```

This snippet belongs inside a custom Advisor with `logger` (SLF4J) and `getName()` defined. Never log the raw `value` or `String.valueOf(request.context())`. If cross-request correlation is needed without exposing IDs, use a random trace ID or protected hash/HMAC in your observability system.

### 15.1. Diagnostic Signals

| Signal | Meaning | Limitation |
| --- | --- | --- |
| `conversationIdPresent` | Right key exists in Advisor context | Does not prove valid owner |
| `conversationIdStringValid` | Value is proper non-blank String | Does not prove ID is stable |
| `memoryAdvisorConfigured` | ChatClient contains a Memory Advisor | Does not prove repository backend is right |
| `memoryMessageCount` | Message count in read snapshot | Not token count or full history |
| `providerCalls` | How many times the model was called | Retries/streams can increase count |
| `contextCollisionCount` | Custom Advisor detected key overwrite | Requires checking schema and Advisor order |
| `crossTenantAccessDeniedCount` | Backend rejected scope not owned by user | Log result code and minimal metadata only |
| `memoryRepositoryErrorCount` | Storage read/write failures | Do not log raw exceptions containing payloads |

With `SimpleLoggerAdvisor`, enable it only in authorized environments and configure sensitive-content redaction callbacks if used for production debugging. Never rely on turning off logging as a substitute for storage access control.

## 16. Do Not Fix Missing IDs by Breaking Consistency

“Quick fixes” that make a demo pass while breaking the system:

| Wrong fix | Consequence | Proper fix |
| --- | --- | --- |
| Set `"default"` ID for all requests | Mixes users/tenants | Canonical ID per user/thread |
| Generate a UUID in every `ask()` | Forgets previous turns | Fetch existing ID from thread |
| Remove Memory Advisor from client | Stops exception, loses all memory | Supply valid param and keep Advisor |
| Paste `conversationId` into system prompt | Wastes tokens, Advisor still lacks key | `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID,id))` |
| Forward HTTP body map straight to AdvisorSpec | Users can access other users' memories | Service-side allowlists and authorization |
| Disable Vector Store tenant filter | Retrieval can leak cross-tenant data | Fix metadata/ingestion/real ID |
| Set `TOP_K` very high | Higher cost, still lacks conversation ID | Pass both valid ID and `TOP_K` |
| Raise `maxMessages` indefinitely | Bloated prompts and rising costs | Fix scope/Advisor first, then tune window |
| Swallow `IllegalArgumentException` in `try/catch` | Hides config bugs, returns bad answers | Fail fast with clear error code |
| Store ID in a mutable singleton field | Races across concurrent requests | Per-request Advisor context |
| Call `ChatModel` twice to compare | Extra cost and duplicate memory writes | Fake model/test repository, single subscription |

**Note on retries:** `MessageChatMemoryAdvisor` may write USER before the model answers; if the model errors and the request retries, USER can be duplicated. Solve this with `requestId`/idempotency and per-`conversationId` coordination, not by changing the conversation ID after an error.

## 17. Troubleshooting Runbook for Real Projects

When encountering a “chat forgets” or conversation ID runtime error, check **from outside in**:

### Step 1 — Record the Spring AI Version

In the project's build file (checked by the developer), identify `spring-ai-bom`, model starter, repository starter, and compatible Spring Boot version. Avoid mixing 1.x, 2.0.x, and 2.1.x jars. This lesson describes traditional `ChatMemory` APIs on 2.0.x; if using Session Memory 2.1.x, see section 19.

### Step 2 — Classify the Failure

```text
COMPILE:
  cannot find symbol DEFAULT_CONVERSATION_ID / conversationId()
  → Migrate per Upgrade Notes; do not invent a global default.

RUNTIME:
  IllegalArgumentException when Advisor runs
  → Check .advisors(...param(ChatMemory.CONVERSATION_ID, id)).

NO ERROR, NO MEMORY:
  → Compare ID across two turns, Advisor chain, repository instance,
    memory window/TTL, storage persistence, and prompt sent to model.

DATA LEAK:
  → Lock down endpoint, verify tenant/thread ownership,
    remove shared IDs/context overwrites, audit accessed data.
```

### Step 3 — Verify Context at the Exact Call Site

Inspect the exact code invoking the model:

```java
chatClient.prompt()
        .user(userQuestion)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

If `ChatClient` has a Memory Advisor, **this must appear on every call path** (or via an equivalent per-request setup verified in runtime context). The same holds for `.stream()`.

### Step 4 — Check Value and Stability

Compare *one verified thread* across two consecutive requests:

```text
request 1: threadId=T1, canonicalConversationId=C1
request 2: threadId=T1, canonicalConversationId=C1  (correct)

request 2: threadId=T1, canonicalConversationId=C2  (wrong, investigate)
```

When debugging, never log raw IDs; record a protected fingerprint or assert directly in tests with synthetic data.

### Step 5 — Check Repository, Advisor, and Vector Store

- Confirm which exact `ChatMemory` instance `MessageChatMemoryAdvisor` references.
- Read `chatMemory.get(id)` after a completed turn; verify roles, order, and counts using a synthetic fixture.
- Read `ChatMemoryRepository.findByConversationId(id)` if you own that exact repository.
- For `VectorStoreChatMemoryAdvisor`, verify the **right index/namespace**, `conversationId` metadata, and retrieval results rather than relying on `ChatMemory.get` from a different store.
- In multi-instance deployments, check whether each instance uses local RAM or a shared persistent repository.

### Step 6 — Run Regression Tests

Minimum test suite:

| Test | Expected outcome |
| --- | --- |
| Missing context key | Intentionally rejected before model call |
| Wrong `"conversationId"` key | Not recognized as memory key |
| Right key + valid String ID | Calls model, saves/reads memory under ID |
| Two turns on same thread | Keeps **same** ID and recent messages |
| Two different threads | Memories do not mix A/B |
| Two tenants with same thread name | Backend issues distinct canonical IDs and checks auth |
| User B tries calling conversation A | Blocked at service layer, never touches A's memory |
| Call and stream | Both supply ID; reactive errors caught at right stage |
| Retry on same turn | Does not mint new ID; prevents duplicates per policy |
| Thread deleted mid-stream | Late results do not rewrite history/memory/vectors |

### Step 7 — Fix Root Cause and Monitor

If the root cause is a missing param, fix it in the **shared service** and cover all call/stream paths. If the cause is an in-memory repository or changing ID, fix **lifecycle/identity**, not by stacking more memory Advisors or raising message counts.

After fixing, track context-related `IllegalArgumentException` counts, invalid conversation ID rates, unusually empty memory turns, and ownership rejections. Never log raw questions or conversation IDs to collect metrics.

## 18. Case Study Exercise and Suggested Answers

**Scenario:** A Spring AI tutor uses `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`, and a custom `TraceAdvisor`. Users A and B from different tenants share a `ChatClient`. The browser retries after timeouts.

Initial code:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                VectorStoreChatMemoryAdvisor.builder(vectorStore).build())
        .build();

String answer = client.prompt()
        .system(s -> s.text("thread={thread}")
                .param("thread", threadId.toString()))
        .user(question)
        .advisors(a -> a
                .param("conversationId", UUID.randomUUID().toString())
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 5))
        .call()
        .content();
```

### Questions

1. How many **independent conversation-ID bugs** exist in the snippet above? Name each one.
2. Why does putting `threadId` in the system prompt **not fix** the missing Memory Advisor parameter?
3. Fix the code to obtain `conversationId` from the backend after checking ownership and use `ChatMemory.CONVERSATION_ID`.
4. Does `VectorStoreChatMemoryAdvisor.TOP_K` replace `CONVERSATION_ID`? Explain how they differ.
5. When the frontend retries the same turn, should a new UUID be generated for conversation ID? Which ID stays fixed, and which can change per attempt?
6. If a custom `TraceAdvisor` adds `.context(ChatMemory.CONVERSATION_ID, requestId)`, will an exception definitely be thrown? State the risk when both are Strings.
7. Turn 1 for A was stored in an `InMemoryChatMemoryRepository`; the next turn hits another Spring Boot instance and forgets. Is this necessarily a context key bug?
8. Write two tests for missing key and wrong `"conversationId"` key. In either case, should the model be called?
9. Before `stream().content()` is subscribed, will an outer `try/catch` reliably catch a missing ID error? How should reactive tests verify it?
10. If the key is right yet the assistant still forgets, list four other factors to inspect beyond the ID.
11. Design a test where two tenants both use thread name `"lesson-1"` without reading or writing each other's memory.
12. When a user requests conversation deletion, does `chatMemory.clear(id)` automatically delete vector documents stored by the Advisor?
13. Someone tries using `ChatMemory.DEFAULT_CONVERSATION_ID` while upgrading to 2.0.x; how should they fix it?
14. If a project migrates to Session Memory 2.1.x, can you assume all exceptions/APIs remain unchanged?

### Answer Key

| Question | Core point |
| --- | --- |
| 1 | Wrong key `"conversationId"`, new random ID per turn, missing canonical ID from ownership check; prompt thread does not feed Advisor |
| 2 | Prompt template variables live in the prompt, not in Advisor context |
| 3 | `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, canonicalId))` after ownership check |
| 4 | `TOP_K` selects document count; `CONVERSATION_ID` selects conversation scope |
| 5 | Retry reuses the thread's conversation ID and the logical turn's `requestId`; `attemptId` may vary |
| 6 | Not guaranteed to throw; may silently read a wrong or empty memory if the value is a String |
| 7 | No; it can be due to two independent in-memory instances requiring a shared repository |
| 8 | Memory Advisor rejects a missing key before calling the model under the 2.0.x contract |
| 9 | Not guaranteed; the error may only fire upon subscription; use `StepVerifier` |
| 10 | Miswired Advisor, different backend/repository, `maxMessages`/TTL, storage restart, vector filter, model prompt... |
| 11 | Server issues distinct IDs per tenant/user/thread and enforces authorization |
| 12 | No; a separate Vector Store deletion flow is needed |
| 13 | No default ID in 2.0.x; supply an explicit ID per request |
| 14 | No; Session Memory has its own APIs and error states, so check the exact version |

### Advanced Challenge: Turn an Incident Into a Test

Take a hypothetical real incident:

```text
Morning: call() works and remembers properly.
Afternoon: stream() throws IllegalArgumentException.
After deploy: A remembers, B forgets.
```

Write **three testable hypotheses**:

- The `stream()` branch forgot to pass `ChatMemory.CONVERSATION_ID`.
- The load balancer routes turns to two separate `InMemoryChatMemoryRepository` instances.
- User B's service path uses a new/unowned thread ID due to broken mapping.

For each hypothesis, define **exactly one test** and a fix that never compromises user isolation.

## 19. Final Checklist and Official Documentation

### Pre-Release Checklist

- [ ] Identified the Spring AI version and matching BOM/Advisor dependencies.
- [ ] Memory Advisor is actually attached to the `ChatClient` serving the endpoint.
- [ ] Every `call()` and `stream()` passes `ChatMemory.CONVERSATION_ID`.
- [ ] No `"conversationId"`, `"threadId"`, or custom key used in place of the constant.
- [ ] `PromptSpec.param` is not confused with `AdvisorSpec.param`.
- [ ] ID is non-null/non-blank and of type `String` per the active API.
- [ ] ID is issued/looked up from backend, **stable across turns of the same thread**.
- [ ] ID is scoped per tenant/user/thread; controller verifies ownership.
- [ ] No global `"default"` fallback or mutable singleton field holding IDs.
- [ ] `requestId` or `attemptId` is never used in place of conversation ID.
- [ ] Custom Advisors do not overwrite `ChatMemory.CONVERSATION_ID`.
- [ ] If using `VectorStoreChatMemoryAdvisor`, `TOP_K` is passed separately and index/filters are right.
- [ ] Tests cover missing ID, wrong key, right key, two turns on one ID, and two isolated IDs.
- [ ] Streaming tests use a single subscription and distinguish completion/error/cancel.
- [ ] Tests cover repository/persistence and concurrency for multi-instance deployments.
- [ ] Logs/metrics contain no prompts, raw history, credentials, or identifying data.
- [ ] If upgrading to 2.1.x, reviewed Session Memory API/context keys rather than copying 2.0.x code verbatim.

### Reference Documentation (Spring AI)

- [Spring AI 2.0 — Chat Memory: required conversation ID and ChatClient examples](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — Upgrade Notes: removal of DEFAULT_CONVERSATION_ID, builder.conversationId, and getConversationId changes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.0.1 — Javadoc ChatMemory and CONVERSATION_ID constant](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemory.html)
- [Spring AI 2.0.1 — Javadoc BaseChatMemoryAdvisor](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/api/BaseChatMemoryAdvisor.html)
- [Spring AI 2.0 — ChatClient API: advisor parameters](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Advisors API: CallAdvisor/StreamAdvisor and context](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0.1 — Javadoc ChatClientRequest.Builder.context](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/ChatClientRequest.Builder.html)
- [Spring AI 2.0.1 — Javadoc VectorStoreChatMemoryAdvisor and TOP_K](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.html)
- [Spring AI — Current Chat Memory and deprecation notice](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Session Memory: ChatClient context keys / SessionAdvisors.session](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Reactor — Reactive streams and subscribe](https://projectreactor.io/docs/core/release/reference/)
- [JUnit 5 — User Guide and assertions](https://junit.org/junit5/docs/current/user-guide/)

### Version Notes

Spring AI **2.0.x** uses `ChatMemory.CONVERSATION_ID` and requires an explicit ID for memory advisors. Starting in Spring AI **2.1.0**, traditional `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` APIs are marked deprecated, replaced by **Session Memory**. `VectorStoreChatMemoryAdvisor` is not marked deprecated in current docs. With Session Memory, `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY`/`SessionAdvisors.session(id)` and different error states must be checked in the **exact version**. Never assume snippets, imports, and exceptions between the two branches are interchangeable.

**Conclusion:** When a memory Advisor reports a missing conversation ID, the solution is to **set the exact `ChatMemory.CONVERSATION_ID` key in the Advisor context on every request, using a stable and authorization-verified String ID**, rather than pasting the ID into the system prompt or using a shared default. If no exception occurs yet memory is still wrong, separate **scope/identity**, **Advisor registration**, **repository**, **retrieval**, and **retry/streaming lifecycle** bugs to fix the true root cause while protecting each learner's data.
