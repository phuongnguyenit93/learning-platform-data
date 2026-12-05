# Graceful Shutdown in Containers for Spring Batch Deployments

A Spring Batch Job can run for minutes or hours processing millions of records. If a container is stopped right while writing data, restarting is not merely re-running the app: the system must determine which chunks committed, what state is persisted in `JobRepository`, and whether a new run could duplicate or skip records. Therefore, **graceful shutdown** is part of safe data-processing design—especially when scaling with multi-threaded steps, parallel steps, partitioning, and distributed workers.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, within the **Deployment** chapter, this lesson explains how to coordinate container lifecycles with Spring Batch's stop/restart mechanisms, choose sensible wait budgets, and validate recovery through realistic test scenarios.

## 1. What does graceful shutdown mean?

Graceful shutdown is the process of receiving a stop signal, **halting intake of new work**, letting in-flight tasks finish at a safe boundary, persisting required state, and exiting within the allotted time window.

For Spring Batch, a safe stop typically requires:

1. Stopping intake of new partitions, chunks, or messages from the work source.
2. Requesting active `JobExecution`/`StepExecution` instances to transition to a stopped state via Spring Batch mechanisms.
3. Letting in-flight transactions commit or roll back cleanly; persisting checkpoints for committed data.
4. Observing terminal status in `JobRepository`, logs, and metrics.
5. Closing resources before the container grace period expires; if continuation is needed, restarting cleanly from durable metadata.

**Never equate graceful shutdown with `Thread.interrupt()` or closing the JVM.** The termination signal starts the process, while a safe outcome depends on Spring Batch logic, transactions, readers/writers, and external resources.

| Scenario | Typical outcome | Is graceful guaranteed? |
|---|---|---|
| Kubernetes sends `SIGTERM` with a grace period | App gets a chance to shut down cleanly | Possibly, if the app handles shutdown and time suffices |
| Operator invokes `JobOperator.stop(executionId)` | Spring Batch records stop request; Job stops at a safe boundary | Possibly, if Step/Tasklet logic honors stop requests |
| Container receives `SIGKILL` after grace expires | Process is killed immediately | No |
| Container is OOMKilled | Process may die without running shutdown callbacks | No |
| Node loses power or runtime crashes hard | Process stops abruptly | No |
| Job completes normally | Job finishes with terminal status per business logic | Not a mid-run shutdown scenario |

A sound design must **survive both graceful stops and abrupt kills**. Graceful shutdown reduces how much work needs recovery, yet never replaces restart-safe design.

## 2. What happens when Kubernetes stops a Pod?

When a Pod is deleted, scaled down, gracefully evicted, or replaced during a rollout, kubelet normally executes this sequence:

1. The Pod enters termination; the grace-period countdown begins.
2. If the container defines a `preStop` lifecycle hook, kubelet runs it within the grace period.
3. The container runtime sends a termination signal, typically `SIGTERM`, to the container's main process.
4. The app gets time to close or finish work; once the deadline expires, the runtime can force-kill via `SIGKILL`.

```mermaid
sequenceDiagram
    participant K as Kubernetes/kubelet
    participant A as Java container
    participant B as Spring Batch
    participant R as JobRepository/DB

    K->>K: Start grace period
    opt preStop defined
        K->>A: preStop hook
    end
    K->>A: SIGTERM to PID 1
    A->>B: Request stop/drain
    B->>B: Finish or roll back in-flight work
    B->>R: Persist checkpoint and status
    R-->>B: Confirm
    B-->>A: Finish stop (if time suffices)
    A-->>K: Process exits
    opt Grace period expires before process exits
        K->>A: SIGKILL
    end
```

Time spent in `preStop` **counts against the same grace-period budget**. A `sleep 60` hook in a Pod with `terminationGracePeriodSeconds: 60` can burn the entire window Spring Batch needed to finish a chunk. Never use `preStop` as an unconditional delay.

### PID 1 and JVM signals

In containers, signals go to **PID 1**. If the entrypoint is a shell script launching `java` as a child process without forwarding signals, the JVM may never receive `SIGTERM` in time.

