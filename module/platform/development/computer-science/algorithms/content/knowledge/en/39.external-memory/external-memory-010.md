# Managing Intermediate Results and Completeness Verification

In **external-memory algorithms**, datasets can be many times larger than RAM. Sorting, joining, indexing, partitioning, or aggregating rarely completes in a single continuous in-RAM step; instead, it produces numerous **intermediate results** on disk: sorted runs, buckets, temporary files, partitioned hash tables, checkpoints, and manifests. Sometimes the gravest bug is not computing the wrong value, but **declaring completion while missing a file, missing records, holding inconsistent copies, or leaving a write interrupted mid-flight**.

The lesson **"Managing Intermediate Results and Completeness Verification"** belongs to **External Memory** in Computer Science Algorithms. It teaches designing the lifecycle of intermediate artifacts; naming, temporary writing, and committing; maintaining **manifests** with provenance, record counts, and fingerprints; reconciling input/output counts; verifying per-stage invariants; checkpointing and crash-recovery strategies; and evaluating what is actually guaranteed. The running example is **external merge sort**: splitting data into small sorted runs and k-way merging via a priority queue.

The lesson includes a self-contained **Java 17+ program** running on real temporary disk files, tracking per-run record counts and **SHA-256**, publishing manifests via atomic renames, writing a final **DONE marker**, and performing readback validation. The test suite runs **364 exhaustive sequences**, **250 seeded sequences**, a **10,000-record** stream, and fault injection that tampers with intermediate files, mutates source data, exceeds fan-in limits, and supplies malformed inputs. Exact RAM oracles exist **strictly inside tests**, preserving the bounded-memory discipline of the main pipeline.

## 1. Why Must Intermediate Results Be Managed?

Consider sorting N=10 billion records on a machine with RAM for only a few million records. Everything cannot be read and sorted in memory at once. Instead:

~~~text
Large source on disk
      |
      v
Read RAM-sized buffers
      |
      v
Sort each buffer and write a run
      |
      v
List of run-000000, run-000001, ...
      |
      v
K-way merge or multi-pass merge
      |
      v
Complete sorted dataset
~~~

The runs are **intermediate results**. They are neither final output nor disposable scratch: losing one run loses part of the dataset during merge. Including one run twice duplicates a group of records in the output.

A system checking only "does the final file exist?" easily reports false success. Good design explicitly models **per-stage state** and preconditions before advancing to the next stage.

## 2. Distinguishing Validity, Integrity, and Completeness

Three distinct questions:

1. **Validity:** does each record match the schema, is each run properly ordered, and does the merge preserve sort criteria?
2. **Content integrity:** do the file's current bytes match what was previously published? A checksum/hash helps detect alterations.
3. **Completeness:** was every expected input processed exactly once, with no missing or extra records or partitions in the output?

For example, file A and file B both have 100 lines, yet B dropped line 7 and duplicated line 8. **Counts match, completeness fails**. B can even still be sorted, so sortedness checks fail to catch it.

A SHA-256 computed after generating B accurately fingerprints B, yet **cannot by itself tell** whether B is the faithful output of A. Hence we must **combine provenance, counts, hashes, mathematical invariants, and independent testing**.

## 3. Per-Stage Data Accounting Invariants

Suppose input has N records and a stage splits it into r runs. If every record enters exactly one run:

~~~text
N_source = sum_(i=1)^r N_run_i.
~~~

After a merge that neither filters nor collapses records:

~~~text
N_output = sum_(i=1)^r N_run_i.
~~~

Thus a necessary condition is:

~~~text
N_source = sum(N_run_i) = N_output.
~~~

This is a **necessary check, not sufficient** to prove output holds the exact right records. In addition, each run must contain valid data, be merged once, and stay unmodified after verification.

For stages designed to **filter** or **deduplicate**, the equation changes. For instance:

~~~text
N_input = N_output + N_filtered + N_rejected.
~~~

When a join multiplies row counts, never assert `N_input=N_output`. Write an **accounting equation matching the stage's semantics** rather than applying a single rule blindly.

## 4. The Manifest as a Stage Contract

A **manifest** is a metadata file listing the artifacts belonging to a committed stage result. Example text run manifest:

~~~text
RUNS_V1
SOURCE 7 <source-sha256>
RUN run-000000.dat 3 <run0-sha256>
RUN run-000001.dat 3 <run1-sha256>
RUN run-000002.dat 1 <run2-sha256>
END 7 3
~~~

In the program, fields are tab-delimited. Each run entry records:

- **Filename:** matching a strict naming convention without arbitrary path traversal.
- **Record count:** compared against actual line counts when scanning the file.
- **SHA-256:** confirming file bytes at check time match committed bytes.

The manifest header also records **total source line count** and **source file hash**. The `END` line re-asserts total records and run count. Any file not listed must never be treated as part of the committed stage.

A manifest must suffice to **recover the exact artifact list without scanning and guessing leftover files in the directory**. A leftover `run-000123.dat.partial` from a crash must never become a valid run automatically.

## 5. Record Identifiers to Preserve Provenance

Each source line in the example holds a `long` integer as the **sort key**. Upon reading, the program attaches **`position`**, the original 0-based line number:

~~~text
Input keys: 9,1,5,5,-3,12,1.

Rows:
(9,0), (1,1), (5,2), (5,3),
(-3,4), (12,5), (1,6).
~~~

Each `Row(key, position)` is a distinct record even when keys repeat. Sort policy:

~~~text
Sort ascending by key.
If keys are equal, sort ascending by position.
~~~

This defines a **total order** and preserves original-position stability among equal keys. Never turn a `List` of records into a `Set` keyed by key and lose duplicate values.

In a real pipeline, `(source-file-id, offset)` or `(partition-id, ordinal)` can serve as a stable identifier. Establish a clear policy when inputs are re-read or retried so the same record is never assigned a new ID and silently ingested twice.

## 6. Buffered Source Reading Without Loading All into RAM

The out-of-memory model lets RAM hold B_rec records at once while total N is much larger than B_rec. We read lines sequentially, attach `position`, append to a buffer, and once B_rec records accumulate, sort and **flush** as one run.

~~~text
buffer = []
for each input row:
    buffer.add(Row(key,ordinal++))
    if buffer.size == bufferCapacity:
        sort(buffer)
        flushOneRun(buffer)
        buffer.clear()

if buffer not empty:
    sort(buffer)
    flushOneRun(buffer)
~~~

Buffer memory is O(B_rec). After writing, the buffer is reused; the program retains no run contents in memory, only name/count/hash metadata. Even then, **metadata has `r=ceil(N/B_rec)` entries**, requiring O(r) memory for the run list.

