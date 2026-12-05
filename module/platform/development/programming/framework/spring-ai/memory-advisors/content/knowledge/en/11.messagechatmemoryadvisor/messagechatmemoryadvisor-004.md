# When Questions and Answers Are Saved in the Advisor Lifecycle

## 1. The Problem: Why Does Memory Write Timing Matter?

A programming study assistant built with Spring AI receives a request: “I am learning Java 21. Please explain records.” The application attaches `MessageChatMemoryAdvisor` to `ChatClient` so subsequent calls can use what was exchanged. An important question arises: **when is the newly sent question written to memory, and when is the assistant's response written?**

If you only observe the state after a successful call, it is easy to assume both messages are stored **at the same time** after the model responds. However, in Spring AI 2.1's `MessageChatMemoryAdvisor` implementation, they are written **in two separate phases**:

- **Before calling the model**, the `before(...)` step loads prior context, builds the prompt, and **writes the new user message** to `ChatMemory`.
- **After the processing chain returns a response**, the `after(...)` step **writes the assistant's response messages** to `ChatMemory`.

This directly affects memory state when the model errors, a request is cancelled, the system retries, or two requests share a conversation ID. This lesson in the **MessageChatMemoryAdvisor** chapter of the **SPRING_AI_MEMORY_ADVISORS** module examines this entire lifecycle—from `ChatClient` to `ChatMemoryRepository`—along with context window limits, differences from a Vector Store, and safeguards for privacy, cost, and consistency.

**After this lesson, you will be able to:**

1. Accurately describe the sequence **read memory → build prompt → save question → call model → save answer**.
2. Explain the behavior of `before` and `after` when `call()` succeeds, fails, or streams.
3. Verify the sequence using a `ChatMemory` wrapper that logs read/write events rather than guessing solely from model answers.
4. Distinguish messages **already written**, messages **sent to the model**, and messages **still within the memory window**.
5. Analyze the effects of `conversationId`, `MessageWindowChatMemory`, `ChatMemoryRepository`, tool calling, retries, and concurrent requests.
6. Know when to use a dedicated business history store or migrate to `SessionAdvisors` in newer Spring AI versions.

> **Version note:** Hands-on examples use the `ChatMemory` and `MessageChatMemoryAdvisor` APIs of Spring AI 2.0–2.1. Starting in **2.1.0**, the legacy Chat Memory API is marked *deprecated* and planned for removal in **3.0.0** in favor of Session Memory. When verifying exact behavior, check your application's dependency version against the source code of that exact version.

## 2. Components in a Single Call

`MessageChatMemoryAdvisor` is an Advisor that uses role-bearing `Message` objects to inject prior conversation into the prompt. It differs from `VectorStoreChatMemoryAdvisor`: the latter retrieves relevant content from a Vector Store and adds it as contextual text. With `MessageChatMemoryAdvisor`, messages in memory retain types such as `UserMessage` and `AssistantMessage`.

| Component | Responsibility in This Lesson |
| --- | --- |
| `ChatClient` | Builds the request and orchestrates the Advisor chain before/after the model. |
| `MessageChatMemoryAdvisor` | Loads past messages, prepares the prompt, writes the new message in `before`, and writes the response in `after`. |
| `ChatMemory` | Provides `get`, `add`, and `clear` by `conversationId`; decides which messages are retained. |
| `MessageWindowChatMemory` | Windowed implementation retaining a recent number of messages, with a dedicated policy for `SystemMessage`. |
| `ChatMemoryRepository` | Stores and reads message state requested by memory; may use RAM, JDBC, or NoSQL. |
| `ChatModel` | Executes the inference request to generate a response. |

A single `ChatClient` bean can be reused across many users. **Each request's `conversationId`** determines which memory partition the Advisor reads from and writes to. An ID does not prove ownership on its own; the application must authorize the user before using it.

## 3. Timeline Diagram of a Successful Turn

Simple case: a request contains one `UserMessage`, the model returns one `AssistantMessage`, with no tool calls and no errors.

