# Implementing Graceful Shutdown and Verifying Zero Ownership Loss

Graceful shutdown is the process of taking an instance out of service, stopping intake of new work, finishing or handing off owned work, and releasing resources within a bounded time window. For JVM applications, shutdown must coordinate the HTTP server, consumers, executors, queues, connection pools, buffers, leases, and dependencies. Closing the process cleanly is only part of the job; what matters is never losing accepted work and never letting two workers both write results as if each were still the valid owner.

This practical lab builds a verifiable shutdown procedure for a JVM application running in a container or on a host. You implement stop signals, readiness, draining, checkpointing, commit/ack, ownership release, and ordered resource closing. Fault-injection scenarios then verify that in-progress work is completed or can be safely taken over by another worker.

## 1. Objectives and Ownership Definition

In this lab, ownership is the right to process a unit of work or a data partition at a given point in time. That right may be represented by a consumer assignment, a database lease, a time-bounded lock, a claim token, or a versioned state record. The worker owning the work is responsible for processing it, persisting results, and transitioning state per the defined protocol.

Ownership is not merely an in-memory **ownerId** variable. It must be confirmed by the storage system or broker so that after a process stops, another worker can determine what state the work is in and whether it is permitted to take over.

### 1.1. Distinguishing Work Item States

| State | Meaning | Action on Shutdown |
|---|---|---|
| READY | Work durably accepted, not yet claimed by any worker | Leave in queue or stop claiming more |
| CLAIMED | Worker took processing ownership, side effects not yet started | Complete claim safely or release conditionally |
| RUNNING | Worker is executing | Drain, checkpoint, or cooperatively cancel |
| CHECKPOINTED | Progress durably saved | Hand off so another worker resumes from checkpoint |
| COMMITTING | Persisting results or committing offsets | Finish transaction within bounds; verify outcome |
| COMPLETED | Results durably persisted | Ack/commit per protocol |
| RETRYABLE | Work incomplete and retryable | Nack/requeue or wait for lease expiration |
| FAILED/DEAD_LETTER | Final failure policy reached | Record error and evidence before finishing |

Never treat in-heap `RUNNING` state as the sole proof that work was accepted. If the process dies, in-memory state vanishes. The queue or store must retain durable information distinguishing unprocessed, currently claimed, and completed work.

### 1.2. Invariants to Protect

A compliant implementation must uphold the following invariants:

1. Every accepted work item retains a durable record until reaching a policy-defined terminal state.
2. Incomplete work is never acked, committed, or removed from the queue.
3. Ownership is granted and transferred via atomic operations or equivalent versioned/leased protocols.
4. An old worker cannot write results after ownership has transferred to a new worker.
5. Checkpoints advance forward only after corresponding data is durably persisted.
6. Retries or redeliveries may happen; side effects must be idempotent or protected by fencing/versioning.
7. Shutdown has a deadline; if draining does not finish in time, remaining work must have a clear recovery path.
8. Resources are closed only after tasks needing them have completed or been checkpointed/handed off.

In distributed systems, you cannot assume exactly-once execution from graceful shutdown alone. A task can execute a side effect and then crash before acking. The broker will redeliver the task and the side effect may be invoked again. Safe designs typically combine at-least-once delivery, idempotency, transactions/outboxes, or fencing tokens to achieve non-duplicated business outcomes.

## 2. Graceful Shutdown Lifecycle

Controlled shutdown must transition states in order. Steps may run concurrently once dependencies are clearly mapped, but you must never close a resource still needed by draining work.

~~~mermaid
flowchart TD
    A["RUNNING: accept requests and tasks"] --> B["DRAINING: readiness=false"]
    B --> C["Stop accepting new requests and claims"]
    C --> D["Drain owned work"]
    D --> E{"Completed within deadline?"}
    E -->|Yes| F["Commit/ack durable results"]
    E -->|No| G["Checkpoint or cooperative cancel"]
    G --> H["Safely release claims / wait for lease recovery"]
    F --> I["Close executors and dependencies"]
    H --> I
    I --> J["TERMINATED"]
~~~

### 2.1. Phases

**Phase 1 — Mark the Instance as Stopping**

- Transition internal state to **DRAINING**.
- Mark readiness false so the load balancer stops sending new requests.
- Stop schedulers creating new work, scheduled producers, and periodic jobs.
- Log the shutdown timestamp and reason.

**Phase 2 — Stop Intake**

- Stop listeners or instruct the HTTP server to stop accepting new connections/requests.
- Pause/stop consumer polling or stop fetching new batches.
- Stop claiming new leases.
- Wait briefly for readiness changes to propagate to the load balancer if the environment requires propagation delay.

**Phase 3 — Drain Owned Work**

- Continue serving already-accepted requests while within the deadline.
- Keep connections, executors, and buffers needed by running tasks open.
- Renew leases/heartbeats while the worker still holds ownership and makes progress.
- Do not assign new work to draining workers.
- Track in-flight task counts and remaining time.

**Phase 4 — Complete or Hand Off**

