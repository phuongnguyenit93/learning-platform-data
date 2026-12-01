# Persisting Configurations, Random Seeds, and Histories to Reproduce Results

A Java system runs load tests on a three-node MongoDB cluster for 45 minutes. After 20 million read/write operations, the tool reports a rare case: the API acknowledged a new record, yet a reader thread received the old value. The engineer clicks "Run again" and sees no error. The first run generated random data, used environment-dependent timeouts, actively induced failover, and ran hundreds of workers. The report only stored "test failed at 02:13". There is no seed, consistency configuration, fault injection point, or per-operation history. The result is noteworthy yet nearly impossible to analyze, verify, or reproduce.

This is the **reproducibility** problem in fault and load testing of NoSQL systems. A test involving randomness, concurrency, and infrastructure faults must persist not only the final assertion, but also **how the workload was generated, the actual environment, the observed ordering of events, and database state evidence**.

This lesson belongs to the **Fault and Load Testing** chapter, **Database No SQL** module. We will design **run manifests, versioned configurations, PRNG seeds, fault injection schedules, invocation/response histories, readback results, and replay evidence packages**. It also distinguishes exact replay from semantically equivalent replay and probabilistic reproduction, applied across Java, JUnit, MongoDB, Cassandra, DynamoDB, Redis, and CouchDB.

> **Principle:** An identical seed does not guarantee identical interleaving, the same replica serving a request, or identical failover timing. Reliable reproduction must combine **controlled inputs, identified environment, sufficiently detailed history, deterministic fault injection points, and invariant checks**.

The configurations and code snippets below are learning examples. Do not run destructive fault injection in production or collect real customer data without dedicated authorization and procedures.

## 1. Three Levels of Reproducibility to Distinguish

| Level | Goal | How can it be guaranteed? |
|---|---|---|
| **Deterministic input replay** | Regenerate the same commands, keys, values, *intended* order, and fault decisions | Persist seed, PRNG algorithm, config, worker mapping |
| **Semantic/causal replay** | Recreate race conditions and causal relationships | Persist history, barriers, failpoints, topology, outcomes |
| **Statistical reproduction** | Observe the failure class at a measurable frequency | Run multiple seeds/schedules, collect probability and confidence |

"100% nanosecond-exact replay" is usually infeasible in a real distributed cluster. OS scheduling, network, thread pools, GC, disk, replication, and cloud scheduling vary. Therefore, the practical goal is to **recreate input data**, **enforce critical fault boundaries**, and **prove or refute an invariant over the observed history**.

## 2. Why Storing Only Result Logs Is Insufficient

A single line:

~~~text
FAIL: stale read observed at 02:13:45
~~~

fails to answer:
- Which client wrote, and which client read?
- What durability/consistency level acknowledged the write?
- Which shard/partition and replica owned the key?
- Did the read start before or after the write completed?
- Was there a failover or network partition in that window?
- Which PRNG generated the test data?
- Did the read query the primary, a follower, or a cache?
- Was the behavior simply an eventual-consistency read model working as designed?
- Did a timeout leave the commit state uncertain?
- Did TTL or a background job delete the record?

A proper report requires **configurations, operation history, fault injection logs, oracles, and environment metadata**.

## 3. Evidence Package for a Single Run

~~~mermaid
flowchart TD
    RUN["Run ID"] --> CONF["Effective config + versions"]
    RUN --> SEED["Master seed + derived streams"]
    RUN --> DATA["Fixture/snapshot references + checksums"]
    RUN --> HIST["Operations: invoke / complete / unknown"]
    RUN --> FAULT["Fault decisions, trigger, actual outcomes"]
    RUN --> ENV["Topology, engine, driver, system state"]
    RUN --> METRICS["Latency, QPS, lag, errors, resources"]
    RUN --> ORACLE["Invariant checks + final state"]
    CONF --> PACK["Reproducibility package"]
    SEED --> PACK
    DATA --> PACK
    HIST --> PACK
    FAULT --> PACK
    ENV --> PACK
    METRICS --> PACK
    ORACLE --> PACK
~~~

The run ID itself must be unique so retries do not overwrite each other's artifacts. Seeds **can be identical** to reproduce inputs; run IDs **should differ** between two runs to avoid colliding with prior data.

## 4. A Self-Contained Run Manifest

~~~yaml
run:
  id: "nosql-fault-20261114-001"
  suite: "lost-reply-and-failover"
  owner: "database-test-team"
  startedAtUtc: "2026-11-14T09:00:00Z"
  status: "FAILED"
environment:
  isolation: "ephemeral-test-cluster"
  databaseEngine: "mongodb"
  engineVersion: "record-actual-version"
  driverVersion: "record-actual-java-driver"
  javaRuntime: "record-exact-vendor-and-build"
  topologyRevision: "cluster-spec-hash"
  configDigest: "sha256-of-effective-config"
  schemaRevision: "schema-git-commit"
  testCodeCommit: "test-suite-git-commit"
workload:
  model: "open-loop"
  workerCount: 32
  targetLogicalOpsPerSecond: 2000
  durationSeconds: 900
  operationMix: {read: 70, create: 10, update: 15, delete: 5}
  masterSeed: "0x4D595DF4D0F33173"
  randomAlgorithm: "documented-prng-and-implementation"
faults:
  scheduleReference: "fault-schedule.jsonl"
  failurePoints: ["AFTER_WRITE_ACK_BEFORE_REPLY", "REPLICA_RESTART"]
artifacts:
  inputFixtureDigest: "sha256-fixture-bundle"
  historyReference: "history.jsonl"
  oracleReference: "invariants.json"
  metricsReference: "metrics-summary.json"
  checksumManifest: "artifact-checksums.json"
~~~

This is an **illustrative schema**, not a configuration file for a specific tool. Every reference must resolve to a real artifact with appropriate read permissions and retention. Do not store passwords, raw tokens, or customer payloads in the manifest.

## 5. Persist Effective Configuration Instead of Only Base Config Files

A system may layer configuration:
~~~text
defaults.yaml
  -> staging.yaml
  -> environment variables
  -> command-line overrides
  -> runtime feature flags
  -> service-discovery config
~~~

If only `defaults.yaml` is saved, someone re-running the test cannot tell **which values were actually in effect**.

Publish:
- Effective config after resolving precedence.
- Origin and timestamp of overrides for critical fields.
- Timeout, retry, durability, and read/write concern values.
- Flags, operation mix, concurrency, and pacing.
- References to secrets rather than raw secret values.
- Digests of the config artifact and the executed binary/program.

A recorded configuration must reflect **the state at test time**, without being overwritten by subsequent file edits.

## 6. NoSQL Configuration Details to Capture Specifically

| Category | Fields to store or reference |
|---|---|
| Engine | Edition, server version, feature compatibility, storage engine |
| Replication | RF, replica set membership, voters, shards, regions, racks |
| Consistency | Read/write concern, consistency level, read preference, transaction options |
| Durability | Journal/WAL, persistence, acknowledgement policies |
| Network | TLS/mTLS, proxy behavior, timeout values, retry layers |
| Driver | SDK/driver version, pool sizes, retry settings, topology discovery |
| Data model | Schema/index revisions, shard/partition keys, TTL/retention |
| Workload | Distribution, key popularity, read/write mix, think time, rate model |
| Faults | Trigger, target, duration, profile, recovery policy |
| Environment | CPU/RAM/disk, region/AZ, container image, deployment digest |

