# Direct Memory Writes vs. Automatic Writes via Advisor

> **Chapter:** Memory API  
> **Scope:** Spring AI Memory Advisors — managing conversation context with `ChatMemory`, `ChatMemoryRepository`, and Advisors integrated with `ChatClient`. This lesson focuses on **who decides to write**, **when writes happen**, **which messages are written**, and **who puts history back into the prompt**.

## Learning Objectives

When building a conversational application, you often need to remember what the user said in earlier turns. Spring AI offers two common organizational approaches:

- **Direct writes:** application code calls `ChatMemory.add(...)`, `get(...)`, and `clear(...)` to manipulate history explicitly.
- **Automatic writes via Advisor:** configure a memory Advisor on `ChatClient`; the Advisor manages retrieving and recording history during the execution of a chat request.

Both approaches can share the same `ChatMemory` and the same underlying repository, yet orchestration responsibilities differ significantly.

After this lesson, you should be able to:

1. Clearly distinguish operations on the memory store from injecting memory into a model request.
2. Write a multi-turn chat flow by calling the `ChatMemory` API directly.
3. Write an equivalent flow using `MessageChatMemoryAdvisor` in `ChatClient`.
4. Avoid duplicate message writes when mixing manual writes with an automatic Advisor.
5. Choose the approach matching business needs, verify access permissions, control tokens and cost, and ensure data consistency.

## 1. Three Responsibility Layers Before Comparing

Distinguish these three components:

| Component | Responsibility | Example |
| --- | --- | --- |
| `ChatMemory` | Provides operations to manage messages by conversation ID; implementations can apply memory-bounding policies | `add(id, messages)`, `get(id)`, `clear(id)` |
| `ChatMemoryRepository` | Stores and retrieves message data at the persistence layer | In-process memory repository, JDBC, or appropriate backend |
| **Memory Advisor** | Connects memory read/write steps to the lifecycle of a `ChatClient` call | `MessageChatMemoryAdvisor` |

`MessageWindowChatMemory` is a `ChatMemory` implementation: it enforces a **message-count** window on top of a repository. The repository solves where data is stored; memory solves the API and message selection/retention policy; the Advisor solves wiring memory into the model call pipeline.

Specifically, **`ChatMemory.add(...)` only writes data to memory**. By itself, this call does not invoke an LLM, does not generate a response, and does not guarantee history will be injected into a later request's prompt. Putting history into prompts is handled by your application or an Advisor.

Conversely, **registering an Advisor does not automatically save everything happening everywhere in the application**. An Advisor only participates in `ChatClient` calls that actually run through it; exact save behavior also depends on the Advisor type, Spring AI version, and synchronous vs. streaming mode.

## 2. What Is Direct Writing to ChatMemory?

Direct writing means application code decides **when** and **which messages** are added or cleared:

```java
String conversationId = "conversation-101";

chatMemory.add(conversationId, List.of(
    new UserMessage("I am learning Java and Spring Boot.")
));

List<Message> savedMessages = chatMemory.get(conversationId);

chatMemory.clear(conversationId);
```

This snippet assumes a `ChatMemory` bean exists and `Message`, `UserMessage`, and `List` are imported. These are three distinct operations:

- `add`: appends messages for a conversation ID; the configured memory policy may limit how many remain retained.
- `get`: reads messages currently held/returned by memory for that conversation.
- `clear`: clears the conversation's memory per the API; deleting copies in logs, backups, object stores, or vector stores requires separate mechanisms.

You can call these operations from controllers, services, data import jobs, event handlers, or business workflows. **Your code must decide how those messages are used when calling the model.**

### 2.1. Writing Earlier Does Not Mean the Model Has Read It

Suppose you explicitly save:

```java
chatMemory.add("conversation-101", List.of(
    new UserMessage("I prefer Java examples.")
));
```

Then you make a request with a `ChatClient` **that has no memory Advisor**:

```java
String answer = plainChatClient.prompt()
    .user("Which language do I prefer for examples?")
    .call()
    .content();
```

The model does not automatically receive saved messages merely because `plainChatClient` and `chatMemory` are beans in the same Spring context. To read history, you must fetch it yourself and put it into the prompt:

```java
List<Message> history = chatMemory.get("conversation-101");

String answer = plainChatClient.prompt()
    .messages(history)
    .user("Which language do I prefer for examples?")
    .call()
    .content();
```

