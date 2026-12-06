# Pod Template Changes and Conditions for Creating a New Deployment Revision

A Kubernetes Deployment does not record a new rollout revision simply because you run `kubectl apply` another time. A **Deployment revision** (rollout version) is tied to changes in the **Pod template**, i.e., `Deployment.spec.template`. When the Pod template actually changes, the Deployment controller performs a new rollout by adjusting ReplicaSets; conversely, increasing replica counts, changing labels on the Deployment itself, or modifying data in an external ConfigMap **does not automatically create a new revision**.

In the **ReplicaSets and Deployments** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, this is core knowledge for managing workload desired state. It connects updates to images, configurations, probes, CPU/RAM resources, and Services with Pod orchestration, scheduling, networking, RBAC, autoscaling, and safe cluster operations.

After this lesson, you will be able to:

- Identify `spec.template` accurately, distinguishing the Pod template from Deployment-level metadata and configuration.
- Explain **when a new rollout/revision occurs** versus when only scale or metadata changes.
- Recognize the **Deployment → ReplicaSet → Pod** relationship, Pod template comparison, and the `pod-template-hash` label.
- Distinguish **revision**, `metadata.generation`, `status.observedGeneration`, and `metadata.resourceVersion`.
- Practice modifying the Pod template, monitoring ReplicaSets, checking completion criteria, and performing controlled rollbacks.
- Handle cases where ConfigMaps/Secrets change without triggering a rollout, image tags are overwritten, Pods are edited directly, or a Deployment is paused.

## 1. Three Layers: Deployment, ReplicaSet, and Pod

A Deployment is a high-level object describing how to maintain and update a group of Pods. It **does not run containers directly**. Instead:

1. The **Deployment controller** watches the Deployment and creates or selects a ReplicaSet with the corresponding Pod template.
2. The **ReplicaSet controller** maintains the number of Pods assigned to that ReplicaSet.
3. The **Scheduler** assigns Pods to eligible nodes; **kubelet** coordinates with the runtime, CNI, and storage drivers to start containers.
4. Readiness and related conditions determine when Pods are actually eligible to serve traffic via a Service.

```mermaid
flowchart TD
    D["Deployment: desired replicas + Pod template"] --> DC["Deployment controller"]
    DC --> OLD["Old ReplicaSet: template A"]
    DC --> NEW["New ReplicaSet: template B"]
    OLD --> OP["Pods version A"]
    NEW --> NP["Pods version B"]
    NP --> K["Scheduler → kubelet → container runtime"]
    K --> READY{"Pod Ready?"}
    READY -- "Yes" --> SVC["Eligible as Service backend if selector matches"]
    READY -- "Not yet" --> WAIT["Not yet eligible for normal traffic"]
```

The diagram is logical: real controllers read/write objects through the Kubernetes API server rather than directly controlling node runtimes. During a rolling update, **old and new ReplicaSets can coexist** to maintain serving capacity while new Pods start up.

### What Exactly Is the Pod Template?

