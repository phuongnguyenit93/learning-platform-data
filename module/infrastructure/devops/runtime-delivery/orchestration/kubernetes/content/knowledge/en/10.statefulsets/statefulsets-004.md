# Pod Management Policies and Creation or Termination Ordering

## 1. Why Does Pod Ordering Matter for StatefulSets?

A stateless application usually only needs enough **Ready** replicas: if a Pod is replaced, clients access the application via a Service and do not need to distinguish which replica is running. Some stateful workloads have different requirements: members must have fixed names, the first node must initialize first, new replicas must wait for older members to be ready, or members must stop in a specific order to avoid impacting data.

**StatefulSet** manages a set of Pods with **stable ordinal-based identities**. For example, with a StatefulSet named `ledger` and three replicas under the default configuration:

```text
ledger-0
ledger-1
ledger-2
```

When Pod `ledger-1` is replaced, the controller recreates a Pod with the **same name and ordinal**; the new object receives a different UID and may receive a different IP. If `volumeClaimTemplates` is configured, that ordinal Pod is also bound to its own PVC according to StatefulSet naming rules.

The **`spec.podManagementPolicy`** setting controls how the controller **creates and deletes Pods when creating or scaling a StatefulSet**. The two primary values are **`OrderedReady`** (default) and **`Parallel`**. They have very different impacts on startup speed, termination order, and whether an unready Pod blocks scaling progress.

This lesson belongs to the **StatefulSet** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It connects Pod, Service, readiness, networking, storage, scheduling, and **desired-state** operational concepts: declaring `replicas` and policies, observing controller convergence, identifying why a Pod is waiting to be created or terminated, and then adjusting safely.

After this lesson, you will be able to:

1. Distinguish `OrderedReady` and `Parallel` during Pod **creation, scale-up, and scale-down**.
2. Explain the relationship between ordinals, readiness, headless Service DNS, and per-Pod PVCs.
3. Distinguish **`podManagementPolicy`** from **`updateStrategy`** when updating images or Pod templates.
4. Diagnose situations where a StatefulSet is blocked because a previous Pod is not yet Running/Ready or has not finished terminating.
5. Practice with two separate StatefulSets on a lab cluster, compare creation/termination ordering, and clean up resources safely.

## 2. StatefulSet Components to Understand First

A StatefulSet has several key properties:

| Component | Role | Impact on Pod ordering |
| --- | --- | --- |
| `metadata.name` | StatefulSet name, e.g., `ledger` | Pods are named `ledger-0`, `ledger-1`, ... by ordinal |
| `spec.replicas` | Desired number of Pods | Creates additional Pods or terminates Pods during scaling |
| `spec.selector` and `spec.template.metadata.labels` | Matches Pods managed by the StatefulSet | Must be consistent so the controller manages the right workload |
| `spec.serviceName` | Name of the governing network Service for the StatefulSet, usually a headless Service | Contributes to stable per-Pod DNS names |
| `spec.podManagementPolicy` | `OrderedReady` or `Parallel` | Defines ordering and wait conditions during creation/deletion/scaling |
| `spec.updateStrategy` | `RollingUpdate` or `OnDelete` | Defines how Pod template updates occur; **distinct from** `podManagementPolicy` |
| `spec.volumeClaimTemplates` | Per-ordinal PVC templates | Allows replacement Pods to reuse the appropriate PVC, subject to storage policy |
| `spec.minReadySeconds` | Duration a Pod must remain Ready before being considered Available | Can affect StatefulSet progression wait times |

By default, ordinals start at `0`. Some Kubernetes versions support configuring a different starting ordinal via `spec.ordinals.start`; this lesson and lab use the default so the `0 → 1 → 2` sequence is clearly observable.

**Common pitfall:** Pod names and PVC associations can remain stable across recreations, but **Pod IPs are not guaranteed to stay the same**. Clients should use appropriate DNS names, Services, or member discovery protocols rather than hard-coding Pod IPs.

### 2.1. StatefulSet Does Not Replace Application Logic

