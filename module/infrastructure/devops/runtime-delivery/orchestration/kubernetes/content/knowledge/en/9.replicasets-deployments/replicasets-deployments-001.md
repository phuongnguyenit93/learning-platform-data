# How ReplicaSet Maintains Replica Counts and Relates to Selectors and Pod Templates

> **Chapter: ReplicaSets and Deployments.** In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration mechanisms from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; while practicing deploying, updating, monitoring, and troubleshooting workloads based on **desired state** and safe operational principles. This lesson clarifies the foundational mechanism: **a ReplicaSet maintains the number of Pod replicas using a selector and creates new Pods from a Pod template**.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain that a **ReplicaSet is a declarative controller** and how it reconciles `spec.replicas` against the number of currently managed Pods.
2. Distinguish the roles of `metadata.labels` on a ReplicaSet, `spec.selector`, and `spec.template.metadata.labels`.
3. Read and write an `apps/v1, kind: ReplicaSet` manifest with `matchLabels`, `matchExpressions`, and a valid Pod template.
4. Describe what happens when a Pod is deleted, when `replicas` changes, or when the template changes; and understand the limitations of a ReplicaSet for rollouts.
5. Distinguish a **standalone ReplicaSet** from a **ReplicaSet managed by a Deployment**, including `ownerReferences` and multi-revision relationships.
6. Inspect resources with `kubectl`, explain `DESIRED/CURRENT/READY`, and diagnose selector, quota, scheduling, or readiness errors.

## 1. What Problem Does a ReplicaSet Solve?

A standalone Pod has no controller maintaining its replica count. If that Pod is deleted, Kubernetes **does not automatically recreate an identical Pod** just because an old Pod manifest was once applied. For applications that need multiple replicas and automatic replacement of lost Pods, you use a controller such as a **ReplicaSet** or, more commonly, a **Deployment managing ReplicaSets**.

A ReplicaSet is an object in the `apps/v1` API used to ensure that **a specified number of Pods matching its selector and owned/managed by it** are maintained according to `spec.replicas`. When the number of active Pods is lower than desired, the controller creates additional Pods based on `spec.template`. When there are more Pods than desired, the controller scales down the number of Pods it manages.

For example:

- **Desired:** `spec.replicas: 3`.
- **Observed:** currently two active Pods are managed by the ReplicaSet.
- **Reconciliation:** the controller requests the creation of one more Pod from the Pod template.
- **Non-instantaneous outcome:** the new Pod might be `Pending`, pulling its image, or not yet `Ready`; having three Pods does not mean all three Pods can serve requests yet.

```mermaid
flowchart TD
    A["ReplicaSet: spec.replicas = 3"] --> B["ReplicaSet controller observes via API"]
    B --> C["Count active Pods belonging to ReplicaSet"]
    C --> D{"Pod count compared to 3?"}
    D -->|"Fewer"| E["Create new Pod from spec.template"]
    D -->|"More"| F["Scale down managed Pods"]
    D -->|"Equal"| G["Continue watching"]
    E --> B
    F --> B
    G --> B
```

The ReplicaSet controller does **not** talk directly to `etcd`; it works through the Kubernetes API and performs continuous reconciliation loops. This is the **desired state** model: the system works toward the desired count rather than guaranteeing all Pods are ready at the exact moment `kubectl apply` returns success.

### 1.1 What a ReplicaSet Guarantees and Does Not Guarantee

| What ReplicaSet helps accomplish | What ReplicaSet does **not** automatically guarantee |
|---|---|
| Maintains the number of **active** managed Pods according to `spec.replicas`. | That all Pods are `Ready`, have enough CPU/RAM, or that the application is error-free. |
| Creates replacement Pods if a Pod belonging to the ReplicaSet is deleted or stops being counted as active. | That Pods are spread across different nodes/AZs; appropriate scheduling/topology constraints are needed. |
| Creates new Pods based on `spec.template`. | That changing the image/template will safely **rolling update** existing Pods. |
| Scales down Pods when the managed count exceeds the desired count. | Choosing specific Pods to delete according to operator preference without relevant mechanisms and policies. |
| Coordinates through ownership relationships with Pods. | Providing a Service/DNS or checking traffic itself; appropriate Service, readiness, and networking are needed. |