Prefer invoking Java directly:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/batch-app.jar /app/batch-app.jar
ENTRYPOINT ["java", "-jar", "/app/batch-app.jar"]
```

If a shell wrapper is required, replace the shell process using `exec`:

```sh
#!/bin/sh
set -eu
exec java -jar /app/batch-app.jar
```

With Spring Boot, the application shutdown hook normally closes `ApplicationContext` when the JVM receives a normal termination signal. That is a natural hook to **request Spring Batch to stop**. Still, closing the context or enabling web-server graceful shutdown **does not automatically guarantee** a data-processing Step has finished checkpointing.

## 3. Distinguishing Spring Boot graceful shutdown from Spring Batch stop

These three mechanisms solve different problems:

| Mechanism | Role | Limitation |
|---|---|---|
| Kubernetes `terminationGracePeriodSeconds` | Gives the process a window before forced termination | Unaware of where chunks stand |
| Spring Boot `server.shutdown=graceful` | Stops the web server from taking new HTTP requests and drains active ones | Does not replace Job/Step stop protocols |
| Spring Batch `JobOperator.stop(executionId)` | Requests an active `JobExecution` to stop | **Asynchronous** request; does not mean the Job is already `STOPPED` when the call returns |

Key points to remember:

- When asked to stop, Spring Batch records the stop intent and cooperative Steps honor it at safe checkpoints. In chunk-oriented processing, stopping usually occurs **after the current chunk completes**; exact behavior depends on reader, processor, writer, and Step type.
- A Tasklet running a tight `while` loop, calling APIs without timeouts, or blocked on I/O may ignore stop requests until the grace period expires. Long Tasklet logic must poll stop signals or break work into checkpointed units.
- `stop()` is not `kill()`, does not undo already-committed chunks, and does not automatically roll back external non-DB transactions.
- An intermediate status may be `STOPPING` before reaching `STOPPED`. If the process is killed too early, repository metadata may stay `STARTED`/`STOPPING` or lag behind actual state.

In web apps hosting Job admin APIs, `server.shutdown=graceful` helps, yet you still need explicit logic to stop batch intake and coordinate with `JobRepository`.

## 4. Configuring a Kubernetes Job with a grace period

Example Kubernetes Job executing a finite data workload:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: order-import-20261126
  namespace: batch
spec:
  backoffLimit: 1
  template:
    metadata:
      labels:
        app: order-import
    spec:
      restartPolicy: Never
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: registry.example.com/data/order-import:1.0.0
          command: ["java", "-jar", "/app/order-import.jar"]
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "production"
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              memory: "2Gi"
```

Here Kubernetes gives the container a nominal **120-second** window during normal Pod termination. This value does not command Spring Batch to stop: the application must still handle the shutdown event and coordinate with `JobRepository`.

`backoffLimit: 1` controls the **Kubernetes Job controller's** retry policy. It is neither Spring Batch's `retryLimit` nor a semantic `JobInstance` restart. If a replacement Pod launches with altered Job parameters, the system may create a brand-new instance instead of resuming the interrupted execution.

**Critical note:** If Spring Batch stops with `BatchStatus.STOPPED` while the Java process returns exit code `0`, Kubernetes may mark the Pod/Job **Succeeded** even though data remains unprocessed. Conversely, a non-zero exit code can prompt the Job controller to spawn a retry Pod. Design explicit Batch-status-to-exit-code mapping and restart orchestration suited to your workload, and test it before deploying.

### Sizing `terminationGracePeriodSeconds` from measurements

A practical budgeting formula:

```text
T_grace >= T_detection
         + T_stop_intake
         + T_reasonable_worst_in_flight_chunk
         + T_commit_and_checkpoint
         + T_close_resources
         + T_buffer
```

Example with representative measurements:

| Component | Assumed budget |
|---|---:|
| Signal detection and stopping new intake | 5 seconds |
| Finishing active chunk, including I/O | 50 seconds |
| Commit and checkpoint persistence | 10 seconds |
| Closing resources/logging | 10 seconds |
| Buffer for jitter and `preStop` (if used) | 25 seconds |
| **Minimum total to consider** | **100 seconds** |

