# Practicing Pod Deletion, Node Drains, and Dependency Disruptions in a Test Environment

> **Chapter:** Availability and Disruptions
>
> **Module Scope:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` — Master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Practice deploying, updating, monitoring, and troubleshooting workloads on a cluster using desired-state principles and safe operations.

## 1. Objectives of the Exercise

A workload with three replicas and a Service does not inherently guarantee users always receive successful responses. When a Pod is deleted, a node undergoes maintenance, or a dependency goes offline, Kubernetes attempts to reconcile **resource state** toward desired state; meanwhile, **end-to-end request availability** depends on many additional factors: EndpointSlice update timing, readiness probes, process termination duration, remaining node capacity for Pod placement, timeouts, and how the application handles dependency failures.

After this lesson, you will be able to:

1. Prepare a test environment with multiple replicas, Services, readiness/liveness probes, and PodDisruptionBudgets (PDB).
2. Delete a Deployment-managed Pod and distinguish Pod replacement from client-observed disruption.
3. Drain a worker node via eviction, inspect PDBs and remaining node capacity, and restore schedulability.
4. Intentionally disrupt a dependency service, observe HTTP 5xx even while app Pods stay `Ready`, and verify recovery.
5. Record results: failed requests, observed recovery time, Pod/PDB/EndpointSlice states, and causes if tests fail.

**Safety boundary:** Run only on a dedicated test cluster (e.g., multi-worker kind, k3d, or staging with dedicated nodes) using disposable namespaces and resources. Never drain nodes shared with real workloads, never delete Pods holding critical data, and never use forced flags merely to "make the drill pass." The drain section requires Node and eviction permissions; if unavailable, document it as an environment limitation.

## 2. Right Mindset for Three Disruption Types

| Scenario | What We Trigger | Related Kubernetes Mechanism | Question to Verify |
|---|---|---|---|
| Pod deletion | `kubectl delete pod` on one Deployment replica | ReplicaSet creates a replacement Pod; readiness and Service endpoints update | Do remaining replicas serve continuously? |
| Node drain | `kubectl drain` on a test node | Cordon node, Eviction API, PDB, scheduler, and controller | Do workloads relocate within disruption budgets? |
| Dependency outage | Scale dependency Deployment down to 0 replicas then restore | Service loses Ready backends; frontend app handles connection errors | Does frontend Pod `Ready` guarantee its API works? |

Key distinctions:

- **Voluntary disruption** is an intentional disruption, such as maintenance via `kubectl drain`. PDBs limit how many Pods can be **evicted** concurrently via the Eviction API.
- **Involuntary disruption** is an unplanned fault like node death or power loss. PDBs cannot prevent these incidents.
- **Direct Pod deletion** (`kubectl delete pod`) bypasses the Eviction API and therefore **is not blocked by PDBs**. It is useful for testing controller and application self-healing.
- **PDBs do not create resources**: if surviving nodes lack CPU/RAM or Pods hit unsatisfied affinity/volume constraints, further evictions may block while replacement Pods remain unready.
- **Readiness is not an end-to-end user-journey check.** A probe can return `200` while the real API returns `502` due to broken upstreams. Pair probes with client-side synthetic requests.

## 3. Lab Design

The lab consists of Deployment `frontend-demo` (**3 Pods**), Deployment `dependency-demo` (**2 Pods**), two ClusterIP Services, and two PDBs. The frontend runs NGINX as a reverse proxy to the dependency service. Path `/healthz` checks only the frontend process, whereas `/` is the business route traversing upstream.

```mermaid
flowchart LR
    C["Probe Pod / HTTP client"] --> FS["Service frontend-demo"]
    FS --> F1["frontend Pod 1"]
    FS --> F2["frontend Pod 2"]
    FS --> F3["frontend Pod 3"]
    F1 --> DS["Service dependency-demo"]
    F2 --> DS
    F3 --> DS
    DS --> D1["dependency Pod 1"]
    DS --> D2["dependency Pod 2"]
    P1["PDB frontend: minAvailable 2"] -.-> F1
    P2["PDB dependency: minAvailable 1"] -.-> D1
```

**Prerequisites:** `kubectl` pointing to the right cluster, permissions to create namespaces and lab resources, and at least **2 schedulable worker nodes** to practice drains. **3 worker nodes** are recommended to leave room for the probe Pod and replacements. Run the shell commands below in Bash/WSL; in PowerShell, adapt variable assignments accordingly. Sample images are for lab purposes only; real pipelines should pin image digests and control image sources.

Verify context before creating resources:

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces
```

