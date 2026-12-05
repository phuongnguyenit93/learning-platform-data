# Broken Tool Chains Caused by Missing Intermediate Messages

> **Chapter:** Troubleshooting  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Scope:** Investigating and fixing missing, misordered, or uncorrelated `AssistantMessage`s with tool calls and `ToolResponseMessage`s in Spring AI. Combines `ChatClient`, `MessageChatMemoryAdvisor`, `ChatMemoryRepository`, `ToolCallingAdvisor`, Session Memory, and streaming paths to preserve context, control cost, protect privacy, and maintain consistency.

## 1. Scenario: The Model Errors Even Though the Tool Executed

A Spring AI tutor is asked:

> “Check my progress and recommend the next Java lesson.”

The app needs to call `getCourseProgress`, receive its result, and return that result to the model. On the first call, the user gets the right answer. Yet when continuing the conversation or restoring history after restart, the provider returns an error about tool message structure, or the bot behaves as if it never called the tool.

The cause may not be in tool business logic. The message sequence the model expects to see is:

~~~text
1. USER       "Check my progress"
2. ASSISTANT  tool_call(id=call_17, name=getCourseProgress, args={...})
3. TOOL       tool_result(id=call_17, data={"completed":7,"total":10})
4. ASSISTANT  "You have completed 7/10 lessons..."
~~~

If history only retains:

~~~text
1. USER       "Check my progress"
2. ASSISTANT  tool_call(id=call_17, name=getCourseProgress, args={...})
3. ASSISTANT  "You have completed 7/10 lessons..."
~~~

then the **tool result was lost**; the model sees an unanswered tool request. Strict providers validate this and reject the prompt. The reverse breaks too: a `TOOL result` left behind without a preceding `ASSISTANT tool_call`.

**However, make a key distinction:** history containing only `USER` and `ASSISTANT final` (missing the entire tool-call/tool-result pair) **can be completely valid**. By default, Spring AI does not persist intermediate tool messages into the legacy `ChatMemoryRepository`. That reduces recall of detailed tool outputs, yet by itself **does not mean the prompt is structurally invalid**.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish tool calls, tool results, final answers, and incomplete streaming content.
2. Recognize broken tool chains caused by missing intermediate messages, lost IDs, wrong roles, or wrong ordering.
3. Distinguish **internal per-turn history inside ToolCallingAdvisor** from **cross-turn persistence in ChatMemoryRepository**.
4. Determine the impact of Advisor ordering and internal conversation history modes.
5. Verify tool-message serialization support across JDBC, Mongo, InMemory, Redis, Neo4j, and Session Memory.
6. Analyze missing data after window eviction, compaction, metadata filters, and migrations.
7. Write Java tests to detect orphaned calls, orphaned results, duplicate IDs, and incomplete turns.
8. Organize round-trip testing with mock models, real repositories, and multi-turn ChatClient calls.
9. Handle resuming after confirmation, `returnDirect` tools, streaming cancellation, and failing tools.
10. Recover safely when history is corrupted **without re-running side-effecting tools**.
11. Reduce logging of sensitive content while controlling tokens and per-conversation-ID concurrency.

## 2. Two Meanings of “Missing” With Very Different Severities

| Case | Example stored history | Consequence |
| --- | --- | --- |
| **Intermediates omitted by design** | `USER → ASSISTANT final` | Chat continues normally; old tool exchange cannot be replayed verbatim |
| **Missing result while call remains** | `ASSISTANT call(a) → ASSISTANT final` | Prompt usually invalid; provider may reject |
| **Missing call while result remains** | `TOOL result(a)` | Orphaned tool response; usually invalid |
| **Mismatched ID** | `call(a) → result(b)` | Correlation mismatch |
| **One of several results missing** | `call(a,b) → result(a)` | One call remains unanswered |
| **Wrong order** | `TOOL result(a) → ASSISTANT call(a)` | Violates causal ordering |
| **Duplicated message after retry** | `call(a) → result(a) → result(a)` | Extra tool result or duplicate execution |
| **Window cut mid-turn** | View starts at `TOOL result(a)` | Prompt broken solely by truncation |
| **Awaiting confirmation** | `ASSISTANT call(a)` with no result yet | May be a **valid waiting state in event log**, not to be replayed as a completed tool turn |

**Diagnostics must begin by inspecting the actual prompt sent to the model**, not just database rows. A repository may store full events while a prompt view filters or compacts them before sending.

### 2.1. Common Provider Error Examples

Messages vary by provider and version, often conveying:

~~~text
HTTP 400 / invalid request
tool message has no preceding assistant tool call

HTTP 400 / invalid messages
assistant tool_calls must be followed by tool responses
for each tool_call_id

Invalid role sequence / orphan tool result
~~~

These lines are **paraphrases of common error categories**, not guaranteed verbatim messages from any single provider. When triaging, check HTTP status/error category, message count/roles, and correlation IDs before assuming the model “doesn't support tools”.

### 2.2. Business Logic Errors vs. Message Chain Errors

If a tool executes and returns `{"status":"not_found"}` with valid result structure, that is a business result for the model to handle. If the tool throws before the framework obtains a result, that is an **execution error**, which may leave an unclosed tool call depending on app handling. If the result was saved yet its ID changed during serialization, that is a **message integrity bug**.

Never “fix” a broken tool message by disabling permission checks or converting `TOOL` into `USER` just so the provider accepts the prompt. That breaks semantics and risks elevating tool output into user/control instructions.

## 3. Correct Tool Calling Flow in Spring AI

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Learner
    participant C as ChatClient
    participant A as ToolCallingAdvisor
    participant M as ChatModel
    participant T as ToolCallback
    U->>C: Question
    C->>A: Request + history
    A->>M: USER + tool definitions
    M-->>A: ASSISTANT tool_call(id=a)
    A->>T: Execute getCourseProgress(args)
    T-->>A: Tool result(id=a)
    A->>M: USER, ASSISTANT call(a), TOOL result(a)
    M-->>A: ASSISTANT final answer
    A-->>C: Final response
    C-->>U: Answer
~~~

`ToolCallingAdvisor` orchestrates a model → tool → model loop. Whenever the model emits a tool call, the application/tool manager executes `ToolCallback` and returns the result to the model. **The LLM never calls tool APIs directly**: that is the Spring AI application's responsibility.

On Spring AI 2.1's default path, `ToolCallingAdvisor` maintains intermediate conversation history **internally within the current turn's loop**. An outer Memory Advisor sees only the final outcome, not every intermediate step.

### 3.1. Minimal Message Structure

| Java type | `MessageType` | What must be preserved |
| --- | --- | --- |
| `UserMessage` | `USER` | User text and scoped media/metadata |
| `AssistantMessage` with `toolCalls` | `ASSISTANT` | `tool_call.id`, `type`, `name`, `arguments` |
| `ToolResponseMessage` | `TOOL` | Linked call ID, tool name, result |
| `AssistantMessage` final | `ASSISTANT` | Final explanation or designed state |

**A tool-calling message need not carry assistant text.** An `AssistantMessage` holding only tool calls with null/empty `getText()` is still meaningful and **must never be dropped merely for lacking text**.

### 3.2. Multiple Tool Calls in One Turn

~~~text
USER "Find progress and study schedule"
ASSISTANT tool_calls:
    id=a, name=getCourseProgress
    id=b, name=getStudySchedule
TOOL results:
    id=a, name=getCourseProgress
    id=b, name=getStudySchedule
ASSISTANT final "You completed 7/10 lessons. Next schedule..."
~~~

`name` alone is insufficient for correlation because one tool can be called multiple times with different arguments. When the provider supplies IDs, **use the tool-call ID as the correlation key**. If a provider omits IDs, define an explicit contract and test the real implementation; never invent IDs during replay without updating the entire chain under a verified policy.

## 4. Roles of MessageChatMemoryAdvisor and ToolCallingAdvisor

This is a major source of confusion during debugging. In Spring AI 2.1:

- `MessageChatMemoryAdvisor` defaults to order `Ordered.HIGHEST_PRECEDENCE + 200`.
- `ToolCallingAdvisor` defaults to `HIGHEST_PRECEDENCE + 300`.
- Lower order numbers wrap **outside**; higher order numbers sit **inside** the tool loop.
- By default, the Memory Advisor reads history once and writes `USER`/`ASSISTANT final` after the tool loop finishes.
- `ToolCallingAdvisor` retains `ASSISTANT tool_call → TOOL result` internally within the turn so the model keeps context across rounds.

