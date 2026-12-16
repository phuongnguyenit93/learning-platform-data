# Partitioning Data by Time or Business Scope

When data is stored long-term in files, putting all files in a single directory is usually suitable only for small applications. As record counts grow, the application needs a way to divide data into regions to make searching, backing up, restoring, applying retention policies, and managing concurrency easier. Two common partitioning dimensions are **time** and **business scope**; many systems combine both.

For example, logs may be partitioned by event creation date, while documents may be partitioned by customer or project. A multi-tenant system might place data inside each tenant's directory and then subdivide by year, month, and day. This organization creates manageable physical boundaries, though it also affects how queries work, how late-arriving data is handled, and the cost of creating too many directories or small files.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, `Path` and `Files` are used to build directory structures, write records, manage metadata, back up, and recover. Partitioning is a storage-organization decision: you must choose a stable partition key, reproducible naming rules, and a way to keep every component of a record inside the proper region.

## 1. What Problems Does Partitioning Solve?

Suppose an application stores 50 million events in a single directory:

```text
data/
  event-00000001.bin
  event-00000002.bin
  event-00000003.bin
  ...
```

As file counts grow, listing, backing up, pruning old data, and locating records by date range or customer become hard to manage. Filesystems have specific limits and performance characteristics regarding the number of entries in a directory; a directory with millions of entries also complicates operations and administrative tools.

Partitioning divides the store into regions with deterministic names and rules:

```text
data/
  events/
    2026/
      12/
        08/
        09/
        10/
```

The application can locate a day's data region without scanning the entire store. Administrators can also apply backup or retention policies per region.

Partitioning can help:

- Limit the number of files or records within a single region.
- Narrow scan scope when querying by time or business dimension.
- Back up, restore, or archive a specific range of data.
- Delete expired data under controlled policies.
- Distribute data across multiple volumes or devices when required by the architecture.
- Isolate a subset of data for repair or recovery without touching the entire store.

Partitioning does not automatically create indexes, guarantee concurrency safety, or make writes atomic. Those responsibilities still need separate design.

## 2. Time-Based Partitioning

With time-based partitioning, the application picks a timestamp on the record and maps it to directories or filenames. Common granularities include:

| Granularity | Structure Example | Suitable Use Case |
|---|---|---|
| Year | `events/2026/` | Low data volume, long retention period |
| Month | `events/2026/12/` | Logs or reports with moderate volume |
| Day | `events/2026/12/09/` | Frequent events, daily queries |
| Hour | `events/2026/12/09/14/` | High-volume streams needing bounded region sizes |
| Size-based segment | `events/2026/12/09/segment-0007.dat` | A single day can produce multiple large files |

Finer granularity makes querying and pruning a time range more precise, but increases the number of directories and filesystem metadata overhead. Coarser granularity reduces directory counts, but a small query may have to scan more data.

### Which Timestamp Should Partition the Data?

A record may have several timestamps:

- **Event time:** when the event actually occurred in the business domain.
- **Ingestion time:** when the application received the data.
- **Persistence time:** when the application wrote the data to a file.
- **Update time:** when the record was last modified.

Choose a timestamp meaningful for queries and retention policies. For business logs, event time is usually appropriate for querying events by the day they occurred. For ingestion queues or intake logs, ingestion time may make more sense. Never use `Files.getLastModifiedTime()` as a partition key because filesystem timestamps can change during copies, restores, or file updates.

### Late-Arriving Data and Rewriting Old Data

An event occurs on the 8th but arrives at the system on the 10th. If partitioned by event time, the event must be written into the partition for the 8th, even though the application is running on the 10th. If partitioned by ingestion time, it goes into the partition for the 10th. The two choices produce different query and retention behaviors.

For event time, the application must allow writes to older partitions within policy limits. If an older partition is already archived or read-only, define a reopen workflow, a late-arrival segment, or a separate correction area. Do not silently shift late data to the current date if doing so corrupts its business-time meaning.

## 3. Timezones and Day Boundaries

A calendar date is ambiguous unless a timezone is specified. `2026-12-09` in UTC can correspond to a different date in a local timezone. When partitioning by day, specify the timezone explicitly and apply the same rule across writers, readers, reports, retention, and backups.