These fields are especially critical when outcomes depend on leader election, replica lag, read preferences, or partition tolerance.

## 7. Version the Test Code Too

With the same seed and config, newer test code might:
- Use a different key-generation algorithm.
- Change the order of PRNG calls.
- Change timeouts.
- Treat `UNKNOWN` as `FAILED`.
- Drop an assertion.
- Change schema serialization.
- Add retries at the gateway or driver.

Record:
- Commit hashes of the test harness and application.
- Version/package digest of the workload generator.
- Dependencies/lockfile.
- JDK vendor + build.
- Container image digests.
- Migration/index definitions.
- Version of the history-checking tool.

**A `latest` tag is insufficient to recreate a past run.** Artifacts should be pinned by version or immutable digest.

## 8. Configuration That Changes at Runtime

During a run, a cluster may change:
- Leader/primary.
- Healthy replica count.
- Autoscaling targets.
- Rate limits.
- Feature flags.
- Dynamic retry policies.
- Storage capacity.
- Network routing.

A start-of-run manifest does not tell the whole story. Record **config-change events** and topology snapshots throughout the run, including timestamps and sources. A configuration change while a fault is active can be the decisive factor.

## 9. What Is a Random Seed?

A **pseudorandom number generator** (PRNG) transforms a seed into a sequence of values:

\[
r_0,r_1,r_2,\ldots=\operatorname{PRNG}(\text{seed},\text{algorithm})
\]

If the algorithm and consumption pattern stay unchanged, the same seed produces the same sequence.

Uses in testing:
- Selecting keys and operations.
- Choosing payload sizes.
- Deciding which client issues the next request.
- Picking relative timing for fault injection.
- Selecting distribution skew/hot keys.
- Generating synthetic data.

**A seed does not encode the execution schedule of the network or database.** You must also record the PRNG algorithm/version, generator scope, and mapping to logical actors.

## 10. One Seed Is Insufficient If the Algorithm Changes

Example:

~~~text
Run A: seed=42, java.util.Random.
Run B: seed=42, SplittableRandom.
~~~

There is no reason to expect the two number streams to match. Even within the same library, changing versions or how `nextInt`/`nextLong` is called alters the consumed sequence.

Therefore, store:
- Seed in unambiguous form (decimal, hex, and signedness).
- PRNG algorithm/implementation.
- Range/distribution mapping method.
- Number of PRNG streams.
- Child-seed derivation rules.
- Test code commit.

To guarantee exact input replay even after the generator changes, persist the **generated operation list or input trace** in addition to the seed.

## 11. Use a Dedicated PRNG per Logical Worker

Bad for reproducibility:

~~~java
Random shared = new Random(masterSeed);
// 32 threads concurrently contend on shared.nextInt().
~~~

Even if the PRNG is thread-safe, **which thread consumes which value** can vary. Worker A this run receives the number Worker B consumed last run.

Better:
- Derive seeds from a stable `workerId`.
- Give each worker its own generator instance.
- Never share a mutable generator across threads.
- Define a deterministic mapping from worker → key range/operation stream.
- Record worker count and mapping, since changing worker count alters the workload.

Example:
~~~text
masterSeed = S
seed(worker_0) = derive(S, "workload", 0)
seed(worker_1) = derive(S, "workload", 1)
seed(worker_2) = derive(S, "workload", 2)
~~~

The derivation function should remain stable across versions and domain-separated; do not rely on `hashCode` without a clear contract.

## 12. Separate Randomness for Data, Load Schedule, and Faults

If the workload generator and fault injector share **the same generator in call order**, adding a single `nextInt` call to pick a payload shifts the entire fault schedule.

Separate streams:
~~~text
seedData     = derive(masterSeed, "data")
seedWorkload = derive(masterSeed, "workload")
seedFaults   = derive(masterSeed, "faults")
seedJitter   = derive(masterSeed, "jitter")
~~~

This way, changing payload generation minimally disturbs the fault schedule. In distributed tests, separate further by `workerId` and `faultClass`.

## 13. Java: Creating Number Streams for Workers

Example:

~~~java
import java.util.SplittableRandom;

public final class WorkerRandom {
    private static final long SALT = 0x9E3779B97F4A7C15L;

    public static SplittableRandom forWorker(
            long masterSeed, int workerId) {
        long derived = mix64(masterSeed ^ SALT ^ workerId);
        return new SplittableRandom(derived);
    }

    private static long mix64(long z) {
        z = (z ^ (z >>> 30)) * 0xbf58476d1ce4e5b9L;
        z = (z ^ (z >>> 27)) * 0x94d049bb133111ebL;
        return z ^ (z >>> 31);
    }
}
~~~

This illustrates a derivation algorithm whose version is implicitly tied to source code. Each run must save **test code digest and JDK runtime**, not just `masterSeed`. Use a separate cryptographic RNG for real secrets/tokens; a test generator is not a security key-generation tool.

## 14. Randomness Should Not Ambiguously Determine Identity

Suppose two runs with the same seed generate `order-101`, but the first run was not cleaned up properly. The second run may hit duplicates and behave differently.

Separate:
- `runId`: unique per execution.
- `logicalOperationId`: identifies the order of business intent within the run.
- `businessRecordId`: can include test namespace and operation ID.
- `attemptId`: identifies each transport retry.
- `seed`: reproduces random choices.

Example:
~~~text
runId = run-20261114-002
operationId = run-20261114-002-worker3-op44
attemptId = run-20261114-002-worker3-op44-attempt2
~~~

When comparing two replays, analysis tools can map the logical operation ID back to `worker3-op44`, while persisted records stay isolated per run or cleanly reset.

## 15. The Seed Must Be Saved **Before** or Immediately at Run Start

If the test fails due to a JVM crash, a logger that prints the seed only at shutdown loses critical information.

Follow this sequence:
1. Generate or accept the seed.
2. Persist the run manifest.
3. Confirm the manifest is saved.
4. Generate the dataset and fault schedule.
5. Start the workload.
6. Stream history and checkpoints.
7. Finalize/close the evidence package even on failure.

The seed does not always need to be fixed. You can choose a fresh seed each run to broaden coverage, provided **the chosen seed is printed/saved** to the report upfront.

## 16. Input Generation Must Be a Versioned Contract

Storing only:
~~~yaml
seed: 42
readRatio: 0.8
~~~

does not specify whether keys are chosen uniformly, Zipf-like, via a hotspot window, or weighted by tenant.

Also persist:
- Keyspace size and partitioning.
- Distribution type, parameters, and generator version.
- Read/write operation weights.
- Value sizes, nesting, and array lengths.
- TTL distribution.
- Per-worker pacing/think time.
- Duration, operation count, or termination condition.
- Retry generator behavior.
- Intentionally injected edge cases.

NoSQL load is heavily influenced by key distribution; the same QPS under a different hot-key distribution can yield drastically different p99 latencies.

