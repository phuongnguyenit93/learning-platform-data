# Simulating Pod Failures, Lost Endpoints, and Draining Nodes with PDB

> **Chapter:** Hands-on Lab
>
> **Objective:** On a test Kubernetes environment, create a Deployment, Service, and PodDisruptionBudget (PDB); intentionally trigger readiness and liveness failures; observe changes across Pods, EndpointSlices, and the Service; then exercise the Eviction API and, **strictly on a lab-dedicated cluster/node**, drain a node to verify disruption budgets.
>
> **Principle:** This lab performs deliberate fault mutations. Never run it on production, shared clusters, or nodes hosting other people's workloads. `cordon`, `drain`, and `delete` commands are bounded by the safety gates specified in each section.

## 1. Scenario and Target Outcomes

You operate a three-replica web service `web-demo` on Kubernetes. A real app might use Java/Spring Boot, but to keep this lab independent of Java source code, we use a lightweight NGINX container with two switch files simulating probes:

- `/tmp/ready` exists: readiness probe succeeds, Pod can be a Ready endpoint.
- Delete `/tmp/ready`: container keeps running, yet Pod turns NotReady and is excluded from Ready Service endpoints.
- `/tmp/live` exists: liveness probe succeeds.
- Delete `/tmp/live`: liveness probe fails past threshold; kubelet restarts the container, and the startup command recreates both files.
- PDB `minAvailable: 2`: with all three Pods healthy, budget typically allows one voluntary eviction; with only two Pods healthy, evicting an additional **healthy Pod** is blocked.

Scenarios you will run:

1. Make **one Pod NotReady**, watching EndpointSlices and PDB budget drop.
2. Make **all three Pods NotReady**, observing zero Ready Service backends, then recover.
3. Trigger a **liveness failure**, observing a container restart rather than new Pod creation.
4. Inspect and test **PDB with the Eviction API** against a lab Pod without touching other nodes.
5. Optional: **cordon/drain one worker node** in a dedicated cluster; watch PDB block and then allow eviction, followed by `uncordon`.

### 1.1. Learning Outcomes

After completing this lab, you must be able to distinguish:

| Concept | Observable behavior |
|---|---|
| Pod Running | Process/container is running; **does not guarantee Pod Ready** |
| Pod Ready | Pod passes readiness conditions and can receive Service traffic per EndpointSlice |
| EndpointSlice | List of Service backends with `ready`, `serving`, and `terminating` conditions |
| Liveness probe | Detects containers needing restart; not an endpoint-selection mechanism |
| Readiness probe | Controls whether a Pod is eligible to receive new Service traffic |
| ReplicaSet/Deployment | Maintains desired Pod count, creating a new Pod when an old one is deleted |
| PDB | Caps **voluntary evictions** via the Eviction API |
| `kubectl drain` | Cordons a node and uses eviction to relocate evictable Pods off the node |
| `kubectl delete pod` | Direct deletion that **does not honor PDB budgets like the Eviction API** |
| `kubectl uncordon` | Allows the scheduler to place new workloads back onto the node |

No single `kubectl get` output proves a service is actually available. You must connect **Pod conditions → EndpointSlice → PDB → Service traffic → real client outcome**.

## 2. Lab Model and Safety Boundaries

~~~mermaid
flowchart TB
    U["Client in lab namespace"] --> S["Service web-demo<br/>ClusterIP"]
    S --> ES["EndpointSlice<br/>selects Ready Pods"]
    ES --> A["Pod web-demo-A<br/>readiness/liveness"]
    ES --> B["Pod web-demo-B<br/>readiness/liveness"]
    ES --> C["Pod web-demo-C<br/>readiness/liveness"]
    D["Deployment replicas=3"] --> R["ReplicaSet"]
    R --> A
    R --> B
    R --> C
    P["PDB minAvailable=2"] -.-> E["Eviction API"]
    E --> A
    E --> B
    E --> C
    K["kubelet on node"] --> A
    K --> B
    K --> C
~~~

**Note:** PDB governs **eviction** decisions via the Eviction API, not readiness or liveness controllers. Service and EndpointSlice manage routing; PDB does not directly create or edit endpoints.

### 2.1. Practice Tiers

| Tier | Actions | Impact | Suitable environment |
|---|---|---|---|
| A — Mandatory | Create namespace, Deployment, Service, PDB; read objects | Only new lab resources | Approved sandbox cluster |
| B — Mandatory | Delete/recreate readiness file, trigger liveness failure | Only lab Pods | Approved sandbox cluster |
| C — Controlled | Send Eviction API request for a lab Pod | Lab Pod may be deleted/recreated; PDB may reject | Sandbox cluster with `pods/eviction` permission |
| D — Optional advanced | `cordon`/`drain`/`uncordon` one worker node | **Affects all workloads on target node** | Dedicated cluster/node only, independently verified |

**Skip Tier D on shared clusters, org-managed node pools, control-plane nodes, or nodes hosting application data to keep.** You still achieve all PDB objectives in Tier C.

### 2.2. Minimum Requirements

- `kubectl` access to a practice cluster.
- Account permissions to create namespaces, Deployments, Services, and PDBs in the lab cluster.
- Cluster supports `policy/v1` for PDBs, `apps/v1` for Deployments, and EndpointSlices.
- Ability to pull `nginx:stable-alpine` or an environment-approved NGINX Alpine image.
- At least one node able to schedule three lab Pods at the requested resources.
- If running Tier D: **at least two Ready worker nodes with sufficient capacity**, a dedicated lab target node, and no unrelated protected app Pods on it.

This guide uses **Bash/sh** syntax for variables and loops. On PowerShell, adjust variable assignment and quoting or run commands with explicit resource names. Never copy lines containing `<PLACEHOLDER>` verbatim without substituting real values.

### 2.3. What Never to Do in This Lab

- Never `kubectl drain` control-plane nodes, shared nodes, or nodes running production apps.
- Never pass `--force`, `--disable-eviction`, or `--grace-period=0` to bypass a PDB.
- Never delete a PDB just to make `drain` "succeed."
- Never delete Deployments, Services, or ConfigMaps in non-lab namespaces.
- Never induce cluster-wide network outages, modify CNI, or restart kubelet.
- Never run heavy load against the API server, Ingress, or storage backends.
- Never delete the Namespace before uncordoning cordoned nodes or completing impact checks.

## 3. Inspecting the Environment Before Setup

Pick a dedicated namespace name. In the examples below:

~~~bash
NS=lab-k8s-resilience-010

kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl api-resources --api-group=policy
kubectl api-resources --api-group=discovery.k8s.io
~~~

Inspect context and node list **before running any write commands**. If the context points to production/shared or you are unsure which cluster you are targeting, stop.

Check minimum permissions:

~~~bash
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n "$NS"
kubectl auth can-i create services -n "$NS"
kubectl auth can-i create poddisruptionbudgets -n "$NS"
kubectl auth can-i get endpointslices -n "$NS"
~~~

`can-i` may return `no` because the namespace does not exist yet or RBAC restricts it intentionally. Never attempt to bypass RBAC; use a pre-provisioned sandbox namespace and adapt manifests if required by policy.

**Namespace creation is typically cluster-scoped.** If unavailable, an administrator can pre-create the lab namespace and restrict you to operations inside it. In that case, omit applying/deleting the Namespace section in YAML.

### 3.1. Check If the Namespace Already Exists

