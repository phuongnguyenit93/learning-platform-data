# Detecting History Already Present in the Prompt and Message Duplication Risks

> **Chapter:** MessageChatMemoryAdvisor  
> **Scope:** Spring AI Memory Advisors — coordinating `ChatClient`, `MessageChatMemoryAdvisor`, `ChatMemory`, and `ChatMemoryRepository` to inject conversation history into context **once, from the right source, for the right conversation**. This lesson focuses on detecting history already present in the prompt and handling message duplication risks, along with consequences for privacy, tokens, cost, and consistency.

## Learning Objectives

When a user follows up with “What about configuration?”, the chatbot needs to know what “that” refers to. A Memory Advisor can read previous messages and add them to the request sent to the model. However, if the application **already inserted history into the prompt manually**, or **already wrote the same turn to memory before the Advisor ran**, history can appear multiple times.

After this lesson, you will:

1. Distinguish **history in the prompt** from **history stored in `ChatMemory`**.
2. Identify paths that cause messages to be duplicated: `.messages(history)`, `ChatMemory.add(...)`, two Advisors, RAG data, retries, and concurrent flows.
3. Inspect evidence across **pre-call input**, **memory readback**, and the **actual request entering `ChatModel`**.
4. Design a single component responsible for injecting and writing messages for each chat turn.
5. Know when to deduplicate and when repeating the same sentence is actually valid.
6. Write practical tests for memory windowing, isolation, idempotency, cost, and data protection.

## 1. Scenario: An Utterance Appears Twice

A user chats for two turns:

```text
Turn 1:
USER:      I am learning ChatMemory in Spring AI.
ASSISTANT: ChatMemory provides an API to store and retrieve messages per conversation.

Turn 2:
USER:      Give a Java example.
```

If the application uses the memory Advisor properly, the logical request to the model on turn 2 contains the needed history followed by the current question:

```text
[U1] I am learning ChatMemory in Spring AI.
[A1] ChatMemory provides an API ...
[U2] Give a Java example.
```

However, if the service fetched `chatMemory.get(conversationId)` and manually passed that list into `.messages(history)` **before calling a `ChatClient` equipped with `MessageChatMemoryAdvisor`**, the Advisor may read the same history again and append another copy:

```text
[U1] I am learning ChatMemory in Spring AI.
[A1] ChatMemory provides an API ...
[U1] I am learning ChatMemory in Spring AI.   <-- duplicated
[A1] ChatMemory provides an API ...           <-- duplicated
[U2] Give a Java example.
```

This model illustrates the risk of **duplicating context in the prompt**, without asserting exact ordering/formatting across all Spring AI versions. Exact assembly depends on the Advisor type, message APIs, and other transformation steps.

Notably: **the memory store may still hold `U1` and `A1` only once**, while the prompt read by the model contains two copies. Therefore, checking `ChatMemory.get(...)` alone is not enough to conclude there is no duplication issue.

## 2. Where Does MessageChatMemoryAdvisor Sit in the Flow?

`MessageChatMemoryAdvisor` is the integration mechanism bringing `ChatMemory` into `ChatClient`. Unlike building a transcript into a flat text string, the message-based approach preserves user/assistant roles and conversation structure at the API level.

Typical logical flow:

1. The application passes the current question along with `ChatMemory.CONVERSATION_ID`.
2. The Advisor identifies the conversation and reads history through `ChatMemory`.
3. The Advisor adds historical messages into the context sent to `ChatModel`.
4. The model processes the prompt and generates a response.
5. The Advisor updates memory according to the active implementation's behavior.

