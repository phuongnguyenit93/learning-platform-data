# Filtering or Masking Sensitive Data Before Storage and Logging

## 1. Learning Objectives and Context

Suppose a Java learning assistant uses `ChatClient` and `MessageChatMemoryAdvisor`. A user accidentally sends the message: "Explain Spring Security. My mock email is student@example.invalid; test token is Bearer DEMO_TOKEN_123."

A single message can pass through many places: the HTTP request, `ChatMemoryRepository` history, prompts sent to the model, tool outputs, Vector Store, logs, traces, caches, and backups. If any copy still contains sensitive data, masking strings only in the UI fails to resolve the risk.

This lesson belongs to the **Data Security** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The direct focus is **filtering or masking sensitive data before storage and logging**, tied to managing conversational context via `ChatMemory`, `ChatMemoryRepository`, Advisors, `ChatClient`, and semantic memory in a Vector Store.

After this lesson, you will be able to:

1. Classify PII, credentials, business secrets, and unnecessary information.
2. Distinguish redaction, masking, tokenization, encryption, and data minimization.
3. Identify **three independent boundaries**: before the model, before storage, and before logging/tracing.
4. Write an illustrative Java filter for text-based emails and credentials.
5. Guard `ChatMemoryRepository.saveAll(...)` so assistant output is also inspected before persistence.
6. Configure Spring AI Observability safely and log useful events without raw prompts or completions.
7. Protect tool outputs, RAG documents, metadata, and streaming.
8. Enforce authorization per conversation ID, retention, data deletion, and test for false positives and false negatives.

> **Version:** Main examples use the traditional Chat Memory API from Spring AI 1.x/2.1.x. As of **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked deprecated in favor of **Session Memory**. `VectorStoreChatMemoryAdvisor` is not part of that deprecation. The security principles do not depend on which memory system is chosen.

## 2. Map of Where Data Can Be Copied

~~~mermaid
flowchart TD
    U["User/client"] --> API["Spring Boot API"]
    API --> POLICY["Authentication + authorization + data policy"]
    POLICY --> CHAT["ChatClient + Advisors"]
    CHAT --> MOD["ChatModel/provider"]
    CHAT --> MEMORY["ChatMemory / Session Memory"]
    MEMORY --> REPO[("Repository / DB")]
    CHAT --> TOOLS["Tools"]
    CHAT --> RAG["Vector Store / RAG"]
    API --> LOG["Access/Application Logs"]
    CHAT --> TRACE["Metrics/Traces/Error Reporting"]
    TOOLS --> TRACE
    MOD --> TRACE
    REPO --> BACKUP["Backup / Replication"]
    TRACE --> LOG
~~~

| Processing point | May contain | Risk to control |
|---|---|---|
| Request | Body, query string, Authorization header | Proxy or filter logs raw payload |
| `ChatClient` and Advisors | User/system prompt, history, completion | Prompt sent to provider or logged |
| `ChatMemoryRepository` | User/assistant messages and metadata | Data retained longer than needed |
| Session event log | Conversation events, tool calls/responses | Context view masked while raw event stays intact |
| Tool calling | Arguments, JSON result, exceptions | Secrets/PII fed back to model |
| Vector Store | Chunks, metadata, embeddings, query results | Embedding sensitive data or cross-tenant queries |
| Logs/traces/APM | Exceptions, prompts if enabled, span attributes | Concentrating private data in telemetry systems |
| Cache/backup/export | Old history copies | Deletion requests not propagated completely |

**Key point:** sensitive data does not exist only in `UserMessage.getText()`. It can reside in `AssistantMessage`, `SystemMessage`, tool call arguments, metadata, images/audio, URLs, filenames, and stack traces.

## 3. Data Classification and Handling Choices

| Category | Synthetic example | Suggested action |
|---|---|---|
| Credentials | Passwords, API keys, Bearer tokens, cookies | Never send to model/logs; strip or reject |
| Direct PII | Email, phone, address, government IDs | Redact/tokenize according to purpose |
| Indirect PII | Rare schedules, locations, job titles, identifying combinations | Assess re-identification risk; regex is insufficient |
| Financial/health | Account numbers, medical conditions | Stricter policies for access, retention, and handling |
| Organizational secrets | Customer docs, internal codes, signed URLs | Verify source permissions; minimize data |
| Technical content | Java APIs, versions, error codes | Avoid over-masking that breaks answers |
| Valid public data | Approved programming documentation | Store/retrieve within suitable retention |

Common techniques:

- **Data minimization:** never collect or forward unnecessary fields; prioritize this before any algorithm.
- **Redaction:** remove values, e.g., replacing an email with `[EMAIL_REDACTED]`.
- **Masking:** keep a permitted partial form; may still allow recognition.
- **Tokenization/pseudonymization:** use a surrogate token with mappings kept in a secure vault, reversible; not true anonymization.
- **Encryption:** protects data at rest and in transit, yet decrypted text remains sensitive; does not replace filtering before logging/model calls.
- **Anonymization:** reduces re-identification risk to an appropriate standard; not achieved automatically just by replacing email with a stable ID.

