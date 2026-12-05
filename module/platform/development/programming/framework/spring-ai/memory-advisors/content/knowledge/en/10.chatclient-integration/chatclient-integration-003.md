# Passing Parameters with param and params Per Call

A Spring AI application often uses **one `ChatClient`** to serve multiple users and multiple conversations. However, each call needs to carry its own information: a conversation ID so `ChatMemory` retrieves the right history, user/tenant scope, or parameters used by a custom Advisor. The **param** and **params** mechanisms in `ChatClient`'s Advisor configuration supply those values **per call**.

This lesson belongs to the **ChatClient Integration** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The focus is on connecting `ChatClient` with a Memory Advisor, `ChatMemory`, and `ChatMemoryRepository`, passing properly scoped parameters, controlling the context window, coordinating Vector Store retrieval, and avoiding privacy, cost, or consistency bugs.

After this lesson, you will be able to distinguish **registering an Advisor** from **passing runtime data to an Advisor**, choose between `param` and `params`, write a service for multiple concurrent conversations, and verify that a request only uses its own parameters.

## 1. Why Must Parameters Be Attached to Each Call?

Suppose an application has two conversations:

~~~text
User A, thread-1:
  Turn 1: I want a Java example.
  Turn 2: Which language did I just choose?

User B, thread-2:
  Turn 1: I want a Kotlin example.
  Turn 2: Which language did I just choose?
~~~

A shared `ChatClient` can handle both, but memory must distinguish `thread-1` from `thread-2`. If the Advisor retrieves history using the same default conversation ID, A could see B's information; if every turn generates a new ID, the user is no longer remembered across turns.

What is required is **a conversation parameter that stays consistent within the same thread and differs across threads that must be isolated**. This parameter is passed **on each request**:

~~~java
String answer = chatClient.prompt()
        .user("Which language did I just choose?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

In the example above, `ChatClient` is not where full history is stored. The Memory Advisor uses `conversationId` to interact with `ChatMemory`; `ChatMemory` uses the underlying repository to store or retrieve Messages.

## 2. Distinguishing Advisor Registration and Passing Runtime Parameters

These are two distinct tasks that are frequently confused:

| Task | Where Configured? | Lifecycle | Example |
| --- | --- | --- | --- |
| **Registering an Advisor** | When creating `ChatClient` or on a specific call | Determines which Advisors participate in processing | Attaching `MessageChatMemoryAdvisor` with `ChatMemory` |
| **Passing parameters to an Advisor** | Inside `AdvisorSpec` of a `ChatClient` call | Values scoped to the currently executing request | Passing the current thread's conversation ID |
| **Choosing a storage backend** | When initializing `ChatMemory` and repository | Follows application/bean configuration | Using an in-memory or JDBC repository |
| **Choosing Prompt data** | System/User message, template, or Advisor | Assembled for each call | The current question along with relevant history |

Configuration model:

~~~mermaid
flowchart TD
    CONFIG["Application initialization"] --> CLIENT["Shared ChatClient"]
    CONFIG --> MEM["ChatMemory"]
    MEM <--> REPO[("ChatMemoryRepository")]
    CLIENT --> AD["Registered Memory Advisor"]
    AD <--> MEM
    A["Request A: conversationId A"] --> CLIENT
    B["Request B: conversationId B"] --> CLIENT
    CLIENT --> MODEL["ChatModel"]
    MODEL --> RESULT["Response for each request"]
~~~

This diagram only illustrates the architecture. Data isolation comes from the Advisor receiving the right ID along with authorization checks and proper memory configuration; **you cannot rely solely on `ChatClient` being a shared bean for automatic isolation**.

### Registering Once with defaultAdvisors

For Spring AI 1.x APIs supporting this configuration pattern:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

The Memory Advisor is registered when creating `ChatClient`. However, **you cannot know every user's conversation ID at bean initialization time**. Each subsequent call must supply its own ID; that is the job of `param` or `params`.

To use this example in a real application, you need a suitable `ChatModel` and `ChatMemoryRepository`. Exact API paths and dependencies may differ across Spring AI versions; use a consistent dependency set matching your project version and check that version's documentation.

## 3. param: Passing a Single Name–Value Pair

In this syntax:

~~~java
.advisors(spec -> spec.param(key, value))
~~~

**key** is the parameter name recognized by the Advisor; **value** is the value to provide for the current call.

For the Memory Advisor, the key constant is **ChatMemory.CONVERSATION_ID**:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "user-42:thread-7";

String response = chatClient.prompt()
        .user("Explain ChatMemory.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Meaning of each part:

1. **chatClient.prompt()** initiates a new request.
2. **user(...)** supplies the current question text.
3. **advisors(spec -> ...)** declares parameters for the Advisors participating in this call.
4. **param(ChatMemory.CONVERSATION_ID, conversationId)** supplies the ID so the Memory Advisor identifies the history.
5. **call().content()** calls the model and extracts the response text, if the model returns suitable content.

Keep in mind: passing `param` **does not automatically create a Memory Advisor**. If `ChatClient` does not have an Advisor attached that reads this key—or the application does not handle it—supplying the key may not produce memory as expected.

### One Conversation Across Two Turns

~~~java
String conversationId = "user-42:thread-7";

String first = chatClient.prompt()
        .user("I am learning Spring AI.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Which technology am I learning?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
~~~

Because the ID is identical, the Memory Advisor can read the Messages written on the first turn when handling the second turn, provided the data remains under `ChatMemory`'s retention policy. Model outputs remain probabilistic; to verify the mechanism, inspect `ChatMemory.get(conversationId)` rather than only expecting the model to give an exact canned answer.

### Each Call Should Have Its Own ID for Different Threads

~~~java
String answerA = chatClient.prompt()
        .user("I prefer Java examples.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, "user-42:thread-A"))
        .call()
        .content();

String answerB = chatClient.prompt()
        .user("I prefer Kotlin examples.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, "user-42:thread-B"))
        .call()
        .content();
~~~

Both requests use the same `ChatClient` bean but carry different parameters. The model does not automatically infer ownership; the application must ensure the caller actually has permission for the selected thread.

## 4. params: Passing Multiple Parameters in a Map

When a call needs to provide multiple parameters to Advisors, you can use **params** on `AdvisorSpec`, in Spring AI versions supporting this API:

~~~java
import java.util.Map;

Map<String, Object> advisorParams = Map.of(
        ChatMemory.CONVERSATION_ID, conversationId,
        "app.request.traceMode", "metadata-only"
);

String answer = chatClient.prompt()
        .user("Let's continue the lesson.")
        .advisors(spec -> spec.params(advisorParams))
        .call()
        .content();
~~~

This example illustrates two keys:

- **ChatMemory.CONVERSATION_ID** is a key belonging to the Memory Advisor's contract.
- **app.request.traceMode** is **an application-defined custom key**, meaningful only if the application implements an Advisor or handler that reads it. It is **not** a built-in Spring AI logging parameter.

Using `params` makes sense when multiple runtime settings must be passed together or when building a Map from a validated request object.

### Comparing param and params

| Criterion | param | params |
| --- | --- | --- |
| Number of entries | One name–value pair per method call | Multiple pairs in a single Map |
| Syntax | `param(key, value)` | `params(Map<String, Object>)` |
| Typical scenario | Passing only conversation ID | Passing conversation ID plus several keys for other Advisors |
| Meaning | Supplies keyed data for an Advisor | Supplies a keyed dataset for Advisors |
| Limitation | Does not replace Advisor registration | Grants no access and has no effect if a key is unrecognized by any Advisor |

A Map can hold multiple value types; however, not every Advisor accepts every type. Follow **the key and data-type contract** of the Advisor in use. For instance, `conversationId` must be a value usable by the Memory Advisor and `ChatMemory` according to your running version's API.

### Should You Use param or params?

If you only have `conversationId`, **param** keeps code concise, expresses intent clearly, and avoids key typos. When supplying multiple well-defined runtime parameters, **params** gathers them in one place, working well with input validation and an immutable Map.

Avoid stuffing arbitrary keys into a Map and assuming Spring AI will understand or automatically apply them. **The Map is only a transport mechanism; each Advisor decides which parameters it consumes and how.**

## 5. Advisor Parameters Are Not Prompt Template Variables

Spring AI also provides methods for substituting variables in `SystemMessage` or `UserMessage` template text. Those APIs can also be named **param**, making it easy to confuse them with Advisor parameters.

Example of an **Advisor parameter**:

~~~java
chatClient.prompt()
        .user("What did I just say?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

The conversation ID key is supplied so the Memory Advisor finds the right history. It **is not automatically rendered as text inside the user question**.

Example of a **template variable in UserMessage**:

~~~java
String answer = chatClient.prompt()
        .user(userSpec -> userSpec
                .text("Explain {concept} in English.")
                .param("concept", "ChatMemoryRepository"))
        .call()
        .content();
~~~

Here **concept** is a variable name inside the template text, replaced by `ChatMemoryRepository` when constructing the prompt. It does not select a conversation ID and does not route `ChatMemory`.

| Configuration Site | Who Consumes It? | Effect |
| --- | --- | --- |
| `advisors(spec -> spec.param(...))` | Advisor recognizing the key | Operational data for Advisors during the call |
| `advisors(spec -> spec.params(...))` | Advisors recognizing the respective keys | Runtime parameter set for Advisors |
| `user(spec -> spec.param(...))` | Template engine for `UserMessage` content | Substitutes values into user prompt text |
| `system(spec -> spec.param(...))` | Template engine for `SystemMessage` content | Substitutes values into system prompt text |

Similarly, **model options** such as temperature or token limits belong to model call configuration, and are not Advisor parameters by default. Use the appropriate model options API unless a custom Advisor is explicitly designed to translate its parameters into model options.

## 6. Processing Flow from param to ChatMemory

The diagram below illustrates a call with a Memory Advisor:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant App as Application Service
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as ChatModel

    U->>App: Follow-up question in thread-X
    App->>App: Authenticate and authorize thread-X
    App->>C: prompt + params(conversationId=thread-X)
    C->>A: Request with Advisor parameters
    A->>M: get(thread-X)
    M->>R: Read Messages for thread-X
    R-->>M: Managed Messages
    M-->>A: Conversation context
    A->>L: Prompt containing question and context
    L-->>A: Response
    A->>M: add(thread-X, messages to save)
    M->>R: Write memory
    A-->>C: Response
    C-->>App: Result
    App-->>U: Answer
~~~

This is a **conceptual model**, not a guarantee of the exact order of every internal operation. Depending on the Advisor type, streaming calls, or errors, the timing of writing `UserMessage` and `AssistantMessage` can differ. The key takeaway is that **param is read within the request context** to identify the proper memory to use.

### Parameters Only Work When Matching the Contract

If the application passes:

~~~java
.advisors(spec -> spec.param("conversation", conversationId))
~~~

while the Memory Advisor looks for `ChatMemory.CONVERSATION_ID`, the two keys do not match. Some implementations may fall back to a default or throw an error depending on how the Advisor was designed. Never assume Spring AI automatically matches similarly named keys.

Using **constants exposed by the public API** reduces typos. For custom Advisors, define key name constants directly on the Advisor and write tests verifying value types.

## 7. Building a Service for Multiple Conversations Safely

A service should determine the conversation ID based on the authenticated identity and the thread the user is authorized to access. In the following example, **ThreadAccessService** is an application business component you implement yourself.

~~~java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationChatService {

    private final ChatClient chatClient;
    private final ThreadAccessService threadAccess;

    public ConversationChatService(
            ChatClient chatClient, ThreadAccessService threadAccess) {
        this.chatClient = chatClient;
        this.threadAccess = threadAccess;
    }

    public String ask(
            String authenticatedUserId,
            UUID threadId,
            String question) {

        // Verify the user actually has read/write permission for the thread.
        threadAccess.assertCanUse(authenticatedUserId, threadId);

        String conversationId =
                authenticatedUserId + ":" + threadId;

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId))
                .call()
                .content();
    }
}
~~~

In multi-tenant systems, include **tenant** in the identifier rules if thread IDs are not globally unique, and enforce ownership/sharing permissions per tenant. The string format in the example only clarifies parameter passing; it does not replace your application's authorization model or identifier policy.

**Never pass a conversation ID directly from unvalidated client input.** One user could guess another user's ID, so IDs must never be treated as security tokens.

### Using params in a Service

If a custom Advisor consumes a second parameter, you can build a Map for each call:

~~~java
import java.util.Map;

String conversationId = authenticatedUserId + ":" + threadId;

Map<String, Object> runtimeParams = Map.of(
        ChatMemory.CONVERSATION_ID, conversationId,
        "app.response.format", "concise"
);

String answer = chatClient.prompt()
        .user(question)
        .advisors(spec -> spec.params(runtimeParams))
        .call()
        .content();
~~~

**app.response.format** in this example is an application-defined key. For it to affect the response, an Advisor must be installed to read and apply this value. Without such an Advisor, do not expect the Map to change how the model answers.

If you only want the model to respond concisely without a custom Advisor, express that instruction in the system/user prompt or model configuration according to application policy.

## 8. Per-Call Scope vs. Shared Mutable State

A `ChatClient` can be registered as a shared bean serving many requests. When calling:

~~~java
chatClient.prompt()
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .user(question)
        .call()
        .content();
~~~

you are configuring data for **the request created by `prompt()`**. This differs from putting `conversationId` in a global field that another request could overwrite.

Example of a **dangerous design**:

~~~java
@Service
class UnsafeConversationService {

    private String currentConversationId;

    public String ask(ChatClient client, String id, String question) {
        currentConversationId = id;

        return client.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        currentConversationId))
                .call()
                .content();
    }
}
~~~

When two threads call `ask` concurrently, one thread can overwrite `currentConversationId` before the other finishes building its request. As a result, `ChatMemory` gets routed to the wrong thread.

**Correct approach:** keep `conversationId` in a local variable per call; never write it into a shared mutable field on a singleton service.

~~~java
public String ask(ChatClient client, String id, String question) {
    final String conversationId = id;

    return client.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                    ChatMemory.CONVERSATION_ID,
                    conversationId))
            .call()
            .content();
}
~~~

