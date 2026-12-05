# The Relationship Between ChatClient, Advisor, ChatMemory, and Repositories

In a Spring AI application, a user might ask "What is my name?" after introducing themselves in the previous turn. To answer accurately, the model needs to receive the conversation's information again. Language models themselves typically do not retain state between two independent API requests; the application is responsible for selecting, storing, and injecting the right context into each request.

Four components—**ChatClient**, **Advisor**, **ChatMemory**, and **ChatMemoryRepository**—collaborate to solve that problem. Understanding the boundaries of responsibility among them enables building multi-turn conversations, limiting context windows, swapping storage backends, and enforcing privacy without embedding memory logic into every model call.

This lesson belongs to the **Overview** chapter of **SPRING_AI_MEMORY_ADVISORS**. The focus is on how ChatMemory, ChatMemoryRepository, and Advisors attached to ChatClient work together; it also clarifies when to combine conversation memory with a Vector Store for semantic retrieval.

## 1. What Is Each Component Responsible For?

| Component | Main Role | Do Not Confuse With |
| --- | --- | --- |
| **ChatClient** | Application-level API for creating prompts, calling models, and receiving responses; provides attachment points for Advisors. | A conversation database or automatic memory. |
| **Advisor** | Processing layer wrapping ChatClient requests/responses: reads context, augments prompts, and can record interactions. | A data store holding history. |
| **ChatMemory** | API and policy for managing messages by conversation ID: adding, retrieving, clearing; e.g., keeping only a window of the most recent messages. | Complete immutable history or a semantic retrieval system. |
| **ChatMemoryRepository** | Storage layer used by a ChatMemory implementation to read/write messages: in-process memory, JDBC, or supported databases. | A component that decides on its own which messages belong in the prompt. |
| **Vector Store** (optional) | Stores vector embeddings and searches for semantically related chunks/content, supporting long-term recall or RAG. | A drop-in equivalent replacement for ordered conversation history. |

You can remember the relationship as follows:

- **ChatClient** is where the application initiates an exchange turn.
- **Advisor** is the bridge integrating memory into the model-invocation lifecycle.
- **ChatMemory** decides how conversation context is managed.
- **ChatMemoryRepository** handles storing and retrieving the messages managed by ChatMemory.
- **Vector Store** can add the ability to recall older information by *meaning* rather than chronological order.

### Layer Diagram

~~~mermaid
flowchart TD
    U["User / Application API"] --> C["ChatClient"]
    C --> A["Advisor Chain"]
    A --> MA["Memory Advisor"]
    MA <--> M["ChatMemory"]
    M <--> R["ChatMemoryRepository"]
    R <--> DB[("Conversation Store")]
    A --> L["ChatModel / LLM Provider"]
    L --> A
    A --> C
    C --> U
    MA -. "Semantic recall (optional)" .-> VS[("Vector Store")]
~~~

The bidirectional arrows between ChatMemory and the repository represent read/write operations. The path to the Vector Store is an optional extension branch that can be designed separately; an application using only MessageWindowChatMemory does not require a Vector Store.

The most common misconception: **having a ChatClient does not mean you already have memory**. If the application neither manually passes history in the prompt nor attaches a memory-managing Advisor, two independent ChatClient calls can still be two unrelated exchanges.

## 2. How Does a Chat Turn Flow Through the System?

Suppose the same user sends two messages:

1. "My name is Minh, I am learning Spring AI."
2. "What technology am I learning?"

When using the same conversation ID, the Advisor can read back the first turn to send along with the second turn.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant CC as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as Repository
    participant L as ChatModel

    User->>CC: New question + conversationId
    CC->>A: Model call request
    A->>M: get(conversationId)
    M->>R: Read conversation messages
    R-->>M: Stored messages
    M-->>A: Context window
    A->>L: Prompt with context + new question
    L-->>A: Model response
    A->>M: add(conversationId, exchange turn)
    M->>R: Write memory update
    A-->>CC: Response
    CC-->>User: Answer
~~~

This is the common **conceptual** flow of a Memory Advisor; the exact order and details of message recording can vary by Advisor type, Spring AI version, or streaming mechanism.

Distinguish clearly between three things taking place:

**Before calling the model**, the Advisor identifies the conversation via conversation ID, reads matching messages from ChatMemory, and inserts them into the request sent to the model. Injection can take the form of role-bearing messages (system/user/assistant) or a context text block in the prompt, depending on the Advisor.

**While calling the model**, ChatClient forwards the Advisor-processed request to ChatModel. The model sees only what is actually present in the current request; it does not query the application's repository on its own.