The Java code uses UTF-8 `BufferedReader` and `BufferedWriter`; it never reads all source lines via `readAllLines`. Only the test suite holds whole sequences for an exact oracle.

## 7. Creating Valid Ordered Runs

Each run is a text file with lines formatted as:

~~~text
key<TAB>position
~~~

Flush procedure:

1. Sort buffer by ascending `(key,position)`.
2. Write each `Row` to `run-xxxxxx.dat.partial`.
3. Close writer so all buffered API writes finish.
4. Rename the pending file to `run-xxxxxx.dat`.
5. Compute SHA-256 of the committed file and record its count in metadata.

Each run is **independently sorted**. Later, k-way merge relies on every input stream being ordered. If a run loses sortedness, heap merging can no longer guarantee sorted output.

Never pass an in-progress file as input to the next stage. The `.partial` suffix tells the system: "this artifact is not yet ready for use."

## 8. Decoupling File Writes from Stage Publication

Creating r run files **does not prove** all succeeded. An explicit **commit point** for the whole stage is required.

In the program:

~~~text
run-000000.dat.partial -> run-000000.dat
run-000001.dat.partial -> run-000001.dat
...
runs.manifest.partial -> runs.manifest
~~~

The manifest is published **only after every run's final filename, hash, and count are known**. This establishes the rule:

~~~text
No valid runs.manifest
    => RUNS stage is not committed.
Valid runs.manifest present
    => verify every listed artifact.
~~~

`Files.move(..., ATOMIC_MOVE)` requires filesystem support for atomic renames **within the same storage volume**. The program **fails fast** if unsupported rather than silently falling back to a non-atomic move and claiming crash safety.

Atomic renaming prevents readers from seeing half-replaced files; however, it **does not guarantee durability across power loss**. Production systems also need `fsync`/force policies for file data and directory metadata, filesystem checks, permissions, and writer concurrency control.

## 9. Validating a Reloaded Manifest

After writing the manifest, the program may free memory or restart. A resume step must **read the persisted manifest** rather than trusting stale in-RAM objects.

When `loadRuns` runs:

- Header must match the exact expected version.
- `SOURCE` must carry a valid total record count.
- Every `RUN` must have a valid filename format, positive count, and hash.
- Duplicate run names are rejected.
- Sum of run counts is checked against `long` overflow.
- `END` line must match total count and run count.
- For empty input, an empty run list summing to 0 is valid.

Suppose `runs.manifest` exists yet a `RUN` line was deleted; the `END` check halts the loader. If the manifest is intact while a run file is missing or altered, artifact verification catches it next.

**Difference between parse and verify:** parsing proves metadata **is structurally well-formed**; verification reads the real files to confirm metadata **matches the artifacts**.

## 10. Verifying the Source Before Recovery

A pipeline can fail even when all runs are intact if **the source changed** after checkpointing. For example, if an ETL source file is modified between runs, mixing old runs with a new source corrupts version consistency.

The Java code verifies:

~~~text
sha256(source_now) == manifest.sourceHash.
number_of_lines(source_now) == manifest.sourceCount.
~~~

If either hash or line count mismatches, resume is refused. This requires **treating the source as immutable after checkpointing**.

Note: hashing after scanning and re-checking **does not create an atomic snapshot** if another writer mutates the source concurrently. Strong consistency in production requires snapshot versions, immutable source objects, write locks, or explicit generation IDs.

## 11. Verifying Each Run Before Merging

For every loaded `Run`:

~~~text
1. File must exist.
2. Actual file SHA-256 == declared hash.
3. Read and parse each line per schema key<TAB>position.
4. All rows must be nondecreasing in (key,position).
5. position in [0,N_source).
6. Actual row count == declared count.
~~~

On any violation, refuse to merge. Never patch intermediate files by guesswork, adjust manifest counts to "make it match," or skip a broken file and pretend data is complete.

This validation pattern extends beyond sorting: a hash-join bucket may check count, key range, partition ID, and min/max keys; an aggregate checks input count, group count, and domain bounds; an index checks key count, page count, and node-link invariants.

## 12. Summing Run Counts: Necessary Condition for Completeness

Given total input records n and run counts n_i:

~~~text
assert sum_i n_i == n
~~~

The program **re-counts actual rows** in each run and compares the sum against `sourceCount`. This is stronger than trusting counts written in the manifest alone.

If a run is truncated while the manifest retains the old count, readback catches it. If a file is edited while preserving line count, SHA-256 catches the byte change when the initial manifest is trusted.

Still, both `sum count` and hashes depend on a **trusted baseline**: computing a hash from an already-wrong file and writing it to a manifest proves nothing about semantic equivalence to the source. Hence the pipeline must define and preserve how **each source line maps to a run**.

## 13. K-Way Merge Consumes Each Run Exactly Once

Given r sorted runs within the open-file limit, open one **`Cursor`** per run and insert first records into a `PriorityQueue` ordered by `(key,position)`.

~~~text
for each run:
    cursor = open(run)
    if cursor.hasNext:
        heap.add(cursor)

while heap not empty:
    c = heap.removeMin()
    write(c.current)
    if c.advance():
        heap.add(c)
~~~

Invariant: each cursor holds **the next unemitted record** of its run. The global minimum across unemitted records is the minimum of these heads because each run is sorted.

Each time a cursor is popped, the program writes **one** record from that cursor and reads **the next record solely from that same run**. Thus no record is re-read or skipped if cursors and the loop operate properly.

Each cursor's `consumed` counter is checked against its manifest count both at EOF and on over-read; any mismatch throws an error. This is a runtime invariant check, not merely a size report.

## 14. Invariant Proof That Output Is Sorted

Before each iteration, the heap holds the smallest unemitted element of every non-empty run. Let m be the heap minimum. Within any run, all unemitted elements are no smaller than that run's head in the heap (since each run is sorted). Because m is no greater than any head, m **is no greater than any unemitted element** across all runs.

Emitting m preserves nondecreasing output order. Advancing m's source cursor keeps the heap representing all run heads accurately. By induction until the heap empties, the entire output is sorted.

The comparator checks **key first, position second**, ensuring equal-key records retain original input order—a key payoff of tagging record provenance at pipeline entry.

## 15. Output Is Not Done Just Because a File Exists

Merging writes:

~~~text
sorted.dat.partial
~~~

Only after finishing writes, closing the writer, and verifying total record count equals `sourceCount` does the program rename it to:

~~~text
sorted.dat
~~~

It then computes SHA-256 of the output file and writes a final marker:

~~~text
done.manifest.partial
  -> done.manifest
~~~

The `DONE` marker in the demo contains:

~~~text
DONE_V1 <output-count> <sha256(sorted.dat)>
~~~

