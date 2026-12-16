# Trade-Offs Between Recovery Time, Storage Footprint, and Operational Cost

## 1. Why does recovery always carry a cost?

A long-running Dataflow graph accumulates state, offsets, checkpoints, logs, metadata, and output versions. When a worker or node fails, the system must restore required state, determine which inputs to re-read, rebuild operator state, and resume emitting outputs per the processing contract.

Fast recovery usually requires preparation in advance: more frequent checkpoints, closer snapshots, multiple data replicas, high-throughput storage, standby workers, or dedicated recovery capacity. These choices increase storage footprint, bandwidth, compute, or operational effort.

Conversely, cutting storage bills by retaining fewer checkpoints, using cheaper storage tiers, or relying heavily on replay lengthens recovery times. If source data hits retention limits, snapshots grow stale, or logs are lost, the system may fail to recover to the desired consistent point altogether.

This lesson belongs to the **Failures and Recovery** chapter of the **DATAFLOW_PROGRAMMING** module. We will analyze the trade-offs among recovery time, storage capacity, and operational cost; compare checkpoints, snapshots, changelogs, replay, and replication; build estimation models; and validate designs against realistic failure scenarios.

After this lesson, you will be able to:

1. Distinguish RPO, RTO, recovery duration, and time-to-catch-up.
2. Estimate storage sizes for checkpoints, snapshots, changelogs, source logs, and replicas.
3. Explain trade-offs among full checkpoints, incremental checkpoints, and replay.
4. Select checkpoint intervals, retention, and replication based on workload criticality.
5. Evaluate impacts of storage tiers, compression, network bandwidth, and restore parallelism.
6. Provision recovery capacity to recover while keeping up with live input.
7. Compare costs across snapshots, standby workers, replicas, and manual operations.
8. Build budgets, runbooks, and measurable RTO/RPO drills.

## 2. Two recovery targets: RPO and RTO

Two metrics commonly express recovery targets:

- **RPO (Recovery Point Objective):** maximum amount of data or progress the organization accepts having to reprocess or potentially lose after an incident, per the system's durability contract.
- **RTO (Recovery Time Objective):** maximum target elapsed time to restore the service to an acceptable operating level after an incident.

RPO and RTO are business targets, not parameters automatically guaranteed simply by turning on checkpointing.

### 2.1. RPO does not always equal checkpoint interval

Suppose checkpoints run every 5 minutes. If a worker fails right before the next checkpoint, the runtime may need to re-read up to nearly 5 minutes of input from the source log. When the source retains data durably and the sink supports exactly-once or idempotent replay, zero data is lost; the system simply reprocesses post-checkpoint records.

Therefore, distinguish:

- **Replay distance:** volume of input to re-read during recovery.
- **Potential data loss:** data unrecoverable from any durable source.
- **Duplicate side-effect risk:** outputs written before crash and before checkpoint commit that may rewrite during replay.

A durable source log with sufficient retention and transactional/idempotent sinks enables lossless recovery without checkpointing every individual record. When sources lack durable retention, RPO ties directly to snapshot/commit frequency.

### 2.2. RTO spans multiple phases

Total recovery time typically breaks down as:

\[
T_{recovery} =
T_{detect}
+T_{schedule}
+T_{restore}
+T_{replay}
+T_{catchup}
+T_{verify}
\]

Where:

- Time to detect and triage the failure.
- Time to provision workers, volumes, network, and credentials.
- Time to download snapshots/checkpoints and rebuild state.
- Time to re-read inputs past the checkpoint point.
- Time to burn down backlog until catching up with live input speed.
- Time to verify outputs, watermarks, lag, and sink stability.

A job can restart processes quickly yet spend hours catching up. Measuring process startup time alone never reflects true RTO.

### 2.3. Illustrative targets by workload

| Workload | Illustrative RPO | Illustrative RTO | Primary priority |
|---|---:|---:|---|
| Internal dashboard | A few minutes | 15–30 minutes | Low cost, replayable |
| Daily reporting pipeline | 15–60 minutes | 1–2 hours | Finish on schedule, rerunnable |
| Online fraud scoring | Seconds to 1 minute | Under a few minutes | Fresh state, low latency |
| Payment processing | Per durability contract, typically strict | Per business SLA | Zero lost transactions, duplicate protection |
| Historical telemetry store | A few minutes | Per backfill capacity | Capacity and throughput |

These are illustrative examples for discussion. Real targets must derive from business impact, source replayability, sink commitments, and operational capability.

## 3. Data types persisted for recovery

A stateful graph typically persists far more than a single checkpoint file.