Example:

~~~text
RAW (all synthetic data):
Email: student@example.invalid
Authorization: Bearer DEMO_TOKEN_123

SAFE:
Email: [EMAIL_REDACTED]
Authorization: [CREDENTIAL_REDACTED]
~~~

Never use real people's data in tests, demos, or documentation examples. For real credentials accidentally shared, in addition to blocking persistence/logging, follow a key revocation or rotation procedure per security policy.

## 4. Three Mandatory Boundaries to Separate

A system typically needs all three simultaneously:

1. **Before calling the model/Advisor:** filter user, RAG, and tool data that the model **must not receive**.
2. **Before writing to storage:** inspect content that memory/session/vector/transcript stores actually persist, including assistant responses.
3. **Before writing logs/traces:** never log raw prompts/completions, request bodies, tool payloads, or unnecessary identifiers.

~~~mermaid
sequenceDiagram
    actor U as User
    participant S as Chat Service
    participant P as SensitiveDataPolicy
    participant C as ChatClient + MemoryAdvisor
    participant R as Guarded Repository
    participant L as Logs/Metrics
    participant M as ChatModel
    U->>S: Raw user input
    S->>S: Authentication + authorization
    S->>P: Check/sanitize input
    P-->>S: Safe text
    S->>L: Event + counts, no raw text
    S->>C: Safe text + authorized conversationId
    C->>M: Policy-compliant prompt
    M-->>C: Assistant response
    C->>R: saveAll(messages)
    R->>P: Validate/sanitize before storage
    P-->>R: Accepted messages / reject
    R-->>C: Storage outcome
    C-->>S: Response
    S->>L: Result status + usage counts
    S-->>U: Policy-compliant response
~~~

If you filter only **before `ChatClient`**, the assistant may still reproduce sensitive data from history or tools. If you filter only **before the repository**, the prompt has already been sent to the provider. If you mask only **before logging**, the database and Vector Store still hold the raw text.

All control layers must share the same classification policy while guarding distinct enforcement points.

## 5. Java: A Text Filter to Learn the Principles

This is a small filter for **emails and a few labeled credential patterns**, not a production DLP suite. It illustrates using `Pattern`; you must test and add context-aware detectors for real data.

~~~java
import java.util.regex.Pattern;

public final class SensitiveTextMasker {

    private static final Pattern EMAIL = Pattern.compile(
        "(?i)(?<![\\w.%+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}(?!\\w)"
    );

    private static final Pattern BEARER = Pattern.compile(
        "(?i)\\bBearer\\s+[A-Za-z0-9._~+/=-]+"
    );

    private static final Pattern ASSIGNMENT = Pattern.compile(
        "(?i)\\b(?:api[_ -]?key|access[_ -]?token|password|secret)"
        + "\\s*[:=]\\s*[^\\s,;]+"
    );

    public String mask(String text) {
        if (text == null || text.isEmpty()) {
            return text;
        }

        String safe = BEARER.matcher(text)
            .replaceAll("[CREDENTIAL_REDACTED]");

        safe = ASSIGNMENT.matcher(safe)
            .replaceAll("[CREDENTIAL_REDACTED]");

        return EMAIL.matcher(safe)
            .replaceAll("[EMAIL_REDACTED]");
    }
}
~~~

Example:

~~~java
SensitiveTextMasker masker = new SensitiveTextMasker();

String safe = masker.mask(
    "student@example.invalid Authorization: Bearer DEMO_TOKEN_123"
);

System.out.println(safe);
// [EMAIL_REDACTED] Authorization: [CREDENTIAL_REDACTED]
~~~

**Never log `text` or raw user requests in real applications.** `System.out.println` here is solely for illustrating synthetic data.

### 5.1. Security Limits of Regex

- Misses arbitrary passwords, unlabeled tokens, or encoded/split values.
- Cannot inspect media, attachments, nested JSON structures, or metadata.
- Misses many phone formats, government IDs, or quasi-identifying combinations.
- Can falsely mask example emails in source code or programming language tokens.
- Complex regexes on very long inputs can consume CPU; enforce size bounds.
- External LLM-based detectors can themselves leak scanned text; evaluate where detectors execute.
- Data minimization cannot be achieved merely by masking emails while leaving other identifying details intact.

In production, combine field allowlists, purpose-based policies, secret detectors, tested PII detectors, context inspection, and **rejection** when data cannot be handled safely.

## 6. Filtering at Ingress Before ChatClient Runs

