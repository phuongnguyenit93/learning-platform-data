# Controlling Order When Multiple Advisors Modify the Prompt

> **Chapter:** Advisor Chain  
> **Scope:** Spring AI Memory Advisors — coordinating `ChatClient` with `ChatMemory`, `ChatMemoryRepository`, Advisors injecting conversation history, Advisors retrieving from `VectorStore`, and input/output processing Advisors. Focus on **execution order**, **cascading effects on the prompt**, **persisted memory scope**, and **proving the configuration behaves properly**.

## Lesson Objectives

A chat application may need several steps before invoking the model: validating the question, loading conversation history, finding relevant documents, adding formatting instructions, and recording observability metrics. When multiple Advisors modify the prompt, the outcome depends on **which Advisor sees which version of the request**. Simply registering all Advisors does not guarantee they cooperate properly.

After this lesson, you will be able to:

1. Explain `CallAdvisor`, `StreamAdvisor`, `ChatClientRequest`, `ChatClientResponse`, and chain forwarding.
2. State the exact `getOrder()` rule: **smaller values execute earlier on the request path; reverse order on the response path**.
3. Understand why declaration order in `defaultAdvisors(...)` must not substitute for an explicit `getOrder()` policy.
4. Spot conflicts when memory, RAG, question rewriting, content guardrails, and logging read or modify the same prompt.
5. Write Advisors with explicit orders and verify sequence using observable events.
6. Structure privacy, token budgets, error handling, and consistency across a multi-Advisor pipeline.

**Running example:** a user previously stated `"I am learning Spring Boot"` and now asks `"What should I study next?"`. The application uses memory to pull the prior sentence, RAG to search the curriculum, and another Advisor to require Java examples in the answer. If RAG searches using the ambiguous question before seeing context, it may retrieve the wrong documents. If two Advisors both inject history, the prompt becomes bloated and repetitive. You need to know the exact request path rather than judging solely by the final answer.

## 1. How Does the Advisor Chain Work?

`ChatClient` builds a request containing the prompt, options, and processing context. The framework passes the request through the Advisor chain. Each Advisor can:

- Read or transform `ChatClientRequest` before calling the next component.
- Use **Advisor context** to pass processing data to other Advisors.
- Call `chain.nextCall(request)` in synchronous flows or `chain.nextStream(request)` in streaming flows.
- Inspect or transform the response when the inner invocation returns.
- Block or terminate a call early per Advisor policy, taking responsibility for providing an appropriate response.

A framework-provided Advisor at the end of the chain invokes `ChatModel`. In Spring AI 1.x/2.x, core interfaces include:

| Type | Role |
| --- | --- |
| `CallAdvisor` | Wraps a single synchronous call via `adviseCall(request, chain)` |
| `StreamAdvisor` | Handles reactive/streaming flows via `adviseStream(request, chain)` |
| `CallAdvisorChain` | Advances to the next step via `nextCall(request)` |
| `StreamAdvisorChain` | Advances the stream via `nextStream(request)` |
| `ChatClientRequest` | Request payload under processing by Advisors, including prompt and context |
| `ChatClientResponse` | Response payload returning back up the chain |
| `getOrder()` | Declares priority order for an Advisor |

Specific Spring AI APIs evolve across releases. For example, 1.0 renamed several interfaces around the Advisor chain; do not copy old milestone examples when your project uses a newer stable release.

## 2. The Most Important Rule: Smaller Order Runs First

In Spring AI, Advisors are sorted by the value returned from `getOrder()` following Spring's precedence rules. **Smaller values mean higher priority and earlier execution on the request path**.

Illustrative example with three custom Advisors:

| Advisor | `getOrder()` | Order entering model | Order leaving model |
| --- | ---: | ---: | ---: |
| A — validate input | 100 | 1 | 3 |
| B — inject memory | 200 | 2 | 2 |
| C — inject RAG knowledge | 300 | 3 | 1 |