~~~mermaid
flowchart TD
    CLIENT["ChatClient"]
    OUTER["MessageChatMemoryAdvisor (+200)"]
    LOOP["ToolCallingAdvisor (+300)"]
    MODEL["ChatModel"]
    TOOL["ToolCallback"]
    STORE[("ChatMemoryRepository")]
    CLIENT --> OUTER
    OUTER -->|Reads history at start of turn| STORE
    OUTER --> LOOP
    LOOP --> MODEL
    MODEL -->|Tool call| LOOP
    LOOP --> TOOL
    TOOL -->|Tool result| LOOP
    LOOP -->|Next model round| MODEL
    LOOP -->|Final answer| OUTER
    OUTER -->|Saves USER + final ASSISTANT| STORE
~~~

### 4.1. Is Omitting Intermediates by Default a Bug?

**Not necessarily.** The default path is designed for compatibility with `ChatMemoryRepository` backends that support only simple user/assistant messages. As long as `ToolCallingAdvisor` forwards tool results within the **active turn**, the model uses tools successfully.

**Missing functionality** occurs when business requirements demand:

- Auditing exact tools called in previous turns.
- Resuming a workflow paused awaiting confirmation.
- Reading prior tool outputs to avoid re-invoking expensive actions.
- Debugging tool steps across restarts.
- Providing the full tool transcript to the model on subsequent turns.

In those cases, saving only the final message falls short and requires changing storage/session architecture—**not simply increasing `maxMessages`**.

### 4.2. Safe Default Configuration for Legacy ChatMemory

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory)
                        .build())
        .build();
~~~

`chatModel` and `chatMemory` are application-configured beans. `ChatClient` auto-registers one `ToolCallingAdvisor` in Spring AI 2.1 unless disabled by config. **Never manually register a second tool advisor** without clear intent and registration control.

Every call using memory must pass an authorized ID:

~~~java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String answer = chatClient.prompt()
        .user("Check Spring AI course progress")
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID,
                verifiedConversationId))
        .call()
        .content();
~~~

`verifiedConversationId` is a key checked by the backend for owner/tenant access—never an arbitrary ID a user chooses to read someone else's history.

## 5. Repositories Without Tool-Message Support: Data Vanishes on Save

Every `ChatMemoryRepository` shares an interface, not identical serialization capabilities.

Per Spring AI 2.1 documentation:

| Repository | Persists full tool calls and tool responses? | Recommendation |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | Listed as supported in docs | Tests/demos only; does not survive restarts |
| `RedisChatMemoryRepository` | Listed as supported in docs | Test format, TTL, version |
| `Neo4jChatMemoryRepository` | Listed as supported in docs | Test mapping/provider parts |
| `JdbcChatMemoryRepository` | **No**; filters tool messages on save | Use outside tool loop only or move to Session Memory/JDBC |
| `MongoChatMemoryRepository` | **No**; filters similarly | Do not expect tool history round-trips |
| `CassandraChatMemoryRepository` | **No** per docs | Do not place inside tool loop if tool transcript is needed |
| Custom repository | Must prove via tests | Round-trip all roles, parts, metadata |

Specifically with JDBC/Mongo/Cassandra, `AssistantMessage`s containing tool calls and `ToolResponseMessage`s can be **silently filtered out** on save. Thus:

~~~text
Before repository.saveAll:
  USER
  ASSISTANT [tool_call id=a]
  TOOL      [result id=a]
  ASSISTANT [final answer]

After repository.findByConversationId (JDBC/Mongo/Cassandra):
  USER
  ASSISTANT [final answer]
~~~

This does not produce an orphaned tool result because **both call and result were dropped**, yet it loses replay/audit capability. Only if a custom pipeline/serializer filters one side does an **invalid** sequence arise.

### 5.1. Do Not Assume Save Success Means Complete Data

`chatMemory.add(id, messages)` or `repository.saveAll(id, messages)` succeeding does not prove every message subtype was retained. **Read back from the actual backend** and check counts by role and tool link.

In JDBC, `sequence_id` preserves ordering among messages **that were kept**; it cannot recover tool messages that were filtered out.

### 5.2. Quick Check Without Calling an LLM

Build a `Message` list containing `UserMessage`, a tool-call `AssistantMessage`, `ToolResponseMessage`, and a final assistant message. Save via the target repository, then call `findByConversationId` or `ChatMemory.get(id)` and verify:

- Did all messages survive?
- Is there an `ASSISTANT` with `getToolCalls()`?
- Is there a `TOOL` message with matching IDs?
- Was any metadata lost or text altered?
- Did window eviction alter ordering?

**Separate direct repository tests from `MessageWindowChatMemory` tests** because windowing can evict messages; mixing them conflates eviction with serializer drops.

## 6. Losses During History Trimming, Compaction, or Message Filtering

Even a repository storing complete tool messages can emit a **broken prompt view** if trimmed mid-turn.

~~~text
Full log:
  U1 -> A(call a) -> TOOL(result a) -> A(final)
  U2 -> A(final)

Broken view from taking "last 4 messages":
  TOOL(result a) -> A(final) -> U2 -> A(final)
~~~

The view starts with an orphaned `TOOL result`. Conversely, keeping the assistant call while a filter strips all `MessageType.TOOL` messages leaves an unanswered call.

### 6.1. Sound Trimming Rules

- Trim on **turn boundaries**, never slicing between a call and its result.
- If one turn exceeds the context limit, **summarize a completed turn** or drop the whole turn rather than leaving just the tool result.
- Track a map of call IDs awaiting results; simply checking `callCount == resultCount` is insufficient.
- Preserve source metadata and distinguish successful results, error results, and missing results.
- Never elevate a tool summary into a high-privilege `SystemMessage`.

`MessageWindowChatMemory` and Session Memory implement turn-aware windowing/compaction in supporting versions; if building a custom `ChatMemory` or slicing with `subList(...)`, enforce this invariant yourself.

### 6.2. Why Vector/RAG topK Cannot Fix This

`VectorStoreChatMemoryAdvisor` retrieves similar text and injects it into the prompt, mostly as system context. It **does not** reconstruct `ASSISTANT tool_call` or `TOOL result` roles with exact correlation IDs.

Therefore, **never treat Vector Store as a complete tool transcript** just because it recalls “tool returned 7/10”. Semantic memory and tool history are distinct data classes with different costs, retention, and permissions.

### 6.3. Never Fix by Simply Raising maxMessages

If the repository dropped `TOOL` on save, raising `maxMessages(10)` to `maxMessages(50)` only retains more supported messages; **it cannot resurrect messages never saved**. If the bug is a faulty view filter slicing mid-turn, widening the window only masks the bug on short chats and still breaks on longer conversations.

## 7. Diagnose by Data Flow, Not Hunches

A practical investigation flow:

~~~mermaid
flowchart TD
    ERR["Model/provider reports tool-message error"]
    A["Verify conversation ID + ACL"]
    P["Inspect authorized prompt structure trace"]
    DEC{"Pair missing in prompt?"}
    NO["Check tool execution / other provider issues"]
    S["Compare before vs. after repository"]
    REPO{"Lost on save?"}
    B["Switch repository / Session Memory"]
    ADV["Check Advisor order, loop, filters"]
    CUT["Check window / stream / confirmation"]
    FIX["Add round-trip + contract tests"]
    ERR --> A --> P --> DEC
    DEC -->|No| NO
    DEC -->|Yes| S --> REPO
    REPO -->|Yes| B --> FIX
    REPO -->|No| ADV --> CUT --> FIX
~~~

Evidence collection order:

1. **Which turn failed?** Did tool calls happen in the current turn or during replay of old history?
2. **Where did the error originate?** HTTP provider validation, tool callback exception, `ChatMemoryRepository`, or app code?
3. **Does the real input prompt** contain `ASSISTANT call`/`TOOL result` in valid order?
4. **Did the pre-request memory snapshot** contain intact pairs?
5. **Did data right before save** contain intact pairs?
6. **Did data read back from the repository** contain intact pairs?
7. **Do Advisor order** and internal history match the intended model?
8. **Did filters/compaction/windowing** strip one half?
9. **Did streaming/confirmation/retries** produce an incomplete turn?
10. **Did concurrent requests** overwrite the snapshot with a stale `saveAll`?

