# Inbound Request and Outbound Response Processing Order

When a Spring AI application uses multiple **Advisors** on the same **ChatClient**, the order of those Advisors determines the context each component sees, the final Prompt sent to the model, and what happens to the response before it reaches the user. Even a small misalignment can cause the system to retrieve documents using an unenriched question, write a different version of the answer to ChatMemory than what is shown to the user, or log information the application intended to mask.

This lesson belongs to the **Advisor Chain** chapter of **SPRING_AI_MEMORY_ADVISORS**. The focus is on **inbound request and outbound response processing order**, connected to ChatMemory, ChatMemoryRepository, windowed memory, Vector Store, authorization, cost, and consistency in conversational applications.

After this lesson, you will be able to read Advisor execution diagrams, explain why response processing runs in reverse order to request processing in an around-call chain, configure and observe an Advisor chain deliberately, and test scenarios involving streaming, tool calling, and errors.

## 1. Why Does ChatClient Need an Advisor Chain?

A seemingly simple chatbot request often involves several steps:

1. Receive a new question along with a conversation identifier.
2. Retrieve recent turns from ChatMemory.
3. Optionally rewrite the question or search for relevant documents in a Vector Store.
4. Assemble the necessary facts into the Prompt within context limits.
5. Call ChatModel to generate an answer.
6. Persist permitted history and return the result to the application.

If every ChatClient call performed all of these steps manually, business code would quickly become repetitive and hard to test. **Advisors** are the mechanism for attaching reusable processing capabilities to the ChatClient lifecycle.

An Advisor can read or transform the request, invoke the next step, read or transform the result, and coordinate with external services. Common Advisors handle memory, document retrieval, logging/observability, or custom business logic.

Key point: **an Advisor list does not automatically mean every Advisor sees the same Prompt**. Each step may process a version of the request already modified by earlier steps.

## 2. Around-Call Execution Model: Inbound and Outbound

Imagine a chain of three Advisors A, B, and C, arranged in execution order A → B → C. Each Advisor performs one action before invoking the next step and one action after receiving the result:

~~~text
Request
  └── A: pre-processing
        └── B: pre-processing
              └── C: pre-processing
                    └── ChatModel: execution
              ┌── C: post-processing
        ┌── B: post-processing
  ┌── A: post-processing
Response
~~~

This is the **around-call** model: an outer Advisor wraps the inner processing inside it. It executes like nested function calls.

~~~mermaid
sequenceDiagram
    autonumber
    participant Client as ChatClient
    participant A as Advisor A
    participant B as Advisor B
    participant C as Advisor C
    participant Model as ChatModel

    Client->>A: Request
    Note over A: A handles input
    A->>B: nextCall(requestA)
    Note over B: B handles input
    B->>C: nextCall(requestB)
    Note over C: C handles input
    C->>Model: Processed Prompt
    Model-->>C: Model response
    Note over C: C handles output
    C-->>B: responseC
    Note over B: B handles output
    B-->>A: responseB
    Note over A: A handles output
    A-->>Client: responseA
~~~

In a **successful execution where every Advisor forwards exactly once**, the observed sequence is:

~~~text
A.request
B.request
C.request
ChatModel.call
C.response
B.response
A.response
~~~

Why does the response unwind in reverse? Because A is waiting for B to return, and B is waiting for C to return. C finishes first, so it gets to process the response before B and A.

### An Easy-to-Verify Rule

With A wrapping B:

- On the **request** path, A runs its pre-step before B.
- On the **response** path, B runs its post-step before A.
- A can observe modifications B made to the response before A processes it further.
- B can observe modifications A made to the request before B is invoked.

This describes the Advisor chain under the around-next-step model. Error cases, short-circuits, or incomplete streams may not traverse the entire idealized path above.

## 3. How Are Advisors Ordered?

In Spring AI's 1.x Advisor API, **getOrder()** expresses ordering priority. Under Spring AI's standard precedence rule, **smaller order values execute first on the request path**; inner Advisors process the response first, and results unwind outward.