For systems exchanging data across regions, UTC is usually the simplest choice because day boundaries are stable. If the domain requires local dates, use an explicit `ZoneId`, such as `Asia/Ho_Chi_Minh`, rather than the machine's default timezone.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

static LocalDate partitionDate(Instant eventTime, ZoneId partitionZone) {
    return eventTime.atZone(partitionZone).toLocalDate();
}
```

Avoid calling `ZoneId.systemDefault()` throughout partitioning logic. Timezone configuration should be chosen once and passed into the storage component. If configured timezone changes, older data must still be interpreted using the timezone applied when it was written; therefore, store the timezone or partition rule in the store's metadata.

In regions observing daylight saving time (DST), a local day can be 23 or 25 hours long. Using `LocalDate` with `ZoneId` lets Java apply the timezone's calendar rules; never compute dates by adding a fixed 24 hours to an epoch timestamp.

## 4. Business-Scope Partitioning

Business-based partitioning divides data by a meaningful business key, such as:

- Tenant or customer in a multi-tenant system;
- Project, workspace, or organization;
- Account, device, or device group;
- Data type or business domain;
- Operating region or owning unit.

Example:

```text
data/
  tenants/
    2f1a.../
      records/
      metadata/
    9b73.../
      records/
      metadata/
  projects/
    project-a/
    project-b/
```

Advantages:

- Customer- or project-scoped operations only need to access the corresponding region.
- Data for a single business scope can be backed up, exported, or deleted independently.
- Storage quotas, retention policies, or separate operational permissions are easy to enforce.
- A tenant or project can be moved to another volume if supported by a manifest and location-update workflow.

Limitations:

- One large customer can create an oversized partition while many small customers create numerous empty or tiny partitions.
- System-wide aggregate queries must scan many regions or rely on a global index/manifest.
- If the business key changes, migrating data across partitions can be complex.
- User-entered business names may contain invalid characters or pose path traversal risks.

Partition keys should remain stable throughout the data lifecycle. If a customer's name changes, avoid renaming directories to match display names; use immutable internal IDs and store display names in metadata.

## 5. Combining Time and Business Scope

Many systems need both dimensions. For example, a multi-tenant system storing events by tenant and then by date:

```text
data/
  tenants/
    <tenant-id>/
      events/
        2026/
          12/
            08/
            09/
            10/
```

This model supports querying a tenant's events over a date range without scanning other tenants' data. It also enables backing up a single tenant or archiving a date range for a tenant.

However, adding partition dimensions multiplies directory counts. With 100,000 tenants and one directory per day per tenant, directory counts grow rapidly. In such cases, choose appropriate granularity, use size-based segments, or shard tenants by an ID prefix.

Example combined layout with sharding:

```text
data/
  tenants/
    2f/
      2f1a7d.../
        events/2026/12/09/
    9b/
      9b73c4.../
        events/2026/12/09/
```

Sharding by ID prefix bounds the number of tenant directories at one level. This is a namespace organization technique; it does not replace time partitioning or query indexes.

## 6. Choosing a Partition Key

The partition key determines where data resides. A good key should be:

- **Stable:** does not change with display names or temporary configuration.
- **Reproducible:** readers can recompute the path from record data or metadata.
- **Reasonably distributed:** avoids funneling all data into one hot partition.
- **Query-aligned:** frequent queries should target a small number of partitions.
- **Safe for naming:** never lets arbitrary input become a raw path.
- **Versioned or governed by clear rules:** changing the partitioning scheme requires a migration plan.

For instance, if most queries fetch data by tenant and date range, a composite key `(tenantId, eventDate)` makes sense. If queries primarily scan by date across the entire system, partitioning by date at the top level may speed up scans. Directory level order should reflect common queries and operational policies.

## 7. Building Partition Paths with Path in Java

Do not concatenate path separators manually. Use `Path.resolve(...)` with validated segments. The following example uses Java 17, `Instant`, and `ZoneId` to build daily partitions:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Objects;

final class TimePartitionLayout {
    private static final DateTimeFormatter YEAR =
            DateTimeFormatter.ofPattern("uuuu", Locale.ROOT);
    private static final DateTimeFormatter MONTH =
            DateTimeFormatter.ofPattern("MM", Locale.ROOT);
    private static final DateTimeFormatter DAY =
            DateTimeFormatter.ofPattern("dd", Locale.ROOT);

    private final Path root;
    private final ZoneId zone;

    TimePartitionLayout(Path root, ZoneId zone) {
        if (root == null || !root.isAbsolute()) {
            throw new IllegalArgumentException("root must be an absolute path");
        }
        this.root = root.normalize();
        this.zone = Objects.requireNonNull(zone, "zone must not be null");
    }

    Path directoryFor(Instant eventTime) {
        LocalDate date = Objects.requireNonNull(eventTime, "eventTime must not be null")
                .atZone(zone).toLocalDate();
        Path partition = root.resolve("events")
                .resolve(YEAR.format(date))
                .resolve(MONTH.format(date))
                .resolve(DAY.format(date))
                .normalize();

        if (!partition.startsWith(root)) {
            throw new SecurityException("Partition escapes storage root");
        }
        return partition;
    }

    Path createDirectoryFor(Instant eventTime) throws IOException {
        Path partition = directoryFor(eventTime);
        Files.createDirectories(partition);
        if (!Files.isDirectory(partition)) {
            throw new IOException("Partition is not a directory: " + partition);
        }
        return partition;
    }
}
```