The Pod template is the entire **`spec.template`** object of a Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  labels:
    team: platform
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
      annotations:
        training.example.com/config-version: "v1"
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
```

Distinguish clearly:

| Field | Scope | Part of Pod template? |
| --- | --- | --- |
| `metadata.labels.team` | Metadata of the **Deployment** | No |
| `spec.replicas` | Desired replica count | No |
| `spec.strategy` | How the Deployment updates the workload | No |
| `spec.selector` | Selector for Pods/ReplicaSets managed by the Deployment | No |
| `spec.template.metadata.labels` | Labels placed on **created Pods** | **Yes** |
| `spec.template.metadata.annotations` | Annotations placed on **created Pods** | **Yes** |
| `spec.template.spec.containers[].image` | Container image | **Yes** |
| `spec.template.spec.containers[].env` | Container environment variables | **Yes** |
| `spec.template.spec.containers[].resources` | Container requests/limits | **Yes** |
| `spec.template.spec.containers[].readinessProbe` | Readiness probe | **Yes** |

Similarly, changing `command`, `args`, `workingDir`, volumes, `serviceAccountName`, or security context **inside the Pod template** changes `spec.template`. Exact scope and comparison depend on the object stored by the API server after defaulting/admission, not on whitespace or comments in a YAML file.

## 2. Rules for Creating a Deployment Revision

**Main rule:** a new revision is recorded when the Deployment's **Pod template (`.spec.template`) changes**. The Deployment controller finds a ReplicaSet with a matching template, or creates a new ReplicaSet if none matches.

Scenarios by category:

| Action | Does `spec.template` change? | Usually creates a new revision? | Explanation |
| --- | --- | --- | --- |
| Change image from tag/digest A to B in Pod template | Yes | **Yes** | New Pods must use the newly declared image |
| Change `env`, `command`, `args`, resources, or probes in template | Yes | **Yes** | Runtime configuration of future Pods changed |
| Add annotation to `spec.template.metadata.annotations` | Yes | **Yes** | Pod template metadata changed; can trigger restarts |
| Add label to `spec.template.metadata.labels` | Yes | **Yes** | Must still satisfy the Deployment's immutable selector |
| Change `spec.replicas` from 2 to 3 | No | **No** | Only requests more/fewer replicas of the current template |
| HPA adjusts replica count via scale subresource | No | **No** | Autoscaling does not alter the template |
| Edit `Deployment.metadata.labels` or Deployment annotations | No | **No** | Deployment-level metadata differs from Pod template metadata |
| Edit `spec.strategy` or `progressDeadlineSeconds` | No | **No** | May change orchestration behavior, not Pod template content |
| Modify data of a ConfigMap/Secret referenced by Pods | No, unless template is edited | **No** | Separate ConfigMap/Secret objects are not the Pod template |
| Reapply YAML with identical effective state | No | **No** | Repeated `apply` is not a new release |
| Delete a ReplicaSet-managed Pod so controller recreates it | No | **No** | ReplicaSet restores count; no new template |
| `kubectl rollout restart` | Yes, updates an annotation in the template | **Yes, when annotation changes** | Requests Pods be recreated via rollout |

**Exception to note:** During rollback or when reverting to an exact historical Pod template, the Deployment controller may **reuse an existing old ReplicaSet** rather than necessarily creating a brand-new ReplicaSet. Thus, "new revision" and "a completely new ReplicaSet must exist every time" are not identical in all cases.

### 2.1. Why Doesn't "Editing a Deployment" Always "Create a New Release"?

Kubernetes does not compare YAML files as plain text. Adding a comment like `# release notes` or reordering valid keys in YAML generally **does not change the effective Pod template**. Likewise, changing `spec.replicas` updates desired replica count without requiring a new Pod configuration version.

Conversely, an annotation inside `spec.template.metadata.annotations`—even if **unread by the application**—still alters the template; the controller can create a revision and trigger a rolling update. This mechanism is commonly used to redeploy Pods when they need to pick up refreshed configuration.

### 2.2. Selector Labels Must Be Preserved

An `apps/v1` Deployment requires `spec.selector` to match Pod template labels, and the selector **cannot be changed arbitrarily after Deployment creation**. Example:

```yaml
spec:
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
        release: v2
```

Adding `release: v2` to the template can create a revision as long as `app: web-demo` remains. Removing `app: web-demo` from the template while `spec.selector.matchLabels.app` still requires it will be rejected by validation. Services also have their own selectors; changing Pod labels can inadvertently prevent a Service from selecting backends.

## 3. How Does the Controller Detect Changes and Cycle ReplicaSets?

After the API server accepts a Deployment change:

1. The Deployment controller observes the new state and compares the Deployment's Pod template against its managed ReplicaSets.
2. If the template changed, the controller selects an existing ReplicaSet with a matching template or creates a new ReplicaSet; the ReplicaSet's Pod template includes the controller-added `pod-template-hash` label to distinguish Pod groups.
3. Under **RollingUpdate**, the controller scales up the new ReplicaSet and scales down the old ReplicaSet within `maxSurge` and `maxUnavailable` bounds.
4. The ReplicaSet controller creates Pods; the scheduler, kubelet, runtime, CNI, and volume drivers bring Pods up.
5. Once enough new Pods are Available, the controller completes the rollout, scales down old replicas, and retains historical ReplicaSets per `revisionHistoryLimit`.

