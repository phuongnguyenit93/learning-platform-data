# Behavior When Conversation IDs Are Missing or Empty Across Versions

## 1. Why Is a Missing Conversation ID a Security Issue?

Imagine a Java tutoring application with two users. User A says: "I am learning Java 17," and user B says: "I am learning Java 21." Later both ask: "Which version am I learning?" The application integrated `MessageChatMemoryAdvisor` with `ChatClient` to remember earlier turns, yet the developer **forgot to pass the conversation ID** on certain requests.

If the system uses **a shared default ID**, messages from A and B can be written into the same memory region, exposing A's content to B. Conversely, if the Spring AI version **requires passing an ID**, a request missing the ID fails with an error instead of sharing a memory region. Both outcomes matter when upgrading the library or designing multi-user APIs.

This lesson covers **"Behavior When Conversation IDs Are Missing or Empty Across Versions"** in the **Conversation Identities** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The concepts sit within using `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; managing stored/retrieved messages, context windows, semantic memory via Vector Stores, and controlling privacy, cost, and consistency.

**After this lesson, you will be able to:**

1. Distinguish **missing key**, **`null` value**, **`""`**, **`"   "`**, and a valid ID.
2. Look up exact behavior by **Spring AI release line and patch**, without assuming every version falls back to `"default"` or throws the same exception type.
3. Understand why Spring AI removed `ChatMemory.DEFAULT_CONVERSATION_ID` and `Builder.conversationId(...)`.
4. Place the ID in **each request's Advisor context** rather than injecting the ID into prompt text or storing it in a bean-level field.
5. Validate input early, return clear API errors, and verify conversation ownership before reading or writing memory.
6. Distinguish **`IllegalArgumentException` from Chat Memory Advisors** vs. **`IllegalStateException` when Session Advisor lacks an ID**.
7. Write regression tests for version upgrades and scenarios ensuring two users never see each other's data.

## 2. Four Easily Confused Input States

`conversationId` is a **logical identifier key** grouping messages belonging to the same conversation. It is neither `requestId`, nor `UserMessage` text, nor proof that the caller has permission to view the conversation.

| State | Example | Meaning |
| --- | --- | --- |
| **Missing key (absent)** | Not calling `.advisors(a -> a.param(...))` with the conversation ID key. | The Advisor context lacks the required key. |
| **`null` value** | Intending to set the key, yet the ID value was not generated or resolved. | No usable ID. Depending on the API, failure may occur right when setting the parameter. |
| **Empty string** | `conversationId = ""` | A `String` object exists, with zero identifying characters. |
| **Whitespace only** | `conversationId = "   "` or `"\t"` | Characters exist, with no meaningful identifying content. |
| **Literal string `"null"`** | `conversationId = "null"` | A **non-empty string**, not Java `null`; if accepted carelessly, failing requests could all collide under the `"null"` key. |
| **Valid ID** | `"550e8400-e29b-41d4-a716-446655440000"` | A server-generated/managed key bound to a conversation with verified access permissions. |

**Key takeaway:** lacking the key and passing `""` **are not the same state at the Java layer**. An Advisor layer may check only `null`, whereas the `ChatMemory` layer may check empty strings as well via `Assert.hasText`. Different layers can throw errors **at different points**.

Never write logic like `conversationId == null ? "default" : conversationId` in a multi-user application. That "workaround" reintroduces the exact shared-memory bug Spring AI patched.

## 3. Timeline of Behavior Across Versions

This change has a clear history and should not be oversimplified as "Spring AI 1.x has a default; 2.x does not." Several **patch releases within the 1.x line** fixed the unsafe behavior.

| Branch/Version | Missing Conversation ID with Built-in Memory Advisors | Key Details |
| --- | --- | --- |
| **1.0.0–1.0.6** | May fall back to a **shared default ID** if no custom ID is configured. | Affected version range under **CVE-2026-41712**. |
| **1.1.0–1.1.5** | Also risks falling back to a **shared default ID**. | Covered by the same security advisory. |
| **1.0.7 and later in 1.0.x** | Security patch removes the implicit default ID; omitting the ID fails. | Spring cites **1.0.7** as the fix; 1.0 *Upgrade Notes* describe the change under **1.0.8**. When upgrading, verify the exact running artifact. |
| **1.1.6 and later in 1.1.x** | Explicit ID required; missing/`null` throws `IllegalArgumentException` in built-in Memory Advisors. | Spring cites **1.1.6** as the fix. |
| **2.0.0-M6 and later 2.0 releases** | No implicit ID. Missing/`null` throws `IllegalArgumentException`. | `ChatMemory.DEFAULT_CONVERSATION_ID` and `Builder.conversationId(...)` removed. |
| **2.1.0: Classic Chat Memory API** | Still requires an explicit ID; never defaults to `"default"`. | `ChatMemory`/`MessageChatMemoryAdvisor` APIs marked *deprecated* toward 3.0. |
| **2.1.0: New Session Memory API** | Missing session ID in Advisor context throws **`IllegalStateException`**. | `SessionAdvisors.session(id)` supplies the ID to context per request. |

**Reference sources:** [Spring Security Advisory CVE-2026-41712](https://spring.io/security/cve-2026-41712/), [1.0 Upgrade Notes](https://docs.spring.io/spring-ai/reference/1.0/upgrade-notes.html), [1.1 Upgrade Notes](https://docs.spring.io/spring-ai/reference/1.1/upgrade-notes.html), [2.0 Upgrade Notes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html), [Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html).

### 3.1. Security Advisory CVE-2026-41712

Per Spring's official advisory published on **May 8, 2026**, versions **1.0.0–1.0.6** and **1.1.0–1.1.5** are affected by a default conversation ID that can cause unintended memory sharing across users. Spring lists **1.0.7** and **1.1.6** as the fixed versions.

The design issue is not that the string `"default"` is inherently malicious; rather, **a single Advisor instance reused across requests can route unrelated conversations to the same key if the application forgets to pass an ID**.

Required actions:

- Upgrade out of the vulnerable version range per the security advisory.
- Audit **every `ChatClient` call site using a Memory Advisor**, including REST endpoints, background jobs, streaming, and tests.
- Pass an ID **per invocation**, tied to an authorized conversation.
- Identify any legacy data written under the shared `"default"` key and remediate per security and privacy procedures if your system was affected.

Upgrading the dependency without fixing requests missing IDs converts a **silent context leak** into an **explicit runtime failure**. That safety improvement is desirable, though it can disrupt unvalidated call sites if test coverage is lacking.

### 3.2. Why Do Version Numbers Differ in the Documentation?

The 1.0 *Upgrade Notes* document the "conversation ID required" change under section **1.0.8**, whereas the **Spring Security Advisory** identifies **1.0.7** as the patched version. Therefore, when referencing **the security fix**, follow the affected range and patched version in the advisory; when updating **APIs**, consult the upgrade notes, Javadoc, and exact dependency version in use.

Do not conclude that **1.0.7 is still vulnerable** merely because the docs describe the change under 1.0.8. Conversely, do not assume every API or external component across 1.0.x/1.1.x handles `""` identically; verify with the tests shown below.

## 4. Before and After the Fix: What Happens to Code?

### 4.1. Old Pattern Risking a Shared ID

In affected older versions, omitting an ID or relying on `ChatMemory.DEFAULT_CONVERSATION_ID` could route requests to a shared memory area.

```java
// ILLUSTRATES LEGACY STYLE — DO NOT use in new applications!
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
        )
        .build();

