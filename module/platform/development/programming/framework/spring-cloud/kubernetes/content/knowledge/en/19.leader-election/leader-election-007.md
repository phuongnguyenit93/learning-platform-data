# Allowing task execution only while holding the role

In the **Leader Election** chapter of **SPRING_CLOUD_KUBERNETES**, electing one Pod as leader is only the first step. The application must also decide when work is allowed to start, when it must stop, and how to handle in-flight tasks when leadership changes.

Suppose a ledger reconciliation service runs three replicas. All three serve HTTP and all have a scheduler, yet only the replica holding the `ledger-reconciler` role runs the reconciliation loop. The other two replicas continue operating normally and wait for an opportunity to take over. This lesson builds an execution-permission gate for that scenario, then points out the gate's limits when interacting with databases or external services.

## 1. Expected outcomes and API scope

After this lesson, you can:

- Translate role grant or revocation events into thread-safe execution state.
- Gate tasks at work-acceptance time and at checkpoints during processing.
- Distinguish one role tenure from a subsequent re-election.
- Configure RBAC permissions, readiness, and observability to verify behavior across multiple Pods.
- Recognize when idempotency or fencing is required to protect business outcomes.

The Java examples use Java 17+ and **Spring Cloud Kubernetes 3.3.x's ConfigMap/Fabric8 mechanism**. This mechanism publishes Spring Integration's `OnGrantedEvent` and `OnRevokedEvent`; the ConfigMap name is configured via `spring.cloud.kubernetes.leader.config-map-name`. This is the version scope of the example, not a requirement that every project select this release line. [Leader Election 3.3 documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html).

Some newer lines have a native mechanism enabled via `spring.cloud.kubernetes.leader.election.enabled`, with events `StartLeadingEvent` and `StopLeadingEvent`. When using that mechanism, replace the event-listening layer with the matching API; do not mix properties and event names from the two mechanisms in the same example. The gate design and business limitations below still apply. [Leader Election documentation for supported mechanisms](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html).

## 2. Three distinct conditions before working

A reconciliation task should start only when three conditions are simultaneously satisfied:

| Condition | Question to answer | Mechanism in this lesson |
| --- | --- | --- |
| Authorized by role | Has this Pod been granted the right role? | Gate receiving leader events |
| No overlapping run inside JVM | Is another invocation already running the same task? | `AtomicBoolean` for the active run |
| Work unit belongs to current tenure | Was the work created before a leadership loss? | Generation number on the permit |

Leader election does not automatically alter how `@Scheduled` behaves. If every replica has the same scheduled method, every replica still enters that method. The execution gate must actively make followers exit before touching business logic.

Similarly, `synchronized` or `AtomicBoolean` only coordinates threads within a single JVM. They do not prevent another Pod from processing the work simultaneously.

Here, **role** is the business role name such as `ledger-reconciler`. It differs from a Kubernetes **Role** resource in RBAC. The business role identifies the contested group; RBAC governs which Kubernetes APIs the ServiceAccount may call.

### Accepting work and continuing work are two separate checks

A single check at the start of a task is insufficient for long-running tasks:

~~~text
t0: Pod A receives leadership, starts processing 10,000 records.
t1: Pod A loses leadership.
t2: Pod B receives leadership and starts processing.
t3: Pod A continues looping because it only checked once at t0.
~~~

Therefore, the gate must be checked before accepting a batch and before each sufficiently small unit of work. Each unit must also have bounded processing time so stopping has controllable latency.

## 3. Configuring the application with only needed features

The project needs Spring Boot, Spring Scheduling, and a leader dependency compatible with the Spring Cloud BOM in use. On the 3.3.x line, the leader module depends on Fabric8 autoconfiguration and Spring Integration core. There is no need to add `DiscoveryClient` or LoadBalancer just for leader election. [Leader module 3.3.3 dependencies](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/pom.xml).

The `pom.xml` snippet below adds dependencies for a project already managing compatible Spring Boot/Spring Cloud versions via parent and BOM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
    </dependency>
</dependencies>
~~~

Web and Actuator serve HTTP and the lab probes. They are not prerequisites for the leader election algorithm to exist.