```mermaid
flowchart TD
    APPLY["Manifest/patch sent to kube-apiserver"] --> CHANGE{"Did Pod template change?"}
    CHANGE -- "No" --> SAME["Update metadata/replicas/strategy if needed; no template revision created"]
    CHANGE -- "Yes" --> FIND{"Historical ReplicaSet matches new template?"}
    FIND -- "Yes" --> REUSE["Reuse and adjust matching ReplicaSet"]
    FIND -- "No" --> CREATE["Create ReplicaSet with new Pod template"]
    REUSE --> ROLL["Orchestrate replica counts per strategy"]
    CREATE --> ROLL
    ROLL --> PODS["ReplicaSet creates Pods; Pods schedule and run"]
    PODS --> READY{"Enough Pods Available?"}
    READY -- "Not yet" --> OBS["Keep watching; may report slow progress"]
    READY -- "Yes" --> FIN["Rollout complete; retain/prune history per policy"]
```

**`pod-template-hash` is not a user-managed "application version ID."** The hash helps the Deployment differentiate ReplicaSets/Pods generated from distinct templates. Never depend on the hash value for release routing or substitute it for image tags/digests. The hash label is controller-managed and can be adjusted to resolve hash collisions.

### 3.1. Do Old Pods Disappear Immediately During a Rollout?

Usually **no** with RollingUpdate. Example:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

Suppose the Deployment needs two Pods:

- `maxSurge: 1` allows the planned Pod count to exceed desired replicas by at most one during updates (temporarily up to three Pods).
- `maxUnavailable: 0` instructs the controller not to proactively drop Available Pods below desired during rolling updates per controller rules.
- New Pods must be created, started, and reach Available before the controller continues removing old Pods per strategy.

This helps reduce intentional disruption, **without promising zero downtime**: node failures, unready Pods, insufficient capacity, open connections, or apps lacking graceful shutdown can still cause request errors.

With `strategy.type: Recreate`, old Pods are terminated before new Pods are created per Deployment strategy; this can cause noticeable downtime and is typically chosen for apps unable to run two versions concurrently.

### 3.2. ReplicaSet Is Not a Direct Editing Target

The Deployment is the **source of truth** for the Pod template and rollout strategy. Directly editing a Deployment-owned ReplicaSet or editing/deleting individual Pods to "change versions" is not a stable release process: the controller may restore or recreate Pods from the Deployment's template. Edit **`Deployment.spec.template`**, then monitor the rollout and ReplicaSets through the API.

## 4. Revision vs. Generation and resourceVersion

When inspecting a Deployment, you will encounter several "version-like" fields with different meanings:

| Field / Concept | What it represents | When it changes |
| --- | --- | --- |
| **Deployment revision** | Historical milestone of a **Pod template** update managed by the Deployment controller | When a new template rollout is processed; visible via `rollout history` and the revision annotation on ReplicaSets |
| `metadata.generation` | Generation of the **Deployment spec** | Increments when `spec` changes, including `replicas` edits that create no revision |
| `status.observedGeneration` | Spec generation **observed/processed** by the controller per reported status | Increases as the controller catches up to the new generation |
| `metadata.resourceVersion` | API object version identifier used for concurrency/watch | Changes even on metadata or status updates; **not** a release number |
| Image tag/digest | Artifact reference run inside the container | Changes in Pod template only when manifest updates; registry tags can be overwritten without YAML changing |
| Pod UID | Identifier of a specific Pod object | Changes when a new Pod is created; container restarts in the same Pod do not change UID |

Example:

```text
Step 1: create Deployment with template A  → revision 1, initial generation
Step 2: scale replicas 2 → 3               → generation may increase; revision stays 1
Step 3: edit image in template             → new revision, generation increases
Step 4: update Deployment annotation       → resourceVersion changes; revision does not increase
```

**Do not use `metadata.generation` to name releases** or infer how many Pod templates were deployed. Generation can increment from non-template changes. `observedGeneration` shows the controller saw a spec version, but **does not prove the rollout succeeded or Pods are Ready**.

### 4.1. Observing Values on a Cluster

```bash
kubectl -n deploy-template-lab get deployment web-demo \
  -o jsonpath='{.metadata.generation}{" observed="}{.status.observedGeneration}{"\n"}'

kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo -o wide
```

Run these commands **only after creating** the exercise in the next section, or substitute real Deployment/namespace names.

Old ReplicaSets may be retained at `replicas: 0` for rollback. Kubernetes does not store source code history, full Git manifests, or ConfigMap/Secret data inside a Deployment revision; full release traceability requires CI/CD, version control, image digests, audits, and external config management.

## 5. Hands-On: Distinguishing Scale, Metadata Changes, and Pod Template Changes