## 17. Open-Loop and Closed-Loop Are Two Different Workloads

**Open-loop:** issues commands at the intended arrival rate, largely independent of response time.

**Closed-loop:** each worker waits for its current operation to finish before generating the next.

A manifest must record the model:
~~~yaml
load:
  model: "open-loop"
  arrivalProcess: "poisson"
  requestedLogicalOpsPerSecond: 3000
  maxInFlight: 800
  durationSeconds: 600
~~~

In closed-loop, when the server slows down, load generation slows down too, masking overload. In open-loop, generator queues/in-flight requests must be bounded so the generator itself does not become the bottleneck. To reproduce either fairly, record **offered vs completed throughput**.

## 18. Theoretical Schedule vs Actual Schedule

The generator may plan:
~~~text
op1 scheduled at t=10ms
op2 scheduled at t=12ms
op3 scheduled at t=14ms
~~~

Yet the actual Java runtime sends:
~~~text
op1 invoked at 10.5ms
op2 invoked at 20.2ms (GC pause)
op3 invoked at 20.4ms
~~~

When analyzing p99 and races, **actual send timestamps** reflect the load the server actually received. Record:
- Scheduled offset.
- Actual invoke monotonic offset.
- Queueing delay inside the generator.
- In-flight count.
- Completion offset.
- Deadline/timeout.
- Retry attempts.

Replaying only the scheduled plan may fail to reproduce the actual schedule because of differing GC/OS pauses.

## 19. Fault Schedule Must Describe Decisions and Execution

A fault injector may choose:
~~~text
At planned t=60s: kill follower node B for 20s.
At planned t=150s: drop replies for 3% writes.
~~~

Record both **planned** and **observed**:
- When was the fault decision made?
- When was the control command sent?
- Which node received/applied it?
- Did the controller verify it took effect?
- When did recovery start/end?
- Did infrastructure trigger any unplanned failover?

An entry `fault=network partition at 60s` is insufficient if the actual partition only formed at 65s or never formed at all.

## 20. Prefer Event-Triggered Faults over Arbitrary Sleeps

Testing a commit-boundary fault:

~~~text
Create op-17.
Server confirms the business write committed.
Test hook right after commit blocks the response.
Client receives timeout.
~~~

This trigger point is far more deterministic than:
~~~text
sleep 100ms
kill random server
~~~

because 100 ms may land before or after commit depending on load. To reproduce a **post-commit, pre-response** fault, use a hook tied to the corresponding milestone; if only a raw network drop happens, the outcome may remain UNKNOWN and must be recorded as such.

## 21. Fault Plan and Fault History Are Two Distinct Artifacts

**Plan**:
~~~json
{
  "faultId": "f-17",
  "type": "DROP_RESPONSE",
  "trigger": {"afterMilestone": "WRITE_DURABLE", "operationId": "op-17"},
  "maxApplications": 1
}
~~~

**Actual history**:
~~~json
{
  "faultId": "f-17",
  "event": "FAULT_APPLIED",
  "operationId": "op-17",
  "actualTarget": "api-node-2",
  "milestone": "WRITE_DURABLE",
  "effective": true,
  "controllerSequence": 81
}
~~~

If a failpoint was never triggered, report `NOT_TRIGGERED` instead of silently assuming the test covered that failure mode.

## 22. What Minimum Data Does an Operation History Need?

For each **logical operation**, record:
- `runId`, `operationId`, `actorId`, `attemptId`.
- Operation type: `read`, `create`, `update`, `delete`, `conditionalWrite`.
- Logical key/resource token per policy.
- Inputs or canonical digest/fixture reference.
- Invocation start time.
- Completion/failure/timeout/UNKNOWN time.
- Response value or digest/typed result.
- Error class/code and retry reason.
- Source version/transaction reference if available.
- Target node/shard/region when reliably observable.
- Consistency/durability options.
- Correlation/trace IDs.

Design the schema to distinguish **one command with multiple attempts** from **multiple logical commands**.

## 23. Record Invocations and Completions Separately

A JSON Lines history:

~~~json
{"seq":1,"type":"invoke","opId":"op-17","actor":"client-2","fn":"write","keyToken":"k7","value":2,"monoNs":100000}
{"seq":2,"type":"invoke","opId":"op-18","actor":"client-3","fn":"read","keyToken":"k7","monoNs":110000}
{"seq":3,"type":"complete","opId":"op-17","outcome":"ok","monoNs":120000}
{"seq":4,"type":"complete","opId":"op-18","outcome":"ok","result":1,"monoNs":130000}
~~~

This example shows two **overlapping** operations: the read began before the write completed, so returning `1` can be valid under certain consistency contracts. You cannot conclude a stale read from completion order alone.

JSONL works well for append/streaming and mid-run process crashes; an invocation missing a completion must remain **pending/unknown**, never backfilled as failure.

## 24. History with Timeouts and Ambiguous Commits

~~~json
{"type":"invoke","opId":"op-21","attemptId":"a1","fn":"insert","keyToken":"k9","monoNs":2000}
{"type":"fail","opId":"op-21","attemptId":"a1","code":"CLIENT_TIMEOUT","outcome":"UNKNOWN","monoNs":5000}
{"type":"invoke","opId":"op-21","attemptId":"a2","fn":"insert","keyToken":"k9","monoNs":7000}
{"type":"complete","opId":"op-21","attemptId":"a2","outcome":"REPLAYED_COMMITTED","monoNs":9000}
~~~

Attempt `a2` succeeding on replay does not immediately prove whether `a1` committed unless the server idempotency record is checked. A separate oracle must record:
- Operation record.
- Business effect count.
- Durability/read consistency of the verification read.
- External side effects.

Client history describes **what was observed**, not automatically the internal server state.

## 25. History Must Preserve Causality and Per-Client Order

At minimum:
- `client-1` executing op A then op B retains program order.
- A retried request must link via `retryOf` or share `logicalOperationId`.
- Fault events must link to the relevant operation or target.
- Invoke/complete states must not be decoupled during aggregation.
- Unfinished requests must not be lost when a test is killed.

If after reading its own write, a client issues another read, that **happens-before** relationship can be essential for verifying session guarantees.

## 26. Wall Clock vs Monotonic Clock

**Wall clock** helps correlate with operational logs and external events, but can jump on NTP adjustments or drift across hosts.

**Monotonic clock** is suited for measuring durations and ordering within a single process.

In Java:
~~~java
long startNs = System.nanoTime();
performOperation();
long elapsedNs = System.nanoTime() - startNs;
~~~

Do not use `System.currentTimeMillis()` for precise latency measurement when clocks can be adjusted. However, **`nanoTime()` values from two different JVMs must not be assumed to share the same origin**; use sequences/correlation and clock-sync telemetry when aggregating across hosts.

## 27. Why Timestamps from Two Nodes Cannot Prove Global Order

~~~text
Node A clock = actual + 25ms.
Node B clock = actual - 20ms.
~~~

Two events occur in one real order while log timestamps reverse them. Persist:
- Host identity and wall timestamp.
- Per-process monotonic offsets.
- Clock sync/offset metrics.
- Client request/response intervals.
- Engine-trusted sequences or commit positions.
- Trace/span correlation where useful.