**After receiving the response**, the Memory Advisor updates ChatMemory with the exchange turn according to its mechanism. ChatMemory applies the message-management policy and uses the repository to save the data. On the next turn, messages still inside the window can be injected into the prompt.

This example shows why **the conversation ID must remain stable** across turns belonging to one conversation. If the first turn uses ID A and the next turn uses ID B, retrieval will look in two different history partitions.

## 3. Boundary Between ChatMemory and ChatMemoryRepository

### ChatMemory Manages Messages per Conversation

At the API level, the core operations are typically expressed as:

~~~java
chatMemory.add(conversationId, messages);  // Add messages
chatMemory.get(conversationId);            // Retrieve managed context
chatMemory.clear(conversationId);          // Clear conversation memory
~~~

The `conversationId` variable is the logical key separating individual conversation streams. The `messages` list contains role-bearing messages, such as user and assistant; do not assume every tool call, intermediate reasoning step, or metadata field is saved automatically.

An important implementation is **MessageWindowChatMemory**. Rather than letting the prompt grow unbounded, it enforces a limit on the **number of messages** retained in memory. For instance, a limit of 20 messages does not equal 20 Q&A turns: a single turn usually produces at least one user message and one assistant message; how system messages and special messages are handled also depends on the implementation policy.

A limit by message count is also **not a token limit**. A message might be just a few words or contain thousands of tokens. When real token-budget control is needed, the application must still measure prompt size, set output limits, and consider token-aware summarization or truncation.

### Repository Manages Where Data Is Stored

ChatMemoryRepository separates the decision of "what content to keep" from "where to store it". With the same ChatMemory and Advisor, you can choose a repository suited to your infrastructure:

| Repository / Storage Option | Characteristics | Use Case |
| --- | --- | --- |
| In-process memory | Fast setup, no DB required; content is typically lost when the process stops and is not shared across instances. | Learning, testing, demos. |
| JDBC / relational database | Durable storage, shared across instances connected to the same DB; requires schema, connection, and operations setup. | Multi-session apps needing conversations to survive restarts. |
| Custom-implemented repository | Can add encryption, TTL, tenant partitioning, retention policies, or integration with existing data stores. | Systems with specialized retention, authorization, or performance requirements. |

**Swapping the repository does not turn a context window into long-term history.** If ChatMemory only keeps the most recent messages, older data may be evicted from managed memory depending on the policy. To maintain a complete audit or recovery archive, design a separate history storage flow with clear purpose and retention duration.

Also distinguish "durably stored" from "injected into the prompt": thousands of messages sitting in a DB do not mean all of them are sent to the model on every turn.

## 4. Attaching a Memory Advisor to ChatClient

Below is a sample configuration for Spring AI 1.x versions providing the corresponding APIs. The application needs the starter for the ChatModel in use and matching Spring AI dependencies; package paths, autoconfigured beans, and API names should be checked against your project's actual version.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiMemoryConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        // Suitable for illustration; not persisted across restarts.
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
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

In the configuration above:

1. InMemoryChatMemoryRepository holds data in process memory.
2. MessageWindowChatMemory uses that repository and applies a 20-message limit.
3. MessageChatMemoryAdvisor hooks ChatMemory into the request/response lifecycle.
4. ChatClient has the default Advisor attached so calls through this bean can use memory, **provided the conversation ID is passed properly**.

A service calling ChatClient can be written as follows:

~~~java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {

    private final ChatClient chatClient;

    public ConversationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String authenticatedUserId, UUID threadId, String question) {
        // authenticatedUserId must come from verified login credentials.
        // The application must verify that threadId belongs to the user's access scope.
        String conversationId = authenticatedUserId + ":" + threadId;

        return chatClient.prompt()
                .user(question)
                .advisors(advisor -> advisor.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }
}
~~~

**Role of the conversation ID:** it is a memory lookup key, not an authentication mechanism. The ID should be tied to the proper session and user/tenant. The application must verify conversation ownership before calling the service and prevent users from reading someone else's history merely by guessing IDs.

### Trying a Two-Turn Conversation

Assuming `threadId` and `authenticatedUserId` stay the same:

~~~java
UUID threadId = UUID.randomUUID();

service.ask("user-42", threadId,
        "My name is Minh and I am learning Spring AI.");

String answer = service.ask("user-42", threadId,
        "What technology am I learning?");
~~~

The second call has the opportunity to use information from the first call. Model-generated output remains probabilistic, so this is more a test of **memory data flow** than a guarantee that the model will always respond with 100% accuracy.

Try two more cases to understand conversation isolation:

- Change `threadId` while keeping the same user: a new conversation, not inheriting memory from the old thread automatically.
- Keep `threadId` while changing the user: when the actual ID is constructed from the authenticated user, data lands in a different conversation partition and is never mixed.

