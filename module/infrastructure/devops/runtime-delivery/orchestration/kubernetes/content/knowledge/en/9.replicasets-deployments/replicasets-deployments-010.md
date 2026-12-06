# Manual Scaling and Avoiding Conflicts with Autoscaling Controllers

## 1. The Problem: Who Actually Decides the Replica Count?

A Deployment runs an API with two replicas. When traffic spikes, an operator runs `kubectl scale deployment/api --replicas=5`. Tens of seconds later, the replica count drops back to two. Kubernetes may actually be working **exactly as designed**: a HorizontalPodAutoscaler (HPA) continuously computes desired replicas from metrics and writes the result back to the workload. If GitOps also periodically applies a manifest with `spec.replicas: 2`, these actors overwrite each other even more easily.

In the **ReplicaSets and Deployments** chapter, three independent dimensions must be understood:

- **Desired state:** Deployment/ReplicaSet must maintain the Pod count matching what the API server has recorded.
- **Decision source for replica count:** an operator, GitOps, or an autoscaling controller may all try to modify replicas; without clear ownership, the value can oscillate.
- **Actual serving capacity:** requesting five replicas does not guarantee five `Ready` Pods; the scheduler, node resources, images, readiness probes, and networking determine when the workload actually serves.

This lesson belongs to **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, focusing on deploying, updating, monitoring, and troubleshooting workloads under the desired-state model, building upon Pods, Deployments, Services, networking, scheduling, storage, RBAC, and autoscaling.

After this lesson, you will be able to:

1. Run `kubectl scale` on a Deployment, use `--current-replicas` preconditions to reduce accidental overwrites, and verify truly ready replicas.
2. Distinguish `Deployment.spec.replicas`, `ReplicaSet.spec.replicas`, `status.replicas`, `readyReplicas`, and `availableReplicas`.
3. Explain how HPA reads metrics, computes desired replicas, updates the `/scale` subresource, and how min/max/behavior affect scaling speed.
4. Identify conflicts caused when users, HPA, GitOps, or another autoscaler simultaneously control `replicas`.
5. Establish a controlled handover process between manual scaling and HPA with observability, rollback, and manifest alignment.
6. Practice scaling without HPA and inspect HPA when a cluster has the Metrics API; explain why CPU targets fail without CPU requests.

> **Practice note:** Commands with write effects should only be run in authorized lab/dev clusters. Before any action, verify context, namespace, and manifest ownership. Never run `kubectl scale` on production workloads just to "see if the autoscaler reacts."

## 2. How Do Deployment, ReplicaSet, and Pods React to Scaling?

In standard deployments, a **Deployment** manages one or more **ReplicaSets**. Each ReplicaSet creates/deletes Pods toward its target replica count; the scheduler assigns new Pods to suitable nodes and kubelet starts containers on nodes.

```mermaid
flowchart TB
    M["Operator / GitOps"] -->|"Writes spec.replicas"| D["Deployment: desired replica count"]
    H["HPA: metrics -> desired replicas"] -->|"Deployment /scale"| D
    D --> C["Deployment controller"]
    C --> RS["ReplicaSet: target Pod count"]
    RS --> Pods["New Pods / Terminating Pods"]
    Pods --> Sch["Scheduler and kubelet"]
    Sch --> Ready["Pods Ready, Service EndpointSlice updates"]
    Metrics["Metrics API: CPU/memory/custom/external"] --> H
    Nodes["Node capacity / node autoscaler"] --> Sch
```

When **no rollout is in progress**, a Deployment normally has one active ReplicaSet and total Pods stabilize around `spec.replicas` once converged. During a rolling update, multiple ReplicaSets may exist and actual Pod counts can temporarily sit **higher or lower than desired** depending on `maxSurge`, `maxUnavailable`, readiness, and termination times.

Easily confused fields:

| Field | Question answered |
| --- | --- |
| `Deployment.spec.replicas` | How many Pods are users/controllers **requesting**? |
| `Deployment.status.replicas` | How many non-terminating Pods does the controller currently observe in aggregate for the Deployment? |
| `Deployment.status.updatedReplicas` | How many Pods run the latest template? |
| `Deployment.status.readyReplicas` | How many Pods are currently Ready? |
| `Deployment.status.availableReplicas` | How many Pods satisfy available criteria, including `minReadySeconds` if set? |
| `ReplicaSet.spec.replicas` | How many Pods is that specific ReplicaSet tasked with maintaining? |
| `HPA.status.currentReplicas` / `desiredReplicas` | How many replicas does the autoscaler observe and propose/set as target? |

