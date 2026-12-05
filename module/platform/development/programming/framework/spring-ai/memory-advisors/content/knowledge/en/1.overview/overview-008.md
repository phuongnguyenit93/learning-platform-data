# Prerequisites and Recommended Learning Order for Components

> **Chapter:** Overview  
> **Scope:** Spring AI Memory Advisors — managing conversation context with `ChatMemory`, `ChatMemoryRepository`, `Advisor`s integrated with `ChatClient`, and the ability to retrieve relevant memories with `VectorStore`.

## 1. Goals and the Big Picture

A chat application using a language model typically sends individual requests to the model. If only the current question is sent, the model does not automatically know what the user said in earlier turns. The application must actively select which information to include in the next request. In Spring AI, conversation memory components help organize this responsibility.

After this lesson, you should be able to:

1. Identify the Java, Spring Boot, Spring AI, and LLM fundamentals required before studying memory.
2. Clearly distinguish `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `Advisor`, and `VectorStore`.
3. Explain the flow **read history → assemble context → call model → save conversation turn**.
4. Know the learning and practice order from in-process memory to durable storage, and only then adding semantic retrieval.
5. Recognize early issues around conversation isolation, context limits, cost, privacy, and consistency.

Running example: a user sends "I am learning Spring Boot" and in a later turn asks "What should I learn next?". To answer based on the stated interest, the application must pass relevant context into the second model call. Memory enables that, yet **memory does not mean the model has been retrained**.

## 2. What Should You Know Before Learning Spring AI Memory Advisors?

| Prerequisite | How Deeply Should You Understand It? | Why Is It Needed for Memory? |
| --- | --- | --- |
| **Java** | Classes, interfaces, generics, collections, lambdas, `null` and exception handling; reading builder-style code | `ChatMemory` and repositories are used through interfaces; Advisor configuration frequently uses builders and lambdas |
| **Spring Boot / IoC** | `@Configuration`, `@Bean`, constructor injection, application properties, bean lifecycle | `ChatClient`, memory, and repositories are typically wired as beans |
| **HTTP and session state** | Stateless requests, user authentication, sessions, IDs, and access authorization | Each API call must identify the right conversation; avoid pulling history across two different users |
| **Spring AI basics** | `ChatModel`, `ChatClient`, `Prompt`, `Message` types, `Advisor` | Know where Advisors intercept requests before and after calling the model |
| **LLMs and context windows** | Tokens, system/user/assistant roles, input limits, per-token costs | Long history raises cost, latency, and the risk of exceeding the context limit |
| **Data storage** | CRUD, identifier keys, persistence, basic transactions | `ChatMemoryRepository` is responsible for saving and reading messages by conversation ID |
| **Vectors and embeddings** *(learn later)* | Representing text as vectors, similarity search, top-k, and metadata | Needed when retrieving relevant memories instead of always attaching full history |

**Quick self-check:** if you can create a Spring Boot endpoint calling `ChatClient`, explain the roles of messages, and pass an ID across multiple requests, you already have enough foundation to begin with windowed memory. You do not need to know vector databases from day one.

## 3. Component Map and Responsibility Boundaries

| Component | Main Role | Do Not Mistake For |
| --- | --- | --- |
| `ChatModel` | Communicates with the AI model and performs inference from received context | Default storage for all user history |
| `ChatClient` | Application API used to build prompts, apply Advisors, and invoke `ChatModel` | An independent persistence mechanism |
| `ChatMemory` | Abstraction to add, retrieve, and clear messages by conversation ID; can apply message selection policies | A specific database |
| `ChatMemoryRepository` | Abstraction for the message storage and retrieval layer | The component deciding how much history to send to the model |
| `MessageWindowChatMemory` | `ChatMemory` implementation retaining a window of a bounded number of messages | A tool guaranteeing exact **token** limits |
| `MessageChatMemoryAdvisor` | Reads/saves memory and injects history into the conversation flow as messages | A standalone datastore |
| `PromptChatMemoryAdvisor` | Another way to integrate memory via prompt text, depending on use case and Spring AI version | Always equivalent in how message roles are handled |
| `VectorStore` / `VectorStoreChatMemoryAdvisor` | Stores and retrieves semantically relevant information to augment context | A complete, ordered, default replacement for conversation history |

Conceptual dependency diagram:

```mermaid
flowchart LR
    U["Application / user"] --> C["ChatClient"]
    C --> A["Memory Advisor"]
    A <--> M["ChatMemory"]
    M <--> R["ChatMemoryRepository"]
    C --> L["ChatModel / LLM"]
    A -. "Can extend" .-> V["VectorStore / semantic retrieval"]
