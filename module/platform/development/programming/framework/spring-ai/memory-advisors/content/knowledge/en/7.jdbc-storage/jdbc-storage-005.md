# Ensuring Message Ordering When Reading Back Conversations

A chatbot might persist every message to a database yet display answers before questions after a restart. A more serious failure occurs when out-of-order history enters the Prompt: the model may treat an old instruction as the latest one, ignore user corrections, or misinterpret a tool-call sequence.

This lesson sits in the **JDBC Storage** chapter of **SPRING_AI_MEMORY_ADVISORS**. The goal is to understand how to guarantee that Messages are read back in the proper order—from JDBC queries and sequence assignment mechanisms to coordination with ChatMemory, ChatMemoryRepository, Advisors, and ChatClient. This knowledge also ties directly into context windows, Vector Store retrieval, consistency, privacy, and operational cost.

## 1. What Does "In the Right Order" Actually Mean?

Consider a conversation with two Q&A turns:

~~~text
1. USER:      I want Java examples.
2. ASSISTANT: I will use Java.
3. USER:      Explain Memory Advisor.
4. ASSISTANT: Memory Advisor injects history into the model request.
~~~

If the application reads back 3, 4, 1, 2, the model may treat the confirmation to use Java as newer than the question about Advisor. If it reads 1, 3, 2, 4, the link between questions and answers breaks as well.

Distinguish the following concepts:

| Ordering type | Meaning | Problem if confused |
| --- | --- | --- |
| **Ingress order** | Turn A was received by the application before turn B. | B may finish faster and be persisted before A. |
| **Logical order** | The turn sequence the product intends users and the model to see. | Relying on completion time instead of ingress order. |
| **DB write order** | When transactions write/commit Messages. | Different instances may commit out of order. |
| **Readback order** | The order returned to the UI or Prompt. | SQL missing ORDER BY produces unguaranteed ordering. |
| **Intra-turn order** | Question, intermediate response, tool call, and tool result. | A tool result can appear before its corresponding call. |

**Readback order must rely on a recorded logical order.** A SQL query cannot reconstruct the true conversation sequence if the stored data never captured the required ordering information.

### Case of two requests processed in parallel

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant A as Request A
    participant B as Request B
    participant DB as JDBC Database
    User->>A: Send prompt A first
    User->>B: Send prompt B later
    A->>A: Model processes slowly
    B->>B: Model processes quickly
    B->>DB: Write result B
    A->>DB: Write result A
    Note over DB: Commit order may be B then A
~~~

If the requirement is "keep A before B," sorting solely by completion timestamp is not enough. The application must establish logical order upon ingress or serialize each conversation onto a sequential execution lane.

## 2. SQL Principle: Without ORDER BY There Is No Guarantee

In SQL, physical row order and INSERT order are not a contract for SELECT result ordering. A query like the following does not guarantee returning Messages in conversation order:

~~~sql
-- Do not use to restore an ordered conversation:
SELECT message_id, role, content
FROM conversation_message
WHERE conversation_id = 'thread-7';
~~~

It may happen to return the expected order in one test, then shift when a new index is added, execution plans change, or pagination is introduced.

If the application tracks a `seq_no` column recording a Message's position, the query should specify ordering explicitly:

~~~sql
SELECT seq_no, role, content
FROM conversation_message
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
ORDER BY seq_no ASC;
~~~

Here `seq_no` is an ascending number **scoped to a single conversation**. Under this design, no two Messages sharing the same conversation ID may share the same `seq_no` position. Replay order is derived from this value rather than physical row placement.

**Note on Spring AI:** the `conversation_message` table and `seq_no` column in this lesson are a **custom transcript design example**, not the guaranteed default table or column names of `JdbcChatMemoryRepository`. When using the JDBC repository provided by Spring AI, verify ordered save/read behavior through the `ChatMemory` API and your actual framework version rather than assuming internal table structure.

### Why isn't created_at enough?

Many applications try using Message creation time as the sort order:

~~~sql
ORDER BY created_at ASC, message_id ASC;
~~~

Adding `message_id` as a tie-breaker makes results **deterministic** when timestamps collide, but not necessarily **logically accurate**. Two requests can land at the exact same timestamp; clocks across instances can drift; transactions can commit in a different order than timestamp generation. Random IDs carry no before–after meaning either.

When business logic requires deterministic sequencing, persist an explicit ordering key such as `seq_no` or a `(turn_no, position_in_turn)` pair. Timestamps remain valuable for display and observability, but should not be the sole arbiter of conversational meaning.