**Never log raw tool arguments/results or full production prompts** to investigate. Log minimal counts, roles, masked IDs, call/result counts, terminal states, Advisor orders, and error categories behind proper trace ACLs.

## 8. Java: Inspecting History Structure Without Exposing Content

Diagnostics should **count structure**, not print entire messages.

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;

public final class ToolTranscriptDiagnostics {

    private ToolTranscriptDiagnostics() {
    }

    public static void printStructure(List<Message> history) {

        for (int index = 0; index < history.size(); index++) {
            Message message = history.get(index);

            int callCount = 0;
            int resultCount = 0;

            if (message instanceof AssistantMessage assistant) {
                callCount = assistant.getToolCalls().size();
            }

            if (message instanceof ToolResponseMessage tool) {
                resultCount = tool.getResponses().size();
            }

            System.out.printf(
                    "index=%d role=%s callCount=%d resultCount=%d%n",
                    index,
                    message.getMessageType(),
                    callCount,
                    resultCount);
        }
    }
}
~~~

Sample output:

~~~text
index=0 role=USER callCount=0 resultCount=0
index=1 role=ASSISTANT callCount=2 resultCount=0
index=2 role=TOOL callCount=0 resultCount=1
index=3 role=ASSISTANT callCount=0 resultCount=0
~~~

One call lacks its result. Still, never rely on counts alone: if both counts equal 2 yet IDs differ, history is still invalid.

### 8.1. Reading Memory After Authorization Verification

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class MemoryInspectionService {

    private final ChatMemory memory;
    private final ConversationAccessService access;

    public MemoryInspectionService(
            ChatMemory memory,
            ConversationAccessService access) {
        this.memory = memory;
        this.access = access;
    }

    public void inspect(
            AuthenticatedActor actor,
            String requestedConversationId) {

        String verifiedId =
                access.requireReadAccess(
                        actor,
                        requestedConversationId);

        List<Message> stored = memory.get(verifiedId);
        ToolTranscriptDiagnostics.printStructure(stored);
    }
}

// Application-defined interfaces/records:
record AuthenticatedActor(
        String tenantId, String userId) {
}

interface ConversationAccessService {
    String requireReadAccess(
            AuthenticatedActor actor,
            String requestedConversationId);
}
~~~

`MemoryInspectionService` illustrates an **application diagnostic class**. It cannot directly capture prompts inside each iteration of `ToolCallingAdvisor`; inspecting those requires authorized, redacted observability/hooks. Reading `memory.get(...)` on the default path shows user/final assistant without intermediate messages by design.

### 8.2. Four Boundaries to Measure Separately

| Boundary | Verification question |
| --- | --- |
| First model response | Did the model request tools with ID, name, and arguments? |
| Tool manager | Was the tool invoked? Did it produce a result ID, error state, or `returnDirect`? |
| Next-iteration model prompt | Are tool request and result both present in the right order? |
| Storage / next-turn prompt view | What did the repository retain? Did the view slice off one half? |

If the error occurs **within the same turn**, inspect the tool loop or custom Advisors before blaming `ChatMemoryRepository`, since default `ToolCallingAdvisor` manages intermediate history internally for that turn.

## 9. Java: Validator Detecting Mismatched Tool Calls/Results

A transcript-level validator catches malformed sequences **before** sending them back to the model. The example below requires non-blank tool call IDs, one result per ID, matching names, and responses arriving after calls; this is a **strict policy for completed transcripts**.

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

public final class ToolTranscriptValidator {

    private ToolTranscriptValidator() {
    }

    public static void requireComplete(List<Message> ordered) {

        Map<String, String> pending = new HashMap<>();
        Set<String> seenIdsInTurn = new HashSet<>();

        for (int index = 0; index < ordered.size(); index++) {
            Message m = ordered.get(index);

            if (m instanceof UserMessage) {
                if (!pending.isEmpty()) {
                    throw new IllegalStateException(
                            "New turn started with pending tool calls");
                }
                seenIdsInTurn.clear();
            }

            if (m instanceof AssistantMessage assistant) {

                List<AssistantMessage.ToolCall> calls =
                        assistant.getToolCalls();

                if (!pending.isEmpty()) {
                    throw new IllegalStateException(
                            "Assistant arrived before tool results");
                }

                for (AssistantMessage.ToolCall call : calls) {

                    if (call.id() == null || call.id().isBlank()
                            || call.name() == null
                            || call.name().isBlank()) {
                        throw new IllegalStateException(
                                "Tool call missing id/name");
                    }

                    if (!seenIdsInTurn.add(call.id())) {
                        throw new IllegalStateException(
                                "Duplicate tool-call id in turn");
                    }

                    pending.put(call.id(), call.name());
                }
            }

            if (m instanceof ToolResponseMessage toolResponse) {

                for (ToolResponseMessage.ToolResponse result :
                        toolResponse.getResponses()) {

                    if (result.id() == null
                            || result.id().isBlank()) {
                        throw new IllegalStateException(
                                "Tool result missing id");
                    }

                    String expectedName =
                            pending.remove(result.id());

                    if (expectedName == null
                            || !expectedName.equals(result.name())) {
                        throw new IllegalStateException(
                                "Orphan or mismatched tool result");
                    }
                }
            }
        }

        if (!pending.isEmpty()) {
            throw new IllegalStateException(
                    "Unanswered tool calls: " + pending.size());
        }
    }
}
~~~

### 9.1. Limitations of the Sample Validator

- Fits **completed** transcripts using the legacy text-oriented tool call/result view with valid IDs.
- A call **paused awaiting approval** legitimately has a pending call; do not run a strict completion validator against it as if it were finished.
- Some providers may not issue IDs in the same way; use a dedicated correlation policy rather than fabricating random IDs on recovery.
- `ToolResponseMessage.getResponses()` is a text-oriented legacy view; for rich `ToolResultPart`, media, `isError`, or `OpaquePayload`, inspect `getParts()/getResults()` and part-level codecs.
- The validator checks neither tool authorization, execution success, nor side effects.
- Test ordering and completeness of the **actual history slice sent to the model**, not only raw storage.

### 9.2. Never Patch a Broken Transcript by Fabricating Results

An **unsafe** example:

~~~java
// NOT RECOMMENDED:
// If a result is missing, fabricate ToolResponseMessage("success")
// so the provider stops throwing errors.
~~~

A fake “success” result convinces the model that accounts were updated, emails sent, or files deleted with zero evidence. Proper recovery isolates incomplete turns or records an **explicit, sourced** “no result recorded” status rather than inventing business outcomes.

## 10. Testing the Validator With JUnit 5

These tests make no provider calls and need no embeddings. First build a small transcript with two tool calls.

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

public final class ToolTranscriptFixtures {

    private ToolTranscriptFixtures() {
    }

    public static List<Message> validTurn() {

        return List.of(
                new UserMessage("Check progress and schedule"),
                AssistantMessage.builder()
                        .toolCalls(List.of(
                                new AssistantMessage.ToolCall(
                                        "call-a", "function",
                                        "getProgress",
                                        "{\"courseId\":\"spring-ai\"}"),
                                new AssistantMessage.ToolCall(
                                        "call-b", "function",
                                        "getSchedule",
                                        "{\"courseId\":\"spring-ai\"}")))
                        .build(),
                ToolResponseMessage.builder()
                        .responses(List.of(
                                new ToolResponseMessage.ToolResponse(
                                        "call-a",
                                        "getProgress",
                                        "{\"completed\":7,\"total\":10}"),
                                new ToolResponseMessage.ToolResponse(
                                        "call-b",
                                        "getSchedule",
                                        "{\"next\":\"JDBC\"}")))
                        .build(),
                new AssistantMessage(
                        "You have completed 7/10 lessons.")
        );
    }
}
~~~

### 10.1. Testing a Valid Turn

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

import org.junit.jupiter.api.Test;

class ToolTranscriptValidatorValidTest {

    @Test
    void acceptsPairedToolMessages() {

        assertDoesNotThrow(() ->
                ToolTranscriptValidator.requireComplete(
                        ToolTranscriptFixtures.validTurn()));
    }
}
~~~

