# RollingUpdate, Partition, and Controlled Update Strategies

> **Chapter:** StatefulSet  
> **Context:** With Deployments, Pods are usually treated as interchangeable replicas. StatefulSet is designed for workloads needing **stable Pod identity**, deliberate creation/deletion ordering, and—when configured—**dedicated persistent volumes per replica**. Consequently, changing a StatefulSet's version is not merely swapping an image: it must preserve data safety, cluster join order, availability, and cross-version compatibility. This lesson focuses on `RollingUpdate`, `partition`, `OnDelete`, and controlled update workflows following Kubernetes desired-state principles.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **StatefulSet → stable ordinal Pod** mechanism and the roles of headless Services, `volumeClaimTemplates`, ControllerRevisions, and the controller.
2. Understand `spec.updateStrategy.type: RollingUpdate`, updating from **highest ordinal to lowest**, and wait conditions for new Pods to be `Running`/`Ready`.
3. Use `rollingUpdate.partition` to keep a subset of Pods on an older revision, update targeted groups deliberately, and verify each ordinal.
4. Distinguish `RollingUpdate` from `OnDelete`; describe the effects of `podManagementPolicy`, `minReadySeconds`, and resource limits.
5. Create a three-replica StatefulSet with a headless Service, update a version marker from `v1` to `v2`, step `partition` down `3 → 2 → 1 → 0`, and observe real results.
6. Recognize rollouts stuck due to readiness, image, storage, or quorum issues; understand the scenario where **reverting the template still requires intervening on the broken Pod**.
7. Build safe upgrade/rollback plans for databases, brokers, and sharded/replicated systems with PVCs, without mistaking Kubernetes operations for data migrations.
8. Apply `kubectl get/describe/rollout`, ControllerRevisions, Pod Events, and DNS to diagnose across the right layers.

---

## 1. Why Does StatefulSet Need Its Own Update Strategy?

StatefulSet is typically used when each replica has a **distinct identity**. Consider a three-member data cluster:

```text
db-0   → stable member 0, has its own volume
db-1   → stable member 1, has its own volume
db-2   → stable member 2, has its own volume
```

When Pod `db-1` is replaced, Kubernetes seeks to recreate **a Pod with the same name `db-1`** and, when PVCs are properly configured, reattach the data claim belonging to that ordinal. Pod IP and node may change, yet the name and Pod–PVC association are preserved under the StatefulSet contract.

For stateless apps using Deployment, new Pods can be created and old Pods removed freely as long as capacity and readiness suffice. For StatefulSet, the order and identity of individual Pods can impact:

- Quorum and leader election.
- Protocol compatibility among members.
- Replication, WAL/snapshot recovery, and shard synchronization.
- Volumes that attach to only one node at a time, such as `ReadWriteOnce`.
- Risks of two processes writing to the same data or unflushed data.
- Time required for a new Pod to catch up on data and become truly safe to serve.

**First conclusion:** Kubernetes provides an ordered Pod replacement mechanism; it **does not know** which replica holds leadership/quorum or whether an upgrade is data-format compatible. The application or operator must enforce those safety conditions.

### 1.1. Object Diagram

```mermaid
flowchart TB
    OP["StatefulSet Manifest: replicas, template, updateStrategy"] --> STS["StatefulSet controller"]
    STS --> R0["Pod store-0"]
    STS --> R1["Pod store-1"]
    STS --> R2["Pod store-2"]
    STS --> REV["ControllerRevision: template history"]
    H["Headless Service: store-headless"] -. "DNS by ordinal" .-> R0
    H -. "DNS by ordinal" .-> R1
    H -. "DNS by ordinal" .-> R2
    PVC0["PVC data-store-0"] --> R0
    PVC1["PVC data-store-1"] --> R1
    PVC2["PVC data-store-2"] --> R2
```

The PVC links in the diagram apply **when `volumeClaimTemplates` is present**; not every StatefulSet creates PVCs. Headless Services provide network identity; they do not directly guarantee traffic load balancing or data consistency.

### 1.2. How StatefulSet Differs from Deployment

| Characteristic | Deployment | StatefulSet |
| --- | --- | --- |
| Pod identity | Names dynamically generated; Pods are interchangeable | Stable ordinal-based names, e.g., `store-0` |
| Replicas | Multiple Pods sharing a template, usually stateless | Pods have ordinals and potentially distinct roles |
| Storage | Can mount PVCs, but cannot auto-generate per-replica PVCs from a Pod template | `volumeClaimTemplates` enables per-ordinal PVCs |
| Per-Pod identity DNS | Typically accessed through a Service | Can use a headless Service and stable Pod names |
| Default update | Rolling update using Deployment parameters | Ordered rolling update by ordinal |
| Subset control | Depends on release design/strategy | `rollingUpdate.partition` sets the ordinal update threshold |
| Manual per-Pod update | Possible, but not a primary mechanism | `OnDelete` lets operators selectively replace Pods |
| Data safety | Application responsibility | Still application responsibility; StatefulSet only stabilizes identity/volumes |

Do not choose StatefulSet merely because an application uses a database behind it. A **stateless** HTTP API accessing a database via a Service should normally still use a Deployment.

---

## 2. Stable Identity, Ordinals, and Network Identity

### 2.1. Ordinals Are Pod Sequence Numbers

By default, StatefulSet `store` with `replicas: 3` has Pods:

```text
store-0
store-1
store-2
```

The indices `0`, `1`, `2` are **ordinals**. Kubernetes supports configuring a non-zero starting ordinal on compatible versions; in this lesson we use the default `0..replicas-1` for clarity.

Under standard ordered strategies:

- Scale-up: creates `store-0`, then `store-1`, then `store-2`, respecting `podManagementPolicy` wait rules.
- Scale-down: deletes from highest ordinal downward.
- Rolling update: replaces Pods from **highest ordinal to lowest**, waiting for health.

Ordinal-ordered updates handle one Pod at a time, yet **the highest ordinal does not automatically mean follower, safe canary, or least critical replica**. A database system can elect a leader on any ordinal.

### 2.2. Pod Names and Stable DNS

Suppose:

```yaml
metadata:
  name: store
spec:
  serviceName: store-headless
```

with a headless Service in the same namespace:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: store-headless
spec:
  clusterIP: None
  selector:
    app: store
  ports:
    - name: client
      port: 8080
