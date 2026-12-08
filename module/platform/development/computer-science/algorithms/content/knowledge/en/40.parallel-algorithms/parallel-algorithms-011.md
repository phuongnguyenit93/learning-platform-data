# Shared-Memory vs. Distributed-Memory Models

## 1. The Core Question of Parallel Programming

When trying to solve a problem faster with multiple compute units, the first question is not merely "how many CPUs are available?" but **where data resides and how compute units exchange information**.

There are two foundational models:

1. **Shared-memory:** multiple threads or processing units access **the same shared address space**. They can read the same array and, if permitted, write to the same locations. Information exchange through memory requires synchronization rules.
2. **Distributed-memory:** each process/worker has **its own private memory space**. Another worker's data is not directly reachable via a normal pointer dereference; workers communicate via **messages, data-transfer protocols, or collective communication primitives**.

The names describe **the memory-access and communication model**; they do not imply shared-memory runs only on a single CPU or distributed-memory must span separate data centers.

An application can use **both**: each cluster machine runs multiple threads sharing RAM, while machines exchange data over the network. This is **hybrid parallelism**.

### Two Quick Identifying Questions

- **Can one worker read another worker's data directly using the same object reference?** If yes, it operates in the shared-memory model at that level; if not, it generally needs data transfer or an intermediary service.
- **Does an update by worker A automatically become readable by worker B through the same object?** In shared-memory, examine memory visibility and synchronization. In distributed-memory, examine message payloads, delivery order, replication, and consistency.

**Lesson objectives:** understand differences in address space, communication, synchronization, performance, fault tolerance, consistency, and scalability; know how to choose between models and write Java 17 examples illustrating both parallel organizations.

## 2. Shared-Memory: One Address Space, Multiple Execution Units

In a traditional Java application, multiple `Thread`s inside **a single JVM** can hold references to **the exact same `int[]`, `List`, or object**.

~~~text
                      ONE JVM / ONE ADDRESS SPACE
                 +----------------------------------+
Thread A --------|                                  |
                 |     shared int[] data            |
Thread B --------|     shared objects               |
                 |     locks / atomics / queues     |
Thread C --------|                                  |
                 +----------------------------------+
~~~

For example, three threads read an immutable array concurrently to sum three disjoint slices without copying the array per thread. Yet if multiple threads mutate `counter`, we must handle **race conditions**.

### Concepts to Distinguish

- **Thread:** unit of execution; threads in the same process generally share the process's address space.
- **Process:** an isolated OS-managed address space; two processes do not automatically share heap objects.
- **Core:** physical or logical processing core, distinct from software threads.
- **Cache:** data may sit in per-core caches, governed by hardware coherence and language memory models.
- **NUMA:** on multi-socket machines, cores see one shared address space yet pay different latencies for local vs. remote RAM.

### Familiar Examples

- Java threads and `ExecutorService` over shared objects.
- OpenMP parallel loops in C/C++/Fortran.
- Workers scanning an in-RAM dataset on one machine.
- Algorithms coordinating updates via `AtomicLong`, `synchronized`, locks, or concurrent collections.

Sharing memory is a **capability**, not an obligation: the safest design often keeps shared input **read-only**, lets each thread compute local results, and merges afterward.

## 3. Distributed-Memory: No Automatic Shared Objects

In the distributed model, each worker/process owns private memory:

~~~text
+------------------+        messages        +------------------+
| Process/Node A   | <--------------------> | Process/Node B   |
| private heap A   |      network / IPC     | private heap B   |
| local data A     |                        | local data B     |
+------------------+                        +------------------+
         ^                                            ^
         |                                            |
         +---------------- coordinator ---------------+
~~~

If worker A holds an `int[]`, worker B cannot take a Java reference to that object and dereference it over the network. A must **send a serialized representation**, or B must access a local shard/replica stored on B's side.

### Can It Run on a Single Physical Machine?

Yes. Two **processes with separate address spaces** on the same machine can communicate via IPC or message passing. The defining distinction is **no single automatically shared object heap** as with threads in one JVM. Across multiple machines, messages typically travel over the network.

Techniques such as **shared-memory segments, memory-mapped files, or distributed shared memory** provide specialized shared abstractions. They do not erase differences in synchronization, communication, or fault handling; understand which abstraction layer you are operating on.

### Common Tools

- MPI with `send`, `receive`, `broadcast`, `scatter`, `gather`, `reduce`.
- Cluster batch processing: map/shuffle/reduce.
- Microservices communicating via messaging or RPC.
- Actor systems, queues, and event streams.
- Dataflow engines executing workers across processes or nodes.

**Not every message-passing program is a distributed deployment.** An actor system running entirely inside one JVM communicates via messages while sharing one physical address space and fault domain; separate **programming style** from **deployment and fault domain**.

## 4. Systematic Comparison

| Criterion | Shared-memory | Distributed-memory |
| --- | --- | --- |
| Address space | Threads can access the same objects | Each worker/process has private memory |
| Data exchange | Memory reads/writes, locks, atomics | Messages, RPC, network, collectives |
| Data splitting | Slices of a single shared array | Partitions/copies/shards per worker |
| Communication cost | Cache misses, coherence, contention | Serialization, copying, network/IPC latency |
| Synchronization | Locks, barriers, atomics, happens-before | Protocols, messages, acks, distributed barriers |
| Common concurrency bugs | Data races, lost updates, deadlocks | Lost/duplicate/late messages, retries, partitions |
| Failure unit | A fatal thread error can crash the whole process | Workers/nodes/links can fail independently; needs recovery |
| Scalability | Limited by single-domain RAM/cache/coherence | Scales out across nodes at communication cost |
| Data consistency | Governed by language/hardware memory model | Governed by replication, ordering, protocol consistency |
| Debugging | Interleavings, thread dumps, race detectors | Distributed tracing, message IDs, clocks, partial failures |
| Typical usage | In-RAM array loops, parallel reductions | Datasets exceeding one machine's RAM, cluster shuffles, distributed joins |

