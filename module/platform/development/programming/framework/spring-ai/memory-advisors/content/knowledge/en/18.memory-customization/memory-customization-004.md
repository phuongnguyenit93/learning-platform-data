# Serializing Roles, Content, Metadata, and Tool Linkage

> **Chapter:** Memory Customization  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Focus:** Preserving `Message` structure in Spring AI when saving/restoring `ChatMemory` or building repositories, event logs, and migration pipelines: roles, content, metadata, part ordering, and tool-call/tool-result pairs. This enables control over privacy, cost, consistency, and conversation resumption.

## 1. Real-World Problem: The Bot “Remembers” Words but Loses Structure

A Spring AI tutor application for Java learners follows this sequence:

1. User: “Tell me which lessons in the course are unfinished.”
2. Assistant calls tool `getCourseProgress` with arguments containing the course ID.
3. Tool returns the learner's progress data.
4. Assistant interprets the result and suggests the next lesson to study.

If each row is persisted simply by concatenating `message.getText()` or `message.toString()` into a `content` column, a restart can lose:

- **Roles**: which sentence came from the user, which was the assistant's reply, and which was a tool response?
- **Content structure**: a single message may contain ordered text, media, reasoning, tool calls, and tool results.
- **Metadata**: timestamps, sources, correlation IDs, data types/versions, and provider attributes that must be preserved.
- **Tool linkage**: which tool call does a tool result answer, with what matching ID and tool name?
- **Turn status**: have tool calls completed, or is a partial response still incomplete?

When these details vanish, resuming the conversation can go wrong, the model provider may reject the next prompt, or tool output may be misinterpreted as user speech.

**Serialization** converts an in-memory structure into a storable/transmittable format such as JSON or database records. **Deserialization** reconstructs the supported structure for further processing. A proper serialize/deserialize pair does not merely read text back—it preserves **the semantics of the conversation**.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish `SystemMessage`, `UserMessage`, `AssistantMessage`, and `ToolResponseMessage`.
2. Explain the roles of `Message.getMessageType()`, `getText()`, `getMetadata()`, and `getParts()` in Spring AI 2.1.
3. Design a storage record with schema version, conversation ID, sequence, role, content parts, metadata, and tool linkage.
4. Identify **lossy** transformations: saving text only, calling `toString()`, stripping provider payloads, or reordering parts.
5. Write Java code to construct, read, and validate a message sequence containing tool calls and tool results.
6. Build validation checks for IDs, ordering, and completeness of tool-call/result pairs before replay.
7. Contrast the storage capabilities of InMemory/Redis/Neo4j against the limitations of JDBC/Mongo `ChatMemoryRepository`.
8. Design tests for round-trips, restarts, concurrency, migrations, and persisted-data security.

## 2. Where Serialization Fits in Spring AI Architecture

~~~mermaid
flowchart TD
    A["ChatClient.prompt()"]
    B["MessageChatMemoryAdvisor"]
    C["ChatMemory: get / add / clear"]
    D["ChatMemoryRepository"]
    E["Serializer / Repository codec"]
    F[("Storage")]
    G["ChatModel / ToolCallingAdvisor"]
    A --> B
    B --> C
    C --> D --> E --> F
    B --> G
    G --> B
~~~

In the `ChatMemory` architecture:

- `ChatClient` and the Memory Advisor supply or augment messages in the prompt.
- `ChatMemory` decides **which messages are retained**: a recent window, cap, or custom strategy.
- `ChatMemoryRepository` decides **how messages are saved/read by conversation ID**; it does not decide retention policy.
- The **backend serializer** converts messages into the store's format and reconstructs them on retrieval.
- Tool invocations produce structured messages; whether the Memory Advisor sees them depends on its position in the Advisor chain.
- `ChatMemory` is not a complete log of everything that occurred; if you need an event log/audit trail, store it with an appropriate architecture.

### 2.1. Three Distinct Questions

| Question | Primary Component Responsible |
| --- | --- |
| How many messages to retain? | `MessageWindowChatMemory` or policy view |
| Where are messages persisted and restored? | `ChatMemoryRepository` / session repository / adapter |
| Which structure is saved for accurate replay? | Serializer schema + message/part/metadata/tool mapping |
| Who is allowed to read the conversation? | Application catalog and authorization |
| Which tool call owns a tool result? | `tool_call_id`, tool name, ordering, and linkage validator |
| Can it recover after a restart? | Durable backend + migration + compatible codec |

Do not modify `MessageChatMemoryAdvisor` just to work around JDBC dropping tool messages. Verify the repository's actual capabilities and Advisor placement relative to the tool loop.

## 3. Message Types and Roles

In the `org.springframework.ai.chat.messages` package, the key classes are:

| Java type | `MessageType` | Meaning | Typical Content |
| --- | --- | --- | --- |
| `SystemMessage` | `SYSTEM` | Application-supplied instructions/system context | Instructional text |
| `UserMessage` | `USER` | Message or input from the user | Text, media, content parts |
| `AssistantMessage` | `ASSISTANT` | Assistant reply or tool invocation request | Text, reasoning, tool calls, media |
| `ToolResponseMessage` | `TOOL` | Executed tool result | One or more tool results |

`Message.getMessageType()` returns an enum; never collapse everything to the string `"user"`. `ToolResponseMessage` carries `MessageType.TOOL` — not `MessageType.FUNCTION` — when switching in the 2.1 API.

Basic example:

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

List<Message> messages = List.of(
        new SystemMessage("You are a Java tutor."),
        new UserMessage("How do I study ChatMemory?"),
        new AssistantMessage(
                "Use ChatMemory with a Memory Advisor."));
for (Message message : messages) {
    System.out.printf("role=%s text=%s%n",
            message.getMessageType(),
            message.getText());
}
~~~

`getText()` may suffice to **render** a text-only transcript, but it is **not a complete representation for reconstructing every `Message` type**.

### 3.1. Why Role Must Be a Mandatory Field

The exact same text “Delete data” carries different authority depending on its origin:

- In `UserMessage`: a user request; authorization must be checked.
- In `AssistantMessage`: a model-generated response.
- In `ToolResponseMessage`: data text returned by a tool, potentially untrusted.
- In `SystemMessage`: application-level instruction managed under a dedicated policy.

If deserialization mistakenly turns a tool response into a system instruction, the model may treat untrusted tool output as a high-priority directive. Therefore, role is **not an arbitrary display label**—it is part of the safety and semantic contract.

### 3.2. Distinguishing Null from Empty

An `AssistantMessage` requesting a tool call may have **no text** while carrying `toolCalls`. That differs completely from an assistant returning an empty text response with no actions.

Your schema should distinguish:

- `text: null` when no text is present.
- `parts` or `toolCalls` may still be non-empty.
- An empty array differs from “field not supported by codec.”
- Never drop a message solely because `getText()` returns `null` or empty.

## 4. Spring AI 2.1: A Message Is an Ordered List of Parts

According to Spring AI 2.1 documentation, `UserMessage`, `AssistantMessage`, and `ToolResponseMessage` can hold an **ordered list of `MessagePart`**. Parts live in `org.springframework.ai.chat.messages.part`.

| Part | Content to Preserve |
| --- | --- |
| `TextPart` | A text segment; may carry its own payload/attributes |
| `ReasoningPart` | Reasoning/summary content, redacted flag, and provider info required for replay |
| `ToolCallPart` | Assistant tool call, ID/name/arguments, and custom attributes |
| `ToolResultPart` | Tool result, ID/name, multiple content parts, error flag, payload |
| `MediaPart` | Image, audio, video, or document |
| `UnknownPart` | Provider-specific content block not yet modeled by Spring AI |

**Part ordering can be semantically meaningful.** For example, the assistant may emit a sentence and then invoke two tools, or a tool result may contain text followed by media. If a serializer groups all text first and places tool calls afterward, it mutates the message.

~~~text
AssistantMessage
  parts[0] = TextPart("I will check the lessons...")
  parts[1] = ToolCallPart(id="call_a", name="courseProgress")
  parts[2] = ToolCallPart(id="call_b", name="courseCatalog")

ToolResponseMessage
  parts[0] = ToolResultPart(id="call_a", name="courseProgress",
                            content=[TextPart(...), MediaPart(...)])
  parts[1] = ToolResultPart(id="call_b", name="courseCatalog",
                            content=[TextPart(...)])
~~~

This snippet illustrates the **data model**, not exact Java constructor syntax.

### 4.1. View APIs Often Lose Information