Practice on a learning cluster with `kubectl`, permissions to create namespaces/Deployments/Services, and nodes able to pull public nginx images. These commands **modify** cluster state; do not run directly on production. If you cannot create namespaces, use an admin-assigned namespace and update names consistently.

### 5.1. Create a test namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace deploy-template-lab
kubectl auth can-i create deployments -n deploy-template-lab
kubectl auth can-i create services -n deploy-template-lab
```

If the namespace already exists and belongs to someone else, do not overwrite it; choose another dedicated namespace.

### 5.2. Save the manifest `web-demo.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  labels:
    app: web-demo
    owner: training
spec:
  replicas: 2
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
        component: frontend
      annotations:
        training.example.com/config-version: "v1"
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

The file **omits namespace** so you can target `-n deploy-template-lab`. The Deployment manages two Pods, while the Service selects Pods labeled `app: web-demo` in the same namespace. `readinessProbe` checks `/` on nginx. Public image tags are convenient for demos, though tags are mutable; strict release environments should use vetted images and pin digests.

### 5.3. Create the first revision

```bash
# Ask API server to check schema/admission without creating resources
kubectl -n deploy-template-lab apply --dry-run=server -f web-demo.yaml

# Submit declaration
kubectl -n deploy-template-lab apply -f web-demo.yaml

# Wait for Deployment convergence
kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s

# Inspect history, ReplicaSets, Pods, and Service
kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get deployment,replicaset,pod -o wide
kubectl -n deploy-template-lab get service web-demo
```

In a fresh namespace without unexpected admission mutations, the result is typically **one ReplicaSet** managing **two Pods** of the first template. Rollout history usually shows **revision 1**. The ReplicaSet name has a hash suffix, such as `web-demo-<hash>`; the exact hash depends on the template.

Inspect detailed status:

```bash
kubectl -n deploy-template-lab describe deployment web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo --show-labels
kubectl -n deploy-template-lab get pods -l app=web-demo -o wide
```

If rollout status has not completed, inspect Events and `describe` before proceeding; insufficient node resources, image pull errors, or readiness failures can keep new Pods from becoming Available.

### 5.4. Test a change that **does not create a revision**: scaling

Scale replicas from 2 to 3:

```bash
kubectl -n deploy-template-lab scale deployment/web-demo --replicas=3
kubectl -n deploy-template-lab get deployment web-demo
kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo
```

Observation: **the existing ReplicaSet now requests three Pods**, yet there is no new Pod template, so scaling alone creates no revision. The Deployment's `metadata.generation` may increment because `spec` changed; **do not confuse that with a revision**.

Return replicas to 2 to save lab capacity:

```bash
kubectl -n deploy-template-lab scale deployment/web-demo --replicas=2
```

**If a real Deployment is managed by an HPA**, manual scaling may quickly be overwritten by the HPA. Do not use `kubectl scale` to hold fixed replicas long-term while an HPA is active.

### 5.5. Test a change that **does not create a revision**: Deployment metadata

```bash
kubectl -n deploy-template-lab annotate deployment/web-demo \
  training.example.com/change-note=deployment-only --overwrite

kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get deployment web-demo --show-labels
```

The annotation just added lives at **`Deployment.metadata.annotations`**. It is **not** `Deployment.spec.template.metadata.annotations`, so it does not trigger Pod replacement and creates no revision.

To see the difference clearly:

```bash
kubectl -n deploy-template-lab get deployment web-demo \
  -o jsonpath='{.metadata.annotations}{"\n"}{.spec.template.metadata.annotations}{"\n"}'
```

Annotations at the two levels have distinct meanings. Editing Deployment-level metadata does not "push annotations down to existing Pods."

### 5.6. Test a change that **creates a revision**: `env` in the Pod template

`kubectl set env` updates `containers[].env` inside the Deployment's **Pod template**:

```bash
kubectl -n deploy-template-lab set env deployment/web-demo LAB_REVISION=v2
kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s

kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo -o wide
kubectl -n deploy-template-lab get pods -l app=web-demo -o wide
```

Default Nginx ignores `LAB_REVISION`; this example is **solely to change the Pod template**. Because the template genuinely differs, the controller rolls out a new version. When rolling update finishes, the old ReplicaSet typically rests at `DESIRED 0` and the new ReplicaSet manages two Ready Pods. History gains a new revision even though the nginx image did not change.

Inspect env in the template:

```bash
kubectl -n deploy-template-lab get deployment web-demo \
  -o jsonpath='{.spec.template.spec.containers[0].env}{"\n"}'
```

**Evidence to record:** before/after revisions, ReplicaSet names, Available Pod count, and rollout conditions. Never declare success merely because `kubectl set env` reported updated.

### 5.7. Test a change that **creates a revision**: annotation **inside** the Pod template

The `patch` command below edits **`spec.template.metadata.annotations`** (not top-level Deployment metadata):

```bash
kubectl -n deploy-template-lab patch deployment web-demo --type=merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"training.example.com/config-version":"v2"}}}}}'

kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s
kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo
```

The new annotation creates a revision even with an unchanged container image. This mechanism is used to request rolling restarts or attach config checksums to the Pod template. **Setting the exact same `v2` value again** creates no additional revision if effective template state stays unchanged.

To test **changing the image**, you can use a real image provided by your registry and approved by your team:

```bash
# Change only if the tag/image after "=" is verified to exist
kubectl -n deploy-template-lab set image deployment/web-demo \
  nginx=nginx:alpine

kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s
```

In this example, `nginx:alpine` is a common public tag, though it still depends on pull access and availability during practice; do not use unvetted tags in production. If the image changes yet Pods fail to become Ready, inspect Events and logs and consider rolling back.

### 5.8. Inspect revisions and roll back

```bash
# View revisions retained per revisionHistoryLimit
kubectl -n deploy-template-lab rollout history deployment/web-demo

# Inspect details of a specific revision if present in history
kubectl -n deploy-template-lab rollout history deployment/web-demo --revision=2

# Revert to the Pod template of the prior revision
kubectl -n deploy-template-lab rollout undo deployment/web-demo
kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s

# Check new Pods, ReplicaSets, and Deployment conditions
kubectl -n deploy-template-lab get replicasets -l app=web-demo
kubectl -n deploy-template-lab describe deployment web-demo
```

`--revision=2` only works if revision 2 **still exists in history** on the current Deployment; in another cluster or after cleanup, that revision may not exist. `rollout undo` defaults to the previous template version, and accepts `--to-revision=<num>` when targeting a specific milestone.

Rollback **restores the Pod template**; it does not automatically undo ConfigMaps, Secrets, database migrations, schemas, external APIs, or written data. If a historical Pod template matches an old ReplicaSet, the controller may **reuse that ReplicaSet**; do not infer a brand-new Pod template was created merely because the current revision number increased.

### 5.9. Clean up the lab

```bash
kubectl -n deploy-template-lab delete -f web-demo.yaml
```

Only delete the namespace after verifying **you created it exclusively** and it holds no one else's resources or data:

```bash
kubectl delete namespace deploy-template-lab
```

## 6. ConfigMap/Secret Changes Without Deployment Rollout: Why?

This is a very common operational misunderstanding.

Suppose the Pod template contains:

```yaml
env:
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: web-settings
        key: LOG_LEVEL
```

You change the `web-settings` ConfigMap data from `info` to `debug`. **`Deployment.spec.template` remains unchanged**: it still references the same ConfigMap name and key, so the Deployment controller **has no reason to create a new revision**. Moreover, environment variables of already-running containers **do not auto-update** when a ConfigMap changes.

Options to deploy the new values:

| Approach | Mechanism | Notes |
| --- | --- | --- |
| Update image/template via new release | Modifies Pod template and triggers rollout | Fits versioned GitOps/CI-CD workflows |
| `kubectl rollout restart deployment/<name>` | Adds/updates restart annotation in Pod template, triggering rollout | Does not alter ConfigMap content; new Pods read current config |
| Inject config data checksum into `spec.template.metadata.annotations` | Different checksum changes template and triggers rollout | Works only when pipeline/templating actually updates the checksum |
| Third-party auto-reload controller | Watches ConfigMaps/Secrets and updates Pod templates or restarts per design | Not default Kubernetes behavior; requires installation, RBAC, and governance |

**Example of rollout restart:**

```bash
kubectl -n deploy-template-lab rollout restart deployment/web-demo
kubectl -n deploy-template-lab rollout status deployment/web-demo
kubectl -n deploy-template-lab rollout history deployment/web-demo
```

Normally `kubectl rollout restart` updates the `kubectl.kubernetes.io/restartedAt` annotation **inside the Pod template**. From the Deployment controller's perspective, the template changed so a rolling update runs, even though the image and env references look identical.

