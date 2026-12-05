# Controlling Growth of Conversation Count and Storage Capacity

A prototype chatbot with a few dozen conversations usually works fine with **ChatMemory** and an in-memory repository. Yet once deployed to thousands of users, the number of conversation IDs grows daily; beyond Messages from recent turns, the system may also persist full transcripts, semantic facts in a **Vector Store**, **Session Memory** events, logs, traces, and backups. Without measuring and enforcing data lifecycles, storage costs can escalate even when each conversation retains only a small window.

This lesson belongs to the **Performance and Monitoring** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. We will design metrics tracking **active conversations, new conversations, Message counts, storage footprint, and growth rate**, practice capacity estimation, manage retention/TTL, and protect consistency during data cleanup. These principles apply to **ChatClient**, **MessageChatMemoryAdvisor**, **ChatMemoryRepository**, semantic memory via Vector Store, and the newer Session Memory architecture.

**Primary goal:** control growth **system-wide**, not merely capping a few Messages in a Prompt; lower costs while preserving privacy, retrievability, turn order, and user deletion requests.

> **Version context:** Spring AI 1.x uses `ChatMemory`/`ChatMemoryRepository` and Memory Advisors; per current Spring AI documentation, this API group is marked deprecated as of **2.1.0**, replaced by **Session Memory**. Session stores an event log and builds Prompts from an active view. This lesson covers both models and clarifies which policies are not built-in features of a repository by default.

## 1. Where Does Growth Come From?

Consider a multi-organization support application:

~~~text
Day 1:
  100 users
  150 conversations
  1,000 Messages

Day 90:
  15,000 users
  80,000 conversations
  2,000,000 Messages
  350,000 semantic memory Documents
  multiple copies of transcripts, logs, and backups
~~~

These figures are **hypothetical examples** to visualize system scale, not Spring AI benchmarks.

One `ChatClient` call can touch many stores:

~~~mermaid
flowchart TD
    USER["User sends question"] --> API["API + tenant/thread auth"]
    API --> CC["ChatClient / Advisor chain"]
    CC --> SHORT["ChatMemory: recent Messages"]
    SHORT <--> REP[("ChatMemoryRepository RAM/JDBC")]
    CC --> VSEARCH["Semantic retrieval"]
    VSEARCH <--> VECTOR[("Vector Store")]
    CC --> MODEL["ChatModel"]
    MODEL --> UI["Reply"]
    CC --> TRANSCRIPT[("Business transcript if any")]
    CC --> EVENT[("Session event log if used")]
    CC --> OBS[("Metrics, traces, audit")]
    REP --> BACKUP["Backup per policy"]
    VECTOR --> BACKUP
    TRANSCRIPT --> BACKUP
~~~

**Every storage arrow has its own growth rate and retention scope.** Looking solely at the `ChatMemory` table misses the Vector Store and transcripts; looking solely at `ChatModel` tokens will not tell you how soon disks will fill up.

### Different Types of Growth

| Growth Type | Typical Cause | Impact |
| --- | --- | --- |
| **Conversation count** | Each user spawns many threads; old threads never close or purge | More keys, metadata, indexes, and ACL rows |
| **Message count** | Every turn adds UserMessage, AssistantMessage, sometimes tool Messages | More records and read/write overhead |
| **Message payload size** | Long prompts, answers, tool JSON, and documents | Larger bytes/Message even if Message count grows slowly |
| **Session event log** | Persisting events across many turns; compaction only changes active view | Events still occupy storage without retention |
| **Vector Store** | Storing Messages or facts as embedded Documents | Vector/index growth, duplicate chunks, embedding cost |
| **Full transcripts** | UI/audit stores separate history | Same content duplicated across multiple stores |
| **Logs/traces and backups** | Storing raw data or snapshots long-term | Expanded storage and sensitive data exposure surface |

Hence you must track **counts, growth rates, sizes, and retention windows** per store, rather than a generic "memory size" metric.

## 2. Distinguish maxMessages from Retention/TTL

This is the single most critical confusion.

**MessageWindowChatMemory** caps the number of Messages retained for **a single conversation ID**. Under current Spring AI behavior, when the limit is exceeded, older Messages are evicted on **turn boundaries**, while `SystemMessage` follows preservation rules. Default `maxMessages` is typically **20** unless configured otherwise.

Example:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(20)
        .build();
~~~

This configuration does **not** enforce:

- At most **20 conversations** in the system.
- At most **20 Messages across an entire tenant**.
- Deleting a conversation after **20 days** of inactivity.
- A **20 KB** or **20,000-token** cap.
- A **20 MB** maximum total database size.
- Automatic deletion of transcripts, Vector Stores, or backups.

With **100,000 conversations** each keeping up to 20 Messages, the system can still hold roughly **2,000,000 Messages** in the `ChatMemory` store—before counting system messages, actual payload sizes, and secondary stores.

### Three Policies That Must Be Explicitly Named

| Policy | Question Answered | Example |
| --- | --- | --- |
| **Window/active view** | How much history may the model read? | Up to 20 most recent Messages |
| **Retention/TTL** | How long is data stored? | Delete threads after 90 days of inactivity per policy |
| **Quota/capacity** | How much may a tenant or system consume? | Cap threads, bytes, or tokens |
| **Compaction** | How to shorten context while keeping key meaning? | Summarize older turns, preserving provenance |
| **Archival** | Can data move to cheaper storage? | Store transcripts with restricted access |
| **Deletion** | On delete request, which stores must purge? | ChatMemory, transcripts, Vector Store, caches, backups per policy |

A 20-Message window can persist indefinitely **without TTL/cleanup**; conversely, a 30-day transcript can hold thousands of Messages even if the active Prompt only loads 10.

### Session Memory Makes Distinguishing Log and View Even More Important

In Spring AI 2.1, Session Memory stores **SessionEvent** records in an event log and builds an **active view** for Prompts. **EventFilter**, compaction, or turn limits shorten what gets loaded into the model, yet **do not automatically delete old events from the log**. Thus a session can have a small Prompt while its event log keeps growing over time.

**Conclusion:** to control storage capacity, apply retention to the **underlying data stores**, not just a context-window setting.

## 3. Minimum Metrics to Track

A useful dashboard answers at least four questions:

1. **How many conversations exist?**
2. **How many new conversations and Messages arrive daily?**
3. **How many bytes does the data occupy?**
4. **At the current rate, when will storage/quotas hit capacity?**

