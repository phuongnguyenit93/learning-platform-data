# Separating Multiple ChatClients by Model or Memory Policy

> **Chapter:** ChatClient Integration  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Focus:** Designing multiple `ChatClient` instances in a Spring AI application to choose the right `ChatModel`, system prompt, Advisor, and `ChatMemory` policy for each feature while protecting conversation data.

## 1. Real-World Problem

A programming learning platform needs two AI assistants:

- **Quick Q&A assistant:** explains terms, gives brief responses, uses a low-latency model, and remembers only the last few turns.
- **Deep analysis assistant:** explains architecture, reviews source code, uses a model suited for harder tasks, and requires deeper multi-turn context.

Both run inside one Spring Boot application, yet they can differ in **model**, **default prompt**, **memory window**, **repository**, and **Advisors**. Forcing all requests through a single `ChatClient` with fixed settings makes policy management hard to follow. Conversely, creating multiple clients without clearly designing conversation IDs and memory storage can overwrite or leak context across roles.

In Spring AI, `ChatClient` represents how an application **configures and sends requests** to a `ChatModel`. A system can declare multiple `ChatClient` beans, each with its own defaults, and route requests to the appropriate client.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `ChatModel`, `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, and Memory Advisor when running multiple configurations side by side.
2. Create two `ChatClient` instances from **the same `ChatModel`** with different system prompts and memory windows.
3. Create `ChatClient` instances for **different `ChatModel` beans** and know when to preserve Spring Boot's observability/customizer setup.
4. Use `@Bean`, `@Qualifier`, and—when appropriate—`@Primary` to avoid dependency injection ambiguity.
5. Choose between **intentional history sharing** and **isolating history across clients**.
6. Pass conversation IDs safely to `MessageChatMemoryAdvisor` using `MemoryAdvisor.CONVERSATION_ID`.
7. Design routing, fallbacks, tests, cost tracking, privacy protection, and consistency under concurrent requests.

> **Version scope:** The examples use Spring AI's `ChatMemory`/`MessageChatMemoryAdvisor` APIs as required by this module. According to Spring AI 2.1.0 documentation, this API group is marked **deprecated** with removal targeted for 3.0.0; **Session Memory** is recommended for new applications. The principles of separating multiple `ChatClient` and `ChatModel` instances remain core knowledge, though the Memory Advisor type should be updated to match your active version.

## 2. Five Components You Must Distinguish

| Component | What Does It Govern? | Does Each ChatClient Need Its Own Instance? |
| --- | --- | --- |
| **ChatModel** | Provider/model generating responses. | Not required; multiple `ChatClient`s can share one `ChatModel`. |
| **ChatClient** | Default call settings: system prompt, Advisors, options, tools, and bound model. | Multiple clients can be created for distinct functions. |
| **ChatMemory** | How messages are retained, fetched, added/cleared, and windowed. | Depends on policy: isolated or intentionally shared. |
| **ChatMemoryRepository** | Storage for messages keyed by conversation ID. | Can be shared if namespaces, permissions, and write policies are controlled; not safe by default. |
| **Memory Advisor** | Connects memory to `ChatClient`'s request/response flow. | Each `ChatClient` should receive the Advisor matching the memory policy it must enforce. |

One `ChatClient` **does not equal** one conversation. A single `ChatClient` can handle thousands of conversation IDs, and a single conversation ID can span multiple `ChatClient`s if the system **intentionally designs** for data sharing.

### Two Axes of Configuration Separation

There are two independent axes:

1. **Model axis:** quick chat uses model A, analysis uses model B.
2. **Memory axis:** quick chat keeps 6 messages, analysis keeps 24 messages, or each client uses a separate store.

Combining these axes yields several options:

| Option | ChatModel | ChatMemory/Repository | When Appropriate |
| --- | --- | --- | --- |
| A | Shared | Separate | Two roles share one model but enforce different memory policies. |
| B | Different | Shared, same policy | Switching models while continuing a unified conversation. |
| C | Different | Separate | Switching models while also isolating data/policies. |
| D | Shared | Shared | Multiple `ChatClient`s differ only in prompts, format, or Advisors that do not interfere negatively with memory. |

**Common design bug:** two `MessageWindowChatMemory` instances with different `maxMessages` pointing to the same repository and using the same conversation ID. Each write can cause the repository to overwrite the snapshot using the active client's window, letting one client “truncate away” history that the other client still expects.

## 3. Overall Architecture

~~~mermaid
flowchart TB
    HTTP["API / service receiving question"]
    AUTH["Authenticate user, tenant, and conversation ID"]
    ROUTE{"ChatClient Router"}
    FAST["Quick Q&A ChatClient"]
    DEEP["Deep Analysis ChatClient"]
    FM["Fast ChatModel"]
    DM["Deep ChatModel"]
    FW["ChatMemory 6 messages"]
    DW["ChatMemory 24 messages"]
    FR[("Quick Repository")]
    DR[("Deep Repository")]
    HTTP --> AUTH --> ROUTE
    ROUTE --> FAST
    ROUTE --> DEEP
    FAST --> FM
    DEEP --> DM
    FAST --> FW --> FR
    DEEP --> DW --> DR
~~~

This diagram shows the **separate models and separate memories** approach, which makes data isolation easy to verify. When business requirements call for switching models while keeping the same conversation, you can replace the two separate stores with a single unified memory—provided you pick **one consistent window policy** for the shared conversation.

## 4. Case 1: Multiple ChatClients Sharing One ChatModel

Spring AI Boot normally auto-configures `ChatClient.Builder` with **prototype** scope. That means two distinct injection points receive two separate builders and produce two clients with independent defaults while still using the same model. This is convenient when the difference lies solely in prompts, Advisors, or memory.

### 4.1. Declaring Two Independent Memories

This example is for a learning environment: each role's memory uses its own in-memory RAM repository to make boundaries obvious. No LLM provider is called for direct storage operations.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LearningMemoryConfig {

    @Bean("quickMemory")
    ChatMemory quickMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(6)
                .build();
    }

    @Bean("deepMemory")
    ChatMemory deepMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(24)
                .build();
    }
}
~~~

Key points:

- The two `ChatMemory` instances are built with **two separate repository instances**.
- Using the same `"student-42"` `conversationId` string does not make `quickMemory` data appear in `deepMemory`.
- `maxMessages` specifies **managed message count**, not Q&A turn count and not a token budget.
- `MessageWindowChatMemory` may evict whole turns to preserve conversation boundaries; system messages follow the library's own policy.
- RAM repositories lose data on application restart. If recovery is required, choose a suitable persistent repository and design store/namespace isolation.

### 4.2. Declaring Two ChatClients with Different Advisors

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LearningChatClientConfig {

    @Bean("quickChatClient")
    ChatClient quickChatClient(
            ChatClient.Builder builder,
            @Qualifier("quickMemory") ChatMemory memory) {

        return builder
                .defaultSystem("""
                        You are a Spring AI tutor.
                        Answer concisely and give one Java example.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build())
                .build();
    }

    @Bean("deepChatClient")
    ChatClient deepChatClient(
            ChatClient.Builder builder,
            @Qualifier("deepMemory") ChatMemory memory) {

        return builder
                .defaultSystem("""
                        You are a Spring AI architecture mentor.
                        Explain assumptions, trade-offs, and Java examples.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build())
                .build();
    }
}
~~~

**Assumption:** the application has **a single `ChatModel`** configured, and Spring AI Boot supplies a prototype `ChatClient.Builder` bean. Here each `@Bean` method is its own injection point, so `defaultSystem` and `defaultAdvisors` are configured independently for each client.

Do not reuse one mutable builder sequentially for both clients like this:

~~~java
// Do not reuse the same builder while mutating it
// sequentially to build multiple clients.
ChatClient.Builder builder = obtainOneBuilder();

ChatClient quick = builder
        .defaultSystem("Answer briefly")
        .build();

ChatClient deep = builder
        .defaultSystem("Analyze deeply")
        .build();
~~~

This makes the configuration contract hard to reason about, especially when adding Advisors and options. In Spring Boot, inject the prototype builder at each site; outside Boot, create independent builders per client via `ChatClient.builder(chatModel)` while keeping observability/customizers in mind.

### 4.3. Why Is @Qualifier Needed?

In an application with two `ChatMemory` beans and two `ChatClient` beans, writing:

~~~java
public SomeService(ChatClient chatClient) {
    // ...
}
~~~

causes Spring to fail with an ambiguous bean injection error. Specify explicitly:

~~~java
public SomeService(
        @Qualifier("quickChatClient") ChatClient quick,
        @Qualifier("deepChatClient") ChatClient deep) {
    // ...
}
~~~

You can place `@Primary` on **one** bean when the application truly has a default configuration. However, `@Primary` does not replace explicit routing between two distinct roles; for a service handling both request types, `@Qualifier` communicates intent much more clearly.

## 5. Router: Picking a Client by Task, Keeping IDs Consistent

A service can choose the `ChatClient` at runtime. The example below uses an `enum` for the two modes and namespaces IDs so logical boundaries remain intact even if later moving to a shared repository.

~~~java
import java.util.Locale;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class LearningAssistantRouter {

    public enum Mode {
        QUICK, DEEP
    }

    private final ChatClient quick;
    private final ChatClient deep;

    public LearningAssistantRouter(
            @Qualifier("quickChatClient") ChatClient quick,
            @Qualifier("deepChatClient") ChatClient deep) {

        this.quick = quick;
        this.deep = deep;
    }

    public String ask(
            String verifiedConversationId,
            Mode mode,
            String question) {

        if (verifiedConversationId == null
                || verifiedConversationId.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing verified conversation ID");
        }

        if (mode == null || question == null
                || question.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid mode or question");
        }

        ChatClient selected = switch (mode) {
            case QUICK -> quick;
            case DEEP -> deep;
        };

        String scopedConversationId =
                "learning/" + mode.name()
                        .toLowerCase(Locale.ROOT)
                        + "/" + verifiedConversationId;

        return selected.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        MemoryAdvisor.CONVERSATION_ID,
                        scopedConversationId))
                .call()
                .content();
    }
}
~~~

In this example:

- **QUICK** uses `quickChatClient` and `quickMemory`.
- **DEEP** uses `deepChatClient` and `deepMemory`.
- The system forms keys such as `learning/quick/student-42` and `learning/deep/student-42`.
- `verifiedConversationId` **must already be authorized at the backend** before calling the service. Adding a prefix does not grant access rights.
- Because the memories already use separate stores, the prefix acts as extra future-proofing rather than a strict requirement for the in-memory repositories to function.

**Important consequence:** when a learner switches from QUICK to DEEP, QUICK's history **does not automatically appear** in DEEP. That is the intended behavior of an isolated design. If the product expects seamless continuity across modes, choose an intentional memory-sharing approach as covered next.

### 5.1. An Identifier Key Does Not Replace Ownership

In HTTP APIs, there are typically three independent pieces of data: `userId`, `tenantId`, and `conversationId`. The backend must authenticate the user, check the conversation ownership table, and pass only the **verified ID** to the router.

Pseudocode:

~~~java
String verifiedId =
        conversationAccess.requireWriteAccess(
                authenticatedUserId,
                requestedConversationId);

String result =
        router.ask(verifiedId, mode, question);
~~~

`conversationAccess` is an **application-built business component**, not a default Spring AI API. In multi-tenant apps, even separate stores for the two modes must still prevent one user from reading another user's history.

## 6. Case 2: Multiple ChatClients Using Different ChatModels

Each `ChatClient` can bind to a specific `ChatModel`, such as a fast-response model and a complex reasoning model.

### 6.1. Simple Version to Grasp the Principle

Suppose the application has two `ChatModel` beans named `fastChatModel` and `deepChatModel`. Illustrative code:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SimpleModelClients {

    @Bean("fastModelClient")
    ChatClient fastModelClient(
            @Qualifier("fastChatModel") ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Answer concisely.")
                .build();
    }

    @Bean("deepModelClient")
    ChatClient deepModelClient(
            @Qualifier("deepChatModel") ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Analyze step by step clearly.")
                .build();
    }
}
~~~

This example is **intentionally minimal** to show how each `ChatClient` binds to a `ChatModel`. Both `fastChatModel` and `deepChatModel` beans must be configured properly by your provider/starters; this snippet **does not create the two models itself**.

**Spring Boot note:** according to Spring AI documentation, calling `ChatClient.builder(model)` directly in multi-model apps can **bypass auto-configured builder settings**, including observability and `ChatClientBuilderCustomizer`. For production apps, use `ChatClientBuilderConfigurer` along with the corresponding observation dependencies.

### 6.2. Preserving Observability and Customizers with ChatClientBuilderConfigurer

With the API documented in Spring AI 2.1.x, you can use a configuration like this:

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.observation.AdvisorObservationConvention;
import org.springframework.ai.chat.client.observation.ChatClientObservationConvention;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.model.chat.client.autoconfigure.ChatClientBuilderConfigurer;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConfiguredMultiModelClients {

    @Bean("fastModelClient")
    ChatClient fastClient(
            @Qualifier("fastChatModel") ChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> registry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolBuilder) {

        return configuredBuilder(
                model, configurer, registry,
                clientConvention, advisorConvention, toolBuilder)
                .defaultSystem("Answer concisely and accurately.")
                .build();
    }

    @Bean("deepModelClient")
    ChatClient deepClient(
            @Qualifier("deepChatModel") ChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> registry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolBuilder) {

        return configuredBuilder(
                model, configurer, registry,
                clientConvention, advisorConvention, toolBuilder)
                .defaultSystem(
                        "Explain assumptions and trade-offs.")
                .build();
    }

    private ChatClient.Builder configuredBuilder(
            ChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> registry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolBuilder) {

        ChatClient.Builder builder = ChatClient.builder(
                model,
                registry.getIfUnique(
                        () -> ObservationRegistry.NOOP),
                clientConvention.getIfUnique(),
                advisorConvention.getIfUnique(),
                toolBuilder.getIfAvailable());

        return configurer.configure(builder);
    }
}
~~~

This is an **alternative approach** to `LearningChatClientConfig` in Section 4. Do not copy both configurations into the same project while keeping identical `fastModelClient`/`deepModelClient` bean names before deciding which setup to use. In the multi-model example, `@Qualifier("fastChatModel")` and `@Qualifier("deepChatModel")` require two matching `ChatModel` beans; if multiple `ChatModel` beans exist in the context, other auto-configured builders may also require a default `@Primary` `ChatModel` or custom builder configuration per the documentation.

To add a memory policy to this example, inject `@Qualifier("quickMemory") ChatMemory` or `deepMemory` into the `@Bean` parameters and call `.defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())` before `.build()`.

**Why care about customizers?** If the project configures tracing, conventions, `ToolCallingAdvisor`, or default behaviors via Spring Boot, creating a builder through a different constructor can leave one client missing features the other has. When comparing performance/cost across two models, ensure observability and operational policies remain consistent.

### 6.3. Switching Model via Options vs. Switching ChatClient

Not every “switch model” requirement needs two `ChatModel` beans. Some providers let you pick the model name or per-call settings using **ChatOptions/provider-specific options**. When everything else is identical, one `ChatClient` with per-request options can suffice.

Separating `ChatClient` instances makes sense when at least one of these holds:

- Different providers/endpoints or credentials.
- Substantially different tools, default prompts, or Advisors.
- Different memory, authorization, or storage policies.
- Explicit routing, dedicated metrics, circuit breakers, or quotas per business flow.

When only changing a single parameter without needing independent behavior, avoid duplicating configuration unnecessarily.

## 7. Share Memory or Separate Memory?

This decision matters even more than the number of `ChatClient` instances.

### 7.1. Isolation Approach

Each `ChatClient` has its own `ChatMemory` and repository or non-overlapping namespace. Suitable for:

- Practice assistant and grading assistant that must not cross-read data.
- Two roles with different data retention/deletion lifetimes.
- A/B testing requiring independent histories.
- Different window policies (6 messages vs. 24 messages).
- Restricting sensitive data to a dedicated processing route.

~~~mermaid
flowchart LR
    A["ChatClient QUICK"] --> MA["Memory A"]
    B["ChatClient DEEP"] --> MB["Memory B"]
    MA --> RA[("Store A")]
    MB --> RB[("Store B")]
~~~

The advantage is minimal write-overwrite interference. Conversely, switching clients can break conversational continuity unless you build an explicit context handoff.

### 7.2. Shared Approach

Two `ChatClient`s use **the same `ChatMemory` bean** and agree on a consistent history retention policy; each turn passes **the same verified conversation ID**. Example:

~~~java
@Bean("shortAnswerChatClient")
ChatClient shortAnswerClient(
        ChatClient.Builder builder,
        ChatMemory sharedMemory) {

    return builder
            .defaultSystem("Answer succinctly.")
            .defaultAdvisors(
                    MessageChatMemoryAdvisor
                            .builder(sharedMemory)
                            .build())
            .build();
}

@Bean("detailedAnswerChatClient")
ChatClient detailedAnswerClient(
        ChatClient.Builder builder,
        ChatMemory sharedMemory) {

    return builder
            .defaultSystem("Explain in detail.")
            .defaultAdvisors(
                    MessageChatMemoryAdvisor
                            .builder(sharedMemory)
                            .build())
            .build();
}
~~~

**Assumption:** the application has **only one `ChatMemory` bean** configured appropriately. If multiple `ChatMemory` beans exist, use `@Qualifier` to specify the shared bean for both. This is an alternative to the isolated-memory configuration, not code to mix verbatim with Section 4's example.

Usage:

~~~java
String verifiedId = "student-42-course-8";

String a = shortClient.prompt()
        .user("I am learning ChatMemory")
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID, verifiedId))
        .call()
        .content();

String b = detailedClient.prompt()
        .user("Explain the topic just mentioned in depth")
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID, verifiedId))
        .call()
        .content();
~~~

The turn sent via `detailedClient` will be able to receive the history retained by `sharedMemory` from the previous turn. The actual answer still depends on prompts, window policy, and model capability.

**Consistency note:** multiple `ChatClient`s sharing memory also share concurrency hazards on the conversation ID. `MessageWindowChatMemory` performs a read–process–write sequence via `ChatMemoryRepository.saveAll`; if two turns execute simultaneously, the later snapshot write can overwrite the earlier one. Use serialization or versioning/transaction strategies when strict ordering is required.

### 7.3. Decision Table

| Business Question | Sound Approach |
| --- | --- |
| User switches from quick answer to deep answer and must keep dialogue? | Share memory and ID with a unified window policy. |
| Each mode must retain a different message count? | Separate `ChatMemory`/repositories, or compute views at retrieval time over an untruncated history source. |
| Two departments must never read each other's data? | Separate stores/namespaces; enforce authorization by user/tenant and function. |
| Want to compare two models on the same question? | Feed an identical normalized input snapshot to both; avoid having both branches overwrite the same conversation. |
| Want fallback from model A to model B when A fails? | Keep the same conversation ID if continuing context, while controlling retries and already-written messages. |
| Want history to survive restarts? | Pick a persistent repository (e.g., JDBC); never use a RAM repository for durable data. |

### 7.4. Never Use Two Different Windows on the Same Snapshot

Suppose:

~~~text
Memory A: maxMessages = 6
Memory B: maxMessages = 24
Repository: shared
conversationId: shared
~~~

If client A handles a new turn and updates memory, it can write a snapshot retaining only the newest 6-message window. When B reads next, B **cannot recover** the messages A evicted from the repository. Having `maxMessages(24)` on B does not recreate lost data.

If you want 6-message and 24-message views over **one complete history**, design an append-only history source unaffected by eviction, then construct independent views when preparing prompts. Spring AI's Session Memory separates the event log from prompt views in precisely this way.

## 8. Default Advisors vs. Per-Request Advisors

`ChatClient.Builder.defaultAdvisors(...)` applies default Advisors to that `ChatClient`. Calling `prompt().advisors(...)` lets you add Advisors or pass parameters per request.

~~~java
ChatClient client = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String answer = client.prompt()
        .user(question)
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID,
                verifiedConversationId))
        .call()
        .content();
~~~

The `.advisors(spec -> spec.param(...))` call here **supplies context parameters**. It does not create a new Memory Advisor.

A common mistake is configuring the same memory behavior both as a default and per call:

~~~java
// Avoid attaching an extra Memory Advisor if
// the client already has an equivalent Advisor for the same store:
client.prompt()
        .user(question)
        .advisors(
                MessageChatMemoryAdvisor
                        .builder(memory).build())
        .call()
        .content();
~~~

When a `ChatClient` has multiple Memory Advisors managing the same history, requests can receive duplicate history or write messages multiple times unpredictably.

### 8.1. Using mutate to Create a Derived Client

The `ChatClient.mutate()` API creates a builder initialized with the source client's defaults:

~~~java
ChatClient detailed = baseClient.mutate()
        .defaultSystem("Analyze more thoroughly.")
        .build();
~~~

This is convenient when keeping most settings identical. **However, verify which default Advisors are inherited**: if the source client already had a Memory Advisor, adding another Memory Advisor for a different policy could run both Advisors together. When you must guarantee a single memory policy, building from a dedicated builder or explicitly reconfiguring the full Advisor set per your API version is often easier to verify.

## 9. Selecting a Model or Policy via a Router

In practice, multiple criteria can be combined:

| Criterion | Example | What Must Not Be Overlooked |
| --- | --- | --- |
| Task type | Definition lookup → QUICK; design review → DEEP. | Never use an untrusted user string to grant higher privileges. |
| Budget | Token/cost caps per user and tenant. | Enforce on the backend before calling the provider. |
| Latency | Interactive endpoints need fast responses. | Configure provider-specific fallbacks and timeouts. |
| Data sensitivity | Sensitive requests routed only to approved models/providers. | Organizational data residency and data-sharing rules. |
| Tools | Analysis client may invoke lookup tools; another client may not. | Tools must verify permissions and inputs themselves. |
| Memory | Short drills use a small window; long sessions use another policy. | Isolation or consistency when sharing a repository. |

### 9.1. Do Not Store Conversation State in Router Fields

Wrong example:

~~~java
@Service
class BadRouter {
    private String lastConversationId; // Avoid.

    // Concurrent users' requests can overwrite
    // this field simultaneously.
}
~~~

`ChatClient` and router services are reused across many requests; keep the ID in call parameters and pass it to the Memory Advisor via context. Never turn user state into a mutable field on a singleton bean.

### 9.2. Fallback Does Not Mean Blindly Sending the Same Turn Twice

If model A times out, the application can fail over to model B, but you must check:

- Did A already generate output or execute any tool calls?
- Did A's Memory Advisor already write messages to the repository?
- Should B use the same conversation ID or a separate fallback branch?
- Could retrying repeat unsafe side effects (e.g., sending notifications, mutating data)?
- Is provider B permitted to receive data already seen by provider A?

If write state is unclear, blindly retrying onto another client can produce **duplicate messages**, **wrong ordering**, or **repeated tool actions**. For operations with side effects, use idempotency keys and explicit retry policies rather than just wrapping `.call()` in `try/catch`.

## 10. Vector Store and Semantic Memory with Multiple ChatClients

One `ChatClient` can prioritize windowed history while another combines semantic memory.

~~~mermaid
flowchart TB
    R["Router"]
    Q["ChatClient QUICK"]
    D["ChatClient DEEP"]
    W["MessageChatMemoryAdvisor"]
    V["VectorStoreChatMemoryAdvisor / retrieval"]
    DB[("ChatMemoryRepository")]
    VS[("Vector Store")]
    R --> Q --> W --> DB
    R --> D --> V --> VS
~~~

**`VectorStoreChatMemoryAdvisor`** retrieves relevant snippets by similarity and adds them to the prompt. It does not automatically replace a chronologically ordered message stream. When combining multiple Advisors:

1. Retrieve only data belonging to **the right tenant, user, and authorized scope**.
2. Avoid storing and injecting identical facts from both recent memory and semantic memory, duplicating prompt content.
3. Attach timestamps/versions to mutable facts.
4. Never treat similarity matches as authoritative truth for exact facts such as permissions, payment status, or latest records.
5. Measure embedding, retrieval, and token costs when documents enter the prompt.

If client A has no Vector Store and client B does, switching from A to B **does not automatically copy** A's data into the semantic index. You need an explicit ingestion/retrieval pipeline; data stores have independent lifecycles.

## 11. Privacy and Security When Splitting ChatClients

Having multiple clients increases the number of data paths that must be governed.

### 11.1. Authorization

Before routing:

~~~mermaid
flowchart TD
    IN["HTTP request"]
    AUTH["Authenticate user and tenant"]
    CHECK{"Does user have access to conversation?"}
    REJ["Reject"]
    PICK["Select ChatClient by policy"]
    MEM["Select verified memory and ID"]
    LLM["Call ChatModel"]
    IN --> AUTH --> CHECK
    CHECK -->|No| REJ
    CHECK -->|Yes| PICK --> MEM --> LLM
~~~

**Never** treat a frontend-supplied conversation ID as proof of authorization. Even if IDs are hard to guess, check read/write permissions—especially before Advisors that query JDBC, Redis, or a Vector Store.

### 11.2. Data Classification by Processing Route

An application might use an internal model for sensitive documents and an external model for public knowledge. The router must follow governed data policies rather than letting users bypass controls by picking another mode.

Audit message persistence in repositories, embedding storage in Vector Stores, request logs/traces, payloads sent to providers, and deletion workflows. **Splitting `ChatClient`s does not create security isolation by itself** if they share database credentials or an unchecked conversation ID.

### 11.3. Minimizing Observational Data

Do not log full questions, conversation histories, or responses solely to measure router quality. Use purposeful aggregate metrics such as client type, non-sensitive model identifier, token counts, latency, error status, and fallback rate. If tracing is needed, verify redaction settings and log access controls.

## 12. Cost, Performance, and Consistency

### 12.1. Model and Token Costs

Multiple `ChatClient`s provide an opportunity to set explicit budgets:

| Flow | Expected Benefit | Costs to Monitor |
| --- | --- | --- |
| QUICK | Low latency, fewer history messages. | Total tokens, response time, rate of under-detailed answers. |
| DEEP | Richer context, stronger model for hard problems. | Input tokens, output tokens, data retrieval, latency. |
| DEEP + RAG | Incorporates relevant facts from data sources. | Embeddings, Vector Store queries, injected document tokens. |
| Fallback | Keeps service available during provider issues. | Retry cost, duplicate memory writes, duplicate tool actions, data routing. |

`maxMessages(6)` does not guarantee fewer than 6 tokens. A single long message can still consume many tokens, and retrieved documents added to the prompt can spike costs sharply. Maintain realistic token budgets and track statistics by **ChatClient/task type**.

### 12.2. Concurrent Processing on the Same Conversation ID

Example:

~~~text
Request X: reads [U1,A1] -> builds [U1,A1,U2,A2]
Request Y: reads [U1,A1] -> builds [U1,A1,U3,A3]

X writes new snapshot.
Y writes snapshot computed from old state.
=> U2/A2 can be lost from the repository.
~~~

This problem can still occur even when X and Y use **two different `ChatClient`s**, if they share a `ChatMemoryRepository` and conversation ID.

Remedies depending on requirements:

- Serialize per conversation ID (requires cross-instance coordination when distributed).
- Versioning or optimistic locking in an appropriate storage layer.
- Append-only canonical history storage with windowing applied at read time.
- Idempotency keys for retried turns.
- Monitor update conflicts and prevent two clients from independently changing eviction policies over the same snapshot.

## 13. Testing Memory Isolation Without Calling an LLM

Before testing model answers, prove that memory policies operate independently. This removes model non-determinism from test outcomes.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class MultipleMemoryPoliciesTest {

    @Test
    void twoMemoryInstancesDoNotShareMessages() {
        ChatMemory quickMemory =
                MessageWindowChatMemory.builder()
                        .chatMemoryRepository(
                                new InMemoryChatMemoryRepository())
                        .maxMessages(6)
                        .build();

        ChatMemory deepMemory =
                MessageWindowChatMemory.builder()
                        .chatMemoryRepository(
                                new InMemoryChatMemoryRepository())
                        .maxMessages(24)
                        .build();

        String id = "student-42";

        quickMemory.add(id, List.of(
                new UserMessage("I choose Java 21")
        ));

        assertEquals(1, quickMemory.get(id).size());
        assertTrue(deepMemory.get(id).isEmpty());

        deepMemory.add(id, List.of(
                new UserMessage("I want to learn Vector Store")
        ));

        assertEquals(
                "I choose Java 21",
                quickMemory.get(id).get(0).getText());

        assertEquals(
                "I want to learn Vector Store",
                deepMemory.get(id).get(0).getText());
    }
}
~~~

This is a **memory-level** test; it proves that two separate in-memory repositories do not share messages simply because they share a string ID. It does not yet prove `ChatClient` invokes the right model/Advisor. For multi-client integration, add Spring Context wiring tests, controlled mock `ChatModel`s, and routing checks.

### 13.1. Scenario Test Matrix

| Scenario | Expectation |
| --- | --- |
| QUICK asked two turns with same ID | Second turn receives recent QUICK context. |
| QUICK and DEEP isolated by repository | DEEP does not see QUICK history unless an explicit handoff exists. |
| Two ChatClients sharing one ChatMemory | Client B can continue history retained by client A. |
| Same store with namespaced IDs | Two modes/tenants never mix accidentally. |
| Switching models mid shared conversation | Does not duplicate Memory Advisors or invent unintended keys. |
| Exceeding small window | Old messages evicted per policy; not mistaken for a model bug. |
| Restart app using in-memory repository | Previous history is lost. |
| Restart app using persistent JDBC repository | Saved history remains readable with the same ID. |
| Two concurrent requests with same ID | Lost updates / out-of-order writes are detected and handled. |
| User attempts someone else's conversation ID | Backend rejects before Advisor queries storage. |

## 14. Common Mistakes

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Spring throws `NoUniqueBeanDefinitionException` for `ChatClient` | Multiple `ChatClient` beans exist and injection site is ambiguous. | Use `@Qualifier` or mark one genuine default bean as `@Primary`. |
| `ChatClient` picks the wrong `ChatMemory` | Multiple `ChatMemory` beans exist without qualifiers on injection. | Name beans and use `@Qualifier` in each `ChatClient` factory method. |
| QUICK alters DEEP configuration | Reused same mutable builder or used `mutate()` without realizing inherited defaults. | Use independent builders or inspect derived configuration completely. |
| Switching clients makes bot “forget” conversation | Memories/repositories and ID namespaces of the two clients are isolated. | Decide whether history should be shared or explicitly transferred. |
| DEEP sees only 6 messages despite 24 configured | Two `MessageWindowChatMemory` instances share repo/ID and the other client truncated the window. | Use one unified policy or separate stores/IDs. |
| Model B lacks logging/observability | Manually called `ChatClient.builder(model)`, bypassing Boot builder customizers. | Use `ChatClientBuilderConfigurer` with version-appropriate observability wiring. |
| Memory Advisor throws missing conversation ID | Request omitted `MemoryAdvisor.CONVERSATION_ID`. | Always pass an authorized ID on every request. |
| Two turns on same ID overwrite history | Same snapshot read/written concurrently. | Serialize or version writes per conversation ID. |
| History injected multiple times into prompt | Manually concatenated `ChatMemory.get` while also attaching Memory Advisor. | Choose one history-building mechanism per call path. |
| Prompt tokens spike unexpectedly | Large window, duplicate retrieval, or multiple Advisors injecting context. | Measure final prompt and enforce token/retrieval budgets. |
| User sees another tenant's data | Missing authorization on ID/Vector Store filter. | Verify backend permissions and apply tenant filters before retrieval. |
| Automatic model fallback repeats tool side effects | Retry/fallback lacks idempotency. | Design idempotent retry policies and protect tools at the business layer. |

## 15. Lab Exercise: Two Assistants for a Spring AI Learning Platform

### Requirements

Implement a Spring Boot application with two `ChatClient` beans:

1. **QUICK:** uses default model, concise answers, retains at most 6 messages.
2. **DEEP:** uses default model, explains architecture with examples, retains at most 24 messages.
3. Both modes have separate `ChatMemory` instances and separate in-memory repositories.
4. Router accepts `Mode`, question, and a **backend-verified** conversation ID.
5. Pass the ID via `MemoryAdvisor.CONVERSATION_ID` on every call.
6. Create two mock conversations and verify QUICK and DEEP do not see each other's history.
7. Try the alternative setup: let both `ChatClient`s share one `ChatMemory` with a unified window policy. Observe history continuity when switching from QUICK to DEEP.
8. Try configuring two different models via two `ChatModel` beans using `ChatClientBuilderConfigurer` and verify `@Qualifier` selects the right model.
9. Design a test sending two concurrent requests with the same ID and identify a strategy to prevent lost updates.
10. Explain how to move from RAM repositories to persistent JDBC, isolate tenant data, and cap tokens when adding a Vector Store.

### Completion Criteria

- Both `ChatClient`s have independent default configurations and are injected accurately.
- Clearly state whether models are shared or separate, and whether memory is shared or isolated.
- Same ID on **two independent repositories** never mixes data; **one shared repository** shares only intentionally.
- Understand why 6-message and 24-message policies should never write concurrently to the same snapshot.
- Router passes authorized IDs without holding user state on singleton fields.
- Account for restarts, retries, token cost, `ToolCallingAdvisor` behavior, and privacy.

## 16. Self-Check Questions

**1. Must one `ChatClient` map strictly to one `ChatModel`?**

No. Multiple `ChatClient`s can share a single `ChatModel` while having distinct default system prompts or Advisors. Conversely, multiple clients can bind to different models.

**2. Can you create two differently configured `ChatClient`s from an auto-configured `ChatClient.Builder`?**

You can inject Spring AI Boot's prototype builder at separate injection points, each receiving its own builder instance. Avoid mutating a single shared builder sequentially without controlling state.

**3. Why is `@Qualifier` needed?**

When multiple beans share the same type, `@Qualifier` specifies which dependency to inject—for example QUICK vs. DEEP `ChatClient` or 6- vs. 24-message `ChatMemory`.

**4. If two `ChatClient`s have separate memories and use the same conversation ID, do they share history?**

Not automatically if they use independent repositories. Matching string IDs do not bridge data across separate stores.

**5. Is it safe for two `ChatClient`s to share a repository and ID while using 6- and 24-message windows?**

There is a risk that the 6-message client evicts messages the 24-message client still needs. Use a single unified policy or store full history separately and build views at retrieval time.

**6. Why does the Memory Advisor need a conversation ID?**

It needs to know which conversation's history to read and write. Omitting the ID on advisors requiring this key can throw `IllegalArgumentException` at call time.

**7. Does switching from model A to model B automatically copy history?**

No. It depends on whether both `ChatClient`s share the same `ChatMemory`/repository, ID, and policy.

**8. Why not just call `ChatClient.builder(model)` for every model in Boot?**

Direct creation can bypass observability and auto-configured builder customizers. With multiple models in production apps, use `ChatClientBuilderConfigurer` per your running version's docs.

**9. Can a Vector Store completely replace sequential `ChatMemory` history?**

No. Vector Stores perform semantic retrieval; they can miss items, return stale facts, or return out-of-scope entries if filtered improperly.

**10. If memory is separated per `ChatClient`, do you still need authorization checks on the conversation ID?**

Yes. Functional separation does not equal user/tenant authorization. The backend must still verify read/write access for every conversation.

**11. Can two clients sharing a `ChatMemory` perform concurrent writes safely on their own?**

They can accept concurrent requests, yet you must handle read–modify–save race conditions causing lost updates if conversation ordering matters.

**12. What should you do when upgrading Spring AI to Session Memory?**

Keep the mindset of separating `ChatClient`s by model/policy while swapping to the corresponding memory APIs and Advisors, and plan data migration if using legacy `ChatMemory` repositories.

## 17. Conclusion

Separating multiple `ChatClient`s turns **model selection, prompt configuration, Advisors, and conversation context** into clean, explicit components in a Spring AI application. With one `ChatModel`, you can inject prototype `ChatClient.Builder` instances to build independently configured clients. With multiple `ChatModel`s, route explicitly and preserve Boot settings via `ChatClientBuilderConfigurer` when appropriate.

The hardest decision usually lies at **the memory boundary**: share to maintain continuity, or isolate to protect data and enforce different policies. Either way, the backend must verify conversation IDs and tenants, cap tokens, coordinate concurrent writes, and govern data entering Memory Advisors and Vector Stores. Having two `ChatClient`s alone guarantees neither security nor consistency without well-designed data boundaries.

### References

- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Multiple Chat Models, prototype `ChatClient.Builder`, `ChatClientBuilderConfigurer`, `mutate()`, and default Advisors.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, `ChatMemoryRepository`, conversation IDs, Memory Advisors, and message windows.
- [Spring AI Reference — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): organizing Advisor chains, semantic retrieval, and memory integration.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): API changes across versions and upgrading from `ChatMemory` to Session Memory.