- Completed tasks: persist side effects durably, update completion state, and only then ack/commit.
- Long tasks: save a checkpoint at a safe boundary, stop the task cooperatively, and release ownership conditionally matching owner/token.
- Uncheckpointable tasks: intentionally stop renewing the lease and allow expiry/recovery to reassign ownership once the lease expires.
- If the broker supports revoke callbacks or cooperative rebalancing, finish valid commits before returning assignments.

**Phase 5 — Close Resources**

- Wait for task runners to terminate.
- Close consumers/producers, HTTP clients, connection pools, schedulers, and executors in dependency order.
- Flush necessary logs/metrics and close files/sockets.
- Confirm no active workers remain before the process exits.

### 2.2. Resource Closing Order

A practical rule is closing from intake toward processing, and closing dependencies last:

1. Readiness and ingress.
2. Producers/schedulers generating new work.
3. Consumers/pollers and new claim mechanisms.
4. Running tasks and checkpoints/commits.
5. Executors after tasks have completed.
6. Connection pools, HTTP clients, and dependencies used by tasks.
7. Buffer pools, files, sockets, and telemetry exporters.
8. Final log flush and process exit.

Exact ordering depends on architecture. For instance, a consumer may need the connection pool to commit offsets or write checkpoints, so the pool must remain open until after commit. Never close the database before draining tasks have saved their results.

## 3. Managing the Shutdown Deadline

Graceful shutdown always has a time limit. Container orchestrators, process supervisors, or deployment platforms may send a stop signal and then force-kill the process once the grace period expires.

Let:

- `T_grace`: total time allowed from when termination begins.
- `T_preStop`: time consumed by `preStop` hooks or actions before the stop signal.
- `T_propagation`: time for readiness changes to propagate to the routing layer.
- `T_drain`: maximum time allocated to running requests/tasks.
- `T_cleanup`: time to commit, close resources, and flush telemetry.
- `T_margin`: reserve for scheduler, GC, network, and operational variance.

The budget must satisfy:

\[
T_{preStop} + T_{propagation} + T_{drain} + T_{cleanup} + T_{margin} \leq T_{grace}
\]

In Kubernetes, the **terminationGracePeriodSeconds** countdown begins before running **preStop**; therefore, `preStop` duration consumes the same termination budget. Do not add a `preStop` duration outside the grace period.

Use a monotonic clock such as **System.nanoTime()** to track remaining time inside the process. Wall clocks can jump due to NTP or system clock changes; they suit logging/auditing, not deadline timers.

### 3.1. Nested Deadlines

Each request/task needs its own deadline shorter than remaining drain time. If a request can wait 30 seconds on a pool while shutdown has only 10 seconds left, the task cannot finish on time.

Illustrative budget example:

| Time Allocation | Budget |
|---|---:|
| Total grace period | 45 seconds |
| Propagation and hooks | 5 seconds |
| Drain requests/tasks | 30 seconds |
| Commit and cleanup | 5 seconds |
| Safety margin | 5 seconds |

These values are examples only. Measure actual p95/p99 drain times and set bounds based on SLOs, task durations, commit times, and platform policies.

### 3.2. When the Deadline Approaches

Do not wait until the final second to handle unfinished tasks. Set two milestones:

- **drainDeadline**: stop waiting for natural completion while enough time remains for checkpointing/cancellation.
- **hardDeadline**: point by which the process must exit before the orchestrator force-kills it.

Upon reaching `drainDeadline`:

1. Stop accepting additional tasks.
2. Send cooperative cancellation to long-running tasks.
3. Request checkpointing if supported by tasks.
4. Wait for checkpoints/commits within the reserved cleanup window.
5. Conditionally release ownership or stop renewing leases so recovery can take over.
6. Close resources and exit before `hardDeadline`.

If a task does not support interruption, never assume **Thread.interrupt()** will stop it immediately. Task designs must check cancellation tokens at safe points and apply timeouts to I/O.

## 4. Implementing Stop Signals in JVM Applications

The JVM can receive **SIGTERM** or **SIGINT** and execute shutdown hooks. Hooks do not run in every situation: **SIGKILL**, process crashes, power loss, or **Runtime.halt()** can bypass hooks. Thus, shutdown hooks are only the graceful path; lease expiry, durable queues, and recovery form the safety net when a process disappears abruptly.

### 4.1. Shutdown Coordinator Principles

Build a coordinator with one-way state transitions:

- **RUNNING**: accepts requests and claims tasks.
- **DRAINING**: accepts no new work; completes or hands off owned work.
- **STOPPED**: resources closed.

State transitions must be idempotent. If two shutdown signals arrive, the coordinator must not run cleanup twice or release a claim already taken over by another worker.

Java pseudocode example:

~~~java
public final class ShutdownCoordinator {
    private final AtomicReference<State> state =
        new AtomicReference<>(State.RUNNING);

    private final Readiness readiness;
    private final Ingress ingress;
    private final WorkConsumer consumer;
    private final WorkRunner runner;
    private final ResourceRegistry resources;

    public void beginDrain() {
        if (!state.compareAndSet(State.RUNNING, State.DRAINING)) {
            return; // Idempotent: already stopping
        }

        readiness.markNotReady();
        ingress.stopAcceptingNewRequests();
        consumer.stopPollingAndNewClaims();
        runner.stopSchedulingNewWork();
    }

