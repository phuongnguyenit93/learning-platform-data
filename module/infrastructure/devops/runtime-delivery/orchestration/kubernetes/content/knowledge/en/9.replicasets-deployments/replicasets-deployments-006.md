# The Recreate Strategy and Its Impact on Availability

## 1. When Does Updating a Deployment Cause Temporary Downtime?

Suppose an application has two Pods serving customers through a Kubernetes Service. You update the application version in the Deployment and want to ensure all Pods running the old version stop completely before new-version Pods are created. Kubernetes provides the **`Recreate`** update strategy for this scenario:

1. When the Deployment's Pod template changes, the controller requests **scaling the old ReplicaSet down to 0**.
2. After the old Pods terminate through Kubernetes' lifecycle management, the controller **scales the new ReplicaSet up** to the desired count.
3. The scheduler places new Pods on nodes, kubelet pulls images and starts containers, and the application must pass readiness conditions before the Service routes normal traffic to the new endpoints.

During the transition window, **having zero Pods ready to accept new requests** is an entirely expected outcome. This is the core trade-off: Recreate prioritizes **separating the two Pod generations** over continuous availability. A Service with a stable name and ClusterIP cannot create availability when there are no Ready backends behind it.

This lesson belongs to the **ReplicaSets and Deployments** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Understanding this mechanism lets you choose deployment strategies aligned with Pods, Services, networking, scheduling, storage, and desired state—while monitoring, troubleshooting, and recovering workloads safely.

After this lesson, you will be able to:

- Explain the **Deployment → ReplicaSet → Pod** relationship under the `Recreate` strategy.
- Distinguish `Recreate` from `RollingUpdate` in both update ordering and disruption risk.
- Predict the impact on **Services, EndpointSlices, readiness, open connections, and downtime duration**.
- Write a schema-valid Recreate manifest, update the Pod template to trigger a rollout, observe ReplicaSet generations, and perform a rollback.
- Run a lab with a continuous client stream to **observe the unavailability gap**, then clean up in a test namespace.

## 2. Recap of Deployment and ReplicaSet Mechanics

Kubernetes operates on **desired state**: `spec.replicas` specifies how many Pods are needed, `spec.template` describes what each Pod should look like, and controllers continuously reconcile actual state toward those targets.

| Object | Responsibility | Relevance to rollouts |
| --- | --- | --- |
| **Deployment** | Manages Pod template versions via ReplicaSets and provides rollout/rollback | `spec.strategy.type` controls how generations transition |
| **ReplicaSet** | Maintains the Pod count matching its selector and Pod template | Under Recreate, the old ReplicaSet scales to 0 and the new ReplicaSet scales up |
| **Pod** | Unit running one or more containers with its own IP and readiness | New Pods must be created, scheduled, started, and become Ready |
| **Service** | Logical entry point to Pods matching its selector | EndpointSlice may have zero Ready endpoints during Recreate |

Example of a Deployment moving from version `v1` to `v2`:

```text
Deployment: orders-web (replicas=2)
├── ReplicaSet: orders-web-OLD_HASH  (Pod template v1)
│   ├── Pod v1
│   └── Pod v1
└── ReplicaSet: orders-web-NEW_HASH  (Pod template v2)
    ├── Pod v2
    └── Pod v2
```

The tree above **illustrates the generations**, not that four Pods run simultaneously. With Recreate, during the update the controller takes down the old ReplicaSet before bringing up the new ReplicaSet. After rollout completes, the old ReplicaSet may be kept at `0` replicas for history and rollback; do not manually delete it without understanding your revision retention policy.

### What Actually Triggers a Rollout?