StatefulSet helps manage lifecycle and identity, yet **does not automatically guarantee** data consistency, leader election, quorum, split-brain prevention, primary promotion, or backups. For example, a database requiring a specific bootstrap/stop sequence still needs safety logic inside the database or an operator; simply setting `OrderedReady` is not enough to make a system fault-tolerant.

## 3. `OrderedReady`: Sequential Creation, Reverse-Order Termination

`OrderedReady` is the **default** value if you omit `podManagementPolicy`.

When a new StatefulSet has `replicas: 3`:

1. The controller creates `ledger-0`.
2. It waits for `ledger-0` to become **Running and Ready** (and satisfy related readiness conditions, such as `minReadySeconds` if configured).
3. Only then does it create `ledger-1`, and again waits for it to be Running/Ready.
4. Afterward, it creates `ledger-2`.

When **scaling down from 3 to 1**, the controller terminates Pods in **descending ordinal order**: `ledger-2`, then `ledger-1`. Pod `ledger-0` is kept. The controller waits for the higher-ordinal Pod to terminate completely before moving to the lower-ordinal Pod during shutdown.

```mermaid
flowchart TD
    A["StatefulSet replicas=3, OrderedReady"] --> B["Create ledger-0"]
    B --> C{"ledger-0 Running & Ready?"}
    C -->|No| C
    C -->|Yes| D["Create ledger-1"]
    D --> E{"ledger-1 Running & Ready?"}
    E -->|No| E
    E -->|Yes| F["Create ledger-2"]
    F --> G["All 3 replicas created"]
    G --> H["Scale down to 1"]
    H --> I["Terminate ledger-2"]
    I --> J["Wait for ledger-2 termination"]
    J --> K["Terminate ledger-1"]
    K --> L["Keep ledger-0"]
```

### Why Wait for Ready?

This fits systems where foundational members must start first, such as the first node generating initial configuration before the second node joins. When a lower ordinal Pod is not Ready, the controller **will not create the next ordinal Pod**. That is expected policy behavior, not necessarily a scheduler error or resource shortage.

However, **readiness must accurately reflect initialization steps**. If `ledger-0` only becomes Ready after `ledger-1` connects, while `ledger-1` has not been created because the controller is waiting on `ledger-0`, you have created a **wait cycle (deadlock)**. For systems requiring multiple members to appear simultaneously to form quorum, `Parallel` may fit better alongside proper application bootstrap logic.

### What Is Not Strictly Guaranteed?

Controller-orchestrated ordering does not guarantee that only a single process is running at any given moment in a data system. A Pod on an unreachable node or force-deleted from the API may still have its process running and holding volumes or external connections. If a single writer must be strictly enforced, use fencing/leasing/locking mechanisms at the application and storage layers; **never use force delete just to bypass wait conditions**.

## 4. `Parallel`: Creating and Terminating Pods Without Waiting for Readiness

When configured:

```yaml
spec:
  podManagementPolicy: Parallel
```

the StatefulSet controller can **create multiple Pods simultaneously** to reach desired `replicas`, without waiting for lower-ordinal Pods to become Running/Ready. On scale-down, it can also **initiate termination of multiple Pods concurrently** instead of waiting for each Pod to finish one-by-one in reverse order as with `OrderedReady`.

```mermaid
flowchart TD
    A["StatefulSet replicas=3, Parallel"] --> B["Create ledger-0"]
    A --> C["Create ledger-1"]
    A --> D["Create ledger-2"]
    B --> E["Each Pod starts and becomes Ready independently"]
    C --> E
    D --> E
    E --> F["Scale down to 1"]
    F --> G["Request termination of ledger-2"]
    F --> H["Request termination of ledger-1"]
    G --> I["Keep ledger-0"]
    H --> I
```

**`Parallel` does not remove ordinals or stable identity.** Pods still carry names `ledger-0`, `ledger-1`, `ledger-2` and can still use dedicated PVCs via `volumeClaimTemplates`. Only the **lifecycle orchestration order** changes.

It also does not mean every Pod will reach Running at the exact same moment: the scheduler still assigns nodes, kubelet pulls images, CNI allocates Pod IPs, PVCs are provisioned/attached, and probes evaluate readiness. If CPU, quotas, or suitable volumes are constrained, Pods may start slowly or stay `Pending` even though the controller created them.

