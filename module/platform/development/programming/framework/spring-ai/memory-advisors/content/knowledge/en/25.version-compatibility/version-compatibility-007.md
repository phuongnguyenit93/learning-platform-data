# Comparing ChatMemory with SessionService, SessionRepository, and SessionAdvisors in Spring AI

## 1. Why Compare Before Upgrading Versions?

A Java learning assistant currently uses `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, and `JdbcChatMemoryRepository`. After upgrading Spring AI, the IDE shows deprecation warnings. The team tries swapping `MessageChatMemoryAdvisor` for `SessionAdvisors`, restarts, and observes:

- Past conversations do not appear in the new session history.
- A single question involving a tool call is now stored as multiple events instead of two messages.
- The context window shrinks, yet total rows in the database do not decrease.
- Earlier threads used MongoDB/Redis for chat memory, whereas the new JDBC session starter targets a different store type.
- A custom Advisor reading `chatMemory.get(conversationId)` no longer reflects the new data source.
- "Forgetting history" via compaction does not actually delete transcripts from the event log.

These are signs of **a storage and coordination model shift**, not merely an API rename. Migrating via class find-and-replace or attaching both Advisor groups to the same `ChatClient` can cause double writes, missing reads, corrupted tool-message order, or broken access controls.

This lesson belongs to the **Version Compatibility** chapter, titled **"Comparing ChatMemory with SessionService, SessionRepository, and SessionAdvisors"**, in the **SPRING_AI_MEMORY_ADVISORS** module. The module's goal is learning conversation context management with `ChatMemory`, `ChatMemoryRepository`, and Advisors attached to `ChatClient`; practicing message persistence/retrieval, context windows, Vector Store semantic memory, and controlling privacy, cost, and consistency.

**Core message:** `SessionService` is not just another spelling of `ChatMemory`, `SessionRepository` is not a renamed `ChatMemoryRepository`, and `SessionAdvisors` is a **coordinated pair of Advisors operating at two levels**: one at the model-round level and one across the entire `ChatClient` turn.

### Learning Outcomes

After this lesson, you will be able to:

1. Identify legacy APIs vs. Spring AI 2.1 Session Memory APIs.
2. Map `ChatMemory.add/get/clear` to `SessionService` operations, including where they are **not equivalent**.
3. Distinguish a **flat message list**, an **append-only event log**, an **active view**, and a **compaction boundary**.
4. Separate the responsibilities of `SessionService`, `SessionRepository`, `SessionMemoryAdvisor`, and `SessionTurnAdvisor`.
5. Configure `ChatClient` with `SessionAdvisors.builder(sessionService)` and pass session IDs properly.
6. Translate `maxMessages` window strategies into `EventFilter`/compaction within well-understood equivalence bounds.
7. Understand how tool calls, tool results, streaming, and message filters differ from legacy Memory Advisors.
8. Identify which backends and starters are actually supported in the running version.
9. Plan legacy data migration, dual-environment testing, and rollback without duplicate writes.
10. Define independent policies for authorization, TTL, deletion, backups, concurrency, and semantic memory.

## 2. Version Milestone: Exactly What Was Deprecated?

Per official Spring AI **2.1.0** documentation, the following legacy components are marked **deprecated as of 2.1.0 and slated for removal in 3.0.0**:

- `ChatMemory`.
- `MessageWindowChatMemory`.
- `ChatMemoryRepository` and `InMemoryChatMemoryRepository`.
- `MessageChatMemoryAdvisor`.
- JDBC, Cassandra, Neo4j, MongoDB, and Redis chat memory repositories and their associated auto-configurations.

Spring AI 2.1 introduces Session Memory as the replacement based on `Session`, `SessionEvent`, `SessionService`, `SessionRepository`, and `SessionAdvisors`.

**Important:** deprecated does not mean removed immediately when running 2.1. Legacy APIs continue working within compatible releases; the 3.0 removal timeline is **the plan stated in docs at the time of reference**, and you should never guess outcomes for unverified future releases.

A similarly named component **excluded from that deprecation notice** is `VectorStoreChatMemoryAdvisor`. It performs semantic memory retrieval from a Vector Store rather than sequential turn history persistence.

| Branch Considered | ChatMemory / MessageChatMemoryAdvisor | Session Memory |
| --- | --- | --- |
| Spring AI 1.x | Widely documented memory path | Do not assume 2.1 APIs exist |
| Spring AI 2.0.x | Follow actual APIs of pinned version | Do not copy 2.1 examples before upgrading |
| Spring AI 2.1.0 | Legacy still works, though deprecated | New API for sessions / event logs / advisors |
| Spring AI 2.1.x / SNAPSHOT | Check changelog / Javadoc of exact release | Subject to change; do not treat SNAPSHOT as stability guarantee |
| Spring AI 3.0 (planned per roadmap) | Legacy slated for removal | Verify once actual release ships |

**Always inspect your project's Maven/Gradle dependency tree and BOM**; never infer the Spring AI version solely from the Spring Boot version.

## 3. Official Replacement Map — and Where 1:1 Translation Breaks Down

| Legacy API / Concept | Spring AI 2.1 Session Memory | Conditions / Differences |
| --- | --- | --- |
| `ChatMemory` | `SessionService` + session view | Service manages sessions and events, not just message lists |
| `ChatMemoryRepository` | `SessionRepository` | SPI stores session metadata and append-only event logs |
| `InMemoryChatMemoryRepository` | `InMemorySessionRepository` | In-RAM test/demo; lost on restart |
| `JdbcChatMemoryRepository` | `JdbcSessionRepository` | Different schema/tables; requires migrating old data |
| `MessageWindowChatMemory` | `EventFilter.lastN(...)` and/or compaction | Read-time window differs from persistent view boundary |
| `chatMemory.add(id, message)` | `sessionService.appendMessage(id, message)` | **Session must exist**; appends events instead of read–modify–saveAll |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` | Similar intent for reading context; different view semantics |
| Read full transcript | `sessionService.getMessages(id)` / `getEvents(id)` | Reads even events hidden by compaction |
| `chatMemory.clear(id)` | `sessionService.delete(id)` | Deletes session **and events**; must enforce authorization |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` or `SessionAdvisors.session(id)` | Key string value stays identical |
| `MessageChatMemoryAdvisor.builder(memory)` | `SessionAdvisors.builder(sessionService)` | Returns **two** coordinated Advisors |
| Load history before model | `SessionMemoryAdvisor` | Runs **on every model round** |
| Track full turn / tool loop | `SessionTurnAdvisor` | Runs **once per ChatClient call**, handles compaction and tool edge cases |
| Custom memory via `ChatMemory` | Custom `SessionRepository` / decorated `SessionService` / Advisor | Pick extension points matching the new lifecycle |

**Do not read this table as an automated refactoring script.** For instance, `getActiveMessages` does not magically surface legacy rows, and `delete` does not erase Vector Stores, external transcripts, or backups.

## 4. Architecture Before and After Migration

### Legacy ChatMemory

```mermaid
flowchart TD
    C1[ChatClient] --> A1[MessageChatMemoryAdvisor]
    A1 --> M1[ChatMemory: MessageWindowChatMemory]
    M1 --> R1[ChatMemoryRepository]
    R1 --> S1[(List of Messages per conversationId)]
    A1 --> L1[ChatModel]
```

When the Advisor needs history, it calls `ChatMemory.get(id)`; when saving messages, `ChatMemory.add(id, ...)` applies the window policy and writes to `ChatMemoryRepository`. Repositories provide methods like `findByConversationId`, `saveAll`, and `deleteByConversationId`.

### Session Memory

```mermaid
flowchart TD
    C2[ChatClient] --> T[SessionTurnAdvisor: whole turn]
    T --> TC[ToolCallingAdvisor: tool loop]
    TC --> M2[SessionMemoryAdvisor: per model round]
    M2 --> SS[SessionService]
    T --> SS
    SS --> R2[SessionRepository]
    R2 --> S2[(Session metadata)]
    R2 --> E2[(Append-only SessionEvent log)]
    E2 --> V[Active view: filter & compaction]
    M2 --> L2[ChatModel]
```

In Session Memory architecture, `SessionRepository` holds the log and metadata, `SessionService` exposes business operations, queries, and compaction, and Advisors coordinate with `ChatClient`. **State lives in the session**, not inside a particular `ChatClient` bean.

### Responsibilities That Should Not Be Conflated

- `ChatClient` orchestrates prompts/models; it is not a database itself.
- `SessionTurnAdvisor` does not load full history in place of `SessionMemoryAdvisor`.
- `SessionMemoryAdvisor` alone does not handle compaction or tool loops ending without a final model round.
- `SessionService` is the API for accessing sessions/events; it is not a `ChatModel`.
- `SessionRepository` is a storage SPI, not where prompt policies live.

## 5. How Does a Flat Message List Differ from an Append-Only Event Log?

Legacy memory behaves like:

```text
Conversation C:
  [User U1, Assistant A1, User U2, Assistant A2]

