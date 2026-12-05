# Changes to conversationId Requirements and the Location of MemoryAdvisor.CONVERSATION_ID

> **Chapter:** Version Compatibility  
> **Module:** `SPRING_AI_MEMORY_ADVISORS`  
> **Goal:** Understand how Spring AI moved the conversation ID constant across versions, shifted from a default ID to a **mandatory** ID, and migrated from `ChatMemory` to `Session Memory` without mixing user data.  
> **Scope:** `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`, `ChatClient`, and the new Session Memory classes.  
> **Reference versions:** Milestones 1.0.0-RC1, 1.0.8, 2.0.0-M6, the 2.0.x branch, and 2.1.0. Java examples explicitly state their API branch; never mix imports across branches.

## 1. The Problem: Yesterday's Code Works, Today's Fails to Compile or Forgets Everything

You maintain a Java tutoring application built with `ChatClient` and a memory Advisor. Looking at tutorials written at different times, you encounter at least three ways of passing a conversation ID:

```java
// Example from a release earlier than 1.0.0-RC1:
.advisors(a -> a.param(
        AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY, id))

// Example for newer 1.x and 2.0.x branches:
.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))

// Example for Spring AI 2.1.x:
.advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, id))
```

Alongside that, older code may:

- Use `ChatMemory.DEFAULT_CONVERSATION_ID`, a default value that used to be `"default"`.
- Set `.conversationId("thread-123")` directly on a memory Advisor builder.
- Call `getConversationId(context, fallback)` inside a custom memory Advisor.
- Catch `IllegalArgumentException` with traditional memory Advisors, yet hit a different exception type after switching to Session Memory.
- Know the exact key to use, yet find old conversation data missing after switching the repository to a session store.

These are **not the same change**. There are at least three independent axes:

1. **Constant name/location:** from `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` → `ChatMemory.CONVERSATION_ID` → `MemoryAdvisor.CONVERSATION_ID`.
2. **ID requirement rules:** from fallback behavior in some older releases to **requiring an explicit ID on every request**.
3. **Storage architecture:** `ChatMemoryRepository` uses snapshots, whereas 2.1's `Session Memory` stores events; changing the key does not migrate data.

**Learning objective:** after this lesson, you can tell which snippet matches which version, fix imports/builders/context accurately, design per-conversation IDs, write regression tests, and plan migrations without leaking or losing history.

## 2. Timeline Table: One Reference So You Never Confuse Milestones

| Era | Documented Constant Location | Conversation ID Mandatory? | Key Notes |
| --- | --- | --- | --- |
| **Before 1.0.0-RC1** (early milestones) | `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` | Version-dependent; once had a fallback | Do not copy this API to 1.0-RC1+ |
| **From 1.0.0-RC1** | `ChatMemory.CONVERSATION_ID` | Patch-dependent early on | Moved **constant name and owner** from Advisor to `ChatMemory` |
| **1.0.8** | `ChatMemory.CONVERSATION_ID` | **Yes** for built-in memory Advisors | 1.0.8 Upgrade Notes removed `DEFAULT_CONVERSATION_ID` and builder `conversationId` |
| **Corresponding 1.1.x branch** | `ChatMemory.CONVERSATION_ID` | Check release notes for running patch; newer maintained patches require explicit ID | Do not infer solely from `major.minor` on older patches |
| **2.0.0-M6 onward / 2.0.x** | `ChatMemory.CONVERSATION_ID` | **Yes** | `MessageChatMemoryAdvisor` and `VectorStoreChatMemoryAdvisor` throw `IllegalArgumentException` if missing/null |
| **2.1.0** | **`MemoryAdvisor.CONVERSATION_ID`** | **Yes** | Key moved up to `MemoryAdvisor` interface, **string value unchanged**; traditional ChatMemory deprecated |
| **3.0.0 (planned removal)** | Target API at release time | Check target release docs | Do not rely on 2.1 deprecated APIs without a migration plan |

This table reflects **documented change milestones**, not a claim that every milestone/patch shares identical APIs. If you run 1.0.6, 1.0.8, or a 2.1 milestone, inspect the Javadoc of **your exact JAR** rather than relying solely on the "current" page. Spring AI 2.1.0 is the stable branch referenced for this lesson.

### 2.1. Three Core Takeaways

- **Moving a constant** does not change the string value stored inside Advisor context.
- **Removing fallback behavior** is a **runtime behavioral change**: calls missing an ID might have run before and throw afterward.
- **Changing memory architecture** changes **persistence and lifecycle**, not just imports.

```mermaid
flowchart LR
    A["Before 1.0 RC1<br/>AbstractChatMemoryAdvisor.<br/>CHAT_MEMORY_CONVERSATION_ID_KEY"]
    B["1.0 RC1 → 2.0.x<br/>ChatMemory.CONVERSATION_ID"]
    C["2.1.x<br/>MemoryAdvisor.CONVERSATION_ID"]
    A -->|"rename + move"| B
    B -->|"move key owner,<br/>same string"| C
    D["1.0.8 / 2.0 M6:<br/>require explicit ID"] -. "behavioral change, not just import" .-> B
    C --> E["SessionAdvisors.session(id)<br/>or param with same key"]
```

## 3. Why Is conversationId a Security Contract, Not Just a Parameter?

Every memory Advisor must know **which thread** to load before sending the prompt and update after the model completes. If two users share `"default"`:

```text
User A: conversationId = "default"  → USER "I am learning Java"
User B: conversationId = "default"  → USER "I am learning Kotlin"
User A: "What am I learning?"       → memory contains both Java and Kotlin
```

In a multi-tenant system, this becomes a **cross-data access breach**. Removing the default ID is therefore safer even though it forces applications to supply an explicit ID.

A sound ID scheme must be:

- **Stable** across all turns of the same thread; never generate a fresh `UUID.randomUUID()` on every question.
- **Distinct** across threads; if one user has multiple threads, do not use `userId` alone.
- **Non-colliding** across tenants if the repository or Vector Store shares a namespace.
- **Issued by the backend** after authenticating and verifying thread ownership; an opaque/UUID ID is still **not proof of authorization**.
- **Free of PII**: do not embed raw emails/PII in keys, prompts, logs, or metric labels.
- **Not confused** with `requestId`: one thread spans many turns, and one turn may have multiple retry attempts.

### 3.1. Distinguishing Regions That Carry the Word "param"