String answer = client.prompt()
        .user("Which Java version am I learning?")
        .call()
        .content(); // No per-request conversation ID.
```

On older versions with fallback, this request could use the shared default ID. On patched versions, this request **throws an exception** rather than sharing a memory pool. When **no Memory Advisor** is registered, omitting the ID does not necessarily error; `ChatClient` simply has no Advisor reading or writing memory.

A historical builder pattern that used to be supported was:

```java
// FOR READING LEGACY CODE ONLY — DOES NOT compile on patched APIs.
MessageChatMemoryAdvisor.builder(chatMemory)
        .conversationId("legacy-conversation")
        .build();
```

Since the versions fixing default ID behavior, `.conversationId(String)` on the corresponding memory advisor builders was removed, along with `ChatMemory.DEFAULT_CONVERSATION_ID`. **Do not migrate legacy code to a homemade `"default"` literal**; pass an application-determined ID on every request.

### 4.2. Right Pattern on the Current Chat Memory API

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .maxMessages(20)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
        )
        .build();

String conversationId = "550e8400-e29b-41d4-a716-446655440000";

String answer = chatClient.prompt()
        .user("Which Java version am I learning?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`chatModel` is a provider-configured `ChatModel` bean/instance supplied by Spring Boot or a test harness. The ID above is illustrative; **never** hardcode one fixed string for all production users.

`ChatMemory.CONVERSATION_ID` is a parameter key in the **Advisor context**, not an HTTP header automatically read by Spring AI or a string embedded in the prompt. Every invocation involving a memory Advisor must supply the corresponding key/value.

### 4.3. Two Turns with the Same ID

```java
String id = java.util.UUID.randomUUID().toString();