MessageWindowChatMemory(maxMessages=2):
  add U3, A3 -> repository may retain only [U3, A3]
```

In Session Memory, a session holds a log:

```text
seq 1: SessionEvent(MESSAGE, User U1)
seq 2: SessionEvent(MESSAGE, Assistant A1)
seq 3: SessionEvent(MESSAGE, User U2)
seq 4: SessionEvent(MESSAGE, Assistant A2)
seq 5: SessionEvent(MESSAGE, User U3)
seq 6: SessionEvent(MESSAGE, Assistant A3)
```

A **compaction** keeping the latest turn appends a `COMPACTION` event defining the active view **without deleting seq 1–4 from the log**. Active-view reads see U3/A3, while `getEvents` still sees the older events.

| Question | Legacy | Session |
| --- | --- | --- |
| Primary data | List of messages | Events with ID, timestamp, type, metadata |
| Appending | Read list, merge/trim, `saveAll` | Append one or more events |
| Context trimming | `MessageWindowChatMemory` can alter stored list | View filter or compaction boundary |
| Viewing out-of-context history | Not guaranteed to still exist in repository | Event log retains history unless deleted/expired |
| Non-message events | Not a goal of ChatMemory API | Supports appending custom session events |
| Working memory vs. source log | Often identical | Cleanly separates log from active view |

**Append-only does not mean immortal.** `SessionService.delete(id)` removes the session and its events, and expiry cleanup deletes expired rows. Backups, caches, and Vector Stores also live outside session scope.

## 6. What Does a SessionEvent Contain?

A `SessionEvent` represents one event in a session's lifecycle, containing:

- Event ID: used for correlation and retries.
- `sessionId`: conversation key.
- Event type, such as `MESSAGE` or `COMPACTION`.
- Timestamp and metadata.
- Payload: can hold a `Message` or domain payload.
- Synthetic markers on events generated by compaction/summarization where applicable.

Conceptual example:

```text
Session id = "tenant-A:conversation-47"

Event e-001:
  type      = MESSAGE
  message   = UserMessage("I chose PostgreSQL")
  timestamp = ...
  metadata  = {...}

Event e-002:
  type      = MESSAGE
  message   = AssistantMessage("Noted")
  timestamp = ...

Event e-003:
  type      = COMPACTION
  payload   = CompactionBoundary(...)
```

**These illustrative records are not Java constructors of `SessionEvent`.** Real event payloads can include tool, media, or reasoning parts per the version's schema. Never serialize a simplistic JSON blob yourself and assume it satisfies `SessionRepository` round-trips.

## 7. Session Provides Identity and Metadata, Not Automatic Ownership Proof

`Session` holds ID, `createdAt`, `expiresAt`, and a metadata map. `SessionService` can create sessions with a TTL; Spring AI 2.1 docs note a default service TTL of **60 days** unless specified otherwise.

However:

- `sessionId` is **not** a secret authorization credential.
- Metadata such as `SessionAttributes.PRINCIPAL_NAME` enables querying by owner when populated accurately.
- `findByMetadata(...)` does not replace authorization checks.
- `expiresAt` is an expiration timestamp; **physical deletion** of expired sessions requires running `deleteExpiredSessions(...)` unless deployment handles cleanup separately.
- Using `InMemorySessionRepository` inside a pod does not share sessions across JVMs.

In a learning module, session IDs can be namespaced by tenant, e.g. `tenantA:thread17`. Namespacing reduces collisions, yet you **must still verify principal/ownership** before every read, write, export, and delete.

## 8. Five Responsibility Layers in the Session Memory Architecture

| Layer | Responsibility | When Used Directly |
| --- | --- | --- |
| `SessionRepository` | Store session metadata, event log, and version; read filtered events; delete | Implementing storage adapters / backend contract tests |
| `DefaultSessionService` | Implements `SessionService` over a repository | Core service configuration |
| `SessionService` | Create/find/delete sessions, append, read active/full, search, compact | Business services and custom harnesses |
| `SessionMemoryAdvisor` | Load active view and persist user/tool/model messages per model round | `ChatClient` memory integration |
| `SessionTurnAdvisor` | Wrap full turn, prepare session, resolve tool loops ending without model rounds, compact | `ChatClient` turn lifecycle |
| `SessionAdvisors` | Builder assembling both Advisors with proper default ordering | Standard setup minimizing ordering mistakes |

Never let controllers call `SessionRepository.appendEvent` directly per streamed token when `SessionAdvisors` is already managing persistence. Once one lifecycle owner handles writes, a second writer creates duplicates or broken tool sequences.

## 9. SessionService: Key Methods to Know

Methods in `org.springframework.ai.session.SessionService` (Spring AI 2.1):

```java
Session create(CreateSessionRequest request);
Session findOrCreate(CreateSessionRequest request);
Session findById(String sessionId);
List<Session> findByMetadata(String name, String value);

void appendEvent(SessionEvent event);
void appendMessage(String sessionId, Message message);
boolean appendEvents(String sessionId,
                     List<SessionEvent> events,
                     long expectedVersion);

List<SessionEvent> getEvents(String sessionId);
List<SessionEvent> getEvents(String sessionId, EventFilter filter);
List<Message> getMessages(String sessionId);
List<Message> getActiveMessages(String sessionId);

long getEventVersion(String sessionId);
CompactionResult compact(String sessionId,
                         CompactionTrigger trigger,
                         CompactionStrategy strategy);

void delete(String sessionId);
int deleteExpiredSessions(Instant before);
List<SessionEvent> searchEvents(String sessionId, EventQuery query);
```

This is an **abbreviated signature list for learning purposes**, not a drop-in interface replacement: nullability annotations, default methods, and imports are omitted.

### Three Read Methods to Distinguish

- `getEvents(id)`: events across the **entire log**, including non-message events.
- `getMessages(id)`: messages across the **entire log**, including compaction-covered entries and synthetic summaries; avoid feeding this raw list directly into prompts.
- `getActiveMessages(id)`: messages in the **active view**, used when constructing model context per session policy.

With `EventFilter`, you can restrict event types, message types, counts/windows, synthetic flags, and active/full views as needed. Never confuse "hidden from prompt" with "deleted."

## 10. SessionRepository Is Not a Drop-In List-Replacement Store

`SessionRepository`'s contract:

```text
save(Session) / saveIfAbsent(Session)
findById(sessionId)
findByMetadata(name, value)

appendEvent(SessionEvent)
appendEvents(sessionId, events, expectedVersion)
findEvents(sessionId, EventFilter)
getEventVersion(sessionId)

delete(sessionId)
deleteExpiredSessions(before)
```

In a Session repository, the event log is **append-only** over the session's lifetime. `appendEvent` supports idempotency by event ID within a session; `appendEvents` uses `expectedVersion` for **conditional batch appends**.

By contrast, legacy `ChatMemoryRepository.saveAll(conversationId, messages)` **replaces the entire existing list**. Although both "store history," they differ drastically in consistency, replay, and conflict handling.

### Why Not Just Write a `ChatMemoryRepository` Adapter for Session?

An adapter can help temporarily during transition, provided you account for:

- Legacy lists lack corresponding event IDs, metadata, and timestamps.
- Replace-style `saveAll` has no natural 1:1 mapping onto an append-only log.
- Legacy window trimming does not imply deleting source events.
- System message updates and tool-call parts must preserve roles and metadata.
- Multiple writers can cause duplicates if `appendMessage` fires on every `saveAll`.

Never claim an interface adapter alone achieves semantic compatibility.

## 11. SessionRepository and Optimistic Concurrency

The repository supports:

```java
long observedVersion = sessionService.getEventVersion(sessionId);

// After reading snapshot/analyzing events and building a new batch:
boolean appended = sessionService.appendEvents(
        sessionId, pendingEvents, observedVersion);

