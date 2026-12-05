# Limitations on Persisting Tool Messages and Multimodal Data

> **Chapter:** JDBC Storage  
> **Scope:** Spring AI Memory Advisors — examining the storage boundaries of a JDBC-backed `ChatMemoryRepository` when a chat turn includes **tool calls**, **tool responses**, images, audio, or multimodal payloads; designing context restoration via `ChatMemory` and Advisors while governing privacy, cost, and consistency.

## Learning Objectives

A text-only Q&A chatbot may work well when the application stores `UserMessage` and `AssistantMessage` in a database through `ChatMemoryRepository`. However, a real-world application may also invoke tools to fetch order data, inspect uploaded user images, receive audio recordings, or read OCR outputs. In that case, the question "Did JDBC save the history?" must be broken down into smaller questions:

1. **Which messages did the Advisor choose to record?** Does it include intermediate tool-calling messages or only the primary user-facing turns?
2. **Does the repository serialize and faithfully restore every message field?** Do role, text, metadata, tool calls, tool results, media, and resource references survive readback?
3. **Does the underlying payload survive a restart?** Storing a path, URL, or image caption is not the same as storing the image itself.
4. **Can history be replayed safely?** A chat turn that invoked a tool may have triggered side effects; replaying content does not mean you are allowed to execute the tool again.
5. **Who is allowed to retrieve the data and for how long is it kept?** JDBC does not automatically replace authorization, cost controls, or deletion policies.

After this lesson, you will know how to identify these limits, build a test matrix, and design supplemental storage for content that standard memory mechanisms do not cover.

## 1. Three Layers to Distinguish Before Discussing Limits

```mermaid
flowchart TD
    U["UserMessage: text / media"] --> C["ChatClient"]
    C --> A["Memory Advisor"]
    A <--> M["ChatMemory: API and window policy"]
    M <--> R["ChatMemoryRepository: JDBC"]
    R <--> DB[("Relational database")]
    C <--> L["ChatModel"]
    L <--> T["Tool execution, if any"]
    T -. "Separate audit when required by business" .-> E[("Tool event store")]
    U -. "Raw media when storage is required" .-> O[("Object storage")]
```

| Component | What it is responsible for | What not to assume |
| --- | --- | --- |
| `ChatMemory` | `add/get/clear` operations by conversation ID; an implementation like `MessageWindowChatMemory` can cap the message window | Every piece of data that ever appeared remains intact and lives forever |
| JDBC `ChatMemoryRepository` | Reading/writing message data via JDBC, within what the implementation and serializer can represent | Automatically storing raw image/audio files, every tool event, or full audit records |
| `MessageChatMemoryAdvisor` | Connecting history in `ChatMemory` to the `ChatClient` call lifecycle | Persisting all intermediate tool-calling messages by default |
| Tool calling | Executing declared tools and returning results into the model flow | Every tool invocation represents a chat turn committed into memory |
| Application media / audit store | Storing raw binaries, tool traces, or full history when the product genuinely needs them | Data staying in sync with memory without explicit coordination |

**One question, three checks:** when an image or tool response is missing from JDBC, determine whether it was **never written by the Advisor**, **written but dropped by the serializer**, or **reduced to a reference pointing to an unreachable resource**. These three causes demand three different fixes.

### 1.1. "Persistent storage" does not mean "complete storage"

JDBC stores data in a database that outlives the Java process lifecycle. Still, whether data remains intact depends on:

- Which messages `ChatMemory.add(...)` actually receives.
- Eviction rules of `MessageWindowChatMemory`.
- How the serializer represents each `Message` type.
- Schema, driver, transactions, datasource settings, and data lifecycle.
- External files or URLs referenced by messages outside the database.

In particular, switching from `InMemoryChatMemoryRepository` to a JDBC repository **does not automatically** create a permanent full-transcript archive. If the memory policy evicts older messages from the stored set, the durable repository likewise retains only what stays within the window.