### Neither Model Is Universally Faster

An array of 100,000 integers on one machine may finish fastest on a single thread. Spawning many threads or running a cluster for tiny work adds overhead. Conversely, when data outgrows one machine's RAM or requires node-level fault isolation and elastic scale-out, distributed-memory fits better despite higher communication cost.

### Hybrid Parallelism Is Common in Practice

~~~text
Node 1: 8 threads shared RAM   <--- network --->   Node 2: 8 threads shared RAM
Node 3: 8 threads shared RAM   <--- network --->   Node 4: 8 threads shared RAM
~~~

Each node processes its partition using multithreading; nodes exchange partial results via messages. Large systems need not force a rigid either-or label.

## 5. Splitting Work: Same Array vs. Shipping Partitions

Consider **summing n integers**:

~~~text
sum = a[0] + a[1] + ... + a[n-1]
~~~

This is **data parallelism**: elements can be summed independently before combining partial sums.

### Shared-Memory

One thread allocates `int[] a` and divides it into `p` disjoint slices:

~~~text
Worker 0 reads a[0 ... k0-1]
Worker 1 reads a[k0 ... k1-1]
Worker 2 reads a[k1 ... k2-1]
...
~~~

Each worker only reads the shared array and returns a `long partialSum`. The coordinator sums the partials once workers complete.

~~~text
               shared int[] a
                  /   |   \
             task0  task1  task2
                \     |     /
                partial sums
                     |
                   reduce
~~~

**No locks on `a` are needed** if all workers only read and no writer mutates `a` during execution. Ensure the object is safely published to worker threads and the coordinator waits for completion before consuming results.

### Distributed-Memory

The coordinator must **send each partition to a worker**, or each worker reads its partition from storage:

~~~text
coordinator:
  chunk0 -> serialize -> message0 -> worker0
  chunk1 -> serialize -> message1 -> worker1
  chunk2 -> serialize -> message2 -> worker2

worker:
  decode local chunk -> local sum -> result message

coordinator:
  collect result messages by id -> reduce
~~~

Workers never need visibility into the whole array. The trade-off is encoding/copying/transfer costs plus managing message IDs, faults, and retries.

### Compare Identical Computations

Two approaches are comparable only if they process the same data with the same summation semantics, no dropped or duplicated partitions, and matching overflow policies. The demo uses `int` elements and `long` totals.

## 6. Race Conditions, Data Races, and Lost Updates in Shared Memory

If multiple threads **write to the same location** without proper synchronization, a **data race** occurs under the Java Memory Model. Results become interleaving-dependent and cannot be reasoned about sequentially.

Dangerous example:

```java
long counter = 0;

// Executed by multiple threads:
counter++;
```

`counter++` is not a single atomic step; it reads, adds, and writes back. Two threads can read the same old value and write the same incremented value, losing an update.

### Distinguishing the Two Terms

- **Race condition:** outcome or behavior depends on relative timing/ordering of concurrent tasks; not every race condition is strictly a memory-level data race.
- **Data race:** conflicting memory accesses not ordered by a happens-before relation in the memory model, where at least one access is a write.

### Prevention Techniques

- Partition outputs so each thread owns disjoint slots/ranges.
- Compute local partial results and merge after completion.
- Use `synchronized` or locks for critical sections.
- Use `AtomicLong`, `AtomicInteger`, or `LongAdder` where appropriate.
- Use well-specified concurrent collections.
- Minimize shared mutable state.

### Why `volatile` Is Not Enough

~~~java
volatile int count;

// Still broken under concurrent writers:
count++;
~~~

`volatile` provides visibility and ordering guarantees for individual volatile accesses, but **does not make read–modify–write atomic**. Concurrent increments require atomic primitives or locks.

### Deadlock Differs from Races

If thread A holds lock X waiting for Y while thread B holds Y waiting for X, both block forever. That is **deadlock**, distinct from lost updates. Fewer locks, consistent global lock ordering, and avoiding slow I/O under locks prevent deadlocks.

## 7. Visibility, Happens-Before, and Java Memory

The Java Memory Model (JMM) specifies when one thread is guaranteed to observe writes from another—not merely "which thread ran earlier."

Standard mechanisms establishing **happens-before**:

- Program order within a single thread.
- Matched lock/unlock pairs.
- Volatile writes and subsequent reads per JMM rules.
- Starting a thread after preparing inputs.
- Documented memory-consistency guarantees of concurrency utilities.

Example with `ExecutorService` and `Future`:

~~~java
int[] data = createInput();

Future<Long> f = pool.submit(() -> {
    return sumRange(data, 0, data.length);
});

long answer = f.get();
~~~

Preparing inputs before `submit` and computing inside the task are properly ordered across the `Future` contract. `Future.get()` also enforces **waiting for completion**, preventing premature reads of partial sums.

### Beware Mid-Run Input Mutation

If the main thread modifies `data[i]` while workers read it, submitting the task **does not freeze the array into an immutable snapshot**. Guarantee consistent views by freezing inputs, copying/snapshotting, or using explicit versioning/locking.

### Cache Coherence Does Not Replace Synchronization

Hardware keeps individual cache lines coherent according to CPU architecture rules, yet programs must still obey the JMM. Never claim "cores sharing RAM always see all writes immediately."

### False Sharing

Two threads updating **two distinct variables** on the same cache line can bounce the cache line back and forth between cores, hurting performance without causing a logical race on a single variable. Padding/alignment and regional partitioning can help, guided by profiling rather than guesswork.

## 8. Distributed Communication: Messages Are Part of the Algorithm

In distributed-memory systems, data exchange must be **explicitly modeled**:

~~~text
send(destination, message)
receive(source, message)
~~~

A message typically includes:

- Operation type / command.
- Task / request ID to match responses.
- Schema version.
- Partition key or data range.
- Payload or data locator/path.
- Integrity checksums when needed.
- Retry/idempotency token or sequence number if required by the protocol.

### Serialization and Data Copies