if (!appended) {
    // Another writer updated the session: reload version/log,
    // rebuild the batch with fresh context; do not retry blindly.
}
```

`pendingEvents` is a valid `SessionEvent` list constructed by the app; this illustrates the transaction boundary rather than concrete event construction.

### Guarantees Provided

- If the current version no longer equals `observedVersion`, the batch is **not appended**.
- If versions match, the batch is appended in order atomically by the repository.
- Compaction steps leverage this mechanism.
- `appendEvent` supports idempotency via caller-controlled event IDs on retries.

### What You Must NOT Assume Automatically

- Only one request is active per conversation.
- `ChatModel` is called at most once despite timeouts.
- Tool side effects are exactly-once.
- A user turn is appended as one single transaction even if the model fails to reply.
- Multiple external services share a single distributed transaction.

**Log versioning does not replace per-conversation orchestration.** Session Advisors docs still recommend **one active ChatClient call at a time per session**, especially with tool loops and human-confirmation pauses.

## 12. Legacy Configuration Pattern — For Identification Before Changing

ChatMemory API example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;

final class LegacyMemorySetup {

    static ChatClient create(ChatModel chatModel) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();

        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Calling with a conversation ID:

```java
String answer = legacyClient.prompt()
        .user("I chose PostgreSQL, please remember that.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedConversationId))
        .call()
        .content();
```

`legacyClient` and `authorizedConversationId` are application-supplied, with ID ownership verified. `InMemoryChatMemoryRepository` fits demos/tests, **never proof of survival across restarts**.

This code is **for comparison**, not the recommendation for new Spring AI 2.1 projects where Session Memory is suitable.

## 13. Session Memory Setup — Core + Advisors in RAM

Spring AI **2.1.0** example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

final class SessionMemorySetup {

    static ChatClient create(ChatModel chatModel) {
        SessionService sessions = DefaultSessionService.builder()
                .sessionRepository(
                        InMemorySessionRepository.builder().build())
                .build();

        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        SessionAdvisors.builder(sessions).build())
                .build();
    }
}
```

Calling:

```java
String answer = sessionClient.prompt()
        .user("I chose PostgreSQL, please remember that.")
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`SessionAdvisors.session(id)` passes the session ID properly into context. A nonexistent session is created **on first use** by the integration. You do not need to call `sessionService.findOrCreate` manually before every `ChatClient` call when using the standard Advisors; pre-create explicitly only when business logic requires upfront metadata or TTL.

### What Is NOT Automatically Included in This Example

- Persistence across restarts.
- Authorization checks for the session ID.
- Context window trimming tuned to product policy.
- Migration of legacy messages.
- Cleanup of expired data when TTL elapses.
- Vector Store semantic memory.

## 14. You Can Keep the Old Context Key, Yet Must Change Storage

Spring AI 2.1 preserves **key value compatibility**:

```java
ChatMemory.CONVERSATION_ID
MemoryAdvisor.CONVERSATION_ID
SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY
```

All three constants resolve to the same context key `"chat_memory_conversation_id"` in Session Advisors documentation.

Thus a legacy request using:

```java
.advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID,
        authorizedConversationId))
```

is recognized by Session Advisors via that shared key when components are on compatible versions. Still, for new code, use `SessionAdvisors.session(id)` or `MemoryAdvisor.CONVERSATION_ID` to avoid depending on deprecated APIs.

**Do not confuse key compatibility with data compatibility:** swapping Advisors does not make `JdbcSessionRepository` read old `JdbcChatMemoryRepository` tables. Official docs explicitly confirm the two systems **do not share tables**.

## 15. No Shared Default Session ID Across Users

Session Advisors documentation requires a session ID on every request. When missing, `SessionMemoryAdvisor` throws `IllegalStateException`; this is a safety improvement because a shared default ID can mix conversations across users.

```java
String answer = chatClient.prompt()
        .user("What did I choose?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`sessionId` must be validated or issued by the server from a trusted source.

### Never Use One Shared ID

```java
// ANTI-PATTERN when shared across multiple users:
.advisors(SessionAdvisors.session("default"))
```

If multiple users write to the same ID, all messages and tool events mix together. Even with long UUIDs, **possessing an ID never grants read permission**.

### Tenant ID and Metadata

When attaching ownership, `Session` metadata can store `SessionAttributes.PRINCIPAL_NAME`. Storing metadata accurately helps list sessions by principal, yet **every read/write/delete operation must still check ownership at the service/API layer**.

## 16. Window Comparison: maxMessages Is Not EventFilter.lastN

Legacy:

```java
MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(20)
        .build();
```

Session Memory:

```java
SessionMemoryAdvisor.builder(sessionService)
        .eventFilter(EventFilter.lastN(20))
        .build();
```

These two setups are **not strictly equivalent**:

| Criterion | Legacy `maxMessages(20)` | Session `EventFilter.lastN(20)` |
| --- | --- | --- |
| Unit constrained | `Message` entries kept in memory | `SessionEvent` entries matching filter |
| When applied | On add, trimming the memory list | On **read**, constructing the prompt view |
| Older records | May no longer exist in repository | Remain preserved in the event log |
| Tool events | Depends on Advisor placement and backend | Can include full tool rounds with IDs/metadata |
| Turn boundaries | Follows implementation/version policy | Window expands backward to turn start |
| Token guarantee | None; counts messages | None; counts events |
| Record cap guarantee | Can truncate stored list | Never deletes records merely via read filter |

For example, `EventFilter.lastN(20)` can return more than 20 events when expanding back to the start of a tool-heavy turn. Never write tests asserting `size <= 20` while ignoring turn-boundary contracts.

## 17. Compaction: Keeps the Log, Shrinks the Active View

A major distinction in Session Memory is **auditable compaction**:

```text
Before:
  log:  U1 A1 U2 A2 U3 A3 U4 A4
  view: U1 A1 U2 A2 U3 A3 U4 A4

After compaction keeping two turns:
  log:  U1 A1 U2 A2 U3 A3 U4 A4 COMPACTION(boundary)
  view: U3 A3 U4 A4
```

The `COMPACTION` event holds a boundary marking which events belong to the active view. With summarization, synthetic summary events may also be appended to represent covered turns.

**Unlike `MessageWindowChatMemory`, compaction does not delete source events.** To delete a session permanently, call `SessionService.delete` and execute external deletion workflows for Vector Stores, caches, or backups.

### When to Use a Read Filter Instead of Compaction?

- `EventFilter.lastN`: applies a per-request read window without altering the persistent active view.
- `SessionService.compact`: writes a durable boundary so **all subsequent active-view reads** use the compacted scope.
- Request-level `EventFilter`: can narrow the view further for one specific call.
- Summary compaction: costs an extra model call/tokens while keeping summarized facts in the prompt.

Do not enable a summarizer using production API keys/billing when tests only check add/get. Evaluate context strategies for both accuracy and data-exposure risk.

## 18. Configuring SessionAdvisors with Turn-Based Compaction

Example modeled on Spring AI 2.1 APIs:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.ai.session.compaction.TurnCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService)
                        .compaction(
                                new TurnCountTrigger(20),
                                WindowCompactionStrategy.builder()
                                        .lastTurns(10)
                                        .build())
                        .build()
        )
        .build();
```

`chatModel` and `sessionService` are preconfigured dependencies. This configures a trigger when the active view exceeds the **turn threshold** and retains the most recent 10 turns (within policy bounds).

### Why Configure Trigger and Strategy Together?

`SessionTurnAdvisor` requires both a trigger and a strategy when compaction is enabled. Setting only one can fail `build()`. In the standard setup, `SessionAdvisors` wires the Advisor pair; do not wrap an extra `MessageWindowChatMemory` outside it to trim a second time.

### Async Compaction

`asyncCompaction(true)` can run compaction after returning the response, cutting user latency while introducing a short window before the active view updates. Docs describe per-Advisor single-session compaction using optimistic versioning; **this is not a global distributed lock across all ChatClient calls on the session**.

## 19. How Do SessionTurnAdvisor and SessionMemoryAdvisor Differ?

This is the most critical comparison.

`SessionTurnAdvisor` sits **outside `ToolCallingAdvisor`** and observes an entire `ChatClient` call. It:

- Finds or creates the session before the turn runs.
- Wraps the entire tool-calling loop.
- Finalizes tool loops that terminate without a subsequent model round, such as `returnDirect`.
- Handles dangling tool calls from earlier turns lacking recorded results per policy.
- Triggers compaction after the turn completes.

`SessionMemoryAdvisor` sits **inside `ToolCallingAdvisor`**, running on every **model round**. It:

- Loads the active view and assembles prompts aligned with the ongoing turn.
- Appends the request's user message or tool results into the event log.
- Appends the model's assistant reply, including tool-call-bearing messages per policy.
- Applies `MessageFilter` on write and `EventFilter` on read.
- Guards validity of tool call/result pairs in prompts.

| Question | SessionTurnAdvisor | SessionMemoryAdvisor |
| --- | --- | --- |
| When does it run? | Once per `ChatClient` call | On every model invocation in the loop |
| Loads history for model? | Not its primary role | Yes |
| Saves normal UserMessage/assistant? | Not directly like the memory Advisor | Yes |
| Manages compaction? | Yes | No |
| Handles `returnDirect` without final model round? | Yes | Alone, can miss it |
| Sufficient history if used alone? | No | Has history, lacks compaction and edge cases |
| Recommended usage | Paired with memory Advisor | Paired with turn Advisor via `SessionAdvisors` |

**Never treat `SessionTurnAdvisor` as a "second ChatMemoryAdvisor" and pick only one.** They occupy two distinct layers of responsibility.

## 20. Why Does Advisor Order Differ from the Legacy Model?

Spring AI 2.1 defines default orders:

| Advisor | Order | Position |
| --- | --- | --- |
| `SessionTurnAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 200` | Outside the tool loop |
| `ToolCallingAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 300` | The loop itself |
| `SessionMemoryAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 1000` | Inside, per model round |

**Lower** values execute earlier on the request path, unwinding in reverse order on the response path.

```mermaid
sequenceDiagram
    participant C as ChatClient
    participant T as SessionTurnAdvisor
    participant L as ToolCallingAdvisor
    participant M as SessionMemoryAdvisor
    participant S as SessionService
    participant A as ChatModel
    participant Tool as Tool Handler
    C->>T: User turn
    T->>S: findOrCreate(session)
    T->>L: Start tool loop
    L->>M: Model round 1
    M->>S: Read view, append user
    M->>A: Prompt + history
    A-->>M: Assistant(toolCall)
    M->>S: Append assistant tool call
    M-->>L: Tool request
    L->>Tool: Execute tool
    Tool-->>L: Tool result
    L->>M: Model round 2
    M->>S: Append tool result, read view
    M->>A: Prompt with tool result
    A-->>M: Assistant final
    M->>S: Append final answer
    M-->>L: Response
    L-->>T: End tool loop
    T->>S: Compact if triggered
    T-->>C: Final response
