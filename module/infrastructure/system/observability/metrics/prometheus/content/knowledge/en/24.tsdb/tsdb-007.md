# Tombstones and the Difference Between Logical Deletion and Space Reclamation

## 1. Real-World Problem: "We Deleted the Data, Why Is the Disk Still Full?"

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, we operate Prometheus across scraping, service discovery and relabeling, metric/label design, PromQL querying, recording/alerting rules, Grafana dashboards, and TSDB administration with performance/cardinality management. One operational scenario is especially prone to misunderstanding:

> A metric with dynamic labels spawns millions of time series. An operator calls the HTTP API to delete the unwanted series. Grafana queries no longer show the old data, yet the TSDB directory size or disk usage barely changed.

This **does not automatically mean the delete command failed**. In Prometheus TSDB, you must distinguish three things:

1. **Logical deletion**: data belonging to selected series and time ranges stops being returned as valid samples in queries; deletion markers may exist as **tombstones**.
2. **Physical space reclamation**: chunks/blocks holding deleted data are rewritten or removed so **bytes are no longer needed on disk**.
3. **Preventing bad data from regenerating**: if the exporter keeps emitting series with those labels, Prometheus **continues ingesting new samples** after the deleted window.

**Core message:** a series **disappearing from PromQL results** does not mean **storage bytes have been reclaimed**; and reclaiming bytes from a set of blocks does not mean **total system disk usage will drop by the same percentage**.

### 1.1. Learning Objectives

After this lesson in the **TSDB** chapter, you will:

- Understand the Head, WAL, chunks, immutable blocks, index, tombstones, compaction, and retention.
- Explain how tombstones represent **which series and which time intervals** are deleted.
- Distinguish the effects of `delete_series`, `clean_tombstones`, compaction, and retention on **queryability** and **disk usage**.
- Know why series metadata can still appear in the HTTP API after samples are deleted.
- Plan narrowly scoped deletions, verify before and after, and avoid unintended data loss.
- Choose the right remedy when the true issue is **cardinality**, **bad labels**, **full disk**, or **retention policy**.
- Understand the limits of local deletion with respect to the WAL, backups, remote storage, and ongoing scrapes.

### 1.2. Misconceptions to Drop Immediately

| Claim | True or false? | Explanation |
| --- | --- | --- |
| "Calling `delete_series` successfully frees disk space immediately." | **False** | The API marks data as deleted; physical cleanup happens later. |
| "Having a tombstone means the chunk with that sample was deleted from the filesystem." | **False** | Tombstones generally store deletion ranges separately from chunk segments. |
| "`clean_tombstones` is a PromQL function to filter out series." | **False** | It is an **Admin HTTP API** mutating the local TSDB. |
| "After deletion, `/series` will never return that labelset again." | **False** | Series metadata may still be returned; that is an implementation detail. |
| "Deleting old data stops the exporter from creating new data." | **False** | You must fix instrumentation/relabeling at the source to stop new data. |
| "A tombstone is the same as a stale NaN marker when a target stops scraping." | **False** | Staleness and deletion are two distinct mechanisms. |
| "Retention and deletion by selector are the same thing." | **False** | Retention bounds history by age/size; the delete API targets specific series and time ranges. |

## 2. TSDB Architecture: Where Is Data Stored?

A local Prometheus TSDB is not a single file holding all samples. Conceptual model:

```mermaid
flowchart LR
    E["Exporters /metrics"] -->|scrape| P["Prometheus ingest"]
    P --> H["Head: recent samples<br/>in-memory / chunks_head"]
    P --> W["WAL: write-ahead<br/>crash recovery"]
    H -->|block compaction| B["TSDB immutable blocks<br/>chunks + index + meta.json"]
    B --> Q["PromQL / Grafana"]
    H --> Q
    D["Admin delete_series"] --> T["Tombstones / deletion intervals"]
    T --> Q
    T --> C["Compaction / clean_tombstones"]
    C --> B
    R["Retention"] -->|drops old blocks| B
```

This diagram shows **functional relationships**, not exact I/O ordering of a specific TSDB release. For instance, tombstones can affect Head and block data, while WAL/head compaction has its own mechanics.

### 2.1. Illustrative Directory Tree

In many Prometheus versions, the data directory looks like:

```text
/var/lib/prometheus/
├── 01K...BLOCK_A/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01K...BLOCK_B/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── chunks_head/
│   └── 000001
└── wal/
    ├── 000000001
    └── 000000002
```

This is an **illustrative** diagram, not a tree extracted from a live system. Block names are typically ULIDs; not every block has a `tombstones` file. Other directories may also exist depending on version and features.

| Component | Primary role | Why it matters during deletion |
| --- | --- | --- |
| **Head** | Accepts new samples and serves recent data | Actively ingested data may not yet sit in persistent blocks; deleting past data does not stop new ingestion. |
| **WAL** (*write-ahead log*) | Logs data for recovery after crash/restart | Query disappearance does not mean the WAL shrinks immediately. |
| **`chunks_head`** | Saved/mmapped chunks for recent data | Another disk consumer outside persistent blocks. |
| **Block directory** | Stores a historical span with `chunks`, `index`, `meta.json` | Compressed sample data can share segment files with other series. |
| **`chunks/`** | Compressed sample data in segment files | You cannot simply "delete one sample" by deleting a chunk file if it holds other data. |
| **`index`** | Maps metric names and labels to series/chunks | Series identity may remain known to the index after logical deletion. |
| **`tombstones`** | Describes sample intervals marked for deletion | Ensures queries skip deleted samples while physical data is not yet rewritten. |
| **`meta.json`** | Block metadata, time range, compaction info | Useful for checking block bounds; never edit manually. |

Samples are typically grouped into **initial blocks of roughly two hours**, then smaller blocks undergo background compaction into longer blocks. Actual sizing and compaction schedules depend on version/configuration; do not assume blocks stay fixed at two hours after compaction.

### 2.2. Why Store Data in Immutable Blocks?

TSDB targets high-throughput continuous writes and time-ordered reads with strong compression. Samples are packed into chunks/segments and indexed; this layout excels at queries and retention, yet **is not optimized for in-place per-sample edits** like updating a row in a relational table.

If a chunk mixes kept samples and deleted samples, you cannot simply `unlink` the deleted bytes from the filesystem. Prometheus must **mark deletions first**, then, when appropriate, **rewrite the retained data** to drop unwanted samples.

### 2.3. Three Space Categories to Track

Before declaring cleanup "ineffective", separate:

```text
Local TSDB disk usage = persistent blocks
                      + WAL / checkpoints
                      + head chunks
                      + auxiliary directories
                      + filesystem overhead / other effects
```

**WAL and `chunks_head`** are not the same category as compacted blocks. Even when cleanup shrinks one block, total usage can keep climbing due to new ingestion, WAL growth, or other blocks.

## 3. What Exactly Is a Tombstone?

A **tombstone** records that data for **a series** is excluded from queries over **one or more time intervals**. Conceptually:

```text
Tombstone:
    series_ref  = internal series identifier within the block/Head context
    min_time    = start of the interval marked for deletion
    max_time    = end of the interval marked for deletion
```

Example:

```text
Series:
  http_requests_total{job="checkout",instance="checkout-a",route="/orders"}

Marked interval:
  10:00:00Z to 12:00:00Z on a chosen day

Meaning:
  Samples of that series with timestamps inside the deleted interval
  are no longer returned by queries as valid data.
```

This is neither a metric named `tombstone` exposed by an exporter nor a numeric value attached to each sample.

### 3.1. A Tombstone Is Not a Staleness Marker

| Criterion | Tombstone | Staleness marker |
| --- | --- | --- |
| Why it appears | TSDB data delete/cleanup operation | Prometheus detects a series/target stopped updating under staleness rules |
| Scope | One or more **time intervals** of a series | A marker indicating the series is no longer active for instant queries |
| Goal | Exclude specified data from queries and stage cleanup | Avoid treating old samples as current state |
| Typical trigger | Admin API `delete_series` | Scrape, service discovery, lookback/staleness |
| Reclaims disk immediately? | **No** merely from tombstone creation | **Not** a disk reclamation mechanism |

If an exporter leaves service discovery, `up` disappears from instant vectors after staleness. That **does not mean TSDB deleted the exporter's entire history**. Conversely, when deleting history with tombstones, an active exporter can keep sending new samples on subsequent scrapes.

### 3.2. Why Is the Tombstone a Separate Layer?

Tombstones let TSDB **stop exposing selected data** without immediately rewriting all chunks and indexes. This decouples **logical query correctness** from **physical disk rewrites**.

Trade-offs:

- Queries must filter against deletion intervals.
- Physical data continues occupying space until rewrite/compaction.
- Series metadata can still appear in some discovery APIs.
- Large numbers of tombstones and marked ranges make cleanup/compaction resource-intensive.