**Caveat:** For ConfigMaps/Secrets mounted as volumes, mounted file contents can update via kubelet sync, though the app itself may still require reloading. With `subPath`, update behavior differs. Do not apply "env does not update" blindly to all mount types; check your config source type and app reload behavior.

### 6.1. Does Overwriting an Image Tag Trigger an Automatic Rollout?

**No.** If the manifest keeps `image: registry.example.com/team/app:latest` while the registry updates the contents behind `latest`, the image string in the Pod template **did not change**. Kubernetes does not watch registries for tag mutations to create revisions.

Pods created later may pull different contents depending on `imagePullPolicy` and node caches, causing **version drift across replicas despite identical image strings**. Better production practice is to use verified image digests, update digests in the Pod template via controlled release pipelines, and monitor rollouts.

## 7. Paused Deployments, Rollout History, and Retention Limits

### 7.1. Pause and resume

Kubernetes supports pausing a Deployment's rollout progress:

```bash
# Run only on an existing test Deployment
kubectl -n deploy-template-lab rollout pause deployment/web-demo

# Update Pod template while paused
kubectl -n deploy-template-lab set env deployment/web-demo LAB_REVISION=paused-v3

# Resume deploying accumulated changes
kubectl -n deploy-template-lab rollout resume deployment/web-demo
kubectl -n deploy-template-lab rollout status deployment/web-demo
```

When a Deployment is **paused**, you can accumulate edits in the Pod template **without starting a new rollout** for each intermediate edit; after `resume`, the controller deploys the final template. This is an important exception to the simplified rule "changing template immediately creates a new ReplicaSet." Never leave a Deployment paused indefinitely.

Rolling back a **paused** Deployment is not a supported workflow; resume first and manage the rollout per cluster guidelines. Note that `kubectl rollout status` may report the Deployment is paused/stalled rather than creating new Pods.

### 7.2. `revisionHistoryLimit`

`spec.revisionHistoryLimit` caps how many old ReplicaSets are kept after a rollout completes, saving metadata resources and preventing unbounded history growth:

```yaml
spec:
  revisionHistoryLimit: 5
```

Old ReplicaSets generally sit at `replicas: 0`. Once pruned from history, the ability to run `rollout undo --to-revision` to those removed versions is lost. `revisionHistoryLimit` is not a full artifact archive and does not replace source control or release systems.

While a rollout is still in progress, old ReplicaSets may temporarily exceed the limit; the controller cleans up history when eligible. Therefore, never rely on this limit to assert there are **strictly** N ReplicaSets at every moment.

### 7.3. `CHANGE-CAUSE` and Release Traceability

`kubectl rollout history` displays revisions alongside a `CHANGE-CAUSE` column if a relevant change-cause annotation is present. The value may show `<none>` because Kubernetes **does not automatically record** business reasons, Git commits, or ticket IDs whenever the template changes. Track releases in CI/CD or GitOps and link revisions to image digests, pull requests, configs, and deployment timestamps.

## 8. Monitoring Progress: A New Revision Does Not Mean a Successful Rollout

After the Deployment controller accepts a new Pod template, subsequent stages can still fail:

| Stage | Common errors | Signs |
| --- | --- | --- |
| API/validation | Invalid fields, selector mismatch, admission rejection | `kubectl apply`/`patch` returns an error |
| ReplicaSet/Pod creation | Quotas or policies block Pod creation | `kubectl describe rs`, `FailedCreate` Events |
| Scheduling | Nodes lack CPU/RAM, taints/affinity/volume topology | Pod `Pending`, `FailedScheduling` |
| Runtime | Image pull fails, missing Secret, volume mount error | `ImagePullBackOff`, `ContainerCreating`, Events |
| Application | Container crashes, bad config, OOMKilled | `CrashLoopBackOff`, logs, `lastState` |
| Readiness/availability | Probe fails or app not Ready | Pod `READY 0/1`, low Deployment Available |
| Cluster capacity | `maxSurge` needs extra Pod yet nodes are full | Extended rollout even though new ReplicaSet exists |
| Traffic | Service selector no longer matches Pod labels | Service has few or zero Ready endpoints |

### 8.1. Reading conditions and replica counts