A Java object cannot pass its "RAM pointer" across machines. It must be encoded into transmittable bytes (binary framing, Protobuf, Avro, JSON, Arrow, etc.), with receiver and sender agreeing on **schema, encoding, and byte order**.

This lesson's format uses:

~~~text
int32 count (4 bytes, big-endian)
int32 value[0]
int32 value[1]
...
int32 value[count-1]
~~~

For `c` elements, the application payload size is:

~~~text
4 + 4*c bytes
~~~

This excludes wire-level transport framing, headers, TLS, retries, and response messages.

### Latency Matters Beyond Bandwidth

Even tiny messages pay round-trip startup latency. Many tiny messages multiply latency and scheduling overhead; huge messages increase copy buffers, peak RAM, and transfer duration.

Algorithms must pick an appropriate **granularity**: never send one network message per integer.

## 9. Ordering, Partial Failures, and Retries

In shared-memory, workers in one process share JVM fate: a fatal error can bring down the process. In distributed-memory, one worker, host, or link can fail **while peers keep running**.

### Scenarios to Handle

- Worker crashes before sending its response.
- Messages arrive late, drop, duplicate, or get rejected.
- Coordinator times out even though the worker actually succeeded.
- Worker re-executes a retried task.
- Two worker versions interpret schemas differently.
- Network partitions isolate subsets of nodes.
- One node lags far behind others (straggler).

### Why a Timeout Does Not Prove Failure

When no response arrives in time, the worker may never have received the request, may still be running, may have finished with a lost response, or the network may be partitioned. A timeout alone **cannot determine** whether the action executed.

Automatically retrying a task **with side effects** (debiting an account, sending email) risks double execution unless protected by idempotency, deduplication, or transactions/consensus.

### Pure Computation Sums

A task that only reads an immutable partition snapshot and returns a partial sum is a **pure computation**. Retrying it is safe, provided the coordinator **counts at most one valid result per task ID**. Summing both an original late response and a retry response doubles that partition.

### "Exactly-Once" Is Not Free

Distributed frameworks deliver effective exactly-once semantics only through durable logs, checkpoints, transactions, idempotency keys, and recovery protocols. Never assume it comes free simply by using a queue or RPC.

## 10. Partitioned Data, Replication, and Consistency

### Partitioning / Sharding

Divide input into pieces:

~~~text
partition0 -> worker0
partition1 -> worker1
partition2 -> worker2
...
~~~

Each partition must contribute once per query semantics. Summation needs **non-overlapping slices covering the entire input**. Joins, group-bys, or graph algorithms often require shuffling by key or exchanging boundary data.

### Data Locality

Running workers close to their data cuts network traffic. If every worker pulls the entire dataset from one central node, that node becomes the bottleneck regardless of worker count.

### Replication

Keeping replicas across nodes boosts read capacity and availability. Under updates, however, define:

- Which replica updates first?
- When do replicas converge to the same version?
- Must reads see the latest write or accept eventual consistency?
- Who decides outcomes during network partitions?
- Which snapshot does an active task observe?

Replication does not automatically imply strong consistency.

### Snapshots and Exact Results

If workers sum partitions drawn from different update versions during concurrent writes, the aggregate may correspond to **no consistent snapshot at all**. Pin a snapshot, version, or epoch before dispatching partitions.

## 11. Synchronization: Barriers, Reduce, and Collectives

Parallel algorithms often follow phases:

~~~text
partition -> local compute -> synchronization -> combine
~~~

In shared-memory, primitives include `CountDownLatch`, `CyclicBarrier`, `Phaser`, `Future.get()`, and `join()`.

In distributed-memory, typical collectives include:

- **Barrier:** processes wait until all reach a sync point.
- **Broadcast:** send the same data from one root to many workers.
- **Scatter:** distribute distinct partitions to workers.
- **Gather:** collect results to one node.
- **Reduce / all-reduce:** combine partial results via an operator, optionally returning the aggregate to all workers.

### Choosing the Combining Operator

For non-overflowing integer sums:

~~~text
combine(a,b) = a+b
identity = 0
~~~

Addition is associative, so partial sums combine validly regardless of order.

With floating point, `(a+b)+c` can differ from `a+(b+c)` due to rounding. Workers finishing in varying orders can nudge floating-point outputs. Bit-for-bit reproducibility requires deterministic reduction trees or specialized arithmetic.

### Barriers Do Not Automatically Provide Failover

A naive barrier hangs forever if one worker crashes. Distributed barriers need timeouts, cancellation, membership tracking, or recovery protocols; no collective primitive automatically solves node failures.

## 12. Cost Model: Work, Span, and Communication Cost

For a parallel algorithm:

- **W (work):** total computation, matching ideal sequential time.
- **S (span / critical path):** length of the longest unparallelizable dependency chain.
- **p:** number of processing units.

Ideal lower bound:

~~~text
T_p >= max(W/p, S)
~~~

since `p` workers do at most `p` work per step and dependencies of length `S` cannot be shortened.

### Amdahl's Law

If serial fraction is `s` and the rest accelerates ideally across `p` workers:

~~~text
Speedup(p) <= 1 / (s + (1-s)/p)
~~~

Example: `s=0.1` and `p=8`:

~~~text
1 / (0.1 + 0.9/8)
= 1 / 0.2125
≈ 4.706
~~~

Not 8×, even with zero overhead.

### Shared-Memory Overheads

- Thread creation/scheduling.
- Cache misses and memory bandwidth contention.
- Lock and atomic contention.
- False sharing and remote NUMA accesses.
- Barriers and merging partial sums.

### Distributed-Memory Overheads

Additionally:

~~~text
T ≈ TlocalCompute
   + messageCount * latency
   + transferredBytes / bandwidth
   + serialization/deserialization
   + coordination/retry/checkpoint overhead
~~~

This is only an estimation sketch; stages can overlap, networks congest, and algorithms run multiple rounds. Never treat it as an exact prediction for every cluster.

### Faster Workers Do Not Guarantee a Faster System