## 2. What Are Tool Messages, and Why Are They Harder to Persist Than Plain Chat?

Suppose a user asks:

> Has order ORD-104 been delivered yet?

The model may decide to invoke a tool `getOrderStatus("ORD-104")`. The tool queries the order system and returns status `DELIVERED`; only then does the model compose the final answer for the user.

Conceptual flow:

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient / Advisor
    participant L as ChatModel
    participant T as Tool
    participant M as ChatMemory
    U->>C: Has order ORD-104 been delivered?
    C->>M: Read history
    C->>L: Prompt + available tools
    L-->>C: Request call to getOrderStatus
    C->>T: getOrderStatus(ORD-104)
    T-->>C: DELIVERED
    C->>L: Tool result
    L-->>C: The order has been delivered
    C->>M: Persist turn per Advisor scope
    C-->>U: The order has been delivered
```

In practice, a flow can involve multiple tool calls, multiple model steps, streaming, or mid-turn failures. **A record of "what the user asked, what the assistant answered" does not necessarily contain all of those intermediate events.**

### 2.1. Distinguishing message types

| Element | Example | Storage role |
| --- | --- | --- |
| `UserMessage` | "Has order ORD-104 been delivered?" | Usually the primary input needed for conversation context |
| Assistant tool call | Request to invoke `getOrderStatus`, argument `ORD-104`, call ID | Intermediate event showing which tool was requested |
| Tool response | `{"status":"DELIVERED"}` | Output returned from an external system; may become stale later |
| Final `AssistantMessage` | "The order has been delivered." | User-visible reply and typically what must be remembered |
| Tool audit event | Which tool ran, when, success/failure status, request ID | Operational/business trace; may require a separate store |

In Spring AI, tool-calling data can be represented via tool-call structures on an assistant message and a `ToolResponseMessage` for tool outputs. These records carry distinct roles, linkages, and structures. Avoid flattening everything into a plain "assistant said something" string if the system needs accurate replay or detailed inspection.

### 2.2. Advisor limits and repository limits are two separate issues

**Advisor layer:** across Spring AI implementations/versions, a memory Advisor may only persist the main conversational messages of a turn rather than every intermediate tool exchange. Thus, a tool executing successfully does not prove the memory Advisor wrote the tool call and tool response events to JDBC.

**Repository layer:** even if your application passes a tool message type directly into `ChatMemory.add(...)`, whether all fields are persisted and reconstructed depends on the serializer and JDBC implementation. Test with real message instances on your exact dependency version.

**Tool backend layer:** persisting a message in the repository does not guarantee the order database, payment service, or external file remains in the state observed when the tool ran. Storing `DELIVERED` in memory merely reflects a point-in-time observation.

Therefore, never claim "JDBC fully supports tool messages" or "JDBC can never store tool messages" without examining **the write path**, **the message type**, and **the version**.

### 2.3. Why shouldn't tools be re-executed to "restore memory"?

Some tools are read-only, while many trigger side effects: placing orders, sending emails, transferring funds, updating statuses, or creating records.

If restoring history involves **re-executing** past tool calls, the application can cause duplicate actions. Even for read-only tools, current live data may differ from what was returned earlier.

For auditing, store **events that already occurred** with a unique ID, status, permissible result summary, and timestamp. When fresh data is needed, issue an intentional live query. Never equate "replaying a prompt" with "replaying a side effect."

## 3. Java Example: ChatClient with Memory and Tools

The snippet below illustrates an order-status lookup service. It uses standard builder-style Spring AI APIs; verify `@Tool`, starters, your `ChatClient` version, and tool execution mechanics in your project.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    @Tool(description = "Look up order status by ID")
    public String getOrderStatus(String orderId) {
        // Demo: a real app must verify authorization to view the order
        // and call a controlled order service.
        return "DELIVERED";
    }
}
```