Illustrative example with three custom Advisors:

| Advisor | getOrder() | Request processing | Response processing |
| --- | ---: | ---: | ---: |
| A | 10 | 1st | 3rd |
| B | 20 | 2nd | 2nd |
| C | 30 | 3rd | 1st |

Ordering diagram:

~~~mermaid
flowchart LR
    R["Request"] --> A1["A (10) - before"]
    A1 --> B1["B (20) - before"]
    B1 --> C1["C (30) - before"]
    C1 --> M["ChatModel"]
    M --> C2["C (30) - after"]
    C2 --> B2["B (20) - after"]
    B2 --> A2["A (10) - after"]
    A2 --> OUT["Response"]
~~~

**Do not rely solely on position in the configuration list as a guarantee.** The framework sorts Advisors by order; built-in Advisors may carry their own order values, and the declared list does not necessarily match actual execution order. If two Advisors have the **same** order, never build business logic that assumes they always run in an implicit order. Assign distinct order values whenever sequence is a strict requirement.

Conversely, do not arbitrarily assign a new order to a built-in Advisor if your version's API does not support it. Before building a complex chain, verify the Advisor names, sorting behavior, and exact order values in **your project's Spring AI version**.

### Distinguishing Order from Responsibility

Order only states which component enters first. It does not guarantee that the component will:

- Add Messages to the Prompt in the expected format.
- Read or write ChatMemory at the exact moment business logic requires.
- Receive complete content on the streaming path.
- Enforce authorization rules if input data has not been authenticated.
- Sanitize a response before another Advisor writes it to the database.

Those behaviors depend on **each Advisor's logic** and how Advisors forward requests/responses.

## 4. Illustrative Around-Call Advisor Code

To observe both directions clearly, you can write an Advisor that records **step names** into an event list. The example uses common Spring AI 1.x API types and structure; imports, signatures, or streaming support should be checked against your specific version.

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class TraceCallAdvisor implements CallAdvisor {

    private final String name;
    private final int order;
    private final List<String> events;

    public TraceCallAdvisor(
            String name, int order, List<String> events) {
        this.name = name;
        this.order = order;
        this.events = events;
    }

    @Override
    public String getName() {
        return name;
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        events.add(name + ".request");

        ChatClientResponse response = chain.nextCall(request);

        events.add(name + ".response");
        return response;
    }
}
~~~

The **nextCall(request)** method is the point that hands execution off to the next step. When `nextCall` returns, the Advisor receives the response after it has passed through inner processing.

You can attach two instances of this Advisor to observe behavior, assuming a working `ChatModel` bean exists:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

List<String> events = new ArrayList<>();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                new TraceCallAdvisor("outer", 10, events),
                new TraceCallAdvisor("inner", 20, events)
        )
        .build();

String answer = chatClient.prompt()
        .user("Define ChatMemory.")
        .call()
        .content();

System.out.println(events);
~~~

If the call completes successfully, the expected event sequence is:

~~~text
[
  outer.request,
  inner.request,
  inner.response,
  outer.response
]
~~~

The example only logs **step names**, not Prompts or answers containing private information. The illustrative `ArrayList` fits a single sequential synchronous call; if multiple requests run concurrently, never share a single mutable list without synchronization or request-scoped isolation.

An Advisor does not have to mutate data to be useful. Marking start/end timestamps, measuring duration, counting tokens after the call completes, or validating invariants are also valid chain capabilities, provided data safety rules are respected.

## 5. Business Example: Memory Advisor and Retrieval Advisor

In **SPRING_AI_MEMORY_ADVISORS**, two roles commonly coexist in the same application:

- **Memory Advisor**: loads prior Messages from ChatMemory by conversation ID to supply context and may write new Messages back to ChatMemory.
- **Retrieval Advisor**: fetches relevant documents or memories from a Vector Store and injects matching content into the Prompt.