~~~bash
kubectl get namespace "$NS"
~~~

If the namespace already exists and was not created by you for this lab, **do not use or delete it**. Pick a different dedicated namespace name across all manifests and commands. This is especially critical because final cleanup deletes everything inside the namespace.

## 4. Creating the Full Drill Manifest

Save the content below as `lab-resilience.yaml` on your lab workstation:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-k8s-resilience-010
  labels:
    purpose: kubernetes-resilience-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: lab-k8s-resilience-010
spec:
  replicas: 3
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web-demo
      lab: resilience-010
  template:
    metadata:
      labels:
        app: web-demo
        lab: resilience-010
    spec:
      terminationGracePeriodSeconds: 20
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: web-demo
              lab: resilience-010
      containers:
        - name: nginx
          image: nginx:stable-alpine
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-ec"]
          args:
            - |
              touch /tmp/ready /tmp/live
              exec nginx -g 'daemon off;'
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -ec
                - test -f /tmp/ready
            periodSeconds: 3
            timeoutSeconds: 2
            successThreshold: 1
            failureThreshold: 2
          livenessProbe:
            exec:
              command:
                - /bin/sh
                - -ec
                - test -f /tmp/live
            initialDelaySeconds: 8
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
  namespace: lab-k8s-resilience-010
spec:
  type: ClusterIP
  selector:
    app: web-demo
    lab: resilience-010
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-demo-pdb
  namespace: lab-k8s-resilience-010
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web-demo
      lab: resilience-010
~~~

### 4.1. Why These Settings?

| Component | Configuration purpose |
|---|---|
| Dedicated namespace | Bounds resource scope for observation and cleanup |
| Deployment 3 replicas | Enough copies to see one Pod fail while PDB preserves two healthy Pods |
| `maxSurge: 1`, `maxUnavailable: 0` | Lets rollouts create a new Pod before removing available replicas when capacity allows |
| Labels `app` and `lab` | Used consistently across Deployment selector, Service, and PDB |
| `topologySpreadConstraints` | Encourages spreading Pods across hostnames on multi-node clusters |
| `ScheduleAnyway` | Avoids requiring multiple nodes for Tiers A–C |
| File-based liveness/readiness | Simulates two distinct failure modes without editing images or app code |
| NGINX Alpine image | Includes a shell and basic utilities for creating/removing marker files |
| ClusterIP Service | Observes internal routing without exposing a public LoadBalancer |
| PDB `minAvailable: 2` | Allows at most one voluntary disruption while three Pods are healthy |

**Scheduling note:** `ScheduleAnyway` is a soft preference and does not guarantee each Pod lands on a separate node. On a single-node cluster, all three Pods run on that node. Before running the drain drill, check actual node placement and prerequisites in Section 13 rather than assuming from the manifest.

**Storage note:** `/tmp/ready` and `/tmp/live` are merely test switches inside the container's writable layer, not business data. When a container restarts, its startup command recreates both files, allowing you to observe recovery.

### 4.2. Validate Structure Before Applying

~~~bash
kubectl apply --dry-run=client -f lab-resilience.yaml
~~~

`--dry-run=client` checks local syntax at the `kubectl` level and does not guarantee admission, quotas, registry access, images, or scheduling will pass. If permitted and supported, use `--dry-run=server` to validate against the API without persisting objects, noting admission webhooks may also participate.

### 4.3. Deploy and Wait for Steady State

~~~bash
kubectl apply -f lab-resilience.yaml

kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get deployment web-demo
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get service web-demo
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Expected: Deployment `READY 3/3`, three Running/Ready Pods, Service has a ClusterIP, and PDB shows `ALLOWED DISRUPTIONS` equal to 1 once everything converges.

If images fail to pull, Pods stay Pending, or PDB stays at 0 before all three Pods are Ready, **do not inject faults yet**. Inspect:

~~~bash
kubectl -n "$NS" describe deployment web-demo
kubectl -n "$NS" get pods -l app=web-demo
kubectl -n "$NS" get events --sort-by=.lastTimestamp
~~~

Illustrative budget numbers in this lab depend on actually healthy Pods, not merely `replicas: 3`.

## 5. Capturing Initial State: Pods, EndpointSlice, PDB

### 5.1. Pod List and Node Placement

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pods -l app=web-demo \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,IP:.status.podIP,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount'
~~~

The second output neatly aligns Pod name, node, IP, container Ready state, and restart count. If `custom-columns` formatting differs on your shell/kubectl version, fall back to `-o wide` and `-o yaml`.

Record:

- Each Pod's name.
- Pod UID and Pod IP.
- Node hosting each Pod.
- Container `restartCount` for each Pod.
- Current `Ready` condition.

Select one lab Pod to mutate:

~~~bash
kubectl -n "$NS" get pods -l app=web-demo
POD=<WEB_DEMO_POD_NAME>
kubectl -n "$NS" get pod "$POD" -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n "$NS" get pod "$POD" -o jsonpath='{.status.podIP}{"\n"}'
~~~

Replace `<WEB_DEMO_POD_NAME>` with an actual name (e.g., starting with `web-demo-`); never pick a Pod belonging to another workload.

### 5.2. Inspect EndpointSlice

~~~bash
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo

kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
~~~

Look for:

~~~yaml
endpoints:
  - addresses:
      - 10.244.1.23
    conditions:
      ready: true
    targetRef:
      kind: Pod
      name: web-demo-example
~~~

The snippet above is illustrative; IPs, Pod names, condition fields, and EndpointSlice ordering on your cluster will differ. A Service can have multiple EndpointSlices, and `endpoints[].conditions` may also report `serving` and `terminating` where supported.

What to verify: **three ready Pod addresses** shown via endpoints with `conditions.ready: true` after controllers and routing converge.

### 5.3. Inspect PDB Budget

~~~bash
kubectl -n "$NS" describe pdb web-demo-pdb
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Key `status` fields to watch:

| PDB field | Meaning |
|---|---|
| `currentHealthy` | Number of Pods counted healthy per PDB criteria |
| `desiredHealthy` | Minimum healthy Pods required by config |
| `expectedPods` | Total Pods tracked by the PDB per controller and selector |
| `disruptionsAllowed` | Number of voluntary disruptions currently allowed by PDB calculation |
| `observedGeneration` | PDB generation reflected by current status |
| `disruptedPods` | Pods whose eviction was accepted and are awaiting termination in applicable cases |

In steady state with three Ready Pods and `minAvailable: 2`:

~~~text
expectedPods:       3
currentHealthy:     3
desiredHealthy:     2
disruptionsAllowed: 1
~~~

**This is expected once the controller updates status**, not instantaneously after every command. PDB, kubelet, and EndpointSlice controllers converge with slight delays.

### 5.4. Understanding the Baseline Formula

In simple lab conditions with no in-flight evictions:

~~~text
disruptionsAllowed ≈ max(0, currentHealthy - desiredHealthy)

3 healthy - 2 desired = 1 allowed
2 healthy - 2 desired = 0 allowed
1 healthy - 2 desired = 0 allowed
~~~

This intuitive formula **does not replace the PDB controller's real algorithm**. The system also factors in pending disrupted Pods, `unhealthyPodEvictionPolicy`, owner/controller replica counts, and convergence states. Always read `PDB.status.disruptionsAllowed` directly during incident analysis.

## 6. Drill 1 — One Pod Loses Readiness

### 6.1. Objective