On recovery or when a downstream consumer reads output, verify **a valid `DONE` marker exists**, `DONE` count matches `sourceCount`, output file SHA-256 matches the marker, actual line count matches `count`, and output is sorted by the comparator.

If `sorted.dat` exists **without `DONE`**, the process is not confirmed complete. This catches crashes occurring between renaming output and publishing completion.

## 16. Verifying Written Contents: Independent Readback

Never assume a successful write call guarantees durable, accurate contents. Thorough readback inspects **the exact written artifact**:

~~~text
Actual output file:
  - Does SHA-256 match DONE?
  - Does line count match?
  - Is every line's schema valid?
  - Is every adjacent pair ordered validly?
  - Does total match run manifest?
~~~

In the example, `verifyDone` re-reads the output file and verifies these checks. Re-reading detects mid-stage corruption or post-write tampering.

In high-reliability applications, record verification results with `jobId`, `sourceVersion`, code version, and timestamp, and re-verify when consuming artifacts later. Never treat a one-time check as a permanent guarantee if other actors still have write access.

## 17. Why Total Line Count Alone Is Insufficient

Suppose the input consists of three distinct records:

~~~text
A, B, C.
~~~

An erroneous output might be:

~~~text
A, B, B.
~~~

Both have `count=3`. If the sort key does not distinguish B from C (e.g., both share key 5), the output even passes sortedness checks. Stronger verification approaches are needed:

- Track **unique source IDs** and verify every ID traverses the stage once.
- On RAM-sized test suites, sort full input/output with an independent oracle and compare **entire multisets**.
- On huge real inputs, run **out-of-memory reconciliation**: secondary-sort by ID and diff ID streams against the source, or external-join output against a source ledger to verify one-to-one coverage.
- Use commutative checksums/fingerprints as a fast mismatch signal without mistaking them for collision-free proof.

The test suite here compares every output `Row(key,position)` against an exact sorted `List<Row>` inside tests. The main pipeline never keeps all inputs in RAM for an oracle; completeness rests on run-generation/merge correctness paired with manifests, readback, and source immutability.

## 18. What Does SHA-256 Prove, and What Does It Not Prove?

A file's SHA-256 detects byte alterations with negligible collision probability given a **trusted baseline digest**. It catches silent edits preserving line counts, storage/network corruption, or copying errors.

Keep its guarantees bounded:

- SHA-256 of an output file **does not prove the output was computed correctly**.
- Recomputing SHA-256 from an **already-corrupted file** and updating the manifest makes both "match."
- If an adversary can edit both artifacts and manifests, an unkeyed hash **is not an authentication signature**; use signatures, HMACs, or access-controlled metadata stores.
- Hashes and counts do not replace schema, sortedness, partition-invariant, or conservation checks.
- Verifying digests before merging when another writer can still modify files leaves a **TOCTOU** gap; use locks, snapshots, or immutable objects so reads match verified bytes.

Thus manifests and SHA-256 provide **one verification layer**, not a complete proof of correctness on their own.

## 19. Oracle Completeness Testing vs. Production

When n is small, a simple oracle stores all `Row`s in RAM, sorts with the comparator, and compares element-by-element against output:

~~~text
oracle = originalRows.clone()
oracle.sort(by key, then by position)

assert actualOutput.equals(oracle)
~~~

This catches **drops, duplicates, wrong keys, wrong IDs, and misordering**, independently of how external merge splits runs or operates its heap.

When n reaches billions, full-RAM oracles violate out-of-core goals. Switch to per-stage proofs, ID ledgers, external sort/join audits, or partition-level verification. **Separating test code** from **main data-path code** prevents confusing "the test uses an oracle" with "the runtime pipeline holds all data in RAM."

## 20. Fan-In and Open Files Are Finite Resources

Direct k-way merging holds up to r open cursors and a heap of size r. If r exceeds file descriptor limits, per-cursor buffers, or memory budgets, all runs cannot open simultaneously.

The program accepts a `maxFanIn` parameter. When `runCount > maxFanIn`, it **throws `IOException` and never writes `DONE`**:

~~~text
fan-in exceeded: multi-pass required
~~~

Failing explicitly is vastly better than silently dropping runs to "fit RAM," which destroys completeness.

The production solution is **multi-pass merging**: group r runs into batches of at most F, merge each batch into a next-pass run, commit a **manifest per pass**, and continue until one run or ≤F runs remain.

~~~text
Pass 0: 100 runs.
F=10.
Pass 1: 10 merged runs.
Pass 2: 1 final run.
~~~

Every pass must preserve record-count invariants, hashes, and metadata for new runs. The Java demo deliberately limits itself to one final merge pass and **does not implement multi-pass**; exceeding fan-in fails loudly.

## 21. Computational and I/O Complexity

Let N be total records, b records fitting in a buffer, `r=ceil(N/b)` (with r=0 for N=0).

**Run generation:**

- Reads N records sequentially from disk.
- Each buffer sorts up to b elements: O(N log b) comparisons total.
- Writes N records across r runs.
- Content buffer memory is O(b), plus O(r) metadata.

**Single-pass k-way merge** when r≤F:

- Reads N records across r runs.
- Heap push/pop costs O(log max(1,r)); total O(N log max(2,r)) CPU.
- Writes N records to output.
- Needs O(r) cursors/heap entries plus I/O buffers.

**Block I/O:** with internal memory holding M records and block size B records, multi-pass optimal external merge sort has typical I/O complexity:

~~~text
O((N/B) * log_(M/B)(N/B))
~~~

under standard conditions `M/B≥2` and sufficiently large N. This measures **block transfers**, distinct from standard O(N log N) CPU sorting time.

The demo uses text files and `BufferedReader`, plus extra verification scans for hashing and sortedness, incurring **additional read passes**. Those trade I/O throughput for fault detection and must be budgeted in runtime estimates.

## 22. Disk Space, Memory, and File Lifecycle

Out-of-memory jobs may have plenty of RAM yet **run out of temporary disk**:

~~~text
Source: roughly N records.
Active runs: roughly N records.
Output being written: up to N records.
New intermediate pass: can add another N-record copy.
~~~

Before starting, estimate temporary and peak disk space. Never delete old runs until new runs are committed and verified; deleting early then crashing prevents checkpoint recovery.

Separate **in-flight paths** (`.partial`) from **committed data** (`.dat`, manifests). Garbage-collect artifacts only when no active manifest or recovery checkpoint references them.

On shared hosts, include `jobId` and `attemptId` in directory names; quotas and TTL sweeps must never delete active jobs' files.

## 23. Crash Scenarios and Safe Handling