**Never schedule millions of tiny deletions continuously** as a substitute for proper ingestion/retention policies. If a high-cardinality source isn't fixed, tombstones will not stop long-term series growth.

## 4. Concrete Example: Deleting Only a Slice of History

Suppose a lab has Counter series `lab_requests_total{job="tombstone-lab",experiment="tsdb007",instance="lab-a"}` with samples:

| Timestamp (UTC) | Counter value |
| --- | ---: |
| 09:59 | 100 |
| 10:15 | 110 |
| 10:45 | 140 |
| 11:30 | 180 |
| 12:01 | 200 |
| 13:00 | 260 |

The operator wants to delete only **10:00–12:00 UTC** on that lab day. At this point:

| State | 09:59 | 10:15 | 10:45 | 11:30 | 12:01 | 13:00 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Before operation | 100 | 110 | 140 | 180 | 200 | 260 |
| After successful logical delete | 100 | *hidden* | *hidden* | *hidden* | 200 | 260 |

**Note:** the table shows which interval is selected for deletion, not a guarantee that subsequent PromQL `rate()` or `increase()` results equal simple subtraction of the two remaining edge samples. Range functions apply reset handling and extrapolation; when intermediate samples vanish, results can disappear or differ from baseline.

### 4.1. What Changes Immediately for Queries?

- A query evaluating at 10:45 **will no longer return sample 140** from deleted data.
- Queries at 09:59 or 13:00 still return valid samples under lookback/staleness rules, barring other changes.
- A range query spanning 09:59–13:00 shows a **data gap**; connecting lines in Grafana does not bring deleted data back.
- Functions like `rate()` require enough non-deleted samples in the window. Empty results or discrepancies against baseline may occur post-deletion.

### 4.2. What Does Not Necessarily Change Immediately?

- Size of the segment file holding the marked samples may **remain unchanged**.
- The index may still retain that series' metric name/labels.
- WAL/`chunks_head` may still hold their own data/structures without shrinking on the same cadence.
- If the source still emits the metric, **new samples** after the deleted interval continue being recorded.

That is why you must check **two independent criteria**: "target samples no longer appear in queries" and "how many disk bytes were reclaimed".

## 5. Lifecycle of Deleted Data: From Selector to Cleaned Block

Simplified lifecycle:

```mermaid
flowchart TD
    A["Ingested series<br/>Head / WAL / blocks"] --> B["Admin API delete_series<br/>selector + time range"]
    B --> C["Record logical deletion<br/>tombstones / deletion state"]
    C --> D["PromQL omits samples<br/>in deleted range"]
    C --> E{"When is space physically reclaimed?"}
    E --> F["Later compaction"]
    E --> G["Planned Admin clean_tombstones"]
    F --> H["Retained data written to<br/>appropriate blocks/chunks"]
    G --> H
    H --> I["Deleted data no longer occupies<br/>space in processed blocks"]
    I --> J["Reconcile total TSDB disk<br/>including WAL/head/retention"]
```

**Not all data lives in the same stage:** Head, WAL, mmap chunks, and persistent blocks have distinct lifecycles. The diagram does not mean `clean_tombstones` erases every WAL segment or that an API call acts as an instant filesystem `rm`.

### 5.1. Stage A — Data Being Ingested

Prometheus scrapes the exporter on schedule. The series with labelset:

```text
lab_requests_total{job="tombstone-lab",experiment="tsdb007"}
```

may have samples in Head and compacted blocks. New samples also pass through the WAL for crash recovery.

### 5.2. Stage B — `delete_series` Defines the Scope

A delete request takes:

- **`match[]`:** one or more series selectors.
- **`start`:** start timestamp; if omitted, defaults to the earliest timestamp permitted by the API.
- **`end`:** end timestamp; if omitted, defaults to the latest timestamp permitted by the API.

Crucial: **omitting both `start` and `end`** requests deleting **the entire matching history in the database**, not just "the oldest batch". This is destructive and requires approval and backups.

### 5.3. Stage C — Queries Stop Returning Deleted Samples

Once the request succeeds, verify with queries such as:

```promql
lab_requests_total{job="tombstone-lab",experiment="tsdb007"}
```

```promql
count_over_time(
  lab_requests_total{job="tombstone-lab",experiment="tsdb007"}[1h]
)
```

Pick an **evaluation timestamp inside the deleted window** when verifying. Never run an instant query at "now" alone and assume historical deletion worked: the instance may have emitted new samples after `end`, making current results valid.

### 5.4. Stage D — Cleanup / Compaction

Prometheus docs explicitly state: data marked deleted **remains physically on disk** until affected blocks are processed in **subsequent compaction** or via **`clean_tombstones`**.

During cleanup, chunks/indexes are rebuilt keeping only non-deleted data. Rewriting a block can require **temporary space** for the output before the old block is removed. Reserve headroom; never treat cleanup as safe when the filesystem is nearly 100% full.

### 5.5. Stage E — Retention and Ongoing Activity

Retention deletes old blocks as they expire. Meanwhile, Prometheus keeps ingesting from active scrape jobs. So total disk trajectory behaves as:

```text
Total size at t2
    = size at t1
    - data actually reclaimed
    + newly ingested data
    + active overhead/temp files
    - expired retention blocks removed
```

This is an **operational accounting model**, not an exact internal filesystem or TSDB equation. Rather than inspecting a single number right after the delete API, track ingestion rate, per-directory sizes, and cleanup completion.

## 6. Admin API `delete_series`: Marking Series/Time Ranges Deleted

**Official endpoint:**

```http
POST /api/v1/admin/tsdb/delete_series
PUT  /api/v1/admin/tsdb/delete_series
```

Admin APIs are **disabled by default**. They require starting Prometheus with:

```text
--web.enable-admin-api
```

Enabling this flag exposes administrative actions that can **modify or delete data**. Never enable it indiscriminately on production Prometheus or expose admin endpoints to the public Internet. When genuinely needed, restrict to private networks, enforce reverse-proxy authentication/authorization, audit logging, change control, and reliable backups.

### 6.1. Parameters and Behavior

| Parameter | Example | Meaning |
| --- | --- | --- |
| `match[]` (required) | `lab_requests_total{job="tombstone-lab"}` | Selects matching time series. Can be repeated for the **union** of multiple selectors. |
| `start` (optional) | `2026-11-10T10:00:00Z` | Start bound of deletion interval. |
| `end` (optional) | `2026-11-10T12:00:00Z` | End bound of deletion interval. |

Dates in the table are **synthetic lab timestamps**, not a suggestion to delete current data. `start`/`end` accept RFC3339 or Unix timestamps in seconds. When a sample sits squarely on a boundary, test your running API version's boundary semantics rather than guessing "closed vs. open interval" on critical edge data.

**Crucial:** omitting both `start` and `end` defaults to **all deletable history** matching the selector. With an overly broad selector like `up` or `{job=~".*"}`, you can wipe far more data than intended.

### 6.2. HTTP Example Strictly for an Isolated Lab Prometheus

On an **isolated test Prometheus instance** with Admin API enabled, lab data loaded, and backups verified, you can run:

```bash
# Example only — deletes data!
# NEVER run against production Prometheus.
curl -sS -o /dev/null -w '%{http_code}\n' \
  -X POST -G \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/delete_series' \
  --data-urlencode 'match[]=lab_requests_total{job="tombstone-lab",experiment="tsdb007"}' \
  --data-urlencode 'start=2026-11-10T10:00:00Z' \
  --data-urlencode 'end=2026-11-10T12:00:00Z'
```

**Success response per docs is HTTP `204 No Content`.** An empty response body is expected; do not expect a JSON payload with `status="success"` from this endpoint.

This command uses `-G` with `--data-urlencode` to URL-encode query parameters while `-X POST` keeps the HTTP method as POST. If clients/proxies apply custom handling, inspect the exact request sent before running against valuable data.

**There is no guaranteed API "dry run" mode for `delete_series`.** To preview scope before deletion, query read endpoints like `/series` and PromQL with the **exact same selector and time range**, then have an owner approve it.

### 6.3. Previewing the Selector Before Deletion

In the lab, call the **read-only** API:

```bash
curl -fsS -G \
  'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=lab_requests_total{job="tombstone-lab",experiment="tsdb007"}' \
  --data-urlencode 'start=2026-11-10T10:00:00Z' \
  --data-urlencode 'end=2026-11-10T12:00:00Z'
```

Then verify:

1. Metric name is `lab_requests_total`.
2. Job is `tombstone-lab`.
3. Label `experiment="tsdb007"` scopes cleanly to lab data without touching external series.
4. Deletion interval has the right date and timezone.
5. Affected series match expectations; if unrelated services appear, **do not run the delete command**.

