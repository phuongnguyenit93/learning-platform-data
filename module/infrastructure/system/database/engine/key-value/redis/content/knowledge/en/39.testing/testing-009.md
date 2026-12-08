# Testing Recovery from RDB, AOF, and Backups

## 1. Having Persistence Files Does Not Guarantee Service Recovery

A directory containing `dump.rdb` or a set of AOF files proves Redis wrote some artifact. It does not prove the artifact is recent enough, complete, uncorrupted, portable to another machine, and readable by the application after loading.

Recovery tests must answer at least four questions:

1. Does Redis load the expected dataset?
2. Which writes are preserved, lost, or undetermined per policy?
3. How long does it take before the application can actually serve data, rather than just seeing the Redis process start?
4. Does the procedure still work without access to the source machine/volume?

RDB, AOF, and backups serve different roles:

| Mechanism | Primary Role in This Lesson |
| --- | --- |
| RDB | Point-in-time representation of the dataset |
| AOF | Reconstructs state from a base dataset and changes recorded in the corresponding format |
| Backup | An artifact/artifact set stored independently to recover from source loss or corruption |
| Replication | Maintains a live copy via replication protocol; not a backup history by itself |

An accidental delete can be propagated to both AOF and replicas. Thus, "having persistence" and "having a pre-deletion snapshot to restore from" are two different requirements.

## 2. Distinguish Three Tests Commonly Lumped Together as "Restart"

| Test | How It Is Triggered | What Does It Verify? |
| --- | --- | --- |
| Clean shutdown then start | Redis gets a chance to run its shutdown procedure | Shutdown/startup path and data flushed along that path |
| Process crash then start on old storage | Kill process abruptly, keep volume | Loading persisted data without a clean shutdown |
| Restore from backup to a new target | Use backed-up artifacts on clean target storage | Recoverability without depending on source storage/process |

