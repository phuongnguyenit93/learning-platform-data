# Experimenting with Tool Calling in a Memory-Enabled Conversation

> **Chapter:** Capstone Practice  
> **Module:** `SPRING_AI_MEMORY_ADVISORS`  
> **Module Goal:** Manage conversation context using `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors; bound message windows, add semantic memory via a Vector Store, while controlling privacy, cost, and consistency.  
> **Practice Branch:** Spring AI **2.0.x**, Java **17+**, Spring Boot, and a `ChatModel` supporting tool calling. Examples focus on `MessageWindowChatMemory` and `MessageChatMemoryAdvisor`; Section 20 explains migrating to Session Memory from 2.1.x.

## 1. Capstone Problem: A Tutor Looking Up Lessons and Remembering What Was Looked Up

Build a Java/Spring AI learning tutor capable of:

1. Calling a **Java tool** to look up application-provided lesson metadata instead of guessing.
2. Answering the learner in natural language based on **real tool output**.
3. On the next turn, remembering **the conclusion saved in memory** when the learner asks "How many minutes long was the lesson just looked up?".
4. Distinguishing whether the model **actually invoked the tool** from merely **claiming it looked it up**.
5. Inspecting `MessageWindowChatMemory`: roles, order, message count, window bounds; proving intermediate tool messages **are not persisted by default**.
6. Running two separate conversations and confirming memory does not bleed between learners A and B.
7. Identifying risks around retries, canceled streams, side-effecting tools, and adding semantic memory/Vector Stores.

**Scenario question:** "How many minutes long is lesson `AI-MEM-01`?" — the model must decide whether to call `lookupLesson`, the tool returns controlled metadata, and the model formulates a reply. On the next turn, ask "Does that lesson have any prerequisites?" to verify per-conversation-ID memory.

### 1.1. Quantitative Acceptance Criteria

| Code | Pass Condition | Reliable Measurement |
| --- | --- | --- |
| C1 | Lesson lookup tool actually invoked when model requests | Counter/observation inside `@Tool` method, not LLM self-reports |
| C2 | Tool returns data matching application catalog | Assert Java tool output; inspect final answer content |
| C3 | Completed tool turn saves USER and final ASSISTANT | `chatMemory.get(conversationId)` with roles/order |
| C4 | No intermediate `ToolResponseMessage` in default memory | Inspect `MessageType` of snapshot |
| C5 | Follow-up turn uses the right conversation memory | Pass the **same** `ChatMemory.CONVERSATION_ID`; inspect snapshot/prompt |
| C6 | Two threads with different IDs do not share memory | Assert A/B snapshots and ownership checks |
| C7 | Never share `"default"` across multiple learners | Canonical ID issued/resolved server-side after authentication |
| C8 | Retries/cancellations never treated as automatic exactly-once | Idempotency policy, compensation, or reconciliation present |

**Guarantee level:** pure Java tests prove tool logic and memory rules; running with a real LLM proves tool-loop integration. An LLM may choose **not to call the tool** even when prompted; in that case the experiment **has not passed C1** and must not be marked successful.

## 2. Architecture Diagram: Tool Loop and Memory Have Different Lifecycles

```mermaid
flowchart TD
    U["Learner asks"] --> AUTH["Service: authenticate & authorize thread"]
    AUTH --> CC["ChatClient<br/>request context: CONVERSATION_ID"]
    CC --> MEM["MessageChatMemoryAdvisor<br/>load short-term history"]
    MEM --> TOOL["ToolCallingAdvisor<br/>auto-registered by default"]
    TOOL --> MODEL["ChatModel supporting tool calling"]
    MODEL --> DEC{"Model requests tool call?"}
    DEC -->|Yes| MANAGER["ToolCallingManager"]
    MANAGER --> J["Java @Tool: lookupLesson"]
    J --> MANAGER
    MANAGER --> RESPONSE["ToolResponseMessage into LLM loop"]
    RESPONSE --> MODEL
    DEC -->|No, final| MEM
    MEM --> REPO[("ChatMemoryRepository<br/>USER + final ASSISTANT")]
    MEM --> OUT["Return answer"]
```

**Typical flow (Spring AI 2.0.x):**

1. `MessageChatMemoryAdvisor` loads memory by `conversationId` and injects it into the prompt.
2. `ToolCallingAdvisor` receives a model response containing a tool call and delegates to `ToolCallingManager` to invoke the Java callback.
3. The tool result becomes a `ToolResponseMessage` for the **next model invocation inside the same tool loop**.
4. The model returns a final answer; the memory Advisor writes the logical turn's data to `ChatMemory`.

The model only emits a **tool-call request**, never invoking Java methods directly; the framework/application executes it. You cannot infer a tool ran just because the user said "use the tool".

### 2.1. Data Stores and Sources of Truth

| Component | Data | Is It Chat Memory? |
| --- | --- | --- |
| `LessonCatalogTools` | Lesson metadata (title, duration, prerequisite) | **No**; this is the business source of truth |
| `ToolContext` | Server-issued tenant ID, trace/request ID | **No**; internal context for tool execution |
| `ToolCallingAdvisor` | Tool calls/responses during the **active turn** | Not persistent memory by default |
| `MessageWindowChatMemory` | Recent messages by conversation ID | **Yes**, short-term context |
| `ChatMemoryRepository` | Memory message snapshot | Memory storage backend |
| `VectorStoreChatMemoryAdvisor` | Semantically similar docs from older turns | Semantic memory, optional in extension |
| Full chat history/event log | Verified events/actions/arguments for auditing | Must be designed **separately** when full transcripts are needed |

By default, memory **does not automatically become a full tool execution ledger**. You will verify this directly in Section 10.

## 3. Environment Setup

Recommended: JDK 17+, a Spring Boot project **compatible with Spring AI 2.0.x** with pinned BOM, and a model/provider supporting tool calling. Use **synthetic** lesson data, and never place API keys or private information in practice exercises.

### 3.1. Illustrative Maven Dependencies

```xml
<!-- Must import a Spring AI BOM compatible with the Spring Boot version in use.
     Choose a model/provider starter supporting tool calling. -->
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If using a provider other than OpenAI, substitute the corresponding starter. Do not confuse using a **tool-capable** model with merely annotating `@Tool`: the selected provider and model must accept tool definitions and return schema-compliant tool-call messages.

`ChatMemory` and `MessageWindowChatMemory` live in Spring AI's model APIs; here we use `InMemoryChatMemoryRepository` to experiment without starting a database. Moving to production requires configuring a persistent store like JDBC/NoSQL and verifying compatibility for each message type.

### 3.2. Minimal Configuration and API Keys

Example configuration when using an OpenAI-compatible starter:

```yaml
# Illustrative application.yml - NEVER commit real API keys to the repository
spring:
  ai:
    openai:
      chat:
        options:
          model: YOUR_TOOL_CAPABLE_MODEL
```

Provide API keys via **environment variables or a secrets manager** per your starter, never hardcoded in tool code or transcripts. In CI without provider/network access, run only pure Java unit tests and fake models; real tool-calling experiments can run opt-in in authorized dev environments.

### 3.3. Pre-Flight Checklist

- [ ] Project compiles with **one aligned** Spring AI BOM and compatible Spring Boot version.
- [ ] `org.springframework.ai.tool.annotation.Tool` and `ToolParam` resolve cleanly.
- [ ] Model supports function/tool calling, not text generation alone.
- [ ] `ChatClient` uses the default auto-registered `ToolCallingAdvisor` (auto-registration not disabled).
- [ ] Backend can generate/resolve a canonical `conversationId` and never shares one ID across two users.
- [ ] Initial experiments use **read-only** tools to avoid unintended side effects.

## 4. Defining Lesson Tools: Deterministic Data, Independent of LLM

Design two **non-mutating** tools:

- `lookupLesson(code)` returns exact metadata for lessons coded `AI-MEM-01` or `AI-TOOLS-02`.
- `estimateStudyMinutes(minutesPerPass, passes)` calculates review time if the model wants to plan multiple passes.