Do not sort all database writes by timestamps from multiple nodes and call that a **global total order**.

## 28. History Must Preserve Concurrency Instead of Forcing Fake Order

A test log like:
~~~text
1. W1 success
2. W2 success
3. R1 success
~~~

may reflect **logger flush order**, not invocation order. If the three operations overlapped, results depend on interleaving.

A history for consistency analysis must represent intervals:
~~~text
W1: [invoke 10, complete 80]
W2: [invoke 20, complete 40]
R1: [invoke 50, complete 70]
~~~

From this we know W2 completed before R1 was invoked, while W1 had not yet completed when R1 started. That information cannot be recovered if only completion lines are logged.

## 29. Linearizability and History Conditions

In a complete history, if operation A **completes before** B begins, any valid linearization must place A before B. For overlapping operations, a checker can search for compatible orderings.

Example for a register initially holding `0`:

~~~text
write(1): invoke t=10, complete t=20
read():   invoke t=30, complete t=40 -> 0
~~~

If both succeeded and targeted the same object under a linearizable contract, this history is **invalid** because the read started after the write completed yet returned the old value.

However, if the read queried an eventual follower under an eventual-consistency contract, that result may not be a bug. Therefore, the artifact must record **the expected consistency model**, not merely the history.

## 30. UNKNOWN Operations in History

Suppose:
~~~text
write(1) invoke -> timeout, commit UNKNOWN
read() -> 1
~~~

The write may have committed. You should not treat the write as failed and falsely flag the system as non-linearizable.

Checkers/analysts evaluate histories with incomplete operations according to a declared policy; sometimes they must reconcile against a durable operation ledger or consider both commit possibilities.

**Do not "fix" a history by inserting synthetic completion successes to make graphs look clean.** Keep the raw original alongside separate inference/reconstruction findings with provenance.

## 31. A Minimal History May Not Be Enough for All Invariants

Consider a bank-like ledger or inventory:
- A single stock reservation may touch two keys.
- A transaction may span multiple mutations.
- An HTTP request may succeed while its outbox event is not yet published.
- A cache read may be eventual.

Model accurately:
- Register, set, counter, or queue semantics.
- Atomic transactions/groups if applicable.
- Per-operation idempotency.
- Business postconditions.
- Read visibility and replica roles.
- Downstream events/side effects.

Each checker is meaningful only within **the scope of the model it actually evaluates**.

## 32. Checking Invariants Beyond Request/Response History

Example invariants:
~~~text
No duplicate order per logical checkout.
Inventory never negative after committed reservations.
Every acknowledged order has one durable operation record.
No deleted customer document reappears after final barrier.
No access across tenant boundaries.
No missing committed outbox event.
~~~

Proving these may require:
- Durable readback from the authoritative store.
- Unique index/transaction checks.
- Replica catch-up/convergence per policy.
- Consumer inbox/outbox state.
- Final aggregate counts/checksums.
- Audits and independent event sources.

**History tells you what clients observed; the oracle tells you the resulting business state.** Keep both.

## 33. Sampling Can Break Correctness Verification

For SLO metrics, sampling request traces can suffice to estimate latency. But for checking **linearizability or at-most-once effects**, dropping some writes can cause the checker to reach wrong conclusions.

Separate:
- Statistically aggregated/sampled metrics.
- Sampled diagnostic traces.
- **Full correctness history** within the workload/key scope passed to the checker.
- If full capture is impossible, explicitly bound the checked scope and make no claims stronger than the evidence.

Prefer running correctness checks at a smaller workload scale with 100% capture rather than randomly sampling history and declaring "zero bugs".

## 34. Storing History When Operation Counts Are Massive

With millions of operations:
- JSONL can be block-compressed.
- Partition by worker/epoch and attach sequence numbers.
- Use a versioned binary schema when needed.
- Offload to object storage with integrity checks.
- Maintain metadata/indexes to retrieve by `opId`, `keyToken`, or fault window.
- Record checksum/byte length for every segment.
- Flush bounded buffers and track `historyEventsDropped`.
- Define behavior when disk fills or collectors go down.

If the history writer drops events while the database fails, the test report must mark **INCOMPLETE**, never treating a partial history as whole.

## 35. Instrumentation Also Affects Outcomes

Writing every event synchronously to disk can:
- Increase latency.
- Alter thread scheduling.
- Mask race conditions.
- Increase GC and I/O pressure.
- Become the bottleneck before the database.

Best practices:
- Use appropriately sized bounded async buffers.
- Preallocate/rotate files when needed.
- Avoid logging full payloads for every op.
- Store compact structured events.
- Measure observer overhead.
- Track dropped records/gaps.
- Offer a smaller full-capture correctness mode alongside a larger metric-focused performance mode.

**Observing a system can alter its behavior**, so record the instrumentation level in the manifest.

## 36. Input Data Snapshots Are Part of the Seed

If you use seed `42` on a one-million-product dataset in run 1 and a two-million-product dataset in run 2, results are not equivalent.

Persist:
- Fixture generator version.
- Fixture seed.
- Schema/index/validator definitions.
- Keyspace size and data distribution.
- Snapshot/backup reference.
- Counts/checksums per collection/partition.
- Initial TTL state.
- Tenant distribution.
- Encryption/permissions configuration.
- Initial pre-run data mutations.

**Synthetic fixtures** help protect privacy and simplify resets. A consistent snapshot from an authoritative source is preferable to an ad-hoc export taken mid-write.

## 37. Reproducing Bugs Starts from a Clean Environment

A reproducible run requires:
1. Provisioning a test cluster with a defined topology.
2. Restoring the fixture/snapshot or generating deterministic inputs.
3. Verifying schema/indexes/roles/TTL.
4. Resetting queues, caches, and CDC consumers in the test scope.
5. Verifying the cluster is stable before starting.
6. Writing the manifest and seed.
7. Running the workload + fault controller.
8. Closing/syncing histories.
9. Running readback/consistency oracles.
10. Cleaning up and preserving retention-approved evidence.

Re-running on leftover data from a prior run can cause retries to hit duplicate keys or expired TTLs unrelated to the original bug. Explicitly record **clean replay** vs **stateful continuation**.

## 38. Workload Digests and Fixture Digests

Example:
~~~text
configSha256 = H(canonicalEffectiveConfig)
fixtureSha256 = H(canonicalFixtureManifest)
workloadSha256 = H(canonicalLogicalOperations)
faultPlanSha256 = H(canonicalFaultPlan)
historySha256 = H(historySegments)
~~~

Digests help detect accidental artifact tampering and verify whether two runs shared identical inputs. However:
- A digest does not prove correctness.
- Hashing an object does not anonymize it.
- Canonicalization must be deterministic.
- An attacker able to alter all artifacts could recompute hashes; signed manifests or immutable storage may be needed depending on the threat model.

Do not place raw secrets inside a "hashed" test bundle and assume it is safe to distribute.

## 39. Java: Persisting Seed and Effective Config Early

Skeleton example:

~~~java
record RunSettings(
    String runId,
    long masterSeed,
    int workerCount,
    int durationSeconds,
    String workloadModel,
    String testCodeRevision
) {}