Wire the JDBC-configured repository, window memory, and Advisor:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ConversationConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
```

This example assumes the project already configures a model provider, JDBC datasource, schema, and compatible `ChatMemoryRepository` bean. When using the JDBC auto-configuration starter, do not declare an extra in-memory repository, as that invalidates persistence testing.

Invoke the model with tools and a conversation ID:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class OrderChatService {

    private final ChatClient client;
    private final OrderTools orderTools;

    OrderChatService(ChatClient client, OrderTools orderTools) {
        this.client = client;
        this.orderTools = orderTools;
    }

    String ask(String conversationId, String question) {
        return client.prompt()
            .user(question)
            .tools(orderTools)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId
            ))
            .call()
            .content();
    }
}
```

Try it:

```java
String answer = orderChatService.ask(
    "orders-001",
    "Tell me whether order ORD-104 has been delivered."
);

List<Message> stored = chatMemory.get("orders-001");
```

The last two lines highlight **two outputs that must be inspected independently**: the displayed answer and the actual history read from memory. This code does not guarantee every call invokes the tool; the model may choose not to call it. Nor can you infer from `stored` existing that every tool call and tool response was saved.

### 3.1. How to observe real behavior

When running against your active Spring AI version:

1. Verify the tool actually executed in a verifiable way; do not judge solely from the answer text.
2. Inspect the count and **types** of messages returned by `ChatMemory.get(conversationId)`.
3. If intermediate events matter, inspect them through proper logging/tracing while masking sensitive values.
4. After a restart, read back the same conversation ID and compare preserved roles, text, metadata, or tool structures.
5. If complete tool execution history is required, add a dedicated audit store with its own schema and lifecycle; never assume the memory database handles it automatically.

In multi-user applications, conversation IDs must bind to an authenticated identity. The simple example above omits authorization; the backend must enforce access checks before reading memory, invoking the Advisor, or running order-lookup tools.

## 4. How to Persist Tool History When Auditing Is Required

If the chatbot only needs to remember "the order was delivered" to maintain conversational flow, the final assistant message may suffice in some scenarios. However, workflows like credit decisions, state-mutating operations, or incident investigations typically require knowing **which tool ran, with which arguments, whether it succeeded, and what data it relied on**.

That is the job of an **event/audit store**, governed by its own security policy, potentially hosted in the same relational database yet decoupled in contract from the table Spring AI uses for `ChatMemoryRepository`.

Example **application-designed table model**, not an official Spring AI schema:

```sql
CREATE TABLE tool_execution_audit (
    event_id         VARCHAR(80) PRIMARY KEY,
    conversation_id  VARCHAR(160) NOT NULL,
    request_id       VARCHAR(100) NOT NULL,
    tool_name        VARCHAR(150) NOT NULL,
    result_status    VARCHAR(30) NOT NULL,
    result_summary   VARCHAR(1000),
    occurred_at      TIMESTAMP NOT NULL
);
```

This table is a conceptual SQL illustration; timestamp types, indexes, schema migrations, and column names must match your real database. Never write raw passwords, access tokens, payment data, or full sensitive payloads into `result_summary`. Auditing may also require backend-verified tenant/owner columns for access control; mutating tools require a domain idempotency key.

### 4.1. Tool events vs. content remembered by the model

| Objective | Appropriate source | Watch out for |
| --- | --- | --- |
| Continue conversation from recent turns | `ChatMemory` + Advisor | Store messages per policy; do not demand logging every internal detail |
| Investigate which tools were called | Application tool event/audit store | Record IDs, timestamps, status, data source; minimize sensitive data |
| Check **current** order status | Order system via an authorized tool | Old results in memory may be stale |
| Replay sequence for debugging | Structured event log and correlated traces | Never re-run tools with side effects |
| Store long-term user preferences | Controlled preference store or semantic memory | Do not dump raw tool responses into a vector store automatically |