A **change in `spec.template`**—such as image, environment variables, command configuration, or Pod template annotations—creates a new revision and triggers a rollout. For example:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab set image deployment/recreate-web web=busybox:1.36
kubectl --context LAB_CONTEXT -n recreate-lab rollout restart deployment/recreate-web
```

These two commands **illustrate Pod template changes**: the first triggers a rollout only if the new image differs from the declared one; the second adds/updates a restart annotation in the Pod template. The lab in Section 7 uses `kubectl set env` to ensure both the template and HTTP response body change.

**Changing only `spec.replicas`** is a scaling operation, **not** a Recreate revision rollout. Similarly, editing `metadata.labels` on the Deployment outside `spec.template` does not create a new Pod generation.

## 3. In What Sequence Does Recreate Execute?

Simply configure:

```yaml
spec:
  strategy:
    type: Recreate
```

When the Deployment's Pod template is updated, the controller scales the old ReplicaSet down to 0 and then scales the new ReplicaSet up to the desired replica count.

```mermaid
sequenceDiagram
    autonumber
    participant Dev as Deployer
    participant API as Kubernetes API
    participant DC as Deployment controller
    participant Old as Old ReplicaSet v1 / Old Pods
    participant New as New ReplicaSet v2 / New Pods
    participant Svc as Service / EndpointSlice
    Dev->>API: Apply Pod template v2
    API->>DC: Observe desired state changed
    DC->>Old: Scale replicas to 0
    Old-->>Svc: Old Pods stop being Ready / leave ready endpoints
    Note over Svc: Zero Ready backends may occur
    DC->>New: Scale replicas to desired count
    New->>New: Schedule, pull image, start, readiness
    New-->>Svc: Add Ready v2 Pods to endpoints
    DC-->>Dev: Record rollout status
```

If a Deployment has multiple old ReplicaSets, Recreate scales down relevant old generations before creating the new generation. Do not infer absolute process-level mutual exclusion from the strategy name: Pods outside the Deployment (e.g., Jobs or other Deployments), manual interventions, force-deleted Pods whose node processes have not exited, and external components can still allow **two versions to touch data simultaneously**. If an application strictly requires "only one writer across the entire system," add locking, leader election, or data-layer fencing.

### 3.1. Recreate Does Not Wipe the Entire Cluster

- Only Pods managed by ReplicaSets belonging to the **updated Deployment** participate in that rollout.
- Services, ConfigMaps, Secrets, PVCs, and independent objects are not deleted when Pods are recreated.
- New Pods normally receive new IPs; clients should connect via Service/DNS rather than hardcoding Pod IPs.
- Volumes/data sources outliving Pods persist and reattach according to their policies; never rely on Recreate to guarantee data consistency.
- Old Pods still go through `terminationGracePeriodSeconds` and `preStop` hooks. Distinguish between "API object is `Terminating`," "endpoint still serves traffic," and "process has actually exited."

### 3.2. Service and EndpointSlice Behavior

While all old Pods are unready and new Pods are not yet Ready, the Service still exists but **has zero normally ready endpoints**. Clients calling the ClusterIP, Ingress, or Gateway may encounter `connection refused`, `timeout`, HTTP `503` from proxies, or other errors depending on the dataplane and network path.

There is no single fixed error code across every cluster. EndpointSlices may list `terminating` endpoints with corresponding condition flags, and whether those endpoints still accept certain traffic depends on routing components and the app; **never assume new requests will continue succeeding**.

## 4. Recreate vs. RollingUpdate

`RollingUpdate` is the default Deployment strategy when `strategy.type` is omitted. It gradually adds new Pods and removes old Pods using `maxSurge` and `maxUnavailable` to pace the transition. `Recreate` uses neither parameter.

| Criterion | `Recreate` | `RollingUpdate` |
| --- | --- | --- |
| Replacement order | Scale old Pods to 0, then create new Pods | Progressive replacement in batches |
| Old and new Pods in same Deployment | Controller intentionally avoids running two generations concurrently during normal rollouts | Can coexist within surge/unavailable budgets |
| Availability | Typically includes a downtime gap covering old stop and new start | Can minimize or avoid downtime given enough replicas, capacity, and proper readiness |
| Granular controls | `type: Recreate` | `maxSurge` and `maxUnavailable` |
| Peak resource demand | Does not need capacity for full old and new generations simultaneously | May need extra headroom for surge Pods |
| Best fit | Must separate generations, maintenance windows accepting downtime | Stateless services needing continuous availability |
| Primary risks | Empty Service endpoints, failed requests, prolonged outage if new Pods fail Ready | Two versions coexisting; requires protocol/data compatibility during transition |

RollingUpdate example:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

This configuration allows temporarily adding up to one extra Pod above desired `replicas` during rollout while aiming not to drop **available** Pods below desired due to the rollout. Even so, it is not a "zero downtime" promise if the app fails, nodes crash, capacity runs out, the Service is misconfigured, or readiness probes are inaccurate.

**Schema warning:** when choosing `type: Recreate`, **do not declare `strategy.rollingUpdate.maxSurge` or `maxUnavailable`**. They are valid only with RollingUpdate. If switching from RollingUpdate to Recreate via patch, clear any leftover `rollingUpdate` block; applying a validated complete manifest is cleaner.

### When Should You Choose Recreate?

Recreate is a deliberate choice when:

- Two application versions cannot run concurrently due to protocol or data incompatibilities and a maintenance window is acceptable.
- A component is constrained to one generation at a time to reduce resource contention.
- A tiny cluster/lab lacks capacity for `maxSurge` and the test permits disruption.
- You are demonstrating Deployment/ReplicaSet mechanics or rehearsing a stop-and-restart maintenance plan.

Conversely, for standard HTTP APIs with availability SLOs, prefer RollingUpdate, adequate replicas, accurate readiness probes, sufficient node/resource capacity, and backward-compatible data migration strategies. If a workload needs **stable identities, ordered updates, or per-replica dedicated storage**, evaluate StatefulSet rather than expecting Recreate to solve those needs.

## 5. Where Does Downtime Come From and How Long Is It?

Unavailability spans multiple stages, not just the time kubelet takes to stop containers.

```text
Serving v1
    |
    | 1. Old Pods transition to terminating / not Ready
    v