```

In namespace `stateful-lab`, Pods can be addressed via:

```text
store-0.store-headless.stateful-lab.svc.cluster.local
store-1.store-headless.stateful-lab.svc.cluster.local
store-2.store-headless.stateful-lab.svc.cluster.local
```

`cluster.local` is a common domain, **not fixed across all clusters**. DNS returns records for qualifying endpoints; readiness, DNS caching, and `publishNotReadyAddresses` (if intentionally configured) affect discovery in specific cases.

**A headless Service (`clusterIP: None`) has no virtual ClusterIP for load balancing like a regular Service.** It is typically used to discover addresses of specific StatefulSet members. When clients need a single access point balanced across Ready backends, create a separate `ClusterIP` Service.

### 2.3. Stable Identity Does Not Mean Immortal Pods

When `store-2` is updated:

1. The controller requests deletion of the old `store-2` Pod.
2. The old Pod exits via graceful termination.
3. A new Pod **with the same name `store-2`** is created from the target revision.
4. The scheduler may place the Pod on a different node.
5. The new Pod may receive a different IP.
6. If dedicated PVCs are used, the matching claim is reattached when storage constraints permit.

Thus, **name** and claim binding remain stable, while **UID, IP, runtime timestamps, and node** can change. Clients must implement reconnect/retry logic and never treat an old Pod IP as immutable.

---

## 3. Structure of StatefulSet's `updateStrategy`

In a StatefulSet, update strategy lives at:

```yaml
spec:
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 0
```

This is a **manifest snippet**, not a standalone resource.

### 3.1. Two Primary Strategies

| `type` | Behavior when `spec.template` changes | Controlled by operator via |
| --- | --- | --- |
| `RollingUpdate` | Controller automatically replaces eligible Pods following StatefulSet order | `rollingUpdate.partition`, template, and health |
| `OnDelete` | Controller **does not automatically replace** existing Pods just because template changed | Manually deleting specific Pods; controller recreates them with the new template |

By default, StatefulSet uses `RollingUpdate` if no other strategy is specified. In real deployments, specify the strategy explicitly so reviewers understand intent.

### 3.2. Template Updates Differ from Replica Scaling

Fields in StatefulSet serve distinct roles:

```yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: app
          image: example.invalid/app:v2
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 2
```

- Changing `spec.template` (image, env, command, Pod labels/annotations, etc.) expresses intent for a **new revision**.
- Changing `spec.replicas` expresses intent to **increase/decrease Pod count**.
- Changing `updateStrategy.rollingUpdate.partition` determines **which ordinals get updated** to the new template.
- Changing `volumeClaimTemplates` is not a normal PVC schema upgrade and many fields are immutable; a separate storage plan is needed.

Do not confuse with Deployment: Deployment uses `spec.strategy`, whereas StatefulSet uses **`spec.updateStrategy`**. StatefulSet also lacks Deployment's `progressDeadlineSeconds` for an equivalent rollout deadline.

### 3.3. `partition` Is an Ordinal Threshold, Not a Percentage

Core definition:

> Under `RollingUpdate`, Pods with ordinals **greater than or equal to `partition`** are updated to the new `spec.template`; Pods with ordinals **less than `partition`** stay on the older revision when the template changes.

With default `store-0`, `store-1`, `store-2`:

| `partition` | Pods updated when template changes | Pods kept on older revision |
| ---: | --- | --- |
| `3` | None of the three Pods | `store-0`, `store-1`, `store-2` |
| `2` | `store-2` | `store-0`, `store-1` |
| `1` | `store-2`, then `store-1` | `store-0` |
| `0` | `store-2`, `store-1`, `store-0` | No Pod held back solely by partition |

If `partition` is **greater than or equal to the replica count** (with default 0-based ordinals), no Pod meets the threshold to roll out; this acts as a way to "freeze" template updates. For StatefulSets with a non-zero `.spec.ordinals.start`, compare against **actual ordinals**, rather than inferring the update set from `replicas` alone.

### 3.4. Partition Is Not a Count of New Replicas

A common mistake:

```yaml
replicas: 5
rollingUpdate:
  partition: 2
```

This does **not** mean "update only 2 Pods." With default ordinals `0..4`, the eligible ordinals are `2, 3, 4`—that is **three Pods**. Partition is an ordinal cutoff:

```text
0, 1  |  2, 3, 4
old   |  eligible for new template
```

Calculate using ordinals, rather than treating `partition` like `maxSurge` or a canary percentage.

---

## 4. In What Order Does `RollingUpdate` Replace Pods?

When `spec.template` changes under `type: RollingUpdate`, the StatefulSet controller generally updates **from highest ordinal to lowest ordinal** within the range not blocked by `partition`.

With three Pods:

```mermaid
flowchart TD
    A["v2 template applied"] --> P{"partition = 0?"}
    P -->|Yes| T2["Replace store-2 with v2 revision"]
    T2 --> R2{"store-2 Running and Ready, minReadySeconds met?"}
    R2 -->|No| HOLD2["Wait; do not update store-1"]
    HOLD2 --> R2
    R2 -->|Yes| T1["Replace store-1 with v2 revision"]
    T1 --> R1{"store-1 Running/Ready?"}
    R1 -->|No| HOLD1["Wait; do not update store-0"]
    HOLD1 --> R1
    R1 -->|Yes| T0["Replace store-0 with v2 revision"]
    T0 --> R0{"store-0 Running/Ready?"}
    R0 -->|Yes| DONE["Complete per controller conditions"]
```

The diagram assumes a valid Pod template, three existing Pods, `RollingUpdate` strategy, and no special mechanisms altering order. The controller reconciles asynchronously; exact second-by-second timing is not fixed.

### 4.1. What Does `OrderedReady` Mean Here?

`podManagementPolicy: OrderedReady` is the default policy for many StatefulSet Pod management actions. It governs creation/scaling ordering and wait conditions. During a `RollingUpdate`, the controller waits for an updated Pod to be **Running and Ready** before proceeding to lower-ordinal Pods.

**Risk:** A v2 Pod that fails readiness blocks rollout progress to the remaining ordinals. This acts as a workload-availability safeguard, though it does not guarantee full data synchronization or quorum safety.

### 4.2. Does `podManagementPolicy: Parallel` Make `RollingUpdate` Parallel?

Not in the way commonly misunderstood. `podManagementPolicy: Parallel` primarily changes how StatefulSet creates/deletes Pods during certain scaling operations; **it does not turn an ordered `RollingUpdate` into simultaneous updates of all ordinals**.

For controlled rollouts, design around `updateStrategy`, partitions, readiness checks, and—where supported by your version—explicitly supported concurrency parameters. Never set `Parallel` assuming Pods will all roll out concurrently.

### 4.3. `minReadySeconds` as an Additional Safeguard

Example:

```yaml
spec:
  minReadySeconds: 10
```

This requires a newly updated Pod to stay Ready for a minimum duration before being counted Available for progression. It helps avoid probes turning green briefly and immediately failing.

Still, **Ready does not equal a stable leader or completed replication**. For databases/brokers, add application-level health checks or verification steps.

### 4.4. There Is No Absolute Zero-Downtime Guarantee

Even when updating one Pod at a time:

- A two-member cluster without spare quorum can suffer disruption.
- A new Pod may report Ready before catching up on data replication.
- Storage attach/detach takes time.
- Clients holding connections to old Pods may encounter resets.
- A Pod acting as leader may require leadership transfer before termination.
- Rollout policies only evaluate Kubernetes-provided signals, not transaction consistency.

**Treat StatefulSet `RollingUpdate` as a stepwise execution mechanism**, not an HA/durability certification.

---

## 5. Partition as a Staged Rollout Tool

Partition turns "update all Pods" into **observable stages**.

Suppose a StatefulSet has three Pods `web-0`, `web-1`, `web-2` currently on v1:

```text
Start:
web-0 = v1
web-1 = v1
web-2 = v1
```

The operator updates the Pod template to v2 while keeping:

```yaml
rollingUpdate:
  partition: 3
```

The existing Pods remain unchanged:

```text
partition = 3
web-0 = v1
web-1 = v1
web-2 = v1
```

Next, lower the partition step by step:

```text
partition = 2
web-0 = v1
web-1 = v1
web-2 = v2  ← verify before continuing

partition = 1
web-0 = v1
web-1 = v2  ← verify
web-2 = v2