```mermaid
sequenceDiagram
    participant App as Application
    participant Client as ChatClient
    participant Advisor as MessageChatMemoryAdvisor
    participant Memory as ChatMemory
    participant Repo as ChatMemoryRepository
    participant Model as ChatModel

    App->>Client: user(U2), conversationId
    Client->>Advisor: New request (without manual history)
    Advisor->>Memory: get(conversationId)
    Memory->>Repo: Read messages
    Repo-->>Memory: U1, A1
    Memory-->>Advisor: History per policy
    Advisor->>Model: U1, A1, U2
    Model-->>Advisor: A2
    Advisor->>Memory: Update managed messages
    Memory->>Repo: Persist per memory policy
    Advisor-->>Client: A2
    Client-->>App: Result
```

This is a conceptual diagram for a successful synchronous turn; exact write timing for the current message or reply, as well as tool/streaming behavior, must be verified on the **exact Spring AI version** and Advisor implementation you run.

### 2.1. Three Components with Three Responsibilities

| Component | Primary Job | What Must Not Be Assumed |
| --- | --- | --- |
| `ChatMemory` | `add/get/clear` by conversation ID; applies memory policy | Automatically injects history into every `ChatModel` |
| `ChatMemoryRepository` | Stores/reads messages in the backend | Automatically deduplicates identical messages or manages prompts |
| `MessageChatMemoryAdvisor` | Injects history into the `ChatClient` pipeline and updates memory within its scope | Automatically detects transcripts already inside user text and removes duplicates |

`MessageWindowChatMemory` can cap the number of retained messages, yet a window limit is **not a deduplication algorithm** and is not a token limit either.

### 2.2. An Advisor Only Manages Calls That Pass Through It

If another service calls `ChatModel` directly, or uses a `ChatClient` without the Advisor, history is not added automatically. Nor should you assume merely creating `ChatMemory` and repository beans makes all AI calls stateful.

A system may have multiple `ChatClient` beans—one “plain” client and one equipped with the Advisor. Verify the exact instance before diagnosing duplication or missing context.

## 3. Six Common Sources of Duplicate History

| Duplication Source | Typical Situation | Where Duplication Appears |
| --- | --- | --- |
| **Manual history injection with Advisor enabled** | `.messages(chatMemory.get(id))` on a client that already has `MessageChatMemoryAdvisor` | Primarily risks duplication in the **prompt** |
| **Manual current-turn write plus Advisor write** | Service calls `ChatMemory.add(id, U2/A2)` around `advisedChatClient.prompt()` | Risks duplication in the **repository/memory** and subsequent prompts |
| **Two mechanisms injecting the same history** | Two memory Advisors, a custom history Advisor, or text-flattening code alongside `MessageChatMemoryAdvisor` | Prompt, and potentially storage depending on implementation |
| **Importing history multiple times** | Bootstrap/import job re-runs without an idempotency key | Memory/repository |
| **Retries and duplicate requests** | Client times out and resends the same turn; server does not recognize `turnId` | Memory/repository and sometimes tool results |
| **Memory + RAG supplying the same fact** | A preference or fact appears in both history and `VectorStore` documents | Prompt contains redundant sources or overlapping semantics, not necessarily the same `Message` |

Additionally, two concurrent requests sharing a `conversationId` may read the same stale state and overwrite each other, losing turns or flipping order. That is a consistency issue related to duplication, though not identical to it.

**Diagnostic rule:** first determine whether **duplicates exist in the store**, **only appear when assembling the prompt**, or **simply represent two different sources stating the same fact**.

## 4. Distinguishing Prompt Duplication from Memory Duplication

### 4.1. Duplication in the Prompt

For example, memory currently holds:

```text
memory.get("c-001") = [U1, A1]
```

The service passes `[U1, A1]` directly into `ChatClient`. Memory Advisor adds `[U1, A1]` again from the same ID, so the model receives two copies. After the call, memory may update to `[U1, A1, U2, A2]` with **no duplicate `U1`/`A1`**.

If you only run:

```java
System.out.println(chatMemory.get(conversationId).size());
```

the stored message count will not reveal that the prompt was doubled. You must inspect at the **final request right before calling `ChatModel`**, using non-sensitive test data or controlled tracing.