Keep one container Running while making its Pod NotReady, then observe:

- Deployment stays at `replicas=3`, without creating a fourth Pod just because one Pod is NotReady.
- EndpointSlice keeps the endpoint listed or updates its conditions, yet **the NotReady Pod is excluded from Ready backends**.
- PDB `currentHealthy` drops from 3 to 2; `disruptionsAllowed` drops from 1 to 0.
- Liveness keeps passing, so the container **is not restarted** solely due to readiness failure.

### 6.2. Trigger Readiness Failure on the Chosen Lab Pod

Verify the selected Pod:

~~~bash
kubectl -n "$NS" get pod "$POD" -o wide
kubectl -n "$NS" exec "$POD" -c nginx -- ls -l /tmp/ready /tmp/live
~~~

Remove **only** the readiness switch:

~~~bash
kubectl -n "$NS" exec "$POD" -c nginx -- rm /tmp/ready
~~~

Do not remove `/tmp/live` here. After roughly two failed probes, the Pod should transition to NotReady.

Observe:

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" describe pod "$POD"
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
~~~

Match Pod IP and `targetRef.name` inside the EndpointSlice: the NotReady Pod may still appear in the EndpointSlice with `ready: false`; **do not assume "lost endpoint" always means the entry disappears completely from EndpointSlice**.

### 6.3. Expected Outcomes

| Metric | Before fault | After one Pod NotReady, converged |
|---|---|---|
| Deployment desired replicas | 3 | 3 |
| Existing Pod count | 3 | Usually still 3 |
| Ready Pods | 3 | 2 |
| Ready Service endpoints | 3 | 2 |
| PDB `currentHealthy` | 3 | 2 |
| PDB `desiredHealthy` | 2 | 2 |
| PDB `disruptionsAllowed` | 1 | 0 |
| Failed Pod restart count | Unchanged | Usually unchanged |

**Why doesn't a new Pod appear automatically?** ReplicaSets maintain **existing Pod count** per desired replicas rather than spawning replacements for a running NotReady Pod. Readiness signals traffic eligibility, whereas liveness triggers container restarts.

### 6.4. Restore Readiness

~~~bash
kubectl -n "$NS" exec "$POD" -c nginx -- touch /tmp/ready

kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pods -l app=web-demo
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Expected: three Ready Pods, `disruptionsAllowed=1` once PDB updates.

If not recovered, check probe Events, node health, nginx process, selectors, and file contents. Do not move on to node draining while PDB remains 0 without knowing why.

## 7. Drill 2 — Losing All Ready Backends of a Service

### 7.1. Why Practice This Scenario?

A Service existing with a ClusterIP does not guarantee it can serve traffic. If every Pod behind a Service becomes NotReady, clients hit connection errors, timeouts, or failed responses depending on the dataplane.

The goal is to intentionally create **0 Ready endpoints** inside the lab namespace and then recover. This clarifies the difference between:

- `Service object exists` vs. `Service has Ready backends`.
- `Pod Running` vs. `Pod receiving traffic`.
- `PDB budget exhausted` vs. `Service outage`.

### 7.2. Confirm This Is Strictly the Lab Service

~~~bash
kubectl -n "$NS" get service web-demo -o yaml
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pdb web-demo-pdb
~~~

All three Pods must carry both `app=web-demo` and `lab=resilience-010`. Never run a file-deletion loop selecting only `app` if the lab cluster hosts other workloads sharing that label; the loop below specifies both labels.

### 7.3. Make All Three Pods NotReady

~~~bash
for p in $(kubectl -n "$NS" get pods \
  -l app=web-demo,lab=resilience-010 \
  -o jsonpath='{.items[*].metadata.name}'); do
  kubectl -n "$NS" exec "$p" -c nginx -- rm -f /tmp/ready
done
~~~

In Bash/sh, this loop targets **only Pods matching both labels**. If a Pod was replaced or `exec` fails mid-loop, re-list Pods and handle individually rather than assuming all succeeded.

Once readiness probes converge:

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get service web-demo
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Expected:

~~~text
Pod Ready:               0/3
Service endpoints Ready: 0
PDB currentHealthy:      0
PDB desiredHealthy:      2
PDB disruptionsAllowed:  0
~~~

Notice: NGINX containers stay Running because `/tmp/live` was untouched. **Zero Ready endpoints is an availability outage even while Pod and Service objects still exist.**

### 7.4. Test from an In-Cluster Client

If your NGINX Alpine image includes BusyBox `wget`, a quick check is exec'ing from one of the still-Running `web-demo` Pods:

~~~bash
kubectl -n "$NS" exec "$POD" -c nginx -- \
  wget -T 3 -qO- http://web-demo/
~~~

With 0 Ready endpoints, requests to `web-demo` have no serving backends, though exact errors vary—connection refused, timeout, or another proxy/network-stack error. `kubectl exec` into a NotReady Pod still works as long as the container runs and kubelet/API can execute into it.

**Do not use `kubectl port-forward svc/web-demo` as sole proof** of EndpointSlice routing: port-forward selects a Pod differently from normal in-cluster Service traffic and can behave differently for NotReady Pods.

If the image lacks `wget`, spin up a temporary client Pod in the lab namespace using an approved image; remove that client Pod before the node-drain drill because unmanaged Pods can cause `drain` to reject.

### 7.5. Recover Sequentially to Observe Convergence

Recover one Pod first:

~~~bash
kubectl -n "$NS" exec "$POD" -c nginx -- touch /tmp/ready
kubectl -n "$NS" get pods -l app=web-demo
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Expect roughly one Ready endpoint after convergence, yet `disruptionsAllowed=0` because PDB still requires at least two healthy Pods.

Recover the remaining Pods:

~~~bash
for p in $(kubectl -n "$NS" get pods \
  -l app=web-demo,lab=resilience-010 \
  -o jsonpath='{.items[*].metadata.name}'); do
  kubectl -n "$NS" exec "$p" -c nginx -- touch /tmp/ready
done

kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Do not proceed until Ready Pods return to 3 and PDB converges. If the Service still lacks Ready endpoints after Pods turn Ready, check the Service selector and EndpointSlice labels/controller before blaming PDB.

## 8. Drill 3 — Liveness Failure Causes Container Restart

### 8.1. Objective and Boundaries

Liveness probes check whether a container remains healthy enough to keep running. When it fails past threshold, kubelet terminates and restarts the container per the Pod's restart policy. In this lab, deleting `/tmp/live` triggers that failure.

Contrast with readiness:

- Readiness fails → Pod removed from Ready routing; container does not necessarily restart.
- Liveness fails → kubelet restarts the **container**; Pod UID normally stays unchanged.
- Pod deleted/evicted → ReplicaSet creates a **new Pod with a new UID** as needed to preserve replicas.

### 8.2. Record State Before Injecting the Fault

~~~bash
kubectl -n "$NS" get pod "$POD" -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl -n "$NS" describe pod "$POD"
~~~

Ensure the Pod is Ready and not one deleted in an earlier step. If `$POD` no longer exists, grab a fresh Pod name from `get pods`.

### 8.3. Trigger Liveness Failure

~~~bash
kubectl -n "$NS" exec "$POD" -c nginx -- rm /tmp/live
~~~

Per lab settings, after two failed liveness probes ~5 seconds apart, kubelet restarts the container. Allow enough time for probing and termination; do not force-kill the process.

Observe:

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -w
~~~