partition = 0
web-0 = v2  ← verify
web-1 = v2
web-2 = v2
```

### 5.1. Strengths of Staged Rollouts

- Keeps selected ordinals pinned to a known-good revision.
- Creates **real-world observation gates** before lowering the partition further.
- Lets you validate protocol compatibility, metrics, replication, and readiness after each Pod.
- Coordinates version upgrades with external migration or config steps.

### 5.2. Important Limitations

Partition **is not** percentage-based traffic canarying. If only `web-2` runs v2, it may receive varying traffic shares depending on Services, clients, topology, and app type.

Partition also does not understand **leader/follower roles**. If the highest-ordinal replica happens to be leader, upgrading it first can trigger failover; safety requires application/operator role checks and drain/leadership-transfer procedures.

**Canarying here means *ordinal/revision* canarying**, without automatically bounding traffic percentages or business blast radius.

### 5.3. Pods Below the Partition Keep the Old Revision Even When Replaced

In a partitioned StatefulSet, Pods below the threshold are recreated from the corresponding **old revision** if deleted, honoring the staged rollout contract. Do not delete `web-0` while `partition: 2` expecting it to jump to v2; it is intentionally held at the old revision by policy.

Conversely, Pods at or above the partition are created with the new revision as updates proceed. Inspect the actual Pod template/container image or revision hash directly rather than merely counting Pods.

---

## 6. Hands-On Lab: Updating a Three-Replica StatefulSet from v1 → v2

This lab uses an NGINX HTTP app strictly to **observe rollout ordering**, not to represent a real database system. Each Pod outputs **its Pod name and release marker** so you can verify exactly which ordinal runs `v1` or `v2`.

> **Safety boundary:** Run on a test cluster and a namespace dedicated exclusively to this exercise. Check context, RBAC, quotas, and node resources. This lab **omits PVCs** to avoid requiring a StorageClass; do not interpret it as proof of stateful data protection. Practical PVC considerations are covered later.

### 6.1. Verify Target Cluster

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create statefulsets.apps -n sts-rollout-lab
kubectl auth can-i create services -n sts-rollout-lab
```

Ensure you are connected to the **right cluster**. API permissions do not guarantee admission, capacity, or image pulls; if permissions are missing, do not bypass policies.

Create a dedicated namespace:

```bash
kubectl create namespace sts-rollout-lab
kubectl get namespace sts-rollout-lab
```

If the namespace already exists and you do not know who owns it, **do not delete or overwrite it**. Use a different authorized lab namespace and adjust all names in the examples.

### 6.2. Manifest: Headless Service, Client Service, and StatefulSet

Save as `stateful-rollout.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rollout-web-headless
  namespace: sts-rollout-lab
  labels:
    app: rollout-web
spec:
  clusterIP: None
  selector:
    app: rollout-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: rollout-web
  namespace: sts-rollout-lab
  labels:
    app: rollout-web
spec:
  type: ClusterIP
  selector:
    app: rollout-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: rollout-web
  namespace: sts-rollout-lab
  labels:
    app: rollout-web
spec:
  serviceName: rollout-web-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  minReadySeconds: 5
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: rollout-web
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 3
  template:
    metadata:
      labels:
        app: rollout-web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:stable-alpine
          command:
            - /bin/sh
            - -ec
          args:
            - |
              printf 'pod=%s\nrelease=%s\n' "$HOSTNAME" "$RELEASE_ID" \
                > /usr/share/nginx/html/index.html
              exec nginx -g 'daemon off;'
          env:
            - name: RELEASE_ID
              value: "v1"
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

**Why no `volumeClaimTemplates`?** This lesson isolates **RollingUpdate/partition** behavior. Adding PVCs makes outcomes depend on StorageClass/CSI and PV policies. For real persistent data, add PVCs and verify data survival across Pod replacement before considering production release.

**Why two Services?**

- `rollout-web-headless`: used as StatefulSet's `serviceName` to support per-Pod DNS names.
- `rollout-web`: standard `ClusterIP` Service for clients sending HTTP requests to any Ready Pod without caring which one.

Both Services select Pods via `app: rollout-web`. Matching a Service's name to the StatefulSet's name **creates no automatic link**; the linkage comes from `spec.serviceName`, selectors, and Pod labels.

**Why start with `partition: 3`?** On initial StatefulSet creation, all three Pods are created with template v1. Setting `partition` to 3 **freezes future automatic updates** once you change the template to v2 until you deliberately lower the threshold.

**Security note:** Standard NGINX images often run with default privileges and writable paths/ports as packaged. This is a lab, not a Pod Security Restricted production setup. In environments enforcing non-root/read-only filesystems, use approved images, appropriate ports/writable mounts, and proper `securityContext` rather than disabling policies. Production should pin images by digest rather than relying on `stable-alpine`.

### 6.3. Validate and Apply

```bash
kubectl apply --dry-run=client -f stateful-rollout.yaml
kubectl apply --dry-run=server -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml
```

Server dry-run exercises cluster permissions/validation/admission without actually creating Pods. Because the namespace already exists from the previous step, we avoid the dry-run issue where dependent resources fail to see a not-yet-created namespace.

Inspect:

```bash
kubectl -n sts-rollout-lab get statefulsets,services,pods -o wide
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
kubectl -n sts-rollout-lab describe statefulset rollout-web
kubectl -n sts-rollout-lab get events --sort-by=.lastTimestamp
```

Wait for all three Pods to become Ready:

```bash
kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-0 --timeout=180s

kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-1 --timeout=180s

kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-2 --timeout=180s
```

Under `OrderedReady`, `rollout-web-1` is normally created after `rollout-web-0` meets the required condition, and `rollout-web-2` after `rollout-web-1`. Creation timing and status updates depend on the controller and kubelet.

### 6.4. Verify Pod Names and v1 Release

```bash
kubectl -n sts-rollout-lab get pods -l app=rollout-web -o wide

kubectl -n sts-rollout-lab exec rollout-web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-2 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Expected output:

```text
pod=rollout-web-0
release=v1

pod=rollout-web-1
release=v1

pod=rollout-web-2
release=v1
```

These are three separate outputs from three Pods; the listing above illustrates them together, while each command returns two lines for its Pod.

Check StatefulSet status:

```bash
kubectl -n sts-rollout-lab get statefulset rollout-web

kubectl -n sts-rollout-lab get statefulset rollout-web \
  -o jsonpath='{.status.readyReplicas}{" ready\n"}{.status.currentRevision}{" current\n"}{.status.updateRevision}{" update\n"}'
```

Before updating the template, `currentRevision` and `updateRevision` usually point to the same revision; during a staged update, they can differ.

---

## 7. Observing Stable DNS and Client Service Path

### 7.1. Create a Client Pod

Use BusyBox for simple DNS/HTTP checks:

```bash
kubectl -n sts-rollout-lab run probe-client \
  --image=busybox:1.36 \
  --restart=Never --command -- sleep 3600

kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/probe-client --timeout=120s
```

If the client Pod fails to start due to image, quota, or policy, read Events before assuming the Service is broken.

### 7.2. Test Per-Ordinal DNS

```bash
kubectl -n sts-rollout-lab exec probe-client -- \
  nslookup rollout-web-0.rollout-web-headless

kubectl -n sts-rollout-lab exec probe-client -- \
  nslookup rollout-web-1.rollout-web-headless

kubectl -n sts-rollout-lab exec probe-client -- \
  nslookup rollout-web-2.rollout-web-headless
```

Full name if using the default cluster domain:

```text
rollout-web-0.rollout-web-headless.sts-rollout-lab.svc.cluster.local
```

Queries from Pods in the same namespace typically resolve the short form `rollout-web-0.rollout-web-headless`. If DNS does not resolve immediately upon creation, check readiness, CoreDNS, headless endpoints, and negative DNS caching; do not confuse DNS propagation delay with data loss.

### 7.3. Call Each Member Directly

```bash
kubectl -n sts-rollout-lab exec probe-client -- \
  wget -qO- http://rollout-web-0.rollout-web-headless/

kubectl -n sts-rollout-lab exec probe-client -- \
  wget -qO- http://rollout-web-1.rollout-web-headless/

kubectl -n sts-rollout-lab exec probe-client -- \
  wget -qO- http://rollout-web-2.rollout-web-headless/
```

These three commands prove each Pod has a DNS identity and can serve HTTP to the lab client. They do not prove replication/quorum because the app in this example is an independent web server.

