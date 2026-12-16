# Designing Caches Aligned with File Data Versions

## 1. Why Must Caches Be Bound to Data Versions?

Caching reduces file reads, record decoding, checksum verification, and data-structure reconstruction. However, a cache is only correct when the cached value corresponds to the exact version of data the request is reading.

Suppose an application stores records in segments on disk. The cache keys records by file path and record ID. After compaction creates a new segment, the record ID remains the same, yet its content was transformed or updated. Without generation/version in the cache key, the application can return a stale object even though the current file has changed.

Common mistakes:

- Using `Path` as the sole cache key.
- Using record ID while omitting revision or generation.
- Clearing caches only in the writer process while other processes retain stale caches.
- Using TTLs to assume stale data disappears in time.
- Populating caches before data has been durably committed.
- Reusing generation IDs after deleting old files.

Core principle: **cache keys must identify the version of the data, not merely the location of the data**.

## 2. Define the Consistency Contract Before Designing the Cache

Before picking LRU, TTL, or map structures, define what kind of data freshness the application promises to return:

| Read Contract | Meaning | How to Select Version |
| --- | --- | --- |
| Latest/strong read | Read the newest committed version at request start | Resolve manifest/current generation before cache lookup |
| Snapshot read | Read consistently against a chosen snapshot | Request carries a fixed generation ID |
| Bounded staleness | Tolerate stale data up to a bounded window | Refresh current generation on a bounded schedule |
| Eventual consistency | Processes may refresh caches at different speeds | Use change notifications and reconciliation |

TTL alone does not provide strong consistency. If a cache entry has 10 minutes remaining on its TTL while the generation has changed, a request requiring the latest state can still receive stale data unless the current version is checked.

A system may support multiple contracts: reporting queries use snapshot reads, latest-state APIs use latest reads, and dashboards may accept bounded staleness.

## 3. Data Versioning in File Stores

Maintain a stable version identifier at the store or generation level. Generation metadata may include:

~~~json
{
  "storeId": "orders-main",
  "generationId": "gen-000042",
  "commitSequence": 918273,
  "schemaVersion": 4,
  "createdAt": "2026-12-09T04:30:00Z",
  "segments": [
    {
      "segmentId": 17,
      "file": "segment-000017.dat",
      "firstSequence": 900001,
      "lastSequence": 918273,
      "sizeBytes": 73400320,
      "sha256": "..."
    }
  ]
}
~~~

In this example:

- `storeId` distinguishes stores.
- `generationId` identifies an immutable snapshot or file generation.
- `commitSequence` marks the committed record boundary.
- `schemaVersion` selects a compatible decoder.
- `segmentId` and sequence range bound data within the generation.
- Digests verify file content when populating caches.

Generation IDs must never be reused. Use monotonically increasing numbers, UUIDs, or store-issued unique IDs. If an old generation name is reused for new bytes, stale cache entries can be mistaken for new data.

## 4. What Components Should a Cache Key Contain?

A record cache key may contain:

| Component | Role |
| --- | --- |
| `storeId` | Prevents key collisions across stores |
| `generationId` | Distinguishes data generations |
| `segmentId` | Identifies the segment |
| `recordSequence` or `recordId` | Identifies the record |
| `schemaVersion` | Selects byte decoding rules |
| `decoderVersion` | Distinguishes decoder logic versions if needed |
| `projection/locale/policy` | Distinguishes derived outputs that depend on presentation or policy |

If caching immutable raw bytes, `schemaVersion` might not be needed in the raw-byte cache key, but it is mandatory in the decoded-object cache key. If caching policy-normalized outputs, include the policy version as well.

Example:

~~~text
orders-main
+ gen-000042
+ segment-000017
+ sequence-918273
+ schema-v4
+ decoder-v2
~~~

Do not mechanically dump every field into keys. Include every factor capable of changing the cached result—and omit none that matter.

## 5. Why Are Paths or Filenames Insufficient as Cache Keys?

A `Path` identifies a name in the filesystem namespace, not immutable content.

A path like `data/current.dat` may point to:

- Old content prior to an atomic replace.
- A new generation after a manifest/pointer swap.
- A recreated file after the previous file was deleted.
- The same name under a changed schema or interpretation.

Even file metadata attributes are weak version tokens:

- `lastModifiedTime` may have coarse resolution or fail to reflect every change.
- `size` stays identical when bytes inside are modified in place.
- `fileKey` is provider-dependent, may not exist, and is not globally permanent.
- Inodes or file identities can be reused after deletion.

Size, mtime, and `fileKey` can serve as best-effort change hints, but correctness should rest on generation IDs or revisions managed by the commit protocol.

## 6. Prefer Immutable Generations

The easiest design to cache is one where published data is never mutated in place.

~~~text
generation-41/
  manifest.json
  segment-0001.dat
  segment-0002.dat

generation-42/
  manifest.json
  segment-0001.dat
  segment-0002.dat

CURRENT -> generation-42
~~~

The writer builds a new generation in its own directory, writes all segments, calls `force`, verifies checksums, and finally updates `CURRENT`/manifest. Once published, segment contents never change.

Benefits:

- Cache keys include generation ID, eliminating mass invalidation on every publish.
- Readers pinning an old generation continue reading consistently.
- New readers resolve the new generation and use distinct keys.
- Old generations can be retained for rollback and active readers.
- Files are never modified in place under an existing cache key.

Immutable generations simplify both cache invalidation and snapshot consistency.

## 7. Publishing Generations via Manifests

A publication workflow may follow:

1. Allocate a new generation ID.
2. Create the new generation directory/files.
3. Write segments and metadata.
4. `force` each file per durability policy.
5. Verify checksums, sequences, and schemas.
6. Write a temporary manifest containing the generation ID and commit sequence.
7. `force` the temporary manifest.
8. Atomically move the manifest to `CURRENT` or swap the pointer.
9. Sync the directory as required by durability and platform capabilities.
10. Acknowledge the writer only after the commit point.

Manifests must always point to complete generations. If a crash happens before publish, the new generation is an orphan and the old manifest still defines active data. If a crash happens after publish but before ACK, the commit may have succeeded; retried requests need idempotency keys.

Atomic move prevents readers from seeing half-written manifests when supported by the provider. It does not automatically `force` generation contents or directory metadata.

## 8. Latest-Read Flow with Caching

A latest read should follow this sequence:

~~~text
Receive request for latest data
          |
          v
Read/resolve current manifest
          |
          v
Obtain generationId + commitSequence
          |
          v
Build versioned cache key
          |
          v
Lookup cache
    /           \
   hit          miss
   |              |
   v              v
Return object   Read segment
for generation    |
                  v
              Verify length/checksum
                  |
                  v
              Decode per schema version
                  |
                  v
              Insert into cache under that key
                  |
                  v
              Return object
~~~

Crucially, resolve the generation before looking up the cache. Looking up by record ID first and checking the manifest afterward risks returning stale data right away.

If manifests are cached in-process, the read contract must specify the maximum refresh interval. Strong latest reads require a reliable way to observe the latest commit before constructing the key.

## 9. Snapshot Readers Must Pin Their Generation

A long-running report may read thousands of records. Re-resolving `CURRENT` on every read risks mixing records from generation 41 and generation 42.

Instead, at the start of the report:

1. Resolve the manifest once.
2. Record the generation ID and commit sequence.
3. Pin that generation for the duration of the request.
4. Build all cache keys with the pinned generation.
5. Release the pin when the request finishes.

Snapshot readers always use their pinned generation in cache keys, even if `CURRENT` advances mid-report.

A retention protocol is needed so pinned generations are not deleted prematurely. In-process reference counts are insufficient across multiple processes; use shared leases, locks, or epoch/grace periods.

## 10. Invalidation and Versioned Keys Solve Different Problems

Invalidation removes old entries to free memory or reduce accidental misuse. Versioned keys ensure new versions never collide with old keys.

Example:

~~~text
Cache:
  (gen-41, order-100) -> value A
  (gen-42, order-100) -> value B
