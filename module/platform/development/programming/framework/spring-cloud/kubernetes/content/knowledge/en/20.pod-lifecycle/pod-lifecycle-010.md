# Impact of Eviction, Node Failure, and Scale-Down

A Spring application running fine on one Pod is not guaranteed to keep behaving correctly when that Pod is evicted from its node, the node loses connectivity, or replica count is scaled down. These three events all reduce serving capacity, yet they differ in trigger mechanism, reaction time, and opportunity for graceful shutdown.

This lesson belongs to the **Pod Lifecycle** chapter of Spring Cloud Kubernetes. We use a three-replica `catalog-api` service to analyze impacts on HTTP, data, background work, and recovery capability. The goal is choosing the right controls: a PDB for Eviction API disruptions, resources and Pod distribution for node failures, autoscaling policies for replica reductions, and business mechanisms that survive abrupt process loss.

## 1. First Identify Who Caused the Pod to Leave the System

| Scenario | Trigger | Role of PDB | Opportunity for Graceful Shutdown |
| --- | --- | --- | --- |
| API-initiated eviction, such as normal drain | Tool or controller calling `pods/eviction` | API checks budget before admitting | Available while node and kubelet are healthy, within grace period |
| Node-pressure eviction | Kubelet needs to reclaim resources | Not blocked by PDB | Depends on soft/hard thresholds; may stop immediately |
| Node power loss, kernel panic, or network loss | Infrastructure failure, followed by control-plane reaction | Cannot prevent the disruption | No guarantee callbacks run or signals reach JVM |
| Deployment or StatefulSet scale-down | Desired replica count reduced manually or by autoscaler | Not a barrier against reducing replicas | Usually has a normal shutdown path if node is healthy |
| Direct Pod deletion | Operator or controller using DELETE | Bypasses Eviction API PDB check | Depends on grace period and node status |