### 7.4. Call the Standard Load-Balanced Service

```bash
kubectl -n sts-rollout-lab exec probe-client -- \
  wget -qO- http://rollout-web/

kubectl -n sts-rollout-lab get endpointslices \
  -l kubernetes.io/service-name=rollout-web -o yaml
```

`rollout-web` is a ClusterIP Service that picks among Ready Pods. There is no guarantee consecutive HTTP requests hit different Pods. To verify all ordinals, use per-Pod DNS as in section 7.3 and EndpointSlice status rather than inferring from a few load-balanced requests.

### 7.5. Never Delete the Headless Service Mid-Rollout

StatefulSet can continue keeping Pods alive if the headless Service breaks, yet members can lose DNS identities and cluster discovery. In stateful environments, deleting the headless Service or changing `serviceName` is not a normal release step.

Confirm DNS/Services are healthy and monitor discovery capability before lowering the partition in the next step.

---

## 8. Stage 1: Change Template to v2 While Keeping `partition: 3`

### 8.1. Change Only the Release Marker in the Manifest

In `stateful-rollout.yaml`, keep `partition: 3` and change:

```diff
           env:
             - name: RELEASE_ID
-              value: "v1"
+              value: "v2"
```

This is a diff excerpt, not standalone YAML.

Run:

```bash
kubectl diff -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml

kubectl -n sts-rollout-lab get statefulset rollout-web -o yaml
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
```

### 8.2. What Happens?

- StatefulSet receives the **new template with `RELEASE_ID=v2`**.
- The controller generates a new corresponding revision.
- `partition` is 3, while existing Pods only have ordinals `0`, `1`, `2`.
- **No Pod has ordinal ≥ 3**, so the controller **does not replace** any Pod solely from the template update.

Expected state:

```text
rollout-web-0 → v1
rollout-web-1 → v1
rollout-web-2 → v1

StatefulSet spec.template → v2
updateStrategy.partition  → 3
```

Verify instead of assuming from tables:

```bash
kubectl -n sts-rollout-lab exec rollout-web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-2 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

If all three still return `release=v1`, you have observed the v2 template declared without being rolled out to existing Pods due to the partition.

### 8.3. Inspect ControllerRevision

```bash
kubectl -n sts-rollout-lab get controllerrevisions.apps
kubectl -n sts-rollout-lab describe statefulset rollout-web
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
```

StatefulSet uses ControllerRevisions to record template/update history; Pods carry the `controller-revision-hash` label indicating which revision they belong to.

Read directly:

```bash
kubectl -n sts-rollout-lab get sts rollout-web \
  -o jsonpath='{.status.currentRevision}{"\n"}{.status.updateRevision}{"\n"}'
```

Right after changing the template, `updateRevision` differs from `currentRevision` even while all Pods remain on v1. **Do not treat StatefulSet's `spec.template` as proof that every Pod is running that version.**

### 8.4. Is `kubectl rollout status` Enough?

No. With a **partitioned update**, rollout status reflects only the Pod subset the controller is currently permitted to update. Even if a tool reports complete or shows no error, you must still record:

- What the current partition is.
- Which ordinals are actually running the new revision.
- `currentRevision`, `updateRevision`, `updatedReplicas`.
- Readiness and application test results per ordinal.

Notably, `partition: 3` in the lab keeps **all three Pods on the old version**. A generic rollout status message therefore cannot replace per-ordinal verification.

---

## 9. Stage 2: `partition: 2` — Update Only the Highest Ordinal

### 9.1. Update Partition in the YAML Source

In `stateful-rollout.yaml`:

```diff
   updateStrategy:
     type: RollingUpdate
     rollingUpdate:
-      partition: 3
+      partition: 2
```

Keep `RELEASE_ID: v2`. Run:

```bash
kubectl diff -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml

kubectl -n sts-rollout-lab get pods -l app=rollout-web -w
```

You can watch in a separate terminal and cancel `-w` with `Ctrl+C` after observing.

### 9.2. Expected Outcome

The StatefulSet controller updates `rollout-web-2`, as it is the only Pod with ordinal ≥ 2:

```text
rollout-web-0 → v1
rollout-web-1 → v1
rollout-web-2 → v2
```

Replacing the Pod keeps the name `rollout-web-2` **unchanged**, while Pod UID, IP, node, and start time change. Never conclude a Pod was not replaced just because its name did not change.

Read accurately:

```bash
kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-2 --timeout=180s

kubectl -n sts-rollout-lab exec rollout-web-2 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

In addition to `Ready`, wait for `minReadySeconds` and check controller status to confirm the update stage completed. The `v1/v2` markers returned in this example are **lab application-level signals**, not purely Kubernetes fields.

### 9.3. Why Pause at This Stage?

In real stateful workloads, before upgrading the second member you should check:

1. Does v2 handshake cleanly with v1 members at the protocol level?
2. Has the v2 replica caught up on replication/logs?
3. Does quorum remain intact if another replica is disrupted?
4. Did the new Pod attach the **correct PVC** for its ordinal rather than the wrong dataset?
5. Are latency, error rates, CPU/memory, disk I/O, and replication lag normal?
6. Are there any schema/protocol incompatibilities with v1 replicas?
7. Do the new Pod's DNS name and Service endpoints work?
8. Does the application permit rolling back v2 → v1 once data is written in the new format?

**Green readiness is necessary, not always sufficient.** A database replica may return TCP 200 or pass a generic HTTP health endpoint while still catching up on sync or unsafe to accept writes.

---

## 10. Stages 3 and 4: `partition: 1` Then `0`

### 10.1. Lower Partition to 1

Edit the manifest:

```yaml
updateStrategy:
  type: RollingUpdate
  rollingUpdate:
    partition: 1
```

Apply:

```bash
kubectl diff -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml

kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-1 --timeout=180s

kubectl -n sts-rollout-lab exec rollout-web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Expected now:

```text
rollout-web-0 → v1
rollout-web-1 → v2
rollout-web-2 → v2
```

Do not lower the partition further if `rollout-web-1` is not Ready, is crashing, or the application reports unsafe replication/quorum.

### 10.2. Lower Partition to 0

After Stage 1 testing passes, edit:

```yaml
updateStrategy:
  type: RollingUpdate
  rollingUpdate:
    partition: 0
```

Apply and verify:

```bash
kubectl diff -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml

kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-0 --timeout=180s

kubectl -n sts-rollout-lab get sts rollout-web
kubectl -n sts-rollout-lab get pods -l app=rollout-web -o wide
```

Verify all three:

```bash
kubectl -n sts-rollout-lab exec rollout-web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl -n sts-rollout-lab exec rollout-web-2 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Expected:

```text
rollout-web-0 → v2
rollout-web-1 → v2
rollout-web-2 → v2
```

Inspect ControllerRevision/status:

```bash
kubectl -n sts-rollout-lab get sts rollout-web \
  -o jsonpath='{.status.replicas}{" replicas\n"}{.status.readyReplicas}{" ready\n"}{.status.updatedReplicas}{" updated\n"}{.status.currentRevision}{" current\n"}{.status.updateRevision}{" update\n"}'

kubectl -n sts-rollout-lab get controllerrevisions.apps
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
```

Once all Pods reach the new revision and the controller observes everything, `currentRevision` and `updateRevision` generally converge. Check `status` after giving the controller time to reconcile rather than expecting instantaneous reflection right after `apply`.

### 10.3. Stage Tracking Table