**Limitation:** `/api/v1/series` inspects labelsets from TSDB indexes and can return series with no samples inside the specified range. It verifies **identity scope**, not exact sample counts to delete. Cross-check sample presence with PromQL `count_over_time()` at an appropriate evaluation time.

### 6.4. Multiple `match[]` Parameters Form a Union

If a request specifies:

```text
match[]=lab_requests_total{job="tombstone-lab"}
match[]=up{job="tombstone-lab"}
```

the API deletes **both sets of series**, not the intersection (a single series cannot have two metric names simultaneously). Use **one specific selector** whenever possible; multiple selectors complicate review and approval.

### 6.5. Returning 204 Does Not Report Reclaimed Bytes

HTTP 204 indicates the delete request succeeded under the API contract. It **does not return bytes freed**, does not mean `clean_tombstones` finished, and does not report how many samples matched.

You need two separate checks:

- **Logical:** run range/instant queries confirming target samples no longer appear.
- **Physical:** measure block/TSDB filesystem sizes before and *after* cleanup/compaction finishes, while tracking ingest and WAL.

## 7. Admin API `clean_tombstones`: Reclaiming Disk Space

**Official endpoint:**

```http
POST /api/v1/admin/tsdb/clean_tombstones
PUT  /api/v1/admin/tsdb/clean_tombstones
```

This operation **removes data marked deleted from disk and cleans up existing tombstones** per the Prometheus contract. It is used after `delete_series` when you need to reclaim space sooner than natural compaction.

### 7.1. Crucial Differences from `delete_series`

| Property | `delete_series` | `clean_tombstones` |
| --- | --- | --- |
| Goal | Marks samples matching series/time range as deleted | Purges marked data and tombstones from disk |
| Takes `match[]`? | **Yes**, required | **No** |
| Takes `start`/`end`? | **Yes**, optional | **No** |
| Execution scope | Specified series/time range | Existing tombstones requiring cleanup |
| Success response | HTTP 204 | HTTP 204 |
| Query effect | Target samples no longer returned | Preserves logical deletion; performs physical cleanup |
| Disk space | No immediate reduction guaranteed | Aims to reclaim space, though total disk drop depends on data/overhead/timing |

**Major trap:** `clean_tombstones` accepts no `match[]`, meaning it **is not a per-service cleanup API**. If multiple teams previously created tombstones, one clean call processes tombstoned data across all of them. Coordinate with the TSDB owner and evaluate I/O load and capacity before running.

### 7.2. Example Strictly for an Isolated Lab

```bash
# Run only after delete_series is verified in the lab.
# This command mutates TSDB and can consume substantial I/O.
curl -sS -o /dev/null -w '%{http_code}\n' \
  -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/clean_tombstones'
```

The API **accepts no request body or selector parameters**; HTTP `204` reports success. Never append `match[]=...` assuming the server scopes cleanup to one service.

### 7.3. Why Might Disk Space Barely Shrink After Cleaning?

1. Deleted data was only a **small fraction** of total blocks; index overhead, metadata, and other blocks remain.
2. Much of the disk usage sits in **WAL, checkpoints, or `chunks_head`**, which are not measured like compacted persistent blocks.
3. Exporters keep generating **new samples** right after deletion.
4. Parallel ingestion of other data masks the reduction.
5. Compaction/cleanup creates intermediate data with **temporary disk peaks**.
6. **Snapshots/backups** on the same volume, container layers, filesystem quotas, or non-block directories consume space.
7. Remote storage copies remain untouched elsewhere; local cleanup never shrinks remote storage.

Accurate reporting states: **bytes reduced in persistent blocks, current WAL/head bytes, total TSDB directory bytes, and filesystem free space**, measured with timestamps—never a single `df` snapshot claiming logical deletion failed.

### 7.4. Should Tombstone Cleanup Run Automatically on a Cron?

Not by default. When dynamic labels drive high cardinality, running `delete_series`/`clean_tombstones` hourly merely adds I/O cost, data-loss risk, and audit headaches. The durable fix is **stopping unwanted data at the source or pre-ingest**, configuring proper retention, and deciding whether historical deletion is warranted.

Any automated deletion/cleanup requires strictly scoped selectors, admin auth protection, rate limits, capacity checks, and audit trails. In multi-tenant setups, keep Admin API execution restricted to platform owners rather than individual services.

## 8. How Does Retention Differ from Deletion and Cleanup?

**Retention** is a policy keeping data by age or size. It operates on the lifecycle of local TSDB **blocks**, generally purging the oldest blocks per policy. It never targets "all series with label `route="/bad-path"`" the way `delete_series` does.

### 8.1. Comparing the Mechanisms

| Goal | Right mechanism | Scope affected | What to remember |
| --- | --- | --- | --- |
| Do not need history older than 15 days | **Time retention** | Sufficiently old blocks | Expired data is removed on block cleanup schedule. |
| Need disk cap on blocks | **Size retention** | Oldest blocks, per cap conditions | WAL/head space still exists; not an absolute filesystem ceiling. |
| Remove bad-label data from specific hours | **`delete_series`** | Series selector + time range | Target samples vanish from queries, yet disk may not shrink immediately. |
| Reclaim space from marked deletions | **`clean_tombstones`** | Existing tombstones | May require block rewrites, I/O, and temporary disk headroom. |
| Stop ingesting a metric going forward | **Exporter/config/metric relabeling** | Future data | Does not delete already persisted history. |

### 8.2. Time-Based Retention

Prometheus local storage supports time-based retention. Many deployments use:

```text
storage.tsdb.retention.time: 15d
```

Across Prometheus versions, retention can be configured via command-line flags or config fields depending on release. **The snippet above illustrates the config value**, not an assumption that every version accepts that exact YAML key everywhere. Check docs for your running Prometheus version and config tooling (binary, Operator/Helm, service unit) before editing.

**Key point:** time retention does not selectively purge `http_requests_total`; it removes blocks whose entire data lies past the age cutoff. Disk drops when eligible blocks are removed, not the exact millisecond an individual sample expires.

### 8.3. Size-Based Retention

Size retention caps storage under TSDB policy, yet Prometheus docs emphasize:

- Only **persistent blocks** are deleted to enforce size retention.
- WAL and memory-mapped head chunks **count toward total size**, yet are not deleted by size-retention block pruning.
- Compaction may temporarily keep **both source and output blocks**, exceeding the retention size target briefly.

Therefore size retention is not a **hard filesystem quota** guaranteeing 100% protection against filling the disk.

### 8.4. Tightening Retention Cannot Spare Data You Want to Keep

When disk nears full, cutting time retention from 30 days to 7 days wipes **all expired history across every metric**. It is not a scalpel for removing one noisy series while sparing everything else. When sensitive label data must be removed, waiting for retention may violate compliance deadlines; use scoped deletion/cleanup and audit remote copies and backups too.

When both time retention and size retention are configured, whichever triggers first prunes blocks accordingly. Check your specific version/config before predicting exact deletion timing.

### 8.5. Comparison Example

Suppose a database holds 30 days of data:

```text
Days 01 — 30: normal metrics/instances
Day 18: one metric suffered a dynamic route label bug for 2 hours
Desired retention: keep only the latest 15 days
```

- **15d retention**: removes older history across *all metrics*, not just the faulty metric.
- **`delete_series`**: targets the faulty metric during those exact 2 hours; data outside the selector/range stays intact.
- **`clean_tombstones`**: physically purges marked deletions after `delete_series`, without re-selecting per metric.
- **Fix instrumentation**: stops another burst of thousands of route values tomorrow.

These operations **complement one another**—they are not synonyms for the same action.

## 9. Head, WAL, and `chunks_head`: Why Do Files Stay Large?

Active ingestion data is managed differently from compacted blocks. Per storage docs, the WAL stores recovery records for restarts, while `chunks_head` holds mmapped Head data. Both follow their own creation, checkpointing, and truncation cycles.

### 9.1. The WAL Is Not a Copy of Persistent Blocks

The WAL retains recent records to reduce sample loss on server crash. WAL segments can be fairly large because records are not block-compacted like long-term data.

During deletion:

1. Queries stop returning marked samples.
2. Related records may remain in the WAL temporarily under internal lifecycle rules.
3. The WAL checkpoints/truncates according to Head and block lifecycles, not upon a user's "delete metric X" request.

**Never manually delete or edit files in `wal/` for instant disk relief.** Improper manual edits can break TSDB integrity or lose recent data. If the filesystem is so full Prometheus fails, follow an approved storage recovery runbook with backups and loss assessment—never treat `rm -rf wal` as a default operational step.

### 9.2. Chunks in Head vs. Persistent Blocks

To measure real disk usage, track at least:

```text
data/
  <ULID block>/
  <ULID block>/
  wal/
  chunks_head/
  snapshots/        (if snapshots were created and retained)
```