No Ready endpoints left       <-- new-request disruption begins
    |
    | 2. Stop old processes, preStop, grace period
    | 3. Controller creates new ReplicaSet/Pods
    | 4. Scheduler picks nodes, allocates IPs, attaches volumes
    | 5. Pull images, init/startup, wait for readiness
    | 6. Sync EndpointSlices and dataplane
    v
v2 Endpoints Ready            <-- serving can resume
```

Roughly speaking:

```text
Gap with no Ready backends
≈ old endpoint removal / stop time
 + new Pod creation / scheduling time
 + startup / warm-up time
 + readiness and routing propagation time
```

This is a conceptual breakdown, **not a precise equation**: steps overlap, syncing is asynchronous, and requests can begin failing before all old endpoints drain or continue failing briefly after new Pods become Ready.

Common pitfalls:

- **`replicas: 2` does not prevent downtime** under Recreate. Because both old Pods stop before new Pods start, the Service still experiences an empty-endpoint gap.
- **Readiness is essential yet does not eliminate the gap**: it prevents routing traffic to unready Pods, rather than creating backends while old Pods are gone.
- **Graceful shutdown** lets apps handle `SIGTERM`, finish requests, or release locks. It does not keep connections alive across Recreate.
- **Image pulls, scheduling, networking, and PVC/CSI** vary downtime across clusters. Bad images, `Pending` Pods, or failing readiness extend the outage indefinitely.
- **Service name, DNS, and ClusterIP staying unchanged** does not mean client requests succeed.
- **PodDisruptionBudget (PDB)** primarily regulates voluntary evictions via the Eviction API; it does not guarantee zero downtime during Recreate Deployments or replace rollout planning.

## 6. Declaring a Recreate Deployment and Related Components

Here is a minimal Deployment template for an HTTP service. The `image` and application are structural illustrations; the runnable lab manifest is provided in Section 7.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo
  namespace: recreate-lab
spec:
  replicas: 2
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 180
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: demo
  template:
    metadata:
      labels:
        app: demo
    spec:
      terminationGracePeriodSeconds: 15
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
```