### 10.2. Testing One Missing Result

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

class ToolTranscriptValidatorMissingResultTest {

    @Test
    void rejectsOneOfTwoMissingResults() {

        List<Message> broken = List.of(
                new UserMessage("Check two sources"),
                AssistantMessage.builder()
                        .toolCalls(List.of(
                                new AssistantMessage.ToolCall(
                                        "a", "function", "first", "{}"),
                                new AssistantMessage.ToolCall(
                                        "b", "function", "second", "{}")))
                        .build(),
                ToolResponseMessage.builder()
                        .responses(List.of(
                                new ToolResponseMessage.ToolResponse(
                                        "a", "first", "ok")))
                        .build(),
                new AssistantMessage("Done"));

        assertThrows(
                IllegalStateException.class,
                () -> ToolTranscriptValidator
                        .requireComplete(broken));
    }
}
~~~

### 10.3. Testing an Orphaned Result

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

class ToolTranscriptValidatorOrphanTest {

    @Test
    void rejectsResultWithoutRequest() {
        List<Message> broken = List.of(
                new UserMessage("Check progress"),
                ToolResponseMessage.builder()
                        .responses(List.of(
                                new ToolResponseMessage.ToolResponse(
                                        "missing-call",
                                        "getProgress",
                                        "{\"completed\":7}")))
                        .build());

        assertThrows(
                IllegalStateException.class,
                () -> ToolTranscriptValidator
                        .requireComplete(broken));
    }
}
~~~

Add tests for mismatched names, duplicate IDs, tool response preceding its request, consecutive tool calls while prior results remain pending, and two-turn transcripts holding only user/final assistant. **Never test only the happy path** that fails to reproduce production issues.

## 11. Configuration When Full Tool Transcript Persistence Is Desired

If memory needs to observe tool steps **inside the loop** and the repository supports them fully, order the Memory Advisor after `ToolCallingAdvisor`. In Spring AI 2.1, the auto-registered `ToolCallingAdvisor` automatically adjusts internal history when it detects a Memory Advisor inside the loop; if configuring the tool advisor manually, ensure **two independent copies of history** are not kept.

### 11.1. Memory Advisor Inside the Tool Loop

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.core.Ordered;

MessageChatMemoryAdvisor insideLoop =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .order(
                        Ordered.HIGHEST_PRECEDENCE + 400)
                .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(insideLoop)
        .build();
~~~

Here:

- `chatMemory` must use a compatible repository, such as InMemory/Redis/Neo4j per docs.
- Keep **one** manager of tool-loop history; never add a second custom Advisor duplicating writes.
- `ChatClient` manages one auto-registered `ToolCallingAdvisor` unless disabled. Do not manually register a duplicate triggering a single-`ToolAdvisor` error.
- This example uses `.order(...)` per the 2.1 `MessageChatMemoryAdvisor.Builder` Javadoc; some upgrade notes show older method names. Check the Javadoc for your resolved BOM.
- `advisorOrder` sets where the Advisor runs; it does not upgrade a repository's serialization capabilities.

### 11.2. When Manually Configuring ToolCallingAdvisor

~~~java
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;

ToolCallingAdvisor toolAdvisor =
        ToolCallingAdvisor.builder()
                .disableInternalConversationHistory()
                .build();
~~~

**Use this only when replacing the default tool advisor**, never accidentally registering a parallel duplicate. Rationale: once an in-loop Memory Advisor saves/rebuilds intermediate messages, `ToolCallingAdvisor` must not also append its own internal history on top.

In recent versions, `DefaultChatClient` enforces a single `ToolAdvisor` in the chain; registering a duplicate yields an explicit config error rather than running two loops silently. Prefer default auto-registration unless you have special requirements.

### 11.3. Why Not Use JDBC ChatMemoryRepository Here?

With memory inside the loop, each iteration sends `ASSISTANT tool_call` and `TOOL result` to the repository. Legacy `JdbcChatMemoryRepository` **filters out both message types**, leaving only the final text on the next turn—missing the goal of a full transcript despite the right Advisor order.

**Proper JDBC alternative:** **Session Memory** with `JdbcSessionRepository`, or a custom event store preserving full roles, ordered parts, metadata, and link IDs.

## 12. Session Memory: Solution for Full Tool Logs

Spring AI 2.1 introduces **Session Memory** replacing the legacy ChatMemory API. Unlike a flat message snapshot, a session maintains an **append-only event log** and a separate **prompt view**. Compaction/windowing updates the view without deleting the underlying event log immediately.

Two Advisors collaborate:

| Component | Default position | Role |
| --- | --- | --- |
| `SessionTurnAdvisor` | Outside tool loop, order +200 | Manages the whole turn, special tool-loop exits, and compaction |
| `ToolCallingAdvisor` | Order +300 | Executes the model/tool loop |
| `SessionMemoryAdvisor` | Inside tool loop, order +1000 | Loads prompt view and saves tool calls/results and model replies per round |

### 12.1. Configuring SessionAdvisors

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService)
                        .build())
        .build();

String answer = client.prompt()
        .user("Check Java progress")
        .advisors(
                SessionAdvisors.session(verifiedSessionId))
        .call()
        .content();
~~~

`sessionService` is backed by `InMemorySessionRepository` for tests or `JdbcSessionRepository` for production, depending on requirements and Spring AI starters. This illustrates the 2.1 API; align imports with your BOM. You can also pass `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY` instead of `SessionAdvisors.session(...)`.

### 12.2. Session Memory Still Must Handle Corrupted Prompt Views

Per Spring AI 2.1 Session ChatClient Integration docs:

- **Turn-boundary windowing:** views never slice between a turn's tool call and its result.
- **Read guard:** detects an assistant tool call missing its result or a tool result lacking its call; drops the inconsistent fragment from the **prompt view** and logs a warning.
- **Write side:** tool calls and results must be saved as structured messages in the log.
- **Unanswered calls:** a turn may pause awaiting confirmation or fail mid-way; `SessionTurnAdvisor` handles marking unanswered calls for the next turn.
- **Concurrency:** docs warn against running two concurrent calls on the same session when they could interleave events; applications should serialize requests per session.

**A read guard does not repair lost source data.** It simply prevents sending broken prompts to the model. A tool that executed without its result being saved still requires investigation; never assume the tool never ran.

### 12.3. When Migration Cannot Recover History

If legacy `JdbcChatMemoryRepository` filtered out tool messages for months, switching to Session Memory **cannot resurrect** tool calls/results that were never persisted. Migration must distinguish:

1. Which records remain complete.
2. Turns with final text yet no tool transcript, retained as summarized history only.
3. Incomplete turns requiring explicit status.
4. Past side effects reconciled via business systems or authorized audit logs.
5. New post-migration history recorded via Session Memory with proper schema, IDs, and ACLs.

## 13. Streaming: Fragments Are Not Complete Tool Calls

Streaming makes “missing intermediate messages” harder to spot. Providers can stream tool call arguments piece by piece, for example:

~~~text
Chunk 1: ToolCallPart PARTIAL, id=a, name=getProgress, args="{\"course"
Chunk 2: ToolCallPart PARTIAL, id=a, name=getProgress, args="Id\":\"spring"
Chunk 3: ToolCallPart PARTIAL, id=a, name=getProgress, args="-ai\"}"
Final chunk: ToolCallPart COMPLETE, id=a, name=getProgress,
             args="{\"courseId\":\"spring-ai\"}"
~~~

Individual fragments are usually **invalid JSON** and **must not execute as standalone tool calls**. Spring AI 2.1 provides `ToolCallPart` and `StreamingParts`; partial tool calls are distinguished explicitly, and legacy `AssistantMessage.getToolCalls()`/`hasToolCalls()` do not treat partials as complete calls.

### 13.1. Why Watching stream().content() Alone Is Insufficient

`ChatClient.prompt().stream().content()` yields **text deltas**. Tool-call argument fragments carry no display text, so text chunk counts do not reflect tool calls.

To inspect part types, examine `.stream().chatResponse()` and `Generation`/`MessagePart`s, separating partial from complete parts per your API version.