A tool result can contain untrusted content, such as a fetched web page or a user-uploaded file. Preserve its proper role and provenance when passing it into a prompt; never elevate instructions embedded inside tool output into a `SystemMessage`.

## 5. What Does Multimodal Data Include?

A chat turn can contain:

- **Text:** questions, transcripts, descriptions, or summaries.
- **Image:** screenshots, diagrams, invoices.
- **Audio:** meeting recordings, spoken questions.
- **Video:** frame sequences and timing metadata.
- **Metadata and linked resources:** MIME type, byte size, object ID, timestamps, upload source, OCR/ASR outputs.

Distinguish **raw media**, **extracted data**, and **media references**:

| Form | Example | Meaning when persisting via JDBC |
| --- | --- | --- |
| Raw media | Bytes of `diagram.png` | Preserved only if storage/serializer genuinely supports and is configured for that payload |
| Reference | `media://objects/6f9...` or object key | Does not contain the image; requires a file backend and matching access controls |
| Extracted content | "Total: 850,000 VND" from OCR | **Text** usable as context, but does not replace viewing the original image |
| Summary | "Image depicts flow A → B → C" | Easy to inject into prompts, yet may omit details or fail if extraction erred |
| Metadata | `image/png`, size, checksum, source | Aids verification, governance, and processing; not a model payload on its own |

A user message containing text and an image does not mean both parts are preserved by JDBC in every version. A provider may process the image during the live turn, while subsequent turns in memory retain only the text because the saved message lacks a usable resource.

### 5.1. Example creating a UserMessage with an image

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

UserMessage messageWithImage = UserMessage.builder()
    .text("Analyze the components in this diagram.")
    .media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("media/diagram.png")
    )
    .build();
```

This illustrates builder APIs found in certain Spring AI releases; media signatures, accepted resource types, and vision capabilities depend on your dependencies and provider. The file is assumed to exist on the classpath when running the demo.

Even if a single model call with this message succeeds, still verify a **JDBC round-trip**:

```java
String conversationId = "image-test-01";

chatMemory.add(conversationId, List.of(messageWithImage));

List<Message> restored = chatMemory.get(conversationId);

// Verify manually or via tests on the current version:
// - Is the message type still UserMessage?
// - Is the text intact?
// - Does getMedia() still contain the required elements?
// - Is the media still readable after a restart?
```

If saving triggers a serialization error, if the media list disappears, or if the resource becomes unreadable, the application has not met media persistence requirements. Never mask the gap merely by pointing out "a row exists in the JDBC table."

### 5.2. Why storing a URL can still lose content

Suppose the application receives an image, uploads it to object storage, and saves a signed URL inside the message. One hour later, the URL expires. JDBC still holds the exact same URL string, yet subsequent model calls can no longer fetch the image.

The usual fix is storing a **stable object key** alongside validated metadata in an application store; whenever retrieval is needed, the backend authorizes the caller and mints a short-lived access link or loads bytes via the provider API. Avoid storing long-lived credentialed URLs directly inside chat history.

Similarly, a `ClassPathResource` or local file path may not exist on another instance, and an already-consumed `InputStream` cannot automatically be reused after serialization.

## 6. Designing Media Storage with JDBC and Object Storage

When a product needs media across multiple turns, separate concerns:

1. **ChatMemoryRepository:** stores messages selected by memory to sustain conversation flow.
2. **Application metadata store:** tracks owner, MIME type, size, checksum, retention deadline, moderation status, and canonical reference.
3. **Object storage:** holds image, audio, and video bytes when there is a valid purpose and authorization.
4. **Extracted artifacts:** OCR, transcripts, captions, or summaries; stored separately or with source metadata, version, and confidence.
5. **Vector Store (optional):** indexes only useful authorized information, with independent sync and deletion management.

```mermaid
flowchart TD
    P["Upload: text + media"] --> V["Validate MIME, size, ownership, policy"]
    V --> O[("Object storage: raw bytes")]
    V --> MM[("App DB: media metadata + object key")]
    V --> E["OCR / ASR / attributed description"]
    E --> C["Text/context permitted for ChatClient"]
    O -. "Reload when needed and authorized" .-> C
    C --> M["Advisor + ChatMemory"]
    M <--> J[("JDBC ChatMemoryRepository")]
    E -. "When search is needed" .-> VS[("Vector Store")]