| API | Where Does the Data Live? | Does Memory Advisor Read It? |
| --- | --- | --- |
| `.advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, id))` (2.1) | Request Advisor context | **Yes** |
| `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` (2.0) | Request Advisor context | **Yes** |
| `.system(s -> s.param("conversationId", id))` | System prompt template variable | **No** |
| `.user(u -> u.param("conversationId", id))` | User prompt template variable | **No** |
| `.options(...)` | Model options | **No** |
| `chatMemory.add(id, messages)` | Memory repository for one ID | Does not pass ID into subsequent `ChatClient.prompt()` calls |
| `VectorStoreChatMemoryAdvisor.TOP_K` | Semantic retrieval size | Does not substitute for conversation ID |

Putting an ID into a system prompt string like `"thread={conversationId}"` does not pass it to the Advisor. Conversely, putting an ID in Advisor context **does not force the model to read that string**; it controls which memory pipeline entry is selected.

## 4. First Key Move: Pre-RC1 → ChatMemory.CONVERSATION_ID

Spring AI Upgrade Notes "Upgrading to 1.0.0-RC1" state clearly:

```text
Old name:
  AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY

New name:
  ChatMemory.CONVERSATION_ID

New package:
  org.springframework.ai.chat.memory.ChatMemory
```

### 4.1. Before and After Examples

**Pre-1.0.0-RC1 — for reading/migrating legacy code only:**

```java
// Historical API: do not copy into 1.0-RC1+ projects.
chatClient.prompt()
        .user("Do you remember the lesson name from yesterday?")
        .advisors(a -> a.param(
                AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY,
                conversationId))
        .call()
        .content();
```

**1.0.0-RC1+ / 2.0.x branch:**

```java
import org.springframework.ai.chat.memory.ChatMemory;

chatClient.prompt()
        .user("Do you remember the lesson name from yesterday?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

**Do not conflate steps:** renaming the constant does not mean every release from RC1 onward immediately dropped fallbacks. Making the **ID mandatory** was documented as a separate change in later releases.

### 4.2. TOP_K Also Changed Names at RC1, but Serves a Different Role

1.0.0-RC1 Upgrade Notes also changed:

```text
VectorStoreChatMemoryAdvisor.CHAT_MEMORY_RETRIEVE_SIZE_KEY
    → VectorStoreChatMemoryAdvisor.TOP_K

VectorStoreChatMemoryAdvisor.DEFAULT_CHAT_MEMORY_RESPONSE_SIZE
    → VectorStoreChatMemoryAdvisor.DEFAULT_TOP_K
       (default changed from 100 to 20)
```

`TOP_K` controls **semantic search result count**, not the conversation ID. Seeing both constants inside `.advisors(...param(...))` examples does not make them interchangeable.

## 5. Behavioral Change: Mandatory Conversation ID, No Default

This is the most critical change for multi-user applications. Official Upgrade Notes state:

- **1.0 branch:** in **1.0.8**, built-in memory Advisors require an explicit conversation ID; `DEFAULT_CONVERSATION_ID` was removed.
- **2.0 branch:** in **2.0.0-M6**, `MessageChatMemoryAdvisor` and `VectorStoreChatMemoryAdvisor` require `ChatMemory.CONVERSATION_ID` on every call.

On those branches, **missing or null** values throw `IllegalArgumentException` inside the Advisor, typically before calling the model. There is no shared ID silently supplied by the framework.

### 5.1. Symptoms and Causes

```java
// Memory Advisor is attached to ChatClient, but conversation ID is missing.
String answer = chatClient.prompt()
        .user("What am I learning?")
        .call()
        .content();
```

**2.0.x fix:**

```java
import org.springframework.ai.chat.memory.ChatMemory;

String answer = chatClient.prompt()
        .user("What am I learning?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

**2.1.x fix:**

```java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String answer = chatClient.prompt()
        .user("What am I learning?")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

In both examples, `canonicalConversationId` must be a stable `String` whose permissions were verified by the service.

### 5.2. Wrong "Fixes"

- Using `.advisors(a -> a.param("conversationId", id))`: this is **not** the Memory Advisor's key.
- Putting `id` into system/user prompt templates: does **not** supply Advisor context.
- Falling back to `"default"` app-wide: can mix memories across users.
- Generating a fresh UUID **on every request**: silences the error, yet forgets every prior turn.
- Removing the memory Advisor to avoid exceptions: disables context persistence/retrieval altogether.
- Trying to set the ID only on `ChatClient.Builder` per legacy APIs: builder `conversationId(...)` was removed in the behavior-change releases.

### 5.3. Validating Type and Scope Before Model Calls

```java
String requireCanonicalId(String id) {
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException(
                "Conversation ID must be a nonblank String");
    }
    return id;
}
```

This helper only checks **syntax**. Authorization must check identity and DB ownership before calling `requireCanonicalId`. A well-formed ID does not mean the request is allowed to read that conversation.

## 6. APIs Removed When IDs Became Mandatory

### 6.1. No More ChatMemory.DEFAULT_CONVERSATION_ID

```java
// OLD: does not compile on branches where the constant was removed.
String conversationId = ChatMemory.DEFAULT_CONVERSATION_ID;
```

Replace with an ID derived from the thread:

```java
// Example: service already verified the user has permission for threadId.
String conversationId =
        conversationAccess.requireOwnedConversationId(identity, threadId);
```

Never replace a removed default constant with a hardcoded `"default"` literal. That hides compile errors while keeping the exact cross-conversation leak risk the API change aimed to eliminate.

### 6.2. No More conversationId(String) on Memory Advisor Builders

**Old code — illustrative, does not compile on 2.0.0-M6+:**

```java
var advisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .conversationId("thread-123")
        .build();
```

**New code — register Advisor once, supply ID at call time:**

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();

String answer = client.prompt()
        .user("Explain Spring AI.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, canonicalConversationId))
        .call()
        .content();
```

With `VectorStoreChatMemoryAdvisor`, also omit `conversationId` from the builder on updated branches and pass the same per-request key.

### 6.3. getConversationId(context, fallback) Removed

In the 2.0 Memory Advisor API:

```java
// OLD — fallback-style helper:
String id = getConversationId(context, defaultConversationId);

// NEW — requires ID in context:
String id = getConversationId(context);
```

If you wrote a subclass or custom Advisor, update call sites and remove `defaultConversationId` fields. **Never** catch the exception and return `"default"`: that violates the new API semantics and reintroduces security risk.

## 7. Second Key Move: ChatMemory → MemoryAdvisor in 2.1

This is the core focus of this lesson's title. Spring AI 2.1 introduces Session Memory and needs a context key name **shared across both traditional memory and session memory**. Thus the constant moved up to:

```java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String advisorContextKey = MemoryAdvisor.CONVERSATION_ID;
```

`MemoryAdvisor` is an interface in package `org.springframework.ai.chat.client.advisor.api`. It serves both as a **marker interface** for Advisors managing memory lifecycle and as the owner of the shared key. `BaseChatMemoryAdvisor` extends this interface. `DefaultChatClient` uses the marker to detect a memory advisor and avoid auto-registering a duplicate one when a memory Advisor is already configured.

