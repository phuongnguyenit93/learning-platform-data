# Graceful Shutdown vs. Hard Termination

In the **Operations and Observability** chapter of the **DATA_PROCESSING** module, a data pipeline can continuously read, normalize, filter, transform, join, group, and aggregate using Java Collections, the Stream API, `ExecutorService`, or batch, streaming, and distributed platforms. The challenge is not only **starting up and processing fast**, but also **how to shut down without losing data, double-writing, or leaving resources hung**.

For example, a service has 8 workers processing transactions. During a new release, the platform asks the old version to stop. If a process vanishes right after receiving an event before writing output, the event can be lost if its offset was already acknowledged. If output was written yet the offset was not acknowledged, the event can be reprocessed and double-written. Shutdown behavior and checkpoint/commit boundaries therefore directly determine **data correctness**.

This lesson distinguishes:

- **Graceful shutdown:** stop accepting new work, let accepted work finish or hand off safely, finalize state, and close resources in order.
- **Cooperative forceful shutdown request:** request rapid task cancellation, e.g., `ExecutorService.shutdownNow()` sends interrupts; tasks may or may not respond.
- **Process-level hard termination:** the OS terminates the process immediately, e.g., `SIGKILL`. You cannot rely on `finally`, JVM shutdown hooks, flushing, or checkpointing running.

After this lesson, you will know how to design deadline-bounded shutdown workflows, distinguish Java 17 API behaviors, measure queue drain progress, manage DB/API calls, and build data verification checks across restarts.

## 1. Why Is Pipeline Shutdown Part of Data Processing Design?

A pipeline may span multiple stages:

```mermaid
flowchart LR
    A["Source / broker"] --> B["Reader"]
    B --> C["Queue + worker"]
    C --> D["Normalize / filter / join"]
    D --> E["Aggregate"]
    E --> F["Writer / sink"]
    F --> G["Checkpoint / ack"]
```

Upon receiving a stop command, you cannot merely ask **"was `shutdown()` called?"** You must know:

1. Is new data still entering the reader?
2. How many items or chunks were accepted yet remain in queues?
3. Which items are workers currently processing, and do they hold DB/API calls, locks, or connections?
4. Which changes are **durably committed**, and which reside only in memory?
5. Can the source replay unfinished items? How far have checkpoints/offsets advanced?
6. Did writers flush, close, commit, or roll back cleanly?
7. How long is the process allowed to wait before the OS forcefully kills it?

**The critical boundary is durable confirmed data state, not thread state alone.** A finished worker does not prove output committed; conversely, an interrupted worker may have already persisted partial writes before stopping.

## 2. Comparing the Three Termination Modes

| Dimension | Graceful shutdown | Fast-stop request via interrupt | Hard process termination |
| --- | --- | --- | --- |
| Example | Close intake, `ExecutorService.shutdown()`, wait to drain | `shutdownNow()`, `Future.cancel(true)` | `SIGKILL`, process terminated immediately |
| New work | Stops accepting new work | Stops accepting new work | Process no longer exists |
| Running tasks | Typically allowed to finish within deadline | **Requested** to stop via interrupt | Stopped by OS, non-cooperatively |
| Queued tasks | Can continue processing before closing | `shutdownNow()` returns unstarted tasks from executor queue | Lost from process memory; must recover from durable source |
| `finally`/shutdown hooks | Have a chance to run if time allows | Task `finally` may run if task actually exits | Not guaranteed to run |
| Commit/checkpoint | Can finalize in order | Only safely completed portions are confirmed | Cannot finish new steps after kill |
| Main risk | Takes too long, hangs on untimed I/O | Tasks ignore interrupts, unfinished side effects | In-RAM state lost, data requires replay |
| Verification | Queue drained, in-flight = 0, output committed and offset valid | Tasks stopped, unfinished work recorded for replay | Reconcile durable source, checkpoints, and sink after restart |

**Never call `shutdownNow()` "instant thread killing."** This API attempts to prevent queued tasks from starting and **tries** to interrupt running tasks. If a task swallows interrupts, blocks in non-interruptible I/O, or loops without checking interrupt flags, it may keep running. Java provides no safe, general mechanism to forcefully kill arbitrary code inside a thread.

By contrast, `SIGTERM` is typically a termination request signal that can be caught for cleanup; `SIGKILL` cannot be caught or delayed to run in-process cleanup. Power loss, kernel crashes, or hardware faults can also occur with zero warning.

## 3. Graceful Shutdown Lifecycle

An operable workflow is **stop intake → drain → persist/checkpoint → close**, bounded by deadlines and an escalation path when deadlines expire.

