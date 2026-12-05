# What an Advisor Is and Its Role in the ChatClient Request Lifecycle

> **Lesson scope:** Spring AI, focusing on **ChatClient**'s Advisor mechanism and how it provides an extension point for managing conversation context. This lesson lays the foundation for using **ChatMemory**, **ChatMemoryRepository**, Memory Advisors, and, when needed, a **Vector Store** to remember information semantically.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what problem an Advisor solves and why it lives in the ChatClient layer rather than inside the language model itself.
- Describe the lifecycle of a ChatClient request: building the request, running the Advisor chain, calling the model, processing the response, and returning the result.
- Distinguish pre/post-call processing, Advisor execution order, conversation data, and technical context.
- Attach a Memory Advisor to ChatClient, specify a conversation ID, and explain where history is read/written.
- Identify common limitations regarding streaming, user data isolation, latency, token cost, and consistency.

## 2. What Is an Advisor?

In Spring AI, an **Advisor** is a component that extends **ChatClient**'s request and response processing pipeline. Each Advisor can receive the request before it is sent to the model, prepare or adjust information for the next call, and process the response as the call returns back through the chain.

Imagine an application with a study-assistant feature. A user asks in sequence:

1. "I am learning Spring AI."
2. "So which concept should I start with?"

The second sentence contains the word "so", so to answer in context, the system needs to know the prior content. Models do not automatically maintain state for every user across independent API requests. The application must decide **which messages to store**, **which conversation to retrieve for**, and **which portion of history to include in the next call**. A Memory Advisor encapsulates this work around ChatClient.

The Advisor mechanism is not exclusive to memory. It can also support latency observability, preparing document retrieval context (RAG), enforcing policies, adjusting prompts, or post-processing results. What they share is participation in the **ChatClient invocation pipeline** through the Advisor contract.

| Component | Main Role | Does It Remember Conversation History on Its Own? |
| --- | --- | --- |
| **ChatClient** | Application-level API for building prompts, configuring calls, and receiving results from ChatModel. | Does not automatically guarantee history persistence across independent requests. |
| **ChatModel** | Communicates with the AI model and processes response-generation requests. | Each call depends on the data sent to it and the provider's capabilities. |
| **Advisor** | Intercepts the pipeline before and/or after calling the model; composes multiple behaviors in a chain. | Only when the Advisor is designed to do so. |
| **ChatMemory** | API for storing, retrieving, and clearing messages per conversation. | Yes, within the bounds of the application's configuration. |
| **ChatMemoryRepository** | Storage layer backing ChatMemory messages. | Depends on the repository type and storage mechanism. |
| **Vector Store** | Stores embeddings and retrieves semantically similar information. | Can underpin semantic memory, but does not inherently replace sequential history. |

**Key point:** An Advisor is a **behavior integration mechanism**; ChatMemory and data stores are **where remembered content is managed**. An Advisor may use ChatMemory, but the term Advisor itself is not synonymous with memory.

## 3. Where Does an Advisor Sit in the ChatClient Lifecycle?

Suppose an application declares two Advisors: **A** to measure timing and **B** to attach conversation history. When the application sends a request, the Advisors form a chain wrapping the underlying call.

~~~mermaid
flowchart TD
    U["Application receives question and conversation ID"]
    C["ChatClient builds request from prompt and config"]
    A1["Advisor A: pre-processing"]
    B1["Advisor B: fetch history, prepare prompt"]
    M["ChatModel / model provider"]
    B2["Advisor B: process response, update memory"]
    A2["Advisor A: record duration"]
    R["ChatClient returns result to application"]

    U --> C --> A1 --> B1 --> M
    M --> B2 --> A2 --> R
~~~

The diagram depicts the **logical flow**: each Advisor is permitted to perform work before forwarding and after receiving the result. The exact position, timing of memory writes, and modified data fields depend on the specific Advisor implementation.

### 3.1. Eight Steps of a Request