| Metric | Unit | Meaning |
| --- | --- | --- |
| conversations_total | conversation | Total non-deleted threads per application policy |
| conversations_active | conversation | Threads active within the defined time window |
| conversations_created_daily | conversation/day | Thread creation rate |
| conversations_deleted_daily | conversation/day | Thread cleanup/deletion rate |
| messages_stored_total | Message | Message volume in the measured store |
| messages_added_daily | Message/day | Rate of conversational data generation |
| avg_messages_per_conversation | Message/conversation | Message density |
| p95_messages_per_conversation | Message/conversation | Inspects distribution tail, spots outlier threads |
| avg_bytes_per_message | byte/Message | Average serialized payload size |
| storage_bytes | byte | Actual size of tables, indexes, or collections |
| storage_growth_bytes_per_day | byte/day | Net growth after new writes and cleanup |
| retention_backlog | conversation/Message | Expired items awaiting purge |
| deletion_failure_rate | ratio | Frequency of cleanup job failures |
| memory_read_latency | duration | History load time by conversation ID |
| memory_write_latency | duration | Message append/write time |
| prompt_tokens | token | Context size sent to ChatModel |
| vector_documents_total | Document | Items indexed in Vector Store |
| embedding_write_rate | Document/day | Semantic memory generation rate |
| retrieval_latency | duration | Similarity search latency |

**Every metric needs a strict definition:** does "active" mean activity in 24 hours, 7 days, or 30 days? Does "deleted" mean soft-deleted, cleared from `ChatMemory`, or purged from every store? Does "storage bytes" mean payload only or indexes/backups too? If teams measure differently, dashboards may report "shrinking storage" while copies linger in the Vector Store.

### Distributions Matter More Than Averages

A tenant with 10,000 tiny threads and one massive transcript thread can show a low **average** yet still suffer slow reads and high costs. Monitor percentiles or size buckets:

~~~text
0–10 Messages
11–50 Messages
51–200 Messages
201–1,000 Messages
Over 1,000 Messages
~~~

These buckets are examples for tracking **transcript/event stores**, not default `MessageWindowChatMemory` thresholds. Do not assume each conversation in `ChatMemory` can retain arbitrary Message counts when a 20-message window is active.

## 4. Never Turn conversationId into a Metric Label

Micrometer/Prometheus rely on **tags/labels** to slice metrics. Putting `conversationId` in a label creates **one time series per conversation**:

~~~text
WRONG:
  chat_memory_messages{conversation_id="A", user_id="Lan"} 8
  chat_memory_messages{conversation_id="B", user_id="Lan"} 7
  chat_memory_messages{conversation_id="C", user_id="Minh"} 15
  ... millions more series

BETTER:
  app_memory_ops_total{operation="read", outcome="success"}
  app_memory_ops_total{operation="write", outcome="error"}
  app_memory_storage_bytes{backend="jdbc"}
~~~

This protects **performance and privacy simultaneously**:

- Conversation IDs, user IDs, and emails are **high-cardinality values**; dynamic labels explode time-series counts, RAM, and monitoring costs.
- Identifying labels also leak into dashboards, metric queries, alerts, and exports.
- Replace them with **small, controlled value sets** such as operation, backend, outcome, and policy tier.

For per-tenant tracking, maintain an **access-controlled per-tenant quota/capacity summary table in the database**, or emit aggregated metrics for a bounded, configured tenant group. **Never use raw `tenantId` as a Prometheus label by default** when tenants are numerous or dynamic.

### Distinguish Metrics from Traces

Spring AI provides observability for `ChatClient`/Advisor, `ChatModel`, `EmbeddingModel`, and `VectorStore` via Micrometer/Spring Boot. Observations measure call durations and select parameters, yet **they do not automatically act as a capacity monitor across all memory stores**.

In practice, combine:

1. **Built-in observations** for `ChatClient`/`ChatModel`/`VectorStore` latency.
2. **Application metrics** for conversation counts, Messages, cleanup, and quotas.
3. **Database metrics** for table sizes, indexes, connections, and I/O.
4. **Access-restricted audit/traces** to investigate specific requests without placing sensitive data in labels.

Never log verbatim `UserMessage`, `AssistantMessage`, Prompts, tool results, or retrieved Documents into metrics or traces by default.

## 5. Storage Capacity Estimation Formula

Each store has a different record footprint. Start with a simple budgeting model:

~~~text
messagesPerDay = turnsPerDay × storedMessagesPerTurn

rawBytesPerDay = messagesPerDay × avgSerializedMessageBytes

estimatedStoragePerDay =
    rawBytesPerDay × storageOverheadFactor

estimatedLiveStorage =
    estimatedStoragePerDay × retentionDays
~~~

Where:

- **turnsPerDay:** completed Q&A turns per day, not failed HTTP requests.
- **storedMessagesPerTurn:** usually `UserMessage` plus final `AssistantMessage`, though tool calls or `SessionEvent`s can increase this.
- **avgSerializedMessageBytes:** UTF-8 bytes or actual persisted payload size, not character count.
- **storageOverheadFactor:** factor for indexes, metadata, page/row overhead, versions, or replicas—must be measured in practice.
- **retentionDays:** effective retention duration assuming cleanup operates reliably.

This is an **approximation model**, not a physical disk measurement. Databases often retain allocated pages after `DELETE` and maintain WAL/redo logs, vacuum overhead, replicas, and snapshots; Vector Stores also add vector dimensions, index structures, and Document text.

### Hypothetical Numerical Exercise

Assume:

~~~text
50,000 completed turns / day
2 Messages written / turn
Average 2 KB serialized data / Message
Assumed overhead factor: 1.5
Retention: 30 days

New Messages/day = 50,000 × 2 = 100,000
Payload/day = 100,000 × 2 KB ≈ 200 MB
Estimated post-overhead/day ≈ 300 MB
30-day live storage ≈ 9 GB
~~~

Retaining **180 days** instead of 30 days at the same rate grows the estimate to roughly **54 GB**. That covers only the **selected Message store**, before adding Vector Stores, event logs, transcripts, backups, WAL, replicas, or growth headroom.

**Important:** a 30-day retention setting does not make older writes vanish automatically. The formula assumes cleanup executes correctly and steadily; otherwise storage approaches total cumulative writes since launch.

## 6. Conversation Count and Message Count Grow at Different Rates

Suppose a product creates 1,000 new threads daily, yet only 100 remain active after a week. Without closing or deleting stale threads, **conversation key count** climbs rapidly even though most threads are idle.

A simple projection:

~~~text
threadsEndOfDay =
    threadsStartOfDay
    + createdToday
    - deletedToday
    - physicallyArchivedToday
~~~

If "archived" merely flips a status flag while data stays in the primary store, **do not subtract `archivedToday` from total storage**. Distinguish threads **visible to users**, **active** threads, **stored** threads, and **physically deleted** threads.

### Measure by Cohort

A helpful analysis groups threads by **creation month** and checks how many remain active after 7, 30, and 90 days:

| Cohort Group | Purpose |
| --- | --- |
| New conversations today | Assess data generation velocity |
| Inactive for 7 days | Identify candidates for inactive state |
| Inactive for 30 days | Forecast retention/archival volume |
| Inactive for 90 days | Reconcile against retention and compliance policy |
| Long-lived active threads | Spot ultra-long threads needing compaction or splitting |

Never delete a thread solely because it is "inactive" if product rules, laws, or contracts require longer retention. Retention is a **business and legal policy**, not just a cron job.

## 7. Measuring Conversations via Application Business Data

Do not assume `ChatMemoryRepository` provides full statistics **by tenant, user, creation time, last activity, and deletion state**. Those attributes typically belong in an **application-managed thread table**.

