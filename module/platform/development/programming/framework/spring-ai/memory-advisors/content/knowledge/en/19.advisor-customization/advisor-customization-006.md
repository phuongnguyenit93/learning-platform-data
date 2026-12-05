# Creating an Advisor to Control Budget or Select Memory per Request

In a Spring AI application, the same ChatClient can serve many conversation turns with very different purposes. A simple “Hello” does not need dozens of Messages and RAG documents loaded; a question like “Compare last week's design decision” may need broader history and semantic memory. If the application uses **a single fixed context configuration** for every request, token costs rise easily, answers get noisy, or data from unnecessary sources is sent to the model.

A **custom Advisor** lets you intervene in the **ChatClient** processing chain to enforce a unified policy: reject over-budget requests, choose memory read scope, limit retrieval, emit metrics, and decide when to ask the user instead of expanding context. However, an Advisor **neither enforces an exact token budget by itself** nor **performs data authorization on its own**. To stay safe, you must distinguish estimated bounds from exact token counts, storage scope from authorized read scope, and per-request varying policy from shared state.

This lesson belongs to the **Advisor Customization** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. We will build a **CallAdvisor + StreamAdvisor checking Prompt size**, integrate MessageChatMemoryAdvisor, analyze per-request memory selection, outline updates for Session Memory 2.1, and connect Vector Store/RAG. Examples include tests for privacy, cost, consistency, streaming, and concurrent users.

> **Version scope:** The CallAdvisor, StreamAdvisor, ChatClientRequest, and ChatClientResponse examples here apply to Spring AI 1.0+ API lines offering these interfaces. Starting in Spring AI **2.1.0**, ChatMemory, ChatMemoryRepository, and MessageChatMemoryAdvisor are marked deprecated in favor of **Session Memory**; VectorStoreChatMemoryAdvisor remains supported. Pin your dependency version and run integration tests before using this code in production.

## 1. When Should You Write a Custom Advisor?

Spring AI already provides common Advisors: MessageChatMemoryAdvisor, VectorStoreChatMemoryAdvisor, QuestionAnswerAdvisor, RetrievalAugmentationAdvisor, and session Advisors. Do not rewrite them if default configuration suffices.

A custom Advisor fits when a rule **cuts across many calls**, for example:

| Need | Should you use a custom Advisor? | Limits to understand |
| --- | --- | --- |
| Reject an oversized Prompt before sending to ChatModel | Yes; easy to apply consistently to call/stream | Must count real tokens accurately if guaranteeing by tokens |
| Apply default limits per user/tenant group | Possible | Must derive permissions server-side, never trust client-supplied config |
| Track tokens/cost and request type | Can combine Advisor and telemetry | Actual usage is only known after the call and may be missing on some streams |
| Choose a short or long history window | Yes, or configure Session Memory per request | Must consider memory APIs that support runtime policy |
| Choose in-memory/JDBC store per request | Consider a controlled service/router | Must never mutate shared state on a singleton Advisor |
| Choose topK by RAG question type | Can coordinate via supported Advisors/params | topK is neither a token budget nor a permission check |
| Limit tool call rounds | Prefer dedicated tool-call limit mechanisms first | A Memory Advisor does not replace tool execution limits |
| Authorize conversation ID or Document | Enforce at business/repository layer; Advisor can double-check | Never treat the Prompt as a security boundary |

**Priority rule:** use standard features first; write an Advisor when there is a **request-handling policy** that needs reuse, auditing/metrics, or coordination across other components.

## 2. Seeing the Advisor's Proper Place in ChatClient

An Advisor wraps the ChatModel invocation. The Spring AI API provides these core interfaces:

- **CallAdvisor** and **CallAdvisorChain** for synchronous calls.
- **StreamAdvisor** and **StreamAdvisorChain** for streaming.
- **ChatClientRequest** carrying the Prompt and call context.
- **ChatClientResponse** carrying the result and chain context.
- **getOrder()** determining Advisor ordering; **smaller** values run earlier on the request path.
- **getName()** identifying the Advisor in observability and tests.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant A as Authenticated Service
    participant C as ChatClient
    participant M as Memory Advisor
    participant B as Custom Budget Advisor
    participant L as ChatModel

    U->>A: Asks in thread T
    A->>A: Verify tenant/user and policy
    A->>C: UserMessage + conversationId + profile
    C->>M: Read history for thread T
    M->>B: Context-enriched Prompt
    B->>B: Check configured limit
    alt Within limit
        B->>L: Allow request
        L-->>B: ChatResponse
        B-->>M: ChatClientResponse
        M-->>C: Update memory per contract
        C-->>A: Answer
    else Over limit
        B-->>M: Exception, skip ChatModel
        M-->>C: Handle error per contract
        C-->>A: Report limit exceeded
    end
~~~

This is a **conceptual diagram** with Memory Advisor positioned before Budget Advisor. Not all Advisors build the Prompt the same way; verify actual `getOrder` values and which data is present at check time.

### Why Does Order Matter?

Suppose Budget Advisor checks the question “Hello” at just 5 characters **before** Memory Advisor loads 200 long Messages into the Prompt. Its budget decision relies solely on the raw question, failing to reflect the context the model actually receives.

Conversely, placing Budget Advisor **after** Memory Advisor and Retrieval Advisor lets it see content added upstream. However, reading ChatMemory or querying Vector Store may **already have consumed resources** before the budget blocks the model call.

Thus two checkpoints may be needed:

1. **Early gate:** check permissions, quota, requests/minute, and egregiously huge inputs **before** retrieving memory/RAG.
2. **Late gate:** inspect the Prompt after relevant components have added context, yet **before** sending to ChatModel.

A single custom Advisor cannot automatically cover all costs if data keeps getting added by downstream Advisors or inside a tool-calling loop.

## 3. Four Easily Confused Budget Types

| Budget | Unit | Where placed? | Limitation |
| --- | --- | --- | --- |
| **Input size** | Characters/bytes | API or Advisor | Does not accurately measure tokens |
| **Prompt tokens** | Tokens per model tokenizer | Estimator or Prompt builder layer | Must include Messages, tool schemas, media, retrieval |
| **Output tokens** | Max generated tokens | Model-specific ChatOptions | Not an arbitrary Advisor param |
| **Monetary/cost budget** | Currency, allocated quota | Quota service + usage meter | Pricing varies by model, region, caching, embeddings/tools |
| **Retrieval budget** | topK, chunk count, bytes, or tokens | Retrieval Advisor/Vector Store | topK caps Documents, not tokens |
| **Time budget** | Deadline/timeout | HTTP, ChatModel, tools, Reactor | Timeouts do not reliably cancel every side effect |

At a minimum, a **valid Prompt** must leave room for:

~~~text
Model context window budget
  = SystemMessage
  + Messages from ChatMemory/Session Memory
  + New UserMessage
  + Injected RAG Documents/chunks
  + Tool descriptions or tool results
  + Provider formatting/role overhead
  + Reserved tokens for the response
~~~

If a model has context window C, a design might require:

~~~text
estimatedInputTokens + reservedOutputTokens <= C - safetyMargin
~~~

This is a **design inequality**. It is meaningful only when estimates cover all components, match the model, and include overhead. Dividing `String` length by four cannot become an exact token guarantee across all languages, models, or multimodal inputs.