**Never write each argument fragment to ChatMemoryRepository as a complete tool-calling `AssistantMessage`.** If a stream cancels after chunk 2, a half-formed JSON call must never be replayed to invoke a tool.

### 13.2. Bugs From Faulty Custom Aggregation

A custom pipeline can fail like this:

~~~text
Model emits partial call(a)
  -> custom StreamAdvisor stores it as complete call(a)
  -> model stream is cancelled
  -> no ToolResponseMessage(a)
  -> next request replays orphan call(a)
  -> provider rejects prompt
~~~

Spring AI 2.1 changed partial streaming mechanics to prevent an earlier failure mode. Upgrade notes report that `streamToolCallResponses(...)` was **removed** because streaming intermediate tool-call responses downstream previously risked Memory Advisors saving a tool request without its paired tool response.

Do not recreate that old behavior by writing a `StreamAdvisor` that persists partial chunks. Track UI progress **separately** from replayable transcript records.

### 13.3. Testing Three Outcomes

| Scenario | What to verify |
| --- | --- |
| Model completes, tool returns result | Only valid complete tool call + result saved/replayed |
| Model errors after partial arguments | Partials never promoted to complete tool call |
| Subscriber cancels after partials | Incomplete call never persisted to history |
| Tool ran yet stream cancelled before final | Real tool state recorded in event log; never assume rollback |
| Retry after error | Tool never re-executed if action requires idempotency |

`StepVerifier.thenCancel()` tests Reactor cancellation, yet **does not prove an external provider or out-of-process tool stopped**. For audits, combine Flux tests with an event store and fake tools to check post-cancel state.

## 14. Tool Confirmation: Intentional Pause vs. Corrupted History

Some tools must not run automatically—such as sending emails, deleting files, or processing payments. Spring AI 2.1 includes **tool call confirmation**: the tool loop pauses for user approval or denial.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant M as Model
    participant T as Tool
    U->>C: "Send report to teacher"
    C->>M: Prompt + tool definitions
    M-->>C: ASSISTANT call(id=a, sendReport)
    C-->>U: Awaiting confirmation
    Note over C: No ToolResponseMessage(a) yet
    U->>C: Approve a
    C->>T: Execute sendReport
    T-->>C: TOOL result(id=a)
    C->>M: Continue with call+result
    M-->>U: Final answer
~~~

An event log “awaiting confirmation” can **intentionally hold an unanswered assistant tool call**. Running a strict **completed-transcript** validator on that state will throw even though the workflow is cleanly paused.

### 14.1. Explicit Business States Are Required

| Business state | What to store | Replay verbatim as completed prompt? |
| --- | --- | --- |
| `WAITING_CONFIRMATION` | Pending assistant call and confirmation request identity | Only via the designed resume protocol |
| `APPROVED` | Decision and approved call list | Do not treat as a business tool result |
| `DENIED` | Rejection outcome per contract | Must reflect the tool did not execute |
| `TOOL_RUNNING` | Dispatch event / idempotency key | Never fabricate a “success” result |
| `TOOL_COMPLETED` | Real result with matching ID | Replayable if full turn is valid |
| `TOOL_FAILED` | Error result or structured error state | Never convert silently to success |
| `ABANDONED` | Unresolved call, reason, and timestamp | Handled by read guard / repair policy |

**Never equate “missing result = tool never ran”.** A request may have executed a side effect and crashed before writing the result. Check idempotency/event logs/target systems to know reality.

### 14.2. User Sends a New Question While Confirmation Is Pending

Per Spring AI 2.1 Session Memory docs, a new turn can close an old pending confirmation with a placeholder result stating **no result was recorded**, preventing an orphaned call in the prompt. This keeps prompts structurally valid—it is not proof the tool never ran.

If the user later attempts to confirm that stale pending call, there is a risk of producing a **second result for the same ID**. Applications should reject resuming confirmations already closed/abandoned.

### 14.3. Resuming Must Use Verified History

Never accept raw client-submitted `AssistantMessage` and `ToolResponseMessage` JSON as trusted history. The backend must store request/decision state, verify ID/tenant/owner, enforce authorization, and generate results from real execution.

When injecting completed results into a new ChatClient turn, **never re-supply history already loaded by the Memory Advisor**, which creates duplicates. Per tool-confirmation docs, continuation differs between outer vs. inner memory and result shapes; follow your version's protocol and assert the final prompt.

## 15. returnDirect, Tool-Call Limits, and Special Loop Exits

Not every tool turn follows `assistant tool_call → TOOL result → assistant final`:

- With `returnDirect=true`, a tool returns its output directly to the caller **without invoking another model round to summarize**.
- When exceeding `ToolCallingAdvisor`'s tool-call limit, earlier tools in the batch may already have run before the limit error triggers.
- When a tool needs confirmation, the loop pauses prior to execution.
- Network errors or timeouts can leave ambiguous state after side effects already occurred.

### 15.1. Why Direct Return Needs Special Attention

~~~text
USER "Look up enrollment status"
ASSISTANT tool_call(id=x)
TOOL result(id=x, returnDirect=true)
[No new ASSISTANT final from model]
~~~

If an Advisor writes only when “the model produces a final reply”, `returnDirect` results may go unpersisted. Spring AI 2.1's `SessionTurnAdvisor` is designed to persist tool results when the tool loop terminates **without another model round**, such as `returnDirect` or hitting tool-call limits.

In legacy systems or custom pipelines, test this path explicitly. Never fabricate a fake final assistant message just to satisfy the UI unless business contracts define one.

### 15.2. Tool-Call Limit Does Not Mean Earlier Tools Never Ran

In a multi-call batch, the system can hit the limit after several tools already executed. Never blindly retry the entire batch from scratch just because the final response reported a limit error.

Spring AI 2.1 exposes metadata capturing partial tool responses when limits trigger. During debugging, observe **IDs/call counts/outcomes** without logging arguments containing PII.

### 15.3. Proper Retry Rather Than “Re-Run Everything”

A safe policy:

1. Check for a committed result for `turnId + toolCallId`.
2. If the tool action is idempotent, reuse the existing response.
3. If the tool never ran, verify permissions and dispatch once.
4. If state is `UNKNOWN`, reconcile with the target system before retrying.
5. Never re-run destructive, email-sending, or payment tools just to fill a transcript gap.
6. Persist only genuine/confirmed `ToolResponseMessage`s under the matching ID after their call.

## 16. Concurrent Turns on One Conversation Scramble the Chain

Suppose a user submits two questions back to back while C1 is running a tool:

~~~text
R1: USER "Send report"
R1: ASSISTANT call(a)
R2: USER "What is the status?"
R2: ASSISTANT final("Checking")
R1: TOOL result(a)
R1: ASSISTANT final("Sent")
~~~

If a repository or event log permits interleaved writes like this, a simple sequential prompt view sees the **new USER message before the old turn's tool response arrives**.

### 16.1. Coordinate per Conversation/Session

Options:

| Approach | Advantage | What to verify |
| --- | --- | --- |
| One active turn per conversation | Prevents call/result interleaving | Multi-instance queue/lease |
| Optimistic revision / compare-and-swap | Detects writes based on stale snapshots | Retry / state-transition handling |
| Append-only log keyed by turn ID | Preserves full events | Prompt view built along turn boundaries |
| Fencing token on lease expiry | Rejects stale writers | All writers enforce at commit |
| App-level per-session queue | Clear ordering | No dropped work on crash/restart |

**In-JVM `synchronized` fails across multiple instances.** Never hold a DB row lock across slow model/tool calls; use leases/states and short transactions at update points.

### 16.2. ChatMemoryRepository.saveAll Can Drop Turns

`ChatMemoryRepository.saveAll(id, messages)` replaces a conversation's snapshot. If R1 and R2 read an older snapshot and write divergent lists, the last write **overwrites** the other. When one side holds tool pairs, losing a turn/fragment corrupts historical continuity.

Check not only message order, but also **snapshot versions and idempotency**. For Session Memory, docs likewise instruct apps not to run two concurrent calls on the same session since the log cannot tell which turn is still active.

## 17. Serialization: Roles, Parts, Errors, and Opaque Payloads

A serializer storing only `getText()` cannot preserve tool transcripts. In Spring AI 2.1, a `Message` can hold ordered `MessagePart`s:

- `TextPart`: text content.
- `ToolCallPart`: ID/name/arguments and attributes/payload.
- `ToolResultPart`: ID/name, nested contents, `isError`, and payload.
- `MediaPart`: images, audio, or media data.
- `ReasoningPart`: provider reasoning content.
- `UnknownPart`: provider-specific payload not yet fully modeled.

### 17.1. Lossy Conversions

~~~java
// LOSSY: anti-pattern illustration only.
String serialized = history.stream()
        .map(message -> message.getText() == null
                ? "" : message.getText())
        .collect(java.util.stream.Collectors.joining("\n"));
~~~

On deserialization, this string lacks roles, tool-call IDs, result names, part order, and metadata. A tool-call-only assistant message turns into an empty line. There is no way to reconstruct lost structure from flattened text.

### 17.2. Versioned JSON Envelope

~~~json
{
  "schemaVersion": 2,
  "conversationId": "t:T1:c:C42",
  "turnId": "turn-9",
  "sequence": 12,
  "role": "ASSISTANT",
  "parts": [
    {
      "kind": "tool_call",
      "id": "call_abc",
      "type": "function",
      "name": "getCourseProgress",
      "arguments": "{\"courseId\":\"spring-ai\"}"
    }
  ],
  "metadata": {
    "source": "chat-model",
    "createdAt": "2026-11-28T09:00:00Z"
  }
}
~~~

This is an **illustrative domain schema**, not Spring AI's built-in JSON. Its matching tool result needs `role=TOOL`, `parts.kind=tool_result`, `id=call_abc`, and structured result data.

### 17.3. Preserve Opaque Payloads When Providers Require Them

Some providers require specialized fields from prior responses (such as tool-call or reasoning signatures) to continue a turn. `OpaquePayload` can hold information impossible to reconstruct from text.

If a serializer strips a provider-required payload, the prompt can still be rejected despite intact IDs, tool names, and results. **Never strip, interpret, or forward opaque payloads to a different provider** without knowing the contract; use versioned codecs, security policies, and provider-specific tests.

### 17.4. Fallback for Unknown Parts

When a codec encounters an unsupported `UnknownPart` or nested media:

- Block replay with an explicit notice and queue the event for migration, or
- Persist it opaquely under an allowed, versioned provider schema, or
- Use the default storage mechanism tested to support full parts.

Never ignore an unknown part and claim round-trip success. When privacy rules forbid storing certain data, degrade replay **transparently** instead of faking replacement messages.

## 18. Recovery Procedure When History Is Already Corrupted

Recovery must distinguish the **prompt view** (what the model receives) from the **source of truth** (event logs and actual tool execution outcomes).

### 18.1. Isolate Before Repairing

1. Flag the broken conversation/turn and pause automatic replay.
2. Take an authorized technical snapshot with short retention; never log raw tool arguments/results.
3. Verify owner/tenant before reading history.
4. Run `ToolTranscriptValidator` on the **completed view** fed to the model.
5. Compare pre-save/post-save repository state against independent event logs.
6. Reconcile tool status against target systems, especially for side-effecting actions.
7. Never auto-retry tools whose execution status is unknown.

### 18.2. Choose Remediation Based on Surviving Data

| Surviving data | Remediation |
| --- | --- |
| Event log has full call/result, view filtered wrongly | Fix filter/compaction and rebuild view |
| Both halves exist yet out of order | Repair sequence per turn ID via audited migration |
| Pending call awaiting confirmation | Keep pending state and use resume protocol |
| Call lacks result, tool confirmed never ran | Mark unexecuted or dispatch after approval |
| Unknown whether tool executed | Reconcile idempotency/audit/target system before any retry |
| Tool ran, result reliably held in target system | Restore result under original ID after auth checks |
| Tool ran, result unrecoverable | Mark outcome unknown; exclude orphaned call from view |
| Only `USER + ASSISTANT final` remains | Keep summarized transcript; never fabricate intermediate messages |
| Only incomplete arguments fragment exists | Never promote fragment to complete tool call |
| Repository lacks tool-role support | Move to Session Memory / full-message store |

**Never insert a fake `ToolResponseMessage("success")`.** Doing so tricks the model into telling the user data was updated or emails were sent without proof.

### 18.3. Post-Repair Verification

- Tool calls/results in the prompt view match ID, role, name, and order.
- Zero orphaned results or unanswered calls in **completed turns**.
- Required metadata and opaque payloads preserved for replay.
- Migration/repair audited without overwriting unrecoverable source-of-truth records.
- Fake model / provider sandbox tests pass with zero schema errors.
- No side-effecting tools re-run during verification.
- Read scope never widened beyond ACLs.
- Restarts/retries do not reintroduce the bug.

If production cannot switch stores right away, return the Memory Advisor **outside the tool loop** (default), letting `ToolCallingAdvisor` hold in-turn history while the legacy store saves only user/final assistant. This mitigates broken prompts **without restoring full tool history**.

## 19. Repository Round-Trip Testing

Use `ToolTranscriptFixtures.validTurn()` from section 10 to determine whether loss happens in storage or prompt view.

### 19.1. InMemoryChatMemoryRepository

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

class InMemoryToolTranscriptRoundTripTest {

    @Test
    void keepsToolCallsAndResults() {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        String id = "tool-fixture-1";
        List<Message> original =
                ToolTranscriptFixtures.validTurn();

        repository.saveAll(id, original);

        List<Message> restored =
                repository.findByConversationId(id);

        assertEquals(original.size(), restored.size());
        assertDoesNotThrow(() ->
                ToolTranscriptValidator
                        .requireComplete(restored));
    }
}
~~~

Testing the repository directly avoids confusing serialization with `MessageWindowChatMemory` windowing. If `maxMessages` is too small, a turn can be evicted even when the repository supports full persistence.

### 19.2. Characterization Test for JDBC, Mongo, and Cassandra

Per limitations documented in Spring AI:

~~~text
Input:
  USER
  ASSISTANT [tool_call(id=a)]
  TOOL      [result(id=a)]
  ASSISTANT [final]

Readback from JDBC/Mongo/Cassandra ChatMemoryRepository:
  USER
  ASSISTANT [final]
~~~

Do not conclude Spring AI is broken just because this test drops tool pairs; those backends are not designed for full tool transcripts. When durable JDBC persistence is needed, move to `JdbcSessionRepository` and test all roles/parts/tool links via integration tests.

### 19.3. Decouple Prompt-View Tests From Storage Tests

Even when the event log retains full pairs, an event filter keeping only `USER/ASSISTANT` still strips `TOOL` from the view. Write two distinct tests:

1. **Storage test:** do roles, parts, IDs, order, and metadata round-trip cleanly from the backend?
2. **Prompt view test:** does the model actually receive a complete, valid turn?

In Session Memory, the read guard can strip invalid segments from prompts—always check WARN logs and root causes because content may disappear from context.

### 19.4. Restart Durability Tests

An integration suite should:

1. Provision an isolated test DB/`SessionRepository`.
2. Persist a turn with two tool calls and results.
3. Read back and run the validator.
4. Boot a second instance/service against the same store.
5. Read back again, confirming roles/sequence/IDs survived.
6. Compact/window and confirm prompt view never slices mid-turn.
7. Send a follow-up question and verify the model receives the history.
8. Repeat for failed, pending, and `returnDirect` turns.

## 20. Testing ChatClient Across Two Model Rounds

A fake `ChatModel` can return two scripted responses:

- **Model round 1:** returns `AssistantMessage` requesting tool `a`.
- **Fake `ToolCallback`:** returns result for tool `a`.
- **Model round 2:** returns final `AssistantMessage`.

Capture the `Prompt` from every model invocation rather than inspecting only the final string. Expected:

~~~text
First model invocation:
  USER "Check progress" + tool definitions

Second model invocation:
  USER "Check progress"
  ASSISTANT tool_call(id=a)
  TOOL result(id=a)
  (tool call/result not duplicated)

Final answer:
  ASSISTANT text "You completed 7/10 lessons"
~~~

### 20.1. Configuration Matrix to Test