Example service for user text, where `ConversationAccess` and `Actor` are **application-defined types**, not Spring AI classes:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public final class SafeChatService {

    private static final Logger log =
        LoggerFactory.getLogger(SafeChatService.class);

    private final ChatClient chatClient;
    private final SensitiveTextMasker masker;
    private final ConversationAccess access;

    public SafeChatService(ChatClient chatClient,
                           SensitiveTextMasker masker,
                           ConversationAccess access) {
        this.chatClient = chatClient;
        this.masker = masker;
        this.access = access;
    }

    public String reply(Actor actor, String id, String input) {
        access.requireWriteAndActive(actor, id);

        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("Empty message");
        }

        String safeInput = masker.mask(input);

        // Log only counts; never log input or safeInput.
        log.info("chat_request_received inputChars={} redacted={}",
            safeInput.length(), !safeInput.equals(input));

        return chatClient.prompt()
            .user(safeInput)
            .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
            .call()
            .content();
    }
}
~~~

Assumed domain types:

~~~java
public record Actor(String tenantId, String userId) {}

public interface ConversationAccess {
    void requireWriteAndActive(Actor actor, String conversationId);
}
~~~

In a real codebase, place top-level `public` types in separate Java files. Register the `SensitiveTextMasker` bean in the Spring context as well. `ConversationAccess` must derive the actor from an authenticated Security principal, never trusting a client-declared `tenantId`.

When using `MessageChatMemoryAdvisor`, `ChatClient` must have the Advisor wired and pass `ChatMemory.CONVERSATION_ID` on each request. **Masking user input does not mean the assistant's reply or tool outputs are safe to persist.** Enforce the storage boundary next.

## 7. Filtering or Rejecting Before ChatMemoryRepository.saveAll

The legacy repository interface in Spring AI defines:

~~~java
List<String> findConversationIds();
List<Message> findByConversationId(String conversationId);
void saveAll(String conversationId, List<Message> messages);
void deleteByConversationId(String conversationId);
~~~

A Memory Advisor can persist the assistant's reply **before** the service receives the string returned by `.call().content()`. Calling `masker.mask(answer)` in the controller after `call()` completes is therefore **too late** to prevent raw persistence.

One option is wrapping the real repository with a **decorator**.

### 7.1. Decorator Handling Only Text-Only USER/ASSISTANT Messages

The example below intentionally **rejects** metadata, media, tool calls, and unsupported message types. It teaches a fail-closed design, not a complete implementation for every model and repository.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class MaskingChatMemoryRepository
        implements ChatMemoryRepository {

    private final ChatMemoryRepository delegate;
    private final SensitiveTextMasker masker;

    public MaskingChatMemoryRepository(
            ChatMemoryRepository delegate,
            SensitiveTextMasker masker) {
        this.delegate = delegate;
        this.masker = masker;
    }

    @Override
    public List<String> findConversationIds() {
        return delegate.findConversationIds();
    }

    @Override
    public List<Message> findByConversationId(String id) {
        return delegate.findByConversationId(id);
    }

    @Override
    public void saveAll(String id, List<Message> messages) {
        List<Message> safe = messages.stream()
            .map(this::sanitizeTextOnly)
            .toList();

        delegate.saveAll(id, safe);
    }

    private Message sanitizeTextOnly(Message message) {
        if (!message.getMetadata().isEmpty()) {
            throw new IllegalArgumentException(
                "Metadata requires approved sanitization");
        }

        if (message instanceof UserMessage user) {
            if (!user.getMedia().isEmpty()) {
                throw new IllegalArgumentException(
                    "Media needs a separate DLP pipeline");
            }

            return user.mutate()
                .text(masker.mask(user.getText()))
                .build();
        }

        if (message instanceof AssistantMessage assistant) {
            if (assistant.hasToolCalls()
                    || !assistant.getMedia().isEmpty()) {
                throw new IllegalArgumentException(
                    "Tool/media content is unsupported");
            }

            return assistant.mutate()
                .content(masker.mask(assistant.getText()))
                .build();
        }

        // SystemMessage/ToolResponseMessage must have dedicated policies.
        throw new IllegalArgumentException(
            "Unsupported message type");
    }

    @Override
    public void deleteByConversationId(String id) {
        delegate.deleteByConversationId(id);
    }
}
~~~

Pay special attention to:

- `getMetadata()` may hold timestamps or valid domain metadata. This demo wrapper **rejects all metadata**; if the repository attaches timestamps on read, re-saving could be rejected. Production needs per-key/type allowlists and protection for nested values.
- System messages, tool messages, and images/audio must pass through dedicated policies; never fix errors by letting unknown types pass through untouched.
- Text rewriting must preserve roles and required technical fields. Never corrupt tool-call IDs or tool call/response boundaries.
- This wrapper does not scrub **raw data already persisted earlier**, nor does it stop other services from calling the underlying repository directly.
- If the sanitizer encounters unprocessable data, **never persist the raw original just to let the request succeed**.

