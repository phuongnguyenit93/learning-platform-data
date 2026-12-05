# Comparing Repository Support and Message Eviction Behavior Across Versions

When upgrading Spring AI, two configurations that look identical can produce **different history storage and retrieval behavior**. For example, an app using JdbcChatMemoryRepository in Spring AI 1.x may rely on timestamps to read messages back; in 2.0, the schema requires a **sequence_id** column to guarantee ordering. An app using MessageWindowChatMemory may only care about **maxMessages**, whereas in Session Memory 2.1, the context limit is a **read window over an event log** rather than deleting messages from the underlying record.

The issue is not merely renaming classes. Choosing the wrong repository, failing to verify supported message types, or relying on incompatible deletion/eviction criteria can cause the system to silently drop tool calls, change return order, bloat storage, or send invalid Prompts to the model.

This lesson belongs to the **Version Compatibility** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. Its scope covers managing conversation context with **ChatMemory, ChatMemoryRepository, MessageChatMemoryAdvisor, ChatClient**, and semantic memory via **Vector Store**, while controlling **privacy, cost, and consistency**. We will compare storage capabilities across Spring AI releases, turn-based eviction behavior, Session Memory, schema upgrades, regression testing, and safe rollout practices.

> **Version anchor:** New API details in this lesson align with official Spring AI documentation up through 2.1. Every conclusion about a repository must be verified against **the dependency/BOM and exact version actually running**. This lesson does not assume 1.0, 1.1, 2.0, and 2.1 share identical methods, configuration properties, or tool-message persistence contracts.

## 1. What Should You Master by the End?

1. Distinguish **ChatMemory** (message retention policy), **ChatMemoryRepository** (message persistence store), **Memory Advisor** (loading/saving via ChatClient), and **Vector Store** (semantic retrieval).
2. Read repository support tables **for the exact version**, without assuming a class name still documented in another release line behaves the same.
3. Explain why **maxMessages caps differ from TTL expiration**, and why **Session Memory's EventFilter.lastN** also differs from maxMessages.
4. Recognize JdbcChatMemoryRepository's **sequence_id** change when upgrading from 1.x to 2.0.
5. Know which repositories **silently filter out tool-call messages**, and how to prove it with readback tests.
6. Choose a sound migration path to **Session Memory 2.1** without losing data or breaking Prompts.
7. Design tests verifying **ordering, turn boundaries, SystemMessage, streaming, tool calls, tenant isolation, and deletion**.
8. Make rollout decisions based on **test evidence**, not merely a green build.

## 2. Definition: "Repository Compatibility" Has Multiple Dimensions

Two repositories that both implement ChatMemoryRepository do not necessarily behave identically across all data shapes.

| Dimension | Question to Answer |
| --- | --- |
| **Availability** | Does the module/starter exist in the version in use? |
| **Durability** | Does data survive restarts? Is it shared across instances? |
| **Message fidelity** | Does it persist UserMessage, AssistantMessage, SystemMessage, tool calls, ToolResponseMessage, and metadata completely? |
| **Read ordering** | Does it preserve creation order, even for multiple messages with the same timestamp? |
| **Eviction semantics** | Does the window drop by message, by turn, or via an active view? |
| **TTL/retention** | Does expiration operate per key, message, timestamp, or custom workflow? |
| **Serialization** | Do read-back messages/metadata preserve types and structure? |
| **Schema** | Is a schema migration mandatory when upgrading the library? |
| **Concurrency** | Can two writers on the same conversation overwrite each other? |
| **Security** | Where are tenant/user/thread permissions enforced? |
| **Observability** | Can you inspect message counts, read/write latency, and storage cost? |

A test checklist may mark **module present**, yet still mark **tool-message fidelity unverified**. Never conclude "fully supported" simply because the repository bean initializes cleanly.

### Three Layers in a ChatClient Application

~~~mermaid
flowchart TD
    USER["Request with authorized conversationId"] --> CC["ChatClient"]
    CC --> ADV["MessageChatMemoryAdvisor"]
    ADV --> MEM["MessageWindowChatMemory"]
    MEM --> REPO[("ChatMemoryRepository: RAM / JDBC / NoSQL")]
    CC --> MODEL["ChatModel"]
    CC --> SEM["VectorStoreChatMemoryAdvisor / RAG"]
    SEM --> VS[("Vector Store with metadata and ACL")]
    REPO -. "Window eviction or clear" .-> POLICY["Retention and deletion rights"]
    VS -. "Separate lifecycle" .-> POLICY
~~~

**MessageWindowChatMemory** defines the window policy; the **repository** handles storing and returning messages. When the window evicts old messages, ChatMemory state changes. Meanwhile, a Vector Store Document may remain unless a matching deletion workflow runs.

## 3. Change Map Across Spring AI Release Lines

The milestones below reflect **documented evidence from official docs**, and do not replace release notes for your project's exact patch version.

| Version Line | Notable Memory / Repository Changes | Upgrade Impact |
| --- | --- | --- |
| **1.0.x** | ChatMemory, MessageWindowChatMemory, ChatMemoryRepository, and JDBC/NoSQL; documents dropping older messages and keeping SystemMessage; JDBC relies on timestamp | Lock in behavioral baseline via tests before upgrading; do not guess exact turn boundaries from brief summaries |
| **1.1.x** | ChatMemory API remains in use; version docs require conversation ID when invoking memory advisors | Audit default/hardcoded IDs and test conversation isolation |
| **2.0.x** | Docs explicitly specify eviction at **turn boundaries**; JDBC adds **sequence_id** and creation-time metadata; tool calling runs via ToolCallingAdvisor | Migrate schema, remove ordering workarounds, test tool loop and Prompts |
| **2.1.x** | ChatMemory, MessageWindowChatMemory, ChatMemoryRepository, MessageChatMemoryAdvisor, and related repositories **deprecated**, planned for removal in 3.0; Session Memory is the replacement | Shift model from windowed message list to session event log and active view |
| **3.0 target** | 2.1 docs announce plan to remove deprecated APIs in 3.0 | Avoid building new integrations with long-term dependence on deprecated classes |

**Do not interpret "deprecated" as "already removed":** in 2.1, legacy ChatMemory APIs still work along the transition path, though they are not the primary choice for new development. **VectorStoreChatMemoryAdvisor is not part of that deprecated group.**

### Subtle Changes That Easily Break Applications

- **Mandatory conversation ID:** in 2.0, memory advisors no longer use a shared default; missing ChatMemory.CONVERSATION_ID raises an error instead of silently pooling users into `"default"`. This was recorded at **2.0.0-M6**.
- **PromptChatMemoryAdvisor removed:** use MessageChatMemoryAdvisor to insert structured messages instead of embedding text history into the system prompt.
- **MongoDB read order:** 2.0 release notes record fixing MongoChatMemoryRepository retrieval order to **oldest-to-newest**. If your app previously reversed results as a workaround, remove the workaround and retest.
- **JDBC order:** 2.0 changed not only queries but also the **physical schema**; without migrating the sequence_id column, apps running against 1.x tables can fail at runtime.
- **Tool loop:** default Memory Advisor placement relative to ToolCallingAdvisor governs which messages reach the store. In 2.0, default Memory Advisor sits **outside** the tool loop to record user/final assistant turns, whereas Session Memory 2.1 deliberately records structured tool events **inside** the loop.

## 4. Do Not Treat "1.x Drops Old Messages" and "2.x Evicts by Turn" as Identical

1.0 documentation described MessageWindowChatMemory as retaining up to N messages, dropping older ones while preserving SystemMessage. 2.0 documentation states more explicitly: **eviction happens at conversation turn boundaries**.

A typical turn starts with a **UserMessage** and includes subsequent Assistant and tool responses up to the next UserMessage.

~~~text
S: SystemMessage
U: UserMessage
A: AssistantMessage
T: ToolResponseMessage