Key fields:

| Field | Role |
| --- | --- |
| `spec.replicas` | Desired Pods once rollout completes |
| `spec.strategy.type: Recreate` | Orders scaling down old generation before scaling up new generation |
| `spec.selector` + `spec.template.metadata.labels` | Links Deployment/ReplicaSet to its managed Pod set |
| `spec.template` | Blueprint defining ReplicaSet generations; changing it triggers rollouts |
| `terminationGracePeriodSeconds` | Time allotted for container shutdown; must suit the app |
| `readinessProbe` | Signals whether a Pod can receive Service traffic |
| `progressDeadlineSeconds` | Threshold for judging the Deployment has **stalled long enough**; controller may report `ProgressDeadlineExceeded` |
| `revisionHistoryLimit` | Number of old ReplicaSets retained for history/rollback per Deployment rules |

**`ProgressDeadlineExceeded` does not cause Kubernetes to automatically roll back the Deployment.** The controller only reports status; a CD system or operator must decide the remediation per policy. `kubectl rollout status --timeout=...` only limits how long the **client CLI waits**, without changing the controller's progress deadline.

### Readiness, Application, and Storage Dependencies

With Recreate, new-Pod readiness must reflect **genuine readiness to serve**: if an app opens its listening port before loading data, reading manifests, warming caches, or checking schemas, a TCP probe passes too early. Choose an HTTP/gRPC health endpoint or meaningful exec probe suited to the app.

When databases or volumes are involved:

- Verify schema compatibility between versions before deploying.
- Never substitute Recreate for leader election/locking when multiple external writers exist.
- Check `PersistentVolumeClaim`/`PersistentVolume`, reclaim policies, detach/attach behavior, and recovery times before maintenance.
- For backward-incompatible data changes, rolling back the Pod image **will not roll back data/schemas**; prepare an independent data recovery plan.

## 7. Lab: Observing Recreate Cause a Service Disruption Gap

This lab creates a **Deployment with 2 HTTP Pods**, a `ClusterIP` Service, and a **client Pod** sending a request every second. We then update the Pod template from `v1` to `v2` and intentionally add a `12`-second warm-up delay so we can observe the window where the client receives no valid responses.

This exercise **deliberately causes disruption**; run it only on an isolated **kind/minikube or test cluster**. Across all commands, `LAB_CONTEXT` is a placeholder you must replace with a verified context name. Never use a namespace containing others' workloads.

### 7.1. Verify cluster and lab scope

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace recreate-lab
```

The final command checks whether `recreate-lab` already exists. If it exists with other resources, pick a new namespace name and update the manifest/commands consistently; **never delete an existing namespace** just to run a lab.

### 7.2. Create a reproducible manifest

Save the following as `recreate-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: recreate-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: recreate-web
  namespace: recreate-lab
  labels:
    app: recreate-web
spec:
  replicas: 2
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 180
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: recreate-web
  template:
    metadata:
      labels:
        app: recreate-web
    spec:
      terminationGracePeriodSeconds: 5
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /www
              sleep "$STARTUP_DELAY_SECONDS"
              printf '%s\n' "$APP_VERSION" > /www/index.html
              exec httpd -f -p 8080 -h /www
          env:
            - name: APP_VERSION
              value: "v1"
            - name: STARTUP_DELAY_SECONDS
              value: "0"
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: recreate-web
  namespace: recreate-lab
