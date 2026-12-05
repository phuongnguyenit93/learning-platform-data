# Handling leader stoppage, connection loss, or renewal failure

In the **Leader Election** chapter of Spring Cloud Kubernetes, the hardest scenarios usually appear after a Pod has already been granted leadership. A Pod can stop mid-batch, lose connectivity to the Kubernetes API while still able to write to the database, or pause long enough for another Pod to take over.

This lesson uses an inventory reconciliation service, `inventory-worker`, with three replicas. Only the leader initiates the reconciliation loop; outcomes must remain correct when leadership changes. The goal is to design the work-stopping path, understand handover conditions, and collect sufficient evidence for incident troubleshooting.

## 1. Identify the implementation before talking about "lock renewal"

Spring Cloud Kubernetes has different leader election mechanisms. You cannot take parameters from one mechanism and apply them by default to the other.

| Item | Legacy Fabric8 ConfigMap | Native leader election in the 5.0 line |
| --- | --- | --- |
| Identification point | `spring.cloud.kubernetes.leader.config-map-name` | `spring.cloud.kubernetes.leader.election.enabled=true` |
| Coordination resource | Entry inside ConfigMap | Lease or ConfigMap per capability and config |
| Application events | `OnGrantedEvent`, `OnRevokedEvent` | `StartLeadingEvent`, `StopLeadingEvent`, `NewLeaderEvent` |
| Parameters to distinguish | `leader.update-period` | `leader.election.lease-duration`, `renew-deadline`, `retry-period` |
| Approach in this lesson | Java and RBAC examples use the 3.3 line | Renewal timing example uses the 5.0 line |

The 5.0-line documentation still describes the native mechanism as a feature requiring care when choosing versions. Use a BOM compatible with Spring Boot and read the documentation for the exact version deployed. [Spring Cloud Kubernetes 5.0 — Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/leader-election.html).

