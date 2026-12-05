# Releasing Resources and Leadership During Shutdown

## Lesson Objectives

A Pod holding leadership may simultaneously serve HTTP requests, run a background processing loop, and hold open connections to a database and the Kubernetes API. When the Pod is replaced, the process disappearing does not prove that work was handed off cleanly.

Two common bugs are yielding leadership too early while old tasks are still writing data, or closing clients too early so checkpointing and leadership revocation cannot finish.

Within the scope of Spring Cloud Kubernetes, this lesson helps you:

- Design the sequence for stopping work intake, finishing in-flight work, yielding leadership, and closing resources.
- Distinguish HTTP graceful shutdown from stopping leader tasks.
- Choose the right place among context-close events, `SmartLifecycle`, and bean destruction callbacks.
- Understand the limits of leadership revocation on timeout, API loss, or process kill.
- Verify behavior through work trails and coordination state, rather than merely checking that the Pod was deleted.

The phase and ConfigMap details below are verified against **Spring Cloud Kubernetes Fabric8 Leader 3.3.0**, together with Spring Boot 3.5 context closing and graceful shutdown. When using a different implementation, inspect that implementation's lifecycle, events, and release policy.

## 1. Four Distinct Goals When a Leader Stops

| Goal | Example Evidence | What Is Still Unproven |
| --- | --- | --- |
| Stop accepting new work | Admission gate closed, consumer stopped polling new batches | That prior work has completed |
| Finish or hand off prior work | Transactions completed, valid checkpoint saved, no accepted tasks still running | That the leader record has been updated |
| Stop holding coordination authority | Role record revoked or a new leader observed | That stale writes already en route to target systems are rejected |
| Release resources | Executors stopped, clients and files closed by their rightful owner | That every external side effect occurred exactly once |

A sound shutdown procedure needs a contract for all four goals. Do not treat a `shutdown complete` log line as a substitute for evidence about data and work handoff.

The running scenario throughout this lesson is a group of three `batch-report` Pods. Only the leader pulls work units from a shared source. Each unit must write results, save a checkpoint, and confirm completion per the processing contract.

## 2. Kubernetes Gives the Application a Window to Stop

In a normal Pod deletion flow, Kubernetes records the termination request, and the kubelet executes the container stop sequence and sends the configured termination signal. Under standard settings, the process receives `SIGTERM`; if still alive when the allowed time expires, it may receive `SIGKILL`.