### 7.2. Wiring the Guarded Repository into ChatMemory

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository safeRepository =
    new MaskingChatMemoryRepository(sourceRepository, masker);

ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(safeRepository)
    .maxMessages(12)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(memory).build()
    )
    .build();
~~~

`sourceRepository`, `masker`, and `chatModel` are application-configured beans. Audit dependency injection: if another `ChatClient` still receives the unguarded repository bean, it can persist raw data.

### 7.3. When Pre-Storage Masking Drops Needed Information

If a user asks "Which email did I register with?" while memory holds `[EMAIL_REDACTED]`, the model **cannot know the real email**. When legitimate business workflows need the email, query the authenticated and authorized account service instead of keeping raw PII in `ChatMemory` for the model to memorize.

If correlation across turns is mandatory, consider reference tokens backed by a secure mapping vault; never put plaintext back into prompts if the model does not need it.

## 8. Logging: Never Log Chat Content by Default

### 8.1. Dangerous Logging Patterns

~~~java
// Avoid in applications handling sensitive data:
log.info("request={}", request);
log.debug("prompt={}", prompt);
log.info("assistant={}", response);
log.debug("toolResult={}", toolResult);
log.warn("chat failed: " + exception.getMessage());
log.info("conversationId={}", conversationId);
~~~

Even with SLF4J `{}` placeholders, raw objects or `toString()` can expose messages/metadata. Exception messages and stack traces can likewise leak prompts or internal data.

Replace with events containing only metrics and error codes:

~~~java
log.info("chat_finished operation={} status={} inputChars={}",
    "reply", "success", safeInput.length());

log.warn("chat_failed operation={} errorCode={}",
    "reply", "MODEL_UNAVAILABLE");
~~~

Never log full content—even **after masking**—unless an approved, access-controlled debugging workflow is active; detectors still have false negatives, and indirect details can identify individuals.

### 8.2. Logging Safety Is More Than Java Code

Audit all of the following:

- HTTP request/response logging and reverse proxy access logs.
- Tracing/APM agents capturing span attributes or error details.
- JDBC/ORM SQL and bind-parameter logging.
- Model provider HTTP client logging.
- Tool execution logs, job queues, and caches.
- Crash reports, error reporting, and snapshots.
- Log management UIs and export/download permissions.

**Logs should support operational observability without becoming a full replica of chat history.**

## 9. Spring AI Observability: Never Enable Prompt/Response Logging Casually

Spring AI records metrics/traces for `ChatClient`, `ChatModel`, tools, and Vector Stores. Prompt, completion, and tool content can be highly sensitive; per official documentation, options exporting these payloads are **disabled by default**.

Explicit configuration example:

~~~yaml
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
    tools:
      observations:
        include-content: false
    vectorstore:
      observations:
        log-query-response: false
~~~

Distinguish the properties:

| Property | Effect |
|---|---|
| `spring.ai.chat.client.observations.log-prompt` | Logs prompts at the `ChatClient` layer |
| `spring.ai.chat.client.observations.log-completion` | Logs completions at the `ChatClient` layer |
| `spring.ai.chat.observations.log-prompt` | Logs prompts at the `ChatModel` layer |
| `spring.ai.chat.observations.log-completion` | Logs completions at the `ChatModel` layer |
| `spring.ai.chat.observations.include-error-logging` | Enables extra error logging inside observations |
| `spring.ai.tools.observations.include-content` | Exports tool argument/result contents |
| `spring.ai.vectorstore.observations.log-query-response` | Logs vector search response contents |

Some older versions used `include-prompt`/`include-completion`, which have since been renamed. Ensure properties match your running dependency version; a misspelled or outdated property can be silently ignored.

**These settings do not automatically disable logs from gateways, custom Advisors, tools, JDBC, APM agents, or application code.** Trace fields like conversation IDs, query text, query filters, and tool metadata can also be sensitive; establish exporter policies.

### 9.1. What Metrics Should Be Kept?

| Suggested field | Purpose | Notes |
|---|---|---|
| `operation` | chat/retrieve/tool | Low cardinality |
| `status` | success/failure/cancel | Never attach raw exception messages |
| `error_code` | Standardized error category | No prompt text |
| `elapsed_ms` | Latency | Numeric |
| `prompt_tokens/completion_tokens` | Cost | From provider/usage metadata |
| `message_count` | Memory size | Never log text |
| `redaction_count` | Rate of data requiring masking | Aggregate count, no identifying tags |
| `storage_rejected_total` | Persistence rejected by policy | Investigate without logging secrets |

Never use raw `userId` or `conversationId` as metric labels; cardinality explodes and user activity can be exposed.

## 10. Tool Calling and RAG: Minimize Data Before the Model Sees It

In Spring AI 2.1, `MessageChatMemoryAdvisor` runs outside the tool-calling loop by default, so it usually stores only user messages and final assistant messages rather than intermediate tool responses. Still, **tool results are sent to the model in the current turn** and can appear in tool logs.