### Quick Decision Matrix

| Question | `OrderedReady` | `Parallel` |
| --- | --- | --- |
| When creating 3 Pods | Creates `0`, waits for Ready; then `1`, then `2` | Requests creation of `0`, `1`, `2` without waiting on each other's readiness |
| On scale-up | Increments ordinals sequentially with wait conditions | Additional Pods can be created concurrently |
| On scale-down | Terminates highest ordinal first, waits, then continues reducing | Can request termination of multiple downscaled ordinals concurrently |
| Pod `0` not Ready on initial creation | Can block creation of `1`, `2` | Does not block creation of `1`, `2` just because `0` is unready |
| Best bootstrap fit | When later members depend on earlier members | When all members must appear together to establish quorum |
| Startup speed | Can be slower due to sequential waits | Usually faster if the cluster has sufficient resources |
| Pod/PVC identity | Stable by ordinal | Remains stable by ordinal |
| Image updates via RollingUpdate | Has its own **`updateStrategy`** sequence | **Does not become parallel updates** simply by setting `Parallel` |

Do not pick `Parallel` merely for speed if the application requires members to stop sequentially. Conversely, do not use `OrderedReady` if the first member's readiness depends on members that have not yet been created.

## 5. Distinguishing `podManagementPolicy` from `updateStrategy`

This is the most critical distinction to avoid misdesign:

- **`podManagementPolicy`** controls how StatefulSet **creates/removes Pods during initial creation or scaling**.
- **`updateStrategy`** controls how StatefulSet **updates Pods when the Pod template changes**, such as updating an image or container configuration.

StatefulSet defaults to `updateStrategy.type: RollingUpdate` unless specified otherwise. Under standard `RollingUpdate`, the controller updates Pods in **descending ordinal order** (e.g., `2 → 1 → 0`) and waits for the new Pod to become Running/Ready according to readiness conditions before updating lower ordinals. This rule **still applies when `podManagementPolicy: Parallel`**.

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
spec:
  serviceName: ledger-headless
  replicas: 3
  podManagementPolicy: Parallel
  updateStrategy:
    type: RollingUpdate
  # selector and template omitted in this example
```

The YAML above illustrates only **two strategy fields**, not a complete manifest. The right takeaway is: **scaling can be parallel; image rollouts still follow StatefulSet's update order**.

### 5.1. Two Types of `updateStrategy`

| Type | When `spec.template` changes | Use case |
| --- | --- | --- |
| `RollingUpdate` | Controller automatically replaces Pods one by one per StatefulSet rollout rules | When you want the controller to manage update progression |
| `OnDelete` | Controller **does not** automatically delete old Pods to update; a Pod only picks up the new template after an operator deletes it | When manual control over update order and timing is needed |

With `RollingUpdate`, `spec.updateStrategy.rollingUpdate.partition` allows **updating only Pods with ordinals greater than or equal to the partition**. For instance, with `replicas: 3` and `partition: 2`, only `ledger-2` is eligible for update; `ledger-0` and `ledger-1` remain on the old revision. Partitions can be used to test one member before expanding the rollout. In real environments, verify data/protocol dependencies across versions.

### 5.2. Note on a New Pod Not Becoming Ready During `RollingUpdate`

If the new Pod at the highest ordinal fails image pull or readiness, StatefulSet `RollingUpdate` can **halt update progress at that ordinal**; reverting `spec.template` back to the old config does not always make the controller automatically recover past the broken Pod. When rollback is blocked, you may need to remediate or delete **that specific broken Pod** per runbook so the controller recreates it from the fixed template; inspect data/PVCs and permissions first.

Do not confuse this situation with `podManagementPolicy: Parallel`: switching to `Parallel` is not a fix for a stuck `RollingUpdate`.

### 5.3. Can You Modify `podManagementPolicy` on an Existing StatefulSet?

Normally **`spec.podManagementPolicy` cannot be updated in place** after a StatefulSet has been created. For this reason, the lab below uses **two separately named StatefulSets** to compare `OrderedReady` and `Parallel`. Do not attempt `kubectl patch` to change this policy on a running StatefulSet expecting it to be accepted.

If you need to change the policy on a real system, design a proper controller migration procedure evaluating retained Pods/PVCs, identities, data, and downtime. Never delete a production StatefulSet just to test changing this field.

## 6. How Does Pod Ordering Relate to DNS and Storage?

### 6.1. Pod Names and Headless Services

StatefulSets are typically paired with a **headless Service** (`clusterIP: None`) referenced via `spec.serviceName`. With StatefulSet `ledger`, Service `ledger-headless`, namespace `data`, and common cluster domain `cluster.local`, per-Pod DNS names take the form:

```text
ledger-0.ledger-headless.data.svc.cluster.local
ledger-1.ledger-headless.data.svc.cluster.local
ledger-2.ledger-headless.data.svc.cluster.local
```

`cluster.local` is only an example: a cluster may use a different DNS domain. The headless Service returns endpoint addresses based on EndpointSlice state/conditions; when a Pod is not Ready, its DNS record may not be published under default behavior. If a system **needs member discovery before Ready** to bootstrap, consider evaluating `publishNotReadyAddresses: true` on the headless Service. However, this option publishes addresses of unready Pods and can cause clients to send traffic prematurely; separate peer-discovery traffic from user-serving traffic.

**Stable Pod names do not mean DNS always resolves instantaneously or that Pod IPs are fixed.** DNS caching, negative caching, and readiness can all affect when records appear.

### 6.2. Per-Ordinal PVCs

A StatefulSet can declare `volumeClaimTemplates` so the controller creates a separate PVC for each Pod:

```yaml
volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes: ["ReadWriteOnce"]
      resources:
        requests:
          storage: 1Gi