Snapshots can sit directly inside the TSDB directory. If snapshots/backups share the same filesystem, creating a snapshot **when the disk is nearly full** can make matters worse. Backup procedures must account for disk budget and off-node destinations.

### 9.3. Why Doesn't Filesystem Usage Equal Total Block Bytes?

Beyond WAL/head/snapshots:

- The data directory holds auxiliary files and metadata.
- Filesystems incur metadata overhead, reserved blocks, and specific used/available accounting.
- With container volumes, mounts, or quotas, `df` inside a mount can differ from the host root filesystem.
- Storage layers may hold volume-level snapshots or unlinked open files; never diagnose from a single byte figure alone.
- Compression/compaction changes **bytes/sample** based on metric types and label distributions.

Hence, claiming "tombstone cleanup freed 10 GiB" requires specifying **10 GiB where**: inside block directories, total TSDB path, or available filesystem space.

## 10. Series Metadata May Persist Even After Samples Are Deleted

The Prometheus HTTP API explicitly warns:

> Marking samples as deleted does not guarantee series metadata disappears from metadata queries, even after cleaning tombstones.

Never use metadata endpoints as proof of logical deletion.

### 10.1. Distinguish Four Types of Questions

| Question | Appropriate tool | Limitation |
| --- | --- | --- |
| Which metric/label names ever appeared? | `/api/v1/labels`, `/api/v1/label/<name>/values` | Can reflect historical metadata/series. |
| Which labelsets match a selector? | `/api/v1/series` | Can return series with no current samples or marked deleted. |
| Do valid samples exist in a specific range? | `/api/v1/query`, `/query_range`, PromQL | Must pick exact timestamp/range and understand lookback/staleness. |
| How much disk does data use? | TSDB storage metrics + filesystem tools | Must separate blocks, WAL, Head, and snapshots. |

For example, series:

```text
lab_requests_total{job="tombstone-lab",experiment="tsdb007"}
```

had all samples on November 10 deleted, yet `/series` **may still** return its labelset if the index still holds that entry. This does not mean deleted samples "came back".

### 10.2. Verifying with a Range Query

To inspect samples around a deleted interval:

```bash
curl -fsS -G \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=lab_requests_total{job="tombstone-lab",experiment="tsdb007"}' \
  --data-urlencode 'start=2026-11-10T09:30:00Z' \
  --data-urlencode 'end=2026-11-10T12:30:00Z' \
  --data-urlencode 'step=1m'
```

**Caution with `query_range`:** a range query evaluates the expression at steps spaced by `step`. For an instant selector, **lookback** can pick a valid sample from prior to a step, so steps near the leading edge of a deleted interval may display values from samples just outside the deleted span if not stale and within lookback. To confirm **whether actual samples sit inside the window**, inspect returned sample timestamps or use `count_over_time(metric[window])` with a window completely inside the deleted interval.

For example, evaluating cleanly at 11:30 UTC:

```bash
curl -fsS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count_over_time(lab_requests_total{job="tombstone-lab",experiment="tsdb007"}[1h])' \
  --data-urlencode 'time=2026-11-10T11:30:00Z'
```

If the 10:30–11:30 window is completely deleted and zero samples remain, `count_over_time` for that series may be **absent** rather than returning 0. This is a vital difference between **no data** and **a numeric value of 0**.

### 10.3. Querying at "Now" Does Not Verify Historical Deletion

If the exporter kept scraping after 12:00, an instant query for `lab_requests_total` at the current time will still return new samples. That **does not invalidate successful deletion of 10:00–12:00 samples**. Always match both the selector **and the exact timestamp** to your delete request.

### 10.4. Metadata Is Not a Perfect Privacy/Compliance Guarantee

If the goal is purging sensitive information accidentally placed in a label (such as user ID or email), hiding samples from queries does not automatically guarantee **every copy/record** containing that label vanished across every layer:

- Index/metadata may linger depending on implementation details.
- WAL/head follow separate lifecycles.
- Snapshots/backups may contain pre-deletion copies.
- Remote storage, federated/replicated Prometheus, or other collectors hold independent copies.
- Logs, dashboards, alerts, or exported reports may have stored the label string.

Therefore, sensitive-data deletion must be governed as an **end-to-end workflow across all data-owning systems**, not just calling two endpoints on a single Prometheus.

## 11. Remote Write, Long-Term Storage, and Multiple Prometheus Replicas

Prometheus can simultaneously store locally in TSDB and **remote write** samples to a backend such as Mimir, Thanos Receive, VictoriaMetrics, or another compatible service.

### 11.1. Local Delete Is Not Remote Delete

```mermaid
flowchart LR
    E["Exporter"] --> P["Prometheus ingest"]
    P --> L["Local TSDB"]
    P --> R["Remote write"]
    R --> X["Remote storage / long-term"]
    A["Local delete_series"] --> L
    C["Local clean_tombstones"] --> L
    A -. "Does NOT auto-delete" .-> X
```

**Never assume local tombstones propagate to remote storage.** Remote write ships samples; a local Prometheus Admin API deletion does not automatically issue historical deletes to a remote backend. Each system has its own APIs and retention/deletion policies.

Similarly, deleting local data on one Prometheus HA replica **does not** delete it on the sibling replica. If dashboards query through a global querier/federation or remote backend, "deleted" samples can keep appearing from the **other copy**, not because the tombstone stopped working.

### 11.2. Compliance Deletion Workflow

If a `customer_email` label is discovered in ingestion:

1. Stop instrumentation from continuing to emit the inappropriate label.
2. Inventory everywhere the data was exported: local TSDB, replicas, remote write, backups, snapshots, dashboards/export logs.
3. Identify data retention and deletion capabilities in **each system**, under proper legal/authorization controls.
4. On local Prometheus, perform only approved scoped delete/clean operations.
5. Verify both samples and remaining metadata/copies as required, never promising "completely erased everywhere" without checking remote stores and backups.

Never turn a sensitive-data deletion request into an un-audited manual action.

### 11.3. Why Distinguish Prometheus Dashboards from Grafana?

Grafana is purely the query/visualization layer here. If a panel queries local Prometheus, deleted samples disappear. If another panel points to a remote backend, historical data remains visible. Always verify:

- The exact data source UID/instance used by the panel.
- Query path: local Prometheus, remote-read, querier, federation, or API cache.
- Time range, query step, lookback, and staleness.
- Whether recording rules created separate aggregated/copied series prior to deletion.

Do not conclude "Prometheus failed to delete" merely because another dashboard still plots a historical line.

## 12. Measuring Effectiveness Correctly: Series, Samples, and Bytes Are Three Metrics

Suppose an operator deletes one hour of history across 10,000 series. There are at least three quantities:

1. **Series cardinality**: count of distinct labelsets.
2. **Ingested/visible samples**: count of data points in an interval.
3. **Disk bytes**: chunks/index/block metadata, WAL/head, backups, and filesystem usage.

No simple multiplier converts "samples deleted" directly into "bytes freed", because TSDB uses compression and shares structures across series.

### 12.1. Estimating Affected Samples

Suppose:

```text
Selected series:           10,000
Scrape interval:           15 seconds
Interval to delete:        2 hours = 7,200 seconds
Assume every series has continuous samples, zero missed scrapes
```

Theoretical sample count:

```text
7,200 / 15 = 480 samples/series
10,000 × 480 = 4,800,000 samples
```

This is only an **estimate**, ignoring time boundaries, series churn, missed scrapes, remote ingest, native histograms, or multi-sample metric families.

At an effective compression of 1–2 bytes/sample, raw chunk payload is roughly 4.8–9.6 MB; yet **this is not an accurate forecast of reclaimed disk**, because index/chunk costs vary, compression distributes per series, and retention, WAL/head, and shared-block data remain.

### 12.2. Internal Metrics for Monitoring Local TSDB

When Prometheus **scrapes its own `/metrics` endpoint**, useful metrics include (verify exact names via `/metrics` on your running version):

```promql
prometheus_tsdb_storage_blocks_bytes
```

This is bytes occupied by **persistent blocks** in local storage—not total bytes of the entire volume.

```promql
prometheus_tsdb_head_series
```

Reflects series count in the Head, useful for near-current cardinality—not total historical series or tombstoned sample counts.

```promql
prometheus_tsdb_tombstone_cleanup_seconds_count
```

This histogram counter may reflect recorded tombstone cleanup runs on supporting versions; correlate with error indicators and logs rather than assuming an increment means "all bytes reclaimed".

Prometheus versions/deployments may alter internal metrics. **Never build dashboards on unverified metric names**; inspect `/metrics` and active data, since a blank chart may simply reflect a renamed or disabled metric.

### 12.3. TSDB Stats API for Cardinality

Prometheus HTTP API provides:

```http
GET /api/v1/status/tsdb
```

Example reading Head series count:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb' \
  | jq '.data.headStats'