    public void shutdown(Duration totalBudget) throws InterruptedException {
        long hardDeadline = System.nanoTime() + totalBudget.toNanos();
        beginDrain();

        Duration cleanupReserve = Duration.ofSeconds(5);
        long drainDeadline = hardDeadline - cleanupReserve.toNanos();

        boolean drained = runner.awaitInFlight(remaining(drainDeadline));

        if (!drained) {
            runner.requestCooperativeCheckpointAndCancel();
            boolean safeToStop = runner.awaitCheckpointOrSafeStop(
                remaining(hardDeadline)
            );
            if (!safeToStop) {
                runner.stopRenewingUncheckpointedClaimsForLeaseRecovery();
            }
        }

        consumer.commitOnlyCompletedWork(remaining(hardDeadline));
        consumer.releaseIdleClaimsConditionally(remaining(hardDeadline));

        resources.closeInDependencyOrder(remaining(hardDeadline));
        state.set(State.STOPPED);
    }

    private Duration remaining(long deadline) {
        return Duration.ofNanos(
            Math.max(0L, deadline - System.nanoTime())
        );
    }
}
~~~

The interfaces in the example are abstractions to map onto your framework. **commitOnlyCompletedWork()** must know precisely which items are durably complete. **releaseIdleClaimsConditionally()** must check owner and fencing tokens. Never commit an entire batch blindly if any task in that batch remains incomplete.

### 4.2. Using a Shutdown Hook

Example of registering a process-level hook:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    try {
        shutdownCoordinator.shutdown(Duration.ofSeconds(35));
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
}, "graceful-shutdown"));
~~~

The hook should invoke an already-initialized coordinator. Avoid initializing new dependencies inside the hook or relying on execution order across multiple hooks, as hook ordering is not guaranteed. Hooks need deadlines and phase logging.

If shutdown is interrupted, log the state and continue protecting work durability. Never mark all tasks complete just to exit faster.

### 4.3. Stopping ExecutorService

For an executor, **shutdown()** stops accepting new tasks while letting submitted tasks complete. **awaitTermination()** waits for a bounded duration. **shutdownNow()** requests stopping via interrupt and returns unstarted tasks; it does not guarantee running tasks finish immediately.

~~~java
executor.shutdown();

if (!executor.awaitTermination(drainTimeout.toMillis(),
                              TimeUnit.MILLISECONDS)) {
    taskRegistry.requestCooperativeCancellation();
    boolean checkpointed = taskRegistry.awaitSafeCheckpoint(cleanupTimeout);

    List<Runnable> neverStarted = executor.shutdownNow();
    taskRegistry.requeueUnstarted(neverStarted);

    if (!checkpointed) {
        taskRegistry.leaveUnfinishedWorkRecoverableByLeaseExpiry();
    }

    if (!executor.awaitTermination(cleanupTimeout.toMillis(),
                                   TimeUnit.MILLISECONDS)) {
        log.error("Executor still has active tasks at hard deadline");
    }
}
~~~

Before calling **shutdownNow()**, know whether unstarted tasks are persisted durably in a queue or exist only in executor memory. If the queue is heap-only, tasks returned by **shutdownNow()** must be requeued or persisted before process exit. Never ignore the list of unstarted tasks.

Do not close database pools while tasks still need connections to commit/checkpoint. For virtual-thread executors, lighter thread creation does not change drain, deadline, and ownership requirements.

## 5. Stopping Intake and Draining Requests

### 5.1. Readiness vs. Liveness

- **Readiness** answers whether the instance should receive new traffic.
- **Liveness** answers whether the process is healthy or needs a restart.

When shutdown starts, readiness should become false. Do not mark liveness false; doing so may cause the orchestrator to restart the process mid-drain.

A readiness endpoint can return not-ready when the coordinator is `DRAINING`. Load balancers need time to update backends. For keep-alive connections, WebSockets, or long polling, define explicit policies to close or allow completion within the deadline.

### 5.2. HTTP Ingress

Procedure for HTTP servers:

1. Mark readiness false.
2. Wait for the routing layer to stop sending new requests for the measured propagation interval.
3. Stop accepting new connections/requests.
4. Let in-flight requests finish within the deadline.
5. For requests exceeding the deadline, cancel cooperatively and return an appropriate status if connections remain open.
6. Close listeners and client resources after requests finish.

Do not treat readiness returning 503 as proof that no new requests arrive. Measure requests accepted after drain begins and inspect actual ingress.

### 5.3. Scheduled Jobs and Producers

Schedulers can spawn new tasks while shutdown is draining. Stop schedulers/producers before waiting for in-flight work. Otherwise, active task counts may never drop to 0.

For batch producers, track which batches were durably published and which remain in memory. If a publish may have succeeded yet the client timed out before receiving the response, use idempotency keys or status verification to prevent duplicate publishing.

## 6. Consumers, Queues, and Offsets During Shutdown

Consumers must separate stopping polling from completing already-received messages. Each broker system has its own semantics, yet the general principle is to ack/commit only durably completed work.