The class takes an absolute root and an explicit timezone. `directoryFor(...)` only computes the path; `createDirectoryFor(...)` performs I/O to create the directory. Separating these responsibilities lets you unit-test partition rules without creating real directories.

`normalize()` only normalizes paths syntactically. If an untrusted actor can replace a subdirectory with a symbolic link pointing outside the root, `startsWith` is not enough. Restrict write permissions on the storage root and verify real paths per deployment policy; in environments where adversaries modify directories concurrently, use directory-relative APIs and proper TOCTOU handling.

## 8. Building Combined Tenant and Time Partitions

Tenant IDs should be internal IDs with a controlled format, such as UUIDs. Never use customer names, emails, or user-supplied strings directly as directory names.

```java
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

static Path tenantDayPartition(
        Path root,
        UUID tenantId,
        Instant eventTime,
        ZoneId zone) {

    if (root == null || !root.isAbsolute()) {
        throw new IllegalArgumentException("root must be absolute");
    }
    Objects.requireNonNull(tenantId, "tenantId must not be null");
    Objects.requireNonNull(eventTime, "eventTime must not be null");
    Objects.requireNonNull(zone, "zone must not be null");

    LocalDate date = eventTime.atZone(zone).toLocalDate();
    String year = DateTimeFormatter.ofPattern("uuuu", Locale.ROOT).format(date);
    String month = DateTimeFormatter.ofPattern("MM", Locale.ROOT).format(date);
    String day = DateTimeFormatter.ofPattern("dd", Locale.ROOT).format(date);

    Path normalizedRoot = root.normalize();
    Path partition = normalizedRoot.resolve("tenants")
            .resolve(tenantId.toString())
            .resolve("events")
            .resolve(year)
            .resolve(month)
            .resolve(day)
            .normalize();

    if (!partition.startsWith(normalizedRoot)) {
        throw new SecurityException("Partition escapes storage root");
    }
    return partition;
}
```

A UUID formats to a standard string using characters safe for common directory names. If using another ID type, validate it against an explicit format before calling `resolve`. Never pass `Path.of(userInput)` as a child component without verifying it is neither an absolute path nor contains `..`.

## 9. From Partitions to Data Files and Metadata

A partition determines the containing region, while filenames identify segments or objects within that region. Creating one file per event is unnecessary; millions of small files increase metadata and management overhead. For append-only logs, multiple records can be grouped into daily or size-bounded segments:

```text
data/
  tenants/
    <tenant-id>/
      events/2026/12/09/
        segment-000001.dat
        segment-000002.dat
        segment-000003.dat
        segment-000003.meta
```

Segment files contain multiple records using defined framing, such as length prefixes or delimiters. Metadata can record the generation, sequence range, checksum, record count, and start/end timestamps. Segment names should be stable and never reused once published.

When creating a new segment, write to a temporary file inside the same partition, complete payload and metadata, sync according to durability requirements, and publish via rename/manifest/commit marker. `ATOMIC_MOVE` applies to a single move operation when supported by the provider; it does not turn updating a segment, sidecar, and manifest into a multi-file transaction.