void startTest(RunSettings settings, ArtifactWriter artifacts) {
    artifacts.persistManifestDurably(settings);

    for (int workerId = 0; workerId < settings.workerCount(); workerId++) {
        // Each worker is assigned a PRNG based on a stable ID.
        launchWorker(workerId,
            WorkerRandom.forWorker(settings.masterSeed(), workerId));
    }
}
~~~

`ArtifactWriter` and `launchWorker` are illustrative abstractions. In a real implementation, confirm the manifest persisted before dispatching workload, and record effective environment/driver settings once database connections are established.

## 40. Java: Event Recorder for History

~~~java
record OperationEvent(
    String runId,
    String operationId,
    String attemptId,
    String clientId,
    String phase,
    String operation,
    String keyToken,
    long monoNanos,
    String outcome
) {}

void invoke(
    HistorySink sink,
    String runId,
    String opId,
    String attemptId,
    String keyToken
) {
    sink.append(new OperationEvent(
        runId, opId, attemptId, "client-1",
        "INVOKE", "READ", keyToken,
        System.nanoTime(), "PENDING"
    ));
}
~~~

Extend the schema with input/result representations and concurrency/version/consistency context when actually checking linearizability. `System.nanoTime()` is comparable only within the same process; across multiple clients, do not merge timestamps into a single global clock.

## 41. A "Failed" History Must Not Be Altered After Oracle Readback

Example:
~~~text
Original history: Client timeout.
Subsequent oracle: Business row exists.
~~~

Store it like this:
~~~json
{
  "logicalOperationId": "op-17",
  "clientOutcome": "TIMEOUT",
  "serverOutcomeAtResponseTime": "UNKNOWN",
  "laterReconciliation": {
    "observed": "RECORD_EXISTS",
    "readConsistency": "authoritative-read",
    "observedAt": "later-time"
  }
}
~~~

Do not overwrite `clientOutcome` with `SUCCESS`, because doing so erases evidence that the timeout occurred. The very bug needing reproduction may **depend on response ambiguity**.

## 42. JUnit: Exposing Seed and Replay Command on Failure

~~~java
@Test
void randomCommandsPreserveInvariant() {
    long seed = Long.getLong("test.seed", 42L);
    System.out.println("REPLAY_SEED=" + seed);

    SplittableRandom random = new SplittableRandom(seed);
    TestModel model = new TestModel();

    for (int i = 0; i < 1000; i++) {
        int operationType = random.nextInt(3);
        model.applySyntheticOperation(operationType);
        assertTrue(model.invariantHolds(),
            "seed=" + seed + ", step=" + i);
    }
}
~~~

This is a unit-model example. `TestModel` is a placeholder class, not runnable as-is without an implementation. An integration test must also persist **config, fixture, fault plan, and operation history**, not merely print the seed to `System.out`.

## 43. Property-Based Testing and Shrinking

Instead of running only fixed seeds:
- Explore multiple seeds.
- Generate bounded command sequences.
- Check invariants after each step or after convergence.
- On failure, save the seed and full input/history.
- Shrink the failing sequence (**shrinking**) to find the minimal operations/clients/faults.
- Re-run the minimized case with exact hooks/barriers.

Example:
~~~text
Original: 20,000 operations, 16 workers, 3 network faults.
Minimized: 2 writes to the same key + 1 response drop.
~~~

A minimized case helps expose races, but it is **not automatically equivalent** to the original if execution schedules and database state changed. Preserve both the original history and the shrinking steps.

## 44. Fault Schedules Should Align with Causality

A time-based failpoint:
~~~text
At t=120s, disconnect primary.
~~~

may fail to reproduce the bug if the target write already finished before t=120s.

An event-based failpoint:
~~~text
When operation op-44 reaches AFTER_COMMIT_BEFORE_RESPONSE:
  drop its response exactly once.
~~~

has much higher reproducibility because it locks onto a milestone. Combine:
- Clock-relative faults for stress.
- Event-triggered faults for root-cause reproduction.
- Inter-client barriers to create concurrency windows.
- Confirmed fault-applied records.
- Automatic recovery/cleanup.

Do not use hooks in production without dedicated scope and approval.

## 45. History Scenario with Two Competing Writes

Suppose key `balance` starts at `100`:

~~~text
Client A: read 100
Client B: read 100
Client A: write 90
Client B: write 80
Final: 80
~~~

If business logic expects subtractions of 10 and 20, the right outcome may be `70`; this is a **lost update**.

To reproduce:
1. Initialize fixture `balance=100`.
2. Use a barrier forcing both A and B to read before writing.
3. Have A write then B write, or swap in a controlled manner.
4. Record expected revision/conditional writes.
5. Verify final state alongside audit/operation effects.
6. With CAS, one update must conflict and retry against the new state per business rules.

A seed merely choosing "A and B are the two writers" does not guarantee they read the same state. **Barriers control the required contention window.**

## 46. Reproducing Post-Commit Timeout Bugs

~~~text
1. Test generates a stable operationId.
2. Server receives command.
3. Database commits under configured write concern.
4. Hook confirms commit milestone.
5. Proxy blocks the returning response.
6. Client records TIMEOUT/UNKNOWN.
7. Retry with the same operationId.
8. Oracle verifies exactly one business effect.
~~~

The evidence package must include:
- Stable IDs.
- Fault-applied event at step 5.
- Commit/result evidence at step 4.
- Per-attempt request/response history.
- Readback and side-effect counts.
- Durability/consistency configuration.
- Replay command and prerequisites.

Do not assume success simply because the retry returned `200`; verify **order count, inventory, payment, and outbox** whenever the workflow triggers those effects.

## 47. Reproducibility During Failover

When testing primary/follower failover, capture:
- Replica/voter topology prior to fault.
- Target node stopped/restarted and effective timestamps.
- Lag and source commit position.
- Election/leader-change events.
- Write acknowledgement mode.
- UNKNOWN write outcomes.
- Client reconnect/server selection behavior.
- Post-recovery state.

If one run had heavy follower lag while the next had all replicas caught up, differing results may stem from **different preconditions**, not test flakiness.

## 48. MongoDB: What to Persist for Reproduction

Beyond general artifacts:
- MongoDB server and driver versions, replica set/sharded cluster topology.
- Read concern, write concern, read preference, retryable writes/transactions config.
- Collection validators and index definitions.
- Shard key/placement if applicable.
- Oplog/change stream retention, opaque resume tokens.
- Primary step-down/failover timeline and replication lag.
- Transaction labels/operation IDs and response errors.
- Query shapes and read/write results sufficient for the checker.

Do not log raw credentials or full PII documents in history. Use synthetic fixtures or authorized references when reconciliation is needed. A `resume token` lets you resume streams per MongoDB's contract; **it is not a source revision or global timestamp**.

## 49. Cassandra: What to Persist for Reproduction

Cassandra requires:
- Keyspace/table schemas, partition/clustering key definitions.
- Datacenter/rack topology, replication strategy/RF.
- Per-query consistency level.
- Coordinator/replica health and observable lag.
- Client timeouts, retries, and speculative execution settings.
- Compaction/repair/tombstone conditions.
- Timestamp semantics and client-supplied timestamps if used.
- LWT/conditional operation outcomes and concurrency.
- Node restart/network partition schedule.