Example **application-designed** PostgreSQL schema, not the built-in `JdbcChatMemoryRepository` schema:

~~~sql
CREATE TABLE chat_thread (
    tenant_id          UUID NOT NULL,
    thread_id          UUID NOT NULL,
    memory_key         UUID NOT NULL UNIQUE,
    status             VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
    created_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_activity_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    retention_until    TIMESTAMPTZ,
    policy_version     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, thread_id)
);

CREATE INDEX idx_chat_thread_retention
ON chat_thread (retention_until, status);

CREATE INDEX idx_chat_thread_activity
ON chat_thread (status, last_activity_at);
~~~

A multi-tenant system also needs membership/actor permission tables and authorization checks before resolving `memoryKey`. This table illustrates only **lifecycle/capacity tracking**, not a full ACL solution.

### Example Aggregation Queries

~~~sql
-- Total managed threads by status.
SELECT status, COUNT(*) AS thread_count
FROM chat_thread
GROUP BY status;

-- Threads active in the last 7 days.
SELECT COUNT(*) AS active_7d
FROM chat_thread
WHERE status = 'ACTIVE'
  AND last_activity_at >= CURRENT_TIMESTAMP - INTERVAL '7 days';

-- New threads per day (PostgreSQL).
SELECT DATE_TRUNC('day', created_at) AS day_bucket,
       COUNT(*) AS created_count
FROM chat_thread
WHERE created_at >= CURRENT_TIMESTAMP - INTERVAL '30 days'
GROUP BY DATE_TRUNC('day', created_at)
ORDER BY day_bucket;

-- Threads due for cleanup per retention policy.
SELECT COUNT(*) AS retention_backlog
FROM chat_thread
WHERE status = 'ACTIVE'
  AND retention_until IS NOT NULL
  AND retention_until < CURRENT_TIMESTAMP;
~~~

Avoid running heavy aggregate queries directly every time someone opens a dashboard. On very large tables, aggregate periodically into a capacity snapshot table and use lower-frequency sampling.

**Never count threads via `COUNT(DISTINCT conversationId)` on every Prompt.** It is expensive at scale and fails to capture lifecycle metadata or ACLs.

## 8. Measuring Physical Storage Instead of Only Counting Rows

In PostgreSQL, functions like **`pg_relation_size`** and **`pg_total_relation_size`** measure allocated storage for a relation. Example on an **application-owned business table**:

~~~sql
SELECT
    pg_size_pretty(
        pg_total_relation_size('public.chat_thread')
    ) AS total_with_indexes,
    pg_total_relation_size('public.chat_thread')
        AS total_bytes;
~~~

Distinguish clearly:

- **Payload bytes:** total size of serialized data.
- **Table bytes:** relation space allocated by the database.
- **Index bytes:** index overhead speeding up queries.
- **Total relation bytes:** table, indexes, and auxiliary storage per PostgreSQL semantics.
- **Database/cluster bytes:** all tables, WAL, replicas, backups, and filesystem overhead.

Measure via **metrics/SQL native to your deployed backend**—never assume Redis, MongoDB, or cloud Vector Stores use PostgreSQL SQL functions.

Do not grant an exporter excessive production DB privileges just to scan raw Messages. A statistics service should read **authorized aggregate metrics**.

## 9. Micrometer: Measuring Memory Operations Without High-Cardinality Metrics

You can build a component timing and counting `ChatMemory` calls. Example decoupled from `ChatClient`, using Micrometer's **`MeterRegistry`**:

~~~java
import java.util.function.Supplier;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class MemoryOperationMetrics {

    public enum Operation {
        READ, WRITE, CLEAR
    }

    private final MeterRegistry registry;

    public MemoryOperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(
            Operation operation,
            String backend,
            Supplier<T> action) {

        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return action.get();
        }
        catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("app.memory.operation.duration")
                    .tag("operation", operation.name().toLowerCase())
                    .tag("backend", backend)
                    .tag("outcome", outcome)
                    .register(registry));

            Counter.builder("app.memory.operation.total")
                    .tag("operation", operation.name().toLowerCase())
                    .tag("backend", backend)
                    .tag("outcome", outcome)
                    .register(registry)
                    .increment();
        }
    }
}
~~~

**Notes:**

- **`backend`** must come from a small server-controlled value set such as `"jdbc"`, `"redis"`, or `"in_memory"`; never accept dynamic connection URLs or arbitrary request strings.
- Never attach **`conversationId`, `userId`, `tenantId`, or Message contents** as tags.
- Catching `RuntimeException` is a simplified rule; production systems should also classify timeouts/cancellations, checked errors, and appropriate outcomes.
- The Timer measures the passed-in **`action`**; it does not automatically instrument all Memory Advisors if placed at the wrong call site.

A service might use it like this:

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class MeasuredMemoryReader {

    private final ChatMemory memory;
    private final MemoryOperationMetrics metrics;

    public MeasuredMemoryReader(
            ChatMemory memory,
            MemoryOperationMetrics metrics) {
        this.memory = memory;
        this.metrics = metrics;
    }

    public List<Message> get(String authorizedConversationId) {
        // Business layer must verify authorization before calling get().
        return metrics.record(
                MemoryOperationMetrics.Operation.READ,
                "jdbc",
                () -> memory.get(authorizedConversationId)
        );
    }
}
~~~

If `ChatClient` uses **`MessageChatMemoryAdvisor` calling `ChatMemory` directly**, traffic bypasses `MeasuredMemoryReader`. To instrument the entire Advisor path, use an **instrumented `ChatMemory`/repository wrapper**, a suitable custom Advisor, or built-in observations alongside backend metrics. Never inspect a service-level metric and assume it covers every `memory.get` call.

### Never Let Metrics Break Business Logic

In production, monitoring must not become a failure point that breaks `ChatMemory`, unless compliance/chargeback policy mandates strict audit persistence per transaction. Explicitly design fallback behavior when metric exporters slow down or registries fail.

## 10. Conversation Count Gauges: Avoid COUNT(*) on Every Scrape

A Micrometer `Gauge` is polled on the monitoring system's scrape interval. If a `Gauge` executes **`SELECT COUNT(*)`** on a large table per scrape, multiple instances and dashboards can accidentally overload the database.

A better approach **periodically refreshes an in-memory snapshot** and lets the `Gauge` read that snapshot cheaply:

~~~java
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ConversationCapacityMetrics {

    private final JdbcTemplate jdbc;
    private final AtomicLong activeCount = new AtomicLong(0);
    private final AtomicLong expiredCount = new AtomicLong(0);

    public ConversationCapacityMetrics(
            JdbcTemplate jdbc,
            MeterRegistry registry) {
        this.jdbc = jdbc;

        Gauge.builder(
                "app.chat.conversations.active",
                activeCount,
                AtomicLong::doubleValue)
                .register(registry);

        Gauge.builder(
                "app.chat.conversations.expired_pending",
                expiredCount,
                AtomicLong::doubleValue)
                .register(registry);
    }

    @Scheduled(fixedDelay = 60_000)
    public void refresh() {
        Long active = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM chat_thread
                WHERE status = 'ACTIVE'
                """,
                Long.class);

        Long expired = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM chat_thread
                WHERE status = 'ACTIVE'
                  AND retention_until IS NOT NULL
                  AND retention_until < CURRENT_TIMESTAMP
                """,
                Long.class);

        activeCount.set(active == null ? 0 : active);
        expiredCount.set(expired == null ? 0 : expired);
    }
}
~~~