Suppose an earlier turn in the conversation said:

> User: "I am using ChatMemoryRepository with JDBC."

In the current turn, the user asks:

> "Does it persist data across restarts?"

If the retrieval step searches only with `"Does it persist data across restarts?"`, results may drift off-topic because it is unclear that **"it"** refers to `ChatMemoryRepository`.

### Two Arrangements to Analyze

| Conceptual arrangement | State before retrieval step | Possible impact |
| --- | --- | --- |
| Outer Memory → Inner Retrieval | Retrieval has a chance to receive a request already modified by the Memory Advisor. | Useful **if** retrieval actually uses the added context information. |
| Outer Retrieval → Inner Memory | Retrieval may execute on the raw question before memory context is added. | For pronoun-heavy or underspecified questions, retrieval easily lacks context. |

However, **reordering Advisors does not automatically rewrite the search query**. A Retrieval Advisor may still extract only the current question text even if the Prompt already contains older Messages. To handle questions with pronouns like "it", the application needs an explicit **conversation-aware query rewriting** step or a retrieval mechanism capable of utilizing history appropriately.

A conceptual flow might look like:

~~~mermaid
flowchart TD
    Q["Question: Does it persist?"] --> ID["Verify authorization and conversation ID"]
    ID --> H["Load recent Messages from ChatMemory"]
    H --> REWRITE["Rewrite: Does JDBC ChatMemoryRepository persist data?"]
    REWRITE --> RET["Search docs/memories in Vector Store"]
    RET --> FILTER["Filter tenant, source, permissions, and relevance"]
    FILTER --> PROMPT["Assemble Prompt with history and documents"]
    PROMPT --> MODEL["ChatModel"]
    MODEL --> OUTPUT["Response"]
    OUTPUT --> SAVE["Update ChatMemory per policy"]
~~~

This is a **design proposal**, not a pipeline automatically created by Spring AI merely by attaching `MessageChatMemoryAdvisor` and a retrieval Advisor. Re-reading, query rewriting, and data assembly steps must be implemented via the appropriate Advisor APIs.

### Duplicate Data Warning

If one Advisor injects ChatMemory history while application code also manually embeds similar history into `UserMessage`, the Prompt can contain duplicated content. If another Advisor also retrieves from the Vector Store all the recent turns still sitting inside the window, facts appear yet again.

This duplication increases token usage, latency, and can cause the model to over-weight repeated information. Designate **one authoritative source for each kind of context**, deduplicate during assembly, and inspect the final Prompt.

## 6. Placing Logging and Observability in the Chain

Advisor order determines **when logging sees the request and response**.

Suppose we have Advisor A for logging and Advisor B that adds history from ChatMemory:

~~~text
Case 1: Logging outside Memory

Logging.request   -> request before B augments it
Memory.request    -> fetches and adds history
ChatModel         -> generates response
Memory.response   -> may persist history
Logging.response  -> receives response after B
~~~

If Logging sits **inside** Memory in execution order, the pre-model log point observes the request already modified by Memory. This distinction matters when measuring the final Prompt size.

However, **logging verbatim Prompts and Responses is not a safe default for production observability**. ChatMemory history can contain personal data, access keys, internal documents, or sensitive retrieved snippets.

Prefer operational telemetry such as: sanitized request identifiers, Advisor name, order, Message count, context size, provider-reported token usage, latency, error status, and permission-filtered retrieval counts. If content logging is ever needed for diagnostics, enforce masking policies, access controls, retention limits, and clear purpose.

## 7. Response Processing: Who Remembers First, Who Transforms Later?

ChatModel output may need normalization, validation, or redaction before reaching the user. At the same time, a Memory Advisor may persist the response to `ChatMemoryRepository`.

Suppose there are two Advisors:

- **M**: Memory Advisor.
- **R**: Response-processing Advisor (e.g., filtering or masking data).