Or use a memory Advisor configured on the client being invoked. This is the core distinction between **storing messages** and **using messages as context**.

### 2.2. When Is Direct Writing Useful?

Direct writing is especially suitable when business rules require explicit control over messages:

1. **Importing legacy history:** migrating verified conversation turns into the new memory store.
2. **Pre-seeding context:** adding curated and moderated messages before a chat turn, preserving accurate roles and provenance.
3. **Customizing data lifecycle:** actively clearing memory when users close a conversation, revoke consent, or hit retention expiration.
4. **Custom chat pipelines:** when the app performs moderation, approval, content transformation, or multi-model calls before deciding to save outcomes.
5. **Testing/observability:** verifying what memory stored per conversation ID without inferring from LLM replies.

The benefit is full control; the cost is that the application must handle more steps manually, especially around errors, retries, or concurrent requests.

## 3. What Is Automatic Writing via Advisor?

A memory Advisor connects `ChatMemory` to `ChatClient`. With `MessageChatMemoryAdvisor`, the core idea is:

1. Receive the current request and resolve the conversation ID from the Advisor context.
2. Read appropriate history from `ChatMemory`.
3. Include history and current-turn messages in the request sent to `ChatModel`.
4. After processing, save messages within the Advisor's management scope as defined by its implementation.

You focus on the current question while the Advisor handles routine memory operations within the chat lifecycle.

```mermaid
sequenceDiagram
    participant U as Application
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as Repository
    participant L as ChatModel

    U->>C: user(question), conversationId
    C->>A: Process request
    A->>M: get(conversationId)
    M->>R: Read history data
    R-->>M: Saved messages
    M-->>A: Historical context
    A->>L: Prompt containing history + question
    L-->>A: Model result
    A->>M: add(conversationId, messages within save scope)
    M->>R: Persist data
    A-->>C: Result
    C-->>U: Answer
```

This is a typical logical diagram for conceptual learning, **not a guarantee of exact write timing** across every Spring AI version, message type, or streaming mode. To know exactly what data is persisted in your running application, inspect `chatMemory.get(...)` and check the implementation/version in use.

### 3.1. Configuring an Advisor for ChatClient

Example using the common builder pattern in Spring AI:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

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
    ChatClient advisedChatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
```

Here:

- `InMemoryChatMemoryRepository` is suitable for demonstrations; application restarts lose saved history.
- `MessageWindowChatMemory` manages a window of up to 12 messages per implementation policy. This is **not** a limit of 12 Q&A turns or 12,000 tokens.
- `defaultAdvisors(...)` attaches the memory Advisor to calls made through `advisedChatClient`.
- If Spring Boot auto-configuration already declares a repository or `ChatClient`, pick a clear bean strategy to avoid duplicate or ambiguous beans.

Spring AI evolves across versions: cross-check dependencies, packages, builders, and Advisor configuration mechanisms against your actual application version before copying code.

### 3.2. Calling Multiple Turns with the Same Conversation ID

```java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "conversation-202";

String first = advisedChatClient.prompt()
    .user("I am learning Spring AI.")
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

String second = advisedChatClient.prompt()
    .user("Which technology am I learning?")
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

The application does not call `chatMemory.get` or `chatMemory.add` itself in the snippet above. The Advisor performs history reads/writes as configured. Since model answers can vary, use `chatMemory.get(conversationId)` to verify the actual saved data when testing.

**The conversation ID must remain stable across turns** of the same conversation. In a real system, the server must verify ownership of the ID before using it; never trust an arbitrary ID just because the client sent it to the API.

### 3.3. Advisors Have a Clear Scope

An automatic Advisor only operates when:

- The client being called actually has the memory Advisor attached, either via defaults or per request.
- The call passes through that `ChatClient`'s pipeline.
- A valid conversation ID is supplied as expected by the Advisor.
- The repository and read/write steps succeed.

If another class in the application calls `ChatModel` directly, or calls a different `ChatClient` without a memory Advisor, do not assume that call automatically uses the same memory.

## 4. Comparing the Two Processing Flows