| API | Useful For | What Can Be Lost If You Store Only This API's Output |
| --- | --- | --- |
| `getText()` | Displayed text content | Role, interleaved ordering, media, reasoning, tool linkage |
| `AssistantMessage.getToolCalls()` | Legacy record view of tool calls | Interleaved position with text/media and provider-specific details |
| `ToolResponseMessage.getResponses()` | Legacy text-only view of tool results | Nested media, error flag, payload, rich parts |
| `getMetadata()` | Inspecting message metadata | Does not replace `getParts()` |
| `getParts()` | Ordered content components | Requires a codec for each supported part |

For multimodal tool responses, `getResponses()` is merely a text-only projection of `ToolResultPart`; persisting it alone is **lossy**. Use `getResults()` and inspect nested content when full fidelity is needed.

### 4.2. Do Not Arbitrarily Drop Opaque Provider Payloads

A provider may require signatures or provider-specific payloads inside tool calls, reasoning, media, or unknown parts to continue a tool chain validly.

For instance, an OpenAI-compatible endpoint may return extra attributes such as `thought_signature`. Spring AI can keep them inside `ToolCallPart`'s `OpaquePayload` for faithful replay to that provider. **Stripping payloads or arbitrarily converting them to text** can cause the next request to be rejected.

Serializer design should persist:

- The part's `kind`.
- Fields needed to reconstruct the part.
- Typed and bounded `attributes`.
- `payload` with provider/kind/data if permitted by retention policy.
- Policy for unknown parts: store in a controlled form or **reject replay**; never treat as plain text.

**Do not confuse supporting a part type with permission to store all data.** Some reasoning or provider payloads may be sensitive or restricted by provider terms. Check policy before persisting, and apply encryption, retention, and access control accordingly.

## 5. Serialization Patterns That Easily Break

~~~java
// Insufficient to reconstruct a conversation with tools:
String saved = messages.stream()
        .map(Message::getText)
        .filter(java.util.Objects::nonNull)
        .collect(java.util.stream.Collectors.joining("\n"));
~~~

This strips all boundaries and roles; an assistant message containing only a tool call and no text disappears completely.

~~~java
// Never treat toString() as a long-term storage format:
String saved = message.toString();
~~~

`toString()` is for debugging, makes no JSON stability guarantees, cannot reliably parse back into typed objects, and can leak sensitive data into logs.

~~~java
// Never use unrestricted polymorphic deserialization on untrusted input:
Object arbitrary = objectMapper.readValue(json, Object.class);
// Never enable broad default typing to instantiate Java class names
// from an externally supplied @class field.
~~~

A safer codec requires **explicit schemas, type allowlists, versions, payload bounds, and validation before constructing `Message` objects**.

## 6. Proposed Storage Format: Versioned Envelope

Avoid storing a plain string array. A conversation record can look like:

~~~json
{
  "schemaVersion": 2,
  "conversationId": "t:T1:c:C42",
  "snapshotVersion": 7,
  "messages": [
    {
      "messageId": "m100",
      "sequence": 1,
      "turnId": "turn-9",
      "role": "USER",
      "parts": [
        { "kind": "text", "text": "Check my lesson progress" }
      ],
      "metadata": {
        "source": "chat-ui",
        "createdAt": "2026-11-28T09:00:00Z"
      }
    },
    {
      "messageId": "m101",
      "sequence": 2,
      "turnId": "turn-9",
      "role": "ASSISTANT",
      "parts": [
        {
          "kind": "tool_call",
          "id": "call_abc",
          "toolType": "function",
          "name": "getCourseProgress",
          "arguments": "{\"courseId\":\"spring-ai\"}"
        }
      ],
      "metadata": { "model": "selected-model" }
    },
    {
      "messageId": "m102",
      "sequence": 3,
      "turnId": "turn-9",
      "role": "TOOL",
      "parts": [
        {
          "kind": "tool_result",
          "id": "call_abc",
          "name": "getCourseProgress",
          "isError": false,
          "content": [
            { "kind": "text", "text": "{\"completed\":7,\"total\":10}" }
          ]
        }
      ],
      "metadata": { "source": "tool-execution" }
    },
    {
      "messageId": "m103",
      "sequence": 4,
      "turnId": "turn-9",
      "role": "ASSISTANT",
      "parts": [
        { "kind": "text", "text": "You have completed 7 out of 10 lessons." }
      ],
      "metadata": { "finishReason": "completed" }
    }
  ]
}
~~~

**This is an illustrative custom schema**, not Spring AI's default JSON output or the SQL table structure of `JdbcChatMemoryRepository`. Fields `messageId`, `turnId`, `snapshotVersion`, and `schemaVersion` are managed by the application.

### 6.1. Distinguishing ID Types

| ID | Scope | Usage |
| --- | --- | --- |
| `conversationId` | One conversation thread | Repository lookup and owner/tenant checks |
| `messageId` | One single message | Deduplication, audit, idempotency |
| `turnId` | One user turn and associated tool steps | Turn-level compaction |
| `sequence` | Increasing position within conversation | Restoring exact order |
| `tool_call.id` | One assistant tool invocation request | Linking to tool result |
| `snapshotVersion` | One stored snapshot revision | Detecting concurrent overwrites |
| `schemaVersion` | Serialization format version | Codec migration |

Never generate a fresh tool call ID during deserialization. That ID links back to the original request; changing it breaks correlation between request and result.

### 6.2. Schema Invariants to Enforce

- Role must belong to supported values only.
- Sequence defines order; never rely solely on timestamps because timestamps can collide.
- Message IDs are unique; turn IDs keep all steps of one turn grouped together.
- Every `tool_result.id` must match an earlier `tool_call.id`, unless the contract explicitly handles incomplete states separately.
- All metadata keys/types must be allowlisted; timestamps use UTC ISO-8601 when serialized to JSON.
- `schemaVersion` is checked before deserializing; unknown major versions must **fail closed** or pass through a migrator.
- Records must not contain unauthorized data; schemas never replace security/ACLs.

### 6.3. What to Persist and What to Avoid

| Store When Needed by Business Logic | Avoid or Handle Separately |
| --- | --- |
| Role, parts, tool linkage, order | Dumping arbitrary Java fields via unrestricted reflection |
| Internal conversation/user/tenant IDs and ACLs | Credentials, refresh tokens, API keys |
| Timestamps, schema version, source/version | Uncontrolled verbatim prompt/response logs |
| Tool error status and authorized results | Tool outputs containing unnecessary personal data |
| Properly scoped/TTL media references | Expiring signed URLs or unbounded huge base64 strings |
| Replay-permitted provider payloads | Sensitive reasoning disallowed from storage |

## 7. Metadata: Preserving Types, Provenance, and Lifecycle

`Message.getMetadata()` returns a `Map<String,Object>`. Because values are `Object`, serializing the raw map to JSON without type control causes silent bugs:

- An `Instant` comes back as a string rather than an `Instant`.
- Integer/long values can shift types under different parsers.
- Provider metadata may contain structures other than JSON scalars.
- Resources, lazy objects, or non-serializable values may appear.
- Not all metadata is permitted for long-term storage.

**Do not solve this by enabling Java polymorphic default typing on untrusted data.** Design an explicit codec for valid keys.

### 7.1. Three Metadata Categories

| Category | Examples | Handling |
| --- | --- | --- |
| Stable business metadata | `sourceId`, `turnId`, `documentVersion` | Fixed schema and explicit types |
| Operational technical metadata | `traceId`, `createdAt`, `sequence` | Bound lifecycle, privacy, and data types |
| Provider/model metadata | payloads, response metadata, reasoning signatures | Store only if permitted and needed for replay; versioned codec |
| Sensitive data | tokens, credentials, unnecessary PII | Do not persist, or encrypt/minimize per policy |

Distinguish **`Message` metadata**, **`ChatClientRequest.context()` metadata**, and **Vector Store `Document` metadata**. They have distinct lifecycles; adding a key to Advisor context does not guarantee `ChatMemoryRepository` persists it.

### 7.2. Example Timestamp Metadata

In Spring AI's JDBC `ChatMemoryRepository`, each message has a creation time; when read back it can be inspected via:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

List<Message> saved = memory.get(verifiedConversationId);

for (Message message : saved) {
    Object rawTime = message.getMetadata()
            .get(JdbcChatMemoryRepository.CONVERSATION_TS);

    if (rawTime instanceof Instant createdAt) {
        System.out.println(createdAt);
    }
}
~~~

`memory` and `verifiedConversationId` are variables from the application's Java context. Per the JDBC documentation, retrieved messages are ordered by `sequence_id`, and the timestamp in metadata is an `Instant` preserved across saves.

For custom JSON snapshots, you can use:

~~~json
{
  "metadata": {
    "createdAt": {
      "type": "instant",
      "value": "2026-11-28T09:00:00Z"
    },
    "sourceId": {
      "type": "string",
      "value": "lesson-42"
    }
  }
}
~~~