### “Pre-Request” vs. “Post-Request” Budget

**Before the call:** estimate tokens/input, check remaining quota, or block over-limit requests.

**After the call:** ChatResponse may supply actual usage and costs can be billed/reconciled. Post-call usage **cannot retroactively prevent** the just-completed request from spending money. For strict financial quotas, **reserve quota upfront** and finalize/roll back against actual usage afterward, with clear policies for errors, streaming, and retries.

## 4. Designing a Custom Advisor Checking Prompt Size Budget

We start with a **character limit across text Messages**. This is straightforward and gives baseline protection, yet **must never be called an exact token budget**.

Illustrative policy:

~~~text
Profile STRICT:
  maxPromptTextChars = 4_000

Profile STANDARD:
  maxPromptTextChars = 12_000

If profile missing:
  Use STRICT (never auto-upgrade limit)

If unknown profile:
  Reject (fail closed)

If limit exceeded:
  Do not call nextCall / nextStream
~~~

The profile value must be selected by the **server after authentication and authorization**. If the client could submit `STANDARD` itself, a caller could raise their own budget unless an authorization step prevents it.

### Advisor Structure

A custom Advisor implements **CallAdvisor and StreamAdvisor** so the same policy applies to both execution paths:

~~~java
import java.util.Objects;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.messages.Message;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;

public final class PromptCharacterBudgetAdvisor
        implements CallAdvisor, StreamAdvisor {

    public static final String PROFILE_KEY = "app.budget.profile";

    public enum Profile {
        STRICT, STANDARD
    }

    @Override
    public String getName() {
        return "PromptCharacterBudgetAdvisor";
    }

    @Override
    public int getOrder() {
        // Example: after default MessageChatMemoryAdvisor (+200)
        // but before default ToolCallingAdvisor (+300).
        return Ordered.HIGHEST_PRECEDENCE + 250;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        check(request);
        return chain.nextCall(request);
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain) {

        return Flux.defer(() -> {
            check(request);
            return chain.nextStream(request);
        });
    }

    void check(ChatClientRequest request) {
        Objects.requireNonNull(request, "request");

        Object raw = request.context().get(PROFILE_KEY);
        Profile profile;

        if (raw == null) {
            profile = Profile.STRICT;
        }
        else if (raw instanceof Profile value) {
            profile = value;
        }
        else {
            throw new IllegalArgumentException(
                    "Invalid budget profile");
        }

        long limit = switch (profile) {
            case STRICT -> 4_000L;
            case STANDARD -> 12_000L;
        };

        long chars = request.prompt()
                .getInstructions()
                .stream()
                .map(Message::getText)
                .filter(Objects::nonNull)
                .mapToLong(String::length)
                .sum();

        if (chars > limit) {
            // Never log Message contents or sensitive tokens.
            throw new PromptSizeExceededException(
                    "Prompt size exceeds policy");
        }
    }

    public static final class PromptSizeExceededException
            extends RuntimeException {

        public PromptSizeExceededException(String message) {
            super(message);
        }
    }
}
~~~

**Limitations to document explicitly when using this pattern:**

- Sums only **characters in `Message.getText()`**, excluding media, tool schemas, provider formatting overhead, and embedding costs.
- Sees only the **Prompt at exact order `+250`**. If RAG runs after this Advisor or tool output is added in a subsequent round, that content is not yet included in the count.
- Does not truncate Messages or build a new Prompt; the Advisor **blocks the request** when over threshold. This is an illustrative gate policy, not a compactor.
- Some Messages contain non-text payloads; validate media sizes, tool definition counts, and other payloads separately.
- Never turn this generic exception into an HTTP message exposing Prompt size or content. Map errors to clear API statuses like request too large without logging private data.
- For streaming, **Flux.defer** performs the check at subscription time, avoiding `nextStream` when blocked; it does not handle quota, retries, or idempotency on its own.

### Why getOrder +250?

Per Spring AI 2.x default documentation, **MessageChatMemoryAdvisor** typically sits at **HIGHEST_PRECEDENCE + 200**, and **ToolCallingAdvisor** at **+300**. Budget Advisor `+250` sits **after** Message memory yet **before** the tool loop, inspecting the history added on the initial call.

However, if a Retrieval Advisor has an order **greater than +250**, it runs after the budget gate and can inject thousands of document characters unseen by the gate. With Session Memory 2.1, **SessionMemoryAdvisor** defaults to **+1000 inside the tool loop**, so `+250` also will not see the session history view. **Never treat `getOrder +250` as a comprehensive token cap guarantee** across all configurations.

To make a budget gate see the final Prompt:

1. Specify the order of every relevant Advisor in the project.
2. Check actual `getOrder` values rather than relying on list declaration order.
3. Test with Memory/RAG/tools enabled and capture the Prompt received by a ChatModel stub.
4. Place a gate or additional check right at the boundary before ChatModel when needed.
5. Never allow an Advisor downstream of the gate to add unbounded data without re-checking.

## 5. Integrating Budget Advisor with ChatMemory and ChatClient

A demo configuration using the Spring AI ChatMemory API:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BudgetChatConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory memory) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build(),
                        new PromptCharacterBudgetAdvisor()
                )
                .build();
    }
}
~~~

Production systems can use a JDBC `ChatMemoryRepository` for durable persistence. Account for read/write costs and the possibility of multiple instances handling the same conversation.

A call with its own **conversation ID** and **budget profile**:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String answer = chatClient.prompt()
        .user("Explain how MessageChatMemoryAdvisor works.")
        .advisors(spec -> spec
                .param(
                        ChatMemory.CONVERSATION_ID,
                        authorizedConversationId)
                .param(
                        PromptCharacterBudgetAdvisor.PROFILE_KEY,
                        PromptCharacterBudgetAdvisor.Profile.STRICT))
        .call()
        .content();
~~~

**authorizedConversationId** must be mapped by the business layer after checking tenant/user/thread permissions. **STRICT** in this example is a server choice, not a field users can freely alter to bypass quota.

Remember: parameters in **advisors(spec -> spec.param(...))** target Advisors, **unlike** template variables in **user(spec -> spec.param(...))** or model options like max output tokens.

### When One ChatClient Is Shared

A single ChatClient bean can serve concurrent requests, so an Advisor must never hold mutable fields like:

~~~java
private String currentConversationId;
private long remainingTokens;
~~~

and update them per call. When two users send parallel requests, these fields get overwritten, applying the wrong quota or memory.

Keep **per-request policy** in immutable context and keep shared limits/usage in a **quota service with transactional/atomic updates**. When multiple instances serve a tenant, even an `AtomicLong` inside one JVM cannot act as a system-wide quota source.

## 6. Upgrading from Character Checks to Token and Cost Controls

For real token limits, separate **policy decisions** from **Prompt estimation**. You can define an application interface:

~~~java
import org.springframework.ai.chat.prompt.Prompt;

public interface PromptTokenEstimator {

    // Estimates per active provider/model,
    // counting Messages, tool schemas, media, and required retrieval.
    long estimateInputTokens(Prompt prompt);
}
~~~

An enhanced budget gate can use:

~~~java
long estimatedInput = estimator.estimateInputTokens(
        request.prompt());