```mermaid
flowchart TD
    A["RUNNING: reading and accepting work"] --> B["Receive stop request"]
    B --> C["STOP_ACCEPTING: close ingress / stop polling"]
    C --> D["DRAINING: wait for workers and queues to finish"]
    D --> E{"Finished within deadline?"}
    E -->|Yes| F["Finalize commit/checkpoint, flush output"]
    F --> G["Close DB / HTTP / consumer / producer"]
    G --> H["TERMINATED: graceful stop"]
    E -->|No| I["Request cancellation of unfinished tasks"]
    I --> J["Short wait and record state needing replay"]
    J --> K["System deadline: may be hard-killed"]
```

### Step 1 — Stop Accepting New Work

Work sources can be HTTP requests, internal queues, batch triggers, or brokers:

- Transition the instance to **not ready for new load** and stop spawning new batches.
- Stop calling `submit/execute` for new tasks on the executor; late arrivals must be rejected or held cleanly by the upstream intake.
- For Kafka/streaming consumers, use the library's pause/stop-polling/drain mechanisms consistent with consumer-group rules; never pause arbitrarily in ways that violate heartbeat, rebalance, and offset commit protocols.
- For multi-stage pipelines, stop **upstream producers before downstream writers**, never closing a writer while workers are still preparing to flush outputs.

An `accepting=false` flag helps coordinate, yet cannot eliminate races between checking the flag and calling `submit()`. The executor itself must be shut down or the intake gate properly synchronized; callers invoking `submit()` must handle `RejectedExecutionException`.

### Step 2 — Drain Queues and Running Tasks

**Draining** means allowing accepted work to finish or hand off safely before closing resources. Signals to monitor:

```text
accepted_tasks
queued_tasks
running_tasks
completed_tasks
failed_tasks
uncommitted_items
last_durable_checkpoint
```

The executor queue dropping to 0 is encouraging yet **insufficient**: workers may still be running or writers may not have committed. Monitor queues, active workers, pending DB writes, transaction states, and unacknowledged items together.

### Step 3 — Finalize Durable Writes and Checkpoints

When an item counts as complete only after output writes succeed, the safe sequence is typically:

```text
Read item
  → normalize / validate / join / aggregate
  → write output successfully, commit
  → acknowledge / checkpoint completed input position
```

If you **ack/checkpoint before committing output**, crashing can lose the item permanently. If you **commit output then crash before ack**, the item can replay: the sink must be idempotent, using unique keys or proper transactions to avoid double writes.

When output and checkpoint live in separate systems, you do not automatically get an atomic transaction spanning both. Design for replay, idempotency, transactional outbox, or actual transactional/checkpoint protocols supported by your platform.

### Step 4 — Close Resources in Order

Once no active work remains, flush writers, close connections/files/HTTP clients, close consumers/producers, and release resources. `try-with-resources`, `finally`, and shutdown hooks assist cleanup, yet closing each resource must have a **deadline** and error handling. Do not hold a database connection open for minutes waiting on queue drain if transaction scopes can be tightened.

## 4. Java 17 APIs You Must Distinguish

| API | Meaning | What it does **not** guarantee |
| --- | --- | --- |
| `executor.shutdown()` | Initiates orderly shutdown; rejects new tasks, continues running submitted ones | Does not wait for tasks to finish |
| `executor.awaitTermination(timeout, unit)` | Waits for executor termination or timeout/interrupt | Does not send stop signals or cancel tasks itself |
| `executor.shutdownNow()` | Attempts to stop waiting tasks, interrupts active tasks, returns unstarted task list | Does not guarantee active tasks stop immediately; does not recover returned tasks automatically |
| `future.cancel(false)` | Attempts to cancel unstarted task; does not interrupt if already running | Does not undo already-executed side effects |
| `future.cancel(true)` | Attempts cancel, permits interrupting running task | Does not guarantee closing network I/O or rolling back DB |
| `Thread.currentThread().interrupt()` | Re-sets the current thread's interrupt flag | Does not itself throw exceptions or halt all computation |
| `Thread.interrupted()` | Reads **and clears** the current thread's interrupt flag | Differs from `isInterrupted()`, which only reads status |
| `Runtime.addShutdownHook(...)` | Registers work to run on normal JVM shutdown | Does not run on `SIGKILL` or `Runtime.halt()`; does not get unlimited execution time |

**Standard sequence for shutting down an executor** typically looks like:

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        // Route unstarted work identities to replay mechanism if needed.
        if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
            // Alert: tasks still refusing to stop.
        }
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

This snippet is only a **lifecycle skeleton**; `neverStarted` holds unstarted `Runnable` instances from the executor queue, which do not inherently carry data IDs, checkpoints, or replay persistence. Real pipelines must attach `taskId`/`batchId` and retain durable input sources.

Notably, `shutdown()` **is not equivalent to** `awaitTermination()`, and `shutdownNow()` **is not equivalent to** `SIGKILL`.