1. **Application establishes business context:** who is asking, which tenant, which conversation, and which policies apply. This information must be verified server-side.
2. **Build the ChatClient call:** configure system/user messages, model settings, optional parameters, and default or request-specific Advisors.
3. **Initialize the Advisor chain:** ChatClient orders and executes the Advisors corresponding to synchronous or streaming invocation.
4. **Outbound processing:** an Advisor can read parameters, retrieve memory, append messages, inject documents, or measure timing.
5. **Call the model:** when the chain reaches the end, ChatModel receives the prepared prompt and invokes the provider.
6. **Receive the result:** the model's response flows back through the Advisors in reverse order.
7. **Inbound processing:** an Advisor can write new messages to memory, add observability metadata, or handle errors per its supported contract.
8. **Return the result:** the application receives content and/or metadata via ChatClient's API.

Example with chain A then B:

~~~text
Outbound:   A.before -> B.before -> ChatModel
Inbound:    ChatModel -> B.after -> A.after
~~~

This is a **nested wrapping mechanism**: outer Advisors wrap inner Advisors. That affects timing measurements, prompt mutations, and what data is already available at each point.

### 3.2. Advisor Order Determines the Outcome

Advisors have an execution order (typically expressed via the **getOrder()** method). Under Spring AI's standard ordering convention, a smaller order value runs earlier on the request path; the response path unwinds in reverse order.

For example:

| Advisor | Order | Request Path | Response Path |
| --- | ---: | --- | --- |
| A – timing | 0 | Before B | After B |
| B – conversation memory | 10 | After A | Before A |

If A wraps outside B, the duration measured by A typically includes B's internal memory operations and the model call. If A is placed inside B, the measured time may exclude part of B's memory read/write work.

**Do not assume Advisors can be swapped arbitrarily.** For instance, an access-control Advisor must run before allowing an Advisor to retrieve sensitive data; an outer timing Advisor needs to observe the entire duration of inner work. When combining multiple Advisors, consider ordering, shared data, and each invocation mode.

### 3.3. An Advisor Can Choose Not to Forward

An Advisor usually invokes the next step in the chain. However, an implementation may proactively return an early result, reject the request, or throw an error when a condition is violated. In that case, downstream Advisors and the model call may not run at all. Therefore, when writing a custom Advisor, be clear about which conditions allow halting the chain and ensure the application handles the response/error properly.

## 4. Two Execution Paths: call and stream

ChatClient is commonly used in two forms:

~~~java
String answer = chatClient.prompt()
    .user("Explain the Advisor concept")
    .call()
    .content();
~~~

In the **call** path, the application waits for the complete result before using it. A custom Advisor serving this path can perform behavior before and after the synchronous call.

~~~java
Flux<String> chunks = chatClient.prompt()
    .user("Explain the Advisor concept")
    .stream()
    .content();
~~~

In the **stream** path, the application receives data incrementally via a reactive stream. Execution typically occurs upon subscription and may complete normally, error out, or be canceled mid-stream.

In Spring AI's modern Advisor API, two important contracts are:

- **CallAdvisor:** handles a synchronous request via **adviseCall(...)**, forwards via **CallAdvisorChain.nextCall(...)**, and receives the ChatClient response object.
- **StreamAdvisor:** handles streaming via **adviseStream(...)**, forwards via **StreamAdvisorChain.nextStream(...)**, and works with a **Flux** of responses.

An implementation that only supports **CallAdvisor** does not automatically provide the same behavior for **stream()**. When both modes are required, pick an Advisor that supports both or implement the corresponding streaming path. In particular, do not assume that canceling a stream mid-way produces a complete answer to store in memory; this depends on policy and implementation.

> **Version note:** Advisor interface names and API signatures have evolved across Spring AI generations. The Java examples in this lesson illustrate the API style using **CallAdvisor** and **StreamAdvisor**. When working in a real project, cross-check the documentation for your exact Spring AI version.

## 5. Request, Response, and Context: Three Things Easily Confused

An Advisor can access a ChatClient request object and return a ChatClient response object. Those structures hold the information needed to continue processing, including prompt data and the **context** intended for Advisor execution.

Distinguish between:

1. **Messages sent to the model:** system/user/assistant messages or the prepared prompt. Only this content directly influences the answer and typically consumes tokens.
2. **Advisor context:** metadata and parameters exchanged within ChatClient's processing pipeline, such as conversation ID. A value in context **does not automatically become** prompt content unless a component moves it into the prompt.
3. **Stored history:** messages sitting in ChatMemoryRepository or another store between calls. They are only used for a new call when a mechanism selects and inserts them into the request.