A `WriteTimeout` does not prove a write failed to apply. When observing state across different replicas, record **query consistency and target/replica read context** to interpret outcomes.

## 50. DynamoDB: What to Persist for Reproduction

For DynamoDB, record:
- Table/index schemas and status.
- Region/account scope, capacity mode, autoscaling.
- SDK version, request timeouts, and retry settings.
- Read consistency flags, conditional expressions, transaction options.
- Capacity consumption, throttle events, and hot partitions (from available telemetry).
- Streams configuration/checkpoints and TTL policy if relevant.
- Fault proxy/client-layer injection details, since operators do not control underlying storage nodes in a managed service.
- Request/operation identity, response/error codes, and final table state.

Do not claim to reproduce internal replica scheduling of a managed service; focus on **observable contracts**, workload, and controllable fault points.

## 51. Redis: What to Persist for Reproduction

Redis behavior depends heavily on:
- Standalone/Sentinel/Cluster topology.
- Master/replica/slot assignment.
- RDB/AOF persistence configuration.
- Replication, failover, memory/eviction, and TTL.
- Redis version, client version, connection pool settings.
- Command mix: GET/SET/INCR/Lua/transactions.
- Network/disconnect/response-drop schedule.
- Key serialization, namespace, hot-key distribution.
- Whether Redis serves as a cache or authoritative state.

A successful `INCR` whose reply is dropped and then retried can double-increment the counter; replay must carry the same logical operation identity rather than re-issuing a raw command under a fresh ID.

## 52. CouchDB: What to Persist for Reproduction

CouchDB involves revisions, conflicts, and `_changes` feeds, so record:
- Document/design document versions.
- Replication topology and checkpoints.
- Revision IDs/conflict resolution behavior.
- `_changes` sequence values as opaque cursors per contract.
- Delete/purge semantics.
- Client retries and update conflict responses.
- Database security policies.
- Replication pause/resume timestamps.
- Conflict sets before/after the run.

A current document looking valid does not prove there are no conflicting revisions or missed updates during replication.

## 53. Traces, Metrics, and History Serve Different Roles

| Data | Purpose | Reproducibility caveat |
|---|---|---|
| **Correctness history** | Analyze operations, invariants, overlaps | Needs full coverage within test scope |
| **Distributed traces** | Show request paths and per-tier latency | Often sampled, may miss spans |
| **Metrics** | QPS, p99, errors, lag, CPU, retry amplification | Usually lacks per-op detail |
| **Database diagnostics** | Slow queries, failovers, replication, locks/queues | Engine/version dependent |
| **Audit trail** | Who changed config, enabled failpoints, granted access | Needs separation from test noise |
| **Run manifest** | Identifies inputs and environment | Does not describe exact actual runtime schedule |

A spiked p99 graph cannot reproduce a race condition; a complete operation history still cannot explain a CPU/disk bottleneck without system metrics.

## 54. Link Artifacts Using Stable IDs

Attach:
~~~text
runId
logicalOperationId
attemptId
actorId
faultId
traceId
databaseOperationReference
aggregateVersion
historySegmentId
~~~

Do not:
- Use `traceId` as authorization proof.
- Use a broker offset as `logicalOperationId`.
- Use shard-local sequences to infer global ordering.
- Use raw email/customer ID as a metric label.
- Change `operationId` when retrying the same business intent.

With shared IDs, an investigator can trace from invariant failure → operation history → fault window → traces/database diagnostics → final state.

## 55. Retention and Security of Reproducibility Packages

Histories can contain sensitive data:
- User-linked keys.
- Tenant resource identifiers.
- Response bodies.
- Query literals.
- Accidentally logged tokens/credentials.
- Internal topology/hostnames.
- Record snapshots and backups.
- Access logs of test identities.

Policies should:
- Prefer synthetic data.
- Allowlist fields and tokenize keys within needed scope.
- Never log secrets or raw PII.
- Encrypt in transit and at rest.
- Restrict read/export access.
- Apply different retention for failed-run evidence vs routine successful runs.
- Assign owners and deletion/hold expirations.
- Audit access/exports of sensitive failure packages.
- Track copies across tickets, chats, object storage, and backups.

**Bug reproduction is never an excuse to retain all customer data indefinitely.**

## 56. Cost Optimization Without Losing Evidence

You can apply:
- Successful runs: keep manifest, aggregate metrics, and sampled diagnostics per policy.
- Failed runs: keep full history/fault window plus surrounding context.
- Correctness checks: retain complete history for the keys/operations used in assertions.
- Use compression and versioned binary/JSONL chunks.
- Index by time range/`opId`/`keyToken`/`faultId`.
- Omit full payloads when typed values or fixture refs suffice.
- Keep large snapshots only for approved reproduction needs.

**Do not truncate operations preceding the failure window if they affect current state.** An assertion failing late in a test may originate from an update minutes earlier.

## 57. Run-to-Run Comparison Report

A comparison table:

| Component | Run A (failed) | Run B (replay) | Conclusion |
|---|---|---|---|
| Master seed | Same | Same | Random inputs reproducible |
| PRNG/generator version | Same | Same | Intended choices match |
| Fixture hash | Different | Different | Not a replay of identical state |
| DB/driver version | Same | Same | No drift at this layer |
| Pre-fault replication lag | 200 ms | 0 ms | Preconditions differ |
| Fault applied milestone | After commit | Before commit | Target fault boundary not reproduced |
| Error rate | 2% | 0% | Observation only |
| Invariant violation | Yes | No | Must investigate root differences |

Never report "bug disappeared" just because one replay did not fail. Check **which conditions failed to be re-established** before concluding a fix worked.

## 58. Statistical and Probabilistic Reproduction

If a bug appears in roughly probability \(p\) of independent runs under equivalent conditions, the probability of **not** seeing it in \(n\) runs is approximately:

\[
P(\text{no failure in }n)=(1-p)^n
\]

For example, assuming \(p=0.1\) across 10 runs:
\[
0.9^{10}\approx0.349
\]

Meaning roughly **34.9% of 10-run batches still never trigger the bug** despite a 10% per-run probability. Moreover, that model assumes runs are **independent with identical preconditions**; in reality runs correlate through shared topology, data state, seed families, or infrastructure.

Hence "10 clean re-runs" does not prove a bug is fixed. Add **event-triggered deterministic reproduction** and regression assertions.

## 59. Confidence When Reporting "Cannot Reproduce"

There are at least four cases:
1. **Different inputs:** seed, generator, fixtures, or config do not match.
2. **Different environment:** version, topology, lag, retries, or hardware changed.
3. **Different schedule:** faults and client operations did not overlap properly.
4. **Bug fixed:** identical preconditions and milestone, yet current code preserves the invariant.

Separate the first three cases from the fourth. Concluding "fixed" requires solid regression test evidence, not just a single green run.

## 60. Runbook: When a Randomized Test Fails

