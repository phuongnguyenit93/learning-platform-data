# Avoiding Attaching the Same Memory Advisor Multiple Times in a Chain

In Spring AI, **MessageChatMemoryAdvisor** helps `ChatClient` retrieve stored messages from **ChatMemory**, inject them into the prompt, and update memory after processing a conversational request. This is a convenient way to preserve context across turns. However, when configuring `ChatClient` across multiple layers, you can accidentally **register the same Memory Advisor mechanism twice in a single processing chain**. When that happens, one request passes through two layers that both read and write history, resulting in duplicated context, duplicate writes, extra tokens, or unpredictable behavior.

This lesson belongs to the **ChatClient Integration** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module focuses on **ChatMemory**, **ChatMemoryRepository**, **Advisors** attached to **ChatClient**, context window limits, coordination with **Vector Store**, and controlling privacy, cost, and consistency. This specific lesson addresses one crucial integration rule: **each conversation call should have only one component owning the memory read/write policy**, unless you deliberately design a different workflow and verify every effect.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify where Memory Advisors can be registered: **defaultAdvisors(...)** configuration, per-request **.advisors(...)** configuration, and shared `ChatClient` factory layers.
2. Distinguish **sharing a single ChatMemory** from **attaching the same kind of Advisor twice on one request**.
3. Explain what can happen when two consecutive Memory Advisors both read, append, and write history.
4. Structure a **ChatClient bean** with a single Memory Advisor registration point.
5. Choose between default registration and per-request registration, avoiding accidental combinations of both.
6. Set properly scoped conversation IDs and avoid manually writing messages already saved by the Advisor.
7. Verify configuration by inspecting the repository, prompts, and chat turns, including under streaming or retries.
8. Reduce risks of data exposure, token inflation, and inconsistency when using multiple Advisors.

Prerequisites: Java, Spring Boot, `ChatClient`, the roles of **UserMessage** and **AssistantMessage**, `ChatMemoryRepository`, and the Advisor chain concept.

## 2. How Does a Memory Advisor Work?

An AI model normally does not remember prior API calls on its own. When a user sends a new question, the application must decide which portion of history to include in the prompt. **MessageChatMemoryAdvisor** handles this history integration when registered with `ChatClient`.

~~~mermaid
sequenceDiagram
    participant U as Application
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant L as ChatModel
    U->>C: message + conversationId
    C->>A: ChatClientRequest
    A->>M: Fetch history by conversationId
    M-->>A: Stored Messages
    A->>L: Prompt with history and new question
    L-->>A: Assistant response
    A->>M: Update turn messages
    A-->>C: ChatClientResponse
    C-->>U: Answer
~~~

This is a **logical** diagram of a typical call. The exact timing of memory updates, which messages are saved, and how streaming or tool calling is handled depend on the Spring AI version and specific implementation.

Components involved:

| Component | Responsibility |
|---|---|
| **ChatClient** | Builds the request, applies the Advisor chain, and invokes `ChatModel` |
| **MessageChatMemoryAdvisor** | Injects history into context and participates in updating history |
| **ChatMemory** | Interface for adding, fetching, and clearing messages by conversation ID |
| **MessageWindowChatMemory** | Retains recent messages according to a window policy |
| **ChatMemoryRepository** | Stores data in RAM, JDBC, or another version-supported backend |
| **ChatModel** | Sends prompts to the model and receives responses |

One call can include multiple **Advisors with distinct roles**, such as logging metrics or retrieving documents. The problem covered in this lesson arises when **multiple layers perform the memory responsibility for the exact same turn**.

## 3. What Does “Attaching the Same Memory Advisor Multiple Times” Mean?

Consider a `ChatClient` with the chain:

~~~text
ChatClient
  -> MemoryAdvisor A
     -> LoggingAdvisor
        -> MemoryAdvisor B
           -> ChatModel
~~~

If both A and B are **MessageChatMemoryAdvisor** instances using the same **ChatMemory**, one request can have memory processing applied at both positions. Variable names or reusing the exact same Java object instance does not change the outcome: **two registrations in the chain** act as two processing links.

Conversely, the following cases are not necessarily duplicate-registration bugs:

| Scenario | Are There Two Memory Advisors in One Request? | Explanation |
|---|---|---|
| Two different `ChatClient`s sharing one `ChatMemoryRepository` | **Not necessarily** | Each `ChatClient` may have only one Memory Advisor of its own |
| One Advisor registered once in **defaultAdvisors** | **No** | Every call passes through one memory layer |
| One Advisor registered once via **.advisors(...)** on the request | **No** | Memory participates only in that request |
| Memory Advisor in **defaultAdvisors**, and added again on the request | **At risk** | The same request can receive two memory layers |
| Two separate config classes both adding a Memory Advisor to the same builder | **At risk** | Depends on how the builder is reused and configurations merge |
| One Memory Advisor combined with a Vector Store retrieval Advisor | **Not by default** | The two Advisors handle two distinct context sources |
| Active Memory Advisor plus service manually calling **memory.add(...)** for the same turn | **Not two Advisors**, yet still risks double writes | Two components both own the write operation |

**Key distinction:** having multiple places that *use* memory does not mean multiple *Advisor registrations* in the same chain. Evaluate based on **which links an actual request traverses**, rather than counting classes or beans across the whole application.

## 4. What Happens When Two Memory Advisors Run Nested?

Suppose the repository already holds history:

~~~text
U1: "I am learning Java."
A1: "I can guide you through Java."
~~~

The user sends next:

~~~text
U2: "Please explain in more detail."
~~~

If two Memory Advisors A and B sit in the same chain, the logical flow can look like:

~~~mermaid
flowchart TD
    R["Request U2"] --> A1["Memory Advisor A<br/>reads history"]
    A1 --> B1["Memory Advisor B<br/>reads and appends history"]
    B1 --> L["ChatModel receives prompt"]
    L --> B2["Memory Advisor B<br/>processes and saves response"]
    B2 --> A2["Memory Advisor A<br/>processes and saves response"]
    A2 --> O["Return result"]
~~~

Illustrative example of **context duplication risk**:

~~~text
Expected prompt with one Memory Advisor:
  U1, A1, U2

Prompt potentially duplicated when two Advisors both inject history:
  U1, A1, U1, A1, U2
~~~

This is a **hypothetical scenario to explain the risk**, not a promise that every Spring AI version always produces that exact sequence. Depending on how Advisors assemble prompts, how the repository updates data, and window policies, symptoms may vary.

Consequences to watch for:

1. **Prompt with repeated history:** input tokens increase, and answers may become biased because content appears multiple times.
2. **Repeated memory reads:** extra queries to RAM/JDBC/Redis and higher request latency.
3. **Duplicate or conflicting writes:** both Advisors may update `UserMessage`/`AssistantMessage`; the repository may contain duplicates, evict the window early, or overwrite depending on implementation.
4. **Hard-to-interpret message window:** `maxMessages` caps message count; duplicate appends advance the window faster than expected.
5. **Confusing observability:** logs from two Advisors can look like two chat turns even though the user sent only one request.
6. **Divergent behavior under streaming or retries:** completion timing, stream cancellation, and re-writing history can cause subtle discrepancies.

**Do not assume two Memory Advisors automatically invoke `ChatModel` twice.** A chain with two Advisors normally still calls `ChatModel` once while processing memory twice. Extra model invocations usually come from retries, multiple subscriptions, or re-invoking part of the chain; diagnose those separately.

## 5. Common Cause: defaultAdvisors Plus Per-Request advisors

In Spring AI, you can register Advisors **as defaults on `ChatClient`** and **per call**. Each mechanism has valid use cases; bugs appear when an application uses both for the exact same role unintentionally.

### 5.1. Wrong Configuration Example

Suppose **memoryAdvisor** is built from a `ChatMemory`:

~~~java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor)
        .build();
~~~

Then in the service layer, the author adds the same Advisor again:

~~~java
String answer = client.prompt()
        .user("Remind me which topic I am learning.")
        .advisors(memoryAdvisor) // Already in defaultAdvisors!
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Adding **memoryAdvisor** per request is what should be removed here. Do not expect the framework to deduplicate two registrations simply because they reference the same Java object.

### 5.2. Right Approach: Register Default Advisor Once

~~~java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor)
        .build();