spec:
  type: ClusterIP
  selector:
    app: recreate-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: traffic-client
  namespace: recreate-lab
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          while true; do
            if body="$(wget -q -T 2 -O - http://recreate-web/ 2>/dev/null)"; then
              echo "OK $body"
            else
              echo "UNAVAILABLE"
            fi
            sleep 1
          done
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Role of each component:** BusyBox `httpd` serves `APP_VERSION` (`v1` or `v2`) at `/`. `STARTUP_DELAY_SECONDS` delays when the HTTP server starts listening; changing it from `0` to `12` forces new Pods to wait before passing readiness. The client Pod continuously queries the **Service DNS**, logging `OK v1`, `OK v2`, or `UNAVAILABLE` to stdout.

`UNAVAILABLE` in the lab can happen because the Service has no Ready endpoints or connections transiently fail during rollout. This lab demonstrates disruption from the client perspective; cross-check EndpointSlices and Pod status to verify the cause rather than guessing from a single log line.

### 7.3. Create resources and observe initial state

```bash
kubectl --context LAB_CONTEXT apply -f recreate-demo.yaml
kubectl --context LAB_CONTEXT -n recreate-lab rollout status deployment/recreate-web --timeout=180s
kubectl --context LAB_CONTEXT -n recreate-lab wait --for=condition=Ready pod/traffic-client --timeout=120s
kubectl --context LAB_CONTEXT -n recreate-lab get deployments,replicasets,pods,services -o wide
kubectl --context LAB_CONTEXT -n recreate-lab get endpointslices -l kubernetes.io/service-name=recreate-web
```

Expected: Deployment has `2/2` Ready replicas, one ReplicaSet holds `2` Pods running `v1`, the client Pod is Ready, and the Service has endpoints pointing to the backend Pods. If images fail to pull or Pods stay `Pending`, fix that before testing updates.

In **terminal A**, start watching request outcomes:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab logs pod/traffic-client -c client --follow --timestamps
```

You will see steady `OK v1` lines once Pods are Ready. Press `Ctrl+C` to stop watching; this only stops the `kubectl logs` client, **not the `traffic-client` Pod**.

In **terminal B**, watch Pod creation and deletion:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab get pods -l app=recreate-web --watch
```

To watch endpoints separately, open another terminal:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab get endpointslices -l kubernetes.io/service-name=recreate-web --watch
```

Summary endpoint counts may hide condition details; use `-o yaml` when inspecting `conditions.ready`/`terminating`.

### 7.4. Update the Pod template from v1 to v2

In **terminal C**, while the watchers are running, execute:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab set env deployment/recreate-web APP_VERSION=v2 STARTUP_DELAY_SECONDS=12
kubectl --context LAB_CONTEXT -n recreate-lab rollout status deployment/recreate-web --timeout=180s
```

`set env` modifies `spec.template.spec.containers[0].env`. Kubernetes creates a new Deployment revision/ReplicaSet, runs **Recreate**, and creates new Pods only after taking down the old generation per controller rules.

In terminal A, observe a sequence similar to:

```text
OK v1
OK v1
UNAVAILABLE
UNAVAILABLE
...
OK v2
OK v2
```

This is an **example progression**, not guaranteed exact output. The exact number of `UNAVAILABLE` lines and gap duration depend on scheduling, image caching, Pod termination speed, kubelet, readiness, and cluster dataplane. The `12`-second startup delay in v2 makes the service outage clearly observable.