```

If the template is named `data`, StatefulSet `ledger` normally creates PVCs named `data-ledger-0`, `data-ledger-1`, etc.; a Pod of the same ordinal reattaches its matching PVC when recreated. **This is an additional configuration snippet**, omitted from the lab below to avoid StorageClass dependencies and disk charges.

Under default policy, PVCs created from `volumeClaimTemplates` **are retained** when scaling down or deleting the StatefulSet; Kubernetes versions may also support `persistentVolumeClaimRetentionPolicy` to control PVC retention/deletion on scale-down or controller deletion. Never assume deleting a Pod or reducing `replicas` wipes data. Inspect PVCs, PVs, reclaim policies, snapshots/backups, and storage permissions before any cleanup.

### 6.3. Readiness Does Not Prove Data Is Safe

A database may respond to an HTTP probe while still out of sync on logs or lacking quorum. Pod ordering and readiness only help when **the application emits semantically accurate health signals**. For stateful workloads, supplement this with checks for replication, leader state, role transitions, volume recovery, and shutdown procedures per the software's documentation.

## 7. Lab: Comparing `OrderedReady` and `Parallel` on One Cluster

The lab uses **two independent StatefulSets**, each with three BusyBox Pods and a headless Service. Each container intentionally waits about 10 seconds before creating the marker `/tmp/ready`; the readiness probe checks for this marker. Observations will show:

- `ordered-demo-0` must become Ready before `ordered-demo-1`, followed by `ordered-demo-2`.
- `parallel-demo-0`, `parallel-demo-1`, and `parallel-demo-2` can be created nearly simultaneously, though each Pod still takes time to become Ready.
- When reducing replicas, `OrderedReady` proceeds in descending ordinal order; `Parallel` can initiate termination for multiple Pods concurrently.

This lab has **no real data, no PVCs, and opens no application port**. The port in the headless Service merely illustrates Service structure and DNS identity; the lesson focuses on **Pod lifecycle and readiness**, not HTTP testing.

### 7.1. Verify the Lab Cluster

Use kind, minikube, or an authorized test cluster. You need `kubectl` and permissions to create a Namespace, Services, StatefulSets, Pods, and read logs/exec in that namespace. **`LAB_CONTEXT` is a placeholder you must replace with your actual context** after checking:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace stateful-lab
```