Never use `spec.replicas` as proof of "successful scaling." For instance, `spec.replicas=6` with `readyReplicas=2` could mean four Pods are stuck in `Pending`, `ImagePullBackOff`, or failing readiness probes.

### 2.1. Why Scale the Deployment Instead of the ReplicaSet?

When a Deployment owns a ReplicaSet, the **Deployment controller decides how replicas are allocated across ReplicaSets**. You can call the API to edit `ReplicaSet.spec.replicas`, yet the controller will quickly reset it to match the Deployment—and doing so creates confusion during an active rollout.

For Deployment-managed applications, target the **Deployment**:

```bash
kubectl -n scale-lab scale deployment/web --replicas=3
```

Avoid scaling a child ReplicaSet directly and expecting it to persist. With a standalone ReplicaSet unowned by a Deployment, the control model differs and you scale that ReplicaSet directly. Still, for long-lived applications, prefer Deployment to get rolling updates and rollback support.

### 2.2. Impacts of Scaling Up and Down

- **Scale up:** ReplicaSet creates additional Pods, which still must schedule, pull images, mount volumes, and pass readiness probes. API acceptance of `scale` **does not add CPU/RAM to the cluster**.
- **Scale down:** the controller picks Pods to terminate according to its selection logic; apps need graceful shutdown, and Service/EndpointSlices update asynchronously.
- **Persistent storage:** new Pods need compatible volumes and access modes; a shared `ReadWriteOnce` PVC generally cannot attach to multiple Pods across nodes.
- **Disruption control:** PodDisruptionBudgets primarily govern voluntary evictions via the Eviction API; **never treat a PDB as preventing the controller from scaling down** a Deployment when desired replicas decrease.

## 3. Manual Scaling: Preconditions and Verifying Results

### 3.1. What Does `kubectl scale` Modify?

`kubectl scale` updates the desired replica count via the workload's scale interface rather than directly creating Pods. Example:

```bash
kubectl -n scale-lab get deployment web
kubectl -n scale-lab scale deployment/web --replicas=4
kubectl -n scale-lab get deployment web
kubectl -n scale-lab get pods -l app=web -o wide
```

A successful `scale` command proves the API accepted the new **desired replicas**. To evaluate app readiness, also check `READY`, `AVAILABLE`, rollout status, Events, and metrics while watching scaling latency.

If an HPA, GitOps, or another controller manages replicas on that Deployment, the value you set **may be overwritten**. `scale` does not create a "lock" blocking autoscalers.

### 3.2. Using Preconditions to Avoid Stale Overwrites

Suppose before editing, the Deployment has two replicas and the runbook authorizes scaling to three **only if** desired replicas is still two. Use:

```bash
kubectl -n scale-lab scale deployment/web --current-replicas=2 --replicas=3
```

`--current-replicas=2` verifies the current replica count before applying the update; if it has already changed, the command is rejected. This gives the operator a chance to investigate before writing.

**Limitation:** this precondition does not grant exclusive ownership of `replicas`. After a successful scale, an HPA can still recompute and write a different value on its next reconciliation cycle. In multi-writer systems, assign a clear **decision source** rather than relying solely on preconditions.

### 3.3. Inspecting State After Scaling

```bash
kubectl -n scale-lab get deployment web -o wide
kubectl -n scale-lab get deployment web -o yaml
kubectl -n scale-lab get replicasets -l app=web
kubectl -n scale-lab get pods -l app=web -o wide
kubectl -n scale-lab rollout status deployment/web --timeout=180s
kubectl -n scale-lab get events --sort-by=.metadata.creationTimestamp
```

When reading `-o yaml`, inspect `spec.replicas`, `status.readyReplicas`, `status.availableReplicas`, and `status.conditions`. If the workload changed templates and scaled simultaneously, distinguish new-ReplicaSet Pods from old Pods so you do not misread rollout progress.

`kubectl rollout status` is helpful yet **does not replace real service verification**: HPA and readiness can still fluctuate after the command returns.

## 4. HPA Works as a Control Loop

**HorizontalPodAutoscaler** is a controller that adjusts the **replica count of workloads supporting the scale subresource**, such as Deployments or StatefulSets. HPA does not select nodes or launch containers itself; once HPA updates desired replicas, the Deployment/ReplicaSet and scheduler/kubelet handle subsequent steps.

```mermaid
sequenceDiagram
    participant M as Metrics API
    participant H as HPA controller
    participant A as Kubernetes API
    participant D as Deployment controller
    participant K as Scheduler/kubelet
    M-->>H: Current usage metrics
    H->>A: Read current Scale and targets
    H->>H: Compute desired replicas, apply min/max and behavior
    H->>A: Write /scale (desired replicas)
    A-->>D: Deployment replicas change
    D->>K: Create/delete Pods via ReplicaSet
    K-->>A: Pod readiness/status
    A-->>H: Observe on next reconcile cycle
```