long reservedOutput = policy.reservedOutputTokens();

long total = Math.addExact(
        estimatedInput,
        reservedOutput
);

if (total > policy.contextWindowTokens()) {
    throw new PromptBudgetExceededException(
            "Insufficient context budget");
}
~~~

This is an **algorithmic illustration**, not a built-in token-counting API that works automatically for every ChatModel. `estimator` and `policy` must be defined by the application, matched to the model/provider, and tested. If the model/adapter offers an exact token-count API, prefer it; if using an estimator, keep a safety margin and calibrate against real usage.

### Composite Budget of a Request

~~~mermaid
flowchart TD
    API["API: authenticated actor"] --> EARLY["Early quota/rate gate"]
    EARLY --> MEMORY["Memory Advisor loads history"]
    MEMORY --> RAG["Retrieval Advisor fetches authorized Documents"]
    RAG --> FINAL["Estimate context-enriched Prompt"]
    FINAL --> CHECK{"Within token/cost budget?"}
    CHECK -- "No" --> POLICY["Controlled compaction or reject"]
    CHECK -- "Yes" --> MODEL["ChatModel call/stream"]
    MODEL --> USAGE["Read usage if available"]
    USAGE --> SETTLE["Reconcile quota, metrics, cost"]
~~~

When the budget is exceeded, you can **reject immediately**, **reduce retrieval Document count**, **pick a shorter history window**, **summarize with provenance**, or **ask the user to narrow the question**. Never slice half of a `ToolResponseMessage` pair or delete an essential `SystemMessage` just to make room.

**Monetary quota differs from Prompt budget:** model tokens, embeddings, Vector Store queries, external tools, retries, and caching each carry different pricing. An Advisor blocking oversized Prompts does not implement full billing on its own.

## 7. Options When Budget Is Exceeded

A responsible solution should not handle every overflow by crudely slicing Strings.

| Strategy | Benefit | Risks and conditions |
| --- | --- | --- |
| Reject early | Never calls model with over-cap Prompt | UX must clearly explain why it was not processed |
| Reduce RAG topK | Fewer Documents | May miss crucial evidence |
| Shorten chunk size | Trims less relevant text | Cutting negations/definitions can invert meaning |
| Deduplicate content | Eliminates redundant tokens | Must preserve provenance and context |
| Pick most recent Messages | Fits short follow-up questions | Loses older facts |
| History summarization/compaction | Keeps key points in fewer tokens | Summaries can err and carry their own cost |
| Semantic memory retrieval | Fetches only semantically close facts | Must verify provenance, permissions, and recency |
| Switch to larger-context model | Holds more context | Can raise costs and alter data policies |

With **MessageWindowChatMemory**, `maxMessages` caps **the number of Messages retained** and may include rules preserving `SystemMessage` or turn boundaries. It does not equate to a token limit. Never mutate `maxMessages` on a shared singleton bean between request A and request B to fake a runtime policy.

In Spring AI 2.1, Session Memory separates the durable event log from the active view, making it easy to apply **EventFilter/compaction** to choose how much history enters each call without deleting underlying history.

## 8. “Selecting Memory per Request” Actually Involves Three Decisions

The phrase “select memory” can refer to three completely distinct problems:

| Decision | Question | Example |
| --- | --- | --- |
| **Select storage** | Where to read/store? | RAM, JDBC, Redis, or SessionRepository |
| **Select scope** | Which conversation/tenant's data may be used? | Thread A authorized for user X |
| **Select history slice for Prompt** | How many Messages, events, or docs to read? | Last 5 turns, 10 turns, or relevant semantic memory |

A “short” policy may simply mean **reading less history**, not switching to a separate in-memory database. If the same conversation jumps from JDBC to RAM without a migration plan, the chatbot appears to “forget” facts even though the JDBC rows still exist.

Therefore, before writing a **MemoryRoutingAdvisor**, clarify the desired output:

- **View policy:** adjusts how many Messages/events enter the Prompt **without changing the data source**.
- **Storage policy:** explicitly picks repository and retention, requiring migration when changing types.
- **Retrieval policy:** decides whether to use Vector Store, what `topK` to use, and which sources to filter.
- **Access policy:** defines what the user is permitted to read, never chosen by similarity score.

### Two Business Policy Profiles

~~~text
SHORT:
  Read fewer Messages/events.
  Skip long-term memory retrieval when the question does not depend on past turns.
  Allocate fewer tokens to history.

DEEP:
  Read more Messages/events within authorized bounds.
  May retrieve semantic memory and sourced documents.
  Still subject to token/cost budget and access rights.
~~~

Both SHORT and DEEP can share **the same durable repository**, differing only in **view** and retrieval policy. This is usually the right design when users want continuity in the same conversation across mode switches.

**Never equate DEEP with “read all data”.** This mode still requires filtering by conversation, tenant, permissions, recency, and token budget.

## 9. Simple, Clear-Responsibility Pattern: Service Selects a Pre-Configured ChatClient

In Spring AI 1.x architectures using the ChatMemory API, a clean pattern is configuring **two immutable ChatClients** with distinct memory policies, then letting the service pick based on verified configuration.

~~~mermaid
flowchart TD
    REQ["HTTP request: actor + thread + question"] --> AUTH["Verify tenant/user/thread"]
    AUTH --> POLICY["Thread or actor memory policy"]
    POLICY --> CHOOSE{"Profile?"}
    CHOOSE -- "SHORT" --> CLIENT1["ChatClient short"]
    CHOOSE -- "DURABLE" --> CLIENT2["ChatClient durable"]
    CLIENT1 --> MEM1["Small MessageWindowChatMemory"]
    CLIENT2 --> MEM2["Durable MessageWindowChatMemory"]
    MEM1 --> REPO1[("Repository A")]
    MEM2 --> REPO2[("Repository B")]
    CLIENT1 --> MODEL["ChatModel"]
    CLIENT2 --> MODEL
~~~

**Important:** the diagram shows two separate stores, so history **is not shared by default**. This is a **storage policy** choice, not the optimal way to vary the context window of an active thread from turn to turn.

### Illustrative Configuration of Two Storage Profiles

~~~java
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

public final class MemoryProfileClients {

    public enum StorageProfile {
        EPHEMERAL, DURABLE
    }

    public static Map<StorageProfile, ChatClient> create(
            ChatModel model,
            ChatMemoryRepository durableRepository) {

        ChatMemory ephemeral = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(8)
                .build();

        ChatMemory durable = MessageWindowChatMemory.builder()
                .chatMemoryRepository(durableRepository)
                .maxMessages(24)
                .build();

        ChatClient ephemeralClient = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(
                                ephemeral).build(),
                        new PromptCharacterBudgetAdvisor()
                )
                .build();

        ChatClient durableClient = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(
                                durable).build(),
                        new PromptCharacterBudgetAdvisor()
                )
                .build();

        return Map.of(
                StorageProfile.EPHEMERAL, ephemeralClient,
                StorageProfile.DURABLE, durableClient
        );
    }

    private MemoryProfileClients() {}
}
~~~

Here **durableRepository** is supplied by application configuration (such as JDBC), not created by reusing the same in-memory repository and calling it durable. The example creates two distinct Memory instances with **different persistence characteristics** and different window sizes.