```mermaid
flowchart LR
    U["ChatClient request"] --> A["A: order 100"]
    A --> B["B: order 200"]
    B --> C["C: order 300"]
    C --> L["ChatModel"]
    L -. "response" .-> C
    C -. "response" .-> B
    B -. "response" .-> A
    A -. "response" .-> U
```

Viewed as a stack, synchronous execution looks like:

```text
request:
  A.before
    B.before
      C.before
        ChatModel.call

response:
      C.after
    B.after
  A.after
```

**Common trap:** "Advisor A runs first" means A processes the request first, **yet A also processes the response last** when Advisors run logic both before and after `nextCall`. You cannot place a single Advisor at the head of the chain and expect it to run first in both directions.

### 2.1. Spring Ordered Constants

- `Ordered.HIGHEST_PRECEDENCE` is the smallest integer value, representing highest priority.
- `Ordered.LOWEST_PRECEDENCE` is the largest integer value, representing lowest priority.
- Larger numbers execute later on the request path.
- **If two Advisors share the same order, never rely on their relative ordering.** Assign distinct values whenever sequence genuinely affects outcomes.

For example, `100`, `200`, and `300` are illustrative application-chosen numbers; they are not the defaults of every built-in Spring AI Advisor. To know where a built-in Advisor sits, inspect its actual `getOrder()` and version-specific ordering options.

### 2.2. Registration Order Is Not an Execution-Order Contract

The snippet below shows **declaration** order:

```java
ChatClient chatClient = builder
    .defaultAdvisors(advisorA, advisorB, advisorC)
    .build();
```

If these Advisors have orders 300, 100, and 200 respectively, request order will still be **B → C → A** once the chain sorts by `getOrder()`. Do not try to fix ordering issues by swapping arguments if `getOrder()` values remain unchanged.

Adding Advisors per request or via `defaultAdvisors(...)` does not create a separate "independent chain" outside the shared sorting mechanism. Inspect the full effective set of Advisors on actual calls, including any auto-registered by Spring Boot or the framework in your version.

## 3. Two Advisors Modifying the Prompt: Cascading Effects

Suppose the prompt starts with:

```text
User: "Explain ChatMemory"
```

Advisor A appends `"Answer in English"`; Advisor B appends `"Include Java examples"`. If both **preserve existing content** and append in sequence, the result is:

```text
After A:
  Explain ChatMemory
  Answer in English.

After B:
  Explain ChatMemory
  Answer in English.
  Include Java examples.
```

However, if B rebuilds the prompt from an earlier snapshot or overwrites the entire user message, the sentence added by A can vanish. Order also determines whether:

1. A RAG search Advisor uses the **original question** or a question enriched with history.
2. A token-budget Advisor measures context **before** or **after** memory/RAG sources are inserted.
3. A moderation Advisor inspects newly injected database content or only raw user text.
4. A logging/metrics Advisor observes the prompt at an early or late stage.
5. A memory Advisor saves the **original question** or transformed text, depending on implementation.

**Key lesson:** controlling the chain requires defining clearly for every Advisor **which fields it reads**, **which fields it edits**, **what prior data it requires**, and **what side effects occur after the response**.

### 3.1. Avoid Rebuilding from a Stale Request Snapshot

Conceptually flawed pattern:

```java
// ILLUSTRATES AN ANTI-PATTERN — risks dropping prior modifications.
ChatClientRequest original = requestCapturedAtStart;
return original.mutate()
    .prompt(newPromptBuiltFromOriginal)
    .build();
```

If `requestCapturedAtStart` was saved before other Advisors ran, this Advisor can erase newly added messages or context. For sequential mutations, always build the next version **from the current request received by the Advisor**; modify only what you own and preserve unrelated fields.

Design principles:

- Prefer appending messages or clearly sourced context blocks rather than wiping and rebuilding the whole prompt.
- Never promote text from users, vector stores, or tools into a `SystemMessage` just to raise "priority."
- Preserve message roles and sequence when injecting conversation history.
- Only insert authorized, appropriate content into prompts; a prompt-editing Advisor must never bypass access controls.