Never use a clean shutdown to draw conclusions about crash resilience. Redis may flush or trigger a snapshot during shutdown; if a test accidentally gives it an extra opportunity to write, results no longer reflect an abrupt crash. Shutdown options are described in [SHUTDOWN](https://redis.io/docs/latest/commands/shutdown/).

Likewise, never call restarting the same container/volume complete disaster recovery. Leaving the source machine intact leaves backup download, read permissions, decryption keys, provisioning, and clean target storage untested.

## 3. RPO and RTO Require Concrete Measurements

**RPO** describes acceptable data loss. **RTO** describes service recovery duration per operational definition.

For an ordered single-threaded workload, you can record:

```text
last acknowledged write:   seq 120
last verified durable cut: seq 100
recovered complete prefix: seq 117
```

Distinct metrics:

- Acknowledged writes missing after recovery: `3` in the example if seq `118–120` are actually absent.
- Verified durable checkpoint: seq `100`, serving as the guaranteed floor in the test.
- Time elapsed from incident to the last consistently recovered write: a time-based RPO view for that workload.

Never report only the highest surviving ID if gaps exist earlier. Verify the full ID/record set and consistency of prefixes or business transactions.

For RTO:

```text
incident detected
  -> select the right backup
  -> provision target environment
  -> download/decrypt/validate artifacts
  -> Redis loads data
  -> application verifies and resumes serving
```

You can measure Redis `load_duration` separately, but do not call it full-service RTO if the remaining steps are excluded. Lock start/end points, units, and workload before running.

## 4. Use an Oracle Outside the Source Redis

An **oracle** is an independent source of expected data used to judge whether recovery succeeded. If after a crash you query the old source Redis to find out what ought to exist, the test may have lost both its yardstick and its data.

A test manifest might look like:

```json
{
  "runId": "recovery-2026-11-29-a",
  "redisImage": "redis:7.4.12-alpine",
  "persistenceMode": "rdb-only",
  "checkpointSeq": 100,
  "acknowledgedSeq": 120,
  "expectedProfile": "Nguyễn An",
  "longLivedExpireAtMs": 1795971600000,
  "shortLivedExpireAtMs": 1795968005000,
  "artifactFiles": [
    {"path": "dump.rdb", "sha256": "<artifact checksum>"}
  ]
}
```

Timestamps and checksums in that block are illustrative and must be recorded by the harness from a real run. Keep the manifest outside the destructible instance/volume; never store the sole oracle inside the same Redis whose volume gets wiped.

Never mark a write "acknowledged" before actually receiving the response. In-flight commands when the process dies have unknown outcomes. Separating `acknowledged`, `notSent`, and `unknown` prevents false conclusions about data loss or duplicate execution.

## 5. Dataset Must Verify Content, Types, and Lifecycles

A small yet meaningful fixture:

```redis
SET recovery:run-id recovery-2026-11-29-a
SET recovery:profile:42 "Nguyễn An"
HSET recovery:order:731 status PAID amountMinor 125000 currency VND
SADD recovery:tags redis java
ZADD recovery:ranking 100 user-a 200 user-b
XADD recovery:events 1-0 type ORDER_CREATED orderId 731
XGROUP CREATE recovery:events workers 0
XREADGROUP GROUP workers consumer-a COUNT 1 STREAMS recovery:events >
SET recovery:deleted expected-to-be-deleted
DEL recovery:deleted
```

Names apply only to an isolated test environment. Stream ID `1-0` gives a deterministic oracle; if using auto-generated IDs, store the actual ID in the oracle.

The fixture should also include keys driven by harness-computed timestamps:

- Non-expiring keys that must survive at the expected checkpoint.
- Keys with deadlines past the test window that must retain valid deadlines.
- Keys with short deadlines guaranteed to have passed by verification time, which must be absent.
- Sequential keys `1..N` to measure the surviving cut.
- A deletion executed before the checkpoint to confirm deleted data does not resurrect.

For Streams, payload recovery alone does not prove consumer group state is right. Verify groups, pending entries, consumers, and recovery behavior per contract. Never auto-acknowledge pending entries simply because a restore occurred; business side effects outside Redis may have already happened prior to the crash.

## 6. Separate RDB-Only and AOF-Only Fixtures

The snippets below are configurations for **test instances**, not demands to change production configurations.

RDB-only with test-triggered checkpoints:

```text
port 6379
dir /data
dbfilename dump.rdb
save ""
appendonly no
rdbchecksum yes
```

Disabling automatic save schedules in the fixture prevents unexpected background snapshots from shifting the chosen checkpoint. The test still invokes `BGSAVE` explicitly rather than disabling RDB creation altogether.

AOF-only to test periodic fsync policies:

```text
port 6379
dir /data
save ""
appendonly yes
appendfsync everysec
appenddirname appendonlydir
appendfilename appendonly.aof
aof-use-rdb-preamble yes
auto-aof-rewrite-percentage 0
no-appendfsync-on-rewrite no
aof-load-truncated yes
```

Disabling auto-rewrite in a basic fixture keeps the experiment simple; rewrite tests require a separate fixture/scenario. Also record `aof-load-truncated` because it alters how an incomplete AOF tail is handled.

With containers, `/data` must sit on storage with the right lifecycle. Retain the volume for crash/restart tests; create a clean separate volume/directory for restore tests. A fresh container lacking mounted artifacts starts an empty Redis, not proof of successful recovery.

Option names and semantics must match your version; cross-check [redis.conf for Redis 7.4](https://raw.githubusercontent.com/redis/redis/7.4/redis.conf).

## 7. RDB Test: Create Checkpoint, Write More, Then Crash

A reproducible scenario:

| Step | Action | Oracle |
| --- | --- | --- |
| 1 | Start RDB-only on clean storage | No prior artifacts exist |
| 2 | Write fixture and seq `1..100`; pause writer | Expected checkpoint is `100` |
| 3 | Invoke `BGSAVE` and wait for this save to complete | Completed artifact exists |
| 4 | Copy artifact, checksum, and manifest to independent storage | Backup cut is `100` |
| 5 | Write seq `101..120` and collect ACKs | Data exists only in RAM in this fixture |
| 6 | Kill process abruptly, no clean shutdown | Keep source storage |
| 7 | Restart from RDB or restore backup to fresh target | Seq `1..100` present; `101..120` outside cut |

`BGSAVE` returns that background saving started or was handled per command rules; that reply does not mean the new file has finished writing. See [BGSAVE](https://redis.io/docs/latest/commands/bgsave/).

Pausing the writer during snapshot capture creates a clean cut for basic tests. When writing continuously during `BGSAVE`, the snapshot reflects Redis's point-in-time fork semantics rather than the moment the completion notification is observed. Concurrent tests require an oracle reflecting that cut point.

Do not use `docker stop` as a stand-in for an abrupt crash; it typically gives the process a chance to handle shutdown signals. A fixture fault injector can force-kill the test process/container, e.g., `docker kill --signal=KILL <test-container>`. Such commands belong strictly to test-owned resources, never live environments.

## 8. Wait for the Right BGSAVE with a Bounded Condition

Commonly used fields include `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, and `rdb_saves` where supported by the version. Checking `in_progress=0` alone is insufficient: a new save that has not started or one that failed can also report `0`. Fields are documented in [INFO persistence](https://redis.io/docs/latest/commands/info/).

Java 17 helper example with Lettuce and Awaitility, in a fixture with no competing save tasks:

```java
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

import static org.awaitility.Awaitility.await;

static Map<String, String> parseInfo(String text) {
    Map<String, String> fields = new HashMap<>();
    for (String line : text.split("\\r?\\n")) {
        int separator = line.indexOf(':');
        if (separator > 0 && !line.startsWith("#")) {
            fields.put(line.substring(0, separator), line.substring(separator + 1));
        }
    }
    return fields;
}

static void createVerifiedRdb(RedisCommands<String, String> redis) {
    Map<String, String> before = parseInfo(redis.info("persistence"));
    long previousSaves = Long.parseLong(before.get("rdb_saves"));
    redis.bgsave();

    await().pollInterval(Duration.ofMillis(100))
        .atMost(Duration.ofSeconds(30))
        .until(() -> {
            Map<String, String> now = parseInfo(redis.info("persistence"));
            return "0".equals(now.get("rdb_bgsave_in_progress"))
                && "ok".equals(now.get("rdb_last_bgsave_status"))
                && Long.parseLong(now.get("rdb_saves")) > previousSaves;
        });
}
```

If the server version lacks a field expected by the fixture, fail as incompatible rather than defaulting a missing field to success. If competing saves can run concurrently, an incrementing counter alone does not prove which `BGSAVE` completed; control the fixture or add evidence correlation.

`LASTSAVE` returns a second-resolution Unix timestamp of the last successful save, useful for inspection but not a unique ID per snapshot. Two saves finishing within the same second cannot be distinguished by timestamp comparison alone. See [LASTSAVE](https://redis.io/docs/latest/commands/lastsave/).

After the save condition succeeds, still check that the expected file exists, verify size/checksum, and finally load the artifact to verify the dataset. Status counters never replace an actual restore test.

## 9. RDB Backup and Independent Restore

Basic procedure:

1. Confirm snapshot completion and that the file is published under `dir`/`dbfilename`.
2. Copy the completed artifact to the test backup store.
3. Compute checksums and record run ID, checkpoint, version, and required metadata.
4. Provision clean target storage and place the RDB where the restore configuration expects it.
5. Start a compatible Redis with `appendonly no` for an RDB-only test.
6. Wait until loading finishes, connect with a fresh client, and validate against the oracle.

Redis writes to a temporary file and atomically renames it to the target filename; an already published RDB is not modified in place during normal snapshots. Thus, published artifacts can be copied while the server runs, provided you select the right cut and verify the copy. This mechanism is explained in [Redis persistence and backup](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

Never leave an old AOF directory at the target that causes Redis to load from a different source than the RDB under test. Clean targets and explicit persistence settings prevent tests from passing off leftover data from prior runs.

Restoring to the new target must succeed even with the source unreachable. That catches accidental dependencies on source-only paths or volumes.

## 10. AOF Tests Must Account for fsync Policy

The three policies serve different goals:

| Policy | What Tests Need to Examine |
| --- | --- |
| `always` | Write path fsyncs per policy before the corresponding reply |
| `everysec` | An un-fsynced write window exists; measure retained data and confirmed checkpoints |
| `no` | Relies on OS/storage flushing buffers to the device |

Never promise an absolute data-loss SLA from the name `everysec` alone. Outcomes depend on the injected fault, rewrite/fsync interactions, OS, and storage. In particular, **killing the Redis process does not wipe the OS page cache**. A `SIGKILL` test can retain every recent write even though they were never guaranteed to survive host power loss.

Therefore:

- Do not require an `everysec` test to lose one second of data in order to PASS.
- Observing zero data loss across repeated `SIGKILL` runs does not prove safety against power loss.
- Host/VM/storage-loss tests are a separate experimental tier requiring appropriate infrastructure.
- Report the exact fault injected and the guarantees actually tested.

You can read version-specific AOF handling in the [Redis 7.4 AOF source](https://raw.githubusercontent.com/redis/redis/7.4/src/aof.c).

### 10.1. Create a Verifiable Durable Cut

On Redis 7.2 or later with AOF enabled, `WAITAOF` can wait for earlier writes on the **same connection** to be fsynced as requested:

```redis
SET recovery:seq:000100 value-100
WAITAOF 1 0 5000
```

This example requests local confirmation and zero replicas. Verify the returned count meets the requested threshold; a timeout must not count as a successful checkpoint. If the harness opens a fresh `redis-cli` connection for `WAITAOF` after a writer used another connection, do not attribute "all writes from that writer are durable" to the new call.

`WAITAOF` is not present in all versions and does not provide cross-system atomic transactions or immunity to all storage failures. It supplies concrete evidence to establish a test checkpoint. See [WAITAOF](https://redis.io/docs/latest/commands/waitaof/).

### 10.2. Oracle for the everysec Test

A scenario:

```text
Write seq 1..100 -> verify durable cut 100
Write seq 101..120 -> record actual ACK/unknown outcomes
Inject defined crash -> restart
```

PASS when pre-cut data is preserved per fixture assumptions, the recovered dataset is consistent, and post-cut entries are accurately reported. Seq `101..120` may survive; having more than the checkpoint is not a failure. If an earlier seq is missing while a later seq is present, investigate the gap or oracle rather than reporting "lost a few trailing records".

## 11. Redis 7+: AOF Is a Multi-File Set

The multi-part AOF layout includes:

```text
appendonlydir/
  appendonly.aof.manifest
  appendonly.aof.<n>.base.rdb       or base in the corresponding format
  appendonly.aof.<m>.incr.aof
  ... any additional incremental parts referenced by the manifest
```

Exact filenames and sequence numbers come from the real artifacts; never hardcode an assumption of exactly one base and one incremental file. The manifest specifies which files to load and in what order. Base files may carry a `.rdb` extension due to the RDB preamble even though they belong to an AOF set.

Copying only a single file named `appendonly.aof` per legacy guides can fail. Tests must verify the entire referenced set and never mix one generation's manifest with another generation's base/incremental files.

A simple AOF backup can be taken after cleanly stopping/quiescing the source per procedure, copying the complete directory, and restoring to clean storage. This tests restore mechanics; never substitute that clean-stop flow for crash/fsync testing.

For online backups on versions without dedicated artifact-snapshot mechanisms, coordinate rewrites and copying according to version-specific guidance. A test procedure may disable auto-rewrite, await any active rewrite, prevent manual rewrites during the copy window, and restore the policy afterward. Merely observing `aof_rewrite_in_progress=0` once while another task can start a rewrite immediately does not create a safe copy boundary.

## 12. Rewrite Tests: Do Not Let Backups Mix File Generations

Rewriting compacts/transforms the AOF representation to reconstruct state rather than disabling persistence. With writes occurring during a rewrite, test:

1. Establish a known base cut and keep a writer appending sequential records.
2. Trigger a controlled rewrite.
3. Track rewrite progress/outcome via `INFO` and version-appropriate logs.
4. Inject failures at chosen points: before the new set is published or right after publication.
5. Restart using the valid artifact set retained by Redis, checking the cut and acknowledged writes.
6. Run a separate backup test to verify the procedure never copies mixed files from two generations.

Do not assert that file counts or byte sizes after rewrite are always below a fixed threshold without considering the dataset. The primary objective is loadability and state integrity, not just smaller files.

Valuable negative tests include a missing manifest-referenced incremental file, a corrupted manifest, a base file with an invalid checksum, or a truncated copy. Tests should explicitly detect and refuse to publish an invalid backup rather than silently starting an empty Redis and reporting the service is up.

## 13. Inspect Artifacts via Both Utilities and the Application

Two complementary verification layers exist:

| Layer | Example | What It Does Not Replace |
|---|---|---|
| Artifact structure | Checksums and version-matched `redis-check-rdb`/`redis-check-aof` | Does not know whether business data is complete |
| Server load | Redis loads successfully and exits loading state | Does not know whether the right checkpoint/namespace loaded |
| Data oracle | Correct values, types, TTLs, seqs, and business invariants | Does not prove RTO on production-scale datasets |
| Application read path | Real client/serializer/schema reads properly | Does not test every storage failure mode |

Offline utility example on an RDB copied to a staging area:

```text
redis-check-rdb /restore-work/dump.rdb
```

For multi-part AOF, use matching-generation tools and pass the manifest/file set as supported by the utility. Never pass an arbitrary incremental file and treat its PASS as a PASS for the entire backup. Utility source can be referenced at [redis-check-rdb](https://raw.githubusercontent.com/redis/redis/7.4/src/redis-check-rdb.c) and [redis-check-aof](https://raw.githubusercontent.com/redis/redis/7.4/src/redis-check-aof.c).

Keep the original artifact immutable. If a test evaluates truncation/repair options (`--fix`), operate on a working copy, log removed bytes/records, and validate against the oracle afterward. `--fix` trades away data; "utility repaired the file" does not equal "zero data loss".

## 14. Truncated AOF Tails Differ from Mid-File Corruption

When a process dies or a write fails, the AOF tail may be incomplete. Load behavior depends on format, corruption location, and settings such as `aof-load-truncated`.

Separate two tests:

- **Truncated tail:** copy the test artifact and truncate at a controlled boundary; confirm server/tools obey policy and report lost trailing data.
- **Mid-history corruption:** corrupt an earlier section; never assume Redis can skip over it and proceed as if nothing happened.

Inspect logs/warnings, exit codes, recovered data extent, and whether the system blocks flawed artifacts from being labeled valid backups. Never check only whether the port opened.

If policy permits loading a truncated tail, the test can PASS on "consistent recovery per policy" while still reporting the amount of lost data. Do not collapse both outcomes into a single "OK".

## 15. TTL Continues Elapsing While Offline

A key with 10 minutes remaining at backup time does not automatically get 10 fresh minutes starting from restore time. Redis stores expiration deadlines using its time model; offline time still counts. When restored after the deadline, the key is legitimately gone.

Tests should record expected deadlines rather than only "initial TTL 600 seconds". For example:

```text
key deadline   = 12:10
backup taken   = 12:00
restore done   = 12:06
expected TTL remaining ≈ 4 minutes, with operation/clock tolerance
```

If restore finishes at 12:12, expecting another 10 minutes is an incorrect assertion. Expiration timing behavior is described in [EXPIRE](https://redis.io/docs/latest/commands/expire/).

Separate these checks:

- Non-expiring keys do not accidentally acquire TTLs.
- Long-lived keys keep deadlines within reasonable tolerance.
- Expired keys are never resurrected by a `SET` giving them a brand-new out-of-contract TTL.
- Clock skew between source, target, and harness is measured/bounded in the fixture.

If the application restores sessions, presence, locks, or idempotency records, checking key existence alone is insufficient. Deadlines and external evidence may already be stale: a lock restored from backup does not prove the old worker still holds valid authority, while a missing deduplication marker can allow a message to run again.

## 16. Java Verifier Checking Restored Content

Core verification using Lettuce/JUnit over a **fresh connection to the restore target**:

```java
import io.lettuce.core.api.sync.RedisCommands;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

static void verifyCoreDataset(
        RedisCommands<String, String> restored,
        String expectedRunId) {
    assertEquals(expectedRunId, restored.get("recovery:run-id"));
    assertEquals("Nguyễn An", restored.get("recovery:profile:42"));
    assertEquals("string", restored.type("recovery:profile:42"));

    assertEquals(Map.of(
        "status", "PAID",
        "amountMinor", "125000",
        "currency", "VND"
    ), restored.hgetall("recovery:order:731"));
    assertEquals(Set.of("redis", "java"), restored.smembers("recovery:tags"));
    assertEquals(Double.valueOf(200),
        restored.zscore("recovery:ranking", "user-b"));
    assertNull(restored.get("recovery:deleted"));
    assertEquals(1L, restored.xlen("recovery:events").longValue());
}
```

This only verifies the non-expiring core dataset. Add checks for sequences, Streams groups/PEL, deadlines, and application invariants per manifest; never treat these few assertions as sufficient for every backup.

For sequentially written keys over one connection, you can find the complete prefix:

```java
static int completePrefix(
        RedisCommands<String, String> restored, int lastAcknowledged) {
    int prefix = 0;
    boolean gapSeen = false;
    for (int seq = 1; seq <= lastAcknowledged; seq++) {
        String key = "recovery:seq:" + String.format("%06d", seq);
        String value = restored.get(key);
        if (value == null) {
            gapSeen = true;
        } else {
            assertEquals("value-" + seq, value);
            assertFalse(gapSeen, "Recovered a later seq after a missing earlier seq");
            prefix = seq;
        }
    }
    return prefix;
}
```

This helper assumes each seq is written once with no deletes, TTLs, or concurrent writes on those keys. For multi-threaded workloads or complex transactions, build an operation-set/history oracle instead of a simple prefix check.

Reading key-by-key suits small fixtures for clarity. For larger datasets, verifiers can batch/scan and compute canonical checksums within load limits while retaining per-type mismatch detection.

## 17. Recovering the Service, Not Just Core Data

Once Redis finishes loading, verify through the application path:

- Codecs/serializers decode data under the deployed schema.
- Secondary indexes and inter-key links satisfy required invariants.
- Script caches reload when needed; never assume `EVALSHA` survives restarts.
- Pending messages follow valid recovery paths without duplicate side effects.
- Caches rebuild within bounds if some entries are gone.
- Clients connect to the new endpoint/role rather than clinging to old source connections.

A structurally valid RDB/AOF might contain data a newer application version cannot parse. Compatibility tests should restore with supported Redis versions and read via the target application/schema version. Upgrading Redis and loading files back into an older Redis has no automatic backward-compatibility guarantee.

If modules, configs, certificates, ACLs, or secrets are needed to fetch/use backups, verify their provisioning in the restore environment. Data files do not replace complete deployment configuration.

## 18. Scenarios That Easily Produce False PASSes

| Test Pattern | Why It Can Be Wrong |
| --- | --- |
| Checking only `PONG` | An empty Redis also responds `PONG` |
| Counting keys only | Wrong values/types/namespaces still yield the same key count |
| Restoring into the old volume | Data might simply linger from the prior run |
| Both RDB and AOF present without knowing which loaded | You might be testing the wrong artifact |
| Clean shutdown for a crash test | Gave Redis an extra chance to flush writes |
| Sleep-based checkpoints | Save/fsync might still be running or pass by luck |
| Losing data when oracle lives on the source | Lost the baseline needed to detect missing records |
| Uncoordinated AOF copy during rewrite | Can miss or mix file generations |
| Zero loss seen under `SIGKILL` | Does not verify power-loss/storage-loss safety |
| Utility PASS while skipping application checks | Misses schema, TTL, and business invariants |

In Cluster, per-node backups do not automatically form a cluster-wide snapshot at one consistent business instant. Define per-shard cut requirements, metadata/topology, and cross-shard consistency handling. Standalone tests cannot prove full-Cluster restore capability.

Newer Redis versions may introduce dedicated backup commands; for instance, a `BACKUP` command family appears in versions newer than this lesson's 7.4 fixture. Use them only where supported and test the matching seal/copy/restore workflow—never drop newer commands into a 7.4 runbook assuming they work.

## 19. Failure Matrix and Test Report

A matrix should include at least:

| Category | Scenarios |
| --- | --- |
| Checkpoint | Save succeeds; save fails; stale artifacts cannot be mistaken for fresh backups |
| Crash | Before/after RDB cut; before/after AOF fsync cut |
| Rewrite | Before/after publishing new set; active writer ongoing |
| Artifact | Missing file, bad checksum, truncated tail, mismatched manifest |
| Storage | Wrong permissions, out of disk space, wrong mount path in fixture |
| Restore | Clean target, unreachable source, pull from backup repository |
| TTL/schema | Keys expire accurately; application serializer/version reads cleanly |
| Service | Readiness time, client reconnect, message/idempotency recovery |

An illustrative report:

```text
RUN_ID: ...
REDIS_IMAGE / APP_VERSION: ...
CONFIG_FINGERPRINT: ...
FAILURE_MODEL: process-SIGKILL / restore-to-fresh-target / ...
ARTIFACTS + CHECKSUMS: ...
CHECKPOINT_SEQ: ...
ACKNOWLEDGED_SEQ: ...
UNKNOWN_OPERATIONS: ...
RECOVERED_COMPLETE_PREFIX: ...
DATA_VALIDATION: PASS/FAIL, exact error
TTL_VALIDATION: PASS/FAIL, deadline and tolerance
RECOVERY_DURATION: detect/download/load/verify/total
ACCEPTANCE: PASS/FAIL per defined RPO/RTO
LIMITS: untested failure modes or topologies
```

Never log only "backup succeeded". Retain evidence of the latest restore verification and timestamp; a fresh backup taken today that has never been test-loaded has far lower confidence than a procedure-verified set.

## 20. Practice Exercises and Self-Check Questions

Perform these sequentially in an owned test environment:

1. Create an RDB-only fixture, checkpoint at seq 100, append writes, then crash; verify the post-load cut.
2. Copy the RDB to an independent store and restore to clean storage without the source volume.
3. Run an AOF `everysec` fixture with a verified durable cut, reporting post-cut survivors rather than forcing data loss.
4. Add a rewrite and multi-file backup test verifying the manifest and file set.
5. Corrupt a copy of an artifact to verify detection and error reporting.
6. Add short/long-TTL keys and a deadline-based verifier.
7. Measure the full restore path on a larger dataset, separating total RTO from Redis load time.

Questions to answer:

1. Why does a clean shutdown not substitute for a process crash test?
2. What do `PONG` and key counts fail to prove?
3. Does `BGSAVE` returning mean the file has finished writing?
4. Why does `SIGKILL` preserving all writes not prove safety against machine power loss?
5. In a multi-part AOF, how must the manifest and referenced files be preserved?
6. Does a key with 10 minutes of TTL remaining at backup time retain 10 minutes starting from restore?
7. Does `redis-check-aof --fix` succeeding mean zero data was lost?
8. When restoring messages/idempotency records from an older cut, why must you check external business side effects?

A trustworthy recovery plan must execute end-to-end from independent artifacts, onto a clean target, against a clear oracle and RPO/RTO criteria. RDB and AOF provide persistence mechanisms; tests must prove those mechanisms and operational procedures actually restore the data, deadlines, and commitments the application promises.