This is an **application-proposed format**, not a JSON structure mandated by Spring AI's JDBC repository. On read, permit only known `type` values and validate content bounds.

### 7.3. Allowlist Instead of Serializing Everything

Example extracting only specific string metadata tags into a DTO:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;

public final class SafeMetadata {

    private static final List<String> ALLOWED =
            List.of("app.sourceId", "app.turnId");

    private SafeMetadata() {
    }

    public static Map<String, String> encodeTags(Message message) {
        Map<String, String> tags = new LinkedHashMap<>();

        for (String key : ALLOWED) {
            Object raw = message.getMetadata().get(key);

            if (raw == null) {
                continue;
            }
            if (!(raw instanceof String text) || text.length() > 200) {
                throw new IllegalArgumentException(
                        "Unexpected metadata value for " + key);
            }
            tags.put(key, text);
        }

        return Map.copyOf(tags);
    }
}
~~~

This is only a **codec for two application-namespaced tags**, not a replacement for a full codec. Metadata required for replay (such as provider payloads) needs dedicated mapping; never silently drop fields marked as mandatory.

## 8. Linking Tool Calls to Tool Results

A basic tool-calling cycle:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant A as Assistant / Model
    participant T as Tool
    participant S as Serializer
    U->>A: "Check my progress"
    A->>S: AssistantMessage(toolCall id=call_17)
    A->>T: getCourseProgress(args)
    T-->>S: ToolResponseMessage(result id=call_17)
    T-->>A: Tool result
    A->>S: AssistantMessage(final answer)
    A-->>U: "You have 3 remaining lessons"
~~~

### 8.1. How Is a Tool Call Identified?

Spring AI provides `AssistantMessage.ToolCall` with these components:

~~~java
import org.springframework.ai.chat.messages.AssistantMessage;

AssistantMessage.ToolCall call =
        new AssistantMessage.ToolCall(
                "call_17",
                "function",
                "getCourseProgress",
                "{\"courseId\":\"spring-ai\"}");

System.out.println(call.id());
System.out.println(call.type());
System.out.println(call.name());
System.out.println(call.arguments());
~~~

Never parse `arguments` via naive string manipulation or rewrite JSON ad hoc; it is structured tool data and should remain intact across replay unless explicitly migrated. To validate JSON, parse with a JSON library enforcing length and depth limits.

### 8.2. Tool Results Reference the Same ID

~~~java
import org.springframework.ai.chat.messages.ToolResponseMessage;

ToolResponseMessage.ToolResponse result =
        new ToolResponseMessage.ToolResponse(
                "call_17",
                "getCourseProgress",
                "{\"completed\":7,\"total\":10}");
~~~

`result.id()` links back to `call.id()`; `result.name()` should match the tool name. When a turn makes two calls to the same tool, **the tool name alone cannot distinguish them**, so never use `name` as the unique key.

### 8.3. Valid Ordering During Replay

~~~text
USER    "Check progress and lesson list"
ASSISTANT [tool_call id=a, name=getCourseProgress]
          [tool_call id=b, name=getLessons]
TOOL    [tool_result id=a, name=getCourseProgress]
        [tool_result id=b, name=getLessons]
ASSISTANT "You have completed 7/10 lessons..."
~~~

If you store only the tool result's text and drop `call.id`, the model may fail to associate the data with the original request. If ordering is scrambled so a tool result appears before its call, some providers will reject the prompt or misinterpret it.

**Error cases also require structure:** `ToolResultPart.isError()` distinguishes an error result from a successful result. Never silently flatten an error result into plain text that tricks the assistant into thinking the tool succeeded.

### 8.4. Handling Missing IDs

Per Spring AI 2.1 Javadoc, `ToolResultPart.id()` can be `null` if a provider omits IDs (e.g., some Ollama usage patterns). **Never invent a random `tool_call_id` during reconstruction.** Depending on the provider, map by explicit order/contract or reject full replay if safe correlation is impossible.

The strict validator in the next section **assumes non-blank IDs from provider/tool execution**. For providers that do not supply them, failing that demo codec check is expected contract behavior, not proof the provider is always broken.

## 9. Java: Validating Tool Linkage Before Saving or Replaying

The example below uses Spring AI 2.1 classes directly. It verifies that tool results in a **completed transcript** reference previously declared tool calls.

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

public final class ToolLinkValidator {

    private ToolLinkValidator() {
    }

    public static void requireCompleteTranscript(
            List<Message> ordered) {

        Map<String, String> pending = new HashMap<>();
        Set<String> usedIds = new HashSet<>();

        for (Message message : ordered) {

            if (message instanceof UserMessage) {
                if (!pending.isEmpty()) {
                    throw new IllegalStateException(
                            "Previous turn has unfinished tool calls");
                }
                // Tool IDs must be unique within a turn.
                usedIds.clear();
            }

            if (message instanceof AssistantMessage assistant) {
                for (AssistantMessage.ToolCall call :
                        assistant.getToolCalls()) {

                    if (call.id() == null || call.id().isBlank()
                            || call.name() == null
                            || call.name().isBlank()) {
                        throw new IllegalStateException(
                                "Tool call is missing ID or name");
                    }

                    if (!usedIds.add(call.id())) {
                        throw new IllegalStateException(
                                "Duplicate tool call id: " + call.id());
                    }

                    pending.put(call.id(), call.name());
                }

                if (assistant.getToolCalls().isEmpty()
                        && !pending.isEmpty()) {
                    throw new IllegalStateException(
                            "Assistant answered before tools completed");
                }
            }

            if (message instanceof ToolResponseMessage toolMessage) {
                for (ToolResponseMessage.ToolResponse response :
                        toolMessage.getResponses()) {

                    if (response.id() == null
                            || response.id().isBlank()) {
                        throw new IllegalStateException(
                                "Tool result has no call ID");
                    }

                    String expectedName =
                            pending.remove(response.id());

                    if (expectedName == null
                            || !expectedName.equals(response.name())) {
                        throw new IllegalStateException(
                                "Orphan or mismatched tool result");
                    }
                }
            }
        }

        if (!pending.isEmpty()) {
            throw new IllegalStateException(
                    "Unfinished tool calls: " + pending.keySet());
        }
    }
}
~~~

**Exact scope of this validator:**

- Appropriate for **completed** transcripts with non-blank IDs and legacy text-view tool results.
- Not sufficient on its own to validate every `MessagePart` subtype or nested media.
- Does not replace checking `ToolResultPart.isError()`, provider payloads, partial streams, or tool authorization.
- If the system supports “awaiting tool confirmation” or in-flight calls without results yet, model a clear `PENDING` state schema instead of running a completion validator and mis-saving.
- Verify `sequence` order, message IDs, turn IDs, and snapshot versions at the repository layer before invoking the validator.

### 9.1. Testing with a Two-Tool-Call Sequence

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

List<Message> transcript = List.of(
        new UserMessage("Check progress and lesson list"),
        AssistantMessage.builder()
                .toolCalls(List.of(
                        new AssistantMessage.ToolCall(
                                "a", "function",
                                "getCourseProgress",
                                "{\"courseId\":\"spring-ai\"}"),
                        new AssistantMessage.ToolCall(
                                "b", "function",
                                "getLessons",
                                "{\"courseId\":\"spring-ai\"}")))
                .build(),
        ToolResponseMessage.builder()
                .responses(List.of(
                        new ToolResponseMessage.ToolResponse(
                                "a", "getCourseProgress",
                                "{\"completed\":7,\"total\":10}"),
                        new ToolResponseMessage.ToolResponse(
                                "b", "getLessons",
                                "[\"Memory\",\"RAG\"]")))
                .build(),
        new AssistantMessage("You have completed 7/10 lessons.")
);

ToolLinkValidator.requireCompleteTranscript(transcript);
~~~

Changing result `b`'s ID to `c` must throw. Removing `ToolResponseMessage` must trigger the pending check. Changing only the tool name while keeping the ID must trigger a mismatch error.

Note: this validates in-memory Java logic. It **does not mean every `ChatMemoryRepository` can persist raw tool message sequences**; see backend compatibility below.

## 10. Java: A JSON Codec with an Explicitly Declared Support Scope

For a hands-on exercise, you can start with a codec supporting **plain text and text-based tool-call/result pairs**. Correctness matters more than pretending to support every part type.

Define DTOs independent of library-internal Java classes:

~~~java
import java.util.List;
import java.util.Map;

public record StoredToolCall(
        String id,
        String type,
        String name,
        String arguments) {
}

public record StoredToolResult(
        String id,
        String name,
        String responseData) {
}

public record StoredTextToolMessage(
        String role,
        String text,
        Map<String, String> tags,
        List<StoredToolCall> calls,
        List<StoredToolResult> results) {
}