```bash
kubectl -n deploy-template-lab get deployment web-demo
kubectl -n deploy-template-lab describe deployment web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo
kubectl -n deploy-template-lab get pods -l app=web-demo -o wide
kubectl -n deploy-template-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Useful fields:

- `spec.replicas`: desired Pods for the Deployment.
- `status.updatedReplicas`: Pods in the new/updated ReplicaSet matching the current template (per controller status).
- `status.readyReplicas`: Pods currently Ready.
- `status.availableReplicas`: Available Pods, factoring in `minReadySeconds` if configured.
- `status.unavailableReplicas`: Pods not yet Available as calculated by Kubernetes.
- `status.conditions[]`: conditions like `Progressing`, `Available`, reasons, and messages.
- `status.observedGeneration`: which generation the controller has observed.

Common pitfall: **a Ready Pod does not immediately mean Available if `minReadySeconds` is greater than 0**. The Deployment needs enough Available replicas before concluding the rollout is complete per thresholds and policies.

### 8.2. Progress deadline

`spec.progressDeadlineSeconds` is the wait period before the Deployment can report `Progressing=False` with reason `ProgressDeadlineExceeded`. When this occurs, the controller **does not automatically roll back to the previous version** just because the deadline passed. You must investigate the cause, fix it, or explicitly decide to roll back.

```bash
kubectl -n deploy-template-lab rollout status deployment/web-demo --timeout=180s
kubectl -n deploy-template-lab describe deployment web-demo
```

`--timeout=180s` is how long the **`kubectl` client** waits for the command, distinct from `Deployment.spec.progressDeadlineSeconds` used by the controller. A client command timing out does not prove the controller reported `ProgressDeadlineExceeded`.

## 9. Diagnosing "Changed Without Seeing a Revision" Scenarios

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| Second `apply`, no new ReplicaSet | Pod template stored in API did not change | `kubectl get deployment -o yaml` and `rollout history` |
| Scaled 2 → 5 yet revision did not increase | Scaling is outside the Pod template | `spec.replicas`, `metadata.generation`, and `rollout history` |
| Edited Deployment annotation, Pods unchanged | Annotation is at Deployment-level `metadata.annotations` | Compare with `spec.template.metadata.annotations` |
| Edited ConfigMap yet containers still use old env | Env is fixed at container creation; template unchanged | Check references, ConfigMap, and rollout history |
| Registry tag updated yet Pods do not roll out | Template still specifies the same tag string | Compare image in spec with actual `imageID`/digest |
| Edited Pod template yet no new Pods appear | Deployment is paused or controller has not converged | `kubectl get deployment -o yaml`, `describe`, status/Events |
| New revision exists yet rollout stalls | Insufficient capacity, image pull failure, or failing readiness | `kubectl rollout status`, Pod Events, and logs |
| Service loses backends after label edit | New labels no longer match Service selector | `kubectl get pods --show-labels`, `get endpointslices` |
| Edited old ReplicaSet and changes reverted | Deployment controller owns template/replicas | Edit Deployment instead of editing children directly |
| Rollback cannot find old revision | `revisionHistoryLimit` pruned historical ReplicaSets | `kubectl rollout history`, GitOps/CI artifacts |
| Revision increased yet no extra ReplicaSet created | Rollback may reuse a historical ReplicaSet | Check revision annotations and each ReplicaSet's Pod template |

### 9.1. Ordered Isolation Workflow

1. **Confirm context and namespace**; avoid inspecting a Deployment of the same name in a different cluster.
2. **Confirm whether the template actually changed**, not just file formatting or Deployment-level annotations.
3. **Check paused state**, revision history, and owner relationships between ReplicaSets and Deployment.
4. **Check replica/rollout conditions**, `observedGeneration`, and `progressDeadlineSeconds`.
5. **Drill down ReplicaSet → Pod → Events → logs/probes**, distinguishing Pod creation, scheduling, runtime, and readiness errors.
6. **Verify the traffic path**, Service selector, and EndpointSlices if the app is an HTTP/network service.

Read-only inspection commands:

```bash
kubectl -n deploy-template-lab get deployment web-demo -o yaml
kubectl -n deploy-template-lab rollout history deployment/web-demo
kubectl -n deploy-template-lab get replicasets -l app=web-demo -o yaml
kubectl -n deploy-template-lab get pods -l app=web-demo --show-labels
kubectl -n deploy-template-lab get endpointslices \
  -l kubernetes.io/service-name=web-demo