If M sits **inside** R, once ChatModel returns a result, M's post-processing may run before R. Depending on how M persists data, memory may store the **unmasked response before R transformed it**. Even though the user saw the redacted version, future turns might still retrieve the unmasked version from ChatMemory.

Conversely, if R sits **inside** M and R transforms the response before returning it to M, M gets to work with the transformed response—though this still depends on how M extracts content to persist.

Therefore, when you require **persisted memory to match what was displayed or to have sensitive data filtered out**, do not guess from Advisor names alone. Verify empirically:

1. Call ChatClient with synthetic test data.
2. Inspect the content returned to the user.
3. Read the saved Message via `ChatMemory.get(conversationId)`.
4. Compare both versions against your persistence policy.
5. Repeat when streams are cancelled or errors occur.

When data is governed by strict compliance rules, design the memory write checkpoint explicitly and test it directly; Advisor ordering is part of the solution, **not a standalone security guarantee**.

## 8. Memory Advisor and ChatMemoryRepository on Inbound/Outbound Paths

ChatClient does not automatically carry entire conversation histories across calls. With a Memory Advisor configured, operation typically works as follows:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as ChatModel

    U->>C: Question + conversationId
    C->>A: Inbound request
    A->>M: get(conversationId)
    M->>R: Read Messages
    R-->>M: Managed Messages
    M-->>A: Context
    A->>L: Prompt with context + new question
    L-->>A: Answer
    A->>M: add(conversationId, Messages to save)
    M->>R: Write/update memory
    A-->>C: Response
    C-->>U: Answer
~~~

The diagram shows the architectural relationship. **Exact Message persistence timing** may vary by Advisor, version, synchronous vs. streaming mode, or error state. Never assume a Memory Advisor always writes only after the user has received the complete response.

`MessageWindowChatMemory` caps Message count, while the repository determines storage backend, such as in-memory or JDBC. **Swapping the repository does not change Advisor ordering.** Whenever multiple Advisors read/write the Prompt or memory, chain order determines what context each step observes.

### Code Attaching Memory Advisor to ChatClient

Spring AI 1.x example:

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
public class MemoryAdvisorConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

This configuration assumes a suitable `ChatMemoryRepository` is provided via dependency or application bean. To add a Retrieval Advisor, create a Vector Store-compatible Advisor and explicitly define both execution order and data policies across steps.

A single call can pass the ID:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "tenant-7:user-42:thread-9";

String answer = chatClient.prompt()
        .user("Continue the example from the previous turn.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId
        ))
        .call()
        .content();
~~~

**Conversation ID is a lookup key, not an access permission.** The application must authenticate identity, authorize access to the thread, and derive the ID from trusted data before passing it to an Advisor. Any step running before the Memory Advisor must also never blindly read data using an arbitrary user-supplied ID.

## 9. Distinguishing CallAdvisor and StreamAdvisor

In Spring AI versions with the modern Advisor API, distinguish **standard call** handling from **streaming response** handling. An Advisor implementing only the call path may not behave as expected when the application switches to streaming.

| Aspect | Call Advisor | Stream Advisor |
| --- | --- | --- |
| How results arrive | A single response from a synchronous model call. | A stream of response chunks plus completion/error signals. |
| Post-processing point | After the next step returns a successful response. | Can process chunks, completion, cancellation, or errors in-stream. |
| Common pitfalls | Exceptions, retries, post-model response mutation. | Backpressure, mid-stream cancellation, partial responses, tool output, or memory persistence. |
| Required tests | Verify request and response ordering. | Verify subscription/processing order and signals when the stream is consumed. |

A streaming chain must not be oversimplified as "all Advisors finish running before the user receives the first token." In reactive processing, many actions happen **when the stream is subscribed to and consumed**, and chunks pass through the chain under their own lifecycle.

If the application needs to persist a **complete AssistantMessage**, explicitly define behavior for successful completion, mid-stream cancellation, timeouts, provider errors, or client disconnects. Never assume a synchronous post-call callback behaves identically when a stream is cancelled.