| Criterion | Direct Writing via `ChatMemory` | Automatic Writing via Memory Advisor |
| --- | --- | --- |
| Who calls `get/add`? | Application-written service | Advisor attached to `ChatClient` |
| Who decides write timing? | Business logic code | Execution lifecycle orchestrated by the Advisor |
| How does history enter the prompt? | Application fetches and passes `Message` instances manually | Advisor integrates fetching and appending history |
| Control over which messages are saved? | Customized directly per turn | Follows the Advisor's policy and implementation scope |
| Code volume in standard chat flow | Higher: fetch, assemble, call model, write | Lower: configure Advisor and pass ID |
| Primary risks | Forgetting reads/writes, wrong ordering, duplicate writes on retry | Wiring wrong client, wrong ID, misunderstanding what the Advisor saves |
| Durable persistence across restarts | Depends on underlying repository | Also depends on underlying repository |
| Window bounding | Can use `MessageWindowChatMemory` | Can use the same `MessageWindowChatMemory` |
| Semantic / Vector Store | Must be designed separately or invoke appropriate mechanisms | Only present if an additional retrieval Advisor/mechanism is configured |
| Best suited for | Custom business workflows, imports, moderation, deletion, explicit write control | Standard multi-turn chat via `ChatClient` |

Important similarity: both approaches can use **the exact same storage backend**. The core difference lies in **who orchestrates memory operations during a model call**, not whether data gets persisted to a database.

## 5. Complete Example: Manually Managing a Q&A Turn

Suppose you need a chat flow where the service explicitly decides when to save the question and answer. Create a `ChatClient` **without a memory Advisor**:

```java
@Bean
ChatClient plainChatClient(ChatModel model) {
    return ChatClient.builder(model).build();
}
```

This is an illustrative bean inside a `@Configuration` class with appropriate imports. If the project defines multiple `ChatClient` beans, use bean names or `@Qualifier` to inject the right client.

The service performs explicit steps:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ManualConversationService {

    private final ChatClient plainClient;
    private final ChatMemory memory;

    public ManualConversationService(
            @Qualifier("plainChatClient") ChatClient plainClient,
            ChatMemory memory) {
        this.plainClient = plainClient;
        this.memory = memory;
    }

    public String ask(String conversationId, String question) {
        // 1. Fetch history saved before the current turn.
        List<Message> promptMessages =
            new ArrayList<>(memory.get(conversationId));

        // 2. Append the new question to the prompt.
        UserMessage currentUserMessage = new UserMessage(question);
        promptMessages.add(currentUserMessage);

        // 3. Call the model via a client WITHOUT a memory Advisor.
        String answer = plainClient.prompt()
            .messages(promptMessages)
            .call()
            .content();

        // 4. Only save the Q&A pair after receiving a response.
        memory.add(conversationId, List.of(
            currentUserMessage,
            new AssistantMessage(answer)
        ));
        return answer;
    }
}
```

In this simple example, there is no write before calling the model. When the model call succeeds, the service writes the question and response together. This is an **illustrative business choice**, not an atomic transaction spanning the model and repository. If `content()` returns `null`, the provider fails, or `add` fails, a real application needs an explicit handling policy.

**Data flow:**

```mermaid
flowchart TD
    A["ask(conversationId, question)"] --> B["memory.get(id)"]
    B --> C["Combine history + current UserMessage"]
    C --> D["plainChatClient calls ChatModel"]
    D --> E{"Valid response?"}
    E -- "Yes" --> F["memory.add(id, user + assistant)"]
    F --> G["Return answer"]
    E -- "No" --> H["Handle error per application policy"]
```

You can replace step 4 with a moderation workflow, business confirmation, or separate status persistence before writing. Conversely, if you want to record failed questions for investigation, decide how to represent that event in the system rather than treating it as a completed chat turn.

### 5.1. When Should You Avoid Writing a Manual Service Like This?

For a typical multi-turn chat app, repeating history-fetching, message assembly, model invocation, and response-writing across services increases the risk of inconsistencies. When the requirement is simply “next turn remembers prior turns”, a memory Advisor keeps behavior consistent and reduces boilerplate.

## 6. Equivalent Example: Letting the Advisor Orchestrate

Using `advisedChatClient` configured in section 3:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class AdvisedConversationService {

    private final ChatClient chatClient;

    public AdvisedConversationService(
            @Qualifier("advisedChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        return chatClient.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}
```

Compared to `ManualConversationService`, this service only needs to supply the question and conversation ID. The Advisor handles integrating configured memory with the model call. However, the service must still handle **authorization**, **preventing out-of-order concurrent requests**, **proper error responses**, **resource quotas**, and other business rules.

