# Distinguishing Deleting from Memory Storage vs. Only Trimming Sent Context in Spring AI

## 1. Same “Message Window,” Two Very Different Outcomes

A conversational assistant has exchanged 100 messages with a user, yet on the next turn sends only the 12 most recent messages to the model. At that point, **have the remaining 98 messages been deleted from storage, or do they still exist while temporarily omitted from the prompt?**

These are two distinct ways of managing data in terms of architecture, behavior, and data-protection obligations:

- **Window trimming at storage memory (retention/eviction):** older messages no longer belong to the message set maintained by `ChatMemory` in its corresponding repository. When a write triggers an overflow, the window mechanism can remove older messages from the stored state.
- **Trimming context when calling the model (prompt-time trimming):** the original history remains stored in an authoritative repository; the application merely **selects a subset** of history to send to `ChatModel` for the current turn.

What the model sees may look identical, but future retrievability, storage cost, data deletion rights, and consistency **differ fundamentally**.

This lesson belongs to the **Message Window** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module covers managing conversational context in Spring AI using `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors; practicing reading/writing history, window limits, supplementing semantic retrieval via a Vector Store, and controlling privacy, cost, and consistency.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **stored history**, **history returned by `ChatMemory`**, and **context received by the model**.
2. Explain how `MessageWindowChatMemory` limits history and why it is not merely a prompt-slicing operation.
3. Design a context-trimming mechanism while retaining a complete conversation record when business requirements demand it.
4. Evaluate choices across privacy, retention policies, token budgets, and infrastructure costs.
5. Verify whether messages were actually removed from the repository or only omitted from the prompt.
6. Recognize common mistakes when combining Memory Advisors, transcript archives, summaries, and a Vector Store.

## 2. Three Data Scopes to Keep Separate

Imagine a system with three related datasets:

| Scope | Definition | Who Controls It? | Guaranteed Complete? |
| --- | --- | --- | --- |
| **Original transcript** | Exchanges actively persisted by the application as the system record | A dedicated history storage layer if designed by the application | Can be complete, depending on capture and deletion policies |
| **`ChatMemory` state** | `Message` objects the application can read by `conversationId` via the memory API | `ChatMemory` and `ChatMemoryRepository` | No; may retain only the latest window |
| **Prompt sent to model** | Messages/instructions/context selected for a single call | `ChatClient`, Advisors, and context assembly logic | Typically a subset of available data |

**Not every application has three independent layers.** If you only deploy `MessageWindowChatMemory` over a single repository, that repository's message set may be the only history stored for `ChatMemory`. If you want to both keep full history and send only a subset, the application must **additionally design a transcript storage mechanism** or a custom `ChatMemory` with rules for full persistence and bounded retrieval.

Two misleading equations to reject:

```text
"Not in the prompt"        != "Deleted from storage"
"Not in ChatMemory.get"    != "Deleted from every storage location"
```

Conversely, if you have confirmed that the sole repository is trimmed on write and there is no other archive, copy, index, or backup, then old data is no longer retrievable through that repository.

## 3. Two Processing Flows: Trimming on Write vs. Trimming on Read

### 3.1. Trimming the Memory Window on Write

```mermaid
flowchart TD
    A[Receive new conversation turn] --> B[ChatMemory reads existing state]
    B --> C[Append new messages]
    C --> D{Exceeds maxMessages limit?}
    D -->|Yes| E[Apply window retention policy]
    D -->|No| F[Keep full valid state]
    E --> G[ChatMemoryRepository saves post-trim state]
    F --> G
    G --> H[ChatMemory.get on next turn]
    H --> I[Advisor appends remaining history]
    I --> J[ChatModel]