### Example of an Incomplete Response Stream

~~~text
T0: User asks a question.
T1: Stream emits "Here is how..."
T2: Stream emits "to configure..."
T3: User closes connection.
T4: Task cancelled before a complete answer exists.
~~~

If memory saves a full `AssistantMessage` while the user only saw the first two fragments, subsequent turns will rely on history that diverges from the user's actual experience. If the application discards the whole turn, it must still decide whether to retain the `UserMessage` or an error state so the conversation can continue cleanly.

This is a **conversation lifecycle** design requirement; Advisor ordering merely helps determine where to enforce that policy.

## 10. Errors, Short-Circuits, and Retries Alter Execution Paths

The inbound-request / outbound-response model applies most cleanly to the **happy path** where every Advisor forwards once. In practice, other branches occur:

| Situation | What can happen | Consequence |
| --- | --- | --- |
| Advisor rejects request | Advisor returns a result or throws without calling `nextCall`. | Inner Advisors and `ChatModel` may not execute. |
| `ChatModel` throws exception | Post-`nextCall` code in plain sequential flow may not run. | Missing response events, un-updated memory, or missing telemetry. |
| Advisor retries inner call | One request can trigger multiple `ChatModel` invocations. | Higher cost; must prevent duplicate Messages or side effects. |
| Timeout | Inner stream cancels or fails per timeout policy. | No guaranteed complete `AssistantMessage`. |
| Streaming cancelled | Only partial response traversed the chain. | Persistence policy must decide how to handle partial data. |

Example:

~~~java
events.add(name + ".request");
ChatClientResponse response = chain.nextCall(request);
events.add(name + ".response");
return response;
~~~

If `nextCall` throws an exception, the line recording the response event does not execute. To record a **completion event regardless of success or failure**, use `try/finally` or corresponding reactive signal hooks, while clearly separating success from failure so callers never mistake a failure for a valid response.

~~~java
events.add(name + ".request");
try {
    return chain.nextCall(request);
}
finally {
    events.add(name + ".finished");
}
~~~

Here `finished` only indicates the call ended, **not** that it succeeded. With Advisor-level retries, events may appear once per attempt. Therefore, measuring actual model calls and measuring application-level turns require two separate metrics.

## 11. Consistency When Writing ChatMemory in an Advisor Chain

A Memory Advisor reads and writes ChatMemory by conversation ID. When two requests for the same thread arrive concurrently, both may read the same snapshot, generate answers, and write back in a different order:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant M as ChatMemory
    participant L as ChatModel

    A->>M: get(thread-X)
    M-->>A: History at T
    B->>M: get(thread-X)
    M-->>B: History at T
    A->>L: Prompt A
    B->>L: Prompt B
    L-->>B: Response B
    B->>M: add(thread-X, turn B)
    L-->>A: Response A
    A->>M: add(thread-X, turn A)
    Note over M: Write order may differ from arrival order
~~~

**Changing Advisor order does not serialize two independent requests.** Order only governs Advisor sequence **within a single invocation**; it does not coordinate concurrent requests.

If business requirements demand a linear conversation, introduce per-thread coordination, queues, version/epoch checks, or repository-appropriate locks/transactions. When a user invokes `ChatMemory.clear` while an older request is still running, you must also prevent the stale request from writing old Messages back if the product guarantees deletion.

A durable JDBC repository supports shared access across multiple instances, yet it does not automatically preserve semantic ordering between questions and answers. Always verify actual ordering in both `ChatMemory.get` and the final Prompt.

## 12. Semantic Memory and When Facts Are Retrieved

When combining `MessageWindowChatMemory` with a Vector Store, a fact from many turns ago may have aged out of the window yet still be retrieved semantically.

For example, the user once stated: "I prefer Java examples, not Python." Many turns later, that message leaves the window. A Retrieval Advisor can resurface that preference if the application stored permitted facts in the Vector Store.