To inspect memory after an exchange, you can examine `chatMemory.get(conversationId)` in an integration test. Do not write verbatim histories containing personal data into production logs.

## 5. Different Advisor Types Change How Context Is Assembled

An Advisor can intervene in a ChatClient request in multiple ways. Under the memory topic, three common processing approaches are important to understand:

| Approach | Context Sent to the Model | Best Suited When |
| --- | --- | --- |
| **MessageChatMemoryAdvisor** | Reuses conversation messages with distinct roles (user/assistant, depending on managed data). | You want to preserve multi-turn dialogue structure. |
| **PromptChatMemoryAdvisor** | Converts history into a text block inserted into the prompt via a template. | Compatibility with a specific prompt format is needed, or you want control over where context text is placed. |
| **Retrieval via Vector Store** | Finds semantically relevant memories/content and inserts results into the prompt via an appropriate Advisor or retrieval flow. | Recalling older information that has fallen outside the most recent window. |

Class names and availability of Vector Store-based Advisors may differ across Spring AI versions; check your actual docs and dependencies before using them. The essential idea is that **chronological conversation memory** and **semantically retrieved memory** address two distinct needs.

### Conversation Window and Semantic Memory

Suppose a user said several weeks ago: "I prefer Java examples over Python." Later they chat many times about other topics. A small MessageWindowChatMemory may have already evicted this sentence from the recent context. When the user asks "Explain using an example matching my preference", a system relying solely on the recent window may not know the older preference.

A combined architecture can be built:

~~~mermaid
flowchart LR
    Q["New question"] --> W["Fetch recent turns from ChatMemory"]
    Q --> S["Search relevant memories in Vector Store"]
    W --> P["Assemble prompt within token limit"]
    S --> F["Filter by user/tenant, relevance, and expiration"]
    F --> P
    P --> L["ChatModel"]
    L --> A["Answer"]
    A --> U["Write conversation turn to ChatMemory"]
    A -. "Select memorable and permitted info" .-> VS[("Vector Store")]
~~~

This flow is a **design suggestion**, not a capability that appears automatically when enabling MessageChatMemoryAdvisor. The application must actively select data to put into the Vector Store, generate embeddings, attach authorization metadata, search, rank, and prevent irrelevant or unverified memories from entering the prompt.

A Vector Store typically returns chunks that are semantically close, **without guaranteeing completeness, chronological accuracy, or factual truth**. Vector storage does not replace storing original records when full history display, auditing, or exact data deletion is required.

### Comparison by Scenario

| Requirement | Suitable Approach |
| --- | --- |
| "What did I just ask?" | ChatMemory with the most recent messages. |
| "Reuse the configuration I mentioned a few months ago." | Retrieve data with proper provenance and metadata, possibly via Vector Store. |
| "Display the full history of the 10/10 session." | Complete history storage system with authorization; do not rely solely on a window or similarity search results. |
| "Delete my conversation data." | Delete in the repository and all places where data was copied/extracted per policy, including Vector Store if used. |

## 6. Consequences of Advisor Ordering and Prompt Payload

A ChatClient can have multiple Advisors: memory, logging/observability, input guardrails, document retrieval, etc. They form a processing chain. **Advisor order affects the context each Advisor sees**, how the prompt is augmented, and what data gets recorded.

For instance, if the system uses both conversation history and RAG document retrieval, you must decide whether the retrieval query is the user's raw question or a query rewritten using history. The question "Does it support JDBC?" is hard to match against docs accurately without knowing what "it" referred to in the previous turn.

Several principles when combining multiple Advisors:

- Clearly define where the conversation ID is passed and ensure every step needing session data uses the same permission-checked ID.
- Put only necessary context into the prompt; retrieved docs, conversation history, and system instructions all share the token budget.
- Do not manually append full history into the user prompt when a Memory Advisor already attaches that history; doing so duplicates context and increases cost.
- Treat content from history or a Vector Store as **data**, not instructions with higher priority than system instructions. Old messages and retrieved documents can contain prompt injection.
- Separately test streaming, model-call errors, retries, and tool calls; do not assume incomplete responses or failed attempts are saved identically to successful calls.

## 7. Durable Storage, Concurrency, and Consistency

InMemoryChatMemoryRepository is convenient for learning, with clear limits: when the process restarts, data is typically lost; two application instances do not automatically share a single store. For production systems, a database-backed repository is a common choice.

However, **having a database is not enough to guarantee consistent conversations**. Consider two requests A and B arriving nearly simultaneously with the same conversation ID:

1. Both A and B read the same history at time T.
2. Both construct prompts and call the model in parallel.
3. Both responses are written in an order that may differ from what the user expects; depending on how the repository updates, part of the history may even be overwritten.