```

This is the mental model for **retention-bounded** memory. With `MessageWindowChatMemory` in Spring AI, the message limit is part of the **memory management policy**. When writing new messages, the window can remove older messages and update the state in `ChatMemoryRepository`; subsequent `get(conversationId)` calls return the currently retained set. Do not view `maxMessages` as a filter running only at the last second before calling the model.

Details regarding `SystemMessage` handling, window boundaries, and repository operations may vary by version/implementation; when guaranteeing whether data remains stored, verify the behavior of the deployed version **and inspect the repository itself**.

### 3.2. Trimming Only When Building the Prompt

```mermaid
flowchart TD
    A[Receive new conversation turn] --> B[Read original history from Transcript Store]
    B --> C[Select recent turns or within token budget]
    C --> D[Add system instruction and new question]
    D --> E[ChatModel sees only selected context]
    E --> F[Receive AssistantMessage]
    F --> G[Append question and reply to Transcript Store]
    G --> H[Transcript Store keeps history per retention policy]
```

In this strategy, operations like `history.subList(...)` or querying `LIMIT N` decide only **what enters the prompt**; they do not alter the full original history. A separate write path appends new messages to the long-term store, unless the application explicitly deletes them per policy.

Both diagrams can end up sending the same 6 messages to the model, yet in the second diagram you can still query 100 messages from the transcript store. Even without sending old history in the prompt, it still incurs storage costs, authorization requirements, and deletion obligations.

## 4. Concrete Data Example: 10 Messages and a Window of 6

Suppose a conversation has 5 successful turns. Each simple turn consists of one `UserMessage` and one `AssistantMessage`:

```text
Turn 1: U1 A1
Turn 2: U2 A2
Turn 3: U3 A3
Turn 4: U4 A4
Turn 5: U5 A5

Total: 10 messages (excluding system/tool)
```

After applying a 6-message limit, in a typical scenario without special message-retention constraints:

| Question | Window Applied on Save | Prompt-Time Context Trimming Only |
| --- | --- | --- |
| Which history is supplied to the model on the next turn? | `U3,A3,U4,A4,U5,A5` | Can be the same set `U3,A3,U4,A4,U5,A5` |
| What data remains in the store used as primary history? | May retain only the 6-message window | Still retains `U1,A1,...,U5,A5` |
| What does `get(conversationId)` of a windowed memory return? | Messages remaining in the window | Depends on adapter implementation; original transcript still has all 10 |
| Can turn 1's content be recovered from this store itself? | No, if the store evicted it and no other copy exists | Yes, if retention policy still permits |
| Are prompt token costs the same? | Possibly | Possibly |
| Have obligations to protect old data ended? | Only when data truly no longer exists anywhere within deletion scope | No; the old transcript still exists |

The table uses two **illustrative designs** and intentionally separates the “primary history store” from backups, logs, event stores, summaries, or Vector Stores. In a production system, inspect all locations holding copies to determine whether data has been completely deleted.

### Why Shouldn't You Say “Window of 6 = Three Turns”?

A single message can be very long, and a turn can contain tool calls, tool results, multiple replies, or system messages. `MessageWindowChatMemory`'s policy is based on **message count**, without automatically guaranteeing three complete Q&A pairs or a fixed token budget. If preserving full exchange turns or linked tool-call chains is mandatory, design selection logic aligned with the transaction structure.

## 5. What Component Is MessageWindowChatMemory Actually?

`MessageWindowChatMemory` is an implementation of `ChatMemory`; it applies a message window over the data managed by memory. `ChatMemoryRepository` is the layer responsible for persisting messages by `conversationId`. `MessageChatMemoryAdvisor` is the component that feeds the appropriate history into the `ChatClient` flow.

```java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemoryRepository repository = new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(6)
        .build();