However, three issues must be addressed:

**1. Right timing:** retrieval needs enough context to know what to look up. If the question is merely `"Write it the way I prefer"`, the system must know where preferences live and how to resolve them.

**2. Right facts:** Vector Stores return high-similarity chunks, not guaranteed accuracy, recency, or completeness. Track source metadata, timestamps, scope, and superseding updates.

**3. Right permissions:** retrieval must filter by user/tenant and access rights before injecting any document or private memory into the Prompt. An Advisor running after a Memory Advisor does not automatically have permission to expose everything retrieved.

Clarify which layer handles **retrieval**, which handles **permission filtering**, which handles **Prompt assembly**, and which handles **persisting new memory**. When changing order, inspect the actual data each step consumes rather than relying only on diagrams.

## 13. Testing Advisor Ordering Deterministically

Asking an LLM `"Do you remember my name?"` does not prove Advisor ordering. The model might answer correctly by guessing or from another source. Better tests inspect **event lists** and **memory state**.

### Testing Request and Response Events

With `TraceCallAdvisor` from Section 4, the first goal is verifying:

~~~text
outer.request
inner.request
inner.response
outer.response
~~~

A JUnit assertion example for a successful call:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;

assertEquals(
        List.of(
                "outer.request",
                "inner.request",
                "inner.response",
                "outer.response"
        ),
        events
);
~~~

This is an **illustrative assertion snippet**; a full test needs a reliable stub or mock `ChatModel` alongside a compatible `ChatClient` configuration. You do not need to call an external paid model just to verify Advisor chain ordering.

### Testing Content Across Steps

If two Advisors modify the Prompt or response, use deterministic dummy data to compare:

1. Request content before Advisor A runs.
2. Content Advisor B receives after A.
3. Prompt delivered to the stub `ChatModel`.
4. Response B returns to A.
5. Final response A returns to `ChatClient`.
6. If a Memory Advisor is present, Messages stored via `ChatMemory.get`.

Never put real user data into public test assertion logs. For multi-tenant systems, add a test with two distinct users/tenants to prove data never crosses between conversation IDs.

### Recommended Test Matrix

| Scenario | Outcome to verify |
| --- | --- |
| Three Advisors with distinct orders | Request follows order; response unwinds in reverse on success. |
| Two Advisors with equal orders | Do not build logic assuming unguaranteed order; prefer explicit distinct orders. |
| Memory before retrieval | Does retrieval receive needed context? Is a query-rewriting step required? |
| Retrieval before memory | Do underspecified questions degrade search relevance? |
| Logging outside vs. inside Memory | Message count and observed payload differ as expected; no sensitive leakage. |
| Advisor short-circuits request | Inner steps and `ChatModel` do not run unexpectedly. |
| `ChatModel` throws error | Success response is not reported; telemetry and memory follow error policy. |
| Streaming cancelled | No fake complete response saved when the user only received a fragment. |
| Retry | No duplicate Message writes and accurate `ChatModel` call count. |
| Two concurrent requests on same conversation | Ordering and consistency match multi-request design. |
| Clearing memory mid-flight | Stale Messages do not reappear in violation of product guarantees. |
| Retrieval from Vector Store | Tenant/permission filters hold and facts are not elevated into system directives. |

## 14. Troubleshooting Multi-Advisor Chains