**Distinguish metrics from the source of truth:**

- The Gauge above is only a **periodic snapshot**; it lags behind by the schedule interval and query time.
- If `refresh` fails, the stale prior value persists. Add a separate metric for **last successful refresh timestamp** and alert on stale readings.
- Multiple instances sharing one database would all run the query. Large deployments should consider a **dedicated single aggregator** or summary table.
- Thread counts from a business table are not physical Message counts in `ChatMemoryRepository`.
- **`@Scheduled`** requires enabling scheduling in Spring Boot/Spring Framework; the snippet does not enable the scheduler by itself.
- On large tables, measure query plans/latency rather than assuming `COUNT(*)` stays cheap forever.

### With Very Many Tenants

You can maintain a **`capacity_daily` table** keyed by `(tenant_id, date_bucket)` in an ACL-protected database; admin dashboards query per-tenant aggregates after checking permissions. With tens of thousands of tenants, never push every raw `tenantId` into a dynamic Prometheus label.

When alerting by tier, use tiers or capacity buckets with a **bounded value set**. Granular per-tenant numbers belong in an authorized summary table, not millions of metric series.

## 11. Design the Lifecycle Before Running Cleanup

A retention policy requires more rules than "delete every conversation older than 30 days".

**Questions you must answer:**

1. Does expiration count from **creation time**, **last activity**, or **last user retention request**?
2. Do multi-member group threads have different retention than personal threads?
3. Are there exceptions for audit logs or regulatory requirements?
4. Do users have the right to **export data** before deletion?
5. Once a thread is closed, can its contents still be loaded into Prompts?
6. Can a deleted thread be recreated with the same ID?
7. Which **ChatMemory, transcripts, Vector Store, Session event log, caches, logs, and backups** must be purged?
8. Delete immediately, or transition through a retryable **DELETING** state?
9. Could an active stream or tool call write data back during cleanup?
10. Does the store support native TTL, or must the application run cleanup?

An illustrative policy table:

| Conversation Type | Hypothetical Retention | After Expiration | Exceptions |
| --- | --- | --- | --- |
| Unauthenticated guest session | 1 day | Delete temporary data | Per product requirements |
| Personal chat | 90 days of inactivity | Close and delete per workflow | If user opts into longer retention |
| Organization project chat | 180 days after closure | Archive or delete | Per governance policy |
| Audit-required chat | Per verified obligation | Access-controlled retention store | Legal hold or statutory period |
| Test conversations | 7–30 days | Purge test data | Must contain zero production data |

**Durations are product examples, not legal mandates or Spring AI defaults.** Real policies must be approved for storage purpose, deletion rights, and product requirements.

### "Inactive", "Archived", and "Deleted" Are Three Different States

~~~text
ACTIVE:
  Allowed to send Messages per policy.

INACTIVE:
  No recent activity; history may still be readable.

ARCHIVED:
  Chat closed; data may have moved to long-term storage.

DELETING:
  Purging across multiple stores; must block conflicting new requests.

DELETED:
  Completed deletion steps within the committed scope.
  Minimal audit records may remain if permitted by policy.
~~~

**Marking one row `DELETED` does not prove every byte has vanished.** If copies remain in the Vector Store, snapshots, or backups, report the true status and handled scope honestly.

## 12. Backend TTL: Capabilities and What Must Be Verified

Some repositories offer storage-level expiration for records or keys:

- **InMemoryChatMemoryRepository** lives in-process and provides no durability across restarts.
- **JdbcChatMemoryRepository** uses a relational database; per-tenant/thread lifecycles are typically managed by the application/DB.
- **RedisChatMemoryRepository** offers a **`timeToLive`** option in supported versions.
- **MongoChatMemoryRepository** supports **`ttl`** configuration and corresponding index creation.
- **SessionRepository** retains an event log per its own contract; active views/compaction are not TTL.

Never assume TTL shares identical semantics: backends may expire by **key**, **Message/Document**, **creation time**, or **update time**. Expiration may also run asynchronously.

| Question to Verify | Risk |
| --- | --- |
| Does TTL refresh on read or only on write? | Frequently read threads still expire, or linger too long |
| Does it expire the whole key or individual Messages? | History may become partial/corrupted |
| Does expiration clean up ACL/thread metadata? | Orphan IDs or secondary retrieval paths remain |
| Is the Vector Store purged alongside it? | Semantic memories outlive ChatMemory |
| How long do replicas and backups retain copies? | Deletion expectations mismatch reality |
| How do TTL changes on deploy affect existing keys? | Conversations unexpectedly expire or persist |

Without **integration tests against the real backend** answering these questions, enabling TTL alone cannot be considered a complete retention strategy.

## 13. Multi-Store Cleanup: State, Retries, and Idempotency

This single call:

~~~java
chatMemory.clear(conversationId);
~~~

applies only to that **specific `ChatMemory` instance**. It **does not automatically delete** business transcripts, Vector Stores, Session logs, backups, or data already transmitted to ChatModel providers.

A multi-store workflow might look like:

~~~mermaid
flowchart TD
    POLICY["Valid retention/delete request"] --> ELIGIBLE["Find due threads, not on hold"]
    ELIGIBLE --> MARK["Transaction: ACTIVE to DELETING, bump version"]
    MARK --> REJECT["Block new requests and stale commits"]
    REJECT --> MEMORY["Delete ChatMemory or Session via API"]
    MEMORY --> VECTOR["Delete Documents and embeddings by ID"]
    VECTOR --> TRANSCRIPT["Delete transcript and cache per policy"]
    TRANSCRIPT --> VERIFY["Verify primary stores"]
    VERIFY --> DONE["Mark DELETED, write minimal audit"]
    MEMORY -. "Error" .-> RETRY["Bounded idempotent retries"]
    VECTOR -. "Error" .-> RETRY
    RETRY --> MEMORY
~~~

This is a **proposed business architecture**, not an automatic Spring AI distributed transaction across JDBC, Redis, Vector Stores, and external vendors.

### Why Is DELETING Necessary?

If a worker deletes Messages while a stream is still running, that stream can finish and **write Messages back after `clear`**. Setting `DELETING` beforehand helps:

- Reject **new** requests that violate policy.
- Increment **`epoch/version`** to detect stale in-flight requests trying to commit.
- Allow retries when one backend temporarily fails.
- Track progress and errors per data store.

However, epoch and authorization checks must use proper synchronization/transactions at commit time. **A single check at request start is insufficient** to block a request that began before cleanup started.

### Never Write Speculative DELETE SQL Against Spring AI-Managed Schemas