```mermaid
sequenceDiagram
    autonumber
    participant App as Application
    participant Client as ChatClient
    participant Advisor as MessageChatMemoryAdvisor
    participant Memory as ChatMemory
    participant Model as ChatModel
    App->>Client: prompt().user(U1).advisors(id).call()
    Client->>Advisor: before(request)
    Advisor->>Memory: get(id)
    Memory-->>Advisor: Memory before this turn (M0)
    Note over Advisor: Build prompt from M0 and U1
    Advisor->>Memory: add(id, U1)
    Note over Memory: U1 is already saved before the model runs
    Advisor->>Model: Prompt = M0 + U1
    Model-->>Advisor: ChatResponse containing A1
    Advisor->>Memory: add(id, A1)
    Advisor-->>Client: after(response)
    Client-->>App: Response content A1
```

The sequence above is based on the `before(...)` and `after(...)` implementation in the Spring AI source code; it is not an absolute guarantee that every custom Advisor follows identical save rules. When caching Advisors, retries, or tool calling are present, “returning a response” can pass through multiple intermediate steps before reaching `after`.

### 3.1. State Table Within a Single Turn

Assume `M0 = [U0, A0]` and memory still has room:

| Timestamp | Operation | Memory Contents | Has Model Been Called? |
| --- | --- | --- | --- |
| T0 | Before `ChatClient` receives the new request | `[U0, A0]` | No |
| T1 | `before` calls `get(id)` | `[U0, A0]` | No |
| T2 | `before` builds prompt then calls `add(id, U1)` | `[U0, A0, U1]` | No |
| T3 | Advisor chain calls model | `[U0, A0, U1]` | In progress |
| T4 | Model returns `A1`, `after` calls `add(id, A1)` | `[U0, A0, U1, A1]` | Response received |
| T5 | `call().content()` completes successfully | `[U0, A0, U1, A1]` | Completed |

If `MessageWindowChatMemory.maxMessages` is too small, older messages may be evicted **at T2** or **at T4**. Thus `get(id)` mid-turn can differ from `get(id)` after the turn, even though both queries use the same conversation ID.

## 4. `before(...)`: Load Context, Build Prompt, Then Save Question

In Spring AI 2.1's `MessageChatMemoryAdvisor` source code, the `before` handler logically performs these steps:

1. Extract `conversationId` from the request's **Advisor context**.
2. Call `chatMemory.get(conversationId)` to load messages retained from earlier turns.
3. Read the messages already present in the current prompt.
4. Merge past messages into the prompt if not already present, avoiding re-injecting the full memory list redundantly; place `SystemMessage` first when present.
5. Create a new request with the augmented prompt.
6. Extract the **last user or tool response message** from the processed request and call `chatMemory.add(conversationId, message)`.
7. Pass the request to the next Advisor and eventually the model.

A **condensed pseudocode** snippet focusing on read/write timing:

```java
ChatClientRequest before(ChatClientRequest request) {
    String id = conversationIdFromAdvisorContext(request);

    List<Message> oldMessages = chatMemory.get(id);
    ChatClientRequest enriched = combineWithoutDuplicateHistory(
            request, oldMessages);

    Message currentMessage = enriched.prompt()
            .getLastUserOrToolResponseMessage();
    chatMemory.add(id, currentMessage); // BEFORE the model call

    return enriched;
}
```

This is **illustrative pseudocode**, not exact Spring AI signatures or constructors; consult the official source code in the references.

### 4.1. Why Read Memory **Before** Writing the New Question?

The prompt being built **already contains the new question** from `ChatClient.prompt().user(...)`. If the Advisor added the new question to memory first and then read all of memory to assemble the prompt, it would risk putting the same question into the prompt **twice**. The sequence `get → build prompt → add` prevents this logic bug in normal flows.

Example:

```text
Memory before turn 2: [USER: "I am learning Java 21.", ASSISTANT: "Noted."]
New request:          USER: "Which Java version am I learning?"
Prompt to model:      first USER + first ASSISTANT + new USER
Memory after before:  first USER + first ASSISTANT + new USER
```

The new question still appears in the prompt sent to the model, **not because it was just read from the repository**. It was part of the incoming request; the `add` operation saves it for subsequent turns.

### 4.2. Question Saved Before Response: Practical Implications