**Limitation:** each profile owns its own data store. If the same thread switches from EPHEMERAL to DURABLE, history does not migrate automatically. Either start a new thread with a clear notice, or implement transactional migration with permission and integrity checks. If your goal is merely changing how many Messages are read within **the same conversation**, pick a different approach.

### Service Checking Permissions and Selecting by Server State

~~~java
import java.util.Map;
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public final class ProfiledChatService {

    public record Actor(UUID tenantId, UUID userId) {}

    public record AuthorizedThread(
            String memoryKey,
            MemoryProfileClients.StorageProfile storageProfile) {}

    public interface ThreadPolicyDirectory {

        // Check permissions and return trusted memoryKey + profile.
        AuthorizedThread requireWritableThread(
                Actor actor, UUID threadId);
    }

    private final Map<MemoryProfileClients.StorageProfile, ChatClient>
            clients;
    private final ThreadPolicyDirectory directory;

    public ProfiledChatService(
            Map<MemoryProfileClients.StorageProfile, ChatClient> clients,
            ThreadPolicyDirectory directory) {
        this.clients = Map.copyOf(clients);
        this.directory = directory;
    }

    public String ask(
            Actor actor, UUID threadId, String question) {

        AuthorizedThread thread =
                directory.requireWritableThread(actor, threadId);

        ChatClient client = clients.get(thread.storageProfile());

        if (client == null) {
            throw new IllegalStateException(
                    "Unsupported memory profile");
        }

        return client.prompt()
                .user(question)
                .advisors(spec -> spec
                        .param(
                                ChatMemory.CONVERSATION_ID,
                                thread.memoryKey())
                        .param(
                                PromptCharacterBudgetAdvisor.PROFILE_KEY,
                                PromptCharacterBudgetAdvisor.Profile.STRICT))
                .call()
                .content();
    }
}
~~~

**Actor** must come from the server's authenticated session. `ThreadPolicyDirectory` is an application-implemented business contract; it must check tenant, thread membership, write access, and the thread's assigned profile. The service above must never accept an unverified `memoryKey` or `storageProfile` straight from the client and trust it.

**Selecting between two ChatClients** happens in the service itself, not inside an Advisor swapping repositories at runtime. That is deliberate: each Memory Advisor continues reading/writing its proper repository; the service never calls `ChatMemory.add` redundantly and introduces no shared mutable state.

### Why Not Create a New ChatClient or ChatMemory per Request?

Creating a fresh in-memory repository per request loses prior context. Dynamically creating ChatClients and Memory Advisors with new storage configs on every turn also complicates connection pools, caches, observability, and dependencies. Build immutable configurations at startup or in lifecycle-managed factories, then select using verified thread identifiers.

## 10. Preferred Pattern for the Same Conversation: Change View, Not Store

If the real goal is **reading more or less history from the same thread**, it is better to keep **one memory source** and select its **view** per request.

### Why Not Mutate maxMessages on a Shared Bean?

With **MessageWindowChatMemory** in the ChatMemory API, `maxMessages` is part of the built memory policy. Creating two `MessageWindowChatMemory` instances with different `maxMessages` backed by **the same ChatMemoryRepository** does not automatically yield two read-only views:

- A short-window memory may **actually evict older Messages from the repository**.
- The second, longer-window memory will not be able to read back evicted data.
- Two policies writing concurrently to the same conversation ID can produce unpredictable outcomes.
- This is not equivalent to “read 5 Messages instead of 20” over an intact durable transcript.

Hence, if using ChatMemory 1.x and needing **per-request Message counts** while retaining full history, you need a separate transcript store with an independently designed **view builder/read policy**, or migrate to Session Memory with its event log/view separation.

### Spring AI 2.1: Per-Request EventFilter

In Spring AI **2.1**, Session Memory separates:

- **SessionRepository/event log:** persisted session data.
- **Active view:** events currently injected into the Prompt.
- **EventFilter:** selects which events load into the view for a single call.
- **MessageFilter:** selects which Message types are stored in the log; **not** a read limit.

Example using **SessionMemoryAdvisor.EVENT_FILTER_CONTEXT_KEY** to vary the read window per request:

~~~java
// Spring AI 2.1; adjust imports to your project version.
// chatClient already has SessionAdvisors configured for the same SessionService.

int historyLimit = 5; // Decided by server policy, never trust the client.

String answer = chatClient.prompt()
        .user("Summarize the latest decision.")
        .advisors(a -> a
                .param(
                        SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY,
                        authorizedSessionId)
                .param(
                        SessionMemoryAdvisor.EVENT_FILTER_CONTEXT_KEY,
                        EventFilter.lastN(historyLimit)))
        .call()
        .content();
~~~

This API is documented in Spring AI 2.1, **not a built-in method on MessageWindowChatMemory 1.x**. It requires version-matching `SessionService`/`SessionAdvisors`. An event-log window may expand to **valid turn boundaries** so it does not emit an orphaned `ToolResponseMessage` or half of a cut turn.

**EventFilter controls reads; it does not delete stored events.** If the application wants shorter durable retention, configure a separate retention/deletion policy.

### Do You Need a Custom Advisor Just to Select a View?

If you only need to pick **EventFilter.lastN(5)** vs. **lastN(20)** per request, prefer the runtime parameter of the built-in `SessionMemoryAdvisor`. A custom Advisor can still help **decide and validate** `historyLimit`, yet it should not duplicate Session Memory internals.

A clean pipeline can look like:

~~~text
Authenticated request
  -> PolicyService resolves historyLimit per actor/thread/intent
  -> Advisor param(EventFilter.lastN(historyLimit))
  -> SessionMemoryAdvisor applies per-request view
  -> Budget Advisor observes/constrains further
  -> ChatModel
~~~

If you must build a custom Advisor reading a custom memory store, you take ownership of role assembly, ordering, Message persistence, error handling, streaming, tool-call integrity, and clearing. Never assume **putting a custom key in `request.context`** makes built-in Memory Advisors switch stores automatically.

## 11. Selecting Semantic Memory with Vector Store by Question Type

Not every question needs a Vector Store lookup. For example:

~~~text
User: "Compute 2 + 2"
  -> No need to read personal memory or project documents.

User: "Continue the Java example I just asked for."
  -> Short-term history from the same conversation may suffice.

User: "What data retention policy did we decide on last month?"
  -> Likely needs retrieving past decisions from transcript/Vector Store.

User: "What is the current order status?"
  -> Needs an authoritative business system rather than stale memory.
~~~

A **RetrievalPolicy** can choose:

| Question type | Preferred source | Policy |
| --- | --- | --- |
| General knowledge | Current Prompt and system prompt | Disable RAG if unnecessary |
| Following recent context | ChatMemory or Session view of same thread | Small window favoring recent turns |
| Long-term recall | Authorized Vector Store or transcript store | Modest topK, provenance, and timestamps |
| Comparing multiple decisions | Ordered transcript plus sourced RAG | May fetch more candidates and rerank |
| Rapidly changing data | API/system of record | Never trust stale memory as final authority |
| Sensitive requests | Authorized source with verification | Never fall back to another tenant/user |

A policy Advisor can decide **whether to invoke retrieval** or pass parameters to the appropriate Retrieval Advisor. Keep clear distinctions:

- **Short/ambiguous questions** may need rewriting using history before retrieval.
- **topK** is candidate Document count, not token count.
- **Similarity threshold** is not a precision probability.
- **Metadata filters** must actually be enforced by the Vector Store/backend.
- **Access rights** are verified in business and query layers; the model must never decide which data is authorized.

### Never Escalate Permissions When There Are “No Hits”

If User A finds no documents in tenant A, **never automatically search tenant B** “for more context”. A request lacking evidence must be allowed to state there is insufficient evidence or ask clarifying questions.

Semantic memory helps retrieve distant facts; **it creates no exceptions to ACLs**.

## 12. Designing a Testable Policy Advisor

A well-designed custom Advisor keeps few, clear responsibilities:

~~~mermaid
flowchart TD
    IN["ChatClientRequest + context"] --> READ["Read server-set profile"]
    READ --> VALID{"Valid profile?"}
    VALID -- "No" --> FAIL["Reject, skip next"]
    VALID -- "Yes" --> CHECK["Compute budget over visible data"]
    CHECK --> ENOUGH{"Within limit?"}
    ENOUGH -- "No" --> LIMIT["Reject or request context reduction"]
    ENOUGH -- "Yes" --> NEXT["chain.nextCall or nextStream"]
    NEXT --> OBS["Emit safe metrics / track usage"]
~~~

Design principles:

1. **Single responsibility:** Budget Advisor handles budget; AccessPolicyService handles permissions; Memory Advisor handles memory. When coordination is required, use a policy service with an explicit contract.
2. **Per-request parameters:** use context or Advisor parameters, never store current user state on a singleton.
3. **Never trust client params:** the service must validate before setting budget/profile.
4. **Fail closed:** when profile is invalid or permissions cannot be verified, reject instead of enabling unlimited mode.
5. **Never mask backend errors as empty memory:** distinguish permission denied, no-match, and retrieval failure.
6. **Support both call and stream:** implementing only `CallAdvisor` lets `.stream()` **bypass the policy**.
7. **Budget across all sources:** never promise a token limit when counting only characters.
8. **Emit metrics without logging content:** Message count, estimated tokens, block reason, latency, and appropriate usage.

### Why Not Mutate Context Directly?

In Spring AI, `ChatClientRequest`'s context carries data across Advisors. Depending on version, context may be immutable. To modify the Prompt or context, use **request.mutate()** and matching builder APIs instead of casting to mutate a shared Map.

Conceptual example:

~~~java
// On versions providing ChatClientRequest.Builder:
ChatClientRequest changed = request.mutate()
        .context("app.policy.checked", Boolean.TRUE)
        .build();

return chain.nextCall(changed);
~~~

This snippet **only sets an internal context flag**. That flag carries no security value if another Advisor or client could spoof it; consumers of the flag must trust only the layer that sets it and never skip real permission checks.

**Do not rebuild a prompt from raw text and manually inject full history when another Memory Advisor already adds history**, as that duplicates Messages and inflates tokens.

## 13. StreamAdvisor Is Not Just CallAdvisor Called Multiple Times

On the streaming path, ChatModel can emit multiple `ChatClientResponse` chunks over time. **StreamAdvisor** receives a `Flux` and must uphold the reactive contract.

The sample in section 4 places **check(request)** inside **Flux.defer**, meaning:

~~~text
subscribe
  -> validate profile
  -> measure visible prompt
  -> if pass: subscribe chain.nextStream
  -> if fail: emit onError, skip model
~~~

Common pitfalls:

- Calling **subscribe()** inside the Advisor to handle the stream and returning the same `Flux`. That can trigger two model requests.
- Calling **block()** on the event loop or running synchronous JDBC inside a callback without an appropriate scheduler.
- Sharing a `StringBuilder` on a singleton Advisor, mixing deltas from different requests.
- Calling **nextStream** before checking and only throwing afterward, letting the model call start spending money.
- Treating **onComplete** as proof that memory committed; that depends on Advisor placement and repository behavior.
- Catching errors and returning a fake “success” reply, leaving quota and memory state inconsistent.

If policy only **checks before the request**, there is no need to aggregate every chunk. If measuring post-stream tokens/cost, use proper usage APIs and define when usage is reported, especially on cancel or timeout.

### Budget Cancellation and Retries

A streaming request may be cancelled after consuming part of its tokens. The quota service must define whether to keep the estimate, reconcile available usage, or apply a failed-request cost policy. Never assume errors or cancellations are automatically **free of cost**.

When the application retries after a timeout, the same turn can spend extra tokens and sometimes write Messages a second time. You need a `requestId`/`turnId` and an idempotency policy independent of Prompt blocking.

## 14. Tenant and User Quotas in Multi-Instance Environments

Prompt size limits are only a small piece of **operational budgeting**. With multiple tenants, quotas typically include:

~~~text
Tenant Alpha:
  maxRequestsPerMinute = 100
  maxEstimatedTokensPerDay = 1_000_000

User Lan:
  maxConcurrentRequests = 2
  maxContextTokensPerRequest = 10_000

Thread T:
  memoryProfile = SHORT
  retrievalTopK = 3
~~~

These numbers are **business examples**, not Spring AI defaults.

If each instance uses an `AtomicLong` to track usage, two instances can together exceed the cap. Production needs a quota service with **atomic** storage, transactions, or a distributed rate-limiting system.

### Reserve/Settle Lifecycle

~~~mermaid
sequenceDiagram
    autonumber
    participant API as API
    participant QUOTA as QuotaService
    participant MEM as Memory/Retrieval
    participant LLM as ChatModel

    API->>QUOTA: Reserve by actor/model/requestId
    alt Insufficient quota
        QUOTA-->>API: Reject
    else Quota available
        QUOTA-->>API: ReservationId
        API->>MEM: Load authorized context
        MEM-->>API: Selected Prompt
        API->>LLM: call/stream
        LLM-->>API: Result and usage if available
        API->>QUOTA: Settle against actual usage
    end
~~~

Reservations must use a **stable requestId** so retries or concurrent requests do not reserve twice unintentionally. For failed generations, apply an explicit settle/expire policy; never release the entire quota if real cost was already incurred.

**An Advisor does not replace a billing ledger.** An Advisor can measure and request reservations, while synchronization and durability belong in `QuotaService`/DB.

## 15. ChatMemory Windows and Semantic Memory Have Different Limits

To combine memory policies with budgets, understand each layer clearly:

| Component | Natural boundary | Does not solve by itself |
| --- | --- | --- |
| MessageWindowChatMemory | Number of Messages kept in window | Exact token budget and full transcript storage |
| ChatMemoryRepository | Reads/writes Messages by conversation ID | Tenant authorization and quotas |
| SessionMemoryAdvisor | EventFilter on active view | Costs from tools/RAG outside the view |
| VectorStoreChatMemoryAdvisor | Finds similar memories via Vector Store | Document quality, freshness, and ACLs unless designed |
| QuestionAnswerAdvisor/RAG | Adds relevant docs to Prompt | Cost of memory, tool schemas, and output |
| Custom Budget Advisor | Blocks/steers based on visible policy | Downstream data added after gate and real tokens without an estimator |