| Stage | Declared Template | Partition | `web-0` | `web-1` | `web-2` | Next Decision |
| --- | --- | ---: | --- | --- | --- | --- |
| A | v1 | 3 | v1 | v1 | v1 | Record baseline |
| B | v2 | 3 | v1 | v1 | v1 | Stage revision only |
| C | v2 | 2 | v1 | v1 | v2 | Test first new-version member |
| D | v2 | 1 | v1 | v2 | v2 | Validate larger v2 group |
| E | v2 | 0 | v2 | v2 | v2 | Validate entire cluster and record results |

This table applies to default ordinals 0–2 with healthy Pods and no external controller/operator altering templates. In production systems, never lower the partition just because Pods are running: require business criteria, replication checks, and change approvals.

---

## 11. `OnDelete`: When Operators Decide Pod by Pod

Another option is:

```yaml
spec:
  updateStrategy:
    type: OnDelete
```

With `OnDelete`, applying a new Pod template **does not automatically make StatefulSet replace old Pods**. An operator deliberately deletes selected Pods; the StatefulSet controller recreates each deleted Pod using the declared template per controller rules.

### 11.1. Conceptual `OnDelete` Workflow

Suppose Pods `store-0`, `store-1`, `store-2` are on v1. After updating the template to v2, you proceed one by one:

1. Verify topology/quorum; select a member safe to stop.
2. Transfer leadership if necessary and ensure the app drains/flushes.
3. Delete **one** selected Pod.
4. Wait for the Pod with the same name to be recreated on the new revision.
5. Check PVC, readiness, replication, transactions, and metrics.
6. Proceed to the next Pod once conditions are satisfied.

The following commands are **only for a lab cluster or an approved change plan**:

```bash
kubectl -n sts-rollout-lab get pods -l app=rollout-web
kubectl -n sts-rollout-lab delete pod rollout-web-2
kubectl -n sts-rollout-lab wait \
  --for=condition=Ready pod/rollout-web-2 --timeout=180s
```

To test this for real, first **switch the StatefulSet to `OnDelete`** and apply a new template. Do not run these commands during the `RollingUpdate` lab unless intending to test Pod deletion.

### 11.2. `RollingUpdate` with Partition vs. `OnDelete`

| Criterion | `RollingUpdate` + partition | `OnDelete` |
| --- | --- | --- |
| Controller updates automatically | Yes, for ordinals ≥ partition | No, requires Pod deletion |
| Staged control | Lower partition by ordinal/group | Choose which Pod to delete per plan |
| Default order | Highest ordinal → lowest in rollout | Depends on which Pod you explicitly delete |
| Keep old-version subset | Yes, via partition | Yes, while Pods remain undeleted |
| Best suited for | Ordered staged rollouts with observation gates | Upgrades needing app-specific role/leader workflows |
| Risk | Lowering partition prematurely; flawed readiness probes | Deleting wrong leader/Pod; lack of automation, harder to audit |
| Completion method | Lower partition to cover all ordinals | Replace each Pod per change plan |

**`OnDelete` does not automatically ensure leader/quorum safety.** It simply shifts the decision of "which Pod, and when" to the human operator or an external operator.

### 11.3. Is Changing Strategy an Application Version Upgrade?

No. Strategy describes **how templates are applied to Pods**. You still must change `spec.template` to produce a v2 revision. Switching from `RollingUpdate` to `OnDelete` without changing the template does not upgrade the running application.

On production clusters, avoid changing strategy and upgrading schemas/data simultaneously without clear authorization, health checks, and rollback plans.

---

## 12. Status and Revisions: How to Prove a Pod Updated

### 12.1. Reading Only `spec.template` Is Not Enough

A StatefulSet may hold a v2 template while `partition` keeps Pods on v1. Distinguish:

| Field / signal | What it answers |
| --- | --- |
| `spec.template` | The StatefulSet's **latest desired** template |
| `spec.updateStrategy` | How the controller applies templates to Pods |
| `status.currentRevision` | Revision representing the current/older Pod set per controller |
| `status.updateRevision` | Revision of the template being rolled out |
| `status.updatedReplicas` | Number of Pods observed on the updated revision |
| `status.readyReplicas` | Number of Ready Pods |
| Pod label `controller-revision-hash` | Which ControllerRevision a Pod belongs to |
| Pod container `image`, `env` | Template values **actually running in the Pod** |
| Probes and app response | Can the new member serve and pass health checks? |

Do not treat `status.updatedReplicas=1` as "the data cluster is safe"; that is an object count per revision, not a replication lag or quorum metric.

### 12.2. Status Inspection Commands

```bash
kubectl -n sts-rollout-lab get sts rollout-web -o yaml
kubectl -n sts-rollout-lab describe sts rollout-web

kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
kubectl -n sts-rollout-lab get controllerrevisions.apps

kubectl -n sts-rollout-lab get pod rollout-web-2 \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.containers[0].image}{"\n"}'
```

To inspect env vars:

```bash
kubectl -n sts-rollout-lab exec rollout-web-2 -c nginx -- \
  sh -c 'printf "RELEASE_ID=%s\n" "$RELEASE_ID"'
```

If a minimal image has no shell, inspect Pod JSON/YAML representations or a dedicated application endpoint. `exec` requires separate RBAC permissions on `pods/exec` and is not automatically granted by `get pods`.

### 12.3. `kubectl rollout status` Does Not Replace Data Testing

You can run:

```bash
kubectl -n sts-rollout-lab rollout status \
  statefulset/rollout-web --timeout=180s
```

Message meaning depends on StatefulSet state, update partitioning, and tool version. Even when it reports complete, check **partition, ordinal revisions, readiness, and business behavior**. If a new Pod is Ready yet the database is out of sync, Kubernetes does not know the rollout is unsafe.

### 12.4. `kubectl rollout history` and Rollback

StatefulSet stores revisions as ControllerRevisions up to `revisionHistoryLimit`. Depending on tool version/capabilities, rollout commands can view history and revert revisions:

```bash
kubectl -n sts-rollout-lab rollout history statefulset/rollout-web
```

However, **reverting a Pod template does not mean rolling back data**. An old image may be unable to read a new storage format; schema migrations may be irreversible.

Never set `revisionHistoryLimit: 0` in production just to save objects without evaluating the impact on revision rollback capability.

---

## 13. PVCs and Persistent Data When Updating StatefulSet

### 13.1. `volumeClaimTemplates` Provisions Per-Ordinal PVCs

A stateful data StatefulSet typically declares:

```yaml
spec:
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
```

In the Pod template, containers mount that claim by name:

```yaml
volumeMounts:
  - name: data
    mountPath: /var/lib/app
```

These blocks must be placed **at the exact right level in the StatefulSet spec**. When StatefulSet `store` creates default ordinal Pods 0–2, PVCs are typically named:

```text
data-store-0
data-store-1
data-store-2
```

PVCs are namespaced resources; PVs and storage backends have their own mechanics and permissions. StorageClass/CSI must support provisioning and appropriate topology/attach operations. Without a compatible StorageClass, Pods can sit in `Pending` or `ContainerCreating`—not a `RollingUpdate` bug.

### 13.2. `RollingUpdate` Replaces Pods, Not Data Intentionally

When the controller replaces `store-1`:

- The old Pod terminates per lifecycle rules.
- A new Pod with the same ordinal is created.
- PVC `data-store-1` remains the bound claim per configuration.
- CSI and the scheduler must attach/mount the volume on the right node with proper access permissions.
- The application must recover data/locks, prevent competing writers, and verify consistency.

**Never conclude data is durable simply because PVC names are stable.** You need backups, restore tests, failover procedures, replica sync, and storage policies matched to RPO/RTO.

### 13.3. PVC Retention Policy and Data Deletion Risks

In supported Kubernetes versions, StatefulSet can configure `persistentVolumeClaimRetentionPolicy`:

```yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
```

Keeping `Retain` is the cautious choice when learning or operating data systems. Check API support and actual cluster policy rather than relying solely on snippets.