If using a Map for `params`, construct **a fresh, immutable Map** per request. Never share a single `HashMap` where concurrent requests repeatedly overwrite the conversation ID key.

Also distinguish two separate issues:

- **Parameter isolation across requests**: each call carries the right `conversationId`.
- **Ordering across requests in the same conversation**: even with the right ID, two concurrent calls can read the same initial history and write responses in a different completion order.

`param`/`params` solve **passing runtime values**; they do not automatically provide transactions, locking, or request serialization.

## 9. Parameters and Advisor Chain Ordering

Advisors in `ChatClient` are organized into a chain; the processing order on requests and responses affects what data each Advisor sees. When adding a retrieval Advisor or a data-protection Advisor, define clearly which Advisor uses which keys.

Example:

~~~mermaid
flowchart TD
    REQ["Request for thread-7"] --> P["Per-request Advisor params"]
    P --> MEM["Memory Advisor using conversationId"]
    P --> RET["Retrieval Advisor using defined retrieval params"]
    MEM --> H["Most recent Messages"]
    RET --> DOC["Permission-filtered Documents/Vector Store"]
    H --> PROMPT["Assemble Final Prompt"]
    DOC --> PROMPT
    PROMPT --> MODEL["ChatModel"]
    MODEL --> SAVE["Update memory and return result"]
