# Preventing Two Runs from Unintentionally Overwriting Each Other

A pipeline can read, normalize, filter, transform, group, join, and aggregate **accurately row by row**, yet still publish a wrong report if **two runs write to the same target**. For example, the daily revenue job for November 28 is running slow; a backfill run with newer data finishes earlier and publishes the accurate report. Minutes later, the old job finishes and overwrites the report table with stale data. Zero exceptions occur; both tasks log "SUCCESS", yet users see numbers **regress**.

In the **Output Publication** chapter of **DATA_PROCESSING**, this lesson designs how to separate **run**, **attempt**, **source data version**, **generated artifact**, and **active published version**. Learners use Java 17 Collections and the Stream API to simulate two runs racing to publish, then analyze proper implementations across databases, object storage, batch, streaming, and distributed systems with checkpoints, retries, fencing, and backpressure.

> **Principle:** generating output and **publishing output to readers** are two distinct operations. Every run can prepare data in its own isolated space; only a commit protocol verifying **target, base version, ownership, and policy order** may change the public version. "Whichever job finishes last" never grants overwrite rights.

## 1. An Unintended Overwrite Bug

A job outputs daily totals to `reports/daily/2026-11-28.json`:

```text
09:00  Run A: reads source snapshot S1
09:02  Run B: backfill/correction, reads snapshot S2
09:10  Run B finishes, publishes total=8,500,000 cents (S2)
09:12  Run A finishes, writes to the same path
09:12  Users read total=8,000,000 cents (S1) -> DATA REGRESSION
```

This is a **race at the publication boundary**, not an arithmetic error. If both write to a fixed file path, outputs can even interleave: headers from B, data from A, or a manifest pointing to files from different snapshots. In databases, two transactions updating separate partitions before marking "DONE" can leave the report **half v1, half v2**.

Expected behavior must be chosen upfront:

- **Disallow two runs replacing the same target:** the later run is rejected if the target already changed.
- **Allow higher-authority runs to replace older ones:** only after verifying coordinator-issued version order, completeness, and source versions.
- **Retain both outputs immutably:** readers resolve one published version via a manifest/active pointer.
- **Allow runs across independent scopes:** e.g., tenant A and B, or non-overlapping dates, provided they do not mutate a shared resource.

No single policy fits every report. What is **mandatory** is expressing the policy through data and commit conditions, rather than hoping the scheduler rarely launches overlapping runs.

## 2. Separating Six Easily Confused Identities

| Identity | Example | Purpose |
|---|---|---|
| **Pipeline/job ID** | `daily-revenue` | Job type and business logic |
| **Run ID** | `run-20261129-021` | One execution of logic over a pinned scope/snapshot |
| **Attempt ID** | `attempt-3` | A retry attempt of the same run/chunk after failure |
| **Publication target** | `(tenant=T1, dataset=daily-revenue, date=2026-11-28)` | Logical resource requested by readers |
| **Artifact/version ID** | `artifact-a91/manifest-sha256:...` | Prepared immutable content |
| **Active publication revision** | `revision=18` | Currently published state of the target |

One run can have **multiple attempts** and create multiple temp files; one target can span **multiple published runs**; one run can also produce multiple targets or output parts. Never use `attemptId` as the unique business key of a published version: retries spawn new attempts and create "new" records for the exact same logical effect.

### Filenames Alone Cannot Identify the Authoritative Version

`reports/daily/current.json` is an **address readers look up**. It does not reveal which version, source, or transform produced it, or whether all partitions were verified. A solid publication record should include:

```text
targetKey          = (tenant, dataset, date)
runId              = run-20261129-021
sourceSnapshotId   = snapshot-S2
referenceSnapshot  = catalog-v17
transformVersion   = transform-v4
artifactId         = artifact-a91
artifactChecksum   = sha256:...
publicationRevision= 18
publicationEpoch   = 42
committedAt        = ...
status             = COMMITTED
```

**Never use `committedAt` as the sole business ordering.** Worker clocks can skew, and an older run can finish/commit later than a newer run. Likewise, UUID or timestamp `runId`s do not prove newer data. You need an **authoritative semantic ordering**: coordinator generation/epoch, comparable source cutoffs, correction versions, or documented precedence policies.

## 3. When Do Two Runs Actually Conflict?

Two runs conflict when they modify the **same effective state**, not solely the same physical filename.

| Run A | Run B | Can Run in Parallel? | Conditions |
|---|---|---|---|
| T1 / Day 28 report | T2 / Day 28 report | Usually yes | Tenants isolated across data, targets, and write permissions |
| Day 28 report | Day 29 report | Possibly | Provided they do not mutate an unprotected shared `latest`/index/cursor |
| Compute v1 snapshot | Backfill v2 snapshot same target | Can **prepare**, compete to **publish** | Only one active pointer at a time |
| Two retries of same run | Same artifact, same target | Tolerates retries | Same run + same canonical content -> idempotent |
| Two runs updating same table partition | Overlapping target range | Conflict | Needs transaction/version guard or isolated staging |
| Two runs updating different partitions | Shared table/manifest | Depends | Parts may isolate, yet shared manifest needs synchronization |
| One run overwrites whole dataset | Another appends by day | Potential conflict | Rewrite may wipe the other run's appends |
| Streaming window UPSERT | Batch backfill same window | Conflict | Output ownership/version/correction policy must be clear |

**Publication key granularity** must match the unit readers perceive as a whole. If readers load an **entire month** via one manifest, two runs updating different days yet **both overwriting the monthly manifest** can erase each other's entries. Hence "independent part files" does not imply "independent publication metadata".

### Checking Overlapping Write Scopes

Consider two jobs:

```text
A: overwrite dataset=T1.dailyRevenue, dates=[2026-11-01, 2026-11-30]
B: overwrite dataset=T1.dailyRevenue, dates=[2026-11-28, 2026-11-28]
```

Their scopes overlap. If locks/commits key solely on `jobId`, A and B can still trample each other. You may need to lock/check metadata **per target partition or dataset manifest** and define multi-partition update rules. This mirrors write-set conflicts in transactions and optimistic concurrency in table formats.

## 4. Four Invariants of Output Publication

A sound design upholds at least four invariants:

1. **Preparation isolation:** run A never writes into run B's parts/staging; verified artifacts are immutable.
2. **Atomic visibility:** readers see one **complete version**, never half of A and half of B when the target demands consistency.
3. **Conditional publication:** a run switches the active version only if the **base revision still matches expectations** and order/ownership policies hold.
4. **Idempotent retries:** re-submitting publish for the same run and artifact/payload **creates no extra effective publication**; same ID with different content raises a conflict.

When auditing is required, add:

5. **History is never silently erased:** retain publication records, artifact IDs, checksums, and supersede/rollback reasons per policy.
6. **Recoverable:** after an ambiguous-commit timeout, query the registry/active pointer to tell whether the run published, was superseded, or never committed.
7. **Fencing stale writers:** workers that lost ownership—or runs with generation lower than active—cannot overwrite the active version.

Do not assume "we used a transaction" suffices if the transaction guards **one row** while the job mutates external files/objects. Nor assume "we held a distributed lock" suffices if an old worker still has in-flight sink requests after its lease expires.

## 5. Two-Phase Design: Prepare Immutably, Then Commit the Pointer

An approach applicable across many sink types:

```text
                        RUN A                    RUN B
                           |                        |
                 build/stage A              build/stage B
                           |                        |
                 checksum/count A           checksum/count B
                           |                        |
                 manifest A (ready)         manifest B (ready)
                           |                        |
                           +------ CONFLICT? -------+
                                       |
                                 CAS active pointer
                                       |
                           +-----------+-----------+
                           |                       |
                      one COMMITTED          other CONFLICT
                           |                       |
                    readers see one          artifact remains
                    complete version         to reconcile/retry
```