Heavy `shuffle` phases transfer massive byte volumes; one straggler stalls barriers; a single coordinator can saturate on replies.

## 13. Concrete Comparison on One Operation: Array Sum

Deterministic input generator:

~~~text
n = 100003

value(i) = ((i * 37) mod 103) - 51
i = 0..100002
~~~

Since 37 and 103 are coprime, any 103 consecutive indices modulo 103 cycle through all 103 residues, producing a permutation of `−51..51` summing to `0`.

~~~text
n = 103 * 970 + 93

full periods sum = 0
remaining 93 entries sum = -30

expected total = -30
~~~

This gives a **period-based oracle**, independent of task partitioning.

### Shared-Memory Model

Four tasks read the shared `int[]` directly and each returns one `long`.

| Task | Half-open 0-based slice | Element count | Partial sum |
| ---: | --- | ---: | ---: |
| 0 | `[0,25000)` | 25,000 | −39 |
| 1 | `[25000,50001)` | 25,001 | −62 |
| 2 | `[50001,75002)` | 25,001 | 3 |
| 3 | `[75002,100003)` | 25,001 | 68 |
| Total | Full array | 100,003 | **−30** |

Slices are disjoint and cover `[0,n)`. Input stays immutable during execution; workers only **read** and return partials.

### Message-Passing Simulation

Split into chunks of at most **8,192 elements**:

~~~text
12 chunks of 8192 elements
1 last chunk of 1699 elements

13 messages in total
~~~

Each message encodes a 4-byte `count` plus 4 bytes per integer:

~~~text
application payload bytes
= 13 * 4 + 100003 * 4
= 400064 bytes
~~~

This figure covers **application request payload bytes only**, excluding response messages, transport/network headers, queue objects, buffer copies, and retries.

### Correctness Is Independent of Completion Order

Task 7 may finish before task 1. Because `long` addition does not overflow here and partitions are independent, the coordinator indexes partials by task ID before summing. What matters is that **each task ID contributes once** with no missing partitions.

## 14. Java 17: Runnable Program Demonstrating Both Styles

This demo executes both styles inside **one JVM**:

- **True shared-memory:** threads read the exact same read-only input array.
- **Simulated message-passing:** the main thread **serializes each partition into a `byte[]`**; worker tasks receive only `byte[]` to decode/sum, **never touching the original array**.
- Each task returns a `Piece` with task ID and count; the coordinator places results by ID regardless of completion order.
- `ExecutorCompletionService` retrieves results in completion order.
- Validates counts, task IDs, inputs, malformed messages, and cross-checks the oracle.

**Crucial distinction:** the "workers" consuming `byte[]` here are still threads inside **one JVM**, not isolated OS processes or machines. This code illustrates **message-based data boundaries**, **not network latency, partial failures, distributed consensus, container isolation, or process crashes**. A real distributed system replaces the in-memory submission callback with IPC/network transport and operational protocols.