Turn 1: U1, A1
Turn 2: U2, A2[tool call], T2, A2-final
Turn 3: U3, A3
~~~

If you naively slice the **last N messages** by taking the tail of a list, the Prompt could start at T2 without its matching AssistantMessage tool call. Providers may reject an orphaned ToolResponseMessage.

In Spring AI 2.0, **Turn-boundary eviction** specifies that when the cut point falls mid-turn, the algorithm advances to the **next UserMessage**. Fewer than maxMessages may remain so that every retained turn stays intact.

~~~mermaid
flowchart TD
    IN["Multi-message history"] --> LIMIT["Compute cut index from maxMessages"]
    LIMIT --> Q{"Is first kept item a UserMessage?"}
    Q -- "Yes" --> KEEP["Keep from start of this turn"]
    Q -- "No" --> NEXT["Advance to next UserMessage"]
    NEXT --> KEEP
    KEEP --> SYS["Apply SystemMessage preservation rules"]
    SYS --> REPO["Persist window state via ChatMemoryRepository"]
~~~

### When a Single Turn Exceeds the Entire Window

Suppose **maxMessages = 3**, and one turn contains:

~~~text
U2
A2(toolCall=lookup)
T2(result)
A2(toolCall=verify)
T2b(result)
A2-final
~~~

2.0 documentation explicitly notes: if a single turn exceeds the window size, **all non-SystemMessage entries may be evicted** until a new UserMessage arrives. That differs sharply from the naive intuition "there are always 3 messages left."

Therefore:

1. Size maxMessages based on a **representative turn length** including tool calls.
2. Write regression tests for multi-message turns, not just simple U/A pairs.
3. Never assume identical eviction behavior on 1.0 based solely on 2.0 docs.
4. Distinguish a **Message window** from a **full transcript** required for auditing or playback.

## 5. SystemMessage Is Handled Differently from User and Assistant

Per Spring AI ChatMemory docs, **SystemMessage is preserved** when evicting older messages. When a new SystemMessage is added, earlier SystemMessages are replaced under current policy.

This has two consequences:

- **The window is not merely List.takeLast(N)**: SystemMessage has special semantics; test that newer SystemMessages replace older ones and land in the expected position.
- **Do not treat SystemMessage in memory as a static secret store:** a SystemMessage may come from app configuration and follow a different lifecycle from conversational messages. When integrating across versions, check how system prompts are loaded and whether system writes are permitted.

In Session Memory 2.1, **the system prompt is treated as configuration**. By default DefaultSessionService **does not persist SystemMessage** unless explicitly enabled. When enabled, the **latest SystemMessage** takes effect; compaction uses pinning/replacement rules distinct from the legacy ChatMemory window.

### Comparing System Role Handling

| Criterion | MessageWindowChatMemory | Session Memory 2.1 |
| --- | --- | --- |
| SystemMessage role | Prioritized for preservation across eviction | Not stored in session by default; supplied in code per request |
| Adding a new SystemMessage | Replaces/keeps newest per contract | If storage is opted in, latest stored system prompt wins |
| Windowing | Dedicated rules for System | EventFilter/compaction can pin stored system events |
| Migration | Check Prompt does not carry two conflicting system prompts | Decide whether prompts live in code or opt-in session events |

**Do not blindly import every 1.x SystemMessage into SessionRepository.** Examine whether each was configuration, conversational context, or mutable instructions; importing unvetted system prompts can create privilege and prompt conflicts.

## 6. Repositories Can Drop Data Without Throwing Errors

In current Spring AI docs, certain ChatMemory repositories **filter out ToolResponseMessage and AssistantMessages containing tool calls during save**. Thus a test like:

~~~java
repository.saveAll(conversationId, messages);
assertEquals(messages, repository.findByConversationId(conversationId));
~~~

may fail — or worse, an app **lacking readback tests** assumes the entire tool turn was persisted.

Always distinguish:

- **Runtime tool loop history**: messages needed by the model within the active tool loop.
- **Persisted chat memory**: messages actually surviving save and readback.
- **Full audit transcript**: if required, a dedicated log or Session Memory with a full-persistence contract.
- **User-facing history**: possibly a filtered/summarized view for UI rendering.

### Message Support Matrix by Repository Type

| ChatMemory Repository | Survives Restart? | Tool-Call Messages per Current Docs | What Must Be Tested |
| --- | --- | --- | --- |
| **InMemoryChatMemoryRepository** | No | Suitable for in-RAM message tests; verify per version | get/add/clear, roles, window, single-JVM concurrency |
| **JdbcChatMemoryRepository** | Yes | **No**: filters Assistant tool calls and ToolResponseMessage on save | Readback after restart; sequence_id; DB dialect |
| **CassandraChatMemoryRepository** | Yes | **No**: docs state tool-call messages are filtered | TTL, time-series window storage, read order |
| **MongoChatMemoryRepository** | Yes | **No**: docs state tool-call messages are filtered | Order after fix, TTL index, metadata |
| **Neo4jChatMemoryRepository** | Yes | Do not guess completeness; test backend/version | Relationships and message indexes, serialization |
| **RedisChatMemoryRepository** | Yes per Redis policy | Do not guess completeness; test backend/version | Redis Stack/JSON, TTL, read order |
| **Cosmos DB external module** | Module & config dependent | Not guaranteed by Spring AI core | Separate module version, schema tooling, contract tests |
| **Custom ChatMemoryRepository** | Implementation dependent | Implementation dependent | Test actual message types and atomicity |

**Do not equate "survives restart" with "persists every Message".** JDBC/Mongo/Cassandra can persist supported messages durably while intentionally dropping certain tool messages.

### Why Placing Default MessageChatMemoryAdvisor Outside the Tool Loop Makes Sense

Per Spring AI 2.0 Tool Calling docs, Memory Advisor defaults to **HIGHEST_PRECEDENCE + 200**, and ToolCallingAdvisor to **+300**. The Memory Advisor runs once outside the tool loop, persisting only **UserMessage and the final AssistantMessage** without sending intermediate tool messages to repositories that do not support them.

That design **works well for most Q&A chatbots**, yet falls short when you need recall of individual tool invocations, exact audits, or full tool-turn replay.

Need a full transcript? Choose a supporting backend/contract and Advisor placement, or adopt Session Memory 2.1 with **JdbcSessionRepository**. Never simply raise maxMessages and expect tool messages to appear.

## 7. Before Picking a Repository: Map Application Requirements

Example for an internal assistant:

| Business Requirement | In-Memory ChatMemory | JDBC ChatMemory | Session JDBC 2.1 | Vector Store |
| --- | --- | --- | --- | --- |
| Ephemeral chat, no restart survival | Suitable | Likely overkill | Could use InMemorySession | Unnecessary |
| Shared across multiple instances | No | Yes, test concurrency | Yes, coordinate per session | Backend dependent |
| Basic U/A persistence | Yes | Yes | Yes | Do not use as transcript source |
| Full tool-call event persistence | Needs pipeline testing | No | **Yes**, via session event log | Not a tool transcript |
| Small recent-message context | Message window | Message window | EventFilter / active view | topK retrieval with auth filters |
| Complete log unaffected by window | Do not rely on window | Do not rely on window | Session event log with retention | Unsuitable for ordered audit |
| Data TTL | App-managed | App/DB-managed | Session lifecycle / app | Vector Store / app |
| Tenant/thread authorization | App must enforce | App must enforce | App must enforce | App must filter data |

No repository **automatically turns conversationId into proof of authorization**. Even in a single-database setup, all get/add/clear or SessionService/VectorStore operations must use backend-verified IDs.

## 8. JDBC ChatMemory: Read Order Change in Spring AI 2.0

This is one of the changes with **direct impact on existing databases**.

### Before Upgrade: Timestamps Alone Cannot Distinguish Order

In Spring AI 1.x, ordering relied on **timestamp**. Some databases have coarse timestamp resolution; for instance, default MySQL/MariaDB setups may record multiple messages within the same second. When two messages share an identical timestamp, SQL ORDER BY timestamp yields no deterministic order.