### 6.1. Consumer Drain Procedure

1. Stop polling/fetching new batches or pause partitions.
2. Track received messages and tasks currently processing.
3. Let tasks finish within the deadline.
4. Persist side effects durably.
5. Commit offsets/ack completed portions per broker semantics.
6. Requeue/nack or let visibility timeouts/leases expire for incomplete portions.
7. Close the consumer once no commits remain in flight.

If a consumer processes multiple messages in parallel within one partition, never commit past an earlier incomplete message's offset. For example, if offset 101 finished yet 100 is still running, committing up to 102 can make the broker skip 100 after a restart. Track contiguous completed offsets or use per-message acks if supported by the broker.

### 6.2. Example of Non-Contiguous Completed Offsets

| Offset | Processing State | Can Commit Next Offset? |
|---:|---|---|
| 100 | Running | Not yet |
| 101 | Durably completed | Not yet, because 100 is unfinished |
| 102 | Durably completed | Not yet, because 100 is unfinished |
| 103 | Durably completed | Not yet, because 100 is unfinished |

Once offset 100 completes durably, you may commit up to 104 if the broker uses next-offset commit semantics. Verify the convention of your broker.

### 6.3. Never Ack Before Side Effects

Typical safe sequence:

1. Execute side effect.
2. Commit durable data/transaction.
3. Record completion state or outbox in the same transaction if possible.
4. Ack message or commit offset.

If you ack before the side effect, a crash can lose the message before data is written. If the side effect finishes yet ack fails to run, the message may be redelivered. Use idempotency keys per message/business operation so reprocessing does not duplicate side effects.

## 7. Ownership via Leases and Fencing Tokens

A worker can own work through a time-bounded lease. Leases let another worker take over if the previous owner dies or loses connectivity. However, **lease_until** alone is insufficient: an old worker might pause for a long time, its lease expires, a new worker claims it, and then the old worker wakes up and continues writing.

Fencing tokens solve the stale-owner problem by pairing every claim with a monotonically increasing generation. Target resources accept writes only from the latest token.

### 7.1. Minimal Ownership Record

A work item can store:

| Field | Meaning |
|---|---|
| `work_id` | Work identifier |
| `state` | `READY`, `RUNNING`, `CHECKPOINTED`, `COMPLETED`... |
| `owner_id` | Worker holding the claim |
| `lease_until` | Lease expiration time per the store's clock |
| `fencing_token` | Generation incremented on every claim |
| `checkpoint_version` | Saved progress version |
| `updated_at` | Update timestamp for audit |

Lease expiration should be evaluated using the clock of the store or broker owning the lease. Clocks across two workers can drift apart; avoid relying purely on local clocks to decide which worker owns the item.

### 7.2. Atomic Claim

Hypothetical SQL example for databases supporting `RETURNING`; exact syntax varies by DBMS:

~~~sql
UPDATE work_item
SET owner_id = :worker_id,
    state = 'RUNNING',
    lease_until = CURRENT_TIMESTAMP + :lease_duration,
    fencing_token = fencing_token + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE work_id = :work_id
  AND (
      (state IN ('READY', 'RETRYABLE', 'CHECKPOINTED')
       AND owner_id IS NULL)
      OR
      (state = 'RUNNING' AND lease_until < CURRENT_TIMESTAMP)
  )
RETURNING fencing_token, checkpoint_version;
~~~

The worker proceeds only if the claim succeeds and returns a `fencing_token`. If zero rows are updated, the item is held by another owner or not in a claimable state.

If using a broker with partition ownership or visibility timeouts, the broker may supply an equivalent token/epoch. Use the broker's official mechanism instead of inventing an in-memory owner flag.

### 7.3. Renewing Leases

A worker renews only while still holding the matching token:

~~~sql
UPDATE work_item
SET lease_until = CURRENT_TIMESTAMP + :lease_duration,
    updated_at = CURRENT_TIMESTAMP
WHERE work_id = :work_id
  AND owner_id = :worker_id
  AND fencing_token = :fencing_token
  AND state = 'RUNNING'
  AND lease_until >= CURRENT_TIMESTAMP;
~~~

If updated row count is 0, the worker must treat ownership as lost or state as invalid. Stop new side effects, stop writing under old assumptions, and switch to recovery/reconciliation.

Heartbeat intervals are normally shorter than lease durations with enough margin for jitter and brief pauses. Do not make leases so short that healthy workers get evicted constantly, nor so long that crash recovery stalls. Test GC pauses, network partitions, and scheduler delays when choosing values.

### 7.4. Conditional Completion or Release

Complete only while owner and fencing token still match:

~~~sql
UPDATE work_item
SET state = 'COMPLETED',
    owner_id = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE work_id = :work_id
  AND owner_id = :worker_id
  AND fencing_token = :fencing_token
  AND state = 'RUNNING';
~~~

Releasing a claim during handoff must also condition on owner/token:

~~~sql
UPDATE work_item
SET state = 'CHECKPOINTED',
    owner_id = NULL,
    lease_until = NULL,
    checkpoint_version = :checkpoint_version,
    updated_at = CURRENT_TIMESTAMP