Save as **`SharedVsDistributedMemoryDemo.java`**:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.util.Arrays;
import java.util.Objects;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class SharedVsDistributedMemoryDemo {

    private record Piece(int taskId, int count, long sum) {}

    private record Result(
            long sum, int tasks, long requestPayloadBytes) {}

    private static int valueAt(int index) {
        return (int) (((long) index * 37L) % 103L) - 51;
    }

    private static long serialSum(int[] data) {
        long total = 0L;
        for (int x : data) {
            total += x;
        }
        return total;
    }

    // Independent oracle from the exact period of valueAt().
    private static long expectedByPeriod(int n) {
        long cycleSum = 0L;
        for (int i = 0; i < 103; i++) {
            cycleSum += valueAt(i);
        }
        if (cycleSum != 0L) {
            throw new AssertionError("period does not sum to zero");
        }

        long remainder = 0L;
        for (int i = 0; i < n % 103; i++) {
            remainder += valueAt(i);
        }
        return (n / 103L) * cycleSum + remainder;
    }

    private static void checkWorkers(int workers) {
        if (workers < 1) {
            throw new IllegalArgumentException(
                    "workers must be >= 1");
        }
    }

    // SHARED MEMORY: each task reads the SAME int[] object.
    private static Result sharedMemorySum(
            int[] data, int workers) throws Exception {
        Objects.requireNonNull(data, "data");
        checkWorkers(workers);
        int count = data.length;
        if (count == 0) {
            return new Result(0L, 0, 0L);
        }

        int tasks = Math.min(workers, count);
        ExecutorService pool =
                Executors.newFixedThreadPool(tasks);
        try {
            CompletionService<Piece> finished =
                    new ExecutorCompletionService<>(pool);

            for (int id = 0; id < tasks; id++) {
                int from = (int) (((long) id * count) / tasks);
                int to = (int) (
                        ((long) (id + 1) * count) / tasks);
                final int taskId = id;

                finished.submit(() -> {
                    long local = 0L;
                    for (int i = from; i < to; i++) {
                        local += data[i];
                    }
                    return new Piece(taskId, to - from, local);
                });
            }

            long[] partial = new long[tasks];
            boolean[] seen = new boolean[tasks];
            int returned = 0;

            for (int i = 0; i < tasks; i++) {
                Piece piece = finished.take().get();
                int id = piece.taskId();
                if (id < 0 || id >= tasks || seen[id]) {
                    throw new AssertionError(
                            "duplicate/invalid task ID");
                }
                seen[id] = true;
                partial[id] = piece.sum();
                returned += piece.count();
            }

            if (returned != count) {
                throw new AssertionError(
                        "missing elements");
            }
            long total = 0L;
            for (long part : partial) {
                total += part;
            }
            return new Result(total, tasks, 0L);
        } finally {
            pool.shutdownNow();
        }
    }

    // One application message: int32 count, then count int32.
    private static byte[] encodeChunk(
            int[] data, int from, int to)
            throws IOException {
        ByteArrayOutputStream raw =
                new ByteArrayOutputStream();
        try (DataOutputStream output =
                     new DataOutputStream(raw)) {
            output.writeInt(to - from);
            for (int i = from; i < to; i++) {
                output.writeInt(data[i]);
            }
        }
        return raw.toByteArray();
    }

    // A worker-side handler: no access to the source int[].
    private static Piece handleMessage(
            int taskId, byte[] bytes) throws IOException {
        Objects.requireNonNull(bytes, "bytes");
        try (DataInputStream input = new DataInputStream(
                new ByteArrayInputStream(bytes))) {
            int count = input.readInt();
            if (count < 0
                    || bytes.length != 4L + 4L * count) {
                throw new IllegalArgumentException(
                        "invalid message length");
            }

            long local = 0L;
            for (int i = 0; i < count; i++) {
                local += input.readInt();
            }
            return new Piece(taskId, count, local);
        }
    }

    // MESSAGE-PASSING SIMULATION, still ONE JVM.
    // All workers consume serialized byte[] only.
    private static Result messagePassingSimulation(
            int[] data, int workers, int chunkSize)
            throws Exception {
        Objects.requireNonNull(data, "data");
        checkWorkers(workers);
        if (chunkSize < 1) {
            throw new IllegalArgumentException(
                    "chunk size must be >= 1");
        }
        if (data.length == 0) {
            return new Result(0L, 0, 0L);
        }

        int tasks = (int) (
                ((long) data.length - 1L) / chunkSize + 1L);
        ExecutorService pool = Executors.newFixedThreadPool(
                Math.min(workers, tasks));

        try {
            CompletionService<Piece> finished =
                    new ExecutorCompletionService<>(pool);

            long payloadBytes = 0L;
            int taskId = 0;
            for (int from = 0; from < data.length;) {
                int to = (int) Math.min(
                        (long) data.length,
                        (long) from + chunkSize);

                // The producer has access to data.
                // The worker callback receives only bytes.
                final byte[] wire = encodeChunk(data, from, to);
                final int id = taskId;
                payloadBytes += wire.length;

                finished.submit(() -> handleMessage(id, wire));
                taskId++;
                from = to;
            }
            if (taskId != tasks) {
                throw new AssertionError(
                        "wrong task count");
            }

            long[] partial = new long[tasks];
            boolean[] seen = new boolean[tasks];
            int returned = 0;

            for (int i = 0; i < tasks; i++) {
                Piece piece = finished.take().get();
                int id = piece.taskId();
                if (id < 0 || id >= tasks || seen[id]) {
                    throw new AssertionError(
                            "duplicate/invalid task ID");
                }
                seen[id] = true;
                partial[id] = piece.sum();
                returned += piece.count();
            }

            if (returned != data.length) {
                throw new AssertionError(
                        "message coverage mismatch");
            }
            long total = 0L;
            for (long part : partial) {
                total += part;
            }
            return new Result(total, tasks, payloadBytes);
        } finally {
            pool.shutdownNow();
        }
    }

    // Exhaustive codec/partition oracle on short arrays.
    // It does not create thousands of thread pools.
    private static int[] verifyCodecExhaustive()
            throws IOException {
        int arrays = 0;
        int configurations = 0;
        int[] alphabet = {-2, 0, 3};

        for (int n = 0; n <= 6; n++) {
            int cases = 1;
            for (int i = 0; i < n; i++) {
                cases *= alphabet.length;
            }

            for (int code = 0; code < cases; code++) {
                int[] data = new int[n];
                int number = code;
                for (int i = 0; i < n; i++) {
                    data[i] = alphabet[
                            number % alphabet.length];
                    number /= alphabet.length;
                }

                long oracle = serialSum(data);
                for (int chunkSize = 1;
                        chunkSize <= 4; chunkSize++) {
                    long total = 0L;
                    int covered = 0;

                    for (int from = 0; from < n;) {
                        int to = Math.min(
                                n, from + chunkSize);
                        byte[] bytes = encodeChunk(
                                data, from, to);
                        Piece piece = handleMessage(
                                covered, bytes);

                        if (piece.count() != to - from
                                || bytes.length
                                   != 4 + 4 * (to - from)) {
                            throw new AssertionError(
                                    "codec framing mismatch");
                        }

                        total += piece.sum();
                        covered += piece.count();
                        from = to;
                    }

                    if (total != oracle || covered != n) {
                        throw new AssertionError(
                                "codec/partition mismatch");
                    }
                    configurations++;
                }
                arrays++;
            }
        }

        if (arrays != 1093 || configurations != 4372) {
            throw new AssertionError(
                    "wrong exhaustive counts");
        }
        return new int[] {arrays, configurations};
    }

    private static int verifyThreadedEdgeCases()
            throws Exception {
        int[][] cases = {
                {},
                {7},
                {1, -1},
                {-5, 0, 5, 10},
                {Integer.MIN_VALUE, Integer.MAX_VALUE,
                        -1, 1}
        };

        for (int[] data : cases) {
            int[] before = data.clone();
            long oracle = serialSum(data);
            Result shared = sharedMemorySum(data, 4);
            Result messages = messagePassingSimulation(
                    data, 4, 2);

            if (shared.sum() != oracle
                    || messages.sum() != oracle
                    || !Arrays.equals(before, data)) {
                throw new AssertionError(
                        "threaded edge case differs");
            }
        }
        return cases.length;
    }

    public static void main(String[] args)
            throws Exception {
        int n = 100003;
        int[] input = new int[n];
        for (int i = 0; i < n; i++) {
            input[i] = valueAt(i);
        }

        int[] before = input.clone();
        long serial = serialSum(input);
        long oracle = expectedByPeriod(n);
        Result shared = sharedMemorySum(input, 4);
        Result message = messagePassingSimulation(
                input, 4, 8192);

        System.out.println("n = " + n);
        System.out.println("serial = " + serial);
        System.out.println("period oracle = " + oracle);
        System.out.println(
                "shared sum = " + shared.sum());
        System.out.println(
                "shared tasks = " + shared.tasks());
        System.out.println(
                "message simulation sum = " + message.sum());
        System.out.println(
                "serialized tasks = " + message.tasks());
        System.out.println(
                "application payload bytes = "
                + message.requestPayloadBytes());

        boolean match = serial == oracle
                && shared.sum() == oracle
                && message.sum() == oracle;
        System.out.println("all sums equal = " + match);
        System.out.println(
                "input unchanged = "
                + Arrays.equals(before, input));

        Result emptyShared = sharedMemorySum(
                new int[0], 4);
        Result emptyMessage = messagePassingSimulation(
                new int[0], 4, 8);
        System.out.println(
                "empty both models = "
                + (emptyShared.sum() == 0L
                   && emptyMessage.sum() == 0L
                   && emptyShared.tasks() == 0
                   && emptyMessage.tasks() == 0));

        try {
            handleMessage(0, new byte[] {
                    0, 0, 0, 2,
                    0, 0, 0, 1
            });
            throw new AssertionError(
                    "invalid message was accepted");
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid message: " + error.getMessage());
        }

        try {
            sharedMemorySum(input, 0);
            throw new AssertionError(
                    "invalid worker count was accepted");
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid workers: " + error.getMessage());
        }

        int[] codec = verifyCodecExhaustive();
        System.out.println(
                "codec arrays checked = " + codec[0]);
        System.out.println(
                "codec chunk configurations = " + codec[1]);
        System.out.println(
                "threaded edge cases checked = "
                + verifyThreadedEdgeCases());
        System.out.println("all checks passed = true");
    }
}
~~~