The final command checks whether the namespace already exists; if it exists with someone else's resources, choose your own lab name and update all names consistently in the manifests and commands. Never delete an existing namespace to make room.

### 7.2. Declare the Two StatefulSets

Save the contents below to `stateful-order-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: stateful-lab
---
apiVersion: v1
kind: Service
metadata:
  name: ordered-headless
  namespace: stateful-lab
spec:
  clusterIP: None
  selector:
    app: ordered-demo
  ports:
    - name: peer
      port: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: parallel-headless
  namespace: stateful-lab
spec:
  clusterIP: None
  selector:
    app: parallel-demo
  ports:
    - name: peer
      port: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ordered-demo
  namespace: stateful-lab
spec:
  serviceName: ordered-headless
  replicas: 3
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: ordered-demo
  template:
    metadata:
      labels:
        app: ordered-demo
    spec:
      terminationGracePeriodSeconds: 5
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "BOOT $HOSTNAME"
              sleep 10
              touch /tmp/ready
              echo "READY $HOSTNAME"
              exec sleep 36000
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /tmp/ready"]
            periodSeconds: 2
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: parallel-demo
  namespace: stateful-lab
spec:
  serviceName: parallel-headless
  replicas: 3
  podManagementPolicy: Parallel
  selector:
    matchLabels:
      app: parallel-demo
  template:
    metadata:
      labels:
        app: parallel-demo
    spec:
      terminationGracePeriodSeconds: 5
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "BOOT $HOSTNAME"
              sleep 10
              touch /tmp/ready
              echo "READY $HOSTNAME"
              exec sleep 36000
          readinessProbe:
            exec:
              command: ["/bin/sh", "-c", "test -f /tmp/ready"]
            periodSeconds: 2
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

This manifest uses the **exact same image, resources, and readiness settings** for both StatefulSets; the difference to observe lies in `podManagementPolicy`. The container sleeps 10 seconds before creating the marker, so Pods stay Running yet NotReady initially. Once the marker appears, the probe succeeds.

In real deployments, readiness must reflect actual data/query serving capability, not a synthetic marker file. `busybox:1.36` works for learning labs; systems requiring strict reproducibility should pin a verified image digest.

### 7.3. Apply and Observe Creation Order

Open a first terminal to watch Pods being created:

```bash
kubectl --context LAB_CONTEXT apply -f stateful-order-demo.yaml
kubectl --context LAB_CONTEXT -n stateful-lab get pods -o wide
kubectl --context LAB_CONTEXT -n stateful-lab get pods --watch
```

Keep `--watch` running and open another terminal to inspect each StatefulSet individually:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab get statefulsets
kubectl --context LAB_CONTEXT -n stateful-lab get pods -l app=ordered-demo -o wide
kubectl --context LAB_CONTEXT -n stateful-lab get pods -l app=parallel-demo -o wide
```

**Expected result:** for `OrderedReady`, creation proceeds from `ordered-demo-0`, then `ordered-demo-1` appears, and finally `ordered-demo-2` after each becomes Ready. For `Parallel`, all three Pod names appear quickly together in the API, though individual Pods may transition from Pending to Running/Ready at different moments.

Do not treat timestamps in `kubectl get pods` as absolute benchmarks: results depend on image pull speed, nodes, and when you started `--watch`. To observe more clearly, delete **the lab namespace you created** and rerun when certain no needed resources exist.

After observing, verify both StatefulSets reach 3 Ready replicas:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab rollout status statefulset/ordered-demo --timeout=180s
kubectl --context LAB_CONTEXT -n stateful-lab rollout status statefulset/parallel-demo --timeout=180s
kubectl --context LAB_CONTEXT -n stateful-lab get pods -o wide
kubectl --context LAB_CONTEXT -n stateful-lab logs pod/ordered-demo-0 -c worker --tail=20
kubectl --context LAB_CONTEXT -n stateful-lab logs pod/parallel-demo-2 -c worker --tail=20
```

`rollout status` reports controller progression; also run `get pods` to check specific readiness. If the command times out, check `describe pod`, Events, and logs before drawing conclusions about the policy.

### 7.4. Verify Identity and DNS

```bash
kubectl --context LAB_CONTEXT -n stateful-lab get pod ordered-demo-0 -o jsonpath='{.metadata.name}{" IP="}{.status.podIP}{"\n"}'
kubectl --context LAB_CONTEXT -n stateful-lab get pod ordered-demo-1 -o jsonpath='{.metadata.name}{" IP="}{.status.podIP}{"\n"}'
kubectl --context LAB_CONTEXT -n stateful-lab get service ordered-headless
kubectl --context LAB_CONTEXT -n stateful-lab get endpointslices -l kubernetes.io/service-name=ordered-headless
```

Test DNS from a running BusyBox container:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab exec pod/parallel-demo-0 -c worker -- nslookup ordered-demo-0.ordered-headless
```