```

This diagram illustrates the happy path, not every failure, pause, or `returnDirect` case. **Never assign the same order to two custom Advisors and rely on registration order**; always verify effective ordering for custom Advisors in your target version.

## 21. Tool Calling: Session Retains Far More Intermediate Context

Legacy `MessageChatMemoryAdvisor` at its default order typically sits **outside the tool loop**. It saves the user question and final assistant answer without seeing intermediate messages:

```text
Legacy memory:
  User("Find schedule")
  Assistant("Found tomorrow's schedule")
```

Session Memory runs `SessionMemoryAdvisor` inside the loop, so the log records:

```text
Session events:
  User("Find schedule")
  Assistant(toolCall: calendar.search)
  ToolResponse(calendar.search: ...)
  Assistant("Found tomorrow's schedule")
```

This aids auditing, replay, and understanding tool rounds, while also introducing trade-offs:

- Higher storage and serialization overhead.
- Tool results persisted in logs may contain private data.
- Missing counterpart messages can cause providers to reject prompts.
- Summaries/context windows must preserve turn integrity and tool call/result links.
- When tools cause side effects, replaying events must never be mistaken for re-executing tools.

**Testing note:** do not compare raw message counts between legacy and session as if they shared the same storage contract. Compare business outcomes and validity of prompt/tool sequences.

## 22. How Session Memory Protects Tool-Call History Integrity

Spring AI 2.1 Session Memory documentation details four safeguards:

1. Read windows expand to the **start of the turn** so a tool sequence is never sliced in half.
2. Read-path guards strip out tool-call messages missing direct tool results as well as orphaned tool results.
3. Write paths always retain required tool calls and tool results even when a custom `MessageFilter` rejects certain normal messages.
4. `SessionTurnAdvisor` can insert descriptive placeholder results when an older turn's tool call was interrupted, preventing the next model call from seeing an unanswered tool call.

These safeguards give Session Memory stronger tool-loop tracking than legacy defaults. **They do not replace business idempotency:** a tool may have executed a real side effect even if a crash/network timeout prevented saving its result.

If concurrent requests hit the same session simultaneously, a second request may misinterpret an in-flight tool call as "abandoned" and inject a placeholder result before the real tool finishes. Therefore **serialize requests per session** whenever ongoing conversations require strict tool-call validity.

## 23. MessageFilter and EventFilter: Same Word "Filter," Opposite Directions

`EventFilter` runs when **reading** stored events:

```java
SessionMemoryAdvisor.builder(sessionService)
        .eventFilter(EventFilter.lastN(50))
        .build();
```

`MessageFilter` runs when **writing** messages to the log:

```java
SessionMemoryAdvisor.builder(sessionService)
        .messageFilter(MessageFilter.skipEmptyMessages())
        .build();
```

| Aspect | EventFilter | MessageFilter |
| --- | --- | --- |
| Timing | Reading history for prompts/APIs | Before persisting a message |
| Target | Existing `SessionEvent` records | Outgoing/incoming `Message` being written |
| Exclusion effect | Data remains in log, omitted from queried view | Filtered message is never written to the log |
| Used for | `lastN`, types, active view, synthetic flags | `skipEmpty`, message-level write policies |
| Caution | Filtering tool results can orphan tool calls in views | Over-filtering can silently drop history |

### Policy-Aware Write Filtering Example

```java
SessionMemoryAdvisor memory = SessionMemoryAdvisor
        .builder(sessionService)
        .messageFilter(
                MessageFilter.skipEmptyMessages())
        .build();
```

This default behavior is useful: a completely blank assistant message (no text, tool calls, or media) should generally not be replayed into prompts because some providers reject it. If replacing `MessageFilter` with custom logic, **compose** with `skipEmptyMessages()` to keep that protection.

**Never mistake `MessageFilter` for organizational sensitive-data governance:** a simple text filter does not satisfy full retention and privacy requirements.

## 24. New Context Keys Beyond Session ID

Spring AI 2.1 documents these context keys:

| Constant | Meaning |
| --- | --- |
| `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY` | Active session ID; shares value with conversation ID key |
| `SESSION_METADATA_CONTEXT_KEY` | Metadata applied when creating a session on first call |
| `EVENT_FILTER_CONTEXT_KEY` | Per-request `EventFilter` override |
| `REQUEST_EVENT_ID_CONTEXT_KEY` | Event ID of the saved user/tool request when available |
| `RESPONSE_EVENT_IDS_CONTEXT_KEY` | Assistant event IDs populated in response context |

Example call with a per-request read filter:

```java
String answer = chatClient.prompt()
        .user("Summarize context briefly.")
        .advisors(a -> a
                .param(
                        SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY,
                        authorizedSessionId)
                .param(
                        SessionMemoryAdvisor.EVENT_FILTER_CONTEXT_KEY,
                        EventFilter.lastN(5)))
        .call()
        .content();
```

**Note:** context keys do not enforce permissions on their own. Once a session already exists, new metadata passed on a request will not arbitrarily overwrite original ownership. Also, during streaming, intermediate chunks do not carry `RESPONSE_EVENT_IDS_CONTEXT_KEY`; inspect the aggregated/final response or repository per contract.

## 25. Intentionally Pre-Creating Sessions: Metadata and TTL

In a service that needs strict control over session metadata upon creation:

```java
import java.time.Duration;
import java.util.Map;

import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.Session;
import org.springframework.ai.session.SessionAttributes;
import org.springframework.ai.session.SessionService;

Session session = sessionService.findOrCreate(
        CreateSessionRequest.builder()
                .id(authorizedSessionId)
                .timeToLive(Duration.ofDays(7))
                .metadata(Map.of(
                        SessionAttributes.PRINCIPAL_NAME,
                        authenticatedPrincipalName,
                        "tenantId", authenticatedTenantId))
                .build());
```

`authenticatedPrincipalName`, `authenticatedTenantId`, and `authorizedSessionId` must come from authenticated server layers. Never trust user-supplied owner metadata to grant read access to another user's session.

### Things to Know

- `create` and `findOrCreate` differ: one requires a brand-new session, the other accepts an existing one.
- Existing session metadata is not automatically overwritten by `findOrCreate` on subsequent calls.
- `DefaultSessionService`'s default TTL in 2.1 docs is 60 days if unset; never assume that default fits every organization.
- `expiresAt` does not delete data immediately on every backend; `deleteExpiredSessions(Instant)` needs scheduled operational execution.
- Never place secrets/tokens inside metadata because metadata may appear in DBs, logs, or indexes.

## 26. appendMessage Requires the Session to Exist

When calling `SessionService` directly:

```java
sessionService.findOrCreate(
        CreateSessionRequest.builder()
                .id(sessionId)
                .build());

sessionService.appendMessage(
        sessionId,
        new UserMessage("I chose PostgreSQL."));

List<Message> active =
        sessionService.getActiveMessages(sessionId);