String first = chatClient.prompt()
        .user("I am learning Java 21.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call().content();

String second = chatClient.prompt()
        .user("Which Java version am I learning?")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call().content();
```

The second turn remembers "Java 21" because the Advisor loads messages for **the same ID**. Changing `id` on turn two leaves the model with no memory from turn one. Omitting the parameter on turn two causes patched versions to throw an error **rather than inheriting turn one's ID**.

## 5. Missing Key, `null`, Empty, and Blank: Where Do Errors Occur?

For the **patched Chat Memory API** (e.g., `MessageChatMemoryAdvisor` + `MessageWindowChatMemory`), distinguish two layers.

### 5.1. Advisor Layer: Requires a Non-Null Key

Upgrade documentation notes that `BaseChatMemoryAdvisor.getConversationId(context)` (or `MemoryAdvisor.getConversationId(context)` on 2.1+) reads the ID from context and rejects **absent/null**, throwing `IllegalArgumentException`.

In typical implementations, extracting the ID looks equivalent to:

```java
// PSEUDOCODE: simplified check, not an API to call directly.
Object id = context.get(ChatMemory.CONVERSATION_ID);
if (id == null) {
    throw new IllegalArgumentException("conversationId is required");
}
String conversationId = id.toString();
```

**Notably:** checking "non-`null`" is not the same as checking "has text." If someone passes `""` or `"   "`, an Advisor layer might extract a string, while the next processing layer rejects it.

### 5.2. `MessageWindowChatMemory` Layer: Requires `hasText`

`MessageWindowChatMemory` calls `Assert.hasText(conversationId, ...)` in `add`, `get`, and `clear`. Therefore, calling this memory implementation directly with `null`, an empty string, or whitespace-only strings throws `IllegalArgumentException`.

```java
ChatMemory memory = MessageWindowChatMemory.builder().build();

memory.get("");     // IllegalArgumentException from hasText check
memory.get("   ");  // IllegalArgumentException from hasText check
memory.clear("");   // Same IllegalArgumentException
```

This snippet **does not invoke a model**, making it easy to verify a specific implementation directly. With `MessageChatMemoryAdvisor`, if `""` passes parameter-building steps, the Advisor's `chatMemory.get("")` call hits the `hasText` check inside memory.

**Do not assume every repository or Advisor enforces the exact same rule for `""`.** For instance, `VectorStoreChatMemoryAdvisor` uses a Vector Store rather than `MessageWindowChatMemory.get`, so empty/blank handling may differ. With Session Memory, both the check site and exception type differ as well. The safest rule is to **validate early at the API boundary**, before reaching any Advisor.

### 5.3. Behavior Reference Table

| Request Value | Patched Memory Advisor + `MessageWindowChatMemory` | Session Advisors 2.1 | Recommended Application Handling |
| --- | --- | --- | --- |
| Key omitted | `IllegalArgumentException` in Advisor. | `IllegalStateException` when Advisor needs session ID. | Reject requests missing an ID or create a new conversation explicitly beforehand. |
| `null` passed | Invalid; may fail when setting parameter or when Advisor reads context. | Invalid; exact failure site/type depends on parameter-setting API. | Reject in service/controller validation. |
| `""` passed | `MessageWindowChatMemory` rejects with `IllegalArgumentException` upon reaching `get`/`add`/`clear`. | Not a valid ID; do not rely on internal exceptions for validation. | `IllegalArgumentException` / HTTP 400 from the application. |
| `"   "` passed | Rejected by memory's `Assert.hasText` upon reaching that step. | Not a valid ID; validate upfront. | Reject before entering Advisor. |
| Literal text `"null"` | May be treated as a non-empty ID string, **not** `null`. | Never use as a server-issued ID either. | Reject sentinel strings; accept only the agreed ID format. |
| Valid ID with no existing memory/session | `get` returns empty list, then records first turn. | Advisor may create a new session for that ID. | Create only when the application has verified permissions and intent. |
| Valid ID belonging to another user | Memory could read that data if authorization is missing. | Session also requires independent authorization. | Return `403` or `404` per resource-hiding policy. |

This table highlights **confirmed behavior documented by official docs** for **missing IDs**, while recommending extra application-layer validation for `null`/empty/blank values for consistent behavior across versions and repositories.

## 6. Why Shouldn't You Fix the Error with a Default ID?

Suppose a shared `ChatClient` bean is used in Spring Boot:

```java
// ANTI-PATTERN — never use in multi-user systems.
String conversationId = requestConversationId == null
        ? "default"
        : requestConversationId;
```

If users A and B both omit the ID, both land on `"default"`. Every `UserMessage`/`AssistantMessage` in that shared space can enter the other user's prompt. This risk exists whether the repository is in RAM **or** backed by JDBC/Redis/MongoDB/Cassandra/Neo4j; switching storage does not fix the root cause.

Another "self-fix" causes a functional bug:

```java
// WRONG PURPOSE: generating a new ID per question breaks conversation continuity.
String conversationId = java.util.UUID.randomUUID().toString();
return chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call().content();
```

Issuing a new ID is right **when the user starts a new conversation**. Putting it inside an `ask` method called on every turn prevents the system from remembering earlier turns even though every request has a valid ID.

Proper design requires an explicit lifecycle:

```mermaid
flowchart TD
    CREATE["POST /conversations: authenticated user"] --> NEW["Server generates unique ID"]
    NEW --> SAVE[("Persist conversationId + ownerUserId + tenantId")]
    SAVE --> SEND["Return ID to client"]
    SEND --> NEXT["POST /conversations/{id}/messages"]
    NEXT --> AUTH{"ID exists and belongs to actor?"}
    AUTH -->|No| DENY["Appropriate 400 / 403 / 404"]
    AUTH -->|Yes| PROMPT["ChatClient + Advisor context with ID"]
    PROMPT --> MEMORY["ChatMemory / SessionService"]
    MEMORY --> RESP["Response to client"]
    RESP --> NEXT
```

**Creating an ID** and **verifying the user is authorized to use an ID** are separate responsibilities. An unguessable UUID does not replace authorization. When a user needs a new conversation, create it in a dedicated operation rather than masking missing-ID errors during continuation.

## 7. Creating, Normalizing, and Validating IDs in the Business Layer

A meaningful application ID should have these properties:

- **Stable per conversation**: subsequent turns of the same conversation reuse the exact same ID.
- **Distinct across conversations**: never share a key across independent users.
- **Canonical format**: UUID is a simple choice; do not let clients send arbitrarily long strings or sentinels like `"null"`.
- **Bound to ownership**: the server can resolve `conversation_id → owner_user_id / tenant_id`.
- **Independent of prompt text**: typing `conversationId=abc` inside a user question must never be interpreted as opening memory `abc`.

### 7.1. Example UUID Validator

To minimize behavioral differences across versions or repositories, apply a validator before calling Spring AI:

```java
import java.util.UUID;

public final class ConversationIds {

    private ConversationIds() {
    }

    public static String newId() {
        return UUID.randomUUID().toString();
    }

    public static String requireCanonicalUuid(String rawId) {
        if (rawId == null || rawId.isBlank()) {
            throw new IllegalArgumentException("conversationId is required");
        }
        if (!rawId.equals(rawId.strip())) {
            throw new IllegalArgumentException(
                    "conversationId must not contain surrounding spaces");
        }
        try {
            UUID parsed = UUID.fromString(rawId);
            String canonical = parsed.toString();
            if (!canonical.equals(rawId)) {
                throw new IllegalArgumentException(
                        "conversationId must be a canonical UUID");
            }
            return canonical;
        }
        catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "conversationId must be a canonical UUID", ex);
        }
    }
}
```

Applications are not forced to use UUIDs; this is an **intentional application convention**, not a rigid Spring AI requirement. If your system uses ULIDs or server-issued opaque strings, swap in the matching rule. What matters is that the ID **never silently becomes `"default"`**, **is never empty**, **is never silently mutated**, and is always ownership-checked.

Testing a few cases:

```java
String id = ConversationIds.newId();
System.out.println(ConversationIds.requireCanonicalUuid(id));