| Crash point | Observable state | Safe handling |
| --- | --- | --- |
| Mid-run write | Only `.partial` file exists | Excluded from stage; regenerate from source/checkpoint |
| Some runs written, no manifest | Some `.dat` files exist without commit list | Never guess completeness; verify/recreate stage |
| Manifest present, run missing | Manifest lists missing file | Verification fails; restore run or rebuild |
| Run tampered/corrupted | Count may look unchanged | SHA-256 mismatch; reject |
| Source changed post-checkpoint | Source hash mismatch | Reject; pick consistent source version |
| Mid-merge | `sorted.dat.partial` | Output not published |
| Output renamed, no DONE | `sorted.dat` without `done.manifest` | Treat as uncommitted; verify/recover per protocol |
| DONE present, output altered | DONE exists | Checksum/count/sortedness check rejects |
| Runs exceed fan-in F | Insufficient open-file resources | Fail fast, plan multi-pass |

This is a **logical state table**. Exact recovery mechanics depend on filesystem semantics, permissions, atomic rename guarantees, durability, and source retention.

## 24. Recovery and Idempotency

An **idempotent** task on a given input version and config can re-run without duplicating output data. Common techniques:

1. Each attempt writes into its **own artifact/attempt directory**.
2. Before using a checkpoint, load and verify the committed manifest.
3. Never read `.partial` files as completed artifacts.
4. Never append blindly to an already-completed output.
5. Publish pointers/markers to new results **only after verification**, preventing concurrent-writer races via locks or versioned compare-and-swap.
6. On retries, bind to the exact **source snapshot/version** and deterministic ID rules so input meaning never drifts.

The demo creates a **fresh** temp directory per run/test and uses `CREATE_NEW` to avoid collisions. It demonstrates checkpoints and readback, **without** mid-directory automatic resume, distributed locking, or CAS—an explicit scope limit rather than pretending every crash recovers automatically.

## 25. Applications Beyond External Merge Sort

**External hash join:** after partitioning, each side's buckets should carry manifests, row counts, hashes, and partition keys. Join cardinality need not equal input sums; completeness rests on matched pair counts and partition invariants.

**MapReduce/ETL:** mappers write shards tagged with `attemptId`; reducers read only shards in a committed list, avoiding mixing failed and retried outputs.

**Index building:** page/segment files are written separately, then a manifest commits the exact generation; the index version publishes only after page and link invariants pass.

**Aggregation:** reconcile input record counts against summed `countByGroup`, check key-range/partition coverage, while never relying on `COUNT` alone to prove aggregate sum values.

**External graph algorithms:** per-iteration frontiers or adjacency shards require checkpoints, stage-consistent vertex/edge accounting, and safeguards against duplicate vertex emission.

The shared pattern is **building a manifest for a consistent artifact set, stating transformation invariants, verifying, and then publishing**.

## 26. Security, Paths, and Provenance

An untrusted manifest could contain path traversal entries climbing into parent directories. Therefore, the demo loader accepts only run names matching a strict pattern:

~~~text
run-[0-9]{6}.dat
~~~

and rejects duplicates. Never let manifests supply arbitrary absolute paths to read or delete files. Production systems must also check symlinks, canonical `realpath`, directory permissions, and tenant boundaries.

SHA-256 detects accidental corruption yet **does not authenticate origin**. In multi-tenant or untrusted environments, use authenticated metadata, digital signatures/HMACs, ACLs, and audit logs.

Provenance goes beyond filenames: include input version, job/attempt ID, code version, sort/merge config, schema, record counts, and commit timestamps. Without provenance, a syntactically valid manifest from another run can still be misapplied.

## 27. Small Trace Example: Seven Numbers and Three Runs

Source data:

~~~text
9,1,5,5,-3,12,1
~~~

Buffer capacity = 3. Runs before merge:

~~~text
Run 0 from 9,1,5:
    (1,1),(5,2),(9,0).

Run 1 from 5,-3,12:
    (-3,4),(5,3),(12,5).

Run 2 from 1:
    (1,6).
~~~

In each `(key,position)` pair, `position` is the 0-based source line index. K-way merge by `(key,position)` yields:

~~~text
(-3,4),(1,1),(1,6),(5,2),
(5,3),(9,0),(12,5).
~~~

Printing only keys yields:

~~~text
[-3, 1, 1, 5, 5, 9, 12]
~~~

There are **7 input records** and **7 output records**; all three runs are completely consumed. Checking `position` pairs confirms the two 1s and two 5s were neither swapped nor dropped.

## 28. Complete Java 17+ Code

Save the code below as **ExternalRunCompleteness.java**. No external libraries are needed, using JDK 17 or newer. `Path`, `Files`, `BufferedReader`, `MessageDigest`, `HexFormat`, and `PriorityQueue` all belong to the Java standard library.

**Key APIs:**

- `writeInput`: creates a test source file, one `long` per line.
- `makeRuns`: retains only a bounded buffer, sorts, flushes each run, then commits the stage manifest.
- `loadRuns`: loads a checkpoint from disk and validates version, filenames, counts, sum total, and uniqueness.
- `verifyRuns`: validates source, each run, checksums, row counts, sort order, and position bounds.
- `merge`: opens up to `maxFanIn` runs, heap-merges them, writes partial output, and commits alongside the `DONE` marker.
- `verifyDone`: re-reads the marker and final file to verify SHA-256, total rows, and sortedness.
- `test` and `verify`: use a full-sort oracle **strictly inside tests** alongside fault injection.
- `cleanup`: deletes **the temporary directory created by the program itself** after testing.

The demo requires a filesystem supporting `ATOMIC_MOVE` within the temp directory. It does not invoke `FileChannel.force` or directory-metadata sync and does not provide automatic crash recovery; **atomic rename does not equal full power-loss durability**. Single-pass merge also enforces fan-in; inputs requiring multiple passes are rejected rather than returning incomplete results.

~~~java
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.stream.*;

public final class ExternalRunCompleteness {
    private ExternalRunCompleteness() {}
    public record Row(long key, long position) {}
    public record Run(String name, long count, String hash) {}
    public record Manifest(long sourceCount, String sourceHash,
                           List<Run> runs) {}
    public record Done(long count, String hash) {}
    private static final Comparator<Row> ORDER =
            Comparator.comparingLong(Row::key)
                      .thenComparingLong(Row::position);

