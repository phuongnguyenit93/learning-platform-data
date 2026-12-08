# Building a Streams Queue with Acknowledgment and Reprocessing

## Exercise Objective

In the **Hands-On Exercises** chapter, you will build a job queue using Redis Streams with consumer groups, post-processing acknowledgment, and recovery of abandoned work.

The exercise does not stop at reading messages. You must prove:

- Delivered but unfinished messages can still be found again.
- Another worker can handle work from a stopped worker.
- Crashing after the business effect yet before ACK does not duplicate the effect in the lab model.
- Failed messages are not ACKed as successful.
- Retries, dead-lettering, and retention have explicit policies.

Examples use Redis Open Source 7.2 as the baseline; XAUTOCLAIM has been available since 6.2 and responses include the deleted IDs section since Redis 7. The Java section uses Java 17, Spring Data Redis 3.5, and StringRedisTemplate configured for the lab Redis.

All IDs, reports, and timestamps are dummy data. Use a dedicated instance/namespace; seed/reset commands must not be run on queues holding real data.

## 1. Choosing the Delivery Contract

The exercise queue processes `build_report` jobs. Each job has a stable business ID and may be delivered multiple times.

The target model is **repeatable processing, controlled effects**:

```text
producer writes message
    -> worker receives within consumer group
    -> message sits in pending entries list
    -> business effect is committed or verified committed
    -> worker calls XACK
```

If a worker dies before ACK, work may be redelivered. Therefore, this is not a promise that the handler executes only once.

### 1.1. The Lab's Business Effect

To allow complete verification on Redis, the lab effect is defined minimally: creating one result record keyed by `job_id` in a results Hash.

```text
job-001 -> report:r-001
```

HSETNX creates a single field by `job_id`; the result field **is the lab effect itself**, not a "done" flag placed in front of another effect.

When reprocessing, the worker checks whether an existing result has the same meaning before calling ACK. For rendering files, sending emails, or calling external services, you need the target system's idempotency/transaction mechanism; this Hash pattern does not automatically cover those effects.

### 1.2. Concepts Not to Conflate

| Concept | Meaning |
|---|---|
| Stream entry ID | Identifier of an entry in the Redis log |
| job_id | Business/idempotency job identifier |
| Consumer group | Tracks delivery for a processing group |
| Consumer name | Identity of one worker within the group |
| PEL | Entries delivered but not yet ACKed |
| XACK | Removes entry from the group's PEL, does not prove external effects |
| Retention | Decides keeping/deleting payloads in the Stream |

Two different entries can share the same `job_id` if the producer retries. A job's handler may run multiple times, yet the lab effect is created only once.

## 2. Key and Message Design

### 2.1. Namespace

```text
lab:jobs:{reports}:main       Main Stream
lab:jobs:{reports}:effects    Lab effects Hash
lab:jobs:{reports}:dlq        Dead-letter Stream in extensions
```

The `{reports}` tag puts related keys in the same slot if deploying multi-key operations on Cluster. It also places this queue on a single slot; it does not automatically split load across the whole workload.

Consumer group:

```text
report-workers
```

Two lab workers:

```text
worker-a
worker-b
```

In a real deployment, consumer names should distinguish concurrently running instances, such as including an instance ID. Reusing the same name across multiple processes makes ownership and recovery hard to observe.

### 2.2. Message Schema

| Field | Contract |
|---|---|
| schema_version | Text 1 for this exercise's schema |
| job_id | Stable business ID, unchanged when retrying the same job |
| job_type | build_report |
| report_id | Dummy report ID to create |
| created_at_ms | Unix milliseconds as text |

Example:

```text
schema_version 1
job_id job-001
job_type build_report
report_id r-001
created_at_ms 1795900000000
```

Do not use the Stream entry ID as the idempotency key if the producer can create a new entry for the same job. If the same `job_id` appears with a different `report_id`, that is a collision/contract error, not a successful duplicate.

## 3. Initializing the Group at the Right Starting Point

On an empty lab Redis:

```text
XGROUP CREATE lab:jobs:{reports}:main report-workers 0-0 MKSTREAM
```

`0-0` means the group will receive entries already present after that point as well. MKSTREAM creates an empty Stream if the key does not exist yet.

Using `$` starts the group at the current end of the Stream; entries existing before group creation do not automatically become the new group's backlog. That is an intentional choice, not a harmless default. See [XGROUP CREATE](https://redis.io/docs/latest/commands/xgroup-create/).

If the group already exists, verify the environment and configuration. Do not DESTROY and recreate merely to bypass a BUSYGROUP error; that resets delivery state.

### 3.1. Seeding Fixed IDs for Easy Tracking

Use the IDs below only on a fresh Stream fixture:

```text
XADD lab:jobs:{reports}:main 1000-0 schema_version 1 job_id job-001 job_type build_report report_id r-001 created_at_ms 1795900000000
XADD lab:jobs:{reports}:main 1001-0 schema_version 1 job_id job-002 job_type build_report report_id r-002 created_at_ms 1795900001000
XADD lab:jobs:{reports}:main 1002-0 schema_version 1 job_id job-003 job_type build_report report_id r-003 created_at_ms 1795900002000
XLEN lab:jobs:{reports}:main
```

XLEN returns 3. ID `1000-0` in the lab is chosen intentionally to make transcripts easy to read, and does not represent current time. Do not calculate real job age from these dummy IDs.

Normal producers can use `*` and keep the server-returned ID:

```text
XADD lab:jobs:{reports}:main * schema_version 1 job_id job-004 job_type build_report report_id r-004 created_at_ms 1795900003000
```