### Compile and Execute

~~~bash
javac SharedVsDistributedMemoryDemo.java
java SharedVsDistributedMemoryDemo
~~~

**Exact expected stdout**, independent of thread completion order:

~~~text
n = 100003
serial = -30
period oracle = -30
shared sum = -30
shared tasks = 4
message simulation sum = -30
serialized tasks = 13
application payload bytes = 400064
all sums equal = true
input unchanged = true
empty both models = true
invalid message: invalid message length
invalid workers: workers must be >= 1
codec arrays checked = 1093
codec chunk configurations = 4372
threaded edge cases checked = 5
all checks passed = true
~~~

When the demo finishes, the summed outputs are deterministic. Thread timings, completion order, and OS CPU scheduling are **nondeterministic**, and the output intentionally avoids printing them. Never infer that every thread occupied a dedicated physical core or delivered speedup.

## 15. Explaining the Code: What Is Actually Shared?

### Shared Path

In `sharedMemorySum`:

~~~java
finished.submit(() -> {
    long local = 0L;
    for (int i = from; i < to; i++) {
        local += data[i];
    }
    return new Piece(taskId, to - from, local);
});
~~~

Every worker holds a reference to the same `int[] data`. They read **disjoint** ranges without modifying the shared array. Computing boundaries with `long` arithmetic prevents overflow on `taskId * count` for large arrays.

Each `Piece` includes `taskId` and `count`; the coordinator uses `finished.take().get()` to pull results as they finish. Threads may finish out of submission order, yet partial sums are stored at `partial[id]` and summed by ID.

### Message Path

In `messagePassingSimulation`, the producer executes:

~~~java
byte[] wire = encodeChunk(data, from, to);
finished.submit(() -> handleMessage(id, wire));
~~~

The handler accesses only the **`wire`** byte array passed to it, never `data`. It validates `count` and total byte length before decoding and summing.

The separation lies in the API and data ownership rather than OS-level memory isolation: `wire` is still a byte array in the same JVM. A real distributed system replaces that callback with **IPC/network requests to separate worker processes**, adding framing, timeouts, retries, resource quotas, and authentication.

### No Backpressure in the Demo

The producer encodes and submits all **13 tasks** before draining results. On massive datasets with millions of tasks, retaining unbounded `byte[]` payloads and `Future`s causes severe memory pressure.

Production designs enforce **bounded in-flight tasks**, byte-bounded queues, streaming partitions, or backpressure-aware dispatchers. A finite queue alone cannot prevent OOM if an upstream producer buffers unbounded requests.

### Why Use `long` for Sums?

Elements are read as `int`, yet summing `n` elements can overflow `int`. Given `int[]` sizes bounded by Java array limits, `long` has ample headroom; all sample inputs stay safely within `long`.

If multiplying, summing products, or summing extreme `long[]` inputs, overflow can still occur; verify bounds or use `BigInteger`/`Math.addExact`.

## 16. Independent Testing and Invariants

### Sequential Sum Oracle

`serialSum` scans the full array sequentially without partitioning, validating both parallel paths.

### Mathematical Period Oracle

Since multiplying by 37 permutes residues modulo 103:

~~~text
sum of one full 103-element cycle = 0
100003 = 970*103 + 93
sum of first 93 elements of cycle = -30
~~~

Checking `serial = shared = message = periodOracle = −30` catches dropped or double-counted elements.

### Verifying Exact Once-Per-Partition Coverage

In shared-memory:

~~~text
ranges cover [0,n)
ranges do not overlap
sum of range lengths = n
~~~

In message-passing simulation:

~~~text
each sent payload has count
decoded bytes = 4 + 4*count
one result per task ID
sum of returned counts = n
~~~

The program rejects duplicate or out-of-range task IDs and checks total element count upon completion.

### Exhaustive Codec Verification on Short Arrays

Generates every array of length `0..6` over alphabet `{−2,0,3}`:

~~~text
3^0+3^1+...+3^6 = 1093 arrays
~~~

Across **4 chunk sizes** from 1 to 4, total configurations:

~~~text
1093 * 4 = 4372
~~~

Each configuration encodes/decodes chunk by chunk, sums partials, and matches sequential summation—verifying the codec independently of thread scheduling without spawning 4,372 thread pools.

### Concurrency Edge-Case Suite

Both threaded paths run **live on `ExecutorService`** over five edge arrays:

~~~text
[]
[7]
[1,-1]
[-5,0,5,10]
[Integer.MIN_VALUE,Integer.MAX_VALUE,-1,1]
~~~