A common point of confusion: **a ReplicaSet does not create extra Pods just because existing Pods are not Ready**. For example, with `replicas: 3`, if all three Pods are `Running` but their readiness probes fail, the ReplicaSet already has three active Pods and typically **will not create three more Pods** to reach three Ready Pods. You must fix the underlying cause in readiness, the application, resources, or related configuration.

## 2. Structure of a ReplicaSet

The illustrative manifest below is designed for an **existing** lab namespace `rs-lab`. It has three critical parts: **replica count**, **selector**, and **Pod template**.

```yaml
apiVersion: apps/v1
kind: ReplicaSet
metadata:
  name: web-rs
  namespace: rs-lab
  labels:
    app.kubernetes.io/name: storefront
    app.kubernetes.io/component: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: storefront-web
      tier: frontend
  template:
    metadata:
      labels:
        app: storefront-web
        tier: frontend
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 256Mi
```

Let's examine each part:

| Field | Role | Things to note |
|---|---|---|
| `apiVersion: apps/v1` | Selects the API group/version of the ReplicaSet. | Not the image or container version. |
| `kind: ReplicaSet` | Creates a ReplicaSet controller. | This is a **namespaced** object. |
| `metadata.name` | Identifies the ReplicaSet within the namespace. | Created Pod names usually have an added suffix, not the exact ReplicaSet name. |
| `metadata.labels` | Labels of **the ReplicaSet itself**, used for filtering/management. | Not the direct condition used by the ReplicaSet to select Pods. |
| `spec.replicas` | Desired number of replicas. | Defaults to `1` if omitted in a ReplicaSet. |
| `spec.selector` | Selector for Pods within the ReplicaSet's scope. | **Must match** the labels in `spec.template.metadata.labels`; has update restrictions. |
| `spec.template.metadata.labels` | Labels applied to Pods created by the ReplicaSet. | Not automatically copied from `ReplicaSet.metadata.labels`. |
| `spec.template.spec` | Actual Pod configuration: containers, volumes, serviceAccount, scheduling, probes... | A Pod template does not have its own top-level `apiVersion`/`kind` like a standalone Pod manifest. |

### 2.1 Why Are There Two Places for Labels?

These two locations belong to **two different objects**:

```text
ReplicaSet web-rs
├── metadata.labels
│   ├── app.kubernetes.io/name: storefront  ← labels of the ReplicaSet
│   └── app.kubernetes.io/component: web
└── spec
    ├── replicas: 3
    ├── selector.matchLabels                  ← Pod selection criteria
    │   ├── app: storefront-web
    │   └── tier: frontend
    └── template.metadata.labels               ← labels of created Pods
        ├── app: storefront-web
        └── tier: frontend
```

`ReplicaSet.metadata.labels` mainly helps operations such as `kubectl get rs -l ...` or management systems filter **ReplicaSets**. It does not automatically become the Pod's labels. **Pod template labels** determine the labels for generated Pods.

Common mistake:

```yaml
spec:
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: api  # Wrong: does not match selector 'app: web'.
```

For an `apps/v1` ReplicaSet, the API server validates that `selector` matches `template.metadata.labels`. The invalid manifest above will be rejected; it is not a valid way to "have the controller find other Pods."

## 3. Label Selector: Criteria for Matching Pods

`spec.selector` uses a **LabelSelector**; Kubernetes supports combining `matchLabels` and `matchExpressions`. The selector describes **which Pods fall within the controller's search scope**, while actual ownership is additionally managed via `ownerReferences`.

### 3.1 `matchLabels`

```yaml
selector:
  matchLabels:
    app: storefront-web
    tier: frontend
```

The condition is **AND**: a Pod must have **both** `app=storefront-web` and `tier=frontend`. Adding extra labels to the Pod can still be valid. In this example:

| Pod labels | Matches selector? | Why? |
|---|---|---|
| `app=storefront-web, tier=frontend` | Yes | Has both labels with matching values. |
| `app=storefront-web, tier=frontend, environment=dev` | Yes | Additional labels do not break the match. |
| `app=storefront-web, tier=backend` | No | Incorrect `tier` value. |
| `app=storefront-web` | No | Missing `tier` label. |
| `app=checkout-web, tier=frontend` | No | Incorrect `app` value. |

Conceptually equivalent to the filter command:

```bash
kubectl get pods -n rs-lab -l app=storefront-web,tier=frontend
```

**Warning:** `kubectl get pods -l ...` lists all Pods in the same namespace with matching labels that your **RBAC permissions allow you to view**; it is not a guaranteed list of all Pods owned by a specific ReplicaSet. You should also inspect `metadata.ownerReferences`.

### 3.2 `matchExpressions`

For more complex selectors, use expressions:

```yaml
selector:
  matchLabels:
    app: storefront-web
  matchExpressions:
    - key: tier
      operator: In
      values:
        - frontend
        - edge
    - key: environment
      operator: NotIn
      values:
        - deprecated
```

Conditions in `matchLabels` and all expressions in `matchExpressions` are combined with **AND**. Operators include:

| Operator | Meaning |
|---|---|
| `In` | The label exists and its value is in the list. |
| `NotIn` | The value is not in the list; this condition also matches when the label does not exist. |
| `Exists` | The label exists, regardless of value. Does not need `values`. |
| `DoesNotExist` | The label does not exist. Does not need `values`. |

**Note:** The YAML above only illustrates selector syntax, not a complete ReplicaSet manifest. If you replace the main example's selector with new expressions, you must ensure the Pod template actually matches, consider selector immutability, and avoid overlapping scope with other controllers.

### 3.3 Selectors Need to Be Sufficiently Specific

Avoid overly broad selectors such as only `app=web` in a namespace containing multiple independently controlled workloads. ReplicaSets with **overlapping selectors** can create hard-to-manage situations: they are not allowed to simultaneously own the same Pod, yet they may unintentionally adopt Pods without an owner or contend when ownership changes.

Good practice is to choose labels that clearly reflect a workload unit—such as `app.kubernetes.io/name`, `app.kubernetes.io/instance`, and `app.kubernetes.io/component`—and apply consistent conventions between the selector and Pod template. With Deployments, **do not manually create another ReplicaSet whose selector overlaps Pods managed by a Deployment**.

## 4. Pod Template: The Blueprint for Creating New Pods

Inside a ReplicaSet:

```yaml
template:
  metadata:
    labels:
      app: storefront-web
      tier: frontend
  spec:
    containers:
      - name: nginx
        image: nginx:1.27
```

This is a **Pod template**, not an already-running Pod. Kubernetes uses the template when it needs to create a new Pod to satisfy `replicas`. Created Pods receive their own names/UIDs, their own status, and typically have `ownerReferences` pointing to the ReplicaSet.

A template can configure:

- **Containers:** `image`, `command`, `args`, environment variables, `ports`, `resources`, probes.
- **Storage:** `volumes`, `volumeMounts`, PVC references.
- **Identity & policy:** `serviceAccountName`, `securityContext`, `imagePullSecrets`.
- **Scheduling:** `nodeSelector`, affinity/anti-affinity, topology spread constraints, tolerations.
- **Pod lifecycle:** `terminationGracePeriodSeconds`, `initContainers`, probes, and hooks.

### 4.1 Does a New Template Update Existing Pods?

**Not automatically.** If you update `spec.template.spec.containers[0].image` on a ReplicaSet that already has three Pods, the existing Pods do not automatically swap images in a controlled rollout. The template is used **when the controller creates new Pods**. Running Pods may retain the old configuration, while replacement Pods created afterward will use the new template, resulting in **mixed versions**.

For example:

1. ReplicaSet `web-rs` has three Pods with image `nginx:1.27`.
2. An operator changes the template to a different image while keeping `replicas: 3`.
3. The three existing Pods may continue running the old image.
4. If an old Pod is deleted and the ReplicaSet creates a replacement Pod, the new Pod uses the modified template.