| Component | Contents | Role during recovery |
|---|---|---|
| Source position | Offsets, sequences, splits, or cursors | Identifies how far inputs were processed |
| Operator state | Aggregates, join state, windows, keyed state | Resumes computation from saved state |
| Timer state | Event-time/processing-time timers | Restores scheduled actions |
| Channel/in-flight state | Transit messages at checkpoint time | Maintains consistency across operators |
| Changelog/WAL | Ordered state mutations | Rebuilds state from older snapshots |
| Schema/metadata | State schemas, operator IDs, topology/versions | Decodes and maps state |
| Sink transaction metadata | Transaction IDs, commit markers, output revisions | Prevents dropped or duplicated outputs |
| Artifacts/config | Code versions, dependencies, configs | Relaunches matching logic |
| Manifest | Object lists, checksums, epochs, source ranges | Confirms checkpoint completeness |

Saving operator state without matching source positions leaves the runtime ignorant of where to resume. Saving source positions ahead of committed state drops events. Saving state ahead of source positions double-processes events.

### 3.1. Consistent checkpoints

Checkpoints must mark a consistent boundary linking input positions, operator state, and output progress. Across multi-input graphs, barriers or equivalent protocols align operators on the same logical epoch.

A snapshot whose state files finished uploading without committed metadata/manifest or commit confirmations is not yet a valid recovery point. Mark checkpoints usable only once every mandatory piece is durably stored and the manifest commits.

### 3.2. Saving state vs. saving code/config

Checkpoints become unreadable by newer operator versions if schemas or topologies change. Persist state schema versions, stable operator UIDs/IDs, build artifacts, and relevant configs.

An intact checkpoint unreadable by current binaries fails RTO. Upgrades require migration paths, compatibility testing, or rollback artifacts.

## 4. Full checkpoints, incremental checkpoints, and changelogs

State persistence strategies vary in bytes written, metadata overhead, restore complexity, and retention cost.

### 4.1. Full checkpoints

Full checkpoints persist the entire recoverable state at a point in time.

**Advantages:**
- Restores stay independent of prior delta chains.
- Easy to size and verify integrity.
- Simplifies retention and pruning.
- Minimal dependence on state mutation history.

**Trade-offs:**
- Writes massive byte volumes when state is large.
- Heavy network and storage usage.
- Frequent checkpoints compete with live workload I/O.
- Retaining multiple full copies multiplies storage quickly.

With state size \(S\), \(N\) retained full copies, and replication factor \(R\), simple estimate:

\[
Storage_{full}\approx S\times N\times R
\]

This excludes metadata, compression, temporary upload space, and extra copies. Object storage versioning or retention locks raise actual consumption further.

### 4.2. Incremental checkpoints

Incremental checkpoints write only state mutated since the previous snapshot, usually via immutable chunks/files or reusable state handles.

Let:
- \(B\): baseline/full snapshot size.
- \(D_i\): unique new data in checkpoint \(i\).
- \(N\): retained deltas.
- \(R\): replication factor.

Simple estimate:

\[
Storage_{incremental}\approx
(B+\sum_{i=1}^{N}D_i)\times R
\]

Actual usage depends on chunk sharing, deduplication, compaction, retention, and reference tracking. Never sum logical sizes across checkpoints when multiple checkpoints point to shared physical chunks.

**Advantages:** dramatically cuts bytes written when state is huge yet changes slowly.

**Trade-offs:** restores read across multiple chunks and metadata files; deep chains lengthen rebuild times; garbage collection and reference tracking grow complex. When most state mutates every interval, incremental approaches full size.

### 4.3. Changelogs or write-ahead logs

Instead of frequent full snapshots, systems append ordered state mutations to a changelog/WAL. Recovery loads the nearest base snapshot and replays subsequent changelog entries.

With mutation rate \(m\) bytes/second retained for \(H\) seconds:

\[
Storage_{log}\approx m\times H\times R
\]

Add index, segment headers, compression, replication, and retention overhead. Changelogs trim snapshot overhead on some workloads, yet recovery slows down if base snapshots grow old or mutation rates are high.

### 4.4. Combining snapshots and changelogs

A common hybrid:
- Snapshots materialize base state.
- Changelogs capture mutations between snapshots.
- Recovery loads base state and replays changelogs up to the recovery point.
- Compaction materializes fresh snapshots, allowing safe deletion of old logs once unreferenced.

Maintain contiguous sequences with checksums and manifests to prevent gaps. Pruning logs before new snapshots commit destroys reconstructability.

## 5. Checkpoint interval: cadence and cost

Frequent checkpoints shrink replay volume and recovery duration. Yet every checkpoint adds overhead: barriers, snapshot metadata, uploads, commits, and retention.