`ToolContext` carries backend-supplied tenant/trace info; **it is not a JSON argument chosen by the model**.

```java
package com.example.learning.capstone;

import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class LessonCatalogTools {

    public record LessonInfo(
            String code,
            String title,
            int durationMinutes,
            String prerequisite) {}

    private static final Map<String, LessonInfo> CATALOG = Map.of(
            "AI-MEM-01",
            new LessonInfo("AI-MEM-01",
                    "ChatMemory and conversation windows", 40, "Java records"),
            "AI-TOOLS-02",
            new LessonInfo("AI-TOOLS-02",
                    "Tool calling with ChatClient", 35, "AI-MEM-01"));

    private final AtomicInteger lookupCount = new AtomicInteger();
    private final AtomicInteger estimateCount = new AtomicInteger();

    @Tool(name = "lookupLesson",
            description = "Look up lesson metadata by exact code; "
                    + "must use this tool when asked for title, duration, or prerequisites.")
    public LessonInfo lookupLesson(
            @ToolParam(description =
                    "Lesson code, e.g., AI-MEM-01 or AI-TOOLS-02")
                    String lessonCode,
            ToolContext toolContext) {

        String tenantId = requireTenantId(toolContext);
        // Public fixture for all authenticated tenants.
        // For private data, the repository MUST filter by tenantId.
        if (!Set.of("academy-A", "academy-B").contains(tenantId)) {
            throw new SecurityException("Tenant not permitted");
        }

        if (lessonCode == null || lessonCode.isBlank()) {
            throw new IllegalArgumentException("Missing lesson code");
        }
        lookupCount.incrementAndGet();
        LessonInfo found = CATALOG.get(lessonCode);
        return found != null
                ? found
                : new LessonInfo(lessonCode,
                        "NOT_FOUND", 0, "NONE");
    }

    @Tool(name = "estimateStudyMinutes",
            description = "Calculate total review minutes from minutes per pass "
                    + "and pass count; does not read or write user data.")
    public int estimateStudyMinutes(
            @ToolParam(description = "Minutes per study pass, from 1 to 300")
                    int minutesPerPass,
            @ToolParam(description = "Number of passes, from 1 to 10")
                    int passes) {

        if (minutesPerPass < 1 || minutesPerPass > 300
                || passes < 1 || passes > 10) {
            throw new IllegalArgumentException("Invalid study estimate");
        }
        estimateCount.incrementAndGet();
        return Math.multiplyExact(minutesPerPass, passes);
    }

    private static String requireTenantId(ToolContext toolContext) {
        if (toolContext == null
                || !(toolContext.getContext().get("tenantId")
                        instanceof String tenantId)
                || tenantId.isBlank()) {
            throw new SecurityException("Missing verified tenant scope");
        }
        return tenantId;
    }

    public int lookupCount() { return lookupCount.get(); }
    public int estimateCount() { return estimateCount.get(); }
}
```

### 4.1. Tool Contract

| Input | Deterministic Result | Side Effect |
| --- | --- | --- |
| `lookupLesson("AI-MEM-01")` | `ChatMemory and conversation windows, 40 minutes, prerequisite Java records` | Increments experiment counter only |
| `lookupLesson("AI-TOOLS-02")` | `Tool calling with ChatClient, 35 minutes, prerequisite AI-MEM-01` | Increments counter only |
| `lookupLesson("UNKNOWN")` | `NOT_FOUND` | Touches no other stores |
| `estimateStudyMinutes(40, 2)` | `80` | Increments counter only |
| `estimateStudyMinutes(40, 0)` | Throws `IllegalArgumentException` | Computes no result |

In this experiment, the `Map` holds **synthetic public data**, so the tenant check merely illustrates context verification. With real learner-specific data, the tool must query `lessonRepository.findByTenantAndCode(verifiedTenant, code)` (or equivalent ACL), **never** letting the model pass a tenant ID to read another tenant.

**Distinction:** counters are **instrumentation** proving the tool actually ran, not protection against duplicate side effects. A retry may call `lookupLesson` twice; since it is read-only here it mutates nothing, yet still incurs tokens/model cost.

### 4.2. Why ToolContext Is Not Advisor Context

```java
// Context used inside @Tool; does not auto-supply ID to Memory Advisor:
.toolContext(Map.of("tenantId", "academy-A"))

// Context used in Memory Advisor; does not auto-propagate to ToolContext:
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
```

Both APIs have **separate propagation paths**. `ToolContext` is not sent directly to the model; `ChatMemory.CONVERSATION_ID` is used by the Advisor to pick the thread. If a tool needs a tenant ID, pass it from an authenticated service via `.toolContext(...)`; if memory needs a conversation ID, pass it via `.advisors(...)`. Putting the right key in the wrong place causes subtle failures.

## 5. Configuring ChatMemory and ChatClient Once

`MessageWindowChatMemory` provides a **context window**. Here we pick `maxMessages(8)` to observe eviction easily across multiple turns.

```java
package com.example.learning.capstone;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CapstoneConfiguration {

    @Bean
    ChatMemory experimentMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(8)
                .build();
    }

    @Bean
    LessonCatalogTools lessonCatalogTools() {
        return new LessonCatalogTools();
    }

    @Bean
    ChatClient experimentChatClient(
            ChatModel chatModel, ChatMemory experimentMemory) {
        return ChatClient.builder(chatModel)
                .defaultSystem("""
                        You are a Spring AI teaching assistant.
                        When lesson metadata is needed, call the
                        lookupLesson tool instead of fabricating info.
                        If there is no evidence from tools or history,
                        say you do not know; never invent durations.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor
                                .builder(experimentMemory).build())
                .build();
    }
}
```

**Do not register a second `ToolCallingAdvisor`.** On Spring AI 2.0.x, `DefaultChatClient` auto-registers a default Tool Advisor when tool calling is enabled. If your app already registers a custom `ToolCallingAdvisor`, inspect replacement settings and ensure only **one** tool advisor sits in the chain. Also do not accidentally disable `spring.ai.chat.client.tool-calling.enabled` in experiment config.

`ChatClient` is reusable across requests, while **conversation ID and tool context are supplied per turn**. Never store `currentConversationId` as a mutable field on a singleton bean.

### 5.1. Why Not Put All Tools in defaultTools?

`.defaultTools(catalogTools)` exposes tools on every call from that ChatClient. This lesson passes `.tools(catalogTools)` **per request** to observe:

- Turn 1: tools present, model can query the catalog.
- Turn 2: **no tools provided**, so answers can rely only on existing prompt/system/memory (or guessing; requires memory tests).

When tools mutate data or vary by tenant, attaching them conditionally per call is easier to authorize than exposing them globally to every request.

## 6. Service Providing Scoped Conversation ID and Tool Context

Define the business port `ConversationAccess`. User input provides `threadId`; the service verifies ownership and resolves a canonical `conversationId`.