| Symptom | Cause to check | How to fix |
| --- | --- | --- |
| Retrieval Advisor misses what "it" refers to | Retrieval uses raw question without a reference-resolution step. | Add history-aware query rewriting; inspect request at retrieval step. |
| Prompt contains history twice | Manual insertion plus Memory Advisor both active. | Designate a single history-injection source per Message type. |
| Logging misses ChatMemory Messages | Logging sits outside Memory or observes before injection. | Check `getOrder()` and observation point. |
| Memory saves a different reply than UI shows | Memory persistence and response transformation execute at different points. | Test persisted content vs. returned response; clarify write policy. |
| Changed registration order, behavior unchanged | Framework sorts Advisors by `getOrder()`. | Check effective order; assign distinct values to custom Advisors. |
| Stream does not run call-path logic | Advisor only supports one mode or lifecycle differs. | Check `CallAdvisor`/`StreamAdvisor` and test stream end/cancel/error. |
| Sent once, model invoked multiple times | Retries or retrieval/query-rewriting steps also invoke a model. | Separate user turns from `ChatModel` call counts. |
| Sudden token spike | Duplicate or oversized memory, retrieval, or summary injection. | Measure final Prompt and enforce token budgets. |
| Another user's data enters Prompt | Shared conversation ID or un-filtered retrieval. | Authenticate user/tenant and verify scoping of every data source. |
| Old history reappears after clear | Stale in-flight request wrote late or another context store exists. | Enforce epoch/coordination checks and inspect transcript/Vector Store stores. |

## 15. Lab Exercise: Designing and Verifying an Advisor Chain

Assume an application with `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, and a `VectorStore` holding permitted long-term facts.

**Phase A — Understand Request/Response Ordering**

1. Create three `TraceCallAdvisor` instances with orders 10, 20, and 30.
2. Using a stub `ChatModel` returning fixed text, send a request through `ChatClient`.
3. Record the sequence of events before/after `nextCall` and compare with expectations.
4. Swap the order values of two Advisors, rerun, and explain why the response sequence reverses symmetrically.

**Phase B — Combine Memory and Retrieval**

1. Create a dedicated conversation ID for a thread and send `"I am using ChatMemoryRepository with JDBC"`.
2. Follow up with `"Does it persist data?"` using the same ID.
3. Inspect the payload arriving at the retrieval step: has the question been clarified from history yet?
4. Add a query-rewriting step if needed, and verify retrieval matches both documents and user permissions.
5. Add a long-term fact via Vector Store; compare the Prompt with recent memory alone versus memory plus retrieval. Eliminate duplicates.

**Phase C — Consistency and Security**

1. Have an Advisor transform the response using synthetic data, then compare UI output against saved `ChatMemory`.
2. Test a failed request and a mid-stream cancellation; determine which Messages are permitted to be saved.
3. Send two concurrent requests on the same thread to demonstrate that per-request ordering does not replace cross-request coordination.
4. Using two separate tenants, verify that neither Memory Advisor nor Retrieval Advisor injects unauthorized facts into the Prompt.
5. Measure token count and latency as you vary order/data sources; avoid logging raw content.

### Self-Assessment Questions

1. Why does an Advisor run its response logic after an Advisor nested inside it?
2. When A has order 10 and B has order 20, in what order do each Advisor's pre/post steps run on the happy path?
3. Why does changing argument order in `defaultAdvisors` not guarantee a change in execution order?
4. What can a Logging Advisor placed outside a Memory Advisor observe before calling the next step?
5. Why is running Memory before retrieval not enough by itself to resolve `"Does it support JDBC?"`?
6. What risk arises if a response-processing Advisor masks data after the Memory Advisor has already persisted it?
7. Why must streaming be tested separately from synchronous calls?
8. If an Advisor does not invoke `nextCall`, which steps may not execute?
9. Why cannot `getOrder()` by itself prevent two concurrent HTTP requests from scrambling conversation order?
10. How does semantic memory from a Vector Store differ from `ChatMemory` history during Prompt assembly?

**Remember:** an Advisor chain acts like concentric layers wrapping the `ChatModel` call: **requests travel from outside to inside, and responses unwind from inside to outside** on the happy path. In Spring AI, `getOrder()` defines sorting priority; each Advisor's implementation determines what data it reads, transforms, and persists. When combining Memory Advisors, `ChatMemoryRepository`, `VectorStore`, and other steps, always verify the final Prompt, post-response memory state, error and streaming paths, and access boundaries. That is how you build conversations with accurate context while keeping cost and consistency under control.