Inspect generations and endpoints afterward:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab get deployment recreate-web -o wide
kubectl --context LAB_CONTEXT -n recreate-lab get replicasets -l app=recreate-web -o wide
kubectl --context LAB_CONTEXT -n recreate-lab get pods -l app=recreate-web -o wide
kubectl --context LAB_CONTEXT -n recreate-lab get endpointslices -l kubernetes.io/service-name=recreate-web -o yaml
kubectl --context LAB_CONTEXT -n recreate-lab rollout history deployment/recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab get events --sort-by=.metadata.creationTimestamp
```

Expected: ReplicaSet v1 remains retained at `0` replicas, ReplicaSet v2 reaches `2` replicas, and the client begins receiving `v2`. Once the Service regains Ready endpoints, new requests to `recreate-web` succeed again.

### 7.5. Analyze the lab

Answer using command evidence:

1. How many backend Pods were Ready before rollout? After the update, when did old Pods enter `Terminating`?
2. Which ReplicaSet sits at `0` replicas and which sits at `2` replicas after rollout?
3. While the client logged `UNAVAILABLE`, did `EndpointSlice` still have any `ready: true` endpoints?
4. How long until `OK v2` appeared? How much came from `STARTUP_DELAY_SECONDS` versus scheduling and probe intervals?
5. Even with `replicas: 2`, why did an outage happen? Would raising replicas to `3` **under the same Recreate strategy** eliminate the fundamental gap?

**Takeaway:** desired state was reconciled accurately by the controller, yet "accurate per Recreate" and "continuous availability" are competing goals. Choose strategies based on actual system requirements.

## 8. Rollback and Handling Failed Rollouts

### 8.1. Identify current revision and history

```bash
kubectl --context LAB_CONTEXT -n recreate-lab rollout history deployment/recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab describe deployment recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab get replicasets -l app=recreate-web -o wide
```

`rollout history` lists retained revisions. Provided history remains, you can revert to the prior revision:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab rollout undo deployment/recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab rollout status deployment/recreate-web --timeout=180s
```

In this lab, reverting restores the `v1` Pod template without the `12`-second warm-up. **Rolling back a Deployment reuses its Recreate strategy**, so it can also cause **another disruption window**. Keep the `logs --follow` terminal open if you want to watch it.

Never assume rolling back an image/Pod template automatically rolls back database schemas, queue messages, data migrations, or external cluster resources. If those changes are not backward-compatible, prepare a separate recovery plan before running `rollout undo`.

### 8.2. What Does `ProgressDeadlineExceeded` Mean?

If new Pods fail to become Ready within `progressDeadlineSeconds`, the Deployment may set condition:

```text
type: Progressing
status: "False"
reason: ProgressDeadlineExceeded
```

This is a **signal that rollout did not progress on time**, not an automatic rollback. Read both `status.conditions` and actual ReplicaSet/Pod states:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab get deployment recreate-web -o yaml
kubectl --context LAB_CONTEXT -n recreate-lab describe deployment recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab get pods -l app=recreate-web -o wide
kubectl --context LAB_CONTEXT -n recreate-lab get events --sort-by=.metadata.creationTimestamp
```

`--timeout=180s` on `rollout status` only limits how long the CLI waits; it does not mean the application "failed after exactly 180 seconds." When the command times out, check actual conditions before deciding.

### 8.3. If New Pods Fail to Start

With Recreate, this situation demands rapid response because old Pods were already scaled down to 0. Runbook:

1. **Verify context, namespace, Deployment, revision, and outage start time**; avoid running recovery commands on the wrong environment.
2. Read `rollout status`, `describe deployment`, `get pods`, `describe pod`, and Events to distinguish `Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, readiness failures, PVC mounts, or quotas.
3. If the error is an easily fixed readiness/config bug unrelated to data, fix the source manifest/Helm/GitOps and roll forward.
4. If reverting to a known-good revision, check data compatibility first, then run `rollout undo` or redeploy the vetted version per procedure.
5. Re-check EndpointSlices and test requests from a client. Mark resolved only when **actual serving capability** recovers, not just when the API shows the Deployment updated.

Never manually edit `status` or randomly delete ReplicaSets to "force green" status; the controller keeps reconciling against the declared configuration.

## 9. Common Issues with Recreate