Let:
- \(I\): checkpoint interval (seconds).
- \(T_c\): effective time/impact cost per checkpoint (compute-equivalent seconds or disruption).
- \(S\): state bytes written per checkpoint.
- \(B\): effective write throughput.
- \(R\): replication factor.

Simple checkpoint overhead fraction:

\[
OverheadFraction\approx\frac{T_c}{I}
\]

Approximate worst-case replay window after a crash, assuming the newest checkpoint is valid:

\[
ReplayWindow_{max}\approx I
\]

Average replay tracks near \(I/2\) for uniform crash timing and steady intervals. These are estimates, not hard RPO guarantees: checkpoints fail, commits lag, and sources have their own semantics.

### 5.1. Checkpointing too frequently

- Frequent barrier and metadata generation.
- Snapshot uploads compete for network/storage bandwidth against live traffic.
- Lots of small objects/chunks spike request fees.
- Retention holds more recovery points.
- Alignment increases record latency across skewed inputs.

### 5.2. Checkpointing too rarely

- Longer replay distances.
- Recovery re-reads and reprocesses heavy input slices.
- Changelogs require longer retention.
- Under source lag or short retention, replay may fall behind expiration.
- RPO/RTO targets may be breached.

### 5.3. Choosing intervals from budgets

Never rely blindly on a default number. Measure:
- Checkpoint duration and byte volume.
- Checkpoint success/failure rates.
- Source replay throughput.
- Cost to reprocess one minute of input.
- State mutation rate.
- SLAs, RPO, and RTO.
- Storage capacity and request costs.

Set intervals long enough for checkpoints to finish stably and short enough to keep replay within budget.

## 6. Retention: how many recovery points to keep?

Retention determines how far back you can roll back and how much storage you pay for.

### 6.1. Count-based retention

Keeping the latest 3 checkpoints is simple to operate, though the covered time span fluctuates with checkpoint interval and failures.

### 6.2. Time-based retention

Keeping 24 hours or 7 days aligns with rollback needs across time, though object counts rise if checkpoint frequency increases.

### 6.3. Tiered retention by recovery point type

Separate retention by purpose:
- Latest checkpoints: rapid operational recovery.
- Periodic intraday checkpoints: rollback after logic incidents.
- Pre-upgrade/migration snapshots: reverting to compatible versions.
- Long-term archives: auditing or report regeneration.
- Source logs: input replay across committed horizons.

Never apply a single retention rule across state snapshots, source logs, changelogs, and output archives.

### 6.4. Safe deletion and garbage collection

With incremental checkpoints, multiple checkpoints share chunks. Delete a chunk only when zero valid retained checkpoints reference it.

Safe cleanup flow:
1. Upload new snapshots/chunks.
2. Verify checksums and durability.
3. Commit new manifest.
4. Identify expired checkpoints.
5. Update reference/metadata indices.
6. Delete unreferenced chunks.
7. Monitor orphaned objects and GC backlogs.

Deleting objects solely by file age risks destroying shared chunks still needed by valid recent checkpoints.

## 7. Replay from source logs: when is it cheap, when is it expensive?

Replay reduces snapshot storage when sources persist inputs durably by offset. However, replay consumes compute, network, and time, and risks duplicate side effects if sinks are non-idempotent.

### 7.1. Estimating replay duration

Let:
- \(Q\): records requiring replay.
- \(P\): effective replay throughput (records/second).

\[
T_{replay}\approx\frac{Q}{P}
\]

Effective throughput depends on operator CPU, network, source reads, state updates, sink speed, partition skew, and concurrency. Under large state or hot-key skew, adding workers does not scale throughput linearly.

### 7.2. Replay can compound backlogs

While recovery replays old data, live sources keep emitting fresh events. With replay rate \(P_r\) and live ingestion rate \(P_i\), if \(P_r \leq P_i\), the pipeline never catches up.

To catch up, provisioned capacity must ensure:

\[
P_r>P_i
\]

If steady-state capacity is \(P_n\), recovery capacity may need substantial headroom to drain backlog alongside live arrivals. Temporarily scale workers, increase partition parallelism, or throttle live intake per semantics and budget.

### 7.3. Replay retention is a hard constraint

If the latest checkpoint predates source log retention, required inputs may already be purged. Options then become:
- Use another valid newer checkpoint.
- Restore from archives or backups if available.
- Backfill from upstream authoritative stores.
- Report `PARTIAL`/`FAILED` if missing data cannot be reconstructed.

Exact recovery is impossible by replaying a truncated log.

## 8. Storage tiers and recovery data placement

Fast storage costs more; cheap storage adds latency or lowers restore throughput. Place recovery data according to required restore speed.