Therefore, **do not use a ReplicaSet directly as a rolling update tool**. For applications that need image/Pod template upgrades, use a **Deployment** to manage ReplicaSets by revision and execute RollingUpdate or Recreate strategies.

### 4.2 A ReplicaSet May Create Enough Pods, Yet They Still Cannot Serve

Distinguish three ReplicaSet quantities:

| Field / Column | Simple meaning |
|---|---|
| `spec.replicas` / `DESIRED` column | Desired number of Pods as declared. |
| `status.replicas` / `CURRENT` column | Number of Pods currently managed by the ReplicaSet as observed by the controller. |
| `status.readyReplicas` / `READY` column | Number of Pods recorded as Ready. |
| `status.availableReplicas` (if shown in API) | Number of Pods meeting availability conditions tracked by the controller, which can differ from Ready at certain moments. |

For example, `kubectl get rs -n rs-lab` **may** display:

```text
NAME     DESIRED   CURRENT   READY   AGE
web-rs   3         3         2       4m
```

This is not evidence that the ReplicaSet is broken. It indicates that three Pods are managed, but only two are Ready at the time of observation. Check image pulls, scheduler, resource quotas, readiness probes, logs, events, and cluster policies to identify the cause; the ReplicaSet does not increase `spec.replicas` to four just to compensate for one NotReady Pod.

## 5. Ownership: Which Pods Does a ReplicaSet Actually Own?

Kubernetes stores relationships between owners and dependent resources via `metadata.ownerReferences`. Typically:

```mermaid
flowchart TD
    R["ReplicaSet web-rs"] -->|"ownerReference/controller"| P1["Pod web-rs-xxxxx"]
    R -->|"ownerReference/controller"| P2["Pod web-rs-yyyyy"]
    R -->|"ownerReference/controller"| P3["Pod web-rs-zzzzz"]
```

Do not rely solely on **Pod names** or labels to infer ownership: names/suffixes are primarily for observation, whereas `ownerReferences` (including UID and controller information) represent the actual ownership relationship.

### 5.1 How Do Selectors and ownerReferences Work Together?

- The **Selector** describes the set of Pods that **may match**.
- The **Owner reference** identifies which controller is responsible for managing a specific Pod.
- A ReplicaSet can **adopt** a Pod that **has no controller owner** if the Pod is in the same namespace and has labels matching the selector; whether adoption occurs also depends on object state and conditions.
- A ReplicaSet **must not arbitrarily take over Pods** already owned by another controller.
- If a Pod's labels are modified so they no longer match the selector, its management relationship can change during reconciliation; manually editing labels or `ownerReferences` can cause unpredictable behavior.

Hence, **do not create "orphan" Pods with labels matching a running ReplicaSet's selector** unintentionally. Avoid deleting or editing `ownerReferences` to "move" Pods between controllers in production.

### 5.2 Deleting a Pod vs. Deleting a ReplicaSet

- **Deleting a Pod owned by a ReplicaSet:** the controller sees the active Pod count drop and creates another Pod from the template to compensate.
- **Reducing `spec.replicas`:** the controller actively scales down managed Pods until the desired count is reached.
- **Deleting the ReplicaSet itself:** how dependent objects are deleted depends on the **propagation policy / cascade**; with the standard cascading deletion, dependent Pods are typically cleaned up by the garbage collector. Deletion with an orphan policy leaves the Pods behind, but **there is no longer an old controller protecting the Pod count**.

Deleting a single Pod for diagnostics in a lab can be useful; deleting a ReplicaSet in production can remove many Pods and disrupt a Service. Do not use `--cascade=orphan` or manipulate `ownerReferences` as a generic rescue workaround without understanding the impact.

## 6. ReplicaSet and Deployment: Two Control Layers

For most stateless applications, **Deployment** is the object operators should declare. A Deployment manages ReplicaSets; a ReplicaSet manages Pods. These are two coordinated reconciliation loops, not two independent controllers simultaneously owning the same Pod.