HPA normally runs on a cluster-configured periodic reconciliation interval. It does not react instantaneously like a synchronous trigger; metric lag, reconcile intervals, readiness, scheduling, and app startup all affect scaling speed.

### 4.1. Prerequisites for CPU/Memory HPA

For CPU/memory usage HPA, the cluster needs a Metrics API providing Pod metrics, commonly implemented by **Metrics Server**. Local clusters like kind **do not include Metrics Server by default**. Therefore:

- `kubectl top pods` or `kubectl top nodes` reporting the metrics API is unavailable **does not mean the Deployment is broken**.
- An HPA object can exist in the API without being able to compute replicas if metrics are missing.
- For percentage-based CPU utilization, relevant containers must declare `resources.requests.cpu`; the request acts as the denominator converting usage into utilization.
- For memory utilization, the same rule applies to `resources.requests.memory`.
- Custom/external metric HPAs require corresponding API adapters/providers; metrics cannot be derived purely from Kubernetes labels.

Never install Metrics Server from unvetted YAML or disable TLS verification just for a demo. The manual scaling lab below runs **without needing HPA**; the HPA lab is a conditional extension.

### 4.2. How Are Desired Replicas Calculated?

For a suitable metric, the simplified model is:

\[
\text{desiredReplicas} = \left\lceil \text{currentReplicas} \times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}} \right\rceil
\]

Example: currently **3 replicas**, average CPU utilization is **90%** of request, and HPA target is **60%**. Initial estimate:

\[
\left\lceil 3 \times \frac{90}{60} \right\rceil = 5
\]

If `maxReplicas=4` is set, HPA caps the target **at no more than 4** per configuration. Even at 4, the scheduler still might lack nodes to run all four Pods.

This simplified formula explains the core idea. Real HPA logic also considers tolerance, new/unready Pods, missing metrics, rate limits, stabilization windows, and other controller rules. With **multiple metrics**, HPA computes a target per metric and generally selects the largest usable result per its algorithm. Never use simple division alone to assert an exact replica count at a given instant.

### 4.3. `minReplicas`, `maxReplicas`, and `behavior`

| Field | Role | Common mistakes |
| --- | --- | --- |
| `spec.minReplicas` | Minimum replica floor for HPA | Setting too low reduces headroom for spikes |
| `spec.maxReplicas` | Maximum replica ceiling HPA may request | Setting too high when cluster lacks capacity or quota |
| `spec.metrics` | Target metrics (resource/pod/object/external) | Using CPU utilization without CPU requests |
| `spec.behavior.scaleUp` | Policies and stabilization window for scaling up | Scaling too aggressively causes image-pull/connection storms |
| `spec.behavior.scaleDown` | Policies and stabilization window for scaling down | Scaling down too quickly drops capacity during bursty load |
| `status.conditions` | Can HPA read metrics and scale, or is it capped? | Looking only at `TARGETS` without reading reasons/events |

Do not assume HPA scales immediately upon changing `minReplicas`: controller intervals, metric lag, and workload state introduce delay. Verify actual outcomes with `kubectl describe hpa`, Deployment/Pod status, and metrics systems.

### 4.4. Controlling a Workload via `/scale` with an HPA

Example HPA v2:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-hpa
  namespace: scale-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 2
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
    scaleDown:
      stabilizationWindowSeconds: 120
```

This declares an HPA targeting Deployment `web`, between two and five replicas, aiming for 60% average CPU utilization. The 120-second scale-down stabilization window dampens flapping in the demo; real timings depend on controller/cluster settings.

**Have only one intentional autoscaler for replicas:** never point two HPAs at the same Deployment expecting them to "coordinate." When using KEDA or another HPA-generating tool, clarify which controller owns the HPA object and metric pipeline to avoid competing configs.

## 5. Types of Conflicts When Multiple Actors Edit Replicas

### 5.1. Manual `kubectl scale` vs. HPA

Common scenario:

1. HPA reads metrics and calculates replicas should be **2**.
2. An operator manually scales `Deployment.spec.replicas` to **5** during an incident.
3. HPA reconciles on its next tick and resets replicas to **2** based on target/metrics/behavior.
4. The operator runs manual scale to 5 again, causing oscillation.

Both operations are API-valid. This is **control-intent contention**, not necessarily an HTTP `409 Conflict`. Replicas oscillate without any API error.

The clean fix is updating the approved **HPA policy**—for example raising `minReplicas` during the load event—or following a time-bounded **auto-to-manual handover** procedure instead of repeatedly running `scale`.

### 5.2. GitOps/Helm and HPA Both Writing `spec.replicas`

A manifest declares:

```yaml
spec:
  replicas: 2