```

In the configuration above:

- `repository` is where `ChatMemory` stores its data.
- `memory.add(conversationId, messages)` applies the memory update policy, potentially evicting old messages when exceeding the limit.
- `memory.get(conversationId)` retrieves the messages **currently retained by memory**; it does not guarantee returning the entire lifetime history of the conversation.
- `maxMessages(6)` is not `maxTokens(6)`, nor does it mean “six messages are sent while the store surely keeps everything”.
- An in-memory repository does not preserve data across application restarts. Durability depends on the configured repository type.

When switching to a persistent repository such as JDBC, `MessageWindowChatMemory` remains the class enforcing the window policy. **Switching from in-memory to JDBC does not automatically turn windowed memory into a permanent transcript archive.**

### An Exception to Watch: SystemMessage

Some window implementations have special rules to preserve or replace system messages. Therefore, do not assert that given `maxMessages`, **the exact N newest messages by timestamp** are always kept in every case. When investigating deletion behavior, inspect message types, how system messages are managed, and the Spring AI version in use.

## 6. Example A: Windowed Memory Attached to ChatClient

Configuration using the Spring AI 1.x API, assuming `ChatClient.Builder` and model dependencies are already present in the environment:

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
class BoundedMemoryConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(6)
                .build();
    }

    @Bean
    ChatClient boundedChatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("You are a Spring AI learning assistant; respond in English.")
                .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

class ConversationService {

    private final ChatClient chatClient;

    ConversationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    // Caller must verify conversationId ownership before invoking.
    String reply(String conversationId, String text) {
        return chatClient.prompt()
                .user(text)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId
                ))
                .call()
                .content();
    }
}
```

Here the Memory Advisor automatically reads/writes messages via `ChatMemory`. **With only this repository, the application has not implemented an independent long-term transcript store.** Do not expect to retrieve every past utterance from `ChatMemory.get(...)` once the threshold is exceeded.

### Observing the Result

After each successful turn, you can read the remaining stored message count via the API:

```java
String id = "demo-window";
int currentMessages = memory.get(id).size();
System.out.println("Messages in ChatMemory: " + currentMessages);
```

This example is only for observation in a test environment. In practice, to prove data was deleted **from the repository**, inspect the database/repository according to actual implementation behavior rather than concluding solely from the message count returned by a wrapper that might filter on read.

## 7. Example B: Saving Full Transcripts, Selecting a Window Only at Model Call Time

If business logic needs to query, export, audit, or reprocess full history within permitted retention periods, separate the long-term transcript store from the context selection step.

Illustrative design:

```text
Authenticated Request
    |
    +--> TranscriptStore.read(conversationId)  [full history permitted for retention]
    |        |
    |        +--> ContextSelector.select(...)   [only messages needed to send]
    |                      |
    |               ChatModel / Prompt
    |
    +<-- AssistantMessage
             |
             +--> TranscriptStore.append(user + assistant)
```

The code sample below uses `TranscriptStore` as an **application-defined custom interface**, not a built-in Spring AI class. To keep the snippet brief and emphasize context selection, `lastMessages(...)` selects by count; in production, account for token budgets, message pair ordering, and tool message integrity.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

// Custom interface implemented by the application over a persistent store.
interface TranscriptStore {
    List<Message> read(String conversationId);
    void append(String conversationId, List<Message> messages);
}

class FullTranscriptAssistant {

    private final ChatModel model;
    private final TranscriptStore transcriptStore;

    FullTranscriptAssistant(ChatModel model, TranscriptStore transcriptStore) {
        this.model = model;
        this.transcriptStore = transcriptStore;
    }