You might trial `terminationGracePeriodSeconds: 120`, budgeting **80–90 seconds** for application draining and the rest for context closing, logs, and variance. Numbers are illustrative only; measure p95/p99 chunk durations, DB/API timeouts, and multi-worker stop times.

Too short a grace period risks `SIGKILL` mid-transaction; too long keeps old Pods lingering, holding connections or locks and slowing rollouts. An HTTP request with a timeout longer than the grace period or an unbounded chunk signals an architectural flaw to fix.

## 5. Coordinating shutdown with `JobOperator.stop`

The snippet below illustrates listening for Spring's `ContextClosedEvent`, sending stop requests to active executions of **a known Job name**, and waiting up to 75 seconds for terminal states. Its goal is to show the integration hook; production apps must connect it to their own `JobExecution` ownership tracking, logging, and exit-code management.

```java
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.logging.Level;
import java.util.logging.Logger;

import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.launch.JobOperator;
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class BatchShutdownCoordinator {
    private static final Logger LOG =
            Logger.getLogger(BatchShutdownCoordinator.class.getName());
    private static final String JOB_NAME = "orderImportJob";

    private final JobExplorer jobExplorer;
    private final JobOperator jobOperator;

    public BatchShutdownCoordinator(
            JobExplorer jobExplorer, JobOperator jobOperator) {
        this.jobExplorer = jobExplorer;
        this.jobOperator = jobOperator;
    }

    @EventListener(ContextClosedEvent.class)
    public void onContextClosed() {
        List<Long> ids;
        try {
            ids = jobExplorer.findRunningJobExecutions(JOB_NAME).stream()
                    .map(JobExecution::getId)
                    .toList();
        } catch (Exception ex) {
            LOG.log(Level.SEVERE, "Cannot read running executions", ex);
            return;
        }

        for (Long id : ids) {
            try {
                jobOperator.stop(id); // Sends stop request; does not mean already stopped
            } catch (Exception ex) {
                LOG.log(Level.WARNING, "Cannot stop execution " + id, ex);
            }
        }

        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(75);
        while (System.nanoTime() < deadline) {
            boolean stillRunning = false;
            for (Long id : ids) {
                JobExecution current = jobExplorer.getJobExecution(id);
                if (current != null && current.isRunning()) {
                    stillRunning = true;
                    break;
                }
            }
            if (!stillRunning) {
                LOG.info("Batch executions have stopped");
                return;
            }
            try {
                Thread.sleep(250);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                return;
            }
        }
        LOG.warning("Shutdown drain deadline reached; recovery may be needed");
    }
}
```

For this example to work as intended:

- `orderImportJob` must match the exact Job name in `JobRepository`, and `JobOperator`/`JobExplorer` must share the persistent metadata store.
- The snippet assumes **one Pod owns the sole running Job with this name**. In multi-Pod deployments sharing `JobRepository`, `findRunningJobExecutions(JOB_NAME)` returns executions belonging to other Pods too; track **which execution IDs this process actually owns** before calling stop so you never stop another Pod's job.
- The listener runs during normal context shutdown; it **cannot run** on `SIGKILL`, OOMKilled, or node power loss.
- The 75-second wait must be **shorter** than `terminationGracePeriodSeconds` to leave time for resource cleanup. The listener can detect timeouts, yet cannot guarantee the whole system stopped before `SIGKILL`.
- If a Job fans out to remote workers, stopping only the manager does not drain every worker. Workers need their own intake-stop, in-flight finish/rollback, and status-reporting protocols.
- Status polling must always be bounded by a timeout; never wait indefinitely inside a shutdown hook.
- The snippet does not manage exit codes or worker pools/queues directly; add those per your deployment architecture.

In larger systems, a dedicated lifecycle bean (such as `SmartLifecycle`) can order shutdown across schedulers/consumers, Batch Jobs, and data infrastructure. In Spring Boot, `spring.lifecycle.timeout-per-shutdown-phase` governs lifecycle phase waits, yet **does not extend** Kubernetes' grace period or force Steps to stop instantaneously.

## 6. Safe points across chunks, transactions, and checkpoints