```mermaid
flowchart TD
    D["Deployment web"] -->|"old revision"| O["ReplicaSet web-old"]
    D -->|"new revision"| N["ReplicaSet web-new"]
    O --> P1["Old version Pods"]
    N --> P2["New version Pods"]
```

| Aspect | Direct ReplicaSet | Deployment managing ReplicaSets |
|---|---|---|
| Maintain Pod replica count | Yes. | Yes, via managed ReplicaSets. |
| Create Pods from template | Yes. | Yes; Deployment creates/manages ReplicaSets containing the template. |
| When modifying image/template | Does not automatically roll out existing Pods. | Creates/adjusts ReplicaSet for the revision and deploys per strategy. |
| RollingUpdate with `maxSurge`, `maxUnavailable` | Does not provide this strategy directly. | Yes, when using `strategy.type: RollingUpdate`. |
| Rollout status/history/undo | No revision management loop like Deployment. | Provides rollout tooling for Deployments. |
| Typical usage | Rarely needs to be created directly. | Default choice for most stateless workloads. |

### 6.1 Simple Deployment Example

To avoid selector overlap with `web-rs` in the lab section, the Deployment example below uses a **different label**: `app: storefront-managed`. This is a **separate object**; it can be used as a lab example, but do not use it to replace an RS while both are active with the same selector.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-managed
  namespace: rs-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: storefront-managed
  template:
    metadata:
      labels:
        app: storefront-managed
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
```

If you change the image in `Deployment.spec.template`, the Deployment controller detects the different template and manages a new ReplicaSet; Pods from the old revision are gradually scaled down according to the strategy. One Revision can correspond to one ReplicaSet, not one Pod. With the configuration above, `maxSurge: 1` allows temporarily exceeding desired replicas by at most one Pod during rollout; `maxUnavailable: 0` aims not to reduce Available Pods below desired due to the update strategy, **but does not guarantee zero-downtime** if the application, probes, or infrastructure fail.

**Do not manually edit `spec.replicas` or the template of a ReplicaSet created by a Deployment** for persistent changes: the Deployment may overwrite or readjust them during reconciliation. Changes must be managed at the Deployment level and in your organization's declarative source of truth (Git/Helm/GitOps).

### 6.2 Distinguishing Deployment and ReplicaSet Selectors

A Deployment has `spec.selector` to select Pods within the workload's scope; a ReplicaSet created by a Deployment also has a selector and typically adds the `pod-template-hash` label to distinguish revisions. This allows old and new revision ReplicaSets to manage different Pods even though both belong to the same Deployment.

Operators **should not manually set or modify** the `pod-template-hash` label to control updates. That label belongs to the Deployment's internal management mechanism. When inspecting Pods, you may see:

```text
Deployment web-managed
└── ReplicaSet web-managed-<hash>
    └── Pod web-managed-<hash>-<suffix>
```

Names are illustrative; the source of truth for ownership is each object's `ownerReferences`.

### 6.3 What Happens If Manual Replica Edits and HPA Run Together?

If a HorizontalPodAutoscaler is configured to manage a Deployment's scale, HPA can update the scale target through the API. Running manual `kubectl scale` or repeatedly declaring a fixed replica count in a pipeline can lead to **control contention** or unwanted oscillation. Define a single source of decision for replica count (manual, GitOps, or HPA) and follow a clear change-management convention.

## 7. Hands-On with a ReplicaSet on a Lab Cluster

**Prerequisites:** permission to operate on a lab cluster and create namespaces, ReplicaSets, and Pods. The `create`, `apply`, `scale`, and `delete` commands below are **write commands**; do not run them on production for testing.

### Step 1 — Verify context and namespace

```bash
kubectl config current-context
kubectl get namespaces
kubectl get namespace rs-lab
```

If namespace `rs-lab` does not exist yet and you are permitted to create it on the lab cluster:

```bash
kubectl create namespace rs-lab
```

If you do not have permission to create namespaces, replace `metadata.namespace` in the manifest with your assigned lab namespace. **Do not** edit the namespace of an existing ReplicaSet to "move" it; namespace is part of the resource's identity.

### Step 2 — Save the manifest and check the schema

Save the ReplicaSet example from Section 2 to `rs.yaml`. Run:

```bash
kubectl explain replicaset --api-version=apps/v1
kubectl explain replicaset.spec.selector --api-version=apps/v1