    private static String sha256(Path path) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream in = Files.newInputStream(path)) {
                byte[] buffer = new byte[8192];
                int n;
                while ((n = in.read(buffer)) != -1)
                    digest.update(buffer, 0, n);
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }

    private static void commit(Path pending, Path ready) throws IOException {
        Files.move(pending, ready, StandardCopyOption.ATOMIC_MOVE);
    }

    private static Row parseRow(String s) throws IOException {
        int t = s.indexOf('\t');
        if (t < 1 || t == s.length()-1 || s.indexOf('\t',t+1) >= 0)
            throw new IOException("bad intermediate row");
        try {
            return new Row(Long.parseLong(s.substring(0,t)),
                           Long.parseLong(s.substring(t+1)));
        } catch (NumberFormatException ex) {
            throw new IOException("bad intermediate number", ex);
        }
    }

    private static void writeRow(BufferedWriter writer, Row r)
            throws IOException {
        writer.write(r.key()+"\t"+r.position()+"\n");
    }

    private static long unsignedCount(String s) throws IOException {
        try {
            long v = Long.parseLong(s);
            if (v<0) throw new NumberFormatException("negative");
            return v;
        } catch (NumberFormatException ex) {
            throw new IOException("bad manifest count",ex);
        }
    }

    public static Path writeInput(Path dir, long[] keys)
            throws IOException {
        Path source=dir.resolve("source.txt");
        try (BufferedWriter writer=Files.newBufferedWriter(source,
                StandardCharsets.UTF_8,StandardOpenOption.CREATE_NEW)) {
            for(long value:keys) writer.write(value+"\n");
        }
        return source;
    }

    private static Run flushRun(Path dir, int index, List<Row> values)
            throws IOException {
        values.sort(ORDER);
        String name=String.format(Locale.ROOT,"run-%06d.dat",index);
        Path temp=dir.resolve(name+".partial");
        try(BufferedWriter writer=Files.newBufferedWriter(temp,
                StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW)){
            for(Row row:values)writeRow(writer,row);
        }
        Path ready=dir.resolve(name);
        commit(temp,ready);
        return new Run(name,values.size(),sha256(ready));
    }

    public static Manifest makeRuns(Path source, Path dir, int capacity)
            throws IOException {
        if (capacity<=0)throw new IllegalArgumentException("capacity <= 0");
        List<Row> buffer=new ArrayList<>(capacity);
        List<Run> runs=new ArrayList<>();
        long index=0;
        try(BufferedReader reader=Files.newBufferedReader(source,
                StandardCharsets.UTF_8)){
            String line;
            while((line=reader.readLine())!=null){
                long value;
                try{value=Long.parseLong(line);}
                catch(NumberFormatException ex){
                    throw new IOException("source is not a long",ex);
                }
                if(index==Long.MAX_VALUE)
                    throw new IOException("index overflow");
                buffer.add(new Row(value,index++));
                if(buffer.size()==capacity){
                    runs.add(flushRun(dir,runs.size(),buffer));
                    buffer.clear();
                }
            }
        }
        if(!buffer.isEmpty())runs.add(flushRun(dir,runs.size(),buffer));
        Manifest m=new Manifest(index,sha256(source),List.copyOf(runs));
        List<String> lines=new ArrayList<>();
        lines.add("RUNS_V1");
        lines.add("SOURCE\t"+m.sourceCount()+"\t"+m.sourceHash());
        for(Run r:m.runs())lines.add("RUN\t"+r.name()+"\t"
                                   +r.count()+"\t"+r.hash());
        lines.add("END\t"+m.sourceCount()+"\t"+m.runs().size());
        Path temp=dir.resolve("runs.manifest.partial");
        Files.write(temp,lines,StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW);
        commit(temp,dir.resolve("runs.manifest"));
        return m;
    }

    public static Manifest loadRuns(Path dir) throws IOException {
        List<String> lines=Files.readAllLines(
                dir.resolve("runs.manifest"),StandardCharsets.UTF_8);
        if(lines.size()<3 || !lines.get(0).equals("RUNS_V1"))
            throw new IOException("bad run manifest");
        String[] source=lines.get(1).split("\t",-1);
        if(source.length!=3 || !source[0].equals("SOURCE"))
            throw new IOException("bad SOURCE header");
        long expected=unsignedCount(source[1]),sum=0;
        Set<String> names=new HashSet<>();
        List<Run> runs=new ArrayList<>();
        for(int i=2;i<lines.size()-1;i++){
            String[] f=lines.get(i).split("\t",-1);
            if(f.length!=4 || !f[0].equals("RUN")
                    || !f[1].matches("run-[0-9]{6}\\.dat")
                    || !names.add(f[1]))
                throw new IOException("bad run name/record");
            long count=unsignedCount(f[2]);
            if(count==0)throw new IOException("empty run");
            try{sum=Math.addExact(sum,count);}
            catch(ArithmeticException ex){
                throw new IOException("count overflow",ex);
            }
            runs.add(new Run(f[1],count,f[3]));
        }
        String[] end=lines.get(lines.size()-1).split("\t",-1);
        if(end.length!=3||!end[0].equals("END")
                ||unsignedCount(end[1])!=expected
                ||unsignedCount(end[2])!=runs.size()
                ||sum!=expected)
            throw new IOException("incomplete run manifest");
        return new Manifest(expected,source[2],List.copyOf(runs));
    }

    public static void verifyRuns(Path source, Path dir, Manifest manifest)
            throws IOException {
        if(!sha256(source).equals(manifest.sourceHash()))
            throw new IOException("source changed");
        long sourceLines=0;
        try(BufferedReader r=Files.newBufferedReader(
                source,StandardCharsets.UTF_8)){
            while(r.readLine()!=null)sourceLines++;
        }
        if(sourceLines!=manifest.sourceCount())
            throw new IOException("source line count mismatch");
        long sum=0;
        for(Run run:manifest.runs()){
            Path path=dir.resolve(run.name());
            if(!sha256(path).equals(run.hash()))
                throw new IOException("run hash mismatch");
            Row previous=null;
            long seen=0;
            try(BufferedReader r=Files.newBufferedReader(
                    path,StandardCharsets.UTF_8)){
                String line;
                while((line=r.readLine())!=null){
                    Row current=parseRow(line);
                    if(previous!=null&&ORDER.compare(previous,current)>0)
                        throw new IOException("run not sorted");
                    if(current.position()<0
                            ||current.position()>=manifest.sourceCount())
                        throw new IOException("position out of range");
                    previous=current;
                    seen++;
                }
            }
            if(seen!=run.count())throw new IOException("run count mismatch");
            sum+=seen;
        }
        if(sum!=manifest.sourceCount())
            throw new IOException("input/run totals differ");
    }

    private static final class Cursor implements AutoCloseable {
        final BufferedReader reader;
        final Run run;
        Row current,previous;
        long consumed;
        Cursor(Path path, Run run) throws IOException {
            this.reader=Files.newBufferedReader(path,StandardCharsets.UTF_8);
            this.run=run;
        }
        boolean next() throws IOException {
            String line=reader.readLine();
            if(line==null){
                if(consumed!=run.count())throw new IOException("short run");
                current=null;
                return false;
            }
            Row row=parseRow(line);
            if(previous!=null&&ORDER.compare(previous,row)>0)
                throw new IOException("run became unsorted");
            current=previous=row;
            consumed++;
            if(consumed>run.count())throw new IOException("extra run row");
            return true;
        }
        public void close() throws IOException {reader.close();}
    }

    public static Done merge(Path source, Path dir, int maxFanIn)
            throws IOException {
        if(maxFanIn<=0)throw new IllegalArgumentException("bad fan-in");
        Manifest manifest=loadRuns(dir);
        verifyRuns(source,dir,manifest);
        if(manifest.runs().size()>maxFanIn)
            throw new IOException("fan-in exceeded: multi-pass required");
        PriorityQueue<Cursor> heap=new PriorityQueue<>(
                Comparator.comparing((Cursor c)->c.current,ORDER));
        List<Cursor> opened=new ArrayList<>();
        Path partial=dir.resolve("sorted.dat.partial");
        long count=0;
        try{
            for(Run run:manifest.runs()){
                Cursor c=new Cursor(dir.resolve(run.name()),run);
                opened.add(c);
                if(c.next())heap.add(c);
            }
            try(BufferedWriter writer=Files.newBufferedWriter(partial,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW)){
                while(!heap.isEmpty()){
                    Cursor c=heap.remove();
                    writeRow(writer,c.current);
                    count++;
                    if(c.next())heap.add(c);
                }
            }
        }finally{
            for(Cursor c:opened)c.close();
        }
        if(count!=manifest.sourceCount())
            throw new IOException("merged row count mismatch");
        Path output=dir.resolve("sorted.dat");
        commit(partial,output);
        Done done=new Done(count,sha256(output));
        Path temp=dir.resolve("done.manifest.partial");
        Files.writeString(temp,"DONE_V1\t"+done.count()
                +"\t"+done.hash()+"\n",StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW);
        commit(temp,dir.resolve("done.manifest"));
        return done;
    }

    public static Done verifyDone(Path dir) throws IOException {
        Manifest manifest=loadRuns(dir);
        List<String> lines=Files.readAllLines(
                dir.resolve("done.manifest"),StandardCharsets.UTF_8);
        if(lines.size()!=1)throw new IOException("bad DONE lines");
        String[] f=lines.get(0).split("\t",-1);
        if(f.length!=3||!f[0].equals("DONE_V1"))
            throw new IOException("bad DONE marker");
        Done done=new Done(unsignedCount(f[1]),f[2]);
        Path output=dir.resolve("sorted.dat");
        if(done.count()!=manifest.sourceCount()
                ||!sha256(output).equals(done.hash()))
            throw new IOException("final checksum/count mismatch");
        long n=0;
        Row previous=null;
        try(BufferedReader r=Files.newBufferedReader(
                output,StandardCharsets.UTF_8)){
            String line;
            while((line=r.readLine())!=null){
                Row current=parseRow(line);
                if(previous!=null&&ORDER.compare(previous,current)>0)
                    throw new IOException("output not sorted");
                previous=current;
                n++;
            }
        }
        if(n!=done.count())throw new IOException("output rows mismatch");
        return done;
    }

    private static List<Row> readOutput(Path path) throws IOException {
        List<Row> rows=new ArrayList<>();
        try(BufferedReader r=Files.newBufferedReader(
                path,StandardCharsets.UTF_8)){
            String line;
            while((line=r.readLine())!=null)rows.add(parseRow(line));
        }
        return rows;
    }

    private static void cleanup(Path dir) throws IOException {
        try(Stream<Path> paths=Files.walk(dir)){
            for(Path p:paths.sorted(Comparator.reverseOrder()).toList())
                Files.deleteIfExists(p);
        }
    }

    private static void test(long[] keys, int capacity)
            throws IOException {
        Path dir=Files.createTempDirectory("ext-run-test-");
        try{
            Path source=writeInput(dir,keys);
            Manifest made=makeRuns(source,dir,capacity);
            Manifest reloaded=loadRuns(dir);
            if(!made.equals(reloaded))
                throw new AssertionError("manifest load mismatch");
            verifyRuns(source,dir,reloaded);
            Done done=merge(source,dir,128);
            if(!done.equals(verifyDone(dir)))
                throw new AssertionError("DONE readback mismatch");
            List<Row> oracle=new ArrayList<>();
            for(int i=0;i<keys.length;i++)oracle.add(new Row(keys[i],i));
            oracle.sort(ORDER);
            if(!oracle.equals(readOutput(dir.resolve("sorted.dat"))))
                throw new AssertionError("independent multiset oracle failed");
        }finally{cleanup(dir);}
    }

    @FunctionalInterface
    private interface IOAction {void run() throws IOException;}

    private static void shouldReject(IOAction action) throws IOException {
        try{action.run();}
        catch(IOException expected){return;}
        throw new AssertionError("corruption was accepted");
    }

    private static void failureTests() throws IOException {
        {
            Path dir=Files.createTempDirectory("run-tamper-");
            try{
                Path source=writeInput(dir,new long[]{3,1,2,0,4});
                Manifest m=makeRuns(source,dir,2);
                Files.writeString(dir.resolve(m.runs().get(0).name()),
                        "99\t99\n",StandardCharsets.UTF_8,
                        StandardOpenOption.APPEND);
                shouldReject(()->verifyRuns(source,dir,m));
                shouldReject(()->verifyDone(dir));
            }finally{cleanup(dir);}
        }
        {
            Path dir=Files.createTempDirectory("source-tamper-");
            try{
                Path source=writeInput(dir,new long[]{3,2,1});
                Manifest m=makeRuns(source,dir,2);
                Files.writeString(source,"77\n",StandardCharsets.UTF_8,
                        StandardOpenOption.APPEND);
                shouldReject(()->verifyRuns(source,dir,m));
            }finally{cleanup(dir);}
        }
        {
            Path dir=Files.createTempDirectory("fanin-reject-");
            try{
                Path source=writeInput(dir,
                        new long[]{9,8,7,6,5,4,3,2,1});
                makeRuns(source,dir,2);
                shouldReject(()->merge(source,dir,3));
                if(Files.exists(dir.resolve("done.manifest")))
                    throw new AssertionError("invalid DONE commit");
            }finally{cleanup(dir);}
        }
        {
            Path dir=Files.createTempDirectory("invalid-source-");
            try{
                Path source=dir.resolve("source.txt");
                Files.writeString(source,"1\n\n2\n",StandardCharsets.UTF_8);
                shouldReject(()->makeRuns(source,dir,2));
            }finally{cleanup(dir);}
        }
        boolean rejected=false;
        try{makeRuns(Path.of("unused"),Path.of("unused"),0);}
        catch(IllegalArgumentException expected){rejected=true;}
        if(!rejected)throw new AssertionError("zero buffer accepted");
    }

    public static void verify() throws IOException {
        int exhaustive=0;
        for(int n=0;n<=5;n++){
            int cases=1;
            for(int i=0;i<n;i++)cases*=3;
            for(int mask=0;mask<cases;mask++){
                long[] keys=new long[n];
                int x=mask;
                for(int j=0;j<n;j++){keys[j]=x%3-1;x/=3;}
                test(keys,3);
                exhaustive++;
            }
        }
        Random rng=new Random(5202026L);
        int randomCases=0;
        for(int t=0;t<250;t++){
            int n=rng.nextInt(61);
            long[] keys=new long[n];
            for(int i=0;i<n;i++){
                keys[i]=switch(t%4){
                    case 0->rng.nextInt(13)-6;
                    case 1->rng.nextLong();
                    case 2->i%3==0?Long.MIN_VALUE:Long.MAX_VALUE;
                    default->n-i;
                };
            }
            test(keys,1+rng.nextInt(10));
            randomCases++;
        }
        long[] large=new long[10000];
        for(int i=0;i<large.length;i++)
            large[i]=(i*37L)%101-50;
        test(large,256);
        failureTests();
        System.out.println("Exhaustive ordered streams: "
                +exhaustive+" PASS");
        System.out.println("Seeded duplicate/extreme cases: "
                +randomCases+" PASS");
        System.out.println("External merge n=10000 buffer=256: PASS");
        System.out.println("Manifest tamper, missing DONE, fan-in and bad source: PASS");
    }

    public static void main(String[] args) throws IOException {
        Path dir=Files.createTempDirectory("ext-run-demo-");
        try{
            long[] keys={9,1,5,5,-3,12,1};
            Path source=writeInput(dir,keys);
            Manifest m=makeRuns(source,dir,3);
            Manifest loaded=loadRuns(dir);
            verifyRuns(source,dir,loaded);
            Done done=merge(source,dir,16);
            Done verified=verifyDone(dir);
            List<Long> sortedKeys=new ArrayList<>();
            for(Row row:readOutput(dir.resolve("sorted.dat")))
                sortedKeys.add(row.key());
            System.out.println("Input rows: "+m.sourceCount());
            System.out.println("Committed intermediate runs: "
                    +loaded.runs().size());
            System.out.println("Sorted keys: "+sortedKeys);
            System.out.println("Final count/hash verified: "
                    +done.equals(verified));
        }finally{cleanup(dir);}
        verify();
    }
}
~~~