~~~text
conversation = X
timestamp                   type
2026-11-28 10:00:00         USER
2026-11-28 10:00:00         ASSISTANT
2026-11-28 10:00:00         USER
2026-11-28 10:00:00         ASSISTANT

If ORDER BY timestamp alone:
  the database may return the four rows in a different order.
~~~

That affects more than the UI: the LLM can receive a Prompt with an AssistantMessage preceding its corresponding UserMessage.

### From Spring AI 2.0: sequence_id

2.0 release notes introduced a per-conversation **sequence_id** to define logical message order alongside creation **timestamp**. The repository also attaches metadata:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class JdbcTimestampReader {

    public static void printCreatedAt(ChatMemory memory, String id) {
        List<Message> messages = memory.get(id);

        for (Message message : messages) {
            Object value = message.getMetadata()
                    .get(JdbcChatMemoryRepository.CONVERSATION_TS);

            if (value instanceof Instant createdAt) {
                System.out.println(createdAt);
            }
        }
    }
}
~~~

This illustrates reading **metadata**, not advice to log verbatim messages or conversation timestamps in production. Verify imports against your actual artifact version; never copy API names or namespaces blindly from another dependency version.

**Important for tests:** messages read back may include creation-timestamp metadata, so **Message.equals** against a freshly constructed test Message can return false even when roles and text match.

### Schema Migration: Not Just a Dependency Bump

Spring AI 2.0 requires adding the **sequence_id** column and its index to **SPRING_AI_CHAT_MEMORY** when upgrading from older schemas. With Flyway/Liquibase, write a dialect-appropriate migration and validate data before and after.

**PostgreSQL-oriented example from upgrade notes** — never run directly in production without backups and data analysis:

~~~sql
-- PostgreSQL: illustrative migration approach.
ALTER TABLE SPRING_AI_CHAT_MEMORY
ADD COLUMN sequence_id BIGINT;

WITH ordered AS (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY conversation_id
               ORDER BY "timestamp"
           ) - 1 AS seq
    FROM SPRING_AI_CHAT_MEMORY
)
UPDATE SPRING_AI_CHAT_MEMORY AS t
SET sequence_id = o.seq
FROM ordered AS o
WHERE t.ctid = o.ctid;

ALTER TABLE SPRING_AI_CHAT_MEMORY
ALTER COLUMN sequence_id SET NOT NULL;

CREATE INDEX SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX
ON SPRING_AI_CHAT_MEMORY (conversation_id, sequence_id);
~~~

**Precautions:**

1. Using **ctid** is PostgreSQL-specific and does not port verbatim to MySQL/SQL Server/Oracle.
2. If 1.x rows share identical timestamps without a **reliable tie-breaker**, migration may **fail to recover original order completely**. Define a deterministic tie-breaker or acknowledge and document the limitation.
3. Account for index build duration, table locks, WAL growth, replication lag, and a rollback plan sized to your dataset.
4. Never let old and new app binaries write concurrently to the schema without coordination during rollout.
5. Verify message counts, conversation counts, role/text order, and timestamp data before and after migration.
6. Use the **official schema script of the new version** or a reviewed migration; never guess column names from old code.

### Why Counting Messages Alone Is Insufficient

Suppose 4 messages exist both before and after migration, yet read back as:

~~~text
A1, U1, U2, A2
~~~

A test asserting **count == 4** still passes. Assert **roles + contents + positions**, and build fixtures with tied timestamps to catch ordering regressions.

## 9. MongoDB: Read-Order Fix Can Turn Old Workarounds into New Bugs

Spring AI 2.0 release notes note that **MongoChatMemoryRepository** previously returned **newest-to-oldest** order in some cases and was fixed to **oldest-to-newest** to match other repositories.

An application that previously wrote:

~~~java
// LEGACY WORKAROUND: do not apply blindly after upgrading versions.
List<Message> messages =
        chatMemoryRepository.findByConversationId(conversationId);

java.util.Collections.reverse(messages);
~~~

will reverse the history into the wrong order once again if that workaround stays after upgrading.

A better test:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.*;

class RepositoryOrderContractTest {

    // Test fixture must supply the real repository under test.
    private ChatMemoryRepository repository;

    @Test
    void readsOldestToNewest() {
        String id = "order-test";

        List<Message> input = List.of(
                new UserMessage("U-1"),
                new AssistantMessage("A-1"),
                new UserMessage("U-2"),
                new AssistantMessage("A-2")
        );

        repository.saveAll(id, input);

        List<Message> actual = repository.findByConversationId(id);

        assertEquals(
                List.of("U-1", "A-1", "U-2", "A-2"),
                actual.stream().map(Message::getText).toList()
        );
    }
}
~~~

This is a **contract test skeleton**: `repository` is not injected yet, so it does not run standalone. With MongoDB/Redis/JDBC, wire fixtures through the real backend's write/read path rather than mocking the expected order.

**Test each repository on its exact target patch version and schema**, because bug fixes in sorting behavior can break workarounds embedded in application code.

## 10. TTL Behavior in Redis/Mongo/Cassandra Is Separate from Eviction

Do not equate **evicting messages beyond maxMessages** with **expiring data via TTL**.

| Backend | Documented Mechanism | Migration Risk |
| --- | --- | --- |
| **Redis ChatMemory** | Redis Stack, RedisJSON, indexes; optional time-to-live | Verify whether TTL resets on key/write, index lifecycle, and Redis persistence |
| **Mongo ChatMemory** | Configurable TTL in seconds; requires proper index creation | Changing TTL may require recreating indexes; expiry timing is async to Prompts |
| **Cassandra ChatMemory** | Time-series window storage supporting TTL | Window logs may retain data differently from ChatMemory views |
| **JDBC ChatMemory** | No built-in cross-tenant app TTL | Requires app-level or DB-level cleanup/retention |
| **InMemory ChatMemory** | Not durable across restarts | Restarts wipe context, not an auditable deletion strategy |
| **Session JDBC** | Event log and session delete/expiry policies | Compaction does not delete event log rows |

Example Redis ChatMemory configuration on supporting versions:

~~~properties
spring.ai.chat.memory.repository.redis.time-to-live=24h
spring.ai.chat.memory.repository.redis.key-prefix=chat-memory:
~~~

Example Mongo ChatMemory configuration on versions with that module:

~~~properties
spring.ai.chat.memory.repository.mongo.ttl=86400
spring.ai.chat.memory.repository.mongo.create-indices=true
~~~

These properties belong to the **ChatMemory group deprecated in 2.1**, not `JdbcSessionRepository`. When switching to Session modules, never assume copying those properties grants equivalent retention.

**Never rely on TTL alone to guarantee full personal-data deletion:** if business transcripts, Vector Stores, logs, backups, or a separate SessionRepository hold copies, ChatMemory expiration covers only part of the lifecycle.

## 11. Session Memory 2.1 Redefines "Keeping History"

Session Memory uses:

- **SessionRepository** to persist the event log.
- **SessionService** to manage sessions, read views, append messages/events, compact, and delete.
- **SessionMemoryAdvisor** to load the active view into Prompts and save messages across model rounds.
- **SessionTurnAdvisor** to manage ChatClient turn boundaries, record special tool results, and trigger compaction.
- **EventFilter** to determine which slice of the event log is returned on read.
- **Compaction strategy** to insert a boundary and optionally generate a summary replacing older events in the **active view**.

Crucially, **events excluded from the active view remain in the log**, unless the session itself is deleted under retention policy.

~~~mermaid
flowchart TD
    IN["Append-only session event log"] --> READ["EventFilter"]
    IN --> COMP["Compaction: add boundary + summary"]
    COMP --> VIEW["Active view"]
    READ --> VIEW
    VIEW --> ADV["SessionMemoryAdvisor"]
    ADV --> MODEL["Prompt sent to ChatModel"]
    IN --> AUDIT["Authorized full-log reads"]
    IN --> DELETE["Session lifecycle delete/retention"]