## 3. Illustrative Schema for an Ordered Transcript

A system that needs to keep complete history for display or auditing can design a dedicated transcript store, independent of ChatMemory's window policy.

| Field | Purpose |
| --- | --- |
| tenant_id | Partitions data by tenant. |
| conversation_id | Identifies the conversation thread. |
| seq_no | Position of the Message within the conversation stream. |
| message_id | Stable ID to detect duplicate writes during retries. |
| role | Role USER, ASSISTANT, SYSTEM, or TOOL per application protocol. |
| content | Text content or a reference to an authorized payload. |
| created_at | Record creation time, supporting monitoring and display. |
| turn_id, tool_call_id (when needed) | Links Messages within a turn or a tool invocation. |

The following DDL example uses **PostgreSQL**. This is a **custom application schema**, not Spring AI's default schema:

~~~sql
CREATE TABLE conversation_cursor (
    tenant_id       VARCHAR(100) NOT NULL,
    conversation_id VARCHAR(150) NOT NULL,
    next_seq        BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, conversation_id),
    CHECK (next_seq >= 1)
);

CREATE TABLE conversation_message (
    tenant_id       VARCHAR(100) NOT NULL,
    conversation_id VARCHAR(150) NOT NULL,
    seq_no          BIGINT NOT NULL,
    message_id      VARCHAR(100) NOT NULL,
    role            VARCHAR(30) NOT NULL,
    content         TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, conversation_id, seq_no),
    UNIQUE (tenant_id, conversation_id, message_id),
    CHECK (seq_no >= 1),
    FOREIGN KEY (tenant_id, conversation_id)
        REFERENCES conversation_cursor (tenant_id, conversation_id)
);
~~~

The composite primary key guarantees that no two Messages occupy the same slot in a conversation. A UNIQUE constraint on `message_id` helps catch duplicates, though it **does not automatically solve idempotency** on timeouts or retries; the application still needs rules to recognize when a request was already persisted.

For multimodal or tool Messages, a single TEXT `content` column may be insufficient. When designing a real repository, retain the metadata and linkage fields that ChatModel/Advisor need to reconstruct valid Messages.

## 4. Safe Sequence Allocation Under Concurrent Writes

A common but error-prone way to assign positions is:

~~~sql
SELECT COALESCE(MAX(seq_no), 0) + 1
FROM conversation_message
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId;
~~~

If two transactions read simultaneously, both may get `seq_no = 8`. They collide on the same position: one fails with a unique key violation or, if no constraint exists, two Messages share the same position.

To prevent this bug, the application needs a mechanism to allocate `seq_no` **atomically within the scope of a conversation ID**. One approach is locking a cursor row inside the transaction.

~~~sql
BEGIN;

-- PostgreSQL: create cursor for a new conversation, if not present.
INSERT INTO conversation_cursor (
    tenant_id, conversation_id, next_seq
)
VALUES (:tenantId, :conversationId, 1)
ON CONFLICT (tenant_id, conversation_id) DO NOTHING;

-- Hold lock on cursor until the end of the transaction.
SELECT next_seq
FROM conversation_cursor
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
FOR UPDATE;

-- Save using the next_seq just fetched: :reservedSeq.
INSERT INTO conversation_message (
    tenant_id, conversation_id, seq_no, message_id, role, content
)
VALUES (
    :tenantId, :conversationId, :reservedSeq,
    :messageId, :role, :content
);

UPDATE conversation_cursor
SET next_seq = next_seq + 1
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId;

COMMIT;
~~~

`SELECT ... FOR UPDATE`, `INSERT`, and `UPDATE` must live inside **the same transaction**. If writing fails, roll back the entire unit of work. `ON CONFLICT` is PostgreSQL syntax; other databases have their own equivalent cursor initialization and locking constructs.

This pattern ensures **sequence allocations** never collide on the same cursor, even when multiple instances share one database. However, it does not automatically guarantee request A arriving first gets allocated before B: B might acquire the lock first. To preserve ingress order, use a queue/coordinator or assign `turn_no` during a serialized ingress step.

### Writing multiple Messages in a single turn

A turn with tool calls can include:

~~~text
USER:            Look up the project version.
ASSISTANT/tool-call: Call tool to read info.
TOOL:            Result from the tool.
ASSISTANT:       The current version is ...
~~~

