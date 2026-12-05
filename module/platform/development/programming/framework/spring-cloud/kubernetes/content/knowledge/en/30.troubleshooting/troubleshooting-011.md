# Leader Is Not Elected or Failover Is Too Slow

## Objective and Context

In the **SPRING_CLOUD_KUBERNETES** module, leader election serves cases where multiple replicas run together while only one active replica coordinates a task, such as scanning orders awaiting reconciliation. When no leader appears or failover is slow, inspect the Kubernetes API, Spring configuration, and task behavior together.

After this lesson, you can:

- Identify the exact leader-election mechanism and lock resource in use.
- Distinguish RBAC errors, wrong namespaces, unready Pods, and event-handling bugs.
- Measure the business interruption span during leader failover.
- Choose remedies based on evidence while preventing duplicate task execution.

`DiscoveryClient`, Spring Cloud LoadBalancer, and Configuration Watcher solve different needs. An application that discovers Services, reads configuration, or returns HTTP 200 does not prove leader election works.

## 1. Lock Down the Implementation Before Editing Configuration

The main example in this lesson uses the **classic Fabric8/ConfigMap mechanism**, referencing Spring Cloud Kubernetes **3.3.3**. That is a baseline to understand behavior, not a requirement to upgrade or downgrade your application.

This mechanism uses the `spring-cloud-kubernetes-fabric8-leader` dependency and Spring Integration's `OnGrantedEvent` and `OnRevokedEvent`. The coordination resource is a ConfigMap. See [Leader Election in the 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html).

Spring Cloud Kubernetes 5.1 documentation also describes a native mechanism under `spring.cloud.kubernetes.leader.election.*`. The native mechanism can use a Lease or ConfigMap and emits `StartLeadingEvent`, `StopLeadingEvent`, and `NewLeaderEvent`. Therefore, identify the actual implementation before choosing listeners or manifests. See [Spring Cloud Kubernetes Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html).

| What to identify | Classic Fabric8/ConfigMap in example | Native when supported by your version |
| --- | --- | --- |
| Lock name setting | `leader.config-map-name` | `leader.election.lock-name` |
| Lock namespace | `leader.namespace` | `leader.election.lock-namespace` |
| Resource to observe | ConfigMap and Pod status | Lease or ConfigMap actually selected |
| Timing settings to inspect | `leader.update-period` and watch path | `retry-period`, `renew-deadline`, `lease-duration` |
| Active-role entry/exit events | `OnGrantedEvent` / `OnRevokedEvent` | `StartLeadingEvent` / `StopLeadingEvent` |

Short property names in the table all live under `spring.cloud.kubernetes`. Do not mix the two columns into one combined configuration.

In the project under diagnosis, pull the dependency tree, Spring Cloud BOM version, and auto-configuration report to answer:

1. Which leader library is actually on the runtime classpath?
2. Which Kubernetes client bean is created?
3. Which auto-configuration is activated or excluded?
4. Which property group does that version recognize?

Having only a discovery starter or load-balancer starter is not enough to conclude the app has leader election. In the reference implementation, auto-configuration also depends on the `KubernetesClient` bean and `spring.cloud.kubernetes.leader.enabled`. Candidates default their ID from the hostname; compare that ID against the real Pod if you customize hostnames. See [Fabric8LeaderAutoConfiguration 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderAutoConfiguration.java).

## 2. Classify Symptoms Using Three Layers of Evidence

Suppose Deployment `orders-worker` has three replicas. They contend for role `order-reconciliation` using ConfigMap `orders-worker-leaders` in namespace `orders-lab`.

Diagnosis must connect three layers:

| Layer | Evidence | Question to answer |
| --- | --- | --- |
| Kubernetes | Pod conditions, ServiceAccount, lock resource, API error codes | Are there eligible candidates with operation permissions? |
| Leader election in JVM | Logs for joining, leadership grant/revoke, role, and candidate ID | Did the application recognize the transition? |
| Business | Last unit processed by old leader, first unit by new leader, idempotency keys | Did work resume, and was any work duplicated? |

Symptoms often conflated:

- **No leader:** no replica logs receiving leadership; the lock record also holds no valid holder.
- **Leader exists, yet task does not run:** lock and events show election succeeded, yet the scheduler, executor, or business branch is inactive.
- **Slow failover:** a new leader eventually emerges, but the non-processing gap exceeds the target.
- **Multiple Pods process work:** Pods may be using different lock groups, or the task is not gated by leadership.
- **Leader flaps continuously:** inspect fluctuating readiness, API connection failures, and JVM load before lowering timeouts.

Do not rely solely on `Running` Pod count. Record `Ready`, restart count, and observation timestamps.

## 3. Understand the ConfigMap Example's Election Flow

In the reference implementation, a candidate reads the leader record and checks the corresponding Pod. The candidate must also be Ready before claiming leadership. ConfigMap updates use `resourceVersion` for conflict detection. This ConfigMap approach has no Lease-style TTL mechanism; you cannot change failover timing by adding `lease-duration` to the legacy property group. See [Fabric8LeadershipController 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

~~~mermaid
flowchart TD
    A[Candidate has started] --> B{Can read ConfigMap?}
    B -->|API or RBAC error| C[Diagnose access failure]
    B -->|Readable or absent| D{Leader with Ready Pod exists?}
    D -->|Yes| E[Monitor current leader]
    D -->|No| F{Candidate Pod Ready?}
    F -->|No| G[Wait for readiness]
    F -->|Yes| H[Try writing record with resourceVersion]
    H -->|Succeeded| I[Acquire leadership]
    H -->|Conflict| J[Re-read and keep contending]
~~~

The diagram shows the primary path; when a candidate currently holding the record stops being Ready, the implementation includes a branch that revokes leadership before stabilizing again.

Contending group settings must match: same cluster, namespace, ConfigMap name, role, and key prefix. In this example, the default data key for the role is:

~~~yaml
data:
  leader.id.order-reconciliation: orders-worker-7d6f9c8d5b-q2x4m
~~~

This is an illustrative shape written by the library on success. Do not manually paste this Pod name into the ConfigMap to force a leader. The value must be managed by the election loop.

Different roles create separate data keys in the same ConfigMap. Thus two Pods sharing one ConfigMap with different roles can each become leader of their respective groups. See [LeadershipController 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeadershipController.java).

## 4. Collect Evidence Before Making Changes

The commands below use **PowerShell and kubectl**. Substitute namespace, labels, and Pod names for your environment. Commands in this section are read-only.

### 4.1. Identify Cluster, Candidates, and ServiceAccount

~~~powershell
$ns = "orders-lab"
$appSelector = "app=orders-worker"
$lockName = "orders-worker-leaders"

kubectl config current-context
kubectl get pods -n $ns -l $appSelector -o wide
kubectl get deployment orders-worker -n $ns -o jsonpath='{.spec.template.spec.serviceAccountName}'
~~~

If the template omits `serviceAccountName`, check the Pod because Pods usually fall back to the `default` ServiceAccount. Never use a ServiceAccount from an old manifest as proof for a running Pod.

~~~powershell
$podName = "ACTUAL_POD_NAME"
kubectl get pod $podName -n $ns -o jsonpath='{.spec.serviceAccountName}'
kubectl get pod $podName -n $ns -o jsonpath='{.status.conditions}'
kubectl describe pod $podName -n $ns
~~~

Inspect causes of `Unhealthy`, `BackOff`, failed probes, `OOMKilled` containers, and restarts. If a container restarted, also fetch logs from the prior instance of that exact container:

~~~powershell
kubectl logs $podName -n $ns -c app --previous --timestamps=true
~~~

Replace `app` with the application container name. If no restart occurred yet, `kubectl` may report no previous container; that is not a leader election error.

### 4.2. Read the Lock and Logs from Every Candidate

~~~powershell
kubectl get configmap $lockName -n $ns -o yaml

kubectl logs -n $ns -l $appSelector --all-containers=true --prefix=true --timestamps=true --since=15m --max-log-requests=10 |
    Select-String -Pattern 'leader|leadership|Forbidden|Unauthorized|Conflict|timeout|watch|SSL'
~~~

If replica count exceeds the log stream cap, batch Pods or adjust `--max-log-requests`. Use timestamps and Pod prefixes so events from different replicas are not mixed together.

Compare each replica against this template:

| Pod | Running image | Candidate ID | Lock namespace | Lock name | Role | Ready |
| --- | --- | --- | --- | --- | --- | --- |
| Pod A | Release X | Pod A Name | orders-lab | orders-worker-leaders | order-reconciliation | True |
| Pod B | Release X | Pod B Name | orders-lab | orders-worker-leaders | order-reconciliation | True |

Discrepancies between expected and effective configuration often occur when one replica still runs an older image, a different profile, or an overriding env variable. If runtime config must be checked, query only needed properties through a secured admin channel; never dump entire Secrets or environments into logs.

### 4.3. Map Error Codes to Actual Operations

| Evidence | Interpretation to verify | Action direction |
| --- | --- | --- |
| `401 Unauthorized` | Token absent, invalid, or client configured with wrong credentials | Check Pod authentication mechanism and client config |
| `403 Forbidden` | Credentials recognized, yet missing permissions for that resource/verb/namespace | Fix Role/RoleBinding on the right ServiceAccount |
| `404 NotFound` | Wrong name, wrong namespace, or lock not created yet | Check config and lock-creation policy |
| Occasional `409 Conflict` | Two candidates updated the same resource version | Observe next attempt and election outcome |
| Continuous unstable `409` | Prolonged contention or external actor editing the lock | Check competing workloads and GitOps/controllers |
| Timeout, TLS error, dropped watch | API path, CA/proxy, API load, or client needs inspection | Separate network errors from RBAC errors |

A single conflict response while multiple replicas start up does not prove the system is broken. Conversely, an operator reading the ConfigMap with an admin account does not prove the app's ServiceAccount has matching permissions.

## 5. Baseline Configuration for Fabric8/ConfigMap

### 5.1. Declare the Library and Leader Configuration

The dependency below assumes the project manages versions via a Spring Cloud BOM compatible with its Spring Boot version:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
~~~

Reference configuration for all three replicas:

~~~yaml
spring:
  application:
    name: orders-worker
  cloud:
    kubernetes:
      leader:
        enabled: true
        auto-startup: true
        namespace: orders-lab
        config-map-name: orders-worker-leaders
        role: order-reconciliation
        create-config-map: false
        update-period: 5s
        publish-failed-events: true

logging:
  level:
    org.springframework.cloud.kubernetes.fabric8.leader: DEBUG
    org.springframework.cloud.kubernetes.commons.leader: DEBUG
~~~

`5s` is a lab-oriented value; measure before choosing it for production. `publish-failed-events` helps observe failed attempts emitted by the library; it does not guarantee every client error surfaces as such an event.

In the 3.3.3 properties class, `enabled` and `auto-startup` default to true, `config-map-name` defaults to `leaders`, and `update-period` defaults to 60 seconds. Setting values explicitly avoids confusion between library defaults and deployment configuration. See [LeaderProperties 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderProperties.java).

This configuration pre-creates the lock, hence `create-config-map: false`. If the ConfigMap does not exist yet, create it before expecting leader election. If the app is allowed to self-create it, update the setting and grant matching `create` permission.

Do not assume editing a configuration ConfigMap recreates a running Kubernetes client, watcher, and leader initiator. For properties affecting election lifecycle, use a version-supported update mechanism or controlled redeployment, then verify each replica.

### 5.2. Prepare ConfigMap and RBAC in the Lab Namespace

The manifest below is an example applicable in an existing `orders-lab` namespace. It uses a dedicated ConfigMap for coordination, separate from business configuration ConfigMaps.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-worker
  namespace: orders-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-worker-leaders
  namespace: orders-lab
data: {}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-worker-leader
  namespace: orders-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-worker-leaders"]
    verbs: ["get", "watch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-worker-leader
  namespace: orders-lab
subjects:
  - kind: ServiceAccount
    name: orders-worker
    namespace: orders-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-worker-leader
~~~

In the Deployment's Pod template:

~~~yaml
spec:
  template:
    spec:
      serviceAccountName: orders-worker
      automountServiceAccountToken: true
~~~

This snippet is only the section merged into an existing Deployment. This permission template serves the ConfigMap example; it is not a universal permission set for discovery, Secret reads, or native Leases.

`watch` permission constrained by `resourceNames` requires watch requests to include a matching name field selector. Verify the behavior of the client in use; if the client runs broader watches/lists, permissions must match actual requests. When letting the app self-create locks, do not put `create` inside a rule with `resourceNames` assuming creation is authorized; Kubernetes does not restrict top-level create by name that way. See [RBAC rules for resourceNames](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources).

Creating the empty ConfigMap above is for lab initialization. When GitOps manages this resource, preserve library-updated `data`; do not continuously sync `data: {}` over an active lock.

### 5.3. Check Permissions Using the Exact Identity

The impersonation commands below require the operator account to have impersonate permissions. If impersonation is denied, you cannot yet conclude the ServiceAccount lacks lock permissions.

~~~powershell
$saName = "orders-worker"
$saSubject = "system:serviceaccount:$($ns):$saName"

kubectl auth can-i get "configmaps/$lockName" -n $ns --as=$saSubject
kubectl auth can-i update "configmaps/$lockName" -n $ns --as=$saSubject
kubectl auth can-i watch "configmaps/$lockName" -n $ns --as=$saSubject
kubectl auth can-i get "pods/$podName" -n $ns --as=$saSubject
kubectl auth can-i list pods -n $ns --as=$saSubject
kubectl auth can-i watch pods -n $ns --as=$saSubject
~~~

To test the name-scoped watch path in the lab:

~~~powershell
kubectl get configmaps -n $ns --as=$saSubject --field-selector="metadata.name=$lockName" --watch --request-timeout=15s
~~~

Ending due to `request-timeout` after the observation window does not mean permission was denied. Watch specifically for `Forbidden` errors. If configuration allows self-creating the lock, also check:

~~~powershell
kubectl auth can-i create configmaps -n $ns --as=$saSubject
~~~

In the pre-created lock pattern, `no` for `create` is normal. You also do not need `cluster-admin` or Secret read rights to resolve leader ConfigMap update errors.

## 6. Pod Is Running, Yet No Leader Exists: Check Readiness

### 6.1. Eliminate Deadlock Cycles Between Readiness and Leadership

A design prone to deadlock:

~~~text
readiness is UP only when already leader
        ↓
all follower Pods are NotReady
        ↓
implementation requires candidate Ready before granting leadership
        ↓
no Pod ever becomes leader
~~~

A better design for this workload:

- Readiness indicates the app has initialized and is capable of participating in work.
- Follower replicas can remain Ready while waiting their turn.
- Leader state is tracked separately and used to gate active task execution.
- If an API must only route traffic to the leader, design separate routing rather than tying every candidate's readiness to winning election.

This follows directly from the reference implementation's Ready requirement. Never disable health checks blindly to break a deadlock cycle.

### 6.2. Use Probes for Their Intended Purpose

Example when the application configures Spring Boot Actuator and probe endpoints on port 8080:

~~~yaml
containers:
  - name: app
    startupProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: 8080
      periodSeconds: 5
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
~~~

This is a container fragment; merge in the image and required deployment fields. If management port or path differs, adjust probes accordingly. Check endpoint security so kubelet does not unexpectedly receive `401/403`.

Readiness failures affect whether a Pod is used as a ready endpoint. Liveness failures past threshold can restart the container; startup probes give the app time to initialize before the other probes run. See [Kubernetes probe guide](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

For slow-starting apps, overly aggressive probes can trigger restart loops so no candidate ever stabilizes. For readiness flapping between True and False, inspect dependencies included in the health group as well as CPU/memory starvation.

### 6.3. Check Client Namespace and Pod Identity

In the reference code, lock reads can use `leader.namespace` while Pod checks/watches follow the Kubernetes client's namespace. Changing only the lock namespace does not guarantee Pod operations move to that namespace.

Keep candidates, client namespace, and the lock in the same namespace for this example. When customizing the client or spanning multiple namespaces, inspect individual requests and actual permissions. Never fix errors by granting cluster-wide permissions before knowing which Pods the client inspects.

If candidate ID does not match a readable Pod name, inspect hostname settings and candidate customizations. A valid-looking name in JVM logs is not enough for the API to locate the exact Pod.

## 7. Leader Elected, Yet Work Still Does Not Run

Check two questions independently: did the JVM receive the event, and did the task trigger upon receiving it?

With the classic mechanism, observe `OnGrantedEvent` and `OnRevokedEvent`. Spring Integration provides `Context` with `isLeader()` and `yield()`. See [Leadership Event Handling](https://docs.spring.io/spring-integration/reference/leadership-event-handling.html).

The example below illustrates only JVM-level scheduler gating and logging. The application must enable `@EnableScheduling` on a configuration or application class.

~~~java
package example.orders;

import java.util.concurrent.atomic.AtomicReference;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.Context;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class LeaderOnlyJob {

    private static final Logger log =
            LoggerFactory.getLogger(LeaderOnlyJob.class);
    private static final String ROLE = "order-reconciliation";

    private final AtomicReference<Context> leadership =
            new AtomicReference<>();

    @EventListener
    public void onGranted(OnGrantedEvent event) {
        if (ROLE.equals(event.getRole())) {
            leadership.set(event.getContext());
            log.info("leader_granted role={}", event.getRole());
        }
    }

    @EventListener
    public void onRevoked(OnRevokedEvent event) {
        if (ROLE.equals(event.getRole())) {
            leadership.set(null);
            log.info("leader_revoked role={}", event.getRole());
        }
    }

    @Scheduled(fixedDelayString = "5000")
    public void tick() {
        Context context = leadership.get();
        if (context == null || !context.isLeader()) {
            return;
        }
        log.info("leader_work_tick role={}", ROLE);
        // Invoke a small, idempotent unit of work here.
    }
}
~~~

This snippet assumes events are dispatched in default order and only the corresponding election group exists in the application context. If using a custom async event multicaster or multiple initiators, handle ordering and event-source identification explicitly.

When troubleshooting, verify:

1. Is the listener component scanned and inside the right application context?
2. Does `ROLE` in code match runtime configuration?
3. Are you listening for the right implementation's event types?
4. Is scheduling enabled, is the executor blocked, or is the task throwing exceptions?
5. Does `leader_work_tick` appear on the exact Pod that received leadership?

Never run long tasks, slow API calls, or database waits directly inside the listener. Listeners should update state or hand off to a controlled executor so leadership event handling is not stalled.

If using an Actuator branch with a leader info contributor, inspect `/actuator/info` on **each Pod** via an appropriate management channel. Accessing via a load-balanced Service can return different replicas across requests. Never expose management endpoints publicly just for troubleshooting.

## 8. Slow Failover: Measure the Interruption Span Before Shrinking Timers

### 8.1. Break Time into Milestones

Record at least these timestamps:

| Milestone | Meaning |
| --- | --- |
| `t0` | Old leader completes its last work unit before the fault |
| `t1` | Fault injected or evidence appears that old leader is no longer available |
| `t2` | A candidate receives leadership |
| `t3` | New leader starts its first work unit |

Two metrics serve two different goals:

~~~text
Failover time after fault    = t2 - t1
Processing interruption span = t3 - t0
~~~

If `t2 - t1` is small while `t3 - t2` is large, inspect the scheduler/executor, resource initialization, or business dependencies. Tuning the leader election loop will not eliminate that delay.

Illustrative example: the fault occurs at 10:00:00, the new leader acquires the role at 10:00:03, yet the scheduler does not begin its next cycle until 10:00:08. Task startup delay accounts for five seconds; do not blame the entire eight seconds on the Kubernetes API.

### 8.2. With the Classic ConfigMap Mechanism

`update-period` is a polling interval, not a TTL. The implementation also watches the ConfigMap and Pod readiness; watches can trigger checks sooner than the periodic schedule. See [LeaderRecordWatcher](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderRecordWatcher.java) and [PodReadinessWatcher](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8PodReadinessWatcher.java).

The reference periodic schedule runs its first check after one `update-period`; when lifecycle stops, the initiator closes watchers and revokes leadership. This helps explain part of startup lag or differences between graceful shutdown and abrupt death. See [LeaderInitiator 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderInitiator.java).

When failover is slow, check in sequence:

- Were standby Pods already Ready beforehand, or did they still need to start?
- Did watches close, drop connections, or hit repeated errors?
- Can the client still read/update the API?
- Has the API reflected that the old leader Pod is no longer ready?
- Did the task simply wait until the next scheduler tick?

When an entire node is lost, Kubernetes detecting Pod status can itself dominate the interruption window. Never use a Pod-delete command timestamp as a proxy for every infrastructure failure mode.

After confirming periodic polling is the bottleneck, try reducing `update-period` in the lab. Compare failover time and API request rates before and after. Many replicas with short intervals increase status read load and write contention; never set ultra-short intervals just to achieve one pretty benchmark.

### 8.3. With the Native Lease Mechanism

Use the properties below only after confirming your version and implementation support them. Separate native configuration example:

~~~yaml
spring:
  cloud:
    kubernetes:
      leader:
        election:
          enabled: true
          lock-name: orders-worker-native-lock
          lock-namespace: orders-lab
          wait-for-pod-ready: true
          publish-events: true
          retry-period: 2s
          renew-deadline: 10s
          lease-duration: 15s
~~~

These timing properties appear in the [Spring Cloud Kubernetes properties appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html). This is an example to understand the native configuration group, not a replacement for the ConfigMap config in previous sections.

`retry-period` governs retry cadence, `renew-deadline` is the leader's renewal failure tolerance, and `lease-duration` affects how long contenders wait for an expired record. Do not treat `renew-deadline` as the system's maximum downtime.

Maintain `lease-duration > renew-deadline > retry-period` and verify additional client constraints, including jitter factors if present. Do not compare just three numbers: leave headroom for API latency, GC pauses, CPU throttling, and network blips.

If the runtime actually selects Lease, inspect the corresponding resource:

~~~powershell
$nativeLockName = "orders-worker-native-lock"

kubectl get lease $nativeLockName -n $ns -o yaml
kubectl describe lease $nativeLockName -n $ns
~~~

Observe `holderIdentity`, `renewTime`, `leaseDurationSeconds`, `leaseTransitions`, and candidate logs. Kubernetes uses Leases across multiple coordination mechanisms; a Lease with a name resembling your app does not prove it belongs to the election loop under investigation. See [Leases in Kubernetes](https://kubernetes.io/docs/concepts/architecture/leases/).

RBAC for Leases belongs to API group `coordination.k8s.io`, resource `leases`. ConfigMap permissions do not cover Leases. Grant permissions per real requests; if the client self-creates the Lease, grant matching `create` permission. When choosing ConfigMap as the native lock, verify that exact resource type instead.

The listener template in section 7 does not work for native events. When switching implementations, migrate configuration, permissions, listeners, and rollout strategy together. Never leave two groups using two independent locks executing the same task simultaneously during migration.

## 9. Electing a Leader Does Not Guarantee Duplicate-Free Execution

Checking `isLeader()` only reflects the state known to the JVM at the moment of the check. Leadership can be lost after the check yet before a transaction or HTTP request finishes.

Kubernetes leader-election library docs also distinguish election from fencing guarantees. Never infer that holding a lock record automatically makes all external side effects occur only once. See [client-go fencing notes](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection). This is a design principle to account for in tasks; it does not mean the Spring app in this lesson uses `client-go`.

For order reconciliation, you can design:

- Each processing pass carries a stable idempotency key, such as `orderId + reconciliationPeriod`.
- The database uses unique constraints or conditional updates to claim processing rights.
- External APIs accept idempotency keys when side effects are non-repeatable.
- Long jobs split into small units and re-check status before claiming more work.
- Upon losing leadership, stop accepting new work and cancel in-flight work that can be cancelled safely.
- When fencing is needed, target resources must reject operations carrying an old token; tokens must be designed with reliable ordering.

Never use `metadata.resourceVersion` directly as a globally monotonic token for business fencing. Never invent tokens from per-Pod timestamps and treat them as reliably ordered.

Signals to observe are unique business side effects and attempts rejected as duplicates. Seeing `leader_revoked` once in logs does not prove old tasks have already stopped completely.

## 10. Controlled Practice with Multiple Replicas

Prepare a lab namespace, at least two replicas with sufficient resources, proper probes, and a task that logs or performs safe repeatable effects. Set a failover time target before testing; the target number belongs to your system.

### 10.1. Verify Steady State

1. Check all candidates are Ready and share identical election-group configuration.
2. Read the ConfigMap and note which Pod holds role `order-reconciliation`.
3. Verify only that Pod emits `leader_work_tick` over an observation window.
4. Verify followers remain Ready and do not run leader-only business logic.

In one terminal, watch lock changes:

~~~powershell
kubectl get configmap $lockName -n $ns --watch
~~~

In another terminal, follow individual Pod logs or aggregated logs with timestamps. Compare lock-holder changes against matching events; `resourceVersion` changing alone does not tell you who is processing.

### 10.2. Test Graceful Termination

After identifying the exact leader Pod, only in the lab:

~~~powershell
$leaderPod = "VERIFIED_LEADER_POD_NAME"
kubectl delete pod $leaderPod -n $ns --wait=false
~~~

This command mutates the workload; the Deployment will create a replacement Pod per configuration. Having a grace period does not mean every cleanup finishes in time. Measure `t1`, `t2`, `t3` from actual evidence and verify a standby Pod takes over.

Kubernetes runs a Pod termination flow with a grace period; `preStop` hooks also consume time from that termination budget. If the process fails to exit in time, forced termination can occur. See [Pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination).

### 10.3. Isolate Fault Classes

| Lab experiment | How to induce the scenario | Expected observation |
| --- | --- | --- |
| Missing lock update permission | Use lab Role lacking `update` | 403 error naming exact resource, verb, and identity |
| No Ready candidates | Configure lab probe to fail | No leadership granted; probe cause visible |
| Wrong lock group | Give one replica a different role or lock name | Evidence showing two separate contending groups |
| Watch path failure | Use controlled network fault simulation | Watch/client logs and changed takeover latency |
| Slow task after grant | Increase lab scheduler/executor delay | Early `t2` but late `t3` |
| Leader dies without cleanup | Use lab-supported fault injection | Distinguish from graceful termination |

Never use `kubectl delete --force --grace-period=0` as proof the process on the node stopped. Fast deletion of the API object and actual process termination are two separate things to verify.

Change only one factor at a time, record the output, and restore the lab configuration. Re-run the steady-state test to be sure permissions, probes, and lock names returned to the expected state.

## 11. Runbook for Real Incidents

| Order | Action | Gate to advance |
| --- | --- | --- |
| 1 | Confirm implementation, version, lock group, and business scope | Know whether ConfigMap or Lease is used, and which listeners apply |
| 2 | Check Ready candidate count and restart state | Truly eligible standby candidates exist |
| 3 | Cross-check ServiceAccount, client namespace, and lock namespace | Know exact identity/requests needing permission checks |
| 4 | Pair API error codes with election logs across all Pods | Concrete cause found or access errors ruled out |
| 5 | Check grant/revoke and scheduler activation | Election errors separated from task errors |
| 6 | Measure failover and processing-gap milestones | Know which delay dominates |
| 7 | Fix scoped configuration/permissions and re-test | Stable behavior meeting defined targets |
| 8 | Verify duplicate-prevention, cleanup, and rollouts | No out-of-design processing during leader changes |

If the record still points to an old Pod, keep the evidence and verify whether that old leader can still run business work. Do not start by manually deleting or editing the lock: a still-alive old candidate could keep running while another candidate claims the role.

Similarly, do not enable `DiscoveryClient`, LoadBalancer, or Configuration Watcher to try fixing leader election failures. For each change, state which operation or condition it fixes and which logs prove effectiveness.

## 12. Closure Criteria and Choosing Needed Features

Consider remediation operationally complete when:

- One single contending group is identified for each task needing one leader.
- Followers qualify to take over without a readiness deadlock.
- No unexplained permission, authentication, or API access errors remain.
- Lifecycle events and task start/stop match on every Pod.
- Failover time and processing interruption span meet targets across tested scenarios.
- Business side-effect protections guard against failover and retry overlaps.
- Rollouts do not spawn two independent leader groups executing the same task simultaneously.

Leader election fits active workers or coordinators with standby replicas. If the application only serves independent HTTP traffic, evaluate whether a leader is genuinely needed at all. If the need is a scheduled batch job, consider a Kubernetes CronJob alongside task deduplication and recovery requirements. Only add Spring Cloud Kubernetes components when they solve a concrete deployment requirement.