# Do not persist objects to the cluster:
kubectl apply --dry-run=client -f rs.yaml -o yaml
kubectl apply --dry-run=server -f rs.yaml
kubectl diff -f rs.yaml
```

`kubectl diff` may return a non-zero exit code when differences exist; distinguish that from RBAC, schema, or admission errors. Server-side dry-run still requires proper RBAC, an existing namespace, and webhooks that support dry-run. It does not verify that Pods will schedule or images will pull successfully.

### Step 3 — Create the ReplicaSet and observe

```bash
# Write command, use only on a verified lab cluster:
kubectl apply -f rs.yaml

# Read-only commands:
kubectl get rs -n rs-lab
kubectl get rs web-rs -n rs-lab -o wide
kubectl describe rs web-rs -n rs-lab
kubectl get pods -n rs-lab -l app=storefront-web,tier=frontend -o wide
kubectl get events -n rs-lab --sort-by=.metadata.creationTimestamp
```

Compare `DESIRED`, `CURRENT`, and `READY`. If `CURRENT=3` and `READY=2`, do not immediately increase replicas: check whether the third Pod is `Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, or failing its readiness probe. The controller typically still counts an active unready Pod as a managed replica.

Inspect ownership of a Pod: replace `<ten-pod>` with a Pod name from `kubectl get pods`.

```bash
kubectl get pod -n rs-lab <ten-pod> -o yaml
kubectl get pod -n rs-lab <ten-pod> -o jsonpath='{.metadata.ownerReferences}'
```

Normally `kind: ReplicaSet` and `name: web-rs` appear in the `ownerReferences` of a Pod owned directly by a ReplicaSet. For a Pod created by a **Deployment**, the Pod points to the ReplicaSet, and the ReplicaSet points to the Deployment.

### Step 4 — Demonstrate reconciliation when a Pod is lost

Only in a lab and after selecting one specific Pod belonging to `web-rs`:

```bash
# Run only on a Pod permitted to be deleted in a test environment:
kubectl delete pod -n rs-lab <ten-pod>

# Watch the controller automatically create a replacement Pod:
kubectl get rs web-rs -n rs-lab -w
```

In another terminal, watch Pod names:

```bash
kubectl get pods -n rs-lab -l app=storefront-web,tier=frontend -o wide
```

You will see the deleted Pod disappear and a new Pod appear with a different name/UID; there may be a brief period where `CURRENT` and `READY` have not yet reached the desired state. Stop watch mode with `Ctrl+C`. This is *replica-level self-healing*, **not** proof of zero dropped requests: recovery time and serving capability depend on Ready replica count, Service, and node distribution.

### Step 5 — Change the replica count

```bash
# Change only on a lab cluster:
kubectl scale rs/web-rs -n rs-lab --replicas=4

# Observe state after controller reconciliation:
kubectl get rs web-rs -n rs-lab
kubectl get pods -n rs-lab -l app=storefront-web,tier=frontend
```

When using `kubectl scale`, you change the **current desired state** on the API server. However, `rs.yaml` still specifies `replicas: 3`; if the declarative source is reapplied or reconciled by GitOps, the scale may revert to three. For persistent changes, update the declarative source following your configuration management workflow.

### Step 6 — Check a Service independent of the ReplicaSet

If in-cluster clients need a stable endpoint, a Service selects Pods by labels, **not by ReplicaSet name**:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: rs-lab
spec:
  type: ClusterIP
  selector:
    app: storefront-web
    tier: frontend
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

This is an **optional** supplementary manifest, not required for the ReplicaSet itself to run. `targetPort: http` relies on the Pod's named port. If Pods lack readiness or do not listen on port 80 per the image configuration, the Service can exist without ready endpoints/without serving requests. Services only select Pods in the **same namespace**.

## 8. Common Errors and How to Diagnose Them