## 5. Complete Java 17 Example: One Pipeline, Two Stop Modes

This example simulates 15 events, a 3-worker executor, and a bounded queue. Each worker sleeps 200 ms before "writing" data into a `ConcurrentHashMap`. `putIfAbsent` simulates deduplicating writes by `eventId`.

Commands to run after saving as `PipelineStopDemo.java`:

```text
javac PipelineStopDemo.java
java PipelineStopDemo graceful
java PipelineStopDemo force
```

This is **self-contained illustrative Java 17 code** requiring no database or framework. Counts in `force` mode vary across runs depending on thread scheduling.

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class PipelineStopDemo {
    record Event(String id, long amountVnd) {}

    static final class Pipeline {
        private final ThreadPoolExecutor executor =
            new ThreadPoolExecutor(
                3, 3,
                0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(20),
                new ThreadPoolExecutor.AbortPolicy()
            );

        // In-RAM demo sink: NOT durable across process crashes!
        private final Map<String, Long> output =
            new ConcurrentHashMap<>();
        private final AtomicBoolean accepting =
            new AtomicBoolean(true);
        private final AtomicInteger accepted = new AtomicInteger();
        private final AtomicInteger rejected = new AtomicInteger();
        private final AtomicInteger started = new AtomicInteger();
        private final AtomicInteger finished = new AtomicInteger();
        private final AtomicInteger newWrites = new AtomicInteger();
        private final AtomicInteger interrupted = new AtomicInteger();

        void submit(Event event) {
            if (!accepting.get()) {
                throw new RejectedExecutionException(
                    "Pipeline no longer accepting work"
                );
            }
            try {
                executor.execute(() -> process(event));
                accepted.incrementAndGet();
            } catch (RejectedExecutionException ex) {
                rejected.incrementAndGet();
                throw ex;
            }
        }

        private void process(Event event) {
            started.incrementAndGet();
            try {
                // Simulate interruptible I/O.
                TimeUnit.MILLISECONDS.sleep(200);

                // Simulated "commit" occurs only after processing completes.
                Long previous =
                    output.putIfAbsent(event.id(), event.amountVnd());
                if (previous == null) {
                    newWrites.incrementAndGet();
                } else if (previous.longValue() != event.amountVnd()) {
                    throw new IllegalStateException(
                        "Same eventId with differing value"
                    );
                }
            } catch (InterruptedException e) {
                interrupted.incrementAndGet();
                Thread.currentThread().interrupt();
            } finally {
                finished.incrementAndGet();
            }
        }

        void stopGracefully() throws InterruptedException {
            accepting.set(false);
            executor.shutdown(); // Reject new tasks, drain existing queue.

            if (!executor.awaitTermination(4, TimeUnit.SECONDS)) {
                System.out.println("Drain deadline expired: escalating to cancel");
                List<Runnable> neverStarted = executor.shutdownNow();
                System.out.println(
                    "Tasks never started at escalation: "
                        + neverStarted.size()
                );
                boolean stopped =
                    executor.awaitTermination(2, TimeUnit.SECONDS);
                if (!stopped) {
                    System.err.println(
                        "Warning: workers still refusing to stop"
                    );
                }
            }
        }

        void requestForceStop() throws InterruptedException {
            accepting.set(false);
            List<Runnable> neverStarted = executor.shutdownNow();
            System.out.println(
                "Tasks never started, removed from queue: "
                    + neverStarted.size()
            );
            boolean stopped =
                executor.awaitTermination(2, TimeUnit.SECONDS);
            if (!stopped) {
                System.err.println("Tasks still running after shutdownNow");
            }
        }

        void ensureShutdown() {
            if (!executor.isTerminated()) {
                executor.shutdownNow();
            }
        }

        void report() {
            System.out.printf(
                "accepted=%d rejected=%d started=%d finished=%d%n",
                accepted.get(), rejected.get(),
                started.get(), finished.get()
            );
            System.out.printf(
                "newWrites=%d interrupted=%d persistedInMemory=%d%n",
                newWrites.get(), interrupted.get(), output.size()
            );
            System.out.printf(
                "queue=%d active=%d terminated=%s%n",
                executor.getQueue().size(),
                executor.getActiveCount(),
                executor.isTerminated()
            );
        }
    }

    public static void main(String[] args)
            throws InterruptedException {
        String mode = args.length == 0 ? "graceful" : args[0];
        if (!mode.equals("graceful") && !mode.equals("force")) {
            throw new IllegalArgumentException(
                "Choose 'graceful' or 'force'"
            );
        }

        Pipeline pipeline = new Pipeline();
        try {
            for (int id = 1; id <= 15; id++) {
                pipeline.submit(
                    new Event("E-%03d".formatted(id), id * 1_000L)
                );
            }

            // Let some workers begin; force may interrupt them.
            TimeUnit.MILLISECONDS.sleep(100);
            if (mode.equals("graceful")) {
                pipeline.stopGracefully();
            } else {
                pipeline.requestForceStop();
            }
            pipeline.report();
        } finally {
            // In case main fails/is interrupted before stopping.
            pipeline.ensureShutdown();
        }
    }
}
```

### Reading the Output

In `graceful` mode, given the simulated sleep and 4-second deadline, a normal run outputs:

```text
accepted=15 rejected=0 started=15 finished=15
newWrites=15 interrupted=0 persistedInMemory=15
queue=0 active=0 terminated=true
```

This is **illustrative output under normal conditions**, not a guarantee that every machine matches exact timings or that every `awaitTermination` call succeeds. On slow machines or if real tasks exceed the deadline, the escalation branch can run.

In `force` mode, unstarted tasks are typically drained from the queue and sleeping tasks receive interrupts:

```text
Tasks never started, removed from queue: <varies by schedule>
accepted=15 rejected=0 started=<n> finished=<m>
newWrites=<k> interrupted=<i> persistedInMemory=<k>
queue=0 active=0 terminated=true
```

`<n>`, `<m>`, `<k>`, `<i>` above are placeholders, **not fixed output**. If the executor did not terminate within the deadline, `active` and `finished` can even change after printing the report.

Key takeaways:

1. `executor.shutdown()` keeps already-accepted work running; `shutdownNow()` does not.
2. `sleep()` can throw `InterruptedException`, letting workers stop cooperatively. `Thread.currentThread().interrupt()` restores the interrupt flag for higher-level coordination.
3. `finally` increments `finished` even when a task stops on interrupt, because "finished executing" **differs from** "committed successfully."
4. `newWrites` counts new keys put into `ConcurrentHashMap`, not records committed to a database.
5. `putIfAbsent` illustrates in-process idempotency only. If the JVM dies, the map and counts vanish; replay must rely on durable brokers/files/DBs and true idempotent sinks.
6. `accepted` counts tasks accepted by the executor; never infer all accepted tasks ran or wrote successfully when `shutdownNow()` occurs.
7. The `accepting` flag politely holds producers back, while `executor.shutdown()`/`shutdownNow()` is the hard gate against submit races. Real services must also handle multiple producers and rejection paths.

**Why doesn't the example auto-acknowledge offsets?** Because the simulation has no durable source. With a real broker, offsets are acknowledged per policy only after output commits; interrupted or queued tasks must be replayed or transitioned to a retryable state.

## 6. What Makes a Worker Handle Interrupts Properly?

Interrupts are **cooperative signals**. With interrupt-aware blocking APIs like `Thread.sleep` or `BlockingQueue.take`, the thread can receive `InterruptedException`. Long processing loops should check status appropriately and exit at a consistent boundary.

```java
void processBatch(List<Record> records)
        throws InterruptedException {
    for (Record record : records) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException(
                "Stopping before next item"
            );
        }
        // Process one unit that can complete or roll back safely.
        processOne(record);
    }
}
```

This illustrative snippet assumes `Record` and `processOne` are defined by the application. The caller is responsible for rollback or ensuring uncommitted items are replayed.

**Never swallow interrupts and keep looping indefinitely:**

```java
try {
    TimeUnit.SECONDS.sleep(1);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Exit/delegate to caller instead of blindly continuing work.
    return;
}
```

Conversely, do not arbitrarily interrupt midway through an unrecoverable update. Organize work into units with clear checkpoints and transactions so workers can stop **before** or **after** a safe boundary.

Not all I/O responds identically to interrupts. JDBC calls, HTTP requests, native libraries, or lock acquisitions may require **query timeouts**, **request timeouts**, **connection timeouts**, and library-specific cancel methods. `Future.cancel(true)` does not automatically close sockets or roll back DB transactions.

### Stopping a `CompletableFuture`

`CompletableFuture.cancel(true)` transitions the future into cancelled state if successful, yet **do not assume it interrupts the thread running the task** like an executor's `FutureTask`: for `CompletableFuture`, the `mayInterruptIfRunning` parameter does not directly interrupt the running task.

Therefore pipelines using `supplyAsync`/`thenCompose` need timeouts/cancellation at I/O clients and stages, backed by appropriate cancellation tokens or flags. Observing a cancelled future at the caller **is not sufficient guarantee** that external requests stopped or writes did not happen.

## 7. Safe Shutdown with Transactions, Checkpoints, and Idempotency

### Three Points Where an Item Can Stop

Suppose event `E-101` is read from a broker and written to a DB:

| Moment stop occurs | DB output | Offset/ack | What must happen on restart |
| --- | --- | --- | --- |
| Before write | Absent | Unacknowledged | Re-read and process normally |
| After commit yet before ack | Present | Unacknowledged | May be re-read; sink must enforce idempotency |
| After valid commit and ack | Present | Acknowledged | No need to replay that event in normal flow |

Dangerous case:

```text
Source ACK → process dies → DB not written yet
```

If the source thinks the item is done and never redelivers it, output is **lost**. Do not try to fix this by calling `shutdown()`; the bug lies in the **write/ack ordering** of the design.

### Example Sink with a Unique Key

In PostgreSQL, you can create a table recording processed events:

```sql
CREATE TABLE processed_events (
    tenant_id UUID NOT NULL,
    event_id TEXT NOT NULL,
    amount_vnd NUMERIC(18, 0) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, event_id)
);

