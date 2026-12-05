# Time to detect leader loss and elect a new leader

## Lesson objectives

A Spring application running three Pods may allow only one Pod to execute a report-scanning loop. When that Pod fails, the remaining two Pods must take over. The operational question to answer is: **from the moment the leader's work is disrupted until another Pod resumes the work, how long must the system wait?**

Within Spring Cloud Kubernetes, the answer depends on the leader election mechanism, health signals, Kubernetes API reachability, and how the application starts or stops tasks. You cannot take a single timing parameter and treat it as the recovery time for the entire business workflow.

After this lesson, you can:

- Distinguish failure detection time, leader acquisition time, and work resumption time.
- Estimate latency of the ConfigMap mechanism based on readiness, watches, and periodic checks.
- Properly interpret lease duration, renew deadline, and retry period when using the Lease mechanism.
- Design leader-switch measurements, identify factors that degrade results, and choose parameters for operational targets.

## 1. Identify the mechanism before calculating timings

Spring Cloud Kubernetes has different leader election implementations. This lesson uses **Spring Cloud Kubernetes 3.3.0's ConfigMap-based Fabric8 Leader** as the concrete baseline for the hands-on example. This is a baseline for explaining behavior, not a recommendation to pick this version for new projects. Dependencies must be managed by a Spring Cloud BOM compatible with the project's Spring Boot version.

This mechanism publishes Spring Integration's `OnGrantedEvent` and `OnRevokedEvent`. Add the right leader module when an application needs a leader-coordinated task; you do not need to enable `DiscoveryClient` or Spring Cloud LoadBalancer just for leader election. See [Leader Election documentation for the 3.3 line](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html).

| Item to verify | ConfigMap mechanism used in hands-on section | Native mechanism described in 5.1 docs |
| --- | --- | --- |
| Identifying property group | `spring.cloud.kubernetes.leader.*` | `spring.cloud.kubernetes.leader.election.*` |
| Coordination data | ConfigMap containing leader ID per role | Coordination record in Lease or ConfigMap |
| Intervals to understand | `update-period` and watch processing path | `retry-period`, `renew-deadline`, `lease-duration` |
| Application events | `OnGrantedEvent`, `OnRevokedEvent` | `StartLeadingEvent`, `StopLeadingEvent`, `NewLeaderEvent` |

The 5.1 documentation describes the native mechanism enabled by `spring.cloud.kubernetes.leader.election.enabled=true` and notes it as a transitional mechanism. Check the actual version and auto-configuration before applying. Do not mix the two property groups or register listeners from one mechanism for the other. Refer to [native mechanism description](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html).

**A ConfigMap containing a leader name does not automatically have an expiration deadline like a lease.** Sharing the ConfigMap resource type also does not mean two implementations share the same algorithm.

## 2. Four milestones to measure

Suppose `report-worker-a` is currently leader, while `report-worker-b` and `report-worker-c` are standby candidates.

| Milestone | Meaning | How to observe |
| --- | --- | --- |
| `t0` | Failure begins affecting the leader's work | Fault injection timestamp or last business trace |
| `t_visible` | Signal used by the election mechanism reflects the failure | Pod NotReady, record released, or lease expiration condition met |
| `t_granted` | A candidate wins leadership | Leadership-granted event log on the new Pod |
| `t_work` | New leader begins meaningful work | Log of starting loop, taking batch, or executing first business step |

From these:

```text
T_signal   = t_visible - t0
T_election = t_granted - t_visible
T_start    = t_work - t_granted

T_resume   = t_work - t0
           = T_signal + T_election + T_start
```

This is a decomposition for budgeting and observation. Internal steps can overlap; do not double-count timeouts already included in another milestone.

If the target is "the next report completes within 30 seconds," you must also measure `t_done` and business processing duration. `T_resume` ends when work resumes; it does not prove data has finished processing.

Having Ready standby leaders reduces dependence on creating new Pods. With only one replica, recovery time also depends on scheduling, image pulling, JVM startup, Spring initialization, and readiness.