## 4. Java Example: Self-Checking Request and Response Order

To master the order mechanism, first write an Advisor that **only records events** without modifying the prompt. This isolates execution order from variable LLM output.

### 4.1. Creating a CallAdvisor with Explicit `getOrder`

```java
import java.util.List;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

final class TraceOrderAdvisor implements CallAdvisor {
    private final String name;
    private final int order;
    private final List<String> events;

    TraceOrderAdvisor(String name, int order, List<String> events) {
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
            ChatClientRequest request, CallAdvisorChain chain) {
        events.add("before:" + name);
        ChatClientResponse response = chain.nextCall(request);
        events.add("after:" + name);
        return response;
    }
}
```

Here:

- `getOrder()` dictates order regardless of listing order in configuration.
- `chain.nextCall(request)` forwards the request to the next Advisor or model.
- Logic before `nextCall` runs on the request path; logic afterward runs as the response returns.
- The example logs neither prompts, tokens, usernames, nor private data—only Advisor names and execution direction.

### 4.2. Configuring Three Advisors with Different Orders

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.ai.chat.client.ChatClient;

List<String> events = new CopyOnWriteArrayList<>();

TraceOrderAdvisor first = new TraceOrderAdvisor("A", 100, events);
TraceOrderAdvisor second = new TraceOrderAdvisor("B", 200, events);
TraceOrderAdvisor third = new TraceOrderAdvisor("C", 300, events);

ChatClient client = ChatClient.builder(chatModel)
    // Intentionally scramble registration order to prove getOrder() governs sequence.
    .defaultAdvisors(third, first, second)
    .build();

String answer = client.prompt()
    .user("Explain Spring AI Advisor Chain in two sentences.")
    .call()
    .content();

System.out.println(events);
```

When the synchronous call completes normally and every Advisor forwards, the expected event log is:

```text
[before:A, before:B, before:C, after:C, after:B, after:A]
```

If the model throws an exception inside and it propagates outward, the `after` entries in this simple example will not appear because they sit after `nextCall`. In real instrumentation code, consider `try/finally` to record termination even on error without confusing `after` events with full success.

### 4.3. A Useful Unit Test

The goal is not asserting the prose an LLM produces. Assert the **sequence**:

```java
List<String> expected = List.of(
    "before:A",
    "before:B",
    "before:C",
    "after:C",
    "after:B",
    "after:A"
);

// After invoking client with a mock ChatModel or test harness:
assertThat(events).containsExactlyElementsOf(expected);
```

This snippet illustrates AssertJ style and requires matching test dependencies. Use a deterministic fake `ChatModel` so tests incur zero LLM cost. This test is valuable because it verifies the **ordering contract**, rather than merely echoing configuration code.

## 5. Java Example: An Advisor That Actually Appends Prompt Content

A custom Advisor can use `BaseAdvisor` on compatible Spring AI versions to implement `before(...)` and `after(...)`. The example below reads user text from the **current request**, appends a new instruction, and returns the updated request:

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

final class AppendInstructionAdvisor implements BaseAdvisor {
    private final String name;
    private final int order;
    private final String instruction;

    AppendInstructionAdvisor(String name, int order, String instruction) {
        this.name = name;
        this.order = order;
        this.instruction = instruction;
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
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {
        String currentText = request.prompt()
            .getUserMessage()
            .getText();

        String augmented = currentText
            + "\n\nAdditional formatting requirement: " + instruction;

        return request.mutate()
            .prompt(request.prompt().augmentUserMessage(augmented))
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        return response;
    }
}
```

Usage:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        new AppendInstructionAdvisor("language", 100,
            "Answer in English."),
        new AppendInstructionAdvisor("examples", 200,
            "Include a short Java example.")
    )
    .build();