~~~

This diagram illustrates **data dependencies**; it does not assert that Memory and Retrieval Advisors run in parallel. Actual execution order is determined by the Advisor chain, `getOrder`, and how each Advisor invokes the next step.

If you want to use history to rewrite a question before querying the Vector Store, explicitly design how the retrieval step receives history. Passing the same conversation ID to both Advisors does not guarantee they share data automatically or resolve pronouns like “it” in the question.

### Who Defines Retrieval Parameters?

Suppose a custom Advisor defines these keys:

~~~java
public final class RetrievalKeys {
    public static final String MAX_DOCUMENTS = "app.retrieval.maxDocuments";
    public static final String TENANT_ID = "app.retrieval.tenantId";

    private RetrievalKeys() {}
}
~~~

Once that Advisor is implemented to read both keys, the application can pass:

~~~java
Map<String, Object> parameters = Map.of(
        ChatMemory.CONVERSATION_ID, conversationId,
        RetrievalKeys.MAX_DOCUMENTS, 4,
        RetrievalKeys.TENANT_ID, verifiedTenantId
);

String result = chatClient.prompt()
        .user(question)
        .advisors(spec -> spec.params(parameters))
        .call()
        .content();
~~~

The two `RetrievalKeys` here are **application-defined conventions**; they do not represent mandatory or default Spring AI Vector Store keys. Moreover, passing `verifiedTenantId` only provides security if the Retrieval Advisor **actually checks and enforces filtering** before placing results into the Prompt. Never treat an arbitrary parameter as an access control mechanism on its own.