String answer = client.prompt()
        .user("Remind me which topic I am learning.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Here:

- **defaultAdvisors(memoryAdvisor)** decides **which Advisor** is in the chain.
- **.advisors(spec -> spec.param(...))** only passes **context parameters to the existing Advisor**, including the conversation ID.
- Passing only **conversation ID** does not register another Memory Advisor.

This is the simplest pattern if **every call through that `ChatClient` needs memory**.

### 5.3. Another Right Approach: Register Memory Advisor Per Request Only

If the same `ChatClient` serves both **memory-enabled** and **stateless** calls, omit the default Advisor:

~~~java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory).build();

ChatClient client = ChatClient.builder(chatModel)
        .build();

// Only this call uses memory.
String answer = client.prompt()
        .user("Continue explaining the previous concept.")
        .advisors(memoryAdvisor)
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

**Pick one of the two registration approaches per request path.** When code spans multiple layers, document clearly whether `ChatClient` already carries a default Memory Advisor.

## 6. Spring Boot Configuration: One Clear Owner

Another cause is multiple Spring configurations each adding a Memory Advisor to `ChatClient`. For instance, an infrastructure team creates a **ChatClient.Builder**, and a business module receives the builder and adds a memory Advisor unaware that one was already configured.

In smaller projects, placing `ChatMemory` and `ChatClient` construction in one configuration keeps ownership clear.

### 6.1. ChatMemory and ChatMemoryRepository Beans

Example using standard Spring AI 1.x/2.0 APIs; requires a **ChatModel bean** from a compatible model starter:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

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
}
~~~

An in-memory RAM repository enables fast verification; when moving to JDBC or another backend, swap the **repository bean** and infrastructure configuration rather than adding a new Advisor.

### 6.2. Creating Exactly One Memory Advisor and ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    MessageChatMemoryAdvisor memoryAdvisor(ChatMemory memory) {
        return MessageChatMemoryAdvisor.builder(memory).build();
    }

    @Bean
    ChatClient chatClient(
            ChatModel model,
            MessageChatMemoryAdvisor memoryAdvisor) {
        return ChatClient.builder(model)
                .defaultAdvisors(memoryAdvisor)
                .build();
    }
}
~~~

**Having one Memory Advisor bean does not by itself prove the chain contains only one Advisor.** That also depends on registration sites across the codebase. The strength of this example is its transparent **ChatClient bean** setup: it registers the Memory Advisor exactly once, and services receive only `ChatClient`.

If the application uses Spring Boot's auto-configured **ChatClient.Builder** and multiple configs customize it, clearly document what has been customized on the builder. When customization history is unclear, centralize `ChatClient` construction in one accountable place and verify the chain in integration tests.