| Symptom | Possible cause | What to check |
|---|---|---|
| `selector does not match template labels` when creating ReplicaSet | `spec.selector` does not match `spec.template.metadata.labels`. | Compare `matchLabels`, `matchExpressions`, and all Pod template labels. |
| `Forbidden` when creating ReplicaSet or Pod | RBAC/admission policy restricts the action. | Check identity permissions and namespace policies; avoid granting `cluster-admin` indiscriminately. |
| `DESIRED=3` but `CURRENT=0` | Controller has not created Pods yet, API/admission/quota failed, or reconciliation hasn't caught up. | `kubectl describe rs`, events, quotas, controller status. |
| `CURRENT=3` but `READY=0` | Pods exist but are `Pending`, image error, app crash, or readiness failing. | `kubectl describe pod`, logs, probes, node and scheduler events. |
| Deleted Pod keeps reappearing | ReplicaSet recreates Pods to meet `spec.replicas`. | Expected behavior; to reduce count, change replicas on the owning controller. |
| Edited `spec.template.image` but old Pods didn't change | ReplicaSet does not rolling-update existing Pods. | Use a Deployment to manage revision updates. |
| Editing `spec.selector` is rejected | An `apps/v1` ReplicaSet selector is immutable after creation. | Design selectors properly upfront; plan an appropriate resource replacement instead of editing directly. |
| Pod has matching labels but does not belong to ReplicaSet | Pod already has another owner or is ineligible for adoption. | Read `ownerReferences`, `metadata.uid`, namespace, and current controller. |
| Service has no Ready endpoints | Service selector does not match Pod labels; Pods are not Ready; Service is in a different namespace. | Compare Service selector, Pod template labels, and EndpointSlice conditions. |
| ReplicaSet managed by Deployment keeps changing replicas | Deployment is computing a rollout; HPA/GitOps may also be acting. | Check `ownerReferences` and control at the Deployment/HPA level. |
| Pods are not spread across nodes/AZs | ReplicaSet maintains count, not topology automatically. | Design `topologySpreadConstraints`/affinity, capacity, and PodDisruptionBudget according to goals. |

### 8.1 Check in Order from Declaration to Reality

1. **Resource:** correct `apiVersion: apps/v1`, `kind: ReplicaSet`, name, and namespace?
2. **Desired state:** what is `spec.replicas`? Is a higher controller/HPA changing scale?
3. **Selector:** does `spec.selector` match the Pod template labels and avoid dangerous overlap with other workloads?
4. **Ownership:** do current Pods have `ownerReferences` pointing to the right ReplicaSet or another controller?
5. **Counts:** where do `DESIRED`, `CURRENT`, and `READY` diverge at this moment?
6. **Runnability:** Pod Pending, image pull, requests/limits, scheduling, volumes, RBAC/ServiceAccount, events?
7. **Servability:** readiness, Service selector, EndpointSlice, and real connectivity from clients?

Do not treat "ReplicaSet lacks enough Ready Pods" by randomly deleting all Pods or changing selectors in production. Identify the failing layer first; the ReplicaSet is only one part of the orchestration flow.

## 9. Real-World Scenarios: Making the Right Decision

**Scenario A — A standalone Pod is deleted.** An application was declared as a single Pod without a ReplicaSet/Deployment. The Pod is lost and not recreated. The right solution for stateless apps is usually to place the workload under a **Deployment** (or another suitable controller), rather than trying to configure a `replicas` field inside a Pod.

**Scenario B — Three Pods exist, but all are NotReady.** The ReplicaSet maintains `replicas: 3`, so creating three more Pods is not automatically triggered by readiness failures. You need to inspect startup/readiness probes, image, network, dependencies, CPU/memory, or app configuration; while also checking the impact on Service endpoints.

**Scenario C — Upgrading an image for a live serving system.** Editing `ReplicaSet.spec.template` directly may cause only newly created Pods to change image while old Pods keep the old one. Use Deployment RollingUpdate, and monitor `readyReplicas`, `availableReplicas`, `rollout status`, and actual errors to update safely.