```

The core pipeline: **`ChatClient` → `MessageChatMemoryAdvisor` → `ChatMemory` → `ChatMemoryRepository`**. `MessageWindowChatMemory` is one implementation of `ChatMemory`. `VectorStore` is a purposeful extension step, needed only when the problem requires remembering relevant info beyond recent turns.

### 3.1. What Happens in a Chat Turn with Memory?

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as Repository
    participant L as ChatModel

    U->>C: question + conversationId
    C->>A: Current request
    A->>M: get(conversationId)
    M->>R: Read stored messages
    R-->>M: History
    M-->>A: History per memory policy
    A->>L: Relevant history + current request
    L-->>A: Answer
    A->>M: add(conversationId, messages to save)
    M->>R: Write messages
    A-->>C: Result
    C-->>U: Answer
```

The diagram illustrates the logical flow. Details about timing, saved message types, and how Advisors coordinate with other Advisors depend on the Spring AI version and actual configuration. The core idea to grasp is **reading the right conversation before building context and updating memory after the interaction turn**.

## 4. Recommended Learning Order

Learn layer by dependency layer; each step produces an observable outcome, rather than assembling every technology at once:

| Step | Topic | What You Should Be Able to Do Yourself |
| --- | --- | --- |
| **0** | Java + Spring Boot + a working `ChatModel` | Call the model for one turn via `ChatClient` |
| **1** | `Prompt`, `Message`, roles, tokens, and context | Explain why a second question does not automatically have history |
| **2** | `ChatMemory` and `ChatMemoryRepository` | Save, read, and clear messages by ID; understand the difference between memory policy and storage location |
| **3** | `MessageWindowChatMemory` | Cap retained message count; observe older info gradually leaving the window |
| **4** | `MessageChatMemoryAdvisor` with `ChatClient` | Multi-turn chat that remembers content within the same conversation ID |
| **5** | Durable repository and conversation isolation | History survives restarts; two conversations never misread each other's data |
| **6** | `VectorStore`, embeddings, and semantic memory | Retrieve relevant older info even when it is outside the most recent window |
| **7** | Security, quality evaluation, cost, and operations | Have tests covering user isolation, data deletion, context budget, and storage errors |

### Steps 0–1: Understand the Chat App Before Adding Memory

First, create a simple request:

```java
String answer = chatClient.prompt()
    .user("Explain Dependency Injection in Spring")
    .call()
    .content();
```

Then send another request containing only "Give me an example close to what I'm studying." If the new request carries no history, this question lacks a referent. That is the problem conversation memory solves.

Distinguish clearly:

- **Message** carries content and role (e.g., system, user, assistant; some flows also have tool messages).
- **Prompt** is the actual context sent to the model; memory is only **one part** of the prompt.
- **Context window** is the model's token limit, not a message count.
- **Conversation ID** is the application key used to group turns; it must remain stable within one conversation and differ across conversations that must be isolated.

### Step 2: Learn the Abstraction Before the Database

Ask two questions: "Which messages count as current memory?" and "Where are messages stored?". `ChatMemory` addresses the access and memory-policy side; `ChatMemoryRepository` addresses the storage side.

For example, two systems can both use `MessageWindowChatMemory` with a 10-message window while one stores in RAM and the other uses a persistent repository. The history selection policy remains similar, whereas survival across application restarts differs.