### 6.3. Service Only Passes the Conversation ID

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LearningChatService {

    private final ChatClient client;

    public LearningChatService(ChatClient client) {
        this.client = client;
    }

    public String ask(String conversationId, String question) {
        return client.prompt()
                .system("You help learners study Java and Spring AI in English.")
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
~~~

The service does not need to know whether the repository uses RAM or JDBC. It neither recreates the Memory Advisor nor manually calls **memory.add(...)**. This keeps potential duplicate write points to a minimum.

This is a learning example: in a real application, before calling **ask(...)**, the API must authenticate the user and verify that user owns **conversationId**. A client-supplied ID is never proof of conversation ownership.

## 7. Sources of Duplicate Registration to Audit

Whenever a request runs through multiple memory layers, audit all places where configs can overlap:

| Source | Signal in Code | How to Fix |
|---|---|---|
| Default `ChatClient` | **defaultAdvisors(memoryAdvisor)** | Register once where the client is built |
| Specific request | **prompt().advisors(memoryAdvisor)** | Remove if the client already has the same default Memory Advisor |
| `ChatClient.Builder` customizers | Multiple configs calling **defaultAdvisors(...)** | Assign one clear owner for memory setup; do not re-add |
| Factory and service | Factory adds memory; service is unaware and adds it again | Document factory contract; pass only conversation ID in service |
| Shared team library | Library attaches a Memory Advisor; app attaches one too | Check library configuration API and choose a single owner |
| Combining two different Memory Advisors | Both Advisors inject history from the same source into the prompt | Define policies explicitly; avoid two layers replaying the same context |
| Parallel manual logic | Service calls **memory.get/add** alongside an Advisor | Pick one history management mechanism per turn |
| Retry or tool loops | Multiple passes through memory write logic | Inspect invocation counts and guard against duplicate writes |

Note: **The existence of a Spring Bean does not automatically mean that bean is registered in the Advisor Chain.** Conversely, an Advisor can be instantiated directly via a builder without being a bean. Inspect both Spring configuration and actual `ChatClient` call sites.

### 7.1. Two Different Memory Advisor Classes Are Not Automatically Valid Together

A project might have two history handlers—for instance, one Advisor inserting role-based messages into the prompt and another flattening history into text. Even with different class names, if both draw from **the same history** and build context for the model, the prompt can still be duplicated.

Document **data source, read responsibility, write responsibility, and chain position** for each Advisor. Do not check for duplicates solely by class name or object reference equality.

### 7.2. Multiple ChatClients Sharing Memory

Two `ChatClient`s can share a **ChatMemoryRepository** so calls from two channels—such as web and mobile apps—access the same conversation. That is **different** from one request passing through two nested Memory Advisors.

Still, when multiple `ChatClient`s write to one conversation ID, the application must account for write ordering, idempotency, authorization, and concurrent updates. Sharing a repository does not solve those requirements automatically.

## 8. Detecting Duplicates by Observing Real Execution Flow

Merely seeing two Memory Advisor declarations in source code is not enough to prove one request executes both. Nor should you wait for users to complain “the assistant repeats old messages” before investigating. Observe **configuration, memory calls, and the actual prompt reaching `ChatModel`**.

A diagnostic checklist:

1. Identify which **ChatClient bean or factory** the endpoint uses.
2. List every place calling **defaultAdvisors** and **.advisors(...)** along that endpoint's path.
3. Distinguish **adding an Advisor** from **passing context parameters** via **.advisors(spec -> spec.param(...))**.
4. Identify the **ChatMemory** and **ChatMemoryRepository** used by each Advisor; check whether they point to the same store or separate stores.
5. Send one turn with fixed content under a fresh conversation ID; observe memory read/write counts and prompt contents.
6. Read history back from the repository. Check for duplicate messages, odd ordering, or missing content from early window eviction.
7. Repeat with a second request to observe history injection into the prompt. For streaming, test both normal completion and early cancellation.

### 8.1. Instrumenting ChatMemory to Count Operations

The following example wraps **ChatMemory** to count **get** and **add** calls in tests. The class counts events only; user content is never logged.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class CountingChatMemory implements ChatMemory {

    private final ChatMemory delegate;
    private final AtomicInteger reads = new AtomicInteger();
    private final AtomicInteger writes = new AtomicInteger();

    public CountingChatMemory(ChatMemory delegate) {
        this.delegate = delegate;
    }

    @Override
    public void add(String conversationId, List<Message> messages) {
        writes.incrementAndGet();
        delegate.add(conversationId, messages);
    }

    @Override
    public List<Message> get(String conversationId) {
        reads.incrementAndGet();
        return delegate.get(conversationId);
    }

    @Override
    public void clear(String conversationId) {
        delegate.clear(conversationId);
    }

    public int getReadCount() {
        return reads.get();
    }

    public int getWriteCount() {
        return writes.get();
    }
}
~~~

Use this wrapper when constructing the Memory Advisor in tests:

~~~java
ChatMemory underlying = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(20)
        .build();

CountingChatMemory countingMemory =
        new CountingChatMemory(underlying);

MessageChatMemoryAdvisor advisor =
        MessageChatMemoryAdvisor.builder(countingMemory).build();
~~~

To run this snippet, add the corresponding imports for **MessageWindowChatMemory**, **InMemoryChatMemoryRepository**, and **MessageChatMemoryAdvisor**. During assertions, use **underlying.get(id)** to inspect state so test assertions do not increment the wrapper's **reads** counter.

**Interpreting results:** a request with two Memory Advisors sharing `CountingChatMemory` can trigger more reads/writes than a single-Advisor setup. Still, do not assert rigidly that “every request always calls `get` once and `add` once” across all versions and call/stream modes. Use a **single-Advisor** configuration as your baseline and compare the suspected duplicate configuration under identical conditions.

If two Advisors use **two distinct ChatMemory instances**, wrap and observe both; a single counter will miss activity on the other.

### 8.2. Inspecting the Prompt Instead of Only the AI Reply

Suppose the user sends a unique phrase on turn one:

~~~text
U1: "The test memory keyword is BLUE-RAIN-47."
A1: "Recorded in the current context."
U2: "What was the keyword just mentioned?"
~~~

With a Memory Advisor registered once, turn 2's prompt normally contains one copy of relevant history plus the current question. If two Advisors both inject history, turn 2's sequence may repeat U1/A1.

**Do not rely on the model's answer as sole proof**: the model can still answer correctly even when the prompt contains duplicates. Reliable verification inspects **the Messages sent to a mock `ChatModel`** in tests or inspects requests captured in an appropriately authorized test harness.

Never log full real user prompts in production logs just to investigate this bug. Use synthetic test data, prompt length stats, and occurrence counts of a test marker instead.

### 8.3. Inspecting After Each Update

For a completed turn, inspect messages in `ChatMemoryRepository` by conversation ID. Check element count, message types, and ordering. With **MessageWindowChatMemory**, account for **maxMessages** and `SystemMessage` handling. Do not assume every duplicate write produces two visible copies: a repository might replace the list, truncate, or overwrite in another way.

## 9. Duplicate Memory Advisors and the Message Window

Suppose the window is configured with **maxMessages = 6**; a normal turn contains a USER and an ASSISTANT message. After three simple turns, the window can be full:

~~~text
U1, A1, U2, A2, U3, A3
~~~

When the user sends a new turn, `MessageWindowChatMemory` may evict the oldest pair to keep recent messages. If save logic duplicates writes or prompt content is injected twice, useful message capacity drops below expectations and important facts fall out of context prematurely.

| Configuration | Expected Behavior | Risk Under Duplicate Writes or Injection |
|---|---|---|
| **maxMessages=6**, no tool calls | Keeps most recent messages within limit | Slots wasted on duplicated content |
| With **SystemMessage** | Subject to special system-message handling rules | Do not assume it counts identically to USER/ASSISTANT |
| With **TOOL** and intermediate messages | Must inspect exact saved messages | Tool call/response pairs may break after eviction |
| With **streaming** | Saves according to response lifecycle | Stream cancellation or double writes make history unpredictable |
| With **retry** | Must define which turn counts as complete | Non-idempotent operations may re-execute |

**`maxMessages` is a message-count limit**, not a deduplication mechanism for duplicate messages. Never try to “fix” a duplicate Memory Advisor bug by shrinking `maxMessages`; fix the chain registration immediately.

## 10. Streaming, Retries, and Tool Calling

### 10.1. Streaming Differs from Synchronous Calls

A `ChatClient` supports both:

~~~java
String response = client.prompt()
        .user("Continue explaining.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
~~~

and:

~~~java
Flux<String> chunks = client.prompt()
        .user("Continue explaining.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();
~~~

The second example requires importing **reactor.core.publisher.Flux**. A streaming pipeline can only update complete history when the Advisor and pipeline receive the right lifecycle signals. If a stream errors or cancels, stored data can differ from a successful **call()**.

When checking for duplicate registration in streaming, verify **the `StreamAdvisor` path**, not just `CallAdvisor`. Never call **subscribe()** multiple times on a cold `Publisher` just to “peek at the result”, because each subscription can trigger a new execution—producing duplicate effects even with a single Memory Advisor in the chain.

### 10.2. Retries Can Cause Duplicate Work Even with One Advisor

Suppose a request already wrote history, yet the client timed out waiting for the reply and resent the same request. Even a Memory Advisor registered properly once per request will still process **two separate requests**.

For strict deduplication requirements, define an **idempotency key**, turn status, retry conditions, and reconciliation rules. Do not confuse retry issues with **two Memory Advisors in one chain**: both can occur together, yet must be diagnosed separately.

### 10.3. Tool Calling Produces Extra Messages

A turn with tools can include:

~~~text
USER: ask order status
ASSISTANT: request tool call
TOOL: return status
ASSISTANT: final answer
~~~

Depending on the version, **ToolCallingAdvisor**, Advisor ordering, and storage mechanics, the Memory Advisor may observe only a subset or multiple messages of this cycle. Duplicate Memory Advisor registrations make interpreting history even harder. For auditing or exact tool-cycle replay, inspect actual message flows and design dedicated event logging if needed.

## 11. When Are Multiple Memory-Related Components Needed?

Sometimes an application needs multiple context sources, yet each component must have an independent responsibility and clear coordination rules.

| Source | Role | What to Control |
|---|---|---|
| **ChatMemory** | Fetches recent conversation messages by conversation ID | Window, order, access permissions |
| **ChatMemoryRepository** | Stores and retrieves messages for `ChatMemory` | Lifecycle, durability, concurrency |
| **Vector Store** | Retrieves semantically relevant information | Tenant/user filters, accuracy, and data TTL |
| **Transcript Store** | Stores full history for user viewing or audit | Retention, deletion rights, read permissions |
| **Structured User Profile Store** | Stores preferences or reusable facts | Data provenance, verification, and privacy |

One Advisor using `ChatMemory` and another using a Vector Store **is not necessarily duplicate registration**. However, if both inject **the exact same historical messages** into the prompt, they can still duplicate context. The fix is delineating data responsibilities and capping each source, not simply counting Advisors.

For example: recent dialogue comes from `MessageWindowChatMemory`; reference docs use the Vector Store; full transcripts live in a separate business store. Each serves a distinct purpose. Do not add another Memory Advisor just to get persistence or vector retrieval: that belongs to the repository or the proper retrieval Advisor.

## 12. Security, Cost, and Consistency

Registering a Memory Advisor multiple times affects not only code cleanliness, but also user experience and operations:

**Cost:** if history is injected twice, input token counts rise even when user turns stay constant. Repeated memory reads/writes also increase load on JDBC/Redis. Track actual model tokens and repository access counts rather than just reply length.

**Privacy:** every history injection adds dialogue data into prompts sent to the model. A logging or retrieval Advisor placed at a different chain position can observe a different message set. Duplicated history can multiply the amount of sensitive data processed.

**Authorization:** `conversationId` must be tied to an authenticated user/tenant before reading or writing. Two Memory Advisors add zero protection; without authorization checks, they can amplify data exposure.

**Consistency:** multiple writes, retries, streaming, and concurrent requests can cause duplicates, lost updates, or out-of-order history. Applications with strict requirements must enforce single-turn invariants and per-conversation-ID synchronization strategies.

**Operational observability:** in logs, emit synthetic markers, Advisor names, and read/write operation counts; avoid logging raw prompts, API keys, system messages, tool payloads, or user PII.

## 13. Common Troubleshooting Table

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| Old questions appear twice in prompt | Two Memory Advisors both injecting history | Audit `defaultAdvisors` and per-request `advisors`; inspect prompt in test |
| Repository message count grows abnormally fast | Duplicate `add` calls or retries | Observe `CountingChatMemory`; inspect turn states |
| History truncated prematurely | `MessageWindowChatMemory` processing duplicate messages | Fix duplicate source; inspect `maxMessages` and ordering |
| Same request hits repository multiple times | Two Advisors or extra manual logic | Compare operation counts against a single-Advisor baseline |
| Logs show multiple memory passes | Nested Advisors, retries, or multiple subscriptions | Attach correlation IDs; separate requests from registrations |
| `ChatClient` forgets previous turn | Missing Memory Advisor or wrong conversation ID | Inspect `ChatClient` config, ID, and repository |
| `ChatMemory` bean exists yet has no effect | Bean not wired into the active `ChatClient`'s Advisor | Check where the actual client is constructed |
| Every request gets an isolated history | Creating a fresh `InMemoryChatMemoryRepository` per request | Use a shared repository bean with proper lifecycle |
| History mixed across users | Shared ID or missing owner/tenant check | Authenticate and verify ownership by ID |
| Streaming produces duplicate outcomes | Multiple subscriptions or retry pipeline | Check subscription counts and `Flux` lifecycle |
| Model still called once yet tokens increased | Two Advisors both adding history before the model | Inspect actual message count in prompt |
| Bug persists after switching to JDBC/Redis | Changed store without fixing duplicate Advisor chain | Audit registration logic rather than blaming the backend |

## 14. Verification Exercises

### Exercise 1 — Classify Configurations

For each case below, decide whether there is a risk of duplicate Memory Advisor registration:

1. `ChatClient` A uses one default Memory Advisor; `ChatClient` B uses one default Memory Advisor and the same repository.
2. `ChatClient` A uses one default Memory Advisor; every request to A adds the same Advisor again.
3. `ChatClient` passes only **ChatMemory.CONVERSATION_ID** via **.advisors(spec -> spec.param(...))**.
4. `ChatClient` A has one Memory Advisor, while the service also calls **memory.add(...)** for the same turn.

**Suggested answers:** (1) not inherently duplicated in the same chain; (2) risk of duplicate registration; (3) passes parameter only, adds no Advisor; (4) risk of duplicate writes despite a single Advisor in the chain.

### Exercise 2 — Fix a Misconfigured ChatClient

Given the snippet:

~~~java
ChatClient client = ChatClient.builder(model)
        .defaultAdvisors(memoryAdvisor)
        .build();

String answer = client.prompt()
        .user(question)
        .advisors(memoryAdvisor)
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
~~~

Fix it so each request passes through only one Memory Advisor while still passing the conversation ID. Explain why removing per-request **.advisors(memoryAdvisor)** is necessary while **.advisors(spec -> spec.param(...))** must remain.

### Exercise 3 — Observe Memory Operations

Use `CountingChatMemory` from Section 8.1 with a RAM repository. Send two turns under the same ID via a `ChatClient` with one Memory Advisor registered and record read/write counts. Build a second test setup registering the same Advisor as both default and per-request to compare.

**Success criteria:** distinguish `ChatModel` call count from `ChatMemory` operation counts; read back messages using the underlying memory instance to avoid skewing the wrapper's read counter.

### Exercise 4 — Verify Prompt Against Fixed Input

Create a mock `ChatModel` that records its incoming **Message** list instead of calling a live service. Send two turns with a fixed conversation ID and a unique marker like **BLUE-RAIN-47**. Confirm the marker appears only the expected number of times in the prompt.

**Success criteria:** evaluate based on data actually entering `ChatModel`, not the model's ability to guess an answer.

### Exercise 5 — Streaming and Retries

Have the application return responses using **stream().content()**. Design two tests: completed stream and early-canceled stream. Record subscription counts and repository persistence state. Next, simulate retrying the same request.

**Success criteria:** distinguish one Memory Advisor running multiple times across **separate executions** from two Memory Advisors registered in **the same chain**.

### Exercise 6 — Multiple Context Sources

An assistant uses `ChatMemory` for recent turns, a Vector Store for relevant documents, and a transcript store for full history. Draw a component diagram marking where each component **reads**, **writes**, and **checks permissions**.

**Success criteria:** no two components redundantly write the same USER–ASSISTANT pair; Vector Store queries enforce user/tenant filters.

## 15. Self-Check Questions

1. How do a default-attached Memory Advisor and a per-request Memory Advisor differ?
2. Why does **.advisors(spec -> spec.param(...))** not register another Advisor?
3. Are two `ChatClient`s sharing a `ChatMemoryRepository` necessarily a duplicate Memory Advisor bug?
4. If two Advisors both inject history, what can happen to prompts and token cost?
5. Why can you not assume `ChatModel` is always called twice when a chain has two Memory Advisors?
6. When can a service calling **memory.add(...)** cause effects similar to duplicate Advisor registration?
7. How do you determine which `ChatClient` bean a request actually used?
8. Why is counting Memory Advisor beans in the Spring Context insufficient to know how many links are in a chain?
9. Why should you compare a single-Advisor baseline against a suspected duplicate setup when using read/write counters?
10. Why should you never use the model's natural-language reply as sole evidence?
11. Why is **maxMessages** not a defense against duplicate messages?
12. What extra verification challenges do streaming, retries, and tool calling introduce for history?
13. When is a Vector Store retrieval Advisor not considered a duplicate Memory Advisor?
14. How must `conversationId` be verified to prevent history leaks across accounts?

## 16. Key Takeaways

**A Memory Advisor can be reused across many turns or many `ChatClient`s, yet for every request you must know exactly how many memory-processing passes sit in its chain.** Once **MessageChatMemoryAdvisor** is registered via **defaultAdvisors(...)**, typical callers only need to pass **conversation ID** via Advisor parameters rather than re-adding the same Advisor per request.

When suspecting duplicate configuration, audit **where `ChatClient` is built**, **defaultAdvisors**, **.advisors(...)**, shared factories, and manual write logic. Then observe `ChatMemory` operation counts and actual prompts in tests. Eliminating duplicate registrations keeps history clean, reduces tokens, prevents double writes, and protects consistency; cross-cutting concerns such as authorization, retention, streaming, and retries still require dedicated design.

### References

- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): declaring `defaultAdvisors`, per-request `advisors`, and passing context parameters.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `ChatMemoryRepository`, and Memory Advisors.
- [Spring AI Reference — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor chains and request/response processing order.