This is an opportunity to clean up, not a guarantee that every callback will run. See [Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

Two branches must be distinguished:

```mermaid
flowchart TD
    A[Pod requested to terminate] --> B[Infrastructure updates terminating endpoints]
    A --> C[Kubelet runs preStop if configured]
    C --> D[Send termination signal to process]
    D --> E[Spring closes ApplicationContext]
    E --> F[Block new work, drain, and stop lifecycle]
    F --> G[Destroy beans and close resources]
    G --> H[Process exits]
    A --> I[Termination grace clock starts]
    I --> J[If expired: remaining process may be killed]
```

Routing updates and application shutdown proceed through different components. Do not assume every proxy and every client stops sending requests before the JVM begins closing.

### preStop Shares the Budget with Application Shutdown

`preStop` execution time counts inside the `terminationGracePeriodSeconds` window; the hook must finish before the normal termination signal is sent. If the hook consumes nearly the entire window, Spring is left with very little time to drain.

Hooks must also tolerate repeated invocations. This mechanism and its limits are described in [Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/).

A hook that merely sleeps for a few seconds can give routing infrastructure a buffer. It does not stop consumers, checkpoint work, or guarantee every client has refreshed endpoints.

The Java process must receive the proper signal. If the entrypoint wraps Java in a shell, ensure the shell forwards signals or use `exec` so the Java process becomes the process stopped directly.

## 3. Desired Business-Level Shutdown Order

For the coordinated shutdown branch, the target design is:

```text
1. Mark stopping state, permanently preventing work admission from reopening.
2. Stop accepting new requests or work units across every intake path.
3. Stop triggers that could generate additional work.
4. Complete, checkpoint, or cooperatively cancel already-accepted work.
5. End usage of leadership authority on the application side.
6. Allow the coordination mechanism to attempt revoking or releasing leadership.
7. Close resources that no longer have active users.
8. Exit the process within the remaining budget.
```

This is a target for ordering inside the application. It does not strictly control when another Pod is allowed to take over.

For instance, in the 3.3.0 ConfigMap mechanism, candidates inspect the leader Pod's readiness. If the old Pod becomes NotReady while still draining, another candidate may try to acquire leadership before the old Pod reaches its local revocation step.

Therefore, two requirements must be solved separately:

- **Closing order within one JVM:** never close a client before work needing that client finishes.
- **Write authority across multiple Pods:** target systems must reject stale writes that are no longer valid whenever overlap is possible.

Changing callback order alone cannot solve the full exclusive-write problem.

## 4. Spring Stops Lifecycle Components Before Destroying Beans

In a normal context-closing sequence, Spring executes these major milestones:

```text
ContextClosedEvent
    → LifecycleProcessor stops lifecycle components
    → Destroy singleton beans and invoke destruction callbacks
    → Close remaining context parts
```

You can verify this sequence directly in [AbstractApplicationContext](https://raw.githubusercontent.com/spring-projects/spring-framework/v6.2.0/spring-context/src/main/java/org/springframework/context/support/AbstractApplicationContext.java).

Practical consequence: if the leader component already revokes leadership during the lifecycle phase, starting to drain only inside `@PreDestroy` can be too late.

| Mechanism | Appropriate Role in the Shutdown Flow |
| --- | --- |
| `ContextClosedEvent` | Close work admission early, set stopping flag, signal triggers to stop |
| `SmartLifecycle.stop(Runnable)` | Orchestrate ordered shutdown, wait for tasks to finish per contract |
| Container-managed `@PreDestroy`, `destroyMethod`, `AutoCloseable` | Clean up remaining resources after all consumers have stopped |

Context-closed listeners should be short and idempotent. If blocked by a long network call, subsequent lifecycle steps may not have started yet.

Do not register extra JVM shutdown hooks to guess ordering against Spring's hook. Put orchestration into a lifecycle mechanism with explicit ordering.

## 5. SmartLifecycle and the ConfigMap 3.3.0 Leader Revocation Point

`SmartLifecycle` starts from lower phases to higher phases and stops in reverse order. Explicit dependency relationships can influence order; beans sharing the same phase do not establish a business order you should rely on.

For asynchronous stopping, `stop(Runnable)` must invoke its callback once the corresponding stop step actually finishes. See the [SmartLifecycle contract](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html).

### 5.1. A Phase Layout for the Normal Shutdown Branch

At tag 3.3.0, `LeaderInitiator`:

- Has phase `0`.
- When stopped, cancels its scheduled check, closes its watcher, and calls `leadershipController.revoke()`.

Source: [LeaderInitiator 3.3.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderInitiator.java).

Accordingly, a work-draining component with phase `1000` can be arranged to stop before the leader initiator at phase `0`, provided dependencies and other lifecycles do not alter that assumption.

| Component | Illustrative Stop Ordering Position |
| --- | --- |
| Work admission gate | Closes immediately when context begins closing |
| Web server graceful shutdown | Early stop phase managed by Spring Boot |
| Background task draining component | Phase `1000` in the example |
| ConfigMap 3.3.0 LeaderInitiator | Phase `0` |
| Bean-owned clients and resources | Cleaned up after all users have stopped |

Phase `1000` is only an illustrative choice, not a production default constant. If a client also implements its own lifecycle, check the client's phase and dependencies; never assume every client closes only during bean destruction.

### 5.2. Local Ordering Does Not Hold Followers Back

In this implementation, revocation logic reads the current leader, checks whether it matches this candidate, and updates the ConfigMap with a resource version. Meanwhile, acquisition logic inspects the readiness of the Pod currently holding the role.

Details in [Fabric8LeadershipController 3.3.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

Therefore:

- Do not treat a Spring phase as an extra distributed lock.
- Do not treat lowering readiness as a "wait for me to finish draining" message to the leader election algorithm.
- Do not treat a bean's `stop()` returning as proof that all database writes are blocked.

The design must tolerate the old Pod still finishing a stretch of work while the new Pod has already acquired leadership.

## 6. Closing Work Admission Without Missing Just-Admitted Work

A common race condition:

```text
Thread A checks: still allowed to accept work.
Thread B starts shutdown and sees zero running tasks.
Thread B proceeds to close resources.
Thread A increments the counter and starts processing.
```

A standalone `AtomicBoolean` flag does not synchronize checking eligibility with recording in-flight work. Both operations need the same synchronization boundary or an equivalent mechanism.

The example below manages only **in-JVM admission authority and the in-flight counter**. It is not distributed fencing or a complete worker framework.

```java
package com.example.report;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.stereotype.Component;

@Component
public class WorkGate {

    private boolean leader;
    private boolean closing;
    private int inFlight;

    public synchronized void leadershipChanged(boolean granted) {
        leader = granted && !closing;
    }

    public synchronized Ticket tryEnter() {
        if (closing || !leader) {
            return null;
        }
        inFlight++;
        return new Ticket(this);
    }

    public synchronized void beginShutdown() {
        closing = true;
    }

    public synchronized int inFlight() {
        return inFlight;
    }

    public synchronized boolean awaitEmpty(Duration timeout)
            throws InterruptedException {
        long deadline = System.nanoTime() + timeout.toNanos();

        while (inFlight != 0) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                return false;
            }
            TimeUnit.NANOSECONDS.timedWait(this, remaining);
        }

        return true;
    }

    private synchronized void leave() {
        inFlight--;
        if (inFlight == 0) {
            notifyAll();
        }
    }

    public static final class Ticket implements AutoCloseable {

        private final WorkGate gate;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Ticket(WorkGate gate) {
            this.gate = gate;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                gate.leave();
            }
        }
    }
}
```

A unit of work uses the ticket:

```java
WorkGate.Ticket ticket = gate.tryEnter();
if (ticket == null) {
    return; // Do not accept a new work unit.
}

try (ticket) {
    // Check write authority on the target system if fencing is needed.
    // Perform the business side effect.
    // Write checkpoint and confirm completion per the processing contract.
}
```

The ticket must only be closed once the work unit it represents has actually ended. If a method only launches an asynchronous operation and returns, keep the ticket open until that operation completes.

If you issue a ticket before submitting work to an executor, release the ticket if submission is rejected. If a queued task is canceled such that its `finally` block will never execute, the cancellation path must release that ticket exactly once.

A zero counter is meaningful only if every start, completion, error, and cancellation path is accounted for accurately.

## 7. Wiring Leader Events and Context-Close State

With the example's ConfigMap/Spring Integration mechanism, signals can be wired into `WorkGate` as follows:

```java
package com.example.report;

import org.springframework.context.ApplicationContext;
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.stereotype.Component;

@Component
public class LeadershipSignals {

    private static final String ROLE = "batch-report";

    private final WorkGate gate;
    private final ApplicationContext applicationContext;

    public LeadershipSignals(
            WorkGate gate, ApplicationContext applicationContext) {
        this.gate = gate;
        this.applicationContext = applicationContext;
    }

    @EventListener
    public void granted(OnGrantedEvent event) {
        if (ROLE.equals(event.getRole())) {
            gate.leadershipChanged(true);
        }
    }

    @EventListener
    public void revoked(OnRevokedEvent event) {
        if (ROLE.equals(event.getRole())) {
            gate.leadershipChanged(false);
            // Issue cooperative cancellation if the task contract requires it.
        }
    }

    @EventListener
    public void closing(ContextClosedEvent event) {
        if (event.getApplicationContext() == applicationContext) {
            gate.beginShutdown();
        }
    }
}
```

A key property is that `beginShutdown()` cannot be reopened by a late-arriving `OnGrantedEvent`. The process's stopping state takes precedence over receiving a grant event.

Filter by role so you do not accidentally control another task. Comparing the application context avoids reacting incorrectly to events from a child context when the application has multiple contexts.

Leadership loss can also happen while the Pod is still running normally. The revoke handler must stop accepting work and emit appropriate stop signals without waiting for full application shutdown.

Listeners should only update state and emit signals. Never run the entire long drain directly inside an event listener because the event-publishing thread could be blocked.

### Contract for a Phased Drain Component

Illustrative algorithm for a `SmartLifecycle` managing workers:

```text
getPhase() = 1000

stop(callback):
    Close WorkGate idempotently.
    Stop pollers, consumer admission, and periodic triggers.
    Wait for already-accepted tasks to finish within a dedicated budget.

    If all tasks complete:
        Confirm checkpoints/acks are done per contract.
        Stop dedicated executors and confirm no workers remain.
        Log DRAIN_COMPLETE.
        Invoke the phase completion callback.

    If budget expires:
        Log DRAIN_INCOMPLETE with remaining task IDs.
        Request cooperative cancellation and run checkpoint/recovery policy.
        Never mark unfinished work as successful.
        Proceed to the designed failure branch.
```

This is orchestration pseudocode; workers, checkpoints, and timeout policies must be implemented for the specific application. A branch that "invokes the callback and leaves tasks still running" is not equivalent to a successful drain.

Never schedule the drain-waiting task itself onto the executor that was just shut down or is saturated by workers. Otherwise, the coordinator may never run.

If the budget expires, the framework or Kubernetes may still proceed with subsequent shutdown steps. Withholding the callback does not grant indefinite leadership, and throwing an exception is not a way to freeze the entire context-closing sequence there.

## 8. Keeping the Right Resources Alive Until the Right Moment

The general rule is **stop users first, close resources afterward**.

| Resource | Proper Handling Order | Common Mistake |
| --- | --- | --- |
| Application-created executor | Stop generating work, drain/cancel queue, await workers, shut down executor | Calling shutdown and assuming every thread already stopped |
| Database pool | Finish required transactions/checkpoints, then close pool | Closing the pool before workers write checkpoints |
| Business HTTP client | Wait for or cancel in-flight calls per contract, then close client | Interrupting threads and assuming remote requests were canceled |
| Message consumer/producer | Stop fetching new items, process in-flight, ack/commit/flush in order, then close | Acking before side effects are durably persisted |
| Kubernetes client | Keep alive for components still needing to read/update leadership, then let owner close it | Manually closing a shared client before the revoke step |
| Custom watcher | Stop only registrations and callbacks you own | Accidentally closing a watcher managed by another library |
| Files and custom buffers | Finish writes/flushes, close handles; evaluate durable storage for recovery | Believing a buffer flush equals durable persistence |

### shutdown Does Not Mean Terminated

For `ExecutorService`:

- `shutdown()` stops accepting new tasks while allowing submitted tasks to proceed.
- `awaitTermination(...)` waits up to a timeout for termination to finish.
- `shutdownNow()` attempts to stop actively executing tasks and returns waiting tasks, without guaranteeing every operation halts immediately.

The contract in [Java ExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html) is the basis for distinguishing these steps.

Tasks must respect interruption or cooperative cancellation tokens at safe points. Requests or transactions already received by another system do not necessarily vanish when the caller thread is interrupted.

### Every Resource Needs an Explicit Closing Owner

A bean owning a dedicated client can expose `close()` and be managed by Spring via a destroy method. If a client is injected from auto-configuration and shared, do not close it manually inside a business listener.

Bean destruction callbacks and destroy-method mechanics are described in [Spring Bean Lifecycle Callbacks](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html).

Cleanup should be idempotent: repeated calls must not delete a new owner's data or break a shared client. If closing one resource throws an error, log it and continue closing independent resources in the defined order; do not mask the root cause of a shutdown failure.

## 9. Yielding Leadership Is a Conditional Update, Not Deleting Shared Resources

### For the Example's ConfigMap

The leadership record resides in ConfigMap data keyed by role, such as:

```yaml
data:
  leader.id.batch-report: batch-report-7c9db8c8cf-a1b2c
```

Proper revocation must respect the current holder identity and the library's contention rules. Never run `kubectl delete configmap` in `@PreDestroy` to "release the leader."

One ConfigMap can hold multiple roles. Deleting the whole object can disrupt other groups; an unchecked delete or edit without verifying the owner can also wipe out a record just written by the new Pod.

Similarly, never delete shared configuration ConfigMaps or Secrets when a replica stops. They are deployment inputs, not per-Pod resources to garbage-collect.

### When the Revocation Update Fails

If the Kubernetes API loses connectivity, returns an authorization error, or encounters a version conflict, the Pod cannot declare that leadership was successfully released.

Distinguish clearly:

```text
Application closed work admission
    ≠ all old tasks have finished
    ≠ API confirmed the revocation update
    ≠ followers have observed the new state
```

In the example's ConfigMap polling flow, there is no lease TTL you can simply wait to expire. Candidates rely on Pod status and implementation logic to take over.

### With Lease-Based Implementations

A Lease-based implementation can release the record during coordinated shutdown, or let candidates wait for lease expiration if release does not happen or fails.

Lease expiration does not mean the API server deletes the object itself. Nor should you manually delete a shared Lease to force a follower to take over.

Spring Cloud Kubernetes also has a native mechanism with different events such as `StartLeadingEvent` and `StopLeadingEvent`; do not apply the ConfigMap example's listener verbatim across all versions. See [Leader Election mechanisms](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html).

## 10. Protecting Business Side Effects When Two Leader Generations Overlap

A plausible scenario:

```text
Pod A sent a write command, but the response is delayed.
Pod A loses leadership or starts shutting down.
Pod B acquires leadership and processes the next work unit.
Pod A's stale write arrives at the target system later.
```

An in-memory leader flag in Pod A is not enough for the target system to know whether to accept or reject that command.

### Idempotency and Fencing Solve Different Parts

- **Idempotency keys** let the same work unit be retried without creating duplicate side effects under the defined contract.
- **Checkpoints** tell the new Pod which work already finished and which part needs recovery.
- **Fencing tokens** or equivalent mechanisms let the target system reject writes from an older owner generation.

Conceptual example: a business coordination system issues a monotonically increasing epoch for the role. Every write carries its epoch. The database accepts the write only if the epoch matches the recognized owner at write time.

Checking the epoch and applying the side effect must live inside the same appropriate consistency boundary. "Read the epoch, see it matches, then write afterward" still leaves a race window.

Do not take a Pod name, self-generated timestamp, or `resourceVersion` and assume it acts as a fencing token your database can compare and enforce accurately.

The [Kubernetes client-go](https://raw.githubusercontent.com/kubernetes/client-go/v0.32.0/tools/leaderelection/leaderelection.go) leader election code also notes explicitly that leader election does not provide fencing by itself. This source illustrates the algorithmic limitation; the Fabric8 application in the example does not call the Go library.

### When Draining Exceeds the Budget

If you cannot prove all old side effects have finished, the outcome must be reported as "incomplete" along with the list of tasks needing recovery, rather than "cleanly handed off."

A policy might require:

1. Blocking every new work unit.
2. Cooperatively canceling cancelable work.
3. Completing or rolling back controllable transaction boundaries.
4. Persisting recovery state durably in a still-reachable store.
5. Relying on target-system idempotency and write authority checks when the new Pod takes over.

Safety cannot be guaranteed merely by stretching the JVM wait time indefinitely. Nodes can still lose power, processes can still be killed, and Pod objects can still be force-deleted.

## 11. Configuring the Shutdown Budget

Illustrative Spring Boot configuration:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health
```

Embedded web server graceful shutdown helps stop accepting new requests and wait for existing ones per server behavior. It does not automatically manage all business consumers or executors. See [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

Specifically, `timeout-per-shutdown-phase` is a per-phase duration, not total JVM stop time. Nor does it forcibly interrupt synchronous calls hanging inside callbacks; clients and tasks still need their own timeouts.

Illustrative budget based on measured assumptions:

| Work Item | Illustrative Budget |
| --- | --- |
| preStop if used | 5 seconds |
| In-flight HTTP | 20 seconds |
| Background task drain phase | 20 seconds |
| API call to revoke leadership | 5 seconds |
| Cleanup of remaining resources | 5 seconds |
| Buffer | 10 seconds |
| Conservative sum | 65 seconds |

Some work can run concurrently, but do not rely on concurrency without proving the actual order. With this budget, setting `terminationGracePeriodSeconds: 80` provides headroom above the calculated sum; this is not a universal recommendation for all systems.

```yaml
# Pod template excerpt; not a complete Deployment.
spec:
  terminationGracePeriodSeconds: 80
  containers:
    - name: app
      image: registry.example.com/learning/batch-report:lab
      ports:
        - name: http
          containerPort: 8080
      readinessProbe:
        httpGet:
          path: /actuator/health/readiness
          port: http
        periodSeconds: 2
        timeoutSeconds: 1
        failureThreshold: 3
```

Replace the image with your lab application. The example does not mandate a `preStop`. If you add an exec sleep hook, the image must contain the invoked tool and the sleep time must still be counted in the total budget.

If a hook calls an internal endpoint to begin draining early, that endpoint must be idempotent, access-controlled, and fast at closing admission/emitting signals. Never let it block indefinitely before the JVM receives the stop signal.

## 12. Setting Up a Lab to Observe the Real Order

### Preparation Requirements

Use a test cluster with namespace `lifecycle-lab` and three replicas labeled `app: batch-report`. Include Spring Boot Web, Actuator, and the module:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
```

The dependency uses a compatible BOM to resolve the chosen Spring Cloud Kubernetes baseline.

Leader configuration for the ConfigMap example:

```yaml
spring:
  cloud:
    kubernetes:
      client:
        namespace: ${POD_NAMESPACE}
      leader:
        enabled: true
        role: batch-report
        namespace: ${POD_NAMESPACE}
        config-map-name: report-leaders
        create-config-map: false
        update-period: 5s
```

`POD_NAMESPACE` comes from the Downward API. Pre-create the `report-leaders` ConfigMap in this namespace along with the appropriate ServiceAccount/RoleBinding.

The application needs permission to read and update the coordination ConfigMap, watch coordination data according to how the client operates, and read/watch Pods for readiness checks. `list` may be required depending on actual client requests. Do not grant permission to delete the whole ConfigMap or read Secrets merely to revoke leadership.

The lab needs workers using `WorkGate`, the phased drain component described above, and an observable checkpoint store or ledger. The code snippets in this lesson illustrate individual pieces; they do not form a complete worker project on their own.

### Log Milestones to Add to the Orchestration Path

```text
WORK_ACCEPTED       pod, role, taskId, generation
STOP_BEGIN          pod, reason, inFlight
ADMISSION_CLOSED    pod, inFlight
WORK_FINISHED       pod, taskId, checkpoint
DRAIN_COMPLETE      pod, inFlight=0
DRAIN_INCOMPLETE    pod, remainingTaskIds
LEADERSHIP_REVOKED  pod, role
CLIENTS_CLOSED      pod, resource
```

`generation` in logs only aids trace correlation; it does not become a fencing token unless the target system enforces the corresponding rule.

Log acceptance right at the admission boundary. Logs printed late or collected across threads can appear out of order; use task IDs, counters, and application event ordering to correlate.

### Watch Before Triggering Shutdown

```powershell
kubectl get pods -n lifecycle-lab -l app=batch-report -w
```

```powershell
kubectl logs -n lifecycle-lab -l app=batch-report --prefix=true --timestamps=true --tail=100 --max-log-requests=10 -f
```

```powershell
kubectl get configmap report-leaders -n lifecycle-lab -w -o yaml
```

Start log streaming before deleting the Pod to capture evidence from the terminating process. Once a Pod is deleted, do not assume you can retrieve old logs with a fresh `kubectl logs` command.

Target the exact Pod that is currently leader:

```powershell
$record = kubectl get configmap report-leaders -n lifecycle-lab -o json | ConvertFrom-Json
$leaderPod = $record.data.'leader.id.batch-report'

if ([string]::IsNullOrWhiteSpace($leaderPod)) {
    throw "No leader yet for role batch-report"
}

[DateTimeOffset]::UtcNow.ToString("O")
kubectl delete pod $leaderPod -n lifecycle-lab --wait=false
```

This is a coordinated termination test. The command does not fully represent an OOM kill, node loss, or abrupt process disappearance.

### Outcomes to Cross-Check

On the successful drain branch, look for evidence that:

- The old Pod accepted no new work units after the gate closed.
- Accepted work has a valid completion outcome or recovery state.
- Clients needed for checkpointing were not closed prematurely.
- The role record was not deleted without authorization or in a way that broke another role.
- The new Pod can continue and data contains no duplicate side effects outside the contract.
- Even if the new Pod acquires leadership earlier than expected, target-system write guards still protect data.

Do not insist that the new Pod's leadership-granted log always appear strictly after the old Pod's drain log. With multiple state sources and observation delays, data and write-authority invariants are the decisive criteria.

## 13. Testing Failure Branches

| Lab Scenario | What to Verify |
| --- | --- |
| Stop leader while short work is running | Work drains, checkpoint finishes, no new work accepted |
| Stop leader while queue still has items | Clear queue-handling policy, tickets released properly, no lost work |
| Task exceeds drain budget | `DRAIN_INCOMPLETE` logged, no false completion reported, recovery path runs |
| Cut connectivity to Kubernetes API during stop | Revoke attempt is not treated as succeeded; clients were not closed early beforehand |
| Leader loses authority while JVM stays running | Admission stops immediately; old tasks obey cancellation/fencing |
| Abrupt stop via appropriate fault injection | Checkpoints and idempotency still protect despite no shutdown callbacks |
| Operation from old Pod delayed until after new Pod takes over | Target system rejects or safely handles the stale write per contract |

Never treat force-deleting the Pod object as proof that the container on the node actually died. When a node is isolated, those two states can diverge.

Do not expect `OnRevokedEvent`, `@PreDestroy`, or log flushes to run after `SIGKILL`. Recovery procedures must rely on durably persisted state and coordination signals observable by surviving Pods.

If business API clients retry calls, keep the same idempotency key across retries; a request disconnected during shutdown may already have applied its side effect on the server.

## 14. Diagnosing Common Failures

| Symptom | Investigation Path |
| --- | --- |
| Revocation logged yet workers still writing | Admission, in-flight tracking, task generation, cancellation, and fencing |
| Checkpoint fails because client already closed | Lifecycle ordering, bean dependencies, and client ownership |
| Shutdown exceeds expectations despite 20s per phase | Sum of multiple phases, preStop, synchronous callbacks, and client timeouts |
| Workers still accept work after STOP_BEGIN | Intake path bypassing the gate or listener closing too late |
| Gate never reaches zero in-flight | Forgotten ticket, canceled queued task missing ticket release, or non-timing-out network call |
| Late granted event restarts task execution | Closing state lacks permanent precedence during shutdown |
| Unable to release leadership yet Pod exits anyway | API/RBAC error, insufficient remaining time, or client closed prematurely |
| Followers do not take over as expected | Actual lock mechanism, namespace/role, candidate readiness, and API reachability |
| Duplicate data after rollout | Ack/checkpoint timing, idempotency, and write authority across generations |
| Process only seen killed, missing final logs | Grace period, preStop, entrypoint signals, and log retention before Pod deletion |

Do not fix these bugs by manually deleting shared coordination resources or blindly adding replicas. First identify which boundary is unprotected and which step actually completed.

## 15. Self-Check Questions

1. **Does HTTP graceful shutdown automatically drain all leader tasks?**  
   No. Background tasks, queues, and dedicated clients need their own lifecycle and stop policies.

2. **Why can draining only in `@PreDestroy` be too late?**  
   Because the leader component may have already stopped and attempted to revoke leadership during the lifecycle phase before beans are destroyed.

3. **Does setting the drain phase higher than the leader phase guarantee two Pods never act simultaneously?**  
   No. Phases control ordering within one context; followers and target systems live outside that JVM.

4. **Does calling `shutdownNow()` prove workers and remote requests have stopped?**  
   No. It is a cancellation attempt; verify actual completion and guard external side effects.

5. **Should you delete a shared ConfigMap or Lease to "release the lock"?**  
   No. Use the implementation's conditional release mechanism and preserve data belonging to other owners or roles.

6. **What must a successful shutdown procedure prove?**  
   No new work accepted, existing work handled properly, resources not closed prematurely, leadership handed off per actual mechanics, and data kept consistent under failures.

Designing resource release and leadership handoff requires combining lifecycle ordering with data-processing contracts. When both are clearly observable, replacing a Pod becomes a verifiable handoff.