Expected: the endpoint name matching the StatefulSet/headless Service resolves to the appropriate Pod IP in the cluster once the target Pod is Ready and DNS is working. If the name fails to resolve, check Service/selector, EndpointSlice, CoreDNS, and caching before blaming policy behavior. We **do not attempt HTTP against port 8080**, because the BusyBox containers in this lab do not run a listener on that port.

### 7.5. Test Blocking Scale-Up via Previous Pod Readiness

When all three `OrderedReady` Pods are Ready, intentionally make **`ordered-demo-2`** unready by removing its marker inside the **lab namespace**:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab exec pod/ordered-demo-2 -c worker -- rm /tmp/ready
kubectl --context LAB_CONTEXT -n stateful-lab describe pod ordered-demo-2
kubectl --context LAB_CONTEXT -n stateful-lab scale statefulset/ordered-demo --replicas=4
kubectl --context LAB_CONTEXT -n stateful-lab get pods -l app=ordered-demo --watch
```

Once the readiness probe runs, `ordered-demo-2` transitions to **NotReady**. Because the ordinal preceding the new Pod is not Ready, `OrderedReady` holds off creating `ordered-demo-3`. Stop `--watch` with `Ctrl+C` once observed.

Restore the marker to continue:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab exec pod/ordered-demo-2 -c worker -- touch /tmp/ready
kubectl --context LAB_CONTEXT -n stateful-lab wait --for=condition=Ready pod/ordered-demo-2 --timeout=60s
kubectl --context LAB_CONTEXT -n stateful-lab wait --for=condition=Ready pod/ordered-demo-3 --timeout=120s
kubectl --context LAB_CONTEXT -n stateful-lab get pods -l app=ordered-demo -o wide
```

Expected: after `ordered-demo-2` becomes Ready, the controller creates `ordered-demo-3` and waits for it to become Ready. This illustrates **policy wait conditions**, not a recommendation to manipulate marker files in production applications.

### 7.6. Scale Down and Observe Termination Order