### 7.1. Most Important Point: **Location Changed, Value Unchanged**

Per Spring AI 2.1 Upgrade Notes:

```text
ChatMemory.CONVERSATION_ID
        |
        | same String context value
        v
MemoryAdvisor.CONVERSATION_ID

String value: "chat_memory_conversation_id"
```

This means in a **2.1 environment where legacy APIs remain**, older code passing `ChatMemory.CONVERSATION_ID` still hits the **exact same key** used by the new session advisors. This provides **runtime context compatibility**, not encouragement to keep depending on a deprecated API in new code.

### 7.2. Side-by-Side Branch Comparison

**Spring AI 2.0.x — compiles against 2.0.x dependencies:**

```java
import org.springframework.ai.chat.memory.ChatMemory;

String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call().content();
```

**Spring AI 2.1.x — preferred import for new code:**

```java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call().content();
```

**Source-compatibility warning:** if a project **compiles against 2.0.x** and the IDE cannot resolve `MemoryAdvisor.CONVERSATION_ID`, do not try to force the 2.1 import. Keep using `ChatMemory.CONVERSATION_ID` on 2.0.x. Equal **string values** do not mean every JAR declares the constant on **the same class/interface**.

### 7.3. Why Not Hardcode the Raw String?

```java
// May match by value in versions currently studied:
.advisors(a -> a.param("chat_memory_conversation_id", conversationId))

// Better to reference the constant published by the target API:
.advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, conversationId))
```

Hardcoding string literals hides compile errors during upgrades, masks mismatched dependencies, and forfeits compile-time safety if the framework ever changes contracts. **Keep constant names aligned with your BOM**, add compatibility tests, and migrate intentionally.

## 8. getConversationId(context) Moved Up to MemoryAdvisor

Spring AI 2.1 did not only move the constant. Per Upgrade Notes:

```text
Spring AI 2.0.x:
BaseChatMemoryAdvisor.getConversationId(context)

Spring AI 2.1.x:
MemoryAdvisor.getConversationId(context)
    BaseChatMemoryAdvisor inherits
```

This has two effects:

1. Custom Advisors extending `BaseChatMemoryAdvisor` **do not need to change calls** to `getConversationId(context)` solely because the method moved; it is inherited from `MemoryAdvisor`.
2. Other custom memory Advisors can adopt the shared `MemoryAdvisor` contract to read IDs via the standard key instead of inventing ad-hoc keys like `"conversationId"`.

### 8.1. Do Not Confuse the Three Historical Signatures

| Era | Method | Meaning |
| --- | --- | --- |
| Older version allowing fallback | `getConversationId(context, defaultConversationId)` | Used fallback if ID was absent |
| Explicit-ID branch before 2.1 | `BaseChatMemoryAdvisor.getConversationId(context)` | ID required |
| 2.1 branch | `MemoryAdvisor.getConversationId(context)` | Same contract; owner moved up to shared interface |

Do not merge the `(Map, String) → (Map)` signature change with the `BaseChatMemoryAdvisor → MemoryAdvisor` method-owner move: they are **two separate historical steps**.

### 8.2. Checking Inside a 2.1 Custom Advisor

```java
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

// Code inside a custom advisor that implements MemoryAdvisor
// (and the appropriate call/stream interface).
String conversationId = getConversationId(request.context());
```

If you only need to validate context inside a generic `CallAdvisor` (not a `MemoryAdvisor`), read and check manually:

```java
Object raw = request.context().get(MemoryAdvisor.CONVERSATION_ID);
if (!(raw instanceof String id) || id.isBlank()) {
    throw new IllegalArgumentException(
            "Missing or invalid conversation ID");
}
return chain.nextCall(request);
```

This snippet is a **method body inside a custom CallAdvisor**. It verifies **key name and type**, **not thread ownership**. Never let a custom tracing Advisor overwrite this key with a `requestId` or `tenantId`.

## 9. Session Memory 2.1: Same Key, Different Lifecycle

Spring AI 2.1 marks these legacy APIs **deprecated**, targeting removal in 3.0:

- `ChatMemory`, `MessageWindowChatMemory`, `ChatMemoryRepository`, and `InMemoryChatMemoryRepository`.
- `MessageChatMemoryAdvisor`.
- JDBC, Cassandra, Neo4j, MongoDB, and Redis chat memory repositories along with their auto-configuration.

Per 2.1 Upgrade Notes, **`VectorStoreChatMemoryAdvisor` is not deprecated** in this group. Legacy APIs continue **working** in 2.1; deprecation does not mean immediate removal when upgrading to 2.1.

**Session Memory** stores conversation events in an **append-only event log**, then builds an active view to send to the model. Compaction or windowing therefore does not erase underlying history like `MessageWindowChatMemory` snapshots did.

### 9.1. Terminology and API Translation Table

| Traditional Chat Memory | Session Memory 2.1 |
| --- | --- |
| `MessageChatMemoryAdvisor.builder(chatMemory)` | `SessionAdvisors.builder(sessionService)` |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` or `SessionAdvisors.session(id)` |
| `MessageWindowChatMemory.maxMessages(n)` | Windowing/filtering and compaction on session advisors |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` |
| `chatMemory.add(id, messages)` | `sessionService.appendMessage(id, message)` / corresponding event append |
| `chatMemory.clear(id)` | `sessionService.delete(id)` |
| `ChatMemoryRepository` | `SessionRepository` |
| `InMemoryChatMemoryRepository` | `InMemorySessionRepository` |
| `JdbcChatMemoryRepository` | `JdbcSessionRepository` |

**Do not treat this table as mechanical "search-and-replace".** Session uses an event data model with distinct session creation, tool events, retention, and persistence behavior. Contract tests for ordering/roles/compaction must be updated accordingly.

### 9.2. Wiring SessionAdvisors in 2.1