Compile and run command:

~~~bash
javac ExternalRunCompleteness.java
java ExternalRunCompleteness
~~~

**Actual stdout observed when running the program:**

~~~text
Input rows: 7
Committed intermediate runs: 3
Sorted keys: [-3, 1, 1, 5, 5, 9, 12]
Final count/hash verified: true
Exhaustive ordered streams: 364 PASS
Seeded duplicate/extreme cases: 250 PASS
External merge n=10000 buffer=256: PASS
Manifest tamper, missing DONE, fan-in and bad source: PASS
~~~

The JShell verification run displayed a BOM warning during shell startup, yet the program compiled/ran and printed all lines above identically; all checks passed.

## 29. Independent Exhaustive Testing on 364 Small Sequences

The program generates all sequences of lengths n from 0 to 5 over the alphabet:

~~~text
{-1,0,1}
~~~

There are 3^n sequences of length n, totaling:

~~~text
1 + 3 + 9 + 27 + 81 + 243
    = 364.
~~~

Each sequence is processed end-to-end through real source files, run files, manifest, readback, merge, and `DONE`. Independent oracle:

1. Construct the full `(key,originalPosition)` list inside **the test**.
2. Sort the list using comparator `(key,position)`.
3. Read output `sorted.dat` from disk.
4. Compare **the entire `List<Row>`**: no missing, extra, duplicated, or reordered equal-key records.