| Tier | Typical traits | Best used for |
|---|---|---|
| Local NVMe/SSD | Low latency, high throughput, node-bound | Scratch space, caches, or fast local state |
| Shared block storage | Persistent attached volumes, moderate-low latency | State backends or recent checkpoints |
| Object storage hot/standard | Durable, scalable, network-accessed | Active recovery checkpoints and snapshots |
| Object storage cool/nearline | Lower GB cost, potential retrieval fees/latency | Infrequently used recovery points |
| Archive/cold | Cheapest long-term, slow retrieval or manual restore | Audits, long-term disaster recovery |

Exact tier behavior varies by provider. Measure actual throughput, request rates, retrieval fees, minimum retention durations, and egress charges.

### 8.1. Local state vs. remote checkpoints

Local disks speed up daily operator state access while nodes stay healthy. If a node dies completely, local disks vanish.

Common architecture:
- Local state serves low-latency normal processing.
- Remote checkpoints protect state across node loss.
- Recovery downloads remote checkpoints onto fresh local state.
- Source logs replay post-checkpoint inputs.

Local state speeds up the hot path; remote checkpoints secure durability. Account for download and decompression time during restores.

### 8.2. Tiering recovery points

Consider keeping:
- A handful of newest checkpoints on hot tiers.
- Periodic snapshots on standard tiers.
- Pre-migration snapshots and archives on cold tiers.

If RTO is tight, never leave your only recovery point in cold archive with hours-long retrieval delays. Test restores directly from the intended tier and region.

### 8.3. Cross-zone and cross-region

Same-zone replicas survive process/node crashes but fail on zone outages. Cross-region replicas enable disaster recovery at the cost of network egress, replication lag, and consistency complexity.

Define:
- Target failure domains.
- Synchronous vs. asynchronous replication.
- RPO upon region loss.
- Traffic cutover and stale-writer fencing.
- Egress, storage, and failover-drill costs.

## 9. Replication and durability

Higher replication factors raise durability and availability while multiplying storage, network traffic, and operational overhead.

With snapshot size \(S\) and replication factor \(R\):

\[
PhysicalStorage\approx S\times R
\]

This baseline holds for full independent copies. Erasure coding, compression, deduplication, and provider-managed replication alter physical footprints.

### 9.1. Synchronous vs. asynchronous replication

**Synchronous replication** waits for replica confirmation before acknowledging writes per durability contract. It adds write latency while closing data-loss windows on node/zone failure.

**Asynchronous replication** lets writers proceed ahead of replicas. Lower latency, yet failovers may drop un-replicated tail writes; RPO tracks replication lag.

### 9.2. Replication does not replace checkpoint consistency

Replicas faithfully mirror whatever bytes were written—even if those bytes represent an inconsistent cut between source offsets and operator state.

Replicate manifests, metadata, and commit markers alongside state objects. Publish recovery points strictly once every checkpoint component satisfies durability policy.

### 9.3. Backups and replication protect against different failures

Replication dutifully copies logic bugs and accidental deletions to every replica. Independent retained backups/snapshots let you rewind before the mistake. Guard against corruption and operator bugs using immutable, checksum-verified recovery points.

## 10. Compression, deduplication, and CPU cost

Compression shrinks storage and network transfer at the expense of compression/decompression CPU. On CPU-bound workloads, heavy compression slows checkpoints and stretches restores.

| Technique | Benefit | Cost / risk |
|---|---|---|
| Compression | Cuts storage and network bytes | CPU overhead, encode/decode latency |
| Deduplication | Avoids storing identical chunks repeatedly | Index/reference tracking, GC, and metadata |
| Incremental snapshots | Writes only mutated state | Chain depth and restore complexity |
| Compaction | Shrinks tiny segments/chunks | Background I/O and CPU consumption |
| Erasure coding | Durability with lower overhead than full replication in some setups | CPU/network cost, slower rebuilds |
| Encryption | Protects sensitive state | CPU/KMS dependencies and key management |

### 10.1. Match compression to data shape

State packed with repeated strings, keys, or uniform structs compresses well. Pre-compressed blobs or high-entropy payloads save little. Benchmark on real snapshots instead of assuming fixed compression ratios.

### 10.2. Measure total time, not just byte size

If compression trims storage 60% while doubling restore CPU time, RTO degrades. Measure:
- Pre- and post-compression bytes.
- Encode/decode CPU time.
- Upload/download throughput.
- Checkpoint duration.
- Restore duration.
- Cost per GB-month and per API request.

## 11. Accelerating restores: parallelism, caches, and standbys

Fast restores require more than fast file downloads. State must redistribute across operators/key groups, deserialize, rebuild indices, and start tasks.

### 11.1. Parallel restores

Splitting state by partition/key group lets multiple workers download and hydrate concurrently. Watch out for:
- Saturating storage or network links.
- Skewed oversized key groups creating stragglers.
- Metadata/list API bottlenecks.
- Thundering herds as all workers boot together.
- Excessive parallelism raising contention and slowing restores.