**Scenario D — Two ReplicaSets both select `app=web`.** If unowned Pods exist, a controller might adopt Pods unexpectedly; overly broad selectors make operations unpredictable. Use sufficiently specific selectors, consistent template labels, and inspect `ownerReferences`. Avoid creating standalone ReplicaSets overlapping a Deployment's scope.

**Scenario E — Three replicas on the same node.** The ReplicaSet has fulfilled its count goal, yet a single node failure can make all Pods unavailable. You must add **scheduler/topology** design, multiple nodes and failure domains, requests/limits, PodDisruptionBudget, and infrastructure testing; do not treat replica count alone as an HA guarantee.

## 10. Self-Check Questions

1. Which fields does a ReplicaSet rely on to determine the desired Pod count and new Pod configuration?
2. How does `ReplicaSet.metadata.labels` differ from `spec.selector.matchLabels` and `spec.template.metadata.labels`?
3. When `replicas: 3`, all three Pods are `Running`, but `READY 0/3`, will the ReplicaSet automatically create three more Pods just because they are not Ready?
4. Why must `spec.selector` match the Pod template's labels? What happens if it does not?
5. When `matchLabels` has multiple keys, are the conditions combined with AND or OR? Which operators does `matchExpressions` support?
6. A Pod has labels matching the selector, but its `ownerReferences` points to another ReplicaSet. Can this ReplicaSet automatically take over ownership?
7. What happens when a Pod belonging to a ReplicaSet is deleted? How does that differ from deleting the ReplicaSet itself?
8. Why is editing the image in a ReplicaSet's Pod template not a rolling update mechanism?
9. How do Deployment, ReplicaSet, and Pod relate in a Deployment using RollingUpdate?
10. Why might a Service have no Ready endpoints even though the ReplicaSet reports `CURRENT=3`?
11. To increase replicas stably in a GitOps/HPA environment, which control source must be considered?
12. Why does `replicas=3` not guarantee surviving the loss of one node or AZ?

**Answer hints:** (1) `spec.replicas`, `spec.selector`, and `spec.template`. (2) Labels on the ReplicaSet are for the ReplicaSet itself; the selector chooses Pods; template labels are applied to created Pods. (3) No, the active managed Pod count is already satisfied. (4) So Pods created by the RS fall within its own scope; the API rejects inconsistent schemas. (5) AND; `In`, `NotIn`, `Exists`, `DoesNotExist`. (6) It does not automatically take over Pods already owned by another controller. (7) The RS creates a new Pod to compensate; deleting the RS involves cascade/garbage collection and may delete the Pods. (8) Existing Pods do not automatically update from the template; a Deployment manages revisions/ReplicaSets. (9) Deployment owns and scales the revision ReplicaSets; each ReplicaSet owns its Pods. (10) Ready depends on scheduling, image, probes, selector, and endpoints—not just CURRENT. (11) Must coordinate Git/CI, higher-level controllers, and HPA to avoid contention over `replicas`. (12) The scheduler may place multiple Pods in the same failure domain; topology constraints and cluster capacity are needed.

## Official References

- [Kubernetes: ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/) — controller maintaining Pod counts and relationships with selectors and Pod templates.
- [Kubernetes: Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — managing ReplicaSets, RollingUpdate, and revisions.
- [Kubernetes: Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/) — `matchLabels`, `matchExpressions`, and filtering.
- [Kubernetes: Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — `ownerReferences` and ownership relationships.
- [Kubernetes: Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — Pod phases/conditions and readiness.

## Conclusion

**A ReplicaSet maintains the number of Pod replicas according to `spec.replicas` by selecting/reconciling Pods via `spec.selector` and creating new Pods from `spec.template`.** The selector must match labels on the Pod template; ownership is tracked via `ownerReferences`, not merely by name or labels. A ReplicaSet replaces lost Pods and maintains count, but **does not automatically guarantee Ready Pods, working Services, HA distribution, or rolling image upgrades**. In practice, manage most stateless workloads via **Deployments**, and use `kubectl` to inspect DESIRED/CURRENT/READY, Pod events, ownership, and serving health before intervening.