    String reply(String conversationId, String question) {
        // Calling layer must authenticate and authorize conversationId.
        List<Message> persisted = transcriptStore.read(conversationId);
        int start = Math.max(0, persisted.size() - 6);
        List<Message> recent = persisted.subList(start, persisted.size());

        List<Message> prompt = new ArrayList<>();
        prompt.add(new SystemMessage(
                "You are a Spring AI learning assistant; respond in English."
        ));
        prompt.addAll(recent);
        UserMessage currentQuestion = new UserMessage(question);
        prompt.add(currentQuestion);

        ChatResponse response = model.call(new Prompt(prompt));
        AssistantMessage answer = response.getResult().getOutput();

        // Append only the new turn; do not overwrite the full transcript.
        transcriptStore.append(
                conversationId, List.of(currentQuestion, answer)
        );
        return answer.getText();
    }
}
```

**Key significance:**

- `persisted` still holds the full history kept by the store, e.g., 100 messages.
- `recent` is only the slice used to assemble the `Prompt`; `subList(...)` does not delete data in `TranscriptStore`.
- After the reply, `append(...)` adds the new messages, **without replacing the transcript with `recent`**.
- The snippet **does not attach a Memory Advisor**; the application orchestrates reading/prompt assembly/saving itself to prevent duplicate writes.
- `append` must be implemented according to the application's durability, error handling, and idempotency policies. A method named `append` does not by itself guarantee atomicity or consistency under concurrent load.

In production, query only the needed portion of history (by turn, token, or time) directly at storage rather than always loading tens of thousands of messages and slicing in JVM heap. If full transcripts must still be retained, expose a separate API to read them with pagination and explicit access control.

### What If You Still Want to Use ChatClient/Advisor?

You can write a custom `ChatMemory` or a coordinating Advisor that reads the transcript, selects only the messages needed to build the prompt, and never deletes the full record. The design emphasis is separating the **write policy** (append/retention of the store) from the **read policy** (context selection per call). Ensure the Advisor in use does not simultaneously write/trim into the original transcript store in a way that violates full-retention goals.

## 8. Comparing Design Decisions

| Criterion | Trim/Delete State in ChatMemory Repository | Trim Prompt Only, Keep Full Transcript |
| --- | --- | --- |
| When are messages removed from the active set? | When updating memory per the window policy | When selecting context for each call |
| Original history store | May keep only the window; old entries evicted from this store | Retained according to an independent retention policy |
| Ability to recover very old turns | No, if evicted and no other store exists | Yes, while records remain and caller is authorized |
| Tokens sent to model | Can be reduced | Can be reduced equivalently |
| Storage cost | Generally lower in the windowed memory store | Higher due to keeping extensive transcripts |
| Prompt read cost | Simple if memory is already bounded | Requires efficient querying/context selection |
| Supports full history auditing | Insufficient without an archive | Better suited, though requires governing retention and access |
| Data deletion rights | Deleting from window store does not prove all copies are deleted | Must delete across archive and all replicas/indexes |
| Long-term summarization/RAG | Requires supplemental design since old messages may be lost | Can be built from permitted stored transcripts |
| Implementation complexity | Lower if only short-term memory is needed | Higher: durable storage, querying, authorization, retention |

**There is no single right choice for every application.** A simple Q&A chatbot may only need windowed memory, whereas a customer support system requiring conversation audits usually needs a separate transcript archive with an explicit retention policy.

## 9. How Does Prompt-Time Trimming Differ from “Summarize and Overwrite”?

There are at least three ways to shrink context volume:

1. **Omit from prompt:** retain the original transcript, but do not send certain old messages. This is **selective trimming**.
2. **Summarize for sending:** retain or retrieve original history, generate a summary, and send only the summary plus the recent window. Summaries require provenance/timestamps and may contain errors or miss details.
3. **Summarize and replace stored data:** delete or overwrite detailed messages in the store with the summary. This is **storage-state mutation** and can lose the ability to recover verbatim conversation records.

All three can yield short prompts, yet only the first two **can** preserve the original record if retention policies do not delete it.

Another risk: information removed from recent history might still appear in a summary or Vector Store retrieval results. Therefore, “no longer in the message window” does not mean the model **cannot** see that data through another context channel.

## 10. Interaction with Vector Store and Semantic Memory

`ChatMemoryRepository` primarily serves history by `conversationId` and message order; a Vector Store serves retrieval of semantically relevant knowledge chunks. They can be combined, yet they are **different stores with different data lifecycles**.

For example, the assistant may have forgotten within the window that the user picked PostgreSQL on the first turn. If the application previously saved that decision as semantic knowledge, querying “Which database did I choose earlier?” can retrieve the memory snippet “chose PostgreSQL” even though old `UserMessage` entries were evicted from `MessageWindowChatMemory`.

```mermaid
flowchart LR
    A[User asks current question] --> C[Context Builder]
    M[Recent ChatMemory] --> C
    V[Vector Store: relevant authorized knowledge] --> C
    S[System instructions] --> C
    C --> P[Token-bounded Prompt]
    P --> L[ChatModel]