```

Stats can include series count, chunk count, top metric names by series, and label value counts. **They reflect TSDB/Head statistics**, not "samples remaining on disk after deletion". When a label drives high cardinality, check here before proposing to drop labels/metrics.

Newer Prometheus releases also offer **`/api/v1/status/tsdb/blocks`** for loaded block metadata. Docs mark it **experimental**, so check version and response shape before building automation around it.

### 12.4. Measuring Disk from the OS

On a Linux host **where reading the TSDB directory is authorized** and you know the exact mountpoint:

```bash
# Example inspection commands — DO NOT delete files.
du -sh /var/lib/prometheus
du -sh /var/lib/prometheus/wal
du -sh /var/lib/prometheus/chunks_head
df -h /var/lib/prometheus
```

Not every Prometheus uses this path; check real `storage.tsdb.path`, container mounts, and PVCs. Never create missing directories or alter permissions just to run `du`.

| Measurement | What it tells you | What it does NOT tell you |
| --- | --- | --- |
| `prometheus_tsdb_storage_blocks_bytes` | Size of local persistent blocks | Excludes WAL, head, and snapshots |
| `du -sh <data-path>` | Total filesystem usage under the path | Does not measure bytes of one specific metric |
| `df -h <mount>` | Used/free space on the mount | Non-Prometheus files may share the mount |
| `prometheus_tsdb_head_series` | Head cardinality | Not historical series left in blocks |
| `/api/v1/status/tsdb` | TSDB stats, label/metric cardinality | Not bytes freed by cleanup |
| `/api/v1/query_range` | Queryable samples/values over a range | Does not reflect exact physical disk bytes |

### 12.5. Creating a Before/After Table

A change log should capture at least:

| Time | Samples still queryable in deleted range? | Block bytes | WAL/head bytes | Disk available | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| T0 — pre-delete | Yes | 12 GiB | 2 GiB | 5 GiB | Baseline |
| T1 — post-`delete_series` | No | ~12 GiB | ~2 GiB | ~5 GiB | Logical delete active |
| T2 — during cleanup | No | May fluctuate | May fluctuate | May dip briefly | Rewrite/compaction running |
| T3 — post-cleanup steady state | No | 11.4 GiB | 2.1 GiB | 5.5 GiB | Simulated example, with new ingest |

**All numbers in this table are simulated**, not output from an actual run. They illustrate why you cannot measure "tombstone bytes freed" by grabbing disk stats at T1, and why numbers do not add linearly.

## 13. Deleting Past Data Does Not Prevent Future Cardinality

Most operational TSDB deletion requests stem from an instrumentation mistake: putting high-cardinality labels like `user_id`, `request_id`, `session_id`, or raw URL paths into metrics.

### 13.1. URL Path Mistake Example

**Avoid:**

```text
http_requests_total{route="/orders/10001"} 15
http_requests_total{route="/orders/10002"}  8
http_requests_total{route="/orders/10003"} 11
...
```

With millions of order IDs, every new `route` value spawns a **new labelset**, multiplying Head, WAL, index, and block costs. Even if you delete past series, tomorrow's requests will spawn **millions more series**.

**Prefer:**

```text
http_requests_total{route="/orders/{orderId}",method="GET",code="200"} 1234
```

Use finite route templates, keeping only labels genuinely needed for SLOs/debugging. If per-order analysis is required, use logs/traces with appropriate data governance instead of dynamic identifiers in Prometheus labels.

### 13.2. Fix Before Samples Enter TSDB

Typical priority order:

1. **Fix instrumentation in the exporter/application**: remove dynamic labels or normalize values.
2. **Fix target/metric relabeling**: drop unneeded metrics or adjust labels while preserving series uniqueness.
3. **Verify cardinality and ingest rate post-rollout**: Head series, sample rate, scrape health.
4. **Consider historical deletion** if old data causes unacceptable cost or policy violations.
5. **Clean tombstones/wait for compaction** based on reclamation need and disk capacity.

**Never blindly `labeldrop` a label that distinguishes series.** For example, two counters:

```text
jobs_processed_total{worker="a"} 100
jobs_processed_total{worker="b"} 200
```

dropping `worker` pre-ingest causes labelset collisions, ingestion errors, or corrupted data. To sum across the service, use PromQL:

```promql
sum by (service) (rate(jobs_processed_total[5m]))
```

with a valid `service` label; never alter series identity blindly just to reduce series count.

### 13.3. Must Scraping Stop Before Deletion?

If the goal is **completely eliminating an actively exported series family**, fix the source first or coordinate an instrumentation rollout so faulty data stops generating.

However, **you do not always need to halt all scraping to delete history**. When deleting a specific finished window like 10:00–12:00, Prometheus can keep scraping new samples outside that interval. Just scope accurately and verify **both timestamps and selectors**.

If the source still emits dynamic labels, calling "delete all history" may fool an operator into thinking the problem is solved while the series reappear seconds later.

## 14. Safe Governance Workflow Before Deleting

TSDB data deletion is **hard to reverse via the API**. Once samples are logically deleted and blocks rewritten, there is no simple "undo tombstone" endpoint in the HTTP API.

### 14.1. Approval Checklist

Before calling the Admin API in any environment with important data:

- **Clear goal**: deleting for sensitive data, bad instrumentation, disk relief, or retention compliance?
- **Narrow scope**: metric name, job, cluster, namespace, service, instance, and explicit UTC timestamps.
- **Selector previewed** via read HTTP API and PromQL—not guessed from a dashboard.
- **Owner and reviewer sign-off**: especially in multi-team/multi-tenant clusters.
- **Source fixed or fix scheduled** if the bad label/metric is still being produced.
- **Appropriate backup/snapshot** if recoverability is needed and policy permits keeping a backup.
- **Free disk and I/O headroom checked**, including temporary space for block rewrites.
- **System scope mapped**: local Prometheus, HA replicas, remote storage, snapshots, backups, and dashboard datasources.
- **Verification plan ready**: before/after sample queries, TSDB metrics, logs, disk, and Prometheus health.
- **Maintenance window and feasible rollback** via backup restore—never assuming an Admin API undo button.

### 14.2. Snapshots and Backups Are Not Always Free

Prometheus provides a **snapshot Admin API** to take TSDB-consistent snapshots:

```http
POST /api/v1/admin/tsdb/snapshot
```

It also requires Admin API enabled; snapshots are placed under `snapshots/` inside the data path. Check include/skip Head options, destination storage, and disk headroom. **Never assume calling snapshot at 1% free filesystem space is safe.**

If deletion is meant to purge sensitive data, creating a new backup containing that sensitive data may carry legal/retention restrictions. Never create unauthorized copies merely to "have a rollback".

### 14.3. What Should a Manual "Dry-Run" Include?

Because `delete_series` offers no official dry-run flag, scope verification should cover:

```text
1. Record the selector and start/end in a change request.
2. Call /api/v1/series with the exact selector.
3. Run query_range / count_over_time to confirm samples exist in the interval.
4. Review labels to ensure no unintended tenants/clusters match.
5. Check retention, backups, and remote copies.
6. Confirm you target the exact Prometheus instance and data path.
7. Reviewer approves the verified selector and time range.
8. Only then execute the mutation via Admin API.
```

**Important distinction:** `/series` can return historical metadata without actual samples inside the range; it checks identity scope, not exact sample counts. Always read PromQL range results alongside it.

### 14.4. Logging Changes Without Exposing Sensitive Labels

A change record should capture:

```text
Reason: fix dynamic route label bug from checkout
Scope: metric family, job/service, cluster, UTC interval
Approved by: platform/data owner
Before: sample query + block bytes + disk free + head series
Action: delete_series with reviewed selector/time range
After logical: query confirms target samples absent
After physical: cleanup/compaction status + disk comparison
Remote/backups: checked / handled separately / out of scope
```

Never dump millions of sensitive label values into tickets or logs as proof; record label names, hashed/masked scopes, and auditable summaries.

## 15. Controlled Lab: Logical Delete First, Physical Cleanup After

**Lab objective:** on a **dedicated Prometheus holding only disposable test data**, clearly observe two distinct stages:

- After `delete_series`: samples matching the selector/time range disappear from queries.
- After `clean_tombstones`: tombstoned data is purged from disk via TSDB mechanics; total size may drop by whatever can be reclaimed, not necessarily linearly with sample counts.

**Never run the lab's mutating commands on production.** This lesson describes a learning workflow, not instructions against any live Prometheus. To run practically, use an isolated test instance with disposable data.

### 15.1. Lab Prerequisites

Assume:

1. Prometheus runs standalone on a lab VM/container, API bound only to a controlled network such as `http://127.0.0.1:9090`.
2. Admin API enabled **only in the lab** for mutation testing.
3. Test metric data exists:

   ```text
   lab_requests_total{job="tombstone-lab",experiment="tsdb007",instance="lab-a"}
   lab_requests_total{job="tombstone-lab",experiment="tsdb007",instance="lab-b"}
   ```