Measure aggregate throughput and slowest-partition tail time, not average throughput alone.

### 11.2. Caches and prewarming

Caching recent checkpoints on local SSDs or warm caches trims downloads. Caches require strict checksum/version verification and invalidation. Never treat a cache sharing a worker's failure domain as your sole recovery source.

### 11.3. Warm standby and hot standby

| Standby model | Description | Relative RTO | Cost |
|---|---|---|---|
| Cold standby | Provision workers only on incident | Higher | Low |
| Warm standby | Infra/volumes pre-provisioned; needs restore/start | Medium | Medium |
| Hot standby | Replica actively processes or shadows near-sync state | Low | High |

Hot standbys slash startup and restore times while burning compute, storage, and replication bandwidth continuously. Justify them only when downtime cost outweighs continuous standby spend.

### 11.4. Recovery capacity and catch-up

Post-restore, jobs burn down backlogs alongside live intake. Provisioning only steady-state capacity makes catch-up drag indefinitely.

Reserve headroom, configure bounded autoscaling, or temporarily prioritize replay. Guard against scaling workers so aggressively that storage, networks, or sinks collapse under load.

## 12. Modeling storage footprint and recovery time

Preliminary models help compare designs prior to rollout.

### 12.1. Storage capacity

Full checkpoints:

\[
S_{total}\approx S_{checkpoint}\times N_{retained}\times R
\]

Incremental checkpoints:

\[
S_{total}\approx
(S_{base}+\sum D_i+S_{metadata})\times R
\]

Changelogs:

\[
S_{log}\approx mutationRate\times retentionSeconds\times R
\]

Add:
- Source log retention.
- Pre-upgrade snapshots.
- Independent backups.
- Temporary uploads and orphaned objects.
- Manifests, indices, and metadata.
- Cross-zone/cross-region replicas.
- Output archives and dead-letter queues.

### 12.2. Restore and replay duration

\[
T_{restore}\approx
T_{metadata}
+\frac{Bytes_{restore}}{EffectiveReadThroughput}
+T_{deserialize}
+T_{rebuild}
\]

\[
T_{replay}\approx
\frac{Records_{replay}}{EffectiveReplayRate}
\]

\[
T_{recovery}\approx
T_{detect}+T_{schedule}+T_{restore}
+T_{replay}+T_{catchup}+T_{verify}
\]

`EffectiveReadThroughput` reflects real end-to-end throughput accounting for network, storage, decompression, and parallelism limits. Never plug a single node's peak NIC spec in as graph-wide restore throughput.

### 12.3. Total operational cost

Monthly cost breakdown:

\[
Cost_{total} =
Cost_{storage}
+Cost_{requests}
+Cost_{network}
+Cost_{compute}
+Cost_{standby}
+Cost_{operations}
+Cost_{downtime}
\]

`Cost_operations` covers engineering hours, backup checks, recovery drills, alert response, upgrades, and key/credential management. `Cost_downtime` captures business losses when RTO slips—often dwarfing infrastructure bills.

Never optimize storage bills in isolation if doing so inflates downtime or on-call toil.

## 13. Java 17 example: estimating storage and recovery time

This example compares a full-checkpoint plan against a baseline-plus-incremental-delta plan, estimating snapshot downloads and record replay times.

Numbers are illustrative inputs for comparison, not benchmarks or vendor pricing.

```java
public class RecoveryTradeoffCalculator {
    record Plan(
        String name,
        double baseGiB,
        double deltaGiB,
        int retainedDeltas,
        double restoreGiB,
        int replicationFactor,
        double readGiBPerSecond,
        long replayRecords,
        double replayRecordsPerSecond,
        double metadataSeconds,
        double detectAndScheduleSeconds,
        double catchupSeconds,
        double verifySeconds
    ) {}

    static double storedGiB(Plan plan) {
        double logicalGiB = plan.baseGiB()
            + plan.deltaGiB() * plan.retainedDeltas();
        return logicalGiB * plan.replicationFactor();
    }

    static double restoreSeconds(Plan plan) {
        return plan.metadataSeconds()
            + plan.restoreGiB() / plan.readGiBPerSecond();
    }

    static double replaySeconds(Plan plan) {
        return (double) plan.replayRecords()
            / plan.replayRecordsPerSecond();
    }

    static double totalRecoverySeconds(Plan plan) {
        return plan.detectAndScheduleSeconds()
            + restoreSeconds(plan)
            + replaySeconds(plan)
            + plan.catchupSeconds()
            + plan.verifySeconds();
    }

    static void print(Plan plan) {
        System.out.printf(
            "%s: storage=%.1f GiB, restore=%.1f s, replay=%.1f s, total=%.1f s%n",
            plan.name(),
            storedGiB(plan),
            restoreSeconds(plan),
            replaySeconds(plan),
            totalRecoverySeconds(plan)
        );
    }

    public static void main(String[] args) {
        Plan full = new Plan(
            "Full checkpoints",
            0.0, 500.0, 3, 500.0, 2,
            2.0,
            1_000_000, 20_000.0,
            8.0, 30.0, 120.0, 20.0
        );

        Plan incremental = new Plan(
            "Baseline plus deltas",
            500.0, 35.0, 3, 605.0, 2,
            2.0,
            1_000_000, 20_000.0,
            15.0, 30.0, 120.0, 20.0
        );

        print(full);
        print(incremental);
    }
}
```