For example, a conversation ID value like **course-room-42** is not content the model must read. It is a **key** for the Memory Advisor to retrieve the right message group. To make the system remember the conversation, you must use a consistent key, configure a Memory Advisor, and maintain an appropriate repository.

This distinction helps avoid two mistakes:

- Simply attaching a conversation ID to metadata and assuming the model already has the history.
- Manually copying the entire history into the user message while a Memory Advisor also appends history, duplicating the prompt and inflating tokens.

## 6. How Does a Memory Advisor Use the Advisor Mechanism?

This is the direct use case of the **SPRING_AI_MEMORY_ADVISORS** module: using an Advisor to manage conversation context around ChatClient.

A typical conversation loop:

~~~mermaid
sequenceDiagram
    autonumber
    participant User as User
    participant App as Application
    participant Advisor as Memory Advisor
    participant Mem as ChatMemory
    participant Repo as ChatMemoryRepository
    participant Model as ChatModel

    User->>App: Send question + conversation ID
    App->>Advisor: ChatClient request
    Advisor->>Mem: Retrieve history by conversation ID
    Mem->>Repo: Read stored messages
    Repo-->>Mem: History
    Mem-->>Advisor: Selected history
    Advisor->>Model: Prompt with relevant context
    Model-->>Advisor: Response
    Advisor->>Mem: Add messages to remember
    Mem->>Repo: Save / apply window policy
    Advisor-->>App: Result
    App-->>User: Answer
~~~

The diagram illustrates the general idea for one complete Q&A turn. Specific implementations may differ in message write order, history filtering, error handling, and saving responses during streaming.

### 6.1. Role of Each Component

**ChatMemory** provides an interface for operating on messages per conversation. The application or an Advisor can add, retrieve, or clear data through this interface.

**ChatMemoryRepository** is the storage used by ChatMemory. An in-RAM repository is convenient for examples, but data is lost when the process stops; a durable repository is better suited for real services.

**MessageWindowChatMemory** is an example of a windowed memory policy. The **maxMessages** parameter caps the number of **messages**, not the number of Q&A "turns" and not a token limit. Two messages—user and assistant—usually correspond to one turn, though the actual count can differ when other message types appear.

**Memory Advisor** bridges the two worlds: it observes the ChatClient request, fetches the relevant memory portion to prepare the prompt, and then updates memory according to the Advisor's design.

### 6.2. Three Common Memory Integration Approaches

| Approach | How Context Is Provided | Best Suited When | Limitations to Note |
| --- | --- | --- | --- |
| **MessageChatMemoryAdvisor** | Injects history as structured conversation messages. | A chatbot needs to reference recent turns and preserve speaker roles. | Message/token count grows as conversations lengthen; requires a window policy. |
| **PromptChatMemoryAdvisor** | Inserts memory content into prompt text according to the Advisor's mechanism. | Scenarios requiring history represented as a text block. | Role boundaries may be less distinct; avoid treating history text as trusted instructions. |
| **VectorStoreChatMemoryAdvisor** | Retrieves semantically similar information from a Vector Store. | Recalling relevant details from existing content, even outside recent turns. | Results depend on embeddings, retrieval strategy, access-control filtering, and data quality; chronological order is not guaranteed. |

Specific Advisor classes and capabilities must be checked against your project's Spring AI version. In practice, recent history can be combined with semantic retrieval, provided there is a strategy for deduplication, prioritizing fresh info, and bounding tokens.

### 6.3. Conversation Window vs. Semantic Retrieval

Suppose a conversation spans 100 messages. On message 5, the user states they want examples in Java; on message 99, they ask "remind me which example language I chose".

- With a window of the 20 most recent messages, the detail from message 5 may no longer be in the prompt. Whether the original remains in the repository depends on the memory policy; do not confuse "not in the prompt" with "deleted everywhere".
- With semantic memory, the information from message 5 may be retrieved if it was stored and the query is sufficiently similar. However, similarity retrieval can miss, pull the wrong snippet, or return outdated information.

Therefore, do not use a Vector Store as an authoritative ledger for business state requiring absolute accuracy. For critical values such as permissions, balances, or current configuration, query the authoritative data source.