Schemas and message layouts evolve across repository types and versions. **Do not issue raw `DELETE` statements against guessed table/column names** if your application does not own and control that contract. Prefer `ChatMemory.clear`, `SessionService`, or supported repository APIs, and verify results.

For **application-owned `chat_thread` or transcript tables**, design dedicated SQL and transactions. Confirm exactly which stores are purged from actual runtime configuration rather than guessing from class names.

## 14. Batch Cleanup to Avoid Long Database Locks

A cleanup job deleting hundreds of thousands of conversations in one giant transaction causes lock contention, WAL spikes, replication lag, and slow user requests. Prefer **bounded batches**, durable progress checkpoints, and frequent small runs.

A workflow might include:

1. Select a batch of due threads using `retention_until` and an appropriate index.
2. Verify threads are not under legal/retention hold.
3. Mark `DELETING` and increment `policy_version` inside a transaction.
4. Commit quickly before calling external stores.
5. Delete using application-tracked `memoryKey` and Document IDs.
6. Update step status; retry on connection drops or timeouts.
7. Verify completion across committed scopes and mark `DELETED`.

On PostgreSQL, **`FOR UPDATE SKIP LOCKED`** prevents multiple workers from claiming the same locked rows:

~~~sql
-- Query on application-owned chat_thread table.
-- Run in a transaction, then update status before committing.
SELECT tenant_id, thread_id, memory_key, policy_version
FROM chat_thread
WHERE status = 'ACTIVE'
  AND retention_until IS NOT NULL
  AND retention_until < CURRENT_TIMESTAMP
ORDER BY retention_until
LIMIT 100
FOR UPDATE SKIP LOCKED;
~~~

**Running `SELECT` and committing without changing state** lets another worker claim the same rows once locks release. Claim rows atomically via transaction/row version. If the workflow calls a Vector Store over the network, **never hold a DB transaction open** during that remote call.

### Legal Hold and Retention Exceptions

The schema in section 7 lacks a hold field. If needed, add it via migration on your **application-owned table**:

~~~sql
ALTER TABLE chat_thread
ADD COLUMN legal_hold BOOLEAN NOT NULL DEFAULT FALSE;

-- When claiming for cleanup:
-- AND legal_hold = FALSE
~~~

When a user deletion request coincides with a legal retention obligation, apply **verified organizational policy** and communicate accurately which parts can be deleted. Never invent legal exceptions from a technical example.

### Tracking Cleanup Job State

A dedicated job table might track:

~~~text
job_id
tenant_id
thread_id
memory_key
policy_version
status = PENDING | IN_PROGRESS | RETRY | COMPLETED
attempt_count
next_attempt_at
last_error_code
created_at
finished_at
~~~

Never record verbatim Message text in `last_error_code`. Jobs must be **idempotent**, so retrying deletion on an already-removed Document or empty `memoryKey` neither throws business errors nor deletes another thread's data.

## 15. DELETE Does Not Immediately Shrink Disk Usage

Relational databases mark deleted rows reusable for future writes without immediately shrinking data files. PostgreSQL uses `VACUUM` alongside page management, WAL, and replication; space returned to the filesystem depends on maintenance operations.

With a Vector Store, after deleting Documents you may still wait for:

- Removing or updating nodes inside approximate nearest-neighbor indexes.
- Backend garbage collection/compaction cycles.
- Replica updates and query consistency convergence.
- Separating "no longer retrievable" time from "physical storage reclaimed" time.
- Snapshot, backup, and replica retention windows.

Hence measure these together:

| Metric | What It Reveals |
| --- | --- |
| live_records | Active records currently in force |
| expired_pending | Records awaiting cleanup |
| delete_success_rate | Whether cleanup jobs succeed |
| allocated_storage_bytes | Bytes currently allocated by the store |
| reclaimable_storage_bytes | Space available for reuse or reclamation, if backend reports it |
| query_no_longer_returns_deleted | Data is no longer retrievable within test scopes |
| replica_lag/compaction_lag | Why bytes/Documents have not dropped immediately |

**Do not assume cleanup failed just because file size has not dropped immediately**, yet never claim full deletion solely because `ChatMemory.get` returns empty while the Vector Store and transcripts still hold records.

## 16. Vector Stores Have Their Own Growth Rate

Semantic memory may store:

- Older Messages embedded for semantic recall.
- User-confirmed preferences/facts.
- Summaries of decisions or conversation turns.
- Internal documents split into chunks.

If every Message is embedded without deduplication, **Document counts keep climbing on every turn**, even after `MessageWindowChatMemory` evicts older Messages from its window.

### Basic Vector Size Formula

~~~text
rawVectorBytes =
    documentCount × embeddingDimensions × bytesPerDimension

estimatedVectorStorage =
    rawVectorBytes
    + metadataBytes
    + sourceTextBytes
    + indexOverheadBytes
    + replicaAndSnapshotBytes
~~~

For example, storing 1,536-dimension float32 vectors:

~~~text
1 vector:  1,536 × 4 = 6,144 bytes
100,000 vectors: roughly 614 MB raw coordinates
1,000,000 vectors: roughly 6.1 GB raw coordinates
~~~

This covers only **decimal float32 coordinate size**, excluding metadata, text, ANN indexes, replicas, and backend formats. Some Vector Stores use other numeric types/precisions, so measure actual usage on your chosen provider.

### Metrics for Vector Stores

| Metric | Purpose |
| --- | --- |
| vector_documents_total | Retrievable Document count |
| embeddings_created_daily | Write volume requiring embeddings |
| index_storage_bytes | Index size, if exposed by backend |
| avg_chunks_per_source | Detects over-aggressive chunking |
| duplicate_document_rate | Detects duplicate ingestion |
| deleted_documents_pending | Tracks incomplete deletions |
| retrieval_latency_p95 | Index impact on search latency |
| no_hit_rate | Searches returning zero results |
| stale_memory_rate | Retrieved memories that are outdated |
| unauthorized_results_count | Must equal 0 in ACL test suites |

**`topK` does not cap Documents stored in the index.** `topK` only limits how many results a single search query requests.

### Curbing Semantic Memory Growth

- Store only **facts approved for long-term retention**; avoid indexing every speculative assistant sentence.
- Never generate embeddings on individual streaming deltas.
- Attach `sourceId`, `tenant`, `scope`, `owner`, `updatedAt`, and `version` to support lifecycle management.
- Use stable fact identifiers to replace or delete prior versions when users update preferences.
- Deduplicate Documents, overlapping chunks, and redundant passages.
- Persist Document/vector IDs at write time so deletion hits the **exact scope**.
- Measure retrieval quality rather than hoarding everything and cranking up `topK`.

A Document with a high similarity score can still be stale or unauthorized. Keeping less data with **clear provenance and authorization** usually beats endlessly inflating embeddings.

## 17. Quotas: Preventing Growth Before Data Is Written

Retention cleans up existing data. **Quotas** prevent unbounded creation in the first place.