public record StoredTextToolTranscript(
        int schemaVersion,
        String conversationId,
        List<StoredTextToolMessage> messages) {
}
~~~

This is a **subset schema**: it covers role, text, two tool lists, and string metadata tags. It is **insufficient** to serialize `MediaPart`, `ReasoningPart`, `UnknownPart`, interleaved part ordering, or `OpaquePayload`. Therefore, encountering out-of-scope data must **reject encoding** rather than dropping fields.

### 10.1. Checking Which Parts the Demo Codec Supports

~~~java
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.part.MessagePart;
import org.springframework.ai.chat.messages.part.TextPart;
import org.springframework.ai.chat.messages.part.ToolCallPart;
import org.springframework.ai.chat.messages.part.ToolResultPart;

public final class DemoPartPolicy {

    private DemoPartPolicy() {
    }

    public static void requireSupported(Message message) {

        int textParts = 0;
        boolean hasNonText = false;

        for (MessagePart part : message.getParts()) {

            if (part instanceof TextPart text) {
                if (text.payload() != null
                        || !text.attributes().isEmpty()
                        || hasNonText) {
                    throw new IllegalArgumentException(
                            "Text order/payload unsupported");
                }
                textParts++;
                continue;
            }

            if (part instanceof ToolCallPart toolCall
                    && message instanceof AssistantMessage) {
                if (toolCall.payload() != null
                        || !toolCall.attributes().isEmpty()) {
                    throw new IllegalArgumentException(
                            "Rich tool call unsupported");
                }
                hasNonText = true;
                continue;
            }

            if (part instanceof ToolResultPart result
                    && message instanceof ToolResponseMessage) {

                if (result.isError()
                        || result.payload() != null
                        || !result.attributes().isEmpty()
                        || result.content().size() > 1) {
                    throw new IllegalArgumentException(
                            "Rich/error tool result unsupported");
                }
                for (MessagePart child : result.content()) {
                    if (!(child instanceof TextPart text)
                            || text.payload() != null
                            || !text.attributes().isEmpty()) {
                        throw new IllegalArgumentException(
                                "Non-text tool result unsupported");
                    }
                }
                hasNonText = true;
                continue;
            }

            // Media, reasoning, unknown part, or wrong role.
            throw new IllegalArgumentException(
                    "Unsupported part type: "
                            + part.getClass().getSimpleName());
        }

        if (textParts > 1) {
            throw new IllegalArgumentException(
                    "Multiple text parts unsupported");
        }
    }
}
~~~

This intentionally **fails closed**: the demo codec accepts at most one `TextPart` preceding tool parts without custom payloads/attributes, and tool results with at most one text part and no error flag. It avoids the common mistake of reading `getResponses()` and silently discarding media or error flags.

For real production support, expand the codec per `MessagePart` with full data, ordering, and versioning. **Never remove these checks just to let unsupported data slide through.**

### 10.2. From Message to DTO

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;

public final class TextToolMapper {

    private TextToolMapper() {
    }

    public static StoredTextToolMessage encode(Message message) {

        DemoPartPolicy.requireSupported(message);

        List<StoredToolCall> calls = List.of();
        List<StoredToolResult> results = List.of();

        if (message instanceof AssistantMessage assistant) {
            calls = assistant.getToolCalls().stream()
                    .map(c -> new StoredToolCall(
                            c.id(), c.type(),
                            c.name(), c.arguments()))
                    .toList();
        }

        if (message instanceof ToolResponseMessage tool) {
            results = tool.getResponses().stream()
                    .map(r -> new StoredToolResult(
                            r.id(), r.name(),
                            r.responseData()))
                    .toList();
        }

        return new StoredTextToolMessage(
                message.getMessageType().name(),
                message instanceof ToolResponseMessage
                        ? null : message.getText(),
                SafeMetadata.encodeTags(message),
                calls,
                results);
    }
}
~~~

This step **encodes one message within the text/tool scope**. The outer envelope schema needs conversation ID, version, sequence/turn ID, and transaction control fields. If required metadata is absent from `SafeMetadata.ALLOWED`, extend the typed DTO rather than skipping it and pretending round-trip fidelity holds.

### 10.3. From DTO Back to Message

Reconstruct the **exact subtype** by role and reject mismatched fields. For example, a TOOL message must never carry assistant tool calls.

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

public final class TextToolDecoder {

    private TextToolDecoder() {
    }

    public static Message decode(StoredTextToolMessage row) {

        Objects.requireNonNull(row);
        Objects.requireNonNull(row.role());
        Objects.requireNonNull(row.tags());
        Objects.requireNonNull(row.calls());
        Objects.requireNonNull(row.results());

        Map<String, Object> metadata =
                new LinkedHashMap<>(row.tags());

        return switch (row.role()) {
            case "SYSTEM" -> {
                requireNoTools(row);
                yield SystemMessage.builder()
                        .text(Objects.requireNonNull(row.text()))
                        .metadata(metadata)
                        .build();
            }
            case "USER" -> {
                requireNoTools(row);
                yield UserMessage.builder()
                        .text(Objects.requireNonNull(row.text()))
                        .metadata(metadata)
                        .build();
            }
            case "ASSISTANT" -> {
                if (!row.results().isEmpty()) {
                    throw new IllegalArgumentException(
                            "Assistant cannot contain tool results");
                }

                List<AssistantMessage.ToolCall> calls =
                        row.calls().stream()
                                .map(c -> new AssistantMessage.ToolCall(
                                        c.id(), c.type(),
                                        c.name(), c.arguments()))
                                .toList();

                yield AssistantMessage.builder()
                        .content(row.text())
                        .properties(metadata)
                        .toolCalls(calls)
                        .build();
            }
            case "TOOL" -> {
                if (!row.calls().isEmpty()
                        || row.text() != null
                        && !row.text().isEmpty()) {
                    throw new IllegalArgumentException(
                            "Tool message has invalid fields");
                }

                List<ToolResponseMessage.ToolResponse> results =
                        row.results().stream()
                                .map(r ->
                                        new ToolResponseMessage.ToolResponse(
                                                r.id(), r.name(),
                                                r.responseData()))
                                .toList();

                yield ToolResponseMessage.builder()
                        .metadata(metadata)
                        .responses(results)
                        .build();
            }
            default -> throw new IllegalArgumentException(
                    "Unsupported role: " + row.role());
        };
    }

    private static void requireNoTools(
            StoredTextToolMessage row) {
        if (!row.calls().isEmpty() || !row.results().isEmpty()) {
            throw new IllegalArgumentException(
                    "System/user message has tool fields");
        }
    }
}
~~~

**Assumptions to state explicitly:**

- DTO structures have already been validated for size, message count, required fields, and namespace.
- Supports only **at most one text part** per `DemoPartPolicy`, legacy tool calls, and error-free text tool results; does not support complex metadata.
- Does not restore typed timestamps, source provider payloads, media/reasoning, or interleaved ordering; if present, **reject the demo codec** and use a full-parts codec.
- Never executes tools while reading JSON. Decoding only reconstructs `Message` objects for prompts or history inspection; tool execution is a separate authorized step.
- The DTO records are **application-owned data contracts**, not Spring AI classes.

### 10.4. JSON Encode/Decode with Jackson

Spring Boot typically includes Jackson. With an explicitly configured mapper (without broad polymorphic default typing), you can write:

~~~java
import java.util.List;

import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.ai.chat.messages.Message;

ObjectMapper mapper = new ObjectMapper();

List<StoredTextToolMessage> rows =
        transcript.stream()
                .map(TextToolMapper::encode)
                .toList();

StoredTextToolTranscript persisted =
        new StoredTextToolTranscript(
                1, verifiedConversationId, rows);

String json = mapper.writeValueAsString(persisted);

// Assume this is JSON read from an application-owned store:
StoredTextToolTranscript restoredDto =
        mapper.readValue(json, StoredTextToolTranscript.class);

if (restoredDto.schemaVersion() != 1
        || !verifiedConversationId.equals(
                restoredDto.conversationId())
        || restoredDto.messages() == null) {
    throw new IllegalStateException(
            "Invalid transcript envelope");
}

List<Message> restored =
        restoredDto.messages().stream()
                .map(TextToolDecoder::decode)
                .toList();

ToolLinkValidator.requireCompleteTranscript(restored);
~~~

**Important:** this is a round-trip example for the stated subset. Production systems must bound byte size, message count, JSON nesting depth, text length, media refs, and item counts, and verify owner/tenant via the catalog before loading JSON. When using typed temporal metadata, design typed DTOs and configure the matching JSON module.

### 10.5. When Should You Write a Full-Parts Codec?

If your application uses:

- Images, audio, or files inside a `UserMessage`.
- Tool results with nested media.
- `ReasoningPart` or `UnknownPart`.
- Provider `OpaquePayload` values required for replay.
- Interleaved multi-part content where order matters.
- Tool histories with error flags, streaming states, or typed metadata.

then `StoredTextToolMessage` above is **unsuitable**. You need a part-level schema with a `kind` discriminator and subtype fields. During deserialization, `switch(kind)` over an **allowlist** and build each part accordingly. Store unknown kinds in a controlled format for migration or reject replay; never drop them silently.

## 11. Preserving Part Order, Metadata, and Provider Payloads in a Full Codec

A part-level schema can look like:

~~~json
{
  "role": "ASSISTANT",
  "parts": [
    {
      "kind": "text",
      "text": "Checking progress",
      "attributes": {},
      "providerPayload": null
    },
    {
      "kind": "tool_call",
      "id": "call_17",
      "name": "getCourseProgress",
      "type": "function",
      "arguments": "{\"courseId\":\"spring-ai\"}",
      "attributes": {},
      "providerPayload": {
        "provider": "provider-x",
        "kind": "call-signature",
        "data": "opaque-data"
      }
    }
  ]
}
~~~

This is an **illustrative design format**. `providerPayload` in Spring AI is represented by `OpaquePayload` and may contain data that must be replayed verbatim. Never treat it as application-derived, never strip it when unrecognized, and never forward it arbitrarily to a different provider.

### 11.1. Part-Level Adapter: One Codec Interface per Kind

~~~java
// Application pseudo-contract, not a Spring AI interface:
public interface PartCodec {
    String kind();

    // Convert a MessagePart into a schema-versioned DTO.
    StoredPart encode(Object springAiPart);

    // Construct the exact MessagePart subtype from a validated DTO.
    Object decode(StoredPart stored);
}
~~~

`StoredPart` and corresponding adapters are application-defined. The `Object` signature illustrates the idea and is **not recommended in real code**; replace it with `MessagePart` and a sealed DTO hierarchy.

In production, follow these steps:

1. Map `TextPart` with text, attributes, and payload.
2. Map `ToolCallPart` with `AssistantMessage.ToolCall`, attributes, and payload.
3. Map `ToolResultPart` with ID, name, `isError`, nested content parts list, attributes, and payload.
4. Map `MediaPart` with MIME type, metadata, and a controlled object-store reference; never inline unbounded payloads.
5. Map `ReasoningPart` according to allowed storage and replay policies.
6. Map `UnknownPart` using a provider-identified opaque schema format.
7. Preserve **exact part order** without sorting by kind or coalescing text arbitrarily.
8. Add round-trip tests for every subtype on your exact Spring AI version.

### 11.2. Watch Out for Legacy Setters When Mutating

In Spring AI 2.1, `AssistantMessage.Builder` and `UserMessage.Builder` support `parts(...)`, yet legacy setters `content(...)`, `toolCalls(...)`, `media(...)`, or `text(...)` **can replace existing parts of that same kind** upon `build()`.

Example pitfall:

~~~java
// Wrong assumption: adding parts to a builder and calling a legacy setter,
// expecting earlier part contents to stay intact.
var changed = originalAssistant.mutate()
        .content("New text snippet")
        .build();
~~~

That call intentionally **replaces text parts**, rather than appending a new text part at the end. To preserve order and append a text part, use the version's part-level API, such as `part(TextPart.of(...))` where supported by the builder.

Accordingly, a full-parts codec should build messages from an **ordered parts list**, avoiding interleaved legacy setters and assuming order stays intact.

### 11.3. Streaming Chunks Are Not Completed Persisted Messages

During streaming, the model can emit `ToolCallPart` fragments missing full IDs, names, or arguments, or fragmented reasoning tokens. One chunk may hold **invalid partial JSON** arguments until an aggregator merges subsequent chunks.

Spring AI provides `MessageAggregator`/`StreamingParts` to assemble complete responses; partial tool-call fragments are not immediately executable tool calls.

**Never store each stream chunk as a completed message**. Define explicit states:

| State | Can Be Stored? | Safe to Replay Directly as a Complete Message? |
| --- | --- | --- |
| `RECEIVING` | Can be logged temporarily in an event log | No |
| `TOOL_CALL_PARTIAL` | Can track bounded progress | No |
| `TOOL_CALL_COMPLETE` | Has full ID/name/arguments per provider | Only after contract validation |
| `TOOL_RESULT_COMPLETE` | Has correlated result | Yes if policy permits and schema supports |
| `ASSISTANT_COMPLETE` | Full response | Yes if not cancelled/corrupt |
| `CANCELLED/FAILED` | Store actual status | Never pretend completion |

If the user closes the browser mid-stream, never append an empty message or truncated tool-call JSON into history and let the model continue as if it finished cleanly.

## 12. Tool Message Support Across ChatMemoryRepository Backends

Not every backend offers the same round-trip fidelity, even when implementing `ChatMemoryRepository`.

Per Spring AI 2.1 documentation:

| ChatMemoryRepository Backend | Tool-Call Messages | Notes |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | Supports full message set per docs | Not durable across restarts; still test provider-specific parts |
| `RedisChatMemoryRepository` | Supports full message set per docs | Test format, TTL, metadata, and restarts |
| `Neo4jChatMemoryRepository` | Supports full message set per docs | Verify provider part mapping per version |
| `JdbcChatMemoryRepository` | **Does not** support tool call messages | **Silently filters out** assistant messages with tool calls and `ToolResponseMessage` on save |
| `MongoChatMemoryRepository` | **Does not** support tool call messages | **Silently filters out** similarly on save |
| Other/custom backends | Must be verified | Never infer from implementing the interface |

This is a **semantic difference**: JDBC or Mongo can store text user/assistant turns, but **cannot serve as a full tool-exchange store** in the 2.1 `ChatMemory` API.

### 12.1. Data Loss Scenario When Persisting via JDBC

~~~text
Input transcript:
  U: "Check progress"
  A: tool_call(id=call_17, name=getCourseProgress)
  TOOL: result(id=call_17, ...)
  A: "You have completed 7/10 lessons"

After passing through JdbcChatMemoryRepository:
  U: "Check progress"
  A: "You have completed 7/10 lessons"

=> Final reply remains, tool call/result pair was filtered out.
~~~

For many simple chat apps, placing the Memory Advisor outside the tool loop (the default) avoids feeding unsupported tool messages into the repository.

However, if the product needs to **replay tool exchanges, audit actions, or resume tasks after pausing**, you cannot solve that merely by tweaking application-level JSON serialization while keeping the legacy JDBC `ChatMemoryRepository`.

### 12.2. When Full Tool History + JDBC Is Needed

Spring AI now recommends **Session Memory with a JDBC SessionRepository** instead of forcing tool messages through legacy JDBC `ChatMemoryRepository`. Session Memory uses an **append-only event log**, stores all supported message types, and constructs prompt views per compaction policy.

~~~mermaid
flowchart TD
    API["ChatClient / Session Advisors"]
    LOG["Session append-only events"]
    VIEW["Active message view"]
    DB[("JDBC SessionRepository")]
    API --> LOG --> DB
    DB --> VIEW --> API
~~~

A key benefit: trimming/compacting the view does not delete source events in the log, preserving tool history for resumption/auditing per policy.

**Version note:** `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and related configurations are marked **deprecated as of Spring AI 2.1.0**, slated for removal in 3.0.0. `VectorStoreChatMemoryAdvisor` is not part of that same deprecation group.

## 13. MessageWindowChatMemory and Tool Turn Boundaries

`MessageWindowChatMemory` manages the window by **message count**, not token count. Current Spring AI documentation describes eviction at **turn boundaries**:

- A turn begins with a `UserMessage`.
- Subsequent assistant replies, tool calls, and tool results belong to that turn until the next `UserMessage`.
- When evicting, memory prefers cutting at the start of a complete turn.
- `SystemMessage` is retained according to the window's system policy.
- If `maxMessages` is too small to hold a single complete turn, all non-system messages may be evicted.

~~~text
A turn consists of:
  U: "Check progress"
  A: call tool-1
  TOOL: result tool-1
  A: call tool-2
  TOOL: result tool-2
  A: final reply

Do not select a view:
  TOOL: result tool-1
  A: call tool-2
  TOOL: result tool-2
  A: final reply
(because it lacks UserMessage and the earlier tool_call)
~~~

Cutting cleanly at turn boundaries **does not guarantee the repository can serialize every message**. These are two independent concerns:

1. Selecting **which slice of history** is kept.
2. Persisting **the exact structure** of the selected slice.

If you need a short prompt window alongside complete audit history, separate the **canonical event log** from the **prompt view**.

## 14. Memory Advisor Position Relative to the Tool Calling Loop

Spring AI 2.1 includes `ToolCallingAdvisor`, often auto-configured by `ChatClient` to manage the model → tool → model loop. Advisor ordering directly controls which messages memory observes.

Per Spring AI 2.1 documentation:

| Position | Default Relative Order | What Memory Observes |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` **outside** tool loop | `HIGHEST_PRECEDENCE + 200`, runs before tool advisor | Reads history once, saves user and final assistant |
| `ToolCallingAdvisor` | `HIGHEST_PRECEDENCE + 300` | Inner model/tool invocation rounds |
| Memory Advisor **inside** tool loop (explicitly reordered) | After tool advisor, e.g., `HIGHEST_PRECEDENCE + 400` | Can observe tool messages if the repository supports them |