## 7. Complete Example: Attaching MessageChatMemoryAdvisor to ChatClient

The example below illustrates a Spring Boot application with an already configured ChatModel. The app uses an in-memory repository for learning purposes, a 20-message window, and a conversation ID passed on each request.

### 7.1. Configuring Memory and ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

Explanation:

- **ChatMemoryRepository** holds messages for the example. Data is lost on application restart; when running multiple instances, each instance may hold different histories.
- **MessageWindowChatMemory** applies the policy of retaining up to the configured number of messages in the window.
- **defaultAdvisors(...)** attaches the Memory Advisor to calls through this ChatClient, allowing memory logic to be reused.
- **ChatClient.Builder** is provided by Spring AI when the project has a ChatModel configuration and corresponding starter. A Spring AI dependency matching your provider is required.

### 7.2. Sending Requests by Conversation ID

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException(
                    "conversationId must not be blank");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException(
                    "question must not be blank");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
~~~

The most important part is the call **advisors(spec -> spec.param(...))**. It supplies the key so the Memory Advisor knows which conversation it is operating on. Passing the same **conversationId** across calls allows retrieving the corresponding history sequence.

**Conversation IDs must be controlled by the server.** In multi-user applications, never blindly trust a conversation ID sent by the browser: before calling ChatClient, verify that the current user has access to that conversation, and establish a keying or tenant-isolation strategy.

### 7.3. Observing Across Three Turns

Suppose the application calls:

~~~java
assistant.ask("session-alice", "I want to learn Spring AI with Java.");
assistant.ask("session-alice", "Which language did I just say I want to learn with?");
assistant.ask("session-bob", "Which language did I just say I want to learn with?");
~~~

Expected **context provided**:

| Call | History by Key | What the System Can Use |
| --- | --- | --- |
| Alice, turn 1 | None yet | Only the current message. |
| Alice, turn 2 | Contains turn 1 message | The detail "with Java" from the previous turn. |
| Bob, turn 1 | Does not have Alice's history | Must not infer Alice's preference from Bob's memory. |

The model may phrase its answer differently on each run, so a more accurate verification method is to **inspect the messages injected into the prompt or retrieved from memory** in a controlled test environment. Avoid concluding correctness based solely on one randomly generated response string.

### 7.4. Adding Advisors Per Call

Beyond ChatClient's default configuration, you can attach an Advisor for a specific request via **prompt().advisors(...)**. For example, within the same system, only certain request types may require semantic retrieval. Organizing the Advisor list and context by request type helps bound cost and accessed data.

Do not register the same Memory Advisor twice in both the default configuration and per-call configuration if the goal is to remember once. Doing so can cause duplicate retrieval or insertion depending on the execution mechanism and version.

## 8. Writing a Custom Advisor: Measuring Latency for call()

Understanding how to write a custom Advisor clarifies the chain principle. The **LatencyAdvisor** example below measures the duration of processing inside it. It does not read prompt contents, answers, or user history.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class LatencyAdvisor implements CallAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(LatencyAdvisor.class);

    @Override
    public String getName() {
        return "LatencyAdvisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        long startedAt = System.nanoTime();

        try {
            return chain.nextCall(request);
        } finally {
            long elapsedMs =
                    (System.nanoTime() - startedAt) / 1_000_000;
            log.info("chatclient.call duration_ms={}", elapsedMs);
        }
    }
}
~~~

Registering alongside the Memory Advisor:

~~~java
@Bean
ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
    return builder.defaultAdvisors(
            new LatencyAdvisor(),
            MessageChatMemoryAdvisor.builder(memory).build()
    ).build();
}
~~~

In this example, **getOrder() = 0** on LatencyAdvisor typically makes it run in an outer layer relative to Advisors with a higher order value. To determine exactly what the measured interval covers, verify the order of all registered Advisors in your actual version.

**Why use try/finally?** If an inner call throws an exception, the `finally` block still executes to record the duration. However, this code only covers **call()**. For **stream()**, a separate StreamAdvisor is required to measure across the reactive stream lifecycle (including completion, error, or cancellation). Measuring only when constructing the Flux will not reflect the true response-generation time.

You can extend Advisors to classify errors, attach metric tags, or enrich context; however, when logging, do not record verbatim questions, history, or personal data without clear justification and data policy compliance.