Save as **RecoveryTradeoffCalculator.java**, compile with **javac RecoveryTradeoffCalculator.java**, and run **java RecoveryTradeoffCalculator** on JDK 17+.

### 13.1. Interpreting the model

- Full checkpoints retain three full 500 GiB copies with replication factor 2; a restore reads one 500 GiB copy.
- The incremental plan retains one 500 GiB baseline plus three 35 GiB deltas at replication factor 2; a restore reads baseline plus all three deltas.
- Both assume identical 1 million replayed records at identical replay throughput.
- Incremental stores fewer bytes while carrying higher metadata lookup overhead to represent delta-chain management.
- The model assumes every delta is read without modeling chunk sharing, compaction, compression, parallel restores, or caching.
- `catchupSeconds` is fixed for illustration; production calculations must derive it from live backlog and recovery capacity.

Under these assumptions, full checkpoints use ~3,000 GiB physical storage and read 500 GiB on restore; incremental uses ~1,210 GiB physical storage and reads 605 GiB on restore. Total recovery times model to ~478 s and ~537.5 s respectively. This illustrates a key trade-off: incremental saves storage while not automatically restoring faster.

### 13.2. Limitations to remember

Adding sequential phase times is a conservative model. Real runtimes overlap state downloads, partition replays, and worker startups. Conversely, bottlenecks at key groups, networks, metadata stores, or sinks stretch durations further. Screen options with models, then benchmark with near-production restore drills.

## 14. Picking a strategy by business requirements

| Strategy | Expected RPO/RTO | Storage | Compute/network | Complexity |
|---|---|---|---|---|
| Sparse checkpoints + replay | Wider RPO/replay window, potentially higher RTO | Lower | High replay compute | Low to medium |
| Frequent full checkpoints | Short replay, independent restores | High | High upload/download | Medium |
| Incremental checkpoints | Fewer bytes when deltas are small | Often lower than full | Higher metadata/chain reads | Higher |
| Snapshot + changelog | Restore depends on snapshot age and log replay | Medium to high | Log writes and replay | High |
| Warm standby | Shorter RTO | Medium | Partial reserved compute | Medium to high |
| Hot standby/replica | Low RTO | High | Continuous replication | High |
| Cross-region DR | Survives region outages; RPO/RTO per replication | High | High network/egress | High |

### 14.1. Easily replayable workloads

When source logs are durable with long retention and transformations are deterministic, use sparser checkpoints, rely more on replay, and retain fewer snapshots. Still budget for catch-up duration and log-read costs.

### 14.2. Large state with low mutation rate

Incremental checkpoints or structural-sharing snapshots trim bytes written. Monitor delta sizes, chain depths, metadata lookups, and restore durations; trigger periodic full baselines/compactions to cap chain lengths.

### 14.3. Large state with high mutation rate

When most state changes every checkpoint, incremental saves very little. Full snapshots are more predictable, or partition state cleanly by key/partition alongside compacted changelogs.

### 14.4. Workloads with tight RTO

Evaluate warm/hot standbys, local caches backed by remote durable checkpoints, parallel restores, and frequent checkpoints. Account for continuous standby capacity costs during normal operations, not merely during incidents.

### 14.5. Workloads requiring disaster recovery

Same-node or same-zone replicas do not survive region outages. Store copies outside the failure domain, keep backups on independent retention, ensure keys/credentials work in DR regions, and run live failover drills.

## 15. Exactly-once, replay, and the cost of correctness

Recovery means more than rebuilding state; post-replay outputs must suffer zero loss or duplication outside contract.

### 15.1. At-least-once

At-least-once lets messages reprocess after failure. It is simpler operationally while requiring idempotent or deduplicating sinks/operators to prevent duplicate side effects.

### 15.2. Exactly-once

Exactly-once coordinates source offsets, operator state, and sink commits via checkpoint/transaction protocols. It adds transaction metadata overhead, commit latency, coordinator dependencies, and recovery complexity.