| Per-Tenant/Thread Quota | Hypothetical Value | Enforced At |
| --- | --- | --- |
| max_active_conversations | 5,000 threads | Creating new thread |
| max_new_conversations_per_day | 300 threads/day | Creating thread |
| max_stored_bytes | 10 GB | Writes/imports and capacity ledger |
| max_message_size | 64 KB text | Receiving new Message |
| max_vector_documents_per_thread | 1,000 Documents | Indexing |
| max_retrieval_topK | 10 | Building `SearchRequest` |
| max_context_tokens | By model and tier | Before `ChatModel` |
| max_parallel_streams | 2–5 per user | Starting stream |

Values are **business examples**, not Spring AI defaults.

### Quotas Must Stay Accurate Under Multi-Instance Writes

If a tenant sits at 4,999/5,000 threads, two concurrent requests can both pass `SELECT COUNT(*)` and both `INSERT`. A non-atomic check can yield 5,001 threads.

Possible solutions:

- **Quota ledger/counter** updated inside the thread-creation transaction.
- Locks/compare-and-swap or appropriate DB constraints.
- **Idempotency keys** so retries never spawn extra threads.
- Quota reconciliation against actual counts after partial failures.

Never use an in-JVM `AtomicLong` as the primary quota guard in a multi-instance cluster.

### Never Arbitrarily Delete Data When Hitting Quota

You can reject creating new threads, prompt the owner to archive older threads, reduce newly indexed memories, or upgrade capacity plans per policy. **Never delete another user's conversations** or weaken access controls just to stay under a threshold.

Shrinking the **Prompt window** reduces tokens but does not shrink physical database storage. Pick the right control for the right quota.

## 18. Capacity Planning: Forecasting When Limits Will Be Hit

Suppose a store has an **80 GB** budget and currently uses **50 GB**; over the past 14 days, average net growth after cleanup is **0.75 GB/day**.

~~~text
headroom = 80 - 50 = 30 GB

daysToLimit = 30 / 0.75 = 40 days

If adding a 10 GB safety buffer:
usableHeadroom = (80 - 10) - 50 = 20 GB
daysToSafetyLimit ≈ 26.7 days
~~~

This is a **simplified linear forecast**. In reality, growth fluctuates with onboarding, campaigns, usage cycles, incidents, compaction, and batch imports.

Inspect **7-day and 30-day rolling averages**, daily percentiles, and per-store net growth rates. Never base long-term forecasts on a single spike day.

### A Reasonable Alert Set

| Alert | Meaning | Suggested Response |
| --- | --- | --- |
| Storage > 70% of budget | Early warning | Review growth and backlogs |
| Storage > 85% | High risk | Check retention, initiate scaling plan |
| Days-to-capacity < 30 | Preparation needed | Re-forecast by cohort and quota |
| Cleanup backlog rising 3 days straight | Cleanup falling behind | Check errors, batch sizes, throughput |
| Abnormal delete failure rate | Expired data may linger | Investigate backend and retries |
| Memory read p95 rising | Query performance degrading | Inspect indexes, thread sizes, I/O |
| Vector index bytes surging | Possible duplicate chunks/embeddings | Audit deduplication and ingestion |
| Metric snapshot stale | Dashboard no longer reflects reality | Restore aggregator before making decisions |

**Thresholds are illustrative.** Tune thresholds to infrastructure provisioning lead times, SLOs, incident workflows, and observed growth rates. Never auto-delete unexpired data merely because storage crossed 85%.

### Distinguish Gross Growth from Net Growth

~~~text
grossWritesPerDay = all newly written data
deletionsPerDay = expired data purged
netGrowthPerDay = actual growth after writes, purges, and backend effects
~~~

If gross writes are 1 GB/day while cleanup removes only 0.3 GB/day, valid volume keeps growing. Even if cleanup "deletes 1 GB of payload", if the database has not reclaimed physical pages, **net allocated growth** still diverges from payload estimates.

A good dashboard therefore tracks both **logical data size** and **physical allocated size**, not a single generic GB chart.

## 19. Monitoring Latency as Data Volume Grows

Storage is a capacity concern, yet data growth also impacts **latency and cost** on every `ChatClient` turn:

~~~text
1. Authenticate tenant/user and authorize thread access.
2. ChatMemory.get(conversationId) or read Session active view.
3. Vector Store similaritySearch if enabled.
4. Assemble Prompt and call ChatModel.
5. Persist new Messages/SessionEvents.
6. Write transcripts/metrics/audits per policy.
~~~

As database tables grow, reads/writes can slow down. When histories or retrieved contexts grow longer, `ChatModel` calls consume more tokens.

~~~mermaid
sequenceDiagram
    autonumber
    participant API as API/ACL
    participant MEM as ChatMemory
    participant V as Vector Store
    participant LLM as ChatModel
    participant DB as Repository

    API->>API: authz_duration
    API->>MEM: Read history
    MEM->>DB: Query Messages by key
    DB-->>MEM: Results
    MEM-->>API: memory_read_duration
    API->>V: similaritySearch if needed
    V-->>API: retrieval_duration
    API->>LLM: call/stream
    LLM-->>API: model_duration + usage
    API->>DB: Write new turn
    DB-->>API: memory_write_duration
~~~

A single Timer around the whole endpoint only tells you the request was slow—**not which step was slow**. Measure memory reads, retrieval, model calls, and writes separately to isolate bottlenecks.

| Symptom | Likely Cause | Investigation Path |
| --- | --- | --- |
| memory_read p95 rises | Index, query plan, connection pool | Check I/O and indexes |
| model latency rises | Long prompt or slow provider | Measure tokens, RAG/tool lengths |
| retrieval p95 rises | Large vector index or complex filters | Check backend and topK |
| write p95 rises | Transactions, locks, or cleanup jobs | Measure lock wait, WAL, throughput |
| Only specific threads are slow | Outliers in transcripts/history | Inspect p95/p99 distributions |
| Latency jumps after deploy | Schema/window/index change | Compare before/after baselines |

**A small `maxMessages` only shrinks part of the context**, not every latency issue. One Message containing huge JSON still burns tokens; millions of conversations can slow a database even when individual thread Prompts are tiny.

## 20. Privacy Across Metrics, Cleanup, and Backups

Observability must aid operations without turning into a leaky data store:

1. **Never use `conversationId`, `userId`, email, or dynamic raw `tenantId` as metric labels.**
2. Never log verbatim Prompts, Messages, tool outputs, or retrieved Documents just to measure byte size.
3. When per-tenant figures are required, use an aggregate table with **ACLs and access audits**.
4. Cleanup targets must come from server-side tenant/thread/memoryKey mappings, never unverified keys from HTTP bodies.
5. Never delete another tenant's conversation merely because display thread IDs collide.
6. Set retention windows on metrics, traces, audits, and backups aligned with purpose.
7. Use synthetic data, aggregate counts, or byte counts in tests—avoid putting production data into test environments.
8. Never dump full Message payloads into a model Prompt to "generate a storage report" without verified authorization.

When a user requests deletion, evaluate scope across:

~~~text
Thread metadata
  -> ChatMemoryRepository or SessionRepository
  -> Application transcripts
  -> Documents and embeddings in Vector Store
  -> Caches and temporary data
  -> Audits/logs/backups per permitted retention
~~~

**`ChatMemory.clear` affects only that `ChatMemory` store**, not all sources above. With Session Memory, narrowing the active view does not delete the event log either.

In group threads, a member allowed to chat is not automatically authorized to wipe shared memory. Securing the delete path is just as vital as securing reads.

## 21. Consistency Under Concurrent Requests

Sharing a conversation ID does not automatically serialize requests:

~~~text
T0: Request A reads history version 5.
T1: Request B also reads history version 5.
T2: B finishes fast and writes Messages first.
T3: A finishes later and writes Messages after B.
~~~

With retention/clear running concurrently:

~~~text
T0: A reads history version 5.
T1: Cleanup marks DELETING, bumps version to 6.
T2: Cleanup deletes Messages for the key.
T3: A finishes and attempts to write back to the old key.
~~~

To block T3, verify version/epoch and authorization at the **commit boundary** using transactions or proper coordination. Checking permissions once at request start is insufficient if state changes during streaming or tool execution.

| Design | Advantage | What Must Be Verified |
| --- | --- | --- |
| Parallel requests | Good latency | Can UI tolerate completion order differing from send order? |
| Per-conversation queue | Linear conversation flow | Multi-instance coordination, timeouts, queue depth |
| Optimistic concurrency/versioning | Detects stale-state writes | Retries, rollbacks, and atomic commits |

Never rely solely on in-process **`synchronized`** blocks when running multiple instances, because local locks do not protect a shared database.

If immediate deletion guarantees are required, enforce epoch/ACL checks on **every write path**: Memory Advisors, custom storage services, tools, Vector Store indexers, and background cleanup.

## 22. Deterministic Unit Tests for Metrics

To avoid depending on real LLMs or databases, test **`MemoryOperationMetrics`** with `SimpleMeterRegistry`:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MemoryOperationMetricsTest {

    @Test
    void recordsSuccessWithLowCardinalityTags() {
        try (SimpleMeterRegistry registry =
                     new SimpleMeterRegistry()) {

            var metrics = new MemoryOperationMetrics(registry);

            String value = metrics.record(
                    MemoryOperationMetrics.Operation.READ,
                    "jdbc",
                    () -> "history-ready"
            );

            assertEquals("history-ready", value);

            double count = registry.get(
                    "app.memory.operation.total")
                    .tags(
                            "operation", "read",
                            "backend", "jdbc",
                            "outcome", "success")
                    .counter()
                    .count();

            assertEquals(1.0, count);
        }
    }

    @Test
    void recordsErrorAndPropagatesIt() {
        try (SimpleMeterRegistry registry =
                     new SimpleMeterRegistry()) {

            var metrics = new MemoryOperationMetrics(registry);

            assertThrows(
                    IllegalStateException.class,
                    () -> metrics.record(
                            MemoryOperationMetrics.Operation.WRITE,
                            "jdbc",
                            () -> {
                                throw new IllegalStateException(
                                        "test error");
                            })
            );

            double count = registry.get(
                    "app.memory.operation.total")
                    .tags(
                            "operation", "write",
                            "backend", "jdbc",
                            "outcome", "error")
                    .counter()
                    .count();

            assertEquals(1.0, count);
        }
    }
}
~~~

This test verifies bounded metric tags and error propagation to callers. It does not prove all of `MessageChatMemoryAdvisor` or Session Memory is instrumented, nor does it test timeouts/cancellations or behavior outside the callback.

### Testing Snapshot Gauges Against Application Database

Create fixture data:

~~~text
Alpha: 3 ACTIVE threads and 1 INACTIVE thread.
Beta: 2 ACTIVE threads and 1 DELETING thread.
One ACTIVE thread has retention_until in the past.
~~~

Verify:

- `ACTIVE` thread count equals **5**.
- Retention backlog counts the overdue `ACTIVE` thread accurately.
- The `DELETING` thread is never re-claimed by cleanup as `ACTIVE`.
- A successful refresh updates the Gauges.
- A DB failure during refresh **must not report 0 as if all threads vanished**.
- The dashboard exposes a metric for the last successful snapshot timestamp.

This test evaluates the **application-owned `chat_thread` table**, not direct `JdbcChatMemoryRepository` Message counts.

## 23. Testing Data Cleanup and Quotas

Cleanup is a **destructive operation**, so test scoping, idempotency, authorization, and concurrent requests thoroughly.

| Scenario | Required Proof |
| --- | --- |
| Thread within retention period | Not purged |
| Expired thread, no hold | Claimed as `DELETING` per policy |
| Thread under legal hold | Not claimed |
| Two concurrent cleanup workers | Never claim the same thread simultaneously |
| Vector Store deletion fails | Job enters `RETRY`, never marked `DELETED` |
| Retry deleting empty `memoryKey` | Leaves other threads' data untouched |
| Purging Alpha | Zero impact on Beta's `memoryKey` |
| Clear while stream is active | No unexpected data written back |
| Two requests creating threads near quota | Never exceed quota via race |
| Client retries thread creation | Same idempotency key does not spawn two threads |
| TTL enabled on Redis/Mongo | Matches backend/version semantics |
| Short Session active view | Does not falsely imply event log deletion |
| Vector Document deleted | No longer retrievable under authorized filters |
| Backups and snapshots | Comply with published retention and deletion scope |
| Metric registry failure | Leaves business data intact |

### Scale Testing Plan

A test plan:

1. **100 conversations:** measure baseline latency and footprint.
2. **10,000 conversations:** observe indexes, thread creation, and Message write throughput.
3. **100,000 conversations:** measure read/write p95 and storage growth.
4. **Many expired threads:** run batch cleanup, measuring lock waits, backlogs, and throughput.
5. **Multi-instance:** test two requests on the same conversation and clear during active model calls.
6. **With Vector Store:** ingest Documents, observing index bytes and retrieval latency.
7. **With streaming:** measure active streams and persistence after complete/error/cancel.

These are **lab milestones**, not official benchmarks or performance guarantees. Results depend on database, hardware, models, Message volume, workload mix, and chosen backends.