- `whenDeleted`: governs keeping/deleting PVCs when the StatefulSet is deleted.
- `whenScaled`: governs PVCs of ordinals removed during scale-down.
- **PV reclaim policy** is a separate layer: if a PVC is deleted, the storage backend may be processed per the PV/StorageClass reclaim policy, including deleting the real disk.

**Never delete PVCs to "fix a stuck rollout" without data verification and a recovery plan.**

### 13.4. Risks of Data Structure Changes

A v2 image may open database files and upgrade internal formats. Once new data is written, v1 may be **unable to read it**. Partitioning does not prevent this if you upgrade a Pod to v2 first and it writes incompatible data.

Before upgrading:

1. Confirm the v1↔v2 compatibility matrix and vendor-supported upgrade path.
2. Ensure backups with tested restore points exist.
3. Ensure schema migrations are backward-compatible while mixed versions run.
4. Measure replication lag/quorum and leadership transfer capability.
5. Prepare both application rollback **and** data restore/fail-forward strategies.
6. Test on production-like datasets in an isolated environment.

---

## 14. When a Rollout Gets Stuck: Why Reverting the Template May Not Be Enough

This is a **critical StatefulSet pitfall**.

### 14.1. Scenario

You have:

```text
store-0 = v1, Ready
store-1 = v1, Ready
store-2 = v1, Ready
```

You change the template to v2 with `partition: 0`. StatefulSet starts with `store-2`. However, image v2 is broken or readiness fails continuously:

```text
store-2 = v2, NotReady
store-1 = v1, Ready
store-0 = v1, Ready
```

Because updates are ordered, the controller waits for `store-2` to become Ready before replacing `store-1`. The rollout **is stuck**.

### 14.2. Why Reverting the Template to v1 Sometimes Does Not Self-Heal

StatefulSet exhibits a noteworthy behavior in **forced rollback** situations: when a Pod has been created from a broken template and never becomes Ready, merely reverting `spec.template` back to the good version **may not be sufficient**. The controller can continue waiting for the broken Pod to become Ready before proceeding to restore it.

Kubernetes StatefulSet documentation calls out this scenario: after reverting to the good template, the operator must also **delete the Pods created from the broken revision** so the controller recreates them using the restored template.

### 14.3. Controlled Recovery Procedure

**Step 1 — Identify the broken Pod and root cause**

```bash
kubectl -n sts-rollout-lab get sts rollout-web -o yaml
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels
kubectl -n sts-rollout-lab describe pod rollout-web-2
kubectl -n sts-rollout-lab get events --sort-by=.lastTimestamp
```

Inspect container image/env, Events, `lastState`, `restartCount`, readiness, and revision hash. On real databases, check data/leader/quorum state.

**Step 2 — Restore the source manifest to a known-good Pod template**

Revert the image/config/revision appropriately and apply via review processes. Never "roll back" by deleting PVCs or deleting the entire StatefulSet.

**Step 3 — If the broken Pod is still not replaced automatically and safety conditions are verified, delete only the Pod carrying the broken revision**

Example in the **lab**:

```bash
kubectl -n sts-rollout-lab delete pod rollout-web-2
```

The controller recreates the Pod at the same ordinal with the appropriate revision/template. For stateful data systems, Pod deletion must accompany writer, failover, quorum, volume detach, and backup checks; **do not** delete mechanically just because the example does.

**Step 4 — Wait and verify**

```bash
kubectl -n sts-rollout-lab get pods -l app=rollout-web -w
kubectl -n sts-rollout-lab describe sts rollout-web
kubectl -n sts-rollout-lab get events --sort-by=.lastTimestamp
```

Monitor revision hash, readiness, PVC data, and application metrics before continuing.

### 14.4. Distinguish Template Errors from Storage Errors

If a Pod fails due to `FailedAttachVolume`, `FailedMount`, or PV/node topology, reverting the image will not necessarily help. If a Pod is `OOMKilled`, raising the partition will not resolve memory limits. Diagnose at the **Pod, storage, image, readiness, network, and application layers** before deciding to roll back or fix forward.

---

## 15. Optional Extra Practice: Simulating an Unready Update

> **Optional, lab-only, and after understanding section 14.** This exercise intentionally injects a rollout failure to practice preserving lower ordinals, observing Events, and recovering. Never do this on real database clusters or shared namespaces.

### 15.1. Create an Unready Revision on the Highest Ordinal

Starting from all three v2 Pods Ready, set `partition: 2`, then change the readiness probe in the **StatefulSet template** to a non-existent NGINX path:

```diff
           readinessProbe:
             httpGet:
-              path: /
+              path: /this-path-does-not-exist
               port: http
```

Changing the Pod template creates a new revision (call it v3 at the template level), while `partition=2` permits the controller to update only ordinal `2`.

```bash
kubectl diff -f stateful-rollout.yaml
kubectl apply -f stateful-rollout.yaml
kubectl -n sts-rollout-lab get pods -l app=rollout-web -w
```

Pod `rollout-web-2` can run NGINX yet remain NotReady because the endpoint returns 404; ordinals 0 and 1 stay on the prior template. With the probe failing, the update stalls at Pod 2.

### 15.2. Diagnose

```bash
kubectl -n sts-rollout-lab describe pod rollout-web-2
kubectl -n sts-rollout-lab get sts rollout-web -o yaml
kubectl -n sts-rollout-lab get events --sort-by=.lastTimestamp
```

Distinguish:

- `Container Running`: NGINX process is running.
- `Readiness False`: controller does not treat the Pod as eligible to continue updates.
- `Liveness` in the example still calls `/`, so the container may not restart; prolonged **NotReady** is enough to block the rollout.
- StatefulSet status shows Ready pods, updated pods, and active revisions.

### 15.3. Recover

1. Restore the readiness path in the file back to `/`.
2. Apply so the good template is recorded in the StatefulSet.
3. Verify whether `rollout-web-2` remains on the broken template and NotReady.
4. If needed, in the lab delete **only** `rollout-web-2` so the controller recreates it from the restored revision.
5. Wait for the Pod to become Ready and verify the release marker.
6. Only once healthy, lower the partition further or finish the lab.

**Never delete PVCs, force-delete Pods, or lower health thresholds artificially** just to turn indicators green. In quorum environments, recovery steps must be decided based on specific member state.

---

## 16. Limitations of Partitioned Updates for Databases/Brokers

### 16.1. Leader Is Not Necessarily Ordinal 0

Some systems assign primary/leader roles via dynamic election. If `store-2` is currently the leader, StatefulSet's rule of updating the highest ordinal first **does not know** it needs to transfer leadership.

Therefore:

- Query the application to determine the current leader.
- Execute leadership transfer/drain when supported by the product.
- Maintain sufficient quorum and healthy replicas per product documentation.
- Avoid deleting the sole Pod holding unreplicated data.
- Proceed to the next Pod only after replication lag drops below a safe threshold.

Kubernetes readiness probes can be integrated with these conditions, yet must be engineered genuinely rather than assuming default database readiness suffices.

### 16.2. Mixed-Version Compatibility Is Mandatory

During `v1/v2` partition stages, two versions run concurrently in the cluster. Check:

- Are protocols compatible between v1 and v2?
- Can v1 members read logs/metadata written by v2?
- Can schema migrations run online while both versions read/write safely?
- If one member upgrades first, does it automatically upgrade cluster-wide state?
- Is rollback supported by the vendor after that step?
- Do clients connecting to old/new members tolerate API changes?

**Partition does not create version compatibility.** It only controls which Pods run the new template, letting you detect incompatibilities earlier when tested properly.

### 16.3. Storage Topology and Attach/Detach