Not every operator-initiated disruption is gated by a PDB. Direct Pod deletions and rollouts are examples that must be distinguished from Eviction API operations. [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

Also distinguish **container restarts** from **Pod replacement**:

- A container can restart inside the same Pod; the Pod UID stays unchanged.
- An evicted or deleted Pod is not live-migrated intact to another node.
- A controller may create a new Pod with a new UID; name and IP can change.
- A standalone Pod without an owning controller does not automatically get a replacement replica just because it previously ran.
- When scaling from three down to two, the controller maintains the target of two; it does not recreate a third Pod merely because the old Pod just stopped.

When diagnosing, track Pod UID, owner, node, timestamps, and desired replicas. Looking only at restart counts misses many Pod replacements.

## 2. How Far Do the Eviction API and PodDisruptionBudget Protect You?

The Eviction API checks whether removing a Pod would violate any PDB selecting that Pod. Requests may receive `429 Too Many Requests` when budget is insufficient, though `429` can also come from API rate limits. Always read the error body. [Kubernetes — API-initiated Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/api-eviction/).

With three Ready Pods and a PDB `minAvailable: 2`, the budget normally permits evicting one Pod. If one Pod is already unhealthy, attempting to evict a healthy Pod can be blocked. Involuntary disruptions still reduce healthy Pods and consume budget for subsequent operations.

`disruptionsAllowed` is a controller-computed state, not a reservation lock for a single operator. When multiple operations run concurrently, observe the actual outcome.

A PDB does **not** do the following:

- Create extra replicas or node resources.
- Guarantee the remaining two Pods have enough capacity for full load.
- Protect against node-pressure eviction, power loss, or kernel panics.
- Force every controller to use the Eviction API.
- Force the application to finish transactions, HTTP requests, or background work.
- Block scaling down below your business-desired Pod count.

For instance, a PDB requiring two healthy Pods does not cause a command changing desired replicas to one to be rejected. Reducing replicas and checking eviction budgets are two separate control paths.

### Do Not Accidentally Select the Wrong Objects in a PDB

Use a selector matching the exact Pod group you want to protect. With `policy/v1`, an empty selector `{}` selects every Pod in the namespace. A single PDB declares either `minAvailable` or `maxUnavailable`, never both. When using percentages, account for rounding rules. [Kubernetes — Configure a PDB](https://kubernetes.io/docs/tasks/run-application/configure-pdb/).

You may consider `unhealthyPodEvictionPolicy: AlwaysAllow` on supporting clusters to allow draining Running-but-unhealthy Pods. This policy does not bypass budget checks for all healthy Pods; understand its exact scope before using it. A Pod failing readiness can itself be the reason a drain stalls.

## 3. Node-Pressure Eviction: The Application May Not Be Waited On

The kubelet may need to reclaim memory, filesystem space, inodes, or PIDs. When evicting a Pod due to node pressure, it does not honor PDBs or guarantee the Pod's declared grace period. Hard thresholds use a `0s` grace period; soft thresholds depend on kubelet eviction settings. An evicted Pod is placed in the `Failed` phase. [Kubernetes — Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/).

Never infer:

```text
terminationGracePeriodSeconds: 45
⇒ every kind of eviction gives the JVM 45 seconds to clean up
```

An abruptly evicted JVM can lose work held only in RAM, unreturned HTTP responses, and logs not yet shipped to centralized logging.

### Distinguishing Memory-Related Signals

| Signal | How to Interpret |
| --- | --- |
| Java `OutOfMemoryError` | JVM failed to allocate in a specific memory region; check error subtype and JVM flags |
| Container `OOMKilled` | Process killed by OOM condition; inspect limits and related events |
| Pod `Failed` with reason `Evicted` | Pod evicted by kubelet; inspect messages for memory, storage, or resource shortage |
| CPU throttling | Can slow down request handling, GC, and shutdown; does not mean the Pod was evicted |

`requests` affect scheduling and matter for resource planning. `limits` enforce caps per resource mechanism. High QoS or priority does not make a Pod immune to every failure mode. [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

For Spring/JVM workloads, container memory encompasses heap, metaspace, direct buffers, thread stacks, and other native allocations. Setting heap right up against the entire memory limit can get the process killed even before heap reaches its expected ceiling.

Manage logs, temporary files, and the container writable layer as well. Raising memory does not fix `DiskPressure`; raising `ephemeral-storage` requests does not turn the local filesystem into durable storage.

## 4. Node Failure: Separate Service-Loss Time from Replacement-Pod Creation Time

A node losing power can fail requests immediately at the moment of failure. The control plane needs time to detect this via node status and heartbeats/Leases before executing the appropriate reconciliation steps. [Kubernetes — Nodes](https://kubernetes.io/docs/concepts/architecture/nodes/).

A conceptual timeline:

```mermaid
flowchart TD
    A["Node powers off or loses connectivity"] --> B["Some requests or tasks are interrupted"]
    A --> C["Control plane detects unhealthy node"]
    C --> D["Update status, taints, and endpoints"]
    D --> E["Tolerations and eviction policies apply"]
    E --> F["Controller may create replacement Pod"]
    F --> G["Scheduler finds node, prepares volumes and image"]
    G --> H["Spring starts, loads config, becomes Ready"]
    H --> I["Callers update targets and capacity recovers"]
```

Branches can run concurrently; a replacement Pod is not guaranteed to appear immediately after the node changes status. Time to lose endpoints and time to restore full capacity do not necessarily match either.

Many Pods automatically receive a `300`-second toleration for `node.kubernetes.io/not-ready` and `node.kubernetes.io/unreachable` if not explicitly declared. This is a taint-related wait duration, not a guarantee that the application recovers in exactly five minutes. DaemonSets and custom configs can differ. [Kubernetes — Taint-based Evictions](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/#taint-based-evictions).

A recovery budget can be decomposed into:

```text
T_capacity_recovery
  ≈ T_detection
  + T_policy_and_reconciliation_wait
  + T_scheduling
  + T_image_and_volume_prep
  + T_startup_and_ready
  + T_call_path_update
```

This formula aids investigation rather than replacing measurements. You may not need to wait for a new Pod to keep serving if surviving replicas have enough spare capacity.

### Loss of Connectivity Does Not Prove the Process Died

A node may lose connectivity to the control plane while the application can still reach the database or broker. Therefore, "the Pod is no longer considered active by the API" does not mean "the old process can no longer write."

For singleton workers or StatefulSets, consider data ownership and fencing. Force-deleting can release identity in the API while the old process has not been confirmed stopped, risking duplicate owners or split brain. [Kubernetes — Force Delete StatefulSet Pods](https://kubernetes.io/docs/tasks/run-application/force-delete-stateful-set-pod/).

If a new Pod waits to attach a volume, investigate the old node and storage mechanism before forcing detachment or creating a new owner. A PVC existing does not mean local data, buffers, or uncommitted transactions were preserved.

## 5. Scale-Down: The New Target Is Fewer Pods

Two operations are easy to confuse:

| Scaling Type | Target Changed | Primary Impact |
| --- | --- | --- |
| Application replica reduction | `spec.replicas` or scale subresource | Fewer application processes; some Pods terminate |
| Node count reduction | Infrastructure capacity | Pods must be relocated or recreated; application desired replicas may stay unchanged |

Node scale-down tools usually drain and check workload movability; exact behavior depends on the implementation. Do not assume every autoscaler honors PDBs or shares identical stopping rules based only on its name.

HPA scales workloads according to metrics and policies. If HPA manages a Deployment, a manual scale command can be overridden on the next reconciliation loop.

During scale-down, the application must tolerate any arbitrary replica leaving:

- Do not store critical state solely in Pod RAM.
- Do not shard work statically by an unrefreshed list of Pod IPs.
- Stop accepting new work and wait for in-flight work within limits when given the chance.
- For consumers, prepare for broker rebalancing and redelivery.
- For leaders, close local execution authority and guard results during handoff.

Scaling down reduces total connection-pool capacity while increasing load per surviving replica. Cold caches after Pod replacements and retries piling onto remaining replicas can spike latency even when Pod counts still meet minimum settings.

### Capacity Calculation Example

Suppose measurements show one Pod stably serves roughly `80 requests/sec` for the workload in question. The system receives `150 requests/sec`:

| Actually Serving Pods | Idealized Capacity | Utilization by Simple Division |
| --- | --- | --- |
| 3 | 240 requests/sec | About 62.5% |
| 2 | 160 requests/sec | About 93.8% |
| 1 | 80 requests/sec | About 187.5% |

Two Ready Pods does not mean safe headroom remains. These numbers are illustrative only; capacity rarely scales linearly due to databases, load skew, and shared resources.

## 6. A Baseline Configuration for Practice

Assume the `pod-resilience-lab` namespace exists, the cluster has multiple worker nodes, and the image contains a Spring Boot application with Web and Actuator. Resource values below are illustrative; replace them with measurements for your application.

The image is assumed to run an executable jar and forward signals properly to the JVM. `args` are Spring Boot command-line arguments:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: pod-resilience-lab
spec:
  replicas: 3
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 45
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: catalog-api
      containers:
        - name: app
          image: your-registry/catalog-api:your-tested-tag
          args:
            - "--server.port=8080"
            - "--server.shutdown=graceful"
            - "--spring.lifecycle.timeout-per-shutdown-phase=20s"
            - "--management.endpoint.health.probes.enabled=true"
            - "--management.endpoint.health.probes.add-additional-paths=true"
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
              ephemeral-storage: 128Mi
            limits:
              cpu: "1"
              memory: 1Gi
              ephemeral-storage: 1Gi
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 3
            failureThreshold: 40
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
            failureThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: pod-resilience-lab
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: catalog-api
  namespace: pod-resilience-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: catalog-api
```

Read the configuration by individual responsibility:

| Setting | Meaning | Does Not Guarantee |
| --- | --- | --- |
| `replicas: 3` | Deployment target unless modified by another controller | Three Pods always exist and serve healthily |
| `minAvailable: 2` | Budget checked by compliant evictions | Sufficient capacity or blocking all replica reductions |
| `ScheduleAnyway` by hostname | Prefers spreading Pods across nodes | Every Pod guaranteed on a distinct node |
| `maxUnavailable: 0` | Deployment rollout policy | Preventing node crashes or replacing a PDB |
| `terminationGracePeriodSeconds: 45` | Shutdown window in the normal termination path | Hard eviction or node power loss waiting 45 seconds |

`ScheduleAnyway` is a soft preference, whereas `DoNotSchedule` is a hard scheduling constraint that can leave Pods Pending if matching domains are scarce. Pod distribution can also drift out of balance after deletions or scale-downs; the scheduler does not automatically migrate running Pods to rebalance. [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/).

To survive full-zone outages, also design around `topology.kubernetes.io/zone` and spare capacity in surviving zones. Three nodes in the same zone still share a single failure domain.

Spring Boot applies `timeout-per-shutdown-phase` per phase, not to the entire shutdown lifecycle. If workers, consumers, or `preStop` are present, sum total durations and check resource closing order. [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

Readiness must reflect traffic-serving capability; liveness should not fail merely because the API server or a shared dependency is down. If Spring Security is enabled, ensure the kubelet can call probe paths per your designed policy.

## 7. Limiting Scale-Down Speed with HPA

After practicing manual scaling, you can add an HPA. The example requires a working Metrics API and an application with appropriate CPU requests:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: pod-resilience-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 3
  maxReplicas: 9
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
```

`stabilizationWindowSeconds` uses recommendation history to dampen flapping as metrics fluctuate. The policy above caps the scale-down rate by Pods per evaluation window; it does not command deleting one Pod strictly every minute. CPU utilization also depends on CPU requests. [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/).

Three points to coordinate:

1. `minReplicas` is the floor HPA respects during normal adjustments; it is not admission control blocking anyone authorized to edit the Deployment.
2. Removing at most one Pod per window does not guarantee remaining Pods have enough capacity. Monitor latency, error rates, and backlogs.
3. CPU metrics may not reflect I/O-bound waiting, consumer lag, or cold caches. Pick metrics suited to your workload type.

Do not use a PDB as a substitute for scale-down policies. Nor should you lower tolerations, grace periods, and stabilization windows simultaneously and measure only Pod counts: it becomes hard to tell which change improved recovery time or increased errors.

## 8. How Must a Spring Application Tolerate Pod Replacement?

### Data and Work Progress

| State Type | When a Pod or Node Is Lost | Design Considerations |
| --- | --- | --- |
| In-RAM cache/session | Does not automatically transfer to a new replica | Reconstructible cache; shared store for sessions if required |
| Files in writable layer or `emptyDir` | Not durable across Pod replacement; node loss loses access | Use suitable durable storage or treat as ephemeral |
| PVC/PV | Has its own lifecycle and attach/topology limits | Verify access modes, CSI, recovery time, and backups |
| Database transactions | Depends on commit, rollback, and connection state | Must determine business outcome after failure |
| Uncheckpointed background work | Progress can be lost or re-executed | Persist progress durably, chunk work, handle safe retries |

`emptyDir` can survive container restarts within the same Pod, but it is not a persistence mechanism across Pod replacements.

For work with external side effects, establish a stable business key. Retrying the same unit of work must carry the same idempotency key; a Pod name or fresh UUID per retry will not deduplicate.

If outcomes and "already processed" markers live in the same database, wrap them in an appropriate transaction. When calling external APIs, a local transaction cannot roll back a request that already succeeded remotely. You may need an outbox pattern and idempotency support on the target system.

For single-owner problems, target-side fencing addresses the risk of an old owner still being alive. An in-RAM leader flag or a pre-transaction `isLeader()` check cannot block every delayed write on its own.

### Inter-Service Call Paths

When a Pod disappears, callers may still hold old connections or instance lists briefly. Design bounded timeouts, retries with backoff, and avoid synchronized retry storms.

Automatically retry only when you know the operation is safe or idempotent. A connection error after sending a request does not prove the server never executed the operation.

If using Kubernetes Service DNS, you may not need DiscoveryClient just to recover from Pod replacement. If using Spring Cloud LoadBalancer to select Pods directly, monitor both caller instance caches and connection pools.

In Spring Cloud Kubernetes 3.3, `spring.cloud.kubernetes.discovery.include-not-ready-addresses` defaults to `false`. Enabling it can make callers pick unready addresses, working against avoiding unready Pods. Whether discovery reads Endpoints or EndpointSlices also depends on version and config. [Spring Cloud Kubernetes — Application Properties](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

### Configuration and RBAC When Replacement Replicas Start

New Pods must reload configuration, Secrets, and finish initialization. If the application fetches data via the API, a `403` from a misconfigured ServiceAccount or RoleBinding can prevent replacement replicas from becoming Ready even though the same image used to run fine.

Distinguish permission errors from transient API errors; retrying repeatedly will not fix RBAC. Grant only the permissions needed by features actually in use.

Configuration Watcher handles config updates; it does not replace Deployments, PDBs, or process recovery on failed nodes. If a config change triggers simultaneous restarts, it can also shrink capacity while the cluster is already handling another disruption.

## 9. Gathering Baseline Evidence Before Causing Disruption

The commands in this lesson use PowerShell and target a lab cluster. Before testing, record cluster version, which controller manages the application, whether HPA is active, and where Pods are placed.

```powershell
$labNamespace = 'pod-resilience-lab'

kubectl -n $labNamespace get deployment catalog-api
kubectl -n $labNamespace get hpa
kubectl -n $labNamespace get pdb catalog-api -o wide
kubectl -n $labNamespace get pods -l app=catalog-api -o wide
kubectl -n $labNamespace get pods -l app=catalog-api -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,PHASE:.status.phase,REASON:.status.reason'
kubectl get nodes
```

To identify which replica responds, you can add a lab-only endpoint to the sample application:

```java
package example.catalog;

import java.util.Map;
import java.util.Objects;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class LabInstanceController {

    @GetMapping("/lab/instance")
    public Map<String, String> instance() {
        return Map.of(
                "pod", Objects.toString(System.getenv("POD_NAME"), "local"),
                "uid", Objects.toString(System.getenv("POD_UID"), "local"));
    }
}
```

This is a diagnostic endpoint for the lab exercise; it is not a readiness probe. Any security configuration must allow the lab client to call it per policy.

Prepare a client Pod with `curl`, named `resilience-client`, outside the node you plan to disrupt. Call through the Service:

```powershell
kubectl -n $labNamespace exec resilience-client -- curl --max-time 5 -sS http://catalog-api/lab/instance
```

A single request will not traverse every replica. Use an appropriate load generator to measure many requests, persistent connections, and error rates; log answering Pod UIDs alongside request IDs where available.

## 10. Practicing Three Distinct Disruption Paths

Start by deploying only the Deployment, Service, and PDB, without applying the HPA yet. Begin each test with three healthy replicas, controlled test load, and recoverable test data.

### Test A: Drain a Node via the Eviction API

Pick a lab worker node hosting one of the lesson's Pods. Draining affects workloads across the entire node, not just your current namespace, so inspect all Pods on that node first:

```powershell
$labNode = 'replace-with-dedicated-lab-worker'

kubectl get pods --all-namespaces --field-selector "spec.nodeName=$labNode" -o wide
kubectl -n $labNamespace get pdb catalog-api -o yaml
kubectl drain $labNode --ignore-daemonsets --timeout=5m
```

This must be a dedicated test node, not a control-plane node or a node running non-lab workloads. The command does not disable eviction checks and does not authorize deleting `emptyDir` data.

Watch in another terminal:

```powershell
kubectl -n pod-resilience-lab get pods -l app=catalog-api -w
kubectl -n pod-resilience-lab get pdb catalog-api -w
```

Expected behavior:

- The node is marked unschedulable for regular scheduling.
- Eviction of healthy Pods is constrained by the budget.
- The controller tries to maintain three replicas with new Pods on eligible nodes.
- If capacity is lacking or new Pods fail to become Ready, drain can wait or time out.
- The Service may still experience brief errors depending on connections and the application; a PDB does not promise zero HTTP errors.

`--ignore-daemonsets` skips DaemonSet-managed Pods during drain without meaning those Pods stopped. `--disable-eviction` switches drain to DELETE and bypasses PDB checks, so do not use it in budget tests. [Kubernetes — kubectl drain](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_drain/).

Once the test finishes and the node is eligible again:

```powershell
kubectl uncordon $labNode
```

Uncordoning re-enables scheduling; it does not restore old Pod UIDs or automatically move migrated Pods back to the original node.

### Test B: Scale Below minAvailable

With no HPA reconciling and three healthy replicas, reduce the target to one in the lab:

```powershell
kubectl -n pod-resilience-lab scale deployment catalog-api --replicas=1
kubectl -n pod-resilience-lab get deployment catalog-api
kubectl -n pod-resilience-lab get pods -l app=catalog-api -o wide
kubectl -n pod-resilience-lab get pdb catalog-api -o wide
```

Key expectation: a PDB with `minAvailable: 2` does not cause the scale request itself to be rejected. Desired replicas becomes one; once state converges, only one serving Pod may remain and there is zero eviction budget left for that healthy Pod.

During the transition, listed Pods may temporarily exceed one due to Terminating Pods. Distinguish desired replicas, existing Pods, Ready Pods, and real serving capacity.

After recording observations, restore the target:

```powershell
kubectl -n pod-resilience-lab scale deployment catalog-api --replicas=3
kubectl -n pod-resilience-lab rollout status deployment/catalog-api --timeout=3m
```

Finally, apply the HPA from the earlier section and observe metric-driven behavior. If you manually test scaling while HPA is running, note that two actors are modifying scale and do not draw error conclusions from a single snapshot.

### Test C: Node Unreachable or Abruptly Stopped

In an environment where you control a lab worker, use a fault-injection tool or VM control mechanism to trigger one chosen failure mode:

1. Confirm the target Pod and node, plus the surviving healthy replicas.
2. Abruptly stop the worker or isolate the chosen network path.
3. Record when client errors begin and when the node changes Ready/taint status.
4. Watch endpoints, old Pod status, and new Pod status.
5. Record when the new Pod becomes Ready and load stabilizes.
6. Restore infrastructure and verify whether the old process or work re-ran.

Draining does not simulate node power loss. Cordoning only prevents new scheduling; it does not prove the application on the node is dead.

For network partitions, know which path was severed. Severing control-plane access while leaving the database path intact creates a different scenario from powering off the machine. Never force-delete just to make recovery graphs look cleaner before confirming old write authority was revoked.

### Additional Test: Pressure Eviction and OOM

If you need to verify pressure eviction, run it on a bounded lab worker with a dedicated cleanup procedure. Load tools must generate genuine node pressure; making a single container exceed its memory limit may result in `OOMKilled` without proving the kubelet performed node-pressure eviction.

Required evidence includes node conditions, Pod reason/message, events, and relevant eviction settings. Never draw conclusions solely from a Java process disappearing.

## 11. Investigate by Symptom, Not Just Replica Counts

| Symptom | Investigation Path |
| --- | --- |
| Drain repeatedly hits `429` | Error body, PDB selector, currentHealthy, desiredHealthy, disruptionsAllowed |
| Replacement Pod Pending | Resource requests, remaining nodes, taints, affinity/spread, quotas, or volume topology |
| New Pod runs yet stays unready | Config, Secrets, RBAC, dependencies, startup, and probe paths |
| New Pod waits for volume | Old node status, attach/detach, CSI, data ownership |
| Node NotReady while old Pod stays Terminating | Whether kubelet is reachable, tolerations, and actual process state |
| Multiple Pods Failed/Evicted | Insufficient-resource messages, node pressure, and workload spread |
| Only one replica left despite PDB requiring two | Desired replicas, HPA, scale actors; never treat PDB as minReplicas |
| Enough Ready Pods yet latency rises | Per-Pod capacity, retries, CPU throttling, GC, downstream, caches |
| Two workers both produce side effects | Idempotency keys, claim mechanism, old leader recovering, and fencing |

State-inspection commands:

```powershell
$problemPod = 'replace-with-observed-pod'
$problemNode = 'replace-with-observed-node'

kubectl -n $labNamespace describe pod $problemPod
kubectl describe node $problemNode
kubectl -n $labNamespace get events --sort-by=.metadata.creationTimestamp
kubectl -n $labNamespace get endpointslices -l kubernetes.io/service-name=catalog-api -o yaml
kubectl -n $labNamespace get hpa catalog-api -o yaml
kubectl -n $labNamespace logs $problemPod --all-containers=true --since=10m
kubectl top nodes
kubectl -n $labNamespace top pods -l app=catalog-api
```

Reading the HPA only returns output once an HPA exists. `kubectl top` requires a metrics system and shows point-in-time usage samples; it does not replace historical timelines of when the node hit pressure.

`kubectl logs --previous` helps when a container restarted inside an existing Pod. It does not retrieve logs from deleted Pods. Ship logs centrally with Pod UID and node metadata so timelines can be reconstructed.

A minimal incident report should preserve:

- Desired replicas, Ready/Available replicas, and Pod placements.
- Timestamps for initial errors, node state transitions, eviction/deletion, and new Pod Ready.
- Error rate, latency, and backlog across the full recovery window.
- Lost progress, retries, blocked duplicates, and writes rejected due to stale authority.
- Actions taken by HPA, drain, operators, or node-management tooling.

Never treat "new Pod is Running" as the end of an incident. Stop the measurement clock only once required functionality and service levels meet predefined criteria.

## 12. Completion Criteria

A deployment meets requirements when you can explain and demonstrate:

1. You accurately classify API eviction, pressure eviction, node failure, and scale-down.
2. You understand what paths a PDB protects and never confuse it with minimum replicas or spare capacity.
3. You inspect UIDs and owners when Pods are replaced rather than assuming intact migration across nodes.
4. Replicas are distributed and resourced to survive the chosen failure level.
5. Graceful shutdown is used when available, while data correctness does not depend entirely on callbacks.
6. Callers handle stale targets, timeouts, and retries without creating invalid duplicate side effects.
7. HPA, node policies, and startup time fit together inside recovery objectives.
8. A recovering old process cannot produce an unauthorized writer.
9. Test results measure both user-facing errors and business progress.

Spring Cloud Kubernetes helps applications integrate with the cluster environment, yet resilience against eviction, node loss, and scale-down still depends on controllers, resources, infrastructure, and data design. Feature choices should start from the failure modes you must survive and the recovery evidence you need to collect.