1. Mark the run FAILED and halt automated cleanup that could destroy evidence.
2. Persist seed, effective config, and versions if not already checkpointed.
3. Seal history, fault log, oracle, and metrics segments.
4. Check for missing required artifacts or gaps.
5. Identify which invariant broke and the involved keys/operations.
6. Capture snapshot/fixture references per security policy.
7. Narrow the causal window rather than looking only at a few log lines near failure.
8. Re-run with the same inputs and fault plan in an isolated environment.
9. If it does not reproduce, compare config, lag, and actual fault milestones.
10. Apply barriers/event-triggered faults to lock down races.
11. Save both the original failing run and the minimized reproducer.
12. Add a regression test and document limitations and owners.

Do not alter the original history to make checker outputs prettier; investigative deductions belong in a separate analysis record.

## 61. Runbook: Same Seed, Different Result

Check:
- Are PRNG algorithm, JDK, and code commit identical?
- Did worker count or worker mapping change?
- Is a shared PRNG being contended across threads?
- Was an extra call inserted into a shared PRNG stream?
- Did input fixtures, TTLs, or dataset state differ?
- Did load model, actual invocation timings, or GC/CPU differ?
- Did the fault actually apply at the exact milestone?
- Did replica leadership, lag, or consistency settings differ?
- Are driver SDK automatic retries active?
- Does any code path read wall time, system entropy, or an external service?
- Was leftover data present from a prior run?

A seed is valuable **to start an investigation**, not a substitute for the complete reproducibility package.

## 62. Runbook: History Truncated at the Tail

If the test JVM crashes:
- Read the persisted manifest.
- List all durably flushed history segments.
- Detect invocations lacking completions.
- Distinguish events never recorded from unflushed buffered events.
- Gather server audits/DB state for reconciliation while preserving provenance.
- Mark checkers lacking sufficient data as INCONCLUSIVE.
- Tune writer buffering/checkpoint policies.
- Re-run with tighter failpoint/recording durability.

Do not assume every incomplete operation failed; it may have committed prior to the crash.

## 63. Runbook: Load Results Are No Longer Comparable

For example, Run A sustained 2,000 ops/s while Run B with the same seed hit high source CPU and only achieved 900 ops/s.

Check:
- Offered vs actual logical rate.
- In-flight queues and client saturation.
- Driver connection pools and timeouts.
- Retry amplification.
- Workload distribution and key hotness.
- Disk/compaction pressure and cold caches.
- JVM heap/GC and warm-up.
- Autoscaling/failover state.
- Measurement windows used for p99.
- Fault severity/duration.

When preconditions differ significantly, **never conclude a code change improved or regressed performance** from two raw p99 numbers alone.

## 64. Checklist for a Useful Reproducibility Package

~~~text
[ ] Unique Run ID and owner/case reference.
[ ] Seed persisted before workload begins.
[ ] PRNG algorithm/generator version recorded.
[ ] Per-worker seed mapping and worker count.
[ ] Effective config, timeouts/retries/consistency.
[ ] DB/driver/app/test-tool versions + image digests.
[ ] Topology and initial state (lag/health).
[ ] Fixture/snapshot/data generator reference + checksum.
[ ] Scheduled operations and actual invocations/completions.
[ ] Retry attempts and logical operation identity.
[ ] Failure point plan and actually applied faults.
[ ] Timebase, clock offsets, and causal milestones.
[ ] UNKNOWN outcomes not forced into failed.
[ ] Oracle/readback and verified invariants.
[ ] History coverage/gap/dropped event metrics.
[ ] Offered/completed QPS, p99, retries, lag.
[ ] Clean environment setup instructions and replay command.
[ ] Artifact checksums/integrity.
[ ] Secret/PII minimization, permissions, retention.
[ ] Run status: PASS, FAIL, INCONCLUSIVE backed by evidence.
~~~

These checkboxes are a learning template and do not replace content QA procedures in the authoring pipeline.

## 65. Common Misconceptions

| Misconception | Why it is wrong | Correct practice |
|---|---|---|
| Saving the seed gives 100% replay | Thread/network scheduling varies | Save history and fault milestones |
| Same seed means same PRNG output | Algorithms/versions differ | Record algorithm and runtime |
| One shared PRNG across threads | Consumption order fluctuates | Separate per-worker streams |
| Adding one random call is harmless | Shifts the entire stream | Domain-separated seeds |
| No need for fixture hashes | Initial state differs | Persist snapshot/fixture references |
| Run ID can double as seed | Distinct roles | Unique run ID, repeatable seed |
| Base config file is effective config | Env/flags override it | Persist resolved config |
| `latest` tag suffices for binaries | Version drifts over time | Commit/image digests |
| Fault at t=60s always hits the same spot | Scheduling varies | Event-based fault triggers |
| Having a fault plan means fault fired | Controller can fail | Fault-applied history |
| Dropping connection guarantees post-commit | Request may not have arrived | Hook at commit milestone |
| Completion order equals invoke order | Operations overlap | Record invoke/complete intervals |
| Cross-host timestamps compare directly | Clock skew exists | Causal/sequence evidence |
| nanoTime shares origin cluster-wide | Valid only per process | Per-process timebases |
| Timeout means write rolled back | Commit outcome is UNKNOWN | Readback/reconcile |
| Missing data means never written | Stale replica/cache | Consistency-aware oracle |
| Sampled trace suffices for linearizability | Missing ops corrupt checks | Complete correctness scope |
| Matching counts mean no corruption | Values/versions can still be wrong | Semantic invariants |
| Leftover test data is harmless | Stale duplicates/TTLs interfere | Clean fixture isolation |
| Instrumentation has zero impact | I/O/GC/scheduling shift | Measure observer overhead |
| Patch failed history to success | Erases observed facts | Separate reconciliation |
| No repro on retry = fixed | Preconditions may differ | Compare preconditions |
| Ten green runs prove bug is gone | Rare probabilistic failure | Statistics + deterministic hooks |
| Lower p99 always means better | Offered load may differ | Compare equivalent workloads |
| Metrics alone debug races | Lack per-op ordering | History + traces |
| Logging everything is harmless | Cost/PII/latency issues | Minimal secure artifacts |
| Checksum means test passed | Only verifies byte integrity | Oracle/invariants |
| Managed NoSQL cannot be fault-tested | Cannot kill internal nodes | Contract/fault proxy tests |
| Lost Redis INCR reply means not incremented | Command may have run | Idempotency/ledger |
| Cassandra timeout means rollback | Replicas may have applied | Scope-aware consistency |
| MongoDB resume token is a global clock | Opaque source cursor | Follow API contract |
| Shrunk test replaces original completely | Context can be lost | Preserve both histories |

## 66. Practice Exercises

### Exercise 1 — Minimal Manifest

Design a YAML manifest for a `checkout-failover` test including run ID, seed, engine/driver versions, consistency, fault plan, input fixture hash, and history reference. Identify which fields must never contain secrets.

### Exercise 2 — Levels of Reproducibility

Compare deterministic input replay, causal/event-driven replay, and statistical reproduction. Give one NoSQL example requiring each level.

### Exercise 3 — Differing PRNG Algorithms

Two runs both use seed=42, one with `Random` and one with `SplittableRandom`. Why do the operation sequences differ? What metadata must be saved?