```

If a GitOps tool continuously enforces that value on the cluster while HPA drives `/scale`, the two systems fight over the replica count. Different apply modes (client-side apply, server-side apply, patch, Helm upgrade) differ in field ownership/merge details, yet the core issue remains **two writers with two sources of truth**.

Recommendations for HPA-managed workloads:

- Designate **HPA as the dynamic replica controller** and manage `minReplicas`/`maxReplicas`/metrics/behavior in your authoritative repo.
- Configure Helm/GitOps not to force `spec.replicas` to a static number. In declarative manifests, typically **omit `spec.replicas` when HPA owns replica counts**, matching your field-management workflow.
- Plan transitions carefully: **removing `replicas` from an existing Deployment manifest can trigger a one-time replica change** depending on apply mode, field ownership, and defaulting. Review diffs and apply in a controlled window before dropping the field.
- Use `managedFields`, audit logs, and sync history to identify actual writers rather than trusting `managed-by` labels alone.

Never try to "beat" GitOps with direct cluster edits when GitOps is the source of truth, because the controller will resync.

### 5.3. Directly Scaling a Child ReplicaSet

If someone scales `ReplicaSet.spec.replicas` from 2 to 6 while the Deployment wants 2, the Deployment controller returns the ReplicaSet to 2. Unlike HPA, **the Deployment already owns the ReplicaSet lifecycle**.

### 5.4. HPA, VPA, and Node Autoscaling

| Controller | What does it adjust? | Conflicts with manual replicas? |
| --- | --- | --- |
| **HPA** | Workload replica count via `/scale` | Can contend with `kubectl scale` or GitOps writing `replicas` |
| **VPA** (if installed) | Recommends/updates CPU/RAM requests/limits per mode and config | Does not directly set replicas, yet sharing CPU/memory metrics can create feedback loops with HPA |
| **Cluster Autoscaler / node autoscaler** | Node count or node pool capacity per its logic | Does not directly write Deployment replicas; adds capacity when Pods are unschedulable |
| **KEDA / external autoscaler** | Creates/manages HPAs or event-driven scaling per config | Avoid multiple independent controllers targeting the same workload/field |
| **Deployment controller** | Pods per spec via ReplicaSets and rolling updates | Continuously reconciles ReplicaSets; not a load-based autoscaler |

HPA increasing replicas does not guarantee new nodes appear. Node autoscalers likewise do not create Pods unless HPA/Deployment raised desired replicas. For CPU/memory, VPA modifying requests alters the denominator of HPA CPU utilization—check interactions carefully if enabling both.

### 5.5. Field Ownership Conflicts vs. Version Conflicts

- **Stale `resourceVersion` / `409 Conflict`:** client tried writing an outdated object version; GET fresh state and recompute changes.
- **Server-Side Apply field ownership conflict:** a manager tries taking over a field owned by another manager; clarify ownership rather than blindly passing `--force-conflicts`.
- **Logic contention with zero API errors:** HPA and GitOps alternately write 2 and 5; every request succeeds while causing churn.

In all cases, the durable fix is designating a single **replica decision source** and standardizing apply mechanics rather than retrying blindly.

## 6. Workflow for Choosing Manual Scaling vs. Autoscaling

### 6.1. When Does Manual Scaling Make Sense?

Manual scaling fits when:

- Running a lab cluster or workload without Metrics API/autoscalers.
- Handling predictable, scheduled demand: load tests, planned events, capacity drills.
- Applying an **approved emergency measure** during an incident, with a defined expiry and owner to restore standard control.
- Isolating probe/scheduling/Pod-creation behavior during a technical test.

In production with HPA, consider adjusting the HPA policy before manual scaling. A manual scale does not fix readiness conditions, broken images, or missing node capacity.

### 6.2. Transitioning from Manual to HPA

Recommended procedure:

1. **Identify the source of truth:** who updates `spec.replicas`, which GitOps tool manages the Deployment, and whether any HPA/KEDA already targets it.
2. **Standardize telemetry:** verify Metrics API works, workloads define proper CPU/memory requests, and targets match SLOs and real load data.
3. **Design bounds:** `minReplicas` high enough for availability, `maxReplicas` within quotas/capacity, plus behavior and stabilization windows to curb oscillation.
4. **Align field ownership:** update GitOps/Helm manifests to stop forcing static replicas, inspecting diffs before applying field removal.
5. **Enable HPA cleanly:** create a single HPA for the target and monitor `AbleToScale`, `ScalingActive`, `ScalingLimited`, and Deployment/Pod readiness.
6. **Observe and tune:** track response times, CPU, Pending Pods, scale lag, 5xx errors, and total cost; adjust policies via the source of truth.

Never interpret `HPA TARGETS=unknown` as a reason to keep manually scaling indefinitely; investigate metrics, requests, and adapters.

### 6.3. Temporary Handover from HPA to Manual During an Incident

A controlled runbook should specify:

- Trigger conditions, approver, expiry window, and exit criteria.
- Target replica count and proof the cluster has sufficient CPU/RAM, quotas, storage, and network headroom.
- How to **consolidate replica control to one source**: e.g., temporarily setting HPA `minReplicas` and `maxReplicas` to the same value if policy allows, or pausing/removing HPA through centrally managed tooling.
- How to prevent GitOps from overwriting the change: update the source of truth or use a supervised pause feature instead of live edits ignored by Git.
- Post-change verification of Pod readiness/latency/errors and a plan to restore normal HPA policy.

**Caution:** deleting an HPA in production removes automated load response when traffic shifts, and recreating it later with old targets may cause sudden scaling swings. Do not treat deleting HPA as the default move. When temporarily "pinning" replicas, setting `minReplicas=maxReplicas` via approved process is often safer to control, while still monitoring capacity and rollback readiness.

### 6.4. RBAC Permissions for Scaling

An operator allowed to view Deployments may not have permission to scale them. For namespaced workloads, query:

```bash
kubectl -n scale-lab auth can-i get deployments
kubectl -n scale-lab auth can-i update deployments/scale
kubectl -n scale-lab auth can-i patch deployments/scale
kubectl -n scale-lab auth can-i get horizontalpodautoscalers
kubectl -n scale-lab auth can-i update horizontalpodautoscalers
```

`deployments/scale` is a subresource that can be granted separately. A role permitted only to update `deployments/scale` cannot necessarily modify images or create RoleBindings; conversely, broad Deployment permissions affect far more than replica counts. Operating HPA also requires system controller permissions and capacity; never grant `cluster-admin` to user accounts just to test scaling.

## 7. Lab A: Manual Scaling on a Test Deployment

This exercise works **without Metrics Server**. Assume a lab cluster with context `kind-lab-k8s`, Docker/kind or equivalent, permissions to create Namespaces/Deployments, and ability to pull Nginx images. **Replace the context with your actual lab cluster context**; never copy commands to production.

### 7.1. Verify context and create namespace

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace scale-lab
```