| Configuration | History after one turn | Conclusion |
| --- | --- | --- |
| Outer memory, tool manages internal history | `USER + final ASSISTANT` | Expected default |
| In-loop memory, InMemory/Redis/Neo4j | Intermediate messages supported | Needs round-trip tests |
| In-loop memory, legacy JDBC ChatMemory | Drops tool messages | Do not use for full transcripts |
| `SessionAdvisors` + `JdbcSessionRepository` | Full event log, turn-aware view | Recommended for JDBC tool history |
| Custom tool loop | Implementation-dependent | Must inspect every model prompt |

### 20.2. Essential Negative Tests

| Case | Expectation |
| --- | --- |
| One of two tool results missing | Validator catches it |
| Result precedes call | Validator rejects |
| Wrong result name despite matching ID | Validator rejects |
| Retry produces second result | Not replayed as two valid results |
| Tool throws before result | Never fabricates success; status recorded |
| `returnDirect` skips final model round | Tool result still handled per contract |
| Pending confirmation | Treated as pending; never forced through completion validator |
| Abandoned confirmation | Resuming blocked from creating a second result |
| Stream cancelled after partial arguments | Partials not stored as complete call |
| Two turns on one session | No interleaved messages or lost updates |
| Wrong tenant knows conversation ID | Blocked from read/tool/replay |
| Deleted while tool executes | Late writes blocked by deletion barrier |

## 21. Observability: Diagnostic Detail Without Exposing Tool Payloads

Tool transcript bugs are hard to spot if logs record only the final answer. Monitor **message structure** without logging sensitive contents by default.

| Field to track | Safe recording method |
| --- | --- |
| Turn/attempt ID | PII-free correlation ID |
| Conversation ID | Hashed/opaque reference or ACL trace; never raw ID in metrics |
| Advisor order | Advisor names and `getOrder()` values |
| Tool-call count | Call count per turn without printing arguments |
| Tool-result count | Split by success/error/pending |
| Missing pair count | Unanswered calls in **completed turns** |
| Orphan result count | Results lacking a matching call |
| Role sequence | Roles and positions without text |
| Repository kind | Backend type and version |
| Stream outcome | `complete/error/cancel/timeout` |
| Compaction/window | Trimmed turns and view event counts |
| Provider validation failure | HTTP status and error category |
| Tool execution state | `NOT_RUN/RUNNING/SUCCEEDED/FAILED/UNKNOWN` |
| Revision/fence conflicts | Rejected stale-snapshot writes |

### 21.1. Low-Cardinality Micrometer Metrics

~~~java
import io.micrometer.core.instrument.MeterRegistry;

public final class ToolTranscriptMetrics {

    private final MeterRegistry registry;

    public ToolTranscriptMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordMismatch(
            String backendKind,
            String mismatchKind) {

        // Pass only bounded enum/allowlist values.
        registry.counter(
                "app.tool.transcript.mismatch",
                "backend", backendKind,
                "kind", mismatchKind)
                .increment();
    }
}
~~~

**Never use** raw user IDs, conversation IDs, uncontrolled tool names, exception messages, or tool arguments as metric labels; high-cardinality sensitive labels blow up metrics and leak data.

### 21.2. Minimal Diagnostic Trace

~~~json
{
  "turnRef": "opaque-correlation-key",
  "advisorOrders": [200, 300, 1000],
  "roles": ["USER", "ASSISTANT", "TOOL", "ASSISTANT"],
  "toolCalls": 1,
  "toolResults": 1,
  "orphanResults": 0,
  "pendingCalls": 0,
  "outcome": "complete",
  "backendKind": "session-jdbc"
}
~~~

This is an **illustrative application log schema**, not Spring AI's default output. Where real content forensics are mandatory, enforce separate access controls, short retention, and data-protection compliance.

### 21.3. Recommended Alerts

- Spike in provider invalid-tool-prompt errors after deployment.
- Increase in session queries stripped by read guard.
- Completed turns with mismatched tool-call vs. tool-result counts.
- High retry rates on side-effecting tools.
- Cancelled streams persisting final responses against policy.
- Two concurrent requests causing revision/sequence conflicts on one conversation.
- Prompt size spikes after changing Advisor order or internal history.
- Serialization/unknown-part errors rising after Spring AI or provider upgrades.

Never assume “tool calls always equal tool results at all times”: pending confirmation is a valid intermediate state. Error metrics must filter on **terminated turns** and inspect terminal status.

## 22. Data Safety, Authorization, and Cost Management

Tool arguments and results can contain student IDs, schedules, emails, financial records, or internal paths. Full structured history typically carries **more sensitive data** than text-only transcripts.

### 22.1. Safety Rules

1. Verify owner/tenant before reading `ChatMemory` or Session logs.
2. Tools enforce authorization at execution time; never trust prompt text as credentials.
3. Never promote `ToolResponseMessage` to `SystemMessage` to bypass role validation.
4. Never treat a RAG snippet as proof a tool actually ran.
5. Never log raw prompts/tool payloads in production by default.
6. Retain provider opaque payloads only when permitted and required for replay.
7. Set retention, encryption at rest, ACLs, and deletion flows per data class.
8. Use idempotency keys for side-effecting tools.
9. On conversation deletion, fence stale writers via tombstones/epochs at commit.
10. During history recovery, never expand access to someone who merely knows a conversation ID.

### 22.2. Clearing One Conversation Does Not Clear Everywhere

`ChatMemory.clear(id)` clears only the legacy repository; it does not automatically wipe:

- Session event logs in a separate store.
- Semantic memory in a Vector Store.
- Caches, files, or tool-result attachments.
- Traces or backups with independent retention.
- Emails or actions committed in external systems.

Never claim all side effects were undone simply because a `clear` method returned.

### 22.3. Optimizing Context Must Never Drop Half a Tool Pair

Retaining full tool calls/results increases input tokens and model latency. When exceeding context budget:

- Keep only recent, valuable turns along intact turn boundaries.
- Summarize **completed turns** with provenance if policy allows.
- Trim oversized JSON results to approved fields.
- Never drop `ToolResponseMessage` alone just to save tokens.
- Avoid dumping raw tool results into Vector Store when only a few consented facts are needed.
- Measure prompt tokens, retries, model rounds, and real provider costs.

`maxMessages`, `topK`, and tool-call counts are not token ceilings. One huge JSON tool response can overflow context despite being a single message.

## 23. Quick Symptom-Based Troubleshooting Table

| Symptom | Causes to check | Action |
| --- | --- | --- |
| Provider rejects assistant `tool_calls` missing result | Tool result dropped or misordered | Inspect prompt view, IDs, and terminal state |
| Provider reports tool result without call | Call filtered/evicted or lost by serializer | Check repository, view, and builder |
| Tool works on turn 1, bot forgets on turn 2 | Outer-loop memory saves only final reply | Expected default; move to Session Memory if replay needed |
| JDBC save succeeds yet tool pair disappears | Repository filters unsupported message types | Use Session JDBC for full transcripts |
| Mongo/Cassandra tool history lost | Repository limitation | Change architecture or store finals only |
| DB has tool pair, prompt still lacks it | Broken event filter/window/compaction | Compare storage against prompt view |
| Stream shows assistant call with no result | Partial arguments / cancel / error | Never replay partials as complete calls |
| Tool name matches yet still mismatches | Tool-call IDs differ | Preserve IDs across serialization/resume |
| Same tool executes twice | Retry / duplicate subscription / confirmation resume | Idempotency and auditing |
| Two results share one ID | Retry or duplicate tool-result insertion | Check turn ID and deduplicate per policy |
| One of two parallel tool results missing | Aggregator/serializer or tool error | Verify all IDs and error states |
| Raising `maxMessages` still misses tool messages | Backend drops subtype | Switch repository/session rather than widening window infinitely |
| Enabling in-loop memory bloats/duplicates prompt | Internal history still enabled or duplicate Advisor | Single history manager; check order |
| `ToolCallingAdvisor` registered twice | Manual config + auto-registration | Keep exactly one `ToolAdvisor` |
| Error appears right after upgrade | API/order/streaming semantics changed | Review release notes; run characterization tests |
| Model errors after restart | Serializer or migration dropped roles/parts | Add restart round-trip tests |
| Bot re-calls tool it just ran | Final text omitted audit fact or tool log wasn't saved | Design session/event store + idempotency |
| Confirmation resume fails | Pending call closed or result arrived late | Block second result; inspect decision state |
| `returnDirect` lacks final assistant | `returnDirect` contract | Never fake final; use `SessionTurnAdvisor` flow |
| Model sees `ToolResponse` as user text | Wrong role mapping | Preserve `MessageType.TOOL` |
| Stream cancelled yet tool sent email | Side effect outside Reactor | Reconcile target system; compensate if needed |
| Another user sees tool result | Broken ACL or conversation ID | Block at backend before retrieval/tool execution |
| Answer wrong despite valid prompt | Wrong tool data/business logic, not message schema | Debug tool/provider separately |