Verifies exact totals and unmodified input arrays across empty, singleton, negative, positive, and `int` extreme values.

### What Is Not Tested Here

- Network packet delivery, partial node crashes, or timeouts.
- Protocol security and cross-host schema evolution.
- Consistency under concurrent writes/updates.
- Memory pressure with millions of queued messages.
- Actual speedup; the program does not measure runtime performance.

Those require real distributed integration infrastructure and dedicated test suites.

## 17. From In-JVM Simulation to Real Distributed Systems

Turning the message-passing demo into a real cluster application requires:

1. **Key- or range-based partitioning:** track partition locations and versions.
2. **Versioned protocol:** task ID, partition/version, encoding, checksum, and result schema.
3. **Transport:** dispatch requests to worker processes over TCP/RPC/brokers, or let workers pull from a work queue.
4. **Receiver process:** decode into **private** process memory, compute partial result, and reply.
5. **Coordinator:** track pending/in-progress/completed tasks, accepting **at most one valid result per task ID**.
6. **Timeouts and retries:** deadlines, bounded exponential backoff, and idempotency when side effects exist.
7. **Failure recovery:** reassign partitions when workers die; manage checkpoints/offsets.
8. **Observability:** latency metrics, bytes sent, retries, queue depth, straggler duration, and distributed traces.
9. **Security:** authentication, authorization, encryption, and payload size limits.
10. **Scale testing:** inject slow links, packet loss, node restarts, partitions, skew, and large payloads.

### Aggregation Must Preserve Semantics Under Retries

If a worker times out after finishing its calculation, a retry can produce two valid replies for the same task ID. The coordinator must track **whether that task ID already completed** so it never adds the partial twice.

If underlying data mutates between retries, pin a snapshot version; otherwise two attempts for the same task ID can return differing partials. Never treat retries as free.

### Hybrid Architecture

Each node's worker process can still spawn multiple Java threads locally, combining:

- Intra-process shared-memory race prevention.
- Inter-process message protocols and fault tolerance.
- Per-node memory budgets and cluster-wide network budgets.

This hybrid model is far more common in production than a pure single-model extreme.

## 18. Selecting a Model by Workload, Bottleneck, and Goal

| Scenario | Approach to consider | Reason |
| --- | --- | --- |
| Array fits in one machine's RAM, splits cleanly | Shared-memory threads | Minimal data movement, simple |
| Input exceeds single-machine RAM across nodes | Distributed-memory | Partition and compute near data |
| Ultra-low latency inside one process | Shared-memory or tuned sequential | Avoids network serialization |
| Need multi-machine scale-out | Distributed-memory | Scales capacity at communication cost |
| Heavy updates to a shared counter | Partition / local reduction in shared memory | Cuts lock/atomic contention |
| Heavy cross-partition shuffle | Distributed with locality optimization | Network easily becomes the bottleneck |
| Many nodes, many cores per node | Hybrid | Local threads + inter-node messages |
| Need partial-failure isolation | Distributed framework with recovery | Workers can crash independently |
| Very small computation | Sequential may win | Parallel overhead exceeds work |
| Graph problem with many cross-partition edges | Evaluate carefully | Dense communication and synchronization |
| Multi-microservice pipeline | Messaging / RPC | Process isolation and service boundaries |
| Iterative algorithm with many barriers | Optimize synchronization first | Slowest worker / latency dominates |

### Experimental Evaluation Guidelines

- Use **identical inputs and correctness criteria** across serial, shared, and distributed runs.
- Record wall time, CPU time, peak memory, network bytes, and message counts.
- Verify balanced data partitioning.
- Measure work and critical path where feasible.
- Start at 1 worker and scale `p`; inspect **speedup and efficiency**.
- Diagnose latency, bandwidth, serialization, cache misses, lock contention, and skew.
- Log seeds, configs, and versions for reproducibility.
- Never extrapolate a universal winner from a single benchmark.

### A Warning About the Word "Shared"

A database offering **shared storage** does not let Java apps on two separate hosts read the same heap object. "Shared-memory model," "shared disk/storage," and "shared cache" live at completely different abstraction layers.

## 19. Common Mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Equating multiple threads with multiple hosts | Deployment confusion | One JVM shares one address space |
| Calling an in-JVM queue true distributed memory | Overstated claims | Distinguish simulation from process isolation |
| Sending object references over the network like pointers | Invalid | Serialize or pass remote IDs via IPC |
| Using global variables across nodes | Nodes lack shared heap | Use explicit protocols or replication |
| Unsynchronized shared `counter++` | Lost updates | Atomics, locks, or local partial sums |
| Using `volatile` expecting atomic increments | Still races | `AtomicLong` or `synchronized` |
| Mutating inputs while tasks read | Torn snapshots | Freeze, copy, or version inputs |
| Failing to await `Future` or barrier | Reads incomplete state | Use `join`/`get`/collectives |
| Counting only CPU work, ignoring communication | Inflated speedup claims | Model latency and bandwidth |
| Sending one network message per element | Massive startup overhead | Batch into sensible chunks |
| Unbalanced data partitioning | Stragglers stall progress | Dynamic scheduling, rebalancing |
| Receiving duplicate replies without task IDs | Double-counted totals | Task IDs, dedup, idempotency |
| Assuming timeout means worker did nothing | Side effects execute twice | Track outcomes and use idempotent protocols |
| Assuming replication is always strongly consistent | Stale reads | Document consistency contracts |
| Reducing floats in completion order expecting identical bits | Rounding drift | Deterministic reduction order |
| Confusing cache coherence with JMM happens-before | Visibility bugs | Use proper synchronization primitives |
| Mistaking false sharing for a data race | Misdiagnosis | Separate performance vs. correctness |
| Reading shared array in a "distributed" demo silently | Hides ownership boundaries | Transfer explicit payloads |
| Spawning millions of unbounded futures | In-process OOM | Apply backpressure and in-flight caps |
| Treating network partitions like normal thread bugs | Missing partial-failure handling | Retries, membership, quorums |
| Assuming shared is always faster | Ignores scale-out needs | Evaluate dataset size and constraints |
| Assuming distributed scales linearly forever | Ignores network and skew | Measure speedup and efficiency |
| Conflating process isolation with hardware nodes | Wrong architectural model | Define explicit boundaries |
| Merging partials by ID without checking total count | Silently dropped data | Verify coverage and element count |
| Ignoring integer overflow on large sums | Silent wrap-around | Use `long` or `BigInteger` as needed |
| Testing a sum only once | Misses partition bugs | Use oracles, edge cases, small exhaustive checks |
| Raising thread count unboundedly | Contention and thrashing | Cap concurrency to hardware resources |