If these steps are saved independently and interleave with another turn, sorting solely by INSERT time can yield an incoherent history. Use a **`turn_no + position_in_turn`** pair, or allocate `seq_no` values via a sequential rule that preserves the tool-call and tool-result structure.

If a turn is still incomplete, define pending/completed states and replay rules for valid Messages rather than injecting a half-finished tool chain into the Prompt.

## 5. Ordered Readback Using JdbcTemplate

With the illustrative transcript table above, the following reader applies `ORDER BY seq_no` directly in the query:

~~~java
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderedConversationReader {

    private final JdbcTemplate jdbc;

    public OrderedConversationReader(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record StoredMessage(
            long sequence, String role, String content) {}

    public List<StoredMessage> read(
            String tenantId, String conversationId) {

        return jdbc.query("""
                SELECT seq_no, role, content
                FROM conversation_message
                WHERE tenant_id = ?
                  AND conversation_id = ?
                ORDER BY seq_no ASC
                """,
                (rs, rowNum) -> new StoredMessage(
                        rs.getLong("seq_no"),
                        rs.getString("role"),
                        rs.getString("content")
                ),
                tenantId, conversationId);
    }
}
~~~

This is a reader **for an application-built transcript store**, not a class you can drop directly into Spring AI's `ChatMemoryRepository`. If you implement `ChatMemoryRepository` yourself, you must satisfy the entire framework API contract, including Message conversion, clear, read/write semantics, session handling, and specialized payloads.

### Authorization before reading

Filtering by `tenant_id` keeps tenant data partitioned, but **`WHERE tenant_id = ?` does not replace business authorization**. The application must resolve tenant and user from the authenticated security context, verify read permission for the conversation, and only then invoke the reader. A conversation ID is a lookup key, not proof of ownership.

Using JDBC placeholders separates parameters from SQL syntax. When supporting dynamic pagination or sorting, never concatenate client-supplied column names directly into `ORDER BY` without an allowlist.

### Paginating a long history

For UI views displaying long transcripts, keyset pagination is usually cleaner than `OFFSET`:

~~~sql
SELECT seq_no, role, content
FROM conversation_message
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
  AND seq_no > :afterSeq
ORDER BY seq_no ASC
LIMIT :pageSize;
~~~

Save the last `seq_no` of the page as the cursor for the next fetch. Under concurrent deletions or updates, the application still needs to specify whether the user views a point-in-time snapshot or a live-changing history.

## 6. Connecting ChatMemoryRepository, ChatMemory, and Advisor

In Spring AI, the conceptual relationship is:

~~~mermaid
flowchart TD
    U["User sends request"] --> C["ChatClient"]
    C --> A["Memory Advisor"]
    A --> M["ChatMemory"]
    M <--> R["ChatMemoryRepository backed by JDBC"]
    R <--> DB[("Relational database")]
    A --> L["ChatModel"]
    L --> A
    A --> C
    C --> U
    DB -. "Depending on app design" .-> T[("Full transcript store")]
~~~

`ChatClient` orchestrates a model call. The Memory Advisor retrieves prior Messages from `ChatMemory`, injects them into the Prompt, and updates memory once a response arrives. `ChatMemoryRepository` handles the storage layer for a `ChatMemory` implementation.

Using a JDBC repository persists data across restarts or across multiple instances sharing one database. However, a persistent database **does not automatically repair logical order** if Messages were written out of order by the application or if threads share the same ID.

### Illustrative Spring AI configuration

The snippet below assumes a JDBC `ChatMemoryRepository` bean compatible with the Spring AI 1.x version used by your project is already configured:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConversationMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository jdbcRepository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(jdbcRepository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

Starter dependencies, datasource settings, the JDBC repository bean, and schema initialization depend on the Spring AI version in use. If the application has multiple `ChatMemoryRepository` beans at once, explicitly select the intended JDBC bean to avoid accidentally wiring an in-memory repository.

A `ChatClient` call can pass a consistent conversation identifier:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "tenant-7:user-42:thread-17";

String answer = chatClient.prompt()
        .user("Continue the Java example from the previous turn.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

The ID string here is illustrative only. A real application must generate and validate IDs against the authenticated user and tenant, preventing clients from arbitrarily reading someone else's history.

## 7. Checking Three Different Ordering Points

Even when the JDBC schema stores rows in the right order, the application can still construct a broken Prompt if the Advisor and history assembly disagree.

**Point 1 — Ordering on write.** Verify Messages carry the right `seq_no`, `turn_no`, `role`, `tool_call_id`, and conversation identifier. With the framework repository, verify through API and integration behavior rather than assuming column names.

**Point 2 — Ordering when reading ChatMemory.** Call `ChatMemory.get(conversationId)` and inspect the returned Messages. Remember that `MessageWindowChatMemory` may only return the most recent Messages by design of the window policy.

**Point 3 — Ordering inside the outgoing Prompt.** A Memory Advisor may append history either as role-bearing Messages or via a text template depending on the Advisor type. Final verification must confirm the Prompt neither swaps Messages, mixes conversations, nor duplicates history when the app manually adds history alongside an active Memory Advisor.

Testing only with "What is my name?" and seeing the LLM answer accurately **does not prove** write/read ordering is intact: the model might guess correctly or pick up facts from elsewhere.

## 8. JDBC Persistence and Message Window Are Independent Concepts

Suppose `MessageWindowChatMemory` is configured to retain only the four latest Messages:

~~~text
1. USER:      I prefer Java examples.
2. ASSISTANT: I will use Java.
3. USER:      I want to store ChatMemory with JDBC.
4. ASSISTANT: JDBC enables persistent storage.
5. USER:      Explain scalability.
6. ASSISTANT: Multiple instances can share the same database.
~~~

Once the threshold is exceeded, the window may hold only Messages 3–6. The "prefer Java" detail is no longer in `ChatMemory.get`, **even though the repository uses JDBC**.

Therefore:

- **JDBC** solves where managed data lives and how durable it is.
- **MessageWindowChatMemory** decides which window of Messages remains managed.
- **ChatMemory.get** is not inherently an API for retrieving an immutable full transcript from the start of the conversation.
- **A separate transcript store** can serve auditing or UI views needing full history, with its own retention and authorization policies.

Do not raise `maxMessages` indefinitely just to retain every fact. A Message-count window does not equate to a token limit, and re-sending the entire history increases model cost.

### Supplementing with semantic memory when needed

If an important fact has fallen outside the window, the application can retrieve it from the transcript, a structured profile store, or a **Vector Store**:

~~~mermaid
flowchart LR
    Q["New question"] --> M["ChatMemory: ordered recent turns"]
    Q --> V["Vector Store: find relevant facts"]
    V --> F["Filter by tenant, source, time, permissions"]
    M --> P["Assemble Prompt within token budget"]
    F --> P
    P --> L["ChatModel"]
    L --> A["Answer"]
~~~

A Vector Store returns results ranked by **semantic similarity**, not by the conversation's `seq_no` order. Never treat a similarity search result set as an ordered Message sequence. Place retrieved facts in a reference context section with source and timestamp metadata while preserving the proper roles of recent conversation Messages.

## 9. Multiple Instances, Retries, and Completion Order

A production application may have multiple instances accessing JDBC concurrently. Issues to inspect:

| Incident | Consequence | Mitigation |
| --- | --- | --- |
| Two instances both use MAX(seq_no)+1 | Position collision or unique key error | Allocate sequences inside a properly locked transaction |
| Request B finishes before A | Write order diverges from ingress order | Establish logical order and coordinate per conversation |
| Timeout after COMMIT followed by retry | Duplicate Message inserted | Stable idempotency key / `message_id` |
| Only part of a tool chain written | Invalid Message structure on replay | Explicit turn status and write boundaries |
| Instance A's cache is stale | Reads history different from instance B | Sync/invalidation, shared repository |
| Restart with different configuration | Different ordering or Message count read back | Align version, schema, `maxMessages`, and Advisor |

Avoid holding a database lock open **for the entire duration of waiting for an LLM response** whenever possible. Instead, the application can assign `turn_no` at ingress, save an in-progress state, and finalize the response in short transactions combined with explicit concurrency control and idempotency.

Also account for `ChatMemory.clear(conversationId)`. If request A already read history, the user clicks clear, and then A replies and writes Messages after clear, old data can reappear. To make deletion take immediate effect per product expectations, coordinate per conversation or use an epoch/version check and reject writes belonging to stale generations.

## 10. Preserving Rich Message Types and Tool Relationships

Real-world messages are not always plain text `UserMessage` and `AssistantMessage` instances. With tool-capable or multimodal ChatModels, a single turn may contain:

- `UserMessage` with user-submitted text/structured content.
- `AssistantMessage` requesting a tool call, including correlation metadata.
- `ToolResponseMessage` carrying the tool output.
- `AssistantMessage` synthesizing the final answer.

Concatenating everything into a plain `content` string can lose roles, `tool_call_id`, payload types, or internal ordering. When rebuilding the Prompt, those details can determine whether the model behaves correctly.

**When building a custom ChatMemoryRepository**, verify Spring AI's current Message contract and full round-trip serialization for every Message type. The DDL example only illustrates the `ORDER BY` problem; it is not a complete format for every Message type supported by Spring AI.

## 11. Privacy, Security, and Query Cost

Reading back history in the right order but for the wrong tenant is still a data leak. Ordering and authorization must therefore be verified together.

| Requirement | Implementation approach |
| --- | --- |
| Authentication/authorization | Extract tenant and user from the authenticated session; verify thread access |
| Data partitioning | Always scope queries by `tenant_id` and `conversation_id` |
| Logging | Never log raw transcripts, Prompts, or sensitive content in operations |
| Retention | Define policies across ChatMemoryRepository, transcripts, Vector Store, and backups |
| Performance | Maintain indexes supporting tenant/thread filters and `seq_no`; measure actual query plans |
| Model cost | Inject only necessary Messages and retrieval results into the Prompt; measure tokens |
| Prompt injection | Stored Message contents and retrieved documents remain untrusted data, never system instructions |

In the example schema, the composite primary key `(tenant_id, conversation_id, seq_no)` also supports filtering by thread and `ORDER BY seq_no`. Still, use `EXPLAIN` and real metrics to evaluate cost, since performance depends on table size, key distribution, actual queries, and DB tuning.

An accurately ordered history that is too long can exceed context limits and inflate costs. When the model only needs recent turns, fetch the last N Messages in descending order with `LIMIT N`, then reverse them into ascending order at the application layer while handling special tool or system Messages carefully.

## 12. Testing: Verifying Ordering with Real Data

To test a custom JDBC reader, intentionally insert Messages whose `seq_no` differs from INSERT order and verify readback. When using the schema from section 3, ensure a matching `conversation_cursor` row exists before inserting Messages.

Example test snippet in an environment with configured repository beans and fixture data:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;

import org.junit.jupiter.api.Test;

class OrderedConversationReaderTest {

    // Reader must be injected from a real test context.
    private OrderedConversationReader reader;

    @Test
    void readBackRespectsStoredSequence() {
        // Fixture inserted seq_no = 3, 1, 2 for thread-7.
        List<OrderedConversationReader.StoredMessage> messages =
                reader.read("tenant-1", "thread-7");

        assertEquals(
                List.of(1L, 2L, 3L),
                messages.stream()
                        .map(OrderedConversationReader.StoredMessage::sequence)
                        .toList()
        );
    }
}
~~~

This is a **test skeleton** illustrating the assertion; it cannot run standalone without a test context, reader bean, and fixtures. In true integration tests, verify transactions and database constraints as well.

At the Spring AI layer, also test publicly via `ChatMemory`:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class JdbcChatMemoryReadback {

    public static List<String> example(
            ChatMemoryRepository jdbcRepository, String conversationId) {

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(jdbcRepository)
                .maxMessages(20)
                .build();

        memory.add(conversationId, List.of(
                new UserMessage("Please use Java."),
                new AssistantMessage("I will use Java."),
                new UserMessage("Explain JDBC repository.")
        ));

        return memory.get(conversationId).stream()
                .map(message -> message.getText())
                .toList();
    }
}
~~~

This example illustrates the API path and **does not test a restart**. To verify durability and ordering across restarts, write with one `ChatMemory`, spin up a new instance/process pointing to the same JDBC repository, and inspect the Messages read back from it.

### Practical test matrix

| Scenario | Expected invariant |
| --- | --- |
| SELECT executed repeatedly on identical data | Message order remains stable |
| Out-of-order physical INSERTs | Reader still applies `ORDER BY` on the sequence key |
| Two conversation IDs sharing identical `seq_no` values | Conversations never mix |
| Two tenants sharing the same conversation ID | No Messages leak across tenants |
| Concurrent writes from multiple instances | No duplicate sequence allocation; obeys chosen logical order |
| Retry after timeout | No duplicate Message rows written |
| Application restart | JDBC reads back retained Messages in the exact same order |
| Window exceeds `maxMessages` | ChatMemory returns only in-window Messages per policy |
| Multi-message tool call | Roles and tool correlations remain intact |
| Clear while a request is in flight | Stale data does not reappear if product guarantees forgetting |
| Vector Store retrieval | Semantic facts are never masqueraded as sequential conversation turns |

## 13. Troubleshooting Common Errors

| Symptom | Cause to check | How to verify |
| --- | --- | --- |
| Reload swaps questions and answers | SQL missing `ORDER BY` or wrong sequence data | Inspect actual `SELECT` query and stored sequence key |
| Two Messages share the same `seq_no` | Two transactions ran `MAX+1` concurrently | Inspect constraints, transactions, and cursor locking |
| `AssistantMessage` appears before `UserMessage` | Written in completion order rather than logical order | Check `turn_no` and when positions are assigned |
| Reads back someone else's history | Missing tenant filter or shared ID | Audit authorization and `WHERE` clauses per thread |
| History disappears after restart | Still using in-memory repository, wrong datasource, or schema issue | Check repository bean and DB connection |
| Only recent turns remain | `MessageWindowChatMemory` capped the window | Check `maxMessages` and separate transcript store |
| Bot forgets facts even though DB has rows | Fact was evicted from ChatMemory or omitted from Prompt | Inspect `ChatMemory.get`, Advisor, and outgoing Prompt |
| Duplicate data after retry | Missing idempotency key, or history appended twice | Check `message_id` and history injection logic |
| Old Messages reappear after clear | Pre-clear request wrote after clear completed | Check epoch/version checks and concurrency handling |
| History query is slow | Missing index or fetching entire transcript | Run `EXPLAIN`, paginate, and bound Messages fetched |

## 14. Comprehensive Practice

Try building a Spring AI chatbot with `ChatClient`, `MessageChatMemoryAdvisor`, `ChatMemory`, and a JDBC `ChatMemoryRepository`. If you need to keep full history separately from window memory, add a custom transcript table as shown in this lesson.

**Phase A — Verify readback capability**

1. Create two conversation IDs and send three Q&A turns in a known sequence.
2. Call `ChatMemory.get` for each ID; record Message roles and contents.
3. Restart the application using the same database and repository config, then read the Messages back.
4. Reduce `maxMessages`, exceed the limit, and check whether older Messages remain in `ChatMemory`.

**Phase B — Verify SQL ordering and contention**

1. Create a sample transcript table with `seq_no` and a composite key on tenant/conversation/sequence.
2. Insert Messages in physical order 3, 1, 2; query with `ORDER BY seq_no` and verify output 1, 2, 3.
3. Have two transactions append Messages to the same thread concurrently and confirm no duplicate `seq_no`.
4. Simulate request A arriving first while request B finishes first; define the order the product requires.
5. Add per-thread coordination or `turn_no`/`position_in_turn` so replay obeys that order.

**Phase C — Privacy and cost**

1. Use an account from a different tenant to query the same conversation ID; verify access is denied.
2. Measure token counts and latency when the window retains 4, 12, or 20 Messages.
3. If using a Vector Store, test recalling older facts and verify tenant/source/timestamp filters.
4. Trigger `clear` while a request is in flight and verify safeguards prevent stale writes afterward.

### Self-Assessment Questions

1. Why can't you rely on INSERT order when reading back Messages?
2. How does sorting by `created_at` and `message_id` differ from sorting by an application-assigned `seq_no`?
3. What happens if two transactions both run `MAX(seq_no)+1`?
4. What does locking a cursor row per conversation ID solve, and what is still missing to preserve ingress order?
5. Why must intra-turn ordering for tool calls be distinguished from cross-turn ordering?
6. Does JDBC `ChatMemoryRepository` automatically mean retaining the complete transcript forever?
7. Why should you inspect stored data, `ChatMemory.get`, and the actual Prompt separately?
8. Why can't results from a Vector Store be treated as a sequential Message stream?
9. What race condition can occur between `clear` and an in-flight request?
10. How do authorization and `conversationId` relate to reading history in the right order?

**Key takeaway:** JDBC solves durable storage, whereas **conversation ordering** must be designed at write time and verified at read time. Persist explicit sequence keys, allocate them safely under concurrency, use `ORDER BY` when reconstructing transcripts, preserve roles and Message correlations, and verify that `ChatMemory` and the Advisor inject the intended context into the Prompt. At the same time, keep full history, `MessageWindowChatMemory` windows, and Vector Store retrieval clearly separated to avoid corrupted context, runaway cost, or unauthorized access.