This short pattern does not mean the Advisor automatically handles durable storage, media storage, database transactions, or semantic search. Those capabilities depend on the repository, Advisor types, and additional components.

## 7. Critical Bug: Writing the Same Turn Twice

Suppose the application already uses `MessageChatMemoryAdvisor`, yet the service still manually adds the question and answer:

```java
// BUG ILLUSTRATION: advisedChatClient already has a memory Advisor!
chatMemory.add(conversationId, List.of(
    new UserMessage(question)
));

String answer = advisedChatClient.prompt()
    .user(question)
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

chatMemory.add(conversationId, List.of(
    new AssistantMessage(answer)
));
```

Here, the same request is both explicitly written by the service and handled by the memory Advisor. Depending on the implementation and window policy, history can contain repeated entries, fall out of order, or push useful messages out of the window faster.

Common consequences:

- The model sees multiple copies of the same question, inflating prompts and muddying context.
- The `maxMessages` limit gets consumed by duplicate messages.
- It becomes hard to tell whether a message came from a real request, an import step, a retry, or another Advisor.
- Higher token billing and unstable test results.

**Implementation rule:** a standard chat flow should have **one place responsible for writing that turn's message pair**. When using a memory Advisor to manage conversations, do not manually re-write the same messages that the Advisor already manages.

### 7.1. Can Both Approaches Be Combined in One System?

**Yes, if each operation has a distinct responsibility and is designed intentionally.** For example:

1. Before starting a conversation, the system validates and imports historical messages using `ChatMemory.add(...)`.
2. New Q&A turns use `MessageChatMemoryAdvisor`, so the Advisor reads those initial messages and writes subsequent turns automatically.
3. When the user requests history deletion, the backend calls `ChatMemory.clear(...)` after verifying permissions.

This combination works cleanly because new turns **are not manually written a second time**. Still, the import operation must check roles, ordering, trustworthiness, sensitivity, and idempotency: if an import job runs twice, it must not create duplicate history. If messages come from documents or user-provided content, do not promote them to `SystemMessage` merely to give them “higher priority”.

### 7.2. Can Two Advisors Both Inject History?

This can happen when a default memory Advisor is configured alongside another Advisor or application code that also appends history to the prompt. You must know the exact ordering and responsibility of every component; “having more Advisors” does not automatically make memory more accurate.

If you need both recent conversation and semantic memory in a `VectorStore`, separate sources and scopes: message history supports turn-by-turn dialogue flow, while semantic retrieval fetches relevant facts/snippets for the question. Inspect the prompt to eliminate duplicates and filter results by permission.

## 8. Conversation ID and Access Control Apply to Both Approaches

Two users could both ask “What did I say in the previous turn?”. If they share a conversation ID, the memory store may return the same messages. An Advisor only automates reading/writing; **it does not automatically verify that the conversation belongs to the current user**.

Partitioning example:

| Owner | Conversation ID | Valid Retrieval |
| --- | --- | --- |
| User A | `conv-A-01` | Only A's turns in this conversation |
| User A | `conv-A-02` | Another independent conversation belonging to A |
| User B | `conv-B-01` | Only data B is permitted to access |

On the backend, use the authenticated identity to check ownership of the conversation ID before every `get`, `add`, `clear`, or Advisor call with that ID. Accepting `conversationId` straight from a query parameter without authorization checks is unsafe.

In multi-tenant systems, conversation keys and retrieval filters must enforce tenant isolation. If using a vector store, tenant/user filters must be enforced at the data query layer, never left for the LLM to decide after receiving documents.

### 8.1. Deletion on User Request

With either approach, the application may need an API like:

```java
public void clearConversation(String conversationId) {
    // Prior step: authenticate and verify caller owns conversationId.
    chatMemory.clear(conversationId);
}
```

This only deletes through `ChatMemory`. If the system also keeps audit records, media, extracted notes, embeddings, or backups, define separate deletion policies, which may include mandatory retention periods under applicable regulations. Never promise users that all data everywhere has been erased solely because `clear` returned successfully.

## 9. Window Limits, Tokens, and Cost

Suppose `MessageWindowChatMemory` has `maxMessages(6)`. Each Q&A turn typically contains at least two messages: one user message and one assistant message. After several turns, older messages may no longer remain in the window retained/returned by memory.