// Each case below must be rejected by the application validator:
// ConversationIds.requireCanonicalUuid(null);
// ConversationIds.requireCanonicalUuid("");
// ConversationIds.requireCanonicalUuid("   ");
// ConversationIds.requireCanonicalUuid("null");
// ConversationIds.requireCanonicalUuid(" " + id);
```

### 7.2. Creation and Continuation Are Two Separate APIs

An illustrative REST design:

```http
POST /api/conversations
Authorization: Bearer <access-token>

{} 
```

The server authenticates the user, generates an ID, and stores ownership. Then the client calls:

```http
POST /api/conversations/550e8400-e29b-41d4-a716-446655440000/messages
Authorization: Bearer <access-token>
Content-Type: application/json

{"message": "I am learning Java 21."}
```

These two endpoints are **illustrative application designs**, not HTTP APIs auto-generated by Spring AI. When continuing a conversation, the ID in the path must pass format validation and **authorization**; never generate a new ID to mask an invalid request.

## 8. Java Service Validating Before Calling `ChatClient`

The example below intentionally separates **format validation** and **ownership verification**. It uses the classic `ChatMemory`/`MessageChatMemoryAdvisor` API to highlight the ID injection point.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationChatService {

    private final ChatClient chatClient;
    private final ConversationAccess access;

    public ConversationChatService(ChatClient chatClient,
                                   ConversationAccess access) {
        this.chatClient = chatClient;
        this.access = access;
    }

    public String ask(String authenticatedUserId,
                      String rawConversationId,
                      String question) {
        String id = ConversationIds.requireCanonicalUuid(rawConversationId);

        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question cannot be blank");
        }

        // Mandatory check: query permissions at the business layer.
        access.requireOwner(authenticatedUserId, id);

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
                .call()
                .content();
    }

    public interface ConversationAccess {
        // Throw exception if ID does not exist or user lacks permission.
        void requireOwner(String authenticatedUserId, String conversationId);
    }
}
```