~~~

### Comparing Right at the Cut Point

| Question | MessageWindowChatMemory 2.0 | Session EventFilter.lastN 2.1 |
| --- | --- | --- |
| Input | Per-conversation message list | Stream of SessionEvents with ID/metadata |
| Cut goal | Retain at most the configured message count | Request the last N events |
| Turn integrity | **Advances to next turn start**, possibly keeping fewer than N messages | **Expands backward to current turn start**, possibly returning more than N events |
| Result count | N is an upper bound on windowed messages | N is an initial selection count that can grow to complete the turn |
| Store impact | Evicts older messages from managed window | Does not delete events from the log |
| Audit needs | Insufficient if relying only on the window | Preserves full event log with dedicated retention |
| Long single turn | May drop all non-System messages | Window pulls back to turn start, avoiding split tool pairs |
| Shortening Prompts | Alters messages retained in ChatMemory | Alters read view or runs compaction |
| Permanent deletion | `clear` on specific ChatMemory | Session delete/expiry per API/policy |

**The two mechanisms can yield different results even with the same N = 5.** Never replace `maxMessages(5)` with `EventFilter.lastN(5)` and assert identical message counts and payloads.

### Four-Event Tool Turn Example

~~~text
U1 A1
U2 A2[tool call] T2[tool result] A2-final

MessageWindowChatMemory maxMessages=2:
  Cutoff falls inside turn U2
  May retain zero non-System messages per eviction policy

Session EventFilter.lastN(2):
  Initially selects T2 and A2-final
  Expands back to U2
  Resulting view: U2, A2[tool call], T2, A2-final
~~~

Treat this example as an **illustration of documented semantics**; exact details depend on event types, tool-message persistence, and compaction state. For Session EventFilter, if a filter excludes UserMessage or uses a preamble, docs note cases where **expanding to turn start is not possible**; never assume every `lastN` unconditionally restores a complete turn.

## 12. Compaction Is Neither Eviction Nor DELETE

In Session Memory, compaction involves:

- **Trigger:** condition when history grows too large, such as turn or token thresholds.
- **Strategy:** decides which history stays in view, is hidden behind a summary, or is pinned.
- **COMPACTION boundary event:** marks which events belong to the active view from that point forward.
- **Event log:** retains all events prior to the boundary.

Example:

~~~text
Full log before:
  U1 A1 U2 A2 U3 A3

After window compaction keeping 1 turn:
  Full log: U1 A1 U2 A2 U3 A3 COMP_BOUNDARY
  Active view: U3 A3

After summary compaction:
  Full log: U1 A1 U2 A2 U3 A3 COMP_BOUNDARY SUMMARY
  Active view: SUMMARY U3 A3
~~~

A summary can be inaccurate or omit facts, so test **both quality and structure**. Compaction does not reduce bytes stored in the event log; it reduces the **context reloaded into ChatModel**, at its own compute cost.

### Illustrative Session API Calls

Per Spring AI 2.1 migration mapping:

~~~java
// Spring AI 2.1, assuming sessionService is configured.
sessionService.findOrCreate(
        /* Project/version CreateSessionRequest */
        createSessionRequest
);

var activeMessages = sessionService.getActiveMessages(sessionId);

sessionService.appendMessage(sessionId, userMessage);

// When deleting the entire session per authorization and policy:
sessionService.delete(sessionId);
~~~

This is an **API flow illustration**, not a standalone compilable class: `createSessionRequest`, `sessionService`, `sessionId`, and `userMessage` must be created in your project. Crucially, **do not call `chatMemory.clear`** expecting it to clear 2.1's `SessionRepository`.

## 13. Initializing ChatClient Under Both Architectures

### ChatMemory 1.x/2.0

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
        .maxMessages(20)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String answer = client.prompt()
        .user("Please continue the previous discussion.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .call()
        .content();
~~~

This snippet uses an **in-memory repository** scoped by conversation. When switching to JDBC, Mongo, or Redis, verify the matching modules/starters and data-source auto-configuration for your version, not just imports.

### Session Memory 2.1

~~~java
// Illustrated with Spring AI 2.1 and pre-created beans/variables.
// Session classes reside in the session/session-advisor artifacts.
SessionService sessionService = DefaultSessionService.builder()
        .sessionRepository(
                InMemorySessionRepository.builder().build())
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService)
                        .memory(m -> m.eventFilter(
                                EventFilter.lastN(20)))
                        .build())
        .build();

String answer = client.prompt()
        .user("Please continue the previous discussion.")
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
~~~

The second snippet is **not 1:1 equivalent in stored message count or eviction** to the first. It writes a Session event log and applies a read window on the view without deleting filtered events.

**Do not attach both MessageChatMemoryAdvisor and SessionAdvisors to the same conversation without an explicit design**: two pipelines can double-write or present conflicting "two sources of history."

## 14. From ChatMemoryRepository to SessionRepository: API Mapping Table

| ChatMemory | Session Memory 2.1 | Key Shift |
| --- | --- | --- |
| ChatMemory | SessionService | Different API and lifecycle |
| ChatMemoryRepository | SessionRepository | Stored unit changes from Message list to SessionEvent |
| InMemoryChatMemoryRepository | InMemorySessionRepository | For tests/demos; lost on restart |
| JdbcChatMemoryRepository | JdbcSessionRepository | New schema with session/event tables |
| MessageChatMemoryAdvisor | SessionAdvisors (Turn + Memory) | Two advisors placed at two spots around tool loop |
| ChatMemory.CONVERSATION_ID | MemoryAdvisor.CONVERSATION_ID or SessionAdvisors.session(id) | Requires explicit ID; compatible key string per docs |
| MessageWindowChatMemory.maxMessages | EventFilter.lastN / compaction | Not equivalent in persistence/deletion semantics |
| ChatMemory.get(id) | SessionService.getActiveMessages(id) | Reads active view only, not the full log |
| ChatMemory.add(id, messages) | SessionService.appendMessage(id, message) | Appends events/messages under session lifecycle |
| ChatMemory.clear(id) | SessionService.delete(id) | Deletes per session policy; does not clear auxiliary stores |

**Schema warning:** `JdbcSessionRepository` does not share default tables with `JdbcChatMemoryRepository`. 2.1 docs list **AI_SESSION**, **AI_SESSION_INDEX**, and **AI_SESSION_EVENT** with DB sequences for the event log. Swapping only the repository class without migrating data leaves new sessions blind to old ChatMemory history.

### Which Databases Does Session JDBC Support?

In the referenced 2.1 Session JDBC docs, supported dialects are **PostgreSQL, MySQL, MariaDB, Microsoft SQL Server, and H2**. HSQLDB, Oracle, and SQLite, along with `SessionRepository` equivalents for Cassandra/Neo4j/MongoDB/Redis, are listed as **planned before 3.0**, not guaranteed to exist in current dependencies.

Meanwhile, current **JDBC ChatMemory** supports a different dialect list (such as HSQLDB and Oracle). Thus "our project currently runs Oracle with JdbcChatMemoryRepository" **does not mean** you can switch directly to JdbcSessionRepository on the same dialect in 2.1.

### Do Not Confuse Readback Capability with Tool-Loop Correctness

Session Memory JDBC supports persisting message types including tool-call chains, yet applications still need:

- Matching **tool-call IDs** and `ToolResponseMessage` pairs.
- Valid event ordering after reconnects/restarts.
- Secure tenant permissions and session IDs.
- A policy of **one active ChatClient call per session at a time**, per ChatClient Integration docs.
- Deletion/retention guards so stale requests cannot write back after `clear`.

Even a repository supporting full tool messages can hit **race conditions** if the app allows two concurrent requests on the same session without coordination.

## 15. Mandatory Contract Tests Before Switching Repositories