Before scaling, you can open two separate `--watch` terminals for the two selectors. Then in another terminal run:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab scale statefulset/ordered-demo --replicas=1
kubectl --context LAB_CONTEXT -n stateful-lab scale statefulset/parallel-demo --replicas=1
kubectl --context LAB_CONTEXT -n stateful-lab get pods -o wide
```

With `OrderedReady`, the expected removal sequence is `ordered-demo-3`, then `ordered-demo-2`, then `ordered-demo-1`. With `Parallel`, the controller can begin terminating `parallel-demo-2` and `parallel-demo-1` nearly simultaneously. Because BusyBox exits quickly, events may pass rapidly before you see them; repeat the lab or read Events if you want closer inspection.

**Both still retain `*-0` at `replicas: 1`.** Scaling down does not rename remaining Pods or generate random ordinals.

### 7.7. Clean Up the Lab Namespace

Delete the namespace only after confirming **`stateful-lab` was created by you and contains no resources outside this lesson**:

```bash
kubectl --context LAB_CONTEXT get namespace stateful-lab
kubectl --context LAB_CONTEXT -n stateful-lab get statefulsets,pods,services
kubectl --context LAB_CONTEXT delete namespace stateful-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/stateful-lab --timeout=120s
```

If you used a namespace shared with other resources, delete only the lab-created objects by exact name rather than the entire namespace. This lab **creates no PVCs**, so no disks were provisioned from `volumeClaimTemplates`. With real StatefulSets that use PVCs, check PVs, StorageClass, data retention/deletion policies, and cloud resources after cleanup.

## 8. Diagnosing Unexpected Pod Ordering

| Symptom | Possible cause | Verification commands / remediation |
| --- | --- | --- |
| Only Pod `-0` appears, not `-1` | `OrderedReady` waiting on `-0` Running/Ready | `describe pod -0`, Events, readiness, startup, volumes, image |
| Pod `-0` Running yet next ordinal not created | Container not Ready, readiness gate, or `minReadySeconds` not elapsed | `get pod -o yaml`, `describe`, application health endpoint |
| Using `Parallel` yet Pods do not become Ready simultaneously | Scheduler, image pull, PVC attach, CNI, or node resource differences | `get pods -o wide`, `describe pod`, Events |
| `OrderedReady` scale-down appears stuck | High-ordinal Pod still `Terminating`, finalizers, volume unmount, or unresponsive node | `get pods`, `describe pod`, kubelet/CSI logs per permissions |
| Pod keeps old name but has different IP | Pod recreated; name/ordinal kept, new IP assigned | Use headless Service DNS; check EndpointSlices |
| Pod DNS fails to resolve while Pod is not Ready | Default endpoint/DNS depends on readiness, negative caching | Check `publishNotReadyAddresses`, Service/selector, EndpointSlices, DNS |
| PVC stuck `Pending` during scale-up | StorageClass, quota, topology, provisioner, access mode | `describe pvc`, `get storageclass`, Pod Events, CSI controller |
| Image rollout still updates Pods one by one despite `Parallel` | `podManagementPolicy` does not govern `RollingUpdate` | Check `spec.updateStrategy` and revisions |
| Unable to edit `podManagementPolicy` | Field cannot be updated in place on existing StatefulSets | Plan a controller transition; do not force patch |
| New Pod in `RollingUpdate` is NotReady | Bad image, readiness, configuration, or unmet dependency | Inspect rollout status/conditions, Pod logs, Events; fix template and recover safely |
| Old ordinal Pod still running on an isolated node | Unreachable node or forced delete desynchronized API objects and processes | Do not force-delete casually; verify fencing and volume/data state |

A baseline observation command set:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n stateful-lab get statefulsets -o wide
kubectl --context LAB_CONTEXT -n stateful-lab describe statefulset ordered-demo
kubectl --context LAB_CONTEXT -n stateful-lab get pods -o wide
kubectl --context LAB_CONTEXT -n stateful-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n stateful-lab get endpointslices
```

When investigating a specific Pod:

```bash
kubectl --context LAB_CONTEXT -n stateful-lab describe pod ordered-demo-0
kubectl --context LAB_CONTEXT -n stateful-lab logs pod/ordered-demo-0 -c worker --tail=100
kubectl --context LAB_CONTEXT -n stateful-lab get pod ordered-demo-0 -o yaml
```

Read permissions correspond to `get/list` on StatefulSet, Pod, Service, EndpointSlice, and `get pods/log`; `kubectl exec` requires `pods/exec`. If you receive `Forbidden`, check context, namespace, and RoleBindings. Never grant `cluster-admin` just to debug a readiness failure in a lab.

## 9. Designing Safe Startup and Shutdown Order for Stateful Apps

### 9.1. Avoid Readiness Deadlocks During Bootstrap

Suppose an application requires **three members to be created first**, after which they achieve consensus/quorum and turn Ready. Under `OrderedReady`, if `member-0` is not Ready, `member-1` and `member-2` never exist; quorum can never form.

One approach is **`Parallel`** to create all three Pods alongside a bootstrap procedure built for quorum. In some systems, you also need to distinguish **Pod created**, **Pod published in DNS**, **process listening on peer port**, and **service ready for user traffic**. Using readiness for bootstrap protocols requires care; `publishNotReadyAddresses` can aid early peer discovery, but business traffic must be prevented from hitting unready Pods.

### 9.2. Ordered Shutdown Is a Signal, Not a Substitute for Application Shutdown