INSERT INTO processed_events(tenant_id, event_id, amount_vnd)
VALUES (:tenant_id, :event_id, :amount_vnd)
ON CONFLICT (tenant_id, event_id) DO NOTHING;
```

`:tenant_id` is a named-parameter placeholder of a corresponding library, not plain `PreparedStatement` syntax. Key `(tenant_id, event_id)` prevents duplicate storage **within tenant scope**. Real applications must also check whether an existing event ID arrived with conflicting content rather than silently accepting data conflicts, and enforce proper tenant authorization before writing.

**Note:** A unique key protects only this table. If the same event also updates a revenue summary table, writing `processed_events` and updating the aggregate must be coordinated in an appropriate transaction; otherwise an event can be marked processed while the total remains un-updated. An HTTP API or external sink additionally requires receiver-side idempotency.

### Chunks and Checkpoints in Batch

In chunk-oriented pipelines:

1. Reader fetches a finite chunk.
2. Processor normalizes/filters/joins per rules.
3. Writer writes and commits the chunk's output.
4. Restart/checkpoint state updates consistently with committed progress per framework capabilities.

If `shutdownNow()` stops a worker mid-chunk, determine **whether that chunk committed**. Never mark an entire chunk succeeded merely because some items passed `ItemProcessor`. With non-transactional sources (files/APIs), distinguish in-RAM read cursors from durably persisted checkpoints.

## 8. Stopping in Streaming and Distributed Systems

### Streaming Consumers

A consumer can hold many polled messages not yet written to the sink. Safe shutdown sequence:

- Stop polling new batches and pause/suspend producers feeding worker queues.
- Let already-received messages finish or explicitly identify the portion needing replay.
- Commit offsets/checkpoints **only for safely completed messages**; with parallel processing, track contiguous completed offsets rather than taking the highest finished offset and skipping unfinished earlier ones.
- Close consumers/producers per library API and thread-ownership rules; never share a single-threaded consumer across threads if disallowed by the library.

Example: a partition has offsets 10, 11, 12. Offset 12 finishes first while 11 is still running. Confirming progress up to 12 under "everything before 12 is done" semantics would cause restart to skip 11. Track the **contiguous completed prefix** or rely on framework-managed partition/offset assignment and commits.

Kafka has its own concepts of offsets, group rebalances, and commits; some streaming platforms integrate state checkpointing and transactional sinks natively. **Never equate "message read" with "processed and properly committed."**

### Stateful Windows and Event Time

In time-windowed pipelines, windows may be open when a stop arrives:

- Checkpoint incomplete window state per engine capabilities.
- Preserve watermarks/timestamps and late-event metadata needed for recovery.
- Never force-emit an incomplete aggregate marked "final" just to stop fast.
- On restart, unacknowledged events may replay; design deduplication and sink upserts/retractions accordingly.

### Distributed Multi-Worker Systems

Each worker has its own queues and in-flight work. Graceful shutdown must be coordinated cluster-wide: stop assigning new work, drain by partition, persist checkpoints, and hand off ownership. One worker stopping does not mean **the whole job** finished.

During retries/rescales, the same partition can rerun on another node; outputs need appropriate idempotency keys, versions, or transactions. Measure `active_partitions`, `uncommitted_events`, and unconfirmed checkpoints per worker to spot where shutdown hangs.

## 9. OS Signals, JVM Shutdown Hooks, and Containers

### Distinguishing `SIGTERM` and `SIGKILL`

On Unix-like environments:

- `SIGTERM` is normally used to ask a process to terminate. Under standard configurations, the JVM initiates shutdown and runs registered shutdown hooks, though exact behavior depends on environment, launch scripts, and signal handlers.
- `SIGINT` typically occurs on interactive `Ctrl+C` and can trigger shutdown.
- `SIGKILL` terminates the process immediately without letting the app catch signals, finish open transactions, or run shutdown hooks.
- `System.exit(...)` initiates JVM shutdown; `Runtime.halt(...)` terminates abruptly, bypassing normal shutdown sequences.

Never build data correctness on the assumption that shutdown hooks always run. They **do not** replace checkpoints and replayable sources.

### What Should a Shutdown Hook Do?

The snippet below illustrates registering a hook requesting a deadline-bounded service stop:

```java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> {
        try {
            pipeline.stopAccepting();
            boolean drained =
                pipeline.awaitDrain(2, TimeUnit.SECONDS);
            if (!drained) {
                pipeline.requestCancellation();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            pipeline.requestCancellation();
        }
    }, "pipeline-shutdown-hook")
);
```

This is **conceptual code**, assuming `pipeline` exposes three stop-coordination methods; it is not the class defined in `PipelineStopDemo`. In production, hooks should be **idempotent**, deadline-bounded, avoid infinite blocks, and depend only on still-active components. If multiple hooks run, the JVM guarantees no execution order among them.

### In Containers / Kubernetes

When an orchestrator requests a container to stop:

1. The orchestrator stops or drains traffic routed to the instance; the application must still close intake reliably rather than assuming requests vanish instantaneously.
2. The process usually receives a **termination grace period** to handle the stop request.
3. Once expired, the platform forcefully kills the process.

Illustrative manifest snippet:

```yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: data-processor
      image: example/data-processor:1.0
      ports:
        - containerPort: 8080
      readinessProbe:
        httpGet:
          path: /ready
          port: 8080
        periodSeconds: 5