### 10.1. Designing an Authorized Tool DTO

~~~java
import org.springframework.ai.tool.annotation.Tool;

public final class StudentTools {

    public record SafeStudent(
        String pseudonym, String course, String progress
    ) {}

    private final AuthorizedStudentService students;

    public StudentTools(AuthorizedStudentService students) {
        this.students = students;
    }

    @Tool(description =
        "Returns authorized study progress without private identifiers")
    public SafeStudent getProgress(String studentRef) {
        var student = students.requireVisible(studentRef);
        return new SafeStudent(
            student.pseudonym(),
            student.course(),
            student.progressSummary()
        );
    }
}
~~~

`AuthorizedStudentService` is an application-built interface/service responsible for obtaining the actor from the Security context and checking permissions. Never let the model pick a tenant via tool arguments; `studentRef` is only a lookup reference.

Because `progressSummary()` is free-form text, it must still be checked for sensitive data. A safe DTO requires **allowlisting fields and enforcing policies on values**, not merely renaming the class.

### 10.2. Filter Before Creating Embeddings

Once chat data or RAG documents enter `vectorStore.add(...)`, text may have already been sent to `EmbeddingModel` and stored as `Document`/embeddings.

~~~text
Data source
   |
   v
Classify + verify access + minimize
   |
   v
Redact text AND metadata
   |
   v
Chunk + sourceId + safe tenant metadata
   |
   v
EmbeddingModel -> VectorStore
   |
   v
Similarity search + authorization filter
   |
   v
Allowed evidence for prompt
~~~

Embeddings **are neither encryption nor anonymization**. Never treat masking an email **after retrieval** as sufficient when the raw original was already indexed and stored. If a source is unauthorized, exclude it at the metadata filter/authorization layer before any data enters the prompt.

## 11. Metadata, Media, JSON, and Other Message Types

Do not filter only `UserMessage.getText()`, because other data channels include:

- `UserMessage.getMedia()`: images, audio, attachments.
- `AssistantMessage.getToolCalls()`: JSON arguments that may contain tokens or IDs.
- `ToolResponseMessage`: payloads returned by apps/tools and stack traces.
- `SystemMessage`: may contain text interpolated from business data.
- `Message.getMetadata()`: timestamps, user/tenant IDs, file paths, URLs, headers, and custom attributes.
- Custom Advisor context: maps carrying application data through the chain.

Wrong:

~~~java
String sanitized = masker.mask(message.toString());
repository.saveAll(id, List.of(message)); // Still saves the raw original object!
~~~

Correct principle:

~~~text
Message
 -> Dispatch by Message type
 -> Inspect all fields capable of holding data
 -> Apply policy to text/metadata/media/tool arguments
 -> Construct a new object preserving role and valid structure
 -> Re-validate the full object
 -> Only then write to repository
~~~

For JSON, parse into DTOs/structures and apply field allowlists before serializing, rather than running blind regexes across raw JSON strings. If a data type is unsupported, **fail closed** and route through an approved pipeline; never pass it through by default.

## 12. Streaming: Do Not Mask Per Chunk and Assume Safety

An email can be emitted across multiple model chunks:

~~~text
chunk 1: "student"
chunk 2: "@example"
chunk 3: ".invalid"
~~~

If you run `masker.mask(chunk)` on each chunk independently, no single chunk contains the complete email, so the characters slip straight into SSE or logs.

### 12.1. Two Distinct Requirements

**When the goal is safe logging:** never log **any chunk content**. Log only chunk counts, latency, token usage (if provided), and terminal status.

~~~java
Flux<String> safeToObserve = client.prompt()
    .user(question)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream()
    .content()
    .doOnNext(chunk -> incrementChunkCounter())
    .doOnError(error -> incrementErrorCounter())
    .doFinally(signal -> recordTerminalSignal(signal));
~~~

`incrementChunkCounter`, `incrementErrorCounter`, and `recordTerminalSignal` are **application-defined** metric callbacks that must be non-blocking and never log raw responses.

**When output must be masked before reaching clients:** you need a per-subscription stateful detector with a look-behind buffer long enough (and accepting slight buffering latency) to catch patterns across chunk boundaries. If safe detection cannot be guaranteed, **inspect the complete output before emitting** rather than streaming raw content.

In either case, avoid unbounded `collectList()` on long streams just to concatenate strings, as it spikes memory and degrades streaming UX. Test backpressure, timeouts, buffer limits, and cancellation behavior.

### 12.2. Errors/Cancellations Do Not Erase Already Emitted Data

When HTTP emits a few chunks and disconnects, the provider may keep running, tools may have executed, and the Memory Advisor may have written partial state. `onComplete`, `onError`, and `cancel` are distinct outcomes; **do not equate a canceled stream with a rollback**.

Never save each chunk as a complete `AssistantMessage` in `ChatMemory`. If the UI needs drafts, persist them in a separate store with `PARTIAL/FAILED/CANCELLED` states, access controls, and TTLs.