WHERE work_id = :work_id
  AND owner_id = :worker_id
  AND fencing_token = :fencing_token
  AND state = 'RUNNING';
~~~

If the update affects zero rows, never assume release/completion succeeded. The worker may have lost the lease or another owner may have taken over. Log the event and re-read current state from the store before deciding the next step.

### 7.5. Fencing Where Side Effects Are Written

Fencing tokens work only if the system receiving side effects also checks the token or version. For example:

- A database stores **last_fencing_token** and rejects updates with a smaller token.
- An internal service accepts the token in requests and checks the current generation.
- An operation uses a unique idempotency key and stores results so duplicate requests do not re-apply side effects.

When worker B receives token 8, it must activate generation 8 at the protected sink before producing side effects. The sink stores the highest activated generation and rejects operations with lower tokens; activation at the sink must be atomic. If requirements demand rejecting every side effect immediately after lease expiration or ownership change, the sink must atomically check the token alongside current ownership/lease during the write. When the ownership store and sink are separate systems, an explicit fencing synchronization protocol is needed; if cross-system atomicity cannot be guaranteed, use transactions/outboxes/idempotency and document any remaining handoff window. Never assume the sink automatically learns the new token just because the ownership table updated.

If worker A held token 7, its lease expired, and worker B received token 8 and activated token 8 at the sink, any subsequent writes from A with token 7 must be rejected. Checking tokens only on the ownership table without checking where side effects occur still lets A send payments or publish messages after losing ownership.

## 8. Checkpointing and Recovering Long Tasks

Long tasks need checkpoint boundaries so they do not restart from scratch on shutdown. A checkpoint must describe completed progress and contain enough information for a new worker to resume.

### 8.1. Safe Checkpoints

A valid checkpoint must:

- Be durably saved before releasing ownership.
- Have a monotonically increasing version or clear sequence.
- Cover only completed work whose corresponding side effects have committed.
- Be tied to the `work_id` and active `fencing_token` at write time.
- Allow a new worker to read and resume without repeating non-idempotent side effects.

Never write a checkpoint before its corresponding side effects commit. If a checkpoint claims step 50 finished while step 50's side effects are not durable, a new worker may skip that step and lose data.

### 8.2. Batch Checkpointing

Example processing 10,000 records in batches of 100:

- Save a checkpoint after each completed batch.
- Record committed start/end keys or sequences.
- On shutdown, stop taking new batches.
- Wait for the current batch to commit or roll back.
- Write the final checkpoint if the batch completed.
- Release the lease with the current owner/token.

If an in-progress batch is cancelled before commit, roll back the transaction and let the new worker reprocess that batch. If side effects hit systems outside the transaction, use per-record or per-batch idempotency keys.

### 8.3. Outbox and Transaction Boundaries

When a task updates a database and then publishes an event, the database commit can succeed while publishing fails. A transactional outbox persists the business update and event record in the same transaction; a publisher sends the event afterward and marks it sent. This enables recovery when shutdown hits between the two steps.

For side effects that cannot share one transaction, design sagas/compensation or idempotency. Never claim exactly-once merely because the consumer commits offsets after the handler returns.

## 9. Coordinating with Kubernetes and Process Supervisors

### 9.1. Kubernetes Termination Flow

When a Pod is terminated, Kubernetes starts the grace period, runs **preStop** if configured, and sends a stop signal to container processes. When the grace period ends, surviving processes may receive `SIGKILL`. Details vary by runtime and configuration; verify your platform version.

Fields to coordinate:

- **terminationGracePeriodSeconds**: total time allowed for termination.
- **preStop**: action before stop signal; its duration consumes the grace period.
- **Readiness probe**: removes the Pod from new traffic.
- **Application**: transitions to `DRAINING`, stops accepting/claiming, and drains.
- **PodDisruptionBudget**: limits simultaneous Pod disruptions during certain voluntary disruptions; does not replace durable ownership or recovery.

Illustrative manifest example:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: service
      lifecycle:
        preStop:
          exec:
            command: ["/app/bin/begin-drain"]
      readinessProbe:
        httpGet:
          path: /ready
          port: 8080
~~~

**/app/bin/begin-drain** is an illustrative command that must exist in the image; it calls the coordinator to mark readiness false and stop intake. You can add a measured propagation wait after triggering drain. The application still needs idempotent `SIGTERM` handling and an internal deadline shorter than the grace period to complete cleanup.

### 9.2. Process Supervisors and systemd

With `systemd` or a process supervisor, verify which stop signal is sent, wait duration, timeout behavior, and restart policy. Ensure the application receives `SIGTERM` rather than a shell wrapper swallowing it. When launching via shell scripts, use **exec** so the JVM process replaces the shell where appropriate.

Test shutdown through real operational paths: rollouts, scale-downs, node drains, service stops, and restarts. Calling shutdown methods directly in unit tests does not verify that orchestrator signals actually reach the JVM.

## 10. Lab 1 — Draining In-Flight HTTP Requests

**Objective:** verify the instance stops accepting new requests while already-accepted requests finish within the deadline.