`OrderedReady` helps higher-ordinal Pods stop before lower-ordinal Pods, yet each process must still handle `SIGTERM`, `preStop`, `terminationGracePeriodSeconds`, and draining from traffic paths. For primary/secondary systems, Pod ordering does not automatically perform leadership transfer, WAL flushing, or verify sufficient data replication.

Never use `--force --grace-period=0` to break wait loops when exclusive disks or single-writer protocols are involved. If a node is unresponsive, verify machine and volume state before allowing a replacement Pod to accept writes.

### 9.3. Always Account for Scheduling and Storage

StatefulSet still relies on the scheduler, resource requests/limits, taints/tolerations, topology spread, node affinity, StorageClass, volume binding, CNI, and RBAC. `Parallel` can request creating multiple Pods at once, yet does not conjure extra CPU, RAM, PVs, or network routes.

When managing desired state via GitOps/Helm, update `replicas`, Pod templates, and orchestration parameters in the authoritative config source; manual edits via `kubectl scale` can be overwritten by another controller. Also check HPA or other autoscalers to see who owns the replica count.

## 10. Self-Check Questions

1. **StatefulSet `db` has 3 replicas and `OrderedReady`; `db-0` is not Ready. Will `db-1` be created immediately?** Under standard `OrderedReady` mechanics, no; the controller waits for the preceding ordinal Pod to be Running/Ready.
2. **Does switching to `Parallel` remove the names `db-0`, `db-1`?** No. Ordinal identity remains; only Pod creation/removal ordering changes.
3. **Scaling `OrderedReady` from 4 down to 1: what is the expected termination order?** `db-3`, then `db-2`, then `db-1`; keeping `db-0`.
4. **Does `Parallel` mean three Pods will become Ready in the exact same second?** No. Scheduling, image pulls, volumes, networking, and application startup times differ.
5. **A StatefulSet has `podManagementPolicy: Parallel` and `updateStrategy: RollingUpdate`. Does updating the image replace all three Pods simultaneously?** No. StatefulSet's `RollingUpdate` still controls update order, typically from highest ordinal to lowest.
6. **When can `OrderedReady` cause a deadlock?** When the first Pod only becomes Ready after not-yet-created ordinals appear, such as waiting for a three-member quorum.
7. **Pod `db-1` is replaced. Do its name and IP always stay the same?** Name/ordinal stay stable; UID changes and IP can change.
8. **Does scaling down a StatefulSet with `volumeClaimTemplates` always delete PVCs?** No. The default policy generally retains PVCs; check actual retention policies and storage resources.
9. **Can `podManagementPolicy` be changed from `OrderedReady` to `Parallel` via patch after creating the StatefulSet?** Generally no, as the field cannot be updated in place; a planned transition procedure is required.
10. **A high-ordinal Pod stays `Terminating` for a long time. Should you force-delete it to speed up scale-down?** Not by default. Verify kubelet/node status, finalizers, volumes, and multi-writer risks first.

### Key Takeaways

- **`OrderedReady`** creates Pods in ascending ordinal order and waits for Running/Ready; on scale-down, it terminates in descending ordinal order.
- **`Parallel`** does not wait for previous Pods to be Ready on creation and can request termination of multiple Pods concurrently, while preserving **ordinal/PVC identity**.
- **`podManagementPolicy` and `updateStrategy` are two separate mechanisms.** Choosing `Parallel` does not turn StatefulSet `RollingUpdate` into parallel updates.
- **Stable Pod names do not mean fixed IPs.** Headless Services and DNS help members locate one another, though readiness and DNS caching affect reachability timing.
- **Data safety is ensured by the application and storage.** Creation/termination ordering does not replace quorum, replication, fencing, backups, or graceful shutdown.
- **Observe actual state before intervening:** StatefulSet spec, Pod Ready status, Events, logs, EndpointSlices, PVC/PV, and node capacity.

Choosing a Pod management policy should be based on **startup and shutdown dependencies among members**. If later members must wait for earlier members to be ready, `OrderedReady` accurately expresses that requirement. If all members must exist before any can become Ready, `Parallel` is usually a more reasonable starting point, paired with the application's own consistency and recovery mechanisms.