If `scale-lab` already exists, verify ownership and contents; never overwrite a namespace used for other purposes.

### 7.2. Create a Deployment with requests and readiness

Save `manual-scale-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: scale-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
```

Here, a `100m` CPU request equals 0.1 vCPU and guides scheduler placement while serving as the denominator for HPA CPU utilization. A `64Mi` memory request equals 64 mebibytes. Nodes must have sufficient allocatable capacity for new Pods; otherwise Pods stay `Pending` even though the Deployment has higher desired replicas.

Validate and create resources:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f manual-scale-lab.yaml
kubectl --context=kind-lab-k8s apply -f manual-scale-lab.yaml
kubectl --context=kind-lab-k8s -n scale-lab rollout status deployment/web --timeout=180s
kubectl --context=kind-lab-k8s -n scale-lab get deployment web -o wide
kubectl --context=kind-lab-k8s -n scale-lab get pods -l app=web -o wide
```

Server-side dry-run validates via API server and admission without verifying image pulls or Pod readiness. Namespace `scale-lab` must exist first; otherwise Deployment dry-run fails because the namespace is missing.

### 7.3. Conditional scale from 2 to 3

Before changing, read current replicas:

```bash
kubectl --context=kind-lab-k8s -n scale-lab get deployment web -o yaml
```

If `spec.replicas` is 2, run:

```bash
kubectl --context=kind-lab-k8s -n scale-lab \
  scale deployment/web --current-replicas=2 --replicas=3
kubectl --context=kind-lab-k8s -n scale-lab \
  rollout status deployment/web --timeout=180s
kubectl --context=kind-lab-k8s -n scale-lab \
  get deployment,replicasets,pods -l app=web -o wide
```

Expect Deployment `DESIRED` at 3 and three `Ready` Pods if the cluster has capacity. If the third Pod is not Ready, use `describe pod`, Events, and resource requests to diagnose. Never keep scaling higher if Pods are Pending due to missing CPU.

Notice `Deployment.metadata.generation` increments when `spec.replicas` changes; `observedGeneration` follows asynchronously. `resourceVersion` increments whenever the controller updates status without incrementing `generation`.

### 7.4. Planned scale-down

Assuming a stable lab cluster with no HPA controlling the target, scale back from 3 to 2:

```bash
kubectl --context=kind-lab-k8s -n scale-lab \
  scale deployment/web --current-replicas=3 --replicas=2