A trustworthy migration must prove **business invariants** on both old and new versions.

| Invariant | What to Verify |
| --- | --- |
| **Conversation isolation** | Reading/writing/deleting ID A does not affect B |
| **Ordering** | U1, A1, U2, A2 always read back in exact order |
| **Role/type** | User/Assistant/System/tool saved per contract |
| **Window semantics** | Eviction does not break retained turns |
| **Message fidelity** | No silent dropping of product-required message types |
| **Timestamp metadata** | Timestamp types/values remain meaningful |
| **Restart** | Durable store reads back accurately after restart |
| **Schema migration** | New instance reads upgraded tables cleanly |
| **Concurrency** | Two writers do not drop data contrary to policy |
| **Deletion** | Clear/delete affects the right tenant/thread only |
| **TTL** | Expiration matches verified backend semantics |
| **Prompt** | Memory Advisor supplies expected messages to ChatModel |
| **Tool chain** | Assistant tool calls and tool responses stay linked |
| **Session view** | EventFilter/compaction does not delete underlying events |

Contract tests must run at **two tiers**: (1) repository standalone; (2) `ChatClient` + Memory Advisor with a stub `ChatModel`. Testing only one tier lets Advisor ordering bugs or miswired repository beans slip through.

~~~mermaid
flowchart LR
    FIX["Message/Event fixture"] --> TEST["Shared contract test"]
    TEST --> INM["In-memory"]
    TEST --> JDBC["JDBC Testcontainers"]
    TEST --> NOSQL["Mongo / Redis / Cassandra"]
    TEST --> SESSION["SessionRepository"]
    INM --> ASSERT["Assert per capability matrix"]
    JDBC --> ASSERT
    NOSQL --> ASSERT
    SESSION --> ASSERT
    ASSERT --> RPT["Report PASS / unsupported / blocker"]
~~~

**Do not assert that every repository persists tool messages** when documentation clearly states a repository drops them. Use a capability catalog:

~~~text
jdbc-chat-memory:
  basicMessages: REQUIRED
  toolMessages: DOCUMENTED_UNSUPPORTED
  ordering: REQUIRED
  persistence: REQUIRED

jdbc-session-memory:
  basicMessages: REQUIRED
  toolMessages: REQUIRED
  ordering: REQUIRED
  persistence: REQUIRED
  activeView: REQUIRED
~~~

This is a **custom test-catalog format**, not a default Spring AI YAML configuration.

## 16. Testing Turn Boundaries with MessageWindowChatMemory

With Spring AI 2.0's turn-boundary contract, even a simple U/A test distinguishes "take last N messages" from "keep whole turns."

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.*;

class TurnBoundaryWindowTest {

    @Test
    void keepsWholeTurnsNotLastThreeArbitraryMessages() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(3)
                .build();

        String id = "window-contract-test";

        memory.add(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")
        ));

        memory.add(id, List.of(
                new UserMessage("U2"),
                new AssistantMessage("A2")
        ));

        List<Message> actual = memory.get(id);

        assertEquals(
                List.of("U2", "A2"),
                actual.stream().map(Message::getText).toList()
        );
        assertTrue(actual.get(0) instanceof UserMessage);
        assertTrue(actual.get(1) instanceof AssistantMessage);
    }
}
~~~

A mechanical last-3 slice would return **A1, U2, A2**, starting mid-turn. Under the turn-boundary contract, **A1** must not survive once **U1** is evicted.

**Do not run this test on 1.0 and assume failure proves a bug** without verifying that patch version's window policy. The goal is defining **post-migration expected behavior**.

### Testing with a Tool-Call Turn

Use a message fixture matching the running version's structure:

~~~text
S
U1
A1

U2
A2(toolCall id=call-1)
T2(tool result id=call-1)
A2-final
~~~

Set `maxMessages` so the cut point lands on T2/A2. Expect the window **not to start at T2**, not to retain an orphaned `ToolResponseMessage`, and to honor `SystemMessage`.

On a repository **without tool-message support**, save/readback tests will observe tool calls/responses disappearing. Mark the **backend as failing full-transcript requirements** rather than relaxing assertions silently to hide missing data.

## 17. Testing New SystemMessage Replacing Old

`SystemMessage` has special semantics and is easy to get wrong when combining two prompt sources.

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

import static org.junit.jupiter.api.Assertions.*;

class SystemMessageWindowTest {

    @Test
    void newestSystemMessageReplacesOlderOne() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String id = "system-contract-test";

        memory.add(id, List.of(
                new SystemMessage("System version 1"),
                new UserMessage("U1"),
                new AssistantMessage("A1")
        ));

        memory.add(id, List.of(
                new SystemMessage("System version 2"),
                new UserMessage("U2"),
                new AssistantMessage("A2")
        ));

        List<Message> actual = memory.get(id);
        List<String> systemTexts = actual.stream()
                .filter(SystemMessage.class::isInstance)
                .map(Message::getText)
                .toList();

        assertEquals(
                List.of("System version 2"),
                systemTexts
        );
    }
}
~~~

This test targets the **newest SystemMessage**, without hardcoding exact remaining message count after eviction. A separate test should set a small `maxMessages` to verify `SystemMessage` survives eviction per contract.

When moving to Session Memory, by default **do not write SystemMessage events** merely to match ChatMemory's message count; supply the system prompt from application configuration and assert the final Prompt has one valid instruction set.

## 18. Ordering Contract Tests for JDBC, MongoDB, and Redis

| Case | Fixture | Assertion |
| --- | --- | --- |
| 4 U/A messages | U1, A1, U2, A2 | Reads oldest-to-newest |
| Tied timestamps | Multiple messages in same second | Order stays accurate in JDBC 2.0 |
| Re-save | Save/read then append more | Earlier messages are not reordered |
| Timestamp metadata | `get` after JDBC 2.0 write | Valid `Instant` |
| MongoDB | Same U/A fixture | No extra reverse applied on fixed version |
| Restart | Fresh repository instance | Durable data remains accurate |
| Tool calls | Assistant tool call + ToolResponse | Matches capability matrix |
| Clear | Delete A, read A and B | A empty, B untouched |
| Concurrent | Two writers on same key | Matches app consistency contract |

### Do Not Accidentally Test a Mock Instead of the Backend

A test like:

~~~java
when(repository.findByConversationId(id))
        .thenReturn(expectedMessages);
~~~

only proves the mock returns what you configured. It **does not prove JDBC/Mongo/Redis orders rows properly**. Use real databases in integration tests, such as PostgreSQL Testcontainers or version-matched NoSQL containers.

### Testing Old and New Schemas

1. Create 1.x schema + fixtures in a test database.
2. Insert multiple conversations and multiple messages with tied timestamps.
3. Snapshot row counts, types, text, and recoverable order.
4. Run the `sequence_id` migration.
5. Read back with the 2.0 repository.
6. Instantiate a fresh repository instance to test durability.
7. Append new messages and confirm `sequence_id` continues cleanly.
8. Clear one conversation and verify other IDs remain untouched.
9. Verify timestamp metadata does not break legacy `Message.equals` assertions unexpectedly.
10. If legacy rows have indistinguishable timestamp ties, **document recovery limits explicitly** rather than claiming exact original order was reconstructed.

For large datasets, rehearse on an anonymized clone and verify index builds, locks, replication, and rollback; never run untested migrations in production.

## 19. Session Memory: Testing Full Log vs. Active View

In Session Memory 2.1, a single session can have a **lossless event log** alongside a **compacted active view**:

~~~text
Full log:
  U1 A1
  U2 A2[tool call] T2 A2-final
  U3 A3

EventFilter.lastN(2):
  U3 A3

EventFilter.lastN(4):
  If cut point lands inside turn U2,
  may expand backward to UserMessage U2.

After compaction:
  Full log retains old events and boundary.
  Active view holds only summary/pinned/recent events.
~~~

Tests must clearly distinguish **both read modes**:

~~~java
// Spring AI 2.1; sessionService is already configured.
var allEvents = sessionService.getEvents(
        sessionId, EventFilter.all());

var activeEvents = sessionService.getEvents(
        sessionId, EventFilter.active());

var recentEvents = sessionService.getEvents(
        sessionId, EventFilter.lastN(5));
~~~

`allEvents` holds log events; `activeEvents` is the view; `lastN` applies a turn-expandable read window. Depending on the filter, returned events are not necessarily all MESSAGE events.

### What Compaction Tests Must Prove

1. Before compaction: capture IDs and contents of committed events.
2. Trigger compaction using configured criteria.
3. Read the full log with `EventFilter.all()`.
4. Assert old events remain intact with **unchanged IDs and contents**.
5. Assert boundary and summary events were appended per strategy when compaction occurred.
6. Read `EventFilter.active()` and assert only the valid view is returned.
7. When tool calls exist, verify no orphaned `ToolResponseMessage` remains.
8. Re-run compaction to test idempotency/expected version per contract.
9. Restart `JdbcSessionRepository` and read `all`/`active` again.
10. For session deletion, test the dedicated delete API; do not conflate deletion with `EventFilter`.

`EventFilter.lastN(5)` is a **read-side filter**, not a command deleting five events from storage. Watching database disk usage, it will not shrink storage size.

## 20. Session JDBC: Persisting and Replaying Full Tool Chains

A typical tool turn:

~~~text
U1: "Where is my order?"
A1: toolCall(id="c-42", toolName="lookupOrder")
T1: toolResult(id="c-42", status="DELIVERING")
A2: "Your order is on its way."
~~~

With `JdbcSessionRepository`, readback must preserve:

- Matching **linking IDs** between tool call and tool response.
- Each message's role/type.
- Order: User → Assistant tool call → tool response → final Assistant.
- Stable event IDs across restarts.
- Compacted views never starting on an orphaned tool response.
- Late tool results never leaking into another session.

Conversely, current `JdbcChatMemoryRepository` **filters out tool messages on write**, so you cannot use it to test full replay and blame JUnit when tool messages vanish.

### The Two Session Memory Advisors Have Different Roles

`SessionAdvisors` in Spring AI 2.1 comprises:

- **SessionTurnAdvisor:** outside the tool loop, default order **HIGHEST_PRECEDENCE + 200**. Manages ChatClient call boundaries and compaction.
- **SessionMemoryAdvisor:** inside the tool loop, default order **HIGHEST_PRECEDENCE + 1000**. Handles individual model rounds and loading/saving session data.

`returnDirect` paths or tool loops ending without another model call are handled by `SessionTurnAdvisor` per contract to persist required results. During migration, test **`call()`, `stream()`, `returnDirect`, tool-call limits, cancel, retry, and error**.

### One Session Still Requires Concurrent Request Coordination

2.1 Session docs recommend **only one active ChatClient call per session at a time**. Concurrent calls on one session can interleave events or make an in-flight tool call look like an abandoned step.

Do not treat repository `event_version` as magic that serializes concurrent model reasoning. Applications may need per-session queues, transactions/locks, or optimistic concurrency with retries, tested across two instances.

## 21. With the Same N, Two Windows Can Feed Different Prompts

Suppose history is:

~~~text
System: "You are a programming assistant."
U1: "The project uses Java 21"
A1: "Understood"
U2: "Run Gradle tests"
A2: toolCall(runTests)
T2: "BUILD FAILED"
A2-final: "One test failed"
U3: "Analyze that failure"
A3: "I will check the cause"
~~~

Slicing the **last four messages** naively yields:

~~~text
T2
A2-final
U3
A3
~~~

The Prompt lacks the `AssistantMessage` that issued the tool call, which providers can reject.

With **MessageWindowChatMemory 2.0**, if `maxMessages` cuts inside turn U2, it drops the partial turn and keeps all of U3/A3 (plus SystemMessage per policy), meaning **BUILD FAILED disappears from the window**.

With **EventFilter.lastN(4)** on a Session event log, if the cut lands in turn U2, the filter **expands backward** to UserMessage U2, retaining the tool-call/response pair and BUILD FAILED. The active view can therefore hold more than four messages/events.

| Product Requirement | Policy to Consider |
| --- | --- |
| Hard cap on messages in ChatMemory | `MessageWindowChatMemory` with turn-aware eviction |
| Keep every event for auditing | Session event log with retention |
| Keep whole turns when windowing Prompts | Turn-based `EventFilter`, never raw message slicing |
| Bound actual token spend | Budget estimator/model limits + compaction, not `maxMessages` alone |
| Long-term recall | RAG/semantic memory with authorization and source filters |
| Save storage space | Real lifecycle/TTL/deletion, not read-side filters alone |

The same N **does not guarantee identical message counts or identical replies**. Migration tests must assert **invariants** instead of demanding byte-identical Prompts.

## 22. Vector Store Is Not ChatMemoryRepository

`VectorStoreChatMemoryAdvisor` and RAG Advisors select documents by **semantic similarity**, not chronological message lists. When moving to Session Memory:

- Vector Store **does not become a SessionRepository**.
- Embeddings do not preserve full roles, tool-call IDs, or exact chronology.
- Documents may hold metadata for tenant, thread, owner, source, updatedAt, and version; enforce authorization filters before injecting into Prompts.
- **`topK`** limits retrieval count, not message windows or session logs.
- TTL, `clear`, or `delete` in ChatMemory/Session **do not automatically delete** embeddings or separate transcripts.

~~~mermaid
flowchart TD
    REQ["Tenant/user question"] --> ACL["Authenticate & authorize"]
    ACL --> SESSION["Session Memory: chronological view"]
    ACL --> SEARCH["Vector Store: semantic retrieval + metadata filter"]
    SESSION --> PROMPT["Assemble Prompt with roles & provenance"]
    SEARCH --> PROMPT
    PROMPT --> LLM["ChatModel"]
    SESSION --> RETAIN["Session retention/delete"]
    SEARCH --> VECLIFE["Vector Document lifecycle"]
    RETAIN -. "Does not auto-delete" .-> VECLIFE
~~~

If your app must support 1.x clients during transition, establish the **source of truth** for transcripts vs. semantic memory. Avoid re-indexing the same fact multiple times when copying data from legacy ChatMemory into new sessions, or retrieval will return duplicates and inflate tokens.

## 23. Comparison Checklist When Upgrading a Storage Backend

For every repository currently in use, answer completely:

| Question | If the Answer Is "Unclear" |
| --- | --- |
| Do artifacts and APIs exist in the target BOM? | Pause migration; verify dependencies |
| Is the backend/dialect supported by the target? | Do not deploy against that DB yet |
| Does the schema need migration? | Snapshot schema and write a tested upgrade script |
| Are all required message types persisted? | Run save/readback contract tests |
| Is post-migration read order accurate? | Test ordering with tied-timestamp fixtures |
| Does `SystemMessage` behave compatibly? | Test both old and new system prompt flows |
| Does eviction keep turns intact? | Test multi-turn / tool windows |
| Are all tool calls saved? | Test full tool transcript + provider compatibility |
| Does data survive restarts? | Recreate repository and read back |
| Does changing the window delete old data? | Inspect full log before and after |
| Does clear/delete affect only the right scope? | Run negative tenant/thread tests |
| Does TTL retain the same semantics? | Run clock/time backend integration tests |
| Is multi-instance access consistent? | Run stress + deterministic concurrency tests |
| Do metrics/billing/retention change? | Compare pre/post-upgrade baselines |

**Never base a rollout decision on a single "repository supported" checkmark.** Module support, message-type fidelity, dialect support, consistency, TTL, and lifecycle are independent axes.

## 24. Step-by-Step Migration Plan: Minimizing History Loss Risk

An upgrade roadmap can be structured in five phases.

### Phase A — Capture the Baseline of the Running System