Press `Ctrl+C` to exit watch. Then:

~~~bash
kubectl -n "$NS" get pod "$POD" -o wide
kubectl -n "$NS" describe pod "$POD"
kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Expected:

1. Events show liveness probe failed / kubelet restarting container (if Events are still retained).
2. Container restart count increments.
3. Pod UID normally **stays unchanged**, because the container restarted inside the same Pod.
4. Startup command recreates `/tmp/live` and `/tmp/ready`, bringing the Pod back to Ready.
5. During the restart, the Service loses one Ready endpoint and PDB budget temporarily drops.

**PDB does not block liveness restarts.** They are not voluntary evictions via the Eviction API.

### 8.4. If No Restart Occurs

Check:

- Did the command run in the `nginx` container of the right Pod?
- Does the live Pod spec contain the `exec test -f /tmp/live` probe?
- Did another process recreate `/tmp/live` before probes failed?
- Was probing blocked by a terminating container or unhealthy node?
- Did kubelet log any probe-failed Events?

If the Pod stays unready after several restarts, read `kubectl describe pod` and container logs; never bump `failureThreshold` or manually delete the Pod before understanding the root cause.

## 9. Three Fault Types You Must Not Conflate

| Event | What changes? | Responsible controller | Blocked by PDB? |
|---|---|---|---|
| Delete `/tmp/ready` | Pod Ready turns False; EndpointSlice updates | Kubelet, EndpointSlice controller | Does not block readiness failure |
| Delete `/tmp/live` | Container may restart; Pod UID stays same | Kubelet | Does not block liveness restart |
| Direct `kubectl delete pod` | Pod deleted; ReplicaSet creates replacement Pod | Kubelet, ReplicaSet/Deployment | Does not protect direct DELETE like Eviction API |
| Eviction API | Pod evicted if budget/policy permits | API/PDB + kubelet/controller | **Yes**, for requests subject to PDB |
| `kubectl drain` | Node unschedulable, Pods evicted per policy | kubectl, Eviction API, controllers | **Yes**, except bypass flags banned in this lab |
| Node crash / power loss | Pods/processes vanish unexpectedly | Node controller/kubelet where possible | Cannot prevent unplanned outages |

Thus, PDB and readiness serve **two distinct purposes**. Readiness protects routing from Services to ready backends; PDB protects minimum availability during coordinated maintenance operations. Neither replaces backups, HA topology, or idempotent transactions.

## 10. PodDisruptionBudget: Math and Limits

### 10.1. Why `minAvailable=2`?

With three initial Pods:

~~~text
Desired total Pods:      3
PDB minAvailable:        2
Budget when 3 Ready:     1 eviction
Budget when 2 Ready:     0 evictions
Budget when 1 Ready:     0 evictions
~~~

If you require zero downtime when an entire node fails, PDB alone is insufficient. You need replicas spread across failure domains, spare capacity, accurate readiness, and proper routing/connection draining.

### 10.2. PDB Protects Voluntary Evictions

Typical cases where PDB applies:

- `kubectl drain` using the Eviction API.
- Node maintenance tools calling the Eviction API to clear workloads from a node.
- Managed cluster maintenance workflows designed to respect PDBs.

Cases where PDB **does not guarantee protection**:

- Node power loss or kernel panic.
- Container OOMKilled or liveness probe failures.
- Direct Pod deletion bypassing the Eviction API.
- Direct scale-down via Deployment/ReplicaSet controllers.
- Deployment rolling updates governed by Deployment strategy (PDB does not directly cap rollout Pod replacements).
- Loss of data in `emptyDir` or local PVs upon Pod/node failure.

To bound Deployment updates, tune `strategy.rollingUpdate.maxUnavailable` and `maxSurge`. To bound voluntary evictions, configure PDB. Design both to work together without confusing them.

### 10.3. PDB `minAvailable` vs. `maxUnavailable`

A PDB specifies **one or the other**:

~~~yaml
spec:
  minAvailable: 2
~~~

or:

~~~yaml
spec:
  maxUnavailable: 1
~~~

Never specify both in the same PDB. For controller-managed workloads with known replica counts, `maxUnavailable: 1` states how many Pods may be voluntarily disrupted per PDB controller rules, whereas `minAvailable: 2` emphasizes how many healthy Pods must remain. When using percentages, rounding can behave non-intuitively—always verify live status.

### 10.4. Unhealthy Pod Eviction Policy

Some Kubernetes versions support `spec.unhealthyPodEvictionPolicy` with values such as:

- `IfHealthyBudget`: default behavior in supported contexts; evicting an unhealthy Pod still depends on whether the app satisfies its healthy Pod budget.
- `AlwaysAllow`: allows evicting a Running-but-unhealthy Pod even when budget is exhausted, preventing broken Pods from blocking node drains.

This lab **leaves this field unset** to rely on cluster defaults. If NotReady Pods block a drain in production, never enable `AlwaysAllow` unconditionally; verify whether the unhealthy Pod holds state, whether its controller can recreate it, and whether storage binds it to the node.

**Important drill detail:** to prove a PDB denies eviction when `disruptionsAllowed=0`, target one of the remaining **healthy** Pods rather than relying on unhealthy Pod eviction behavior, which varies by policy.

## 11. Drill 4 — Testing the Eviction API Directly Inside the Lab Namespace

Skip this section if your account lacks `create pods/eviction` permission. It lets you observe PDB behavior **without cordoning or draining a node**.

### 11.1. Check Permissions

~~~bash
kubectl auth can-i create pods/eviction -n "$NS"
kubectl -n "$NS" get pdb web-demo-pdb
kubectl -n "$NS" get pods -l app=web-demo -o wide
~~~

If unauthorized, skip Section 11; never request `cluster-admin` just to test eviction.

### 11.2. Restore 3 Ready Pods, Then Make One Pod NotReady

First ensure all Pods are Ready using the loop from Section 7.5 and wait for PDB `disruptionsAllowed=1`.

Next pick two **different Pods**:

- `UNREADY_POD`: the Pod whose readiness you will break.
- `HEALTHY_POD`: a Pod remaining Ready, targeted by the Eviction API.

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
UNREADY_POD=<POD_NAME_1>
HEALTHY_POD=<POD_NAME_2>

kubectl -n "$NS" exec "$UNREADY_POD" -c nginx -- rm /tmp/ready
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Wait until `currentHealthy=2` and `disruptionsAllowed=0` before attempting eviction. Do not test prematurely before convergence.

### 11.3. Submit Eviction API Request for the Healthy Pod

Save `lab-eviction.json`, replacing `<POD_NAME_2>` with the actual `HEALTHY_POD` name:

~~~json
{
  "apiVersion": "policy/v1",
  "kind": "Eviction",
  "metadata": {
    "name": "<POD_NAME_2>",
    "namespace": "lab-k8s-resilience-010"
  }
}
~~~

Send the request to the **lab Pod's** eviction subresource:

~~~bash
kubectl create --raw \
  "/api/v1/namespaces/lab-k8s-resilience-010/pods/$HEALTHY_POD/eviction" \
  -f lab-eviction.json
~~~

This is a real mutating request; run only after confirming Pod name and namespace. When PDB shows `disruptionsAllowed=0` and the target Pod is healthy, the API should reject eviction—typically returning **HTTP 429 Too Many Requests** or a PodDisruptionBudget error message.