In chunk-oriented processing, a chunk is typically read, processed, written, and committed in one transaction. After commit succeeds, Spring Batch updates metadata/`ExecutionContext` per the Step and participating `ItemStream`s. When a stop arrives mid-chunk, the goal is letting the active chunk finish cleanly and persisting status; on a crash, uncommitted transactions typically roll back if the transactional resource supports it.

```mermaid
flowchart TD
    A[Receive SIGTERM and stop request] --> B{Chunk running?}
    B -->|No| E[Finish stop and persist status]
    B -->|Yes| C[Continue processing within allowed limit]
    C --> D{Commit succeeded?}
    D -->|Yes| E
    D -->|No| F[Roll back and recover from checkpoint]
    E --> G[Job STOPPED if stop completed cleanly]
    F --> H[Inspect FAILED or recovery-needed state]
```

Distinguish **transaction commits** from **out-of-transaction side effects**:

| Action | Behavior on stop | Safe design |
|---|---|---|
| DB write inside proper transaction | Uncommitted writes usually roll back | Use proper transaction manager; keep writes inside commit scope |
| HTTP API call creating an order | API call may succeed while DB metadata hasn't committed | Use idempotency keys and reconciliation |
| Publishing messages to a broker | Message may dispatch before checkpoint persists | Use outbox or proper delivery/ACK mechanics |
| Writing temporary files | Partial file may linger after crash | Write to unique temp paths, then publish via controlled state transition |
| Reading via unpositioned cursor | Restart may reread from start or skip items | Use `ItemStream`/checkpoints, keysets, or idempotent partitions |

In multi-threaded steps, reader state and checkpoint positions rarely align cleanly with thread execution order. Never assume setting `saveState=true` makes multi-threaded reading restart-safe. Safe designs usually require independent data partitioning, thread-safe readers, and duplicate-safe writers.

### Long Tasklets and blocking operations

A custom `Tasklet` running a long `while` loop or unbounded blocking I/O reacts slowly to stop requests. Break work into short, bounded units with timeouts, returning control so Spring Batch can check stop flags between iterations:

```java
@Override
public RepeatStatus execute(
        StepContribution contribution, ChunkContext chunkContext) {
    processOneBoundedUnit(); // Bounded by timeout; never holds connections indefinitely
    return RepeatStatus.CONTINUABLE;
}
```

This is a body sketch for a `Tasklet` (imports, bean definitions, and transaction configs omitted). `CONTINUABLE` tells the framework to invoke `execute` again; each pass must stay short enough for stop checks to run promptly. Stopping logic must align with Spring Batch—never return `FINISHED` and mark `COMPLETED` merely because a stop was requested. Prefer splitting long tasks into bounded invocations, updating state, and letting the framework manage Step status.

## 7. Differences across scaling models

Graceful shutdown must reflect how the system parallelizes work.

| Model | Work to drain | Common risk |
|---|---|---|
| Single-threaded step | Active chunk or Tasklet | Overlong chunk or DB timeout exceeding grace period |
| Multi-threaded step | Concurrent chunks in one JVM | Worker threads still writing as context closes; non-thread-safe reader/writer |
| Parallel steps | Multiple `StepExecution`s in one Job | One Step stops early while another still holds transactions/locks |
| Local partitioning | Multiple worker steps in one Pod | Partitions fail to flush metadata before Pod dies |
| Remote partitioning | Manager and workers on separate Pods | Manager exits before receiving results; workers keep running or lose reply path |
| Remote chunking | Message broker and chunk consumers | Message ACKed pre-commit, duplicated, or dropped when consumer dies |

For distributed workers, a sound sequence is:

1. Transition the worker to **draining** and halt new work intake (from scheduler, partition manager, or message consumer).
2. Let in-flight tasks finish within their transactions or roll back cleanly.
3. Confirm results and checkpoints per broker/`JobRepository` contracts.
4. Release unfinished tasks for another worker if redelivery is supported.
5. Exit the Pod while the manager maintains consistent orchestration state.

For brokers, ACK timing, commits, and redelivery depend on Kafka, RabbitMQ, JMS, or your exact technology. You cannot claim end-to-end exactly-once merely by stopping consumers before exit. Writer/DB deduplication remains essential.