```java
package com.example.learning.capstone;

import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.stereotype.Service;

record VerifiedLearner(String tenantId, String learnerId) {}

interface ConversationAccess {
    String requireOwnedConversationId(
            VerifiedLearner learner, UUID threadId);
}

@Service
public final class ToolMemoryExperimentService {

    private final ChatClient chatClient;
    private final ChatMemory memory;
    private final ConversationAccess access;
    private final LessonCatalogTools catalog;

    public ToolMemoryExperimentService(
            ChatClient chatClient,
            ChatMemory memory,
            ConversationAccess access,
            LessonCatalogTools catalog) {

        this.chatClient = Objects.requireNonNull(chatClient);
        this.memory = Objects.requireNonNull(memory);
        this.access = Objects.requireNonNull(access);
        this.catalog = Objects.requireNonNull(catalog);
    }

    public String askWithTools(
            VerifiedLearner learner, UUID threadId,
            UUID requestId, String question) {

        checkInput(learner, threadId, question);
        Objects.requireNonNull(requestId, "requestId");
        String conversationId =
                access.requireOwnedConversationId(learner, threadId);

        return chatClient.prompt()
                .user(question)
                .tools(catalog)
                .toolContext(Map.of(
                        "tenantId", learner.tenantId(),
                        "requestId", requestId.toString()))
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }

    public String askFromMemory(
            VerifiedLearner learner, UUID threadId, String question) {

        checkInput(learner, threadId, question);
        String conversationId =
                access.requireOwnedConversationId(learner, threadId);

        // DO NOT provide tools on this turn.
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }

    // ONLY for owner-checked tests/labs;
    // never expose a REST endpoint returning raw transcripts to users.
    public List<Message> snapshotForLab(
            VerifiedLearner learner, UUID threadId) {
        String id = access.requireOwnedConversationId(learner, threadId);
        return List.copyOf(memory.get(id));
    }

    public void clearForLab(
            VerifiedLearner learner, UUID threadId) {
        String id = access.requireOwnedConversationId(learner, threadId);
        memory.clear(id);
    }

    private static void checkInput(
            VerifiedLearner learner, UUID threadId, String question) {

        if (learner == null || learner.tenantId() == null
                || learner.tenantId().isBlank()
                || learner.learnerId() == null
                || learner.learnerId().isBlank()
                || threadId == null || question == null
                || question.isBlank()) {
            throw new IllegalArgumentException("Invalid chat request");
        }
    }
}
```

**Key observations:**

- `ChatMemory.CONVERSATION_ID` is passed on **both tool-enabled turns and memory-only turns**. Omitting it makes the 2.0.x Memory Advisor throw `IllegalArgumentException`.
- `ToolContext` takes `tenantId` from `VerifiedLearner` created by the auth layer, never from LLM-guessed text. `ToolContext` data **is not sent directly** to the model as tool arguments.
- `requestId` here is purely a **correlation ID**. Passing an ID in `ToolContext` **does not make the call idempotent**; Section 15 adds duplicate prevention design.
- `ConversationAccess` is an **application-implemented** business port, not built into Spring AI. Naming a type `VerifiedLearner` grants no security if callers instantiate it from unverified JSON.
- `snapshotForLab`/`clearForLab` aid experimentation yet must **not** be treated as production full-data export/delete APIs. `clear` clears only the selected memory, leaving full chat history and vectors untouched.
- If a real system configures multiple `ChatClient` beans, confirm `experimentChatClient` uses the exact `experimentMemory` being inspected.

## 7. Safe Mock Thread Provisioning for the Lab

So the Java code can run in a demo environment without building a login system, use an **in-memory lab-only** `ConversationAccess` port. Identities come from test/runner fixtures, never HTTP requests.

```java
package com.example.learning.capstone;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
public final class DemoConversationAccess implements ConversationAccess {

    private record OwnerKey(
            String tenantId, String learnerId, UUID threadId) {}

    private final Map<OwnerKey, String> conversations =
            new ConcurrentHashMap<>();

    public UUID createThreadFor(VerifiedLearner learner) {
        UUID threadId = UUID.randomUUID();
        conversations.put(new OwnerKey(
                learner.tenantId(), learner.learnerId(), threadId),
                UUID.randomUUID().toString());
        return threadId;
    }

    @Override
    public String requireOwnedConversationId(
            VerifiedLearner learner, UUID threadId) {
        if (learner == null || threadId == null) {
            throw new SecurityException("Conversation unavailable");
        }
        String id = conversations.get(new OwnerKey(
                learner.tenantId(), learner.learnerId(), threadId));
        if (id == null) {
            throw new SecurityException("Conversation unavailable");
        }
        return id;
    }
}
```

**Fixture only:** the RAM map disappears on restart and does not replace database ownership/ACLs. Never turn this class into an endpoint trusting client-sent `tenantId` and `learnerId`. In production, replace with a DB-backed `ConversationAccess` enforcing authorization, tenant isolation, and `ACTIVE/DELETING/DELETED` states.

### 7.1. Why Are Both threadId and conversationId Needed?

`threadId` is the user-facing identifier in UI/APIs, whereas `conversationId` is the actual key passed to memory. The backend can maintain a mapping:

```text
academy-A / learner-01 / thread-1 -> conv-e3a...
academy-A / learner-01 / thread-2 -> conv-f71...
academy-B / learner-02 / thread-1 -> conv-0bd...
```

Thread names/IDs might collide, whereas canonical conversation IDs in a shared store must stay distinct. Never let tenants share `"default"`. Even if a user guesses another conversation ID, the service must verify ownership rather than treating the ID as an access credential.

## 8. Running the Experiment Sequence with CommandLineRunner (Opt-In)

To observe outputs with a real model/tools, add a runner active only under the `capstone-lab` profile. **Measure tool calls before/after**; never judge solely by model prose.

```java
package com.example.learning.capstone;

import java.util.UUID;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("capstone-lab")
public class CapstoneLabRunner {

    @Bean
    CommandLineRunner runExperiment(
            ToolMemoryExperimentService service,
            DemoConversationAccess access,
            LessonCatalogTools catalog) {

        return args -> {
            VerifiedLearner a = new VerifiedLearner(
                    "academy-A", "learner-01");
            VerifiedLearner b = new VerifiedLearner(
                    "academy-B", "learner-02");

            UUID aThread = access.createThreadFor(a);
            UUID bThread = access.createThreadFor(b);

            int before = catalog.lookupCount();
            String a1 = service.askWithTools(
                    a, aThread, UUID.randomUUID(),
                    "Use lookupLesson to look up AI-MEM-01; "
                            + "give me its title, duration, and prerequisites.");
            int toolDelta = catalog.lookupCount() - before;

            System.out.println("A1=" + a1);
            System.out.println("Tool calls during A1=" + toolDelta);
            System.out.println("A memory messages after A1="
                    + service.snapshotForLab(a, aThread).size());

            String a2 = service.askFromMemory(
                    a, aThread,
                    "How many minutes long is the lesson I just looked up? "
                            + "You only have conversation context, no tools.");
            System.out.println("A2=" + a2);

            String b1 = service.askFromMemory(
                    b, bThread,
                    "Which lesson did I just look up? If you do not know, say you do not know.");
            System.out.println("B1=" + b1);

            System.out.println("A memory messages after A2="
                    + service.snapshotForLab(a, aThread).size());
            System.out.println("B memory messages after B1="
                    + service.snapshotForLab(b, bThread).size());
        };
    }
}
```

**Run in an environment with valid secrets and a tool-capable model** under the `capstone-lab` profile using appropriate Spring Boot/IDE options. The profile trigger is for running demos, **never auto-executed on production startup**. These `System.out` lines print synthetic lab data only; production must never log full answers, histories, or arguments.

### 8.1. Recording Results on the Observation Sheet

| Turn | Tools Provided? | Expected Memory Scope | Observations to Record |
| --- | --- | --- | --- |
| A1 | Yes, `lookupLesson` and `estimateStudyMinutes` | Thread A | Actual `toolDelta`; final answer; snapshot A |
| A2 | No | Thread A | Remembers **40 minutes** from A1?; did tool count rise? |
| B1 | No | Thread B | No A memory; answer must not pretend to know A |
| A3 (DIY) | Yes, look up `AI-TOOLS-02` | Still thread A | Retains 35-minute info without resetting A |
| B2 (DIY) | Yes, look up `AI-MEM-01` | Still thread B | Same course catalog yet A/B memories stay isolated |

**Distinction in expectations:** A1 **only passes tool invocation** if `toolDelta >= 1`. If `toolDelta = 0`, stop and debug model/tool wiring; do not treat "40 minutes" in A1's text as proof the tool ran. A2 receives no tools so it cannot call `LessonCatalogTools` again during that turn; however, the model could still guess, so combine snapshot inspection with config checks.

### 8.2. Example Outputs Are Illustrative, Not Guaranteed LLM Output

```text
A1: "AI-MEM-01: ChatMemory and conversation windows, 40 minutes;
     requires Java records."
Tool calls during A1=1
A memory messages after A1=2

A2: "The lesson you just looked up is 40 minutes long."
A memory messages after A2=4

B1: "You have not told me which lesson was looked up."
B memory messages after B1=2
```