With legacy Fabric8 in version 3.3.3, the controller reads the ConfigMap, checks whether the leader Pod is Ready, and decides whether to retain or replace the record. Updates rely on `resourceVersion` to detect contention. **`update-period` is a status-check interval; it does not create a TTL on the ConfigMap entry.** [Fabric8LeadershipController 3.3.3 source code](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

Therefore, before troubleshooting an incident, record four facts: library version, active client, lock namespace/resource name, and the elected workload group. With the legacy mechanism, the workload group corresponds to `role`. In this example, the role is `inventory-reconcile`.

## 2. Separate leadership rights from the ability to execute work

Three states must be observed independently:

- **Leader election state:** which Pod the library currently considers holder of leadership.
- **Worker state:** whether this process is accepting new work or still has an in-flight batch running.
- **Data state:** whether the database or target system still accepts writes from this process.

A leadership-lost callback only changes state inside the application if the application actually handles it. The callback does not automatically cancel already-sent HTTP requests, committed transactions, or broker-accepted messages.

The model below is the worker-control policy built by the application:

```mermaid
stateDiagram-v2
    [*] --> AwaitingLeadership
    AwaitingLeadership --> AllowedToRun: Valid leadership granted
    AllowedToRun --> StoppingWork: Leadership lost or shutdown started
    AllowedToRun --> StoppingWork: Safety policy blocks local execution
    StoppingWork --> AwaitingLeadership: Batch finished or cancelled
    AwaitingLeadership --> AllowedToRun: Leadership granted in a new session
    StoppingWork --> [*]: Process stops
```

The application starts with execution permission closed. Only a grant event for the matching workload group opens execution permission. After losing leadership once, old work must remain cancelled even if the same Pod is re-elected.

This is why an object representing **each leadership session** is needed instead of just a `boolean leader` variable. If the variable flips `true → false → true` while an old batch is sleeping, the old batch might mistakenly think it is allowed to resume.

## 3. Classifying failures by real-world conditions

| Situation | What to understand | Worker-side handling |
| --- | --- | --- |
| SIGTERM during rollout or normal Pod deletion | Opportunity to close worker and yield leadership | Stop accepting work, cancel or finish batch within deadline, then complete handover |
| JVM crash, OOM kill, SIGKILL | No guarantee callbacks or shutdown hooks run | Another replica takes over per election mechanism; data must support reprocessing |
| Only the leader loses connectivity to Kubernetes API | Old leader may still reach the database | Do not rely on database reachability to conclude leadership remains; need gate-closing policy and write protection |
| All replicas lose connectivity to API | No basis to complete new election via API | Throttle or stop exclusive work per chosen policy, restore control plane |
| API returns `403 Forbidden` | ServiceAccount lacks permissions or wrong RoleBinding | Fix RBAC; continuous retries do not fix authorization errors |
| Slow API, `429` or `5xx` | Could be overload or transient disruption | Monitor timeout/backoff, latency, and election loop |
| Long GC pause or CPU throttling | Callbacks and cancellation threads may also be delayed | Shorten long batches, set timeouts, protect data from stale workers |
| Database errors while API stays healthy | Renewal capability and work execution capability are separate | Stop infinite retries; decide whether to keep or yield leadership based on business error type |

When a replica cannot reach the API, you cannot deduce that the replica is dead. When `kubectl` on an operator's workstation calls the API successfully, that does not prove connectivity from inside the Pod is working.

### Specific case of legacy ConfigMap

If the API is unreachable, do not expect a nonexistent `renew-deadline` to automatically revoke leadership. Read failures can occur before the controller updates local state; revocation operations can also fail when writing the ConfigMap. This is an operational inference from the controller's error-handling path and should be tested on the exact version in use.

A single successful API check after an outage is also not enough to reopen the worker. Re-establish leadership through the election mechanism or a controlled restart flow. Avoid setting `leader=true` on your own as soon as connectivity recovers.

## 4. Understanding the timing intervals of the native mechanism

This section applies only when the application uses the native mechanism with the `leader.election` property group. The example below uses explicitly declared values:

```yaml
spring:
  cloud:
    kubernetes:
      leader:
        election:
          enabled: true
          lock-namespace: leader-lab
          lock-name: inventory-leader
          lease-duration: 15s
          renew-deadline: 10s
          retry-period: 2s
          wait-after-renewal-failure: 3s
          wait-for-pod-ready: true
          publish-events: true
```

`lease-duration` bounds the waiting interval before another candidate may contend for leadership when the record is not renewed. `renew-deadline` bounds how long the leader keeps retrying renewals before stepping down. `retry-period` governs attempt cadence. The wait after a renewal failure reduces the chance that a Pod that just lost leadership immediately contends again. [LeaderElectionProperties 5.0.5](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.5/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/election/LeaderElectionProperties.java).

To reason about configuration, preserve this ordering:

```text
leaseDuration > renewDeadline > retryPeriod
```

This is only a guiding constraint. The client may enforce additional safety margins or jitter factors. Configuration must satisfy the actual client's validation and leave enough headroom for API latency, GC, thread scheduling, and request timeouts.

Idealized example: suppose A renews and B observes the updated record at `12:00:04`:

| Timestamp | Event |
| --- | --- |
| `12:00:04` | A renews successfully, B observes the record change |
| `12:00:05` | A is killed abruptly without releasing the lock |
| Around `12:00:19` | The 15-second wait from the observed point in the example has elapsed |
| Next attempt | B attempts to update the lock; only upon success may it start work |

If A merely loses connectivity, it may step down earlier according to its own renewal deadline. **A stepping down does not mean B has been granted leadership immediately**, especially when A could not write a lock release. B still must satisfy record conditions and succeed in updating it.

These timestamps are for explanation, not an exact failover SLA. Record observation timing, backoff, hung requests, and the client in use all affect the outcome. Algorithmic Lease expiration also does not mean Kubernetes deletes the Lease object automatically. [Kubernetes — Leases](https://kubernetes.io/docs/concepts/architecture/leases/).

When no candidate can reach the API, lowering `lease-duration` does not help elect a new leader. Conversely, setting intervals too short can cause constant leader flapping during brief API slowdowns.

## 5. Preparing the Fabric8 ConfigMap example for the 3.3 line

The following Java code uses Spring Integration's `OnGrantedEvent` and `OnRevokedEvent`. The application needs Spring Boot, scheduling, a `KubernetesClient` provided by the matching Fabric8 configuration, and the leader dependency managed by a BOM:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
```

Sample application's `application.yml`:

```yaml
spring:
  application:
    name: inventory-worker
  cloud:
    kubernetes:
      client:
        namespace: ${POD_NAMESPACE}
      leader:
        enabled: true
        namespace: ${POD_NAMESPACE}
        role: inventory-reconcile
        config-map-name: inventory-leaders
        create-config-map: false
        update-period: 5s
        publish-failed-events: true

jobs:
  poll-delay-ms: 1000
```

These properties belong to the legacy mechanism. The ConfigMap record is pre-created so the application does not need creation permission. `publish-failed-events` aids observing failed acquisition attempts; a candidate that does not win may simply remain a normal follower. [Spring Cloud Kubernetes 3.3 properties](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

All three replicas must use the same namespace, ConfigMap name, and role. Setting different lock names per Pod creates multiple independent elections, resulting in multiple concurrent workers.

In the Pod template, use the actual namespace and worker ServiceAccount:

```yaml
spec:
  serviceAccountName: inventory-worker
  terminationGracePeriodSeconds: 45
  containers:
    - name: app
      image: your-registry/inventory-worker:your-tested-tag
      env:
        - name: POD_NAMESPACE
          valueFrom:
            fieldRef:
              fieldPath: metadata.namespace
```

This is an excerpt of `spec.template.spec` in a Deployment. The example assumes the Pod's default hostname is preserved, matching how the legacy candidate identifies the Pod. The image name must be replaced with the built application image.

### RBAC for the lab environment

Assume namespace `leader-lab` already exists. The following resources are dedicated to the lab:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: inventory-worker
  namespace: leader-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: inventory-leaders
  namespace: leader-lab
data: {}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: inventory-leader-election
  namespace: leader-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["inventory-leaders"]
    verbs: ["get", "watch", "update", "patch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: inventory-leader-election
  namespace: leader-lab
subjects:
  - kind: ServiceAccount
    name: inventory-worker
    namespace: leader-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: inventory-leader-election
```

The ConfigMap watcher in the referenced version watches the resource by name. A watch restricted by `resourceNames` requires requests carrying a matching name field selector; when switching clients, verify watch/list call patterns. Pod read permissions serve Ready checks and watching the leader Pod. [Fabric8LeaderRecordWatcher 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderRecordWatcher.java), [Fabric8PodReadinessWatcher 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8PodReadinessWatcher.java).

If choosing the native Lease-based mechanism and allowing the application to create the Lease, the lock rules section can be replaced with:

```yaml
rules:
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    resourceNames: ["inventory-leader"]
    verbs: ["get", "update"]
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    verbs: ["create"]
```

Keep the Pod read permissions required by the client and wait-for-Ready mode. If the actual implementation uses a ConfigMap as the lock, permissions must apply to the corresponding ConfigMap.

Do not attach `create` to a rule with `resourceNames` assuming the application can only create that exact name: Kubernetes does not restrict top-level create by resource name this way. If you need to avoid granting create in the namespace, pre-provision the lock and verify the client works with the existing resource. [Kubernetes — RBAC and resourceNames](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources).

## 6. Closing local execution permission immediately on leader-loss events

The following class is the control gate for a single role. Each grant creates a new `Permit`; old permits are permanently cancelled.

```java
package example.inventory;

import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

import jakarta.annotation.PreDestroy;
import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.Context;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.stereotype.Component;

@Component
public class InventoryLeaderGate {

    private static final String ROLE = "inventory-reconcile";
    private volatile Permit current;

    @EventListener
    public synchronized void onGranted(OnGrantedEvent event) {
        if (!ROLE.equals(event.getRole())) {
            return;
        }
        blockLocal();
        current = new Permit(event.getContext());
    }

    @EventListener
    public synchronized void onRevoked(OnRevokedEvent event) {
        if (ROLE.equals(event.getRole())) {
            blockLocal();
        }
    }

    public Permit snapshot() {
        return current;
    }

    @PreDestroy
    public synchronized void blockLocal() {
        Permit old = current;
        current = null;
        if (old != null) {
            old.cancelled.set(true);
        }
    }

    public static final class Permit {

        private final Context context;
        private final AtomicBoolean cancelled = new AtomicBoolean();

        private Permit(Context context) {
            this.context = context;
        }

        public void check() {
            if (cancelled.get()
                    || Thread.currentThread().isInterrupted()
                    || !context.isLeader()) {
                throw new CancellationException("Leadership no longer usable");
            }
        }
    }
}
```

Listeners only transition state and return quickly. Do not run an entire batch or wait on network calls inside a listener, because the application must continue processing leader election events.

The example assumes events for the same group are delivered in order; do not add `@Async` or swap the event multicaster without redesigning ordering. `Context.isLeader()` reflects state known locally by the library, not a synchronous verification against the Kubernetes API. How the controller publishes events when leadership changes is shown in [LeadershipController 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeadershipController.java).

`blockLocal()` can also be invoked by shutdown coordination or an application safety policy. It only halts execution rights in the current process; it does not release the lock on the cluster. After calling it due to loss of ability to verify leadership, the application needs a leadership re-establishment procedure; do not reopen the permit on your own based on a single successful ping.

For the native mechanism, build an adapter for `StartLeadingEvent` and `StopLeadingEvent` of the exact version. Do not copy the legacy listener verbatim and expect it to receive the two new events.

## 7. Breaking work into small units to create stopping points

Enable scheduling with `@EnableScheduling` in application configuration. The worker snapshots a permit once per run, then re-checks before each unit of work:

```java
package example.inventory;

import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class InventoryPoller {

    private static final Logger log =
            LoggerFactory.getLogger(InventoryPoller.class);

    private final InventoryLeaderGate gate;
    private final InventoryProcessor processor;
    private final AtomicBoolean running = new AtomicBoolean();

    public InventoryPoller(
            InventoryLeaderGate gate, InventoryProcessor processor) {
        this.gate = gate;
        this.processor = processor;
    }

    @Scheduled(fixedDelayString = "${jobs.poll-delay-ms:1000}")
    public void poll() {
        InventoryLeaderGate.Permit permit = gate.snapshot();
        if (permit == null || !running.compareAndSet(false, true)) {
            return;
        }

        try {
            for (int i = 0; i < 10; i++) {
                permit.check();
                if (!processor.processOneIdempotently(permit::check)) {
                    break;
                }
            }
        }
        catch (CancellationException cancelled) {
            log.info("Stopped current reconciliation after leadership change");
        }
        finally {
            running.set(false);
        }
    }
}
```

`InventoryProcessor` is a business interface requiring an implementing bean:

```java
package example.inventory;

public interface InventoryProcessor {

    // false: no more work units; true: processed one unit.
    // Call assertStillLeader at stoppable points inside the processing unit.
    boolean processOneIdempotently(Runnable assertStillLeader);
}
```

The limit of ten units per pass is only an illustrative choice. Batch size should be based on measured completion time and stoppage time.

`running` prevents two concurrent passes **within the same process**. It does not coordinate three replicas. The permit helps an old batch recognize it was cancelled; the permit does not atomically guard the gap between the last `check()` and the database write.

When an HTTP request hangs, checking at the top of the loop cannot interrupt that request immediately. You need connection timeouts, read timeouts, business deadlines, and cancellable I/O libraries. For tasks submitted to an executor, track `Future` instances, request cancellation upon leadership loss, and verify tasks have actually terminated; `cancel(true)` only issues an interrupt request.

## 8. Protecting outcomes when the old leader is still alive

Suppose A loses API connectivity, B is granted leadership, and starts a new batch. A later recovers from a GC pause and resumes its old code path. Both can still send requests to the target system.

Leader election coordinates receiving authority, but does not enforce write authorization at the database. Kubernetes client-go's leader election documentation also states the limitation of not guaranteeing fencing. This is an architectural limit to account for when designing distributed work. [Kubernetes client-go — leader election](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection#pkg-overview).

There are two complementary measures addressing two different problems:

| Measure | Question solved | Prerequisite |
| --- | --- | --- |
| Business-key idempotency | Does re-assigning the same task create extra results? | Data store or target API accepts the same key and handles repeats safely |
| Fencing at write target | Can a worker from an old tenure still write? | Target system checks generation/ownership atomically with the write |

### Idempotency example with PostgreSQL

The key must describe the work to be done, such as `warehouse-7:stock-snapshot:2026-11-24T12:00Z`. Do not use Pod name or a random per-retry UUID, because then every run becomes a different task.

```sql
CREATE TABLE reconciliation_execution (
    business_key text PRIMARY KEY,
    completed_at timestamptz NOT NULL DEFAULT now()
);

BEGIN;

INSERT INTO reconciliation_execution (business_key)
VALUES ('warehouse-7:stock-snapshot:2026-11-24T12:00Z')
ON CONFLICT DO NOTHING
RETURNING business_key;

-- Application inspects RETURNING result:
-- 0 rows: work was already recorded; do not perform business changes.
-- 1 row: perform data changes and write outbox within this transaction.

COMMIT;
```

The comment lines show what the application must implement. Commit the `reconciliation_execution` row only together with the corresponding business changes. If an error occurs after insert before finishing, roll back the entire transaction so another replica can still reprocess it.

If calling an external API, a database transaction cannot retract a request that already succeeded on that system. You need an idempotency key supported by the target API, or an outbox paired with a deduplicating consumer. Do not mark completion first and hope the subsequent request always succeeds.

### Fencing requires a true ownership protocol

A generation token is meaningful only when issued reliably and validated by the target system atomically with the write. For example, once the write target has accepted generation `42`, requests carrying generation `41` must be rejected. Clearly define when a new generation is recognized and the scope of protected resources.

An in-RAM counter inside each Pod does not satisfy this requirement. Also do not take ConfigMap `resourceVersion` or `leaseTransitions` and assume it serves as a business fencing token.

With a database, you can design a claim/version table for the job, updating and checking ownership via transactions or appropriate row locks. If the problem strictly requires blocking all writes from an old owner, let the data store's locking/ownership mechanism participate in the design instead of merely adding an `isLeader()` check in Java.

## 9. Structuring shutdown so the worker stops before handover

Desired sequence for a controlled shutdown:

1. Close the gate for accepting new work.
2. Request cancellation of running batches and cancel work-generating timers.
3. Wait for batches to finish or roll back within a set budget.
4. Complete yielding leadership and stop the leader election component.
5. Close executors, connections, and the process.

With the legacy mechanism in 3.3.3, `LeaderInitiator` implements `SmartLifecycle`, has phase `0`, and calls revoke on stop. The worker-coordination component can use a higher phase so it stops earlier; it must wait for workers to stop within a deadline before completing its stop callback. [LeaderInitiator 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderInitiator.java).

`@PreDestroy` on the gate is only a final safeguard. It is insufficient to guarantee worker draining order before leader election's `SmartLifecycle` stops. Connect the gate, scheduler, and executors to the same shutdown flow.

Kubernetes allocates a grace period when stopping a Pod; after the deadline it may kill remaining processes. `preStop` time also counts toward the termination flow, so a hook that merely runs `sleep` reduces the effective time left for the application. [Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#termination-of-pods).

Illustrative design budget, not default timings:

| Phase | Planned budget |
| --- | --- |
| Stop accepting work and issue cancellation | 1 second |
| Finish/roll back batch and I/O | Up to 12 seconds |
| Complete coordination and close resources | 7 seconds |
| Headroom for load and coordination latency | 10 seconds |

With `terminationGracePeriodSeconds: 45` in the Pod template snippet, the planned 30-second total leaves headroom. Measure actual timings and configure timeouts per Spring Boot shutdown phase.

If a batch cannot stop on time, rely on the designed data protection. Do not assume the leader-lost callback made in-flight I/O operations vanish immediately.

## 10. Monitoring Pod health without breaking leader election

A healthy follower must still remain ready to become leader. Do not define general readiness using `isLeader=true`.

With the legacy mechanism checking Ready status, that definition can create a deadlock loop: the Pod is not leader so it is NotReady, and the controller sees NotReady so it refuses to grant leadership. The native mechanism with wait-for-Pod-Ready mode must likewise avoid this circular relationship.

Separate the signals:

- **Liveness:** JVM and internal processing loops are alive without unrecoverable deadlock.
- **Readiness:** Pod is able to serve normal roles and participate in designed operations.
- **Leadership:** which workload group the Pod currently holds authority for.
- **Worker progress:** when the last batch succeeded, how much backlog remains, and whether I/O is hung.

If only the leader may serve a specific API, design a routing/endpoint mechanism appropriate for that API. Do not make all followers fail Ready just to filter a leader endpoint.

`DiscoveryClient` and `Spring Cloud LoadBalancer` solve discovery/target selection; they do not replace batch execution authority. Configuration Watcher handles configuration changes; Watcher operating properly does not prove the leader still holds leadership.

A ConfigMap used as a lock should be separated from ConfigMaps containing application configuration. Do not feed leader election record updates into configuration sources that trigger application refreshes or restarts.

## 11. Collecting evidence and classifying failures

The commands below use PowerShell and only read state. Assume the Deployment carries label `app=inventory-worker`:

```powershell
$labNamespace = 'leader-lab'

kubectl -n $labNamespace get pods -l app=inventory-worker -o wide
kubectl -n $labNamespace get configmap inventory-leaders -o yaml
kubectl -n $labNamespace logs -l app=inventory-worker --all-containers=true --prefix=true --since=10m --max-log-requests=6
kubectl -n $labNamespace get events --sort-by=.metadata.creationTimestamp
```

For native using Lease, replace the ConfigMap read command with:

```powershell
kubectl -n $labNamespace get lease inventory-leader -o yaml
kubectl -n $labNamespace describe lease inventory-leader
```

Correlate the holder, renewal timestamp, and each Pod's local events. The API record and the "leadership granted" log may reflect two different timestamps, so place them on the same timeline.

Verify legacy ServiceAccount permissions:

```powershell
kubectl auth can-i get configmaps/inventory-leaders -n leader-lab --as=system:serviceaccount:leader-lab:inventory-worker
kubectl auth can-i update configmaps/inventory-leaders -n leader-lab --as=system:serviceaccount:leader-lab:inventory-worker
kubectl auth can-i get pods -n leader-lab --as=system:serviceaccount:leader-lab:inventory-worker
```

The account running `--as` must be authorized to impersonate. This output tests authorization, not DNS, TCP, TLS, or Pod connectivity. Denied watches also require checking the watch request's verb and field selector.

| Evidence | Investigation direction |
| --- | --- |
| `401` | Token, client authentication, or credential configuration |
| `403` | ServiceAccount, namespace, Role, RoleBinding, resource, and verbs |
| `404` | Wrong name/namespace or lock has not been provisioned |
| Occasional `409` during lock contention | May be normal update conflict; check whether another replica received leadership |
| `429`, `5xx`, or prolonged timeouts | API latency, throttling, control plane, connectivity from Pod |
| Leadership-lost log yet new batches still appear | Gate does not cover all work-creation paths, or listener handles wrong role |
| Leader exists yet no progress | Worker thread died, hung I/O, database error, or gate closed without re-establishment |
| Two Pods log processing the same business key | Check lock group and idempotency/fencing mechanism |

For implementations with periodic check timers, monitor whether the check loop keeps running after exceptions. A single error log followed by silence is not proof of recovery.

The following metrics are **application-defined metrics**, not built-in names guaranteed by Spring Cloud Kubernetes:

```text
inventory_leader_active{pod,role}                 0 or 1
inventory_worker_inflight{pod,role}              number of running tasks
inventory_worker_last_success_timestamp_seconds timestamp of last successful batch
inventory_leader_transition_total{pod,role}      count of local leadership transitions
inventory_work_rejected_total{reason}           count of blocked/deduplicated runs
```

Track leader loss alongside backlog and last success timestamp to detect stalled processing. A leader gauge sum equal to `1` is only an observational signal; scrape data can be stale or missing, so do not use it as a business lock.

## 12. Hands-on handover and recovery exercises

Practice in a dedicated lab namespace, with three replicas, test data, and logs containing `pod`, `role`, `businessKey`, and a worker session ID. This session ID is for correlation; it does not become a fencing token by itself.

### Step 1: Establish a baseline

Confirm three Pods are Ready, participating in the right group, and only one Pod initiates reconciliation. Record the current leader, lock record, batch progress, and outcome count per business key.

### Step 2: Stop the leader gracefully

Find the leader Pod name via logs and lock record, then replace the illustrative string in the command:

```powershell
$leaderPod = 'inventory-worker-replace-with-observed-leader'
kubectl -n leader-lab delete pod $leaderPod --wait=false
```

Measure time from when the old worker begins closing until the new worker's first successful batch. Verify how the old batch completed, rolled back, or was cancelled; do not just check that the Deployment created enough replacement Pods.

Normal Pod deletion tests a shutdown that has a chance to run. It does not represent a JVM crash.

### Step 3: Test each type of coordination loss

| Lab scenario | How to create the condition | Evidence required |
| --- | --- | --- |
| Abrupt crash | Use a fault-injection tool to stop the JVM without shutdown | No callback needed on dead Pod; another replica takes over; unfinished work is safely reprocessed |
| Single Pod loses API connectivity | Use proxy/fault injection on that Pod's Kubernetes client path, keep database path | Old worker produces no further erroneous results; record when gate closes and when new leader starts |
| All Pods lose API connectivity | Block the API path for all candidates in the lab | Do not self-declare a new election success; exclusive work follows safety policy |
| RBAC error | Temporarily revoke the test ServiceAccount's exact permission then restore | Clear `403`; do not "fix" by lowering timeouts |
| Pause exceeding deadline | Use a tool to pause the JVM in the test environment | When the process resumes, the old session's batch does not keep writing without authority |
| Leader loses leadership mid-batch | Induce handover while I/O or a transaction is still running | Old permit is cancelled; data mechanism handles the contention window |

When injecting network faults, know precisely which path is blocked. A NetworkPolicy blocking all egress can block API, DNS, and database simultaneously, preventing the test from demonstrating the risk of an old leader still writing data.

If testing a crash via system operations, verify the process actually died. Force-deleting a Pod from the API does not prove the process on a disconnected node has stopped.

### Step 4: Restore connectivity and verify the old leader

This part is easy to miss. After network, RBAC, or JVM recovers, verify:

- The old session's batch does not resurrect because a boolean flipped back to `true`.
- The Pod only accepts new work after current leadership has been re-established.
- Retries preserve the same business key and do not inflate completed result counts unexpectedly.
- Fencing rejections, duplicates, and timeouts have traceable evidence.
- Both the election loop and the worker loop continue making progress.

A leaderless gap during recovery can be the right choice to preserve correctness. The goal is not always having some Pod claim leadership, but being able to explain and verify why any given write was permitted to occur.

## 13. Lab completion criteria

An implementation passes when it can demonstrate the following:

1. Properly identified whether legacy ConfigMap or native is used, along with actual lock resource and election group.
2. Execution permission is closed by default; grants and losses are handled for the exact group.
3. Batches have stopping points, I/O has timeouts, and shutdown has a measurable budget.
4. Crashes, partitions, and RBAC errors do not cause the application to open execution permission by guesswork.
5. Idempotency or ownership protocols at the write target protect necessary side effects.
6. A recovered old leader cannot resume work from a cancelled session.
7. Healthy followers remain ready to participate, and metrics reflect both authority and progress.

Add leader election only when the application genuinely has work requiring a single coordinator. For simple periodic jobs or work already using an appropriate claim/consumer-group mechanism, evaluate Kubernetes CronJobs, queues, or database-level coordination. Choosing Spring Cloud Kubernetes features should start from execution and recovery requirements of the workload.