| Scenario | Possible Impact |
| --- | --- |
| Direct write of a user + assistant pair | Two new messages are added per memory policy |
| Advisor automatically writes user + assistant pair | Memory updates via the Advisor pipeline, no manual write needed |
| App **also** manually writes the same pair while Advisor writes | Window fills rapidly with duplicates, potentially losing useful context |
| One message contains many pages of text | Still counts as one message, yet consumes huge numbers of tokens |
| Vector store retrieval injects extra documents | Increases context and cost even when window message count is unchanged |

**A message window is not a token window.** When model context limits or cost are goals, measure all inputs: system prompt, history from memory, current question, tool results, retrieved documents, and multimodal content if any. Do not try to solve every problem by increasing `maxMessages`.

In the direct flow, the application can filter or edit messages before assembling the prompt; in the Advisor flow, understand the Advisor, memory configuration, and available context controls. Either way, measure actual payload sizes sent rather than estimating cost from record counts.

## 10. Concurrency, Write Failures, and Consistency

Memory is **stateful** data. A conversation can receive two near-simultaneous requests or a retry after the model already responded. Both approaches must handle this.

### 10.1. Two Requests for the Same Conversation

Example:

```text
T1: reads current history []
T2: reads current history []
T1: model answers A1, saves [U1, A1]
T2: model answers A2, saves [U2, A2]
```

T2 did not see U1/A1 when generating A2 because both read the same stale history. The fact that the repository can store all four messages does not resolve the context divergence.

If your problem requires strict ordering within each conversation, you may need a per-conversation-ID queue, optimistic locking/versioning, or turn-serialization strategies. In multi-instance deployments, concurrency controls must also work across instances.

### 10.2. Model Succeeds but Memory Write Fails

In direct writing, the failure point is explicit because you call `memory.add`; you can return an error, safely retry the write, or mark the turn uncommitted. In the Advisor approach, observe and handle errors from the pipeline; do not assume every failure is automatically retried or rolled back.

Scenarios to account for:

- Model answers, yet repository fails to write.
- User message was written, yet assistant response was not, depending on implementation write order.
- Request is retried after timeout and data risks being saved multiple times.
- Application restarts mid-flight, or an in-memory backend loses data.
- Streaming is interrupted midway, so the rule defining “a complete response” must be checked for your specific Advisor.

For strict requirements, design turn IDs, transaction states, idempotency, and error observability. Never assume `ChatMemory` or an Advisor acts as a distributed transaction manager wrapping both the LLM call and the database.

## 11. Scenarios Deciding Which Approach to Use

| Scenario | Recommended Choice | Explanation |
| --- | --- | --- |
| Internal multi-turn Q&A chatbot | Advisor + `ChatMemory` | Automatically handles history lifecycle for `ChatClient` requests |
| Service importing legacy conversations | Direct writes after validating data | No need to call a model for already-existing messages |
| Advisory workflow needing approval before saving | Direct writes or controlled pipeline extension | Business logic determines the final saved record |
| Deleting a conversation per user permission | Call `clear` directly at management layer | Administrative operation independent of model calls |
| Needing normalization or moderation before saving | Design an explicit write policy; consider direct writes if default Advisor does not fit | Avoid saving every message unexamined |
| Simply remembering Q&A across chat calls | Advisor | Less state-management boilerplate |
| Retrieving older memories semantically | Add an appropriate `VectorStore` mechanism | Do not assume `ChatMemory.add` generates embeddings automatically |

There is no single “always right” choice for every system. Decide based on where control is needed: **standard chat workflows** typically suit Advisors; **business logic with custom write rules** may require direct calls. Both can be combined if duplicate writes are avoided and boundaries are clearly defined.

## 12. Common Mistakes and How to Diagnose Them