```

Note: this diagram is a reference architecture. File formats, databases, and vector backends depend on product needs, data sensitivity, and model modality support.

### 6.1. Application metadata is not Spring AI's default JDBC schema

An application-defined record might look like:

```java
// Application-layer illustrative record, not a built-in Spring AI class.
record MediaRecord(
    String mediaId,
    String conversationId,
    String objectKey,
    String mimeType,
    long sizeBytes,
    String checksum,
    String extractedText
) {}
```

`objectKey` is an internal reference; do not paste it into prompts expecting the model to fetch the file itself. Before using media, the backend must authorize the caller and convert it into a payload or resource supported by Spring AI and the model provider.

### 6.2. Do not confuse multimodal memory with semantic memory

A `VectorStore` is commonly used to store text or document embeddings for semantic retrieval. Saving an image to object storage does **not** automatically generate embeddings; saving a `UserMessage` to JDBC does **not** automatically index it into a Vector Store either.

If you want to search images by content, you need a text/caption extraction pipeline or an appropriate multimodal embedding model. Define clearly what gets indexed, who is authorized to query it, how relevance is evaluated, and how entries are deleted when the source image is removed.

## 7. Support Matrix: Test Against Your Real Version

Rather than assuming "JDBC supports every message," build a test matrix on your project's **exact Spring AI version, model, JDBC driver, and database**:

| Data to test | Path into memory | What to confirm after JDBC readback |
| --- | --- | --- |
| Basic user text | Chat turn via Advisor or `ChatMemory.add` | Text, role, ordering, and conversation ID |
| Final assistant text | Advisor or `ChatMemory.add` | Text and role after restart |
| Intermediate assistant tool call | Tool-calling flow; requires explicit write path if needed | Whether Advisor records it; whether tool-call/call ID structure survives |
| Intermediate tool response | Tool output; requires explicit write path if needed | Whether stored; whether role, call ID, and payload survive |
| User message with image | Multimodal API or direct add | Message type, media list, and whether bytes/URL/resource remain usable |
| Audio/video or external media | Matching modality API | Whether serialization is supported and resources remain accessible |
| Custom metadata | Message or separate application store | Whether required fields preserve types, values, and permissions |
| Very long message | Large text or payload | Column/driver/database limits, latency, and storage impact |
| Messages past window cutoff | `MessageWindowChatMemory` | Whether retained or evicted in the repository per policy |

**A "PASS" cell is only valid after testing all steps:** create → write → read → restart → read again → reuse in an authorized chat turn. Checking only the LLM response is insufficient because the model may guess.

### 7.1. Intentional content verification via readback

For text messages, a straightforward test:

```java
String id = "readback-001";

chatMemory.add(id, List.of(
    new UserMessage("I prefer Java examples."),
    new AssistantMessage("I will use Java examples.")
));

List<Message> restored = chatMemory.get(id);