**Phase 1 — Prepare:** each run writes into its own immutable prefix/namespace, e.g.:

```text
staging/daily-revenue/T1/2026-11-28/run-A/attempt-1/part-000
staging/daily-revenue/T1/2026-11-28/run-A/attempt-1/part-001
staging/daily-revenue/T1/2026-11-28/run-B/attempt-1/part-000
...
```

Once all mandatory parts are durably written, the run verifies **row counts, checksums, schema, source snapshot, reference version, rejected branches, and manifest**. Status is `PREPARED` / **unpublished**. Readers **must not** scan `staging/` for data.

**Phase 2 — Commit:** coordinator checks `targetKey`, `expectedBaseRevision`, authority/generation, and prepared content, then **atomically** swaps the active version or returns `CONFLICT`. Readers fetch the **active manifest** and read only its parts—never mixing parts from A and B.

### Do Not Confuse This Prepare/Commit with General 2PC Transactions

Two-phase here means the **manifest/pointer snapshot publication pattern**; it is not automatically equivalent to distributed two-phase commit across arbitrary databases/brokers. Atomicity stems from **one metadata/active-pointer boundary with conditional updates**, paired with all parts completing **before** the pointer moves. If the metadata store lacks atomic conditional writes, this pattern alone does not provide that guarantee.

### Why Must Artifacts Be Immutable?

If after publishing, a run can still mutate `artifact-A/part-001`, the active pointer stays unchanged while readers observe shifting contents. Ensure published parts are **never modified**; corrections require building a **new** artifact/manifest and committing a new revision. Even if an object store uses object versioning on the same physical key, reader contracts must pin an **exact version ID**, never fetching arbitrary "latest content".

## 6. Compare-and-Swap: Preventing "Last Finisher Overwrites"

A target stores:

```text
target=(T1,dailyRevenue,2026-11-28)
activeRevision=17
activeArtifact=artifact-S1
activeGeneration=40
```

Runs A and B both read `activeRevision=17` and build their own artifacts. At publish time, both request:

```text
publish(
    target,
    expectedRevision=17,
    newArtifact,
    runGeneration
)
```

**Compare-and-swap (CAS)** on active metadata ensures only one run transitions `17 -> 18`; the other sees the revision changed and **must not blindly retry with `expectedRevision=18`** without re-evaluating publish eligibility. The guard `generation > activeGeneration` blocks an older run finishing after a newer one.

### What CAS Protects vs. What It Does Not

- CAS prevents **lost metadata updates** when two runs target the same revision.
- CAS does not check whether the **artifact has all parts, valid checksums, or valid data contracts**.
- CAS does not prove a newer run has **better business data**. Generations must be issued by a trusted coordinator per **policy**; if source snapshot S2 is incomplete, a high generation never justifies publishing it.
- CAS on **one active pointer** does not wrap an external API or unrelated pointers inside a shared transaction.
- CAS failure is not automatically a "job crash"; a run can compute cleanly yet encounter `PUBLICATION_CONFLICT` and require separate tracking.

### Outcomes to Distinguish

| Publish Result | Meaning | Action |
|---|---|---|
| `PUBLISHED` | This run's artifact just became active | Save receipt and monitor reader visibility |
| `ALREADY_PUBLISHED` | Same run/content already has a commit record | Return existing receipt; do not commit twice |
| `ALREADY_PUBLISHED_BUT_SUPERSEDED` | Run published previously, yet target now holds another version | Do not reclaim active; return history |
| `CONFLICT_BASE_REVISION` | Target changed since this run's base read | Stop publish, refresh, evaluate policy |
| `CONFLICT_STALE_GENERATION` | Run lacks authority/order to replace current | Do not overwrite; mark superseded |
| `CONFLICT_SAME_RUN_DIFFERENT_CONTENT` | Same run ID with differing artifact | Quarantine/investigate; never pick last writer |
| `UNKNOWN_COMMIT` | Caller timed out sending commit | Query registry/receipt by run ID and reconcile |

Never collapse all cases into `boolean success`: "computed fine yet lost publish race" must be tracked differently from "write failed" or "committed yet ACK lost".

## 7. Java 17: Simulating Two Runs Racing to Publish

This single-file example compiles as `PublicationRaceDemo.java` on Java 17. It simulates a metadata store tracking:

- `staged`: prepared artifacts by `(target,runId)`; same ID with differing content fails.
- `active`: current public version per target.
- `history`: one publication receipt per committed `(target,runId)`.
- `publish`: executes atomically in **one JVM** via `synchronized`, checking `expectedRevision` and `generation` before swapping active.

This model is **non-durable and non-distributed**. It illustrates the rules, not DB transactions or object-store conditional writes.