Across every model, **mid-run shutdown must never generate duplicate work**. Partition ranges, `JobInstance` identity, checkpointing, and retry rules must remain consistent as Pod counts change.

## 8. Restarting after a graceful stop or crash

Spring Batch uses `JobRepository` to store `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`. This provides the foundation to identify committed work, detect unfinished runs, and resume from recoverable points.

Key statuses to distinguish:

- **`COMPLETED`:** Job/Step finished per business logic. Normally the same `JobInstance` cannot be restarted.
- **`STOPPING`:** Stop request recorded, though the process may still be winding down.
- **`STOPPED`:** Spring Batch-controlled stop finished and metadata updated.
- **`FAILED`:** Execution failed; restartable if the Job is restartable, state is valid, and root causes are fixed.
- **`STARTED` lingering after crash:** Must confirm the old process truly stopped. Metadata lagged due to abrupt termination—never launch a concurrent duplicate `JobInstance` that writes duplicate data.
- **`UNKNOWN`:** Outcome uncertain; investigate before deciding to restart.

Recovery principles:

1. Use a persistent `JobRepository` reachable by new processes; never rely on an in-Pod in-memory database when restarts are required.
2. Preserve **identifying `JobParameters`** so Spring Batch knows which `JobInstance` to restart. Generating a new `run.id` creates a new instance rather than resuming the stopped one.
3. Once an execution is in a restartable state, invoke `JobOperator.restart(executionId)` or the launcher mechanism after verifying safety preconditions.
4. When metadata stays running due to a crash, never treat direct SQL edits as routine. Verify old Pods/workers stopped, inspect transactions and side effects, and run a tested recovery procedure.
5. Design idempotent writers and duplicate detection, because even well-checkpointed systems have a failure window between side effects and metadata commits.

### Kubernetes success does not equal Batch success

Kubernetes judges container state via exit codes and the Job controller. Spring Batch judges business completion via `BatchStatus`/`ExitStatus`. The two can disagree if Java exits without reflecting Batch status.

For instance, a Pod receives `SIGTERM`, executes stop cleanly, Spring Batch enters `STOPPED`, and Java exits 0. The Job controller marks the Pod succeeded, misleading pipelines into assuming all data finished. Resolve this via **exit-code mapping and orchestration**: explicitly decide which exit codes and retry policies apply to rollout stops, deliberate cancellations, and errors. Never rely on infinite Kubernetes retries.

## 9. Observing and troubleshooting

When inspecting a shutdown event, check **three sources** together: Pod/container status, application logs, and Spring Batch metadata.

```bash
kubectl get pod -n batch -l app=order-import -o wide
kubectl describe pod -n batch <pod-name>
kubectl logs -n batch <pod-name> -c worker --timestamps
kubectl get job -n batch order-import-20261126 -o yaml
```

In test environments, `kubectl delete pod -n batch <pod-name>` can simulate Pod termination to observe behavior. For Kubernetes Jobs, the controller may spawn a replacement Pod per retry policy; run this test only in non-production environments with test data.

Signals to measure:

- Time from `SIGTERM` to halting intake, drain duration, and time for Spring Batch to transition `STOPPING` → `STOPPED`.
- Active chunks/partitions at stop time; longest transaction duration, rollback count, retries, and I/O errors.
- `JobExecution`/`StepExecution` status before and after shutdown; `ExecutionContext` updates and read/write/commit counts.
- In-flight, unacked, or redelivered broker messages; checkpoint latency.
- Pod termination reason, exit code, OOMKilled events, Kubernetes Job retry count, and grace-period events.
- Post-restart: total output records, duplicate records, missing records, and total completion time.