**Exact wording varies by cluster.** If eviction unexpectedly succeeded, immediately check whether PDB had converged prior to the request, whether the PDB selector matches the Pod, active policy settings, and permissions. Never loop eviction calls to generate load.

### 11.4. Recover and Test a Valid Eviction

~~~bash
kubectl -n "$NS" exec "$UNREADY_POD" -c nginx -- touch /tmp/ready
kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Once all Pods are healthy and `disruptionsAllowed=1`, you can retry the eviction request against an existing Ready Pod **only if you intend for that lab Pod to be deleted and recreated**.

After a successful eviction:

- The old Pod begins terminating.
- ReplicaSet creates a replacement Pod with a new name and UID.
- `currentHealthy` may dip temporarily.
- Once the new Pod becomes Ready and PDB converges, budget returns to 1.

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -w
kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pdb web-demo-pdb
~~~

Press `Ctrl+C` to end watch. Since the old Pod was deleted, `$HEALTHY_POD` is now stale; pick a fresh Pod name before subsequent actions.

### 11.5. Contrasting with `kubectl delete pod`

If you substitute the Eviction API call with:

~~~bash
kubectl -n "$NS" delete pod <LAB_POD_NAME>
~~~

direct DELETE **does not honor PDB budgets like the Eviction API**. Mentioned for conceptual clarity—never run this to "bypass" a PDB on real clusters. The controller recreates a Pod, yet there is still a window with fewer than two healthy Pods.

The purpose of PDB is enabling **proactive maintenance tools** to cooperate with availability goals, not blocking every possible deletion mechanism.

## 12. Before Draining a Node: Mandatory Safety Gates

`kubectl drain <NODE>` affects **every evictable Pod on that node**, not just Pods in your lab namespace. Thus this section requires a **cluster or worker node dedicated exclusively to this drill**.

### 12.1. GO/NO-GO Gate Checklist

Proceed only if **every** condition below is true:

- [ ] This is a disruptable sandbox cluster, not shared production/staging.
- [ ] You have permission and assignment to maintain the target node.
- [ ] At least **two Ready worker nodes** exist, with remaining nodes holding sufficient CPU/RAM/ephemeral storage.
- [ ] The target node is a **worker**, hosting no static Pods, control-plane components, or etcd members.
- [ ] Pods on the node consist strictly of relocatable lab workloads and evaluated system DaemonSets.
- [ ] No StatefulSets, local PVs, critical Jobs, unmanaged Pods, or stateful data reside on the node.
- [ ] All `web-demo` Pods are Ready and PDB `disruptionsAllowed=1`.
- [ ] You have `uncordon` permission and ability to recover if drain times out.
- [ ] Someone is actively monitoring Service/Pods/PDB/Node during and after drain.

**Any single unmet check → NO-GO.** Skip node draining and use the namespace-scoped Eviction API in Section 11 instead.

### 12.2. Inventory the Node—Never Guess

~~~bash
kubectl get nodes -o wide
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl get pdb -A
~~~

Select a verified lab-dedicated node hosting at least one `web-demo` Pod:

~~~bash
DRAIN_NODE=<LAB_DEDICATED_WORKER_NODE>

kubectl get node "$DRAIN_NODE" -o wide
kubectl describe node "$DRAIN_NODE"
kubectl get pods -A \
  --field-selector spec.nodeName="$DRAIN_NODE" -o wide
~~~

Inspect **every Pod on that node**, not just lab Pods. If you see CoreDNS, metrics-server, ingress controllers, databases, operators, or other protected workloads, stop. A `Ready` node is not automatically safe to drain.

### 12.3. Assess Capacity and Topology

~~~bash
kubectl get nodes -o wide
kubectl -n "$NS" describe deployment web-demo
kubectl -n "$NS" get pods -l app=web-demo -o wide
~~~

If only one schedulable worker exists in the cluster, cordoning leaves nowhere for replacement Pods to land. PDB budget drops to 0 and drain stalls forever. Add nodes, free capacity, or skip the drain drill—never pass `--force` to override capacity shortages.

### 12.4. When Drain Cannot Empty a Node

Certain Pods are meant to remain on nodes:

- **DaemonSet Pods** (CNI, CSI, logging...) are normally skipped by `kubectl drain` when `--ignore-daemonsets` is passed.
- **Static Pods / mirror Pods** cannot be moved/deleted via the Eviction API from `kubectl drain`.
- Pods with `emptyDir` prompt drain to require `--delete-emptydir-data`, acknowledging local data loss—never pass this flag without evaluating data.
- Unmanaged Pods (lacking a controller) cause drain to abort; never add `--force` blindly.
- Local PVs may prevent replacement Pods from scheduling on other nodes.

In Section 4's `web-demo` manifest, **no `emptyDir` is declared**. The test switch files live in the container writable layer and are disposable on Pod replacement. If any other Pod on the node uses `emptyDir`, return to the inventory check—never pass flags to wipe ephemeral data just to clear errors.

## 13. Drill 5 — Node Drain Blocked by PDB, Then Permitted

**Run this section only if every check in Section 12 passed.** Run two passes: draining while PDB has zero budget, then draining after restoring healthy replicas.

### 13.1. Make Exactly One Pod Outside the Target Node NotReady

Setup:

- Node A (drain target) holds at least one **healthy** `web-demo` Pod.
- Node B (not A) holds one `web-demo` Pod turned **NotReady**.
- With two healthy Pods left, PDB `minAvailable: 2` sets `disruptionsAllowed=0`.
- Draining Node A tries to evict a healthy Pod and is blocked/delayed by PDB.

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
DRAIN_NODE=<LAB_DEDICATED_WORKER_NODE>
UNREADY_POD=<WEB_DEMO_POD_ON_OTHER_NODE>
~~~

**Crucial:** verify `UNREADY_POD` is on a different node from `DRAIN_NODE`. Making a Pod on the drained node NotReady may behave differently depending on unhealthy-Pod eviction policy.

~~~bash
kubectl -n "$NS" get pod "$UNREADY_POD" -o wide
kubectl get pods -A \
  --field-selector spec.nodeName="$DRAIN_NODE" -o wide
~~~

If no `web-demo` Pod resides on another node, skip this branch and use Section 11's Eviction API to test PDB without draining.

### 13.2. Make One Pod Unhealthy

~~~bash
kubectl -n "$NS" exec "$UNREADY_POD" -c nginx -- rm /tmp/ready

kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Wait for status to converge to:

~~~text
currentHealthy: 2
desiredHealthy: 2
disruptionsAllowed: 0
~~~

### 13.3. Cordon the Target Node

~~~bash
kubectl cordon "$DRAIN_NODE"
kubectl get node "$DRAIN_NODE"
~~~

The node shows `SchedulingDisabled` while likely staying `Ready`. **Cordon only prevents the scheduler from placing new normal Pods onto the node; it does not evict existing Pods** and does not replace draining.

### 13.4. Attempt Drain with a Short Timeout

~~~bash
kubectl drain "$DRAIN_NODE" \
  --ignore-daemonsets \
  --timeout=30s
~~~

Assuming only inventoried lab Pods and DaemonSets reside on the node, a healthy `web-demo` Pod cannot be evicted because PDB budget is exhausted. The command retries until `--timeout` expires.

**Do not treat a timeout error alone as proof that PDB blocked it:** drains can also stall on unmanaged Pods, local storage, API/webhook errors, or unresponsive nodes. Read the exact output and verify PDB status:

~~~bash
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl get pods -A \
  --field-selector spec.nodeName="$DRAIN_NODE" -o wide
~~~

If drain evicted any other Pod, record the real impact. **Drain is not a transactional operation with rollback**; the node remains cordoned and some Pods may have already moved even if the command returned an error.

### 13.5. Restore Readiness and Re-Run Drain

~~~bash
kubectl -n "$NS" exec "$UNREADY_POD" -c nginx -- touch /tmp/ready

kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
~~~

Wait for three healthy Pods and `disruptionsAllowed=1`. If `UNREADY_POD` was deleted/replaced, do not exec into the old name; inspect current Pods first.

Once conditions are met:

~~~bash
kubectl drain "$DRAIN_NODE" \
  --ignore-daemonsets \
  --timeout=10m
~~~

Expected on a lab cluster with sufficient capacity:

1. Eviction API allows healthy Pods to be evicted one by one within budget.
2. Deployment/ReplicaSet creates replacement Pods.
3. Scheduler places replacement Pods onto workers **other than the cordoned node**.
4. As new Pods turn Ready, PDB budget recovers, permitting subsequent evictions.
5. Drain finishes once all evictable Pods have left the node.

If the node held only one `web-demo` Pod and enough healthy replicas existed, drain finishes quickly. If multiple `web-demo` Pods lived on that node, PDB serializes evictions as replacements become Ready.

**Never pass `--disable-eviction` or `--force` if blocked.** Doing so defeats the PDB drill and endangers other workloads.

### 13.6. Inspect New Pods and Node State

~~~bash
kubectl get node "$DRAIN_NODE"
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pdb web-demo-pdb
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
kubectl get pods -A \
  --field-selector spec.nodeName="$DRAIN_NODE" -o wide
~~~

Expected: node remains `SchedulingDisabled`; new `web-demo` Pods run on remaining schedulable nodes; Service regains three Ready endpoints after convergence. DaemonSet Pods remain on the drained node because `--ignore-daemonsets` **does not delete them**.

### 13.7. Finish Maintenance and Uncordon

**Uncordon only when the node is truly Ready and approved to accept workloads.** In a lab without node reboots, scheduling can resume once node health is verified:

~~~bash
kubectl get node "$DRAIN_NODE" -o wide
kubectl uncordon "$DRAIN_NODE"
kubectl get node "$DRAIN_NODE" -o wide
~~~

Expected: node clears `SchedulingDisabled`. Relocated Pods **do not automatically move back**; Kubernetes does not rebalance running Pods merely because a node was uncordoned.

If a node turned NotReady or underwent real maintenance, do not rush to uncordon. Coordinate with cluster owners and follow node recovery runbooks.

### 13.8. Aborting If Drain Fails Mid-Exercise

If you must abort while a node is cordoned:

1. Record the reason and remaining Pods on the node.
2. If blocked solely by unrecovered PDB, restore `/tmp/ready` and wait for Pods to become Ready.
3. Never edit `minAvailable` or delete the PDB to force drain through.
4. If **canceling maintenance**, confirm the node is Ready and workloads are stable, then run `kubectl uncordon "$DRAIN_NODE"`.
5. Inspect Deployment, EndpointSlice, PDB, client traffic, and other node resources.
6. Report any incidents or side effects to the lab environment manager if needed.

**Always resolve cordon state before ending the lab.** Never leave a shared node stuck in `SchedulingDisabled` from an unfinished drill.

## 14. Reading Drain Behavior Over Time

~~~mermaid
flowchart TD
    A["Worker node cordoned"] --> B["kubectl drain picks Pod to evict"]
    B --> C{"PDB disruptionsAllowed > 0<br/>for healthy Pod?"}
    C -- "No" --> D["Eviction rejected/waiting<br/>or drain times out"]
    D --> E["Restore healthy replicas<br/>or add capacity"]
    E --> C
    C -- "Yes" --> F["Eviction API accepts"]
    F --> G["Old Pod Terminating;<br/>ReplicaSet creates replacement Pod"]
    G --> H{"New Pod Ready on another node?"}
    H -- "Not yet" --> I["Check Pending, quota,<br/>taints, resources, PVC"]
    I --> H
    H -- "Yes" --> J["PDB budget can recover"]
    J --> K{"Evictable Pods left on node?"}
    K -- "Yes" --> B
    K -- "No" --> L["Drain complete;<br/>verify then uncordon"]
~~~

**Note:** checking for positive budget models healthy Pods in this drill. The PDB controller handles unhealthy Pods and in-flight evictions with specific semantics; always inspect your Kubernetes version's policy and exact API messages on real incidents.

### 14.1. Same Symptom ("Unreachable"), Different Fault Locations

| Symptom | Where to check first? | Example causes |
|---|---|---|
| Pod Ready False, container Running | Readiness probe, Pod Events | Missing readiness file, dependency error |
| Pod `restartCount` increasing | Liveness, container `lastState`, kubelet Events | Probe failure, OOMKilled, crash |
| Pod Ready yet Service lacks matching endpoints | Service selector, EndpointSlice | Label mismatch, endpoint propagation lag |
| Service has Ready endpoints yet requests fail | App logs, networking, NetworkPolicy, proxy | App error, bad route, connection draining |
| PDB `disruptionsAllowed=0` | PDB status and healthy Pods | Lost readiness, missing replicas |
| Drain hangs indefinitely | Pod/Events, PDB, storage, node capacity | PDB block, Pending replacement, local PV |
| Drain finishes yet DaemonSets stay on node | Pod `ownerReferences`, DaemonSet | Expected behavior of `--ignore-daemonsets` |
| Node stays `SchedulingDisabled` after drain | Node `spec.unschedulable` | Forgot to `uncordon` |
| Replacement Pod `Pending` | `FailedScheduling` Events | Node taint, CPU/RAM, affinity, PVC |
| EndpointSlice still lists NotReady Pod | `endpoints[].conditions.ready` | Entry present with `ready=false` |

### 14.2. Events Are Not Immutable Logs

Events have a retention TTL and may be aggregated or purged over time. For thorough analysis:

- Record start/end timestamps per step.
- Capture before/after state snapshots.
- Use configured cluster logging/metrics.
- Cross-check client request results.
- Never rely solely on an expired Event stream.

## 15. Observation Log: Recording Before and After Evidence

Keep an observation table (no file generation required) to base conclusions on data:

| Milestone | Pod Ready | Endpoints Ready | PDB healthy/desired | Allowed | RestartCount | Node |
|---|---|---|---|---|---|---|
| T0 — Baseline | 3/3 | 3 | 3/2 | 1 | Record initial | Schedulable |
| T1 — One Pod NotReady | 2/3 | 2 | 2/2 | 0 | Usually unchanged | Unchanged |
| T2 — Recovered | 3/3 | 3 | 3/2 | 1 | Unchanged | Unchanged |
| T3 — All three NotReady | 0/3 | 0 | 0/2 | 0 | Usually unchanged | Unchanged |
| T4 — Recovered | 3/3 | 3 | 3/2 | 1 | Unchanged | Unchanged |
| T5 — Liveness restart | Briefly 2/3 then 3/3 | Matches | Drops then recovers | 0 then 1 | Increments on target Pod | Unchanged |
| T6 — Eviction/Drain | Controlled fluctuation | Fluctuates | Depends on replacement | Varies by timing | New Pods start at 0 | May be cordoned |
| T7 — Complete | 3/3 | 3 | 3/2 | 1 | Record final | Uncordoned if drained |