Given an initialized `sessionService`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("Which topic am I learning?")
        .advisors(a -> a.param(
                MemoryAdvisor.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`SessionAdvisors` resides in `org.springframework.ai.session.advisor.SessionAdvisors` (module `spring-ai-session-advisor`); `sessionService` comes from your Session Memory configuration. This example focuses on **key placement**.

**Concise syntax recommended by Spring AI:**

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("What did I learn in the previous turn?")
        .advisors(SessionAdvisors.session(conversationId))
        .call()
        .content();
```

`SessionAdvisors.session(conversationId)` sets the **same context key** represented by `MemoryAdvisor.CONVERSATION_ID`. It is a convenience helper, **not** a shared default session.

### 9.3. SessionMemoryAdvisor Uses SESSION_ID_CONTEXT_KEY

Session ChatClient integration docs note:

```text
SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY
     == "chat_memory_conversation_id"
     == MemoryAdvisor.CONVERSATION_ID
```

Hence all three ways of specifying a session in 2.1 set the same **ID value**:

```java
// Option 1: shared key, preferred for generic MemoryAdvisor usage
.advisors(a -> a.param(MemoryAdvisor.CONVERSATION_ID, conversationId))

// Option 2: SessionMemoryAdvisor constant
.advisors(a -> a.param(
        SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY, conversationId))

// Option 3: SessionAdvisors shortcut
.advisors(SessionAdvisors.session(conversationId))
```

Never **pass all three simultaneously with different IDs** on the same request. If two components read the same key while the service sets two values, last-write-wins or unpredictable conflicts can occur.

### 9.4. Exception Types: Do Not Rely on a Single Catch

In Spring AI 2.1 documentation:

- Legacy `MessageChatMemoryAdvisor`/`VectorStoreChatMemoryAdvisor` require a conversation ID; missing/null typically throws `IllegalArgumentException`.
- `SessionMemoryAdvisor` when missing a session ID can throw `IllegalStateException` per the Session API contract.

Therefore, do not write generic `assertThrows(IllegalArgumentException.class, ...)` tests assuming they hold for **every** memory Advisor across every version. Test against the exact component and version you use.

## 10. Same Key Does Not Make Legacy Data Appear in SessionRepository

This is an easy migration mistake to miss: when switching from `MessageChatMemoryAdvisor` to `SessionAdvisors`, the app still passes **the exact** `"chat_memory_conversation_id"` key and the same IDs, yet prior history vanishes.

Why? The Spring AI Session Migration guide confirms **the two stores do not share tables**. For instance, `JdbcChatMemoryRepository` may store chat memory in `SPRING_AI_CHAT_MEMORY`, whereas `JdbcSessionRepository` reads its own schema/session tables.

```mermaid
flowchart TD
    ID["Same conversationId<br/>same context key"] --> OLD["MessageChatMemoryAdvisor"]
    ID --> NEW["SessionAdvisors"]
    OLD --> REPO[("ChatMemoryRepository<br/>snapshot / window")]
    NEW --> SESSION[("SessionRepository<br/>append-only events")]
    REPO -. "DOES NOT auto-sync or auto-copy" .-> SESSION
```

### 10.1. Minimum Data Migration Plan

1. **Take inventory:** which conversation IDs have history in the legacy repository, who owns them / which tenant, and whether full tool/media/metadata were stored.
2. **Pick the canonical source:** prefer a full chat history/event log if one exists, since `MessageWindowChatMemory` normally kept only a window and may have evicted older turns.
3. **Map to session events:** preserve roles, order, tool call IDs/responses, timestamps, and security scope per Session schema.
4. **Import and verify:** create sessions with proper ownership, append events in order, validate counts and sample roles/data, and prevent accidental duplicates.
5. **Controlled cutover:** prevent users from concurrently writing to both systems out of order, or use idempotent dual-write/outbox if genuinely required.
6. **Rollout/rollback:** keep a rollback plan and preserve deletion/retention rules before shifting traffic.
7. **Deletion and privacy:** `sessionService.delete(id)` does not automatically delete `VectorStoreChatMemoryAdvisor` entries, history DBs, caches, or backups.

**Never assume the same ID means both stores hold identical data.** Only after importing and validating records can you claim "the same conversation continues seamlessly" post-migration.

### 10.2. Backend Availability Also Differs

Per current Session Memory documentation, JDBC Session Repository supports PostgreSQL, MySQL, MariaDB, SQL Server, and H2. Backends like Cassandra, Neo4j, MongoDB, and Redis have traditional **chat memory** repositories but do not necessarily have an equivalent built-in **SessionRepository** at the same time. If your app depends on one of those backends, verify the pinned release's support matrix — you may need a custom `SessionRepository` with contract tests.

Do not pick a version solely because `MemoryAdvisor.CONVERSATION_ID` compiles; check storage modules, starters, Spring Boot/Java versions, codecs, tool events, and deletion semantics.

## 11. Writing a Unified Service That Supplies Valid IDs for Any API

The constant should match your version; **how you resolve conversation IDs for users** should stay consistent across versions. Put that logic in the service layer instead of letting controllers concatenate strings.

Example for **Spring AI 2.1.x**:

```java
package com.example.learning.chat;

import java.util.Objects;
import java.util.UUID;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.stereotype.Service;

// Application domain types, not Spring AI APIs.
record VerifiedPrincipal(String tenantId, String userId) {}

interface ConversationAccess {
    // Verifies ownership in DB and returns the canonical thread ID.
    String requireOwnedConversation(
            VerifiedPrincipal principal, UUID threadId);
}

@Service
public final class VersionAwareChatService {

    private final ChatClient chatClient;
    private final ConversationAccess access;

    public VersionAwareChatService(
            ChatClient chatClient, ConversationAccess access) {
        this.chatClient = Objects.requireNonNull(chatClient);
        this.access = Objects.requireNonNull(access);
    }

    public String ask(
            VerifiedPrincipal principal,
            UUID threadId, String question) {

        if (principal == null || threadId == null
                || question == null || question.isBlank()) {
            throw new IllegalArgumentException("Invalid chat request");
        }

        String id = access.requireOwnedConversation(principal, threadId);
        if (id == null || id.isBlank()) {
            throw new IllegalStateException(
                    "Authorized conversation ID unavailable");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        MemoryAdvisor.CONVERSATION_ID, id))
                .call()
                .content();
    }
}
```

### 11.1. Using This Service on 2.0.x

Change only **the import and key** in one place in source:

```java
import org.springframework.ai.chat.memory.ChatMemory;

// Inside ask() for the 2.0.x version:
return chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call()
        .content();
```

`ConversationAccess`, `principal`/`threadId` checks, and ID rules remain **unchanged**. Isolating framework differences behind one wrapper makes migration predictable. You can create a version-specific adapter if needed, while avoiding reflection-based API auto-detection when a project already pins a specific BOM: an explicit compile error is far safer than silent fallback.

### 11.2. One Thread Spans Multiple Turns, Keeping the Same ID

```text
tenant-A, user-1, thread-Java  → conversation C-J
  request R1: "Learn Java classes"      → C-J
  request R2: "Learn Java interfaces"   → C-J

tenant-A, user-1, thread-Spring → conversation C-S
  request R3: "Learn Spring AI"         → C-S

tenant-B, user-2, thread-Java  → conversation C-B
  request R4: "Learn Java classes"      → C-B
```

C-J, C-S, and C-B must all differ when sharing a memory store or Vector Store. The service must not mint a new UUID **per question**; mint and map a new ID only when the user intentionally starts a new thread.

### 11.3. Call and Stream Must Share the Same ID Policy

```java
import reactor.core.publisher.Flux;

// Snippet inside a service holding chatClient and access.
public Flux<String> streamAnswer(
        VerifiedPrincipal principal, UUID threadId, String question) {

    String id = access.requireOwnedConversation(principal, threadId);
    if (id == null || id.isBlank()) {
        return Flux.error(new IllegalStateException(
                "Conversation is not accessible"));
    }
    return chatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    MemoryAdvisor.CONVERSATION_ID, id))
            .stream()
            .content();
}
```

**Reactive caution:** a `Flux` can be subscribed to after the method returns. If the thread transitions to `DELETING` in the interim, the service/storage still needs write gates or fencing to prevent late writes from stale requests. Never store `conversationId` in a mutable singleton field or `ThreadLocal` expecting it to survive across Reactor schedulers.

## 12. Compile and Runtime Errors During Upgrades

| Symptom | Common Cause | Deliberate Action |
| --- | --- | --- |
| `cannot find symbol: CHAT_MEMORY_CONVERSATION_ID_KEY` | Pre-RC1 code compiled against RC1+ | Switch to `ChatMemory.CONVERSATION_ID` |
| `cannot find symbol: DEFAULT_CONVERSATION_ID` | Default constant removed in newer patch/release | Issue per-thread IDs; never share `"default"` |
| `cannot find symbol: conversationId(String)` on builder | Builder no longer accepts default ID | Pass param on each `ChatClient.prompt()` |
| `getConversationId(Map,String)` fails to compile | Fallback helper signature changed | Switch to `getConversationId(context)` |
| `MemoryAdvisor.CONVERSATION_ID` not found on 2.0 build | 2.1 source compiled against 2.0 JAR | Use `ChatMemory.CONVERSATION_ID` on 2.0 |
| `ChatMemory.CONVERSATION_ID` deprecated on 2.1 | Key ownership moved to `MemoryAdvisor` | Use `MemoryAdvisor.CONVERSATION_ID` for new code |
| `IllegalArgumentException` before model | Legacy Memory Advisor missing/null ID | Check `.advisors(a -> a.param(...))` |
| `IllegalStateException` with Session Memory | Session ID not provided | Pass `SessionAdvisors.session(id)` or matching key |
| Runs without error, forgets every request | Changing ID per turn, different RAM node, Advisor detached | Verify ID stability, repository, and Advisor wiring |
| Upgraded to 2.1 and old history vanished | `SessionRepository` differs from `ChatMemoryRepository` | Plan controlled import/dual-read |
| Model sees another user's memories | Shared ID, missing ownership check, custom Advisor overwrote key | Stop leaky endpoint; fix scope/ACL |
| Memory works, semantic retrieval is wrong | Index/metadata/`TOP_K` mismatch or missing vector migration | Verify conversation-scoped `VectorStore` |

### 12.1. Syntax Error or Architectural Error?

**Syntax error:** importing `MemoryAdvisor` that does not exist in a 2.0 JAR. Pick the constant matching your version.

**Behavioral error:** omitting the ID causes the Advisor to throw on versions requiring explicit IDs. Fix the request wiring.

**Data error:** same key, yet the model forgets after switching to a session store. Migrate history between **the two stores**.

**Security error:** both A and B use `"default"`, or the controller trusts an ID supplied by B. Swapping constants will not fix this; fix authorization and key partitioning.

## 13. JUnit: Testing Key Compatibility on Spring AI 2.1

A small regression suite can verify **old and new constants map to the same context string**, while confirming invalid custom key names are not accepted.

```java
package com.example.learning.compatibility;