### 7.1. Keys, Artifacts, and Commit Outcomes

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class PublicationRaceDemo {
    record Target(String tenantId, String dataset, String period) {
        Target {
            if (tenantId == null || tenantId.isBlank()
                    || dataset == null || dataset.isBlank()
                    || period == null || period.isBlank()) {
                throw new IllegalArgumentException("Invalid target");
            }
        }
    }

    record RunKey(Target target, String runId) {}

    record Artifact(
        Target target,
        String runId,
        String artifactId,
        String checksum,
        String sourceSnapshot,
        String transformVersion,
        long generation
    ) {
        Artifact {
            Objects.requireNonNull(target, "target");
            if (runId == null || runId.isBlank()
                    || artifactId == null || artifactId.isBlank()
                    || checksum == null || checksum.isBlank()
                    || sourceSnapshot == null || sourceSnapshot.isBlank()
                    || transformVersion == null
                    || transformVersion.isBlank()
                    || generation <= 0) {
                throw new IllegalArgumentException("Invalid artifact");
            }
        }

        RunKey runKey() {
            return new RunKey(target, runId);
        }
    }

    record Published(long revision, long generation, Artifact artifact) {}

    enum Status {
        PUBLISHED,
        ALREADY_PUBLISHED,
        ALREADY_PUBLISHED_BUT_SUPERSEDED,
        CONFLICT_BASE_REVISION,
        CONFLICT_STALE_GENERATION
    }

    record Decision(
        Status status,
        Published record,
        boolean currentlyActive
    ) {}

    static final class PublicationStore {
        private final Map<RunKey, Artifact> staged = new HashMap<>();
        private final Map<Target, Published> active = new HashMap<>();
        private final Map<RunKey, Published> history = new HashMap<>();

        synchronized void stage(Artifact artifact) {
            Objects.requireNonNull(artifact, "artifact");
            Artifact previous =
                staged.putIfAbsent(artifact.runKey(), artifact);
            if (previous != null && !previous.equals(artifact)) {
                throw new IllegalStateException(
                    "SAME_RUN_DIFFERENT_ARTIFACT"
                );
            }
        }

        synchronized Published active(Target target) {
            return active.get(target);
        }

        synchronized int publicationCount() {
            return history.size();
        }

        synchronized Decision publish(
                Artifact artifact, long expectedRevision) {
            Objects.requireNonNull(artifact, "artifact");
            if (expectedRevision < 0) {
                throw new IllegalArgumentException("Invalid revision");
            }

            // Must have a prepared artifact matching canonical content.
            if (!artifact.equals(staged.get(artifact.runKey()))) {
                throw new IllegalStateException("NOT_PREPARED_OR_CONFLICT");
            }

            Published current = active.get(artifact.target());
            Published oldCommit = history.get(artifact.runKey());

            // Detect retries BEFORE checking base revision.
            if (oldCommit != null) {
                if (!oldCommit.artifact().equals(artifact)) {
                    throw new IllegalStateException(
                        "COMMITTED_CONTENT_CONFLICT"
                    );
                }
                boolean stillActive = oldCommit.equals(current);
                return new Decision(
                    stillActive
                        ? Status.ALREADY_PUBLISHED
                        : Status.ALREADY_PUBLISHED_BUT_SUPERSEDED,
                    oldCommit, stillActive
                );
            }

            long revision = current == null ? 0L : current.revision();
            long generation = current == null ? 0L : current.generation();

            if (revision != expectedRevision) {
                return new Decision(
                    Status.CONFLICT_BASE_REVISION, current, false
                );
            }
            if (artifact.generation() <= generation) {
                return new Decision(
                    Status.CONFLICT_STALE_GENERATION, current, false
                );
            }

            Published next = new Published(
                Math.addExact(revision, 1L),
                artifact.generation(),
                artifact
            );
            // Same critical section: update history and active together.
            history.put(artifact.runKey(), next);
            active.put(artifact.target(), next);
            return new Decision(Status.PUBLISHED, next, true);
        }
    }

    public static void main(String[] args) throws Exception {
        Target target = new Target(
            "T1", "daily-revenue", "2026-11-28"
        );
        PublicationStore store = new PublicationStore();

        // Both runs read active revision 0.
        Artifact older = new Artifact(
            target, "run-A", "artifact-A", "sha-A",
            "snapshot-S1", "transform-v4", 1
        );
        Artifact newer = new Artifact(
            target, "run-B", "artifact-B", "sha-B",
            "snapshot-S2", "transform-v4", 2
        );
        store.stage(older);
        store.stage(newer);

        ExecutorService workers = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        Decision da;
        Decision db;
        try {
            Future<Decision> fa = workers.submit(() -> {
                start.await();
                return store.publish(older, 0L);
            });
            Future<Decision> fb = workers.submit(() -> {
                start.await();
                return store.publish(newer, 0L);
            });
            start.countDown();
            da = fa.get();
            db = fb.get();
        } finally {
            start.countDown();
            workers.shutdown();
        }

        int wins = (da.status() == Status.PUBLISHED ? 1 : 0)
                 + (db.status() == Status.PUBLISHED ? 1 : 0);
        if (wins != 1
                || store.active(target).revision() != 1L
                || store.publicationCount() != 1) {
            throw new AssertionError("Lost CAS race protection");
        }

        Artifact winner =
            da.status() == Status.PUBLISHED ? older : newer;
        if (store.publish(winner, 0L).status()
                != Status.ALREADY_PUBLISHED) {
            throw new AssertionError("Same run replay was not idempotent");
        }

        // Run with generation 3 is allowed to replace target after reading base revision 1.
        Artifact approvedSuccessor = new Artifact(
            target, "run-C", "artifact-C", "sha-C",
            "snapshot-S3", "transform-v4", 3
        );
        store.stage(approvedSuccessor);
        if (store.publish(approvedSuccessor, 1L).status()
                != Status.PUBLISHED
                || store.active(target).revision() != 2L) {
            throw new AssertionError("Explicit successor failed");
        }

        // Retry of earlier run returns receipt, DOES NOT reclaim active.
        if (store.publish(winner, 0L).status()
                != Status.ALREADY_PUBLISHED_BUT_SUPERSEDED
                || store.active(target).revision() != 2L) {
            throw new AssertionError("Old run overwrote a successor");
        }

        // Same run ID with different checksum/content: staging rejected.
        Artifact changed = new Artifact(
            target, winner.runId(), "altered-artifact", "DIFFERENT",
            winner.sourceSnapshot(), "transform-v4",
            winner.generation()
        );
        boolean conflictDetected = false;
        try {
            store.stage(changed);
        } catch (IllegalStateException expected) {
            conflictDetected = true;
        }
        if (!conflictDetected) {
            throw new AssertionError("Same-run conflict was hidden");
        }
        System.out.println("Publication race and retry policies hold.");
    }
}
```

### 7.2. Analyzing What the Example Proves

Tasks `fa` and `fb` release together behind a latch, both passing `expectedRevision=0`. Because `publish` serializes in one critical section, **one** publishes revision 1 while the other receives `CONFLICT_BASE_REVISION`. If run A wins first, **generation-2 run B still conflicts** and must re-evaluate. This lesson **does not** claim the highest generation automatically wins every race; that requires a separate policy enforced by coordinator preemption or verified rebasing.

Run C succeeds only because in the **simulation** we explicitly gave it generation 3 and base revision 1. In production, successor authority comes from a verified scheduler/policy, never letting workers self-assign high generation numbers to force publication.

Retrying the same run after commit creates no new revision. Once run C updates active, retrying the prior run returns its **old publication receipt** without reclaiming the target. Separating `ALREADY_PUBLISHED` from `ALREADY_PUBLISHED_BUT_SUPERSEDED` keeps callers from wrongly reporting "my run is currently active" when it was only historically active.

### 7.3. Limitations of the Java Sample

1. `synchronized`/`HashMap` guards threads **inside one JVM**, insufficient across machines.
2. All three maps are volatile; process crashes lose registry/active state and can allow duplicate publications.
3. No real network, manifests, or checksum verification; `stage` assumes artifacts are already verified.
4. `generation` is caller-supplied; production must **issue, store, and validate authority** via a trusted coordinator.
5. `SourceSnapshot S2/S3` are mere strings; code does not verify S3 completeness or compatibility with S2.
6. Each run targets one target; multi-target commits need dedicated transaction/manifest group boundaries.
7. No lease-expiry revocation or pending-commit fencing; distributed systems need **fencing** at the write store.
8. No cleanup/version retention or authorization. Deleting published artifacts while readers pin them breaks reports.

**Sample takeaway:** you do not need to know which task finishes faster to protect the target from accidental overwrites; you need an **atomic conditional commit** and a registry separating retries from competing runs.

## 8. Database Transactions: Implementing Real CAS

In a database with transactions and row locking, store metadata:

```sql
-- PostgreSQL example, not generic SQL across all engines.
CREATE TABLE publication_targets (
    target_key            TEXT PRIMARY KEY,
    active_revision       BIGINT NOT NULL DEFAULT 0,
    active_generation     BIGINT NOT NULL DEFAULT 0,
    active_artifact_id    TEXT,
    active_run_id         TEXT,
    CHECK (active_revision >= 0),
    CHECK (active_generation >= 0)
);

CREATE TABLE publication_history (
    target_key         TEXT NOT NULL,
    run_id             TEXT NOT NULL,
    committed_revision BIGINT NOT NULL,
    generation         BIGINT NOT NULL,
    artifact_id        TEXT NOT NULL,
    checksum           TEXT NOT NULL,
    source_snapshot    TEXT NOT NULL,
    transform_version  TEXT NOT NULL,
    committed_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (target_key, run_id),
    UNIQUE (target_key, committed_revision)
);

CREATE TABLE prepared_artifacts (
    target_key         TEXT NOT NULL,
    run_id             TEXT NOT NULL,
    artifact_id        TEXT NOT NULL,
    checksum           TEXT NOT NULL,
    source_snapshot    TEXT NOT NULL,
    transform_version  TEXT NOT NULL,
    ready              BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (target_key, run_id)
);
```

**Initialize the target row** safely in a transaction before publishing, e.g.:

```sql
INSERT INTO publication_targets(target_key)
VALUES (:target_key)
ON CONFLICT (target_key) DO NOTHING;
```

If two jobs initialize together, the primary key arbitrates. **Never** create duplicate "empty target" rows because the same logical target has two string formats; normalize `target_key`, namespaces/tenants, and access permissions.

### Single-Transaction Publish Protocol

A straightforward implementation:

1. `BEGIN`. Lock the target row with `SELECT ... FOR UPDATE`.
2. Query `publication_history` by `(targetKey,runId)`. If already committed, verify artifact ID/checksum/source/transform and return the **historical receipt** idempotently without updating active.
3. Verify `prepared_artifacts.ready=TRUE`, artifact ID, checksum, and all required validations; **never** trust a ready flag if external artifacts are still incomplete.
4. Compare `active_revision` to `expectedRevision` and `active_generation` to coordinator-issued authority. On mismatch, **rollback/return conflict**.
5. Update the active pointer and insert into `publication_history` **in the same transaction**. Verify affected row count, commit, and return the receipt.
6. If `COMMIT` times out with an uncertain outcome, re-query `publication_history(target,runId)` and the active pointer. **Never mint a new run ID when retrying the same publish**.

Example `UPDATE` checking both revision and generation:

```sql
UPDATE publication_targets
SET active_revision    = active_revision + 1,
    active_generation  = :new_generation,
    active_artifact_id = :new_artifact_id,
    active_run_id      = :new_run_id