For example, to slim down a Prompt on follow-up questions about ChatMemory, you might keep the **last 5 Messages**; yet if RAG runs with `topK = 10` and long Documents, the total Prompt can still blow past limits.

Conversely, a memory window with `maxMessages = 20` of short few-word Messages can be cheaper than 3 Messages containing long documents. Hence **maxMessages and topK are neither currency nor token units**.

### Do Not Mix Outdated Facts into the Prompt Just to Fill Context

A Vector Store memory may say a user prefers Java, while a recent Message in the thread confirms they switched to Kotlin. If an Advisor merges both sources without handling ordering/timestamps, the model may answer incorrectly.

Store **source, updatedAt, version, confirmation status** for semantic memories, and prioritize current, trusted, in-scope facts.

## 16. Responsibility Around Tool Calls and Structured Messages

Some ChatClient turns include tool calls or `ToolResponseMessage` items. **Never delete Messages arbitrarily** to save tokens in ways that break the sequence:

~~~text
UserMessage("Order 42?")
AssistantMessage(toolCall id=call-7)
ToolResponseMessage(id=call-7, status=IN_TRANSIT)
AssistantMessage("Order is in transit")
~~~

If you drop the `AssistantMessage` containing the tool call while keeping the `ToolResponseMessage`, several providers reject the Prompt because a tool result has no matching call. Keeping the tool call while dropping its response likewise leaves the Prompt missing required data.

Therefore a custom Advisor **must not blindly prune Messages from the front of the list**. When trimming history, prefer:

- Trimming at **turn boundaries** (a `UserMessage` and subsequent Messages belonging to that turn).
- Never splitting tool-call/tool-response pairs.
- Summarizing or compacting entire turns via an appropriate mechanism.
- Using **Session Memory** in 2.1 to separate log and view while preserving structured Message integrity.

In Spring AI 2.x, **ToolCallingAdvisor** can run multiple tool-calling rounds inside one ChatClient call. A budget gate before the tool loop sees only context **prior to future tool results**; cap **round count, tool output size, and tokens** at each round as needed.

## 17. Privacy and Authorization When Selecting Memory

A custom memory profile must never become a shortcut bypassing permissions.

Dangerous example:

~~~text
Request from user-A:
  conversationId = "tenant-B:thread-secret"
  memoryProfile = "DEEP"
  retrievalTopK = 50
~~~

If an Advisor blindly trusts these parameters and reads data, it can leak tenant B's conversation. Derive allowed data from the **authenticated actor** and **thread permission table**, never from unverified profile names or request body fields.

Rules:

1. Authenticate tenant and user.
2. Verify user permission on the thread/memoryKey.
3. Load policy/profile from a trusted record or validate every requested change.
4. Filter Vector Store by tenant, scope, user/thread, and source-data ACLs.
5. Keep secrets and unauthorized data out of Prompts, logs, and traces.
6. Never broaden searches into another tenant when no hits are found.
7. Re-check permissions or versions on long streams, especially if user access is revoked mid-flight.

**Context params only carry runtime values to Advisors; they do not establish ACLs.**

### When Memory Must Be Deleted

`ChatMemory.clear(conversationId)` manages data in the corresponding `ChatMemory`, without automatically deleting transcripts, Session Memory, Vector Store, or backups. Likewise, switching from `DURABLE` to `EPHEMERAL` **does not delete previously persisted history**.

If the product offers a “Forget data” feature, define the erasure scope and handle **in-flight older requests** that might write history back after a clear. Use epoch/version checks and per-conversation transactions/coordination.

## 18. Diagnosing Common Errors

| Symptom | Cause | How to inspect |
| --- | --- | --- |
| Budget Advisor passes yet model returns context length exceeded | Gate counted only chars or ran before RAG/tools | Inspect final Prompt, tokenizer/model, and Advisor order |
| Request uses another user's policy | Advisor/service stores profile in mutable field | Use per-request context and stateless services |
| Assistant forgets when switching memory profile | Two ChatClients point to two different repositories | Define storage policy and migration |
| `maxMessages` changed yet old data is unreadable | Window already evicted Messages from repository | Do not treat storage window as a read-only view |
| Streaming request exceeds budget despite call being blocked | Implemented `CallAdvisor` without `StreamAdvisor` | Implement and test both |
| RAG documents still too long | RAG runs after budget check or topK too high | Adjust chain and constrain retrieval |
| User picks huge profile themselves | Trusted client input | Validate/decide via server policy |
| Quota exceeded across multiple instances | In-process counter | Atomic `QuotaService` and reserve/settle |
| Rate limit passes yet costs spike | Limited only request count | Account for output, tools, embeddings, retries |
| ChatMemory leaks across tenants | Colliding conversation ID or missing ACL | Verify mapping and permissions before get/add/clear |
| Tool response block severed | Prompt trimmed by isolated Messages | Compact by turn, keep tool-call pairs |
| Vector Store retrieves stale facts | Missing version/freshness | Filter sources and refresh facts |
| `memory.add` called twice | Advisor and service both save | Define a single write owner |
| Quota errors returned as model responses | Caught exception and faked an inappropriate reply | Handle error state separately without writing bogus memory |

## 19. Unit-Testing the Custom Advisor with JUnit and Mockito

To confirm the Budget Advisor **truly blocks** before calling `ChatModel`, test **CallAdvisorChain.nextCall** and **StreamAdvisorChain.nextStream** directly, rather than merely asking the LLM “Do you remember?” or checking frontend exceptions.

### 19.1. Test Valid Requests Proceed

~~~java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.*;

class PromptCharacterBudgetAdvisorTest {

    private final PromptCharacterBudgetAdvisor advisor =
            new PromptCharacterBudgetAdvisor();

    private ChatClientRequest request(
            String text,
            PromptCharacterBudgetAdvisor.Profile profile) {

        return new ChatClientRequest(
                new Prompt(List.of(new UserMessage(text))),
                Map.of(
                        PromptCharacterBudgetAdvisor.PROFILE_KEY,
                        profile
                )
        );
    }

    @Test
    void passesWithinBudgetToNextAdvisor() {
        ChatClientRequest req = request(
                "Hello",
                PromptCharacterBudgetAdvisor.Profile.STRICT
        );

        CallAdvisorChain chain = mock(CallAdvisorChain.class);
        ChatClientResponse expected = mock(ChatClientResponse.class);

        when(chain.nextCall(req)).thenReturn(expected);

        ChatClientResponse actual = advisor.adviseCall(req, chain);

        assertSame(expected, actual);
        verify(chain, times(1)).nextCall(req);
        verifyNoMoreInteractions(chain);
    }

    @Test
    void blocksOversizedRequestWithoutCallingNextAdvisor() {
        ChatClientRequest req = request(
                "x".repeat(4001),
                PromptCharacterBudgetAdvisor.Profile.STRICT
        );
        CallAdvisorChain chain = mock(CallAdvisorChain.class);

        org.junit.jupiter.api.Assertions.assertThrows(
                PromptCharacterBudgetAdvisor
                        .PromptSizeExceededException.class,
                () -> advisor.adviseCall(req, chain)
        );

        verifyNoInteractions(chain);
    }
}
~~~

The first test proves an **eligible** request passes untouched to the next Advisor exactly once. The second proves a request exceeding the character threshold **never calls `nextCall`**.