Exactly-once does not mean functions run only once in every scenario. Tasks still re-run; what holds is that observable effects per contract never duplicate.

### 15.3. Idempotent sinks

When sinks lack cross-system transactions, use:
- Event IDs or idempotency keys.
- Upserts by result key and revision.
- Unique constraints.
- Transactional outboxes.
- Dedup state retained past the replay horizon.

Deduplication itself consumes storage. Purging dedup keys while sources can still replay matching events causes post-recovery duplicates.

## 16. Operational cost and complexity

Infrastructure is only part of the bill. Every recovery strategy creates ongoing operational processes.

| Item | Operational cost incurred |
|---|---|
| Frequent checkpoints | Monitoring failures, retention, uploads, and GC |
| Incremental snapshots | Reference management, compaction, orphaned chunks |
| Changelogs | Monitoring segments, replay lag, truncation |
| Multi-region replicas | Synchronization, failover, fencing, consistency checks |
| Warm/hot standbys | Patching, capacity, credentials, configuration drift |
| Encryption/KMS | Key rotation, permissions, restore-time KMS availability |
| Archive backups | Retrieval testing, manifests, restore timings |
| Exactly-once sinks | Transaction coordinators, timeouts, commit recovery |
| Multiple recovery profiles | Runbooks, alerts, training, game days |

A cheap setup understood by only one engineer is an operational hazard. Automating restores, tracking manifests, checking checksums, and running regular drills cuts engineering toil even if infra costs nudge slightly higher.

### 16.1. Executable runbooks

Runbooks should specify:
1. How to identify the failure domain.
2. Which checkpoint/manifest to select.
3. Which source offsets/ranges to replay.
4. Compatible artifact/config/schema versions.
5. How to provision workers and storage.
6. How to fence stale writers.
7. How to restore state and trigger replay.
8. How to verify sink commits and output consistency.
9. How to handle missing partitions or corrupted checkpoints.
10. Criteria to reopen traffic and close the incident.

### 16.2. Automation vs. manual recovery

Automation cuts manual toil and shrinks RTO, provided safeguards block infinite retry loops or bad checkpoint picks. Manual gates fit major disaster recovery failovers—just document procedures clearly, verify permissions beforehand, and include human decision time in RTO budgets.

## 17. Testing recovery and measuring real RTO/RPO

An untested backup only proves bytes were written somewhere. It proves neither accuracy nor restore speed.

### 17.1. Required test scenarios

| Scenario | Test action | Verification |
|---|---|---|
| Worker process crash | Kill a worker mid-run | Task and state recover cleanly |
| Node loss | Terminate node holding local state | Remote checkpoint restores |
| Checkpoint upload failure | Cut storage mid-snapshot | Uncommitted checkpoint is skipped |
| Corrupt chunk | Fail checksum verification | Falls back to prior point or fails loudly |
| Source replay | Replay from checkpointed offset | Zero loss or duplication outside contract |
| Sink commit timeout | Delay commit responses | Recovery resolves ambiguous commits |
| Deep incremental chain | Restore across many deltas | RTO stays within budget |
| Storage throttling | Cap read throughput | Measure restore under realistic bandwidth |
| Region loss | Fail over to DR region | Replicas, keys, artifacts, and networking work |
| Schema upgrade | Restore old checkpoint on new code | Migration/compatibility succeeds |
| Retention cleanup | Prune expired checkpoints | Referenced chunks remain intact |
| Catch-up load | Boost live input during replay | Recovery still drains backlog |

### 17.2. Measure the right timestamps

Log timestamps for:
- Failure injected.
- Failure detected.
- Recovery initiated.
- Workers ready.
- Snapshot loaded.
- Replay started/completed.
- Live lag back within target.
- Sink commits verified.
- Service declared healthy.

Compute:
- Detection time.
- Restore time.
- Replay time.
- Catch-up time.
- Total RTO.
- Actual replay distance/RPO.
- Bytes read/written and compute/network costs.

### 17.3. Drill by failure domain

Do not stop at killing one process. Test node loss, zone loss, storage throttling, network partitions, credential/KMS outages, and data corruption. Each failure domain takes down different components.

## 18. Common design pitfalls

**Choosing checkpoint intervals without measuring checkpoint duration.** Overlapping checkpoints trigger backlogs or cascading failures.

**Assuming 1-minute checkpoints guarantee a 1-minute RPO.** Checkpoints fail, source logs truncate, or sink commits diverge.

**Retaining too little source log.** Older checkpoints cannot replay once inputs expire past retention.

**Retaining all checkpoints indefinitely.** Storage, request, and metadata costs balloon unchecked.