1. Record Spring AI BOM, Spring Boot, Java version, starter names, and model providers.
2. Identify **which repository is actually injected**, not just what appears in config files.
3. Inspect database dialect, schema, indexes, conversation counts, and stored message types.
4. Trace how the app generates **`conversationId`** and verifies tenant/thread ownership.
5. Save **anonymized** sample histories covering U/A, `SystemMessage`, tool calls, timestamps, and metadata.
6. Measure Prompt tokens, memory read/write latency, storage bytes, and error rates.
7. Build a capability matrix and contract test suite **for the current version**.

Do not assume an auto-configured repository is in-memory if the app defines a JDBC/NoSQL bean. Conversely, after changing starters and forgetting a bean, an app can silently fall back to in-memory and **lose data on restart**.

### Phase B — Upgrade Schema Separately and Run Read-Only Tests

For **JDBC ChatMemory 1.x → 2.0**, execute the `sequence_id` migration on a data clone, start the new repository version, and read back. Allow writes from the new app only after verifying ordering and metadata.

For **MongoDB**, focus on removing reverse workarounds and checking query/index versions. For **Redis/Mongo/Cassandra**, measure actual TTL behavior on old and new versions.

**Never let two versions with incompatible schemas write simultaneously over a long transition window** without a tested bidirectional compatibility plan.

### Phase C — Migrate ChatMemory to Session Memory

If the app uses `MessageChatMemoryAdvisor` and needs a long-term path:

1. Stand up `SessionService` + `SessionRepository` on the target version.
2. Pick **`JdbcSessionRepository`** for durable storage on a supported backend.
3. Design **authorized session IDs**, event metadata, and retention policies.
4. Build an **import** pipeline for valid legacy transcripts into new sessions (if retaining history).
5. Verify roles, order, conversation IDs, `SystemMessage`, and tool-call fidelity after import.
6. Never fabricate `ToolResponseMessage` entries if legacy storage omitted them; log missing gaps explicitly.
7. Configure `SessionAdvisors` on `ChatClient` and choose appropriate `EventFilter`/compaction.
8. Re-run tests for call, stream, tools, concurrent requests, clear/delete, and Vector Store.
9. Enforce **one primary writer** per thread so both systems never double-write.

Changing **artifact dependencies** does not move rows from `SPRING_AI_CHAT_MEMORY` to `AI_SESSION_EVENT`. Data migration is an **application-level workflow** with its own transactions, mapping, and verification.

### Phase D — Shadow Testing or Canary Rollout

Select consenting test threads or synthetic fixtures to compare:

~~~mermaid
flowchart TD
    START["Authorized canary thread cohort"] --> OLD["Read history from legacy store"]
    START --> NEW["Read active view from new session"]
    OLD --> DIFF["Compare roles, order, coverage, metadata"]
    NEW --> DIFF
    DIFF --> TEST{"Invariants met?"}
    TEST -- "No" --> HOLD["Halt rollout; investigate migration"]
    TEST -- "Yes" --> CANARY["Ramp rollout gradually"]
    CANARY --> MON["Monitor errors, tokens, latency, storage size"]
    MON --> GO{"SLOs & integrity met?"}
    GO -- "No" --> HOLD
    GO -- "Yes" --> FULL["Full cutover & lock legacy writer"]
~~~

**Never mirror confidential Prompts to two model providers just for "shadowing" without authorization or legal data-processing grounds.** Shadow comparisons can rely on repository readbacks and stub `ChatModel` fixtures using synthetic data without replicating real user data externally.

### Phase E — Completing Migration and Rollback Strategy

- Set a clear cutoff for **stopping writes to the legacy store**.
- Retain backups/snapshots only for the approved retention window, not forever.
- Confirm delete/clear workflows apply to all remaining stores.
- Verify no stray legacy beans or auto-configs still activate unintentionally.
- Monitor error rates, storage growth, read latency, and Prompt tokens.
- Define pre-rollout rollback triggers: **out-of-order messages, broken tool pairs, cross-tenant leaks, schema errors, or latency SLO breaches**.
- If rolling back after Session Memory wrote new events, check whether those events can be reverse-migrated; **code rollback does not equal data rollback**.

## 25. Data Risks to Put on Your Checklist

### 25.1. Conversation ID Is a Technical Key, Not Proof of Authorization

Since 2.0, Memory Advisors require an explicit ID. While this eliminates a shared default ID, it **does not guarantee users only access their own IDs**.

Unsafe code:

~~~java
// UNSAFE: never use client-provided id without authorization.
var result = chatClient.prompt()
        .user(request.question())
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                request.conversationId()))
        .call()
        .content();
~~~

The right path:

~~~text
Authenticated principal + requested threadId
  -> Verify tenant membership and READ/WRITE ACL
  -> Resolve server-managed opaque memory/session ID
  -> ChatClient + Memory/Session Advisor
  -> Selected store + properly scoped Vector Store filter
~~~

During migration, do not collapse `memoryKey` into `userId`, email, or bare `tenantId`. One user can own multiple threads, and group threads can have multiple members. Maintain stable mappings and **per-thread/per-action** authorization.

### 25.2. Clear Does Not Automatically Wipe All Memory Sources

Clearing `ChatMemory` does not erase `SessionRepository`, Vector Stores, separate transcripts, logs, or backups. Deleting a Session does not delete Documents embedded from that conversation.

If legacy memories were migrated from `ChatMemory` to `Session Memory`, handling a user deletion request must cover **both the new store and any retained legacy stores** per your published privacy scope.

### 25.3. In-Flight Requests Can Write to the Legacy Store After Cutover

Suppose a user submits a question at time A, migration flips the thread to Session at B, and the older request finishes at C and writes to legacy `ChatMemory`. History splits across stores:

~~~text
A: Request R runs with oldChatMemory, not yet finished
B: Thread transitions to CURRENT_STORE = SESSION
C: R finishes and writes to oldChatMemory
D: Next turn reads only Session -> "loses" R
~~~

Prevent this using **version/epoch fencing** at commit boundaries and explicit migration states. Flipping a routing flag while requests are in flight is insufficient for consistency.

### 25.4. Metadata Across Stores Can Carry Sensitive Data

Newer JDBC ChatMemory puts timestamps in metadata; `SessionEvent` adds event IDs, timestamps, and session metadata. Avoid logging raw messages, tenant IDs, tokens, prompts, or tool arguments just to debug migrations. Use **low-cardinality** metrics and properly authorized audit trails.

## 26. Common Errors When Comparing and Upgrading

| Symptom | Likely Cause | Diagnostic Direction |
| --- | --- | --- |
| 2.0 fails to start on 1.x JDBC schema | Missing `sequence_id`/index | Inspect schema and upgrade notes |
| JDBC readback order changed | Timestamp ties / missing tie-breaker | Test fixtures and migration order |
| `Message.equals` fails despite identical text | New timestamp metadata attached | Compare roles/text/tool links and metadata separately |
| MongoDB order is reversed | Legacy reverse workaround still active | Remove reverse and test oldest-to-newest |
| Tool calls missing after restart | JDBC/Mongo/Cassandra ChatMemory filters tool messages | Check capability matrix; use Session JDBC if needed |
| Window holds fewer messages than `maxMessages` | Turn-boundary eviction | Test mid-turn cut points |
| Session `lastN` returns more than N events | Window expands back to turn start | Do not assert a hard upper bound on count |
| Session DB keeps growing after compaction | Compaction only alters active view | Monitor log growth and retention separately |
| 2.1 app still runs with ChatMemory | Deprecated API not removed yet | Plan migration before 3.0 |
| Session config does not show legacy history | Missing data migration | Compare separate Session and ChatMemory tables |
| Oracle/HSQLDB fails on Session JDBC | Dialect not yet supported per docs | Check version-specific support matrix |
| History lost after restart | Fell back to in-memory repository | Inspect injected repository beans |
| `ChatClient` duplicates messages in Prompt | Both Memory and Session Advisors attached, or wrong tool-loop order | Inspect Advisor chain with stub model |
| Orphaned tool results | Raw message slicing or faulty type filter | Whole-turn tests and tool ID assertions |
| Same session thread has interleaved messages | Two concurrent calls running | Serialize per session and test races |
| Token count rises after migration | `lastN` turn expansion, summaries, or extra retrieval | Measure final Prompt and token budgets |
| Cross-tenant data leak | Unchecked ID or Vector filter | Enforce ACL before repository/search |
| Cleared legacy store yet session still remembers | Two stores have separate lifecycles | Apply delete/retention across full data scope |