**Staying outside the loop by default** is the safe option for `ChatMemoryRepository` backends that do not persist full tool messages, such as JDBC/Mongo. Do not move memory inside the loop just to “record more history” without verifying backend support.

### 14.1. Example Configuration When the Backend Supports Tool Messages

Per Spring AI upgrade documentation, you can build the tool advisor with internal history disabled when an inner Memory Advisor manages history:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.core.Ordered;

// Use only after choosing a compatible repository.
ToolCallingAdvisor toolAdvisor =
        ToolCallingAdvisor.builder()
                .disableInternalConversationHistory()
                .build();

MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory)
                .advisorOrder(
                        Ordered.HIGHEST_PRECEDENCE + 400)
                .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(toolAdvisor, memoryAdvisor)
        .build();
~~~

`chatMemory` and `chatModel` are pre-configured beans. **Never use this configuration as-is with legacy `JdbcChatMemoryRepository`** if you need full tool exchanges saved: that repository will filter out the tool messages.

When configuring manually, verify whether `ChatClient` auto-registers another tool advisor or memory advisor. Registering duplicate Advisors can cause repeated writes, misordering, or extra persistence calls.

### 14.2. What Gets Saved vs. What Only Passes Through the Model?

~~~text
Default (memory outside loop):
  Memory reads U0/A0...
  -> Model requests tool
  -> Tool returns result
  -> Model returns A-final
  -> Memory typically saves U-current/A-final

Memory inside loop (compatible repository):
  Memory can observe each tool step,
  but must preserve exact order U -> A(tool call) -> TOOL -> A(final).
~~~

An audit system must also handle failed tool executions, cancelled streaming requests, or completed side effects where the model crashed before producing a final reply. Never treat “final assistant text exists” as the sole proof that all tool actions completed.

## 15. Designing a Dedicated Event Store for Full Serialization

If business rules require full transcripts in JDBC, build an **application-owned table** or use Session Memory. An illustrative application schema:

~~~sql
CREATE TABLE app_conversation_event (
    message_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    conversation_id UUID NOT NULL,
    turn_id UUID NOT NULL,
    sequence_no BIGINT NOT NULL,
    schema_version INTEGER NOT NULL,
    role VARCHAR(16) NOT NULL,
    content_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (role IN ('SYSTEM', 'USER', 'ASSISTANT', 'TOOL')),
    UNIQUE (tenant_id, conversation_id, sequence_no)
);

CREATE INDEX idx_conversation_event_order
    ON app_conversation_event (
        tenant_id, conversation_id, sequence_no);
~~~

This is **not** the default schema of `JdbcChatMemoryRepository` or `SessionRepository`. It merely illustrates fields for an application-managed event store. Implementing it requires authorization, transactions, idempotency, migrations, and explicit data policies.

### 15.1. Separating Identity Columns from Payload

- `tenant_id` and `conversation_id` filter/select the exact conversation.
- `message_id` prevents duplicate inserts on retries.
- `turn_id` groups steps of one turn.
- `sequence_no` guarantees ordering instead of relying on potentially colliding timestamps.
- `schema_version` selects the matching decoder and migration.
- `role` supports querying/validation and subtype reconstruction.
- `content_json` holds storable parts/metadata, **never blindly holding secrets**.
- `created_at` serves as metadata, never replacing sequence order.

Bound JSON size and nesting depth, and avoid indexing all metadata payloads unnecessarily. Large files/media should use an access-controlled object store with stable references rather than stuffing huge base64 blobs into unbounded rows.

### 15.2. Per-Turn Event Write Flow

~~~mermaid
sequenceDiagram
    participant API as Conversation Service
    participant ACL as Authorization
    participant TX as Transaction / Event Store
    participant SER as Serializer
    API->>ACL: Check conversation/user/tenant
    ACL-->>API: Valid permissions and key
    API->>SER: Validate role/parts/tool linkage
    SER-->>API: Valid versioned payload
    API->>TX: Append with messageId/sequence
    TX-->>API: Committed + version
~~~

Never inject a stored record into a prompt **before** decoding it, verifying its scope, and validating it against the model contract. When schemas are incompatible, surface a controlled error or run migration rather than dumping raw JSON strings into a system prompt.

## 16. Consistency: saveAll and Lost Updates

Under the `ChatMemoryRepository` contract, `saveAll(conversationId, messages)` persists **the supplied list in place of the old list** for that conversation—it is not an atomic append.

Example with two concurrent requests:

~~~text
Request A reads [U1,A1]
Request B reads [U1,A1]

A builds [U1,A1,U2,A2]
B builds [U1,A1,U3,A3]

A saveAll(A-snapshot)
B saveAll(B-snapshot)

Final snapshot may miss U2/A2.
~~~

Even a flawless serializer **cannot fix lost updates on its own**. Before deploying across multiple instances, decide on:

1. Per-conversation-ID serialization; distributed systems need shared locks/queues.
2. Versioning/CAS or optimistic locking in a custom repository.
3. Append-only event log with unique constraints on message/sequence.
4. Idempotency keys for retries so duplicate tool calls/results are never created.
5. Consistency rules when a user deletes or archives while a tool is running.

### 16.1. Never Split a Tool Turn Mid-Way

~~~text
Sequence 10: USER "Read progress"
Sequence 11: ASSISTANT tool_call id=a
Sequence 12: TOOL result id=a
Sequence 13: ASSISTANT reply

=> One logical unit. Never compact to:
   Sequence 12 + 13 while dropping 10 + 11.
~~~

In turn-aware `ChatMemory` windows, eviction logic avoids splitting mid-turn. In your own codec or event store, **implement that rule explicitly**. With parallel tool calls or multiple tool results inside one message, manage ordering and completion boundaries carefully.

### 16.2. Time and Ordering

JDBC `ChatMemoryRepository` includes `sequence_id` to return messages oldest-to-newest without depending on varying database timestamp precision. Creation timestamps are exposed in metadata under `JdbcChatMemoryRepository.CONVERSATION_TS`.

In custom schemas, enforce a unique constraint on `(tenant, conversation, sequence)` and allocate sequences transactionally. Never rely on `System.currentTimeMillis()` as a guaranteed unique sort key across concurrent requests.

## 17. Security and Privacy in Serialization

Structured transcripts often contain far more sensitive data than a short final answer:

- User messages and personal information.
- Tool arguments (which may include account IDs or file paths).
- Tool results holding data queried from internal systems.
- Media references, attachments, and transcriptions.
- Provider payloads/reasoning subject to usage terms.
- Conversation metadata, timestamps, and tenant identifiers.

### 17.1. Mandatory Rules

| Risk | Safeguard |
| --- | --- |
| Reading another user's messages | Query catalog/ACL before load/replay; isolate tenants |
| Tokens/API keys in tool arguments/results | Redact or omit from storage; keep secrets out of prompts |
| Leaks from logging `toString()` | Log only event ID, role, byte size, status, and hashed IDs |
| Untrusted JSON instantiating arbitrary objects | DTO allowlists; disable broad polymorphic default typing |
| Oversized payloads/deep JSON | Enforce byte limits, depth, part counts, message counts, timeouts |
| Expiring or overly broad media URLs | Store secure object references and re-authorize on read |
| Prompt injection via tool results | Treat as data, never promote to system policy |
| Unauthorized tool results already persisted | Enforce authorization both at execution and sensitive replay |
| Data retained too long | Retention policies, per-conversation/tenant deletion, backup rules |
| Disallowed provider payloads persisted | Check provider terms, disable feature or use approved storage |

When encryption at rest is needed, use dedicated security infrastructure/KMS and service-level access controls instead of inventing ad hoc JSON encryption. If data is prohibited from being stored, **encrypting it does not make storing it permitted**.

### 17.2. Where Does Conversation Deletion Reach?

`ChatMemory.clear(id)` may clear the `ChatMemory` snapshot, but does not automatically purge:

- Custom event stores or history tables.
- Vector Stores indexing related content.
- Files/media in object storage.
- Caches, summaries, and derived embeddings.
- Logs/backups and data exported to downstream services.