Values in this table are **model expectations** for a healthy cluster, not real measurements. Fill in your observed results with timestamps; explain any discrepancies using events, controller delays, selectors, or resource conditions.

### 15.1. Short Repeatable Watch Commands

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get pdb web-demo-pdb
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
kubectl -n "$NS" get events --sort-by=.lastTimestamp
~~~

If Prometheus is available, correlate Kubernetes object status, Pod restarts, `kube-state-metrics`, and HTTP success/latency metrics. Exact metric names depend on your observability stack; this lab does not require installing Prometheus or generating heavy load.

## 16. Investigating When Actual Results Differ from Expectations

### 16.1. Deployment Fails to Reach 3/3 Ready After Apply

~~~bash
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" describe deployment web-demo
kubectl -n "$NS" get events --sort-by=.lastTimestamp
~~~

Check in order:

- `ImagePullBackOff`: image/registry/network/pull-secret failure.
- `Pending`/`FailedScheduling`: insufficient CPU/RAM, node taints, quotas, or affinity.
- `CrashLoopBackOff`: NGINX command failure, port/config, or permissions.
- `Readiness probe failed`: missing file, container still booting, or test command failed.
- `OOMKilled`: memory limit too low or insufficient node resources.

Never edit a PDB to fix image pull errors. PDBs cannot supply images or node capacity.

### 16.2. Readiness Fails Yet EndpointSlice Still Lists the IP

Not a bug. EndpointSlice can retain the entry while flipping `conditions.ready` to `false`. Evaluate Service routing using `ready`, not merely counting raw `addresses`.

If `ready=true` persists unexpectedly long, inspect Pod readiness conditions, Service selector, EndpointSlice owner/service-name labels, controller logs, and sync latency. Never infer a propagation bug from a single instantaneous snapshot.

### 16.3. PDB Stays at 0 After All Three Pods Are Ready

Inspect:

~~~bash
kubectl -n "$NS" describe pdb web-demo-pdb
kubectl -n "$NS" get pdb web-demo-pdb -o yaml
kubectl -n "$NS" get deployment web-demo
kubectl -n "$NS" get pods -l app=web-demo,lab=resilience-010
~~~

Likely causes:

- PDB controller hasn't synced yet—check `observedGeneration` and wait for convergence.
- PDB selector mismatches target Pods or matches unexpected extra Pods.
- Container is Ready while Pod condition is not yet Ready.
- An eviction was accepted and is awaiting Pod termination.
- Replica/controller count or health differs from assumptions.
- Multiple PDBs with overlapping selectors interfering with eviction.

Never bump `minAvailable` to 3 expecting `disruptionsAllowed` to rise; that lowers the budget further.

### 16.4. PDB Allows 1 Yet Drain Still Stalls

PDB permitting one eviction **does not guarantee the replacement Pod becomes Ready**. If the target node is cordoned and remaining workers lack capacity, the new Pod sits Pending; budget never recovers, and drain stalls.

Inspect scheduler Events, available resources, taints/tolerations, topology constraints, and storage. Never use `--force` or disable eviction to override a valid PDB block.

### 16.5. Drain Requests `--delete-emptydir-data`

This indicates some Pods scheduled for eviction mount `emptyDir`, risking data loss on deletion. Our `web-demo` manifest uses no `emptyDir`, so inspect whether **other Pods** exist on the node. If so, safety prerequisites failed—halt, investigate the data, and never pass that flag blindly.

### 16.6. Drain Reports Unmanaged Pods

Pods without a controller will not be recreated after deletion. Never pass `--force` before confirming ownership. It may be a temporary client Pod from Service testing; delete only your lab client cleanly **before** draining, never touching non-lab Pods.

### 16.7. Node Left Cordoned After Closing Terminal

`kubectl drain` or `kubectl cordon` mutates the Node's `spec.unschedulable`. Closing your terminal does not revert it. Check:

~~~bash
kubectl get node "$DRAIN_NODE"
kubectl get node "$DRAIN_NODE" \
  -o jsonpath='{.spec.unschedulable}{"\n"}'
~~~

When winding down the lab and the node is truly healthy, run:

~~~bash
kubectl uncordon "$DRAIN_NODE"
~~~

Never uncordon a node undergoing real maintenance or in NotReady state. Coordinate with administrators if state looks unexpected.

## 17. Connecting to Real Java Applications

In Java/Spring Boot, toggling `/tmp/ready` merely visualizes Kubernetes mechanics. Real applications require:

- **Readiness:** an endpoint reflecting startup completion and request readiness, typically Spring Boot Actuator `/actuator/health/readiness`.
- **Liveness:** detects unrecoverable process hangs; avoid tying directly to every external service where a dependency blip causes mass JVM restarts.
- **Startup probe:** provides sufficient budget for JVM warm-up, class loading, cache hydration, or migrations as needed.
- **Graceful termination:** upon receiving SIGTERM, stop accepting new work and finish in-flight requests within `terminationGracePeriodSeconds`.
- **Idempotency:** safe client retries if a Pod is evicted mid-request.
- **Durable work:** important job/queue/database state needs proper checkpoints, transactions, and acks—never rely solely on RAM or `emptyDir`.

Illustrative Spring Boot configuration:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

`25s` is illustrative and must align with Kubernetes' total shutdown budget and real request durations. Use compatible Actuator and web server versions.

**PDB `minAvailable: 2` does not guarantee users never see HTTP 503.** Overly optimistic readiness, proxies slow to drain old connections, or non-idempotent clients without retries can still produce errors even while PDB preserves healthy replicas.

## 18. Anti-Patterns to Avoid

| Anti-pattern | Why it fails | Proper approach |
|---|---|---|
| "3 Running Pods means the Service always has 3 endpoints." | Running ≠ Ready | Check Pod conditions and EndpointSlice |
| "ReplicaSet immediately replaces a NotReady Pod." | ReplicaSets maintain Pod count, not readiness replacement | Diagnose readiness/liveness; design proper probes |
| "PDB prevents all Pod crashes." | PDB governs voluntary evictions only | HA topology, readiness, retries, durable state |
| "PDB is 0, so just run `kubectl delete pod`." | Direct DELETE bypasses PDB protection | Restore healthy Pods or resolve capacity |
| "Use `--disable-eviction` to speed up drain." | Bypasses PDB, risking outages | Use Eviction API and wait for convergence |
| "`--ignore-daemonsets` deletes DaemonSets." | Flag only skips them during drain | Manage DaemonSets separately for node reboots |
| "EndpointSlice lists the IP, so traffic still routes." | Endpoint may be `ready=false` | Check conditions and test real Service traffic |
| "Service has a ClusterIP, so it is healthy." | Zero Ready backends still fails | Check endpoints and live requests |
| "If drain times out, node reverts to prior state." | Cordon/evictions may have partially executed | Inspect/recover deliberately; uncordon when safe |
| "Uncordon pulls old Pods back onto the node." | Scheduler does not reverse-migrate healthy Pods | Do not expect automatic rebalancing |
| "`minAvailable=2` always allows 1 disruption." | With only 2 healthy Pods, allowed=0 | Compute against live healthy count |
| "PDB replaces Deployment rolling strategy." | Two distinct control mechanisms | Design `maxUnavailable` and PDB separately |
| "Raising replicas on one node gives HA." | Shared failure domain dies together | Topology spread / anti-affinity across multiple nodes |
| "Induce failures on shared nodes just to practice." | Impacts unrelated Pods | Use a dedicated lab namespace or cluster |