The numbers `2/4/2` illustrate all calls succeeding with the memory Advisor **outside the tool loop**. In real runs, a tool might be skipped, the model might make multiple tool calls, or errors/retries might alter counts. **Actual post-run measurements are the evidence**, not using this illustrative table as an assertion across arbitrary providers.

## 9. Measuring Accurately: Who Calls the Tool and How Many Model Rounds Run?

Whenever the model decides to call `lookupLesson`, the framework runs the Java method and then calls the model **again** to generate a final answer. One HTTP request **does not necessarily equal one model call**.

```mermaid
sequenceDiagram
    actor Learner as Learner A
    participant S as ToolMemoryExperimentService
    participant MA as MessageChatMemoryAdvisor
    participant TA as ToolCallingAdvisor
    participant LLM as ChatModel
    participant TOOL as LessonCatalogTools
    participant MEM as ChatMemoryRepository
    Learner->>S: A1: Look up AI-MEM-01
    S->>MA: CONVERSATION_ID = A
    MA->>MEM: get(A)
    MEM-->>MA: []
    MA->>TA: Prompt + history
    TA->>LLM: Request #1 + tool definitions
    LLM-->>TA: tool_call lookupLesson("AI-MEM-01")
    TA->>TOOL: lookupLesson(..., ToolContext)
    TOOL-->>TA: LessonInfo(40 min,...)
    TA->>LLM: Request #2 + ToolResponseMessage
    LLM-->>TA: Final answer
    TA-->>MA: Final answer
    MA->>MEM: save USER + final ASSISTANT
    MA-->>S: Final answer
    S-->>Learner: Answer
```

Note the diagram shows **one successful tool round**. The model can invoke multiple tools, multiple rounds, or zero tools. With streaming, response chunks and aggregation also affect when memory writes occur.

### 9.1. Measuring from Multiple Angles

| Signal | Where to Measure? | Why Insufficient Alone? |
| --- | --- | --- |
| `lookupCount()` | Inside `@Tool` | Proves tool ran, not that memory is right |
| `estimateCount()` | Minute-calculation tool | Does not prove the model used the result in final answer |
| Model request count | `ChatModel` observability/callbacks | One turn can span multiple LLM calls |
| Final response | `.call().content()` | Model could guess the right number without calling the tool |
| Memory snapshot | `chatMemory.get(id)` | Proves presence/absence of messages in recent context |
| Canonical transcript | Separate history store if any | Distinguishes full history from evicted memory |

With a singleton `LessonCatalogTools`, the global counter **can increment from concurrent requests**. In sequential lab runs, pre/post deltas per turn suffice. In production, track tool calls via **controlled traces/spans/requestIds** in observability, never using global counters as accounting records.

### 9.2. "Answering 40 Minutes Correctly" Does Not Prove the Tool Ran

If the model already knew or guessed the duration, it could still output `40` without calling `lookupLesson`. Criterion C1 requires proof at **tool invocation**, not in prose. If no invocation occurred:

1. Verify `.tools(catalog)` is present on request A1.
2. Verify auto tool calling on `ChatClient` is not disabled.
3. Verify the provider/model supports tool calls and tool limits are not blocking.
4. Check `lookupLesson`'s tool definition/schema and code naming in the prompt.
5. Re-run with a **fresh request and fresh conversation** so stale memory does not let the model skip the tool.

Do not loop retries indefinitely to force tool calls; every attempt costs money. When business logic **requires** catalog data, the service can query the repository/tool **directly** in trusted code and pass the data into the prompt. Letting a model decide on tool calls is not a guaranteed DB read mechanism.

## 10. Proving Tool Transcripts Are **Not Saved by Default** in ChatMemory

On the 2.0 branch, default ordering:

```text
MessageChatMemoryAdvisor:
  Ordered.HIGHEST_PRECEDENCE + 200
  → outside tool loop

ToolCallingAdvisor:
  Ordered.HIGHEST_PRECEDENCE + 300
  → inside memory advisor

Request flow: memory before → tool loop → memory after
```

In the Advisor chain, **lower order runs first on the request path**, and responses unwind in reverse. Because memory has a lower order than `ToolCallingAdvisor`, it **wraps the entire tool loop**:

- Memory reads history **once** before the loop.
- `ToolCallingAdvisor` holds the tool exchange **transiently** between model calls inside the loop.
- Memory saves **USER and final ASSISTANT** once the tool loop finishes.
- Intermediate tool-request `AssistantMessage`s and `ToolResponseMessage`s **are not automatically persisted** into `ChatMemoryRepository` by default.

This makes sense for repositories that do not support every tool message type, yet carries a consequence: if a tool returns important details that the **final ASSISTANT fails to repeat**, subsequent turns cannot reliably recover raw tool outputs from memory.

### 10.1. Inspecting Snapshots by Role and Order

With synthetic fixtures, you can print **roles only** (never sensitive text):

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

List<Message> messages =
        service.snapshotForLab(learnerA, threadA);

for (int i = 0; i < messages.size(); i++) {
    System.out.printf("%d: %s%n",
            i, messages.get(i).getMessageType());
}
```

After a successful A1 tool call in the default configuration, typical output is:

```text
0: USER
1: ASSISTANT
```

Absence of `TOOL` here **does not mean the tool did not run**. `lookupCount` can be > 0 and `ToolCallingAdvisor` still passed the tool response to **the model during turn A1**. Memory snapshots and tool execution logs are **two different observation sources**.

### 10.2. Testing "Final Answer Retains Only Part" of Tool Output

Execute:

1. A1 looks up `AI-MEM-01`; verify the tool returned full `LessonInfo`.
2. A1's prompt asks for **one sentence** covering duration only; the final reply may omit `prerequisite`.
3. A2 asks "What are the prerequisites?" **without providing tools**.
4. Inspect snapshot A: if A1's final reply omitted prerequisites, A2 may not know them even though A1 called the tool cleanly.

This is a **short-term memory limitation**, not a `ToolContext` bug. If a product must recall all tool outputs, use a **canonical event log**, Session Memory, or store structured facts under dedicated schemas/ACLs instead of blindly raising `maxMessages` expecting raw tool outputs to appear.

### 10.3. Why You Shouldn't Blindly Move Memory Inside the Tool Loop

Spring AI 2.0 allows placing `MessageChatMemoryAdvisor` **inside** the tool loop using an order higher than `ToolCallingAdvisor.DEFAULT_ORDER`. Then, however, memory must handle `AssistantMessage`s with tool calls and `ToolResponseMessage`s — **not every repository supports them**.

For advanced exploration, refer to this sample configuration:

```java
import org.springframework.core.Ordered;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;

var toolAdvisor = ToolCallingAdvisor.builder()
        .disableInternalConversationHistory()
        .build();