A safe workflow: mark the conversation as deleting, block new writes, purge related data per authorization scope, record status, and retry failed distributed steps.

## 18. Schema Migration and Spring AI Upgrades

Do not confuse two distinct kinds of migration:

1. **Application migration:** upgrading JSON formats from `schemaVersion=1` to `2`, adding fields/parts, and validating old records.
2. **Library migration:** upgrading Spring AI APIs or repositories, e.g., `ChatMemory` to Session Memory.

### 18.1. Changing Formats Without Losing Data

A safe upgrade workflow:

1. Inventory existing roles, metadata keys, content parts, and tool payloads in production data.
2. Design the new versioned codec with a backward reader for old formats.
3. Run migration on a **dataset copy** before mutating live data.
4. For every transcript, verify `sequence`, roles, and tool-link invariants.
5. Route records with unknown parts to a remediation queue or **fail closed**; never silently drop them.
6. Verify checksums/semantic round-trips across all supported fields.
7. Maintain rollback capability consistent with retention and data policies.
8. Monitor decode error rates and unsupported payload counts after rollout.

**Never silently turn all `ToolResponseMessage` instances into `UserMessage`s** for “compatibility.” That corrupts role hierarchy and introduces prompt injection risks.

### 18.2. From ChatMemory 2.1 to Session Memory

Spring AI 2.1 introduces **Session Memory** with an append-only log and prompt views. Consider migrating when:

- Full tool calls/results must be persisted on JDBC.
- Post-restart recovery/replay must preserve ordering and tool linkage.
- History compaction is needed without deleting source events.
- Metadata, timestamps, lifecycle events, and tool flow control belong inside the session.
- Legacy `ChatMemoryRepository` drops required message parts.

**Do not assume swapping dependencies is enough.** Map conversation IDs, event schemas, messages previously filtered by legacy repositories (which cannot be recovered if never stored), ACLs, migrations, and tool replay semantics.

## 19. Round-Trip and Tool-Linkage Testing

A sound codec must satisfy:

\[
\operatorname{decode}(\operatorname{encode}(m)) \approx m
\]

Here `≈` means **equivalent across all attributes the codec guarantees to preserve**. If a codec only supports plain text/simple tools, never claim it preserves all provider payloads or media.

### 19.1. JUnit: Round-Tripping a Complete Tool Sequence

JUnit 5 example using the text/tool codec built earlier. This tests **the codec's declared subset**, not full-parts coverage.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

import java.util.List;
import java.util.stream.Collectors;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

class TextToolRoundTripTest {

    @Test
    void keepsRolesAndToolLinks() throws Exception {

        List<Message> original = List.of(
                new UserMessage("Check progress"),
                AssistantMessage.builder()
                        .toolCalls(List.of(
                                new AssistantMessage.ToolCall(
                                        "call-1",
                                        "function",
                                        "getProgress",
                                        "{\"courseId\":\"spring-ai\"}")))
                        .build(),
                ToolResponseMessage.builder()
                        .responses(List.of(
                                new ToolResponseMessage.ToolResponse(
                                        "call-1",
                                        "getProgress",
                                        "{\"completed\":7}")))
                        .build(),
                new AssistantMessage("You have completed 7 lessons.")
        );

        ToolLinkValidator.requireCompleteTranscript(original);

        List<StoredTextToolMessage> rows =
                original.stream()
                        .map(TextToolMapper::encode)
                        .toList();

        StoredTextToolTranscript envelope =
                new StoredTextToolTranscript(
                        1, "tenant-1:conversation-1", rows);

        ObjectMapper json = new ObjectMapper();
        String serialized = json.writeValueAsString(envelope);

        StoredTextToolTranscript loaded =
                json.readValue(
                        serialized,
                        StoredTextToolTranscript.class);

        assertEquals(1, loaded.schemaVersion());
        assertEquals(
                "tenant-1:conversation-1",
                loaded.conversationId());

        List<Message> restored =
                loaded.messages().stream()
                        .map(TextToolDecoder::decode)
                        .toList();

        assertDoesNotThrow(
                () -> ToolLinkValidator
                        .requireCompleteTranscript(restored));

        assertEquals(
                List.of(
                        MessageType.USER,
                        MessageType.ASSISTANT,
                        MessageType.TOOL,
                        MessageType.ASSISTANT),
                restored.stream()
                        .map(Message::getMessageType)
                        .toList());

        AssistantMessage request =
                (AssistantMessage) restored.get(1);

        ToolResponseMessage result =
                (ToolResponseMessage) restored.get(2);

        assertEquals(
                request.getToolCalls().get(0).id(),
                result.getResponses().get(0).id());

        assertFalse(serialized.isBlank());
    }
}
~~~

**Note:** this snippet illustrates the codec defined in earlier sections, not an out-of-the-box Spring AI module or dependency. Place records/classes in valid packages and add matching test dependencies and BOM to run. Per lesson authoring guidelines, compiling examples here does not imply an actual build/test execution was run.

### 19.2. JUnit: Detecting an Orphan Result

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;
import org.springframework.ai.chat.messages.UserMessage;

class ToolLinkValidatorTest {

    @Test
    void rejectsOrphanResult() {

        List<Message> broken = List.of(
                new UserMessage("Check progress"),
                ToolResponseMessage.builder()
                        .responses(List.of(
                                new ToolResponseMessage.ToolResponse(
                                        "missing-call",
                                        "getProgress",
                                        "{\"completed\":7}")))
                        .build()
        );

        assertThrows(
                IllegalStateException.class,
                () -> ToolLinkValidator
                        .requireCompleteTranscript(broken));
    }
}
~~~

Add tests swapping `getProgress` for another tool name with the same ID, duplicate IDs across two results, missing results, and blank tool IDs. All of these must be rejected under the validator's strict contract.

### 19.3. Additional Tests Needed for Full-Parts Codecs

| Case | What Must Be Verified |
| --- | --- |
| Assistant with text + two tool calls | Preserves all IDs, types, names, arguments, and order |
| Tool response containing media | Not flattened to text-only |
| Tool result with `isError=true` | Not converted into a success result |
| `ReasoningPart` with redacted/provider signature | Stored/omitted per policy and replayable when permitted |
| `ToolCallPart` with `OpaquePayload` | Provider-significant payload is not stripped |
| `UnknownPart` encountered | Fails/migrates in a controlled way, never dropped |
| Expired media reference | Fails or re-authorizes; broken paths never replay silently |
| Null text + toolCalls | Tool-call-only assistant message remains present |
| Multiple interleaved `TextPart`s | Order is not collapsed |
| `Instant` metadata | Restored with exact type when promised by schema |
| JSON with invalid kind/role | Rejected by codec |
| Oversized/excessively deep JSON | Rejected before large memory allocations |
| Reordered sequence | Detected by validator/DB |
| Transcript with partial tool call only | Never replayed as a completed turn |

### 19.4. Testing a Custom Backend with the Same Fixture

Tests to run against the actual deployed backend:

1. Construct a transcript with user, tool-calling assistant, tool response, and final answer.
2. Persist via the target repository.
3. Read back by conversation ID.
4. Compare message count, roles, sequence, metadata, tool links, parts, and critical payloads.
5. Restart the process if using a durable backend.
6. Test concurrent writes, retries, and a multi-turn snapshot.
7. Test schema migrations, new message parts, and legacy records.
8. Test deletion and cross-tenant access controls.

**For legacy `JdbcChatMemoryRepository`/`MongoChatMemoryRepository`**, do not write tests expecting tool calls/results to survive `ChatMemoryRepository.saveAll`—current docs state they are filtered out. Use tests to confirm that limitation, then move to Session Memory / JDBC session repository when full persistence is required.

## 20. Common Pitfalls

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Only final answer remains after restart; tool calls gone | JDBC/Mongo `ChatMemoryRepository` filters tool messages | Use Session Memory if full tool logs are needed |
| Tool result does not match request | Dropped `tool_call.id` or regenerated ID | Preserve exact ID and validate before replay |
| Model rejects history when resuming tools | Lost provider payload, orphan tool result, or wrong order | Persist full parts or fail closed |
| Tool-call-only assistant vanishes | Codec drops messages when `getText()` is null | Check `getToolCalls()` and parts |
| Rich tool result loses image/error flag | Saved only `getResponses()` | Use `getResults()` and codec nested parts |
| Interleaved transcript reordered | Serializer groups parts by kind | Keep ordered list; do not re-sort |
| Metadata timestamp turns into Map/string | Untyped `Map<String,Object>` decoding | Use typed schema and `Instant` adapter |
| Hibernate/Jackson fails to restore subtype | Stored JSON lacks role/discriminator | Explicit DTOs and role mapping |
| Password/secret leaked in logs | Logged `message.toString()` or raw tool results | Redact/log minimal metadata |
| One user sees another user's data | Missing ACL on conversation ID | Verify tenant/owner before repository |
| Memory has few messages despite many tool calls | Memory Advisor sits outside tool loop by default | Design explicitly when tool transcripts are needed |
| Overwrites drop turns | `saveAll` replaces snapshots under concurrent requests | Serialize / version / use event logs |
| Window splits a tool exchange mid-way | Policy unaware of turns or window too small | Evict only at complete turn boundaries |
| Schema v2 misread by v1 codec | `schemaVersion` not checked | Enforce verified migration; fail on unknown versions |
| Vectors linger after `clear(id)` | Vector Store is a separate store | Add scoped deletion workflow |
| Media becomes inaccessible | Stored expiring signed URL instead of object ID | Store stable reference and authorize on read |