## 10. Querying Data Across Multiple Partitions

Partitions help locate data when queries include the partition key. For example:

- Querying tenant A on day 9: resolves to a single tenant/day directory.
- Querying system-wide for December: traverses tenants or uses a global manifest to locate segments for that month.
- Querying one customer over 90 days: computes the list of daily or monthly partitions within the time range.

Queries lacking the partition key may have to scan many or all partitions in the store. If this is an important query pattern, consider a separate index or adjust the partition hierarchy order to fit better.

Do not call `Files.list(root)` and assume the returned order is chronological. Listing order is not guaranteed to follow business order. Readers must parse partition names or read a manifest and sort by the defined key.

A manifest can store the segment list:

```json
{
  "partition": "tenant/2f1a7d/events/2026/12/09",
  "generation": 17,
  "segments": [
    {"name": "segment-000001.dat", "firstSequence": 1, "lastSequence": 500},
    {"name": "segment-000002.dat", "firstSequence": 501, "lastSequence": 900}
  ]
}
```

The manifest must be updated under a commit workflow consistent with segments. If the manifest is merely a derived index, support rebuilding it by scanning committed segments. If the manifest is the sole source for locating data, back it up and verify it as critical data.

## 11. Partition Retention and Archiving

Time-based partitions support explicit retention: for example, keeping hot data for 90 days, then moving older partitions to archive. However, before deleting a partition, the application must verify:

1. The partition has passed its retention period under the specified timezone and reference timestamp.
2. No writer is actively writing and no reader is actively using segments in the partition.
3. Required backups or archives have completed and been verified.
4. Manifests/indexes have been updated or can be rebuilt.
5. Deletion will not remove data belonging to another tenant or business scope.

With late-arriving data, retention must account for whether old data is accepted after expiration. An event with a very old event time arriving newly might target an already archived partition. Specify whether to reject it, route it to a late-data area, or reopen the partition.

Never delete directories based solely on folder date names if the system clock, timezone, or partitioning rules have changed. Determine age from storage rules and partition metadata.

## 12. Scoped Backup and Restore

Partitions provide natural boundaries for backing up time ranges or individual tenants. Yet a backup is valid only when data, metadata, manifests, and indexes belong to the same logical snapshot.

Principles:

- Back up only committed segments or use a consistent snapshot supported by the filesystem/storage.
- Record partition key, generation, segment count, and checksums in the backup catalog.
- When backing up a tenant, verify that all referenced metadata and manifests fall within the backup scope.
- When restoring, verify checksums and generations before publishing data into the active storage root.
- Periodically test restores into a separate directory; do not merely check that backup files exist.
- When moving a partition to another volume, update the manifest or location registry via a recoverable protocol.

With a hybrid tenant/time model, decide whether to back up by tenant, by date range, or by full-store snapshot. Ensure a global manifest does not end up pointing to deleted or unrestored segments.

## 13. Managing Concurrency Within a Partition

Multiple writers may write concurrently into a hot partition, such as a large tenant or the current day. If all append to the same segment without coordination, records can interleave or indexes become corrupted.

Common coordination patterns:

- **Single writer per partition:** one component receives requests and serializes writes into segments.
- **Multiple segments per writer or shard:** each writer writes to its own segment; a merge step or manifest aggregates them.
- **Inter-process locking:** writers acquire a lock before allocating sequences, writing frames, and updating the manifest.
- **Immutable segments:** once closed and committed, a segment is read-only; writers roll over to a new segment.

`FileLock` can assist cross-process coordination, though it does not create multi-file transactions. Specify which operations the lock protects, how dead processes are handled, and how readers identify completed segments. If the partition key is skewed, a single tenant can become a hotspot; shard or split segments by writer stream.

## 14. Changing Partition Rules and Migrating Data

When an application changes from monthly to daily partitions, changes timezones, or adds a tenant dimension, paths for old data will differ. Never just change the `Path` builder and expect readers to find older data.

A migration plan requires:

1. Recording the layout version in the store's manifest.
2. Defining the mapping from old partitions to new partitions.
3. Moving or copying data region by region, verifying checksums after each region.
4. Updating indexes/manifests by generation and keeping rollback capability during transition.
5. Supporting readers that recognize both old and new layouts during migration if needed.
6. Deleting old data only after restore verification and migration completion.

Do not rely on directory names as an implicit layout version. Store an explicit version so the application knows how to locate and interpret data.

## 15. Testing Partitioning

Test cases should cover:

1. Two records on the same day map to the same partition under the chosen timezone.
2. Records on opposite sides of a day boundary map to the right two partitions.
3. The same `Instant` under two different timezones can yield different partition dates; verify this is intentional.
4. Timestamps near DST transitions if using a timezone with DST.
5. Late-arriving data goes to the partition defined by event time or ingestion time per contract.
6. Invalid, empty, or path-traversal tenant IDs are rejected.
7. Relative roots are rejected when the storage layout requires an absolute root.
8. Partition directories that already exist, do not exist, or collide with a regular file.
9. A hot partition with multiple concurrent writers and segment commits.
10. Missing, stale, or dangling manifests pointing to nonexistent segments.
11. Retention does not delete partitions still used by readers or writers.
12. Backing up and restoring a single tenant or date range, then verifying checksums.
13. Migrating from an old layout to a new layout and reading back existing data.

In unit tests, use temporary directories and pass timezones explicitly. Never depend on the machine's default timezone or current date because results will vary across environments and execution times.

## 16. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Choosing too fine a granularity | Excessive directories and small files | Measure record/segment counts per region, then choose day, month, or hour appropriately |
| Choosing too coarse a granularity | Queries and retention scan too much data | Narrow partitions or add secondary indexes |
| Using machine default timezone | Identical events land in different partitions across environments | Configure `ZoneId` explicitly |
| Using persistence time when business requires event time | Reports by event time become inaccurate | Pick the right timestamp as partition key |
| Using customer name as directory name | Renames force migration and risk path traversal | Use stable internal IDs |
| Creating one file per event | High metadata and filesystem overhead | Group records into framed segments |
| Ignoring late-arriving data | Data lands on wrong dates or fails silently | Define a late-data policy |
| Deleting partitions while readers/writers are active | Data loss or access errors | Use locks, leases, or explicit archive states |
| Backing up data and manifest at different times | Inconsistent snapshots | Back up committed generations or consistent snapshots |
| Changing layout without versioning | Readers cannot find old data | Store layout version and create a migration plan |

## 17. Design Checklist

- [ ] Identify common queries and choose partition keys accordingly.
- [ ] Choose time-based, business-based, or hybrid partitioning.
- [ ] Specify whether event time, ingestion time, or persistence time is the partition timestamp.
- [ ] Choose an explicit timezone; do not rely on the system default.
- [ ] Match granularity to record volume, segment size, and filesystem limits.
- [ ] Use stable, safe business IDs as directory names.
- [ ] Use `Path.resolve(...)` and verify paths remain beneath the storage root.
- [ ] Define policies for late-arriving data and archived partitions.
- [ ] Group records into segments if small-file counts would grow too large.
- [ ] Version layouts and manifests.
- [ ] Design single-writer, locking, or immutable segments for hot partitions.
- [ ] Back up and restore data together with metadata from one logical snapshot.
- [ ] Delete partitions only after verifying retention, backups, and reader/writer state.
- [ ] Test time boundaries, timezones, path validation, concurrency, and migrations.

## 18. Self-Check

1. What operational problems does partitioning solve when file counts grow large?
2. When should you partition by event time versus ingestion time?
3. Why must an explicit timezone be chosen when creating daily partitions?
4. What are the benefits and costs of a combined tenant-and-date model?
5. Why should user-entered customer names not be used as directory names?
6. Does partitioning replace indexes or inter-process locks? Explain.
7. What is required to back up a partition consistently with its manifest and metadata?
8. Why are a layout version and migration plan necessary when switching from monthly to daily partitions?

Time-based partitioning bounds query, archival, and retention scope; business-scope partitioning organizes data by tenant, project, or owning entity. A hybrid model serves real queries well but increases directory counts and requires tighter coordination. A durable design relies on stable partition keys, explicit timezones, safe directory names, versioned manifests, and testable backup, migration, and recovery procedures.