var memoryInside = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(Ordered.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(toolAdvisor, memoryInside)
        .build();
```

`ToolCallingAdvisor` still has default order `HIGHEST_PRECEDENCE + 300`. When **manually registering the tool Advisor**, call `disableInternalConversationHistory()` so two components do not manage intermediate messages simultaneously. With the auto-registered `ToolCallingAdvisor`, newer Spring AI versions can detect an inner MemoryAdvisor and disable internal history automatically; **verify the exact version's contract**.

**Backend warning:** use the configuration above only with a `ChatMemoryRepository` that **actually persists/reads tool-call messages**. Several traditional JDBC/Mongo/Cassandra backends filter or lack support for these message types. Event-based `Session Memory` fits better if production needs full tool transcripts in JDBC. Test round-trip persistence before concluding tool messages are preserved.

### 10.4. Windows and Turn Boundaries with Tool Calls

`MessageWindowChatMemory.maxMessages(8)` limits **message count**, not 8 turns or 8 model calls. Spring AI applies **turn-boundary eviction**: when trimming, it drops **whole older turns** rather than leaving an orphaned ASSISTANT/TOOL message without its opening USER; `SystemMessage` has retention priority.

In the default setup here, each successful text-only turn contributes **2 messages** (USER/ASSISTANT), so 8 messages equal roughly 4 turns. When memory sits inside the tool loop, a single turn can span many more messages; a window of 8 might barely hold one complex tool turn.

## 11. Pure Java Tool Testing: No Model or API Key Needed

Do not start with LLM integration tests. First prove `LessonCatalogTools` works and enforces inputs/tenants:

```java
package com.example.learning.capstone;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.model.ToolContext;

class LessonCatalogToolsTest {

    @Test
    void lookupReturnsDeterministicLessonMetadata() {
        var tools = new LessonCatalogTools();
        var context = new ToolContext(
                Map.of("tenantId", "academy-A", "requestId", "test-001"));

        var lesson = tools.lookupLesson("AI-MEM-01", context);

        assertEquals("AI-MEM-01", lesson.code());
        assertEquals(40, lesson.durationMinutes());
        assertEquals("Java records", lesson.prerequisite());
        assertEquals(1, tools.lookupCount());
    }

    @Test
    void missingToolContextDoesNotReadCatalog() {
        var tools = new LessonCatalogTools();

        assertThrows(SecurityException.class,
                () -> tools.lookupLesson("AI-MEM-01",
                        new ToolContext(Map.of())));
        assertEquals(0, tools.lookupCount());
    }

    @Test
    void wrongTenantIsRejected() {
        var tools = new LessonCatalogTools();

        assertThrows(SecurityException.class,
                () -> tools.lookupLesson("AI-MEM-01",
                        new ToolContext(Map.of("tenantId", "unknown"))));
        assertEquals(0, tools.lookupCount());
    }

    @Test
    void estimateValidatesInputsAndIsDeterministic() {
        var tools = new LessonCatalogTools();

        assertEquals(80, tools.estimateStudyMinutes(40, 2));
        assertThrows(IllegalArgumentException.class,
                () -> tools.estimateStudyMinutes(40, 0));
        assertEquals(1, tools.estimateCount());
    }
}
```

These tests verify the **tool implementation**, not whether the model emits tool calls. `ToolContext` here is built directly by the Java test; in a real system it must be supplied via `.toolContext(Map.of(...))` after authentication.

### 11.1. Testing Tool Definition Metadata

Spring AI builds `ToolCallback[]` from `@Tool` methods:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbacks;

var tools = new LessonCatalogTools();
ToolCallback[] callbacks = ToolCallbacks.from(tools);

assertEquals(2, callbacks.length);
assertTrue(java.util.Arrays.stream(callbacks)
        .anyMatch(cb ->
                cb.getToolDefinition().name().equals("lookupLesson")));
```

Put this inside a JUnit `@Test` with assertion imports. It catches missing annotations, unregistered callbacks, or renamed tools. It does **not** prove the tool ran during a real `ChatClient` request.

## 12. Testing the Memory Window and Conversation Isolation

Create a dedicated RAM repository per test, requiring no API key:

```java
package com.example.learning.capstone;

import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.UserMessage;

class CapstoneMemoryTest {

    @Test
    void retainsRecentWholeTurnsAndIsolatesConversations() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String a = "conv-A";
        String b = "conv-B";

        for (int turn = 1; turn <= 3; turn++) {
            memory.add(a, List.of(
                    new UserMessage("U" + turn),
                    new AssistantMessage("A" + turn)));
        }
        memory.add(b, List.of(
                new UserMessage("UB1"),
                new AssistantMessage("AB1")));

        List<Message> snapshotA = memory.get(a);
        List<Message> snapshotB = memory.get(b);

        assertEquals(List.of("U2", "A2", "U3", "A3"),
                snapshotA.stream().map(Message::getText).toList());
        assertEquals(List.of("UB1", "AB1"),
                snapshotB.stream().map(Message::getText).toList());
        assertEquals(List.of(
                MessageType.USER, MessageType.ASSISTANT,
                MessageType.USER, MessageType.ASSISTANT),
                snapshotA.stream().map(
                        Message::getMessageType).toList());

        memory.clear(a);
        assertTrue(memory.get(a).isEmpty());
        assertEquals(2, memory.get(b).size());
    }
}
```

This tests **window/isolated keys**, without simulating the tool loop. Manually adding `UserMessage`/`AssistantMessage` verifies what the Memory Advisor **will** persist in default mode, not that the tool frame ran.

### 12.1. Boundary Tests with SYSTEM Messages

With `maxMessages(4)`:

```text
Input:  SYSTEM, U1, A1, U2, A2
Output: SYSTEM, U2, A2
```

Do not hard-assert `size() == 4`: because eviction drops **whole turns**, the result can be shorter than the cap. Tests must check roles, order, and SYSTEM retention, not just `size <= maxMessages`. When inputs include tool messages or streaming model responses, write specialized tests; never assume an "always even message count" invariant everywhere.

## 13. Opt-In Integration Test: Verifying Both Tool Loop and Memory

This test calls a real model/provider, so run it only where costs are approved and an API key is configured. Do **not** make it a mandatory per-commit unit test if model responses vary.

```java
package com.example.learning.capstone;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ai.chat.messages.MessageType;

@SpringBootTest
@Tag("llm-integration")
@EnabledIfEnvironmentVariable(
        named = "RUN_LLM_INTEGRATION", matches = "true")
class ToolMemoryIntegrationTest {

    @Autowired ToolMemoryExperimentService service;
    @Autowired DemoConversationAccess access;
    @Autowired LessonCatalogTools catalog;

    @Test
    void toolIsCalledAndFinalMessageIsRemembered() {
        VerifiedLearner learner =
                new VerifiedLearner("academy-A", "lab-user");
        UUID thread = access.createThreadFor(learner);

        int countBefore = catalog.lookupCount();
        String first = service.askWithTools(
                learner, thread, UUID.randomUUID(),
                "Use the lookupLesson tool to look up exact AI-MEM-01, "
                        + "reply with the title and duration.");

        assertNotNull(first);
        assertFalse(first.isBlank());
        assertTrue(catalog.lookupCount() > countBefore,
                "Model did not actually call lookupLesson");

        var afterFirst = service.snapshotForLab(learner, thread);
        assertEquals(2, afterFirst.size());
        assertEquals(MessageType.USER,
                afterFirst.get(0).getMessageType());
        assertEquals(MessageType.ASSISTANT,
                afterFirst.get(1).getMessageType());

        int beforeFollowUp = catalog.lookupCount();
        String second = service.askFromMemory(
                learner, thread,
                "How many minutes long is the lesson I just looked up?");
        assertNotNull(second);
        assertEquals(beforeFollowUp, catalog.lookupCount(),
                "Turn without tools provided must not call lookupLesson");

        var afterSecond = service.snapshotForLab(learner, thread);
        assertEquals(4, afterSecond.size());
    }
}
```

**Integration test limitations:**

- `assertTrue(toolCount > before)` can intentionally fail if the model skips the tool. That is an **experimental failure signal**; never silently drop the assertion and declare tool calling works.
- `afterFirst.size() == 2` assumes memory sits **outside the tool loop**, one turn completed, and no SYSTEM message was written straight to memory. If you change ordering or place memory inside the loop, update expectations per the new contract.
- Tests calling a real provider can hit rate limits, network errors, or model policy shifts. Limit execution frequency and log diagnostics via metadata (never print raw prompts in CI).
- Assertions on whether **the answer accurately says "40 minutes"** should be evaluated separately; recalling text doesn't prove the tool ran, and running the tool doesn't guarantee the model faithfully used its result.
- For a fully deterministic test of **tool-loop coordination**, build a fake `ChatModel` returning an **AssistantMessage with a tool call** followed by a **final response**, and assert `ToolCallingManager`/callbacks; this requires fixtures matching your version's `ToolCall` and `ChatResponse` structure. Never write a mock that simply returns `"40 minutes"` and claim it tests the tool loop.

## 14. Experimenting with Tool Calling in Streaming Mode

Spring AI supports `ToolCallingAdvisor` for both `.call()` and `.stream()`, yet streaming lifecycles differ from synchronous calls: the model can emit multiple chunks and **the client can cancel before receiving the final answer**.

Extend `ToolMemoryExperimentService` with this method (reusing the bean and `checkInput`/`access` helpers from Section 6):

```java
import java.util.Map;
import java.util.UUID;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;

public Flux<String> streamWithTools(
        VerifiedLearner learner, UUID threadId,
        UUID requestId, String question) {

    checkInput(learner, threadId, question);
    java.util.Objects.requireNonNull(requestId, "requestId");
    String id = access.requireOwnedConversationId(learner, threadId);

    return chatClient.prompt()
            .user(question)
            .tools(catalog)
            .toolContext(Map.of(
                    "tenantId", learner.tenantId(),
                    "requestId", requestId.toString()))
            .advisors(a -> a.param(
                    ChatMemory.CONVERSATION_ID, id))
            .stream()
            .content();
}
```

**Good to know:** `Flux` is typically a **cold publisher**: most real work executes upon subscription. A `try/catch` wrapping only the Flux construction statement will not catch errors occurring after subscription.

### 14.1. Running Exactly One Subscription

```java
import java.util.List;
import reactor.core.publisher.Flux;

Flux<String> chunks = service.streamWithTools(
        learner, thread, UUID.randomUUID(),
        "Use lookupLesson to look up AI-TOOLS-02 and explain its prerequisites.");

// ONLY one subscription per experiment turn.
List<String> resultChunks = chunks.collectList().block();

String completeAnswer =
        resultChunks == null ? "" : String.join("", resultChunks);
```

**Avoid:**

```java
Flux<String> stream = service.streamWithTools(
        learner, thread, requestId, question);

stream.subscribe(System.out::println);
stream.blockLast();  // May subscribe a SECOND TIME -> re-runs model/tools.
```

Duplicate subscriptions can trigger new model calls and charges, plus duplicate memory writes. It is **not equivalent** to reading back a completed answer from the repository.

### 14.2. Stream and Memory State Matrix

| Flow | Possible Behavior | Remember When Inspecting Memory |
| --- | --- | --- |
| `COMPLETE` | Tool calls resolved, model emits final answer | Memory Advisor saves USER and final ASSISTANT per lifecycle |
| `ERROR` before tool | Model/tool not yet successful | Do not assume a complete ASSISTANT exists |
| `ERROR` after tool, before final | Tool ran, model failed afterward | Tool side effects may have happened; memory may hold USER only |
| `CANCEL` mid-stream | Client closes SSE/Flux | Do not treat partial response as committed answer |
| Client reconnect | Same logical request, old stream state unclear | Do not blindly re-subscribe assuming a single execution |

For reactive tests, use `StepVerifier` to verify `onComplete`, `onError`, or cancellation with a **single subscription**. With real providers, signal timing and tool firing depend on the model; use controllable fake models/handlers to test failure points.

**Important:** a running tool stream cannot be canceled and assumed to have rolled back all side effects. This is especially dangerous when tools record progress, enroll courses, or send emails.

## 15. Retries and Concurrency: requestId Is Not conversationId

In Section 6's service, `requestId` is only passed into `ToolContext`. That is tracing, **not idempotency**. You must add a state store if retrying the same turn must **avoid running the model/tools again**.

### 15.1. Three IDs in This Experiment

| ID | Bound To | When Must It Stay Stable? |
| --- | --- | --- |
| `conversationId` | A learner's thread | Across **multiple distinct turns** in the thread |
| `requestId` | **One logical turn** | Across all HTTP retries of that turn |
| `attemptId` | One model/provider invocation | Changes whenever actually re-attempting execution |

```text
Thread A: conversation C-A
  request R1: look up AI-MEM-01
    attempt 1: provider timeout
    attempt 2: retry same R1 (if policy allows)
  request R2: "How many minutes was the lesson?" (new ID R2)
```

Never use `requestId` as `ChatMemory.CONVERSATION_ID`. Doing so opens a fresh memory scope on every turn; the system may throw no errors yet fail to remember history.

### 15.2. Resending a Request Can Call the Tool Twice

Suppose:

```text
T0  Browser sends R1; model requests lookupLesson.
T1  Tool completes lookup.
T2  Model returns final answer yet HTTP drops.
T3  Browser retries same R1.
T4  Without an idempotency store, ChatClient runs model/tool again.
```

For read-only `lookupLesson`, running twice is **relatively data-safe** yet increases latency and cost. For DB-writing or email-sending tools, it can be a severe incident.

**Recommended production design:**

1. Backend authorizes the thread and computes a fingerprint of the normalized payload.
2. Uniquely claim `(tenantId, requestId)` in the database (**UNIQUE constraint/atomic INSERT**).
3. If already `SUCCEEDED`, return the **cached answer** of the committed turn instead of calling the model.
4. If `PENDING`, return in-progress or wait, never starting a second tool loop.
5. If the old key is reused with a different payload/thread, return `CONFLICT`.
6. On provider timeouts or worker crashes with uncertain side effects, transition to `IN_DOUBT` for reconciliation — never blindly retry.
7. For every mutating tool, add a dedicated **operationId** to avoid duplicate side effects when resuming/retrying a request.

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> PENDING: Claim atomic requestId
    PENDING --> SUCCEEDED: Final answer + receipt commit
    PENDING --> IN_DOUBT: Timeout/crash/unknown tool outcome
    PENDING --> FAILED_FINAL: Input or authorization invalid
    IN_DOUBT --> PENDING: Reconciliation + fenced retry
    IN_DOUBT --> SUCCEEDED: Find committed result
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

This state machine is **application-built**, not provided automatically by `ChatClient`. A DB transaction guarantees one canonical turn/receipt inside that database, yet **does not prove a provider or external tool ran exactly once** across all crashes or network failures.

### 15.3. Two Different requestIds Can Still Lose Memory Updates

`ChatMemoryRepository.saveAll(conversationId, messages)` uses **replace-snapshot** semantics. Two **different** requests R1 and R2 on the same conversation can:

```text
R1 reads memory [U0,A0].
R2 reads memory [U0,A0].
R1 writes [U0,A0,U1,A1].
R2 writes [U0,A0,U2,A2].
→ U1/A1 can be lost.
```

Thus you need **two mechanisms**: idempotency per `requestId`, and serialization/versioning per `conversationId`. When linear conversation flow matters, queue requests per conversation or use an event log with sequences/versions, never relying on single-JVM locks in multi-instance deployments.

## 16. Extension: Safe **Progress-Recording** Tools

Only after read-only tools work and memory is verified should you add a side-effecting tool such as `markLessonCompleted`.

### 16.1. Proposed Contract

```text
Input from model:
  lessonCode = "AI-MEM-01"

Input from backend via ToolContext:
  verifiedTenantId
  verifiedLearnerId
  requestId
  operationId = requestId + ":markLessonCompleted:v1"

Database:
  UNIQUE(tenant_id, operation_id)

Behavior:
  if operationId is new → validate ownership + INSERT/UPDATE progress;
  if operationId already SUCCEEDED with same payload → replay result;
  if same ID with different payload → CONFLICT;
  if outcome unknown → reconcile, never unconditionally re-invoke.
```

**Never let the model pick `learnerId`, tenant, or another user's operation ID.** Which record gets updated must be determined from the authenticated principal inside the service/tool. Model-generated content is **untrusted input**, requiring validation/allowlists just like HTTP inputs.

### 16.2. DB Transactions and Tool Side Effects

```sql
-- Business illustrative DDL, NOT a Spring AI schema.
CREATE TABLE study_tool_operation (
    tenant_id       VARCHAR(128) NOT NULL,
    operation_id    VARCHAR(180) NOT NULL,
    request_id      UUID NOT NULL,
    lesson_code     VARCHAR(64) NOT NULL,
    status          VARCHAR(20) NOT NULL,
    result_json     TEXT,
    PRIMARY KEY (tenant_id, operation_id)
);
```

A progress-writing tool invocation must check/claim **operation ID**, verify course/learner ownership, and commit the result alongside business state **in an appropriate transaction**. If sending external notifications, use outbox/provider idempotency; never treat a tool returning `"OK"` as a system-wide committed transaction.

Expose side-effecting tools **only on authorized endpoints** via `.tools(...)`; never register all action tools in `defaultTools(...)` on a chatbot open to every user.

## 17. Integrating Semantic Memory with a Vector Store

When a short `maxMessages(8)` window evicts older turns, learners may want to recall a preference or topic studied **much earlier**. Spring AI provides `VectorStoreChatMemoryAdvisor` to inject relevant semantic memories into the prompt.

**Optional extension example**, to use only when you have an embedding-capable `VectorStore` and defined data retention policies:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

ChatClient clientWithSemanticMemory = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(shortTermMemory).build(),
                VectorStoreChatMemoryAdvisor.builder(memoryVectorStore)
                        .defaultTopK(4)
                        .build())
        .build();