### Diagnostic Checklist

~~~text
[1] Is the conversation ID/tenant verified and authorized?
[2] Does the repository in use support TOOL messages?
[3] Are message types and parts persisted completely?
[4] Are sequence numbers and turn boundaries intact?
[5] Does ToolCall.id match ToolResult.id and name?
[6] Is metadata restored with exact types?
[7] Did the codec drop any payloads or provider fields?
[8] Are there incomplete streams or errored messages?
[9] Can concurrent saveAll calls drop snapshots?
[10] Was data filtered by window/retention policies?
[11] Was restart tested against the real durable backend?
[12] Is any sensitive data exposed in JSON or logs?
~~~

## 21. Comprehensive Practice Lab

**Context:** build a conversation history store for a Spring AI tutor that invokes a learning-progress tool. The product must know when a completed turn can be restored and when to reject due to missing tool metadata.

### Part A — Structure Analysis

1. Build a `UserMessage`, an `AssistantMessage` calling two tools, a `ToolResponseMessage` with two results, and a final `AssistantMessage`.
2. Print **only non-sensitive info**: role, part kind, message order, tool call IDs, and count.
3. Demonstrate that `getText()` does not represent the entire content of a tool-call-only assistant message.
4. Define the schema required to persist `messageId`, `turnId`, `sequence`, `schemaVersion`, role, parts, and metadata.

### Part B — Text/Tool Codec

5. Define the DTO records from section 10.
6. Use `DemoPartPolicy` to reject media, reasoning, payloads, and rich tool results in the demo codec.
7. Encode/decode with Jackson and run `ToolLinkValidator.requireCompleteTranscript`.
8. Write JUnit tests for orphan IDs, mismatched tool names, duplicate IDs, and missing results.
9. Add metadata tag `app.sourceId`; verify exact value round-trip.
10. Demonstrate that an `Instant` metadata value needs a typed codec rather than being treated as an unstructured string.

### Part C — Storage and Operations

11. Persist the text/tool transcript in a supported store via an integration test.
12. With legacy JDBC `ChatMemoryRepository`, observe the documented tool-message filtering behavior.
13. Design a Session Memory / JDBC event log path when full tool-history replay is required.
14. Simulate two concurrent writes to the same ID and describe how to prevent lost updates.
15. Simulate another user knowing the conversation ID; verify the backend blocks access before reading.
16. Propose deletion across the repository, event log, Vector Store, and file attachments.
17. Create a `schemaVersion=99` record and verify the codec rejects it or routes it to migration rather than reading blindly.
18. For a full-parts extension, add `ToolResultPart.isError()` and provider payloads and verify neither is lost.

### Completion Criteria

- Read/write roles and text/tool linkage within the codec's declared scope.
- Never silently drop unsupported part types.
- Know when JDBC/Mongo `ChatMemoryRepository` does not meet requirements.
- Include round-trip tests, negative tests, and restart tests when using a durable store.
- Protect conversation/tenant isolation and sensitive data.
- Enforce event order, turn boundaries, migrations, and concurrent-write handling.
- Distinguish message memory from the system's full audit log.

## 22. Self-Check Questions

**1. Why not use `getText()` as the sole storage format?**

Because it cannot faithfully represent roles, metadata, media, reasoning, or tool calls/results; a tool-call-only assistant message may have no text at all.

**2. Which message class corresponds to `MessageType.TOOL`?**

`ToolResponseMessage`. It carries results returned by tools, not a `UserMessage`.

**3. Can you rely on tool names alone to match results to requests?**

Not reliably. Two calls to the same tool can occur in one turn; matching call IDs—along with names, roles, and order—must all be checked.

**4. Why not generate new tool call IDs during deserialization?**

Because saved results already reference the original IDs. Changing them breaks request–result correlation.

**5. Does `ToolResponseMessage.getResponses()` always contain all tool result details?**

No. In Spring AI 2.1, it is a text-only view; rich results with nested parts, error flags, and provider payloads require `getResults()`.

**6. When encountering a `MediaPart` or `UnknownPart`, what should the demo codec do?**

Reject it or hand off to a verified full-parts codec. Never strip it and pretend round-trip succeeded.

**7. Why must metadata maps not be deserialized blindly?**

Because values have complex types, potential sensitive data, and polymorphic deserialization risks. Use allowlists/typed DTOs and size bounds.

**8. Can timestamps replace sequence numbers?**

Not reliably; timestamps can collide or vary in precision across backends. Sequence numbers provide an explicit ordering contract.

**9. Does `JdbcChatMemoryRepository` persist full tool messages in Spring AI 2.1?**

No. Documentation notes that assistant messages with tool calls and `ToolResponseMessage` are filtered out on save.

**10. Which `ChatMemory` repositories are documented to support the full tool message set?**

`InMemoryChatMemoryRepository`, `RedisChatMemoryRepository`, and `Neo4jChatMemoryRepository`. Still test specific part types and provider payloads explicitly.

**11. What effect does Memory Advisor placement relative to the tool loop have?**

Outside the loop (default), it typically saves only user and final assistant messages; inside the loop, it can observe tool messages if the repository supports them.

**12. Does `maxMessages=10` always retain 10 messages?**

No. Eviction can cut at turn boundaries; if one turn exceeds the window, fewer messages may remain.

**13. Why can `saveAll` lose history when two requests run concurrently?**

Because it saves a replacement snapshot list; two requests reading the same stale version and writing two different lists can overwrite the earlier update.

**14. Why does a codec need `schemaVersion`?**

To select the matching decoder/migrator; structural message changes across versions must never be handled by guesswork.

**15. How is Session Memory helpful?**

It provides an append-only event log alongside prompt views, making it well suited for tool history, turn-based compaction, and JDBC persistence.

## 23. Summary

**Serializing conversation memory is not just storing plain text.** A transcript can include multiple roles, ordered parts, typed metadata, provider payloads, and ID-linked tool call/result chains.

When building memory for `SPRING_AI_MEMORY_ADVISORS`, uphold these principles:

1. **Exact types and order:** never turn `ToolResponseMessage` into user text, and never scramble parts or turns.
2. **No silent data loss:** explicitly declare codec scope, and fail or migrate on unrecognized types.
3. **Intact tool linkage:** preserve IDs, names, arguments, results, error states, and provider payloads where required.
4. **Right repository fit:** legacy JDBC/Mongo `ChatMemory` does not store full tool messages; consider Session Memory.
5. **Security and consistency:** enforce owner/tenant checks, metadata policies, retention, concurrent-write control, schema migrations, and privacy.
6. **Test before replay:** run round-trip, restart, negative, and real model/provider payload tests.

This mindset also guides combining `ChatMemoryRepository`, `VectorStore`, and Advisors in `ChatClient`: **persist the right structure, enforce the right scope, and only then optimize context windows and cost**.

### Official References

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`/repositories, turn-boundary eviction, JDBC/Mongo tool limitations, timestamps, deprecation.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): Memory Advisor placement, `ToolCallingAdvisor`, repository compatibility, and tool execution loops.
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `Message`, `MessagePart`, and subtypes from Spring AI 2.1.
- [Spring AI — AssistantMessage.ToolCall Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/AssistantMessage.ToolCall.html): `id`, `type`, `name`, `arguments`.
- [Spring AI — ToolResponseMessage Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html): `getResults()`, `getResponses()`, and builder.
- [Spring AI — ToolResultPart Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/part/ToolResultPart.html): ID/name, nested content, `isError`, and `OpaquePayload`.
- [Spring AI — ToolCallPart Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/messages/part/ToolCallPart.html): tool calls and provider payloads.
- [Spring AI — Upgrade to 2.1](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): part-level builders, streaming deltas, migration.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): append-only log, prompt views, turn compaction, JDBC session repository.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, `MessageChatMemoryAdvisor`, and integration configuration.