This is the easiest point to overlook. Once `before` finishes, the application can already read back the question via `chatMemory.get(id)` **even before the model replies**.

If the model times out or throws an exception after T2, the normal `after` step will not execute successfully and **no corresponding reply is recorded**. Memory can end up in the state:

```text
[previous turn USER, previous turn ASSISTANT, current turn USER]
```

That state is valid given execution order, yet it is not a “complete turn exchange.” The application must decide how to handle unanswered questions depending on the feature: keep to continue processing, display an error, record a failed status in business history, or start a controlled new turn.

### 4.3. Not Every Message in the Prompt Is Automatically Saved

`before` selects `getLastUserOrToolResponseMessage()`, rather than calling `add` on the **entire prompt**. A `SystemMessage` created by `ChatClient.defaultSystem(...)` or injected RAG documents **do not automatically become records in `ChatMemory` just because they appeared in the prompt**.

Similarly, if the application passes multiple messages in a single request via `messages(...)`, do not assume the Advisor will save that entire list. To reliably record all input events, use an explicit history storage mechanism or Session Memory as required.

## 5. `after(...)`: When Is the Answer Saved?

In a successful synchronous flow, `after` receives `ChatClientResponse` after the inner Advisor chain produces a response. The source code reads `chatResponse().getResults()`, extracts `getOutput()` from each generation, and adds those output messages to `ChatMemory` for the corresponding conversation.

Condensed algorithm:

```java
ChatClientResponse after(ChatClientResponse response) {
    List<Message> assistantMessages = response.chatResponse() == null
            ? List.of()
            : response.chatResponse().getResults().stream()
                    .map(generation -> (Message) generation.getOutput())
                    .toList();

    chatMemory.add(
            conversationIdFromAdvisorContext(response),
            assistantMessages); // AFTER the response is generated

    return response;
}
```

This is **simplified code to illustrate the lifecycle**. The key point is that assistant persistence happens after `ChatClientResponse` is produced, not in `before`. When the model returns multiple generations, `after` can write multiple output messages depending on how the model/Advisor is configured; do not assert that every call always produces exactly one `AssistantMessage`.

### 5.1. “After the Model Returns” Differs from “After the Application Receives Content”

While `after` runs, response content has been generated in the pipeline, yet the application-side `chatClient.prompt()...call().content()` call **has not necessarily completed**. If `chatMemory.add(id, assistantMessages)` fails due to a database outage, the caller may receive an error even though the model already generated an answer.

This creates a production edge case to design for: the model incurred cost, yet the user did not receive a successful response and the system did not finish saving state. Retrying the **entire** request can create a duplicate question or a different answer.

### 5.2. Case Where `ChatClientResponse.chatResponse() == null`

`after` has a branch for responses without a `ChatResponse`: it makes the output list **empty**, instead of fabricating an answer. The exact behavior of `chatMemory.add(id, List.of())` depends on the memory implementation; either way, **there is no valid `AssistantMessage` to write** from an empty response.

The application must not treat “`after` ran” as proof that a substantive answer exists. Inspect the response, retained messages, and actual business state.

## 6. Hands-On: Observing Write Timing with TrackingChatMemory

The following example **logs message types and counts**, without logging raw message text. We wrap a real `ChatMemory` with `TrackingChatMemory` to observe the order of `get` and `add` while the Advisor executes. No modification to Spring AI source code is needed.

### 6.1. Event Tracking Wrapper Class

```java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class TrackingChatMemory implements ChatMemory {

    private final ChatMemory delegate;

    public TrackingChatMemory(ChatMemory delegate) {
        this.delegate = delegate;
    }

    @Override
    public void add(String conversationId, List<Message> messages) {
        String types = messages.stream()
                .map(m -> m.getMessageType().name())
                .collect(Collectors.joining(", "));

        System.out.printf(
                "[MEMORY] add id=%s, count=%d, types=[%s]%n",
                conversationId, messages.size(), types);

        delegate.add(conversationId, messages);
    }

    @Override
    public List<Message> get(String conversationId) {
        List<Message> result = delegate.get(conversationId);
        System.out.printf(
                "[MEMORY] get id=%s, count=%d%n",
                conversationId, result.size());
        return result;
    }

    @Override
    public void clear(String conversationId) {
        System.out.printf("[MEMORY] clear id=%s%n", conversationId);
        delegate.clear(conversationId);
    }
}
```