**Note:** the tests above construct a Prompt with only a `UserMessage` and count characters; they do not prove tokenizer accuracy, position in a Memory/RAG Advisor chain, or HTTP error mapping. Those require integration tests.

### 19.2. Test Streaming Is Blocked Before Upstream Starts

~~~java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.test.StepVerifier;

import static org.mockito.Mockito.*;

class StreamBudgetAdvisorTest {

    @Test
    void rejectsOverBudgetOnSubscription() {
        PromptCharacterBudgetAdvisor advisor =
                new PromptCharacterBudgetAdvisor();

        ChatClientRequest req = new ChatClientRequest(
                new Prompt(List.of(
                        new UserMessage("x".repeat(12001))
                )),
                Map.of(
                        PromptCharacterBudgetAdvisor.PROFILE_KEY,
                        PromptCharacterBudgetAdvisor.Profile.STANDARD
                )
        );

        StreamAdvisorChain chain = mock(StreamAdvisorChain.class);

        StepVerifier.create(advisor.adviseStream(req, chain))
                .expectError(
                        PromptCharacterBudgetAdvisor
                                .PromptSizeExceededException.class)
                .verify();

        verifyNoInteractions(chain);
    }
}
~~~

When the `Flux` is subscribed to, **check(request)** throws an error; since `nextStream` is never called, no model request starts through this chain.

An additional test should use a stub `StreamAdvisorChain` returning several `ChatClientResponse` chunks and verify **no shared buffer**, responses emitted in order, and no extra subscription duplicating calls.

### 19.3. Test Valid, Missing, and Wrong-Type Profiles

| Context input | Outcome per illustrative Advisor |
| --- | --- |
| Missing `PROFILE_KEY` | Selects STRICT |
| `PROFILE_KEY = STRICT` | 4,000-character limit |
| `PROFILE_KEY = STANDARD` | 12,000-character limit |
| `PROFILE_KEY = "STANDARD"` as String | Rejects because code requires enum, no auto-coercion |
| `PROFILE_KEY = integer or Map` | Rejects |
| User lacks upgrade permission | Service layer must select STRICT or reject before calling ChatClient |

Never allow profiles to be chosen via arbitrary String names without proper conversion, validation, and authorization.

## 20. Integration Testing with Memory Advisor and a ChatModel Stub

Unit tests of a custom Advisor **do not prove the final Prompt was measured accurately**. Build a `ChatModel` stub that captures the actual list of Messages sent, then set up these scenarios:

1. Register **MessageChatMemoryAdvisor** and **PromptCharacterBudgetAdvisor** with explicit orders.
2. Create two differently authorized conversation IDs, A and B.
3. Store short history in A and long history in B.
4. Send a very short question in both threads.
5. For A, verify the model is called when the Prompt stays within budget.
6. For B, verify the gate blocks **if history was added before the gate and exceeds the limit**.
7. Change the Budget Advisor's order in tests to prove checking too early misses history.
8. Enable Retrieval Advisor and verify whether RAG docs are counted against the limit.
9. Verify no Message from A leaks into B's Prompt.
10. When calling `stream()`, verify blocking and passing paths match policy.

**Important:** never simulate RAG filtering by putting tenant B's data into the Prompt and checking permissions afterward. **Unauthorized** data must never be retrieved or exposed to the model in the first place.

### System Test Matrix

| Scenario | Required outcome |
| --- | --- |
| Prompt with `UserMessage` only | Passes when within budget |
| `ChatMemory` history makes Prompt large | Budget after memory detects added content |
| RAG runs after Budget Advisor | Test catches that gate is no longer a complete cap |
| Large tool result | Need output size caps at tools and per round |
| Blocked stream | `nextStream`/ChatModel is not invoked |
| Cancelled stream | Quota/usage follows explicit policy; never assume free |
| Two parallel requests | Never mix profiles or conversation IDs |
| Two instances sharing a tenant | Quota is not exceeded via non-atomic updates |
| Switching EPHEMERAL → DURABLE | Never assume history auto-migrates |
| Session Memory `EventFilter.lastN` | View changes while event log persists per policy |
| Clear while older request still runs | Older-generation request does not write stale data unexpectedly |
| User requests unauthorized profile | Rejected or capped to permitted profile |
| Wrong-tenant RAG Document | Blocked by ACL/filter, never enters Prompt |
| Token estimator omits tool schemas | Integration test catches higher actual usage than estimated |
| Model returns content-filtered/truncated | Do not record completion or billing as a normal reply if policy differs |

### What Should Test Data Look Like?

Use synthetic Messages containing no personal data:

~~~text
Tenant Alpha / Thread A:
  User: "I like Java."
  Assistant: "Understood."

Tenant Alpha / Thread B:
  User: "I like Kotlin."
  Assistant: "Understood."

Tenant Beta / Thread C:
  User: "I need a Spring AI guide."
  Assistant: "Understood."
~~~

A turn in A may need A's history, yet **must never** see B's or C's history just because the budget profile is `DEEP`. Memory depth and access control are two independent policies.

## 21. When a True “Memory-Selecting” Advisor Is Required

Sometimes a system requires a **custom CallAdvisor** that directly selects sources and injects data into the Prompt, such as an agent reading multiple business memory stores. If so, the work goes far beyond picking from a Map of store names.

A complete `MemoryRoutingAdvisor` must define:

1. Authenticated conversation ID and tenant/user for the request.
2. Which stores are authorized under this profile.
3. Ordering and roles of Messages read from the store.
4. Which `SystemMessage` must stay separate from historical data.
5. How Messages are merged without injecting the current request's Messages twice.
6. Whether another Memory Advisor is also loading or writing those same Messages.
7. On call success, which Messages are persisted; on error/cancel, what state remains.
8. On streaming, when a complete `AssistantMessage` exists and when commits happen.
9. On tool calls, how valid tool-call/tool-response pairs stay intact.
10. When the user clears history or loses access, how stale in-flight requests are blocked from writing back.

### Architectural Pseudocode for a MemoryRoutingAdvisor

~~~text
adviseCall(request, chain):
  actor = trustedActorFromServerContext(request)
  thread = authorizeAndResolveThread(actor, request)
  policy = policyService.resolve(actor, thread)

  repository = memoryRouter.chooseAllowedRepository(policy, thread)
  history = repository.readAuthorizedHistory(thread.memoryKey)

  filteredHistory = memoryView.selectByTurnAndTokenBudget(history)
  forwardedRequest = mergePreservingRoles(
      originalSystemMessages,
      filteredHistory,
      currentRequestMessages
  )

  response = chain.nextCall(forwardedRequest)

  if responseIsSuccessfulAndPersistable(response):
      commitConversationTurnExactlyOnce(
          thread, request.turnId, response
      )

  return response
~~~

**This is pseudocode, not a Spring AI Java API.** Function names illustrate required responsibilities and do not exist built-in in the framework. In particular, `mergePreservingRoles` and `commitConversationTurnExactlyOnce` must be implemented and tested separately; never treat this pseudocode as proof of tool-transcript replay or exactly-once transactions.

Whenever you can achieve the goal by **choosing an immutable ChatClient in the service** or **passing `EventFilter` to `SessionMemoryAdvisor` per request**, prefer those two options to avoid re-implementing complex memory mechanics.