## 24. Troubleshooting Guide

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Conversation count rises with few users | Every request creates a new thread or missing retention | Inspect thread/`memoryKey` mapping |
| `maxMessages = 20` yet DB keeps growing | Many conversations, separate transcript/session/vector stores | Measure key counts across every store |
| Short Session Prompt yet huge DB | Compaction only adjusts active view | Inspect event log and retention |
| DB file does not shrink after DELETE | Physical space not yet reclaimed | Check live rows, VACUUM/index maintenance |
| Vector Store balloons | Indexing every Message/duplicate chunks | Deduplicate, version, and enforce write policy |
| `memory_read` p95 rises | Index, query plan, connection pool | Measure DB I/O and slow queries |
| High model tokens despite small history | Huge Messages or large tool/RAG outputs | Inspect final assembled Prompts |
| Cleanup backlog grows | Failing jobs, tiny batches, or high ingest rate | Check queues, failure rates, and purge throughput |
| TTL expires unexpectedly | TTL anchored to create/write rather than last-read | Verify backend semantics |
| Data reappears after clear | Stale stream committed late | Enforce versions/epochs and coordination |
| Metrics system overloaded | High-cardinality `conversationId`/`userId` tags | Drop tags, use aggregates |
| Quota exceeded | Non-atomic check-then-create | Transactional counters/locks/idempotency |
| History lost on restart | In-memory repository or non-durable mapping | Use durable storage |
| `ChatMemory` empty yet model "remembers" | Vector Store or another transcript still holds data | Audit retrieval and deletion paths |
| Tenant sees another tenant's stats | Missing ACL on aggregate dashboard/cache | Enforce authorization on data/reports |
| Storage forecast inaccurate | Stale snapshot, measuring payload only, or seasonal spikes | Track freshness and physical bytes |

## 25. Integrated Hands-On Lab

Build a Spring AI chatbot with **`ChatClient`**, **`ChatMemory`/`ChatMemoryRepository`**, an **application-managed `chat_thread` table**, and an optional **Vector Store** for long-term memory.

### Phase A — Measure Growth

1. Configure `MessageWindowChatMemory` with `maxMessages = 20`.
2. Create 20 synthetic threads with multi-turn Q&A.
3. Count active conversations and retained Messages.
4. Create 1,000 additional threads with a few Messages each; observe why key counts and storage still grow.
5. If full transcripts exist, reconcile transcript Message counts against `ChatMemory`.

### Phase B — Micrometer and Snapshots

1. Add `MemoryOperationMetrics` to time read/write/clear operations.
2. Create `chat_thread` with `created_at`, `last_activity_at`, and `retention_until`.
3. Write aggregate queries and expose snapshot Gauges at a reasonable interval.
4. Confirm zero metrics use `conversationId` or email as tags.
5. Enable Spring AI's built-in observability for `ChatClient`/`ChatModel`/`VectorStore` and compare layer latencies.

### Phase C — Capacity and Retention

1. Measure `avgSerializedMessageBytes` from synthetic data using UTF-8 byte lengths.
2. Estimate storage for 30-day and 180-day retention.
3. Add `DELETING`/`DELETED` states and a batched cleanup job.
4. When deleting `ChatMemory`, use supported APIs; never run speculative SQL against framework schemas.
5. If using a Vector Store, inspect Document IDs, metadata, and corresponding delete calls.
6. Measure retention backlog, delete latency, and allocated bytes post-cleanup.

### Phase D — Privacy and Consistency

1. Create tenants Alpha and Beta with identical display thread IDs but distinct `memoryKey`s.
2. Run cleanup on Alpha only; verify Beta's data stays untouched.
3. Run two workers claiming batches concurrently; verify zero duplicate claims.
4. Simulate a stale stream finishing during cleanup; verify epoch/version blocks the commit.
5. Test a 5-thread quota with two concurrent create requests; verify count never exceeds 5.
6. Test `CLEAR` permissions separately from `WRITE` permissions on a group thread.

### Phase E — Forecasting and Optimization

1. Report live vs. allocated storage per store.
2. Calculate days-to-capacity from net growth and a safety buffer.
3. Scale up thread count and measure `memory_read`/`write` p95.
4. Test lowering RAG `topK` and deduplicating Documents; re-measure latency and tokens.
5. Factor in snapshots, replicas, backups, and index overhead.
6. Write a runbook for rising cleanup backlogs or storage nearing capacity.

### Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| Distinguish window/retention/quota | Dedicated tests for each policy |
| Measure conversations, Messages, and bytes | SQL and dashboard with clear definitions |
| Safe metrics | Zero personal IDs or high-cardinality tags |
| Headroom forecast | Report includes net growth and safety margin |
| Tenant-scoped cleanup | Cross-tenant negative tests |
| No resurrection after clear | In-flight request/epoch tests |
| Idempotent deletion | Retries do not corrupt data |
| Vector Store lifecycle | Source IDs, versions, and deletion tests |
| Atomic quotas | Concurrency + idempotency tests |
| Jobs do not stall DB | Measured batch sizes, lock waits, and latencies |

## 26. Self-Assessment Questions

1. Why does `maxMessages = 20` not mean the system only stores 20 Messages?
2. What distinguishes active view, retention, and quota?
3. Does Session Memory compaction delete the event log?
4. How does rising conversation count impact storage even when individual threads are short?
5. How should payload bytes, table/index bytes, and backup bytes be measured separately?
6. Why should you never put `COUNT(*)` inside a Gauge evaluated on every scrape?
7. Why should raw `conversationId` and `userId` never be metric labels?
8. When a Gauge refresh fails, why should you not set conversation count to 0?
9. Does `DELETE` guarantee the database file shrinks immediately?
10. Does `topK` limit how many Documents are stored in a Vector Store?
11. Which components must be summed when estimating vector storage?
12. Why does cleanup need a `DELETING` state and `policy_version`?
13. What does `FOR UPDATE SKIP LOCKED` solve, and why is `SELECT` without updating state insufficient?
14. What race condition can happen when two requests create threads near quota?
15. Does `ChatMemory.clear` automatically delete transcripts and embeddings?
16. What must happen when a thread is under a legal hold?
17. Why does looking only at `prompt_tokens` miss overall storage cost?
18. What is retention backlog, and why alert on it?
19. If the model is slow while `memory_read` p95 is healthy, what should you investigate?
20. Which tests prove cleanup never deletes another tenant's data?

## References

- Spring AI — Chat Memory: https://docs.spring.io/spring-ai/reference/api/chat-memory.html
- Spring AI — Session Memory: https://docs.spring.io/spring-ai/reference/api/session.html
- Spring AI — Observability: https://docs.spring.io/spring-ai/reference/observability/
- Spring AI — ChatClient API: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Spring AI — Vector Stores: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Micrometer — Concepts: https://docs.micrometer.io/micrometer/reference/concepts.html
- PostgreSQL — Monitoring Database Activity: https://www.postgresql.org/docs/current/monitoring.html

Tables, columns, and SQL cleanup/quota workflows in this lesson are **illustrative application-owned designs**, not built-in Spring AI schemas. Always verify API contracts for your project version, confirm retention rules, and test against real backends using synthetic data before production deployment.

## Summary

**Controlling conversation memory growth means managing the full data lifecycle, not merely shrinking `maxMessages`.** Track threads, Messages, write rates, and actual footprints across `ChatMemoryRepository`, transcripts, Session logs, Vector Stores, and backups; forecast headroom from net growth and enforce quotas on fast-growing resources. Use low-cardinality metrics, optimized summary queries, and backlog alerts. Separate retention/TTL from active views, purge in batches via a `DELETING` state, respect legal holds and in-flight requests, and verify deletion across every store. By combining **tenant/thread authorization, consistency, and token/storage economics**, a Spring AI chatbot can scale conversations safely without losing vital facts or retaining data beyond permitted boundaries.