**Running incremental without compaction.** Long chains tank restore times and complicate GC.

**Deleting chunks by age alone.** Purges objects still referenced by active valid checkpoints.

**Replicating solely within one failure domain.** Leaves systems exposed to zone or region outages.

**Relying on cold archives for hot recovery.** Retrieval latencies shatter RTO targets.

**Over-aggressive compression.** Saves bytes while making decode CPU the restore bottleneck.

**Measuring only process startup time.** Jobs show up while lag and sinks remain broken.

**Uncapped restore parallelism.** Saturates storage, networks, and metadata stores during concurrent boots.

**Skipping KMS and key-rotation tests.** Backups exist yet cannot decrypt when needed.

**Forgetting dedup retention.** Late replays re-apply events once dedup keys expire.

**Marking checkpoints usable before manifest commit.** Recovery picks incomplete snapshots.

**Unowned runbooks.** Procedures look tidy on paper yet fail during real incidents.

## 19. Practice exercise: selecting a recovery profile for a telemetry pipeline

### Context

A telemetry pipeline holds 2 TB of keyed state and ingests an average of 80,000 events/second. Source logs retain 48 hours. Roughly 3% of state mutates every 5 minutes. The sink supports upserts by event ID and output revision. Operations sets two requirements:

- Dashboards must recover within 20 minutes.
- Historical data must be reproducible within 24 hours after a major bug.

### Requirements

Design two recovery profiles:
- **Operational recovery:** optimize RTO for node/worker failures.
- **Disaster/backfill recovery:** optimize reconstructability and long-term storage cost.

### Implementation steps

1. Define RPO/RTO per failure domain.
2. Measure actual full snapshot and delta sizes.
3. Estimate checkpoint intervals from checkpoint duration, replay rate, and RPO.
4. Pick hot recovery-point counts and long-term retention.
5. Evaluate incremental checkpoints given the relatively low mutation rate.
6. Set full baseline/compaction cycles to cap restore chains.
7. Verify source log retention and confirm 48 hours covers recovery/backfill.
8. Select same-zone vs. cross-zone/region replication by risk.
9. Size restore throughput, replay throughput, and live catch-up capacity.
10. Benchmark compression CPU/network trade-offs.
11. Verify sink idempotency and dedup retention.
12. Write runbooks for worker loss, node loss, and region loss.
13. Drill restores from both hot checkpoints and archives.

### Acceptance criteria

- Dashboard RTO is measured from fault injection until lag and sinks return to healthy thresholds.
- Source logs retain enough history for committed replay windows.
- Checkpoints become usable strictly after manifests and all objects commit.
- Incremental chains stay bounded via compaction.
- Replicas span appropriate failure domains.
- Restores execute within realistic storage/network throughput.
- Replays create zero duplicate side effects.
- Recovery decrypts data across KMS/key rotations.
- Hot, warm, cold, and backup footprints fit budget.
- Runbooks are drilled and on-call engineers hold required access.

## 20. Pre-selection recovery checklist

1. **Business targets:** what are RPO/RTO per failure scenario?
2. **State size:** what are current state size, growth rate, and mutation rate?
3. **Checkpoints:** full or incremental; actual duration and success rate?
4. **Replay:** how long do source logs retain data, and what is replay throughput?
5. **Changelogs:** how long must they be retained; how are chains compacted?
6. **Retention:** how many hot/warm/cold recovery points are needed?
7. **Replication:** protecting node, zone, or region; sync or async?
8. **Storage tier:** do retrieval latency, request fees, and egress fit RTO?
9. **Compression:** do byte savings hurt CPU or restore duration?
10. **Parallel restore:** is the bottleneck storage, network, CPU, or key skew?
11. **Catch-up:** does recovery capacity exceed live ingestion rate?
12. **Correctness:** do source offsets, state, timers, and sink commits share one checkpoint boundary?
13. **Idempotency:** do replays and retries prevent duplicate side effects?
14. **Security:** are credentials, encryption keys, and KMS reachable in DR environments?
15. **Operations:** are runbooks, alerts, ownership, and access ready?
16. **Validation:** have restores been tested from target tiers and failure domains?
17. **Cost:** have storage, requests, network, compute, standby, operations, and downtime been totaled?

Recovery time, storage footprint, and operational cost constantly trade off against one another. Frequent checkpoints, nearby replicas, and standbys shrink RTO and replay distance while consuming continuous resources. Incremental snapshots, changelogs, replay, and colder storage tiers cut footprint while leaning harder on metadata, delta chains, source retention, and restore bandwidth. Start from business RPO/RTO, measure actual state mutation and replay rates, and validate via recovery drills. A recovery point only counts if you can read it, rebuild state, replay accurately, commit outputs, and finish within the committed time budget.