```

Notes:

- Trimming `MessageWindowChatMemory` does not automatically delete embeddings or documents in the Vector Store.
- Simply dropping a vector memory snippet from a search result is **not** deleting it from the Vector Store.
- To “forget” information upon a valid user request, inspect repositories, transcript archives, summaries, semantic memory, caches, logs, and backups according to defined retention/deletion workflows.
- Retrieved data may be outdated or contradict newer user statements; inject it into the prompt only as reference data, with tenant/permission filtering and preference for updated facts when appropriate.

## 11. Impact on Cost and Performance

### 11.1. Model Tokens and Latency

Model call cost depends on the actual tokens entering the prompt and output tokens generated, not solely on how many rows a repository holds. If both designs send 6 similar messages, the cost of **the history portion sent to the model** may be nearly identical.

Budgeting must account for the whole prompt:

```text
Input tokens = system instructions
             + selected history
             + summary and RAG data (if any)
             + current question
             + format/tool/multimodal overhead
```

`maxMessages(6)` is only a **message-count** limit, not a guarantee that the model receives at most a fixed number of tokens. A single `UserMessage` can contain a document thousands of tokens long. If there is a strict token budget, measure/estimate tokens per model and reserve headroom for output.

### 11.2. Datastore and Query Costs

- **Trimming at repository:** fewer records in conversation memory, faster reads, and less storage if no other store exists.
- **Keeping full transcripts:** consumes storage space, backups, encryption, access control, paginated queries, and retention-policy cleanup.
- **Semantic retrieval:** adds embedding generation, vector storage, and query costs, while enabling relevance-based recall of older knowledge.
- **Summarization:** adds model-call or algorithmic summarization costs, alongside the need to control content drift.

Do not optimize solely on the number of messages inside the prompt. If every turn loads years of full history and then calls `subList(...)`, the application still pays query, bandwidth, and heap costs; bound results at the database or create appropriate indexes.

## 12. Privacy: “Not Sent” and “Deleted” Are Different Legal/Technical Concepts

When a user asks to “forget previous information,” the application must identify the goal of the request:

- **Do not use in upcoming responses:** stop injecting the relevant info into prompts, summaries, or retrieval. The info may still remain stored under retention policy.
- **Delete stored data:** execute deletion workflows across every store within deletion scope, including ChatMemoryRepository, transcript archives, summary/vector indexes, and derived data; handle backups per policy and applicable legal requirements.
- **End conversation session:** you can call `chatMemory.clear(conversationId)` to clear the conversation's memory state within the implementation's scope; it does not automatically delete other storage systems.

Architecturally, **prompt-time trimming alone does not satisfy a storage deletion request**. Conversely, **deleting a window from ChatMemoryRepository does not prove all related data is gone** if logs, archives, vectors, or backups exist.

### Example with Sensitive Data

A user once supplied a bank account number, and later the conversation grew long enough that the message dropped out of the prompt. If the transcript archive still keeps it verbatim, the data still needs protection as retrievable personal information. If a semantic memory extracted that info, deleting the message from ChatMemory alone is insufficient.

Baseline controls include authorization by `conversationId` and tenant, data minimization, encryption where appropriate, retention limits, masking sensitive data in logs, and verifiable deletion workflows.

## 13. Consistency Under Retries, Errors, and Concurrent Conversations

Both write-time trimming and read-time trimming need rules for handling exceptional cases.

| Scenario | When Trimming in ChatMemory | When Keeping Full Transcript and Trimming Prompt |
| --- | --- | --- |
| Model call fails | Input state may or may not already be saved, depending on Advisor | Must decide whether to record failed requests or only valid responses |
| Data write fails | Next turn may miss the reply | Transcript misses a turn or has a partial record if append lacks atomicity |
| Two requests with same conversationId | Both may read stale history; update order becomes unpredictable | Both may select the same snapshot, then append overlapping entries |
| Client retries | Risk of duplicating UserMessage/AssistantMessage | Also risks duplicate appends |
| Stream interrupted | Post-stream memory state depends on Advisor/implementation | Must explicitly define whether partial responses are appended |
| Window policy changed | Previously evicted data does not automatically return | Can select a larger window if the archive still holds the data |

For products requiring strict ordering, serialize processing by `conversationId` or use a versioning/checkpoint mechanism. Use `requestId`/idempotency keys at the business layer to detect retries; `conversationId` is a conversation key and **must not replace** request deduplication keys.

If you want to store full transcripts while still using an auto-writing Memory Advisor, ensure there is **one primary write path** or use controlled synchronization. Letting the Advisor write to `ChatMemory` while also appending to an archive can be valid if those serve **two distinct storage purposes**, provided ordering, per-side failure modes, and data reconciliation procedures are defined.

## 14. Testing Procedure to Distinguish Real Deletion from Prompt Hiding

A reliable test must observe at least three places:

1. **Prompt sent to ChatModel:** verify the actual assembled message list, avoiding logging full sensitive data.
2. **`ChatMemory.get(conversationId)` API result:** shows what memory returns, though a wrapper may filter on read.
3. **Underlying datastore the application treats as authoritative:** query the repository/transcript store directly through valid methods to see whether old messages still exist.

### Test Scenario

Suppose we use `conversationId = "window-test-A"`, running 5 successful Q&A turns (10 messages) with `maxMessages(6)`:

| Check | Result to Verify | Valid Conclusion |
| --- | --- | --- |
| After 2 turns, inspect `ChatMemory.get(id)` | Contains messages from both turns per policy | Memory is retaining recent history |
| After 5 turns, inspect `ChatMemory.get(id)` | Only the matching window remains, possibly with message-type exceptions | Memory enforces a message-count limit |
| Query `MessageWindowChatMemory`'s repository | Are older messages gone or still in the repository? | Shows how the policy actually updates storage |
| Query transcript archive (if present) | Do U1/A1 still exist? | Confirms whether an independent history record is maintained |
| Inspect generated prompt | Which messages were actually sent to the model? | Confirms context trimming works properly |
| Try increasing limit from 6 to 12 | Can U1/A1 be read back again? | Recoverable only if original data still exists |

**Testing mistake:** merely asking the chatbot “Do you remember my first sentence?” and concluding data was deleted. The model might answer by guessing, via another summary/RAG source, or fail to recall despite an intact repository. Verify storage and prompt state through technical inspection.

### Putting Both Strategies Side by Side

**Experiment A — bounded memory:**

```java
ChatMemory boundedMemory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(6)
        .build();