## 27. Comprehensive Hands-On Lab

Build a Spring AI Memory Advisor test project with **two configuration branches**: legacy `ChatMemory` and modern `Session Memory`. Use **two separate projects/test modules or two separate builds** if APIs/starters cannot coexist; do not try to import classes from conflicting versions in one build.

### Phase A — ChatMemory Baseline

1. Create `ChatMemory` with `MessageWindowChatMemory` and `InMemoryChatMemoryRepository`.
2. Wire `ChatClient` with `MessageChatMemoryAdvisor`.
3. Add history U1/A1, U2/A2, U3/A3; record message counts.
4. Set `maxMessages` small enough to cut mid-turn.
5. Verify a new `SystemMessage` replaces the older `SystemMessage`.
6. Add a tool turn (matching API fixture) and inspect integrity under eviction.

### Phase B — Repository Contract

1. Configure `JdbcChatMemoryRepository` with a PostgreSQL test container.
2. Populate a conversation with closely spaced timestamps.
3. Save and read back; assert exact ordering.
4. Test Assistant tool calls and `ToolResponseMessage`; record actual behavior per backend contract.
5. If Mongo/Redis/Cassandra are available, run the same fixture against them.
6. Verify TTL and readback ordering, including across restarts.

### Phase C — Schema Upgrade from 1.x to 2.0

1. Write fixtures using the 1.x schema/version in a test DB.
2. Snapshot row counts and determinable ordering from legacy rows.
3. Apply the reviewed `sequence_id` migration.
4. Read back with 2.0 `JdbcChatMemoryRepository`.
5. Verify message timestamp metadata can be an `Instant`.
6. Verify order, message count, and appending new messages.
7. Delete one conversation and ensure other conversations remain intact.

### Phase D — Session Memory 2.1

1. Start with `InMemorySessionRepository` to explore `SessionService` and `EventFilter`.
2. Wire `SessionAdvisors` into `ChatClient` with an authorized `sessionId`.
3. Test `EventFilter.lastN(2)` on a multi-message tool turn.
4. Verify the filter can return more than 2 events to preserve the full turn.
5. Run window/summary compaction and compare `all` log vs. `active` view.
6. Switch to `JdbcSessionRepository` and read events back after restart.
7. Verify tool-call/tool-response linking and session deletion.
8. Test two concurrent requests on the same session and choose a serialization mechanism.

### Phase E — Security, Cost, and Rollout

1. Create tenants Alpha and Beta; verify IDs cannot be spoofed.
2. Query Vector Store with authorized scope filters; confirm Beta documents never leak to Alpha.
3. During clear/migration, verify late writers cannot write to the legacy store.
4. Measure Prompt tokens before and after changing window/compaction settings.
5. Measure storage footprint across JDBC ChatMemory, JDBC Session, and Vector Store.
6. Produce a repository capability report and per-backend go/no-go decision.

### Acceptance Criteria

| Criterion | Required Evidence |
| --- | --- |
| Version support matrix | Artifact names, dialects, tool-message support |
| No lost U/A roles or ordering | Readback tests |
| No split tool pairs | Turn-boundary and Session window tests |
| No reversed MongoDB order | Backend test after removing workaround |
| Valid JDBC 2.0 schema | `sequence_id` migration test |
| Timestamp metadata handled | `Instant` and `Message` equality assertions |
| Full log vs. active view accurate | `EventFilter`/compaction tests |
| Zero tenant leaks | ACL / Vector Store negative tests |
| No split-brain writes on cutover | In-flight writer test |
| Rollback/cutover plan ready | Operational checklist and monitoring |
| Tokens not measured by message count | Calibrated real/estimated token metrics |

## 28. Self-Assessment Questions

1. How do `ChatMemory`, `ChatMemoryRepository`, and Memory Advisor differ in responsibility?
2. Why does "supports JDBC" not prove a repository stores every Message type?
3. What limitations does `JdbcChatMemoryRepository` have with `ToolResponseMessage`?
4. Why did 2.0 add `sequence_id` instead of continuing to rely solely on `ORDER BY timestamp`?
5. What risk do tied timestamps pose when backfilling `sequence_id` from 1.x rows?
6. Why might `Message.equals` tests behave differently after upgrading JDBC?
7. How can a legacy MongoDB reverse workaround cause a bug after upgrading?
8. How do ChatMemory's `maxMessages` and Session's `EventFilter.lastN` differ?
9. When a cut point falls mid-tool-turn, why must an orphaned `ToolResponseMessage` never be kept?
10. Why can a turn longer than `maxMessages` leave zero non-System messages in the window?
11. Does a Session event log lose old events after compaction?
12. How do you read the full log separately from the active view in Session Memory?
13. Why does Session Memory place two Advisors at two different positions around the tool loop?
14. Which database backends are supported by `JdbcSessionRepository` in 2.1 docs?
15. Why is migration more than swapping dependencies/starters?
16. How can an in-flight request split data across stores after cutover?
17. Does `ChatMemory.clear` delete embeddings in a Vector Store?
18. Why is a session ID not proof that the caller is authorized to view history?
19. Should you run the same contract test suite across repositories, and what must vary by capability?
20. Which tests and metrics should drive a migration go/no-go decision?

## Official References

- Spring AI 1.0 — Chat Memory: https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html
- Spring AI 1.1 — ChatClient: https://docs.spring.io/spring-ai/reference/1.1/api/chatclient.html
- Spring AI 2.0 — Chat Memory and turn-boundary eviction: https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html
- Spring AI 2.0 — Upgrade Notes (sequence_id, Mongo read order, memory advisors): https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html
- Spring AI — Chat Memory (current): https://docs.spring.io/spring-ai/reference/api/chat-memory.html
- Spring AI — Session Memory: https://docs.spring.io/spring-ai/reference/api/session.html
- Spring AI — Session JDBC Repository: https://docs.spring.io/spring-ai/reference/api/session/jdbc.html
- Spring AI — Session Event Filtering: https://docs.spring.io/spring-ai/reference/api/session/event-filter.html
- Spring AI — Session Compaction: https://docs.spring.io/spring-ai/reference/api/session/compaction.html
- Spring AI — Session ChatClient Integration: https://docs.spring.io/spring-ai/reference/api/session/chat-client.html
- Spring AI — Migrating to Session Memory: https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html
- Spring AI — Upgrading to 2.1: https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html

When reading documentation, **pick the version in the URL or version selector** matching your dependencies. A reference page is not a universal API manual: 2.1 examples must not be applied to 1.0 artifacts, and planned future backend support must not be treated as already released.

## Summary

**Comparing repository support and message eviction behavior is a semantic compatibility problem, not merely a class compatibility problem.** Spring AI 2.0 added JDBC ordering via `sequence_id` and defined ChatMemory window eviction at turn boundaries; several durable ChatMemory repositories still omit tool-call messages. Spring AI 2.1 shifts focus to Session Memory, using an append-only event log with an active view and non-destructive compaction, so the same number N can return different counts and contents than `maxMessages`. To upgrade safely, pin versions/dialects, build a capability matrix, migrate schemas, and test readback, tools, ordering, `SystemMessage`, concurrent requests, retention, and tenant authorization. Move to production only once tests against real backends verify all invariants with a viable data rollback plan — preserving accurate context while controlling privacy, cost, and consistency.
