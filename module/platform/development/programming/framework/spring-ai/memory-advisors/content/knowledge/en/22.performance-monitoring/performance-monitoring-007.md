# Using SimpleLoggerAdvisor for Data-Controlled Diagnostics

> **Chapter:** Performance and Monitoring  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — managing conversational context with `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors; storing and retrieving messages, bounding windows, semantic memory via Vector Store, protecting privacy, and controlling cost and consistency.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what `SimpleLoggerAdvisor` observes inside `ChatClient`, when it writes logs, and how `call()` differs from `stream()`.
2. Configure log levels for diagnostics **without logging prompts, user history, RAG documents, or verbatim responses by default**.
3. Use `requestToString` and `responseToString` with an explicit field *allowlist* rather than serializing entire requests/responses.
4. Analyze `getOrder()` relative to `MessageChatMemoryAdvisor`, RAG Advisors, and `ToolCallingAdvisor`.
5. Distinguish logging, tracing, metrics, token usage, and memory persistence; know when to use Micrometer Observability.
6. Diagnose context growth, high latency, missing RAG sources, tool loops, interrupted streams, and JDBC errors without introducing new data risks.
7. Design diagnostic activation rules by environment, time limit, authorized operators, and retention.
8. Write tests that catch sensitive content leaking into logs or loggers placed at the wrong position in the Advisor chain.

**Guiding principle:** Answer "which step ran, how many messages, how long it took, and where it failed" before ever asking "what was the actual content". In most operational cases, controlled metadata, metrics, and traces are sufficient.

**Version note:** Primary examples target Spring AI 2.0.x/2.1.x: `org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor` implements `CallAdvisor` and `StreamAdvisor`. In Spring AI 2.1, legacy Chat Memory APIs are deprecated in favor of Session Memory; log protection requirements remain identical. Always check your active dependency/Javadoc and never use `AdvisedRequest` from older milestones.

---

## 2. Why Must Logging Restrict Data?

A Java tutor assistant answers fast on turn 1, slows down on turn 15, and occasionally relies on stale info. Operational questions are:

- Was the Memory Advisor invoked and did it read the right conversation?
- How many messages are in the window; did RAG inject extra documents?
- Is time spent in JDBC memory, Vector Store retrieval, or `ChatModel`?
- Are input/output tokens rising across turns?
- Did one request trigger multiple tool rounds or retries?
- Did the stream complete, error, or get cancelled by the client?

A common yet **unsafe** shortcut is turning on DEBUG and dumping everything:

~~~text
request:
  UserMessage("PostgreSQL password=DEMO_SECRET_123 ...")
  MemoryMessage("Personal info from previous turn ...")
  RetrievedDocument("Internal document content ...")

response:
  AssistantMessage("Here is the user's data ...")
~~~

The text above is synthetic data. A log shipper, dashboard, support engineer, backup, or anyone with access to the logging platform could read that content even without permission to view that conversation in the application.

A more restricted log line:

~~~text
request: present=true messageCount=12 content=omitted
response: present=true generationCount=1 content=omitted
~~~

These two lines confirm only presence and counts; they contain no prompt, response, or memory. Metrics such as p95 latency, token usage, vector search latency, and JDBC persistence status must be measured separately.

### 2.1. Competing Goals

| Goal | What to Observe | What to Avoid |
| --- | --- | --- |
| Accurate diagnostics | Active steps, order, statuses, tokens, latency, and retries. | Drawing conclusions from a single request log. |
| Minimal data | Allowed fields, non-identifying correlation IDs. | Raw `Prompt.toString()`, history, or `ChatResponse`. |
| Low operational cost | Sampling, short retention, low-cardinality metrics. | Leaving global DEBUG enabled indefinitely. |
| Privacy | Log viewing permissions and storage protection. | Confusing "not logged" with "not sent to the model". |

`SimpleLoggerAdvisor` is not a full APM tool. Spring AI also provides Micrometer Observability to time `ChatClient`/Advisor/`ChatModel`/Vector Store/tool calls, and select models report token usage.

---

## 3. How Does SimpleLoggerAdvisor Work?

### 3.1. Package and API Structure

~~~java
import org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor;

SimpleLoggerAdvisor logger = new SimpleLoggerAdvisor();
~~~

Relevant constructors/methods in Spring AI 2.0/2.1:

~~~java
SimpleLoggerAdvisor();
SimpleLoggerAdvisor(int order);
SimpleLoggerAdvisor(
    Function<ChatClientRequest, String> requestToString,
    Function<ChatResponse, String> responseToString,
    int order
);
SimpleLoggerAdvisor.builder();
~~~

These are **abbreviated** signatures. The builder configures `requestToString`, `responseToString`, and `order`. The request formatter receives `ChatClientRequest`; the response formatter receives **`ChatResponse`**, not `ChatClientResponse`. Default order is `0`.

### 3.2. On the call() Path

~~~mermaid
sequenceDiagram
    actor U as API/service
    participant L as SimpleLoggerAdvisor
    participant N as Next Advisor
    participant M as ChatModel
    U->>L: call()
    L->>L: logRequest if DEBUG
    L->>N: nextCall(request)
    N->>M: Call model if not short-circuited
    M-->>N: ChatResponse
    N-->>L: ChatClientResponse
    L->>L: logResponse if DEBUG
    L-->>U: ChatClientResponse
~~~

The logger logs the request, forwards down the chain, and logs the response upon return. If downstream throws an exception before returning, the response log **may not appear**. Never infer from a missing response log that the model never received the request.

### 3.3. On the stream() Path

For `stream()`, the Advisor receives `Flux<ChatClientResponse>` from `chain.nextStream(request)` and uses `ChatClientMessageAggregator` to observe the aggregated response. **Chunks still flow directly to the subscriber**: the logger does not buffer before displaying output.

~~~mermaid
flowchart TD
    R["ChatClient.stream()"] --> L["SimpleLoggerAdvisor: log request"]
    L --> N["StreamAdvisorChain.nextStream"]
    N --> C["Flux ChatClientResponse chunks"]
    C --> A["ChatClientMessageAggregator"]
    A --> U["Subscriber receives chunks"]
    A --> G["Callback logs aggregated response"]
~~~

When a stream errors or cancels, the response callback may not fire like a normal completion. Response logs from `SimpleLoggerAdvisor` **do not replace** tracking `onError`, `cancel`, time to first chunk, or full stream duration.

### 3.4. DEBUG Level Controls Logging

To inspect logs, Spring AI docs show:

~~~properties
# Try only in content-controlled environments.
logging.level.org.springframework.ai.chat.client.advisor=DEBUG
~~~

This turns on DEBUG for the **entire package**, potentially emitting logs from other classes. You can narrow it down:

~~~properties
logging.level.org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor=DEBUG
~~~

However, class-level logger configuration still applies to **every `SimpleLoggerAdvisor` instance** in the JVM. If another bean still uses the default formatter, turning on DEBUG can expose raw contents. Inventory all instances before enabling DEBUG.

---

## 4. Risks of Default Formatters and Unsafe Custom Formatters

In inspected versions, the default request formatter prints a `ChatClientRequest` representation, and the response formatter can serialize `ChatResponse` to JSON. Both objects carry rich context, including messages from `ChatMemory`, tool outputs, and RAG documents added by preceding Advisors.

Never assume every version serializes the same field list. From a security standpoint, knowing a sensitive field **could** appear is reason enough to avoid raw serialization.

Spring AI docs show custom formatters printing the user message and generation. The following is **unsafe with real user data**:

~~~java
SimpleLoggerAdvisor risky = new SimpleLoggerAdvisor(
        request -> "request=" + request.prompt().getUserMessage(),
        response -> "response=" + response.getResult(),
        0
);
~~~

A custom formatter **does not automatically redact data**. If it still calls `getText()`, `getContents()`, `getResult().getOutput()`, or `toString()` on the request/response, its exposure risk matches the default logger.

| Field | Why Restrict It? |
| --- | --- |
| Raw prompt/system/user text | Contains PII, passwords, system prompts, or personal info. |
| History from ChatMemory/Session | May include prior turns irrelevant to diagnostics. |
| `ChatClientRequest.context()` | May hold memory keys, RAG sources, or security metadata. |
| `conversationId` and session ID | Links multiple logs to one user and aids correlation attacks. |
| `ChatResponse` | Completions, tool-call payloads, and metadata can be sensitive. |
| RAG chunks/Vector Store hits | May contain internal documents or private memories. |
| Tool arguments/results | Business IDs, payloads, external resource data. |
| Raw exceptions | Some error messages embed endpoints, payloads, or request fragments. |

**Never use logs as a backup archive of conversations.** History stores enforce clear permissions, retention, and deletion; logging platforms do not automatically honor the same policies.

---

## 5. Writing a Safe Allowlist Formatter

A lower-risk design **never reads message contents to build logs**. Extract only the prompt message count and response generation count. Do not rely on regexes over serialized JSON as your sole defense: regexes easily miss tool payloads, nested structures, images, files, and unknown credential formats.

### 5.1. SafeAiLogFields Class

~~~java
import java.util.function.Function;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.model.ChatResponse;

public final class SafeAiLogFields {

    private SafeAiLogFields() {
    }

    // Do not read getText(), context(), metadata, or raw Prompt.toString().
    public static final Function<ChatClientRequest, String> REQUEST =
            request -> {
                if (request == null) {
                    return "request=absent content=omitted";
                }
                int count = request.prompt().getInstructions().size();
                return "request=present messageCount=" + count
                        + " content=omitted";
            };

    // Do not serialize getResult(), getOutput(), or the entire response.
    public static final Function<ChatResponse, String> RESPONSE =
            response -> {
                if (response == null) {
                    return "response=absent content=omitted";
                }
                int count = response.getResults().size();
                return "response=present generationCount=" + count
                        + " content=omitted";
            };
}
~~~

**Why does this reduce risk?**

1. `request.prompt().getInstructions().size()` counts `Message` objects visible at the Advisor's position.
2. `response.getResults().size()` counts generations without extracting reply text.
3. Both formatters construct strings purely from counts and application-controlled literals.
4. Neither logs `ChatClientRequest.context()`, `conversationId`, raw metadata, user text, or tool results.
5. Neither invokes a DLP model/network call inside a logging callback, avoiding external latency dependencies.

**Limitation:** Even message/generation counts can be sensitive in some environments (e.g., revealing an individual's usage volume). Review log access controls and retention policies. Also, message counts at the logger **do not** equal turns, tokens, or persisted messages; `MessageWindowChatMemory` alters retained history per its own policy.

### 5.2. Registering SimpleLoggerAdvisor

~~~java
import org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor;

SimpleLoggerAdvisor safeLogger =
        new SimpleLoggerAdvisor(
                SafeAiLogFields.REQUEST,
                SafeAiLogFields.RESPONSE,
                0
        );
~~~

Or via builder:

~~~java
SimpleLoggerAdvisor safeLogger =
        SimpleLoggerAdvisor.builder()
                .requestToString(SafeAiLogFields.REQUEST)
                .responseToString(SafeAiLogFields.RESPONSE)
                .order(0)
                .build();
~~~

Both examples configure formatters for `SimpleLoggerAdvisor`'s `DEBUG` output; neither changes the log level itself. Pick the style matching your dependency version, avoiding registering **two instances** just because both snippets appear here.

### 5.3. Using in ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ControlledAiLoggingConfiguration {

    @Bean
    ChatClient controlledChatClient(ChatModel model) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        SimpleLoggerAdvisor.builder()
                                .requestToString(SafeAiLogFields.REQUEST)
                                .responseToString(SafeAiLogFields.RESPONSE)
                                .order(0)
                                .build()
                )
                .build();
    }
}
~~~

With DEBUG enabled for the class on a simple `call()`:

~~~java
String answer = client.prompt()
        .user("Explain what ChatMemory does.")
        .call()
        .content();
~~~

Expected log semantics:

~~~text
DEBUG SimpleLoggerAdvisor - request: request=present messageCount=1 content=omitted
DEBUG SimpleLoggerAdvisor - response: response=present generationCount=1 content=omitted
~~~

This log is **illustrative** and does not promise exact timestamps, logger prefixes, or generation counts across every provider. The count can be higher if a system prompt or Memory/RAG Advisor added messages before the logger.

### 5.4. Expressions to Avoid

~~~java
// Risk of leaking prompt/history via toString:
request -> request.toString();

// Risk of leaking user content:
request -> request.prompt().getContents();

// Risk of leaking completions and tool calls:
response -> response.toString();

// Risk of leaking Advisor-passed context data:
request -> request.context().toString();
~~~

If you genuinely need to know "how many messages are in memory", emit a count metric from an authorized repository/memory service rather than opening a formatter to log full history.

---

## 6. Choosing Logger Position in the Advisor Chain

### 6.1. Order and Response Direction

An Advisor with a smaller `getOrder()` runs earlier on the request path and wraps further outside on the response path. With an illustrative table:

| Advisor | Illustrative Order | Role |
| --- | --- | --- |
| Outer `SimpleLoggerAdvisor` | `-100` | Observes before downstream Advisors run. |
| `MemoryAdvisor` | `-50` | Loads history from memory/session. |
| `RetrievalAdvisor` | `-20` | Fetches RAG documents. |
| Inner `SimpleLoggerAdvisor` | `0` | Observes the request after enrichment steps. |
| `ChatModelCallAdvisor` | `LOWEST_PRECEDENCE` | Calls the model. |

The orders in the table (aside from the meaning of `LOWEST_PRECEDENCE`) are **illustrative to explain the principle**, not claims about Spring AI's exact defaults for each Advisor.

~~~mermaid
flowchart TD
    U["User request"] --> L1["Outer logger"]
    L1 --> M["Memory Advisor"]
    M --> R["RAG Advisor"]
    R --> L2["Inner logger"]
    L2 --> C["ChatModel"]
    C --> L2
    L2 --> R
    R --> M
    M --> L1
    L1 --> U
~~~

- A logger **outside Memory Advisor** may see only raw input prior to history injection.
- A logger **inside Memory/RAG Advisors** sees the enriched `Prompt`.
- Even if the formatter only counts `getInstructions()`, count differences can help confirm message-injection steps.
- If a formatter accidentally logs raw data, an inner logger leaks **even more data**: history, RAG passages, and tool payloads.

**Key point:** Ordering never replaces security policy. Both loggers must use safe formatters. Moreover, message counts may stay unchanged when an Advisor merges retrieved data into a single system template or context, so never conclude RAG/Memory failed solely because the count did not grow.

### 6.2. Default Order and Tool Loops in Spring AI 2.1

Documentation for the 2.1 line states:

~~~text
SimpleLoggerAdvisor default order = 0
ToolCallingAdvisor default order = HIGHEST_PRECEDENCE + 300
~~~

When tool calling is active, a logger at order 0 **sits inside the tool loop**, so it can log multiple times for a single user turn if the model executes multiple tool rounds. Never interpret "three log pairs = three user requests". Track `userTurnId`/`requestId` at the application layer with a safe correlation ID, and count model invocations via observations.

To observe once per turn outside the tool loop, pick an order lower than `ToolCallingAdvisor` (such as `Ordered.HIGHEST_PRECEDENCE + 100` where appropriate), **but** review all co-existing Advisors and verify actual ordering via configuration/traces. Never hardcode another Advisor's order from a different version without checking.

### 6.3. Diagnostic Placement by Hypothesis

| Question | Appropriate Location or Source | Limitations |
| --- | --- | --- |
| Did the request reach `ChatClient`? | Outer logger + request correlation. | Does not prove the model was called. |
| How many messages did Memory add? | Observe before/after Memory Advisor or emit memory metrics. | A single logger sees only one side. |
| Did Retrieval enlarge the prompt? | RAG observation and token totals; two logger positions if needed. | Message count may stay flat if docs merge into one message. |
| How many tool rounds ran? | `ToolCallingAdvisor`/model observations, logger inside loop. | Response log counts do not always match tool-call counts. |
| How many tokens did the model burn? | Model usage metadata/metrics. | Never infer from chunk or message counts. |
| Is JDBC slow? | Timers around repository and database metrics. | Outer logger shows total latency, not isolated JDBC time. |

---

## 7. Enabling Diagnostics in the Right Environments

### 7.1. Conservative Default Configuration

~~~yaml
# application.yml — default, suitable starting point for production.
logging:
  level:
    org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor: INFO

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
        include-error-logging: false
~~~

These `observations` properties are documented in Spring AI; their behavior is **independent** of `SimpleLoggerAdvisor`. `SimpleLoggerAdvisor` uses its own logger level. Even with `log-prompt=false`, any instance using the default formatter still logs raw payloads once you switch DEBUG on for the class.

### 7.2. Controlled Diagnostic Profile

~~~yaml
# application-local-ai-debug.yml — use synthetic data only.
logging:
  level:
    org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor: DEBUG

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
~~~

This profile must **never** be toggled on automatically just because a caller passes a query parameter. If diagnostic logging is ever needed in production, require operational authorization, approval, narrow scope, short TTL, change auditing, and verify no unsafe raw logger exists for the same class.

### 7.3. Never Expose a Public Raw-Log Toggle Endpoint

Never deploy endpoints like:

~~~text
GET /debug/ai?showPrompt=true&conversationId=<user-provided-id>
~~~

Such an endpoint turns a diagnostic tool into an unauthorized history-export API. If an organization maintains a user-assisted debugging program, enforce ownership/consent verification, secure environments, minimal data, and approval workflows—preferring metrics and content-free correlation IDs.

### 7.4. Sampling and Retention

Ask these questions before increasing logging:

1. Do we need 1% of requests or 100%?
2. Can we capture errors only? Note that client-triggered errors can hold especially sensitive payloads.
3. How long do DEBUG lines survive in local files, log shippers, and central backends?
4. Who has permission to read, export, and share logs?
5. When a user requests conversation deletion, how are derived log entries handled under policy?
6. Is there an alert if diagnostic logging remains enabled past its approved window?

`SimpleLoggerAdvisor` has no built-in per-tenant/per-consent sampling via its constructor. If dynamic sampling is needed, build a dedicated logging/observability layer with authorization boundaries rather than logging raw data first and filtering afterward.

---

## 8. Diagnosing ChatMemory Without Printing History

### 8.1. What Data Flows Through Memory?

With legacy Chat Memory APIs, a turn using `MessageChatMemoryAdvisor` typically involves:

~~~mermaid
flowchart TD
    U["UserMessage + valid conversationId"] --> A["MessageChatMemoryAdvisor"]
    A --> G["ChatMemory.get(conversationId)"]
    G --> R[("ChatMemoryRepository / JDBC / Redis")]
    R --> P["Assemble history into Prompt"]
    P --> L["ChatModel"]
    L --> W["Memory Advisor prepares to write response"]
    W --> S["ChatMemory.add(...)"]
    S --> R
~~~

When nothing abnormal warrants raw inspection, useful metrics include:

- Memory read counts, write counts, and error counts by category.
- Number of messages returned after window trimming.
- `get` / `add` durations, p50/p95/p99 latency, and timeout counts.
- Whether conversation ownership checks succeeded.
- Follow-up turns whose antecedent was evicted from the window.
- Storage size, record sizes, and JDBC/Redis costs.

**You do not need** to dump every message to a DEBUG file to measure these. To understand why a specific message left the window, use synthetic test fixtures and controlled repository debugging.

### 8.2. Example Pairing Memory Advisor with a Safe Logger

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.client.advisor.SimpleLoggerAdvisor;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build(),
                new SimpleLoggerAdvisor(
                        SafeAiLogFields.REQUEST,
                        SafeAiLogFields.RESPONSE,
                        0
                )
        )
        .build();
~~~

Pass a **server-verified** ID on each request:

~~~java
String answer = client.prompt()
        .user("Continue the JDBC example from the previous turn.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedMemoryKey
        ))
        .call()
        .content();
~~~

This uses the Chat Memory 1.x/2.0 API. In 2.1, use Session Advisors/`MemoryAdvisor.CONVERSATION_ID` or `SessionAdvisors.session(...)` per your configuration.

**Key takeaway:** Never let a custom formatter call `request.context().toString()` just to "check if the right `conversationId` was passed". That map can expose IDs, retrieved documents, and other Advisors' internal state. Passing the right ID must be verified at the service/access-control layer using automated tests and assertions—never via raw production logs.

### 8.3. Message Count Differs from Token Count

`MessageWindowChatMemory.maxMessages(12)` caps **message count**, not token count. Two histories of 12 messages can vary dramatically in token size:

~~~text
History A: 12 messages of 30 words each.
History B: 12 messages including 2 long error files and 3 large code blocks.
~~~

Seeing `messageCount=12` in a safe log for both cases does not imply equal cost. To explain rising spend, inspect provider-reported model usage, input token counts, or a calibrated estimator (never equating characters to tokens).

### 8.4. Memory States You Cannot Infer from Logs

| Observed Log | What You Can Say | What You Cannot Claim |
| --- | --- | --- |
| `request present` | Logger saw the request at its chain position. | User owns the conversation, or memory read succeeded. |
| `messageCount=8` | Prompt at the logger contained eight messages. | `ChatMemoryRepository` stores exactly eight messages in DB. |
| `response present` | Logger received a response back through the chain. | `AssistantMessage` was committed to JDBC. |
| Missing response log | Stream cancelled/errored or logging disabled. | Model definitely never emitted content. |
| Two close response logs | Logger observed at least two responses. | Exactly two user turns occurred; tool loops repeat. |
| No DEBUG output | Log level disabled or Advisor bypassed. | Memory is definitely broken. |

### 8.5. Readback and Authoritative Sources

When you must verify "whether the previous turn was remembered", read back from the memory repository or Session event log **through an authorized service**. Never try to reconstruct history from `SimpleLoggerAdvisor` logs, since loggers may be disabled, sampled, placed upstream of memory, or skipped when streams cancel.

---

## 9. RAG, Vector Store, and Tool Calling: High-Risk Data Zones

### 9.1. Retrieval Increases Content-Logging Risk

A RAG Advisor injects retrieved results into the `Prompt`. If documents are internal or tenant-restricted, calling `request.prompt().toString()` **after** retrieval pushes those document texts into the logging platform. Even if the assistant answers safely, logging the raw prompt duplicates sensitive data.

Model:

~~~mermaid
flowchart LR
    M["ChatMemory / Session"] --> P["Prompt"]
    V["Authorized Vector Store search"] --> P
    T["Tool results"] --> P
    P --> L["SimpleLoggerAdvisor"]
    L --> A["ChatModel"]
    L -.-> D["Log allowlist metadata only"]
~~~

Enforce tenant/conversation/source filters in the Vector Store backend and verify candidate permissions **before** prompt assembly. Loggers are not access controls; unauthorized requests must be rejected much earlier.

### 9.2. What Information Can Be Logged Safely?

| Diagnostic Need | Suggested Data | Caution |
| --- | --- | --- |
| Was the retriever invoked? | `retrieval.attempted=true` / timer. | Never log raw queries containing PII. |
| Did any document clear the threshold? | Valid candidate count. | Even result counts can be sensitive in personal systems. |
| Is vector latency high? | `retrieval.durationMs`, outcome. | Avoid putting raw source IDs in metric labels. |
| Wrong collection/filter? | Filter policy code and allowlisted backend name. | Never log metadata filters holding private user/email/tenant IDs. |
| Stale candidates? | Count of documents dropped for version/tombstone. | Never log dropped document text. |
| Repeated tool loops? | Model round count, allowlisted tool names. | Tool names can also be sensitive; never log args/results. |

If compliance auditing requires tracking exact sources, build a **dedicated audit store with strict ACLs and retention**. Never use `SimpleLoggerAdvisor` debug logs as a general provenance or tool-event ledger.

### 9.3. ToolCallingAdvisor Changes How Often the Logger Runs

In Spring AI 2.1, `ToolCallingAdvisor` has default order `HIGHEST_PRECEDENCE + 300`. With `SimpleLoggerAdvisor` at default order `0`, the logger sits inside the tool loop and observes extra model invocations:

~~~text
User request (1)
  -> ToolCallingAdvisor
       -> model call #1 (requests tool)
       -> tool runs
       -> model call #2 (using tool result)
       -> model call #3 (if another round)
  -> Answer to user
~~~

DEBUG output may show three request/response pairs for **one** user turn. Count model calls using observations or version-appropriate tool-loop metrics—never by grepping logger lines.

### 9.4. Never Let Loggers Broaden Read Permissions

An operator reading logs is not automatically authorized to read documents `VectorStore` retrieved for another user. Therefore:

- The application layer checks authorization before retrieval, tools, and memory.
- `SimpleLoggerAdvisor` outputs only allowlisted metadata matching log-reader privileges.
- Observability exporters enforce separate policies: prompt/completion content logging stays off by default.
- Caches, rerankers, and traces do not retain raw results without an approved purpose.

---

## 10. Streaming: Logging Aggregated Responses, Not Individual Chunks

### 10.1. Three APIs to Distinguish

~~~java
Flux<String> textChunks = client.prompt()
        .user("Explain Spring AI streaming.")
        .stream()
        .content();

Flux<ChatResponse> modelChunks = client.prompt()
        .user("Explain Spring AI streaming.")
        .stream()
        .chatResponse();

Flux<ChatClientResponse> clientChunks = client.prompt()
        .user("Explain Spring AI streaming.")
        .stream()
        .chatClientResponse();
~~~

Types live in `org.springframework.ai.chat.model.ChatResponse`, `org.springframework.ai.chat.client.ChatClientResponse`, and Reactor `Flux`. **The three statements above create three independent streams/calls if all are subscribed**; they only illustrate API shapes—never subscribe to all three in a single request meant to bill once.

`SimpleLoggerAdvisor` operates at the `Flux<ChatClientResponse>` layer and uses an aggregator to inspect the assembled response. It is **not** a callback firing on every token or `String` text chunk.

### 10.2. Terminal Signals

| Signal/Condition | Interpretation | Guaranteed Response Log? |
| --- | --- | --- |
| `onNext` | A chunk is passing through. | Not necessarily. |
| Generation finish reason | Signal from provider/model. | Insufficient to conclude all steps succeeded. |
| `onComplete` | Flux finished normally. | Depends on aggregator/provider; not guaranteed in all cases. |
| `onError` | Flux terminated with an error. | Response log may be absent. |
| `cancel` | Subscriber stopped consuming. | Response log may be absent; provider may stop with delay. |

To measure cancellations/errors, use a lightweight custom `StreamAdvisor` with `doOnError` and `doFinally`, or a dedicated observation, **logging only safe metadata**. Never turn on raw logging inside every `doOnNext` just to "see what happened": it slows I/O and duplicates sensitive data.

### 10.3. When Clients Disconnect Before Memory Persists

A user may close a browser tab after receiving several chunks. The model may have generated text and streamed it to the UI, while `MessageChatMemoryAdvisor` or Session Advisor has not yet saved a complete reply. A missing response log never proves no message exists.

To verify:

1. Identify the request/turn via a safe application-layer correlation ID.
2. Inspect `onError`/`cancel`/timeout signals in streaming telemetry.
3. Read committed memory/session state from the repository/event log under authorization.
4. If partial responses must be saved, store an explicit `INCOMPLETE` state in your schema—never masquerade it as a full `AssistantMessage`.
5. Check retries/idempotency and tool events before concluding data was "lost".

### 10.4. Avoiding Double Subscription and Logging Side Effects

~~~java
Flux<String> result = client.prompt()
        .user("Test question")
        .stream()
        .content();

// Not recommended: separate subscription may re-invoke upstream.
result.subscribe(chunk -> logger.debug("chunk=" + chunk));
return result;
~~~

In a WebFlux controller, the extra `subscribe()` plus the HTTP framework's subscription can trigger two executions, two model calls, or duplicate side effects. Use a single Publisher with an inline observation operator (without logging raw chunks) and return it to the framework.

### 10.5. Never Call collectList().block() Just to Log

~~~java
// Avoid on true streaming paths.
String all = client.prompt()
        .user("Explain completely...")
        .stream()
        .content()
        .collectList()
        .block()
        .stream()
        .collect(Collectors.joining());
~~~

That buffers every chunk in memory and blocks until completion, destroying incremental streaming benefits. To track length or cost, use metadata/observations or bounded, policy-compliant aggregators rather than logging full text.

---

## 11. How SimpleLoggerAdvisor Differs from Micrometer Observability

### 11.1. Purpose of Each Layer

| Tool | Best For Knowing | Do Not Default To Using For |
| --- | --- | --- |
| `SimpleLoggerAdvisor` | Whether requests/responses reached an Advisor slot; allowlisted summary fields. | Storing raw history, p95 histograms, or replacing audit logs. |
| Spring AI ChatClient observation | `ChatClient` cycle duration, status, and configured advisor info. | Exposing prompts/completions by default. |
| Spring AI Advisor observations | Per-Advisor latency, order, and span relationships. | Summing nested spans into total latency. |
| ChatModel usage/metrics | Input/output tokens and tariff-based cost estimates. | Inferring persisted message counts. |
| Vector Store observation | Query/search latency and backend operation outcomes. | Verifying ACLs without checking data provenance. |
| JDBC metrics/DB tracing | Connection pool health, query latency, timeouts. | Logging SQL bindings carrying sensitive data. |
| Custom application metrics | Context size, memory read/write, rejections, errors, revocations. | Putting user IDs/keys into high-cardinality metric labels. |

Per documentation, Spring AI emits a `gen_ai.client.token.usage` metric when the model supplies usage data. Depending on model/provider and tool loops, usage may arrive late, be omitted, or not reflect every round as assumed. Never derive exact costs from chunk counts.

### 11.2. Observation Content Logging Is Disabled by Default

Commonly documented properties:

~~~properties
spring.ai.chat.client.observations.log-prompt=false
spring.ai.chat.client.observations.log-completion=false
spring.ai.chat.observations.log-prompt=false
spring.ai.chat.observations.log-completion=false
spring.ai.chat.observations.include-error-logging=false
~~~

These do not control `SimpleLoggerAdvisor`, which uses its own logger. Likewise, logs from tools, custom JDBC code, or HTTP clients represent separate paths; audit the entire application and monitoring pipeline rather than just a few Spring AI properties.

### 11.3. Do Not Sum Nested Spans

Suppose:

~~~text
ChatClient total:            820 ms
  Memory Advisor:            800 ms
    Retrieval Advisor:       710 ms
      Model call:            600 ms
~~~

Inner intervals **are already enclosed within outer intervals**. Never add 820 + 800 + 710 + 600 to report one request's latency. Inspect the trace tree, start/end timestamps, and parallel steps, or measure each stage's "self-time" when supported by your tools.

### 11.4. Distinguish Low-Cardinality from High-Cardinality Tags

Good metric tags typically look like:

~~~text
operation = "memory-read"
outcome   = "success" | "error"
backend   = "jdbc" | "redis"
~~~

Avoid attaching:

~~~text
conversationId = every distinct UUID
userEmail      = real email
prompt         = full question
sourceDocument = sensitive raw file path
~~~

Huge distinct value counts raise metric storage costs and identity exposure risk. Correlation IDs needed for debugging belong in access-controlled traces/logs, not as dimensions on every histogram.

---

## 12. Methodical Diagnostics Instead of Enabling Raw Logs

An investigation should start with a **testable hypothesis** and pick the lowest-risk measurement. Never turn on prompt/completion logging merely because you haven't figured out which field matters yet.

### 12.1. Turn Ten Is Slower Than Turn One

**Hypothesis:** History grew longer and input tokens increased.

**Measurements:** Message count at loggers before/after memory; actual token usage; `ChatMemory.get` and `ChatModel` latencies; RAG document counts and tool rounds.

**Verification:** Use a synthetic conversation of representative length with the same model/config. If message count stays flat while input tokens jump, test with **synthetic fixtures** containing long files/logs or RAG chunks—never log real prompts to guess the cause.

**Do not conclude:** `messageCount=12` alone proves Memory Advisor caused the delay; latency also depends on DB pools, network/provider, tools, or RAG.

### 12.2. Follow-Up Question Loses Context

**Hypothesis:** Memory Advisor did not run, key mismatch, window evicted older turns, or Session compaction dropped details.

**Measurements:** Authorization check outcome; Advisor registration/order; memory read success; message count; lookup status. On synthetic conversations, read back the repository/Session log directly.

**Do not do:** Print entire real histories into the logging platform. If content review is essential, use synthetic data or an authorized, retention-bounded audit tool.

### 12.3. Wrong RAG Documents Retrieved

**Hypothesis:** Faulty query rewrite, stale index, missing metadata filter, or outdated sources.

**Measurements:** Retrieval attempted flag, latency, candidate count, filter-policy version, stale/deleted candidate count, verified-source count. Use a labeled test corpus to measure Recall@K.

If an out-of-tenant candidate appears, that is a **data-layer authorization bug**; never try to patch it with a prompt instruction saying "do not cite other tenants' info".

### 12.4. One HTTP Request Triggers Multiple Model Calls

**Hypothesis:** `ToolCallingAdvisor`, retry/validation loop, or `Flux` subscribed twice.

**Measurements:** User turns, `ChatClient` invocations, `ChatModel` calls, tool executions, retry counts, and terminal signals, tied via a server-issued safe correlation ID.

One request can emit several log pairs from an order-0 `SimpleLoggerAdvisor` inside a tool loop; that does not mean multiple users submitted requests.

### 12.5. Response Appeared, Yet Next Turn Forgot It

**Hypothesis:** Stream cancellation, JDBC write failure, Session version conflict, or incomplete memory callback.

**Measurements:** Complete/error/cancel signal, memory-write outcome, database readback, commit status, request ID, and retry count. A response log from `SimpleLoggerAdvisor` **does not prove** the `AssistantMessage` was persisted.

### 12.6. Diagnostic Decision Tree

~~~mermaid
flowchart TD
    S["Quality or performance issue"] --> O{"Safe metrics/traces available?"}
    O -->|Yes| A["Isolate failing or slow step"]
    O -->|No| B["Add observations + metadata counters"]
    A --> C{"What data is missing?"}
    B --> C
    C -->|Advisor checkpoint| D["Allowlist SimpleLoggerAdvisor"]
    C -->|DB/Vector Store| E["Timer + readback test"]
    C -->|Retry/stream/tool| F["Model/tool/terminal observations"]
    C -->|Need content check| G["Synthetic fixture or authorized audit"]
    D --> H["Verify with tests"]
    E --> H
    F --> H
    G --> H
    H --> R["Disable debug, verify retention"]
~~~

---

## 13. Securing Logs in Production

### 13.1. Log Viewers May Not Be Authorized to View Memory

A single request can carry multi-user history, tool data, internal RAG docs, and system instructions. Permissions on those stores **do not transfer automatically to the logging platform**. Therefore, minimize data **before export** and govern who can read, copy, delete, or share logs.

### 13.2. Allowlists Beat Post-Serialization Redaction

~~~text
Not preferred:
  serialize everything -> regex replace password/email -> log

Preferred:
  select a few safe fields -> format numbers/enums -> log
~~~

Regexes miss secrets, media, nested tool payloads, and PII. If retaining partial content for investigations is mandatory, enforce data classification/DLP, consent or valid legal basis, strict access controls, and separate retention—never rely on demo regexes as your primary defense.

### 13.3. Controlled Correlation IDs

A server-generated ID can tie steps together:

~~~text
HTTP -> Memory read -> RAG -> ChatModel -> Tool
     -> Memory write -> HTTP response
~~~

Never use raw `conversationId`, email, or prompts as correlation IDs. In metrics, avoid turning `requestId`/`conversationId` into high-cardinality labels. Traces/logs carrying IDs need access controls and retention; a correlation ID is **not** proof of authorization.

With Reactor/WebFlux, propagate context via supported reactive mechanisms; never assume `ThreadLocal` MDC hops across every scheduler like synchronous servlets.

### 13.4. Retention Across Different Stores

| Store | Data | Policy |
| --- | --- | --- |
| ChatMemory/Session | Conversation messages/events. | Access control, TTL/window, deletion. |
| Vector Store | Embeddings, text summaries, and source metadata. | Provenance, tenant scope, derived-data deletion. |
| Central Logs | DEBUG entries, exceptions, and optional context. | Viewer ACLs, retention, encryption, deletion. |
| Tracing/Metrics | Spans/series, potentially containing IDs. | Sampling, tags, retention, payload limits. |

`ChatMemory.clear` does not automatically wipe logs/traces. Leaving raw DEBUG on creates **copies that are hard to locate or purge** when users exercise right-to-be-forgotten requests. The safest mitigation is never logging that data in the first place.

### 13.5. Toggle Policies and Export Controls

1. DEBUG may be enabled only via authorized configuration.
2. No public `showPrompt=true` endpoint exists.
3. Every running `SimpleLoggerAdvisor` instance uses a safe formatter.
4. Observability content logging stays off absent approved exceptions.
5. Log shippers, dashboards, SIEMs, and backups enforce matching ACLs and retention.
6. Never dump raw exceptions carrying unknown payloads.
7. After every Spring AI upgrade, re-verify logger names, default formatters, and Advisor ordering.

---

## 14. When SimpleLoggerAdvisor Is Not the Best Choice

### 14.1. Long Streams and Response Aggregators

`SimpleLoggerAdvisor.adviseStream` uses `ChatClientMessageAggregator` to assemble the full response before calling the formatter. That means even if your formatter prints only `"generationCount"`, the aggregator may still buffer assembled text **in temporary heap memory**. Omitting text from log files avoids persistence risks, yet heap overhead still matters under high concurrency with long streams.

When you only need chunk counts, elapsed time, and COMPLETE/ERROR/CANCEL signals, a lightweight **`StreamAdvisor` that retains zero text** is usually preferable to `SimpleLoggerAdvisor`.

### 14.2. Example StreamAdvisor Measuring Signals Without Retaining Chunks

~~~java
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import reactor.core.publisher.Flux;

public final class SafeStreamSignalsAdvisor implements StreamAdvisor {

    @Override
    public String getName() {
        return "SafeStreamSignalsAdvisor";
    }

    @Override
    public int getOrder() {
        return 10;
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request,
            StreamAdvisorChain chain
    ) {
        return chain.nextStream(request)
                .transformDeferred(source -> {
                    long start = System.nanoTime();
                    AtomicLong count = new AtomicLong();

                    return source
                            .doOnNext(chunk -> count.incrementAndGet())
                            .doFinally(signal -> {
                                long elapsedMs =
                                        (System.nanoTime() - start)
                                                / 1_000_000;

                                recordSafeMetric(
                                        signal.name(),
                                        count.get(),
                                        elapsedMs
                                );
                            });
                });
    }

    private void recordSafeMetric(
            String terminalSignal,
            long chunks,
            long durationMs
    ) {
        // App-specific: update Micrometer counter/timer.
        // Do not pass prompt, ChatResponse, or private IDs into labels.
    }
}
~~~

This is a structural example: `recordSafeMetric` must be implemented by your application. `transformDeferred` creates per-subscription state, avoiding shared `AtomicLong` fields across concurrent conversations. `doFinally` records the terminal signal without accumulating text.

**Limitation:** `chunkCount` counts emissions in this `Flux` segment, **not** token counts; cancellation does not guarantee the provider halts billing instantaneously. Across multi-round Model/Tool loops, chunk count does not equal model call count. Never add an extra `subscribe()` just to count items.

### 14.3. Timers at the Right Layer

To measure JDBC memory time, instrument `ChatMemoryRepository.findByConversationId` or Session reads/writes. To measure slow RAG searches, instrument `VectorStore.similaritySearch` or the retrieval service. To measure tokens, read model usage. A single `SimpleLoggerAdvisor` at the edge cannot decompose total latency into those layers automatically.

### 14.4. Structured Audit Events Differ from DEBUG Logs

For actions like `conversation.delete`, `memory.write.reject`, or `tenant.access.denied`, a **schema-defined audit event** with dedicated ACLs and retention is far superior to unstable formatter-driven DEBUG lines. Audits must also minimize data—never dumping entire transcripts into audit records.

---

## 15. Testing Formatter and Configuration Safety

### 15.1. Using Non-Sensitive Sentinel Strings

Create three test sentinel strings to verify zero log leakage:

~~~text
USER_ONLY_SENTINEL_47
ASSISTANT_ONLY_SENTINEL_89
CONTEXT_ONLY_SENTINEL_65
~~~

Place them inside `UserMessage`, `AssistantMessage`, and `ChatClientRequest.context()`. Goal: formatters **never** emit any sentinel, even after future code edits.

### 15.2. SafeAiLogFields Unit Test

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class SafeAiLogFieldsTest {

    @Test
    void requestSummaryDoesNotExposeUserOrContext() {
        ChatClientRequest request = new ChatClientRequest(
                new Prompt(new UserMessage("USER_ONLY_SENTINEL_47")),
                Map.of("secret", "CONTEXT_ONLY_SENTINEL_65")
        );

        String summary = SafeAiLogFields.REQUEST.apply(request);

        assertTrue(summary.contains("messageCount=1"));
        assertFalse(summary.contains("USER_ONLY_SENTINEL_47"));
        assertFalse(summary.contains("CONTEXT_ONLY_SENTINEL_65"));
    }

    @Test
    void responseSummaryDoesNotExposeAssistantText() {
        ChatResponse response = new ChatResponse(
                List.of(new Generation(
                        new AssistantMessage("ASSISTANT_ONLY_SENTINEL_89")
                ))
        );

        String summary = SafeAiLogFields.RESPONSE.apply(response);

        assertTrue(summary.contains("generationCount=1"));
        assertFalse(summary.contains("ASSISTANT_ONLY_SENTINEL_89"));
    }

    @Test
    void absentValuesDoNotTriggerRawSerialization() {
        assertEquals(
                "request=absent content=omitted",
                SafeAiLogFields.REQUEST.apply(null)
        );
        assertEquals(
                "response=absent content=omitted",
                SafeAiLogFields.RESPONSE.apply(null)
        );
    }
}
~~~

This test verifies the formatter functions—not whether DEBUG logging is active or whether logs fire at the right moments. Nor does it cover logs emitted by JDBC, provider SDKs, tracing, or external tools.

### 15.3. Integration Test with a Log Appender

With a fake `ChatModel` and test logging backend:

1. Configure a `ChatClient` using `SimpleLoggerAdvisor` with `SafeAiLogFields`.
2. Enable DEBUG on that logger class within test scope.
3. Send a prompt carrying the user sentinel; have the fake model return the assistant sentinel.
4. Capture logs using a test appender (e.g., Logback `ListAppender` if using Logback).
5. Assert expected `messageCount` / `generationCount` fields appear.
6. Assert zero captured log lines contain any sentinel.
7. Switch level back to INFO and verify zero request/response debug lines appear from that class.

**Note:** Never claim the entire system emits zero extra logs solely from checking `SimpleLoggerAdvisor`'s appender. In real apps, also test loggers for model providers, tools, RAG, exception handlers, and observation exporters.

### 15.4. Testing Order and Memory

With a synthetic conversation and Memory Advisor:

1. Place the logger outside Memory Advisor and record counts.
2. In a separate test, place the logger inside Memory Advisor and record counts.
3. Send two consecutive turns and compare.
4. Read memory back by synthetic key to verify persisted history.
5. Do not assert counts must rise by exact `N` if an Advisor uses system prompts or merges history into one message.
6. Verify neither log contains sentinels or raw internal memory keys.

### 15.5. Testing Streaming, Errors, and Tool Loops

Use a fake streaming model emitting three chunks followed by a terminal signal, plus error/cancel scenarios. Use `StepVerifier` from `reactor-test` to assert element ordering and terminal signals; with `SafeStreamSignalsAdvisor`, verify COMPLETE/ERROR/CANCEL and the chunk count received by the Advisor.

With a multi-round fake tool loop, track model invocation counts separately against user turns. Never assert each chunk equals one token, or that cancelled streams always produce an aggregator response log.

---

## 16. Measuring Performance Impact and Cost of Logging

### 16.1. Quantities to Distinguish

| Quantity | Unit | Where Measured | Pitfall to Avoid |
| --- | --- | --- | --- |
| Time-to-first-chunk | ms | WebFlux/Stream observation. | Confusing with total response duration. |
| End-to-end latency p50/p95/p99 | ms | API and `ChatClient` observations. | Summing nested spans. |
| Memory read/write latency | ms | Repository/`SessionService`. | Guessing from one Advisor DEBUG line. |
| Retrieval latency | ms | `VectorStore`/retriever. | Ignoring rerank and business lookup time. |
| Model input/output tokens | tokens | Provider usage/`ChatModel` metrics. | Converting message/chunk counts directly to tokens. |
| Model invocation count | calls | Model/Tool observations. | Treating every response log as a user turn. |
| Logging bytes per request | bytes | Test logging pipeline or log shipper. | Ignoring encoding/metadata/stack traces. |
| Log capture/export rate | events/s | Logging backend. | Leaving DEBUG on indefinitely, inflating retention. |
| Memory pressure | heap/GC | JVM metrics, test-env profilers. | Overlooking streaming logger aggregators. |

They answer **different questions**. A `SimpleLoggerAdvisor` printing `generationCount=1` does not mean the model produced one token; a small `messageCount` does not guarantee low prompt tokens; a successful request does not prove JDBC persisted.

### 16.2. Estimating Log Storage Cost

A rough capacity planning formula:

\[
\text{Storage/day} \approx \text{requests/sec} \times
\text{log events/request} \times \text{bytes/event} \times 86400
\]

With tool loops, `events/request` can exceed two. `bytes/event` also depends on timestamps, trace IDs, stack traces, and encoding. Measure beforehand using **representative synthetic data** and calibrate against aggregated metrics—never collect raw prompts to estimate size.

A 7-day retention setting does not mean "no copies remain" if logs forward to SIEMs, cold storage, or backups with different lifecycles.

### 16.3. Measuring Overhead via A/B Benchmarking

Run benchmarks under identical conditions:

~~~text
A. Without SimpleLoggerAdvisor.
B. With allowlist SimpleLoggerAdvisor, DEBUG off.
C. With allowlist SimpleLoggerAdvisor, DEBUG on.
D. Custom signal-only StreamAdvisor (for heavy streaming).
~~~

Hold synthetic prompts, model/provider (or fake model), concurrency, JVM heap, network speed, response sizes, and tool-loop rates constant. Measure p50/p95/p99 latency, allocations, GC, log throughput, and exceptions.

Differences between B and A can stem from stream aggregator logic running even when DEBUG is off; differences between C and B include formatting and appender overhead. Never benchmark a single request and conclude production is safe under peak load.

### 16.4. Choosing Appropriate Observability Tiers

- **Always-on:** Low-data metrics/traces; no prompt/completion logging.
- **Operational investigation:** Narrow-scope allowlist logger, time-boxed DEBUG, inspecting correlation/latency.
- **Content-related quality debugging:** Use synthetic datasets or controlled audit tooling; never enable global raw logging.
- **Post-investigation:** Disable DEBUG, verify stores respect retention, and add regression tests.

---

## 17. Tiered Hands-On Exercises

### Exercise A — Starting with Default Logging in a Synthetic Environment

Build a test `ChatClient` with zero real data, attach `new SimpleLoggerAdvisor()`, and enable DEBUG **in test environments only**.

1. Send a short synthetic question.
2. Observe how verbose request/response logs can be.
3. List which fields are needed for diagnostics and which must never be retained.
4. Disable DEBUG before moving to Memory Advisor exercises.
5. Explain why repeating this with real user accounts is unsafe.

**Pass:** recognize default logging as a local debug convenience, not a production data-safety policy.

### Exercise B — Switching to an Allowlist Formatter

Implement `SafeAiLogFields` from section 5.

1. Register the formatter via constructor or builder.
2. Send a prompt containing the user sentinel and return a fake response containing the assistant sentinel.
3. Verify logs show only `messageCount`, `generationCount`, and `content=omitted`.
4. Add context containing another marker; verify it stays absent.
5. Toggle DEBUG → INFO and compare behavior.
6. Temporarily change the formatter to `request.toString()` in a negative test to confirm tests catch the regression.

**Pass:** zero sentinels leak into logger output and tests catch unsafe edits.

### Exercise C — Measuring MessageWindowChatMemory Impact

Attach `MessageChatMemoryAdvisor` with `MessageWindowChatMemory.maxMessages(8)` on a test backend.

1. Generate a synthetic conversation ID authorized by a test service.
2. Send multiple turns of varying lengths.
3. Place the safe logger before vs. after the Memory Advisor in two separate tests.
4. Record message counts, input token usage, and DB read latency.
5. Inspect which messages the window evicted via repository readback.
6. Explain why `messageCount` is not `tokenCount`.

**Pass:** diagnose token growth or lost context via metrics and fixtures without logging raw history.

### Exercise D — Testing RAG and Tool Loops

Create a test Vector Store with synthetic documents carrying tenant and `sourceVersion` metadata; add a side-effect-free tool callback.

1. Attach a RAG Advisor with authorization filters.
2. Attach the safe logger at default order 0.
3. Count model calls vs. user turns.
4. Trigger a multi-round tool loop.
5. Move the logger outside the tool loop using an appropriate order for your version.
6. Verify source document texts and tool arguments never appear in logs.

**Pass:** distinguish model invocations from user turns without relaxing retrieval permissions or logging tool payloads.

### Exercise E — Cancelled Streaming

Use a fake `ChatModel` emitting chunks with delays, paired with `SafeStreamSignalsAdvisor`.

1. Let a stream complete; record duration and COMPLETE.
2. Cancel after a few chunks; record CANCEL.
3. Throw a stream error; record ERROR.
4. Compare with aggregator-backed `SimpleLoggerAdvisor` logs.
5. Read back memory/session to verify how much of the reply actually persisted.

**Pass:** never use response logs to prove memory persistence, and never buffer chunks just to record terminal signals.

### Exercise F — Auditing Production Configuration

In a staging/test environment, inventory all logging and tracing emitters:

~~~text
SimpleLoggerAdvisor
Spring AI ChatClient / ChatModel observations
Memory repository / JDBC
VectorStore / RAG / reranking
Tool callbacks
Provider SDK HTTP logging
Exception handlers
Logging appenders / SIEM / backups
~~~

For each emitter, document log level, emitted fields, viewer ACLs, retention, disable switch, and anti-leak tests. Use sentinels to verify observation settings do not accidentally log raw content.

**Pass:** prove non-`SimpleLoggerAdvisor` paths also obey policy instead of inspecting just one YAML file.

### Exercise G — Comparing Cost and Latency

Run modes A–D from section 16 across synthetic prompts, short/long responses, high concurrency, and tool loops. Measure p95 latency, peak heap, log bytes/event, and event rates. Select configurations for local debug, staging, and production.

**Pass:** justify choices using measurements, privacy, and operational needs rather than picking raw DEBUG for convenience.

---

## 18. Minimum Test Matrix

| Scenario | Required Outcome |
| --- | --- |
| DEBUG off | Zero request/response DEBUG logs from `SimpleLoggerAdvisor`. |
| DEBUG on + safe formatter | Allowlisted fields only; zero raw prompts/responses. |
| Another instance still uses defaults | Tests/config review catch it before enabling DEBUG. |
| `ChatClientRequest.context()` holds synthetic secret | Formatter prints neither context nor sentinel. |
| `UserMessage` holds sentinel | Absent from formatter and appender tests. |
| `AssistantMessage` holds sentinel | Absent from response logs. |
| System prompt holds sensitive data | Never logs entire `Prompt`. |
| Memory holds multiple turns | Count reflects Advisor position without logging prior turns. |
| Long messages with small count | Explains why input tokens can still be high. |
| RAG returns private documents | Raw chunks never logged; ACL filter runs pre-prompt. |
| `ToolCall` contains sensitive parameters | Zero raw arguments/results logged. |
| Tool loop with multiple model rounds | Log count reflects Advisor order, not multiple user turns. |
| Successful stream | Avoids per-chunk printing; records terminal metrics. |
| Errored stream | Does not mistake missing response log for skipped model call. |
| Cancelled stream | Captures CANCEL terminal; never assumes instant provider halt. |
| Double-subscribe | Detects extra model calls/duplicate side effects. |
| JDBC memory write failure | Logs/readback show true state without printing messages. |
| Missing memory key | Verifies authorization and ID without probing other keys. |
| Cross-tenant RAG | Zero unauthorized sources enter model or logs. |
| Observations content defaults | `log-prompt`/`log-completion` remain false. |
| Class-level DEBUG | Verified across all `SimpleLoggerAdvisor` instances. |
| Metric tags contain private IDs | Review rejects high-cardinality/PII labels. |
| Spring AI dependency upgrade | Re-verify APIs, default formatters, order, and regression tests. |
| Retention/deletion | Logs/traces never become an unpoliced archive of raw history. |

---

## 19. Mistakes to Avoid

**"DEBUG just prints a few harmless lines."** The default formatter can serialize rich request and response objects; inspect actual emitted data.

**"I wrote a custom formatter so it's definitely safe."** If it calls `getContents()`, `getUserMessage()`, or `toString()`, it can still expose raw text.

**"Just turn off `Spring AI observations.log-prompt`."** `SimpleLoggerAdvisor` uses its own logger; both configurations are independent.

**"Enabling DEBUG on the class only affects my safe instance."** Class-level log levels apply to every instance sharing that logger in the process.

**"Putting a logger at the start of the chain measures JDBC time."** It observes overall duration, not isolated DB/model/search latency.

**"Message count equals token count."** Message lengths vary wildly, and RAG/tools/system prompts also add tokens.

**"One log pair equals one user turn."** Tool loops and retries cause loggers inside loops to run multiple times.

**"Failed streams always emit a response log."** Aggregator callbacks depend on delivered responses; errors/cancellations often omit them.

**"A safe formatter means zero streaming overhead."** The aggregator may still assemble responses temporarily in heap.

**"Log raw first, mask with regex, and delete fast."** Raw data may already be shipped elsewhere, and regexes miss formats.

**"Clearing `ChatMemory` clears logs."** They are separate stores with independent retention and deletion workflows.

**"It's only for debugging so it doesn't need ACLs."** Log viewers are still principals requiring authorization matching the retained data.

---

## 20. Data-Controlled Deployment Checklist

- [ ] Verify exact Spring AI version and `SimpleLoggerAdvisor` package.
- [ ] State concrete diagnostic goals before adding logging.
- [ ] Use allowlist `requestToString` and `responseToString` functions.
- [ ] Never call `Prompt.toString()`, `ChatResponse.toString()`, raw context, or whole-object serializers.
- [ ] Formatters never log `UserMessage`, `AssistantMessage`, `SystemMessage`, tool args/results, or RAG chunks.
- [ ] Unit tests cover sentinels across request, response, and context.
- [ ] Integration tests verify appender/DEBUG behavior against real runtime configuration.
- [ ] Audit every instance of the class before enabling DEBUG.
- [ ] Prefer class-level log configuration over accidentally setting package-wide DEBUG.
- [ ] No public endpoint allows callers to toggle raw logging arbitrarily.
- [ ] Production DEBUG, if ever required, enforces approval, narrow scope, TTL, and change audits.
- [ ] `spring.ai.chat.client.observations.log-prompt` and `log-completion` remain false by default.
- [ ] `spring.ai.chat.observations.log-prompt` and `log-completion` remain false by default.
- [ ] No secondary paths log raw exceptions or provider payloads.
- [ ] Log viewer ACLs, encryption, retention, and export/backup controls are enforced.
- [ ] Never put emails, memory keys, or raw `conversationId` into metric labels.
- [ ] Correlation IDs are server-generated and never substitute for resource authorization.
- [ ] Understand how `getOrder()` positions the logger relative to Memory/RAG/`ToolCallingAdvisor`.
- [ ] In tool loops, never confuse model invocations with user turns.
- [ ] In streams, never treat response aggregator logs as proof of complete/cancel/error.
- [ ] Account for heap overhead from `ChatClientMessageAggregator` on long streams.
- [ ] Dedicated metrics cover memory read/write, JDBC, Vector Store, and `ChatModel`.
- [ ] Representative synthetic datasets validate quality bugs without touching real history.
- [ ] After investigations finish, disable DEBUG and confirm policy-compliant cleanup.
- [ ] Re-run anti-leak test suites whenever upgrading Spring AI or logging backends.

## 21. Self-Assessment Questions

1. Which package hosts `SimpleLoggerAdvisor`, and which Advisor interfaces does it implement?
2. Why must DEBUG be enabled to see `SimpleLoggerAdvisor` output?
3. What makes `new SimpleLoggerAdvisor()` dangerous with real conversation data?
4. What object types do `requestToString` and `responseToString` accept?
5. Why should a response formatter never call `response.getResult().getOutput().getText()`?
6. Does a formatter printing only `messageCount` prove the memory repository stores that exact count?
7. How does counting messages differ from counting tokens?
8. On the `stream()` path, what does `SimpleLoggerAdvisor` do with `ChatClientMessageAggregator`?
9. If a stream cancels, does a missing response log prove the model emitted zero tokens?
10. Why does an allowlist formatter reduce risk compared to full serialization plus regex redaction?
11. Does enabling DEBUG by class name restrict logging to only a single safe instance?
12. What position on the request and response paths does a smaller `getOrder()` produce?
13. When can an order-0 logger in Spring AI 2.1 execute multiple times for one user turn?
14. Does `MessageWindowChatMemory.maxMessages` reduce token cost at a fixed ratio?
15. Why should raw `conversationId` or `tenantId` not be logged to prove authorization?
16. Does `spring.ai.chat.client.observations.log-prompt=false` automatically silence `SimpleLoggerAdvisor` DEBUG logs?
17. Where should token usage be measured instead of counting chunks?
18. Why must nested Advisor span durations never be summed directly?
19. Where should a timer sit when diagnosing slow JDBC memory?
20. Why is a formatter-only unit test insufficient to prove an app has zero data leaks?
21. If a log viewer lacks permission to view a conversation, why is raw prompt logging a breach?
22. When a user requests history deletion, does `ChatMemory.clear` purge cloud logs and traces?
23. What can cause a stream with many chunks to emit no response log?
24. When should `SimpleLoggerAdvisor` be replaced by a zero-text terminal-signal logger?

**Answer Key:** (1) `org.springframework.ai.chat.client.advisor`, Call/Stream; (2) the logger checks `isDebugEnabled()`; (3) default formatters may print raw payloads; (4) `ChatClientRequest` and `ChatResponse`; (5) that is the sensitive completion text; (6) no; (7) message lengths vary widely; (8) aggregates the response for the log callback while forwarding chunks; (9) no; (10) raw text never enters the log string; (11) no, every instance shares that logger; (12) earlier on request, later on response; (13) tool loops/retries; (14) no; (15) IDs do not prove ownership and can identify users; (16) no; (17) `ChatModel` usage/observations; (18) overlapping spans; (19) memory repository/DB; (20) appenders, SDKs, and other loggers still exist; (21) data crosses authorization boundaries; (22) no; (23) cancel/error/disabled logging/aggregator behavior; (24) long streams and high traffic requiring lightweight metrics.

---

## 22. Official References

Consult the exact Spring AI/Spring Boot branch your application runs:

- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Logging and Stream Responses sections, using `SimpleLoggerAdvisor`, passing formatters, configuring log levels.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, `StreamAdvisor`, ordering, `ChatClient` request/response, aggregators.
- [Spring AI — SimpleLoggerAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/SimpleLoggerAdvisor.html): constructors, default formatters, `adviseCall`, `adviseStream`, `getOrder`.
- [Spring AI — SimpleLoggerAdvisor.Builder Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/SimpleLoggerAdvisor.Builder.html): configuring request/response formatters and order.
- [Spring AI — Advisors and Memory in ChatClient (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/chatclient/advisors.html): default `SimpleLoggerAdvisor` placement in tool loops, deprecated Chat Memory.
- [Spring AI — Writing an Advisor (2.1)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/advisors/custom.html): `ChatClientMessageAggregator` and custom `StreamAdvisor`.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): `ChatClient`/Advisor/`ChatModel`/Vector Store observations, token usage, and content-logging flags.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, Memory Advisors.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): Session event log, active view, compaction, and differences from legacy Chat Memory.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool callbacks, tool loops, and data that can enter prompts.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): `Flux`, subscriptions, terminal signals, `transformDeferred`, and thread scheduling.
- [Micrometer — Documentation](https://docs.micrometer.io/micrometer/reference/): metric tags, tracing, and observability design.

### Key Takeaways

**`SimpleLoggerAdvisor` is helpful for confirming whether `ChatClient` requests/responses pass a point in the Advisor chain, but never use it as a full conversation recorder.** Enable DEBUG under tight control, use allowlist formatters outputting minimal metadata, understand ordering relative to Memory/RAG/`ToolCallingAdvisor`, distinguish logging from metrics, tracing, and committed memory state, and weigh aggregator overhead on long streams. Permissions for reading conversations, Vector Stores, tools, and deleting data **do not automatically propagate to centralized logs**. A well-monitored system diagnoses problems **without copying private user data into logs**.