~~~

When generation changes from 41 to 42:

- Latest reads use key `gen-42` and cannot receive value A.
- Snapshot readers pinning `gen-41` can still use value A.
- `gen-41` entries can be evicted once readers and the rollback window finish.

Correctness should therefore never depend on timely deletion of old entries. Invalidation manages memory and trims stale state; generation in the key provides data isolation.

## 11. Cache Invalidation Within a Single Process

When only one process writes data, it can update `activeGeneration` in memory after commit:

- Writer writes and forces new data.
- Publishes new manifest/generation.
- Updates `activeGeneration`.
- Subsequent latest reads use the new generation.
- Old cache entries are retained or evicted per retention rules.

Never update `activeGeneration` before commit. If the cache exposes an unpersisted generation and the process crashes, callers may have read data that vanishes on restart.

If caches store committed values, insert entries only after the commit point is confirmed. Speculative data belongs in a transaction-local context, never in the shared committed cache namespace.

## 12. Cache Invalidation Across Multiple Processes

Each process has its own heap and cache. When Process A publishes a new generation, Process B does not automatically know without a notification or metadata-check protocol.

Options:

- Have every latest read read the small manifest from the filesystem.
- Poll the manifest periodically and accept bounded staleness.
- Send notifications over IPC/message bus, prompting receivers to re-read the manifest.
- Use `WatchService` as a hint to refresh the manifest.
- Use a commit index or metadata store with suitable consistency guarantees.

`WatchService` must never be the sole source of truth: events can be coalesced, delayed, overflowed, or missed while a process is down. Upon receiving an event, re-read the manifest and verify the generation.

For strong latest reads, processes must have a way to confirm the current generation at read time. For bounded staleness, document the refresh interval and maximum acceptable lag.

## 13. Do Not Substitute TTL for Versioning

TTL helps bound object retention and evict idle entries, but TTL never guarantees timely visibility of new data.

Example with a 60-second TTL:

- Writer commits a new generation immediately after an old cache entry is populated.
- Reader process receives no invalidation event.
- For the remaining 60 seconds, stale entries may still be served.

If the contract permits up to 60 seconds of staleness, that is acceptable. If latest data is required, check the generation before querying the cache.

Use TTL for lifecycle management and bounded-staleness policies, never as proof that cached data is still current.

## 14. Negative Caches Must Also Be Versioned

Negative caching stores "not found" outcomes to avoid repeated file reads. However, a record may be created in a newer generation.

Example:

- Generation 41 lacks `order-100`.
- Cache records `NOT_FOUND` for `order-100`.
- Writer publishes generation 42 containing `order-100`.
- Without generation in the negative key, readers still receive `NOT_FOUND`.

Negative caches should use the same version tokens as positive caches. They may use shorter TTLs since new records can appear frequently. Never convert I/O errors or checksum mismatches into `NOT_FOUND` and cache them as valid results.

## 15. Preventing Cache Stampedes on Concurrent Misses

When a new generation is published, many requests may miss the same key simultaneously and redundantly read/decode a large record. This is a cache stampede.

Use single-flight coalescing: only one loader performs the I/O for a cache key while concurrent callers await the same result.

~~~text
Request A ----\
Request B -----+----> Cache miss on same key
Request C ----/             |
                             v
                      Single loader
                             |
                             v
                     Read + verify + decode
                             |
                 +-----------+-----------+
                 |           |           |
               A gets      B gets      C gets
                 same verified result
~~~

Bound concurrent loads and wait timeouts. If a loader fails, never cache the failed future permanently; clear the in-flight entry so subsequent requests can retry per policy.

Never use a single global lock for all keys, as it turns the cache into a bottleneck. Coordinate single-flight per key.

## 16. Java Example: Immutable CacheKey

This example uses a Java 11-compatible class keyed by store, generation, segment, sequence, and decoder version:

~~~java
import java.util.Objects;

final class FileCacheKey {
    private final String storeId;
    private final String generationId;
    private final long segmentId;
    private final long sequence;
    private final int schemaVersion;
    private final int decoderVersion;