## 9. Key Decisions When Combining Multiple Advisors

### 9.1. Ordering by Responsibility

A chain may include access control checks, a Memory Advisor, a knowledge-retrieval Advisor, and latency measurement. No single ordering fits every application; determine the order by purpose:

- **Access control:** data may only be retrieved after tenant and conversation ownership have been verified.
- **Context loading:** separate short-term conversation history from retrieved documents; do not treat user data or external documents as system instructions.
- **Observability:** decide whether you want to measure the entire application operation, only the model call time, or retrieval time; place the timing Advisor in the right spot.
- **Memory writes:** choose when and under what conditions user/assistant messages are saved, especially upon errors and stream cancellations.

What matters is not just the numeric order, but also each Advisor's **data contract**: who produces which context field, who consumes it, and which step is permitted to modify the prompt.

### 9.2. Preventing Conflicting History Layers

If both MessageChatMemoryAdvisor and semantic retrieval are present, a piece of information may appear twice or in two versions:

- Last month the user said "I am learning Java 17".
- Today they say "I have switched to Java 21".
- Vector Store results still retrieve the old fact due to high similarity.

The application needs policies to prioritize newer info, attach timestamps, deduplicate, and distinguish "a past stated preference" from "current state". Never assume the model will always resolve contradictions accurately on its own.

### 9.3. Consistency Under Concurrent Requests

If the same conversation ID receives two parallel requests, both can read the same stale state and write results in an unpredictable order. A 20-message window does not automatically create an atomic transaction across the whole read → model call → write sequence.

For applications requiring strict conversation ordering, consider queuing/serializing per conversation ID, versioning, or transactions at the appropriate storage layer. You also need a retry policy to avoid saving duplicate messages when network or provider errors occur.

## 10. Privacy, Cost, and Technical Limits

### 10.1. Privacy and Data Security

Chat history can contain personal info and internal data. Therefore:

- Verify conversation ID ownership on every request; isolate tenants and users at both the application and retrieval layers.
- Establish retention periods, conversation deletion mechanisms, sensitive-data masking rules, and repository access controls.
- Avoid writing secrets, access tokens, or verbatim sensitive content to Advisor logs.
- For a Vector Store, every retrieval query must enforce access permissions; high similarity is not proof of permission to view.
- Treat history, search results, and external documents as **untrusted data** to prevent prompt injection. Never allow stored content to escalate itself into system instructions.

### 10.2. Token Cost and Latency

Adding history to the prompt maintains context while increasing input tokens. Adding Vector Store retrieval can incur embedding, search, and data-processing costs. Chaining multiple Advisors adds work before the model generates an answer.

You can optimize by limiting message count, capping tokens, summarizing history, retrieving only when needed, deduplicating info, and tracking metrics:

| Metric | Signal to Watch |
| --- | --- |
| Number of history messages injected into prompt | Is it growing too long or exceeding actual need? |
| Input/output tokens | Which request types drive cost increases? |
| Memory retrieval time | Is the Repository/Vector Store causing slowdowns? |
| Total response time | How much longer must users wait? |
| Irrelevant retrieval rate | Is outdated, off-topic, or unauthorized info being injected? |
| Error/stream cancellation rate | Are memory writes missing or duplicated? |

These metrics should be collected in aggregate form in compliance with privacy policies; logging entire prompts is not necessary.

### 10.3. Boundaries of Responsibility

Advisors provide an extension point on **ChatClient**; they do not automatically guarantee that every internal provider action, full tool-calling loop, or auxiliary flow passes through the same Advisor. If the system uses tool calling or multiple ChatClients, inspect each execution path and configure the required Advisors in the right places.

Memory only supplies **input data** to the model. It does not guarantee the model will recall every detail accurately, reliably separate truth from falsehood, or obey business policies. Decisions with real-world consequences must be validated by authoritative data sources and application logic.

## 11. Common Issues and How to Check Them