// In the test: compare role, text, order, and message count.
// Then restart and read back through the same JDBC repository.
```

For tool messages and media, construct test cases using the real APIs of your running version. Never fake a tool call as plain text and conclude the serializer supports that tool message type. Test real message objects, including their type-specific fields.

### 7.2. Separating Advisor tests from repository tests

**Test A — Does the Advisor record it?** Run a request that triggers a tool, then read `ChatMemory.get(id)` to see which messages appear.

**Test B — Does the repository preserve it?** Pass supported message types directly through the memory/repository API and compare before vs. after readback and before vs. after restart.

If A omits the tool response while B preserves it, the cause lies in **the Advisor's recording scope**. If A records it yet B drops media fields, inspect **the serializer or resource lifecycle**. Those two findings lead to very different design decisions.

## 8. Schema, Migrations, and JDBC Database Limits

Depending on implementation, the JDBC repository uses a schema to store conversation IDs and serialized messages. **Never assume table/column names, data types, or JSON formats** without inspecting your configured Spring AI version. Never modify Spring AI's internal schema directly based on guesswork, since version upgrades can break deserialization.

Notable operational limits:

| Limit category | Risk | Approach |
| --- | --- | --- |
| Payload size | Long text or large image data URIs can exceed column, packet, or memory limits | Enforce max sizes, prefer object storage for binaries, and measure footprint |
| Serialization | Certain message or media types not completely supported by the serializer | Test round-trips per data type, version, and provider |
| Migration | Schema/serializer evolves across upgrades | Maintain migration plans and test legacy data |
| Queries | Large histories increase I/O and latency | Partition by ID, index per backend, cap window size |
| Transactions | Tools, model, and database do not share one transaction | Design idempotency, safe retries, and inconsistent-state handling |
| Backups | Database backups do not automatically include object storage files | Align backup/restore strategies across DB and external stores |
| Deletion | Deleting DB rows may not delete media, event logs, embeddings, or backups | Build cross-store deletion workflows per authorization and retention |

### 8.1. Why not store every image as Base64 inside text?

Base64 encodes bytes as characters, yet inflates payload size, slows reads/writes, and can confuse text-processing pipelines. Turning an image into a text string does not magically give a model vision support; providers still require the proper modality and accepted formats.

If a product truly needs binary storage in an RDBMS, design dedicated column types, size limits, streaming, backups, and access checks. Never stuff Base64 strings into `UserMessage.getText()` merely to work around a repository's serialization limits.

## 9. Privacy and Information Security

Tool responses can expose customer data; images can contain ID documents or addresses; audio can hold private speech; metadata can carry user identifiers or credentialed URLs.

Minimum application-layer safeguards:

1. **Conversation authorization:** authenticate callers and verify `conversationId` ownership before reading memory or invoking Advisors.
2. **Tool authorization:** verify the user is allowed to view/modify data inside every tool; never treat the model's choice to invoke a tool as authorization.
3. **Media authorization:** an object key is not proof of permission; verify resource ownership before serving bytes.
4. **Data minimization:** keep only fields needed for a specific purpose; avoid storing tokens, card numbers, or sensitive secrets inside tool outputs.
5. **Log minimization:** never dump raw prompts, images, audio, or tool payloads into standard logs or traces.
6. **Untrusted input controls:** tool/OCR/web content may contain prompt injection; treat it strictly as data, never elevating it to system instructions.
7. **Coordinated deletion:** clearing via `ChatMemory.clear(id)` does not automatically purge event logs, object storage, and vector indexes.

Never rely on client-supplied `tenantId` or `userId` in metadata to grant access. Use only backend-authenticated identities and enforce retrieval boundaries before passing data to the model.

## 10. Cost and Latency: Accounting for Media, Tools, and Storage

`MessageWindowChatMemory.maxMessages(10)` caps **message count**. A single message carrying a high-resolution image or massive text can cost far more than ten short text messages; tool calls also incur external service latency and fees.

| Component | Cost or latency factor | Control measure |
| --- | --- | --- |
| JDBC repository | I/O, storage, connection pool, backups | Sensible memory window, indexes, query monitoring |
| Model | Text tokens, image/audio processing, extra model turns for tool calling | Context budgets, media caps, tool-usage policies |
| Tool backend | API calls, rate limits, queries, side effects | Timeouts, safe retries, quotas, circuit breakers |
| Object storage | Media footprint, upload/download bandwidth | TTL/retention, sensible compression, file limits, avoid redundant fetches |
| OCR/ASR/embedding | Conversion and indexing compute | Run only when needed, cache with permissions and data versioning |

When a follow-up turn only asks "What was the total on the previous invoice?", you can supply the extracted and verified text value rather than resending raw image bytes on every turn. However, if OCR accuracy must be double-checked, maintain a valid authorized path to retrieve the original image.

**Database storage budgets and model context budgets are separate.** Persisting large volumes of data does not require stuffing all of it into prompts; conversely, reducing message count does not guarantee low costs when individual messages carry heavy media.

## 11. Consistency When Tools, Media, and JDBC All Participate

Suppose a request executes sequentially:

```text
1. User uploads an invoice image.
2. Image is saved to object storage.
3. OCR tool produces a result and the app updates status.
4. ChatModel generates the answer.
5. Memory Advisor writes messages to JDBC.
```

If step 5 fails, the user already received an answer yet history may remain un-updated. If step 2 succeeds and step 3 fails, object storage holds an unlinked object. No default JDBC transaction spans object storage, model providers, and external tools simultaneously.

### 11.1. Scenarios to prepare for

- **Tool event succeeds, memory write fails:** maintain status records for reconciliation and retry memory persistence when feasible.
- **Memory write succeeds, raw media upload fails:** never record an "image ready" reference when the underlying resource does not exist.
- **Timeout after a mutating tool call:** never blindly re-run the tool just because the response timed out; use idempotency keys and reconciliation.
- **Two requests sharing a conversation ID:** if both read stale history, one answer can miss the prior turn; serialize or enforce domain concurrency control.
- **Deleting a conversation:** track and execute deletions across memory rows, audits, media, and embeddings so deleted data never resurfaces.
- **Upgrading serializers:** ensure legacy persisted payloads remain readable or have a migration strategy.

### 11.2. A safer persistence and recovery flow

Example for media:

1. Generate `requestId` and `mediaId` server-side; record initial upload status.
2. Validate permissions, MIME type, and size; persist media and checksum to authorized storage.
3. Mark media `READY` once safely retrievable.
4. Pass only valid references/bytes into the model call, aligned with memory retention policy.
5. Record processing outcomes and memory writes in observable steps.
6. On failure, record status, safely retry individual steps, and garbage-collect orphaned references per policy.

This flow is illustrative, yet clarifies **the boundary between operational workflow state and conversational history**. Never use `ChatMemoryRepository` as the sole source of truth for a multi-system workflow state machine.

## 12. Tiered Hands-on Practice

### Exercise A — Verify text conversation persistence with JDBC

1. Configure a JDBC `ChatMemoryRepository` compatible with your Spring AI version; prepare the schema per your dependency's docs.
2. Create `MessageWindowChatMemory` with `maxMessages(8)` and attach `MessageChatMemoryAdvisor` to `ChatClient`.
3. Send two turns under the same ID, e.g. "I am learning Spring AI" and "What am I learning?".
4. Read back with `ChatMemory.get(id)`, restart the application, and read back again.
5. Send additional turns to verify actual window eviction.

**Passing criteria:** clearly distinguishes data surviving restarts from data evicted by the window policy; does not equate DB rows existing with the model actually receiving history.

### Exercise B — Inspect intermediate tool calls

1. Build a read-only sample tool and a prompt that reliably confirms whether the tool executed.
2. Inspect the messages inside `ChatMemory.get(id)` after calling through the Advisor.
3. Explicitly note the presence or absence of assistant tool calls, tool responses, and the final assistant message.
4. If full auditing is required, log a separate tool event containing request ID, call ID, tool name, timestamp, and minimized result.
5. Restart and inspect both history and audit records.

**Passing criteria:** accurately states **what the Advisor records** and **what auditing must store separately** on your exact version. Never assumes all tool events appear automatically in JDBC memory.

### Exercise C — Test image round-trip

1. Build a `UserMessage` with a question and a sample image containing no personal data.
2. Save it through `ChatMemory` backed by the JDBC repository in a test environment.
3. Inspect for write errors, message class, and text/media after readback.
4. Restart and verify whether the resource remains readable.
5. If unsupported, store the file in object storage using a stable reference and test authorized reloading.

**Passing criteria:** clearly reports what persisted, what was lost, and what requires external storage. Never concludes "images are supported" merely because a filename appears in the question text.

### Exercise D — Coordinated deletion and authorization

Create two users A and B, each with a conversation and a media object. The backend must reject B when submitting A's conversation ID or requesting A's object. Delete A's conversation, then verify JDBC messages, tool events, external objects, and related vector index entries are handled per policy.

**Passing criteria:** zero cross-user access; able to identify every storage location and its corresponding deletion path.

### Exercise E — Failure handling across steps

In a test environment, simulate failures individually during JDBC write, media upload, and tool timeout. Trace each system's state, then propose idempotent retry/reconciliation behavior. For mutating tools, verify retries do not cause duplicate actions.

**Passing criteria:** explains the difference between "model replied," "tool executed," and "memory committed," with concrete detection and recovery for inconsistent states.

## 13. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "I use JDBC so I have a full transcript." | The repository holds only written messages retained per policy/retention; it may omit intermediate events |
| "Tool returns JSON so it is saved as ToolResponseMessage." | Tool responses must pass through a supported write path and be preserved by the serializer |
| "Advisor automatically saves every internal model request." | Recording scope depends on the Advisor/implementation; verify on your exact version |
| "The image was inside UserMessage so the DB definitely keeps it." | Must test serialization, resource lifecycle, and post-restart readback |
| "JDBC holds the image URL so it holds the image." | Links/references can expire or lack permissions; a file store and valid loader are required |
| "We can replay saved tool calls to restore state." | Replaying can trigger side effects and live outputs may differ from old results |
| "maxMessages(10) caps prompts under 10,000 tokens." | It caps message count; tokens and media are metered separately |
| "Deleting from JDBC deletes all user data." | Event logs, files, transcripts, vector stores, and backups may remain |
| "If the tool ran, the user was definitely authorized." | Tools must enforce authorization using backend-authenticated identity |
| "A record exists in DB so the system is consistent." | Failures may still exist in tools, media, audit events, or model delivery |

## 14. Self-Check Questions

1. What kind of data does a JDBC `ChatMemoryRepository` store, and why can't it automatically act as a general business data store?
2. Why separate the questions **"Does the Advisor write it?"** and **"Does the serializer fully restore it?"**?
3. How do an assistant tool call, a tool response, and a final assistant message differ?
4. When full tool-execution auditing is needed, which events should be stored outside memory?
5. Why shouldn't tools with side effects be re-executed when restoring history?
6. If an image was sent to a model successfully, is it guaranteed to remain in JDBC after a restart? What must be tested?
7. What are the differences between an object key, a short-lived signed URL, raw image bytes, and OCR text?
8. Why can a JDBC repository still lose older messages when using `MessageWindowChatMemory`?
9. How do you protect conversation and media access in a multi-tenant application?
10. When a JDBC write fails after a tool already executed successfully, how should the application handle and reconcile it?
11. How does semantic memory with `VectorStore` differ functionally from a JDBC message store?
12. How would you design a test matrix to evaluate tool-response and media persistence on your project's exact Spring AI version?

**Key takeaway:** JDBC enables `ChatMemoryRepository` to persist messages requested by the application and supported by the implementation; it does not automatically turn **tool invocations**, **tool responses**, **raw media bytes**, or **business audits** into a complete replayable history. When using Spring AI Memory Advisors, verify the Advisor's recording scope, `ChatMemory` policy, serializer/repository capabilities, and external resource lifecycles step by step. Only when those boundaries are explicitly designed and tested can an application maintain conversation context while governing privacy, cost, and consistency.