**Setup:**

- Run two replicas of a test HTTP service.
- One test endpoint holds requests for several seconds and then writes a result.
- Readiness endpoint reflects `RUNNING`/`DRAINING` state.
- Metrics record active requests and requests accepted after drain begins.

**Execution:**

1. Send a batch of long-running requests to replica A.
2. Mark A's readiness false and begin shutting down A.
3. Keep sending requests through the load balancer.
4. Observe new requests routing to replica B.
5. Wait for in-flight requests on A to finish.
6. Confirm A closes its listener and exits before the hard deadline.

**Expected results:**

- Zero new requests are routed to A after the propagation window.
- Already-accepted requests on A complete or return controlled cancellation results per contract.
- Active requests drop to 0 before closing dependencies.
- Replica B continues serving normally.
- No errors caused by closing pools before requests finish.

**Variant:** make a request longer than the drain deadline. Confirm cancellation triggers, the client receives an appropriate response, and no partial side effect is reported as success.

## 11. Lab 2 — Consumer Drain Without Message Loss

**Objective:** prove in-progress messages are completed/acked or reassigned after shutdown.

**Setup:**

- Use a test queue/broker with durable delivery.
- Run two consumer workers A and B.
- Each message has a unique `message_id`, and side effects write to a results table with an idempotency key.
- Log received, started, completed, acked, and redelivered states.

**Execution:**

1. Publish a batch of messages.
2. Let A receive several messages and start processing.
3. Trigger graceful shutdown on A while a message is running.
4. A stops polling new messages and drains current messages.
5. For completed messages, persist side effects and then ack.
6. For messages that cannot finish in time, do not ack; release/requeue or let visibility timeout expire.
7. B receives reassigned messages and continues processing.
8. Reconcile published messages against completed, retryable, or dead-letter states.

**Expected results:**

- No messages vanish from both the queue and durable store.
- Incomplete messages are reassigned or recovered via lease expiry.
- Completed messages have durable side effects prior to ack.
- Redelivered messages create no duplicate side effects thanks to idempotency.
- A never acks an incomplete message just to shut down faster.

**Reconciliation:** `published = completed + retryable/queued + dead_letter + currently_owned`, computed over the exact same message set while deduplicating by `message_id`. If the broker tracks an in-flight state separately, include that state in reconciliation.

## 12. Lab 3 — Leases, Checkpoints, and Fencing Tokens

**Objective:** verify an old owner cannot continue writing after its lease expires and a new worker acquires ownership.

**Setup:**

- A work-item table with `owner_id`, `lease_until`, `fencing_token`, `state`, and `checkpoint_version`.
- Two workers A and B with distinct IDs.
- A sink that validates fencing tokens before accepting writes.
- Short lease durations in the test environment to observe recovery.

**Execution:**

1. A claims a work item and receives token 1.
2. A runs several steps and saves a durable checkpoint.
3. Trigger shutdown on A; A stops taking new work and attempts conditional claim release.
4. Fault variant: kill A before releasing; wait for lease expiration.
5. B reclaims the work item and receives a new token higher than A's.
6. Intentionally have A attempt to send a side effect with the old token.
7. The sink must reject A's write; B resumes from checkpoint and finishes.
8. Reconcile owner, token, checkpoint, and final outcome.

**Expected results:**

- Only the current token is accepted by the store.
- Worker A cannot renew, complete, or write side effects with the old token.
- B reads the committed checkpoint and resumes from the right position.
- Claims/releases are conditional; updates with mismatched owner/token fail explicitly.
- Lease expiry serves as the recovery path when shutdown hooks do not run.

**Race variant:** have A and B try to claim simultaneously when the lease expires. Only one atomic claim succeeds. If both manage to write, the fencing/claim protocol does not protect ownership.

## 13. Lab 4 — Shutdown Between Side Effect and Ack

**Objective:** prove the system handles the window where a side effect committed yet the ack did not complete.

**Execution:**

1. Consumer receives message M.
2. Handler writes the side effect to the database using idempotency key M.
3. Stop the process right after database commit but before ack.
4. Start a new consumer and let the broker redeliver M.
5. The new consumer attempts the side effect again.
6. Verify the idempotency store returns the prior outcome or prevents duplicate writes.
7. Ack the message after confirming the durable result.

**Expected results:** the message may be reprocessed, yet the business side effect takes effect only once. If a side effect cannot be protected via idempotency or transactions, document the duplicate risk explicitly and provide reconciliation.

## 14. Lab 5 — Exhausted Deadline and Forced Termination

**Objective:** prove the system still recovers when graceful shutdown lacks enough time.

**Execution:**

1. Run a task longer than the grace period.
2. Trigger shutdown and record timestamps for readiness, intake stop, drain, checkpoint, and cleanup.
3. At `drainDeadline`, request cooperative cancellation.
4. Verify checkpoint or retryable state is persisted.
5. If needed, terminate the process before `hardDeadline`; in another variant, simulate a crash bypassing hooks.
6. Start a new instance and inspect claim/lease recovery.
7. Confirm no work item is lost from durable storage and stale workers are fenced.