import static org.junit.jupiter.api.Assertions.*;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

class MemoryAdvisorConversationKeyTest {

    @Test
    @SuppressWarnings("deprecation") // Used only to verify migration.
    void legacyAndNewConstantsShareTheSameKey() {
        assertEquals(
                "chat_memory_conversation_id",
                MemoryAdvisor.CONVERSATION_ID);

        assertEquals(
                ChatMemory.CONVERSATION_ID,
                MemoryAdvisor.CONVERSATION_ID);
    }

    @Test
    void onlyTheDocumentedKeySelectsConversation() {
        Map<String, Object> context = new HashMap<>();
        context.put("conversationId", "wrong-alias");

        assertNull(context.get(MemoryAdvisor.CONVERSATION_ID));

        context.put(MemoryAdvisor.CONVERSATION_ID, "conv-A");
        assertEquals(
                "conv-A",
                context.get(MemoryAdvisor.CONVERSATION_ID));
    }
}
```

**Limitation:** this test compiles when **2.1.x** dependencies provide both `MemoryAdvisor.CONVERSATION_ID` and legacy `ChatMemory.CONVERSATION_ID`. On a **2.0.x** project it will not compile because the new constant does not exist; that is an intentional version boundary, not an excuse to hardcode strings.

### 13.1. Testing the Shared Key Rule on Session Memory

With **2.1 Session Advisor** on the classpath, you can verify:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

import org.springframework.ai.session.advisor.SessionMemoryAdvisor;
@Test
void sessionContextKeyMatchesSharedMemoryKey() {
    assertEquals(
            MemoryAdvisor.CONVERSATION_ID,
            SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY);
}
```

`SessionMemoryAdvisor` belongs to the session advisor integration module. This snippet checks **key equality** only; session existence, creation, event appending, and exception types require integration tests against `SessionService`.

### 13.2. Cross-Version Tests Do Not Need to Live in One Source File

Do not write a single Java file importing APIs absent in 2.0 and expect it to compile under both 2.0 and 2.1. Instead use:

```text
common application tests:
  canonical conversation ID, scope, access policy

build with Spring AI 2.0.x:
  ChatMemory.CONVERSATION_ID / MessageChatMemoryAdvisor
  tests of ChatMemoryRepository and window

build with Spring AI 2.1.x:
  MemoryAdvisor.CONVERSATION_ID / SessionAdvisors
  tests of SessionRepository and event view
```

Run a **pinned-BOM build matrix** in CI or on a migration branch; separate fixtures/schemas when source APIs are incompatible. Use dependency locks/BOMs so tests do not read 2.1 Javadoc while running on a 2.0 classpath.

## 14. JUnit: Testing Missing IDs and Conversation Isolation

The goal is not "did the model give a good answer" — it is **preventing any ID-less request from reaching the model, and ensuring distinct IDs never mix memory**.

The example below uses **Spring AI 2.0.x** and a mocked model:

```java
package com.example.learning.compatibility;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ExplicitConversationIdTest {

    @Test
    void missingIdFailsBeforeCallingTheModel() {
        ChatModel model = mock(ChatModel.class);
        ChatMemory memory = MessageWindowChatMemory.builder().build();
        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        assertThrows(IllegalArgumentException.class,
                () -> client.prompt().user("U1").call().content());
        verify(model, never()).call(any(Prompt.class));
    }

    @Test
    void distinctConversationsDoNotShareStoredMessages() {
        ChatModel model = mock(ChatModel.class);
        when(model.call(any(Prompt.class)))
                .thenReturn(new ChatResponse(List.of(
                        new Generation(new AssistantMessage("A")))));

        ChatMemory memory = MessageWindowChatMemory.builder()
                .maxMessages(10)
                .build();
        ChatClient client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        client.prompt().user("U1-C1")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "C1"))
                .call().content();
        client.prompt().user("U2-C1")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "C1"))
                .call().content();
        client.prompt().user("U1-C2")
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "C2"))
                .call().content();

        assertEquals(
                List.of("U1-C1", "A", "U2-C1", "A"),
                memory.get("C1").stream().map(Message::getText).toList());
        assertEquals(
                List.of("U1-C2", "A"),
                memory.get("C2").stream().map(Message::getText).toList());

        verify(model, times(3)).call(any(Prompt.class));
    }
}
```

In **2.1 legacy ChatMemory**, you can write the equivalent test using `MemoryAdvisor.CONVERSATION_ID` (still using the same key). When fully migrated to Session Memory, inspect events/session views instead of asserting on `ChatMemory.get(...)`.

### 14.1. Testing Cross-Tenant Isolation in the Service

Testing with `"C1"` and `"C2"` proves the repository **partitions by key**, not that user A cannot request ID C2. Also add:

```text
Given: tenant-A owns thread-A
       tenant-B owns thread-B

When:  authenticated A tries to ask(thread-B, question)
Then:  ConversationAccess.requireOwnedConversation denies
       ChatClient is NOT invoked
       repository and VectorStore for B remain unchanged
```

This is a **business authorization test**, not provided by Spring AI's built-in memory advisor. Never substitute "the ID is a hard-to-guess UUID" for real authorization.

## 15. Dependency Compatibility: Look Beyond a Single Import

In Spring AI, the BOM and Spring Boot version determine which classes actually exist on the classpath. "Upgrading to 2.1.0" states **Spring AI 2.1 builds on Spring Boot 4.2**, while **Spring AI 2.0 builds on Spring Boot 4.1**. When upgrading between these branches, align dependencies holistically rather than just changing `import MemoryAdvisor`.

### 15.1. Pre-Build Verification Table

| Component | 2.0.x Branch | 2.1.x Branch |
| --- | --- | --- |
| Spring Boot baseline | Per 2.0 compatibility matrix (4.1) | Per 2.1 Upgrade Notes (4.2) |
| Primary key | `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` |
| Short-term memory | `MessageWindowChatMemory` + `MessageChatMemoryAdvisor` | Legacy still runs but deprecated; evaluate Session |
| Repository | `ChatMemoryRepository` | `SessionRepository` if changing architecture |
| JDBC starter | `spring-ai-starter-model-chat-memory-repository-jdbc` | `spring-ai-starter-model-session-jdbc` for session |
| Stream support | `.stream()` + per-request param | `.stream()` + param or `SessionAdvisors.session(...)` |
| Storage migration | ChatMemory snapshot | Session event log; import required to retain history |

**Do not mix arbitrary versions from the table**: use a published BOM **aligned** with the Spring Boot baseline announced by Spring AI and your project's dependency management. Artifact names in documentation are branch examples; verify real repository/starter coordinates before editing.

### 15.2. Dependency Errors Disguised as Key Errors

A project might declare `spring-ai-bom` 2.1 while an override keeps a starter or `spring-ai-model` JAR at 2.0. Compilation might resolve `MemoryAdvisor` yet miss expected fields/methods or fail at runtime with `NoSuchFieldError`/`NoSuchMethodError`.

Resolution:

1. Run `dependency:tree` (Maven) or `dependencies` / `dependencyInsight` (Gradle) in your own project.
2. Check the actual **resolved versions** of `spring-ai-model`, `spring-ai-client-chat`, `spring-ai-session-advisor`, repositories, and starters.
3. Remove stray hardcoded/overridden versions and let the matching BOM govern.
4. Rebuild from a clean state and run unit/integration tests using **the exact deployed JARs**.
5. If reference docs are SNAPSHOT, do not assume every signature exists in older stable/patch releases; check the Javadoc of the resolved artifact.

This lesson does not run builds in your repository; the commands above are checks to perform **when practicing in your own project**.

## 16. Production Migration Runbook

Suppose a live application uses `JdbcChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, and `VectorStoreChatMemoryAdvisor` across multiple tenants and thousands of threads.

### 16.1. Phase A — Inventory Code and Data Changes

- Record exact `Spring AI BOM`, Spring Boot, Java, and memory/repository module versions.
- Search application code for legacy markers: `CHAT_MEMORY_CONVERSATION_ID_KEY`, `DEFAULT_CONVERSATION_ID`, builder `.conversationId(...)`, `getConversationId(context, fallback)`.
- Catalog **all call paths**: `call()`, `stream()`, background jobs, scheduled tasks, tool loops, tests, and retry paths.
- Document conversation ID sources: HTTP sessions, backend thread tables, conversation mappings, tenant scopes.
- Inventory data across `ChatMemoryRepository`, full history, `VectorStore`, caches, logs, and backups.

Never run one regex to swap keys and declare the whole app compatible: a forgotten stream endpoint or background job without an ID will still fail.

### 16.2. Phase B — Fix Conversation ID Supply First

In the service layer, after authentication:

```text
authenticated principal + requested threadId
        ↓
ConversationAccess.requireOwnedConversationId(...)
        ↓
canonical String conversationId
        ↓