## 10. Common Pitfalls When Calling param and params

| Scenario | Problem | Handling Principle |
| --- | --- | --- |
| Passing conversation ID under an invented key name | Memory Advisor may not recognize it | Use `ChatMemory.CONVERSATION_ID` constant matching your API version |
| Passing `param` without registering a Memory Advisor | No component reads the key | Configure Memory Advisor with `ChatMemory` first |
| Treating Advisor `param` as a template variable | `UserMessage` text is not substituted as expected | Use `param` inside `user`/`system` spec for templates |
| Using a Map with keys nobody consumes | Those keys produce no expected effect | Define the Advisor contract consuming each key |
| Using the same conversation ID for all users | Risk of mixing histories | Authenticate user/tenant and isolate threads |
| Generating a new conversation ID every turn | Assistant cannot continue history | Keep a stable ID throughout a thread |
| Mutating conversation ID in a shared mutable field | Concurrent requests route to the wrong memory | Use local variables and a dedicated Map per call |
| Passing multiple values for the same key in different places | Unclear which value wins | Set each key intentionally once; avoid relying on undocumented override rules |
| Putting passwords or secret tokens in `param` | Risk of persisting into context/logs or leaking to Advisors | Avoid passing secrets; never log sensitive data |
| Assuming `params` can cap tokens | Advisors do not necessarily support such a key | Use model options or an Advisor explicitly built for token limiting |
| Assuming `param` serializes requests | Calls for the same thread can still run concurrently | Coordinate concurrency separately per conversation ID |
| Passing conversation ID to `stream` without testing | Memory behavior on stream cancellation can differ from `call` | Test the streaming path and completion states |

### Do Not Rely on Unverified Key Override Rules

If in the same call an application sets a key in `param` and sets the same key again in `params` with a different value, the outcome depends on the API version's merging mechanism and execution order. Do not design around unverified behavior.

**Simple rule:** each key has a single source of truth at the request-creation site; normalize and validate values before sending them to Advisors.

### Maps Do Not Automatically Protect Data

`Map.of` creates a structurally immutable Map in modern Java, yet values inside can still be mutable objects. Therefore, if you pass a list or object that another thread could modify, consider defensive copies/immutable objects and the Advisor's contract. Do not pass shared sensitive structures into `params` without controlling their lifecycle.

## 11. MessageWindowChatMemory, JDBC, and the Meaning of Conversation ID

Passing the right conversation ID tells the Memory Advisor **which conversation's history to fetch**. Yet what data comes back also depends on `ChatMemory` policies and the storage backend.

For example:

- **MessageWindowChatMemory** may keep only the most recent Messages up to `maxMessages`.
- **In-memory ChatMemoryRepository** stores data in process memory, usually lost on restart.
- **JDBC ChatMemoryRepository** persists data so multiple instances can read it if pointed at the same database.
- **Vector Store** can supply semantic memory beyond the recent window, but does not automatically become part of `ChatMemory` just because a conversation ID is provided.