The suite also confirms the reloaded manifest matches the committed metadata, every run is valid, and `DONE` reads back cleanly. **364 sequences PASS**, covering empty input, single elements, duplicates, and arbitrary input orderings.

## 30. 250 Random Cases and 10,000-Record Stream Testing

With `Random(5202026L)`, the suite generates **250 sequences** of lengths 0 to 60, cycling through:

- Narrow-domain values with heavy duplicates.
- Full 64-bit random `long` values.
- Alternating `Long.MIN_VALUE` and `Long.MAX_VALUE`.
- Descending index sequences.

Buffer capacity varies from 1 to 10, exercising diverse run counts and merge orders. Each run still checks **full output** against the exact oracle. **250 cases PASS**.

The `n=10,000` stress case uses:

~~~text
key[i] = ((i*37) % 101) - 50.
Buffer capacity = 256.
~~~

With heavy duplicate keys totaling 10,000 records, this splits into 40 runs (39 runs of 256 records and a final 16-record run). With `maxFanIn=128`, the program merges directly and checks exact output; **PASS**.

The run count is 40 rather than 39 because `ceil(10000/256)=40`. This test is valuable because many records share identical keys with distinct positions, verifying stability relative to original arrival order.

## 31. Fault Injection: Intentional Failures Must Be Caught

Alongside "happy-path" tests, the program injects faults:

1. **Append to a run after manifest commit:** run SHA-256 mismatches; verification throws `IOException`.
2. **Read `DONE` before completion:** when the stage has not produced final output, `verifyDone` must fail rather than reporting completion.
3. **Append to source after checkpoint:** source hash differs; verification rejects.
4. **Run count exceeds `maxFanIn`:** merge fails fast with `IOException` and emits no `DONE` marker.
5. **Source contains blank line failing `long` parse:** run generation rejects instead of treating the stage as valid.
6. **Buffer capacity equals 0:** API throws `IllegalArgumentException`.

This is **controlled fault injection** inside test-created temporary directories, without altering user data or repository files. Program output reports:

~~~text
Manifest tamper, missing DONE, fan-in and bad source: PASS
~~~

These tests do not replace OS-level crash simulations, page/sector corruption, or distributed storage faults; they verify Java-level invariants under induced error conditions.

## 32. Common Implementation Mistakes