```

This differs from legacy `chatMemory.add(id, message)`: `SessionService.appendMessage` writes a **new event** to an existing session without computing a "window trim" or replacing a repository list.

### Single Owner per Message

When `ChatClient` already uses `SessionAdvisors`, never call `appendMessage(sessionId, user)` manually before calling `chatClient.prompt().user(user)` and letting the Advisor write the same user message again. That causes **double writes**.

When external event writes are genuinely required outside `ChatClient` (e.g. app-orchestrated workflows), define clear boundaries showing which events are written externally vs. by Advisors, backed by ID-based deduplication.

## 27. Reading Full History vs. Active History: Concrete Example

Suppose a session contains:

```text
Log:
  U1 A1 U2 A2 U3 A3 [COMPACTION keeping turn 3]

Active view:
  U3 A3
```

Then:

```java
List<Message> view = sessionService.getActiveMessages(sessionId);
List<Message> allMessages = sessionService.getMessages(sessionId);
List<SessionEvent> fullEvents = sessionService.getEvents(sessionId);
```

- `view` builds prompts from the active view.
- `allMessages` reflects all messages in the log, including covered ones and any synthetic summary.
- `fullEvents` includes non-message events such as compaction boundaries.

**Never feed `allMessages` directly into prompts by default:** after compaction, doing so sends both old turns and summaries together, blowing token budgets and breaking view semantics.

### EventFilter.lastN Is a Read Operation, Not Log Truncation

```java
List<SessionEvent> latest =
        sessionService.getEvents(sessionId, EventFilter.lastN(10));
```

A windowed read does not delete the other ten thousand events; deleting data requires invoking the deletion API with dedicated policies and authorization.

## 28. Session Recall Is Keyword Search, Not Vector Store Search

Spring AI 2.1 provides `SessionService.searchEvents(id, EventQuery)`:

```java
List<SessionEvent> found =
        sessionService.searchEvents(
                sessionId,
                EventQuery.keyword("PostgreSQL"));
```

This is a **keyword search over the log** within a single session, not automatic embedding or ANN vector search. It can surface older messages covered by compaction.

Contrast with:

```java
vectorStore.similaritySearch(
        SearchRequest.builder()
                .query("chosen database")
                .topK(5)
                .build());
```

The latter performs semantic similarity search over embeddings/vector DBs, requiring separate tenant/conversation filters and authorization.

### Three Levels of "Memory"

1. **Active view:** directly visible to the model in the recent prompt.
2. **Session recall:** searches older messages in the log via keyword or recall tool, bringing facts back on demand.
3. **Vector semantic memory:** retrieves derived memories/knowledge by embedding proximity, with separate cost and access controls.

Never treat `SessionService` as a vector database or delete `VectorStoreChatMemoryAdvisor` simply because you adopted Session Memory. They serve complementary needs.

## 29. SessionRecallTools and the Risk of Exposing IDs in ToolContext

Session Memory offers `SessionRecallTools`, enabling the model to search messages hidden from the active view via `conversation_search`.

Key distinction: **Advisor context** and **tool context** are not automatically identical.

With `SessionAdvisors.session(sessionId)`, Session Advisors know the ID. Tools, however, expect the ID in tool context; otherwise they cannot know which session to query. Docs describe two options:

- Pass the ID into tool context per call.
- Enable `sessionIdInToolContext(true)` on `SessionAdvisors`/`SessionTurnAdvisor`.

### Privacy Warning

Enabling `sessionIdInToolContext(true)` exposes the session ID to **every tool in the turn**, including MCP tools that forward tool-context metadata. Because this widens exposure, it is **disabled by default**.

In multi-tenant applications, treat session IDs as potentially sensitive metadata and avoid leaking them to arbitrary tools indiscriminately. Tools must still verify principal/tenant permissions independently rather than treating a session ID as proof of ownership.

## 30. Session Memory and Tool-Call Confirmation / Pause

Complex workflows may pause for user confirmation before running a tool call. Session logs capture tool-call events and resume/decision events.

If an earlier turn ended with an open tool call and a new turn starts, `SessionTurnAdvisor` can record a synthetic result stating **no result was recorded**, preventing an orphaned tool call in the next prompt. This **does not prove the tool never ran**: side effects may have occurred before a crash prevented saving the result.

### Migration Implications

- Never infer new event counts from legacy message counts.
- Never migrate only final assistant text while discarding tool-call links if your app requires tool-session replay.
- Test behavior when `returnDirect` or tool-call limits end the loop.
- Serialize requests per session while tools run or await confirmation.
- Side-effecting tools (scheduling, emailing) require idempotency inside the tool service.

`SessionService` is not a distributed transaction coordinator for external side effects.

## 31. Streaming: Never Infer Persistence from UI Rendering

Both `SessionMemoryAdvisor` and `SessionTurnAdvisor` support `.stream()`; 2.1 docs describe session reads/writes executing on an appropriate `Scheduler` rather than blocking the model streaming thread.

Still:

```text
Model emits:
  chunk 1, 2, 3

Browser displays:
  full text

Client disconnects/cancels before final callback:
  SessionService may not have appended the final assistant yet
```

**Test separately:** `onComplete`, `onError`, downstream `cancel`, storage write failure, stream/tool-response aggregation, and post-commit readback.

`RESPONSE_EVENT_IDS_CONTEXT_KEY` is not attached to **each individual streamed chunk**, so never inspect chunk headers assuming every delta already has a persisted event ID.

### Never Subscribe a Second Time Manually

A cold `Flux` can invoke the model twice if a controller calls `subscribe()` to log while also returning the `Flux` for WebFlux to subscribe. That creates two parallel memory turns even when the source looks like "one `ChatClient` call."

Instead, use Reactor hooks like `doOnNext`/`doFinally` on the single returned publisher without creating a second subscription.

## 32. Legacy Data Does Not Auto-Migrate into Session Tables

This is a mandatory migration constraint.

Legacy JDBC typically stores rows in:

```text
SPRING_AI_CHAT_MEMORY
  conversation_id
  content / type / timestamp ... (schema-dependent)
```

Session JDBC uses separate tables:

```text
AI_SESSION
  session metadata, expiry, event_version

AI_SESSION_INDEX
  indexed session metadata

AI_SESSION_EVENT
  ordered SessionEvent log
```

Adding `spring-ai-starter-model-session-jdbc` and swapping Advisors does not execute a **copy/transformation** from legacy tables into session event logs.

### Data Migration Plan

1. Inventory all legacy conversation IDs and owners/tenants.
2. Check whether full transcripts exist or only truncated `MessageWindowChatMemory` rows.
3. Identify supported message types (User/Assistant/System/Tool).
4. Choose session ID namespaces and owner metadata.
5. Convert surviving messages into `SessionEvent` records with stable IDs and preserved chronology.
6. Decide whether to preserve historical timestamps/source event IDs within API support.
7. Mark cutover versions/checkpoints to prevent duplicate imports.
8. Read back new sessions and verify roles, text, order, and tool links.
9. Confirm legacy systems stopped writing before handing ownership to Session Advisors.
10. Maintain a rollback plan that protects new post-cutover events.

**Messages evicted long ago by a legacy window cannot be recovered without a separate transcript or backup.** Session Memory cannot reconstruct data that no longer exists.

## 33. Never Migrate an Entire System in One Blind Leap

```mermaid
flowchart TD
    P[Preflight: BOM, backend, schema, policy] --> I[Inventory legacy IDs + ownership]
    I --> B[Backfill session events in new store]
    B --> V[Verify order, roles, data scope]
    V --> G{Coverage passes?}
    G -->|Not yet| R[Fix importer or document missing gaps]
    R --> B
    G -->|Passes| C[Fence legacy writes / establish cutover]
    C --> N[Switch ChatClient to SessionAdvisors]
    N --> T[Canary tests + monitoring]
    T --> D{Pass?}
    D -->|No| X[Rollback accounting for new events]
    D -->|Yes| S[Verify retention, backup, decommission legacy]
```

### Four Parallel Planning Tracks

- **Schema & storage:** pick a supported `SessionRepository`, create tables/indexes.
- **Prompt behavior:** compare model-facing history before vs. after.
- **Tools & streaming:** test loops, cancellations, and response persistence.
- **Governance:** privacy, session TTLs, deletion/backups, and transient data.

Do not run both Memory Advisor suites on **the exact same request** "just to be safe": both will inject history and double-write U/A. You can run controlled canaries across isolated clients/stores provided ownership and read permissions are unambiguous.

## 34. Beware of Naive Dual-Writing During Migration

A dangerous pattern:

```java
ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                SessionAdvisors.builder(sessionService).build()
        )
        .build();