    FileCacheKey(
            String storeId,
            String generationId,
            long segmentId,
            long sequence,
            int schemaVersion,
            int decoderVersion) {

        this.storeId = Objects.requireNonNull(storeId);
        this.generationId = Objects.requireNonNull(generationId);

        if (segmentId < 0 || sequence < 0
                || schemaVersion <= 0 || decoderVersion <= 0) {
            throw new IllegalArgumentException("Invalid cache key");
        }

        this.segmentId = segmentId;
        this.sequence = sequence;
        this.schemaVersion = schemaVersion;
        this.decoderVersion = decoderVersion;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof FileCacheKey)) return false;

        FileCacheKey that = (FileCacheKey) other;
        return segmentId == that.segmentId
                && sequence == that.sequence
                && schemaVersion == that.schemaVersion
                && decoderVersion == that.decoderVersion
                && storeId.equals(that.storeId)
                && generationId.equals(that.generationId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(
                storeId,
                generationId,
                segmentId,
                sequence,
                schemaVersion,
                decoderVersion);
    }
}
~~~

The key omits `Path` because generation and segment IDs uniquely identify immutable content. If the same record can be decoded under different locales, projections, or policies, include those versions in the decoded-value cache key.

## 17. Populate the Cache Only After Verifying File Data

Never insert newly read bytes into the cache before verifying framing and checksums.

A loader should:

1. Use the pinned generation to locate the segment.
2. Open the exact file belonging to that generation.
3. Validate segment ID and sequence range.
4. Read the full record by offset/length.
5. Validate length, version, and checksum.
6. Decode into an immutable object.
7. Only then publish the object into the cache.

If the checksum fails, raise a corruption error and emit a metric. Never cache an object decoded from unverified data. Never turn I/O errors into default values, as doing so masks storage failures.

For memory-mapped files, mapped buffers must also be tied to a generation. When `CURRENT` switches, the old mapping still represents the old generation; never rebind that mapping to a new generation key simply because the display path looks identical.

## 18. Protecting Cached Objects Against Mutation

Mutable cached objects allow one caller to alter data seen by other callers. This produces bugs indistinguishable from stale caches even when files have not changed.

Prefer:

- Immutable DTOs or value objects.
- Defensive copies of byte arrays on insertion and retrieval.
- Immutable collections.
- Never sharing `ByteBuffer` instances with mutable `position`/`limit` across threads.
- If caching `ByteBuffer`, give each reader its own read-only duplicate or slice.

Example:

~~~java
final class CachedBytes {
    private final byte[] bytes;

    CachedBytes(byte[] source) {
        this.bytes = source.clone();
    }

    byte[] copyForCaller() {
        return bytes.clone();
    }
}
~~~

Never return the cache's internal array directly. If callers need mutable objects, cache an immutable representation and construct fresh working objects per caller.

## 19. Choosing the Right Cache Tier

A file-backed application can span multiple tiers:

| Tier | Suitable Content | Benefit |
| --- | --- | --- |
| OS page cache | File byte pages | Reduces device reads on repeat access |
| Raw block cache | Verified record/segment bytes | Reduces I/O and repeated reads |
| Decoded object cache | Parsed DTOs or records | Cuts decoding and allocation |
| Index cache | Offsets, key ranges, Bloom filters | Cuts scans and lookups |
| Query/result cache | Versioned query outputs | Cuts repeated computation |

Not every workload needs every tier. If the OS page cache already keeps data hot, a large raw-byte cache can double memory usage for minimal gain. If JSON or protobuf decoding is expensive, a decoded-object cache may yield greater benefit.

Measure hit rates, latency, and memory cost per tier before growing caches.

## 20. Capacity Limits and Eviction Policies

Caches must not grow unboundedly across generations or records. Bound them by byte weight, not merely entry count.

Entries vary widely in weight:

- 200-byte record.
- 20 KiB decoded object.
- 2 MiB index block.

Common policies:

- LRU: retains recently accessed entries.
- LFU/TinyLFU: favors frequently accessed entries.
- Segmented cache: separates hot/cold entries or data classes.
- Weighted eviction: tracks estimated heap/byte footprint.

Once an old generation has no remaining readers and passes its rollback window, evict all entries for that generation. Never delete source files merely because cache entries were evicted; file retention must follow snapshots, logs, and reader pins.

## 21. Metadata Caches and Content Caches Have Different Freshness Needs

Small manifests may be read frequently to resolve the current generation. Record contents can be cached far longer because generations are immutable.

Separate the two layers:

- **Current pointer cache:** holds the active generation; refreshes per the consistency contract.
- **Generation content cache:** holds records/indexes keyed by generation ID; retained until eviction or retention expiration.

Combining both layers forces either overly short TTLs across the entire record cache to keep manifests fresh (hurting hit rates) or long TTLs that serve stale generations to latest reads.

Reading a fresh manifest and querying content under the new generation keeps old record caches usable for snapshot readers while ensuring latest reads hit the right keys.

## 22. When Data Is Updated In Place

Not every file store uses immutable generations. If records are mutated in place, caches need per-record or per-page revisions.

However, incrementing a revision in memory alone is insufficient. Data bytes and revisions must be published under a commit protocol:

- Write the new record to a WAL or alternate slot.
- `force` data per durability policy.
- Publish revision/commit metadata.
- Only then update the committed cache.
- Readers fetch the committed revision before building cache keys.

If the revision increments before data bytes finish writing, caches may load old bytes under a new revision. If data is overwritten before the revision updates, readers may return new bytes under an old key. Use a WAL, dual-slots, or copy-on-write for crisp boundaries.

If revision and data consistency cannot be guaranteed, do not cache mutable data under long-lived keys; read under locks and verify version/checksum every time.

## 23. Handling Caches During Compaction, Snapshots, and Retention

Background maintenance directly interacts with caching:

**Snapshot:** creates a new generation reflecting state at commit sequence S. Latest reads after publish switch to the new generation; older snapshot readers remain on prior generations.

**Compaction:** moves records to different segments, new offsets, or new encodings. Keys scoped by generation/segment/sequence prevent old offsets from being confused with new records.

**Retention:** deletes expired segments or generations. Prior to deletion, verify no reader pins, backups, or cache loaders still require the source files.

**Restore:** may roll generations back to an older snapshot. Never reuse a generation ID previously used for different contents; allocate a new ID or restore into a fresh generation to prevent cache key collisions.

After restore, process caches must resolve the new manifest and discard any `activeGeneration` cached in heap before the incident.

## 24. Cache Consistency and Commit Ordering

A cached write path should follow this sequence:

~~~text
Serialize record
      |
      v
Append to log / write new generation
      |
      v
Force data
      |
      v
Publish manifest or commit sequence
      |
      v
Update active generation/revision
      |
      v
Insert verified value into cache
      |
      v
ACK caller
~~~

If the system updates the cache before committing the manifest, readers can observe non-durable values. If it ACKs before updating the cache/manifest, read-your-writes can fail depending on the API contract.

Allowing a cache miss after write and reloading from disk is simpler than caching speculative data. What matters is that every committed cache entry is tied to a verified commit token.

## 25. Metrics to Verify Cache Correctness and Utility

Monitor both efficiency and freshness:

| Metric | Meaning |
| --- | --- |
| `cache_hits_total` | Hit count |
| `cache_misses_total` | Miss count |
| `cache_hit_ratio` | Hit ratio |
| `cache_bytes` | Total retained bytes |
| `cache_evictions_total` | Evicted entries |
| `cache_load_duration` | Time to read and decode |
| `cache_load_failures_total` | Load failure count |
| `cache_inflight_loads` | Active loaders |
| `cache_singleflight_waiters` | Requests awaiting the same key |
| `active_generation` | Generation currently used by the process |
| `manifest_refresh_age` | Age of the last observed manifest |
| `generation_change_lag` | Delay in observing a new generation |
| `stale_version_rejections_total` | Detected stale keys/versions |
| `checksum_failures_total` | Content verification failures |