kubectl --context=kind-lab-k8s -n scale-lab \
  get deployment web -o wide
kubectl --context=kind-lab-k8s -n scale-lab \
  get pods -l app=web -o wide
```

Watch one Pod get selected for termination and the Deployment converge back to two replicas. For apps receiving real traffic, configure readiness/termination properly and monitor errors; scaling down does not guarantee in-flight requests always complete.

### 7.5. If the operation is rejected

- `Forbidden`: check `kubectl auth can-i update deployments/scale -n scale-lab` and review RBAC.
- `--current-replicas` mismatch: GET the Deployment again to identify who/which controller changed replicas.
- `resourceVersion` conflict: re-read the object and recompute intent; never retry blindly.
- Desired reached 3 yet Ready stays 2: inspect Pod Pending, node pressure, image pulls, and probes; this is a **convergence issue**, not necessarily an HPA conflict.

## 8. Lab B (Optional): Observing HPA Control Replicas

Run this section only if your cluster supports `autoscaling/v2` and has a working CPU Metrics API. **Creating an HPA** changes replica counts; execute only in a verified lab namespace. If your kind cluster lacks Metrics Server, **read the configuration to learn** and skip applying the HPA; you do not need extra addons to meet the core lesson objectives.

### 8.1. Check prerequisites

```bash
kubectl --context=kind-lab-k8s get apiservice v1beta1.metrics.k8s.io
kubectl --context=kind-lab-k8s -n scale-lab top pods
kubectl --context=kind-lab-k8s -n scale-lab get deployment web -o yaml
```

If `kubectl top` returns no data or the APIService is missing/unavailable, stop the CPU HPA lab here. Missing Metrics API **does not mean** the Deployment lab failed.

### 8.2. Save the HPA manifest

Save `web-hpa-lab.yaml` using the HPA v2 manifest from Section 4.4. In this example, Deployment `web` already declares `resources.requests.cpu`, giving HPA a denominator to compute CPU utilization when metrics arrive.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f web-hpa-lab.yaml
kubectl --context=kind-lab-k8s apply -f web-hpa-lab.yaml
kubectl --context=kind-lab-k8s -n scale-lab get hpa web-hpa
kubectl --context=kind-lab-k8s -n scale-lab describe hpa web-hpa
```

Inspect `TARGETS`, `MINPODS`, `MAXPODS`, `REPLICAS`, `Conditions`, and Events. HPA may wait for metrics across several cycles before scaling; never expect "it will scale up after exactly 15 seconds."

If HPA displays `TARGETS: <unknown>/60%`, check the Metrics API, CPU requests, adapter errors, and messages in `describe hpa` before blaming HPA logic.

### 8.3. Observe interaction when manually editing replicas

Only once HPA has metrics and is active in the lab cluster:

```bash
kubectl --context=kind-lab-k8s -n scale-lab scale deployment/web --replicas=4
kubectl --context=kind-lab-k8s -n scale-lab get hpa web-hpa
kubectl --context=kind-lab-k8s -n scale-lab get deployment web -o wide
kubectl --context=kind-lab-k8s -n scale-lab describe hpa web-hpa
```

Wait across several reconciliation cycles and recheck. If HPA calculates a target different from 4, it **may adjust replicas** based on metrics and stabilization/behavior policies; there is no guarantee the final count is 2 or any fixed number, since it depends on actual CPU load, min/max, and the algorithm.

**Distinguish what you observe:** manual scaling is one write event to `/scale`; HPA reconciliation is another write event. Without an HTTP conflict, **control-intent contention** still exists. In real systems, manage HPA and Deployment manifests cleanly at the source of truth as outlined in Section 6.

### 8.4. What happens if a Deployment file with `replicas: 2` is reapplied?

`manual-scale-lab.yaml` intentionally sets `spec.replicas: 2` to demonstrate manual scaling. Once HPA is active, **do not keep reapplying this file periodically** expecting HPA to cleanly own replicas. Depending on apply mode and `managedFields`, you may force desired replicas back to 2 or trigger field-ownership conflicts.

In real GitOps, standardize manifests on a single owner for `replicas`, assess the impact of omitting the field, and monitor the initial transition. Because this lab does not deploy a GitOps pipeline, it explains the mechanism rather than simulating a GitOps controller with a command loop.

### 8.5. Safe cleanup