A replaced Pod may need a PV attached to a new node. With `StorageClass` `WaitForFirstConsumer`, zone/placement and PVC binding can affect scheduling.

Specifically:

- `ReadWriteOnce` volumes have node-level attach/mount constraints and cannot mount simultaneously across arbitrary nodes.
- An old terminating Pod can hold a volume attached briefly, causing the new Pod to wait for detach.
- A PV constrained to an availability zone cannot mount on a node in a different zone.
- Replacing a Pod does not automatically migrate data to a new StorageClass.

These errors appear in Pod Events such as `FailedMount`/`FailedAttachVolume` or scheduling events; adjusting readiness or partition will not fix storage errors.

### 16.4. PDBs, Update Strategy, and Quorum

PodDisruptionBudgets (PDBs) help constrain **certain voluntary disruptions through the Eviction API**, such as planned node drains. PDBs do not protect against node failures or substitute for safety checks during StatefulSet controller rollouts.

Quorum must be safeguarded through application design, rollout strategy, replica counts, and runbooks. **Do not assume a PDB with `minAvailable` guarantees a database cluster can never lose quorum.**

---

## 17. Controlled Production Update Checklist

Before upgrading a stateful data StatefulSet, establish a **runbook** with clear owners and abort criteria.

### 17.1. Pre-Update

| Check group | Must confirm |
| --- | --- |
| Version | Vendor supports v1→v2 upgrade path; mixed-version compatibility matrix verified |
| Data | Latest backup **restore-tested**; RPO/RTO and fail-forward path defined |
| Quorum | Replicas healthy; current leader known; tolerable disruption count verified |
| Replication | Lag, WAL/snapshots, and follower health within safe bounds |
| PVC/PV | PVCs `Bound`; reclaim/retention policies understood; sufficient disk/free space |
| Cluster | Node capacity, topology, quotas, scheduler, and CNI/CSI healthy |
| Manifest | `spec.template`, partition, resources, probes, and pinned image digest reviewed |
| Security | Image trust, RBAC, Pod security, Secrets, and volume permissions verified |
| Monitoring | Metrics/alerts, logs, traces, and an active observer assigned during release |
| Rollback | Know how to revert template, handle stuck Pods, and data-rollback limits |
| Change | Maintenance window, stakeholders notified, change record, and abort criteria |

### 17.2. During Update

1. Record baseline of `currentRevision`, `updateRevision`, per-ordinal versions, and member states.
2. Set partition to freeze updates, then apply the new template after reviewing `diff`.
3. Lower partition to the first chosen ordinal or use `OnDelete` per the application runbook.
4. Wait for kubelet/controller convergence; inspect Pod Events on any delay.
5. Run appropriate read/write checks; verify replication lag, quorum, leader, and SLOs.
6. Abort if data inconsistency, unready replicas, error spikes, or excessive lag appear.
7. Lower the partition further only when all criteria pass.
8. Once all Pods reach the new revision, verify Git source, current/update revisions, and extended stability metrics.

### 17.3. When to Stop

Stop signals may include:

- A v2 member fails to join the cluster or lag fails to drain.
- Client write errors or latency exceed SLOs.
- Quorum would be endangered by the next disruption.
- Data format changed unexpectedly.
- PVC mount fails or disk nears capacity.
- Rollout stalls on readiness/probes or image issues.
- Another operator/reconciler appears to be fighting over updates.

Never force `partition` down to 0 just to "get it done" without knowing the root cause. Stopping is the right outcome when evidence fails criteria.

### 17.4. Post-Update

- All Pods are on the intended revision with no unintended stragglers.
- Every ordinal's PVC is mounted properly and data reads/writes cleanly.
- Replication/quorum meet criteria with no abnormal leader churn.
- Service DNS and request paths function properly.
- Metrics, logs, alerts, and capacity show no degradation.
- Git manifest source and cluster state match with no drift from manual patches.
- Runbook updated with timestamps, incidents, and lessons learned.

---

## 18. Layered Troubleshooting

### 18.1. Initial Diagnostic Commands

```bash
kubectl -n sts-rollout-lab get sts rollout-web -o wide
kubectl -n sts-rollout-lab describe sts rollout-web

kubectl -n sts-rollout-lab get pods -l app=rollout-web -o wide
kubectl -n sts-rollout-lab get pods -l app=rollout-web --show-labels

kubectl -n sts-rollout-lab get controllerrevisions.apps
kubectl -n sts-rollout-lab get events --sort-by=.lastTimestamp

kubectl -n sts-rollout-lab describe pod rollout-web-2
kubectl -n sts-rollout-lab logs rollout-web-2 -c nginx --tail=100
```

If containers have restarted:

```bash
kubectl -n sts-rollout-lab logs rollout-web-2 \
  -c nginx --previous --tail=100
```

`--previous` only works if a prior container instance existed and its logs remain on the node.

### 18.2. Symptom-to-Cause Reference Table

| Symptom | What to check | Meaning |
| --- | --- | --- |
| Template changed yet no Pods changed | Partition ≥ highest ordinal + 1 | Update intentionally frozen |
| Only highest ordinal updated | `partition` currently set at that ordinal | Staged rollout behavior |
| Highest Pod NotReady, others not updating | Readiness/image/storage/app on highest Pod | `RollingUpdate` waiting for condition before proceeding |
| Reverted template yet broken Pod does not recover | Forced rollback limitation | After revert, may need to delete only the broken-revision Pod |
| `Pending`, `FailedScheduling` | Node resources, taints, affinity, PV topology | Pod has no eligible node yet |
| `ContainerCreating`, `FailedMount` | PVC/CSI/volume attach/detach | Storage not mounted yet |
| `ImagePullBackOff` | Image tag/digest, registry, pull secret | Container not started |
| `CrashLoopBackOff` | Process, OOM, config, probes | App restarting repeatedly |
| Pod Running yet not Ready | Readiness, init/startup, dependency | Controller condition not satisfied |
| v2 Pod Ready yet replication lag high | Database/broker application metrics | Kubernetes readiness does not cover data safety |
| Member DNS fails to resolve | Headless Service, EndpointSlice, CoreDNS, readiness, cache | Do not assume PVC was lost |
| Pod moved node, cannot attach volume | CSI topology/`ReadWriteOnce`, volume still attached to old node | Handle storage safely |
| `CurrentRevision` differs from `UpdateRevision` | Staged/rolling update in progress or controller not converged | Check partition, `updatedReplicas`, and labels |
| Drift appears after manual patch | GitOps/SSA/field manager | Identify authoritative config source |
| Data lost when Pod replaced | Used `emptyDir` instead of PVC, storage issue, or app wrote to wrong path | Check durability architecture |
| `rollout status` does not reflect expected version | Partition/revision semantics | Inspect each ordinal directly, not a single summary message |

### 18.3. Why Does a Pod Stay `Running` When an Update Is Stuck?

`Running` is a Pod phase and does not mean `Ready`. A Pod with a running container whose readiness probe fails can stay `Running`/`Ready=False` indefinitely.

Run:

```bash
kubectl -n sts-rollout-lab get pod rollout-web-2 -o yaml
kubectl -n sts-rollout-lab describe pod rollout-web-2
```

Read `containerStatuses[].ready`, `state`, `lastState`, `restartCount`, Pod conditions, and Events. When troubleshooting StatefulSet, **per-ordinal status** matters far more than total Pod counts.

### 18.4. What If a Pod Is Currently the Leader?

Kubernetes has no built-in awareness of data-system leadership. Never rely on `store-0`/`store-2` naming to guess definitively. Use product-specific commands/metrics (PostgreSQL operator, MongoDB replica set, Kafka controller/quorum, etc.) per real runbooks. With operator automation, avoid modifying the StatefulSet directly when the operator owns it: adjust the CustomResource or follow operator-supported upgrade paths.