`ConversationAccess` is an **illustrative application contract**, not a built-in Spring AI API. Implement it backed by the conversation table and verified authentication identity (e.g., Spring Security). Never read `authenticatedUserId` directly from a request body and assume it identifies the logged-in user.

Recommended processing order:

1. Validate ID for `null`/blank/format.
2. Authenticate caller and verify permission for the conversation.
3. Validate question content.
4. Place ID into the Advisor context so memory reads only the authorized conversation.
5. When needed, record status/`requestId` in an independent business history store.

If the ID format is invalid, the HTTP layer should return **400 Bad Request**. If unauthenticated, normally return **401 Unauthorized**; if authenticated but unauthorized, return **403 Forbidden** or **404 Not Found** depending on your resource-enumeration policy. Never return raw Spring AI stack traces over public APIs.

## 9. Relationship with `defaultAdvisors` and Shared Beans

A typical Spring Boot configuration:

```java
@Bean
ChatMemory chatMemory() {
    return MessageWindowChatMemory.builder()
            .maxMessages(12)
            .build();
}

@Bean
ChatClient chatClient(ChatModel model, ChatMemory memory) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(memory).build())
            .build();
}
```

This snippet requires the appropriate `@Bean`, `ChatMemory`, `MessageWindowChatMemory`, `ChatClient`, `ChatModel`, and `MessageChatMemoryAdvisor` imports. The Advisor is registered **once** on the `ChatClient` bean, whereas the conversation ID must be passed **per request** from the authorized service.

What **not** to do:

```java
// WRONG: setting a shared ID on a bean reused across all requests.
ChatClient unsafe = ChatClient.builder(model)
        .defaultAdvisors(a -> a
                .advisors(MessageChatMemoryAdvisor.builder(memory).build())
                .param(ChatMemory.CONVERSATION_ID, "default"))
        .build();
```

When an ID is set in `defaultAdvisors` and a request does not override it, every call may reuse that same ID. Spring AI's explicit conversation ID requirement **does not protect you if your application supplies a fixed ID itself**. Only configure `conversationId` in defaults for a dedicated client strictly bound to **one** controlled conversation; most multi-user REST services should never do this.

## 10. Session Memory 2.1: Same Key, Different Missing-ID Exception

In Spring AI **2.1.0**, Session Memory uses `SessionService`, `SessionRepository`, and the two Advisors created by `SessionAdvisors`. Every request must carry a **session ID** in the Advisor context. When the `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY` key is missing, the documentation specifies **`IllegalStateException`**; a shared default session would mix multiple users' histories.

`SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY` has the value **`"chat_memory_conversation_id"`**, equal to `MemoryAdvisor.CONVERSATION_ID`. In 2.1, `MemoryAdvisor.CONVERSATION_ID` also shares the same value as the legacy `ChatMemory.CONVERSATION_ID` key to ease migration. However, **the missing-key exception type** and **message persistence mechanism** differ.

### 10.1. Registering Session Advisors

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();
```

`sessionService` must be properly configured per Session Memory 2.1, such as with the JDBC session starter; the snippet above illustrates configuration inside a class providing `ChatModel` and `SessionService` beans, not a standalone runnable sample.

### 10.2. Passing the ID on Every Turn

```java
String sessionId = java.util.UUID.randomUUID().toString();

String first = client.prompt()
        .user("I am learning Java 21.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();

String second = client.prompt()
        .user("Which Java version am I learning?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`SessionAdvisors.session(sessionId)` only **places the session ID into context**. It does not create a session at the moment you invoke the helper; lookup or creation occurs inside the Advisor/`SessionService` when the request flows through the pipeline.

Intentionally omitting the ID:

```java
// Wrong on a client registered with SessionAdvisors:
client.prompt()
        .user("Hello")
        .call()
        .content();
// Missing session ID -> IllegalStateException per Session 2.1 docs.
```

For `""` / `"   "`, do not write code coupled to **the exact exception thrown by Session Memory internals**. Validate early with `ConversationIds.requireCanonicalUuid` before calling `SessionAdvisors.session(...)`. Doing so keeps your application API behavior consistent across library upgrades or repository swaps.

### 10.3. Do Not Confuse Session ID with Tool Context

When using `conversation_search` / session recall tools, data in the **Advisor context** does not automatically propagate to **`ToolContext`**. Session Memory docs allow passing a session ID separately into tool context, or configuring `sessionIdInToolContext(true)` when explicitly desired. Under strict security requirements, pass the ID only to tools authorized to read it and remember that tool context data may be forwarded to tools or MCP servers.

## 11. Version-Specific Regression Testing

A test suite must target **the exact Spring AI version and registered Advisors**. Do not check only natural-language model output; tests must verify exception types, memory state, and isolation between conversations.

### 11.1. Minimal Test Matrix

| Test | Input Configuration | Expectation in Validated Application |
| --- | --- | --- |
| A | Missing conversation ID in continuation request | HTTP 400 or handled input error; **model never called**. |
| B | `null` | Rejected before Advisor. |
| C | `""` | Rejected before Advisor. |
| D | `"   "` | Rejected before Advisor. |
| E | `"null"` | Rejected if UUID format is enforced. |
| F | Overlong/malformed ID | Rejected; memory never queried. |
| G | Well-formed ID belonging to another user | 403/404 per policy; never loads the other user's memory. |
| H | Two turns with the same valid ID | Turn two loads turn one's memory. |
| I | Two distinct IDs on the same `ChatClient` | Two independent memory regions. |
| J | Two users both omit ID | Never falls back to `"default"`; never mixes data. |
| K | Chat Memory Advisor 2.0+ missing ID without app validation | `IllegalArgumentException` from built-in Advisor. |
| L | Session Advisor 2.1 missing ID without app validation | `IllegalStateException` per Session docs. |

When testing K and L, use a mock `ChatModel` to prove invalid requests fail **before calling the model**; no real API key is needed. Depending on the Advisor chain setup, failures can trigger during request construction, inside the Advisor, or deeper in the repository, so avoid hardcoding assertions on exception messages that may change across versions.

### 11.2. Testing the Validator Without Spring AI

With JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ConversationIdsTest {

    @Test
    void rejectsMissingAndBlankIds() {
        assertThrows(IllegalArgumentException.class,
                () -> ConversationIds.requireCanonicalUuid(null));
        assertThrows(IllegalArgumentException.class,
                () -> ConversationIds.requireCanonicalUuid(""));
        assertThrows(IllegalArgumentException.class,
                () -> ConversationIds.requireCanonicalUuid("   "));
        assertThrows(IllegalArgumentException.class,
                () -> ConversationIds.requireCanonicalUuid("null"));
    }

    @Test
    void acceptsCanonicalUuid() {
        String id = ConversationIds.newId();
        assertEquals(id, ConversationIds.requireCanonicalUuid(id));
    }

    @Test
    void rejectsIdWithLeadingWhitespace() {
        String id = ConversationIds.newId();
        assertThrows(IllegalArgumentException.class,
                () -> ConversationIds.requireCanonicalUuid(" " + id));
    }
}
```

This tests **the application's own input rules**, not a specific Spring AI runtime. Separate integration tests must exercise the actual dependencies, Advisors, and repositories configured in production.

### 11.3. Two-User and Window-Limit Tests

Create two conversations A and B; have A say "Java 17" and B say "Java 21" under **two distinct IDs**, then inspect:

```java
List<Message> a = chatMemory.get(conversationA);
List<Message> b = chatMemory.get(conversationB);
```

With `MessageWindowChatMemory`, each list must contain only messages for its own ID; after `clear(conversationA)`, B remains unaffected. With two HTTP requests sharing one ID from different owners, **authorization must reject the unauthorized request** before the Advisor queries memory.

**Note:** `MessageWindowChatMemory` caps **message count**, not total tokens. A valid ID does not prevent older turns from being evicted or `SystemMessage` replacement rules in memory. Test ID isolation separately from retention behavior.

## 12. Interaction with Vector Stores and Other Boundaries

### 12.1. `VectorStoreChatMemoryAdvisor` Also Requires an ID

`VectorStoreChatMemoryAdvisor` retrieves relevant messages by embeddings and uses the conversation ID to tag/filter context. On patched Spring AI releases, an ID remains **required** just like other built-in memory advisors. However, because vector repositories/indexes do not necessarily share `MessageWindowChatMemory`'s `Assert.hasText` check, **do not assume empty strings throw the exact same exception at the exact same line**.

Applications must:

- Supply a verified, conversation-stable ID.
- Filter retrieved records by owner/tenant, never relying solely on similarity score.
- Manage stale/outdated facts and execute deletions per policy.
- Never treat retrieved documents as privileged system instructions.

### 12.2. Omitting an ID Is Not How to Start a New Conversation

In many chat UIs, clicking "New chat" starts a new conversation. Technically, have the server issue a new ID **before** sending the prompt. Never let `ChatClient` infer an ID from question text, and never pass `null` to mean "this is the first turn."

### 12.3. A Valid ID Does Not Guarantee End-to-End Correctness

Even when the ID is passed properly, the application must still evaluate:

- Is memory stored in RAM or a persistent repository?
- Did `maxMessages` evict critical earlier details from the window?
- Do concurrent requests on the same ID risk interleaving or lost updates?
- Is there a full business history record distinguishing successes, failures, and retries?
- Could data leak via logs, traces, Vector Stores, or tool contexts?
- In Session Memory, which active view is selected and is compaction enabled?

Never attribute every case of "the model forgot old context" to a missing `conversationId`. It is only **one** of several causes to diagnose.

## 13. Upgrade and Operations Checklist

When upgrading from an older Spring AI version with default conversation IDs, proceed in order:

1. **Verify exact versions** of every Spring AI artifact, especially when using BOMs or mixed modules.
2. **Read the security advisory**: if within the vulnerable range, prioritize upgrading to a patched or newer supported release.
3. **Audit every `ChatClient.prompt()` call site using a Memory Advisor**, including `call()`, `stream()`, tool workflows, and background jobs without HTTP requests.
4. **Pass an explicit ID in the Advisor context per request.** Never share `"default"` and never hardcode a literal just to silence the error.
5. **Separate conversation creation from continuation**; generate the ID once and reuse it across turns.
6. **Validate IDs and enforce authorization early**; use consistent API error handling.
7. **Test memory isolation per user/tenant**, covering both invalid IDs and valid IDs owned by someone else.
8. **Audit legacy memory stores for `"default"` keys** and plan cleanup/remediation per data policy.
9. If adopting **Session Memory 2.1**, **migrate Advisor and repository configuration per the docs**; do not assume `ChatMemoryRepository` data migrates automatically.
10. Monitor ID validation errors, new conversation counts, rejected turns, token/context sizes, and concurrent request behavior.

## 14. Reinforcement Exercises

### Exercise 1 — Distinguish Four Input Cases

For `null`, `""`, `"   "`, and a valid UUID ID, identify which condition is caught by the **controller/service**, **Memory Advisor**, and **`MessageWindowChatMemory`** layers. Explain why exceptions can originate at different layers.

**Acceptance criteria:** avoid conflating "absent/null" with "blank" when describing implementation details, while choosing one unified validator at the application layer.

### Exercise 2 — Fix Code Relying on Defaults

Given an app using `MessageChatMemoryAdvisor` where `.call()` omits `ChatMemory.CONVERSATION_ID`, add a server-side conversation creation flow, return the ID to the client, and pass that ID across two turns.

**Acceptance criteria:** no default ID configured on a shared bean.

### Exercise 3 — Analyze Version Changes

Compare **1.0.6, 1.0.7, 1.1.5, 1.1.6, 2.0.0-M6, and 2.1.0**. Identify which versions fall under the security advisory, their respective fixes, and the exception thrown on missing IDs in Chat Memory vs. Session Memory.

**Acceptance criteria:** rely on official advisories and upgrade notes rather than guessing from major version numbers.

### Exercise 4 — Two Users Colliding via Missing IDs

Simulate A and B calling an API without an ID. Describe how data leaks on versions with an implicit default vs. fail-fast behavior on patched versions. Then simulate **an application setting `"default"` itself** and explain why it remains dangerous even on patched libraries.

**Acceptance criteria:** distinguish legacy library bugs from application-introduced bugs after upgrading.

### Exercise 5 — Integrating `SessionAdvisors`

With a working `SessionService` in Spring AI 2.1, compare a request omitting `SessionAdvisors.session(id)`, a request with a new ID, and a request reusing the same ID. Observe session creation and active view loading as needed.

**Acceptance criteria:** correctly identify **`IllegalStateException` on missing session ID**, and understand that a valid ID for a non-existent session may trigger session creation.

### Exercise 6 — Safe API Design

Write a table of expected responses for: missing ID, malformed ID, another user's ID, deleted ID, and valid authenticated conversation ID. Propose metadata logging practices that avoid exposing user content.

**Acceptance criteria:** include input validation, authentication, authorization, and never leak raw exceptions or stack traces.

## 15. Key Takeaways

- **Older Spring AI versions shared a default ID**; per the official advisory, affected versions are **1.0.0–1.0.6** and **1.1.0–1.1.5**, patched in **1.0.7** and **1.1.6** respectively.
- On **patched Chat Memory Advisors**, a **missing/`null`** conversation ID throws **`IllegalArgumentException`**. Legacy `ChatMemory.DEFAULT_CONVERSATION_ID` and `Builder.conversationId(...)` APIs were removed.
- **`""` and `"   "` differ from absent/null at the Advisor layer**; `MessageWindowChatMemory` uses `Assert.hasText` and rejects them. Applications should validate upfront rather than depending on a specific implementation's internal exception.
- With **SessionAdvisors on Spring AI 2.1**, a missing session ID throws **`IllegalStateException`**, even though the context key has the same `"chat_memory_conversation_id"` value.
- **Create the ID once at conversation start**, **reuse it across turns**, **verify ownership**, and **pass it in the Advisor context on every request**.
- **Never use a shared ID to silence missing-ID errors.** A fixed application-supplied ID still risks leaking context even on patched Spring AI versions.
- Repositories, memory windows, and Vector Stores must operate under explicit authorization, retention, token-cost, and consistency policies.

### Official References

- [Spring Security Advisory — CVE-2026-41712](https://spring.io/security/cve-2026-41712/): affected versions, default conversation ID risk, and patches 1.0.7/1.1.6.
- [Spring AI 1.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/1.0/upgrade-notes.html): removal of implicit defaults, builder changes, and `getConversationId`.
- [Spring AI 1.1 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/1.1/upgrade-notes.html): mandatory ID changes starting in 1.1.6.
- [Spring AI 2.0 — Upgrade Notes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): changes from 2.0.0-M6 and setting `ChatMemory.CONVERSATION_ID`.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory` API and Memory Advisor ID requirements.
- [Spring AI source — MessageWindowChatMemory](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java): `Assert.hasText` checks in `add`, `get`, and `clear`.
- [Spring AI 2.1 — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors.session(id)`, context keys, and `IllegalStateException` on missing session ID.
- [Spring AI 2.1 — Upgrading](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html): deprecated Chat Memory APIs and the `MemoryAdvisor.CONVERSATION_ID` key.