4. Samples exist between `2026-11-10T10:00:00Z` and `2026-11-10T12:00:00Z`. If your lab lacks historical data on that date, **replace both selector and timestamps with real test data present in your lab** rather than deleting arbitrary dates and claiming verification.
5. Data outside `experiment="tsdb007"` in the lab is out of deletion scope.
6. You know the **test instance's** TSDB path and have ample disk headroom.

If suitable historical fixtures aren't ready, use a valid Prometheus test fixture or complete only the **read/reasoning sections** without calling Admin APIs. Never hand-edit WAL or block files to "inject" samples—that is not a safe way to generate test data.

### 15.2. Step 1 — Audit Series Labels

Use the read-only endpoint:

```bash
curl -fsS -G \
  'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=lab_requests_total{job="tombstone-lab",experiment="tsdb007"}' \
  --data-urlencode 'start=2026-11-10T10:00:00Z' \
  --data-urlencode 'end=2026-11-10T12:00:00Z'
```

Record returned labelsets. If no series match or unexpected series appear, **halt mutation** until understood. If `cluster`/`tenant` labels exist, include them in the selector to avoid touching other sources.

### 15.3. Step 2 — Measure Samples Inside the Target Interval

Run an instant query evaluated at 11:30 UTC with a window completely inside 10:00–12:00:

```bash
curl -fsS -G \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count_over_time(lab_requests_total{job="tombstone-lab",experiment="tsdb007"}[1h])' \
  --data-urlencode 'time=2026-11-10T11:30:00Z'
```

**Expected pre-delete:** one or more results with counts > 0 if the lab truly has data in 10:30–11:30 UTC. Exact counts need not equal the ideal scrape interval due to missed scrapes or late series start.

Also run a control query outside the deletion span, e.g., at 13:00 UTC, to verify data that **must remain intact**.

### 15.4. Step 3 — Measure Block Bytes, Head, and Filesystem

On test Prometheus:

```promql
prometheus_tsdb_storage_blocks_bytes
```

```promql
prometheus_tsdb_head_series
```

On a Linux host with read access:

```bash
du -sh /var/lib/prometheus
du -sh /var/lib/prometheus/wal
du -sh /var/lib/prometheus/chunks_head
df -h /var/lib/prometheus
```

Record T0: timestamp, scrape interval, ingest rate, and baseline metrics. Adjust paths to your actual test instance. If stored on a Docker/Kubernetes persistent volume, confirm the **exact mountpoint** so you do not compare host root filesystem numbers against the PVC.

### 15.5. Step 4 — Execute Logical Deletion (Lab Only)

Once selector, time range, and recoverability are confirmed:

```bash
# DESTRUCTIVE: run ONLY on an isolated lab Prometheus!
curl -sS -o /dev/null -w '%{http_code}\n' \
  -X POST -G \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/delete_series' \
  --data-urlencode 'match[]=lab_requests_total{job="tombstone-lab",experiment="tsdb007"}' \
  --data-urlencode 'start=2026-11-10T10:00:00Z' \
  --data-urlencode 'end=2026-11-10T12:00:00Z'
```

**Expected:** HTTP `204`. On 4xx/5xx errors, do not blindly retry; check Admin API enablement, permissions, selector, disk status, and server logs. Never enable Admin API on production just to run a lab exercise.

### 15.6. Step 5 — Confirm Logical Deletion Without Confusing Metadata

Re-run `count_over_time(...[1h])` at 11:30 UTC from Step 2. If all samples inside the window were deleted:

- The vector for deleted series **may be empty**, rather than returning numeric 0.
- The control query outside the deleted window should still return matching samples if test data existed there.
- `/series` **may still return** labelset metadata, which is not proof deletion failed.

Record T1: compare `prometheus_tsdb_storage_blocks_bytes` and `df` against T0. Seeing virtually no drop aligns with **tombstone semantics** because compaction/cleanup hasn't physically rewritten data yet.

### 15.7. Step 6 — Clean Tombstones (Lab Only)

While the test instance has disk headroom and no competing priority workloads:

```bash
# DESTRUCTIVE / I/O-INTENSIVE: never run in production.
curl -sS -o /dev/null -w '%{http_code}\n' \
  -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/clean_tombstones'
```

**Expected:** HTTP `204`. The endpoint takes no selector, so in the isolated lab ensure **all existing tombstones belong to disposable test data**. If I/O or disk spikes, watch server logs/metrics and avoid firing repeated calls back-to-back.

### 15.8. Step 7 — Re-Measure Disk After Cleanup

Repeat the measurements from Step 3, recording T2/T3. Observe:

1. How much block bytes changed.
2. How total TSDB path and WAL/head sizes changed.
3. Whether filesystem available space increased.
4. Whether compaction/cleanup is running or reporting I/O errors.
5. Whether other lab series still retain valid samples.

If deleted data occupied very few bytes, or WAL/head/new data grew concurrently, free disk may barely budge. **Never conclude cleanup failed solely because free GB didn't surge**; analyze the specific data and disk region affected.

### 15.9. Step 8 — Check for Reappearing Issues

If the lab exporter keeps emitting:

```text
lab_requests_total{job="tombstone-lab",experiment="tsdb007"}
```

then samples with timestamps **after** the deleted window will continue appearing. Query the current instant value to observe fresh data and reinforce: **tombstones are not an ingestion filter**. To stop generation, shut down the fixture or adjust lab exporter/relabeling safely.

### 15.10. Passing Criteria

A successful lab produces:

- Recorded selector and deletion window, verified before mutation.
- Queries confirming target samples **no longer return** post-delete.
- Queries confirming samples **outside the deletion range** were unaffected.
- Before/after disk/head/block measurement table explaining any non-linear changes.
- Accurate explanation of `clean_tombstones`, compaction, and WAL roles.
- Assessment of whether the source keeps ingesting the deleted series.
- No unverified claims that "remote storage/backups were also deleted".

**Never treat a single HTTP 204 response as full proof of completion.** It is merely one link in the verification chain.

## 16. Runbook: Deleted Data Yet Disk Didn't Shrink or Data Still Appears

Operational runbooks must separate three distinct cases:

1. **Logical deletion did not take effect as expected**: queries still return samples inside the target interval.
2. **Logical deletion worked, physical cleanup unclear**: queries omit data yet block/disk bytes didn't drop.
3. **Cleanup finished yet data "came back"**: the exporter keeps ingesting new data, or dashboards query another system/replica.

```mermaid
flowchart TD
    A["TSDB delete: unexpected data or disk usage"] --> B{"Targeted right Prometheus, selector, UTC time?"}
    B -->|No| C["Halt mutation; check URL,<br/>tenant, match[], start/end, and backups"]
    B -->|Yes| D{"Do queries still show samples in deleted range?"}
    D -->|Yes| E["Check HTTP 204, Admin API,<br/>query lookback, and datasource/replica"]
    D -->|Gone| F{"Which size metric are you checking?"}
    F -->|Total df only| G["Separate blocks, WAL, chunks_head,<br/>snapshots, and new ingest"]
    F -->|Block bytes| H{"Did cleanup/compaction finish?"}
    H -->|No| I["Monitor capacity, I/O,<br/>retention, and cleanup errors"]
    H -->|Yes| J["Estimate deleted data ratio<br/>and compare pre/post block bytes"]
    J --> K["If new metrics appear:<br/>fix exporter/relabeling"]
```

### 16.1. Case A — `delete_series` Returns an Error

Check:

- Is Admin API enabled **on the target test/server**?
- Does the URL hit the right Prometheus and reverse-proxy path?
- Are permissions granted? Is a proxy, network policy, or TLS blocking it?
- Is `match[]` a valid series selector and properly URL-encoded?
- Are `start`/`end` properly formatted, in the right timezone, and in bounds?
- Is Prometheus experiencing storage/permission/I/O errors?

Do not blindly repeat a broad delete after an error, as the earlier request may have partially executed or had its response dropped in transit. Before retrying critical mutations, verify **actual state**, not just client connection errors.

### 16.2. Case B — HTTP 204 Yet Samples "Still Exist"

First ask **which timestamps they carry**:

- If new samples have timestamps **after `end`**, they lie outside the deleted range; the exporter is still ingesting.
- If a Grafana panel queries remote storage, local deletion never touched the remote copy.
- With two Prometheus HA replicas, the sibling replica may not have been deleted.
- For an instant selector evaluated inside the deleted window, lookback can return a sample **from before the deleted range**; check the actual sample timestamp.
- If the datasource or selector points to the wrong server/tenant, you are inspecting a **different database**.