## 24. Hands-On Lab: Investigating a Broken Conversation

**Context:** build a Spring AI assistant for Java learners using `ChatClient` and `getCourseProgress`, supporting history persistence, restarts, streaming, and approval before sending emails.

### Part A — Create and Detect Failures

1. Build a `UserMessage` asking for progress.
2. Build an `AssistantMessage` with two tool calls holding distinct IDs.
3. Build a `ToolResponseMessage` with two results matching those IDs.
4. Append a final `AssistantMessage` replying to the learner.
5. Run `ToolTranscriptValidator.requireComplete` and confirm it passes.
6. Separately delete one result, alter an ID, alter a name, and swap message order.
7. Confirm the validator catches each defect.
8. Build a tool-call-only assistant with null/empty `getText()`; ensure encoding never drops it.
9. Build a call/result pair where the tool returns an error, preserving explicit error state.

### Part B — Repositories and Advisors

10. Save/read fixtures with `InMemoryChatMemoryRepository`, comparing roles and tool links.
11. Run a separate test with `JdbcChatMemoryRepository` and observe tool-message filtering.
12. Configure `ChatClient` with `MessageChatMemoryAdvisor` **outside the loop**; check memory after two turns.
13. Move memory inside the loop on a compatible backend; verify history retains tool steps.
14. Inspect `getOrder()` across Advisors and confirm only one `ToolAdvisor`.
15. Configure `SessionAdvisors` with `InMemorySessionRepository` and inspect the log and view for one turn.
16. Design a migration to `JdbcSessionRepository` if tool history must survive restarts.

### Part C — Edge Cases

17. Simulate a stream emitting partial tool arguments then cancelling; ensure it is not saved as a complete call.
18. Simulate a pending confirmation followed by a new user turn; block creating a second result if the stale confirmation closed.
19. Simulate `returnDirect`: no final model round, yet the tool result persists per contract.
20. Simulate a failing tool followed by retry; use idempotency keys to avoid duplicate side effects.
21. Send two concurrent requests on one conversation; check turn order and revision conflicts.
22. Delete the conversation mid-tool-execution; confirm late writers are fenced.
23. Attempt cross-tenant access knowing a conversation ID; backend must block before touching tool details.
24. Emit call/result/mismatch metrics with low-cardinality labels and zero logged payloads.

### Completion Criteria

- Never confuse default outer-loop memory with a broken prompt.
- Tool call/result pairs match accurately on role, ID, and order.
- Know which backends cannot persist full transcripts and select the right JDBC solution.
- Pending calls are never treated as completed final answers.
- Sensitive tools are never re-executed merely to patch history.
- Tests cover restarts, stream cancellation, concurrent turns, and authorization.
- Plans exist for storage, deletion, retention, and context cost control.

## 25. Self-Check Questions

**1. Why doesn't an empty tool-message list in `ChatMemoryRepository` automatically mean a bug?**

Because the default Memory Advisor sits outside the tool loop, storing only user and final assistant messages. `ToolCallingAdvisor` still manages intermediate history within the active turn.

**2. When is a tool prompt genuinely broken?**

When the model receives an assistant tool call missing its tool result, a tool result lacking a preceding call, mismatched IDs/names, or invalid role/message ordering per provider rules.

**3. Why must two tool calls with the same tool name carry distinct IDs?**

Because tool names do not identify individual invocations. IDs distinguish calls and correlate each result accurately.

**4. Does legacy `JdbcChatMemoryRepository` keep full tool transcripts in Spring AI 2.1?**

No. It filters out `AssistantMessage`s containing tool calls and `ToolResponseMessage`s. For full JDBC history, use Session Memory / `JdbcSessionRepository`.

**5. Does raising `maxMessages` fix a backend filtering out tool responses on save?**

No. Messages that were never persisted cannot appear by widening the window.

**6. What must be watched when placing a Memory Advisor inside the tool loop?**

The repository must support tool messages, and `ToolCallingAdvisor` must not also append internal history, avoiding duplicates. Check Advisor order and tool-advisor count.

**7. If a turn makes two calls yet only receives one result, is it complete?**

Not if the contract requires both results. Inspect IDs and error/pending states rather than merely counting calls.

**8. Should a partial `ToolCallPart` during streaming execute immediately?**

No. Argument fragments may be invalid JSON; wait for a complete tool call per contract.

**9. Is a pending call awaiting confirmation always corrupted history?**

No. It can be a valid paused state requiring an explicit resume protocol and state tracking.

**10. If a user ignores a confirmation and sends a new question, should the old confirmation be approved later?**

Not arbitrarily. Once the waiting turn is closed/abandoned, resuming risks creating a second result for the same call.

**11. How does `returnDirect` differ from a regular tool round?**

The tool result returns straight to the caller without a final model round. `SessionTurnAdvisor` handles persisting this outcome.

**12. Can you fix the error by changing `ToolResponseMessage` into `UserMessage`?**

No. That breaks roles and trust boundaries, risks prompt injection, and loses correlation.

**13. If a side-effecting tool executed yet its result wasn't saved, should you immediately re-run the tool?**

No. Reconcile idempotency/audit/target systems first. Never assume the tool didn't run.

**14. How does Session Memory help?**

It maintains an append-only event log and turn-aware prompt views retaining tool calls/results; its read guard filters broken fragments, though it cannot recover data never saved previously.

**15. Why shouldn't two calls run concurrently on the same session without coordination?**

They can interleave messages/turns, causing orphaned results or making orphan checks confuse turns.

**16. Can `VectorStoreChatMemoryAdvisor` replace an event log for tool replay?**

No. Semantic memory stores similarity-searched text rather than preserving exact roles and ordered tool IDs like a transcript.

**17. Can full prompts and tool responses be logged to debug production?**

Only under strict policies, authorization, and tight bounds. Default to structural logs, counts, and safe correlation metadata.

**18. Does a test checking only the final answer prove the tool prompt was valid?**

No. A fake model can emit the expected final text without touching tools. Assert `Prompt`s/events at every iteration.

## 26. Summary and References

**Troubleshooting broken tool chains requires inspecting all three layers: what tools executed, what the framework put into prompts, and what memory actually persisted.**

Recommended workflow:

1. Check roles and IDs pairing `ASSISTANT tool_call` with `TOOL result`.
2. Determine whether **both halves are omitted by design** or **one half was lost due to a bug**.
3. Separate runtime history inside `ToolCallingAdvisor` from cross-turn persistence in `ChatMemoryRepository`.
4. Check repository compatibility, Advisor order, event filters, windowing/compaction, streaming, and confirmation flows.
5. Recover from authoritative sources without fabricating results or re-running side-effecting tools.
6. When full tool history on JDBC is required, adopt Session Memory / `JdbcSessionRepository`.
7. Write unit/integration tests covering completion, errors, cancellation, restarts, and concurrency.
8. Protect privacy, session IDs, token budgets, and retention.

In Spring AI **2.1.0**, `MessageChatMemoryAdvisor` and legacy ChatMemory APIs are marked deprecated in favor of **Session Memory**. API changes never eliminate the application's duty to enforce authorization, track tool state, and coordinate concurrency.

### Official References

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loop, Memory Advisors inside/outside the loop, partial streaming, and backend compatibility.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): order, history behavior, limits, and configuration.
- [Spring AI — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): waiting for approval and resuming tool calls.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, JDBC/Mongo/Cassandra filtering, windowing, and repositories.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only events, views, compaction, and repositories.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, tool-call integrity, read guard, and concurrency.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): mapping `ChatMemory` to session APIs.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): ordering changes, internal history, streaming tool-call responses, and conversation ID requirements.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, per-request Advisor context, `call`, and `stream`.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): chains, ordering, `StreamAdvisor`, and `CallAdvisor`.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): when using semantic memory—never a substitute for tool transcripts.