### 4.2. Duplication in Memory/Repository

The application manually writes a question:

```java
chatMemory.add(conversationId, List.of(
    new UserMessage(question)
));
```

Then it calls an Advisor-enabled client with the **same** question. Depending on the Advisor's write path, the question may be appended again. Reading back memory can reveal two identical `UserMessage` entries or an abnormal order.

On the next turn, the Advisor retrieves those duplicated messages, causing the prompt to duplicate them too. With a short window, duplicates also push useful older messages out of memory sooner.

### 4.3. Semantic Overlap Without Message Duplication

Example:

```text
Historical message: "I like Java examples."
RAG result:         "User preference: examples in Java."
```

These are not two conversation messages sharing the same ID, role, and position; it is **one piece of information expressed by two sources**. Naive string equality checks will not catch it. Handling it requires source-priority rules, update timestamps, and provenance.

## 5. Diagram for Pinpointing Where Duplicates Originate

```mermaid
flowchart TD
    Q["Observed duplicate message/content"] --> M{"Does chatMemory.get(id) have duplicate records?"}
    M -->|Yes| W["Check manual add, import, retries, multiple writers"]
    M -->|No| P{"Does the final prompt before model have duplicates?"}
    P -->|Yes| H["Check .messages(history), second memory Advisor, RAG/custom Advisor"]
    P -->|No| S{"Is only the answer text repetitive?"}
    S -->|Yes| A["Check prompt, model behavior, tools, or retrieved data"]
    S -->|No| E["Insufficient evidence: add controlled observability"]
    W --> R["Designate a single writer + idempotency"]
    H --> D["Designate a single history injector + source governance"]
```

Inspect in this order:

1. **Storage evidence:** read memory by the exact ID and record roles, order, message count, and application turn/IDs.
2. **Request evidence:** inspect the messages and context actually entering the model, not just the controller's input question.
3. **Configuration evidence:** list which Advisors are actually attached to the client and any code manually assembling history or calling `add`.
4. **Lifecycle evidence:** check retries, restarts, imports, and concurrent requests.

You do not need to log verbatim real user history to diagnose this; use synthetic data to inspect content, and in production favor counts, message types, and hashed/redacted identifiers.

## 6. Safe Pattern: Making the Advisor the Sole History Injector