```

This is strictly an **architectural anti-pattern**, not runnable best-practice code; `defaultAdvisors` overloads vary across versions and may not even accept this mix the same way. The deeper flaw is **two systems actively loading and writing history simultaneously**.

Consequences:

- Prompts contain duplicated history.
- A single user request is written twice across stores or duplicated in logs.
- One store persists assistant replies while the other fails.
- Tool messages diverge due to differing loop positions.
- Rollbacks struggle to tell which store holds ground truth.

### If Shadow Migration Is Mandatory

Design an **out-of-band copier / shadow reader** with explicit ID and turn-ownership checks, rather than stacking two memory Advisors as peer writers in one chain. Enterprise dual-write requires idempotency, transactional outboxes, side-effect checks, and full reconciliation — far beyond default configuration.

## 35. Session JDBC Store: Supported Backends and Limits

Per Spring AI **2.1.0** documentation:

- `spring-ai-session-jdbc` supports **PostgreSQL, MySQL, MariaDB, Microsoft SQL Server, and H2**.
- `spring-ai-starter-model-session-jdbc` provides the JDBC starter and auto-configuration.
- `spring-ai-session` contains core services/repositories.
- `spring-ai-session-advisor` provides `ChatClient` integration.
- Session repositories for Cassandra, Neo4j, MongoDB, Redis, and other dialects are **planned**, not automatically available in 2.1.0 itself.

A legacy app running MongoDB/Redis may **lack a 1:1 session repository replacement** in 2.1.0. Three realistic options exist:

1. Stay on legacy APIs while supported and schedule migration.
2. Implement a contract-compliant `SessionRepository` over your current backend.
3. Migrate to a supported session backend (such as JDBC) with data migration and thorough testing.

Never pick a solution solely because a class ends in `Repository`. Inspect schemas, transactions, message/tool serialization, SLAs, and backup tooling.

## 36. Declaring the JDBC Starter Properly

Maven (project must import Spring AI BOM and configure a `DataSource`):

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

**Development-environment** setting to auto-initialize schemas:

```properties
spring.ai.session.repository.jdbc.initialize-schema=always
```

**Never enable `always` blindly in production** when Flyway/Liquibase or controlled DB migrations govern schema changes. Spring AI provides dialect schema scripts that you can incorporate into your controlled migration pipeline.

### Manual Configuration Without the Starter

```java
import org.springframework.ai.session.SessionRepository;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.jdbc.JdbcSessionRepository;

SessionRepository repo = JdbcSessionRepository.builder()
        .dataSource(dataSource)
        .build();

SessionService sessionService = DefaultSessionService.builder()
        .sessionRepository(repo)
        .build();
```

`dataSource` is an already-configured JDBC dependency. If an auto-configured bean exists, do not accidentally instantiate a second `SessionService` backed by a different repository; `ChatClient` could write to bean A while diagnostics read bean B.

## 37. An Expired Session Is Not Immediately Purged Data

Sessions carry `expiresAt`, yet you must not assume TTL means instant physical deletion.

```java
int deletedCount = sessionService.deleteExpiredSessions(
        java.time.Instant.now());
```

Spring AI 2.1 docs state explicitly that cleanup is **not invoked automatically on a background schedule by the method itself**, so deployments need a scheduler or maintenance job.

### Failure Scenario

```text
Session expiresAt=2026-12-01T00:00:00Z
Server date=2026-12-02
JDBC still holds AI_SESSION_EVENT rows
No cleanup job has run.
```

Admins may assume TTL already purged every row. Expiration is only a condition; physical deletion is a separate operational task. Monitor oldest-expired session age, last cleanup timestamp, cleanup errors, and backup retention.

**Deleting a session does not delete memories written to a Vector Store**, nor does it scrub logs, caches, provider data, or backups; maintain data-lineage-aware deletion workflows.

## 38. Session Memory and Multi-Tenant Security

Every request needs a server-approved session ID. At the API layer:

```text
HTTP request
  -> Authenticate principal
  -> Resolve tenant
  -> Verify session owner / permission
  -> Build authorized sessionId
  -> SessionAdvisors.session(sessionId)
  -> ChatClient.call/stream
```

**Setting `SessionAttributes.PRINCIPAL_NAME` metadata alone creates no security boundary.** The repository provides metadata queries so apps can list sessions; the service must still enforce authorization on every access.

### Security Cases to Test

- User A cannot read B's session even if A knows the ID.
- User A cannot delete or append to B's session.
- Tenant A and tenant B never share raw IDs causing collisions.
- Requests missing an ID fail closed.
- Tool context does not leak session IDs to unintended MCP tools.
- Event search reads only authenticated, authorized sessions.
- Debug logs never dump full prompts or session events.
- Deletion cleanup never leaks user data.

If `ChatClient` sits behind a proxy or gateway, never trust unverified user-ID headers for authorization.

## 39. Concurrency: Append-Only Does Not Automatically Guarantee Turn Order

Compared to `findByConversationId` → `saveAll`, append-only version checks reduce lost updates when writers follow the contract.

Still, consider:

```text
T0: U1 starts tool call, awaiting confirmation
T1: U2 sent to same session before U1 finishes
T2: SessionTurnAdvisor sees legacy tool call without a result
T3: U1's real tool returns
```

U2 can insert a "no result recorded" event for a tool call that was actually still running; U1's delayed result becomes duplicate or invalid. Log versioning prevents certain races, **yet cannot tell which turn is still in flight**.

Session Advisors documentation explicitly recommends **at most one active call per session** to guarantee tool-call integrity.

### How to Enforce It

- Per-`sessionId` sequential queues or distributed locks/leases across replicas.
- Idempotency keys on every user turn.
- Version-checked state transitions during orchestration.
- Never rely solely on JVM-local `synchronized` when running multiple replicas.
- Clear timeout/cancellation semantics for streams and paused turns.
- Test two concurrent requests whose completion times invert.

## 40. Consistency When the Model or Repository Fails

In `SessionMemoryAdvisor`, user requests / tool results may be appended **before** the model responds; assistant outputs append after a valid response arrives. These remain **two separate write points**.

Consequently:

| Failure | Observable Outcome |
| --- | --- |
| Session create/find fails | Cannot load history or start the flow |
| Request append fails | Model may never be invoked by the chain |
| Model times out after user append | Log contains U without a final assistant |
| Model succeeds, assistant append fails | User/caller sees model failed to save reply event |
| Stream cancelled before final callback | UI shows deltas, yet assistant event may be missing |
| Tool side effect succeeds, final model fails | External world changed; log may lack final reply |
| Async compaction fails | User call succeeds; compacted view lags behind |
| HTTP response fails after session append | Log is complete even though browser missed reply |

Session Memory improves event integrity, yet does not conjure a distributed ACID transaction spanning `ChatModel`, tools, repositories, and browsers.

### Never Assume Every Timeout Means Definitely Failed

If the DB or provider times out after committing/completing, true state is unknown. Apps needing exactly-once effects require request/turn ledgers, event IDs, reconciliation, and dedicated retry policies.

## 41. Compatibility Test Matrix for Migration

| Case | Setup | Expected Verification |
| --- | --- | --- |
| C1 | Legacy message list U1/A1 | Reads accurately in legacy |
| C2 | Session event log U1/A1 | Reads accurately via `getActiveMessages` |
| C3 | Upgraded client before table migration | Never falsely expect legacy history in sessions |
| C4 | Backfilled data into `SessionRepository` | Roles, order, owner, and text match |
| C5 | New session lacking owner metadata | App API denies reads when ownership is unclear |
| C6 | Two users pass same raw session ID | Zero data mixing |
| C7 | `ChatClient` omits session ID | Advisor throws per 2.1 contract |
| C8 | `EventFilter.lastN(2)` | Windows by **turn**, never splits tool pairs |
| C9 | Compaction keeping 2 turns | View shrinks; full log retains older events |
| C10 | `SessionService.delete(id)` | Session/events gone from active store |
| C11 | Expired session | Cleanup job purges per policy |
| C12 | `SessionMemoryAdvisor` alone | Has history; lacks compaction and `returnDirect` handling |
| C13 | `SessionTurnAdvisor` alone | Lacks full memory history |
| C14 | Combined `SessionAdvisors` | Tool rounds and compaction work cleanly |
| C15 | Tool call + tool response | No orphaned tool calls in prompt |
| C16 | `returnDirect` tool | Result saved per `SessionTurnAdvisor` contract |
| C17 | Missing tool result | Read guard handles per policy |
| C18 | Stream complete | Valid assistant event and readback |
| C19 | Stream cancel/error | No bogus complete assistant written |
| C20 | Concurrent turns on same ID | Serialization / expected-version behavior holds |
| C21 | Vector semantic memory present | Do not conflate session search with vector retrieval |
| C22 | Session deleted, vectors remain | Separate deletion workflow catches and cleans vectors |
| C23 | Missing/blank assistant | `MessageFilter` applies policy |
| C24 | Custom `EventFilter` | Never deletes log records |
| C25 | JDBC session DB restart | Data survives; in-memory does not |
| C26 | Backup restore from pre-cutover | Replay deletion events/ledger before serving |
| C27 | SNAPSHOT / patch upgrade | APIs/build/tests match exact resolved BOM |

For session tests, use `InMemorySessionRepository` for fast unit tests; add `JdbcSessionRepository` / real backends for contract tests covering persistence, versioning, and concurrency.

## 42. Example Model-Free In-Memory SessionService Test

A simple JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;

class SessionServiceBasicsTest {

    @Test
    void appendReadAndDelete() {
        SessionService service = DefaultSessionService.builder()
                .sessionRepository(
                        InMemorySessionRepository.builder().build())
                .build();

        String id = "test-session-42";

        service.findOrCreate(
                CreateSessionRequest.builder().id(id).build());

        service.appendMessage(id, new UserMessage("Hello"));
        assertEquals(1, service.getActiveMessages(id).size());
        assertEquals(1, service.getMessages(id).size());

        service.delete(id);

        assertNull(service.findById(id));
        assertTrue(service.getEvents(id).isEmpty());
    }
}
```