| Symptom | Possible cause | Verification / resolution steps |
| --- | --- | --- |
| Service has name/ClusterIP yet requests fail throughout rollout | Zero Ready endpoints while old Pods stopped and new Pods are not Ready | `get endpointslices`, `get pods`, readiness, client logs; evaluate strategy against SLO |
| Deployment stays `Available=False` too long | New Pods fail minimum availability, stay unready, or fail to start | `describe deployment`, Events, and Pod status |
| New Pods `Pending` | Insufficient CPU/RAM, taint/toleration, affinity, PVC, or quota | `describe pod` Events; check nodes and scheduling |
| Pods `ImagePullBackOff` | Bad image/tag, unreachable registry, or missing pull credentials | `describe pod`, check registry and pull Secret |
| New Pods `Running` yet Service still fails | Readiness fails, wrong selector, or wrong `targetPort` | `describe pod`, `get endpointslices -o yaml`, `get svc -o yaml` |
| Clients still hit old version despite successful rollout | Client caching, stale IP access, external ingress/gateway config, or unrefreshed logs | Check Service DNS, EndpointSlices, routers, and response bodies |
| `rollout status` times out | Rollout progressing slowly or stalled; client wait exceeded | `get deployment -o yaml`, `describe`, `status.conditions`, and Events |
| `rollout undo` fails to restore app | Revision pruned, incompatible data changes, persistent infra error | `rollout history`, review migrations, check backend |
| Old processes still active despite Recreate | Forced deletion / disconnected node, other workloads running, apps outside Deployment | Check UID/`ownerReferences`, nodes, processes, and data-layer exclusivity |
| PDB configured yet downtime occurs | PDB does not block Deployment rollouts to guarantee availability | Use suitable update strategy, readiness, and maintenance windows |
| HPA keeps changing `replicas` | HPA controller adjusts replicas from metrics | Inspect HPA/scale subresource; do not assume manual `replicas` sticks |
| PVC blocked attaching on Pod transition | Storage backend, volume/access modes, slow detach, or scheduling | `describe pvc/pv/pod`, CSI controller, and volume access policies |

Baseline inspection commands in the lab namespace:

```bash
kubectl --context LAB_CONTEXT -n recreate-lab get deployments,replicasets,pods,services -o wide
kubectl --context LAB_CONTEXT -n recreate-lab describe deployment recreate-web
kubectl --context LAB_CONTEXT -n recreate-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n recreate-lab get endpointslices -l kubernetes.io/service-name=recreate-web -o yaml
kubectl --context LAB_CONTEXT -n recreate-lab logs pod/traffic-client --tail=60 --timestamps
```

Read commands require RBAC `get/list` on Deployments, ReplicaSets, Pods, Services, EndpointSlices, and `get pods/log`; `set env`, `rollout undo`, or deleting namespaces require write permissions. If you see `Forbidden`, check kubeconfig identity and RoleBindings; never grant `cluster-admin` just to complete a lab.

## 10. Taking Recreate into Real Systems

Recreate can be the right strategy for apps that prohibit two versions running simultaneously, provided downtime is managed as an **explicit, planned change window**.

### Before rollout

1. Confirm acceptable disruption (SLO, maintenance window, alerts, user communication, client retries).
2. Record tested revision/image and Pod template diffs. In production, pin tested version tags/digests rather than relying on `latest` or mutable tags.
3. Verify application readiness, startup, shutdown, and `preStop`/grace periods; distinguish "Pod running" from "app serving."
4. Check compatibility of databases/schemas, caches, queues, volumes, external services, and impact on existing data.
5. Verify node headroom for new Pods, quotas, registry access, CNI, PVC/CSI, RBAC, and admission policies.
6. Prepare rollback and data-recovery plans for non-reversible schemas or side effects; ensure needed revisions are retained.

### During rollout

1. Deploy through your desired-state system (manifests, Helm, GitOps/IaC per org process).
2. Watch `rollout status`, ReplicaSets, Pods, and EndpointSlices; measure actual failure duration via user-facing probes/clients.
3. Read Events, logs, readiness, and metrics to separate expected Recreate downtime from unexpected bugs.
4. Do not manually edit `spec.replicas` or delete Pods mid-rollout without clear cause and procedure; manual interference complicates state analysis.

### After rollout