WHERE target_key = :target_key
  AND active_revision = :expected_revision
  AND active_generation < :new_generation
RETURNING active_revision;
```

**Commit only if strictly one row updated** and the matching `publication_history` entry inserted in the same transaction. Otherwise return conflict—never follow up with an unconditional `UPDATE`.

### CAS Needs an Idempotent Registry

A bare `UPDATE ... WHERE active_revision=:expected` cannot handle post-commit retries: a retry carrying the old revision sees 0 rows affected and cannot tell whether **it won previously**. The `publication_history` registry resolves this:

```text
same target + same run + same artifact:
    receipt exists -> ALREADY_PUBLISHED, do not update active

same target + same run + different artifact:
    CONFLICT, never apply last-write-wins

different run, target revision already changed:
    CONFLICT_BASE_REVISION
```

Transactions guarantee updates to the **active target row and publication history** are atomic within that database. External artifacts still require **immutable storage/manifests**, and source offsets or broker checkpoints **do not join the transaction** if stored elsewhere.

### Isolation and Concurrency Notes

`SELECT FOR UPDATE` serializes publishers targeting the same row in PostgreSQL. If using optimistic `UPDATE WHERE revision` without pre-locking, the backend must still enforce the update condition **atomically**—avoid `SELECT revision` followed by an unconditional `UPDATE`. Under strict isolation, deadlocks/serialization failures can happen; retry the **entire transaction** with the same run ID and content, never half of a broken transaction.

A target may contain multiple output parts/partitions. Confirm the **manifest representing the whole target** is verified before updating active; never update file by file pretending metadata transactions protect unverified files.

## 9. Object Storage: Immutable Parts + Manifest + Conditional Pointer

When exporting reports to CSV, Parquet, or JSON on object storage, separate **data creation area**, **complete versions**, and **reader lookup address**:

```text
objects/
  datasets/revenue/T1/2026-11-28/
    runs/run-A/
      parts/part-000.parquet
      parts/part-001.parquet
      manifest.json
    runs/run-B/
      parts/part-000.parquet
      parts/part-001.parquet
      manifest.json
    active.json   <--- conditional version pointer
```

A manifest can describe:

```json
{
  "target": "T1/daily-revenue/2026-11-28",
  "runId": "run-B",
  "sourceSnapshotId": "S2",
  "referenceSnapshotId": "catalog-v17",
  "transformVersion": "transform-v4",
  "schemaVersion": 3,
  "partCount": 2,
  "rowCount": 125000,
  "totalCents": 8500000,
  "parts": [
    {"object": "runs/run-B/parts/part-000.parquet", "checksum": "sha256:part0"},
    {"object": "runs/run-B/parts/part-001.parquet", "checksum": "sha256:part1"}
  ]
}
```

Checksums in this example are **structural illustrations**, not real SHA-256 hashes. Implementations must compute real checksums of proper length/algorithm, and may include row counts, schema fingerprints, source partition ranges, rejected counts, and aggregate checks to catch missing or corrupted parts.

### Which Version Must Readers Read?

Readers:

1. Read the active pointer or committed metadata revision **once**.
2. Pin that revision's `manifestId/objectVersionId`.
3. Read **strictly the part list** inside that pinned manifest; check checksums/schemas as needed.
4. Never switch to a newer `active` **mid-read**, stitching parts from two versions.

During long queries, active may advance. Because artifacts are **immutable**, the query still completes cleanly on its pinned version. Enforce proper retention/reference counting/TTL so **old parts are not deleted while readers use them**.

### Atomic Rename Is Not a Universal API

On filesystems with guaranteed atomic rename, you can write a temp file and rename to publish **one file**. However:

- Object-storage renames **are not necessarily atomic renames**; some stores emulate rename via copy/delete.
- Single-file rename does not make publishing **hundreds of parts** atomic.
- Java's `Files.move(..., ATOMIC_MOVE)` works only where provider/filesystem support it, and still carries durability, cleanup, and race caveats.
- Using fixed filenames with unconditional **overwrites** lets run A overwrite B even if each individual file swap is atomic.

With multiple files, use **immutable manifests + a single metadata commit point** obeyed by all readers.

### Conditional Writes and ETags/Versions

Many object stores offer **conditional puts** like `If-Match`/ETag or version preconditions; exact semantics **depend on provider, API, and configuration**. If the store guarantees atomic conditions on one object, you can update `active.json` conditioned on the version you read. Otherwise, keep the active pointer in a transactional database/coordinator rather than rolling your own:

```text
GET active.json -> revision 17
PUT active.json -> revision 18   // blind overwrite: WRONG
```

Two clients both reading 17 can both PUT 18. A valid conditional PUT enforces **expected object generation/ETag** inside the storage backend itself—never `GET` followed by an unconditional client-side `PUT`. When `active.json` does not yet exist, `If-None-Match` or insert-if-absent must also behave accurately.

### Written Versioned Objects Must Never Mutate

Never use `runs/run-A/parts/part-000` where attempt 2 could **overwrite different content** after a manifest pinned it. Use attempt-scoped immutable paths and pick **one** attempt as the committed artifact, or use content-addressed objects with verified checksums. Enforce `same artifact key -> same content`, failing on conflict.

## 10. Overwriting Whole Datasets vs. Updating One Partition

A run writes 100 parts, yet the report spans multiple targets:

```text
dataset=monthly-revenue
  tenant=T1
  month=2026-11
    day=01
    day=02
    ...
    day=30