| Symptom | What to check | Typical fix |
|---|---|---|
| Pod killed before Job stops | Insufficient grace period; overly long `preStop`; unbounded chunk/I/O | Measure drain time, tune chunks, add timeouts, and size grace period with evidence |
| `SIGTERM` absent from JVM logs | Shell wrapper is PID 1; signal never reaches Java; shutdown hook skipped | Launch Java directly or use `exec` in entrypoint |
| `JobOperator.stop()` returns while Job keeps running | Stop is asynchronous; long Step or stuck I/O | Monitor real status, split Tasklets smaller, bound I/O timeouts |
| Spring Batch `STOPPED` yet Kubernetes Job `Complete` | Process exited 0 despite incomplete data | Map Batch status to exit codes and orchestration logic |
| Retry rereads or duplicates data | Ephemeral checkpoints, non-transactional side effects, altered `JobParameters` | Enforce idempotency, outboxes, checkpoints, stable `JobInstance` identity |
| Metadata stuck `STARTED` after Pod vanished | Hard-killed before updating repository | Confirm no stale execution remains, reconcile data, run controlled recovery |
| Remote workers keep running after manager stops | Missing distributed drain protocol or coordination timeout | Halt task intake, sync partition states, enforce safe redelivery |

Never treat absence of exceptions in logs as proof shutdown succeeded. When Pods hit `SIGKILL`/`OOMKilled`, final logs may not flush; only reconciling `JobRepository` and output data proves recoverability.

## 10. Hands-on graceful shutdown testing

**Scenario:** A Job imports 5 million orders in 500-record chunks, deployable as one Pod or remote partitions. Each chunk takes 3–12 seconds; near the end of the Job, several chunks run slower due to database queries and API calls.

### Setup

Generate test data with stable identifying keys; writers write by unique key or idempotent logic. Use a persistent `JobRepository` and log committed item counts. Configure a 120-second graceful shutdown and bound I/O timeouts so active processing units can finish within the window.

### Test cases

1. **Stop mid-chunk:** Run the Job, send `SIGTERM` while the writer is active, and verify whether the transaction commits or rolls back and check Job/Step status afterward.
2. **Stop mid-run across multiple workers:** Start multiple partitions, terminate one worker Pod while others stay running, and verify unfinished tasks are reassigned per protocol.
3. **Short grace period:** In a test environment, set the grace period shorter than one chunk's duration and observe `SIGKILL` behavior.
4. **Restart:** Resume the execution on the exact `JobInstance` after confirming the old worker stopped; compare target data against expected records.
5. **Hung I/O:** Simulate DB/API latency beyond normal limits; test timeouts and bounded draining.
6. **Evaluate outcomes:** Measure drain duration, exit codes, repository state, and exact once-per-business-rule record counts.

Example acceptance criteria:

| Criterion | Expected result |
|---|---|
| Graceful stop within 120 seconds | Zero in-flight tasks after exit; clear metadata status |
| In-flight committing transaction | No partial data outside designed transaction boundaries |
| `SIGKILL` at arbitrary point | Recovery detects and handles cleanly without relying on shutdown hooks |
| Restart same `JobInstance` | Zero duplicate orders and zero missing records |
| Distributed worker stops | Unfinished partitions reassigned per protocol |
| Kubernetes Job completion | Kubernetes status aligns with actual data-processing outcome |

## 11. Pre-production checklist

1. Confirmed `SIGTERM` reaches JVM PID 1 and shutdown hooks execute under the real launch command.
2. Defined where new work intake halts and where `JobOperator.stop` is dispatched for active executions.
3. Sized grace period from chunk/transaction/I/O timeouts with cleanup headroom; `preStop` does not exhaust the budget.
4. Audited all Steps/Tasklets for responsive stop checkpoints; eliminated unbounded loops or I/O.
5. Configured persistent `JobRepository` and `ExecutionContext`; preserved identifying `JobParameters` across restarts.
6. Verified reader/writer thread safety, idempotency, and distributed worker redelivery/ACKs.
7. Tested graceful stops, `SIGKILL`, and `OOMKilled`, since no environment guarantees callbacks always run.
8. Mapped `BatchStatus` to exit codes and verified how the Kubernetes Job controller retries or reports success/failure.
9. Monitored Pod termination, Batch statuses, checkpoints, and output data in unified observability dashboards.
10. Documented recovery runbooks for `STARTED`/`UNKNOWN` metadata post-crash; never edit states before ruling out live old workers.

Graceful shutdown succeeds only when **output data is verifiable and unfinished work resumes safely**. For containerized Spring Batch, treat `SIGTERM` handling, transaction boundaries, `JobRepository`, retry/restart, and worker lifecycles as one unified operational workflow.