1. Confirm new Pods are Ready, the Service has active endpoints, and business traffic flows recover.
2. Check SLOs, error codes, latency, reconnects, queue backlogs, and post-update behavior.
3. Reconcile final revision, Pod images, env vars, and rollout logs with source manifests.
4. Record actual maintenance duration and measured downtime; adjust future plans if outage exceeded targets.

### 10.1. Clean up the lab namespace

After completing the lab, delete `recreate-lab` only if **you are sure you created it and it holds no resources outside the lab**:

```bash
kubectl --context LAB_CONTEXT get namespace recreate-lab
kubectl --context LAB_CONTEXT -n recreate-lab get deployments,replicasets,pods,services
kubectl --context LAB_CONTEXT delete namespace recreate-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/recreate-lab --timeout=120s
```

If other resources share the namespace, delete only the objects created by this exercise rather than the whole namespace. If a namespace stays `Terminating` long, check remaining resources/finalizers and Events before intervening. Do not delete a shared kind/minikube cluster if subsequent lessons need it.

## 11. Self-Assessment Questions and Exercises

1. **A Deployment has `replicas: 3` and `strategy: Recreate`. Only the image in the Pod template changes; why can downtime still happen?** The controller takes down the old generation before new Pods become Ready; having three desired replicas after rollout does not preserve endpoints during the transition.
2. **Does simply scaling `replicas` from 2 to 4 trigger a Recreate transition between two revisions?** No. That is normal scaling; `spec.template` did not change, so no new revision is created.
3. **If the Service keeps its ClusterIP, is continuous client access guaranteed?** No. A Service requires Ready backend endpoints. Keeping a stable VIP/DNS does not bridge an empty backend gap.
4. **Why doesn't `readinessProbe` eliminate Recreate downtime?** It filters out unready Pods; when old Pods have stopped and new Pods are not Ready yet, the Service still has zero ready endpoints.
5. **If an app forbids two concurrent versions, is Recreate alone guaranteed to enforce a single writer?** Not strictly. Account for other workloads, disconnected nodes, forced deletions, and use data-layer fencing/locks when strict exclusivity is required.
6. **When is RollingUpdate preferable?** When the app tolerates two concurrent versions, capacity suffices, readiness is accurate, and minimizing or avoiding disruption is required.
7. **Should you set `maxSurge: 1` with `strategy.type: Recreate`?** No. `maxSurge` and `maxUnavailable` belong only to `rollingUpdate` and must be omitted for Recreate.
8. **Does `ProgressDeadlineExceeded` automatically restore the old revision?** No. It is a condition indicating stalled progress; operators or CD tools must decide remediation.
9. **Can `rollout undo` on a Recreate Deployment cause another outage?** Yes, because rollback also updates the Pod template using the active Recreate strategy.
10. **A client logs `UNAVAILABLE` mid-rollout—what do you inspect first?** Pods/ReplicaSets, readiness, EndpointSlices, and Events; then expand to DNS, dataplane, resources, and the app.

### Key Takeaways

- **`Recreate` transitions generations by stopping the old before starting the new.** It is an intentional compatibility and operational choice, usually trading off downtime.
- **ReplicaSets and Pods execute for the Deployment; a Service cannot provide availability when Ready endpoints are empty.**
- **Only `spec.template` changes trigger rollouts**; scaling `spec.replicas` alone does not trigger a Recreate revision transition.
- **Readiness, shutdown, startup, and scheduling latency** govern outage duration, but do not turn Recreate into a zero-downtime strategy.
- **Rollback does not revert data changes**, and on a Recreate Deployment it triggers another disruption window.
- **Always verify context, environment, permissions, and recovery plans;** monitor both desired state and real client-facing availability.

When choosing a Deployment update strategy, the key question is: **how well can the system tolerate two Pod generations running concurrently, and how much backend unavailability can users tolerate?** Answering with real system requirements and lab measurements gives a sound basis for choosing Recreate or RollingUpdate.