There is no need to run the `job-004` line during the basic three-job transcript. XADD appends an entry; a timeout while writing can leave an indeterminate outcome. At the Redis 7.2 baseline, retrying `XADD *` can create a second entry for the same `job_id`. See [XADD](https://redis.io/docs/latest/commands/xadd/).

## 4. Receiving, Processing, and ACKing a Job

### 4.1. Receiving New Work

Worker A:

```text
XREADGROUP GROUP report-workers worker-a COUNT 1 STREAMS lab:jobs:{reports}:main >
```

Expect to receive `1000-0`. The `>` symbol requests entries never yet delivered to the group, not all unACKed entries.

After receiving:

```text
XPENDING lab:jobs:{reports}:main report-workers
XPENDING lab:jobs:{reports}:main report-workers - + 10
```

`1000-0` is pending, owned by `worker-a`. Not being ACKed does not mean the message was deleted from the Stream.

### 4.2. Executing the Lab Effect

```text
HSETNX lab:jobs:{reports}:effects job-001 report:r-001
HGET lab:jobs:{reports}:effects job-001
```

The first time HSETNX returns 1. If it returns 0, read the existing field and verify it matches the expected result for the same job.

Only after the effect exists per contract:

```text
XACK lab:jobs:{reports}:main report-workers 1000-0
XPENDING lab:jobs:{reports}:main report-workers
XLEN lab:jobs:{reports}:main
```

Expect pending to drop to 0, while XLEN stays 3. ACK does not delete the Stream payload. XACK returns the number of entries removed from PEL; calling again with the same ID can return 0 since it is no longer pending. See [XACK](https://redis.io/docs/latest/commands/xack/).

### 4.3. Do Not Use NOACK for This Contract

NOACK skips pending tracking for delivered entries. If the handler crashes, you lose the PEL-based recovery path designed here.

Do not pick NOACK or an auto-ack API just to reduce operations while still promising reprocessing when a worker dies. See [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/).

## 5. Reproducing a Worker Stopping Before the Effect

Worker A takes the next job:

```text
XREADGROUP GROUP report-workers worker-a COUNT 1 STREAMS lab:jobs:{reports}:main >
```

Expect to receive `1001-0`. Now stop A or intentionally neither process nor ACK in the lab.

Worker B reads new work:

```text
XREADGROUP GROUP report-workers worker-b COUNT 1 STREAMS lab:jobs:{reports}:main >
```

B receives `1002-0`, not `1001-0` which is pending under A. B completes `job-003`:

```text
HSETNX lab:jobs:{reports}:effects job-003 report:r-003
XACK lab:jobs:{reports}:main report-workers 1002-0
XPENDING lab:jobs:{reports}:main report-workers - + 10
```

Expect `1001-0` to remain in A's PEL.

This is a common design mistake: workers only keep calling XREADGROUP with `>`, so old pending items are never reclaimed. The queue keeps accepting new jobs while dead workers' jobs hang indefinitely.

## 6. Re-reading a Consumer's Own Pending Entries

If A restarts with the same consumer name and has a policy to resume its own pending work:

```text
XREADGROUP GROUP report-workers worker-a COUNT 10 STREAMS lab:jobs:{reports}:main 0-0
```

Using a historical ID instead of `>` reads pending entries belonging to **that consumer**. It does not automatically fetch pending entries for all consumers in the group.

Re-reading can alter idle/delivery metadata. If you run this observation step before the next claim step, measure idle time from the most recent delivery/read.

### 6.1. Do Not Loop Infinitely on the First Failing Message

If you always read from `0-0`, hit a failing entry without ACKing it, and immediately jump back to `0-0`, the worker can hot-loop on the same entry.

A history-reading loop needs a per-pass cursor/progress, batch limits, and a retry policy. Once a pass completes, it can return after an appropriate interval. Do not let recovery completely starve new work, nor let new work leave recovery neglected.

For a new worker with a new name, use claim to take over pending entries from old consumers rather than assuming renaming inherits PEL automatically.

## 7. Reclaiming with XAUTOCLAIM

### 7.1. Claiming A's Job onto B

In the lab, choose `min-idle-time` of 1000 milliseconds. Once `1001-0` has been idle for at least that long:

```text
XAUTOCLAIM lab:jobs:{reports}:main report-workers worker-b 1000 0-0 COUNT 10
```

With one valid pending entry remaining, the response in Redis 7.x has three parts:

```text
next cursor
claimed entries with ID and field/value
deleted IDs removed from PEL because payload no longer exists
```

Expect claimed entries to contain `1001-0`, with ownership transferred to `worker-b`. If not yet idle long enough, the claimed list can be empty.

Execute the effect and then ACK:

```text
HSETNX lab:jobs:{reports}:effects job-002 report:r-002
HGET lab:jobs:{reports}:effects job-002
XACK lab:jobs:{reports}:main report-workers 1001-0
XPENDING lab:jobs:{reports}:main report-workers
HLEN lab:jobs:{reports}:effects
```

After all three jobs finish: `pending=0` and `HLEN effects=3`.

### 7.2. The Cursor Is Not a Fixed-Size Result Page

The reaper loop must pass the server-returned cursor as the start for the next pass. An empty claimed list does not mean scanning finished if the cursor is still not `0-0`.

When the cursor returns `0-0`, that scan pass is done. You still need to start a new pass after a wait interval because entries not idle enough earlier may qualify later.

COUNT is a claim/scan budget per command semantics, not a promise to always return that many items. Keep batches small, bound work per pass, and avoid busy-looping. See [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

### 7.3. Deleted IDs Signal Lost Payloads

In Redis 7+, XAUTOCLAIM can encounter IDs still in PEL whose payloads were removed via XDEL/trimming. It clears that PEL reference and returns the ID in the deleted section.

Do not count those IDs as successfully processed jobs. You no longer have the payload to rerun from the Stream; alert, reconcile with the source, and fix retention.

If using Redis 6.2 or another client adapter, the response shape may differ; parsers must match the server version rather than hardcoding three parts for every server.

### 7.4. XCLAIM When You Already Have an ID List

Another approach is paginated/idle-filtered XPENDING followed by XCLAIM:

```text
XPENDING lab:jobs:{reports}:main report-workers IDLE 1000 - + 10
XCLAIM lab:jobs:{reports}:main report-workers worker-b 1000 1001-0
```

XCLAIM checks the idle condition at claim time. The XPENDING list fetched earlier is not a lock holding the work.

Do not use FORCE as a default way to "grab an entry at all costs", as it alters the normal protocol condition. See [XCLAIM](https://redis.io/docs/latest/commands/xclaim/).

## 8. min-idle-time Is Not an Execution Lock

Claiming changes ownership in PEL; it does not kill the old thread or cancel an RPC that worker A already sent.

Possible timeline:

```text
A receives job, starts slow effect
idle exceeds threshold
B claims the same job
A and B both continue running
```

If the effect is not idempotent or lacks concurrency control at the target system, two workers can still produce two effects.

XACK also does not take consumer name as an ownership condition. An old worker can still send ACK for a group entry; do not treat PEL ownership as a business fencing token.

### 8.1. Choosing a Threshold Accounting for Queued Work

min-idle must consider:

- Processing time and business timeouts.
- Time an entry sits in a delivered batch before starting.
- Network pauses, GC pauses, and shutdown duration.
- Reaper frequency and resource limits.

A large COUNT plus sequential processing can make the last entry in a batch look "idle for a long time" even though the worker is alive. Do not choose a threshold based solely on one short job's processing time.

The lab's 1-second threshold is only for fast observation, not a production recommendation.

### 8.2. Effects Outside Redis

Appropriate approaches depend on the target system:

| Target System | Mechanism to Consider |
|---|---|
| Business database | Transaction containing the change and a unique constraint on `job_id` |
| External API | Idempotency key and a way to query indeterminate request results |
| Object/file output | Controlled naming/versioning, atomic commit/replace, and reconciliation |
| Leased resource | Fencing/version actually checked by the target system |

The pattern "SET NX done first, then call API" has a crash window that loses the effect. The pattern "call API then SET done" has a crash window that duplicates the effect. Do not use a simple Redis flag to claim exactly-once for external systems.

## 9. Crash After Effect but Before ACK

Use a new lab job or reset the dedicated fixture. The worker runs:

```text
HSETNX lab:jobs:{reports}:effects job-002 report:r-002
```

Then stop before XACK. The reaper claims and invokes the same effect again.

The next HSETNX returns 0; HGET returns the matching `report:r-002`. The handler treats the effect as already validly present and calls ACK. HLEN does not increase for that job.

If the field already holds `report:r-other`, the handler must report an idempotency conflict and not ACK as success. Business ID reuse with different content must be investigated.

### 9.1. Producer Duplicates Need the Same Rule

A producer can XADD two entries with different IDs yet the same `job_id`/`report_id`. Both entries still need to be processed/ACKed for the group, while the business result exists only once.

If you want to prevent duplicates right on the publish path, a deduplication/outbox protocol matched to the data source is required. Having an idempotent consumer does not guarantee the producer never dropped a job before XADD.

### 9.2. Keep Idempotency Data Long Enough

If idempotency results/markers are deleted before the possible replay window closes, an old job can recreate the effect.

Retention of results, backups, DLQ redrives, and replay age must be designed together. Do not set an arbitrary TTL on the entire `effects` Hash and still promise long-term deduplication.

## 10. Java Worker with Manual ACK

The following example implements the lab's minimal effect. The group must be initialized beforehand. Consumer name is supplied by the application and must be unique per running worker.

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

import org.springframework.data.redis.connection.stream.Consumer;
import org.springframework.data.redis.connection.stream.MapRecord;
import org.springframework.data.redis.connection.stream.ReadOffset;
import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.connection.stream.StreamOffset;
import org.springframework.data.redis.connection.stream.StreamReadOptions;
import org.springframework.data.redis.core.HashOperations;
import org.springframework.data.redis.core.StreamOperations;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ReportWorker {
    private static final String STREAM = "lab:jobs:{reports}:main";
    private static final String GROUP = "report-workers";
    private static final String EFFECTS = "lab:jobs:{reports}:effects";
    private static final Pattern TOKEN =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final StreamOperations<String, String, String> streams;
    private final HashOperations<String, String, String> effects;
    private final String consumerName;
    private final FailureSink failures;

    public ReportWorker(
            StringRedisTemplate redis,
            String consumerName,
            FailureSink failures) {
        Objects.requireNonNull(redis);
        requireToken(consumerName);
        this.consumerName = consumerName;
        this.failures = Objects.requireNonNull(failures);
        this.streams = redis.opsForStream();
        this.effects = redis.opsForHash();
    }

    public int pollNewOnce() {
        List<MapRecord<String, String, String>> records = streams.read(
            Consumer.from(GROUP, consumerName),
            StreamReadOptions.empty().count(1).block(Duration.ofSeconds(2)),
            StreamOffset.create(STREAM, ReadOffset.lastConsumed()));

        if (records == null || records.isEmpty()) {
            return 0;
        }
        processBatch(records);
        return records.size();
    }

    public int recoverSelectedOnce(
            Duration minIdle, RecordId... recordIds) {
        Objects.requireNonNull(minIdle);
        if (minIdle.isNegative() || minIdle.isZero()
                || recordIds == null || recordIds.length == 0) {
            throw new IllegalArgumentException("Invalid recovery request");
        }
        List<MapRecord<String, String, String>> records = streams.claim(
            STREAM, GROUP, consumerName, minIdle, recordIds);
        if (records == null) {
            throw new IllegalStateException("Missing claim result");
        }
        processBatch(records);
        return records.size();
    }

    private void processBatch(
            List<MapRecord<String, String, String>> records) {
        for (MapRecord<String, String, String> record : records) {
            try {
                processAndAck(record);
            } catch (RuntimeException failure) {
                failures.failed(record.getId().getValue(), failure);
            }
        }
    }

    public Outcome processAndAck(MapRecord<String, String, String> record) {
        Map<String, String> body = record.getValue();
        if (!"1".equals(body.get("schema_version"))
                || !"build_report".equals(body.get("job_type"))) {
            throw new IllegalArgumentException("Unsupported job contract");
        }

        String jobId = body.get("job_id");
        String reportId = body.get("report_id");
        requireToken(jobId);
        requireToken(reportId);
        long createdAt = Long.parseLong(body.get("created_at_ms"));
        if (createdAt <= 0) {
            throw new IllegalArgumentException("Invalid creation time");
        }

        String expectedEffect = "report:" + reportId;
        Boolean inserted = effects.putIfAbsent(EFFECTS, jobId, expectedEffect);
        if (inserted == null) {
            throw new IllegalStateException("Missing effect result");
        }
        if (!inserted) {
            String existing = effects.get(EFFECTS, jobId);
            if (!expectedEffect.equals(existing)) {
                throw new IllegalStateException("Idempotency conflict");
            }
        }

        Long acknowledged = streams.acknowledge(STREAM, GROUP, record.getId());
        if (acknowledged == null) {
            throw new IllegalStateException("Missing ACK result");
        }
        return new Outcome(inserted, acknowledged);
    }

    private static void requireToken(String value) {
        if (value == null || !TOKEN.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid job identity");
        }
    }

    public record Outcome(boolean effectCreated, long acknowledged) {}

    public interface FailureSink {
        void failed(String streamId, RuntimeException failure);
    }
}
```

### 10.1. What the Code Guarantees in the Lab

- Validates contract before executing the effect.
- Same `job_id`/`report_id` does not create another result field.
- Existing result must match expected meaning before ACK.
- Does not ACK when validation/effect throws before the ACK step.
- Claimed entries go through the same handler, without a recovery handler skipping validation.

`FailureSink` must record failures with proper correlation rather than silently ignoring them. It is not a durable retry store and does not automatically move entries to DLQ. Do not log sensitive payloads or credentials.

If ACK throws due to a lost response, ACK state may be indeterminate; the effect already exists and reprocessing still uses the same idempotency protocol. ACK returning 0 must also be observed in the context of already-ACKed/no-longer-pending, rather than inferring the effect failed.

### 10.2. Recovery Scope of the Example Java Code

`recoverSelectedOnce` uses XCLAIM for a reaper-selected list of IDs. It does not scan the entire PEL automatically. A reaper implementation needs paginated/idle-filtered XPENDING or an XAUTOCLAIM adapter matching the driver in use.

Do not keep fetching only a fixed first page forever, as pending entries further back can starve. The CLI section earlier provides the full cursor-based XAUTOCLAIM flow.

The Java APIs are documented at [StreamOperations 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.x/api/org/springframework/data/redis/core/StreamOperations.html). Do not assume every Spring/driver wrapper exposes the exact same auto-claim method.

### 10.3. Managing the Poll Loop and Connections

The example uses `count 1` to limit entries delivered before starting. Applications can increase batch size after measuring and tuning the idle threshold.

`BLOCK` with a finite timeout lets workers check shutdown between polls. Do not arbitrarily share a blocking connection with tasks needing immediate responses; configure connections/threads per client and real load.

If using a listener container, choose manual ACK mode and call ACK after the business outcome. Read the docs to distinguish `receive` from `receiveAutoAck`; do not assume the listener name automatically implies safe handling. See [Spring Data Redis Streams](https://docs.spring.io/spring-data/redis/reference/3.5/redis/redis-streams.html).

## 11. Retries, Backoff, and Poison Messages

### 11.1. Error Classification

| Type | Example | Handling Direction |
|---|---|---|
| Transient | Target timeout, temporary resource shortage | Keep pending, retry per policy |
| Permanent per payload | Unsupported schema, missing ID | Quarantine/DLQ with evidence |
| Indeterminate outcome | Lost response after commit | Query/idempotency, do not guess not run |
| Queue infrastructure error | Redis connection loss, NOGROUP, WRONGTYPE | Investigate config/state; no fake ACK |

Do not hot-retry a malformed-schema payload. Do not ACK every exception just to keep the PEL looking clean.

### 11.2. Delivery Count Is Not Business Failure Count

Extended XPENDING reports owner, idle time, and delivery count. Re-reading pending entries or claiming can increment delivery count; `XAUTOCLAIM JUSTID` has different counter semantics.

Therefore, delivery count is an observational signal, not an exact ledger of failed target calls. If policy requires "at most 5 actual processing attempts", explicit attempt state must be defined and stored appropriately. See [XPENDING](https://redis.io/docs/latest/commands/xpending/).

### 11.3. Backoff Needs State or Scheduling

Fixed `min-idle-time` prevents immediate reclaiming, yet does not automatically create per-job exponential backoff.

An extended design can store `next_retry_at` and attempt metadata, or use a separate scheduling structure. When a job is not yet due, the reaper should not keep claiming and skipping it, because claiming mutates idle/ownership and adds noise.

You need budgets for new work and retry work, concurrency caps, and handling for downstream outages. Do not scale workers up unboundedly while the target system is failing.

## 12. Dead-Lettering and Intentional Reprocessing

A DLQ is a place to hold jobs requiring analysis or intervention, not a trash bin to discard errors.

A DLQ entry should contain:

```text
source_stream
source_group
source_entry_id
job_id if readable
preserved schema_version and original payload
controlled error_code
attempt metadata per policy
move timestamp and correlation
```

### 12.1. Decision Ordering Matters

Do not ACK the source and then try writing to DLQ: crashing in between loses both the retry path and the evidence.

Writing to DLQ first and then ACKing the source avoids that loss gap, yet has a window creating duplicate DLQ entries if crashing before ACK. A handoff/deduplication protocol keyed by `source_stream + group + entry ID` is needed.

If bundling into Lua or a transaction, you must handle types, group/pending state, payloads, and possible errors. Redis has no general rollback for runtime errors. Do not treat `XADD DLQ; XACK` inside MULTI as automatic proof against loss/duplication under all error types.

A reference protocol for the extension exercise:

```text
verify key/type and pending entry per policy
    -> check existing handoff record
    -> write DLQ with clear identifier/dedup
    -> save handoff decision
    -> ACK source
    -> return reconcilable outcome on retry
```

Participating keys must satisfy slot constraints in Cluster. If checking owner to prevent an old worker from dead-lettering, check and handoff must be protected; an earlier XPENDING does not lock ownership.

### 12.2. Redrive Is Not Copy-and-Forget

Once the bug is fixed:

1. Select the exact DLQ scope and record the processing decision.
2. Keep the business `job_id` if it is still the same effect to complete.
3. A new Stream entry ID can be generated for the redrive.
4. Preserve a link back to the prior failed entry.
5. Check idempotency at the target system.
6. Track success/failure and update DLQ status per protocol.

Arbitrarily changing `job_id` during redrive can defeat duplicate protection. Keeping `job_id` while changing payload semantics is also unsafe; a clearly defined new business operation/version is needed.

## 13. Retention, Payloads, and PEL

### 13.1. ACK Does Not Shrink the Stream

XLEN counts entries still kept in the Stream, including ACKed entries. PEL is only one group's delivery state.

Do not use XLEN as the count of unprocessed jobs. Nor use `pending=0` to conclude the queue has no work left; new entries undelivered to the group may still exist.

### 13.2. Trimming Must Not Be Designed Around Pretty Sizes Alone

At the Redis 7.2 baseline, regular MAXLEN/MINID does not automatically know every group's effects have finished. Trimming payloads that are still pending leaves recovery without data.

Retention must cover:

- Worker/reaper downtime.
- Retry/backoff and investigation time.
- Other groups consuming the same Stream.
- Committed replay/redrive capability.

Approximate MAXLEN is also not an absolute byte memory cap; entry count and payload size both matter. See [XTRIM](https://redis.io/docs/latest/commands/xtrim/).

If payloads were deleted while IDs remain pending, deleted IDs during claim warn of lost recoverability, not a job-completion tool.

### 13.3. Do Not Delete Consumers with Pending Entries to Tidy Lists

`XGROUP DELCONSUMER` can affect the processing path of pending entries belonging to that consumer. Before cleaning up a consumer, transfer/handle its pending entries per procedure. See [XGROUP DELCONSUMER](https://redis.io/docs/latest/commands/xgroup-delconsumer/).

Do not destroy groups or arbitrarily SETID to skip backlogs during incidents; that alters replay/delivery semantics and must be evaluated separately.

### 13.4. Queues Must Survive Node Failures

Streams, groups, and PEL still depend on Redis persistence/replication/failover. Successful ACK or XADD is not an automatic guarantee against data loss under all failures.

If a queue holds non-recreatable work, you need a memory policy without silent eviction, appropriate persistence/backups, and matching RPO/RTO. Do not put a short TTL on the entire main Stream to clean up processed messages.

## 14. Observability and Operational Coordination

Targeted inspection commands:

```text
XINFO STREAM lab:jobs:{reports}:main
XINFO GROUPS lab:jobs:{reports}:main
XINFO CONSUMERS lab:jobs:{reports}:main report-workers
XPENDING lab:jobs:{reports}:main report-workers
XPENDING lab:jobs:{reports}:main report-workers IDLE 30000 - + 20
```

Monitor:

| Metric | Question |
|---|---|
| Group lag when meaningful | Are many new entries waiting undelivered? |
| Pending count | Is much delivered work unfinished? |
| Pending age/idle | Are jobs stuck long or is the threshold mis-tuned? |
| Delivery/claim count | Are there retry loops or frequent worker crashes? |
| Processing latency | How long do jobs actually take, including downstream? |
| Effect dedup hit/conflict | Normal duplicates or business ID collisions? |
| ACK result/error | Lost responses or ACKing entries no longer pending? |
| Deleted pending IDs | Is retention dropping payloads needed for retries? |
| DLQ rate/age | Are errors being resolved or piling up? |

Lag and pending are two distinct things; `last-delivered-id` is not a "finished processing" marker. Some states can make lag indeterminate, so read docs per server version. See [XINFO GROUPS](https://redis.io/docs/latest/commands/xinfo-groups/) and [XINFO CONSUMERS](https://redis.io/docs/latest/commands/xinfo-consumers/).

Do not log full payloads as metrics. Use controlled IDs/correlation in logs, and do not make individual `job_id` values high-cardinality metric labels.

Workers need graceful shutdown: stop accepting new work, give in-flight jobs time to finish within a deadline, ACK confirmed effects, and leave indeterminate items available for reconciliation/retry.

## 15. Testing Ordering and Scalability

Within a group, workers share work; not every worker receives every entry. When another independent group needs the same log, use a separate group with its own ACK state.

Multiple workers and retries do not guarantee completion order matches Stream ID order. Job `1002-0` can finish before `1001-0`, as seen in the transcript.

If ordering per report/account/entity is required, appropriate partitioning/sequence guards are needed at the target system. A single global Stream with multiple workers does not provide per-entity completion FIFO.

One Stream key belongs to one slot. When splitting across multiple Streams to scale load, design routing, group/consumer counts, reapers, and per-partition metrics. Do not merely add consumers and assume every bottleneck disappears.

## 16. Acceptance Test Suite

### 16.1. Required Cases

| Case | What to Prove |
|---|---|
| Receive new job | Entry enters PEL for the right group/consumer |
| Process then ACK | Effect exists before ACK; pending decreases |
| Duplicate ACK | Does not recreate the effect |
| Worker dies before effect | Reaper claims and completes it |
| Worker dies after effect, before ACK | Replay does not create another lab effect |
| Two entries with same `job_id`/`report_id` | Both resolved, single business result |
| Same `job_id`, different `report_id` | Reports collision, does not falsely ACK as success |
| Malformed schema/payload | Neither creates effect nor ACKs as success |
| Claim too early | Entry not idle enough is not taken on normal path |
| Old worker continues after claim | Target system still deduplicates; does not rely on owner as lock |
| Cursor has empty claim page | Does not stop if cursor still continues |
| Payload trimmed while PEL remains | Reports lost payload, not counted as success |
| DLQ write failure | Does not lose source processing path |
| Prolonged downstream error | Backoff/budget, no unbounded hot retries |

Use fault injection or intentional pause points between steps. Do not merely kill randomly and conclude that observing no duplicates means the design is sound.

Check handler execution count and committed effect count separately. The two numbers can legitimately differ.

### 16.2. Basic Lab End Transcript

With the initial three jobs, after A/B and recovery complete:

```text
XPENDING lab:jobs:{reports}:main report-workers
HLEN lab:jobs:{reports}:effects
HGETALL lab:jobs:{reports}:effects
XLEN lab:jobs:{reports}:main
```

Expectations:

```text
pending = 0
effects contains job-001, job-002, job-003 with matching reports
HLEN effects = 3
XLEN main = 3 if not yet trimmed/deleted
```

If you ran the producer-duplicate/`job-004` section, adjust fixtures and expectations for the added entries; do not blindly compare against the three-job transcript numbers.

### 16.3. Deliverables

Learners provide:

- Key/message schema and ACK contract.
- Transcript of PEL, claim, replay, and final state.
- Java handler/worker with manual ACK.
- Evidence that crashes before/after the effect neither lose nor duplicate the lab effect.
- Policies for min-idle, retry, DLQ, retention, and idempotency.
- Analysis of limitations for effects outside Redis and persistence/failover failures.

Self-check questions:

1. Why does using only XREADGROUP with `>` fail to recover jobs of dead workers?
2. How does PEL differ from Stream payloads?
3. Does claiming prevent an old worker from continuing its effect?
4. Why not set "done" before calling an external service?
5. Does delivery count equal the number of failed business processing attempts?
6. Why is ACKing first and then writing DLQ dangerous?
7. When does trimming destroy retry capability?
8. Why can group lag equal 0 while unfinished work still remains?

A satisfactory submission must prove the job lifecycle across interruption points, along with how redelivery is distinguished from duplicate effects. Reading messages and sending ACK is only the easy part of a queue.