### Quick Debugging Checklist

If outputs are wrong, check partition **coverage and duplication** first; then inspect concurrent writes and visibility in shared memory, or message IDs, schemas, and versioning in distributed memory.

If outputs are right yet slow, inspect task-creation overhead, memory bandwidth/cache coherence, or serialization/network costs. Never blindly throw more threads or nodes at the system before identifying the bottleneck.

## 20. Exercises and Final Summary

### Exercises by Difficulty

1. Define the shared-memory model in terms of object accessibility.
2. Define the distributed-memory model in terms of address spaces and message passing.
3. Give two real-world examples for each model.
4. Why are multiple Java threads in one JVM shared-memory?
5. Why can two processes on the same host operate in the distributed-memory model?
6. Diagram a hybrid system with three nodes, four threads per node.
7. Distinguish process, thread, core, and cache.
8. Name an in-RAM array workload suited to shared-memory.
9. Name a scale-out workload requiring distributed-memory.
10. Split a 13-element array across four workers into non-overlapping slices.
11. Prove the sum of slice lengths equals `n`.
12. Explain why read-only inputs prevent data races.
13. Give a lost-update trace for `counter++`.
14. Explain why `volatile` does not make `counter++` atomic.
15. Compare `synchronized`, `AtomicLong`, and local reduction.
16. Describe a deadlock caused by acquiring two locks in opposite orders.
17. Identify the happens-before edges in a task/`Future` example.
18. Why can reading a concurrently modified array yield an inconsistent snapshot?
19. Explain false sharing and memory-bandwidth contention.
20. Explain NUMA within a single shared address space.
21. Describe the payload fields needed for a partition-sum message.
22. Why is a Java object reference not a wire format?
23. Compute the byte size of a packet holding `int32` count and `c` `int32` values.
24. Compute total payload bytes for 100,003 integers split across 13 messages.
25. Distinguish application payload bytes from physical network bytes.
26. Contrast local-task data ownership with message-passing task ownership.
27. Implement an `ExecutorCompletionService` loop collecting partials by ID.
28. Force tasks to finish out of submission order and verify results still match.
29. Implement big-endian `int32` encode/decode.
30. Craft a malformed packet claiming two ints while holding only one, and verify rejection.
31. Prove why each task ID must contribute at most once.
32. State the consequence of retrying a side-effecting task without idempotency.
33. Distinguish a timeout from a confirmed failure.
34. Trace duplicate replies after a coordinator retry.
35. Explain why retries must pin the input snapshot version.
36. Contrast strong consistency with eventual consistency.
37. Construct an update scenario causing partial sums to span inconsistent snapshots.
38. Distinguish scatter, gather, and reduce.
39. Why can a barrier stall indefinitely if a worker crashes?
40. Prove the lower bound `T_p ≥ max(W/p, S)`.
41. Compute Amdahl speedup for `s=0.1` and `p=8`.
42. Explain how `m*latency` penalizes many tiny messages.
43. Explain how to measure bytes/s, latency, and throughput separately.
44. Generate the 100,003-element input using the lesson's formula.
45. Prove one 103-element period sums to 0.
46. Compute the sum of the remaining 93 entries (`−30`).
47. Sum the four shared partial sums `−39, −62, 3, 68`.
48. Verify 12 full chunks of 8,192 plus a final chunk of 1,699.
49. Run all 4,372 short-array codec configurations.
50. Test empty, singleton, negative, and `Integer.MIN_VALUE` arrays.
51. Extend the simulation with bounded in-flight tasks.
52. Design a protocol with task ID, version, checksum, and deadline.
53. Outline a real TCP worker process and list differences from the demo.
54. Design a test simulating worker crash + retry without double-counting.
55. Compute `p`-processor efficiency as `speedup/p`.
56. Compare a tiny parallel loop against serial execution.
57. Identify a workload with data skew and show how to repartition it.
58. Analyze network shuffle cost for a key-based group-by.
59. State when hybrid per-node shared memory + inter-node messaging is ideal.
60. Write a decision matrix choosing among shared, distributed, and hybrid for a concrete workload.

### Final Checklist

- Have you identified the **execution unit and address space** of each worker?
- Is data shared directly or transferred via messages?
- Is input kept **read-only / snapshotted / versioned** during computation?
- Are data race, deadlock, visibility, and false-sharing risks addressed?
- Are **coverage, deduplication, and task ID matching** verified?
- For distributed designs, are schema, serialization, network latency, and bandwidth accounted for?
- Are partial failures, retries/idempotency, and timeouts modeled cleanly?
- Does reduction match integer vs. floating-point requirements?
- Are work/span, load balance, and real overhead measured?
- Are concurrency, in-flight messages, and memory budgets bounded?
- Is an **in-JVM message simulation** clearly separated from a real distributed system?
- Are results checked against a serial oracle and edge cases?

**Conclusion:** the fundamental distinction is not "one machine vs. many machines," but **whether workers share a directly addressable memory space and how they communicate**. Shared-memory makes slicing an in-RAM array and collecting partials straightforward, yet demands exact synchronization around mutable state. Distributed-memory forces explicit ownership/partitioning, message protocols, and handling of network latencies, data versions, retries, and partial failures. Hybrid systems combine both; the right choice depends on **dataset footprint, task granularity, communication cost, consistency/fault guarantees, and empirical benchmark evidence**.