---

## 19. Scenario Exercises

### Exercise 1 — Compute Updated Ordinal Set

StatefulSet has `replicas: 5`, default ordinals `0..4`, template updates v1→v2, and `partition: 3`.

**Question:** Which Pods are updated?

**Suggested answer:** `store-4`, then `store-3`. `store-0`, `store-1`, and `store-2` keep the older revision.

### Exercise 2 — Partition Equals Replica Count

Three Pods `store-0`..`store-2`, `partition: 3`, new image applied.

**Question:** Why did no Pods change?

**Suggested answer:** No ordinal is ≥ 3. This keeps the new template staged without deploying it to existing Pods yet.

### Exercise 3 — Partition One Less Than Replica Count

`replicas: 6`, `partition: 5`.

**Question:** How many Pods upgrade first?

**Suggested answer:** Only ordinal `5`. Wait for health/application checks before lowering further.

### Exercise 4 — Readiness Fails on Highest Ordinal

`store-2` moves to v2 but readiness repeatedly returns 503; `store-1` and `store-0` are on v1.

**Question:** Should you drop `partition` to 0 to force updating the rest?

**Suggested answer:** No. Diagnose why Pod 2 is NotReady and check data/quorum. Ordered updates wait on that Pod's health; lowering the partition will not fix the application.

### Exercise 5 — Forced Rollback Limitation

After pushing a broken image, you revert the template to v1, yet `store-2` remains unready.

**Question:** What is the safe next step?

**Suggested answer:** Identify the Pod on the broken revision, verify data/leader/quorum, and after reverting you may need to delete only that broken Pod so the controller recreates it. **Do not delete PVCs** and do not blindly force-delete.

### Exercise 6 — PVCs and Data

`data-store-1` holds data. `store-1` is replaced during a `RollingUpdate`.

**Question:** Is the PVC deleted and recreated?

**Suggested answer:** Not under default update behavior. The ordinal Pod is recreated and reattaches the existing claim, subject to CSI/volume topology. Still maintain backups and verify data.

### Exercise 7 — Changing `podManagementPolicy: Parallel`

An engineer wants all three members to update simultaneously, so they switch `OrderedReady` to `Parallel`.

**Question:** Is that correct?

**Suggested answer:** No. `Parallel` primarily governs Pod creation/deletion during scaling; it does not turn StatefulSet `RollingUpdate` into concurrent updates across all ordinals.

### Exercise 8 — `OnDelete` Yet No Pods Changed

StatefulSet uses `OnDelete`, the v2 image template was applied, yet all Pods remain on v1.

**Question:** Is this a controller bug?

**Suggested answer:** No. This is expected `OnDelete` behavior. The operator must intentionally replace Pods in a safe order.

### Exercise 9 — Pod Ready Yet Data Unsynchronized

A v2 member returns HTTP 200 health, yet replication lag is climbing.

**Question:** Is it safe to lower the partition further?

**Suggested answer:** Not based on readiness alone. Application-specific checks on lag, quorum, transactions, and SLOs are required.

### Exercise 10 — Scaling Down After Rollout

A three-Pod StatefulSet with PVCs has `replicas` reduced to two.

**Question:** Can you assume ordinal 2's PVC was automatically deleted?

**Suggested answer:** No. Check `persistentVolumeClaimRetentionPolicy` and reclaim policies. Traditional default behavior retains PVCs; automatic deletion requires intentional configuration and version support.

### Exercise 11 — `currentRevision` Differs from `updateRevision`

StatefulSet just applied v2 with `partition: 2`; only `store-2` is on v2.

**Question:** Is the revision mismatch necessarily an error?

**Suggested answer:** No. This can be an expected staged rollout. Check `partition` and each Pod's revision hash.

### Exercise 12 — Leader Happens to Be Ordinal 2

With a database whose leader is `store-2`, you plan `partition: 2` as a canary.

**Question:** Why is this plan risky?

**Suggested answer:** Ordinals do not reflect leadership. Product-specific leadership transfer/failover and quorum validation are needed prior to updating.

### Exercise 13 — `replicas: 3`, `partition: 1`, Yet Only One Pod on v2

**Question:** Why are two Pods not on v2 yet?

**Suggested answer:** Ordinal 2 may not be Ready yet, the ordered update may not have progressed yet, or the controller hasn't converged. Check Pod 2 Events, readiness, CSI, and status.

### Exercise 14 — StatefulSet Without PVCs Yet Stable Pod Names

**Question:** Can this workload be called persistent?

**Suggested answer:** Not just because names are stable. If data lives in `emptyDir`/container filesystem, replacing a Pod loses data. Persistent storage and a backup plan are required.

### Exercise 15 — Should `rollout status` Alone Declare a Database Upgrade Safe?

**Suggested answer:** No. You also need application metrics, replication/quorum checks, read/write tests, on-PVC data validation, compatibility checks, and a rollback/restore plan.

---

## 20. Summary and Reference Workflow

| When you need to... | Tool / concept | What to observe |
| --- | --- | --- |
| Keep per-member identity | StatefulSet ordinals, headless Service | Pod name, DNS, PVC mapping |
| Update templates in order | `updateStrategy.type: RollingUpdate` | Highest → lowest Pod, readiness, and revisions |
| Freeze updates before release | Partition ≥ total Pod ordinal bound | No existing Pod moves to the new revision |
| Update one member first | Lower partition to highest ordinal | Health + data on that member |
| Proceed in stages | Lower partition step by step, testing each | Pod Ready, replication/quorum, SLOs |
| Explicitly pick which Pod updates | `updateStrategy.type: OnDelete` | Selected Pod, pre/post health |
| Inspect old/new revisions | `currentRevision`, `updateRevision`, ControllerRevision | Revision hashes and actual Pod templates |
| Diagnose stuck Pods | `describe pod`, Events, logs | Readiness, image, scheduler, CSI |
| Revert template on broken update | Known-good manifest + forced rollback runbook | Broken Pod may require controlled deletion |
| Protect data | PVC retention, PV reclaim, backup/restore | Never delete PVCs outside plan |
| Protect quorum | Application health, leadership transfer, replication | Never rely on ordinal order as data logic |
| Complete release | Partition covers all members, uniform version | SLOs, data consistency, Git source, and status |

**Core principle:** StatefulSet `RollingUpdate` updates Pods with **stable identity**, generally **from highest ordinal to lowest**, waiting for each new Pod to become healthy before proceeding. `partition` is an **ordinal threshold** enabling staged rollouts; `OnDelete` delegates Pod replacement timing to the operator. Both are **Pod-control mechanisms** unaware of data, quorum, leadership, or version compatibility. Therefore, a safe StatefulSet upgrade requires **checking context → testing backup/restore → reviewing manifests → locking partition → updating ordinal by ordinal → verifying readiness and data → continuing or rolling back per runbook → verifying the entire cluster**.

### References

- [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — Pod identity, update strategies, partitions, forced rollback, and limitations.
- [StatefulSet API Reference](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/stateful-set-v1/) — `spec`, `status`, `updateStrategy`, revisions, and storage.
- [Deploying Stateful Applications](https://kubernetes.io/docs/tutorials/stateful-application/basic-stateful-set/) — Headless Services, DNS, and ordinals.
- [Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC, reclaim policies, and data lifecycle.
- [Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — Dynamic provisioning and binding modes.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Readiness, termination, and restarts.
- [Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Probes and Ready states.
- [Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Headless and ClusterIP Services.
- [PodDisruptionBudgets](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — Bounding certain voluntary disruptions.
- [kubectl rollout](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/) — Tracking revisions and rollouts.