Thus, if you pass the right ID yet the chatbot still forgets a preference from a very old turn, it is not necessarily a `param` bug. The fact may have been evicted from the window or not fetched by retrieval.

Conversely, if the application calls `ChatMemory.clear(conversationId)` while an older in-flight request still writes Messages back afterward, history can reappear after clearing. Passing the right `param` alone cannot prevent this race condition; the application needs coordination or per-conversation versioning.

### Extending with Permission-Scoped Vector Store

Long-term retrieved facts should include source, timestamp, and scope metadata; in multi-tenant setups, queries must filter by the authenticated tenant/user. A retrieval key in `params` only helps if the Advisor uses it **to actually enforce validation and filtering**.

Results from a Vector Store are ordered by semantic relevance, not guaranteed chronological Message order. Therefore, when assembling the Prompt, distinguish recent conversation history from retrieved memory/document snippets.

## 12. Testing: Proving Parameters Do Not Mix Across Calls

A test that only checks whether the LLM answers “What is my name?” may be insufficient: the model could guess right even without history, or answer wrong even when context was supplied. Meaningful testing **reads memory state and observes the parameters received by Advisors**.

### Testing Two Independent Conversations with ChatMemory

The following test does not invoke a model; it uses the same `ChatMemory` to verify isolation across different IDs:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MemoryConversationIsolationTest {

    @Test
    void separatesMessagesByConversationId() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        memory.add("user-A:thread-1", List.of(
                new UserMessage("I use Java.")
        ));
        memory.add("user-B:thread-2", List.of(
                new UserMessage("I use Kotlin.")
        ));

        assertEquals(1, memory.get("user-A:thread-1").size());
        assertEquals(1, memory.get("user-B:thread-2").size());
        assertTrue(memory.get("user-A:thread-1").get(0)
                .getText().contains("Java"));
        assertTrue(memory.get("user-B:thread-2").get(0)
                .getText().contains("Kotlin"));
    }
}
~~~

This test verifies separation inside **ChatMemory**, not yet that `ChatClient` passes `param` properly. For integration testing, use a stub `ChatModel` and real Advisor, perform two calls with two conversation IDs, and verify `ChatMemory.get` for each ID.

### Test Matrix for param and params

| Test Case | What to Verify |
| --- | --- |
| Single thread across two turns | Both calls use the same ID; new Messages appear in that thread's memory |
| Two different threads | Content does not mix when sharing `ChatClient` |
| Calling `param` with valid key | Memory Advisor receives the right value and queries the right ID |
| Calling `params` with multiple keys | Corresponding Advisors receive expected types and values |
| Passing custom key with no consuming Advisor | Do not assume the system magically changes behavior |
| Passing template `param` | Value substitutes in `UserMessage`, does not change conversation ID |
| Missing or invalid conversation ID | Application handles per explicit policy, never silently sharing memory |
| Two concurrent calls | ID is not overwritten by shared mutable state |
| User unauthorized for thread | Request rejected before Memory Advisor reads/writes |
| Passing tenant into retrieval | Vector Store applies permission checks and mandatory filter |
| After clear or exceeding window | Distinguish `param` bugs from Message retention policies |
| Stream canceled or model call fails | Do not assume complete Messages were saved |
| Retry | Does not create duplicate records or unintentionally use another ID |

### Three-User Hands-On Experiment

1. Configure `ChatClient` with `MessageChatMemoryAdvisor` and `ChatMemory`.
2. Create two distinct IDs A and B; send two Q&A turns for each ID.
3. Use `param` to pass the ID on each call, then read `ChatMemory.get(A)` and `ChatMemory.get(B)`.
4. Switch to `params` containing the conversation ID and one well-defined custom Advisor key.
5. Run two concurrent calls to confirm the service holds no global conversation ID state.
6. Attempt to have an unauthorized user access thread B; ensure the request is rejected.
7. Swap the in-memory repository for a matching JDBC repository and restart to verify each ID's data continues independently.