```

This configuration **does not implement graceful shutdown by itself**. The application must flip readiness/intake, manage in-flight work, enforce closing deadlines, and handle timeouts. Furthermore, platform hook latency, load-balancer endpoint removal, and route propagation delays consume part of the stop budget. Measure real shutdown times under load.

Verify the application process actually receives termination signals (e.g., proper entrypoint and PID 1 handling); size the grace period to match drain needs rather than raising it indefinitely to mask broken retry/checkpoint logic.

## 10. Observing Shutdown State: Metrics, Logs, and Traces

Clear shutdown states distinguish "draining" from "hung":

```text
RUNNING
  → STOP_ACCEPTING
  → DRAINING
  → FLUSHING_AND_CHECKPOINTING
  → TERMINATED

deadline-exceeded branch:
  → CANCELLATION_REQUESTED
  → TERMINATED or STOP_TIMEOUT
```

| Metric or log | Meaning during stop | Alert to watch |
| --- | --- | --- |
| `shutdown_started_at` / `shutdown_duration_seconds` | When stop started, how long it took | Exceeded stop budget |
| `pipeline_shutdown_state` | Which stop phase was reached | Stuck indefinitely in `DRAINING` |
| `ingress_accepting` | Still accepting new items? | Still accepting after stop requested |
| `executor_queue_depth` | How many tasks remain queued | Queue not draining |
| `in_flight_items` / `active_workers` | How much work is actively running | Hung tasks |
| `writer_pending_batches` | Output not yet flushed/committed | Hung writer or DB |
| `last_committed_checkpoint` | Latest durable progress | Offset advanced ahead of output |
| `items_committed_total` | Items committed successfully | Not advancing while workers active |
| `items_replayed_total` | Items reprocessed after restart | Abnormal retry spike |
| `shutdown_escalations_total` | Stops requiring forced cancel instead of clean drain | Inadequate grace period or slow downstream |

These metric names are **illustrative**, not built into Java libraries. With Prometheus/Micrometer, standardize names and units and use histograms for durations. Never attach per-item IDs as high-cardinality metric labels; use structured logs/traces for `runId`, `batchId`, and protected business keys.

Example state logs:

```text
INFO state=STOP_ACCEPTING runId=B-2026-11-29 reason=deployment
INFO state=DRAINING queued=23 inFlight=4 committed=1173
INFO state=FLUSHING queued=0 inFlight=0 pendingWrites=1
INFO state=TERMINATED committed=1200 checkpoint=offset-1200
```

Never rely on a single "shutdown requested" log line as proof a job finished. Verify **terminal log + consistent sink/checkpoint state**, with zero unrecovered work outside durable retry queues.

## 11. Designing Deadlines and Escalation Scenarios

Treat shutdown duration as a **finite budget**, not `awaitTermination(Long.MAX_VALUE, ...)`. Suppose a service has at most 30 seconds before forced termination:

| Phase | Illustrative budget |
| --- | ---: |
| Stop intake, stop polling/routing | 3 seconds |
| Drain running tasks and chunks | 18 seconds |
| Flush, checkpoint, close resources | 5 seconds |
| Buffer for escalation/interrupt and logs | 4 seconds |
| **Total** | **30 seconds** |

These numbers are examples; real budgets depend on environment, batch sizes, I/O timeouts, and consumer closing behavior. An API request with a 120-second timeout will struggle to drain within an 18-second budget without proper cancellation support.

Escalation policy:

1. **Drain deadline exceeded:** keep intake closed, record unfinished item counts, and cancel cancellable tasks.
2. **Cancel deadline exceeded:** report stuck state; never commit checkpoints for uncommitted items.
3. **Hard-killed:** accept that unflushed RAM/logs may be lost, recover from durable state.
4. **Restart:** replay unacknowledged work; reconcile counts/sums/IDs, enforce idempotency, and block publication if invariants fail.

**Never report "graceful shutdown succeeded" merely because a process exited with code 0**, if outputs remain unacknowledged or queued tasks were dropped without a replay path. Conversely, a process exiting abruptly can still lose zero data if source/sink/ack protocols are designed safely.

## 12. How to Test Both Shutdown Modes

### Test Matrix

| Scenario | Expectation |
| --- | --- |
| Stop when idle | Does not hang, resources close cleanly |
| Stop with full queue | Rejects new items, drains within deadline or records unfinished tasks |
| Stop while worker queries DB | Proper timeout/cancellation/rollback applied |
| Stop mid-chunk partial write | Uncommitted work retried; incorrect totals not published |
| Stop right after commit before ack | Replay produces no duplicate output |
| Stop after ordered ack | No acknowledged event is lost |
| Call shutdown twice | Idempotent flow, no double-close resource errors |
| `shutdownNow()` during `sleep` | Task interrupted and reports proper state |
| Worker intentionally ignores interrupt | `awaitTermination` times out; proper alert fires |
| `SIGKILL` or crash | Does not trust hooks/`finally`; restarts from durable state |
| Multiple parallel partitions | Checkpoints do not skip unfinished offsets |
| API/DB retries active | Sink writes are not duplicated |
| Rolling update deployment | Old instance drains; new instance takes partition/ownership cleanly |

### Reproducible Tests

When testing shutdown in Java, use `CountDownLatch` or controlled synchronization to hold a task at a deterministic point rather than calling `Thread.sleep(10)` and hoping it is running. Example:

```java
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