## 3. ConfigMap: when do candidates consider the old leader no longer suitable?

In the Fabric8 3.3.0 implementation, the check loop reads the ConfigMap, gets the Pod currently holding the role, and checks that Pod's readiness. If the leader is still Ready, candidates keep the existing result. If the leader is no longer suitable and the candidate itself is Ready, the candidate can try updating the record with the read resource version. Concurrent updates cannot all win on the same resource version.

The key point is that the signal here is tied to **Pod readiness**, not a business heartbeat with a TTL. Specific logic resides in [Fabric8LeadershipController of tag v3.3.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

Therefore, the following three situations have different meanings:

- Pod transitions to NotReady: candidates may have grounds to take over.
- Report-processing thread hangs while the readiness endpoint still returns success: the mechanism may continue accepting the old leader.
- Kubernetes API is unreachable: candidates lack the ability to read and update the coordination resource; adding replicas does not resolve this bottleneck.

Do not describe every case where a leader "stops working" as a "dead Pod." A running process, a Ready Pod, and a progressing task are three states that must be observed separately.

### 3.1. Periodic checks are not the only path

`LeaderInitiator` at this version baseline schedules status checks every `update-period`. The default in `LeaderProperties` is **60 seconds**; this is a check interval, not a guaranteed leader-switch deadline.

Sources confirming these two details are [LeaderInitiator v3.3.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderInitiator.java) and [LeaderProperties v3.3.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderProperties.java).

In addition to the periodic schedule:

- ConfigMap watch can trigger an update when the leader record changes. See [Fabric8LeaderRecordWatcher v3.3.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderRecordWatcher.java).
- Pod readiness watch can trigger an update when readiness status changes. See [Fabric8PodReadinessWatcher v3.3.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8PodReadinessWatcher.java).

With `update-period=5s`, a leader switch faster than 5 seconds can certainly occur via watch. Conversely, a 5-second interval will not help detect a business failure that does not alter health signals.

### 3.2. Estimating the latency path

Once the failure is reflected in Pod status, an approximate model can be used:

```text
T_resume ≈ T_pod_signal
         + T_observe
         + T_read_and_compete
         + T_start_work

If watch is active:
    T_observe consists mainly of event delivery and callback execution.

If waiting for the check schedule:
    wait time until the next check usually falls in [0, P),
    where P = update-period.
```

The `[0, P)` range holds only when the schedule runs steadily, the check loop is not blocked, and there are no abnormal delays. It does not yet include API call execution time, contention, task startup, or waiting for connection recovery.

Watch and periodic checks are two paths that can detect the same change. When both operate normally, do not sum the full times of both into a single leader switch. When one path fails, the outcome depends on the other path and the implementation's recovery behavior.

## 4. Readiness, liveness, and node failures contribute differently to time

Readiness determines whether a Pod is ready to serve. Liveness helps kubelet decide when to restart a container. Startup probes protect the startup phase before the remaining probes begin operating. They are not the same counter. Refer to [Kubernetes probe types](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Example readiness configuration:

```yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 2
  timeoutSeconds: 1
  failureThreshold: 3
```

Suppose the Pod is operating stably, the endpoint begins failing continuously, and each failed check returns nearly instantaneously. With a 2-second period and threshold of 3, a simple timing model yields roughly **4 to 6 seconds** from when the fault appears until three failures accumulate:

```text
Wait until first failed check: from near 0 to near 2 seconds
Span from first failure to third failure: roughly 4 seconds
```

This is an illustrative calculation under assumptions, not a hard bound guaranteed by Kubernetes. If checks hit timeouts, kubelet is busy, startup has not finished, or status propagation to the API is slow, results will differ.

| Incident | What can increase duration? | What must be checked |
| --- | --- | --- |
| HTTP readiness fails continuously | Probe period, failureThreshold, timeout, and status update | When Pod actually loses Ready |
| Container terminates | Container status, kubelet reporting cadence, restart process | Distinguish container events from Pod status |
| Node loses connectivity | Node monitoring mechanism and Pod condition updates | Do not rely solely on HTTP probe formula |
| Report scan loop hangs | Readiness may still succeed | Business task progress indicators and safe stop policy |
| JVM or CPU stalls | Probes, callbacks, and tasks may all lag | GC, throttling, scheduler delay |

Do not tie readiness to the condition "this Pod must currently be leader." In the ConfigMap example, candidates need to be Ready to win leadership; if followers are always NotReady because they are not leader yet, the group can fall into a wait loop with no eligible candidates.

Readiness also does not automatically stop a running thread. If the application yields leadership when no longer Ready, business logic must still have a way to stop accepting new work and finish in-flight work per policy.

## 5. A recovery budget calculation example

Suppose the group already has three Ready Pods. A fault causes the leader's readiness to fail fast and continuously. Pick illustrative assumptions:

| Component | Value used for calculation |
| --- | --- |
| Failure reflected via readiness | 4–6 seconds |
| Watch delivery and starting processing | 0.2 seconds |
| Reading state, acquiring lock, and receiving event | 0.4 seconds |
| Preparing and starting work | 0.6 seconds |
| Fallback check interval | 5 seconds |

If watch arrives in time:

```text
T_resume ≈ (4 to 6) + 0.2 + 0.4 + 0.6
         ≈ 5.2 to 7.2 seconds
```

If the same situation has to wait for the periodic check schedule, drop the watch component and replace it with a wait in `[0, 5)`:

```text
T_resume ≈ (4 to 6) + (0 to nearly 5) + 0.4 + 0.6
         ≈ from 5 to nearly 12 seconds
```

The numbers are hypothetical data for learning how to calculate. Do not use the 5–12 second range as an SLO for a real system.

If you reduce `update-period` from 5 seconds to 1 second, you only reduce the periodic-check waiting part. The 4–6 seconds from the readiness signal still remain. When the watch path is working well, that change may barely improve takeover time.

To hit a sub-3-second target in this example, review the entire budget and signal quality rather than tweaking just one leader property.

## 6. When using Lease: three intervals with distinct roles

This section is a comparison for implementations using the lease mechanism; do not apply these properties to the ConfigMap 3.3.0 example.

In the `spring.cloud.kubernetes.leader.election` property group, Spring Cloud Kubernetes 5.1 documentation lists these defaults:

| Property | Default | Role in the model |
| --- | --- | --- |
| `retry-period` | `2s` | Cadence for attempting to acquire or renew leadership |
| `renew-deadline` | `10s` | Budget the leader spends trying to renew before stepping down |
| `lease-duration` | `15s` | Duration candidates look at an unrenewed record before being able to take over |

Names and defaults appear in the [Spring Cloud Kubernetes properties appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html). Maintain timing relationships matching the active client's validation; typical configurations have `retry-period < renew-deadline < lease-duration`, with margin for retries and latency.

### 6.1. Do not mechanically add renew deadline and lease duration

Suppose the record was just renewed successfully at second 0, the leader dies at second 1 without releasing leadership, and a candidate observed that record. In an idealized model with a 15-second lease and 2-second retry period:

```text
Second 0:     renewal succeeds
Second 1:     leader dies
Near second 15: record unchanged long enough for candidate to consider takeover
Afterward:    wait for retry attempt, write succeeds, then start task
```

The wait until leadership acquisition may be roughly **14 to 16 seconds from the failure**, excluding API time, jitter, contention, and work startup. It is not "wait 10 seconds and then wait another 15 seconds."

`renew-deadline` primarily governs when a still-alive leader concludes it can no longer renew. The leader stepping down and a follower being allowed to take leadership are two separate conditions. If the record was not released successfully, followers still have to wait out the expiration condition.

The observation timestamp also matters: a client may measure how long a record has remained unchanged using its local clock rather than blindly trusting another machine's timestamp. [client-go v0.32.0 source](https://raw.githubusercontent.com/kubernetes/client-go/v0.32.0/tools/leaderelection/leaderelection.go) clearly illustrates this approach. This is an algorithmic reference, not a claim that the Fabric8 application calls the Go library.

### 6.2. Expiration does not mean the resource is deleted

A Lease is not an API-server timer that deletes the object right at expiration. Candidates read the record and evaluate the algorithm's timing conditions. Therefore:

- The object still existing does not mean the leader is still alive.
- An old `renewTime` is one piece of evidence to place in context, not the entire conclusion.
- Waiting a full lease duration still will not win leadership if the API server remains unreachable.
- A successful graceful release can let a candidate acquire leadership earlier than waiting for expiration.

For Spring Cloud Kubernetes' native mechanism, use the right listeners and verify release behavior of the exact client and deployed version. Do not assume shutting down the application always releases leadership when network or API is failing.

## 7. Preparing a hands-on example with ConfigMap

The hands-on section below provides configuration snippets to put into a lab application; they are not executed automatically. Use a test cluster and the `leader-lab` namespace. Pods and the ConfigMap in the example share the same namespace.

### 7.1. Dependencies and application configuration

In a project that already has Spring Boot Web, Actuator, and a Spring Cloud BOM managing the Spring Cloud Kubernetes 3.3.0 baseline, add:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
```

Application configuration used for measurements:

```yaml
spring:
  application:
    name: report-worker
  cloud:
    kubernetes:
      client:
        namespace: ${POD_NAMESPACE}
      leader:
        enabled: true
        auto-startup: true
        namespace: ${POD_NAMESPACE}
        role: report-loop
        config-map-name: report-leaders
        create-config-map: false
        update-period: 5s
        publish-failed-events: true

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info

logging:
  level:
    org.springframework.cloud.kubernetes.commons.leader: DEBUG
    org.springframework.cloud.kubernetes.fabric8.leader: DEBUG
```

`POD_NAMESPACE` is injected via the Downward API on the Pod. `role` and ConfigMap name must match across replicas participating in the same election. Use a dedicated ConfigMap for coordination data for easier observation and to avoid mixing with business configuration.

These properties are loaded at application startup. During experiments, change `update-period`, redeploy, and wait for the system to stabilize before measuring the next run. Do not assume changing a config ConfigMap or invoking Configuration Watcher will reschedule the running leader checker automatically.

### 7.2. RBAC and coordination resources

The example below pre-creates the ConfigMap, so the application does not need `create` permission on ConfigMaps. Watch/list permissions are scoped to the lab namespace. `get/update` permissions are separated to restrict to the exact coordination record name.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: leader-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: leader-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: report-leaders
  namespace: leader-lab
data: {}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-leader-access
  namespace: leader-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-leaders"]
    verbs: ["get", "update"]
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-leader-access
  namespace: leader-lab
subjects:
  - kind: ServiceAccount
    name: report-worker
    namespace: leader-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: report-leader-access
```

ConfigMap list/watch permissions here allow reading ConfigMaps in the lab namespace, so do not treat this as a least-privilege set for every environment. If you want to narrow watch by name, inspect the client's actual request and matching field selector condition. Kubernetes does not allow restricting `create` permissions with `resourceNames` the way it does for `get/update`; see [RBAC and restricting by resource name](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

In the Deployment's Pod template section, set `serviceAccountName: report-worker`, use an image containing the lab config and code, and declare:

```yaml
# Excerpt of the container section of the Pod template; not a full Deployment manifest.
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 2
  timeoutSeconds: 1
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 1
  failureThreshold: 3
```

Run three replicas and use the Pod label `app: report-worker` for subsequent observation commands. If there is a startup probe or long startup time, record it in the experiment conditions.

### 7.3. Event logging and first execution

A minimal observation bean:

```java
import java.time.Instant;
import java.util.concurrent.atomic.AtomicBoolean;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;

@Configuration
@EnableScheduling
public class LeaderTimeline {

    private static final Logger log =
            LoggerFactory.getLogger(LeaderTimeline.class);

    private static final String ROLE = "report-loop";
    private final AtomicBoolean leader = new AtomicBoolean();

    @Value("${POD_NAME:local}")
    private String pod;

    @EventListener
    public void onGranted(OnGrantedEvent event) {
        if (ROLE.equals(event.getRole())) {
            leader.set(true);
            log.info("LEADER_GRANTED pod={} role={} at={}",
                    pod, ROLE, Instant.now());
        }
    }

    @EventListener
    public void onRevoked(OnRevokedEvent event) {
        if (ROLE.equals(event.getRole())) {
            leader.set(false);
            log.info("LEADER_REVOKED pod={} role={} at={}",
                    pod, ROLE, Instant.now());
        }
    }

    @Scheduled(fixedDelay = 1000)
    public void observeWork() {
        if (leader.get()) {
            log.info("LEADER_TICK pod={} role={} at={}",
                    pod, ROLE, Instant.now());
        }
    }
}
```

This is **observation** code, not a business-protection mechanism. The first `LEADER_TICK` after `LEADER_GRANTED` indicates the new Pod's scheduler started running under the leader flag. The example's one-second cadence also contributes to measured latency.

The `AtomicBoolean` flag does not cancel an in-flight operation and does not prevent the race window between checking the flag and writing data. If replacing logs with real tasks, design cancellation handling, checkpoints, and write protection at the target system.

Event callbacks must be short. Do not run a long report-processing loop directly inside `onGranted`; offload work to a managed executor to avoid holding up event-dispatch threads and slowing down coordination.

## 8. Measuring a leader switch

### Step 1: Confirm the group is stable

Run the following commands in PowerShell after deploying the lab:

```powershell
kubectl get pods -n leader-lab -l app=report-worker -o wide
kubectl get configmap report-leaders -n leader-lab -o yaml
kubectl auth can-i get configmaps/report-leaders -n leader-lab --as=system:serviceaccount:leader-lab:report-worker
kubectl auth can-i update configmaps/report-leaders -n leader-lab --as=system:serviceaccount:leader-lab:report-worker
kubectl auth can-i watch pods -n leader-lab --as=system:serviceaccount:leader-lab:report-worker
```

Verify all three Pods are Ready, the record has a leader for role `report-loop`, and only one Pod is emitting `LEADER_TICK` during steady state. The account running `--as` commands must have impersonation permission; otherwise, ask an administrator to verify or observe the application's API responses.

### Step 2: Watch logs and status in separate windows

```powershell
kubectl logs -n leader-lab -l app=report-worker --all-containers=true --prefix=true --timestamps=true --tail=100 --max-log-requests=10 -f
```

```powershell
kubectl get pods -n leader-lab -l app=report-worker -w
```

```powershell
kubectl get configmap report-leaders -n leader-lab -w -o yaml
```

Selector-based logs follow the Pods selected when the command starts; when the Deployment creates a replacement Pod, you may need to reopen the log stream to include the new Pod in observation. Keep logs from existing followers so you do not miss the taking-over candidate.

### Step 3: Test the coordinated termination branch

Fetch the leader name from the ConfigMap; do not pick a Pod randomly:

```powershell
$record = kubectl get configmap report-leaders -n leader-lab -o json | ConvertFrom-Json
$leaderPod = $record.data.'leader.id.report-loop'

if ([string]::IsNullOrWhiteSpace($leaderPod)) {
    throw "No leader record found yet for role report-loop"
}

[DateTimeOffset]::UtcNow.ToString("O")
kubectl delete pod $leaderPod -n leader-lab --wait=false
```

A normal Pod deletion command creates a coordinated termination test. It can give Spring time to shut down and yield leadership; it does not fully represent OOM kills, host crashes, or abrupt process disappearance.

The timestamp printed right before the command is the tester's action mark. If you need an exact `t0` for a business fault, collect traces at the fault injection point or when the process stopped. Do not equate the timestamp of sending the delete request with the timestamp when the task actually stopped.

### Step 4: Record the milestones

Example of a simulated measurement log:

```text
09:00:00.000  stopping action begins
09:00:00.700  old leader observed NotReady
09:00:01.050  Pod B logs LEADER_GRANTED
09:00:01.800  Pod B logs first LEADER_TICK

T_signal   = 0.700 seconds
T_election = 0.350 seconds
T_start    = 0.750 seconds
T_resume   = 1.800 seconds
```

If `t_visible` cannot be captured, report `t0 → t_granted` and `t_granted → t_work` directly; do not invent numbers to fill gaps. Synchronize clocks across nodes and the control machine before subtracting timestamps from multiple sources. For durations within the same process, measure with a monotonic clock.

## 9. Separating failure types so results are meaningful

A single successful Pod deletion test is not enough to conclude the system recovers well across all incidents.

| Lab scenario | What to measure | What must not be inferred |
| --- | --- | --- |
| Normal Pod termination | Stop duration, leadership release, and takeover | Do not treat as a hard crash |
| Abrupt process kill via appropriate fault-injection tool | When process disappears, readiness change, new leadership | Do not assume a revoke callback runs on a dead process |
| Fail readiness while keeping JVM running | Probe latency and yielding behavior | Do not treat readiness as a kill command for all tasks |
| Stall task progress while readiness stays healthy | Business health visibility gap | Do not conclude a small `update-period` will fix it |
| Block API access for a single Pod | Behavior when one candidate is isolated | Do not conclude the isolated Pod stopped writing to external systems |
| Disrupt API for all candidates | Duration unable to coordinate and subsequent recovery time | Do not promise failover bounds while API is down |

Do not use force-delete on a Pod object to prove the process on a node has died. When a node is isolated, losing the object in the API and the container actually stopping are two different things.

For each configuration, repeat multiple runs after the group has stabilized and record:

- Library version, replica count, lock type, and parameter set.
- Failure type, how the fault was injected, and where timestamps were captured.
- `T_resume`, time for the new leader to start and complete work.
- Unexpected leader switches, API errors, and duplicate processing occurrences.

Compute median and percentiles such as p95 from enough samples per scenario. With few samples, keep raw data and the maximum observed value. Do not blend very fast graceful runs with hard crash runs to mask the latency of each failure type.

## 10. Tuning timings without causing constant leader switches

### Reducing check intervals has a cost

Suppose there are `N` candidates and check interval `P` seconds; the baseline periodic check rate is roughly:

```text
checks per second ≈ N / P
```

This is a logical check count, not the exact HTTP request count. Each check may read multiple resources; watches, reconnects, and contention generate additional requests.

With three candidates:

- `P=60s`: about 0.05 checks/second.
- `P=5s`: about 0.6 checks/second.
- `P=1s`: about 3 checks/second.

If there are hundreds of workload groups, total load differs drastically from a single lab group. Observe API latency and throttling responses before lowering intervals across the board.

### Choosing thresholds from targets and data

A practical process:

1. Set a target for **work resuming or completing**, under a specific failure condition.
2. Measure whether the largest time component comes from readiness, coordination, or task startup.
3. Tune that component while keeping headroom for normal load, GC, and network latency.
4. Re-measure latency alongside unexpected leader-switch count.
5. Keep the change only when both recovery time and stability meet targets.

For example, a 20-second work-resumption target might be tentatively budgeted as 6 seconds for failure signal, 5 seconds for coordination, 3 seconds for preparation, and 6 seconds buffer. This is a budget design, not a product default.

With Lease, increasing duration tolerates longer renewal interruptions but can lengthen takeover paths after a crash. Decreasing it too aggressively can cause leader switches on brief latency spikes. Availability must be weighed against the risk of interrupted and repeated work.

## 11. A new leader appearing does not mean the old leader stopped all side effects

A successful update to the coordination resource cannot cancel a database write command already sent by the old Pod. The old JVM can also resume after a pause or still reach the database while disconnected from the Kubernetes API.

Therefore, measuring leader election time must go hand-in-hand with protecting business side effects:

- Stop accepting new work when knowing leadership is lost.
- Have running tasks check cancellation conditions at safe checkpoints.
- Use idempotency keys or unique constraints for each unit of work.
- Use checkpoints so the new leader knows what has already completed.
- When strict write exclusivity is required, design a fencing token or equivalent mechanism checked by the target system.

A fencing token must be issued and compared under a monotonically increasing rule meaningful to the target system. Pod names, self-generated timestamps, and ConfigMap `resourceVersion` do not automatically form a valid fencing token for a database.

The client-go codebase documentation also states the limitation that leader election does not provide fencing on its own. The operational lesson is never to use a `LEADER_GRANTED` log as proof that all side effects from the old leader have been blocked.

If a process is killed or a node loses power, you cannot wait for it to emit `OnRevokedEvent`. Takeover capability must be observed on surviving candidates; data correctness must be protected on the processing path.

## 12. Diagnosing when leader-switch times miss expectations

| Symptom | Where to check first |
| --- | --- |
| No leader from the start | Namespace, role, ConfigMap name, whether ConfigMap exists when auto-create is off, candidate readiness, and RBAC |
| API returns 403 | Actual Pod ServiceAccount, RoleBinding, and permissions on the right resource type |
| `409` when multiple candidates try together | Inspect resource version contention; a single conflict can be normal, check whether progress follows |
| New leader appears faster than `update-period` | Look for watch events or a yield; do not jump to concluding configuration was ignored |
| Old leader still Ready yet work does not run | Measure business progress, threads, and scheduler; current readiness may not represent the actual fault |
| Pod already NotReady yet takeover is slow | Compare watch, check schedule, API timeouts, follower Ready status, and callback latency |
| Has leadership yet tasks start late | Busy executor, delayed scheduler, slow checkpoint fetch or target connection |
| Leader switches back and forth continuously | Unstable probes, CPU/GC, API latency, network errors, or overly tight timers |
| Nearly all Pods fail simultaneously | Shared dependency: API, namespace/RBAC, or readiness checking a common service |

Do not look only at replica count and `Running` status. Correlate Ready state, coordination data, and work traces on the same timeline.

## 13. Self-check

1. **With ConfigMap 3.3.0, does a 5-second `update-period` guarantee takeover within 5 seconds after every failure?**  
   No. The failure signal may not have changed yet, the API may be failing, or new work may not have started. The 5-second interval only describes check cadence under normal conditions.

2. **Why does watch speed up leader switching yet not replace a meaningful readiness signal?**  
   Watch delivers changes that already occurred. If the Pod remains Ready even when the task is hung, faster event delivery does not create the missing failure signal.

3. **With Lease, does a leader stepping down after failing to renew mean a follower wins leadership immediately?**  
   Early takeover is possible only if coordination state permits, such as leadership having been released successfully. Otherwise, candidates still must evaluate the expiration condition and succeed in updating the record.

4. **Why is a leader-granted log not enough to prove business recovery?**  
   It does not prove the scheduler started, the task progressed, the work completed, or side effects from the old leader were blocked.

5. **If you only need to run a periodic task, is it mandatory to add all Spring Cloud Kubernetes features?**  
   No. Identify coordination needs first; choose only needed modules and compare with other task models, such as Kubernetes CronJobs if the problem fits. `DiscoveryClient`, Secret configuration, LoadBalancer, and Configuration Watcher serve distinct needs.

A valuable leader-switch report must state **mechanism, version, failure type, milestone timestamps, and work outcome**. Only from there can reliable parameters and recovery targets be chosen.