Place the following configuration in the sample application's `application.yml`:

~~~yaml
spring:
  application:
    name: ledger-reconciler
  cloud:
    kubernetes:
      leader:
        enabled: true
        auto-startup: true
        role: ledger-reconciler
        namespace: ${POD_NAMESPACE:leader-lab}
        config-map-name: ledger-leaders
        create-config-map: false
        update-period: 2s

tasks:
  reconcile:
    delay-ms: 5000

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
~~~

The properties `role`, `namespace`, `create-config-map`, and `update-period` here belong to the `spring.cloud.kubernetes.leader` group of the selected mechanism. The `2s` value is the example's check interval; do not interpret it as a guaranteed handover deadline of two seconds. [LeaderProperties 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderProperties.java).

ConfigMap `ledger-leaders` is pre-created by the deployer. This is a coordination object, distinct from ConfigMaps holding business configuration loaded into the Spring `Environment`. Using leader election does not require reading Secrets, enabling Configuration Watcher, or auto-refreshing configuration.

All replicas participating in the same group must agree on namespace, ConfigMap name, and role. Do not change the role via dynamic configuration while tasks are running; such a change requires an explicit stop, group migration, and restart procedure.

## 4. Execution gate with per-tenure permits

A boolean flag indicates current state but does not identify the origin of work. Consider this sequence:

~~~text
Task X is created in generation 1.
Pod loses leadership: leader = false.
Pod is re-elected: leader = true.
Task X wakes up and sees leader = true.
~~~

With only a boolean, task X can continue under the new tenure. To prevent that, every leadership change must invalidate old permits.

The model below uses a local `generation` counter:

~~~mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Leading: Granted matching role, increment generation
    Leading --> Waiting: Revoked, increment generation
    Leading --> Closed: Application closing
    Waiting --> Closed: Application closing
    Closed --> [*]
~~~

A permit is valid when the gate is open, the Pod is currently considered leader, and the permit's generation number matches the current generation number.

### The LeaderGate class

Place each Java class in its own file within package `example.leader`. Filenames in this lesson guide creating the hands-on application.

~~~java
package example.leader;

import java.util.Optional;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.stereotype.Component;

@Component
public class LeaderGate {

    private static final Logger log = LoggerFactory.getLogger(LeaderGate.class);

    public record Permit(long generation) {
    }

    private final String role;
    private final String podName;

    // All accesses to the fields below hold the same monitor.
    private boolean leader;
    private boolean closed;
    private long generation;

    public LeaderGate(
            @Value("${spring.cloud.kubernetes.leader.role}") String role,
            @Value("${POD_NAME:local}") String podName) {
        this.role = role;
        this.podName = podName;
    }

    @EventListener
    public synchronized void onGranted(OnGrantedEvent event) {
        if (closed || !role.equals(event.getRole())) {
            return;
        }

        generation++;
        leader = true;
        log.info("LEADER_GRANTED pod={} role={} generation={}",
                podName, role, generation);
    }

    @EventListener
    public synchronized void onRevoked(OnRevokedEvent event) {
        if (closed || !role.equals(event.getRole())) {
            return;
        }

        leader = false;
        generation++;
        log.info("LEADER_REVOKED pod={} role={} generation={}",
                podName, role, generation);
    }

    public synchronized Optional<Permit> acquirePermit() {
        if (closed || !leader) {
            return Optional.empty();
        }
        return Optional.of(new Permit(generation));
    }

    public synchronized boolean isValid(Permit permit) {
        return permit != null
                && !closed
                && leader
                && generation == permit.generation();
    }

    @EventListener
    public synchronized void onApplicationClosing(ContextClosedEvent event) {
        if (!closed) {
            closed = true;
            leader = false;
            generation++;
            log.info("LEADER_GATE_CLOSED pod={} role={}", podName, role);
        }
    }
}
~~~