ChatClient.prompt().advisors(...CONVERSATION_ID...)
```

If an ID does not exist yet, the API must enforce a valid **new thread creation** policy; never fall back to a global `"default"`. Use the same conversation ID across all turns of **the same thread**, while never mixing threads for the same user.

### 16.3. Phase C — Update Keys for the Target Branch

| Source | Target | Required Action |
| --- | --- | --- |
| Pre-RC1 | 1.0 RC1+ | Rename/import `ChatMemory.CONVERSATION_ID` |
| Legacy 1.x with fallback | 1.0.8+ | Remove defaults, remove builder `.conversationId(...)`, supply ID per request |
| 2.0.x | 2.1.x keeping legacy ChatMemory | Replace `ChatMemory.CONVERSATION_ID` with `MemoryAdvisor.CONVERSATION_ID` in new code; **key string unchanged** |
| 2.0.x | 2.1.x Session Memory | Swap Advisor/repository, pass ID via `MemoryAdvisor.CONVERSATION_ID` or `SessionAdvisors.session(id)`, and run **data migration** |

### 16.4. Phase D — Data Migration and Readback

When migrating repositories:

1. Pick the most complete history source — prefer a canonical event store if available, because old memory windows may have evicted turns.
2. Map IDs by owner and tenant, creating sessions for the right threads.
3. Convert messages into events with roles, order, tools/attachments matching the Session API.
4. Spot-check samples and total event counts without merging tenant data.
5. If using an outbox/dual-write pattern, guarantee idempotency and replay ordering.
6. Post-cutover, verify an existing thread can continue using **migrated data**, not merely the same ID.
7. Verify deletion and retention across both old and new stores before declaring migration complete.

### 16.5. Phase E — Canary Rollout

```mermaid
flowchart TD
    A["Pin BOM/Boot & verify dependencies"] --> B["Update source + version-matching keys"]
    B --> C["Unit tests: key, missing ID, isolation"]
    C --> D["Data migration + repository tests"]
    D --> E["Synthetic canary tenant/thread"]
    E --> F{"Readback & privacy PASS?"}
    F -->|No| G["Halt rollout; check scope/schema/codec"]
    F -->|Yes| H["Ramp traffic & monitor errors"]
    H --> I["Verify cleanup, rollback & retention"]
```

Rollback readiness requires more than compiling code: ensure **the two stores do not diverge into two conflicting histories** once traffic writes to the new session store. You may need temporary write freezes or reverse-sync plans; never mechanically roll back dependencies after new-schema writes have occurred.

## 17. Consistency, Security, and Cost When IDs Go Wrong

### 17.1. Missing ID Is Better Than a Shared Default ID

An `IllegalArgumentException` from a Memory Advisor on a missing ID is a helpful **fail-fast** guard: it catches integrations that forgot conversation scoping. A `"default"` fallback avoids the exception while creating a **silent data leak** across learners.

Error handling should therefore:

- Reject requests whenever a valid canonical ID or owner cannot be resolved.
- Never silently convert a missing ID into `"default"` or an unregistered random UUID.
- Retry only after data/permissions are valid; never swallow the exception to send a **memoryless** prompt silently.
- Emit minimal trace metadata to pinpoint where the ID was missing, without logging raw conversations or prompts.

### 17.2. Even the Right Context Key Can Be Overwritten

```java
// Wrong: custom TraceAdvisor reuses the same key for a requestId.
ChatClientRequest changed = request.mutate()
        .context(MemoryAdvisor.CONVERSATION_ID, requestId)
        .build();
