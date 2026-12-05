# Events when a leader role is granted and revoked

In the **Leader Election** chapter of the Spring Cloud Kubernetes module, selecting one Pod to hold leadership only solves the coordination part. The application must also decide when to start work, when to stop accepting new work, and what to do with in-flight tasks when leadership is lost.

The running example is a reconciliation application with three replicas: all three serve HTTP, but only the replica holding the `billing-reconciler` role activates the background reconciliation loop. The granted and revoked events are the inputs to that work lifecycle.

After this lesson, you can:

- Distinguish `OnGrantedEvent`, `OnRevokedEvent`, and the state of never having won leadership.
- Write a concise listener that filters the right role and controls a background task.
- Prevent tasks from a previous leadership tenure from continuing just because the Pod was re-elected.
- Design the stop path, observe handovers, and recognize limits regarding duplicate execution.

## 1. Lock down the mechanism before choosing event classes

The Java examples and configuration in this lesson use the **ConfigMap-based Fabric8 mechanism with Spring Integration's leader API**, described in the Spring Cloud Kubernetes 3.3 documentation. With this mechanism, the two relevant classes live in the `org.springframework.integration.leader.event` package. Use compatible Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions managed via your project's BOM. [ConfigMap mechanism documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html).

Current Spring Cloud Kubernetes documentation also describes a native mechanism enabled by `spring.cloud.kubernetes.leader.election.enabled=true`, with events `StartLeadingEvent`, `StopLeadingEvent`, and `NewLeaderEvent`. Therefore, do not assume a listener for `OnGrantedEvent` will handle that mechanism. When switching mechanisms, re-verify dependencies, configuration, lock types, and events; `NewLeaderEvent` also does not mean the current Pod was just granted leadership. [Leader election mechanisms documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html).

This lesson keeps a single consistent mechanism for the hands-on section and does not mix properties from the two mechanisms.

## 2. What do the two events mean?

| Situation at an instance | Event to handle | Application action |
| --- | --- | --- |
| Instance was just granted the watched role | `OnGrantedEvent` | Open a new local processing session |
| Instance holding the role had leadership revoked | `OnRevokedEvent` | Close session, stop taking new work |
| Instance has never won leadership | Do not infer a revoke | Stay in standby state |
| Instance is re-elected after losing leadership | A new grant | Create a new session, do not resume the old task |
| JVM dies abruptly | No listener may run | Another replica takes over per the election mechanism |