## 13. Tokenization and Separate Mapping Vaults

Some workflows need continuity across turns without exposing real identities to the LLM.

~~~text
Real data: "Analyze study plan for student@example.invalid."
Minimized prompt: "Analyze study plan for learner-ref-A17."
Separate mapping vault: learner-ref-A17 -> authorized profile.
~~~

The workflow should include:

1. Generate an unguessable surrogate identifier scoped to tenant, purpose, and expiration.
2. Store the mapping in an encrypted vault/store with access control and audit logging.
3. Pass only the reference token into prompts and memory when permitted.
4. When resolving back, authenticate the actor and re-check permissions at query time.
5. Delete or revoke mappings per retention and business rules.
6. Assess re-identification risk from other details remaining in the prompt.

Never call a plain SHA-256 hash of an email "anonymized": email addresses have a predictable value space and are easy to dictionary-attack. HMACs, scoped salts, and random tokens have different properties; choose based on your threat model and whether reversibility is needed.

**Masking data is not the same as removing access rights.** Even with tokens, the application must authorize resources and never treat such tokens as passwords or proof of ownership.

## 14. Authorization, Retention, and Right to Deletion

`ChatMemory` and `ChatMemoryRepository` select history by `conversationId`; they do not verify whether the caller owns that ID. Before continuing, listing, or deleting, enforce actor and tenant checks in the application layer.

~~~text
Authenticated security principal
        |
        v
Actor(userId, tenantId)
        |
        v
Check owner / grant / conversation status
        |
        v
Sanitize -> ChatClient/Memory Advisor -> Guarded Storage
~~~

Key points:

- Never share `conversationId = "default"` across accounts.
- `repository.findConversationIds()` is not a user-authorized listing API.
- `chatMemory.clear(id)` or `deleteByConversationId(id)` deletes only that store's scope, not separate transcripts, summaries, caches, or Vector Stores.
- When using Session Memory, the event log may still hold raw entries; a masked context view or compaction does not prove the underlying log is clean.
- While `DELETE` is running, stale streams can write data back afterward unless concurrency is coordinated. Use a `DELETING` state and appropriate write locks/fencing.
- Define backup retention, log retention, and rules for handling deleted data during restores.

### 14.1. Deletion Scope Table

| Store | What to do | Risk |
|---|---|---|
| `ChatMemoryRepository` | Delete messages for authorized ID | Copies may exist in other stores |
| `SessionRepository` | Handle session events per policy | Clearing context view does not mean deleting events |
| Transcript database | Delete/hide/purge per retention | UI cache may hold stale messages |
| Vector Store | Delete `Document`/embeddings by source ID or conversation ID | Old embeddings may remain retrievable |
| Caches, summaries | Invalidate/delete copies | Partially masked facts can still be sensitive |
| Logs/APM | Retention, redaction, and strict view permissions | Older logs may hold pre-policy data |
| Backups | Expiration cycles and restore rules | Restoring backups can reintroduce deleted data |
| Token vault | Delete/revoke mappings when required | Residual re-identification risk |

Never copy sensitive information into operational tickets when processing deletion requests. Use only authorized job IDs, statuses, and timestamps.

## 15. Cost, Consistency, and Quality After Masking

### 15.1. Functional Correctness

Masking can remove facts the model needs. For example, if a user asks which email is registered to their account while memory stores only `[EMAIL_REDACTED]`, the model **cannot know the real email**.

That is intentional behavior, not a Spring AI bug. When needed, the application should query the authenticated/authorized account service rather than turning LLM memory into the source of truth for identity.

### 15.2. Cost

Measure both detector cost and savings in storage and tokens:

- Frequency of masked items and rejected fields.
- Classification latency and CPU/API usage for DLP.
- History tokens sent via `ChatClient`; RAG/embedding tokens.
- Sizes of logs, Vector Stores, transcripts, and backups.
- Answer degradation caused by false-positive masking.
- Residual leaks caught by canary tests.

Never use chunk counts or character counts as exact token measurements; track real provider usage metadata where supported.

### 15.3. Consistency

If one service filters under an old policy version while another uses a new policy, history can contain inconsistent representations. To avoid this:

1. Track policy versions without exposing content.
2. Route multiple services through a unified processing gate.
3. Serialize requests per conversation ID when necessary to avoid lost updates.
4. Inspect existing data before migrating repositories or Session Memory.
5. Audit records **saved prior to enabling the policy** that still hold raw data.
6. For time-sensitive personal facts, never treat old and new entries as equal sources of truth.

## 16. Testing Filtering and Logging with Synthetic Data

Minimum test matrix:

| Scenario | Expected outcome |
|---|---|
| `student@example.invalid` | Replaced with `[EMAIL_REDACTED]` |
| `Bearer DEMO_TOKEN_123` | Replaced with `[CREDENTIAL_REDACTED]` |
| `password=DEMO_ONLY` | Replaced with `[CREDENTIAL_REDACTED]` |
| `Spring AI 2.1.0` | Technical version preserved intact |
| Message with metadata containing email | Demo decorator rejects |
| Message with tool calls/media | Demo decorator rejects; routed to dedicated pipeline |
| Assistant outputs synthetic email | Checked before persistence in repository |
| Tool returns JSON with `apiKey` field | Tool returns only allowlisted DTO |
| RAG document containing email | Filtered before embedding and checked at retrieval |
| Email split across multiple stream chunks | Zero raw chunks in logs |
| User A submits B's conversation ID | Rejected before reading memory |
| Chat deleted while streaming | No stale writer re-persists memory after deletion |
| Log/trace exporter with synthetic canary secret | Zero canary appearances in telemetry output |

### 16.1. JUnit Test for the Filter

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class SensitiveTextMaskerTest {

    private final SensitiveTextMasker masker =
        new SensitiveTextMasker();

    @Test
    void masksEmailAndCredential() {
        String safe = masker.mask(
            "student@example.invalid Bearer DEMO_TOKEN_123"
        );

        assertFalse(safe.contains("student@example.invalid"));
        assertFalse(safe.contains("DEMO_TOKEN_123"));
        assertTrue(safe.contains("[EMAIL_REDACTED]"));
        assertTrue(safe.contains("[CREDENTIAL_REDACTED]"));
    }

    @Test
    void doesNotDestroyTechnicalVersion() {
        assertEquals("Spring AI 2.1.0",
            masker.mask("Spring AI 2.1.0"));
    }
}
~~~

### 16.2. JUnit Test for the Storage Gate

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

class MaskingChatMemoryRepositoryTest {

    @Test
    void writesOnlyMaskedUserText() {
        var storage = new MaskingChatMemoryRepository(
            new InMemoryChatMemoryRepository(),
            new SensitiveTextMasker()
        );

        String id = "demo-001";

        storage.saveAll(id, List.of(
            new UserMessage("Contact student@example.invalid")
        ));

        String stored = storage.findByConversationId(id)
            .get(0).getText();

        assertFalse(stored.contains("student@example.invalid"));
        assertTrue(stored.contains("[EMAIL_REDACTED]"));
    }
}
~~~

This test **only proves the text-only `USER` message case with empty metadata**. It does not prove all `Message` types, media, tools, session events, or assistant outputs are safe.

### 16.3. End-to-End Testing

Use fake `ChatModel`/`EmbeddingModel` beans so no data leaves for real providers:

- Verify raw input never appears in memory, vector stores, access logs, tracing exporters, or error reports.
- Verify assistant output carrying a synthetic canary secret is filtered before storage.
- Test nested JSON inputs, Unicode characters, unlabeled secrets, and very large payloads.
- Create false positives like sample emails inside Java code; evaluate answer quality degradation.
- Test concurrency, retries, stream cancellation, and cross-tenant access attempts.
- Verify storage failures do not log raw messages inside exceptions.
- Test exclusively with **synthetic data**; never copy customer secrets into test environments.

## 17. Common Implementation Mistakes

| Symptom | Cause | Remediation |
|---|---|---|
| Controller masks input, yet DB holds email | Assistant output/tool/another write path hits repository | Guard the write boundary and all content sources |
| Logs clean, yet traces contain raw prompt | Observability/APM content export still enabled | Disable properties and inspect exporters |
| Regex tests pass, yet ID numbers leak | Detector lacks data categories and context | DLP/allowlists, test false negatives |
| Email leaks during streaming | Masking each chunk independently | Never log chunks; use stateful detector if masking output |
| Tool DTO still holds sensitive data | Unchecked free-form text fields | Inspect DTO values too, not only field names |
| Vector Store still holds old embeddings | Filtered post-embedding or cleared only `ChatMemory` | Redact before ingest, delete per source |
| Only masked data logged, yet users identifiable | Indirect PII or missed detector patterns | Data minimization, minimize log content |
| Hashed email used as ID and called "anonymized" | Hash vulnerable to dictionary lookup and correlation | Proper token/vault/retention controls |
| Fails to save messages with metadata | Demo wrapper supports text-only | Build dedicated metadata allowlist, never bypass |
| Next turn forgets email | Memory intentionally stored placeholder | Fetch from authorized account service |
| Another conversation appears in RAG | Missing actor/tenant check before retrieval | Enforce permissions server-side and filter vector queries |
| Deleted chat has old reply return | In-flight stream writes back, missing `DELETE` coordination | `DELETING` state + commit fencing + retry handling |
| Logs grow unboundedly | Logging full JSON responses/tools | Use event schemas, cap payload sizes/retention |
| Updated policy leaves old data raw | Existing stores not scanned | Migration/redaction/deletion plan for historical records |