This test verifies **basic `SessionService` APIs**, without testing model/Advisor streaming, tool loops, JDBC, or cross-provider atomicity.

### Avoiding Flaky Tests

- Instantiate a fresh repository per test; avoid static shared state.
- Assign distinct session IDs per fixture.
- Use a deterministic fake `ChatModel` when testing Advisors.
- Never assert auto-generated timestamps to millisecond/nanosecond equality without fixing a clock.
- When testing async compaction, poll view/trigger state with bounded waits instead of arbitrary `Thread.sleep`.
- For JDBC, use scoped test DBs/containers with clean teardown.

## 43. Integration Testing SessionAdvisors with ChatClient

Goal: prove both Advisors are wired properly and storage records turns.

```text
Arrange:
  SessionService over InMemorySessionRepository
  Fake ChatModel returns "A1", then "A2"
  ChatClient.defaultAdvisors(SessionAdvisors.builder(service).build())
  sessionId = "test-advisors"

Act:
  call1: User("U1") -> model A1
  call2: User("U2") -> model A2

Assert:
  getActiveMessages(sessionId):
    U1, A1, U2, A2 (per policy/filter)
  SessionEvents have stable event IDs.
  No duplicated messages in turn-2 prompt.
  Other sessions remain unaffected.
```

### Testing the Tool Loop

Using a fake tool and fake model:

```text
User U1
  Model round 1 -> Assistant(toolCall)
  Tool -> ToolResponse
  Model round 2 -> Assistant("Done")
```

Assert the log holds exact roles, ordering, and tool IDs, and round 2's prompt is valid. With a `returnDirect` tool, verify `SessionTurnAdvisor` saves the result even with no extra model round.

**Unit testing `SessionMemoryAdvisor` alone** never proves compaction or full-turn cleanup works. Always test the Advisor pair together under production-like behavior.

## 44. Testing Non-Destructive Compaction

A session lab scenario:

```text
Session events:
  U1, A1, U2, A2, U3, A3, U4, A4

Trigger:
  more than 3 turns

Strategy:
  keep last 2 turns

Expected:
  getActiveMessages(id): U3, A3, U4, A4
  getEvents(id): still contains U1,A1,U2,A2 and COMPACTION event
  getMessages(id): retains messages from the full log
```

Explicit invocation example:

```java
CompactionResult result = sessionService.compact(
        sessionId,
        new TurnCountTrigger(3),
        WindowCompactionStrategy.builder()
                .lastTurns(2)
                .build());
```

`CompactionResult` reports covered/preserved counts and unchanged status. Exact expectations depend on non-synthetic turn counts, tool boundaries, and how the trigger evaluates thresholds.

**Do not simulate deleting old messages by forcing `getActiveMessages` to return empty.** That only alters the view, not data deletion policy.

## 45. VectorStoreChatMemoryAdvisor Is Not Replaced by SessionAdvisors

The two Advisors serve different goals:

- `SessionAdvisors` tracks **conversational progress** as ordered events, carrying recent history and tool rounds.
- `VectorStoreChatMemoryAdvisor` retrieves **relevant semantic memories** via embeddings/Vector Store document queries.
- Vector Stores need document lifecycles, tenant/conversation metadata filters, sensitive-data exclusion rules, re-embedding on model upgrades, and independent deletion.

You can combine **both Session Memory and semantic memory**, while avoiding:

- Injecting identical content twice into prompts.
- Running vector retrieval without tenant/user filters.
- Auto-writing semantic facts from every U/A without retention rules.
- Assuming `sessionService.delete(id)` deletes vectors.
- Letting `SessionRecallTools` and vector search both flood prompts past token budgets.

**Session keyword recall does not equal semantic retrieval.** Keep both layers distinct to optimize relevance, cost, and privacy.

## 46. Production Migration Checklist

| Item | State That Must Be Proven |
| --- | --- |
| Exact Spring AI BOM | Ships 2.1 Session APIs compatible with Spring Boot |
| Deprecated inventory | No unintended legacy dependencies remain |
| `spring-ai-session` and advisor modules | Accurate coordinates |
| Session store chosen | In-memory for tests; supported JDBC/backend for prod |
| JDBC schema | `AI_SESSION`/`INDEX`/`EVENT` deployed via controlled migration |
| Legacy data migration | Imported or explicitly documented as unavailable |
| Owner/tenant mapping | Authorization enforced before read/write/delete |
| Session ID | Mandatory; zero shared defaults |
| Session TTL/cleanup | Scheduled cleanup and retention policy active |
| Active view | `EventFilter`/window/compaction validated |
| Tool calls/results | Zero orphans; no duplicate side effects |
| Turn ordering | Per-session serialization or explicit concurrency policy |
| Stream complete/error/cancel | Persistence semantics match contract |
| Tracing/event IDs | Request/response correlation without logging PII |
| Async compaction | Failure handling and visibility rules defined |
| Vector Store | Scoped retrieval and independent deletion |
| Backups | Restores never resurrect deleted data |
| Rollback | Plan reconciles new post-cutover turns |
| CI tests | Unit `SessionService` + integration `ChatClient`/backend |
| Documentation | Users/ops understand new behavior and limits |

## 47. Verified Migration Lab

### Step 1 — Document Current State

Record in architecture notes (without altering unrelated repo files) your Spring AI BOM, `ChatMemory` implementation, repository, `maxMessages`, `ChatModel` type, tool calls, streaming flows, stored data, and conversation volume.

### Step 2 — Validate New Storage Capabilities

Use `InMemorySessionRepository` in unit tests. For production, validate `JdbcSessionRepository` or a custom adapter — never assume Mongo/Redis session stores exist out of the box in 2.1.0.

### Step 3 — Configure SessionService

Build `DefaultSessionService.builder().sessionRepository(...).build()`. Test `findOrCreate`, `appendMessage`, `getActiveMessages`, `getMessages`, and `delete` within test scope.

### Step 4 — Swap Advisors

Replace `MessageChatMemoryAdvisor` with `SessionAdvisors.builder(sessionService).build()` on a test client. Never run both Advisor groups writing history in one chain.

### Step 5 — Pass Session IDs

Use `.advisors(SessionAdvisors.session(sessionId))`. Omit the ID in a negative test to confirm fail-closed behavior. Test identical raw IDs across two tenants to verify isolation/namespacing.

### Step 6 — Test Two Simple Turns

Use a fake `ChatModel`. Assert U1, A1, U2, A2 in active view and `getEvents`. Verify turn 2's prompt includes history only once.

### Step 7 — Test Windowing

Use `EventFilter.lastN` to explore read filtering, then configure compaction with `TurnCountTrigger` + `WindowCompactionStrategy.lastTurns`. Compare active view vs. full log before and after.

### Step 8 — Test Tool Loops

Have the fake model invoke a test tool then return final text. Inspect `SessionEvent` records for tool call/result pairing rather than just checking the final assistant string.

### Step 9 — Test Streaming

Use a fake `Flux` emitting three chunks before complete/error/cancel. Check commits and event IDs; never mark partial streams as completed assistant messages when policy forbids it.

### Step 10 — Test Durable Storage

Run JDBC repository tests, restart services/beans, and confirm sessions/events persist. Test DB version concurrency and schema upgrades — never treat RAM as durability proof.

### Step 11 — Test History Migration

Backfill a legacy conversation containing U/A pairs, verify ordering/roles, and document evicted messages that cannot be recovered. Run a fresh turn after import.