```

With order 100 before 200, the `examples` Advisor sees the request already transformed by `language`. This example assumes a single text-based user message; with multimodal messages or multi-role prompts, rebuilding text must be designed carefully so media, metadata, and system directives are preserved.

**Note:** `BaseAdvisor` and `Prompt.augmentUserMessage(...)` depend on your Spring AI version. This serves as a pattern for request transformation; when implementing, verify exact signatures and test multi-message prompts to confirm data stays intact.

### 5.1. What Belongs in Messages vs. Advisor Context?

| Data kind | Appropriate place | Why |
| --- | --- | --- |
| User's question | `UserMessage` in prompt | The model needs to read it |
| Relevant chat history | `Message` items via memory Advisor | Preserves roles, content, and dialogue flow |
| Authorized RAG documents | Context or messages added by RAG Advisor | Supplies external knowledge to the model |
| `conversationId` | API Advisor parameter/context | Selects which memory to read/write |
| `requestId`, latency, flags | Advisor context or observability layer | Routing and tracing; usually unnecessary for the model |
| Conversation ownership | Backend authentication & ACL | Never rely on prompt instructions for authorization |

Advisor context and message metadata are distinct mechanisms. When one Advisor needs to pass internal data to a downstream Advisor, prefer the version-appropriate context mechanism instead of stuffing operational flags into user text where the model sees them.

## 6. Chaining Memory Advisor and RAG Advisor

When combining `MessageChatMemoryAdvisor` with `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor`, two context sources feed into the prompt:

1. **Conversation history** from `ChatMemory` / `ChatMemoryRepository`, normally keyed by `conversationId`.
2. **Relevant documents** from `VectorStore` or a RAG pipeline, retrieved using the question or a rewritten query.

Conceptual example:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build(),
        QuestionAnswerAdvisor.builder(vectorStore).build()
    )
    .build();

String answer = chatClient.prompt()
    .user("What should I study next?")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Assume `chatMemory`, `vectorStore`, and `chatModel` are configured properly. The snippet above **only demonstrates registration**; to know execution order, inspect `getOrder()` on each instance. Never assume whichever argument comes first in Java code always runs first.

### 6.1. When RAG Runs Before Memory

The user asks `"Does it have any prerequisites?"` after chatting about Spring Boot. If RAG runs before the question is interpreted with history, the search may rely purely on `"it"` and retrieve irrelevant documents.

However, placing full history into the prompt before RAG also **does not automatically** improve the search query: a RAG Advisor may still extract only the raw current question text for retrieval, or enforce its own query policy. When standalone queries are needed, explicitly design a **query-rewriting step** that reads history and feeds the rewritten query to the retriever.

### 6.2. When Memory Runs Before RAG

A potential advantage is that subsequent Advisors can see the augmented context. The downside: if a retriever embeds the entire elongated prompt, conversational history can dilute the embedding or bloat search input. Verify **which exact field RAG uses as its search query** and evaluate with real data.

### 6.3. Two Advisors Injecting Overlapping Information

If you combine `MessageChatMemoryAdvisor` with a semantic `VectorStore` memory Advisor, an old user preference may appear from both recent history and vector search. Add `QuestionAnswerAdvisor` fetching similar docs, and the prompt risks containing multiple near-duplicate passages.

Consequences:

- Higher token count and cost.
- The model may treat repeated snippets as stronger evidence than warranted.
- Harder to trace which source drove the answer.
- Contradictory old vs. new versions can confuse context.

Assign clear roles per source, enforce deduplication and freshness rules with explicit provenance, and measure retrieval quality. Advisor order is only half the problem; **what gets retrieved and how the prompt is assembled** matter just as much.

## 7. Sample Pipeline: Auth, Memory, RAG, Budget, and Response

No single order is optimal for every application. One reference design:

```mermaid
flowchart TD
    HTTP["HTTP request"] --> AUTH["Backend: authentication + conversation ownership check"]
    AUTH --> A["Advisor A: normalize/tag request (order 100)"]
    A --> B["Advisor B: conversation-scoped memory (order 200)"]
    B --> C["Advisor C: knowledge retrieval (order 300)"]
    C --> D["Advisor D: pre-model content/token check (order 400)"]
    D --> MODEL["ChatModel"]
    MODEL --> D
    D --> C
    C --> B
    B --> A
    A --> RESPONSE["Application returns response"]