`getRole()` and `getContext()` are APIs of the parent event class in Spring Integration. The gate filters by role so an event for another role does not accidentally grant execution rights. [AbstractLeaderEvent API](https://docs.spring.io/spring-integration/api/org/springframework/integration/leader/event/AbstractLeaderEvent.html).

Key choices in the design:

- **Initially closed:** until a grant event arrives, no permits are issued.
- **Consistent synchronization:** both listeners and task threads access state through the same monitor; never read the fields directly.
- **Revocation invalidates permits:** not only flips the boolean, but also increments the generation.
- **Application closing is terminal:** a grant event arriving after the gate closes will not reopen the gate.
- **Do not hold the monitor during business work:** a long reconciliation operation does not block listeners from updating state.

Keep the gate-updating listeners short and synchronous on the normal event-publishing thread. Do not add `@Async` to these two listeners or move event dispatch to an executor without redesigning ordering guarantees. Delayed or reordered events can corrupt local state.

`generation` is a **per-process tenure identifier**, not authentication info and not a cluster-wide fencing token. When a Pod restarts, the counter restarts. That matches a permit that lives solely in that process's memory.

## 5. Attaching the gate to a scheduled task

Enable scheduling in the application:

~~~java
package example.leader;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@EnableScheduling
@SpringBootApplication
public class LeaderTaskApplication {

    public static void main(String[] args) {
        SpringApplication.run(LeaderTaskApplication.class, args);
    }
}
~~~

The illustrative task below processes ten units per run. `Thread.sleep(200)` only simulates data preparation time; `DEMO_PROCESS` only logs and does not call databases or business APIs.

~~~java
package example.leader;

import java.util.concurrent.atomic.AtomicBoolean;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ReconcileTask {

    private static final Logger log =
            LoggerFactory.getLogger(ReconcileTask.class);

    private final LeaderGate gate;
    private final String podName;
    private final AtomicBoolean running = new AtomicBoolean(false);

    public ReconcileTask(
            LeaderGate gate,
            @Value("${POD_NAME:local}") String podName) {
        this.gate = gate;
        this.podName = podName;
    }

    @Scheduled(fixedDelayString = "${tasks.reconcile.delay-ms:5000}")
    public void tick() {
        LeaderGate.Permit permit = gate.acquirePermit().orElse(null);
        if (permit == null) {
            log.debug("SKIP_NOT_LEADER pod={}", podName);
            return;
        }

        if (!running.compareAndSet(false, true)) {
            log.debug("SKIP_ALREADY_RUNNING pod={}", podName);
            return;
        }

        try {
            for (int item = 0; item < 10; item++) {
                if (!mayContinue(permit)) {
                    log.info("STOP_STALE_WORK pod={} generation={}",
                            podName, permit.generation());
                    return;
                }

                // Simulate data preparation without producing side effects.
                Thread.sleep(200);

                if (!mayContinue(permit)) {
                    log.info("STOP_BEFORE_EFFECT pod={} generation={}",
                            podName, permit.generation());
                    return;
                }

                log.info("DEMO_PROCESS pod={} generation={} item={}",
                        podName, permit.generation(), item);
            }
        }
        catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            log.info("STOP_INTERRUPTED pod={}", podName);
        }
        catch (RuntimeException failure) {
            log.error("BATCH_FAILED pod={}", podName, failure);
        }
        finally {
            running.set(false);
        }
    }

    private boolean mayContinue(LeaderGate.Permit permit) {
        return !Thread.currentThread().isInterrupted()
                && gate.isValid(permit);
    }
}
~~~

`fixedDelay` on a synchronous method keeps a single schedule from overlapping itself. The `running` latch demonstrates an additional in-JVM mutual exclusion guard if the same task object acquires another trigger path later. It still does not replace leader election across Pods.

When leadership is revoked during `sleep`, the next check stops the batch. When a Pod loses leadership and is re-elected very quickly, the old batch still stops because its permit carries the old generation. The next scheduled tick can acquire a new permit and start a new batch.

A window between the final check and the `DEMO_PROCESS` line still exists. A listener can revoke leadership right inside that window. Therefore, this pattern is **cooperative cancellation based on local knowledge**, not an atomic guarantee between leadership and side effects.

### If work is dispatched to an executor or queue

The permit must accompany the work item from the moment it is created:

~~~text
Accept batch -> acquire Permit P -> submit Work(batchId, P) to executor.
Executor takes Work -> check P -> process each part with P.
Revoke/new grant occurs -> old P expires -> old Work stops.
~~~