executor.execute(() -> {
    entered.countDown();
    try {
        release.await();
        // Write output after being allowed to continue.
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

if (!entered.await(2, TimeUnit.SECONDS)) {
    throw new AssertionError("Worker did not start");
}
// Task is now paused at release; test shutdown/shutdownNow here.
```

This snippet is illustrative inside a method having `executor` and importing `CountDownLatch` and `TimeUnit`. Remember to call `release.countDown()` in the graceful-test branch to prevent tests from hanging indefinitely. With `shutdownNow()`, `await()` receives an interrupt and the task exits if coded properly.

After shutdown, verify **real DB or sink output**, not just in-RAM counters. Test these cases:

- Fixed source snapshot of N items: accept only N uniquely committed items or an explicit uncommitted replayable subset.
- Inject crashes at multiple points: before write, mid-transaction, after commit, before ack, after ack.
- Restart with the same `runId`/job instance where supported; confirm zero lost or duplicated IDs.
- Reconcile read, filtered, errored, committed, and pending counts per partition.
- For monetary totals, use integers/`BigDecimal` and compare per-key counts/sums, not just cluster-wide grand totals.

### No Single Formula Fits Every Pipeline

For instance, `accepted = committed + failed + queued` holds only if sets are disjoint, each task produces one output, and all states have stabilized. When a task handles multiple items, filters some, commits some, or retries items multiple times, distinguish:

- **Task attempts:** execution counts, which rise on retries.
- **Business items:** unique input units, typically by `eventId` or `orderId`.
- **Committed output:** data durably persisted to the sink per policy.
- **Checkpoint/ack:** confirmation to the source indicating completed range.

Reconciling at the right grain and by `runId`/partition proves both graceful shutdown and crash recovery.

## 13. Operations by Pipeline Type

| System | What graceful shutdown requires | What hard termination needs to recover |
| --- | --- | --- |
| Java `ExecutorService` | Close intake → `shutdown()` → `awaitTermination()` → close sink | Durable task IDs, idempotent sink, replay uncommitted tasks |
| Spring Batch chunks | Request job stop via framework; finish/roll back active chunk and save state | Valid `JobRepository`/`ExecutionContext`, idempotent writer, matching job parameters |
| JDBC/DB writers | Stop sending new queries; commit/roll back open transactions, close connections | DB transactions and commit verification; upsert or unique keys |
| HTTP API enrichment | Stop issuing new calls; enforce timeouts and drain active requests | Deadline-bounded retries, receiver-side idempotency |
| Kafka/stream consumers | Stop polling cleanly, finish polled batch, commit offsets safely | Broker retains uncommitted events, contiguous offset tracking, dedup sink |
| Stateful streaming engines | Finalize checkpoints/state per engine rules, close operators/sinks | Restore from checkpoints and replay source; handle late events |
| Distributed systems | Stop assigning new work, drain and hand off partitions/workers | Durable checkpoints, ownership/versions, idempotent retries |

In **Spring Batch**, a "stop request" is coordinated at job/step boundaries and is usually cooperative; never assume readers or writers halt instantaneously. Stopped, failed, and abandoned statuses carry distinct operational meanings. Never casually mark a job completed or abandoned before data is reconciled.

In **streaming**, a killed process cannot "fully drain" an unbounded stream; the practical goal is **stop accepting new work, finalize consistent checkpoints, and hand off to another worker**, not processing until "source exhaustion."

## 14. Common Implementation Mistakes

1. **Calling `shutdown()` then immediately closing the DB pool:** Running workers lose connections mid-write.
2. **Believing `shutdownNow()` kills threads immediately:** Uncooperative tasks continue, blowing past shutdown deadlines.
3. **Acking offsets before writer commit:** Crashes lose data with no broker redelivery.
4. **Skipping sink deduplication on replay:** Crashing between commit and ack doubles data.
5. **Checking only the executor queue:** Overlooks running tasks and unflushed writer/broker buffers.
6. **Omitting DB/API timeouts:** Graceful shutdown can hang forever on a stalled call.
7. **Keeping checkpoints only in RAM:** Hard kills wipe progress or obscure what already finished.
8. **Putting heavy work in shutdown hooks:** Hooks aren't guaranteed to run, face deadlines, and may find resources already closed.
9. **Ignoring container signals/entrypoints:** App never receives termination signals.
10. **Falsely marking unstarted tasks "succeeded":** Tasks returned by `shutdownNow()` never ran and must be rescheduled if required.
11. **Treating `CompletableFuture.cancel(true)` as an I/O abort guarantee:** Cancelling future state does not guarantee halting underlying tasks/side effects.
12. **Committing the highest completed offset under parallel execution:** Skips lower unfinished offsets.
13. **Tuning shutdown without checking correctness:** Raising grace periods reduces noise yet fixes no broken commit/ack logic.
14. **Looking solely at process exit code:** Skipping reconciliation of item counts, output versions, and sink state after restart.

## 15. Practice Exercises

**Exercise 1 — Two shutdown modes:** Run `PipelineStopDemo` with `graceful` and `force`. Record accepted, started, finished, interrupted, newWrites, and unstarted tasks. Test processing delays of 50 ms, 500 ms, and 2 seconds; explain how numbers change.

**Exercise 2 — Timeouts and escalation:** Lower the graceful deadline to 300 ms. Observe when `shutdownNow()` triggers and why `terminated=true` does not mean all 15 items were written.

**Exercise 3 — Uninterruptible task:** Write a CPU-bound task that ignores interrupt flags to see that `shutdownNow()` does not stop it immediately. Run only inside a time-bounded practice harness with safe exit guarantees; then fix the task to poll interrupt status periodically.

**Exercise 4 — Durable source:** Replace the in-RAM map with a DB table having unique key `(tenant_id, event_id)`, combining transactions and source checkpoints. Simulate stopping at three points: before commit, after commit before ack, and after ack. Reconcile zero data loss and zero duplicates.

**Exercise 5 — Spring Batch:** Design a chunked CSV-to-JDBC job. Issue a stop request during chunk 3; identify the checkpoint, committed scope, and restart behavior. Explain why deleting job metadata or arbitrarily altering job parameters breaks clean recovery.

**Exercise 6 — Parallel consumer offsets:** Process offsets 10, 11, 12, intentionally finishing 12 before 11. Enforce a contiguous-prefix commit policy and identify the safe commit offset at every step.

**Exercise 7 — Shutdown dashboard:** Build a dashboard tracking `shutdown_state`, queue depth, in-flight work, pending writes, checkpoints, and escalation counts. Simulate a hung writer and propose alert thresholds ahead of the hard-kill deadline.

**Exercise 8 — Rolling deployment:** Design a 30-second shutdown budget allocating time for intake stop, drain, flush, and escalation. Load-test with a slow API and reconcile data on the new instance after the old instance stops.

## Takeaways

**Graceful shutdown** is a state-preserving workflow: **stop intake → finish or hand off accepted work → commit/checkpoint in order → close resources** within budget. **`shutdownNow()` and `cancel(true)` only request cooperative Java cancellation**, not instant process termination; **hard kills** can happen without running any cleanup.

In **DATA_PROCESSING**, the operational objective is not "every thread died," but rather **"every item is safely committed or retains a clear replay path,"** and post-restart outputs still satisfy pipeline invariants. Designing idempotency, durable checkpoints, timeouts, in-flight observability, and data reconciliation from day one is what makes stopping, deploying, and recovering systems reliable.