**Expected results:** unfinished tasks are taken over per policy, never marked `COMPLETED`, never lose checkpoints, and never allow two valid owners to write concurrently.

Never use `SIGKILL` in production for testing. Use an isolated environment with bounded messages/test data.

## 15. Measurement and Evidence

A shutdown is considered successful only with evidence across lifecycle, ownership, and resource layers.

### 15.1. Required Metrics

| Group | Metrics | Question |
|---|---|---|
| Lifecycle | `shutdown_started`, `shutdown_phase`, `shutdown_duration` | Which phases did shutdown traverse and how long did it take? |
| Ingress | `readiness`, `accepted_after_drain`, `active_requests` | Is the instance still accepting new requests? |
| Consumer | `poll_enabled`, `in_flight_messages`, `ack/nack`, `lag` | Which messages are held and committed? |
| Ownership | `active_claims`, `lease_renew_success/failure`, `lease_expired`, `reassigned` | Are there ownership gaps or multiple owners? |
| Fencing | `stale_token_rejected`, `token_generation` | Are old workers rejected? |
| Checkpoint | `checkpoint_version`, `checkpoint_age`, `checkpoint_write_failure` | Is progress persisted durably? |
| Executor | `active_threads`, `queued_tasks`, `rejected_tasks`, `termination_time` | Which tasks are running or unstarted? |
| Pool | `active`, `pending`, `acquire_timeout`, `close_state` | Are dependencies kept open until drain completes? |
| Buffer | `in_use_bytes`, `outstanding_buffers`, `release_count` | Are buffers returned after cancellation? |
| Recovery | `redelivery`, `retry`, `duplicate_suppressed`, `recovery_delay` | Is work taken over cleanly? |

### 15.2. Logs and Traces

Each lifecycle log entry should include:

- `instance_id`, `process_id`, deployment/revision.
- `shutdown_id` or `correlation_id` for a shutdown event.
- `work_id`/`message_id`, `owner_id`, and `fencing_token` when ownership applies.
- Phase, UTC timestamp, and remaining deadline time.
- Outcome of claim/renew/release/commit/ack and affected row counts.
- Checkpoint version and committed position.
- Reason for cancellation or timeout.

Never log sensitive payloads, auth tokens, or full message contents. Ownership logs need sufficient detail for reconciliation while obeying access control and retention policies.

### 15.3. Reconciling Zero Ownership Loss

Use a reconciliation table after each test run:

| Quantity | Source | Condition |
|---|---|---|
| Total accepted work items | Durable queue/store | Immutable during reconciliation window |
| `COMPLETED` | Results store | Side effects committed |
| `READY`/`RETRYABLE` | Queue/store | Claimable by another worker |
| `RUNNING`/`CLAIMED` | Ownership store | Has valid owner and active lease |
| `CHECKPOINTED` | Checkpoint store | Has durable version and progress |
| `DEAD_LETTER` | Dead-letter store | Has reason and handling policy |
| Missing | Reconciliation calculation | Must equal 0 |

Depending on the model, states may be mutually exclusive or an item may have a checkpoint alongside `RUNNING` state. Define counting sets cleanly to avoid double counting.

General invariant:

\[
Accepted = Completed + Recoverable + Active + DeadLetter
\]

Where `Recoverable` includes unowned `READY`, `RETRYABLE`, or `CHECKPOINTED` items, and `Active` includes items with valid active claims. Count by unique `work_id` on a consistent snapshot. If reconciliation disagrees, do not claim zero data loss until the discrepancy is explained.

## 16. Graceful Shutdown Operational Runbook

### Step 1 — Confirm Reason and Budget

- Identify whether shutdown is due to rollout, scale-down, node drain, restart, or incident.
- Confirm the orchestrator/supervisor grace period.
- Check recent p95/p99 drain duration and in-flight task counts.
- Ensure remaining replicas have capacity to absorb traffic.

### Step 2 — Mark DRAINING

- Set readiness false.
- Record `shutdown_id` and timestamp.
- Stop schedulers/producers.
- Verify the routing layer stops sending new traffic to the instance.

### Step 3 — Stop Polling and New Claims

- Pause consumers or stop fetching.
- Stop claiming new leases.
- Keep heartbeats alive for owned tasks while they still make progress.
- Record the list of in-flight `work_id`s.

### Step 4 — Drain and Checkpoint

- Wait for tasks to finish within the drain budget.
- Check nested deadlines of requests and dependencies.
- For long tasks, persist checkpoints after commit.
- When drain budget expires, issue cooperative cancellation.
- Never ack/commit incomplete tasks.

### Step 5 — Commit and Hand Off

- Commit side effects before acking.
- Commit only contiguously completed offsets per broker semantics.
- Release claims using current `owner_id` and `fencing_token`.
- If release fails, re-read state; never assume ownership transferred.
- If the process crashes, let lease expiry/recovery handle handoff and fence stale workers.

### Step 6 — Close Resources

- Wait for executors/task runners to finish.
- Close consumers, connection pools, and clients in dependency order.
- Release buffers/files/sockets.
- Flush telemetry/logs.
- Ensure process exits before the hard deadline.