### Exercise 4 — Shared Generator

Four Java threads share one PRNG. Design per-worker seed derivation to replay inputs reliably despite thread scheduling differences.

### Exercise 5 — Domain Separation

An engineer adds a random call when picking payloads, changing the entire fault schedule. Separate `seedData`, `seedFaults`, and `seedWorkload`, and write a test proving fault streams stay independent of data generation.

### Exercise 6 — Run ID vs Seed

Replaying the same seed hits duplicate key errors due to leftover data from an earlier run. Propose a namespace/reset strategy preserving logical input equivalence.

### Exercise 7 — Effective Configuration

An app loads YAML, env vars, CLI flags, and feature flags. Design a mechanism to persist resolved config and override provenance without leaking secrets.

### Exercise 8 — Version Drift

Two runs share the same seed but differ in JDK build, driver retry policy, and MongoDB server version. Which dependencies must be compared and restored before concluding a bug is fixed?

### Exercise 9 — Workload Distribution

Two tests both run at 2,000 ops/s, one with uniform keys and one with Zipf-like hot keys. Why does p99 differ? Add distribution parameters to the manifest.

### Exercise 10 — Open-Loop vs Closed-Loop

Explain why closed-loop testing lowers QPS when the database saturates. List the metrics needed to compare two runs fairly.

### Exercise 11 — Scheduled vs Actual

The generator plans sends at 10, 12, and 14 ms, while a GC pause pushes actual sends to 10, 20, and 20 ms. Which timestamps should be recorded and why?

### Exercise 12 — Fault Plan vs Fault Applied

The controller schedules a restart of node B at 60 seconds, but the command fails. What must the report reflect so it does not falsely claim failover was tested?

### Exercise 13 — Milestone-Based Failpoints

Design a fault injected after durable commit and before the HTTP reply. Why does `sleep 100ms` then kill pod fail to target the same boundary?

### Exercise 14 — JSONL History

Write four invoke/complete lines for an overlapping write and read. Explain when returning the old value is valid.

### Exercise 15 — Unknown Outcomes

A client times out; the initial oracle check does not see the record, yet a later check does. Record observations over time without erasing the `CLIENT_TIMEOUT` fact.

### Exercise 16 — Monotonic Clocks

Explain why `System.nanoTime()` works well for measuring latency inside one JVM but must not be used directly to compare timestamps across two JVMs.

### Exercise 17 — Linearizability

A register starts at 0; `write(1)` completes before `read()` is invoked; `read()` returns 0. Analyze under both a linearizable contract and an eventual-consistency follower read.

### Exercise 18 — Missing History

A worker crashes with three invocations still uncompleted. Choose how to store and interpret this so checkers do not misclassify outcomes.

### Exercise 19 — History Sampling

A team proposes keeping only 1% of operations and running a linearizability checker on the sampled history. State the risks and replace it with full capture over a bounded correctness scope.

### Exercise 20 — Fixture Hashes

With the same seed, input data changed indexes, TTL, and tenant distribution. Which artifacts must be saved/checksummed to evaluate run equivalence?

### Exercise 21 — Replaying a Lost Update

Use two workers and a barrier forcing both to read `balance=100` before updating. Reproduce the write race and design a CAS regression test.

### Exercise 22 — Retrying After a Lost Response

An order command commits and its reply is dropped. Record `operationId`, fault event, attempts, readback, and invariants preventing duplicate orders/payments.

### Exercise 23 — MongoDB Failover

Design a run record for a primary step-down: read/write concern, retryable writes, node roles, replication lag, driver behavior, and operation history.

### Exercise 24 — Cassandra Timeout

With RF=3 and a specific consistency level, simulate a coordinator timeout. What observations must be stored to distinguish an unknown commit from a stale read?

### Exercise 25 — DynamoDB Conditional Write

A conditional `PutItem` request is retried by the SDK after a network error. Design the history, condition outcome, and verification that the logical effect was not duplicated.

### Exercise 26 — Redis INCR

Redis incremented a counter, but the reply was lost. Reproduce via proxy, write a test demonstrating double-increment risk, and show how adding an operation ledger prevents it.

### Exercise 27 — CouchDB Revisions

A replication job produces conflict revisions. Which `_rev` values, change checkpoints, conflict sets, and retry histories must be stored to reproduce the result?

### Exercise 28 — Observer Effect

A test fails with an async history writer yet passes when writing synchronously. Explain instrumentation's effect on scheduling and how to preserve sufficient evidence.

### Exercise 29 — Probability of Missing a Bug

Assume a 10% failure probability per run across independent runs. Compute the probability of seeing zero failures across 10 runs, and explain why independence may not hold in a real NoSQL cluster.

### Exercise 30 — Retention and Privacy

A history captures raw customer IDs, tokens, and response payloads. Design synthetic fixtures, allowlists, encryption, RBAC, retention, signed manifests, and incident artifact access controls.

### Exercise 31 — Run B Does Not Reproduce the Bug

Run A fails while Run B with the same seed passes, yet fixture hashes and fault triggers differed. Write a report documenting accurate limitations and a re-test plan.

### Exercise 32 — End-to-End System Design

A platform uses Java/JUnit, MongoDB orders, DynamoDB profiles, Cassandra events, Redis cache, and a message broker. Design:

1. Effective run config and version pinning.
2. Master, per-worker, data, and fault seeds.
3. Synthetic fixtures/snapshots and checksums.
4. Logical command and attempt IDs.
5. Full correctness history and metrics/tracing policies.
6. Clock domains, invocation intervals, and causal barriers.
7. Fault plans, applied records, and event-triggered hooks.
8. Idempotency, readback oracles, and transaction/consistency models.
9. Controlled replay and shrinking.
10. Security/retention, manifest signing, and report limitations.

### Exercise 33 — Critiquing a Non-Reproducible Design

A team proposes:

~~~text
Save only "seed=42".
Pull latest config from Git on each re-run.
Share one Random instance across 64 threads.
Do not record initial data, indexes, or TTLs.
Inject faults by sleeping then killing a random node.
Log only completion order, omitting invocations.
Treat timestamps from all JVMs as a single shared clock.
Mark every timeout as "write failed".
Keep only 1% of history for linearizability checks.
Close the bug if a re-run passes.
Retain raw customer requests/responses indefinitely.
~~~

Identify every flaw and rewrite the **reproducibility package** with effective config, PRNG streams, data fixtures, operation/fault histories, oracles, causal replay, and privacy boundaries.

---

**Conclusion:** In NoSQL fault and load testing, a result is truly useful only when it can be **explained and re-tested with sufficient evidence**. Persist **effective configuration, code/driver/database versions, cluster state, PRNG seeds and algorithms, worker mappings, fixtures, invoke/complete operation histories, fault plans and actually applied faults, readback oracles, and invariants**. Seeds reproduce input choices but do not control every interleaving; race conditions, post-commit timeouts, and failovers require **causal barriers, event-triggered failpoints, and histories that preserve UNKNOWN outcomes**. A reproducibility package with clear checksums, access controls, and retention separates real bugs from environment drift, shortens triage time, and turns rare failures into durable regression tests without exposing sensitive data.