`OnGrantedEvent` indicates leadership grant; `OnRevokedEvent` indicates leadership revocation. They extend `AbstractLeaderEvent`, which provides `getRole()` and `getContext()`. Role here is the workload group named by the application, not a Kubernetes RBAC `Role`. [Granted event API](https://docs.spring.io/spring-integration/api/org/springframework/integration/leader/event/OnGrantedEvent.html), [Revoked event API](https://docs.spring.io/spring-integration/api/org/springframework/integration/leader/event/OnRevokedEvent.html), [Base event API](https://docs.spring.io/spring-integration/api/org/springframework/integration/leader/event/AbstractLeaderEvent.html).

`Context` lets you query `isLeader()`, retrieve the role, and request yielding leadership via `yield()`. This is a leadership-state control interface, not a transaction wrapping a database write. [Context API](https://docs.spring.io/spring-integration/api/org/springframework/integration/leader/Context.html).

Two details directly affect design:

1. **Events are processed inside the local Spring `ApplicationContext`.** Do not treat them as durable messages delivered to every Pod with replay or delivery acknowledgments.
2. **Not winning leadership differs from just losing leadership.** A follower that starts up and remains waiting does not need to go through the application's revocation path.

With the chosen ConfigMap mechanism, the controller emits grant/revoke only when the local candidate's authority changes. A follower observing another leader does not receive a grant for itself. [Controller state-transition source code](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeadershipController.java).

## 3. Modeling work lifecycle with local state

The application can use these three states:

```mermaid
stateDiagram-v2
    [*] --> Standby
    Standby --> Leading: Grant for matching role / open new session
    Leading --> Standby: Revoke for matching role / close session
    Leading --> Leading: Duplicate grant / keep existing session
    Standby --> Standby: Revoke while stopped / no-op
    Standby --> Closed: Close ApplicationContext
    Leading --> Closed: Close ApplicationContext / close session
    Closed --> [*]
```

`Standby` means not taking leader-only work. It does not mean the HTTP server is broken. `Closed` means the component is shutting down and will not accept new grants.

Each leadership tenure needs its own in-memory identity:

```text
Pod A: grant → session A1 → revoke → grant → session A2
A task that captured session A1 must stop even though Pod A now holds leadership with session A2.
```

If you only use a `boolean leader` variable, an old task can observe the value flip from `false` back to `true` and continue running. Comparing session identities distinguishes two leadership tenures even inside a single JVM. This identity is shown in the code below; it is not yet a cross-Pod fencing token.

## 4. Preparing configuration for the example

Add the following dependency to a project whose versions are managed by a compatible BOM:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
```

Illustrative configuration:

```yaml
spring:
  application:
    name: billing-service
  cloud:
    kubernetes:
      leader:
        enabled: true
        role: billing-reconciler
        namespace: ${POD_NAMESPACE:demo}
        config-map-name: billing-leader
        create-config-map: false
        update-period: 5s

demo:
  leader:
    delay-ms: 2000
```

Here, the platform pre-creates ConfigMap `billing-leader`; the application does not auto-create the resource on startup. `update-period` belongs to leader checking; `demo.leader.delay-ms` is an application-defined demo interval. Neither value is a guaranteed handover time. [ConfigMap mechanism properties](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderProperties.java).

In namespace `demo`, prepare the following prerequisites before running:

- Three Pods use the same namespace, the same ConfigMap name, and the same `billing-reconciler` role.
- The ServiceAccount has read, watch, and update permissions on the ConfigMap matching the client's operations.
- The client has read/watch permissions on Pods to support this mechanism's readiness checks.
- Pods have distinguishable identities and working readiness probes.

The Fabric8 mechanism in this example checks candidate and leader readiness via the Pod API. Lacking Pod permissions can cause leader election to fail even when the ConfigMap is readable. [Fabric8 controller source code](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

The leader election ConfigMap should be kept separate from business configuration ConfigMaps. Do not place the leader election resource in Configuration Watcher's configuration-refresh path. `DiscoveryClient` and `Spring Cloud LoadBalancer` also do not replace this mechanism: deciding which instance receives a request differs from deciding which instance triggers an exclusive background job.

## 5. Short listeners and a single fixed schedule

By default, `SimpleApplicationEventMulticaster` invokes listeners synchronously on the event-publishing thread. Therefore, an infinite loop, long I/O wait, or blocking on task completion inside a listener can hold up the publisher's thread. Exceptions from a listener can also propagate back to the publisher if no custom error handler is configured. [Spring event-multicasting API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/event/SimpleApplicationEventMulticaster.html).

The illustrative design uses:

- Listeners that only open or close the local session.
- A single `@Scheduled` method registered from application startup.
- Each tick capturing a session and re-checking it before each unit of work.
- Not registering another schedule on every grant.

Enable scheduling in the application class:

```java
package example.billing;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@EnableScheduling
@SpringBootApplication
public class BillingApplication {

    public static void main(String[] args) {
        SpringApplication.run(BillingApplication.class, args);
    }
}
```

The following component only logs simulated activity without calling payment systems or updating real data:

```java
package example.billing;

import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class LeaderDrivenDemo {

    private static final Logger log =
            LoggerFactory.getLogger(LeaderDrivenDemo.class);

    private final String role;
    private final String pod;

    // Read by the scheduler thread and written by listener threads.
    private volatile Session current;

    // These two fields are only accessed inside synchronized methods.
    private long nextGeneration;
    private boolean closed;

    public LeaderDrivenDemo(
            @Value("${spring.cloud.kubernetes.leader.role}") String role,
            @Value("${HOSTNAME:local}") String pod) {
        this.role = role;
        this.pod = pod;
    }

    @EventListener
    public synchronized void onGranted(OnGrantedEvent event) {
        if (closed || !role.equals(event.getRole())) {
            return;
        }
        if (!event.getContext().isLeader()) {
            return;
        }
        if (current != null) {
            // Duplicate grant while current session is still open.
            return;
        }

        Session session = new Session(++nextGeneration);
        current = session;

        log.info("leadership_granted pod={} role={} generation={}",
                pod, role, session.generation());
    }

    @EventListener
    public synchronized void onRevoked(OnRevokedEvent event) {
        if (!role.equals(event.getRole())) {
            return;
        }

        Session previous = current;
        current = null; // Close the work-acceptance gate before logging.

        if (previous != null) {
            log.info("leadership_revoked pod={} role={} generation={}",
                    pod, role, previous.generation());
        }
    }

    @Scheduled(fixedDelayString = "${demo.leader.delay-ms:2000}")
    public void runDemoBatch() {
        Session session = current;
        if (session == null) {
            return;
        }

        for (int item = 1; item <= 3; item++) {
            if (!mayContinue(session)) {
                return;
            }

            // Demonstrate a short, bounded unit of work.
            log.info("demo_unit pod={} role={} generation={} item={}",
                    pod, role, session.generation(), item);
        }
    }

    private boolean mayContinue(Session session) {
        return current == session
                && !Thread.currentThread().isInterrupted();
    }

    @PreDestroy
    public synchronized void close() {
        closed = true;
        current = null;
    }

    private record Session(long generation) {
    }
}
```

The example uses `record` syntax and `jakarta.annotation`, matching Java 17+ and Spring Boot 3 in this illustrative scope. It assumes **one initiator per role in this `ApplicationContext` and synchronous invocation of state-transition listeners**. If the application has multiple event sources for the same role, distinguish the source/initiator as well instead of filtering solely by `getRole()`.

The design choices in the code serve specific purposes:

| Choice | Effect |
| --- | --- |
| `current` starts as `null` | Application starts in standby state |
| `synchronized` on callbacks and `close()` | Serializes session transitions on the component |
| `volatile current` | Publishes session changes to the scheduler thread |
| `current == session` | Task continues only with the exact captured session object |
| `current = null` on revoke | Subsequent checks refuse to continue |
| `closed` | Prevents callbacks from reopening a session after component shutdown |
| Three-unit batch | Demonstrates checkpoints between units of work |

Do not hold the listener's monitor while running a batch or calling external services. If a revocation listener has to wait for a long batch to release the same monitor, updating the stop state will be delayed.

The code also does not pair the two events using `event.getContext() == oldContext`. In the referenced implementation, the controller creates a new `LeaderContext` when firing grant and another new object when firing revoke. Context object identity is not a tenure session ID. [Grant/revoke publishing source code](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeadershipController.java).

## 6. Revocation must close the path for accepting new work

Suppose a real batch performs these steps: fetch invoice list, compute, write results, and send notifications. Upon receiving a revoke, explicitly define behavior for each step rather than just logging "lost leadership."

The application should design the sequence:

1. Close the new-work acceptance gate immediately via local state.
2. Signal cancellation to running work if it supports cancellation.
3. Re-check the session between work units, especially after an I/O wait.
4. Let the executing portion finish or fail within a finite timeout.
5. Release resources tied to the session and record the stop outcome.

`current = null` in the demo implements the first step; `mayContinue(session)` demonstrates cooperative checking. It cannot retract a command already sent to another system.

If using a dedicated executor, you can retain the task's `Future<?>` and call `cancel(true)` upon revoke. However, interrupt is only a cancellation request: I/O libraries or business code may not respond immediately. Always set timeouts on queries, connections, and requests; do not conclude work has stopped merely because a `Future` transitioned to cancelled.

Do not use `Thread.stop()`. Do not wait indefinitely with `future.get()` inside a revocation listener. If waiting for exit is needed, move the wait to a lifecycle-management component and apply a clear deadline.

### Old tasks must not resume upon re-election

Consider this sequence in a single Pod:

```text
T0: receives grant, current = session object 1
T1: batch captures reference to session 1, then waits for data
T2: receives revoke, current = null
T3: receives new grant, current = session object 2
T4: old batch wakes up, compares current == session 1 → false
```

This is why checking the session is more useful than only asking "is this Pod currently the leader?" In the ConfigMap implementation, `Context.isLeader()` reads the leader state held locally by the controller; `yield()` calls the controller's revoke path. It is not a Kubernetes query or an atomic data-write authorization. [LeaderContext source code](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderContext.java).

### Proactive yielding

An application can retain the `Context` from a grant to call `context.yield()` via a controlled administrative path. Before requesting a yield, close the application's path for accepting new work and emit the stop signal. Then observe whether the yield succeeded.

Do not call `yield()` directly inside the grant listener just to "try and give back" when building a real flow. Doing so can cause consecutive grant/revoke loops. Also do not assume yielding picks a specific Pod: the old Pod can still participate and win leadership again.

## 7. Check-then-write still has a race window

A common mistake is treating the following snippet as guaranteeing business exclusivity:

```java
if (isCurrentLeader()) {
    externalSystem.applyChange();
}
```

Right after the check, leadership can change before the write command reaches the target:

```text
Pod A checks leadership → A loses leadership → Pod B acquires leadership
                        → A's stale request still arrives at target system
```

Re-checking right before writing narrows the risk window, but does not make checking and writing a distributed transaction. This follows from the local gate and the command-receiving system being two independent places. Kubernetes' own leader election library also distinguishes electing a leader from fencing guarantees. [Kubernetes client-go design notes](https://raw.githubusercontent.com/kubernetes/client-go/master/tools/leaderelection/leaderelection.go).

For reconciliation tasks, you can combine these protection layers:

| Protection layer | Problem addressed | Prerequisite |
| --- | --- | --- |
| Local session | Batch from an old tenure continues after re-election | Every processing path checks the exact session |
| Business-key idempotency | Same task re-executed during handover or retry | Target write system enforces atomic deduplication rules |
| Claim/checkpoint in data store | Two instances pick the same batch or restart from scratch | Clear claim contention and recovery rules |
| Transaction and outbox | Data written but notification unsent, or vice versa | Transaction in same store with retryable publisher |
| Fencing token | Stale leader sends late commands after new leader is active | Write target checks monotonically ordered tokens and rejects old tokens |

For example, the idempotency key can be `invoiceId + reconciliationPeriod`. Two Pods reprocessing the same period must produce the same business key. Do not use `podName + generation` as the deduplication key for that task, because every handover generates a different key.

The `generation` number in the demo only increments in one JVM's memory, can reset to 1 on restart, and can collide across Pods. It aids log reading and local session distinction; **it is not a fencing token**. If fencing is required, design a consistent sequence-issuing source and validate it at the command-receiving system. Merely attaching a number to logs or headers without target validation does nothing to block stale writes.

Choice of protection depends on business requirements. A cache-warming task may tolerate repeated runs. An operation causing hard-to-reverse external side effects needs deduplication rules where the side effect is executed.

## 8. Shutdown and connection errors are not equivalent to a handled revoke

### Normal shutdown

When the Spring `ApplicationContext` closes, the leader initiator's lifecycle path in the chosen implementation calls revoke. However, application code still needs its own shutdown path; the demo uses `@PreDestroy` to halt work even without relying on the revocation listener. [LeaderInitiator lifecycle source code](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderInitiator.java).

For real deployments, sequence closing the work-acceptance gate, draining tasks, and exiting the process within a bounded time. If the revocation timing allows the new replica to start while the old replica is draining, deduplication rules must still protect the data. `@PreDestroy` is a component shutdown hook, not the entire work-handover protocol.

### JVM crash, killed Pod, or lost node

When the process is no longer running, it cannot handle `OnRevokedEvent`, write shutdown logs, or run `finally`. Therefore, not seeing a revoke log line on a dead Pod is not enough to conclude the leader election algorithm failed.

Unfinished work must have durable state or be safe to re-run. If progress exists only in the leader's RAM, the taking-over replica cannot know for certain whether the last step completed.

### Losing connectivity to the Kubernetes API

Do not assume an API timeout immediately fires `OnRevokedEvent`. That depends on the implementation and error path. With the ConfigMap mechanism in this lesson, revocation also accesses the API; update errors can prevent the revocation path from completing as desired. [Fabric8 controller error-handling path](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

If business requirements demand stopping writes when leadership cannot be verified within a window, design a dedicated policy with verifiable state sources and timestamps. Checking a single boolean in a listener does not satisfy that requirement.

Do not take a timeout value from the native mechanism and assume the ConfigMap mechanism in this lesson will revoke within that exact timeframe.

## 9. Hands-on observation with three replicas

The commands below are for a practice cluster. Assume the sample application has been packaged and deployed as Deployment `billing-service`, labeled `app=billing-service`, in namespace `demo`. Each Pod uses ServiceAccount `billing-leader-sa` and has an appropriate readiness probe.

### Preparing the lock and access permissions

Pre-create this empty ConfigMap with a deployment account:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-leader
  namespace: demo
data: {}
```

Because the config uses `create-config-map: false`, the application does not need permission to create ConfigMaps for this path. A namespace-scoped permission set to start the lab can grant `get, list, watch, update` on ConfigMaps and `get, list, watch` on Pods; then narrow it down based on the requests the actual client sends. Do not grant Secret permissions just because leader election is enabled.

If restricting with `resourceNames`, note that `create` permissions cannot be restricted by resource name that way. Name-restricted `list/watch` also requires matching selectors from the client; do not copy a rule and assume the client will work. [RBAC rules on resourceNames](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

You can check individual permissions using an account authorized to impersonate the ServiceAccount:

```bash
kubectl auth can-i get configmap/billing-leader -n demo --as=system:serviceaccount:demo:billing-leader-sa
kubectl auth can-i update configmap/billing-leader -n demo --as=system:serviceaccount:demo:billing-leader-sa
kubectl auth can-i list configmaps -n demo --as=system:serviceaccount:demo:billing-leader-sa
kubectl auth can-i watch configmaps -n demo --as=system:serviceaccount:demo:billing-leader-sa
kubectl auth can-i get pods -n demo --as=system:serviceaccount:demo:billing-leader-sa
kubectl auth can-i list pods -n demo --as=system:serviceaccount:demo:billing-leader-sa
kubectl auth can-i watch pods -n demo --as=system:serviceaccount:demo:billing-leader-sa
```

A `yes` output from one command only confirms the queried permission. It does not replace observing 403 errors and actual requests when running the application.

### Observing leadership grant

Run three replicas and inspect status:

```bash
kubectl scale deployment/billing-service --replicas=3 -n demo
kubectl get pods -n demo -l app=billing-service -o wide
kubectl logs -n demo -l app=billing-service --all-containers=true --prefix=true --tail=100 -f
```

In steady state, expect one Pod to log `leadership_granted` and continue emitting `demo_unit`; the other two Pods remain ready without running leader-only work units. Read the coordination record in another terminal:

```bash
kubectl get configmap billing-leader -n demo -o yaml
```

Correlate the ConfigMap record, logs with Pod names, and processing timestamps. Do not just count grant lines across the entire history: multiple Pods may have validly been granted leadership sequentially.

### Observing leadership handover

After identifying the leader Pod from logs and the coordination record, delete **the leader Pod in the lab environment** to observe the takeover path. Replace `<leader-pod>` with the identified name:

```bash
kubectl delete pod <leader-pod> -n demo
```

Points to record:

- During a normal stop, the old Pod may log a revoke before terminating.
- The taking-over replica gets its own grant; the Pod name may differ.
- `generation=1` on a new Pod is normal because it is a local counter.
- Handover time includes change detection, API calls, and work start cadence; do not promise an exact 2-second or 5-second handover.
- If testing an abrupt kill path in a separate lab, do not expect the dead Pod to log a revoke.

Additionally test a grant → revoke → grant sequence in the same JVM using state-controlled tests or a lab admin path. Hold an old batch at a wait point and release it after the new grant: the old batch must refuse to continue because the session reference differs. Deleting a Pod alone does not verify this property, because the replacement Pod starts a new JVM.

### Things to verify before using for real work

| Scenario | Result to verify |
| --- | --- |
| Startup before receiving grant | No leader-only work units run |
| Event for a different role | Does not open or close the watched role's session |
| Duplicate grant while holding session | Does not create extra schedules or processing loops |
| Duplicate revoke | No errors, does not reactivate a closed session |
| Revoke while batch waits on I/O | After I/O returns, old batch re-checks before next step |
| Re-elected in the same JVM | Old session is not accepted as the new session |
| Error in a business unit | Error is logged, with timeout/retry per business rules |
| Write succeeds then JVM dies before checkpoint | Re-run does not create duplicate business side effects |
| Closing `ApplicationContext` | Work-acceptance gate closes, process exits within deadline |

These scenarios separate testing the local listener from testing Kubernetes leader election. Publishing a mock Spring event in a unit test only proves how the component reacts; it does not test RBAC, readiness, or ConfigMap contention.

## 10. Observability and handling common errors

Logs should include Pod name, role, and local generation together. For real workloads, add business key and start/finish/cancel status. Avoid putting invoice keys or session IDs in metric labels because cardinality can grow unboundedly.

The application can publish these metrics itself; these are suggested names, not default metrics promised out of the box by the framework:

- Gauge indicating whether the local leader work gate is open or closed.
- Counter of processed grants and revokes.
- Gauge of currently running work units.
- Duration from closing the gate until the old session's work exits.
- Counter of tasks skipped because the session changed.

| Symptom | Where to check |
| --- | --- |
| No Pod receives a grant | Dependency/mechanism enabled, namespace, ConfigMap exists, API permissions, and readiness |
| Grant logged yet no work runs | Scheduling enabled, role matches, bean in component scan, task not failing silently |
| Listener receives nothing after switching mechanisms | Actual event types and `leader` vs `leader.election` config |
| Two Pod groups both think they have a leader | Are they using different namespaces, ConfigMaps, or roles? |
| Work still runs after revoke | Path bypassing session check, I/O has not returned, or task does not support cancellation |
| Handover causes duplicate side effects | Missing idempotency, checkpoints, or protection at write target |
| No revoke seen before Pod vanishes | Distinguish normal shutdown from abrupt process crash |
| Continuous handovers | Flapping readiness, API errors, Pod resources, or yield path called repeatedly |

Do not mark all followers as liveness failed. In the example where all three replicas serve HTTP, followers still perform valid work. Readiness should reflect the application's serving ability by design. If you want only the leader to receive a certain kind of traffic, design and verify that routing path separately.

Also do not mutate leader state from a Configuration Watcher listener merely because business configuration changed. Config updates, discovery, load balancing, and task execution authority are separate lifecycles; when coordination is required, explicitly define the conditions for opening/closing the work gate.

## 11. Self-check

1. Does a Pod that starts up and has never received a grant need to wait for a revoke to stop working?  
   **No.** The initial state must be standby; only a matching grant opens a session.

2. Does retaining the `Context` from a grant distinguish two leadership tenures?  
   **Do not use it as a session ID.** Use a separate local session; `Context` reflects state managed by the implementation.

3. After a revoke, is an already-sent request guaranteed to be cancelled?  
   **No.** Closing the session only blocks steps that still check the gate; external side effects require dedicated rules.

4. Why should `@Async` not be placed arbitrarily on the two state-transition listeners?  
   **Because the example relies on ordered state-transition handling.** If switching to asynchronous, you must design serialization and handle out-of-order/delayed events; adding `synchronized` only ensures mutual exclusion, not emission order.

5. When is Spring Cloud Kubernetes leader election truly needed?  
   **When an application has background work requiring one coordinating instance across a group of replicas.** If you only need discovery, loading ConfigMaps/Secrets, or request load balancing, those features by themselves do not create a need for leader election.

A complete design must describe both the start path and the stop path of work. Grant opens processing rights in the application; revoke closes processing rights in the application. Data correctness also depends on how in-flight work is handled and how the command-receiving system rejects duplicate or late effects.