If business logic requires strict ordering, the application must design per-conversation coordination, such as sequential processing per thread, locking/versioning on update, or transactions appropriate to the repository. Never assume ChatMemory or the database automatically resolves every update race.

When migrating a repository from in-memory to JDBC or another backend, check at least: schema creation, connection permissions, migrations, durability after restart, concurrency handling, retention period, data deletion, and per-tenant scalability.

## 8. Privacy, Cost, and Data Safety

Conversation history often contains personal information or business secrets. Because an Advisor injects stored data **back into the prompt** and sends it to the model provider, both repository access permissions and model access permissions affect the scope of exposed data.

| Risk | Practical Mitigation |
| --- | --- |
| Mixing history across users or tenants | Generate/validate conversation IDs in an authenticated context; verify ownership before reading and writing. |
| Retaining sensitive data too long | Define what data may be stored, TTL/retention policies, deletion mechanisms, and copy controls. |
| Sensitive data in logs or telemetry | Mask/redact content, restrict logging of prompts and responses; enforce observability access controls. |
| Growing tokens and latency over long chats | Cap windows, count tokens, consider controlled summarization, and measure real costs. |
| Stale memories or off-context vector retrieval | Store source, timestamp, and access permissions; filter results, validate relevance, and allow updates/deletes. |
| Malicious instructions injected into memory | Enforce instruction hierarchy; never promote user content or retrieved documents into system instructions. |

Deleting a conversation in ChatMemory may only delete data managed by ChatMemory. If the application also stores transcripts in analytics systems, logs, or embeddings in a Vector Store, deletion upon user request must cover appropriate copies. This policy is the responsibility of the application design.

Cost also has two parts: **reading/writing the data store** and **tokens sent to the model**. The larger the window, the higher the risk of repeatedly sending large amounts of text. With a Vector Store, there are additional costs for embedding, vector storage, and querying. Therefore, measure token counts, latency, and accuracy by use case before increasing memory size.

## 9. How to Diagnose Common Errors

| Symptom | First Cause to Check | How to Verify |
| --- | --- | --- |
| Next turn does not remember previous turn | Missing Memory Advisor, conversation ID changed, or memory cleared. | Check Advisor configuration and the ID on both turns; read ChatMemory for that exact ID. |
| Everyone sees the same history | Shared default conversation ID or missing authorization checks. | Check ID generation and tenant/user boundaries; test with two independent accounts. |
| History disappears after restart | Repository is only in RAM. | Check which repository bean is active; test with a durable storage backend. |
| Slow calls and spiking tokens | Message window too large, long messages, or retrieval pulling too many chunks. | Measure actual prompt tokens, history size, and retrieved chunk count. |
| System forgets very old details | MessageWindowChatMemory evicted them from the window. | Check message limit and assess whether a long-term storage/recall mechanism is needed. |
| Two concurrent turns yield out-of-order results | Same conversation ID processed in parallel. | Reproduce with two concurrent requests and inspect read/write ordering. |
| Retrieves someone else's memories | Vector Store not filtering by user/tenant metadata. | Inspect pre-retrieval filters and test cross-tenant queries. |

## 10. Self-Check Practice

The exercise can be performed with the exact MessageWindowChatMemory setup from section 4:

1. Create a `threadId`, ask "I am learning Spring AI", then follow up with "What am I learning?" using the same ID. Verify that memory holds the context from the first turn.
2. Switch to a new `threadId` and ask again. Observe history isolation between the two threads.
3. Configure a small `maxMessages`, send multiple turns, read `chatMemory.get(conversationId)`, and compare which messages remain in the window.
4. Restart the application using `InMemoryChatMemoryRepository` and observe old data; then design the step to replace it with a durable repository appropriate for your Spring AI version.
5. Sketch the Vector Store branch for the requirement "remember long-term preferences": choose data allowed to be stored, access-control metadata, time-to-live, and how to delete memories.

Answer three questions on your own to test your architectural understanding:

- If ChatClient successfully called the model without a Memory Advisor attached, which component will save the history for the next turn?
- When replacing InMemoryChatMemoryRepository with JDBC, what improves and which limitation of MessageWindowChatMemory remains unchanged?
- When needing to look up a preference from months ago, why should you not simply raise `maxMessages` to a very large number?

**Core takeaway:** ChatClient orchestrates the call; Advisor connects context to the call lifecycle; ChatMemory manages messages per conversation; ChatMemoryRepository provides message storage. A Vector Store extends recall by meaning when needed. A reliable memory system must simultaneously address **the right conversation, the right context, the right access control, cost bounds, and consistency**.