## 18. Hands-on Exercises

### Exercise A — Sanitize Before ChatClient

Use `SafeChatService` with a fake `ChatModel`. Send a synthetic email and test credential. Verify what the model **actually receives** contains no raw values; logs contain only character counts and statuses.

**Pass criterion:** distinguish data in prompts, repositories, and logs.

### Exercise B — Guard Assistant Output Before Persistence

Wrap `MaskingChatMemoryRepository` underneath `MessageWindowChatMemory`, attach `MessageChatMemoryAdvisor` to `ChatClient`, and have the fake model return a synthetic email. Read back from the repository. Try a message with metadata to observe the demo gate reject it.

**Pass criterion:** zero raw values in either text-only user or assistant messages; never bypass on unsupported types.

### Exercise C — Audit Spring AI Observability

In a test environment, send canary `TEST_SECRET_MARKER_001` and `Bearer DEMO_TOKEN_123`. Inspect `ChatClient` logs, `ChatModel` logs, tool logs, HTTP access logs, traces, and error reporting.

**Pass criterion:** zero canary strings wherever policy forbids them; identify which properties control Spring AI logging and which sit outside the framework.

### Exercise D — Tools and RAG

Build a tool holding synthetic `email`, `apiKey`, and `progress`, returning only permitted fields. Ingest a `Document` containing a synthetic email through an ingestion pipeline that filters before embedding.

**Pass criterion:** zero secrets in tool results or embedding inputs; RAG queries stay within user/tenant scope.

### Exercise E — Streaming and Deletion Rights

Have fake streaming emit an email across multiple chunks, with a canceled request too. Ensure logs record no raw chunks and an active `DELETE` blocks streams from writing back deleted data.

**Pass criterion:** distinguish log-safe streaming from output-safe streaming; define policy for partial replies.

### Exercise F — Token Vault Design

Substitute a synthetic identifier with `learner-ref-A17` in prompts. Diagram the authorization check when resolving identity back, TTL, key management, and mapping deletion. Compare against hashing the email directly.

**Pass criterion:** clearly explain why pseudonymization is not anonymization and why account data need not live in `ChatMemory`.

### Self-Assessment Questions

1. Why does a regex in the controller fail to protect persisted assistant replies?
2. How does masking before calling the model differ from masking before the repository?
3. Which layer typically invokes `ChatMemoryRepository.saveAll(...)` when using a Memory Advisor?
4. Why is logging a `Message` object via `toString()` risky?
5. How do redaction, tokenization, and encryption differ?
6. Why is a reversible token still sensitive data requiring protection?
7. Which Spring AI observation properties govern prompt/completion and tool-result logging?
8. Why is turning off Spring AI logging insufficient when using reverse proxies or APM agents?
9. Can an email split across three chunks be masked if each chunk is processed independently?
10. Which kinds of sensitive data can reside in metadata and media?
11. Why doesn't generating an embedding make data anonymous?
12. When using a Vector Store, is tenant authorization required before retrieval?
13. Why should raw tool responses never be placed into memory automatically?
14. What should you do when privacy policy makes the model forget valid identifying info?
15. When deleting a conversation, which systems besides `ChatMemory` must be considered?
16. How do you verify zero secrets appear in logs without using real user data?

## 19. Summary

**Filtering or masking sensitive data before storage and logging** is a requirement spanning the entire conversation lifecycle, not a single `String.replace(...)` call.

- **Ingress:** authenticate, check permissions, and strip unnecessary data before calling `ChatClient` or building prompts.
- **Storage:** guard `ChatMemoryRepository`, Session Memory, transcripts, and Vector Stores at the write boundary; cover assistant messages, tools, metadata, and media.
- **Logging:** omit prompt/completion content by default; audit Spring AI Observability, tools, HTTP proxies, APM, and error handling.
- **Lifecycle:** enforce per-conversation/tenant access control, retention, replica tracking, safe deletion, and remediation of previously stored data.

In **SPRING_AI_MEMORY_ADVISORS**, `MessageChatMemoryAdvisor` and `MessageWindowChatMemory` manage context; they are not DLP engines, do not verify who owns `conversationId`, and cannot guarantee every copy is purged. Prefer **the least data needed for the task**, keep authoritative values in access-controlled source systems, and make logs operationally useful without turning them into secret copies of chat history.

### References

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `ChatMemoryRepository`, Advisors, and Session Memory direction.
- [Spring AI Reference — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): prompt/completion logging, tool arguments/results, and Vector Store responses.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loops, tool data, and Memory Advisor ordering.
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisors and context in `ChatClient`.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): wiring Advisors, passing conversation IDs, and invoking models.
- [Spring AI Reference — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filters, `Document`, and embeddings.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): object-level authorization in applications.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data not to log, validation, redaction, and log protection.
- [OWASP Insecure Direct Object Reference Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html): checking authorization per conversation ID.