```

Two common designs:

**A. One monthly-level manifest:** all days belong to **one monthly snapshot**. A run updating day 28 builds a new monthly manifest carrying over the other days' parts (or rebuilding them), then CASes the **monthly pointer**. If another run just added day 29, never publish day 28's manifest on the **stale base** and accidentally wipe day 29.

**B. Day-level manifests:** each day has its own active pointer. Different days update independently, yet queries needing a **consistent monthly snapshot** need a version-vector snapshot or shared root metadata. Reading "current per day" at separate timestamps yields hybrid datasets.

### Never Wildcard-DELETE Before Committing

Dangerous pattern:

```text
Run A: DELETE reports/daily/2026-11-28/*
Run B: WRITE reports/daily/2026-11-28/part-000
Run A: WRITE reports/daily/2026-11-28/part-000
Run B: COMMIT -> reader sees A's part
```

Deleting a shared prefix to "clean up before running" can erase another run's output or data actively read by readers. Write into **run-scoped staging**; delete only **unreferenced** artifacts after checking the manifest registry, retention, and cleanup ownership.

### Incremental Writes and Replacement Writes Have Different Write-Sets

- **Append-only datasets:** independent runs can add different events, yet duplicates need identity/idempotency. Two runs appending the same chunk must not create two copies.
- **Partition replace:** needs CAS/versioning on the target partition or table snapshot so old runs do not replace newer ones.
- **Merge/UPSERT:** needs entity/output keys and version guards; one transaction can span partitions and requires a consistency boundary.
- **Table overwrite:** needs a whole-table snapshot transaction/pointer—never treat individual part/row updates as a whole-table commit.

Define the **write set** and **atomic visibility unit** before allowing jobs to run concurrently.

## 11. Two Runs Computing Over Different Source Snapshots

**A run with a newer start time does not necessarily hold a "better" snapshot.** For example:

```text
Run A: snapshot S1, source watermark 10:00, generation 18
Run B: snapshot S2, source watermark 10:15, generation 19
Run C: historical backfill S0 with business correction, generation 20
```

If dataset policy is **latest ingest snapshot**, B may replace A, whereas C with an older source cutoff must not overwrite active unless under an explicit **correction** mode. If policy is **corrected historical truth**, C can earn authority to publish a new historical revision, subject to coordinator approval and clear provenance.

### Establishing a Semantic Publication Order

Candidate signals:

- Monotonically increasing `coordinatorGeneration` per publication target.
- `sourceSnapshotId` and verifiable **source cutoff/offset vectors**.
- `referenceSnapshotId`, `transformVersion`, and schema version.
- `correctionRevision`/backfill approval from an audited workflow.
- `ownerEpoch` to fence stale workers within one execution.

**Never derive generations from `Instant.now()`.** A coordinator can issue generations in desired order, yet still verify source versions, data policy, and output quality before publishing. When two source snapshots are incomparable linearly (multi-partition offset vectors), define what "newer" means explicitly instead of comparing arbitrary numbers.

### When Can You Auto-Rebase?

Run B fails CAS because run A committed. Never blindly bump `expectedRevision` from 17 to 18 and resend. **Rebasing** is safe only if:

1. You read the latest state and verify **run B holds authority to supersede** per policy.
2. Artifact B is complete against valid **source snapshot/transform/reference versions**, not stale under business constraints.
3. If B modifies only a subset, **merge/rebuild** on the new manifest without erasing A's kept outputs.
4. All side effects tied to the artifact/commit are idempotent.
5. The coordinator issues an auditable new expected revision/generation.

Otherwise, **mark `SUPERSEDED` or `PUBLICATION_CONFLICT`**, keeping the artifact for investigation or retention-based cleanup.

## 12. Batch: Overlapping Scheduler Runs and Backfills

Batch pipelines face two overlap types:

- **Schedule overlap:** 09:00 run is not done when 09:15 starts for the same day.
- **Historical overlap:** Nov 28 backfill runs just as the daily job prepares to update the same table/manifest.

A robust workflow:

```text
1. Coordinator creates runId + target scope + source snapshot + generation.
2. Workers process chunks in staging under runId/attemptId.
3. Each chunk records partId, input range, checksum, output count.
4. Only when all mandatory chunks/quarantine branches confirm,
   write an immutable READY manifest.
5. Publication coordinator reads target's current revision,
   checks generation/cutoff/quality, executes CAS.
6. Write publication receipt; only after safe commit mark
   RUN_PUBLISHED (RUN_COMPUTED means only computation finished).
```

### Chunks Completing Out of Order

```text
chunk [0,100)     COMMITTED
chunk [100,200)   RUNNING
chunk [200,300)   COMMITTED
chunk [300,400)   COMMITTED
```

Never let the run manifest mark `complete=true` while chunk `[100,200)` is missing. For sequential progress, the **contiguous confirmed frontier** is only 100, not 400. If ranges are independent, persist a durable **set of confirmed ranges**, then let the manifest verify every required range is present without gaps or double-counting—never use `maxCompletedOffset` to ignore holes.

### Two Attempts for One Chunk

With speculative execution, workers A and B can compute the same chunk. Each writes to an **attempt-scoped path**. The commit protocol chooses **one valid result per `(runId,chunkId,transformVersion)`**, checking inputs/source snapshot/checksums; if two attempts produce differing outputs, flag nondeterminism/conflict. Never append both parts as if they were two chunks.

### Publishing "One Table" Across Multiple Files/Partitions

Readers may need to see all parts of snapshot v23 **together**. A run/dataset manifest and active pointer establish the logical publication boundary; individual workers finishing file writes do not. With databases, use versioned staging tables, flip `active_run_id` in a metadata transaction, and have views/queries filter on the active version—checking isolation and staging retention.

## 13. Streaming: Contention Between Online Jobs and Backfills

Streaming can continuously emit **keyed/windowed result versions** while batch backfills historical corrections. Both jobs may target the same table:

```text
online streaming:
  window=(T1,BOOK,10:00,10:05), outputVersion=102
  total=8000

backfill:
  same window, reading older snapshot, outputVersion=4
  total=7500

If sink picks "last write wins" by arrival:
  backfill arrives last -> total=7500 (WRONG per active policy)
```

### Versioned UPSERT by Target Key

For a per-window materialized view:

```text
resultKey = (tenant,group,windowStart,windowEnd)
incoming:
  sourceRevision
  outputVersion
  writerEpoch
  runId
  payload

if writer lacks authority / version is stale:
  reject STALE
else if same version + same payload:
  idempotent replay
else if same version + different payload:
  conflict
else:
  replace current atomically per contract
```

**Do not use `runGeneration` alone in place of `outputVersion`.** One online run can emit multiple UPDATEs for the same window as late events arrive; a batch correction may need to spawn a **new result lineage** per policy. Define multi-dimensional ordering or a **single write authority** per output key during handoff.

### Two Safer Operational Patterns

**Pattern A — Blue/green materialization:**

```text
online view v1 ----- active
backfill builds view v2 in separate namespace
validate v2 on matching snapshot/cutoff
freeze/coordinate handoff of new updates
CAS active pointer -> v2
resume online updates into v2 from compatible checkpoint
```

If the backfill snapshot cut off at T, online kept ingesting events after T while v2 built. For v2 to be current, you must **replay deltas/changelogs from T** or enforce a handoff barrier so updates after T are never dropped. Flipping pointers without catching up regresses data even when CAS succeeds.

**Pattern B — Versioned conditional writes per key:**

Two writers can share one table if the sink **atomically** checks source revision, writer ownership, and correction version on each result key. Stale writes fail, though you still need policies for updates emitted across different writers and state/timer handoffs.

### Watermarks Do Not Replace Generations or Fencing

Watermarks reflect **event-time** progress for triggering/evicting windows, not publication authority. A run with a higher watermark may still hold a bad reference snapshot or data gap; a historical correction with old event times may legitimately publish a new version via its own mechanism. Combine **provenance, source offsets/cutoffs, event-time policies, and publication authority**.

### CDC DELETEs vs. Stale Version Overwrites

If an entity received DELETE revision 7, a stale UPSERT revision 6 from an old run must not resurrect it. Retain tombstones/version fences rather than wiping all metadata on delete. For non-commutative deltas/patches, CASing only the final value does not prove intermediate revisions applied completely; use versioned state restoration/replays.

## 14. Distributed Systems: Leases Do Not Replace Fencing

When the coordinator assigns a partition/run to worker A, A may pause extensively due to GC, network, or process hangs. The lease expires and is reassigned to B:

```text
epoch 7: worker A holds publish rights for target T
         A sends write request, response pending

A's lease expires
epoch 8: worker B takes over, builds new artifact
         B publishes revision 21

worker A wakes up and retries request from epoch 7
         -> if sink skips epoch check, A can overwrite B.
```

A coordinator distributed lock saying "only B currently holds the lease" **does not stop A**. Worker A may have dispatched its request before expiry; it arrives at the sink after B. A **fencing token** is an increasing epoch checked **at the authoritative write store**:

```text
conditionalPublish(target, artifact, expectedRevision,
                   ownerEpoch, coordinatorGeneration)

Sink:
  reject if ownerEpoch is no longer valid for target
  reject if base revision mismatches
  reject if generation lacks authority/order
  commit only across atomic metadata boundary
```

**Epoch differs from publication revision.** Epoch is an owner's execution authority; revision is the sequence of published versions of the target. One epoch may publish multiple versions or none; track both independently.

### Fixing "Check Lock First, Write Later"

Broken pattern:

```text
if coordinator.currentOwner(target) == me:
    overwrite(target, artifact)   // unconditional at sink
```

Ownership can change between those two calls. Enforce **atomic compare-and-write** at the sink or a sink-enforced gateway, never an external pre-check. For third-party APIs lacking fencing/conditional updates, serialize mutations through a durable single owner/gateway using idempotency keys, or explicitly state the guarantee limits.

### Rescaling: Mapping Changes While Targets Stay Fixed

Scaling from 4 to 8 workers:

- Keyed/window state changes owners, yet the **publication target** remains the logical dataset/tenant/partition.
- Restores must carry source offsets, window timers, output versions, pending writes, and manifest references as needed.
- A fresh worker **must never default `activeRevision=0`** just because its local state starts empty.
- Checkpoints/leases and active pointers are separate mechanisms; coordinate them so workers do not emit superseded outputs or drop uncommitted inputs.
- When hashing, keep partition keys/versions compatible; altering normalized keys makes two workers think they own different keys for the same business target.

## 15. Publishing Multiple Tables or Multiple Sinks in One Run

A run can produce three deliverables:

```text
Run R:
  revenue_by_day
  revenue_by_product
  anomaly_report
```

If published sequentially:

```text
1. revenue_by_day v18     COMMITTED
2. revenue_by_product v18 COMMITTED
3. anomaly_report v18     FAILED
```

Readers observe **part of v18**, whereas business needs all three reports aligned to one snapshot. Per-target CAS **does not create atomic group publication**.

### Root Manifest for a Unified Result Set

Build the **entire set of immutable artifacts**, then publish **one root manifest**:

```json
{
  "publicationSet": "monthly-finance/T1/2026-11",
  "runId": "run-R",
  "revision": 18,
  "sourceSnapshot": "S5",
  "datasets": {
    "revenue_by_day": "manifest-day-v18",
    "revenue_by_product": "manifest-product-v18",
    "anomaly_report": "manifest-anomaly-v18"
  }
}
```

Readers pin **one root revision** and follow its child manifests. CAS the root pointer only after all three artifacts verify ready. Compliant readers then never mix half v17 and half v18. If target APIs force separate publications, a JSON manifest alone cannot achieve atomic visibility unless **readers actually go through the root manifest** and parts are not exposed sideways.

### Writing to DBs, Brokers, and Object Storage

PostgreSQL transactions do not automatically roll back messages sent to brokers or object stores. You may need:

- **Transactional outbox** in the DB storing post-commit emission intents.
- **Idempotent consumers/inboxes** so duplicate deliveries produce one effect.
- **Publication ledger** recording per-sink/target status, receipts, and dependencies.
- **Sagas/compensation** for already-committed actions that cannot roll back together.
- **Root manifest/active pointer** for dataset groups readers must view together.

Never write `status=RUN_PUBLISHED` after only the **first sink** succeeds when the contract requires all targets. Use `COMPUTED`, `PREPARED`, `PARTIALLY_PUBLISHED`, `RECONCILE_REQUIRED`, and `PUBLISHED` with evidence and recovery steps for each.

## 16. Commit Happened Yet ACK Was Lost: How to Recover

Suppose run B sent a CAS request `revision 17 -> 18`, the backend committed, and the client timed out. The client sees only **UNKNOWN_COMMIT**.

```text
Run B:
  PUT/UPDATE expectedRev=17
  |            \
  |             backend COMMIT revision=18
  |
  +--- connection timeout before ACK
       caller cannot tell success from failure
```

**Never** spin up `run-C` and publish a fresh copy just because B timed out. Recovery algorithm:

1. Query `publication_history(target,runB)` or equivalent commit marker.
2. If a record exists with the **same artifact/checksum/source/transform**, B already published; return the existing receipt.
3. If a record exists with the same run ID yet different content, raise `SAME_RUN_DIFFERENT_CONTENT`.
4. If no record exists, read active revision/generation and check prepared status.
5. If active is still at the old base and the run keeps authority, retry CAS with the **same run ID and same artifact**.
6. If active changed due to another run, classify `CONFLICT/SUPERSEDED`; **never bump `expectedRevision` and overwrite**.
7. If the backend returns inconsistent responses or markers cannot be queried, hold `RECONCILE_REQUIRED` rather than claiming publish success.

### Retrying After Active Was Already Replaced

Run B may have truly published revision 18, then run C published 19; when B retries after a lost ACK, active is now C. Looking only at the active pointer tricks B into thinking it never published. **Publication history** returns `ALREADY_PUBLISHED_BUT_SUPERSEDED`. Never use B's past publish as justification to put B's artifact back as active.

### Idempotency Keys and Retention

A key like `(targetKey,runId)` must stay stable across retries. Registries/receipts must be kept long enough to cover:

- Scheduler runtimes and retry windows.
- Source restarts/replays.
- Post-incident reconciliation periods.
- Artifact and source retention.
- Backfills/historical corrections.

Purging history too early makes an already-committed run look brand new; archive or add secondary replay guards. Never claim infinite idempotency if markers expire in minutes.

## 17. Running in Parallel Need Not Lock the Entire Job

One way to avoid overwrites is **forbidding overlapping jobs** with a distributed lock. This is simple yet has downsides:

- A backfill for T1/day 28 blocks T2/day 29 even though targets are independent.
- On lease expiry, two workers can still overlap; without fencing, locks fail to protect outputs.
- Long multi-hour locks hurt throughput; a disconnected owner can hold the lock until timeout.
- A run can still **write to the wrong target** due to a bug even when it is the sole active instance of its job ID.

Separate two policies:

**Admission policy:** may multiple runs compute simultaneously?

**Publication policy:** under what conditions may a run change a target's active state?

Combine both layers:

| Strategy | Best Fit | Limits |
|---|---|---|
| Disallow job overlap | Independent jobs with one fixed target and low cost | Does not guard stale writers after lock loss |
| Per-target lock | One run actively publishing a target at a time | Needs leases/fencing and multi-partition handling |
| Optimistic CAS | Multiple runs prepare concurrently; one commits per base | Losing runs spend compute; needs conflict handling |
| Immutable snapshot + pointer | Multi-file outputs requiring consistent snapshots | Metadata store and readers must follow pointer contract |
| Per-key conditional UPSERT | Streaming/materialized views updating continuously | Needs version/ownership per key |
| Root manifest transaction | Multiple tables sharing one version | Does not guard bypassing readers or external side effects |

**Design recommendation:** when compute is expensive and overlaps are rare, prevent overlaps early to save cost; still keep **sink-side conditional commits** as the final defense. When backfills and online runs must coexist, favor immutable/versioned outputs and decouple publish protocols from compute.

## 18. What Happens When Two Runs Produce Identical Output?

Two runs A and B have different `runId`s yet produce matching checksums, snapshots, and versions. Options:

- **Content deduplication:** byte-identical artifacts share content-addressed storage.
- **Publication deduplication:** policy treats run B as a no-op because the target already holds **equivalent content**.
- **Audit both runs** while keeping a single active revision if policy requires no republish.

However, **matching checksums** do not prove two runs share write authority, provenance, or contract compliance: identical bytes can come from different tenants/cutoffs, and hashes require verified canonicalization. An unapproved run cannot claim authority just by matching a published checksum.

Conversely, **same `runId` with differing checksums** indicates a conflict/nondeterminism or an **intentionally issued new version**. Never accept "last attempt wins" when one task used a different reference snapshot, rounding, or unstable map iteration order.

### Byte-Identical vs. Semantically Equivalent

Two Parquet files can differ byte-for-byte due to compression/ordering/metadata while holding the exact same business data. To decide semantic equivalence, define canonical sorting/row hashes alongside grain, nulls, numeric precision, and schema version. Conversely, byte-identical checksums can both **miss inputs** if both runs dropped a partition; always reconcile **completeness**.

## 19. Logic Bugs Can Still "Publish Cleanly"

Even flawless CAS protects only against **unexpected metadata overwrites**. It cannot fix wrong outputs caused by:

- Joining on `sku` instead of `(tenantId,sku)`, causing cross-tenant matches.
- Duplicate keys on an N:1 dimension join multiplying revenue.
- Deduplicating replays by `amountCents`, merging two legitimate transactions.
- Averaging group averages without weights.
- Losing late streaming events due to wrong watermarks/allowed lateness.
- `long` overflow or improper currency rounding.
- Skipping a batch chunk by inspecting only `maxCompletedOffset`.
- Reading multiple sources/references at mismatched snapshots/cutoffs.

Hence, **publication eligibility** must verify all five:

1. **Data completeness:** full input ranges/partitions, pinned source snapshot.
2. **Data correctness:** schemas, validation/reject policies, uniqueness/cardinality, reconciliation statistics.
3. **Determinism/reproducibility:** transform/reference versions, event-time/window policies, output grain.
4. **Authority/order:** expected base revision, generation/epoch, correction policy.
5. **Sink readiness:** artifacts/manifests ready, checksums, memory/quotas, permissions.

Never publish an artifact missing 10% of its input simply because its run holds the highest generation.

## 20. Cleanup, Retention, and Backpressure When Many Runs Coexist

Isolating staging from publication protects readers, yet leaves behind **unselected** artifacts. An hourly pipeline producing 50 GiB per run exhausts storage if conflicted runs keep outputs forever.

| Resource | Risk | Management |
|---|---|---|
| Run staging bytes | Concurrent runs generate massive temp data | Quotas per dataset/tenant, cap outstanding runs |
| Unpublished prepared artifacts | Conflicts/superseded runs pile up garbage | State-based retention, conditional cleanup |
| Old published artifacts | Readers still pin manifest v18 | Do not delete before reader retention/cutoff expires |
| Publication history | Registry grows per run | Archive per retry/backfill/audit horizon |
| Active pointer cache | Workers/readers hold stale versions | Policy-driven TTL/invalidation and version pinning |
| In-flight part uploads | Crashes before manifest | Bounded upload concurrency, abort/cleanup attempts |
| UNKNOWN commit requests | Callers uncertain whether publish occurred | Query registry; never spam fresh run IDs |
| Backfill conflict backlog | Multiple runs lose CAS | Scheduler coalesces/cancels obsolete runs before compute |
| Checkpoints and CDC state | Needed to replay/catch up | Quotas, retention, never advance progress past safe output |

### Garbage Collection Must Not Use Wildcards

A sound GC flow:

1. Enumerate artifacts from authoritative **registry/manifest references**.
2. Identify active revisions plus old revisions pinned by readers or inside retention.
3. Select **unreferenced** artifacts past cleanup grace periods.
4. Verify no run in `PREPARE/COMMIT/UNKNOWN` needs that artifact.
5. Delete explicitly identified artifacts/parts with auditing and retry support.

Never run `DELETE staging/*` as a default startup step for a new run. Another run could share a prefix due to a namespace bug, or wildcard deletion could wipe retry/reader artifacts.

### Concurrency Limits Do Not Solve Publication Conflicts

A `ThreadPoolExecutor(4)` or `Semaphore(4)` bounds concurrent tasks/requests, **not two separate jobs targeting the same dataset**. Conversely, CAS protects publication metadata without capping staging bytes or DB connections. You need **both admission/backpressure** and **conditional commits**.

When resources run short, do not raise quotas just to keep recomputing runs guaranteed to lose publication. You can **cancel/coalesce superseded runs** if guaranteed no dependent outputs or side-effect obligations remain; cancellations must still follow protocol—never arbitrarily ACK sources or drop `UNKNOWN_COMMIT` work.

## 21. Monitoring and Auditing Publication Authority

A dashboard showing only `job_success=1` hides runs that **finished computing yet failed to become active**. Track:

| Metric / Audit Field | Purpose |
|---|---|
| `runs_started` / `runs_computed` | Runs started and finished computing |
| `runs_prepared` | Artifacts/manifests verified, awaiting publish |
| `runs_published` | Runs becoming active at a point in time |
| `publication_conflicts{reason}` | Base CAS mismatch, stale generation, same-run payload conflict |
| `publication_replay_hits` | Retries returning existing receipts |
| `publication_superseded_count` | Runs previously published/prepared now inactive |
| `active_publication_generation` | Current publication state per target |
| `stale_owner_fenced_writes` | Writes blocked from stale owner epochs |
| `publish_commit_unknown_count` | Transactions with ambiguous outcomes |
| `manifest_part_count` / `manifest_missing_parts` | Snapshot completeness |
| `artifact_checksum_mismatches` | Artifacts diverging from manifests |
| `source_snapshot_id` / `reference_snapshot_id` | Provenance fields; keep in audit/logs rather than high-cardinality metric labels |
| `prepared_not_published_bytes` | Unpublished staging storage |
| `old_active_artifacts_retained` | Old artifacts still pinned by readers |
| `read_snapshot_mismatch` | Readers mixing parts across two revisions |
| `sink_commit_lag` / `checkpoint_lag` | Computed work not yet durable or source-committed |
| `reconciliation_mismatches` | Post-publication numeric discrepancies |

### Tracing an Active Version Switch

An audit record may hold:

```text
eventType=PUBLICATION_COMMITTED
targetKey=(T1,daily-revenue,2026-11-28)
oldRevision=17
newRevision=18
oldArtifact=artifact-A
newArtifact=artifact-B
runId=run-B
generation=42
sourceSnapshot=S2
transformVersion=v4
referenceSnapshot=catalog-v17
manifestChecksum=sha256:...
coordinatorDecision=APPROVED_CORRECTION
committedAt=...
```

Store logs/audits under access controls; never put account numbers, personal event IDs, or sensitive payloads in metric labels. For an intentional rollback/correction, **create a new publication revision** with `reason`/`approvedBy` rather than erasing history so readers can explain why figures changed.

### Separate Three Kinds of "Success"

```text
COMPUTE_SUCCEEDED: chunks computed accurately per contract
PUBLISH_SUCCEEDED: active pointer/manifest committed
DELIVERY_SUCCEEDED: downstream readers/consumers received/applied effect
```

They are not equivalent. A run can compute cleanly yet hit a publish conflict; a snapshot can publish while dashboard caches still serve stale versions; a broker can receive an event before the warehouse consumer commits. **Label `SUCCESS` strictly for the verified scope.**

## 22. Test Matrix for Competing Runs and Recovery

### Publication Condition Test Suite

| Scenario | How to Trigger | Expected |
|---|---|---|
| Normal single run | PREPARE + CAS right revision | PUBLISHED, active increments by 1 |
| Two runs same base | A and B both pass `expectedRevision=17` | One PUBLISHED, one CONFLICT; zero lost updates |
| Older run finishes later | B generation 20 publishes; A gen 19 arrives later | A does not overwrite B |
| Newer run loses race | A gen 19 publishes first; B gen 20 same base | B conflicts; rebases only after policy review |
| Retry same run/content | Send publish twice | Existing receipt, revision stays flat |
| Retry after supersede | A published, B later replaced active | A gets `ALREADY_PUBLISHED_BUT_SUPERSEDED` |
| Same run different checksum | Replay run ID with different artifact | Conflict; never silently pick latest |
| Same checksum different run | Two independent runs yield byte-identical output | No-op only if policy allows; keep provenance |
| Artifact missing parts | One chunk missing | Never marked READY or published |
| Checksum mismatch | Part mutated after manifest | Fail/alert; never serve corrupt snapshot |
| Different tenant targets | T1 and T2 same day | No cross-tenant overwrite; independent publishes |
| Different date targets | A day 28, B day 29 | Independent unless root manifest conflicts |
| Two runs edit monthly manifest | A edits day 28, B edits day 29 same base | CAS prevents lost entry; loser merges/rebuilds |
| Overlapping overwrite and append | A rewrites table, B appends partition | Write-set conflict detected |
| Shared staging prefix | Two attempts use same path | Test rejects config; isolate namespaces |
| Worker A loses lease | B new epoch publishes; A sends late request | Sink fences A |
| Commit succeeded yet ACK lost | Drop response right after backend commit | Query history, return old receipt |
| History exists, active changed | C superseded B | B does not reclaim pointer |
| DB transaction rollback | Failure after active update before history insert | Both active and history roll back |
| DB transaction commit timeout | Uncertain outcome | Retry same run ID, query commit record |
| Object pointer without CAS | Two clients `GET -> PUT` unconditionally | Test demonstrates bug; enforce conditional write |
| Reader pinning old revision | New run publishes and GC starts | Reader finishes using retained old parts |
| Mixed-part snapshot | Reader switches active mid-query | Reader pins manifest once; zero mixing |
| Backfill vs online stream | Backfill with older cutoff publishes later | Version/owner policy blocks stale write |
| Blue/green handoff | Backfill up to T, online has deltas after T | Full replay/catch-up before swap |
| Streaming late UPDATE | Window v1 -> v2 -> v3 | Sink keeps latest; never sums snapshots |
| CDC DELETE stale UPSERT | DELETE rev7, stale UPSERT rev6 arrives later | Tombstone/version guard blocks resurrection |
| Multi-table root manifest | One child dataset incomplete | Do not publish new root |
| Staging quota full | Multiple runs PREPARED | Safe backpressure/failure; never delete active |
| Crash before pointer | Artifacts ready yet not active | Readers keep seeing old version |
| Crash after pointer | Active flipped, worker didn't checkpoint | Registry/replay prevents double publish |

### Additional Tests on the Java Example

In `PublicationRaceDemo.main`, we already tested two runs racing on the same revision and an authorized successor. You can add this logic **inside `main`**:

```java
// Losing run must not bump expected base to overwrite.
Artifact loser =
    da.status() == Status.PUBLISHED ? newer : older;
Decision staleAttempt = store.publish(loser, 0L);
if (staleAttempt.status() != Status.CONFLICT_BASE_REVISION) {
    throw new AssertionError("Losing run stole the target");
}

// Each tenant has an independent target.
Target anotherTenant = new Target(
    "T2", "daily-revenue", "2026-11-28"
);
Artifact isolated = new Artifact(
    anotherTenant, "run-T2", "artifact-T2", "sha-T2",
    "snapshot-S1", "transform-v4", 1L
);
store.stage(isolated);
if (store.publish(isolated, 0L).status() != Status.PUBLISHED
        || store.active(anotherTenant).revision() != 1L
        || store.active(target).revision() != 2L) {
    throw new AssertionError("Tenant isolation failed");
}
```

**Important note:** the earlier example code uses `synchronized`, so tests prove atomicity **within a single JVM only**. Never cite it as proof for distributed locks, real SQL transactions, or object-store conditional PUTs. Production tests must cover real backends, multiple processes/nodes, network partitions, lost commit ACKs, crashes after pointer updates, source replays, and stale owners.

### Data Reconciliation Tests, Not Just Metadata Tests

After running two execution plans/runs, compare over the **same snapshot/cutoff**:

- Accepted unique input records, invalid/rejected, and duplicate counts.
- Reference snapshots and transform/schema versions.
- Group/join cardinality; output row counts and sums/cents at exact grain.
- Manifest `partCount`, checksums, min/max keys, or source range coverage.
- Active artifact currently read by readers and history of replaced revisions.
- Post-crash/retry outputs against recomputation over the golden snapshot.

Never verify only "`activeRevision` incremented by 1" while ignoring actual data. A run missing a part or multiplying rows via a join can still pass CAS and publish wrong reports.

## 23. Design Checklist Against Cross-Run Overwrites

1. **Publication target key** distinguishes dataset, tenant, partition/day, and snapshot scope at reader granularity?
2. **Run ID and attempt ID** separated? Same-run retries preserve artifact/version or raise conflicts on differing content?
3. **Source snapshot/cutoff** pinned, checked for completeness, and bound to transform/reference/schema versions?
4. **Outputs staged separately and immutably?** No worker writes into another run's files or mutates published parts?
5. **Manifest READY** requires all chunks, rejected branches, checksums, and cardinality rather than just checking files exist?
6. **Readers** pin one active manifest revision and read only that revision's parts?
7. **Active pointer** uses atomic conditional update/CAS in a reliable backend, including initial target creation?
8. **Expected base revision** verified, avoiding `GET -> blind PUT` or `SELECT -> unconditional UPDATE`?
9. **Generation/authority** issued by coordinator policy rather than worker finish wall-clock time?
10. **CAS conflict** halts publish and re-evaluates rather than blindly rebasing?
11. **Same-run retries** backed by durable publication history/receipts distinguishing active vs. superseded?
12. **Unknown commits** read back registry/markers or retry the same key instead of minting new run IDs?
13. **Leases/fencing** stop stale workers from writing to sinks after rebalances/rescales?
14. **Multi-partition writes** detect write-set overlaps and avoid wiping other runs' entries from root manifests?
15. **Multi-dataset outputs** share a root commit boundary when readers demand unified snapshots instead of publishing half a bundle?
16. **Batch parallel chunks** track confirmed-range coverage/frontiers and commit markers before whole-run publication?
17. **Streaming/windows/CDC** enforce versioned outputs, tombstones, late-update handling, and backfill write-authority policies?
18. **Blue/green cutovers** catch up deltas from the source cutoff without dropping events during active switches?
19. **Cleanup/retention** protects active artifacts, reader-pinned versions, UNKNOWN runs, and receipts within the replay horizon?
20. **Backpressure and quotas** cap staging bytes, outstanding runs, in-flight sink calls, and conflict retry budgets?
21. **Observability** separates COMPUTED, PREPARED, PUBLISHED, CONFLICT, SUPERSEDED, and UNKNOWN_COMMIT?
22. **Security** enforces per-tenant/dataset publish permissions, locks down copy/manifest access, and audits overrides/corrections?
23. **Fault injection** tested two runs on the same base, stale owners, lost commit ACKs, partial manifests, active pointer races, and mixed-snapshot reads?
24. **User SLAs** state clearly which snapshot/cutoff an active revision represents and when historical corrections may supersede it?

## 24. Conclusion

**Preventing two runs from unintentionally overwriting each other** takes more than adding a scheduler lock or renaming temp files. It means **defining publication authority boundaries**: targets have complete logical keys, runs carry stable IDs and provenance, artifacts are prepared immutably, and an **atomic conditional commit** verifies base revision, authority/generation, and owner fencing before flipping the active version. Publication history prevents retries from duplicating effects and distinguishes a run that **is active** from one that **was superseded**.

In DATA_PROCESSING, this principle spans **batch, incremental, streaming, and distributed pipelines**: independent chunks need complete manifests; late events/CDC need result versions and tombstones; backfills and online jobs need coordinated handoffs/catch-up; multi-worker runs need fencing; multi-dataset releases need root publication boundaries when readers demand unified snapshots. Pairing **idempotent sinks, checkpoints, data reconciliation, quotas, and crash/race testing** lets pipelines compute runs in parallel while publishing **only authorized, complete, traceable versions**—never silently overwriting fresh results with stale data.