kubectl -n deploy-template-lab get events \
  --sort-by=.metadata.creationTimestamp
```

In shared environments, never expose full YAML/logs if they contain Secret references or sensitive data. `get`, `list`, and `watch` depend on RBAC; receiving `Forbidden` does not mean a resource does not exist.

## 10. Safe Release and Operational Principles

1. **Release via deliberate Pod template changes.** Update pipeline-managed image digests, envs, probes, or annotations; never "exec and patch" running Pods.
2. **Separate scaling from releasing.** Autoscaling adjusts `replicas`, not images/configs. Avoid accidentally overwriting HPA replicas from CI/CD manifests.
3. **Pin vetted images.** Use immutable digests instead of relying on mutable tags; record the link from Git commit → image digest → Deployment template.
4. **Manage external configurations.** Updating ConfigMaps/Secrets does not create revisions automatically; use rollout/reload policies, protect credentials, and avoid embedding tokens in Pod annotations.
5. **Preserve stable selectors.** Keep labels used by Deployments and Services intact; check NetworkPolicies and observability tools that rely on labels.
6. **Reserve rollout capacity.** `maxSurge` demands extra capacity and `maxUnavailable` affects availability; account for quotas, PDBs, and scheduling constraints.
7. **Design readiness and graceful shutdown.** Container Running does not mean Ready; handle in-flight requests, long-lived connections, and safe rollbacks.
8. **Do not confuse client timeouts with Deployment failures.** Inspect conditions/Events/`observedGeneration` before drawing conclusions.
9. **Store history outside Kubernetes.** `revisionHistoryLimit` caps old ReplicaSets; GitOps/CI must retain manifests, build artifacts, and migrations.
10. **Practice recovery.** Rehearse rollouts and rollbacks in production-like environments, covering image pull failures, startup/readiness issues, and external data dependencies.

## 11. Self-Check Questions

1. Which part of a Deployment determines when a new rollout revision is created? Why doesn't reapplying the exact same file usually create a revision?
2. What is the difference between `Deployment.metadata.annotations` and `Deployment.spec.template.metadata.annotations` for revision creation?
3. Does changing `spec.replicas` from 2 to 5 increment `metadata.generation`? Does it necessarily increment Deployment revision?
4. When modifying the image in the Pod template, what tasks do the Deployment controller and ReplicaSet controller each perform?
5. With `maxSurge: 1`, `maxUnavailable: 0`, and two replicas, why might a rollout require capacity for three Pods?
6. If you modify ConfigMap data while keeping its name/key unchanged in `env.valueFrom`, does Kubernetes automatically roll out the Deployment? Why or why not?
7. How does `kubectl rollout restart` create a revision without changing the image?
8. When rolling back to an old template, must Kubernetes always create a completely new ReplicaSet?
9. A `paused` Deployment has its `spec.template` updated: why don't new Pods appear right away?
10. Are `metadata.resourceVersion` and `status.observedGeneration` release numbers? Why or why not?
11. How do a `rollout status --timeout` expiration and `ProgressDeadlineExceeded` differ?
12. New Pods are Running yet not Ready, and the Service has no backends for the new version. Which components and fields will you check?

**Hints:** (1) `spec.template`; an unchanged template requires no new Pod version rollout. (2) Only metadata **inside the template** is part of the Pod template. (3) Spec changes can increment generation, yet scaling does not create a template revision. (4) Deployment selects/creates and orchestrates ReplicaSets; ReplicaSet creates Pods. (5) One extra Pod beyond desired is needed to preserve availability during updates. (6) No; ConfigMap data sits outside the template, and running containers' env does not auto-update. (7) It updates a restart annotation inside the template. (8) No, the controller can reuse a matching historical ReplicaSet. (9) Pausing defers rollout of template edits until resumed. (10) No; they track object API concurrency versions and controller spec observation state. (11) Client CLI timeout differs from progress deadline evaluation by the Deployment controller. (12) Check readiness/probes, Pod Events/logs, resources/scheduling, Deployment conditions, Service labels/selectors, and EndpointSlices.

**Takeaway:** **Deployment revisions occur when the Pod template has an effective change; scaling, Deployment metadata, and external ConfigMaps/Secrets do not automatically create revisions.** Inspect `spec.template` first, then trace **Deployment → ReplicaSet → Pod → Ready/Available → Service endpoints** to confirm a new release is actually serving rather than merely accepted by the API.