String answer = clientWithSemanticMemory.prompt()
        .user("Which parts of Spring AI was I interested in before?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

**Scope:** `shortTermMemory` and `memoryVectorStore` are two separate stores. `ChatMemory.CONVERSATION_ID` must be passed consistently, and retrieval top-K, score thresholds, metadata filters, and access control must be configured properly for the actual adapter.

### 17.1. Two Questions Must Be Verified Separately

- **Did short-term memory remember the final tool-backed answer?** Check `chatMemory.get(id)`.
- **Did semantic memory retrieve similar documents?** Check Vector Store with **authorized** queries, scopes, and metadata.

Zero vector hits do not prove a tool wasn't called; a vector document present does not prove it was the original tool response. `VectorStoreChatMemoryAdvisor` injects memories into system context as text without guaranteeing tool-event structure.

### 17.2. Data Deletion Must Span Multiple Stores

`chatMemory.clear(conversationId)` deletes memory only in the corresponding repository. If messages/embeddings were stored in a Vector Store, **delete vectors separately** by exact metadata/doc IDs, verifying complete scope coverage via native list/count or a ledger; never rely on `similaritySearch(topK)` to prove complete deletion.

In multi-tenant applications, when tenant A deletes a thread, verify tenant B is untouched and no stale worker/stream re-indexes or writes A's memory afterward. Caches, full histories, and backups also follow separate lifecycles.

## 18. Troubleshooting Failed Experiments

| Symptom | Causes to Check | Investigation Path |
| --- | --- | --- |
| Model answers `40 minutes` yet tool counter stays flat | Model guessed/reasoned; tool was never called | Check `.tools(catalog)`, provider tool support, tool schema, and tool-calling settings |
| Tool definition exists yet callback never runs | `ToolCallingAdvisor` disabled, wrong provider, or resolution fallback | Verify auto Tool Advisor; Spring AI 2.0.1 runs per-request attached tools by default |
| `NoSuchTool` or mismatched tool name | Model calls stale name, tool not attached, duplicate callback names | Check `ToolCallbacks.from`, request tool list, and `@Tool` names |
| `IllegalArgumentException` on conversation ID | Omitted `ChatMemory.CONVERSATION_ID` or wrong key | Pass `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID,id))` |
| `SecurityException` in lookupLesson | `ToolContext` missing tenant or invalid scope | Check `.toolContext(Map.of(...))` in authenticated service |
| Tool ran yet A2 forgot details | Final assistant omitted the fact; memory saves final only | Check snapshot; save structured facts/event log when needed |
| A2 remembers inaccurately | Memory evicted, model guessed, or A1 final differed from data | Assert saved messages/prompt and tool data; do not just widen window |
| B1 leaks A's info | Shared conversation ID, custom Advisor overwrite, or system prompt leak | Stop access path, check ACLs and canonical IDs |
| Model calls `estimateStudyMinutes` with wrong numbers | Model chose bad args or tool received invalid input | Log masked schema/validated args and unit-test tool directly |
| Tool called twice in one turn | Model requested two calls or duplicate retry/subscription | Separate tool loops from HTTP retries; trace by requestId |
| `.stream()` emits output yet memory lacks ASSISTANT | Stream errored/canceled before final | Do not treat partial responses as commits; check lifecycle |
| Memory empty after restart | In-memory repository is non-persistent | Use JDBC/NoSQL or SessionRepository when persistence is required |
| Memory has two duplicate ASSISTANT messages | Non-idempotent retry or concurrent same-thread requests | Unique request claims, conversation queues, and tool operation IDs |
| Tool messages lost when memory sits inside tool loop | Repository cannot serialize tool-call/message types | Use a supporting repository or Session Memory/event logs |
| `Cannot find symbol` on `Tool`/`ToolCallbacks` | Dependency/BOM version mismatch | Align starters and resolved versions with docs |
| Errors after enabling multiple ToolCallingAdvisors | Duplicate auto + manual ToolAdvisor | Keep only one ToolAdvisor in the chain |
| Vector memory returns another tenant's data | Missing metadata/namespace authorization | Fix source filters and ownership validation |

### 18.1. Tool Execution Failures Can Happen **After** Memory Wrote USER

If `lookupLesson` throws `SecurityException` or the provider aborts on a tool error, `MessageChatMemoryAdvisor` may have already processed USER prior to the model call. On retry, never assume a transaction rolled everything back cleanly.

Check in order:

1. Does a `requestId`/idempotency claim already exist?
2. Which tools ran and did any cause side effects?
3. Which roles currently exist in `chatMemory.get(id)`?
4. Did a final model response commit to durable storage?
5. If outcome is unclear, is there an `IN_DOUBT`/reconciliation workflow?

For read-only catalog tools, you can retry in the lab with a new request **after identifying the root cause**. For mutating tools, require an idempotency/operation ledger before auto-retrying.

### 18.2. Controlled Observability Configuration

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `logical_chat_turns_total` | Accepted logical turns |
| `model_calls_total` | Total provider/model invocations, including tool rounds |
| `tool_calls_total{toolName}` | Actual invocations per tool name |
| `tool_errors_total{errorType}` | Permission/input/provider/tool errors |
| `memory_messages_per_conversation` | Active window size (aggregate) |
| `conversation_scope_denied_total` | Blocked due to invalid ownership |
| `idempotent_replays_total` | Retries served from committed results |
| `stream_cancel_total` | Streams canceled before completion |
| `input_tokens` / `output_tokens` | LLM usage per model/provider |
| `semantic_retrieval_count` / `top_k` | Retrieval load if vector memory is enabled |

**Avoid** using raw `conversationId`, `requestId`, emails, or user IDs as unbounded-cardinality metric labels. To investigate individual turns, use access-controlled traces/logs with retention policies; by default **never log raw prompts, tool arguments, or outputs**. `ToolContext` is not sent to the model, yet whatever **tools return** goes back to the model, so tool results must also be authorized and scrubbed of sensitive data.

### 18.3. Token and Cost Bounds

A tool-enabled turn can take **two or more model calls**: first to decide on tools, next to read tool responses, or even multiple rounds. Memory, tool schema definitions, and RAG docs further increase input tokens. To control costs:

- Attach only tools needed per request; never dump dozens of unrelated tools.
- Cap tool/response rounds and execution time per model/provider policy.
- Choose sensible `maxMessages`/compaction settings and measure real tokens rather than counting messages alone.
- Never subscribe to a `Flux` multiple times just for logging.
- Never serve a cached answer across different access scopes; key cached responses by tenant/identity/thread/fingerprint.
- Configure timeouts and circuit breakers, remembering timeouts never prove tools didn't run.

## 19. Advanced Exercises and Capstone Grading Rubric

### 19.1. Exercise A — "Real Tool or Model Guess?"

First run a request **without tools** asking for `AI-MEM-01`'s duration and record the answer. Next run a **new conversation** with `LessonCatalogTools` attached, asking the same question and recording the `lookupCount` delta.

Explain:

1. Why doesn't a right answer prove tool execution?
2. When `toolDelta=0`, which configuration points must you inspect?
3. If duration **must strictly match the catalog**, should the DB lookup sit behind a model tool decision or directly in the service?

**Core answer:** actual tool invocation/callback traces are the proof. When business logic requires deterministic data, a trusted service queries the repository directly and feeds the result to the model; the model is not the catalog's source of truth.

### 19.2. Exercise B — "Look Up, Then Follow Up Without Tools"

In the same conversation:

1. A1 runs `lookupLesson("AI-MEM-01")`.
2. A2 asks only for the duration, **with no tools attached**.
3. A3 asks for the lesson's prerequisites.
4. Print memory roles/sizes on each turn (synthetic data only).

Prove that the data used by the model in A2/A3 came from the **saved final answer**, not intermediate `ToolResponseMessage`s. If A1's final answer omitted prerequisites, A3 may fail to answer accurately.

### 19.3. Exercise C — "Two Tools in One Turn"

Ask the model to look up `AI-MEM-01` and calculate how long reviewing it **twice** takes. Check:

```text
lookupLesson: count increases >= 1 if model calls it
estimateStudyMinutes: count increases >= 1 if model calls it
expected calculation: 40 * 2 = 80
memory default: final USER + ASSISTANT, no raw TOOL messages
```

If the model skips `estimateStudyMinutes` and computes `80` itself, the test fails the "two tools called" criterion even though the arithmetic is right. Do not force models to call math tools for trivial arithmetic; this is a **tool-selection test**, and critical logic can be enforced in the service layer when needed.

### 19.4. Exercise D — "Two Tenants, One Lesson Code"

Create two threads A and B and ask both about `AI-MEM-01`. The demo catalog returns identical data since it's public, yet memory **must reside under two independent conversation IDs**. Then switch the catalog to a per-tenant repository and verify B cannot read data existing only for A.

Write a negative test: passing A's `threadId` with B's `VerifiedLearner` must throw `SecurityException` from `ConversationAccess` **before calling ChatClient or any tool**.

### 19.5. Exercise E — "Cancellation, Retries, and Recovery"

Simulate a stream that executed a tool yet was canceled before the final answer. Explain:

- When is `requestId`'s status `PENDING`, `IN_DOUBT`, or `SUCCEEDED`?
- Which messages may exist in memory?
- Could the tool have already caused side effects?
- What must a retry with the same request ID check first?
- If the user deletes the thread mid-stream, how do you block stale writers/embedding jobs?

**Core answer:** never equate "client missed final answer" with "model/tool never ran". You need durable claims, fencing, reconciliation, and policy-compliant multi-store deletion.

### 19.6. 100-Point Grading Rubric

| Category | Max Points | Acceptance Evidence |
| --- | ---: | --- |
| Proper tool wiring & real execution | 20 | Tool counts/traces, accurate catalog data |
| Per-conversation ChatClient memory | 20 | Exact `CONVERSATION_ID` and snapshots across >= 2 turns |
| Tool loop and memory architecture | 15 | Accurate +200/+300 order explanation; no confusing raw tool history |
| Pure Java testing | 15 | JUnit tool, input validation, window, and isolation tests |
| Security and scoping | 10 | ToolContext, ownership, cross-tenant rejection tests |
| Retries/streaming/side effects | 10 | Understanding at-least-once, idempotency plan, cancellation |
| Observability and cost | 5 | Tool counters, token/model calls, zero raw PII logs |
| Vector Store/Session Memory extension | 5 | Store separation and migration/retention plan |
| **Total** | **100** | |

**Non-negotiable pass gates regardless of score:** never share a global conversation ID across users, never let tools write another tenant's data, never claim "tool called" from model prose alone, and never promise exactly-once for external side effects without proof.

## 20. Acceptance Checklist and References

### 20.1. Pre-Completion Checklist

- [ ] Compatible Spring AI BOM/Boot and tool-capable model.
- [ ] Real `@Tool` implementation with input schema, deterministic fixtures, and clear validation.
- [ ] `ToolContext` receives scope from authenticated backend; never trusts model-generated arguments.
- [ ] Read-only tools verified first; side-effecting tools restricted to authorized paths.
- [ ] `ChatClient` has `MessageChatMemoryAdvisor` wired to the observed `ChatMemory`.
- [ ] Exactly **one** `ToolCallingAdvisor` in the chain (auto or manual).
- [ ] `ChatMemory.CONVERSATION_ID` passed on **every** memory-enabled request.
- [ ] Conversation ID isolated per thread/tenant and preserved across turns.
- [ ] Turn A1 confirms **real tool counter** increments; not judging from final text alone.
- [ ] Turn A2 omits tools; verifies memory kept A1's final answer and follow-up question.
- [ ] Snapshots A and B are distinct; B never reads or writes A's memory.
- [ ] Understands intermediate tool messages are not saved to memory **by default**.
- [ ] Unit tests cover Java tools, validation, and memory eviction/roles/order.
- [ ] Opt-in integration test covers the tool loop without forcing CI to always call paid providers.
- [ ] Tests cover `call()`/`stream()` without subscribing to cold publishers multiple times.
- [ ] Retry/idempotency policy defined whenever tools have side effects.
- [ ] Understands `ChatMemory.clear` does not delete full histories, vector docs, or backups.
- [ ] Zero raw prompts, tool arguments, sensitive conversation IDs, or cached answers logged.
- [ ] When semantic memory is enabled, scoped filters and authorized delete/index workflows exist.
- [ ] When upgrading Spring AI versions, APIs and repository tool-message support are re-verified.

### 20.2. Official Spring AI Documentation

- [Spring AI 2.0 — Tool Calling: @Tool, ToolContext, and framework-controlled tool loop](https://docs.spring.io/spring-ai/reference/2.0/api/tools.html)
- [Spring AI 2.0 — ToolCallingAdvisor, auto-registration, and lifecycle](https://docs.spring.io/spring-ai/reference/2.0/api/tools/tool-calling-advisor.html)
- [Spring AI 2.0 — Chat Memory: ChatMemory, MessageWindowChatMemory, conversation ID](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI 2.0 — Advisors API and execution order](https://docs.spring.io/spring-ai/reference/2.0/api/advisors.html)
- [Spring AI 2.0 — ChatClient API, passing tools per request](https://docs.spring.io/spring-ai/reference/2.0/api/chatclient.html)
- [Spring AI 2.0 — Upgrade Notes: memory precedence and tool loop](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI 2.0.1 — Javadoc ToolContext](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/model/ToolContext.html)
- [Spring AI 2.0.1 — Javadoc MessageChatMemoryAdvisor.Builder](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/MessageChatMemoryAdvisor.Builder.html)
- [Spring AI — Tool Calling: memory inside/outside loop and backend compatibility](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Chat Memory: storage, window, and deprecation](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Session Memory, ChatClient integration (2.1+)](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)

### 20.3. Caution Regarding Spring AI 2.1+

Starting in **Spring AI 2.1.0**, traditional `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked **deprecated** in favor of **Session Memory**. Session Memory maintains a fuller event log for tool calls/responses and interacts with the tool loop under its own contract by default; do not simply rename classes or blindly copy 2.0 assertions.

In 2.1, the preferred common key is `MemoryAdvisor.CONVERSATION_ID` or the `SessionAdvisors.session(id)` shortcut. Meanwhile, `VectorStoreChatMemoryAdvisor` is not in the deprecated group per current docs. When upgrading, check source compatibility, event storage mechanics, `JdbcSessionRepository`, and **data migration from old snapshot stores to session logs**; passing the same conversation ID does not auto-migrate history.

**Conclusion:** A conversation "with memory" does **not** automatically persist every tool-calling step. In Spring AI 2.0, `MessageChatMemoryAdvisor` wraps `ToolCallingAdvisor` by default: the model may invoke Java `@Tool` methods multiple times in one turn, yet memory normally retains only **USER and final ASSISTANT**. This capstone succeeds when you **prove tools were truly called**, **read accurate memory per conversation ID**, **verify two users never mix histories**, and understand how to protect data, cost, and side effects across retries, streaming, and Vector Stores. That forms the foundation for moving from a demo chatbot to a reliable production Spring AI tutor.