| Symptom | Likely Cause to Check | How to Verify |
| --- | --- | --- |
| `add` succeeds, yet model does not remember | Client lacks an Advisor and service does not assemble history manually | Inspect the messages actually sent to the model |
| `get` returns empty on the next turn | Wrong conversation ID, different repository, write failed, or cleared/evicted from window | Compare IDs and memory/repository instances; inspect state after each turn |
| History repeats user/assistant pairs | Service writes manually while Advisor also writes | Find all `add` calls and the list of Advisors attached to the client |
| Conversations mix together | Shared/default ID used or missing authorization | Test two users and two distinct IDs; inspect ACL checks |
| Restart loses memory | Repository stores only in RAM | Switch to durable persistence, test restart and readback |
| Later turns recall too little | `maxMessages` too small, long context, or missing relevant facts | Inspect history, measure tokens and prompt contents |
| Answer looks right, yet memory store is empty | Model is guessing or receiving context elsewhere | Check `chatMemory.get(id)` and data sent to the model |
| Using Advisor yet still must save media/embeddings manually | Repository/Advisor does not manage non-message assets | Design object storage, indexing, and linked deletion |
| Inconsistent results when two requests run concurrently | Parallel read/write on the same conversation | Test concurrent turns and verify execution ordering |

When debugging, verify **three independent facts**: (1) what messages the repository currently holds, (2) what messages the prompt/model actually received, and (3) what the model returned. Looking only at the LLM's answer is never enough to prove memory is working.

## 13. Four Progressive Practice Exercises

### Exercise A — Distinguishing Storage from Injecting Context into the Model

1. Create `MessageWindowChatMemory` with an in-memory repository.
2. Call `chatMemory.add("lab-A", List.of(new UserMessage("I use Java")))`.
3. Call a `ChatClient` without an Advisor asking “Which language do I use?”.
4. Make a second call, this time retrieving history via `get("lab-A")` and inserting it into the prompt.
5. Compare the actual data sent in both calls, rather than looking only at the answers.

**Pass criterion:** you demonstrate that writing to memory does not automatically expose that content to every model call.

### Exercise B — Comparing Manual and Advisor Flows

1. Use `ManualConversationService` with ID `manual-01`: send “My name is Lan” then “What is my name?”.
2. Use `AdvisedConversationService` with ID `advisor-01` and the same two questions.
3. Inspect `memory.get(id)`, the message count saved, and each message's role.
4. Point out which code handles reads/writes in each flow.

**Pass criterion:** you explain why application-side code is shorter with an Advisor, even though both flows can share the same repository type.

### Exercise C — Reproducing the Duplicate-Write Bug

In a test environment, configure an Advisor and also explicitly call `add` for the current question before the call and the answer afterward. Read history to inspect message count and ordering compared to the Advisor-only case. Then remove the manual write for the same turn and re-run.

**Pass criterion:** you identify the code causing duplicate records and explain the impact on the message/token window. Never use test histories containing real personal data.

### Exercise D — Authorization, Restarts, and Error Handling

1. Create two owners A and B with separate conversation IDs; requests from B trying to access A's ID must be rejected by the backend.
2. Use a supported durable repository, write memory, restart, and read back.
3. Simulate a write failure or request retry; observe state before/after and define a handling policy.
4. Delete a conversation via `clear` after permission checks; if companion vector/media data exists, verify the supplementary deletion flow.

**Pass criterion:** data is saved in the right place for the right owner, persists according to policy, and does not create unintended duplicate records on errors.

## 14. Review Questions

1. Why is calling `ChatMemory.add(...)` insufficient for an arbitrary `ChatClient` to remember history?
2. How does calling `ChatMemory.get(...)` and passing the result into `.messages(...)` differ from configuring `MessageChatMemoryAdvisor`?
3. Does `ChatMemoryRepository`'s role change when switching from manual writes to an Advisor?
4. Why should you not call `add` yourself for the same chat turn when a memory Advisor also handles that turn?
5. Can you combine importing history with `add` and handling new turns with an Advisor? Under what conditions?
6. Does `maxMessages(12)` limit messages, conversation turns, or tokens?
7. Why can an Advisor never replace conversation ID ownership checks?
8. If the model has answered yet the repository fails to write, how might the two approaches handle the error?
9. Why is a standard memory Advisor not synonymous with semantic memory in a `VectorStore`?
10. To verify correctness, what must you inspect beyond the model's answer?

**Key points to remember:** `ChatMemory.add/get/clear` is the **memory manipulation API**; `MessageChatMemoryAdvisor` is the **mechanism integrating memory into the `ChatClient` call lifecycle**. Choose one place responsible for writing each chat turn, pass the right conversation ID, enforce permissions on the backend, and measure both persisted data and the context sent to the model. Both approaches equally require retention policies, security, cost control, and consistent error handling.