return chain.nextCall(changed);
```

Since `requestId` is also a `String`, the code may not throw, yet it reads memory under the wrong conversation ID. **Rule:** each key has one owner and one type; never let logging/retrieval Advisors overwrite `MemoryAdvisor.CONVERSATION_ID`.

### 17.3. Memory, Semantic Memory, and History Are Separate Sources

- `ChatMemoryRepository` snapshots retain only messages surviving the window.
- `VectorStoreChatMemoryAdvisor` retrieves memories by similarity over embeddings/document metadata, potentially outliving the memory window.
- `SessionRepository` stores an event log in the new architecture; it does not automatically see old snapshots.
- Full history archives, caches, and backups are separate stores requiring inventory.

To delete a conversation, switching `chatMemory.clear(id)` to `sessionService.delete(id)` **does not automatically purge** `VectorStoreChatMemoryAdvisor` documents, history DBs, or external copies. Deletion workflows must cover every real store and block in-flight writers.

### 17.4. Costs of Bad Workarounds

| Bad Workaround | Impact |
| --- | --- |
| Minting a new UUID every turn | Memory forgets; extra retrieval/tokens spent re-explaining |
| Retrying failed requests without `requestId` | USER/ASSISTANT messages duplicated; extra model/tool calls |
| Keeping a shared default conversation ID | Mixed history, bloated prompts, and data-exposure risk |
| Increasing `maxMessages` to fix empty memory | Does not fix bad IDs; inflates token spend |
| Dropping vector metadata scope | Cross-user search results, higher cost and risk |
| Switching to Session Memory without importing events | Learners lose history despite keeping the same ID |

Track model attempt counts, token usage, messages in active view, and backend read/write errors — **never** use raw conversation IDs or user IDs as high-cardinality metric labels.

## 18. Scenario Diagnostics and Exercises

### 18.1. Symptom Runbook

| Scenario | Check | Conclusion / Fix |
| --- | --- | --- |
| `MemoryAdvisor.CONVERSATION_ID` fails to compile | Resolved Spring AI version | Likely on 2.0; use `ChatMemory.CONVERSATION_ID` |
| `ChatMemory.DEFAULT_CONVERSATION_ID` fails to compile | 1.0.8 / 2.0 M6 release notes | Remove fallback; pass explicit IDs |
| `getConversationId(Map,String)` fails to compile | Custom Advisor API | Switch to `getConversationId(Map)` |
| `call()` throws missing ID, `stream()` does not | Context wiring per path, subscribe timing | Verify per-request param on both paths |
| No error, yet forgets prior turns | ID stability, same repository, memory Advisor enabled | Stop minting a new UUID per turn |
| User A sees B's history | Ownership, tenant partitioning, ID collisions | Block endpoint and fix ACL/ID scheme |
| Empty after switching to Session | ChatMemory repo vs. Session repo | Import data / verify store mapping |
| Vector Store remembers after `clear` | Vector index is separate from ChatMemory | Delete/reindex properly per privacy policy |
| `NoSuchMethodError` after deployment | JAR version conflict | Rebuild with aligned BOM/starters |
| Tool events lost across migration | Legacy serializer omitted them | Read from canonical history; test event replay |

### 18.2. Hands-On Exercises

Consider three applications:

**App A:** early Spring AI 1.0 milestone using `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` and `.conversationId("default")` on the advisor builder.

**App B:** Spring AI 2.0.x with `MessageChatMemoryAdvisor` + `VectorStoreChatMemoryAdvisor`, sharing one `ChatClient` across all students.

**App C:** upgraded from B to Spring AI 2.1.x adopting `SessionAdvisors` with `JdbcSessionRepository`.

Solve the following:

1. When upgrading to RC1, which constant must be renamed and moved across packages?
2. At 1.0.8 / 2.0 M6, why is `"default"` unsafe and what exception is thrown when an ID is missing?
3. Write 2.0.x code passing `ChatMemory.CONVERSATION_ID` at call time.
4. Write 2.1.x code using `MemoryAdvisor.CONVERSATION_ID`; specify the exact package import.
5. In 2.1, do `ChatMemory.CONVERSATION_ID` and `MemoryAdvisor.CONVERSATION_ID` share the same string value? Is a DB migration required merely because the key moved?
6. Distinguish changing `getConversationId(context, defaultId)` to `getConversationId(context)` from moving that method from `BaseChatMemoryAdvisor` up to `MemoryAdvisor`.
7. Replace `MessageChatMemoryAdvisor` with `SessionAdvisors`; write a call using `SessionAdvisors.session(id)`.
8. Why does C still fail to see B's history despite using the same conversation ID?
9. If C currently uses a Redis chat memory repository, what must be checked before switching to `SessionRepository`?
10. Explain how to prevent tenant A from using tenant B's ID when both share a `ChatClient`.
11. Write JUnit tests verifying both constants share the same string (on 2.1 only), missing IDs fail, and two IDs never mix memory.
12. Describe two stream cancel/retry scenarios leaving a conversation with USER but no ASSISTANT, and why renaming the key does not solve them.
13. List three post-migration readback checks: ownership, roles/order, and vector/history stores.
14. Outline a rollback plan if live traffic already wrote to `SessionRepository` without writing to the legacy store.

### 18.3. Summary Answers

| Question | Key Points Expected |
| --- | --- |
| 1 | `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` → `ChatMemory.CONVERSATION_ID` |
| 2 | No shared fallback; legacy memory Advisors throw `IllegalArgumentException` when ID is missing/null |
| 3 | `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))` |
| 4 | `org.springframework.ai.chat.client.advisor.api.MemoryAdvisor` |
| 5 | **Yes**, identical string key; changing the key owner is **not** a DB migration |
| 6 | Dropping fallback is a behavioral change; moving the helper owner is a 2.1 interface refactor |
| 7 | `.defaultAdvisors(SessionAdvisors.builder(sessionService).build())` + `.advisors(SessionAdvisors.session(id))` |
| 8 | `ChatMemoryRepository` and `SessionRepository` use different schemas; events must be imported |
| 9 | Check the support matrix / Redis `SessionRepository` availability and test data behavior |
| 10 | Derive canonical ID from backend ownership; never trust raw client IDs |
| 11 | Unit/integration tests run against **matching JARs and memory implementations** |
| 12 | Stream/Advisor lifecycle and idempotency must be handled separately |
| 13 | Compare scope, event roles/order/tools, and authorized projections |
| 14 | Never roll back blindly after new-schema writes; plan sync/freeze first |

## 19. Pre-Upgrade Checklist

- [ ] Know the **actually resolved** Spring AI version and compatible Spring Boot version.
- [ ] Distinguish the three constant-change stages and their full names.
- [ ] On 2.0.x use `ChatMemory.CONVERSATION_ID`; do not mix in 2.1 interfaces.
- [ ] On 2.1.x, prefer `MemoryAdvisor.CONVERSATION_ID` in new code.
- [ ] Know that both constants on 2.1 share **the same string key**.
- [ ] Never use `DEFAULT_CONVERSATION_ID` or app-invented shared default IDs.
- [ ] Never use removed memory Advisor builder `.conversationId(...)` methods.
- [ ] Updated custom Advisors to the exact `getConversationId(context)` signature.
- [ ] Both `call()` and `stream()` pass the ID in **Advisor context**, not prompt templates.
- [ ] Conversation IDs come from ownership-verified threads and stay stable across turns.
- [ ] Never pass `requestId` or `tenantId` as the conversation ID.
- [ ] No custom Advisor overwrites the `CONVERSATION_ID` key.
- [ ] When using `VectorStoreChatMemoryAdvisor`, `TOP_K` is managed separately and searches stay scoped by ID.
- [ ] If moving to Session, have a plan for legacy data import, tool events, replay, and deletion.
- [ ] Checked repository/dialect compatibility matrices before switching to session.
- [ ] Unit tests cover keys, missing IDs, multi-thread isolation, and multi-tenant isolation.
- [ ] Integration tests cover persistent repositories and a mocked model.
- [ ] Tests verify stream error/cancel and retries without duplicating turns.
- [ ] Rollout/rollback plan prevents losing newly written session events.
- [ ] Logs, traces, and metrics never record raw prompts, history, or PII.

## 20. References and Notes When Reading Across Versions

### 20.1. Official Spring AI Documentation

- [Spring AI — Upgrade Notes 1.0.x: section 1.0.8 requiring conversation ID](https://docs.spring.io/spring-ai/reference/1.0/upgrade-notes.html)
- [Spring AI — Upgrade Notes 2.0: 1.0.0-RC1 constant rename/move; 2.0.0-M6 mandatory ID](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html)
- [Spring AI — Chat Memory 2.0 and ChatMemory.CONVERSATION_ID example](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — Upgrading to 2.1.0: MemoryAdvisor.CONVERSATION_ID sharing value with ChatMemory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html)
- [Spring AI — MemoryAdvisor Javadoc: package, CONVERSATION_ID, and getConversationId](https://docs.spring.io/spring-ai/docs/current-SNAPSHOT/api/org/springframework/ai/chat/client/advisor/api/MemoryAdvisor.html)
- [Spring AI — Migrating to Session Memory: API mapping and separate stores](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)
- [Spring AI — ChatClient API 2.1: MemoryAdvisor and advisor params](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Session ChatClient integration and SESSION_ID_CONTEXT_KEY](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI — Session Concepts, SessionService/SessionRepository](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/memory/session/concepts.html)

### 20.2. How to Read Versioned Docs Properly

**"Current" doc pages can change after an article is written.** When verifying a class or method, prioritize:

1. Reading the **Release/Upgrade Notes for your target version**.
2. Reading the **Javadoc of the exact resolved artifact**, not just current-SNAPSHOT Javadoc.
3. Confirming the `package`, constant name, parameter types, and module actually exist on your classpath.
4. Testing source code in a **BOM-pinned build environment** rather than patching code to match old blogs.
5. When docs differ across 1.0/2.0/2.1, **check release milestones** before concluding whether an API was "removed."

**Conclusion:** For `SPRING_AI_MEMORY_ADVISORS`, conversation IDs are both **memory retrieval keys** and **data isolation boundaries**. Spring AI evolved from `AbstractChatMemoryAdvisor.CHAT_MEMORY_CONVERSATION_ID_KEY` to `ChatMemory.CONVERSATION_ID`, and then standardized ownership at **`MemoryAdvisor.CONVERSATION_ID` in 2.1**, while keeping the string value compatible. Meanwhile, **mandatory explicit IDs** and the shift from **snapshot-based ChatMemoryRepository to event-based SessionRepository** are **independent** changes. A sound migration addresses source/APIs, identity, and actual stored data, then verifies everything with tests — never stopping at a constant rename.