### “Hybrid Memory” Scenario

A valid case for an orchestrating Advisor is:

~~~text
Conversation context:
  Last N turns from Session Memory

Long-term personal memory:
  Verified preferences belonging to actor

Project reference:
  RAG documents from tenant-allowed project

Current status:
  Live API call to source of record
~~~

The Advisor may decide **whether to include each source**, yet must never flatten all results into one “history” string that erases roles and provenance. Each data group carries a different trust level.

If retrieval returns empty, never infer the user never mentioned that fact. If the backend fails, never treat it as an empty list and guess. If unauthorized, reject rather than relaxing filters.

## 22. Comprehensive Lab Exercise

Build a multi-thread chatbot with `ChatClient`, a Memory Advisor, a Budget Advisor, and optional Vector Store.

**Phase A — Budget Advisor**

1. Copy `PromptCharacterBudgetAdvisor` into a project using the matching Spring AI API.
2. Register the Advisor with a `ChatClient` that has `MessageChatMemoryAdvisor`.
3. Call the same question under `STRICT` and `STANDARD` profiles.
4. Build a Prompt large enough that `STRICT` blocks it while `STANDARD` passes.
5. Verify `CallAdvisorChain.nextCall` is invoked **at most once**.
6. Write a `StepVerifier` test proving `StreamAdvisor` blocks **before** `nextStream`.
7. Replace the character cap with a `PromptTokenEstimator` calibrated for a real model, preserving a safety margin.

**Phase B — Selecting Memory by Policy**

1. Build a `ThreadPolicyDirectory` mapping actor/thread to an authorized `memoryKey` and policy.
2. Create two `ChatClient` instances with separate memory stores: `EPHEMERAL` and `DURABLE`.
3. Send two turns on the same thread with unchanged policy; verify history continues.
4. Intentionally change the thread's profile to observe data does not auto-migrate between stores.
5. Design an explicit migration policy, or switch to a durable `SessionService` with per-request active views.
6. In Spring AI 2.1, test `EventFilter.lastN(5)` vs. `lastN(20)` to compare loaded history without switching stores.

**Phase C — RAG and Total Budget**

1. Add a Vector Store with Documents carrying `tenant`, `owner`, `sourceId`, and `updatedAt` metadata.
2. Craft questions needing only short-term context and questions needing long-term memory.
3. Measure `topK` and Document sizes added to the Prompt.
4. Try placing Budget Advisor before vs. after Retrieval Advisor; verify the difference.
5. Filter documents by real ACLs rather than Prompt instructions.
6. Set tool output and tool-round limits separately from memory limits.

**Phase D — Operability**

1. Create two users in the same tenant and one user in another tenant; run concurrent requests.
2. Verify profile/conversation ID context is never overwritten.
3. Use a fake `QuotaService` with reservations; test retrying the same `requestId`.
4. Verify billing/quota failures, cancellations, and timeouts never leave bogus “saved/billed” states.
5. Simulate `clear` while the model is still running to check whether epoch/versioning is needed.
6. Measure prompt tokens, output tokens, retrieval latency, quota rejections, and memory read sizes.

### Acceptance Criteria Table

| Criterion | How to verify |
| --- | --- |
| All calls/streams pass through gate | Test `CallAdvisor` and `StreamAdvisor` |
| Budget matches authenticated user/tenant | Test that actors cannot self-escalate permissions |
| Memory isolated per thread | Test `ChatMemory.get`/session view per ID |
| History preserved when shrinking view | Use Session `EventFilter` or proper read-only view |
| `ChatModel` not called when gate blocks | Mockito `verifyNoInteractions` or stub counter |
| No token cap promised when counting chars | Docs and tests distinguish estimator vs. usage |
| Tools/RAG do not blow budget | Integration test on final Prompt and tool output |
| No data leaked in logs | Review metrics and test sensitive payloads |
| Quota consistent across instances | Concurrency test on atomic `QuotaService` |
| Clear and retries do not duplicate writes | Test `requestId`/epoch handling |

## 23. Self-Assessment Questions

1. Why check budgets both **before** and **after** Memory/Retrieval Advisors enrich context?
2. How does **CallAdvisor** differ from **StreamAdvisor** in inputs, outputs, and execution timing?
3. How does `getOrder` affect request vs. response traversal in the Advisor chain?
4. Why is a gate summing `Message.getText()` lengths **not** an accurate token counter?
5. Why do `maxMessages = 10` or `topK = 5` not guarantee the Prompt stays within token limits?
6. When using a Memory Advisor, what happens if the service calls `memory.add` one more time itself?
7. Why should **Profile.STANDARD** not be granted automatically just because the client sends a `standard` field?
8. How can using two separate repositories for one thread cause forgotten facts when switching profiles?
9. In Spring AI 2.1, how do `EventFilter` and `MessageFilter` differ?
10. Why does `EventFilter.lastN` not equate to deleting data stored in the session log?
11. When RAG finds no hits, is it acceptable to broaden the query to another tenant?
12. Why should a singleton custom Advisor never keep `currentConversationId` in a mutable field?
13. Is a cancelled streaming request guaranteed to be free and produce no data?
14. How does quota reserve/settle differ from checking whether a Prompt is too long?
15. If a tool call must be replayed, why should `ToolResponseMessage` never be sliced off alone?
16. When you must build an Advisor that selects memory sources directly, what minimum responsibilities exist beyond choosing the repository?

## Official References

- Spring AI — Advisors API: https://docs.spring.io/spring-ai/reference/api/advisors.html
- Spring AI — ChatClient API: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Spring AI — Chat Memory: https://docs.spring.io/spring-ai/reference/api/chat-memory.html
- Spring AI — Session Memory: https://docs.spring.io/spring-ai/reference/api/session.html
- Spring AI — ChatClient Integration with Session Memory: https://docs.spring.io/spring-ai/reference/api/session/chat-client.html
- Spring AI — Tool Calling: https://docs.spring.io/spring-ai/reference/api/tools.html

The examples include several **application-defined** components such as `PromptTokenEstimator`, `ThreadPolicyDirectory`, `QuotaService`, and `memoryRouter`. They must be implemented and tested in your project context; do not assume they are built-in Spring AI APIs. Memory Advisor classes in the `ChatMemory` line should be evaluated against the migration path to Session Memory starting in Spring AI 2.1.

## Summary

**Custom Advisors are valuable when turning context-handling policies into reusable, testable components**, yet their effectiveness always depends on **Advisor ordering, the data they actually see, and backend-granted permissions**. Use `CallAdvisor`/`StreamAdvisor` to block Prompts exceeding thresholds, separate character checks from token estimation, reconcile actual usage, and enforce quotas with a proper state store. When “selecting memory per request”, distinguish **switching repositories** from **changing how much history enters the Prompt**: choose immutable `ChatClient` instances when genuinely switching stores, and use **Session Memory `EventFilter`** when only changing the view of the same conversation. Finally, protect conversation IDs and Vector Stores with ACLs, prevent duplicate writes alongside Memory Advisors, respect tool-call structure, and measure tokens/costs under streaming and concurrent requests. That is how Advisor customization keeps a chatbot both context-aware and operating within budget, privacy, and consistency.