A high hit ratio alone does not prove cache correctness. A cache stuck on an old generation can achieve nearly a 100% hit ratio. Track manifest age, generation lag, and stale-version rejections as well.

Do not log full cache keys containing sensitive data. Log controlled store IDs, generation IDs, and record types.

## 26. Testing Versioned Caches

| Scenario | What to Verify |
| --- | --- |
| Repeat read of same record in same generation | Subsequent read can hit cache |
| New generation published | Latest reads use new key |
| Snapshot reader holds old generation | Continues reading pinned snapshot accurately |
| Two processes running concurrently | Peer process detects new manifest within SLA |
| `WatchService` drops events | Polling/reconciliation still detects generation |
| File replaced at identical `Path` | Version token prevents cache collision |
| Same sequence under new schema | Decoder/schema version produces distinct key |
| Negative cache then record created | New generation does not return stale `NOT_FOUND` |
| Concurrent misses on same key | Only one loader reads data |
| Loader hits checksum mismatch | Corrupt data is not cached |
| Loader hits I/O failure | Failed future is cleared and retried per policy |
| Caller mutates returned byte array | Cached value remains unchanged |
| Compaction changes offsets | Generation/segment keys do not serve wrong record |
| Retention deletes generation | Reader pins are respected |
| Restore old snapshot | Fresh generation ID avoids stale cache hits |
| Crash before commit | Speculative value is not exposed as committed |
| Crash after commit, before ACK | Idempotent retry and cache resolve right generation |

Test across two separate processes, not merely two threads in one JVM. Exercise atomic replacement on the target filesystem and inspect readers holding older mappings/channels.

## 27. Workflow for Implementing Generation-Aligned Caches

A practical sequence:

1. Define the contract: latest, snapshot, or bounded staleness.
2. Select generation ID and commit sequence as version tokens.
3. Include store ID, generation, segment/record ID, and decoder version in cache keys.
4. Structure published data as immutable generations whenever feasible.
5. Write and `force` new generations before publishing manifests.
6. Have latest readers resolve manifests before querying record caches.
7. Have snapshot readers pin one generation across the entire request.
8. Cache records only after checksum verification and successful decoding.
9. Use single-flight coalescing for duplicate key misses.
10. Bound caches by byte weight and eviction policies.
11. Synchronize generations across processes via manifest refreshes and notifications.
12. Retain old generations until readers, backups, and rollback windows clear.
13. Measure hit ratios alongside generation lag and freshness.
14. Test crashes, restores, compaction, and cross-process invalidation.

## 28. Pre-Production Cache Checklist

| Question | Required Outcome |
| --- | --- |
| Does the cache key contain generation/revision? | Same location with different version produces a different key |
| Does it contain store ID? | No key collisions across stores |
| Does it contain schema/decoder version? | Objects decoded under old schemas are never reused |
| When do latest reads resolve version? | Before querying the cache |
| Do snapshot readers pin generations? | Never mix records from multiple generations |
| Are published generations immutable? | Cached entries never mutate underneath a key |
| Is the cache updated before or after commit? | After verified commit |
| Does cross-process invalidation exist? | Manifest refresh/notifications meet SLA |
| Is `WatchService` the sole source of truth? | Fallback reconciliation exists |
| What role does TTL play? | Defined eviction or bounded staleness |
| Are negative caches versioned? | `NOT_FOUND` never leaks across generations |
| Is stampede protection implemented? | Per-key single-flight |
| Is the cache byte-bounded? | Eviction and memory budget enforced |
| Are cached values immutable? | Callers cannot mutate shared contents |
| Does retention respect reader pins? | Active generations are never deleted |
| Were two-process and crash tests run? | Realistic consistency tests verified |

A cache suited to file persistence must accurately identify the version it holds. Generation IDs, commit sequences, and schema/decoder versions form meaningful cache keys; manifests determine the active generation; snapshot readers pin their own generation; invalidation and TTL manage memory and staleness bounds. When new data enters the cache only after commit and verification, the system accelerates reads without sacrificing durable data consistency.