`ChatMemory` has a default overload `add(String, Message)`; it delegates to `add(String, List<Message>)`. Thus both the question write in `before` and the assistant write in `after` pass through this wrapper class.

### 6.2. Attaching to ChatClient via defaultAdvisors

In a Spring Boot app with a configured `ChatModel`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AdvisorLifecycleConfig {

    @Bean
    ChatMemory chatMemory() {
        ChatMemory delegate = MessageWindowChatMemory.builder()
                .maxMessages(10)
                .build();
        return new TrackingChatMemory(delegate);
    }

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
```

This example uses the default in-memory repository for easy experimentation. You can pass a JDBC/NoSQL `ChatMemoryRepository` to `MessageWindowChatMemory` to observe persistent state across restarts; the Advisor before/after pipeline remains conceptually the same.

### 6.3. Calling Two Turns and Inspecting Output

```java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LifecycleRun {

    @Bean
    CommandLineRunner showLifecycle(ChatClient chatClient, ChatMemory memory) {
        return args -> {
            String id = UUID.randomUUID().toString();
            System.out.println("conversationId=" + id);

            String first = chatClient.prompt()
                    .user("I am learning Java 21.")
                    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
                    .call().content();
            System.out.println("Turn 1 complete: " + first);

            String second = chatClient.prompt()
                    .user("Which Java version am I learning?")
                    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
                    .call().content();
            System.out.println("Turn 2 complete: " + second);

            System.out.println(
                    "Total messages currently retained: " + memory.get(id).size());
        };
    }
}
```

With a model returning one assistant message per call and no tools, an **illustrative** log sequence looks like:

```text
conversationId=<uuid>
[MEMORY] get id=<uuid>, count=0
[MEMORY] add id=<uuid>, count=1, types=[USER]
[MEMORY] add id=<uuid>, count=1, types=[ASSISTANT]
Turn 1 complete: ...
[MEMORY] get id=<uuid>, count=2
[MEMORY] add id=<uuid>, count=1, types=[USER]
[MEMORY] add id=<uuid>, count=1, types=[ASSISTANT]
Turn 2 complete: ...
[MEMORY] get id=<uuid>, count=4
Total messages currently retained: 4
```

Observations:

- In **each turn**, `get` occurs **before** `add` for `USER`.
- `add(USER)` occurs **before** the call finishes; `add(ASSISTANT)` appears **after a response arrives**.
- Turn two reads data from turn one because both use the same ID.
- The final `get` is explicitly called by **the inspection code after the two turns**, not by the Advisor.

Exact output depends on the Spring AI version, model, Advisor chain, and memory limits. Console logging here is strictly for learning; production must restrict logged metadata and govern log access.

## 7. Memory State on Errors or Retries

### 7.1. Model Fails After the Question Was Saved

Suppose the first request experiences:

```text
before: get(id) -> []
before: add(id, U1)
model : timeout / exception
after : did not complete successfully
memory: [U1]
```

This matters because **a message existing in memory does not mean the turn succeeded**. If the user clicks “retry” and the application resends the same question, `before` may read `U1` back and add `U1` again. Without business-layer safeguards, memory risks containing duplicates, advancing window eviction prematurely, or showing the model two identical questions.

A practical handling strategy:

1. Assign a `requestId` or idempotency key per message submission at the HTTP/service layer.
2. Track statuses such as `RECEIVED`, `PROCESSING`, `COMPLETED`, `FAILED` in a **business history** store instead of overloading `ChatMemory` with all business rules.
3. If the user retries with the same `requestId`, handle it under an explicit policy—for example returning the completed result or resuming in-progress work.
4. When cleaning up memory from a failed turn, act on a verifiable data source while preserving other turns; **do not blindly call `clear(id)`**, as that wipes the entire conversation's memory.

There is no **exactly-once** guarantee across `before → model → after` merely because `ChatMemoryRepository` is backed by a database. Writing to memory and calling a remote provider are separate systems that do not share an overarching transaction.

### 7.2. Failure When Writing the Question

If `chatMemory.get(id)` or `chatMemory.add(id, U1)` fails inside `before`, the downstream call may **never reach the model**. This is completely different from a provider error after `U1` was written. When investigating, clearly record whether the failure occurred at **READ**, **WRITE USER**, **MODEL**, or **WRITE ASSISTANT**.

### 7.3. Failure When Writing the Response in `after`

If the model successfully generates `A1` but the repository goes down before `add(id, A1)` completes, the application may not receive a successful response even though the provider processed it and incurred cost. On retry, you cannot assume the exact same `A1` will be reproduced. Systems should consider persisting responses keyed by `requestId` along with a compensation/reconciliation policy.

### 7.4. Quick Triage Table

| Failure Point | Could `UserMessage` Be Saved? | Could `AssistantMessage` Be Saved? | Remediation |
| --- | --- | --- | --- |
| Missing `conversationId` | No, because Advisor cannot obtain a valid ID. | No | Check request parameters. |
| `get(id)` fails | Typically no | No | Check repository and connectivity. |
| `add(id, user)` fails | Uncertain whether write succeeded | No | Inspect actual state; avoid blind retries. |
| Model timeout after `before` | **May already be saved** | Typically no | Record failed status and reconcile memory. |
| `add(id, assistant)` fails | Likely already saved | Uncertain | Inspect response/history and repository. |
| Entire pipeline succeeds | Yes | Yes, if response contains valid output | Check window and actual message count. |

**Note:** this table shows **possible states**. Memory implementations may evict old messages, repositories may fail after partial writes, and other Advisors may alter the flow.

## 8. Streaming: How Do `before` and `after` Differ?

With `.stream()`, `MessageChatMemoryAdvisor` uses `adviseStream(...)`. According to the Spring AI 2.1 source code, this flow:

1. Runs the request through `before` on the Advisor's scheduler.
2. Passes the processed request to `streamAdvisorChain.nextStream(...)`.
3. **Aggregates streaming response chunks** via `ChatClientMessageAggregator`.
4. Once an aggregated result is ready, a callback invokes `after` to write assistant messages.

Diagram:

```mermaid
flowchart TD
    START["Subscriber starts consuming stream"] --> BEFORE["before: get + add(USER)"]
    BEFORE --> STREAM["Model emits multiple chunks"]
    STREAM --> AGG["Aggregator combines ChatClientResponse"]
    AGG --> AFTER["after: add(ASSISTANT output)"]
    AFTER --> DONE["Stream completes"]
    STREAM -. "error/cancel" .-> PARTIAL["USER may remain without a complete ASSISTANT"]
```

Key takeaway: **do not equate each streaming token/chunk with a saved assistant message**. The repository is not necessarily updated on every chunk. In this implementation, the Advisor attempts to write the response once the aggregator produces a suitable output.

Streaming usage example:

```java
chatClient.prompt()
        .user("Summarize the difference between ChatMemory and ChatMemoryRepository.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content()
        .doOnNext(System.out::print)
        .blockLast(); // For demo only; reactive UIs typically subscribe appropriately.
```

In Reactor, merely creating a `Flux` does not mean the request has executed; the stream must be **subscribed to / consumed**. If the consumer cancels mid-stream, the network drops, or the model stream fails to complete, do not assume `after` saved a complete message. Test with a real model, inspect memory after stream completion/cancellation, and design appropriate error states.

**Logging caution:** never broadcast full user content or model chunks in production logs. `System.out::print` is only suitable for demo programs on synthetic data.

## 9. Tool Calling: How Many Writes Does the Advisor See?

In Spring AI 2.0/2.1, the relative order between `MessageChatMemoryAdvisor` and `ToolCallingAdvisor` determines which events memory can observe.

Under default configuration:

- `MessageChatMemoryAdvisor` has order `Ordered.HIGHEST_PRECEDENCE + 200`.
- `ToolCallingAdvisor` has order `Ordered.HIGHEST_PRECEDENCE + 300`.
- **Lower order values run first** on the request path; the memory Advisor sits **outside the tool loop**.

```mermaid
sequenceDiagram
    autonumber
    participant C as ChatClient
    participant M as Memory Advisor (+200)
    participant T as ToolCallingAdvisor (+300)
    participant L as Model/Tool
    C->>M: Single user request
    Note over M: before: read memory + write USER
    M->>T: Augmented prompt
    T->>L: Round 1: model requests tool
    L-->>T: Tool call / tool result
    T->>L: Round 2: continue with tool result
    L-->>T: Final answer
    T-->>M: Final response of the single ChatClient call
    Note over M: after: write final ASSISTANT
    M-->>C: Final response
```

**Consequence:** in the default setup, `MessageChatMemoryAdvisor` **writes the initial user question and the final answer**, without writing intermediate tool request/tool result messages from the loop. This is a safe default for most legacy `ChatMemoryRepository` implementations, since not every repository fully stores all tool message types.

If you place the memory Advisor **inside** the loop with an order higher than `ToolCallingAdvisor`, the Advisor runs across multiple rounds and can observe/save tool-related messages. However, this is **not** simply changing one number and calling it done:

- The repository must support storing the required tool message types.
- You must disable the internal tool-loop history when running memory Advisor inside the loop to avoid duplicate messages.
- You must test message ordering, partial tool-call errors, and conversation recovery.

In Spring AI 2.1, **Session Memory** is designed to integrate with the tool loop, capturing turn events more completely; most new applications should evaluate `SessionAdvisors` before customizing the legacy memory Advisor.

## 10. When the Message Window or Repository Affects Results

`MessageWindowChatMemory` defaults to keeping a window of recent messages (typically 20 messages when unconfigured). With `maxMessages(4)`, after two user/assistant turns, memory can hold 4 messages. On the third turn:

1. `before` reads older messages.
2. `before` builds the prompt from the context **present at the start of the turn** plus the new question.
3. `before` writes the third-turn question; during this write, the window may **evict** one or more old messages.
4. The model processes the constructed prompt.
5. `after` writes the third-turn response; the window may trim messages again.

Therefore, memory state **after** turn three may no longer contain messages that were present in turn three's **prompt**. This is not a contradiction: the prompt is a snapshot at assembly time, while memory is the current stored state.

Two distinct concepts:

- `maxMessages` caps **message count**, not token count.
- A persistent JDBC/NoSQL repository keeps the **remaining message state** across restarts; it does not guarantee every evicted message is kept as a complete transcript.

### 10.1. Implications for SystemMessage

`MessageWindowChatMemory` preserves `SystemMessage` during window trimming and replaces older system messages when a new system message is added per implementation rules. However, in `before`, `MessageChatMemoryAdvisor` normally writes only **the last user/tool response message of the request**. A system prompt from `ChatClient.defaultSystem(...)` should not automatically be assumed to be a `SystemMessage` saved in the repository.

If your organization updates the system prompt, determine the application's **authoritative system configuration source** and avoid leaving conflicting instructions in long-lived memory.

## 11. When Do You Need a Full History Store?

`ChatMemory` serves **the context currently needed to answer**, whereas a full history management system may also need:

- Messages with `messageId`, `conversationId`, `userId`, `tenantId`, timestamp, role, and content.
- Request statuses such as `RECEIVED`, `PROCESSING`, `COMPLETED`, or `FAILED`.
- Linking `requestId` to responses, tool results, errors, and retries.
- Ability to reconcile all events in order, enforce authorization, apply retention limits, and delete data.

`ChatMemory.get(id)` does not promise every message from day one. The fact that `before` writes the user message and `after` writes the assistant message in **two separate operations** further underscores why a memory window should not serve as a transactional audit log of a complete turn.

A possible architecture:

```mermaid
flowchart LR
    API["API receives requestId and conversationId"] --> AUTH["Verify owner"]
    AUTH --> HIST[("History store with per-request status")]
    AUTH --> CC["ChatClient + Advisor"]
    CC <--> MEM[("ChatMemory / Repository")]
    CC --> MODEL["LLM"]
    MODEL --> CC
    CC --> HIST
    CC --> API
```

When recovering from failed requests, the history store distinguishes **received questions** from **completed answers**. When older facts must enter the prompt, the application can retrieve them from history or use governed semantic memory to look up relevant passages.

## 12. What Does a Vector Store Add and What Does It Not Add?

`VectorStoreChatMemoryAdvisor` retrieves semantically relevant conversation content and adds it to the model context. That mechanism helps when conversations grow very long and key facts have fallen out of the short window. However, it has a **different write and retrieval pipeline than `MessageChatMemoryAdvisor`** and does not necessarily preserve message roles as typed `Message` objects.

Do not conflate them:

- **Chat Memory Repository:** stores/reads messages by conversation and window policy.
- **Vector Store:** stores embeddings/documents for similarity search; retrieval can miss facts, return irrelevant matches, or surface outdated information.
- **Business History:** records events that occurred with IDs, timestamps, and statuses for accurate auditing.

In particular, **retrieving info from a Vector Store does not prove a request succeeded**, nor does it replace tracking failures between `MessageChatMemoryAdvisor`'s user and assistant write steps. If using both Advisors on `ChatClient`, inspect `getOrder()`, total content injected into the prompt, and token cost.

## 13. Privacy, Cost, and Consistency

### 13.1. Protecting the Conversation ID

The conversation ID is a **logical partition key**, not an authentication mechanism. Every call must pass the same ID to continue a conversation, yet the ID must have **ownership verified by the server** before reading or writing. Two users sharing `"default"` would accidentally share memory.

Assign a separate `requestId` per message submission to handle retries; never use `conversationId` as an idempotency key because a single conversation has many valid requests.

### 13.2. Minimizing Sensitive Data in Logs

In the `TrackingChatMemory` example, we logged only message types and counts. In production, also mask `conversationId` if it can be linked to a user, limit trace retention, and never log verbatim prompts, responses, tool results, API keys, or personal data.

### 13.3. Avoiding Lost Updates When Multiple Requests Share an ID

Suppose requests A and B share a conversation and both enter `before` nearly concurrently. Each `get` can read the same stale state and each `add` can overwrite updates depending on the implementation/repository. Responses A and B may also finish out of submission order. Serializing turns per conversation makes correctness much easier to guarantee.

For applications needing strong consistency, serialize requests per conversation, apply versioning/locking per repository design, and handle timeouts/retries without creating duplicate messages. Never assume `ChatMemory.add/get` forms a transaction across remote provider calls.

### 13.4. Optimizing Cost

Each turn may resend the system prompt + currently retained messages + new question + RAG/tool context. `MessageWindowChatMemory.maxMessages(10)` only caps **message count**, not tokens. Measure actual tokens and prompt message counts to choose an appropriate window; if adding summarization or semantic retrieval, evaluate both accuracy and data-exposure risks.

## 14. The Newer Approach: Session Memory in Spring AI 2.1+

Starting in Spring AI 2.1.0, `SessionAdvisors` is the replacement direction for `MessageChatMemoryAdvisor` and `ChatMemory`. A Session stores conversation events as an append-only log and builds an **active view** for prompts, separating stored data from what is selected into the context window.

In `ChatClient` integration, `SessionAdvisors.builder(sessionService).build()` creates **two Advisors**:

| Session Advisor | Position and Responsibility |
| --- | --- |
| `SessionTurnAdvisor` | Sits outside the tool-calling loop; tracks a `ChatClient` turn lifecycle, creates a session when needed, handles special outcomes, and runs post-turn compaction. |
| `SessionMemoryAdvisor` | Sits inside the tool-calling loop; on each model round, loads the active view and records the last request/tool-result message and model response according to policy. |

Configuration example:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build()
        )
        .build();

String sessionId = java.util.UUID.randomUUID().toString();

String answer = chatClient.prompt()
        .user("Summarize the role of MessageChatMemoryAdvisor.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

This snippet assumes `chatModel`, `sessionService`, and the corresponding Spring AI 2.1 `ChatClient` and `SessionAdvisors` imports. Do not attach both the legacy memory Advisor and the two new session Advisors to the same client without defining storage ownership and duplicate-write prevention.

**Important difference:** Session Memory uses an event log plus view/compaction mechanisms, whereas `MessageWindowChatMemory` can evict older messages from stored state. Switching Advisors **does not automatically migrate existing data** from `ChatMemoryRepository` to `SessionRepository`; continuing existing conversations requires a migration plan.

## 15. Exercises and Self-Check Questions

### Exercise A — Confirm the Two Write Milestones

Run `TrackingChatMemory` with two questions under the same ID. From the logs, identify where `get`, `add(USER)`, `add(ASSISTANT)`, and `call().content()` return occur.

**Pass criteria:** state clearly that `USER` is written in `before` and `ASSISTANT` is written in `after`; do not claim both are always saved only after the model replies.

### Exercise B — Simulate a Failing Request

In a learning environment, use a mock `ChatModel` that throws an error, or intentionally disconnect the provider after `before` has run. Use `get(id)` to check whether `USER` remains; explain why there is no matching `ASSISTANT`.

**Pass criteria:** identify the incomplete-turn state and propose recording `FAILED` in business history.

### Exercise C — Retries

With the same `conversationId`, resend the exact same question after an error. Observe whether memory receives a duplicate user message. Propose using an **application-layer idempotency key** to distinguish a request retry from a brand-new question with identical wording.

**Pass criteria:** explain why `ChatMemory` does not automatically guarantee exactly-once semantics for the full workflow.

### Exercise D — Small Window

Change `maxMessages(10)` to `maxMessages(4)` and run three turns. Read memory at the start, middle, and end of turn three using an appropriate observation technique. Compare what was in turn three's prompt with the messages remaining in the repository after that turn.

**Pass criteria:** understand that eviction can occur both when writing the user message and when writing the assistant message.

### Exercise E — Streaming and Tool Calling

Try `.stream().content()` and consume the whole stream; compare with a cancelled stream. Then run default tool calling and verify whether the repository stores intermediate tool responses.

**Pass criteria:** explain pre-write aggregation in streaming and the scope of message persistence when the Advisor sits outside the tool loop.

### Exercise F — Session Memory

In a Spring AI 2.1+ application, replace `MessageChatMemoryAdvisor` with `SessionAdvisors`, run two turns, and observe the session's active view/events. State the difference between an **event log** and a **memory window**.

**Pass criteria:** do not assume the session repository shares the same table/collection as legacy Chat Memory.

### Reinforcement Questions

1. Does `before` read history before or after adding the new user message? Why?
2. If the model times out, why might `chatMemory.get(id)` contain a `UserMessage` with no reply?
3. Under what condition does `after` run without a valid assistant output to append?
4. When streaming, is each chunk written individually to `ChatMemoryRepository`?
5. When the memory Advisor sits outside the tool loop, which messages does it see?
6. Why isn't a single `ChatClient.call()` an atomic transaction across the model and the database?
7. Does `maxMessages` guarantee every message sent in the prompt remains in the repository after the turn?

## 16. Takeaways

- **`before`:** extracts `conversationId`, calls `get`, injects prior context into the prompt, and then **writes the user question before the model runs**.
- **`after`:** once a response arrives, extracts assistant outputs and **writes the answer after the model phase**.
- **Failed calls:** memory may retain an **unpaired user message**; retries risk duplicates without business-layer idempotency.
- **Streaming:** chunks are aggregated before `after` runs; cancellation/errors can leave no complete assistant output to save.
- **Default tool calling:** the memory Advisor sits outside the tool loop, so it mainly stores the user question and final answer, not a transcript of every tool call.
- **Memory and history differ:** `MessageWindowChatMemory` is allowed to evict old messages, whereas auditing/history requires a store designed for business needs.
- **Safety:** verify `conversationId` ownership, avoid logging sensitive content, and coordinate concurrent requests on the same conversation.

### References

- [Spring AI source — MessageChatMemoryAdvisor.java](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-client-chat/src/main/java/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.java): `before`, `after`, and `adviseStream`, memory read/write order.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): configuring `MessageChatMemoryAdvisor`, `ChatMemory`, `MessageWindowChatMemory`, and conversation ID requirements.
- [Spring AI — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): chain lifecycle, Advisor ordering, and `ChatClient` integration.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): memory Advisor placement outside/inside the loop and tool message persistence limits.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionMemoryAdvisor` and `SessionTurnAdvisor`, recording events per model round.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): replacing `ChatMemory` and architectural migration.