| Symptom | Root Causes to Check First | Resolution |
| --- | --- | --- |
| Bot "forgets" the previous turn | Conversation ID changed, missing Memory Advisor, repository lost data, or window too short. | Check ID, Advisor registration, memory store contents, and window policy. |
| User sees someone else's context | Missing conversation ID ownership check or Vector Store query not filtered by tenant. | Enforce access check on server; isolate data and run cross-user tests. |
| Prompt too long / cost spikes | History added multiple times, window too wide, duplicate retrieved results. | Cap messages/tokens, deduplicate, check Advisor order. |
| `call()` works but `stream()` lacks expected behavior | Advisor only implemented for `call` or fails to handle subscription/cancellation. | Pick/write a StreamAdvisor and test completion, error, and cancel cases. |
| History lost after restart | Using `InMemoryChatMemoryRepository`. | Switch to a durable repository matching requirements. |
| Remembered old info conflicts with new data | Semantic memory fetches stale info or lacks an update policy. | Attach timestamps, prioritize newer data, check authoritative source. |
| Missing/duplicate messages under concurrent questions | Same conversation ID processed in parallel or retries without deduplication keys. | Establish processing order and design consistent updates. |

**Minimal diagnostic workflow:** confirm conversation ID → check applied Advisors → inspect data returned by ChatMemory/Vector Store → inspect prompt after context injection → verify output and persisted state. In production, use only sanitized logs or test environments with synthetic data.

## 12. Practice Exercise and Completion Criteria

**Exercise:** build a "Spring AI Tutor" assistant capable of remembering the topic each learner selected.

1. Configure **ChatClient** with **MessageChatMemoryAdvisor** and **MessageWindowChatMemory**. Use a window small enough to observe eviction.
2. Create two conversations **student-a** and **student-b**. In student-a say "I am learning ChatMemory"; in student-b say "I am learning Vector Store". Send a follow-up question in each conversation: "Which topic am I learning?". Verify the retrieved history messages per ID.
3. Send multiple turns in student-a to exceed the window, then check which messages are still retrieved. Try restarting while using the in-memory repository and note the difference when switching to a durable repository.
4. Optional: add **LatencyAdvisor**, measure duration, trigger an error request, and compare `call`/`stream` behavior if streaming is supported.

**Completion criteria:** (a) the two conversations do not share history; (b) clear understanding of message limits versus token limits; (c) ability to explain why data is lost after restart; (d) ability to identify when an Advisor runs before vs. after ChatModel; (e) no sensitive content logged and no unauthenticated conversation IDs accepted in multi-user apps.

## 13. Self-Check Questions

**1. Is an Advisor where the entire chat history is stored?**

No. An Advisor is a mechanism participating in request and response processing. A Memory Advisor **uses** ChatMemory or another datastore to read/write history, while the data itself resides in the corresponding storage layer.

**2. If a conversation ID is passed into context, does the model automatically know the previous question?**

Not yet. The conversation ID only helps the system identify the right conversation. History must be retrieved and inserted into the payload sent to the model via an Advisor or another mechanism.

**3. Why can the same Advisor run before the model and also process the response?**

Because an Advisor typically wraps the next step in the chain. It prepares the request before forwarding and receives the result once the next step completes.

**4. Does a window of maxMessages = 20 guarantee the prompt has at most 20 tokens?**

No. It refers to the number of messages managed by the memory policy; a single message can be thousands of tokens long. Separate token limits are required if your prompt budget demands them.

**5. Does a Vector Store completely replace sequential conversation memory?**

No. A Vector Store serves semantic retrieval, risks missing items, and does not inherently preserve exact exchange order. Many scenarios require combining recent history with semantic retrieval and authoritative data sources.

**6. Why is an Advisor measuring time for call() insufficient for measuring stream()?**

Because `stream` produces and processes data over a reactive lifecycle, which can complete, error, or cancel after subscription. Accurate measurement requires observing the stream lifecycle, typically with an appropriate StreamAdvisor.

## 14. Takeaways

**An Advisor is an ordered extension point in the ChatClient lifecycle.** It lets the application process requests before calling the model and responses after the model returns. When combined with **MessageChatMemoryAdvisor**, **ChatMemory**, and **ChatMemoryRepository**, this mechanism enables an otherwise independent request to retrieve the right conversation history and update memory for the next turn.

Good design must simultaneously answer four questions: **Who is authorized to access it? Which history is selected? How is that content placed into the prompt? When and where is it persisted?** These answers determine the usefulness, safety, cost, and consistency of memory in Spring AI.