Use `query_range`, `count_over_time`, and out-of-range control queries before approving any follow-up scoped mutation.

### 16.3. Case C — Samples Gone Yet `/series` Still Lists the Label

This is **documented expected behavior**: series metadata is not guaranteed to disappear after logical deletion or even cleanup. Verify **actual samples** rather than demanding an empty label-list API response when the contract does not guarantee it.

If the goal is purging sensitive data across **all storage tiers**, handle indexes, backups, remote stores, and logs separately per compliance procedure. Never certify compliance from a single metric query.

### 16.4. Case D — `df` Usage Did Not Decrease

Check in order:

1. Did persistent block bytes shrink before vs. after?
2. How much do WAL/`chunks_head` consume, and are they growing?
3. Did cleanup actually run/succeed, or is it waiting on compaction?
4. How many samples/second is the source still ingesting?
5. Do snapshots/backups or other directories share the same mount?
6. Was there a temporary disk peak during rewrite/compaction?
7. Did the deleted data actually make up a significant percentage of total block bytes?

**Important:** never manually delete ULID block directories or WAL segments in the shell simply because they look large. Prometheus docs warn that deleting files for corrupt storage is a **data-losing last resort**, not a standard tombstone cleanup method.

### 16.5. Case E — Urgent Space Needed Because Disk Is Full

A nearly full cluster is a **higher-risk state**, not a reason to run `clean_tombstones` unconditionally. Cleanup/compaction consumes disk I/O and requires temporary space for intermediate blocks.

Prioritized response:

- Confirm the exact mount, free space, and top consumers (blocks, WAL, snapshots, non-Prometheus data).
- Stop runaway high-cardinality metrics at the source once identified, with rollback and config authorization.
- If possible, expand the volume/available capacity via approved infrastructure tooling.
- Evaluate retention changes per policy, understanding lowering retention deletes history across all metrics.
- Run deletion/cleanup only once temporary headroom and approved scope exist.
- Monitor query health, scrape ingestion, compaction errors, and Prometheus restartability.

**Never promise an Admin API call will instantly rescue a 100% full disk.** Under severe infrastructure pressure, non-destructive capacity and ingest controls often matter more than forcing cleanup.

## 17. Calculation Problem: Why Deleting 50% of Samples Does Not Reclaim 50% of Disk

Suppose a lab TSDB has:

```text
Persistent blocks:          10 GiB
WAL and chunks_head:         2 GiB
Snapshots on same volume:    3 GiB
Other data on filesystem:    1 GiB
Total usage in example:     16 GiB
```

Inside the 10 GiB of persistent blocks, the faulty metric's samples account for an estimated **2 GiB** of compressed weight, and only **half of those samples** are deleted. An operator guesses:

```text
"We deleted 50% of the bad metric's samples,
so total disk must drop by 50%!"
```

That reasoning fails:

1. Bad data is only a fraction of blocks: **2/10 GiB**.
2. Deleting half of a metric's samples does not save exactly half the compressed bytes due to chunk boundaries and index overhead.
3. WAL/head and snapshots keep their own disk footprints.
4. Compaction needs temporary space before deleting old blocks.
5. Ongoing ingestion can push usage up simultaneously.

**Very rough illustrative estimate**, assuming 1 GiB is cleanly saved from the bad metric's blocks and nothing else changes:

```text
Before:          16 GiB
After cleanup:   15 GiB
Whole-volume reduction: 1 / 16 ≈ 6.25%
```

Thus deleting **50% of the faulty metric's samples** trims roughly **6.25%** of the illustrative volume, not 50%. Real outcomes vary—`df` may even stay flat if concurrent ingestion or overhead grows.

### 17.1. Logical vs. Physical Comparison Table

| Indicator | Before delete | After `delete_series` | After `clean_tombstones`/compaction |
| --- | --- | --- | --- |
| Target samples in queries | Present | **Absent** | **Absent** |
| Tombstones for deleted range | Absent | Present | Processed/cleaned upon completion |
| Chunk data physically removed | No | **Not guaranteed** | Deleted data removed from disk in processed scope |
| Index/label metadata still returned | Yes | May remain | May still remain per implementation details |
| Persistent block bytes | Baseline | Nearly unchanged | May shrink depending on extent and layout |
| WAL/`chunks_head` | Follows ingest lifecycle | Does not empty automatically | Does not empty automatically |
| New samples from exporter | Keep arriving | **Can still arrive** | **Can still arrive** |
| Remote storage / backups | May hold copies | Not deleted automatically | Not deleted automatically |

### 17.2. Why Can't You Measure Bytes with `count_over_time()`?

`count_over_time(metric[1h])` counts samples in a range; it cannot know:

- How tightly those samples compressed.
- How many labels and postings sit in the index.
- Whether deleted data lives neatly in its own chunk or interleaves with kept samples.
- How many sources/compaction levels blocks have.
- How much WAL/head, snapshots, and remote storage consume.

PromQL excels at **verifying logical visibility**, whereas filesystem/TSDB metrics measure **physical storage**. They are complementary evidence, not two ways of writing the same count.

## 18. Applied Exercises with Answers

### Exercise 1 — Which API Changes Data Visibility?

A team wants to remove samples of:

```text
lab_requests_total{job="tombstone-lab",experiment="tsdb007"}
```

for a specific hour.

**Question:** Run `delete_series` or `clean_tombstones` first?

**Answer:** Run **`delete_series`** with `match[]`, `start`, and `end` after verifying scope. This logically deletes the samples. Only when actively reclaiming marked data from disk with sufficient headroom should you consider **`clean_tombstones`**; it takes no new selector.

### Exercise 2 — What Does HTTP 204 Mean?

`POST /api/v1/admin/tsdb/delete_series` returns `204 No Content`.

**Answer:** The API accepted and processed the request per HTTP contract; it **does not** mean 10 GiB was immediately freed, report how many samples matched, or mean remote copies were deleted. Run range queries to verify logical deletion and check storage after cleanup/compaction.

### Exercise 3 — Consequence of Omitting `start`/`end`

Someone calls:

```text
POST /api/v1/admin/tsdb/delete_series
match[]=up{job="checkout"}
```

without passing `start`/`end`.

**Answer:** The request marks **all deletable history of `up{job="checkout"}`** in the local database as deleted, not just the last 5 minutes. This is high-risk and must never run in production without verified scope, owner approval, backups, and change control.

### Exercise 4 — Why Does `/series` Still Return Labels After Deletion?

A metric has no samples left in the range, yet:

```http
GET /api/v1/series?match[]=lab_requests_total{job="tombstone-lab"}
```

still shows the labelset.

**Answer:** Series metadata/index entries can still be returned per implementation; API documentation explicitly warns this can happen **even after `clean_tombstones`**. Verify samples via `/query`/`query_range` at the exact timestamps instead of relying on labelset listings.

### Exercise 5 — Disk Didn't Shrink After Delete

Right after logical deletion, Grafana no longer displays old samples, yet `df` stays near 90% used.

**Answer:** Insufficient evidence that delete failed. Marked data can remain inside persistent block chunks while WAL/head/snapshots occupy separate space. Compare `prometheus_tsdb_storage_blocks_bytes`, WAL/head bytes, compaction/clean status, and ongoing ingestion rate. Never delete the WAL manually.

### Exercise 6 — Why Doesn't Clean Accept `match[]`?

Team A deleted metric A and Team B deleted metric B; both left tombstones. Team A intends to call:

```text
POST /api/v1/admin/tsdb/clean_tombstones
```

thinking it cleans only metric A.

**Answer:** Incorrect. The endpoint **accepts no selector or time range**, so it can process existing tombstones for both A and B. Coordinate with the TSDB owner and assess I/O, headroom, and maintenance windows beforehand.

### Exercise 7 — New Data Appears After Delete

An exporter keeps exposing:

```text
http_requests_total{user_id="u-12345"}
```

and Prometheus scrapes every 15 seconds. An operator deletes all existing history, then sees new samples appear.

**Answer:** The Delete API does not stop **future ingestion**. Fix instrumentation to remove `user_id` or stop exporting inappropriate cardinality; run historical cleanup separately once the source is stabilized.

### Exercise 8 — Calculating Theoretical Sample Count

Given 2,000 series scraped steadily every 30 seconds, wanting to delete 3 hours of history.

**Answer:**

```text
3 hours = 10,800 seconds
10,800 / 30 = 360 samples / series
2,000 × 360 = 720,000 samples
```

This is an estimate assuming complete scrapes, not a guaranteed count TSDB will delete or a direct measure of reclaimable bytes.

### Exercise 9 — Why Isn't 7-Day Retention Equivalent to Deleting One Metric?

A faulty metric existed for two hours yesterday, and an operator tries fixing it by lowering retention from 30 days to 7 days.