### Step 7 — Post-Shutdown Verification

- Confirm instance left routing.
- Confirm no claims remain under the old instance, except leases intentionally left to expire.
- Reconcile work items against the invariant.
- Check redeliveries/retries and duplicate suppression.
- Confirm a new replica picked up work needing recovery.
- Record results and any deadline overruns.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Closing only the HTTP listener | Consumers still accept new work | Coordinate all ingress/producers/consumers |
| Marking readiness false too late | Instance keeps receiving traffic while closing | Put readiness first in shutdown |
| Acking before committing side effects | Messages lost on process crash | Commit durably before acking |
| Committing offsets past incomplete messages | Skips messages after restart | Commit only contiguous completed offsets |
| Releasing leases without owner/token checks | Old worker may release new worker's claim | Conditional updates with owner and fencing token |
| No fencing | Stale workers write after lease expiry | Validate generation where side effects happen |
| Stopping heartbeats immediately when drain starts | Leases expire while tasks are still running | Renew while still owning and progressing |
| Renewing leases forever despite hung tasks | Blocks recovery indefinitely | Deadlines, progress checks, and cancellation |
| Calling `shutdownNow()` immediately | Running tasks interrupted mid-side-effect | Cooperative checkpoint first, interrupt later |
| Closing pools too early | Tasks cannot commit/checkpoint | Close in dependency order |
| Relying solely on shutdown hooks | Crashes/`SIGKILL` bypass graceful path | Durable queues, lease expiry, idempotency |
| Excluding `preStop` from grace period | Process receives `SIGKILL` before cleanup | Compute one total deadline with safety margin |
| Checkpointing before commit | New worker skips unpersisted side effects | Commit side effects before checkpointing |
| Ignoring unstarted tasks in executors | In-memory tasks vanish on exit | Requeue or persist durably before exit |

## 18. Acceptance Criteria

A graceful shutdown and ownership implementation is accepted only when:

- [ ] Readiness transitions to false before stopping new request intake.
- [ ] HTTP ingress, schedulers, producers, and consumers all stop accepting new work.
- [ ] In-flight tasks are tracked and drained within the deadline.
- [ ] Leases are renewed while workers remain valid and conditionally released on handoff.
- [ ] Old workers cannot renew, complete, or write side effects using old fencing tokens.
- [ ] Durable side effects occur prior to ack/commit.
- [ ] Offset commits never advance past incomplete messages.
- [ ] Incomplete tasks are checkpointed, requeued, or recovered via lease expiry.
- [ ] Unstarted executor tasks are saved/requeued before process exit.
- [ ] Connection pools and buffers close only after tasks needing them finish.
- [ ] Shutdown hooks have deadlines and run idempotently.
- [ ] Crash scenarios bypassing hooks still recover cleanly.
- [ ] Reconciliation `Accepted = Completed + Recoverable + Active + DeadLetter` shows zero missing work items.
- [ ] Race, redelivery, duplicate side effect, and stale-owner tests have recorded results.
- [ ] Process exits before the hard deadline with a safety margin.

## 19. Lab Report Template

~~~text
LAB ID:
Service / version / commit:
JVM / container image:
Environment / orchestrator:
Replica count:
Grace period:
Shutdown trigger:
Start and end timestamps (UTC):

Lifecycle:
  readiness_false_at:
  stop_ingress_at:
  stop_polling_at:
  drain_started_at:
  drain_completed_at:
  cleanup_completed_at:
  process_exit_at:

Work ownership:
  accepted_count:
  completed_count:
  recoverable_count:
  active_claim_count:
  dead_letter_count:
  missing_count:
  old_owner_id / fencing_token:
  new_owner_id / fencing_token:
  lease_renew_failures:
  stale_write_rejections:

Message handling:
  ack_count:
  nack_or_requeue_count:
  redelivery_count:
  duplicate_suppressed_count:
  committed_offset:
  highest_contiguous_completed_offset:

Checkpoint:
  checkpoint_version_before:
  checkpoint_version_after:
  checkpoint_write_failures:
  resume_position:

Resources:
  active_requests_at_exit:
  active_threads_at_exit:
  pool_active_at_close:
  outstanding_buffers_at_exit:
  open_files_or_sockets:
  cleanup_duration:

Acceptance criteria:
Observed evidence:
PASS / FAIL / INVALID / ABORTED:
Missing or duplicate work:
Deadline overrun:
Root cause / follow-up:
Owner / due date:
Evidence links:
~~~

The report must tie each `work_id`/`message_id` to its final state and fencing token. Matching total counts alone are insufficient if one work item is lost and another is counted twice.

## 20. Lab Conclusion

Safe graceful shutdown is a deadline-bounded ownership handoff protocol. The old instance stops taking new work, finishes committable work, checkpoints or returns incomplete work, and only then closes resources. Durable queues/stores and lease expiry protect against sudden crashes; fencing tokens prevent old owners from writing after ownership transfers; idempotency protects side effects upon message redelivery.

The lab succeeds only when both the graceful path and crash-recovery path are verified, reconciliation shows zero missing work items, and old workers are proven unable to write using expired ownership.