If your context points to a cluster where testing is not permitted, **stop here**.

### 3.1. Lab Manifest

Create `availability-lab.yaml` in a dedicated working directory with the following contents:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: availability-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: frontend-nginx
  namespace: availability-lab
data:
  default.conf: |
    server {
      listen 8080;
      access_log /dev/stdout;
      error_log /dev/stderr warn;

      # Checks only the frontend process, without calling upstream.
      location = /healthz {
        default_type text/plain;
        return 200 "ok";
      }

      # Real traffic must traverse the dependency service.
      location / {
        proxy_pass http://dependency-demo:80;
        proxy_connect_timeout 1s;
        proxy_read_timeout 2s;
        proxy_send_timeout 2s;
      }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: dependency-demo
  namespace: availability-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: dependency-demo
  template:
    metadata:
      labels:
        app: dependency-demo
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: dependency-demo
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 3
          livenessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 10
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: dependency-demo
  namespace: availability-lab
spec:
  selector:
    app: dependency-demo
  ports:
    - port: 80
      targetPort: 80
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend-demo
  namespace: availability-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: frontend-demo
  template:
    metadata:
      labels:
        app: frontend-demo
    spec:
      terminationGracePeriodSeconds: 30
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: frontend-demo
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - containerPort: 8080
          volumeMounts:
            - name: frontend-nginx
              mountPath: /etc/nginx/conf.d/default.conf
              subPath: default.conf
              readOnly: true
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
          readinessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
      volumes:
        - name: frontend-nginx
          configMap:
            name: frontend-nginx
---
apiVersion: v1
kind: Service
metadata:
  name: frontend-demo
  namespace: availability-lab
spec:
  selector:
    app: frontend-demo
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: frontend-pdb
  namespace: availability-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: frontend-demo
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: dependency-pdb
  namespace: availability-lab
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: dependency-demo
```

Design choices to understand before running:

- `replicas: 3` and `minAvailable: 2` mean that when **all three frontend Pods are Healthy/Ready**, the PDB typically allows **one eviction at a time**. Once the replacement Pod becomes `Ready`, the budget can recover. For upstream, the corresponding budget is 1 of 2 Pods.
- `topologySpreadConstraints` with `ScheduleAnyway` only **prefers** spreading Pods across hostnames; it does not guarantee one Pod per node. Check actual placement before draining.
- Both frontend readiness and liveness target `/healthz` without checking the dependency. This is intentional to demonstrate Pods remaining `Ready` while user requests fail.
- `preStop: sleep 5` adds a pause as a Pod begins terminating so endpoints can update; this wait **does not itself guarantee graceful termination of in-flight connections**. Real applications must handle stop signals and in-flight requests within `terminationGracePeriodSeconds`.
- `maxUnavailable: 0` controls Deployment RollingUpdate behavior; it does not replace PDBs during node drains. Nor is rolling update behavior evaluated by a direct Pod deletion test.

### 3.2. Deploy and Confirm Baseline

```bash
export NS=availability-lab
kubectl apply -f availability-lab.yaml
kubectl -n "$NS" rollout status deployment/dependency-demo --timeout=180s
kubectl -n "$NS" rollout status deployment/frontend-demo --timeout=180s
kubectl -n "$NS" get deployment,pod,service,pdb -o wide
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=dependency-demo
```

Baseline passes when `frontend-demo` has `3/3` Ready Pods, `dependency-demo` has `2/2` Ready Pods, the dependency EndpointSlice holds usable endpoints, and both PDBs report appropriate eviction budgets. If any Pod stays `Pending` or `NotReady`, fix scheduling, image pulls, config, or probes **before** drilling; results from an unhealthy baseline are hard to interpret.

## 4. Create a Client-Side Observation Point

Open a separate terminal and send steady HTTP requests **through the Service**. The example below runs a `probe` Pod inside the lab namespace polling `http://frontend-demo/` every second and printing status codes. `000` represents failing to receive an HTTP status (connection error, DNS failure, or timeout); `5xx` indicates a server/proxy error response.

```bash
kubectl -n "$NS" run probe \
  --image=curlimages/curl:8.11.1 \
  --restart=Never --rm -it \
  --command -- sh -c 'while :; do
    code=$(curl --silent --output /dev/null --write-out "%{http_code}" \
      --connect-timeout 1 --max-time 3 http://frontend-demo/ || true)
    if [ -z "$code" ]; then code=000; fi
    printf "%s  http=%s\n" "$(date -u +%FT%TZ)" "$code"
    sleep 1
  done'
```

Keep this terminal open and use a second terminal for `kubectl` commands. Press `Ctrl+C` when finished to stop the probe Pod. Once `probe` is running, record which node hosts it:

```bash
kubectl -n "$NS" get pods -o wide
```

**Important for the drain exercise:** Never drain the node hosting `probe`. If the probe gets evicted mid-test, measurement data is lost and you cannot conclude whether the service stayed available. If you cannot keep `probe` on a separate node, run an independent test client from outside the affected node. Never rely solely on a `kubectl port-forward` session pinned to a single Pod: forwarding breaks simply because that specific Pod is replaced.

Before each scenario, observe at least 30–60 seconds of continuous `200` baseline responses; log start and end timestamps for every operation. In production systems, use load generators or synthetic monitors that persist request counts, latency, and errors rather than reading terminal logs alone.

## 5. Scenario A — Delete One Deployment Pod

**Hypothesis:** With three frontend Pods Ready, deleting one Pod prompts the ReplicaSet to launch a replacement. The Service continues routing to remaining backends; clients may see zero errors, though actual outcome must be measured.

Verify baseline and select **one frontend Pod**:

```bash
kubectl -n "$NS" get pods -l app=frontend-demo -o wide
kubectl -n "$NS" get pdb frontend-pdb -o wide
POD=$(kubectl -n "$NS" get pods -l app=frontend-demo \
  -o jsonpath='{.items[0].metadata.name}')
printf 'Selected pod: %s\n' "$POD"
```

While the probe terminal continues polling, run:

```bash
kubectl -n "$NS" delete pod "$POD" --wait=false
kubectl -n "$NS" get pods -l app=frontend-demo -o wide
kubectl -n "$NS" rollout status deployment/frontend-demo --timeout=180s
kubectl -n "$NS" get pdb frontend-pdb -o wide
```

Record observations:

1. The old Pod transitions to `Terminating`; the controller creates a replacement Pod to restore `replicas: 3`.
2. The replacement Pod may wait in `ContainerCreating`, image pulling, or scheduling before becoming `Ready`.
3. The Service must stop selecting the unready Pod as an endpoint; propagation lag and in-flight requests can cause brief errors.
4. The PDB may update `CURRENT HEALTHY` or `DISRUPTIONS ALLOWED`, yet **the PDB did not authorize the Pod deletion**: `delete` bypasses the Eviction API.

**Evaluation:** Once the Deployment returns to `3/3`, inspect the probe log over the drill window: how many `200`, `5xx`, and `000` responses occurred, and how long did recovery take from deletion? If errors appeared, correlate with readiness and termination events. Passing **controller self-healing** does not automatically mean passing **zero dropped requests**.

## 6. Scenario B — Drain a Worker Node Hosting Lab Pods

### 6.1. Pre-Drain Checks

`kubectl drain` first marks the node unschedulable (cordon), then requests eviction of manageable Pods and waits for them to terminate. On clusters/APIs supporting the Eviction API, evictions respect PDBs. Drain is not an exact simulation of abrupt node death: during a drain, kubelet and processes still get a chance to shut down cleanly.

**Proceed only if** all of the following hold:

- The target node belongs to a test cluster and is authorized to be taken out of scheduling; it hosts no unauthorized live workloads.
- At least one other worker node is `Ready`, schedulable, and has enough CPU/RAM for replacement Pods.
- Both Deployments recovered fully after Scenario A; PDB budgets are not already exhausted.
- The `probe` Pod runs on a different node from the one being drained, or the measurement client sits outside that node.
- No important local data resides on the target node; if drain blocks on `emptyDir` or unmanaged Pods, investigate the cause.

Inspect:

```bash
kubectl get nodes -o wide
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" get pdb -o wide
```

Pick a node name from the output above—**do not blindly pick the first node**:

```bash
NODE="test-worker-node-name"
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl describe node "$NODE"
```

Verify Pods across **all namespaces** on that node. On a dedicated lab node, system DaemonSets are normal; any non-lab workloads must still be reviewed. If the node hosts `probe` or someone else's Pods you are not authorized to disrupt, switch nodes or skip draining.

### 6.2. Execute Drain, Observe, and Uncordon

Start logging timestamps and watching the probe, then run:

```bash
kubectl drain "$NODE" --ignore-daemonsets --timeout=5m
```

`--ignore-daemonsets` tells drain to skip DaemonSet-managed Pods rather than deleting them. Do not add `--disable-eviction`, because it switches to direct Pod deletion and bypasses PDB protection. Do not add `--force`, `--grace-period=0`, or `--delete-emptydir-data` just to push past errors; each alters safety guarantees and requires separate evaluation.

In another terminal, observe:

```bash
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" get pdb -o wide
kubectl get node "$NODE"
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

If drain succeeds, the node remains unschedulable until uncordoned. **Always restore the node's schedulable state** once testing finishes, even if drain timed out or was interrupted:

```bash
kubectl uncordon "$NODE"
kubectl get node "$NODE"
kubectl -n "$NS" rollout status deployment/frontend-demo --timeout=180s
kubectl -n "$NS" rollout status deployment/dependency-demo --timeout=180s
```

`uncordon` makes the node eligible for scheduling again, but **does not automatically move stable running Pods back from other nodes**. That is expected behavior.

### 6.3. Analyzing PDBs and Blocked Drains

At baseline, frontend has 3 Ready Pods with `minAvailable: 2`, and upstream has 2 Ready Pods with `minAvailable: 1`. When a Pod is being evicted or its replacement is not yet Ready, the budget can hit 0. Drain waits rather than evicting another Pod that would push Healthy count below the protected floor. Inspect live status with:

```bash
kubectl -n "$NS" describe pdb frontend-pdb
kubectl -n "$NS" describe pdb dependency-pdb
kubectl -n "$NS" get pods -o wide
kubectl describe node "$NODE"
```

| Symptom | Cause to Verify | Lab Handling |
|---|---|---|
| `Cannot evict pod as it would violate the pod's disruption budget` | Insufficient Healthy Pods or pending eviction | Check `Ready`, PDB, events, and wait for healthy replacements; do not disable eviction |
| New Pod `Pending` | Insufficient resources, cordoned node, affinity/taint/volume constraints | Inspect `kubectl describe pod` and node state; add capacity or relax lab constraints |
| Drain reports unmanaged Pod | Standalone Pod not recreated by a ReplicaSet/Deployment | Verify Pod ownership; abort drain drill if unauthorized to handle |
| Drain reports `emptyDir` data | Pod holds ephemeral local data that would be lost | Check data disposability; do not blindly add data-deletion flags |
| Probe stops logging during drain | Probe Pod was on the drained node | Mark result **INCONCLUSIVE**, relocate measurement client, and retry |
| Request errors despite PDB allowing eviction | Readiness/termination mismatch, evicted upstream, client timeouts, or missing endpoints | Correlate client logs, Pod events, EndpointSlices, PDB, and Ready Pod counts over time |

On errors, prioritize restoring `uncordon` and verifying healthy replicas before editing manifests or retrying. Drain timeouts do **not** mean Kubernetes is broken: often PDBs or the scheduler are preventing an availability-breaching action.

## 7. Scenario C — Deliberately Disrupt the Dependency Service

**Hypothesis:** When `dependency-demo` has zero Ready Pods, `frontend-demo` can remain `3/3 Ready` thanks to its local health check; however, `GET /` requests through frontend will fail because upstream has no backends. This tests **dependency failure** at endpoint availability level; it does not test injected network latency, packet loss, or partitions.

Before starting, ensure no nodes are cordoned and both Deployments are Ready. While the probe logs, scale upstream to 0:

```bash
kubectl -n "$NS" scale deployment/dependency-demo --replicas=0
kubectl -n "$NS" rollout status deployment/dependency-demo --timeout=180s
kubectl -n "$NS" get deployment,pod,pdb
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=dependency-demo -o yaml
kubectl -n "$NS" get pods -l app=frontend-demo
```

Expected results once EndpointSlice updates:

- `dependency-demo` has zero serving Pods and zero Ready endpoints.
- `frontend-demo` still reports 3 Ready Pods because `/healthz` does not check upstream.
- HTTP clients calling `/` receive `502`/`503`/`504` or `000` depending on network path and proxy config. With this lab's NGINX config, errors are typically `502`.
- Frontend logs show upstream connection errors; the outage does not necessarily restart containers.
- The upstream PDB **does not prevent** scaling the Deployment to 0. PDBs govern voluntary evictions, not replica-management policies.

Compare `Ready` status against client HTTP codes, then restore:

```bash
kubectl -n "$NS" scale deployment/dependency-demo --replicas=2
kubectl -n "$NS" rollout status deployment/dependency-demo --timeout=180s
kubectl -n "$NS" get pods -l app=dependency-demo -o wide
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=dependency-demo
kubectl -n "$NS" get pdb dependency-pdb -o wide
```

Wait until steady HTTP `200` responses return; record the time from recovery command until **at least 5 consecutive successful calls**. The 5-call rule is simply a practical convention to avoid relying on one isolated success; real systems require appropriate thresholds.

**Design takeaway:** If every frontend flips itself `NotReady` over one shared failing dependency, all frontends could drop out of the Service at once and break routes that still work. Conversely, if readiness checks only the local process, synthetic monitors and per-endpoint error metrics are essential to detect functional degradation. Decide based on dependency criticality, blast radius, timeouts, bounded retries, circuit breakers, fallbacks, and graceful degradation. Unbounded retries without backoff can overload a newly recovering upstream.

## 8. Measuring, Correlating Events, and Pass Criteria

### 8.1. Signals to Collect

| Observation Layer | Metrics / Data | Meaning |
|---|---|---|
| Client / synthetic probe | Timestamps, total requests, `2xx`/`5xx`/timeout (`000`) rates, p95/p99 latency if available | Confirms whether **users** experienced disruption |
| Deployment / ReplicaSet | `READY`, `AVAILABLE`, desired vs. actual Pods | Whether controller reconciles desired state |
| Pod / kubelet | Ready condition, restart count, reason, termination, events | Whether Pods initialize and terminate cleanly |
| Service / EndpointSlice | Ready endpoint count, changes during Pod termination or upstream scaling | Whether Services have routable backends |
| PDB / Node | `disruptionsAllowed`, `currentHealthy`, node `Ready`, `SchedulingDisabled` | Whether evictions are protected and placement space exists |
| Application / dependency | Access/error logs, dependency timeout/error rates, connection failures | Separates application errors from scheduler/controller issues |

Reusable diagnostic commands across all three scenarios:

```bash
kubectl -n "$NS" get deploy,rs,pods,svc,pdb -o wide
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
kubectl -n "$NS" logs -l app=frontend-demo --all-containers=true --prefix=true --tail=100
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=frontend-demo -o yaml
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=dependency-demo -o yaml
```

In a real monitoring stack, supplement these with `kube-state-metrics` for Pod Ready state, available replicas, and PDB budgets alongside request metrics from ingress, service mesh, or apps. NGINX in this lab manifest does not expose full Prometheus metrics by itself; the `probe` Pod's curl log is a **minimal observation method**.

### 8.2. Turning Observations into Verifiable Conclusions

Define per test window:

```text
success_rate           = count_2xx / total_attempts
error_rate             = (count_5xx + count_000 + other_errors) / total_attempts
observed_recovery_time = time_of_stable_success_streak - time_of_trigger_or_restore
```

Always count every attempt, including timeouts and connection errors; counting only received HTTP responses artificially inflates success rates. Recovery durations measured in the lab are **observed values** to compare against agreed SLO/RTO targets; they do not by themselves define service RTO.

Example practice criteria (adjust to real SLOs and request volume):

| Scenario | Expected Criteria | Evidence to Save |
|---|---|---|
| Baseline | All Pods Ready; 30–60 consecutive `200` responses | `get deploy/pod/pdb` output and probe log |
| Delete 1 frontend Pod | Deployment returns to `3/3` within deadline; total client errors measured and explained | Old/new Pod names, replacement duration, error rate, and events |
| Node drain | Drain completes if capacity/PDB permit; Pods run on surviving nodes; node uncordoned | Target node, drain log, PDB before/after, placement, and probe |
| Dependency outage | Client sees errors while frontend stays Ready; after scale-up, steady HTTP `200` resumes | EndpointSlices before/after, proxy logs, and recovery time |

A test can **PASS Kubernetes mechanics** yet **FAIL SLO**. For instance, a Deployment may recreate a Pod in 20 seconds while the client drops 10% of requests in that window; the controller worked properly, yet readiness, termination, spare capacity, or client retries still need improvement.

### 8.3. Drill Report Template

Complete this table for each run, linking logs or dashboards where available:

| Field | Recorded Value |
|---|---|
| Date/time, operator, cluster/context | … |
| Namespace, image version, schedulable worker count | … |
| Scenario and hypothesis | … |
| Pre-test state: `READY`, PDB, EndpointSlices | … |
| Action, target node/Pod, start timestamp | … |
| HTTP `2xx` / `5xx` / `000`, disruption duration | … |
| Events / logs explaining the result | … |
| Recovered state and end timestamp | … |
| PASS / FAIL / INCONCLUSIVE and follow-up actions | … |

Mark **INCONCLUSIVE** if baseline was unready, the probe disconnected because the probe itself was evicted, timestamps were missing, or multiple variables changed at once. Never turn incomplete data into a "zero downtime" claim.

## 9. Common Misconceptions

1. **"With 3 replicas, we always survive losing 1 node."** False if the scheduler placed all three Pods on the same node or surviving nodes lack resources. Replica count, placement, and capacity are three separate requirements.
2. **"PDB protects against every Pod deletion."** False. PDBs govern voluntary evictions; direct Pod deletion, node crashes, and replica scale changes are not blocked the same way.
3. **"If drain is blocked, add `--force`."** False. Read the error message, inspect PDBs, unmanaged Pods, `emptyDir`, and node capacity. Forcing defeats the purpose of the drill.
4. **"A `Ready` Pod proves the API serves properly."** False. The upstream drill shows frontend staying Ready while `GET /` returns `502`. Readiness and synthetic monitoring answer different questions.
5. **"Waiting for Deployment replica counts is enough."** Insufficient. Check HTTP behavior from the client's perspective and record errors during transitions.
6. **"Scaling dependency to 0 is identical to a network outage."** Not quite. That tests having zero backends; latency, packet loss, DNS failures, and network partitions require dedicated fault tools in isolated environments.
7. **"Uncordon moves Pods back to their original node."** No. Uncordon only allows new Pods to schedule there; stable running Pods do not automatically migrate back when the old node recovers.

## 10. Rollback and Cleanup

After each test, prioritize returning nodes and upstream services to normal state. If drain failed or a terminal disconnected, **inspect and uncordon the target node** before ending your session:

```bash
# Run only if a NODE was chosen and still needs uncordoning.
kubectl uncordon "$NODE"
kubectl -n "$NS" scale deployment/dependency-demo --replicas=2
kubectl -n "$NS" scale deployment/frontend-demo --replicas=3
kubectl -n "$NS" rollout status deployment/dependency-demo --timeout=180s
kubectl -n "$NS" rollout status deployment/frontend-demo --timeout=180s
kubectl -n "$NS" get pods,pdb -o wide
kubectl get nodes
```

Once evidence is saved and you confirm this namespace **contains only lab resources**, delete it:

```bash
kubectl delete namespace availability-lab
```

If keeping the namespace to repeat exercises, stop the probe Pod after measuring, and verify PDBs and replica counts before the next run. Never leave a node accidentally in `SchedulingDisabled`.

## 11. Self-Check Questions

1. Why can `kubectl delete pod` succeed while `kubectl drain` is blocked by a PDB, even though both remove one replica?
2. With frontend `replicas: 3`, `minAvailable: 2`, and only 2 Ready Pods right before draining, what is `disruptionsAllowed` typically, and why?
3. If replacement Pods cannot schedule after a drain, which fields help distinguish insufficient resources from taints and affinity?
4. When the dependency scales to 0, why does frontend stay `Ready`? What must change in readiness design or monitoring if the upstream is critical?
5. Why must the measurement client be isolated from the drained node, and why is `kubectl rollout status` alone insufficient to claim SLO compliance?

**Expected outcomes:** learners execute three controlled disruption types, demonstrate how Kubernetes converges toward desired state, identify the gap between healthy Pods and available services, and produce a report showing **what actually happened** from the client perspective. This forms the basis for evaluating replicas, placement, PDBs, graceful shutdown, timeouts/retries, and spare capacity before putting workloads into operation.