Try calling `add`, `get`, and `clear` with two distinct conversation IDs. The goal of this step is to understand the data path without Advisors or embeddings yet.

### Step 3: Limit History with a Window

`MessageWindowChatMemory` helps control history length by **message count**. Depending on how the application submits turns, one interaction usually has at least one user message and one assistant message. Therefore, "10 messages" does not mean "10 Q&A turns", let alone "10,000 tokens". A single message can be very long.

When configuring a window, observe how older history is evicted, how system messages are handled according to implementation rules, and how it affects answering questions that depend on earlier data. Even with a window, you still must control total tokens from the system prompt, retrieved documents, current input, and other sources.

### Step 4: Let the Advisor Connect Memory to `ChatClient`

This is where the value of Spring AI Memory Advisors becomes clear: the application does not have to manually call `get` before every request, concatenate messages by hand, and call `add` after every response. The Advisor organizes that integration.

When you want to preserve conversation history faithfully by roles, start with `MessageChatMemoryAdvisor`. Explore `PromptChatMemoryAdvisor` only when you understand why a scenario requires rendering history inside prompt text and have verified version differences.

A request must always identify a conversation ID. If omitted, a default configuration or shared ID can prevent history from staying isolated as intended—a critical design flaw in multi-user systems.

### Step 5: Persist Durably and Manage Data Lifecycle

In-memory storage suits demos and local testing. In multi-instance environments or when recovery after restart is required, choose a `ChatMemoryRepository` with durable storage fitting your infrastructure. When switching repositories, verify schema setup, ID assignment, concurrency operations, and retention/deletion policies.

Never assume "data is in the database" is enough: verify conversation ownership before reading/deleting, provide a user-triggered deletion path, and know whether data appears in logs, traces, or backups.

### Step 6: Add Semantic Memory When Needed

A window only prioritizes what was said recently. For example, a user stated an important convention many sessions ago, and that information is no longer in the latest messages. Semantic retrieval uses embeddings and a `VectorStore` to locate relevant snippets based on the current question.

To learn this step, first master: generating embeddings, storing metadata, similarity search, top-k, relevance thresholds, and access-permission filtering. Next, examine `VectorStoreChatMemoryAdvisor` if your Spring AI version supports that API. Carefully verify **what content gets inserted into the vector store**, search scope per user/conversation, and how data is synced/deleted. Semantic retrieval augments context; it does not guarantee every result is accurate or up to date.

### Step 7: Evaluate the System as a Stateful Feature

At this stage, expand from a "name-remembering demo" into a production problem: authorization, privacy, cost, retrieval accuracy rate, consistency under concurrent requests, repository error handling, and testability. These topics must be learned before rolling out to real multi-user traffic.

## 5. Minimal End-to-End Integration Example

The following example illustrates a common Spring AI setup with `MessageWindowChatMemory` and `MessageChatMemoryAdvisor`. The project needs Spring Boot, a configured model provider, and compatible Spring AI dependencies. Package names, autoconfigured beans, and some builder APIs may change across versions; cross-check with your actual dependency version.