1. **Treating an existing temp file as complete** even when the writer has not closed or committed.
2. **Lacking a manifest**, making it impossible to distinguish a missing run from one never created.
3. **Including `.partial` files in merge inputs** before commit.
4. **Writing the manifest before all runs are ready**, exposing an incomplete stage to readers.
5. **Comparing only total counts**, missing cases where one row dropped and another duplicated.
6. **Comparing output hashes against hashes freshly computed from that same output** without trusted baseline metadata.
7. **Recording run hashes without verifying them before re-reading**.
8. **Trusting declared manifest counts without counting actual rows** in the files.
9. **Skipping sortedness checks on runs**, letting heap merge emit wrong order.
10. **Omitting position tie-breaking**, losing stability on duplicate keys.
11. **Collapsing duplicate keys via a `Set`**, dropping valid records.
12. **Using `int` counts where row totals can exceed 2^31**, causing overflow.
13. **Using `key1-key2` subtraction as a `long` comparator**, causing overflow.
14. **Opening all runs unboundedly**, exhausting file handles or RAM.
15. **Silently skipping a run when opening its file fails**, violating completeness.
16. **Deleting input runs before new output commits**, preventing checkpoint recovery on crash.
17. **Deleting artifacts still referenced by a live checkpoint**, breaking recoverability.
18. **Assuming `ATOMIC_MOVE` flushes data durably to disk**, confusing atomicity with durability.
19. **Assuming hashed manifests defeat malicious tampering** when manifests themselves are unprotected.
20. **Accepting arbitrary file paths from manifests**, creating path traversal vulnerabilities.
21. **Merging runs from two different input versions** without provenance checks.
22. **Appending to output automatically on retries**, duplicating records.
23. **Publishing `DONE` before computing and verifying output count**, declaring completion prematurely.
24. **Failing on empty input**, whereas valid empty output still requires a `DONE` marker.
25. **Confusing full in-RAM test oracles with out-of-memory production pipelines**.
26. **Applying `N_in = N_out` accounting to filter/join stages** without stage-specific equations.
27. **Testing only distinct keys**, missing broken stable sorting.
28. **Omitting tests for `Long.MIN_VALUE`/`MAX_VALUE` and missing/duplicate filenames**, leaving boundary bugs.
29. **Lacking generation/`jobId`/`attemptId` isolation**, letting retries overwrite active results.
30. **Leaving manifest length and artifact count unbounded**, risking RAM exhaustion on huge metadata.
31. **Trusting a file stays immutable after hashing while writers still have access**, creating TOCTOU bugs.
32. **Failing to distinguish retryable vs. fatal errors**, causing infinite retries on corrupt data.
33. **Ignoring temporary disk space and peak usage**, filling storage mid-pass.
34. **Counting lines on a concurrently mutating input without a snapshot**, getting inconsistent reads.
35. **Skipping final readback after rename and `DONE`**, omitting end-to-end validation.

## 33. Practice Exercises

**Exercise 1 — Runs:** Given input `9,1,5,5,-3,12,1` and buffer capacity 3, compute by hand the three runs of `(key,position)` pairs, then trace k-way merge.

**Exercise 2 — Counts:** With N=1000 and run counts 250, 250, 240, 260, check stage counts; explain why concluding completeness still needs further assumptions.

**Exercise 3 — Counterexample:** Construct two multisets with identical counts and valid sorted order yet different contents.

**Exercise 4 — Manifest:** Design a header/`RUN`/`END` format holding version, source digest, and line count; explain how to detect a run omitted from the manifest.

**Exercise 5 — Crash:** Simulate crashing after writing a `.partial` file yet before rename; which artifacts may resume read?

**Exercise 6 — Commit:** Draw the state machine `NEW -> RUNS_READY -> RUNS_VERIFIED -> OUTPUT_READY -> DONE`, specifying which files/manifests must exist in each state.

**Exercise 7 — Durability:** Research the difference between `BufferedWriter.flush`, atomic rename, and `FileChannel.force(true)` on a real filesystem.

**Exercise 8 — Fan-in:** With N=100 million, 1-million-record buffers, and F=10, compute initial runs and minimum merge passes if each pass merges groups of 10.

**Exercise 9 — Stable sort:** Prove comparator `(key,originalPosition)` preserves equal-key arrival order across arbitrary merge passes.

**Exercise 10 — Independent oracle:** For N≤100, sort all `Row`s in RAM and compare every row against merged output.

**Exercise 11 — Fault injection:** Modify one byte in a run while keeping line count unchanged; which check detects it? If the manifest is also edited simultaneously, which checks could pass?

**Exercise 12 — Audit:** Add `sourceVersion` and `jobAttempt` to the manifest and write a rule rejecting mixed versions.

**Exercise 13 — Deletion:** Identify which files may be deleted after `DONE` is verified while preserving operational replay/resume requirements.

**Exercise 14 — ETL filter:** If 10,000 inputs have 100 rejected and 900 filtered, how many outputs must result? Write the accounting equation.

**Exercise 15 — Multi-pass:** Implement merging groups of up to F runs into new runs with a committed manifest **per pass**, never deleting old runs until the next pass is verified.

**Exercise 16 — Zero input:** Explain why a manifest with zero `RUN` lines, an empty `sorted.dat`, and a `DONE` count of 0 is a valid output.

**Exercise 17 — I/O cost:** Given block B and memory M, distinguish CPU time from block transfers in external sorting.

**Exercise 18 — Readback:** Given a `DONE` marker recording count and SHA-256, list what additional checks are needed to verify output sortedness.

## 34. Final Checklist and Conclusion

Before declaring an external-memory processing stage complete, verify:

- **Which source?** Are source version/snapshot and provenance explicitly recorded?
- **How many artifacts did the stage produce?** Does the manifest list all of them with unique names?
- **Are artifacts committed?** Are `.partial` files strictly separated from ready files?
- **Are bytes and contents verified?** Do SHA-256, counts, schemas, sortedness, and operator invariants pass?
- **Where did every record go?** Is there an accounting equation and evidence against dropped/duplicated records?
- **Are fan-in and memory sufficient?** If not, fail fast or plan multi-pass merging.
- **Is final output verified?** Do a `DONE` marker, count/hash readback, and output validity checks pass?
- **What if a crash occurs?** Which files are reusable, which are orphans, and which checkpoint remains valid?
- **What if adversaries or concurrent writers exist?** Are manifests/hashes backed by trusted origins and data immutability?
- **Have failure modes been tested?** Do independent oracles and fault injection test corrupted files, missing `DONE`, mutated sources, and boundary inputs?

**Conclusion:** In external-memory algorithms, managing intermediate results is part of **correctness**, not an afterthought of cleaning up temp files once an algorithm finishes. Manifests tell you which artifacts belong to a stage; counts and SHA-256 catch many failures, yet must pair with **algorithmic invariants and provenance** to establish completeness. Only after artifacts are written, verified, committed, and the final output passes readback can a pipeline safely declare completion. That discipline underpins resilient external sorting, ETL, MapReduce, and large-scale data processing systems.
