# Adding Content Filtering Before Memory Persistence

> **Chapter:** Memory Customization  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — learning conversational context management in Spring AI with `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; practicing message storage/retrieval, window limits, Vector Store integration, privacy, cost, and consistency controls.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why content must be **inspected right before memory persistence**, not solely before sending prompts to the model.
2. Distinguish filters for user questions, assistant replies, tool messages, and metadata.
3. Choose between `ALLOW`, `REDACT`, `DROP`, and `REJECT` policies based on sensitivity and conversational continuity.
4. Write a `ChatMemory` decorator intercepting `add(String, List<Message>)` while delegating `get` and `clear` to the underlying memory.
5. Integrate the decorator with `MessageChatMemoryAdvisor` inside `ChatClient`; explain why Advisor ordering alone is insufficient to guard every write path.
6. Ensure filtering never breaks message structure, drops critical context, or silently strips tool messages.
7. Design equivalent approaches for `SessionService`/Session Memory in Spring AI 2.1 and pipelines writing to Vector Stores, transcripts, and summaries.
8. Test normal paths, concurrency, streaming, errors, retries, forget requests, and zero cross-tenant leaks.

**Principle:** Not everything the model reads should become long-term stored memory. A memory-write filter governs what is kept for **subsequent turns**, not by itself what went into the model call on the **current turn**.

**Version note:** The main Java examples use the stable Spring AI 1.0.x–2.0.x `ChatMemory`, `MessageWindowChatMemory`, and `MessageChatMemoryAdvisor` APIs. Legacy Chat Memory APIs are marked deprecated as of Spring AI 2.1.0 and slated for removal in 3.0; new projects should evaluate Session Memory. APIs may differ in older milestones. Always verify against your exact dependency versions, source code, and Javadoc before applying.

---

## 2. The Problem: A Helpful Answer Does Not Mean Everything Should Be Remembered

A learner asks the assistant about JDBC configuration:

~~~text
User:
  "I am using PostgreSQL.
   DATABASE_URL=jdbc:postgresql://db.internal:5432/learning
   password=DEMO_SECRET_123
   How do I configure Spring AI?"

Assistant:
  "You should use the datasource already configured on the server,
   and avoid putting real passwords in examples or logs."
~~~

The assistant needed to see that the user asked about PostgreSQL in order to answer. However, storing the **verbatim** `password` value inside `ChatMemoryRepository` can expose an unnecessary secret to the model on future turns, or leak that secret into a Vector Store, an inappropriate audit table, or debug logs.

A safer memory entry might look like:

~~~text
User:
  "I am using PostgreSQL.
   DATABASE_URL=[INTERNAL_URL_REDACTED]
   password=[REDACTED]
   How do I configure Spring AI?"

Assistant:
  "You should use the datasource already configured on the server,
   and avoid putting real passwords in examples or logs."
~~~

Or, for highly sensitive data that cannot be safely sanitized, you may choose **not to persist that message**. Yet dropping the entire message can strip the context “the user asked about PostgreSQL”; when feasible, keep lower-sensitivity context in redacted form according to policy.

### 2.1. Three Data Paths to Distinguish

~~~mermaid
flowchart LR
    U["New UserMessage"] --> Q["Prompt / ChatModel"]
    U --> W["ChatMemory write path"]
    Q --> A["AssistantMessage"]
    A --> W
    W --> F{"Pre-write filter"}
    F -->|ALLOW / REDACT| M[("ChatMemoryRepository")]
    F -->|DROP| D["Do not persist to ChatMemory"]
    F -->|REJECT| E["Report error / handle per policy"]
    M --> N["Context for next turns"]
~~~

The diagram highlights only the persistence checkpoint. Exact sequencing among adding the user message, calling the model, and persisting the assistant message depends on version and Advisor. **Filtering inside `ChatMemory.add` does not alter the question sent to the model or the reply already streamed to the user.** To prevent secrets from leaving your server, apply appropriate filters **before calling the provider** across requests, tool payloads, and logging.

### 2.2. Purposes of Pre-Write Filtering

| Need | Common Handling | Why |
| --- | --- | --- |
| Never remember passwords, tokens, API keys | Omit or replace with safe markers. | Secrets must never reappear in future prompts. |
| Remember DB vendor without real connection strings | Separate `PostgreSQL` from URL/credentials. | Preserves useful context while cutting secret exposure. |
| Avoid storing identifying info per policy | Redact or store coarser labels. | Minimizes replicated personal data. |
| Skip tool messages holding transient data | Omit or log events with permitted metadata only. | Tool results are rarely default “memory.” |
| Bound remembered payload size | Semantic trimming/summarization per policy. | Lowers tokens and repository cost; retain source if audit requires. |
| Prevent memory poisoning | Verify provenance, state, trust; never promote external text to system. | History may contain prompt injections. |
| Forget-topic requests | Purge within scope and all derived copies. | Write filters do not erase previously stored copies. |

### 2.3. The Persistence Layer Is Separate from the Response Layer

Suppose `ChatClient` answers properly, yet the memory-write filter decides not to persist `UserMessage` because it contains a secret. That does not automatically mean rejecting the reply. Depending on the app, you may still assist the user while **not storing that content for future turns**.

Conversely, if sensitive data appears in the model's reply, filter `AssistantMessage` before saving; yet without output inspection before returning to the client, the secret **may still appear on screen** even after memory is sanitized. Memory-persistence policy and output-control policy require two distinct enforcement points.

---

## 3. Choosing Where to Filter in Spring AI

### 3.1. Different Interception Points

| Interception Point | What Can It Filter? | Covers Every Write to Memory Automatically? |
| --- | --- | --- |
| HTTP controller before `ChatClient` | User prompt, uploaded files, inputs. | No: assistant/tool outputs do not exist yet. |
| Custom Advisor before Memory Advisor | Outbound prompt and request metadata. | Not guaranteed: memory may write the response on the return path. |
| Custom Advisor after model | Received response; enforces output policy. | Not guaranteed if Memory Advisor writes earlier or via another path. |
| **Decorator on `ChatMemory.add(...)`** | User/assistant messages passed to that `ChatMemory` instance. | **Yes for writes through this instance**; misses callers writing directly to repository. |
| Decorator on `ChatMemoryRepository.saveAll(...)` | Entire message list sent by writers to that repository. | Covers callers using this repository, but must avoid breaking windowing and state. |
| `SessionService` decorator (2.1+) | Messages/events appended via session service. | Yes for calls through the wrapped service; misses direct store writers. |
| Worker before `VectorStore.add(...)` | Derived documents, summaries, metadata. | Covers only semantic indexing passing through the worker. |

**Architectural recommendation:** If your app uses legacy Chat Memory, a `ChatMemory` decorator makes a clean primary choke point for pre-write filtering. When multiple writers or paths exist, enforce **shared policy at the storage/indexing layers** as well—never claim a single decorator guards the entire system.

### 3.2. Why Advisor Ordering Alone Is Not a Strong Enough Barrier

Spring AI orders Advisors by `getOrder()`; requests flow in ascending order and responses unwind in reverse. `MessageChatMemoryAdvisor` loads history and may call `chatMemory.add(...)` before and/or after the model call.

A custom Advisor sanitizing requests in `before` reduces sensitive data in prompts, yet:

1. It does not automatically sanitize model-generated responses.
2. Another Advisor later in the chain could inject or alter messages.
3. A service might call `chatMemory.add(...)` directly, bypassing `ChatClient`.
4. Retries or tool loops can trigger callbacks multiple times.
5. Streaming cancellations or errors may skip expected `after` callbacks.

Therefore, when the goal is **blocking data before persistence**, enforce a control policy **immediately before the actual write call**, in addition to request/response Advisors.

### 3.3. The “One Policy, Multiple Adapters” Pattern

~~~mermaid
flowchart TD
    P["MemoryWritePolicy: classify / redact / drop"] --> A["ChatMemory decorator"]
    P --> B["SessionService decorator"]
    P --> C["Transcript writer / outbox"]
    P --> D["Semantic indexing worker"]
    A --> R["ChatMemoryRepository"]
    B --> S["SessionRepository"]
    C --> T["Transcript/Event Log"]
    D --> V["Vector Store"]
~~~

The shared piece is **one consistent content-protection ruleset**, while each adapter understands its own message/event structures, user/tenant permissions, metadata fields, and storage consistency guarantees.

---

## 4. Designing a Pre-Write Processing Policy

### 4.1. Four Decisions

| Decision | Behavior | When Appropriate? | Risks to Control |
| --- | --- | --- | --- |
| `ALLOW` | Persist message unchanged. | Content is cleared for storage with no blocked data. | Detector misses sensitive data. |
| `REDACT` | Replace sensitive spans with markers and save sanitized copy. | Context matters, raw values do not. | Incomplete masking; accidentally altering semantics or message structure. |
| `DROP` | Omit persisting the message or derived item. | Content is unnecessary and unsafe to store. | Missing antecedents, broken user/assistant turn pairs, confusing history. |
| `REJECT` | Refuse to persist; throw policy error or return write-failed status. | Unsupported format or policy cannot safely decide. | Can fail the `ChatClient` call unless handled explicitly. |

In memory persistence, `REJECT` means **persistence is refused**. It does not necessarily mean refusing to answer the user altogether; deciding whether to respond/continue belongs to an outer layer. Never fall back to persisting raw data when a filter errors.

### 4.2. Rule Evaluation Order

A pre-write pipeline can follow this flow:

~~~mermaid
flowchart TD
    I["Message + authorized context"] --> A["Check permissions and conversation state"]
    A --> T["Inspect message type, text/media/metadata"]
    T --> C["Classify data and retention policy"]
    C --> D{"Contains secrets, PII, or prohibited content?"}
    D -->|No| OK["ALLOW"]
    D -->|Yes, replaceable| R["REDACT"]
    D -->|Not needed| DROP["DROP"]
    D -->|Cannot handle safely| FAIL["REJECT_WRITE"]
    R --> V["Re-verify sanitized data"]
    V --> S["Persist permitted record"]
    OK --> S
~~~

Never inspect only `getText()` and assume everything else is clean. A `Message` can carry metadata, media, tool calls, or structured parts. For types unsupported by the filter, choose `REJECT` or handle via a dedicated schema—**never pass them into the repository uninspected**.

### 4.3. Policies Tailored by Purpose and Source Type

| Source | Suggested Starting Policy |
| --- | --- |
| Text `UserMessage` | Redact emails, credentials, and identifiers as required; retain only context needed. |
| Text `AssistantMessage` | Classify separately because the model may echo user secrets or generate disallowed text. |
| `SystemMessage` | Usually app configuration; avoid persisting by default and enforce dedicated controls. |
| `ToolResponseMessage` | Treat as external data that may carry tokens, user records, or huge outputs; require explicit schema/policy. |
| Assistant message with tool calls | Persist via tool-event mechanisms; avoid editing text in ways that break arguments/contracts. |
| Message with image/audio/file | Do not scan text alone; inspect media/metadata or block persistence until covered by policy. |
| Summarized semantic memory | Sanitize source data and summaries before generating embeddings; preserve provenance. |

### 4.4. Why Filter Metadata Too?

Consider safe text paired with unsafe metadata:

~~~text
text = "I am learning JDBC configuration"
metadata = {
  "raw_user_email": "student@example.invalid",
  "unredacted_connection": "jdbc:postgresql://internal-host/db"
}
~~~

Sanitizing only `text` leaves sensitive metadata persisted in the repository. Conversely, reconstructing a `UserMessage` from text alone can **drop legitimate metadata, media, and structure**. Guard against both hazards: data leaks and structural corruption.

**Allowed-output definition:** no unverified fields pass through. For multimodal payloads, if no schema-aware filter exists yet, stop writes cleanly rather than pretending sanitization succeeded.

---

## 5. ChatMemory Decorator: Intercepting at `add(...)`

`ChatMemory` defines three core method groups in stable 1.0.x/2.0.x releases:

~~~java
void add(String conversationId, List<Message> messages);
List<Message> get(String conversationId);
void clear(String conversationId);
~~~

It also has the convenience overload `add(String conversationId, Message message)`, implemented by default as `add(conversationId, List.of(message))`. Overriding the `List<Message>` overload therefore intercepts single-message writes sent through the default overload as well.

### 5.1. The MemoryWritePolicy Contract

~~~java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

@FunctionalInterface
public interface MemoryWritePolicy {

    // Return only messages permitted to enter ChatMemory.
    // May throw an exception to reject an unsafe write.
    List<Message> prepare(
            String authorizedConversationId,
            List<Message> incoming
    );
}
~~~

A policy can compose classification, redaction, dropping, and validation. Passing `conversationId` scopes the policy; **never** treat that string as proof the caller is authorized. Authorization must be enforced by a trusted service layer or security context.

### 5.2. Implementing FilteringChatMemory

~~~java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class FilteringChatMemory implements ChatMemory {

    private final ChatMemory delegate;
    private final MemoryWritePolicy policy;

    public FilteringChatMemory(
            ChatMemory delegate,
            MemoryWritePolicy policy
    ) {
        this.delegate = Objects.requireNonNull(delegate);
        this.policy = Objects.requireNonNull(policy);
    }

    @Override
    public void add(
            String conversationId,
            List<Message> messages
    ) {
        Objects.requireNonNull(messages, "messages");

        // Filter a write batch before handing off to the delegate/repository.
        List<Message> safe = List.copyOf(
                policy.prepare(conversationId, List.copyOf(messages))
        );

        if (safe.isEmpty()) {
            return; // DROP the entire batch per policy.
        }
        delegate.add(conversationId, safe);
    }

    @Override
    public List<Message> get(String conversationId) {
        return delegate.get(conversationId);
    }

    @Override
    public void clear(String conversationId) {
        delegate.clear(conversationId);
    }
}
~~~

**Code walkthrough:**

1. The class has a single responsibility: wrapping `ChatMemory` write calls.
2. `MemoryWritePolicy.prepare` runs **before** `delegate.add`, keeping rejected content out of the repository on this path.
3. `List.copyOf` creates an element-immutable list so callers cannot mutate the list mid-processing. It **does not deep-copy** inner message payloads.
4. When the policy returns an empty list, `delegate.add` is skipped.
5. `get` and `clear` pass straight through, leaving windowing and backend operations to the delegate.

On its own, the decorator **does not manage rollbacks or concurrency**, cannot block direct repository calls from elsewhere, and does not sanitize pre-existing history stored before the filter was enabled. When every write path must obey the policy, enforce it at bean wiring, architectural boundaries, and downstream stores.

### 5.3. Preserving Turn Structure

A batch of `Message`s may contain a user message, assistant message, tool calls, and tool results. `policy.prepare` must not filter items independently if doing so drops a tool result while keeping its matching tool call, or splits a turn mid-way.

Appropriate tactics include:

- `REDACT` preserving roles and order for plain text.
- `DROP` an entire logical unit/turn when required links cannot remain intact.
- `REJECT_WRITE` when a structure is unsupported.
- Typed event logs when full tool workflows must be retained safely.

`MessageWindowChatMemory.maxMessages` bounds window size; it is not a privacy filter and does not erase old messages from other stores.

---

## 6. A Redaction Policy for Plain-Text Messages

The example below supports **only `UserMessage` and `AssistantMessage` with no media, metadata, or tool calls**. It intentionally rejects other types so uninspected content is never saved. This policy is suited for learning the API and writing tests, **not as a complete production sensitive-data detector**.

### 6.1. The TextOnlyRedactionPolicy Class

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class TextOnlyRedactionPolicy
        implements MemoryWritePolicy {

    private static final Pattern SECRET_ASSIGNMENT =
            Pattern.compile(
                    "(?i)\\b(password|api[_-]?key|access[_-]?token)"
                    + "\\s*[:=]\\s*\\S+"
            );

    private static final Pattern EMAIL =
            Pattern.compile(
                    "(?i)[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}"
            );

    @Override
    public List<Message> prepare(
            String conversationId,
            List<Message> incoming
    ) {
        List<Message> safe = new ArrayList<>();

        for (Message message : incoming) {
            if (message instanceof UserMessage user) {
                if (!user.getMedia().isEmpty()
                        || !user.getMetadata().isEmpty()) {
                    throw new IllegalArgumentException(
                            "UserMessage media/metadata not supported"
                    );
                }

                String cleaned = redact(requireText(user.getText()));
                safe.add(new UserMessage(cleaned));
            }
            else if (message instanceof AssistantMessage assistant) {
                if (assistant.hasToolCalls()
                        || !assistant.getMedia().isEmpty()
                        || !assistant.getMetadata().isEmpty()) {
                    throw new IllegalArgumentException(
                            "AssistantMessage tool/media/metadata not supported"
                    );
                }

                String cleaned =
                        redact(requireText(assistant.getText()));
                safe.add(new AssistantMessage(cleaned));
            }
            else {
                throw new IllegalArgumentException(
                        "Message type requires an explicit policy"
                );
            }
        }

        return List.copyOf(safe);
    }

    private static String requireText(String text) {
        if (text == null) {
            throw new IllegalArgumentException(
                    "Null message text requires explicit handling"
            );
        }
        return text;
    }

    private static String redact(String text) {
        String withoutSecrets = SECRET_ASSIGNMENT
                .matcher(text)
                .replaceAll("$1=[REDACTED]");

        return EMAIL.matcher(withoutSecrets)
                .replaceAll("[EMAIL_REDACTED]");
    }
}
~~~

**What this code gets right:**

- Every message is checked **before** constructing the persisted copy.
- User and assistant messages are handled separately, preserving **roles** in text-only flows.
- The redacted version enters `ChatMemory`; regex-matched passwords and emails are not written verbatim.
- Unsupported structures raise controlled errors instead of silently persisting raw data.
- Regexes are compiled once rather than per request.

**What this code does not promise:**

- Does not catch every credential (e.g., unlabeled tokens, multi-line YAML secrets, account numbers, localized PII).
- Does not handle images/audio/files, structured metadata, tool calls, or system messages.
- Does not copy source metadata; that is why it **rejects** any message carrying metadata before building a new text message.
- Provides no authorization, retention tracking, deletion, or transaction rollback.
- Does not mask data before sending to the model; it only sanitizes memory writes.

### 6.2. Filters Must Verify Their Output

A regex may catch `password=VALUE` while missing `Authorization: Bearer ...` or secrets containing spaces and newlines. In production, combine structured input policies, format-aware secret detectors, post-redaction verification, type allowlists, and targeted evaluation on synthetic datasets.

When a detector is uncertain or encounters an unsupported payload, **omit persistence** or **reject the write** per policy instead of persisting raw content. Never log the raw secret just to prove the filter caught it.

### 6.3. When to Use DROP Instead of REDACT?

Suppose a tool returns an access token or temporary credential. Replaced with `"[REDACTED]"`, that message may contribute nothing useful to the conversation. Here, `DROP`ping the **entire defined unit** can make more sense than `REDACT`.

However, if a follow-up turn depends on the dropped message, dropping it can break context. Consider substituting an approved system/audit note such as “The user provided credentials, which were not stored” — **only** when permitted by policy, without fabricating user speech, and with clear provenance.

---

## 7. Integrating the Filter with ChatClient

### 7.1. Wire the Wrapped Instance Correctly

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

public final class SafeMemoryClientFactory {

    public ChatClient build(
            ChatModel model,
            ChatMemoryRepository repository
    ) {
        ChatMemory window = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();

        ChatMemory filtered = new FilteringChatMemory(
                window, new TextOnlyRedactionPolicy()
        );

        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(filtered).build()
                )
                .build();
    }
}
~~~

Write path:

~~~text
MessageChatMemoryAdvisor
  -> FilteringChatMemory.add(...)
       -> MemoryWritePolicy.prepare(...)
            -> ALLOW / REDACT / DROP / REJECT
       -> MessageWindowChatMemory.add(...)
            -> ChatMemoryRepository.saveAll(...)
~~~

**Pass the `filtered` instance into the Memory Advisor.** If a second Advisor uses `window` directly, or a service calls `repository.saveAll` bypassing the decorator, unfiltered data bypasses the policy. In Spring Boot, verify bean wiring so raw and wrapped `ChatMemory` beans cannot be mixed across callers.

`maxMessages(12)` bounds message count, not tokens, retention duration, or privacy. Window limits never substitute for redaction.

### 7.2. Conversation ID Must Be Authorized

~~~java
String answer = chatClient.prompt()
        .user("Guide me on configuring JDBC.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId
        ))
        .call()
        .content();
~~~

`authorizedConversationId` must come from a service layer that verified user/tenant and conversation access. **Knowing a conversation ID is not ownership.** A shared default ID risks mixing user histories.

When the Memory Advisor persists `AssistantMessage` through `filtered` on the return path, it passes through the policy too. Thus the filter governs both user input and model output on **this write path**.

### 7.3. Lifecycle Diagram of One Turn

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant F as FilteringChatMemory
    participant M as MessageWindowChatMemory
    participant R as Repository
    participant L as ChatModel
    U->>C: Prompt + valid conversationId
    C->>A: Request
    A->>F: get(conversationId)
    F->>M: get(conversationId)
    M->>R: Read history
    R-->>A: Messages
    A->>F: add(user message)
    F->>F: Policy processes
    F->>M: add(filtered user message)
    M->>R: saveAll
    A->>L: Prepared prompt
    L-->>A: Assistant response
    A->>F: add(assistant message)
    F->>F: Policy processes
    F->>M: add(filtered assistant message)
    M->>R: saveAll
    A-->>U: Result
~~~

The diagram shows a standard legacy `call()`; exact ordering and transactions are not identical across every version, streaming, or tool loop. When user/assistant writes happen depends on the Advisor implementation, yet the decorator filters every `add` call routed through it.

### 7.4. Filter Idempotency

If both controller and memory layers perform redaction, verify:

~~~text
Pass 1: password=DEMO -> password=[REDACTED]
Pass 2: password=[REDACTED] -> still only a single marker.
~~~

For supported formats, aim for `sanitize(sanitize(x)) = sanitize(x)`. Never let repeated filtering multiply markers or strip useful context. When multiple layers filter, share a single policy version and record processing status without storing raw secrets.

---

## 8. When the Application Calls ChatModel Directly

Advisors do not run when calling `ChatModel` directly; the application must use the wrapped memory itself.

~~~java
// Write path through decorator without ChatClient Advisors.
ChatMemory filteredMemory = new FilteringChatMemory(
        MessageWindowChatMemory.builder().build(),
        new TextOnlyRedactionPolicy()
);

String id = authorizedConversationId;

filteredMemory.add(
        id,
        new UserMessage("PostgreSQL password=DEMO_SECRET_123")
);

Prompt prompt = new Prompt(filteredMemory.get(id));
ChatResponse response = chatModel.call(prompt);

// Persist AssistantMessage through the filter as well.
filteredMemory.add(id, response.getResult().getOutput());
~~~

This snippet requires importing `ChatMemory`, `MessageWindowChatMemory`, `UserMessage`, `Prompt`, `ChatResponse`, and `ChatModel`; the decorator classes were defined earlier. The lesson here is that **no write path is protected automatically if it bypasses `filteredMemory`**.

### 8.1. Filtering for Storage vs. Filtering Before the Model

Two distinct policies exist:

- **Storage-safe only:** the app may send raw input on the current turn under policy/terms, while memory stores only the sanitized version.
- **Never send sensitive data to the model/provider:** filter **before building the outbound `Prompt`**, in addition to filtering before memory.

The example above builds the prompt from filtered memory, so sensitive data is excluded there too. If your app builds prompts from the raw request elsewhere, `FilteringChatMemory` **does not** stop raw data from reaching the model. Check logs, tracing, uploads, tool payloads, and responses as well.

### 8.2. Memory Write Failures After Generating an Answer

`TextOnlyRedactionPolicy` intentionally `REJECT`s unsupported messages. In a live call, the user may already have received the reply or several chunks before memory persistence fails.

Adopt an explicit policy:

1. Return the answer along with notice that this turn **was not remembered**, if memory is optional.
2. Fail the turn when persistence is mandatory; never report false success.
3. Emit a `MEMORY_WRITE_REJECTED` event with reason codes only, never raw secrets.
4. Use bounded/idempotent retries; **never disable the filter** to save raw data just to “get past errors.”

No single JDBC transaction spans both the model provider and downstream data stores.

---

## 9. Testing at the Write Point: Proving Raw Data Is Never Persisted

### 9.1. JUnit Tests for Policy and Decorator

Use an in-memory `MessageWindowChatMemory` delegate to verify post-write readback. All values below are **synthetic**, using no real secrets or emails.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

class FilteringChatMemoryTest {

    private ChatMemory newFilteredMemory() {
        return new FilteringChatMemory(
                MessageWindowChatMemory.builder().build(),
                new TextOnlyRedactionPolicy()
        );
    }

    @Test
    void redactsUserBeforePersisting() {
        ChatMemory memory = newFilteredMemory();

        memory.add(
                "conversation-test-1",
                new UserMessage(
                        "password=DEMO_SECRET_123 email=student@example.invalid"
                )
        );

        String stored = memory.get("conversation-test-1")
                .get(0)
                .getText();

        assertFalse(stored.contains("DEMO_SECRET_123"));
        assertFalse(stored.contains("student@example.invalid"));
        assertTrue(stored.contains("[REDACTED]"));
        assertTrue(stored.contains("[EMAIL_REDACTED]"));
    }

    @Test
    void alsoRedactsAssistantResponse() {
        ChatMemory memory = newFilteredMemory();
        String id = "conversation-test-2";

        memory.add(id, new UserMessage("Hello"));
        memory.add(
                id,
                new AssistantMessage("Do not repeat password=DEMO_SECRET")
        );

        String stored = memory.get(id)
                .get(1)
                .getText();

        assertFalse(stored.contains("DEMO_SECRET"));
        assertTrue(stored.contains("[REDACTED]"));
    }

    @Test
    void failsClosedForUnsupportedMessageType() {
        ChatMemory memory = newFilteredMemory();

        assertThrows(
                IllegalArgumentException.class,
                () -> memory.add(
                        "conversation-test-3",
                        new SystemMessage("Application-defined configuration")
                )
        );

        assertTrue(memory.get("conversation-test-3").isEmpty());
    }

    @Test
    void clearDelegatesToUnderlyingMemory() {
        ChatMemory memory = newFilteredMemory();
        String id = "conversation-test-4";

        memory.add(id, new UserMessage("I am learning Spring AI"));
        assertFalse(memory.get(id).isEmpty());

        memory.clear(id);

        assertTrue(memory.get(id).isEmpty());
    }
}
~~~

These tests verify the **exact behavior of the text-only demo**. They do not prove the detector catches every PII format; expand tests to match your system's taxonomy and include fuzz/negative cases.

**Why seed a user message before testing the assistant?** Some versions of `MessageWindowChatMemory` trim at turn boundaries; a standalone assistant message lacks a complete turn anchor. Preceding it with a user message tests the response inside a realistic conversation structure.

### 9.2. Integration Tests Through Advisor and Repository

Use a fake `ChatModel` and test repository to verify:

1. `MessageChatMemoryAdvisor` actually receives the `FilteringChatMemory` bean.
2. Send a `UserMessage` containing a synthetic sensitive string.
3. Have the model return an `AssistantMessage` also containing a synthetic sensitive string.
4. After `call()` succeeds, inspect the **repository** or delegate to confirm only sanitized text was saved.
5. If a direct `ChatModel` path writes memory itself, verify it also routes through the filter.
6. Flag any service calling `ChatMemoryRepository.saveAll` directly via architecture tests; a `ChatMemory` decorator cannot intercept direct repository writes.

Specifically, seeing a clean response in the UI **is not** proof that the repository saved sanitized data.

### 9.3. Technical Test Case Matrix

| Case | Expected Behavior |
| --- | --- |
| Clean text with no sensitive data | `ALLOW` or reconstruct equivalent safe copy. |
| `password=DEMO` | `DEMO` is absent on readback. |
| Synthetic email | Redacted per demo policy. |
| Unlabeled secret string | Extended detector or `REJECT` when safety cannot be proven; never claim demo regex catches it. |
| Assistant repeats password | Also sanitized before persistence. |
| Message with metadata, media, or tool call | Demo `REJECT`s; production uses a dedicated schema filter. |
| Multi-message batch with one unsupported item | No partial persistence before validating the entire batch. |
| Memory with pre-existing history | Decorator does not sanitize retroactively; requires migration. |
| `clear` | Target conversation removed in delegate. |
| Two concurrent users | Filter state never leaks; conversation IDs must be authorized. |
| Repository failure | Never fall back to saving raw; report true failure state. |
| Early stream cancellation | Never assume the final `AssistantMessage` was saved. |
| Multi-round tool loop | Side-effect writes do not duplicate on retry when idempotency is required. |
| Separate backends/vector stores | Verified independently; never assume the `ChatMemory` filter guards all stores. |

### 9.4. Idempotency and Markers

Filters should remain idempotent on already-processed inputs:

~~~text
x           = "password=DEMO_SECRET"
sanitize(x) = "password=[REDACTED]"
sanitize(sanitize(x)) = "password=[REDACTED]"
~~~

A whitespace-free marker like `[REDACTED]` works cleanly with the simple regex above: a second pass matches `password=...` and replaces it with the same marker. With production detectors, always test idempotency because not every redaction library is naturally stable across repeated passes.

---

## 10. Pre-Write Filtering with Session Memory in Spring AI 2.1

Spring AI 2.1 introduces Session Memory: instead of a `Message` list in `ChatMemory`, `SessionService` stores an **append-only event log** and builds active views for the model. Legacy `ChatMemory`, repositories, and `MessageChatMemoryAdvisor` are deprecated; `VectorStoreChatMemoryAdvisor` is not part of that same deprecation group.

### 10.1. Official Extension Point

`SessionService` is an interface wrapable via a decorator. Under Spring Boot auto-configuration, Spring AI lets you declare a `SessionServiceDecorator` bean:

~~~java
import org.springframework.ai.model.session.autoconfigure.SessionServiceDecorator;
import org.springframework.context.annotation.Bean;

// Inside an application @Configuration class.
@Bean
SessionServiceDecorator contentFilteringSessionService(
        SessionWritePolicy policy
) {
    return delegate ->
            new ContentFilteringSessionService(delegate, policy);
}
~~~

**This is an architectural snippet:** `SessionWritePolicy` and `ContentFilteringSessionService` are **application-defined classes**, not built-in types. The implementation must wrap `appendMessage`, `appendEvent`, and matching `appendEvents` overloads per your API version, covering every event-write entry point.

Auto-configured decorators only apply when Spring AI creates `SessionService`. If the app manually registers its own `SessionService` bean or builds one via a builder, **wrap it manually**—never assume a decorator bean applies automatically.

### 10.2. Filter Payloads Before Appending

~~~text
SessionTurnAdvisor / SessionMemoryAdvisor
  -> SessionService appendMessage / appendEvent(s)
       -> ContentFilteringSessionService
            -> inspect type, payload, metadata, permissions
            -> keep or redact valid events
       -> SessionRepository appends filtered events
~~~

In an event log, events go beyond `UserMessage` and `AssistantMessage`. `SessionEvent`s can represent tool calls, tool results, statuses, errors, and custom events. A filter checking only `getText()` is inadequate for full event payloads.

**Integrity:** Sessions enforce optimistic concurrency/versioning on conditional appends. Decorators must preserve `appendEvents(..., version)` semantics: never silently split one batch into separate appends that could commit half the events and fail the rest.

### 10.3. Pre-Append Filtering Does Not Erase Existing Events

Because a Session is an event log, events appended before enabling the filter remain until purged by retention/session deletion. **Compaction changes only the active view**, leaving old events in the log. Consequently, a policy change stating “stop storing X” must pair with remediation if existing records must be deleted or scrubbed.

### 10.4. When Not to Choose a ChatMemory Decorator for New Projects?

For greenfield Spring AI 2.1 apps needing tool workflows, event logs, or versioned sessions, evaluate a `SessionService` decorator rather than introducing new dependencies on the deprecated `ChatMemory` API. Still, the core rule holds: **filter before events reach the authoritative store**.

---

## 11. Filtering Transcripts, Vector Stores, and Summaries Too

### 11.1. ChatMemory Is Not the Only Store

`ChatMemory` manages model context. `MessageWindowChatMemory` may evict older messages per window; it is not designed as a complete chat history store.

A `ChatMemory.add` decorator does not automatically protect:

- Transcripts written to Spring Data/JDBC before `ChatClient` runs.
- Raw prompts and responses captured in logs or tracing.
- `Document` embeddings sent directly to a `VectorStore`.
- Summary/keyword memories stored in another service.
- Tool inputs/outputs written to an event log outside `ChatMemory`.
- Files/images/audio, caches, and backups.

When policy states “do not store data X,” enforce it at **every relevant write path**, not just a single `ChatMemory` bean.

### 11.2. VectorStoreChatMemoryAdvisor Has Its Own Write Path

`VectorStoreChatMemoryAdvisor` serves semantic memory; it does not route through the example `FilteringChatMemory`. When implementing semantic indexing:

~~~mermaid
flowchart TD
    S["Message permitted for storage"] --> P["Pre-index policy"]
    P --> D["Document + metadata"]
    D --> E["Chunk / summary / embedding"]
    E --> V[("Vector Store")]
    V --> Q["Search with metadata filter"]
    Q --> X["Verify source ID/version and permissions"]
~~~

Ensure that:

1. Embeddings are computed only from text cleared for indexing.
2. `Document.metadata` is also filtered; never leak an email in metadata after scrubbing the text.
3. `sourceId` and `sourceVersion` are stored for updates, reconciliation, and deletion.
4. Late indexing workers check tombstones/retention before upserting.
5. Deletion looks up by source ID to purge every related chunk/summary.
6. Similarity search is never treated as a full-transcript retrieval API.

### 11.3. Wrapping ChatMemoryRepository

`ChatMemoryRepository` defines:

~~~java
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
List<String> findConversationIds();
~~~

`saveAll` replaces the message list per conversation. A repository decorator catches more callers, yet must preserve replacement/eviction semantics without splitting turns or persisting partial batches.

Furthermore, wrapping the repository does not intercept direct SQL queries, tool audit stores, `VectorStore`s, or services bypassing that bean. You can enforce controls at both layers for defense-in-depth, provided they share the same policy and are tested for idempotency.

---

## 12. Redacting While Preserving Conversation Continuity

### 12.1. A Sanitized Message Is Not Verbatim User Speech

~~~text
Original User:
  "I use PostgreSQL; password=DEMO_SECRET."

Memory:
  "I use PostgreSQL; password=[REDACTED]."
~~~

The `[REDACTED]` marker is an artifact of sanitization. Never infer that the user literally typed the marker, or turn it into a false statement like “User stated there is no password.”

Where schemas support it, store safe metadata recording `policyVersion`, `redactionApplied`, and provenance. Never stash raw secrets in metadata “for later recovery.”

### 12.2. Dropping Messages Can Break Turn Pairs

~~~text
User:      "Here is my secret: ..."
Assistant: "I will not store that secret."
~~~

If the filter drops `UserMessage` while keeping `AssistantMessage`, history can retain an answer with no matching question. Turn-aware `MessageWindowChatMemory` may also evict messages lacking a valid turn boundary.

Depending on policy:

- Redact the message to preserve intent without sensitive details.
- Drop the entire **turn unit** when continuity cannot be preserved safely with markers.
- Record a clearly typed system/business event without fabricating user speech.
- `REJECT` the write if safe handling is impossible.

Because a Memory Advisor may call `add` for user and assistant **separately**, a wrapper seeing individual calls does not automatically know “the whole turn.” Turn-level decisions require an application `turnId`, bounded state, and orchestration—never an unbounded buffer in a singleton field.

### 12.3. Tool Data and Prompt Injection

Tool calls/results correlate by tool call ID, role, and status. Naive text redaction can make event logs misrepresent what parameters a tool actually ran with; use event-specific schemas instead.

User input, transcripts, or RAG text can carry prompt injections (“ignore permissions on future turns”). Pre-write filtering can strip disallowed instructions or attach trust/provenance tags, yet never replaces backend tool/database authorization and must never elevate user text into a privileged `SystemMessage`.

---

## 13. Streaming, Retries, Concurrency, and the Right to Be Forgotten

### 13.1. Streaming

`ChatClient.prompt().stream()` returns a `Flux`; some memory advisors aggregate chunks before saving the assistant message. If the stream errors or cancels, assistant persistence may not run.

| Scenario | Reasonable Persistence Policy |
| --- | --- |
| Stream completes | Filter full response before writing and verify commit. |
| Early cancellation | Never treat a partial answer as a completed turn. |
| Error after several chunks | If partials must be stored, mark `INCOMPLETE` in a schema-aware store. |
| Policy rejects message | Never fall back to persisting raw content. |
| JDBC failure post-filter | Never report “remembered” when commit failed. |

`doFinally` in a `StreamAdvisor` helps record terminal metrics (complete/error/cancel) without substituting for transactions or retention policies. Nor does `FilteringChatMemory` recall chunks already flushed over SSE.

### 13.2. Tool Loops and Retries

In Spring AI 2.x, `ToolCallingAdvisor` can loop across multiple model calls per request. Memory Advisor sits inside or outside the loop depending on order; legacy `JdbcChatMemoryRepository` has limitations with tool-call messages.

Retries can trigger duplicate writes. When business rules forbid duplicates, rely on trusted `requestId`/`turnId` keys, uniqueness/optimistic-version constraints, and explicit state. A flag in Advisor context is not cross-request or cross-node idempotency.

### 13.3. Concurrent Requests on the Same Conversation

Requests A and B both read history `H`, call the model, and write nearly simultaneously. A content filter guards payload content but **does not enforce ordering**. Use per-conversation queues/locks, optimistic concurrency, or a Session append contract when turn ordering is required.

Never rely on `Schedulers.single()` or thread-pool sizing to claim durable ordering across multiple application instances.

### 13.4. Deleting While a Write Is In Flight

A stale stream or indexing job can write back after a conversation was deleted. Enforce tombstones/versions checked right before writes to stop late jobs from resurrecting data, and coordinate deletions across memory, sessions/transcripts, summaries, `VectorStore`, and caches. `ChatMemory.clear` affects only the configured `ChatMemory` store—it is not a “forget everywhere” button.

---

## 14. Measuring Filter Impact

### 14.1. Never Log Raw Content into Metrics

Track counters and timings **free of user content**:

| Metric | Goal | Caution |
| --- | --- | --- |
| `memory_write_allowed_total` | Count allowed messages. | Tag by message type, never raw text. |
| `memory_write_redacted_total` | Rate of messages masked with markers. | Never attach emails/tokens as metric labels. |
| `memory_write_dropped_total` | Writes omitted per policy. | Monitor impact on context completeness. |
| `memory_write_rejected_total` | Unsupported payloads/policy failures. | Never emit exceptions carrying raw secrets. |
| `memory_filter_latency` | Processing overhead at write time. | Track p95/p99 under load, separate from JDBC latency. |
| `memory_readback_violation_total` | Cases where prohibited patterns survive readback. | Use synthetic/test data whenever possible. |
| `memory_context_quality` | Follow-up accuracy after redaction. | Use labeled eval sets, not token counts alone. |

Avoid metric tags with arbitrary `conversationId` values due to privacy and **high-cardinality** observability costs. For real failures, log **reason codes**, message type, and policy-compliant correlation IDs—never full message contents.

### 14.2. Latency and Cost

Deterministic Java filters are far cheaper than invoking an auxiliary model to classify text. However, pathological regexes on huge inputs, media scanning, remote DLP services, or LLM classifiers can spike `p95` and cost.

Layer checks efficiently:

1. Validate size, message type, and metadata locally first.
2. Run evaluated secret/PII detectors for high-priority patterns.
3. Call remote DLP services per policy with bounded timeouts if needed.
4. Persist only after mandatory steps pass; if DLP fails, never treat failure as `ALLOW`.
5. Use an outbox or async worker on **already-cleared data** for semantic indexing—never push raw inputs onto unprotected queues.

### 14.3. Fail-Open vs. Fail-Closed Policies

**Fail-open:** if the filter errors, raw data still saves. This poses severe privacy risk.

**Fail-closed:** if payload safety cannot be verified, refuse to write memory. For sensitive data this is the safer default, though it may break continuity or fail requests.

Production designs must state clearly:

- Is memory optional or mandatory?
- Should the user still receive an answer if memory cannot be saved?
- Must the user be notified when memory was not saved?
- Are there safe retries/fallbacks that **never** persist raw data?
- How are raw inputs kept out of logs and error handlers?

Never allow implicit “fail-open for convenience” when security or compliance forbids persisting that data class.

---

## 15. Guided Hands-On Labs

### Lab A — Block Passwords at `ChatMemory.add`

Using `TextOnlyRedactionPolicy` and `FilteringChatMemory`:

1. Create an in-memory `MessageWindowChatMemory`.
2. Wrap it in the decorator.
3. Add a `UserMessage` containing `password=DEMO_SECRET_123`.
4. Read memory back via `get`.
5. Confirm the raw secret is gone while PostgreSQL context remains if supplied.

**Pass when:** demo data is redacted **before** persistence, not merely masked at display time.

### Lab B — Filter Assistant Replies Too

Simulate an `AssistantMessage` repeating a synthetic secret. Verify readback after `memory.add(...)` and after running a fake `ChatModel` through `MessageChatMemoryAdvisor`.

**Pass when:** both user and assistant write paths share the policy rather than relying solely on a `before` Advisor.

### Lab C — Catch Bypass Paths

Build a test service with two methods:

~~~text
safeWrite   -> FilteringChatMemory.add(...)
unsafeWrite -> ChatMemoryRepository.saveAll(...) directly
~~~

Use a mock repository to verify which path hits the policy first. Refactor dependency injection so ordinary services cannot inject the raw repository when they only need `ChatMemory`.

**Pass when:** writers are controlled and the decorator is never claimed to guard direct repository bypasses.

### Lab D — Structured Messages

Construct messages with metadata, tool calls, or test media. Verify `TextOnlyRedactionPolicy` rejects them before persistence. Then design a `StructuredMemoryWritePolicy` understanding the schema and preserving IDs, roles, permitted metadata, and tool-call links.

**Pass when:** media/tool data is never silently dropped or waved through without detector support.

### Lab E — Streaming and Write Failures

Use a fake `ChatModel` emitting chunks before cancelling or failing. Verify:

1. Was a complete assistant response persisted?
2. If the write is rejected, what status does the caller see?
3. Does any fallback save raw data?
4. How does `doFinally` emit terminal metrics?
5. Does the repository hold unexpected records when a stream finishes partially?

**Pass when:** visible output is cleanly separated from data cleared for persistence.

### Lab F — Vector Store and Forget Requests

Persist a sanitized message in memory and create a derived `Document` for test indexing tagged with `sourceId`. Then issue a deletion request and simulate a delayed indexing job.

**Pass when:** the `VectorStore` retains no documents in the deleted scope, the stale job cannot resurrect tombstoned data, and `ChatMemory.clear` is not mistaken for cross-store deletion.

### Lab G — Migrating from ChatMemory to Session Memory

On Spring AI 2.1, design a `SessionServiceDecorator` wrapping event writes. Produce user, assistant, tool-result, and custom events and define policies for each. Test a version-checked `appendEvents` batch containing one disallowed payload.

**Pass when:** invalid batches never append partially, ordering/versioning stay intact, and required provenance is preserved.

---

## 16. Minimum Test Matrix

| Case | Required Outcome |
| --- | --- |
| Normal plain-text message | Stored, read back, and meaning preserved. |
| Key=value password | Raw value absent in repository. |
| Synthetic email | Masked per demo policy. |
| Unmatched secret format | Never claimed safe; extended suite handles it. |
| Assistant echoes secret | Redacted too, not only user input. |
| Message with sensitive metadata | Metadata never ignored; demo `REJECT`s. |
| `ToolCall` or `ToolResponseMessage` | Never silently saved raw; structured policy or `REJECT`. |
| Media/files | Explicit format policy or `REJECT`. |
| Policy throws error | Never falls back to persisting raw. |
| Batch with one unsupported item | Preceding items never commit before failing. |
| Redacting twice | Markers do not duplicate or leak secrets. |
| Two distinct conversations | Zero data or permission bleed. |
| Concurrent requests on same conversation | Ordering guaranteed if required by domain. |
| Retries/tool loops | Critical write side effects do not duplicate. |
| Stream cancellation/error | Partial response never recorded as completed. |
| Service calling repository directly | Architecture tests catch the bypass. |
| Independent vector index | Pre-index policy enforced there too. |
| Versioned session `appendEvents` | Transactions/optimistic concurrency stay intact. |
| Delete during active write | Tombstone prevents data resurrection. |
| UI reply holds secret while memory does not | Memory redaction is not confused with input/output guardrails. |

---

## 17. Common Misconceptions

**“Using `MessageWindowChatMemory.maxMessages` already protects sensitive data.”** No. Windows bound message count; they neither classify PII nor purge copies in other stores.

**“A single `before` Advisor filters all memory writes.”** No. Assistant responses can be saved on the return path, and other write paths may bypass that Advisor.

**“A `ChatMemory.add` wrapper blocks the Vector Store.”** No. `VectorStoreChatMemoryAdvisor` and indexing workers have separate write paths.

**“A regex for `password` is enough.”** No. Secrets take many forms, and PII can live inside media, tool payloads, or metadata.

**“Every `Message` can be rebuilt from `getText()`.”** No. Metadata, media, roles, tool calls, and IDs can be lost; do that only in verified text-only scopes.

**“Dropping individual messages never hurts conversation flow.”** It can break turn continuity, leave missing antecedents, or shatter tool-call correlation.

**“If the policy rejects a write, save raw so context isn't lost.”** That bypasses security policy rather than providing a safe fallback.

**“If memory is redacted, the model definitely never saw the secret.”** No. The current prompt, logs, or SSE may carry it on separate paths.

**“Session compaction deletes sensitive data.”** No. Compaction updates the active view while original events can remain in the log.

**“Clearing `ChatMemory` deletes all embeddings and backups.”** No. Each store's lifecycle must be managed explicitly.

---

## 18. Pre-Deployment Checklist

- [ ] Confirm Spring AI version and matching `ChatMemory`/`SessionService` APIs.
- [ ] Define `ALLOW`/`REDACT`/`DROP`/`REJECT` rules per data type and purpose.
- [ ] Place filters at actual write points, not only in an Advisor's `before` hook.
- [ ] Enforce policy on both `UserMessage` and `AssistantMessage`.
- [ ] Inspect metadata, media, tool calls, and null text—not just text regexes.
- [ ] Never rewrite structured messages via text-only constructors that drop fields.
- [ ] Reject or explicitly handle unsupported writes without falling back to raw.
- [ ] Verify `ChatClient` wiring receives the exact `FilteringChatMemory` bean.
- [ ] Inventory and guard all direct repository writers.
- [ ] Enforce user/tenant/conversation authorization before every memory operation.
- [ ] Assert sanitized readback after persistence.
- [ ] Account for `DROP`/`REDACT` effects on turn continuity and tool events.
- [ ] Define error handling, stream cancellation, retries, and consistency policies.
- [ ] Ensure filters, logs, and metrics never record raw secrets during diagnostics.
- [ ] Apply content filtering when creating summaries, embeddings, and `VectorStore` entries.
- [ ] Plan remediation for legacy data stored before the filter existed.
- [ ] Implement forget workflows and tombstones preventing post-delete resurrection.
- [ ] Test assistant replies, metadata, media, cross-tenant isolation, and concurrency.
- [ ] On Spring AI 2.1+, evaluate `SessionServiceDecorator` and Session Memory.

## 19. Self-Assessment Questions

1. Why does filtering only in a pre-model custom Advisor fail to protect every memory write?
2. Which `ChatMemory` method should a decorator override so single-message overload writes are caught too?
3. How does `REDACT` differ from `DROP` and `REJECT_WRITE`?
4. Why must metadata and media be inspected even after text is masked?
5. Why is `new AssistantMessage(cleanText)` unsafe for real-world messages?
6. When a memory write is rejected, may the app persist raw data to avoid losing context?
7. Why must `AssistantMessage` be filtered as well as `UserMessage`?
8. Can a `ChatMemory` decorator block `VectorStore.add` or direct SQL writers?
9. If `UserMessage` is dropped while `AssistantMessage` is kept, what semantic flaw arises?
10. Why does a stream finishing not guarantee memory/vector stores saved cleanly?
11. Does `SessionServiceDecorator` wrap manually constructed services or only auto-configured ones?
12. Why must a wrapper never split a version-checked `appendEvents` batch into separate non-atomic calls?
13. Does `ChatMemory.clear` purge embeddings, caches, and backups?
14. How do you stop a stale index worker from re-persisting a message marked to be forgotten?
15. Which metrics measure safety effectively without storing raw prompts?
16. When a user sends a secret, what distinguishes persistence safety from model-transmission safety?

**Answer guide:** (1) assistant/other write paths; (2) `add(String, List<Message>)`; (3) mask content, omit content, refuse write; (4) secrets can reside in other fields; (5) drops metadata/media/tool calls; (6) no; (7) the model may echo secrets; (8) no; (9) history lacks an antecedent; (10) writes can fail or run async; (11) auto-configured ones—manual services must be wrapped explicitly; (12) breaks versioning/atomicity; (13) no; (14) source tombstones/versions; (15) redact/drop/reject counts and latency; (16) pre-persistence filtering differs from pre-provider filtering.

---

## 20. Official References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, Advisors, and Session Memory roadmap.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Memory Advisor integration, passing `conversationId`, and extension points.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): before/after hooks, ordering, and `CallAdvisor` vs. `StreamAdvisor`.
- [ChatMemory Javadoc — 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemory.html): `add`, `get`, `clear`.
- [ChatMemoryRepository Javadoc — 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `saveAll`, `findByConversationId`, and `deleteByConversationId`.
- [UserMessage Javadoc — 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/messages/UserMessage.html): message types, media, metadata, and builder.
- [AssistantMessage Javadoc — 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/messages/AssistantMessage.html): tool calls, media, text, and metadata.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active views, compaction, and `SessionService`.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): `SessionServiceDecorator` and append-events contracts.
- [SessionServiceDecorator Javadoc — 2.1](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/session/autoconfigure/SessionServiceDecorator.html): package location and wrapping auto-configured services.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `Document`, metadata, indexing, and filtered retrieval.

### Key Takeaway

**Content filtering belongs right before memory persistence and must guard every message type reaching that write point.** For legacy Chat Memory, decorating `ChatMemory.add` offers a clear extension point; for Session Memory 2.1+, consider decorating `SessionService`. Apply policy across inputs, replies, metadata, and tool payloads, and guard transcripts, Vector Stores, and summaries independently. Pre-write filtering **is not the same** as pre-model filtering or purging prior copies. A trustworthy implementation verifies readback, access control, write state, concurrency, errors, and forget requests.

---