```

After write turns, call `boundedMemory.get(id)` and inspect the underlying repository. Watch for special rules for `SystemMessage` if present.

**Experiment B — prompt-time trimming:**

```java
List<Message> fullHistory = transcriptStore.read(id);
int start = Math.max(0, fullHistory.size() - 6);
List<Message> selectedForPrompt =
        fullHistory.subList(start, fullHistory.size());

// Do not call delete, replace, or saveAll with selectedForPrompt.
// The original transcript remains managed by the storage layer.
```

After the call, query `transcriptStore.read(id)` again to prove `fullHistory` still exists. If custom code accidentally uses `selectedForPrompt` to overwrite the archive, the design has turned into **storage-state trimming**, even if the function is named `trimPrompt`.

### Acceptance Criteria

- Only the matching `conversationId` reads its properly scoped history; different IDs have no cross-data.
- You can clearly identify which copy is long-term storage, which is windowed memory, and which is the prompt.
- When changing window limits, data is recoverable only if the source store still holds the original.
- When deletion is requested, results are verified across every store/index in scope.
- Test logs do not expose full sensitive transcripts.

## 15. When Should You Choose Which Approach?

### Case A: Short-Term Practice Assistant

Users study a topic within one session, with no need to retrieve every past question. `MessageWindowChatMemory` with a suitable limit can suffice to help the model remember recent turns and bound memory state. Clearly state retention limits and do not promise full transcript archival when none exists.

### Case B: Customer Support Requiring History Audits

The application requires authorized staff to inspect past conversations or export history under internal regulations. This calls for a transcript store with durable persistence/retention policies, while the prompt selects only the messages needed per turn. Windowed `ChatMemory` may be used **alongside** it for short-term recall, but must not be mistaken for an archive.

### Case C: Long-Term Assistant Remembering Decisions

The application needs to remember “the user previously chose Option B” weeks later. You can combine a transcript archive, summarization, and an access-controlled Vector Store; on model calls, select only relevant parts and enforce a token budget. The design must protect old data, resolve contradictions, and execute deletion rights across all related stores.

### Short Decision Framework

Before selecting a mechanism, answer four questions:

1. **Do you need to retrieve old messages verbatim?** If yes, do not use windowed memory as the sole full-history store.
2. **Does a “forget” request mean stop using as context or delete stored data?** The two goals require two different mechanisms.
3. **How much context does the model need for one turn?** Bound by tokens and relevant messages, not just turn count.
4. **Where else do old messages exist?** Consider archives, logs, caches, summaries, vector indexes, and backups.

## 16. Self-Check Exercises

1. A `MessageWindowChatMemory` has `maxMessages(6)`, and you want to recover the very first utterance after 50 turns. Why is simply raising `maxMessages` to 100 insufficient if old data was already evicted from the repository?
2. If a `TranscriptStore` holds 1,000 messages yet the application sends only the 10 most recent messages to `ChatModel`, what has been trimmed and what has not been deleted?
3. When `ChatMemory.get(id)` returns only 6 messages, why must you still inspect the repository and replica stores before claiming the system has “forgotten” the data?
4. What differs between **omitting from prompt**, **summarizing while keeping the original**, and **summarizing and overwriting the original**?
5. Why does `maxMessages(12)` not guarantee the prompt stays under a 4,000-token budget?
6. If a user requests deletion of personal information, does removing the message from the recent window satisfy a full deletion request?
7. In a multi-user application, why do both `TranscriptStore` and `ChatMemory` need `conversationId`/tenant boundaries and authorization?
8. If two concurrent requests pick the same history snapshot, what can happen to the ordering of appended transcripts?
9. If a Vector Store already stored a memory snippet from an old message, why is deleting only from `MessageWindowChatMemory` insufficient?
10. In the prompt-time trimming example, what happens if a developer replaces `append(newMessages)` with `replaceAll(selectedForPrompt)`?

## 17. Principles to Remember

**A message window can exist at two distinct layers: the memory storage layer and the model context-selection layer.** `MessageWindowChatMemory` enforces `ChatMemory`'s bounded message-count policy; when the limit is exceeded, old messages may no longer exist in the repository managed by that memory. Conversely, prompt-time trimming merely selects a subset of history to send; the original transcript store remains intact unless the application actively deletes or overwrites it.

When using `ChatMemoryRepository`, Memory Advisors, and `ChatClient`, always identify the **authoritative data source**, **when trimming occurs**, **how prompts are selected**, **where copies are stored**, and **deletion workflows**. Trimming prompts reduces tokens, while limiting storage caps memory state; the two can complement each other, yet cannot substitute for one another. Concluding “data has been deleted” is justified only after verifying every relevant datastore according to system policy.