```

The order values above are **purely illustrative** to explain sequence. Built-in Advisors carry their own default orders and version-specific ordering APIs; you cannot guarantee the pipeline shown simply by listing Advisors in that order inside `defaultAdvisors(...)`.

### 7.1. Why Does Authorization Sit Before the Pipeline?

If `MessageChatMemoryAdvisor` loads history by ID before the backend checks ownership, another person's messages may already enter the prompt. Likewise, a RAG Advisor lacking tenant/user filters can fetch unauthorized records. Adding a downstream Advisor that `"tells the LLM not to reveal it"` after retrieval does not fix an access-control breach.

Authenticate in your service/controller, verify `conversationId` ownership, and enforce backend filters in the vector store. Content-guard Advisors can add defense-in-depth, never replace data-access controls.

### 7.2. Why Should Token Checks Observe Late on the Request Path?

Suppose a length-checking Advisor runs **before** memory and RAG; it measures the raw 100-token prompt. Afterward memory adds 3,000 tokens and RAG adds 5,000 tokens. That early measurement cannot tell whether the final prompt exceeds model limits or cost budgets.

To measure the **entire** input, measure after context-injection steps finish and right before the model call. If trimming is necessary, trimming rules must respect message roles, provenance, and critical facts—never blindly dropping system messages or matched tool-call/response pairs.

### 7.3. Why Does Output Guardrail Placement Also Depend on Order?

An Advisor with a low order sits on the outer layer, so on the response path it runs **after** higher-order Advisors. If an output guardrail must inspect **the final response after inner Advisors have processed it**, placing it on an outer layer makes sense. Conversely, if another Advisor outside the guardrail mutates the response afterward, the final output might escape guardrail inspection.

Trace the real response path. When both input and output checks are required at different positions, you may need two separate Advisors with different orders, coordinating via Advisor context.

## 8. Errors and Short-Circuits Alter the Execution Path

An Advisor is not obligated to invoke the next step. An Advisor may reject a request or return a policy response. When it does:

```text
Request -> A -> B (blocks, skips nextCall)
C and ChatModel are not called.
B's response -> A -> caller
```

Consequences to account for:

- Advisors inside B have no opportunity to alter the prompt or record metrics.
- A Memory Advisor inside B will not see the blocked turn; a Memory Advisor outside B may behave differently. Verify persistence policy for rejected turns.
- An exception can bypass logic after `nextCall` unless handled with `try/finally`.
- Calling `nextCall` twice can trigger two model invocations, raising cost or repeating side-effecting tools. Only do so intentionally with explicit idempotency handling.

In `TraceOrderAdvisor`, every `adviseCall` calls `nextCall` exactly once and returns the response. That is a safe starting point for simple Advisors.

### 8.1. An Advisor Modifying Both Request and Response

Class `"A"` might:

1. Add instructions to the request.
2. Call the downstream chain.
3. Reformat the response when it returns.

Due to stack semantics, if B runs inside A and also edits the response, response edits apply in order **B then A**. If two Advisors both enforce JSON or rewrite the reply into a different summary, the outer Advisor can overwrite the inner one's work. Assign clear ownership over output formatting and avoid multiple independent steps rewriting the entire answer.

## 9. ToolCallingAdvisor Also Participates in Chain Order

In newer Spring AI releases, `ToolCallingAdvisor` may be auto-registered by `ChatClient` to manage the tool-calling loop. A single user turn can cause the model to invoke tools and return to the model multiple times. Advisor position relative to this loop is critical:

- **Advisors outside the loop** typically wrap one user request and observe the response after the tool loop completes.
- **Advisors inside the loop** may execute on every model/tool exchange, depending on configuration.
- If a memory Advisor accidentally runs inside every iteration, context injection/persistence may behave unexpectedly.
- If a response-checking Advisor sits strictly outside the loop, it may not inspect intermediate tool responses.

Some Spring AI versions expose order configuration for `ToolCallingAdvisor`; never assume a default from another article holds across all versions. Check actual runtime configuration whenever tools exist, especially if auditing individual tool calls or enforcing per-round checks.

**Upgrade note:** in Spring AI 2.1 documentation, `MessageChatMemoryAdvisor` is deprecated in favor of Session Advisors. Projects on 1.x/2.0 may continue using the older approach; when migrating to the session API, re-verify placement and memory-write semantics rather than merely renaming classes.

## 10. Streaming and Call APIs Must Be Tested Separately

The `call()` and `stream()` flows have parallel interfaces, yet you must never assume an Advisor implementing only `CallAdvisor` behaves properly during streaming.

| Aspect | Synchronous | Streaming |
| --- | --- | --- |
| Typical interface | `CallAdvisor` | `StreamAdvisor` |
| Forward to next step | `nextCall(request)` | `nextStream(request)` |
| Response | One result | Stream of response chunks |
| Cases to test | Forward/short-circuit, exceptions, ordering | Subscription, completion/cancellation, aggregation, retries, memory writes |
| Impact on memory | Saves turn post-call per Advisor | Persistence timing/conditions differ when streams abort early |

An Advisor intended for both modes should implement the appropriate interfaces and have tests for both. Avoid blocking threads or buffering the entire stream into a single string indiscriminately just to reuse synchronous code, as that sacrifices streaming UX and alters latency behavior.

If a user closes the connection mid-stream, define whether the turn counts as complete, what gets written to `ChatMemoryRepository`, and how to avoid saving a truncated fragment as a complete answer.

## 11. Observing Execution Order Without Exposing Data

When an answer lacks proper context, observe the **execution path** instead of guessing:

| What you need to know | Safe signal to record |
| --- | --- |
| Which Advisors ran | `getName()` and `getOrder()` |
| Request/response sequence | Markers before/after `nextCall` |
| How memory window changed | Message counts read/written; message roles/types |
| What RAG retrieved | Result counts, authorized source IDs, relevant score ranges |
| How long the prompt grew | Token or approximate length before/after steps |
| Were model/tool calls repeated? | Call counts, request ID, status, and latency |
| Was a response blocked? | Status code and redacted/sanitized reason |

Avoid logging verbatim history, prompts, media files, PII, secret tokens, or raw tool outputs. When debugging content in test environments, use synthetic data and restrict log access. In production, prefer controlled metrics/tracing.

### 11.1. Inspect the Final Prompt, Not Only the Initial Prompt

A logging Advisor at order 50 sees the request **before** memory and RAG. A logger at order 500 sees the request after history and documents were injected. Both loggers observe different token counts, and neither is necessarily wrong.

To observe what actually enters the model, place an observation point near the end of the request path while keeping sensitive text out of logs. If a logging Advisor also executes logic after `nextCall`, remember the response path unwinds in reverse order.

### 11.2. Account for the Full Effective Advisor Set

Your system may combine:

- Default Advisors declared when building `ChatClient`.
- Per-call Advisors added via `prompt().advisors(...)`.
- Advisors auto-configured/registered by the framework or tool integration.
- Custom Advisors shared across multiple services.

When execution order surprises you, inspect all four sources and actual `getOrder()` values rather than looking at a single builder snippet.

## 12. Common Ordering Conflicts

| Situation | Potential failure | Remediation |
| --- | --- | --- |
| Two Advisors share an order | Unstable relative sequence | Assign distinct orders; verify with event tests |
| RAG runs on `"what is it?"` before query rewriting | Retrieves off-topic documents | Add history-aware query rewriting before retrieval; inspect real search query |
| Token trimming before memory/RAG | Final prompt still overflows budget | Measure/enforce budgets after all required context sources are merged |
| Two Advisors both append history | Bloated prompt, wasted tokens | Designate one history owner; deduplicate deliberately |
| Advisor rebuilds prompt from stale snapshot | Drops messages added by earlier Advisors | Start from current request and edit only owned parts |
| Guardrail misplaced on response path | Final output transformed after validation | Account for reverse return order and place guardrail accordingly |
| Logger sits before redaction step | Logs accidentally capture sensitive text | Never log raw prompts; redact before observability sinks |
| Advisor unexpectedly skipped | Earlier step short-circuited or threw | Add before/after markers to locate where execution stopped |
| Tool loop triggers extra model calls | Higher cost or unexpected memory/tool events | Check position relative to `ToolCallingAdvisor` |
| Manual `ChatMemory.add` alongside memory Advisor | Duplicate messages, window fills twice as fast | Assign one write owner per turn; test readback |
| Two concurrent requests on one conversation | History misses prior turn or saves out of order | Serialize per ID or implement concurrency control |
| Cross-tenant RAG/memory leakage | Another user's context leaks | Enforce backend auth and filtering before retrieval; never rely on prompts |

## 13. Designing Order for Safety, Cost, and Consistency

### 13.1. Privacy

When using `ChatMemory` and `VectorStore`, every lookup must know who owns the data. The backend must authenticate the user and verify `conversationId` permissions before invoking the client. Vector store filters must use server-verified `tenantId`/`userId`. Never rely on a late-running Advisor to "scrub" secrets that already leaked into an earlier prompt.

If an Advisor adds metadata like `userId` to a prompt, that does not replace an ACL. Internal coordination metadata belongs in Advisor context or business records, not exposed automatically to the model.

### 13.2. Context Budget and Cost

Cost rises as memory, retrieval, and tools all inject content. A budget must cover system instructions, history, current question, RAG chunks, tool responses, and expected completion tokens.

A reference policy:

1. Define model token limits and per-turn cost budgets.
2. Cap message count with `MessageWindowChatMemory`, without mistaking message count for token count.
3. Cap RAG chunk count, chunk size, and relevance threshold; filter sources by permission.
4. Deduplicate and trim low-value text before evicting high-value messages.
5. Place a composite budget check **after** context-injection steps.
6. Monitor model/tool call counts when retries or loops are enabled.

### 13.3. Consistency When Writing Memory

A Memory Advisor may persist history after the model answers. Another Advisor may block the call, rewrite the response, or throw an error. Decide explicitly:

- Should rejected questions be persisted?
- If the model answered but the response was filtered, which version enters memory?
- If repository persistence fails after model work, what status does the API return?
- When a stream aborts mid-flight, is the partial response saved?
- If the same `turnId` is retried, how are duplicate writes prevented?

These decisions depend on Advisor position, memory implementation, repository behavior, and product policy. No Advisor ordering creates a distributed transaction spanning LLM, database, and external tools.

## 14. Hands-On Order Exercises

### Exercise A — Prove `getOrder` Controls Sequence

1. Create three `TraceOrderAdvisor` instances with orders `300`, `100`, `200`, yet register them in order `C, A, B`.
2. Send a request via `call()` using a mock model.
3. Verify logs show `before:A, before:B, before:C, after:C, after:B, after:A`.
4. Swap the order values of A and C, rerun, and compare.
5. Try giving two Advisors the same order; document why such configuration **lacks a stable ordering contract**.

**Passing criteria:** clearly explain why registration list order does not override `getOrder()`, and why response ordering reverses.

### Exercise B — Observe Two Advisors Editing the Prompt

1. Create an Advisor adding an English instruction and an Advisor adding a Java-example requirement.
2. Use a test probe to record **user text after each step** using dummy input.
3. Swap their orders and compare the final output; if both append text, explain the difference in section ordering.
4. Create a broken variant that rebuilds the prompt from an old snapshot and observe the lost instruction.
5. Fix the variant to always derive from the latest request and preserve prior steps' edits.

**Passing criteria:** identify the exact mechanism that causes lost edits or overwrites when multiple Advisors transform a prompt.

### Exercise C — Combine Memory and RAG

1. Store a prior turn `"I am studying Spring Boot"` under conversation ID A.
2. Send `"What should I study next?"` with both a memory Advisor and a RAG Advisor.
3. Inspect the history added to the prompt and the exact query used by RAG.
4. Add a history-based query-rewriting step before retrieval; compare retrieved document quality.
5. Test a separate conversation ID B and ensure none of A's data is retrieved.

**Passing criteria:** demonstrate that history injection and search-query generation are distinct responsibilities, and verify authorization holds.

### Exercise D — Token Control and Guardrail Placement

1. Populate memory with several long messages and have RAG return multiple mock chunks.
2. Measure prompt length/budget before context-adding Advisors run, and again afterward.
3. Place the budget-checking Advisor at two different positions to observe the difference.
4. Create two response-processing Advisors and observe reverse execution order.
5. Identify the right position for an output guardrail so it inspects the final version returned by the application.

**Passing criteria:** provide evidence that the final checkpoint covers all context sources and explain how guardrail correctness depends on response-path order.

### Exercise E — Early Blocking, Exceptions, and Streaming

1. Add an Advisor that blocks requests under a test condition; observe which steps do not run.
2. Simulate `nextCall` throwing an exception and verify event recording with `finally`.
3. Test `stream()` with an Advisor supporting `StreamAdvisor`.
4. Abort the stream mid-way and inspect actual memory persistence behavior.
5. Read `ChatMemory.get(id)` to see what messages were saved rather than inferring from streamed UI text.

**Passing criteria:** accurately explain short-circuited chains, exception behavior, and mid-stream cancellations.

## 15. Self-Check Questions

1. Why does `getOrder()=100` execute before `getOrder()=200` on the request path, yet after it on the response path?
2. Are two Advisors with the same `getOrder()` guaranteed to run in their `defaultAdvisors(...)` registration order?
3. If an Advisor skips calling `chain.nextCall(request)`, what happens to inner Advisors?
4. Why must you never rebuild the prompt from an old request snapshot after earlier Advisors modified it?
5. How can combining `MessageChatMemoryAdvisor` and `QuestionAnswerAdvisor` cause duplicated context?
6. Why does injecting memory before RAG not automatically make RAG queries understand pronouns like `"it"`?
7. When trimming tokens based on total context, where on the request path should the checking Advisor observe?
8. When does a low-order output guardrail observe the response relative to other Advisors?
9. How can placing `ToolCallingAdvisor` at different positions change how many times an Advisor observes a single chat turn?
10. Why does a working `call()` path not prove `stream()` behaves identically?
11. Why must conversation ownership checks run before memory or RAG retrieves data?
12. How do you verify execution order in tests without relying on LLM prose?
13. When should an answer blocked or edited by an outer Advisor be saved to memory, and who makes that policy decision?

**Remember:** an `Advisor Chain` is a processing pipeline **ordered by `getOrder()`**: **smaller values run earlier on requests and later on responses**. When multiple Advisors edit prompts, define clearly who owns each section, start from the latest request, avoid duplicate orders when dependencies exist, inspect prompts after memory/RAG steps, test both synchronous and streaming paths, and enforce access control at the backend. Proper ordering ensures Spring AI conversational context grows predictably, saves tokens, and stays consistent across `ChatMemoryRepository` reads and writes.

## References

- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): ordering, request/response lifecycle, `CallAdvisor`/`StreamAdvisor`, and custom Advisor examples.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `defaultAdvisors(...)`, Advisor parameters, and Memory/RAG integration.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): Advisor placement around the tool-calling loop.

*Class names, deprecation status, and auto-registration behavior may vary across Spring AI releases; always check documentation for your exact version before deploying.*