**Answer:** 7-day retention deletes expired blocks across **all metrics**, not just the faulty metric's two hours; yesterday's bad data still sits inside the 7-day window and wouldn't even be removed. Removing a specific series/time range requires delete/cleanup alongside fixing the root cause.

### Exercise 10 — Deleted on Local Prometheus, Yet Grafana Still Shows the Series

Grafana panel A queries local Prometheus while panel B queries long-term storage via remote-write/querier. The operator deletes local history.

**Answer:** Panel B still sees history from the remote backend. Local `delete_series` **does not propagate deletes** to remote storage or HA replicas. Verify each panel's datasource/query path and use each system's appropriate deletion policy/API if required.

### Exercise 11 — Disk at 1% Free: Should You Clean Immediately?

A host is nearly out of disk space and has many tombstones.

**Answer:** Do not treat `clean_tombstones` as a guaranteed instant rescue. Cleanup/compaction demands I/O and temporary space, increasing risk. Inspect mounts/blocks/WAL, stop harmful ingestion, consider expanding disk, and schedule cleanup once adequate headroom exists. Never delete block/WAL directories manually as a first step.

### Exercise 12 — Is a Tombstone a Stale Marker?

A target `checkout-old` left discovery. An operator assumes it was automatically tombstoned because `up{instance="checkout-old"}` vanished from instant queries.

**Answer:** No. **Staleness** prevents old samples from acting as current state; history stays in TSDB until retention or deletion. A tombstone represents **sample ranges explicitly marked deleted** by deletion mechanics, not a target leaving scrapes.

### Exercise 13 — Why Did Disk Drop by 1 GiB Instead of 8 GiB?

A TSDB directory holds 16 GiB; a faulty metric occupies 2 GiB in persistent blocks. An operator deletes roughly half of that metric's samples and expects total disk to drop by 50%.

**Answer:** 50% was only **half of the faulty metric's samples**, not 50% of the entire filesystem. Assuming 1 GiB is reclaimed cleanly and nothing else changes, total drops from 16 to 15 GiB (6.25%), before accounting for compression/chunk overhead. Never predict bytes freed from percentage of samples deleted.

### Exercise 14 — Data Deleted in the Past Yet Today's Instant Query Returns Samples

You deleted 10:00–12:00 UTC on Nov 10, and today an instant query still returns an incrementing counter.

**Answer:** Completely expected. Today's samples fall **outside the deleted window** and continue arriving from the exporter. To verify deletion succeeded, query inside 10:00–12:00 on Nov 10 and inspect returned sample timestamps.

### Exercise 15 — Is Sensitive-Data Deletion Complete?

A team discovers customer emails in an `email` label and calls `delete_series` and `clean_tombstones` on one local Prometheus.

**Answer:** You cannot yet claim every copy is gone. Metadata/index entries per implementation, backups/snapshots, remote storage, logs, dashboard exports, or HA replicas may still retain them. Block new `email` labels, identify all data stores, and execute compliance removal across **every storage location** under proper authority and policy.

### Exercise 16 — Is Scheduled Auto-Deletion a Valid Anti-Cardinality Strategy?

A nightly cron job deletes all series carrying `user_id` and runs `clean_tombstones`.

**Answer:** Not a sustainable strategy. High cardinality still hits Head/WAL/TSDB all day, driving up I/O and risking accidental data loss. Fix the exporter/metric design, strip dynamic labels before ingestion, and verify with Head series/ingest metrics; deletion is strictly for targeted historical remediation.

## 19. Pre- and Post-Operation Safety Checklist

| Check | Acceptance criterion |
| --- | --- |
| Clear deletion goal? | Distinguish historical cleanup, disk relief, cardinality fix, sensitive data |
| Exact TSDB identified? | Right Prometheus instance, tenant/cluster, data path, and datasource |
| Admin API protected? | Never publicly exposed; auth, audit, and workflow guard mutating calls |
| Authorized data only? | Isolated lab for training; separate approval for production |
| Narrow selector? | Explicit metric/job/namespace/service/experiment or distinguishing labels |
| `match[]` understood? | Multiple `match[]` form a union of series sets, not intersection |
| Time bounds specified? | Explicit RFC3339/UTC `start`/`end`; impact across the full span checked |
| Time defaults remembered? | Omitting both `start`/`end` deletes all matching history |
| Read-only preview done? | `/series` and PromQL verify scope without mistaking metadata for samples |
| Out-of-scope data checked? | Control queries verified before/after the deleted interval |
| Appropriate backup/snapshot? | Recoverability and data compliance verified |
| Disk headroom sufficient? | Temp space available for compaction/cleanup; avoid running on nearly full FS |
| Source fixed? | Exporter/metric labels stopped spawning bad cardinality |
| `delete_series` valid outcome? | HTTP status, logs, and actual scope verified |
| Logical queries verified? | Target samples absent; out-of-range/selector data intact |
| Metadata caveat understood? | `/series` may still list labelsets post-delete |
| Cleanup plan ready? | Aware `clean_tombstones` takes no selector; scheduled for safe I/O window |
| Bytes measured properly? | Persistent blocks, WAL/head, snapshots, TSDB path, and filesystem tracked |
| New ingest accounted for? | T0/T1/T2 measurements recorded alongside sample ingestion rate |
| Retention distinguished? | Time/size policies not confused with per-metric deletion |
| Remote/HA replicas audited? | Never assume local deletes propagate automatically |
| Compliance verified? | Backups, index, remote stores, logs, and dashboards handled per policy |
| No manual block/WAL edits? | Only official tools and recovery workflows used |
| Outcome explainable? | Logical visibility clearly separated from physical reclamation with evidence |

## 20. Summary and Decision Rules

Remember the two-phase model:

```text
Data deletion request
         |
         v
delete_series(selector, time range)
         |
         v
LOGICAL DELETION
  - target samples no longer queryable
  - tombstones record deleted intervals
  - physical bytes may still remain
         |
         v
compaction or clean_tombstones
         |
         v
PHYSICAL RECLAMATION
  - marked data purged from disk during block cleanup
  - block bytes may decrease
  - WAL/head/snapshots/remote copies still checked separately
         |
         v
Fix ingestion/retention and observe
  - prevent bad data from reappearing
  - verify disk, scrape, and query health
```

**Five key takeaways:**

1. **Tombstones are logical deletion markers, not immediate chunk-file `unlink` calls.** After `delete_series`, target samples vanish from queries while still potentially occupying bytes inside blocks.
2. **`clean_tombstones` and compaction drive physical space reclamation.** The cleanup endpoint accepts no `match[]` filter, can generate heavy I/O, and requires free disk headroom.
3. **Never evaluate via a single metric.** Queries prove logical deletion; block/WAL/head metrics and filesystem checks verify physical storage. Series metadata can persist after samples vanish.
4. **Retention, ingestion, and remote storage are independent mechanisms.** Retention prunes eligible blocks; exporter/relabeling fixes block new data; local deletes never erase remote copies, backups, or sibling HA replicas.
5. **Data deletion requires strict governance.** Review selectors/time bounds, permissions, backups, disk headroom, audits, and goals before calling the Admin API; there is no simple undo command or guarantee of reclaiming arbitrary desired capacity.

With this TSDB perspective, operations teams can accurately answer: "Can the data still be queried?", "Where do bytes physically live?", "When will space be reclaimed?", and "What prevents recurrence?"—forming the foundation for operating Prometheus safely under cardinality shifts, retention limits, and disk pressure.

### Official References

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): block layout, tombstone files, WAL, Head, compaction, time/size retention, and disk sizing.
- [Prometheus — HTTP API: TSDB Admin APIs](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-admin-apis): enabling the admin API, snapshots, Delete Series, and Clean Tombstones.
- [Prometheus — HTTP API: Delete Series](https://prometheus.io/docs/prometheus/latest/querying/api/#delete-series): `match[]`, `start`, `end`, HTTP 204, and metadata persistence warning.
- [Prometheus — HTTP API: Clean Tombstones](https://prometheus.io/docs/prometheus/latest/querying/api/#clean-tombstones): parameterless API purging logically deleted data from disk.
- [Prometheus — HTTP API: TSDB Stats](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-stats): series/head/cardinality statistics for root-cause analysis.
- [Prometheus — Command-line Flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--web.enable-admin-api`, data path, and version-specific TSDB options.
- [Prometheus — Security Model](https://prometheus.io/docs/operating/security/): securing HTTP/admin endpoints and protecting operational data.
- [Prometheus — Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): lookback/staleness and instant/range query semantics when verifying deletions.
- [Prometheus — Data Model](https://prometheus.io/docs/concepts/data_model/): series identity via metric name and labelset.
- [Prometheus — TSDB format documentation](https://github.com/prometheus/prometheus/tree/main/tsdb/docs/format): block, WAL, and tombstone record specs for deep study—not a manual file-editing guide.