## 13. Cost, Privacy, and Consistency of Per-Request Parameters

**Cost:** `conversationId` lets the Advisor pick history; it does not directly cap tokens. When a thread grows long, `MessageWindowChatMemory` can cap Message count, yet individual Messages can be very long. If `params` also causes a Retrieval Advisor to pull more documents, embedding, query, and prompt costs rise as well. Measure actual tokens, Message counts, and retrieved chunk counts rather than treating Map size as cost.

**Privacy:** `conversationId` or `tenantId` inside `params` may appear in context, logs, or telemetry depending on Advisors. Never log raw contents containing sensitive information, and never use client-claimed IDs to authorize access. Repository and Vector Store permissions must be enforced at the business and data-access layers.

**Consistency:** two concurrent calls with the same `conversationId` can read the same initial history and write responses in a different completion order. `param`/`params` operations do not coordinate concurrency. If your application needs a linear conversation timeline, implement per-thread coordination or storage-level versioning and transactions.

**Parameter lifecycle:** each call must be constructed with validated values, avoiding updates to shared Maps mid-flight. If your design includes retries, streaming, or tool calls, test parameter propagation and memory writes after requests complete or are canceled.

## 14. Comprehensive Lab Exercise

Build a Q&A endpoint sharing one `ChatClient` while managing multiple threads, with a Memory Advisor and an application-controlled retrieval option.

**Part A — Passing a Single Parameter**

1. Create a `ChatClient` with a Memory Advisor and `MessageWindowChatMemory` using a small `maxMessages`.
2. Write `ask(userId, threadId, question)`, check permissions, and construct the conversation ID.
3. Pass the ID via `advisors(spec -> spec.param(...))`.
4. Send two turns on the same thread and verify data under the right ID in `ChatMemory`.

**Part B — Passing Multiple Parameters**

1. Define an application-owned key, e.g., `app.retrieval.maxDocuments`.
2. Implement a custom Advisor that genuinely reads that key and exhibits verifiable behavior.
3. Pass a Map via `advisors(spec -> spec.params(...))` containing the conversation ID and the custom key.
4. Verify the right value inside the Advisor rather than relying on random model replies.
5. Compare with a template `param` in `UserMessage` to distinguish where each is processed.

**Part C — Multi-User Verification**

1. Create two users and two threads, and send concurrent requests.
2. Ensure there is no shared mutable `currentConversationId` field on the singleton service.
3. Try having one user access another user's thread and verify the request is rejected before reading memory.
4. Clear one thread and confirm the other thread retains its data.
5. Measure token count, latency, and window size across many turns.
6. If using a Vector Store, verify tenant, source, and timestamp filtering before injecting memories into the Prompt.

### Self-Evaluation Questions

1. Why is registering `MessageChatMemoryAdvisor` once not enough to know which conversation each request belongs to?
2. How do `param` and `params` differ in syntax and how they pass data?
3. Why should the conversation ID be set using the `ChatMemory.CONVERSATION_ID` constant?
4. If you pass a custom key that no Advisor consumes, what happens?
5. How does an Advisor `param` differ from a template `param` in `UserMessage`?
6. Why must you never use a mutable `currentConversationId` field on a singleton service?
7. Why can a conversation ID never replace an authorization check?
8. When the ID is correct yet the model still forgets old facts, which layers should you inspect?
9. Why does `params` not automatically enable a Retrieval Advisor to enforce Vector Store access control?
10. Why can two requests with the same conversation ID still hit a race condition even if each request has its own parameter Map?

**Key takeaway:** **param** passes a single name–value pair, while **params** passes multiple pairs in a Map into the Advisor context of **each `ChatClient` call**. For memory to work properly, first register the Memory Advisor with `ChatMemory`/`ChatMemoryRepository`, then pass the right conversation ID for each thread and enforce authorization checks. Custom keys only take effect when an Advisor is designed to read them. Distinguish Advisor parameters from template variables and model options, guard against concurrency races across requests, and manage context limits, data provenance, and cost when integrating a Vector Store.