Do not acquire a new permit mid-batch to make old work valid again. If you want to resume a batch after handover, it must be a new recovery pass with checkpoints and an explicit deduplication policy.

Upon revocation, you can call `Future.cancel(true)` to request an early stop. However, interrupt does not force every I/O library to stop immediately and does not roll back an already-sent HTTP request. The task must check status itself, honor interrupts, and set timeouts on blocking operations.

## 6. RBAC and readiness for the practice environment

The deployment example uses a dedicated namespace `leader-lab`, two replicas, and ServiceAccount `ledger-worker`. Pre-create the coordination ConfigMap, and then do not grant ConfigMap creation permission to the application.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: leader-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: ledger-worker
  namespace: leader-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: ledger-leaders
  namespace: leader-lab
data: {}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: ledger-leader-access
  namespace: leader-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["ledger-leaders"]
    verbs: ["get", "list", "watch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: ledger-leader-access
  namespace: leader-lab
subjects:
  - kind: ServiceAccount
    name: ledger-worker
    namespace: leader-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: ledger-leader-access
~~~

ConfigMap permissions are restricted by name. With `list/watch` permissions scoped by `resourceNames`, the client must send a matching name filter for the request to be accepted. The same technique cannot restrict top-level `create` requests by name; therefore, this lab pre-creates the ConfigMap. [Kubernetes RBAC rules for resourceNames](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources).

In the selected Fabric8 implementation, the ConfigMap watcher is created via `withName(...).watch(...)`; the controller reads and updates the record using resource version. If changing client versions, inspect actual API requests before adjusting read permissions rather than granting cluster-wide permissions. [Fabric8LeaderRecordWatcher 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderRecordWatcher.java), [Fabric8LeadershipController 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

Pod read/watch permissions serve readiness monitoring. This mechanism uses the Pod's Ready status when deciding to grant or replace a leader; therefore, followers need to be able to become Ready before being elected. [Fabric8PodReadinessWatcher 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8PodReadinessWatcher.java).

Do not define readiness as `isLeader == true` for this application. That creates a circular dependency: the Pod waits to become leader before becoming Ready, while the election process waits for the Pod to become Ready. Healthy followers should still become Ready to take over and serve functions that do not require leadership.

Illustrative Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ledger-reconciler
  namespace: leader-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: ledger-reconciler
  template:
    metadata:
      labels:
        app: ledger-reconciler
    spec:
      serviceAccountName: ledger-worker
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: example/ledger-reconciler:leader-lab
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: KUBERNETES_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 5
            periodSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 20
            periodSeconds: 10
~~~

Replace the sample image with an image containing the three Java classes and configuration above. `POD_NAME` is for logging; the example preserves the Pod's default hostname so it does not distort candidate identification. `KUBERNETES_NAMESPACE` configures the namespace for the Fabric8 client, while `POD_NAMESPACE` is used in the leader property. The two values must match in this lab.

No Secret permissions, Deployment update permissions, or ClusterRoleBindings are needed for this task. If the application later needs `DiscoveryClient`, business ConfigMaps, or Secrets, evaluate and add each permission group per enabled feature.

## 7. Verifying behavior across two replicas

The commands below are for the lab application built and deployed with the manifests above. They are verification instructions, not output from a pre-run execution.

### Observing steady state

~~~powershell
kubectl get pods -n leader-lab -l app=ledger-reconciler
kubectl get configmap ledger-leaders -n leader-lab -o yaml
kubectl logs -n leader-lab -l app=ledger-reconciler --prefix=true --tail=100 -f
~~~

Expected once both Pods are Ready and coordination stabilizes:

- One Pod logs `LEADER_GRANTED`, followed by `DEMO_PROCESS` lines.
- The other Pod emits no `DEMO_PROCESS` logs while not granted leadership.
- The ConfigMap holds data for the contested role; inspect this object without manually editing its data to force a leader change.
- If DEBUG is enabled for package `example.leader`, the follower logs `SKIP_NOT_LEADER`.

Each log line must include Pod and generation to distinguish processes and leadership tenures. Equal generation values on two Pods do not mean they share the same tenure.

### Observing leader switch

Take the leader Pod name from the logs, then in the lab namespace delete that exact Pod:

~~~powershell
$leaderPod = 'leader-pod-name-from-logs'
kubectl delete pod $leaderPod -n leader-lab
kubectl get pods -n leader-lab -l app=ledger-reconciler -w
~~~

Keep the log window open in another terminal. Verify the remaining Pod can receive leadership and continue running; the replacement Pod created by the Deployment must not run business logic before receiving a grant.

During an orderly application shutdown, `LEADER_GATE_CLOSED` may appear. When a process dies abruptly, you cannot expect it to log a revoke or execute closing callbacks. Follower takeover depends on the cluster's detection and state-update mechanism, not solely on the `update-period` property.

### Observing stoppage of a still-alive batch

Deleting a Pod primarily tests handover between processes. To clearly see `STOP_STALE_WORK` while the old process is still alive, use a test scenario where the Pod loses its role while the JVM keeps running, or test the gate class with a controlled event sequence.

The sequence to observe is:

~~~text
grant matching role -> acquire P1 -> isValid(P1) = true
revoke matching role -> isValid(P1) = false
re-grant matching role -> acquire P2 -> isValid(P2) = true
check P1 again -> still false
~~~

This scenario verifies something Pod-deletion tests do not prove by themselves: old work is not resurrected when the same Pod is re-elected.

### Inspecting status via Actuator

The leader mechanism of the selected release line provides an `InfoContributor` exposing details at `/actuator/info`. You can port-forward to each Pod and inspect this endpoint. This is observability data; do not use an HTTP GET to Actuator as a locking step before every business operation. [Leader Election Info Contributor](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html#leader-election-info-contributor).

## 8. Handling running tasks when leadership changes

Role revocation is not equivalent to rolling back all work. Stopping points must be defined for each kind of task:

| Kind of work | Appropriate checkpoint | Handling upon losing leadership |
| --- | --- | --- |
| Paginated table scan | Before page query, after preparation, and before write | Stop fetching new pages; save transactionally committed checkpoints |
| Multi-record processing | Before each record or small batch | Skip unstarted items; recover via business key |
| HTTP to external system | Before send, before retry, and when processing response | Enforce timeouts; reconcile outcomes via idempotency key |
| Work queued in executor | When dequeuing and before side effects | Discard items carrying an old permit |
| Long database transaction | Before opening transaction and before critical operations | Break into smaller transactions; validate authority at write time if needed |

Actual stoppage latency consists of:

~~~text
Time to detect leadership loss
+ time to deliver the event to the gate
+ time until the next checkpoint
+ uninterruptible I/O duration.
~~~

You cannot set a small check interval and deduce all tasks will stop immediately. A batch with a query lacking a timeout can still block for a long time.

During normal application shutdown, prioritize closing the work-acceptance gate, stopping dedicated producers or schedulers if any, requesting cancellation of background tasks, and waiting with a bounded timeout. With the synchronous sample in this lesson, closing the gate exits the loop at the next checkpoint; scheduler shutdown is managed by Spring. If creating custom executors, add lifecycle management for those executors.

## 9. Limitation: a local gate does not guarantee only one writer

A difficult case arises when the old leader loses contact with the Kubernetes API but can still reach the database:

~~~text
A holds leadership -> A loses coordination connectivity or pauses.
B is recognized by the cluster as the new leader.
A has not received revoke or wakes up with stale state.
Both A and B can reach the data store to write.
~~~

Kubernetes' leader election library documentation also states that leader election does not provide fencing on its own. This is a design limitation of the coordination model that must be considered when building business logic; it is not claiming the Java app uses the Go library. [Kubernetes client-go leader election](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection).

The gate in this lesson closes only when it receives the signals it is programmed to handle. It **does not automatically detect every Kubernetes API connectivity loss**. Before a grant, unknown state is denied; after a grant, if no revoke signal arrives, local state can become stale.

Even `event.getContext().isLeader()` in the 3.3.3 implementation checks leadership information held locally by the controller. It is not a fresh confirmation from the Kubernetes API that is atomic with the database. [LeaderContext 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderContext.java).

If business rules require halting work acceptance when coordination reliability is insufficient, design an additional coordination-health signal and gate-closing policy, such as from a monitor with an explicit time bound. Do not infer this signal from the Pod still being Running or HTTP health returning 200. That policy still needs to be paired with protection where side effects occur.

### Idempotency: repeating requests without repeating effects

For reconciliation, you can derive a `job_key` from reconciliation date, account, and operation type. When recovering after a leader switch, the job reuses the same key.

Example data constraint:

~~~sql
CREATE TABLE reconciliation_effect (
    job_key VARCHAR(200) PRIMARY KEY,
    result_payload TEXT NOT NULL,
    completed_at TIMESTAMP NOT NULL
);
~~~

Within a single transaction, check or insert the key and update the corresponding business data. If the key is already completed, return the prior result by convention. Do not mark completion in one transaction and produce side effects in another transaction without a recovery mechanism.

For HTTP, send the same idempotency key across all attempts of the same operation if the receiving system supports it. When a timeout leaves the outcome unclear, query or retry with the same key; do not generate a fresh random key on each retry. If the target system lacks deduplication capability, the sender cannot rely on the leader gate alone to make delivery exactly-once.

### Fencing: write target rejects stale tenures

When you must prevent an old leader from writing after a new leader has taken over, the operation target must validate a tenure token issued by an authoritative mechanism. The token must have proper ordering and scope for the protected resource.

Sketch for a database:

~~~text
An authoritative granting mechanism registers the current token for the resource.
Each work item carries the token issued for its tenure.

Inside a single write transaction:
  lock the resource's guard row;
  compare the request's token with the current token;
  mismatch -> reject;
  match -> apply change along with idempotency key;
  commit and release lock.
~~~

Updating the current token must also coordinate through the same guard so there is no race between comparison and write. This is a design sketch, not a complete fencing implementation inside the lesson's Java classes.

Do not use the local `generation` as that token. Do not treat Kubernetes' `metadata.resourceVersion` as a business sequence number for greater/less comparisons. Also do not allow an old worker to request a higher token on every retry; token issuance must be bound to authority actually established by the authoritative mechanism.

Idempotency handles repeating the same operation; fencing handles requests from a stale tenure. The two mechanisms solve different problems and may need to be used together.

## 10. Monitoring and troubleshooting

Separate three groups of signals:

- **Coordination:** grants/revokes, API call errors, broken watches, time without a leader.
- **Execution:** active batches, skips due to follower status, work items stopped due to expired permit.
- **Business:** checkpoints, operations rejected for duplicate keys, and requests rejected for stale tokens.

You can track a leader gauge per Pod and role to observe steady state. Metrics are scraped at different timestamps across Pods, so a gauge sum equal to one is not mathematical proof that concurrent writes never occurred.

| Symptom | Possibilities to check | First place to inspect |
| --- | --- | --- |
| No Pod runs | Not Ready, wrong role, missing ConfigMap, or missing permissions | Readiness, effective config, 403/404 errors |
| Both Pods log long-running processing | Each Pod uses a different coordination group, or task bypasses the gate | Namespace, ConfigMap, role, and all business entry points |
| Grant logged yet old batch continues after revoke | Checked only at start of batch, or task does not carry permit | Checkpoints and work-item generation |
| Re-election causes old work to resume | Used a boolean or issued a new permit for old work | Preserve the batch's original permit |
| Slow handover | Readiness, watch, API load, or non-stopping tasks | Timestamped logs and I/O timeouts |
| Coordination API errors yet business logs continue | Local leader state has not been revoked | Gate-closing policy and write-target protection |
| Every retry creates new effects | Unstable deduplication key or not enforced at target | How `job_key` is built and transaction boundaries |

Before taking this pattern into real business workloads, verify four things: every trigger path goes through the gate; old work retains its original permit; blocking sections have timeouts; and the side-effect target has appropriate deduplication or stale-tenure write protection.

This lab is complete when followers do not accept work before a grant, old permits become invalid after a revoke even if the same Pod is re-elected, and the implementer can explain why that observed result still needs data-layer protection for operations that must not repeat.