### 5.1. Declaring Repository, Memory, and Client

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
class ConversationConfig {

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
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
            .build();
    }
}
```

In this example, `InMemoryChatMemoryRepository` stores data only in the running process. The value `maxMessages(10)` is a limit on **message count**, not total tokens. If project autoconfiguration already provides a repository bean, choose one clear bean declaration approach to avoid duplicate beans.

### 5.2. Passing Conversation ID with Each Question

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {
    private final ChatClient chatClient;

    public ConversationService(ChatClient chatClient) {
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

Usage example:

```java
conversationService.ask("session-A", "I am learning Spring Boot.");
conversationService.ask("session-A", "What am I learning?");
conversationService.ask("session-B", "What am I learning?");
```

**Expected outcome:** `session-A`'s second turn has the chance to use information from its first turn; `session-B` must not see `session-A`'s statement "I am learning Spring Boot". LLM response text is non-deterministic, so when testing, combine verification of stored data and isolation rather than matching exact response strings.

In real applications, the example ID must be replaced by a server-issued ID bound to an authenticated owner. Never trust an arbitrary ID sent by the client without checking access permissions. When history needs to be deleted, verify permissions and call `clear(conversationId)` via `ChatMemory` or delete through the repository's appropriate mechanism.

## 6. When to Learn and Choose Which Advisor?

| Need | Suitable Starting Point | Reason |
| --- | --- | --- |
| Stateless chat, no need to recall older turns | `ChatClient` + `ChatModel` | Simple, minimal stateful data |
| Recall recent turns with message roles | `MessageChatMemoryAdvisor` + `MessageWindowChatMemory` | Baseline path, easy to verify |
| Want control over inserting memory into prompt text | Explore `PromptChatMemoryAdvisor` | Requires understanding trade-offs in prompt structure and role attribution |
| Need conversations to survive restarts | Persistent repository | Memory policy and storage location are two separate concerns |
| Need to find older events related by meaning | Combine `VectorStore` and a suitable memory retrieval mechanism | Time-based windows may have dropped the info |
| Need to answer from external docs/knowledge | RAG with an appropriate retriever/Advisor | Reference knowledge and chat history are two distinct context sources |

Do not attach multiple memory Advisors at once just because they all have "memory" in their names. Each Advisor can inject context or perform data writes; unintentional overlap can create duplicated info, inflate tokens, and complicate tracing. Define the data source, Advisor order, and each component's responsibility before combining them.

## 7. How Do Windowed Memory and Semantic Memory Differ?

Suppose a history spans 30 chat turns. A detail about a user's preference appeared on turn 2, while the current question on turn 30 brings up the related topic again.

| Criterion | Message Window | Semantic Retrieval |
| --- | --- | --- |
| Data selection | By limit and rules keeping recent messages | By semantic similarity and retrieval filters |
| Advantages | Easy to understand, convenient for preserving immediate conversational flow | Can locate relevant events deep in history |
| Limitations | Forgets older info once outside the window | Can miss or return irrelevant results; requires embeddings and indexing |
| Conversation order | Suited for sequential context | Search results often need sorting/editing before use as context |
| Privacy control | Partitioned by conversation ID in the repository | Needs partitioning/metadata filters on both write and retrieval |
| Cost | History tokens, message storage | Adds embedding, index, search, and retrieved-chunk token costs |

Example: "I like examples in Java" can be recalled from a vector store when the user asks "Explain the Strategy Pattern in a language suited for me." However, if the vector store returns another account's note, that is a severe data-isolation failure. You must filter by permission at the retrieval layer, rather than merely asking the model in the prompt to ignore out-of-scope content.

## 8. Common Pitfalls and How to Diagnose Them

| Symptom | First Cause to Check | Resolution |
| --- | --- | --- |
| Next turn forgets previous turn | Conversation ID changed, Advisor not attached, memory cleared | Trace the ID and check `defaultAdvisors` / per-request Advisor config |
| User A receives B's information | Shared/default ID used, missing permission check, vector retrieval missing filter | Assign IDs per owner and verify authorization before every operation |
| Remembers too little even after widening window | Long messages, token limit, prompt or other docs consuming space | Measure total tokens and context quality instead of only increasing `maxMessages` |
| Restart wipes history | Using an in-memory repository | Switch to a durable backend and test restarting |
| Same info appears multiple times in prompt | Multiple Advisors injecting history/memory or manual concatenation by app | Inventory context sources and pick one clean injection path |
| Semantic retrieval "misremembers" | Indexed chunk lacks provenance, poor embedding/relevance, stale data | Add metadata, filters, evaluate top-k, version/update/delete records |
| Abnormal conversation under concurrent requests | Turns of one conversation read/write overlapping | Design serialization or concurrency control per conversation |

**Note:** do not conclude memory works properly merely because the LLM's answer sounds plausible. The model can guess. Inspect the ID, messages in the repository, the sent context (after redacting sensitive data when observing), and results of controlled tests.

## 9. Four Practice Exercises in Order

### Exercise A — One User, Two Conversations

1. Create a `ChatClient` with `MessageChatMemoryAdvisor` and an in-memory repository.
2. Send two turns with ID `conversation-A`: "My name is An" and "What is my name?".
3. Ask the same question with ID `conversation-B`.
4. Read back memory for each ID to verify neither holds messages from the other conversation.

**Pass criteria:** A has its corresponding history; B contains no information from A; if the LLM response misses expectations, you can still pinpoint whether the fault lies in storage, context assembly, or inference itself.

### Exercise B — Window Limits

Set `maxMessages(6)`, send multiple turns with distinct facts, and observe which messages remain stored/used. Compare with `maxMessages(12)`. Record differences in prompt length, ability to recall older details, and inference cost if token-counting tools are available.

**Pass criteria:** able to explain why raising message count does not necessarily save tokens or preserve every important fact.

### Exercise C — Persistence and Access Control

Replace the in-RAM repository with a persistent implementation supported by Spring AI in your project. Create a conversation, restart the service, and read back the history. Simulate another user attempting to call with the same ID, and verify the server rejects them when they do not own the conversation.

**Pass criteria:** data survives restart yet stays isolated; an owner-scoped deletion mechanism and defined retention lifecycle exist.

### Exercise D — Retrieving Relevant Memories

Create a small set of conversation notes with `userId`, `conversationId`, and timestamp metadata. Index them via embeddings into a vector store, then ask a question related to an old note outside the window. Compare answers with and without retrieval, noting cases that return wrong or irrelevant results.

**Pass criteria:** only notes within the permitted scope can be retrieved; you can explain when to combine windowed memory with semantic memory and how to delete/update indexed data.

## 10. Design Rules Before Going to Production

1. **Identification:** generate dedicated conversation IDs and verify `tenantId`/`userId` on the backend. Never use one default ID across an entire multi-user system.
2. **Context limits:** establish a token budget across system prompt, history, retrieved data, current question, and tokens reserved for the answer. Message count limits are only one supporting tool.
3. **Storage policy:** define which data types are written, retention duration, update methods, and deletion operations. Do not treat every user utterance as information worth remembering long-term.
4. **Privacy:** limit sensitive data in memory, logs, and tracing; enforce read and delete permissions across both the repository and vector store.
5. **Consistency:** handle concurrent chat turns, mid-operation write failures, retries, and cases where the model answered but memory persistence failed. Test against realistic failure scenarios.
6. **Measurement:** track message counts, input/output tokens, latency, storage/embedding costs, retrieval results, and noisy-memory incidents.
7. **Compatibility:** keep Spring AI versions and starters consistent; verify class names, packages, builders, backend config, and Advisor execution order on the exact version deployed.

## 11. Self-Check Before Moving to Deep-Dive Lessons

Being able to answer the questions below indicates you are ready:

- Why does calling `ChatClient` twice consecutively not automatically equal a conversation with memory?
- How do `ChatMemory` and `ChatMemoryRepository` differ in responsibility?
- Why does `maxMessages(10)` not guarantee the prompt stays within a 10,000-token limit?
- Which manual steps does an Advisor eliminate when adding history to `ChatClient`?
- How do you ensure two users cannot cross-read history even if they guess the same conversation ID?
- In what scenarios is `VectorStore` needed, and what inaccuracies can semantic memory exhibit?
- If the model finishes answering but the repository fails to write, how does the system detect and recover?

**Order to remember:** `ChatModel/ChatClient` → `Message/Prompt` → `ChatMemory` → `ChatMemoryRepository` → `MessageWindowChatMemory` → `MessageChatMemoryAdvisor` → durable repository → semantic memory with `VectorStore` → security, cost, and consistency. After learning each layer, test it and inspect real data before moving on to the next layer.