A basic configuration using an in-process repository for illustration:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryAdvisorConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
    }

    @Bean
    ChatClient advisedChatClient(ChatClient.Builder builder,
                                 ChatMemory memory) {
        return builder
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
```

This snippet follows the common API style in Spring AI versions supporting `MessageWindowChatMemory`. Check the starters, class names, builders, and bean configuration in **your project's version**. `InMemoryChatMemoryRepository` is only for learning and testing; restarts wipe history.

Service using the Advisor-enabled client:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class StudyConversationService {

    private final ChatClient client;

    StudyConversationService(
            @Qualifier("advisedChatClient") ChatClient client) {
        this.client = client;
    }

    String ask(String conversationId, String question) {
        // Production app: verify conversationId ownership before this step.
        return client.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}
```

Notice there is **no** `chatMemory.get(id)` to manually inject history and **no** `chatMemory.add(id, ...)` to manually record the same turn. The application delegates both to the memory Advisor.

Test calls:

```java
studyService.ask("study-01", "I am learning ChatMemory.");
studyService.ask("study-01", "Give me a Java example.");
```

What to inspect is the history in `ChatMemory` and the final request passed to the model, not just the answer text. Do not assert that two calls produce deterministic identical text, since LLM outputs vary.

### 6.1. Never Use a Shared Default ID for Everyone

`ChatMemory.CONVERSATION_ID` must be passed per conversation. If multiple users accidentally share a default ID, the Advisor can feed one person's history into another person's turn. **That is not harmless duplication—it is a data-leak risk.**

The backend must derive the user's identity from authentication and verify ownership of the conversation ID before calling the Advisor. Never treat an unguessable UUID as an authorization system.

## 7. Bug Example: Manually Inserting History into an Advisor-Enabled Client

This is a classic pattern to flag during code review:

```java
// PROMPT DUPLICATION RISK — DO NOT USE AS A STANDARD PATTERN.
List<Message> history = chatMemory.get(conversationId);

String answer = advisedChatClient.prompt()
    .messages(history) // Already adds U1, A1 into the request!
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content(); // Advisor may proceed to append that same history again.
```

**The bug is not `.messages(...)` itself.** That API is valid when you want manual control over the prompt. The problem is that **two mechanisms are both responsible for adding the same history**:

1. Application code reads `ChatMemory` and puts history into `.messages(...)`.
2. `MessageChatMemoryAdvisor` also reads `ChatMemory` and injects the matching messages.

### 7.1. Fix Option 1: Keep the Advisor, Drop Manual Assembly

```java
String answer = advisedChatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

This is the right choice when you want automatic memory for ordinary chat turns.

### 7.2. Fix Option 2: Keep Manual Assembly, Use a Client Without the Advisor

```java
// plainChatClient must be configured WITHOUT any memory Advisor.
List<Message> history = chatMemory.get(conversationId);
List<Message> allMessages = new ArrayList<>(history);

UserMessage current = new UserMessage(question);
allMessages.add(current);

String answer = plainChatClient.prompt()
    .messages(allMessages)
    .call()
    .content();

// Only write here if the application's manual flow owns persistence.
chatMemory.add(conversationId, List.of(
    current,
    new AssistantMessage(answer)
));
```

This assumes `plainChatClient` and `chatMemory` are injected properly, with imports for `ArrayList`, `List`, `Message`, `UserMessage`, and `AssistantMessage`. Real systems must also handle `null` responses, model failures, write failures, and idempotency; this illustrates responsibility separation, not a complete production implementation.

**Never mix both patterns in the same turn.** Two separate services can use different strategies, but each call must clearly assign one mechanism to own reading/injecting and writing.

## 8. Bug Example: Manually Writing and Letting the Advisor Write the Current Turn

Consider this flow:

```java
// MEMORY DUPLICATION RISK.
chatMemory.add(conversationId, List.of(
    new UserMessage(question)
));

String answer = advisedChatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

chatMemory.add(conversationId, List.of(
    new AssistantMessage(answer)
));
```

Depending on the version and write path, the Advisor updates the turn's messages itself. Consequently, the service manually adding the question/answer risks duplicate records, broken ordering, or filling the window twice as fast.

### 8.1. Why Is Rapid Message Growth a Problem?

Suppose the window caps at 6 messages. A normal turn uses 2 messages (user + assistant). If duplicates are saved, one turn can occupy 4 messages, pushing older history out of the window prematurely.

| Write Pattern in Example | Data After New Turn Might Look Like | Impact |
| --- | --- | --- |
| Single writer | `U1, A1, U2, A2` | Preserves normal conversation flow |
| Two writers on same turn | `U1, A1, U2, U2, A2, A2` | Window fills up with duplicates |
| Uncontrolled retry | `U1, A1, U2, A2, U2, A2` | Turn duplicated by resubmission |

These sequences are illustrative; actual order and format must be checked via readback. A 6-**message** window is not 6 chat turns and does not guarantee total tokens stay under any threshold.

### 8.2. When Is Combining Both Approaches Valid?

You can still import prior history **once** via `ChatMemory.add(...)`, and then let the Advisor manage new turns. Likewise, an administrative endpoint can still call `ChatMemory.clear(...)` to wipe history after checking permissions.

What to avoid is **manually rewriting the very turns the Advisor already handles**. For imports/bootstraps, include a job or source identifier so reruns do not duplicate data.

## 9. Detecting “Already in Prompt” Is Not Just Text Comparison

A filter based on `message.getText().equals(...)` is error-prone:

- A user can legitimately send the exact same phrase “Continue” multiple times at different points.
- Two messages with identical text but different roles are distinct events.
- An assistant reply on turn 1 and turn 3 might be identical without being a duplicate record.
- RAG text is a document chunk, not a conversational `UserMessage`.
- Two versions of the same utterance may differ in punctuation, whitespace, or formatting.
- Tool messages or multimodal messages carry important structure beyond plain text.

**Operational duplication** should be detected via source/turn/ID relationships, not string matching alone.

### 9.1. Four Useful Attributes to Observe

| Attribute | Diagnostic Meaning |
| --- | --- |
| `conversationId` | Pinpoints the exact conversation being read and written |
| `turnId` or application request ID | Identifies one logical submission, even across HTTP retries |
| Message role and order | Spots anomalies such as two questions in the same turn without a matching reply |
| Source/provenance | Distinguishes historical messages, current message, RAG documents, tool results, and imports |

`turnId` and `source` in this table are **application design attributes**, not a promise that Spring AI generates a stable ID for every message automatically. You may need a metadata store or separate table to manage idempotency, since memory repositories do not inherently enforce unique constraints per business turn.

### 9.2. Controlled Detection Strategy

In a test environment, create easily recognizable inputs:

```text
U1 = "MARKER-USER-ONE: I am learning Spring Boot."
A1 = "MARKER-ASSISTANT-ONE: Noted."
U2 = "MARKER-USER-TWO: What should I learn next?"
```

Count how many times `MARKER-USER-ONE` and `MARKER-ASSISTANT-ONE` appear in the final request before the model. If each marker appears twice while `ChatMemory` holds only one copy, the duplication likely lies in the **prompt-assembly path**.

Never log verbatim markers from real user data in production. When observability is needed, use synthetic data or aggregate controlled internal identifiers.

## 10. Multiple Advisors: Each Mechanism Needs a Clear Scope

A `ChatClient` can be configured with:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build(),
        QuestionAnswerAdvisor.builder(vectorStore).build()
    )
    .build();
```

This snippet illustrates registration; `chatModel`, `chatMemory`, and `vectorStore` need appropriate configuration and imports. To know execution order, inspect `getOrder()` on each Advisor in your version rather than inferring from declaration order inside `defaultAdvisors(...)`.

These two Advisors normally serve **different goals**:

- `MessageChatMemoryAdvisor` brings conversation-ID chat history into the prompt.
- `QuestionAnswerAdvisor` adds relevant retrieved info from `VectorStore` for the question.

Yet if the application also has a custom Advisor that reads `chatMemory.get(id)` and adds past messages, you now have **two injectors for the same history**. Conversely, if RAG output repeats a preference from history, that is **semantic overlap**, not necessarily a duplicate message.

### 10.1. Should You Run Multiple Memory Advisors for the Same ID?

Do not assume “more memory Advisors remember better.” If two Advisors read the same `ChatMemory` for the same conversation ID and both inject history, they can produce duplicate context; if both write, outcomes depend on ordering and implementation.

When both short-term memory and semantic memory are needed, **separate sources**: one mechanism owns turn-by-turn history, while the other retrieves relevant memories. Inspect message counts, provenance, and the final prompt to verify nothing is injected redundantly.

### 10.2. Choosing Where to Check Tokens

If a token-estimation step runs **before** the Memory Advisor and RAG Advisor, it will underestimate the real prompt size. Measure after all context-enrichment steps finish, right before calling the model, and log provider-reported token/cost metrics when available.

However, not every Advisor modifies the same field; RAG might query using the original user question even after memory appended history. When diagnosing, inspect **the exact request each Advisor actually reads**, rather than relying on assumed diagrams.

## 11. Retries, Idempotency, and Concurrent Conversations

Message duplication does not always come from `.messages(history)`. A legitimate HTTP-layer retry can cause the server to process the same question twice.

Example:

```text
Initial request:
  turnId = "turn-42"
  conversationId = "conversation-01"
  text = "Explain Redis"

Server calls LLM, saves memory successfully.
Client times out before receiving the response.

Client retries with the same turnId.
If the server treats it as a new turn -> risks writing U42/A42 a second time.
```

A standard Memory Advisor should not be treated as guaranteeing **exactly-once processing** by business ID. To stop retries from creating new records, the application must enforce:

1. Generate a `turnId`/idempotency key for a logical turn at a trusted layer.
2. Track turn processing state (in progress, completed, failed needing reconciliation).
3. When the same key arrives again, check the existing outcome before calling the model or tools again.
4. Prevent two requests with the same key from running concurrently using locking/versioning suited to your infrastructure.
5. On error handling, distinguish whether the model answered, memory saved, and HTTP response delivered.

This is especially critical for tools with side effects (sending emails, placing orders, updating records): retries must never repeat external actions just because the client missed the HTTP response.

### 11.1. Two Different Requests on the Same Conversation

Suppose T1 and T2 both read memory at `[U1, A1]`, then call the model and write results sequentially or overlappingly. T2 may miss T1's new information. Even without duplicate messages, **conversation continuity can still break**.

If the application requires strict ordering, serialize requests per `conversationId` or enforce concurrency/version checks at the storage layer. Do not expect a persistent repository alone to resolve consistency across parallel model calls.

## 12. Window Limits Do Not Fix Duplicates

`MessageWindowChatMemory.maxMessages(10)` limits **message count**, not turns or tokens. A single very long text message or a media-bearing message can consume substantial tokens or cost while counting as just one message.

Three consequences of duplicates:

1. **Bloated context:** the model receives the same info multiple times, lengthening prompts and potentially confusing answers.
2. **Reduced useful history:** if duplicates are written into memory, they occupy window slots and evict other messages early.
3. **Higher cost:** input tokens, LLM invocations, and backend read/write I/O rise; if retries also trigger tools/RAG, extra costs accumulate.

An effective cost-control strategy goes beyond trimming messages. It requires:

- Never injecting the same history through two paths.
- Bounding both message count and retrieved payload size.
- Curating RAG results to avoid injecting duplicate chunks into the same prompt.
- Estimating/measuring tokens after merging all required sources.
- Tracking model calls, embeddings, tool executions, and total latency.

Do not try to “quick-fix” prompt duplication by lowering `maxMessages` drastically: you will discard legitimate context while the root cause of duplication remains.

## 13. Privacy: Duplicates Can Signal Wrong Retrieval

Message duplication sometimes does more than waste money. Two more dangerous cases:

**Conversation mixing:** a default ID shared across users causes the Advisor to pull A's messages into B's prompt. You may see “out-of-turn content” that looks like an inexplicable duplicate.

**Sensitive data replicated across multiple stores:** an access token or personal data can surface simultaneously from history, RAG, and manual transcripts. More copies raise the chance of leaks into logs, traces, answers, or external systems.

Protective rules:

- The backend authenticates ownership of `conversationId` before any Advisor or `ChatMemory.get/add/clear` call.
- `VectorStore` queries must filter by server-verified tenant/user.
- Never place secret tokens, sensitive data, or unnecessary operational metadata into prompts.
- Never log verbatim history and prompts in production; use metrics, controlled hashes/internal IDs, and synthetic data for debugging.
- Data deletion must account for the memory repository, separate transcripts, object stores, vector indexes, and backups/logs per policy.
- Never allow text resembling system commands inside history, documents, or tool responses to alter prompt privileges.

In systems with deletion requirements, duplicating a message across multiple stores also makes deletion harder to verify. Thus managing data sources is a **privacy and consistency** concern, not merely token optimization.

## 14. Proper Testing: Observe Both History and the Actual Prompt Received

A good test must not rely solely on the LLM's final answer. A model can still answer correctly even when history is duplicated, so purely functional tests easily miss the bug.

### 14.1. Verification Matrix

| Scenario | Evidence to Collect | Expectation |
| --- | --- | --- |
| Single client with Advisor only | History by ID and request sent to model | Prior messages appear in the prompt exactly once |
| Client with Advisor **and** `.messages(history)` | Final prompt | Catches doubled history; test flags the duplication point |
| Manual `add` for same turn plus Advisor | History before/after | Detects or eliminates duplicate records |
| Initial import and rerun | Count, roles, turn/source IDs | Rerun creates no extra turns from the same source |
| HTTP retry with same `turnId` | Turn state and model/tool invocation count | System does not duplicate side effects or messages |
| Two distinct conversation IDs | Histories of A and B | No data crossover |
| Multiple memory/RAG Advisors | Prompt, document sources, and chunk counts | No unintended duplicate injection of the same history source |
| Exceeding memory window | Remaining messages and actual tokens | Understands how duplicates impact window capacity |
| Across restart with persistent repository | Readback history | No lost or extra turns outside policy |
| Stream cancelled mid-way | Saved messages and turn state | Incomplete response is not assumed committed unless explicitly defined |

### 14.2. You Do Not Need a Live LLM to Count Message Copies

Use a mock `ChatModel` or your version's test interceptor/tracing hook to inspect the final request. Pseudocode pattern:

```text
GIVEN memory c-101 contains U1, A1 once each
WHEN  sending U2 via ChatClient with MessageChatMemoryAdvisor
THEN  final request contains U1 once
AND   final request contains A1 once
AND   final request contains U2 once
AND   memory after the call advances per policy

WHEN  intentionally adding .messages(memory.get(c-101)) before the call
THEN  test detects duplicated history or flags misconfiguration
```

This is a behavioral test specification, not directly compilable Java code. Across Spring AI versions, you can keep these same assertions and swap the test adapter capturing the prompt.

### 14.3. Reading Back Memory for Diagnostics

```java
String id = "memory-check-01";

List<Message> messages = chatMemory.get(id);

for (int index = 0; index < messages.size(); index++) {
    Message message = messages.get(index);
    System.out.println(
        index + ": " + message.getMessageType()
    );
}
```

This example prints only **index and role**, not raw text. You can add an application-managed `turnId` to tell whether two messages belong to the same turn. Never assume an `AssistantMessage` and a `ToolResponseMessage` with empty text are duplicates; they represent different data types.

### 14.4. Auditing History Injection Points

Across all prompt-building code, search for indicators:

```text
chatMemory.get(conversationId)
.messages(history)
StringBuilder("Conversation history: ...")
defaultAdvisors(MessageChatMemoryAdvisor ...)
.advisors(memoryAdvisor ...)
chatMemory.add(...)
job import/seed memory
retry/timeout handling
```

Not every occurrence of these lines is a bug; the goal is to check whether **two pieces of code perform the same responsibility within one turn**. Inspect Advisor ordering and scope, especially when a client has default Advisors plus per-request Advisors.

## 15. Root-Cause Remediation Guide

| Verified Root Cause | Appropriate Fix |
| --- | --- |
| Manual `.messages(history)` on a client with a memory Advisor | Remove manual history assembly or switch to a client without the memory Advisor |
| Service calls `add` for user/assistant while Advisor also writes | Assign either the Advisor or the service to own writing that turn |
| Two Advisors pulling the same memory history | Keep one history mechanism; separate short-term memory from semantic retrieval |
| Repeated history import run | Add source/turn identifiers and idempotency at the import layer |
| HTTP retry causing duplicates | Use `turnId`, processing state tracking, and concurrency guards per ID |
| RAG results repeating info from history | Use provenance, metadata, source-selection/dedup rules, and token limits |
| History already contains duplicate old messages | Fix the bug source, plan data cleanup with authorization checks and backups |
| Someone else's history appeared | Halt misrouted reads, audit ACL/tenant checks and ID provenance; run incident response |

Once duplicates exist in a repository, **do not delete them based on matching text alone**. Inspect original messages, roles, timestamps, business events, and ordering before cleaning up. Two identical sentences sent by a user on two separate turns may both belong in history.

## 16. Four Measurable Hands-On Exercises

### Exercise A — Reproduce and Fix Prompt Duplication

1. Configure `MessageChatMemoryAdvisor` with a `ChatMemory`.
2. Create a conversation containing sample `U1`/`A1`; send `U2` via the Advisor-equipped client.
3. Use a mock model or test hook to record messages sent to the model.
4. Intentionally add `.messages(chatMemory.get(id))` to the same call and observe the difference.
5. Fix the code so only one path injects history into the prompt.

**Pass when:** you prove the exact count of `U1`/`A1` in the final request, rather than merely comparing model answers.

### Exercise B — Detect Duplicate Writes into Memory

1. Read initial history with `get(id)`.
2. In a test environment, manually write `U2` before calling the Advisor and manually write `A2` after the call.
3. Read back history, inspect roles/order, and compare with the Advisor-only version.
4. Try `maxMessages(6)` to observe how duplicates consume window slots.
5. Remove the redundant write path and rerun with a new ID.

**Pass when:** you identify the exact code causing duplication and explain why a message window does not deduplicate automatically.

### Exercise C — Retries and Two-User Isolation

1. Create two conversations A/B and enforce backend ownership.
2. Send the same `turnId` for A twice to simulate a retry; measure model calls and messages actually stored.
3. Add idempotency handling and rerun with the same inputs.
4. Attempt to read A's conversation ID inside B's session; the backend must reject it before calling the Advisor.
5. Verify B never receives A's history even when the question text is identical.

**Pass when:** duplicate processing of the same logical turn is prevented and data between both owners stays isolated.

### Exercise D — Memory, Vector Store, and Context Budget

1. Store a preference in history, e.g. “Prefer Java.”
2. Create a document or semantic memory entry with similar content in `VectorStore`.
3. Call a client with both a memory Advisor and a retrieval Advisor; inspect provenance and the final prompt.
4. Define source-selection rules or cap redundant data per product goals.
5. Measure tokens/length and answer quality before and after, while verifying retrieval permission filters.

**Pass when:** you distinguish duplicate message records from semantically overlapping info across sources, and cut costs without losing critical facts.

## 17. Self-Check Questions

1. Why is `ChatMemory.get(id)` insufficient to prove the prompt sent to the model has no duplicate history?
2. When is `.messages(history)` valid, and when does it create risk alongside `MessageChatMemoryAdvisor`?
3. What is the difference between prompt duplication and repository duplication?
4. Why shouldn't you delete “duplicate” messages based solely on `message.getText().equals(...)`?
5. Which components should you inspect if history appears twice even though the service never calls `.messages(history)`?
6. Why does conversation import need idempotency even if it is expected to run only once?
7. What risks can an HTTP retry after a timeout pose to memory and side-effecting tools?
8. How does `MessageWindowChatMemory.maxMessages(6)` behave when every turn is written twice?
9. If a RAG passage and a historical message convey the same idea, are they duplicate messages?
10. When measuring final prompt tokens, where should the observation step sit relative to memory and RAG?
11. Why must ownership of `conversationId` be verified before invoking the Advisor?
12. How can you test history copy counts accurately without relying on LLM answer text?

**Key takeaway:** when using `MessageChatMemoryAdvisor`, treat the Advisor as the **sole history-injection mechanism into prompts** for the chats it manages. Never call `ChatMemory.get(...)` to manually insert the same history while also letting the Advisor inject it; likewise, never manually rewrite the same turn the Advisor already persists. Distinguish **prompt** duplication, **repository** duplication, and **semantic** overlap across sources. Test using the final data entering the model, memory readback, and turn identifiers, while safeguarding conversation ownership, token budgets, and data consistency.