Once finished, confirm your context and that `scale-lab` **holds only test resources you created**:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n scale-lab get deployment,hpa,pods
kubectl --context=kind-lab-k8s delete namespace scale-lab
```

Deleting the namespace deletes **all namespaced resources** inside it. In shared namespaces, never delete the whole namespace; delete only your test Deployment/HPA after confirming ownership and cleanup rules. Never delete someone else's kind cluster just to wrap up a lab.

## 9. Diagnosing Autoscalers Not Working or "Fighting" Over Replicas

| Symptom | Verification evidence | Hypothesis and action |
| --- | --- | --- |
| `kubectl scale` succeeds yet replicas snap back | `kubectl get hpa`, `describe hpa`, GitOps history, audit logs | HPA/GitOps drives replicas; unify source of truth |
| Deployment ignores direct scale on child ReplicaSet | `get deploy,rs -o yaml`, `ownerReferences` | Deployment controller reconciles; scale Deployment rather than child RS |
| HPA shows `<unknown>` in CPU TARGETS | `kubectl top pods`, `get apiservice`, `describe hpa` | Missing Metrics API, CPU requests, or metric collection errors |
| HPA `ScalingActive=False` | `status.conditions` and Events | Unable to compute valid metric; check specific reason and metric adapter |
| HPA `ScalingLimited=True` | `minReplicas`, `maxReplicas`, and conditions | Algorithm wants beyond min/max or is constrained; review capacity and policy |
| HPA does not scale down right after CPU drops | `behavior.scaleDown`, Events, metric history | Stabilization window and tolerance prevent flapping; don't prematurely call it a bug |
| Desired replicas rise yet Pods stay `Pending` | `describe pod`, node allocatable/taints/quota | Scheduler lacks capacity, node autoscaler or quota not met |
| HPA adds replicas yet latency stays high | Request rate, concurrency, saturation, readiness, downstream | Bottleneck isn't Pod count or new Pods aren't Ready |
| Multiple HPAs/KEDAs target one Deployment | `get hpa -o yaml`, `targetRef`, `ownerReferences`, managers | Remove duplicate control source per runbook |
| HPA CPU math shifts sharply after request edits | `resources.requests.cpu`, VPA, and CPU usage | CPU utilization denominator changed; coordinate VPA/HPA policies |
| Replicas oscillate sharply after every sync | Audit logs, GitOps sync, `managedFields` | Multiple writers on `spec.replicas`; enforce clear ownership |
| HPA or operator gets `403 Forbidden` | `kubectl auth can-i` on exact resource/subresource | Verify legitimate RBAC permissions; avoid granting cluster-admin |
| Scale-down causes 5xx while Pods terminate | Readiness, EndpointSlices, `preStop`, grace period, LB | Tune graceful shutdown, readiness, and strategy from observations |

### 9.1. Inspection Sequence When HPA Does Not Adjust Replicas

Use the right context/namespace and substitute actual workload names:

```bash
kubectl -n scale-lab get hpa
kubectl -n scale-lab describe hpa web-hpa
kubectl -n scale-lab get deployment web -o yaml
kubectl -n scale-lab get pods -l app=web -o wide
kubectl -n scale-lab top pods
kubectl -n scale-lab get events --sort-by=.metadata.creationTimestamp
```

Then ask in order:

1. Does an HPA reference the exact `scaleTargetRef` for this Deployment?
2. Is the HPA fetching metrics, or showing `unknown` / `ScalingActive=False`?
3. Are CPU/memory requests and metric target definitions valid?
4. Is the HPA capped by `minReplicas`/`maxReplicas` or `behavior`?
5. Did HPA raise replicas while scheduler/kubelet failed to bring Pods Ready?
6. Do audit logs/GitOps syncs show another actor overwriting `replicas` after HPA?

Never respond by randomly deleting Pods. If the issue is missing metrics or field ownership, the ReplicaSet will keep reconciling to the wrong target and the problem will recur.

## 10. Designing Autoscaling for Safe Operations

### 10.1. Capacity planning

HPA scales **Pod counts**, not node CPU/RAM directly. Before choosing `maxReplicas`, estimate demand:

```text
CPU requested at max    = maxReplicas × CPU request per Pod
Memory requested at max = maxReplicas × Memory request per Pod
```

If each Pod in a Deployment requests `100m CPU` and `64Mi memory`, `maxReplicas=5` needs at least **500m CPU** and **320Mi memory** in requests for the five app Pods alone (excluding `kube-system`, overhead, DaemonSets, rolling update surge, and sidecars). To survive node failures or rolling updates, reserve capacity beyond this baseline.

### 10.2. Readiness, rollouts, and convergence lag

HPA can raise desired replicas from 2 to 5 faster than new Pods become Ready. Deployment rollouts and Service EndpointSlices also introduce control latency. Monitor simultaneously:

- `spec.replicas`, `readyReplicas`, `availableReplicas`, `updatedReplicas`.
- Pod `Pending`, image pulls, readiness probes, node pressure, and requests/limits.
- Application health: request rate, latency, 5xx errors, queue depth, CPU/memory saturation.
- HPA conditions and last scale timestamps; avoid mistaking stabilization windows for failures.
- Cost: higher replicas increase compute demand and may trigger node autoscalers.

**PodDisruptionBudget does not make scale-down zero-disruption**; combine readiness, graceful shutdown, routing, and capacity planning.

### 10.3. HPA and GitOps Need Clear Ownership Contracts

Document ownership as an operational contract:

| Area | Proposed owner |
| --- | --- |
| Image, env, Pod template, probes, resources | GitOps / Deployment manifest |
| `minReplicas`, `maxReplicas`, metrics, and behavior | Operations-managed HPA manifest |
| Dynamic replica count while HPA runs | HPA / autoscaling controller |
| Emergency override authority | Approved runbook with expiry and audit |
| Node capacity | Infrastructure / node autoscaler and platform team |
| State monitoring | Metrics/alerts/dashboards paired with Kubernetes status |

Such separation pinpoints where to make changes: to keep more spare replicas, raise `minReplicas` at the source of truth; to reduce cold-start errors, fix readiness/startup and performance; to fix Pending from missing nodes, check node autoscalers and quotas.

## 11. Self-Check Exercises

### Exercise 1 — Distinguishing desired and available

A Deployment has `spec.replicas=5`, `status.replicas=5`, yet `readyReplicas=2` and `availableReplicas=2`. Can you claim autoscaling increased serving capacity 2.5x? Name at least four pieces of evidence to check before raising `maxReplicas`.

### Exercise 2 — Intent contention without 409 errors

A GitOps pipeline applies `replicas: 2` every few minutes while an HPA targeting CPU recommends five replicas. No `409` errors appear, yet replicas oscillate `2 ↔ 5`. Identify the two sources of truth, analyze the impact on readiness, and propose a manifest transition plan that avoids sudden capacity drops.

### Exercise 3 — Calculating CPU-based scale

An HPA has `currentReplicas=4`, current CPU utilization 75%, target 50%, `minReplicas=2`, and `maxReplicas=5`. Using the simplified formula, what is the raw desired replica count, and what is the capped result? Why might actual results differ from the instantaneous calculation?

### Exercise 4 — Evaluating autoscaler layers

A team raises `maxReplicas` to 20 while the node pool only holds resources for six Pods. Should you inspect HPA, scheduler, node autoscaler, resource quotas, or VPA first? Describe each component's role and show why a successful scale command does not guarantee served traffic.

### Exercise 5 — Emergency intervention

A production workload is overloaded, HPA sits at `maxReplicas=6`, and all six Pods are Ready. An on-call engineer proposes `kubectl scale --replicas=12`. Draft a short runbook: what to verify, which config source to edit, how to handle HPA, what conditions to monitor, and when to revert.

### Exercise 6 — RBAC and field ownership

An account can `get deployments` but cannot `update deployments/scale`. Can it view replica counts? Can it scale? If granted `update deployments/scale`, does it automatically gain permission to edit images or Secrets? If Server-Side Apply reports an ownership conflict, why won't adding RBAC permissions necessarily resolve it?

## 12. Key Takeaways

- **Scale the Deployment**, not a child ReplicaSet, for persistent replica changes.
- **`spec.replicas` is a target; `readyReplicas`/`availableReplicas` are achieved states.** Scheduler, nodes, probes, and app health determine real capacity.
- **`kubectl scale` can be reverted by HPA/GitOps**; this is usually control-intent contention rather than an HTTP conflict.
- **HPA adjusts replicas via `/scale` from metrics.** CPU targets require valid requests and a working Metrics API.
- **Keep a single controller owning dynamic replica counts.** Manage HPA policy at the source of truth and keep GitOps manifests from pinning static `spec.replicas`.
- **Manual ↔ auto transitions require a runbook.** Verify ownership, metrics, min/max, capacity, RBAC, readiness, audit trail, and rollback.
- **Autoscaling does not fix every bottleneck.** Pending Pods, image pulls, storage, networking, downstreams, and readiness bugs must be diagnosed at their root cause.

### References

- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/)
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)
- [Kubernetes — HorizontalPodAutoscaler API v2](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/horizontal-pod-autoscaler-v2/)
- [Kubernetes — Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/)
- [Kubernetes — Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [kubectl scale](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_scale/)
- [kubectl autoscale](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_autoscale/)