### Step 12 — Test Deletion and Rollback

Delete a test session and verify active event logs are gone; check Vector Stores and caches separately. Write a rollback runbook restoring from pre-cutover backups while reapplying deletion ledgers before serving traffic.

### Step 13 — Measure Tokens and Cost

Compare prompt tokens between legacy 20 messages and Session Memory with tool rounds/`lastN`/compaction. If using a summarizer, also measure extra model costs and summary accuracy.

### Step 14 — Handover

Document all non-equivalent behaviors, how to trace via session event IDs, retention policies, and regression tests for future Spring AI upgrades.

## 48. Troubleshooting Common Issues

| Symptom | Possible Cause | Diagnostic Direction |
| --- | --- | --- |
| History "vanished" after swapping Advisors | New store does not read legacy table | Build migration/dual-read plan; never assume auto-transfer |
| Session survives only a single call | In-memory repo across instances/pods | Switch to durable backend |
| `getActiveMessages` missing messages | `EventFilter`, compaction, write filter | Compare `getEvents` vs. `getMessages` |
| Session stores everything, prompt explodes | No window/compaction configured | Configure `TokenCountTrigger`/strategy and budgets |
| Cutting tool call loses tool result | Bad custom filter or serialization | Test tool pairing / read guards |
| `returnDirect` tool lacks saved result | Attached `SessionMemoryAdvisor` only | Use full `SessionAdvisors` with `SessionTurnAdvisor` |
| No memory when only `SessionTurnAdvisor` attached | Turn advisor does not load history | Include `SessionMemoryAdvisor` |
| Missing session ID error | `SessionAdvisors.session(id)` omitted | Pass authorized ID on every request |
| Two users see shared history | Shared ID / missing ownership check | Namespace IDs + enforce authorization |
| Session event recorded twice | Manual append plus `SessionAdvisors` auto-write | Designate a single write owner |
| Duplicate context in prompt | Legacy + session memory in same chain | Never stack dual memory advisors |
| Data remains past TTL | Missing `deleteExpiredSessions` job | Add scheduler and retention monitoring |
| DB has old tables, no session tables | New starter uses separate schema | Deploy `AI_SESSION/INDEX/EVENT` and import |
| Legacy MongoDB repo won't run with Session | Backend lacks built-in Session support in release | Custom `SessionRepository` or migrate backend |
| Read-after-write misses under load balancing | In-memory repo per pod or replication lag | Inspect backend and topology |
| Async compaction fails while chat works | Best-effort compaction | Add metrics/logs and retry policy |
| Interrupted stream saves user, no assistant | Cancelled before aggregation | Check Reactor terminal signals and readback |
| `appendEvents` returns false | Stale `expectedVersion` | Reload and rebuild batch |
| Tool runs twice after retry | Tool lacks idempotency | Track tool request IDs and status |
| Custom `ChatMemory` won't port cleanly | List-replace differs from event-append | Design a Session adapter |
| Vector memory lingers after session delete | Independent stores | Lineage-based deletion workflow |
| Build fails after upgrade | Misaligned dependencies/BOM/packages | Check stable 2.1 Javadoc + dependency tree |

## 49. Self-Assessment Questions

1. Why cannot `SessionService` simply be viewed as a renamed `ChatMemory`?
2. How does `ChatMemoryRepository.saveAll` differ from `SessionRepository.appendEvent`?
3. Which legacy components were deprecated starting in Spring AI 2.1.0?
4. Does `VectorStoreChatMemoryAdvisor` belong to that deprecated list?
5. How many Advisors does `SessionAdvisors` create, and what does each do?
6. Why does `SessionMemoryAdvisor` run inside the tool loop while `SessionTurnAdvisor` runs outside?
7. What happens to history if you attach only `SessionTurnAdvisor`?
8. What breaks for `returnDirect` or compaction if you attach only `SessionMemoryAdvisor`?
9. How does `EventFilter.lastN(20)` differ from `MessageWindowChatMemory.maxMessages(20)`?
10. Does compaction delete covered `SessionEvent` entries?
11. How do `getMessages` and `getActiveMessages` differ in scope?
12. Why does `sessionService.delete(id)` not delete memories stored in a Vector Store?
13. Why can `ChatMemory.CONVERSATION_ID` continue working with Session Advisors?
14. Does keeping the same context key mean legacy data migrates automatically?
15. What is the purpose of `SessionAttributes.PRINCIPAL_NAME`?
16. Does `findByMetadata` replace authorization?
17. Why must a missing session ID fail closed?
18. What is the purpose of `appendEvents(..., expectedVersion)`?
19. Is optimistic versioning enough to allow concurrent `ChatClient` calls/tool loops on one session?
20. Why can a Session event log contain more records than legacy flat memory?
21. How can you retrieve an old message hidden from prompts by compaction?
22. Does session recall use embeddings/vector search?
23. When `sessionIdInToolContext(true)` is enabled, where can the session ID travel?
24. Which `JdbcSessionRepository` dialects are supported in 2.1.0?
25. Why do you still need a scheduled job to purge sessions past `expiresAt`?
26. When a model stream is cancelled, is the assistant event guaranteed to be written?
27. What happens if you migrate the repository class without migrating data?
28. Why can attaching two Memory Advisors on the same `ChatClient` cause duplicates?
29. Why must rollbacks account for session events written after cutover?
30. Which tests must pass before decommissioning a legacy repository?

## 50. Conclusion: Shifting Mindset from Message Lists to Session Event Lifecycles

**The core difference between the two APIs is not naming.** `ChatMemory` and `ChatMemoryRepository` persist and retrieve message lists per conversation ID, applying a window written back as the new state. `SessionService` and `SessionRepository` manage **session identity, append-only event logs, versioning, and active views**; compaction keeps prompts concise while leaving source events queryable.

**`SessionAdvisors` is a coordinated pair.** `SessionTurnAdvisor` operates at the full-turn boundary to handle compaction and tool edge cases; `SessionMemoryAdvisor` loads history and writes requests/responses per model round. Attaching only one falls short of the standard setup, while stacking a legacy Memory Advisor alongside it risks dual-write corruption.

When upgrading to Spring AI 2.1+, **pin your BOM, pick a genuinely supported `SessionRepository`, enforce authorized session IDs, migrate legacy data via a dedicated plan, configure windows/compaction, test tools/streaming/concurrency, and manage retention/deletion**. Never declare migration finished simply because IDE deprecation warnings disappeared.

In the **SPRING_AI_MEMORY_ADVISORS** module, the ultimate goal is not chasing new APIs for their own sake, but **preserving accurate history, preventing data leaks, keeping tool messages valid, and staying resilient across version upgrades**.

## Official References

- [Spring AI 2.1 – Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): session architecture, event logs, modules/starters, in-memory, and JDBC.
- [Spring AI 2.1 – ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, order, tool loops, context keys, and `MessageFilter`/`EventFilter`.
- [Spring AI 2.1 – Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): metadata, event types, active views, and turns.
- [Spring AI 2.1 – Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html): triggers/strategies, turn-aware windows, compaction boundaries, and summaries.
- [Spring AI 2.1 – Event Filtering](https://docs.spring.io/spring-ai/reference/api/session/event-filter.html): read-side filters, active vs. full logs, and `lastN` windows.
- [Spring AI 2.1 – Recall](https://docs.spring.io/spring-ai/reference/api/session/recall.html): `searchEvents`, `EventQuery`, and `SessionRecallTools`.
- [Spring AI 2.1 – JDBC Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `AI_SESSION` / `AI_SESSION_EVENT` tables, dialects, serialization, and transactions.
- [Spring AI 2.1 – Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): event types, version checks, and custom Advisors/services.
- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): legacy APIs, deprecations, and differences from Vector Store memory.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): 2.1.0 deprecation notices and 3.0 roadmap.
- [Spring AI – Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): mapping tables and note that both JDBC systems use separate tables; verify SNAPSHOT docs against stable releases.
- [Spring AI 2.1 Javadoc – SessionService](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionService.html): concrete method signatures.
- [Spring AI 2.1 Javadoc – SessionRepository](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionRepository.html): append, event versioning, delete, and expiry.
- [Spring AI 2.1 Javadoc – SessionAdvisors](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/advisor/SessionAdvisors.html): package, builder, and session ID helpers.
- [Spring AI – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): legacy Memory Advisor placement and tool loop.

*Code snippets illustrate either Spring AI 2.1.0 APIs or clearly marked legacy APIs. Learners must verify the BOM, Java/Spring Boot versions, and Javadoc of the release actually in use; SNAPSHOT features must not be assumed production-ready. Local content was authored in STEP 4, while academic Content QA and integration/compile tests belong to STEP 6 of the workflow.*