## 19. Completion Checklist and Safe Cleanup

### 19.1. Verify Final Workload State

~~~bash
kubectl -n "$NS" rollout status deployment/web-demo --timeout=180s
kubectl -n "$NS" get pods -l app=web-demo -o wide
kubectl -n "$NS" get service web-demo
kubectl -n "$NS" get pdb web-demo-pdb
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
~~~

Expected: three Ready Pods, three Ready endpoints, and PDB showing one allowed disruption in steady state. If any Pod remains NotReady, restore `/tmp/ready` as instructed before cleaning up; if a replacement is still finishing, wait.

### 19.2. If You Cordoned/Drained a Node

Ensure:

- The node is not left in an unfinished maintenance state.
- The node is Ready and approved to accept workloads.
- `spec.unschedulable` is restored to its desired state (normally `false` after uncordon).
- No non-lab workloads were disrupted or stranded.
- Service and PDB have converged.

~~~bash
kubectl get nodes -o wide
kubectl get node "$DRAIN_NODE"
~~~

Only once you confirmed the node is healthy and ready to rejoin scheduling:

~~~bash
kubectl uncordon "$DRAIN_NODE"
~~~

If a real node fault occurred, halt and follow node recovery procedures—never uncordon merely to finish a checklist.

### 19.3. Delete Only the Lab-Created Namespace

Once certain you own the namespace and it holds **only lab resources**:

~~~bash
kubectl -n "$NS" get all
kubectl -n "$NS" get pdb
kubectl delete namespace "$NS"
~~~

**Warning:** `kubectl get all` omits many resource types; use it for a quick look, not as proof the namespace lacks Secrets, PVCs, or other data. In this lab's manifest, only Deployment/Service/PDB are created, with no PVCs or Secrets. If anyone else added resources, do not delete the namespace—coordinate with the owner.

Verify cleanup:

~~~bash
kubectl get namespace "$NS"
~~~

Expect `NotFound` once deletion completes. If the namespace stalls in `Terminating`, inspect reasons/finalizers and never force-remove finalizers without understanding the impact.

### 19.4. Record Outcomes Against Criteria

You have completed the lab when you can explain:

- [ ] Why a Running Pod with `readiness=False` is not treated as a Ready backend.
- [ ] How EndpointSlice represents NotReady endpoints.
- [ ] How readiness failure differs from liveness restart.
- [ ] How many evictions PDB `minAvailable: 2` allows with 3/2/1 healthy Pods.
- [ ] How the Eviction API differs from direct DELETE.
- [ ] Why `kubectl drain` is blocked by PDB and must not be forced past it.
- [ ] Where the scheduler places replacement Pods while a node is cordoned.
- [ ] Why drain leaves DaemonSets behind and why `uncordon` is required afterward.
- [ ] What evidence proves a Service is genuinely serving again.
- [ ] Which operations must strictly run only on dedicated clusters.

## 20. Self-Assessment Questions

**Q1.** A Pod has `status.phase=Running` and its liveness probe passes, yet readiness fails. Must the Service route new requests to that Pod?

**Explanation:** No. A Pod can be Running while NotReady. EndpointSlice may keep the entry with `ready=false`, and the Service routes only to Ready backends per its routing mechanism.

**Q2.** There are three Pods and PDB `minAvailable: 2`. One Pod turns NotReady, leaving two Ready. What should `disruptionsAllowed` be once converged?

**Explanation:** Normally 0; at least two healthy Pods must remain. No further healthy Pod can be evicted via the Eviction API within budget.

**Q3.** Deleting `/tmp/live` makes kubelet restart the container. Do the Pod's name and UID necessarily change?

**Explanation:** Usually no; liveness restarts the container inside the same Pod. ReplicaSets create a new Pod when a Pod is deleted or missing, not on every container restart.

**Q4.** Why can `kubectl delete pod` drop healthy Pods below the PDB floor while `kubectl drain` is blocked by PDB?

**Explanation:** Direct DELETE bypasses the Eviction API's PDB enforcement. Drain uses the Eviction API by default and respects the budget for covered Pods.

**Q5.** After cordoning a node, a new Deployment Pod is Pending and PDB blocks further evictions. Should you pass `--disable-eviction`?

**Explanation:** No. Fix capacity, taints, affinity, topology, or storage so the replacement Pod becomes Ready; never bypass PDB.

**Q6.** After `kubectl drain node-a --ignore-daemonsets`, CNI Pods managed by a DaemonSet remain running on `node-a`. Did drain fail?

**Explanation:** Not necessarily. `--ignore-daemonsets` skips DaemonSet Pods rather than deleting or relocating them.

**Q7.** A Service keeps its ClusterIP while all backends are NotReady. Can users still experience errors?

**Explanation:** Yes. A Service object is only configuration; it cannot serve traffic without Ready backend Pods.

**Q8.** An operator accidentally drained a shared node and hit `Ctrl+C` when it timed out. Do Pods and scheduling state automatically roll back?

**Explanation:** No. The node may stay `SchedulingDisabled` with some Pods already evicted; inspect live state, recover intentionally, and coordinate with owners.

**Q9.** Why does PDB not replace multi-node topology?

**Explanation:** PDB does not protect against node crashes. If all three replicas sit on one node, losing that node kills all three despite `minAvailable: 2`.

**Q10.** A Java app has three Ready endpoints, yet HTTP 502 errors appear for a few seconds during a rolling update. What should you investigate?

**Explanation:** Ingress/service-mesh connection draining, readiness transitions, EndpointSlice propagation lag, HTTP keep-alive/gRPC, SIGTERM graceful shutdown, client retries, and SLIs. Ready endpoints alone do not guarantee zero dropped in-flight connections.

## 21. Summary and Troubleshooting Flow

This drill ties together mechanisms often studied in isolation:

1. **Readiness/liveness** reflect serving eligibility vs. container restart needs.
2. **EndpointSlice** links a Service to backend Pods and their readiness conditions.
3. **Deployment/ReplicaSet** maintains desired Pod counts, yet does not automatically replace a Pod solely for being NotReady.
4. **PDB** limits voluntary evictions to protect minimum healthy capacity.
5. **Eviction API** is the controlled Pod-displacement path; direct DELETE carries no equivalent guarantee.
6. **Cordon/drain/uncordon** is a node maintenance workflow impacting every workload on that node and requires strict safety gates.
7. **True availability** must be verified via endpoints, routing, data, and client behavior—not single-object status fields.

Mental flow when an app stops serving:

~~~text
Client sees errors
    ↓
Does the Service have Ready endpoints?
    ↓
Are Pod conditions Ready/ContainersReady healthy?
    ↓
Probe failure, image, config, network, storage, or capacity?
    ↓
Is the Deployment converging toward desired state?
    ↓
If draining: how are PDB budget, eviction, and node scheduling behaving?
    ↓
Restore healthy Pods, endpoints, and successful requests
    ↓
Review root cause, data integrity, and post-recovery SLIs
~~~

**Most important takeaway:** never "solve" a PDB-blocked drain by force-deleting Pods, and never treat an existing Service object as proof backends are serving. Inspect each layer accurately, mutate strictly within authorized scope, and re-verify real availability after every change.
