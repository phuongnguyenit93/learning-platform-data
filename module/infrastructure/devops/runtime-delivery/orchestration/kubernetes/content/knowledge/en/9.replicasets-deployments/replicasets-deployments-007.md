# Tracking Deployment Rollout Status, History, and Revisions in Kubernetes

## Learning Objectives

When deploying a new version, Kubernetes does not replace every Pod in a single instantaneous operation. A **Deployment** coordinates one or more **ReplicaSets**, each managing a group of Pods from a declared template. Moving from an old Pod template to a new Pod template is a **rollout**. Operators must know **where the rollout stands**, **which versions have been deployed**, and **when to revert**—without confusing API acceptance of a change with the application safely serving traffic.

This lesson belongs to the **ReplicaSets and Deployments** chapter of the Kubernetes orchestration track. Rollout tracking skills connect directly to Pods, Services, probes, scheduling, RBAC, autoscaling, monitoring, and workload troubleshooting under the desired-state model.

After studying this lesson, you will be able to:

1. Explain the **Deployment → ReplicaSet → Pod** relationship, how the Deployment controller reconciles desired state, and why multiple ReplicaSets exist during updates.
2. Distinguish **revision** (Pod template history), **rollout** (version transition process), **rollout status** (progress), and **rollout history** (retained revisions).
3. Use `kubectl rollout status`, `kubectl rollout history`, and `kubectl rollout history --revision=N` to observe a deployment.
4. Read `spec`, `status`, `conditions`, `generation`, `observedGeneration`, replica counts, and Events to diagnose rollouts.
5. Understand conditions for creating a new revision, `revisionHistoryLimit`, `progressDeadlineSeconds`, RollingUpdate strategy, pause/resume, and rollback.
6. Practice creating a new revision, observing a failing rollout, and recovering safely in a test namespace.

## 1. Deployment, ReplicaSet, and Pod: Who Does What?

A Deployment declares a Pod template and desired replica count. The Deployment controller manages ReplicaSets; each ReplicaSet controller maintains the Pods matching its ReplicaSet. The scheduler assigns Pods to nodes, and kubelet plus the container runtime actually run containers.

~~~mermaid
flowchart TD
    M["Deployment web<br/>spec.replicas: 3<br/>spec.template: v2"]
    DC["Deployment controller<br/>orchestrates RollingUpdate"]
    O["ReplicaSet web-old<br/>Pod template v1<br/>spec.replicas: 1"]
    N["ReplicaSet web-new<br/>Pod template v2<br/>spec.replicas: 2"]
    P1["Pod v1"]
    P2["Pod v2 A"]
    P3["Pod v2 B"]
    M --> DC
    DC --> O
    DC --> N
    O --> P1
    N --> P2
    N --> P3
~~~

The diagram illustrates a **mid-transition snapshot**. The Deployment targets three replicas yet temporarily maintains Pods across multiple ReplicaSets to minimize disruption. Exact counts depend on `maxSurge`, `maxUnavailable`, Pod states, and cluster capacity.

### Role of Each Object

| Object | Desired state | Observed state | When to inspect? |
|---|---|---|---|
| **Deployment** | `spec.replicas`, `spec.template`, `spec.strategy` | `readyReplicas`, `updatedReplicas`, `availableReplicas`, `conditions` | Assessing rollout progress and application availability. |
| **ReplicaSet** | `spec.replicas` and Pod template for one revision | `status.replicas`, `readyReplicas`, `availableReplicas` | Checking how many Pods remain on old vs. new versions. |
| **Pod** | Container images, resources, volumes, probes, scheduling constraints | Pod conditions, container states, restart count, Events | Diagnosing why Pods are unready, Pending, failing image pulls, or crashing. |

**Do not edit Deployment-managed ReplicaSets as a routine deployment method.** The Deployment controller reconciles and overwrites certain edits. Manage desired state via Deployment manifests or your pipeline/GitOps workflow.

## 2. What Is a Deployment Revision?

A **Revision** is a sequential number identifying changes to a Deployment's **Pod template**. Kubernetes tracks revision history via the corresponding ReplicaSets and a controller-managed annotation, typically `deployment.kubernetes.io/revision`.

Timeline example:

| Action | Deployment Pod template | Typical observed revision | Requires new Pod rollout? |
|---|---|---|---|
| Create Deployment with Nginx and config v1 | v1 | 1 | Yes: initial creation. |
| Change `spec.template.spec.containers[*].image` to new image | v2 | 2 | Yes. |
| Change an annotation in `spec.template.metadata.annotations` | v3 | 3 | Yes: Pod template changed. |
| Scale only `spec.replicas` from 2 to 4 | Stays v3 | Pod template revision unchanged | Does not create a new revision just for scaling; current ReplicaSet adjusts Pod count. |
| Change only Deployment `metadata.labels` or `metadata.annotations` | Stays v3 | Pod template revision unchanged | Typically triggers no new Pod rollout. |

The numbers **1, 2, 3** above assume a fresh Deployment with no concurrent actors editing it. Revision numbers are not "application release versions" or image tags; they are managed by the **Deployment controller** and should not be set manually via the revision annotation.

### Changes That Typically Create a New Revision

- Changing image, command, environment variables, resource requests/limits, probes, or volume mounts inside `spec.template`.
- Editing labels/annotations on the **Pod template** under `spec.template.metadata`, even if the image is unchanged.
- Running `kubectl rollout restart`: kubectl updates a timestamp annotation inside the Pod template, triggering a new rollout.

### Changes That Do Not Automatically Create a Pod Template Revision

- Scaling `spec.replicas`, including HPA updates through the scale subresource.
- Editing annotations/labels at `Deployment.metadata` rather than `spec.template.metadata`.
- Changing Deployment-level fields outside the Pod template, such as rollout strategy settings; the controller may adjust progress behavior, without creating a new Pod template revision.

**Distinction:** `metadata.generation` tracks Deployment spec generations managed by the API server; `revision` tracks Pod template history managed by the Deployment controller. They are **not the same counter**: changing `spec.replicas` can increment generation without creating a new revision.

## 3. How Does RollingUpdate Operate?

Deployments default to `RollingUpdate`: gradually scaling up Pods in the new ReplicaSet and scaling down the old ReplicaSet. You can tune transitions via:

~~~yaml
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 5
  progressDeadlineSeconds: 180
~~~

| Field | Meaning | Key notes |
|---|---|---|
| `replicas` | Desired Pod total at steady state | HPA or other actors may adjust this field. |
| `maxSurge` | Pods allowed above desired replicas during rollout | `1` permits creating at most one extra Pod per strategy, requiring sufficient node capacity/quota. |
| `maxUnavailable` | Pods allowed to be unavailable during rollout | `0` aims to preserve full Available Pods if old Pods remain healthy. |
| `minReadySeconds` | Duration a Pod must stay continuously Ready to count as Available | Ready Pods are not immediately counted Available if > 0. |
| `progressDeadlineSeconds` | Limit on lack of progress monitored by the Deployment controller | Controller marks rollout stalled; **does not auto-rollback**. |

Both `maxSurge` and `maxUnavailable` accept integers or percentages. For percentages, rounding differs: `maxSurge` rounds up, `maxUnavailable` rounds down. Both cannot be 0 simultaneously in RollingUpdate.

With `maxUnavailable: 0`, a failing rollout can keep old Pods serving while new Pods stay unready. Yet there is **no absolute zero-downtime guarantee** if nodes fail, external dependencies break, old Pods are evicted unexpectedly, or the Service dataplane has issues.

### Readiness and When a Pod Counts as Available

Readiness probes, startup probes, and container states determine when a Pod is Ready. Afterward, `minReadySeconds` can require the Pod to remain Ready for a period before counting toward the Deployment's `availableReplicas`.

Therefore:

~~~text
Container Running
    does not mean
Pod Ready
    does not mean
Deployment has enough Available replicas
    does not mean
Application meets SLO / business correctness
~~~

A successful `kubectl apply` only means the API accepted the resource change. Always monitor `rollout status` and verify the application afterward.

## 4. `kubectl rollout status`: Tracking a Deployment Rollout

Basic commands:

~~~bash
kubectl -n rollout-lab rollout status deployment/web

# Limit how long kubectl waits
kubectl -n rollout-lab rollout status deployment/web --timeout=180s

# Check current status once without watching
kubectl -n rollout-lab rollout status deployment/web --watch=false
~~~

`kubectl rollout status` watches a Deployment converging toward its desired state. Output typically looks like:

~~~text
Waiting for deployment "web" rollout to finish: 1 out of 3 new replicas have been updated...
Waiting for deployment "web" rollout to finish: 2 of 3 updated replicas are available...
deployment "web" successfully rolled out
~~~

This is an **illustrative message format**, not output from a specific cluster. Exact text varies by state and `kubectl` version.

### Interpreting Command Outcomes

| Outcome | What you may conclude | What you must not conclude |
|---|---|---|
| Exit code 0, `successfully rolled out` | Deployment met Kubernetes rollout completion criteria at observation time. | All business APIs, databases, Internet paths, and SLOs are healthy. |
| Command reports timeout | `kubectl` exhausted its **client wait budget** before rollout finished. | Deployment exceeded `progressDeadlineSeconds` or will never recover. |
| Command reports deployment exceeded progress deadline | Controller marked rollout stalled past the configured deadline. | Kubernetes automatically rolled back the app. |
| Command fails with Forbidden or connection error | API permissions or connectivity failed. | That the application Pods themselves are broken. |

### `--timeout` and `progressDeadlineSeconds` Are Different Concepts

- `kubectl rollout status --timeout=60s` sets how long the **client waits** for a result. If 60s elapses before completion, the command exits with error while the Deployment continues rolling out.
- `Deployment.spec.progressDeadlineSeconds: 180` is the deadline the **Deployment controller** uses to detect stalled progress. When exceeded, the controller sets `Progressing=False` with reason `ProgressDeadlineExceeded`. It does not auto-revert.
- While a Deployment is **paused**, the progress deadline does not mark stalled progress the way an active rollout does.

Therefore, a 60-second client timeout before a 180-second deadline is **not evidence** that the controller marked `ProgressDeadlineExceeded`.

### Pinning a Specific Revision with `--revision`

By default, `rollout status` watches the latest rollout. If someone else updates the Pod template while you watch, the command may switch to tracking the newer rollout. To verify a specific revision, use:

~~~bash
# Replace 2 with the actual revision to watch
kubectl -n rollout-lab rollout status deployment/web --revision=2 --timeout=180s
~~~

If your targeted revision is superseded by a newer rollout mid-watch, the command reports that your revision was superseded rather than silently claiming the old rollout finished. This is especially valuable in CI/CD when multiple pipelines deploy to the same Deployment.

Never assume the revision is always 2: inspect actual history and ReplicaSets before choosing the flag.

## 5. `kubectl rollout history`: Retained Deployment History

Common commands:

~~~bash
# List revisions retained in history
kubectl -n rollout-lab rollout history deployment/web

# Inspect the Pod template of a specific revision
kubectl -n rollout-lab rollout history deployment/web --revision=2

# Inspect corresponding ReplicaSets and Pods
kubectl -n rollout-lab get replicasets -l app=web -o wide
kubectl -n rollout-lab get pods -l app=web -o wide
~~~

Example history listing:

~~~text
deployment.apps/web
REVISION  CHANGE-CAUSE
1         Khoi tao Deployment web v1
2         Doi Pod template sang ban v2
3         Cap nhat image cua web
~~~

**This is illustrative output.** The `CHANGE-CAUSE` column shows `<none>` if no matching metadata is set; Kubernetes does not automatically generate full business changelogs per revision. `rollout history --revision=N` shows the saved Pod template for that revision—it does **not automatically** produce a Git diff, application changelog, or proof that tests passed.

### How Revisions Map to ReplicaSets

A Deployment typically maintains one ReplicaSet per distinct Pod template retained in history:

- The **active** version's ReplicaSet has nonzero `spec.replicas` and running Pods.
- **Old** version ReplicaSets are normally scaled to 0 yet retained to support rollback.
- The `deployment.kubernetes.io/revision` annotation on each ReplicaSet lets the controller track revision order; never edit controller-managed annotations manually.
- `ownerReferences` identify which Deployment owns each ReplicaSet. If multiple ReplicaSets in a namespace share labels, inspect owner references before attributing all of them to one Deployment.

~~~bash
kubectl -n rollout-lab get rs -l app=web -o yaml
kubectl -n rollout-lab describe deployment web
~~~

In ReplicaSet YAML, inspect `metadata.annotations["deployment.kubernetes.io/revision"]`, `metadata.ownerReferences`, `spec.replicas`, and `status`. Do not confuse revision numbers with the hash suffix of ReplicaSet names; the hash differentiates Pod templates, not revision counts.

### Recording Change Reasons with `kubernetes.io/change-cause`

To display release reasons in history, set the **Kubernetes-supported** annotation `kubernetes.io/change-cause` on the Deployment **before creating a new Pod template revision**:

~~~bash
# Record change-cause on the Deployment
kubectl -n rollout-lab annotate deployment web \
  kubernetes.io/change-cause="Cap nhat Pod template v2" --overwrite

# Next, apply a controlled Pod template change via manifest or patch
~~~

The Deployment controller copies change-cause to the corresponding ReplicaSet's metadata, enabling `rollout history` to display that column. Adding the annotation **after** a revision already exists will not retroactively populate descriptions on old revisions.

Do not rely on `kubectl --record`: depending on client version, that flag is deprecated/removed. In real organizations, reliable changelogs belong in Git commits, CI/CD runs, artifact digests, and deployment systems rather than a single annotation string.

### How `revisionHistoryLimit` Affects Rollback

~~~yaml
spec:
  revisionHistoryLimit: 5
~~~

The standard Deployment default is **10**. After a rollout completes and the controller cleans up old ReplicaSets, `revisionHistoryLimit` caps how many **old** ReplicaSets are kept. Once pruned, a ReplicaSet no longer holds the Pod template needed for `kubectl rollout undo --to-revision=N`.

- Small values save old ReplicaSet metadata but narrow the Kubernetes API rollback window.
- Setting `0` removes rollback history after cleanup; it does **not** delete Git files, images, or external backups.
- History may not be pruned immediately while a rollout is failing or incomplete; `revisionHistoryLimit` is not a guarantee of an exact ReplicaSet count at every instant.
- Deployment revision rollback **does not replace** backing up manifests, image digests, ConfigMaps/Secrets, and data.

## 6. Reading `spec`, `status`, and `conditions` During a Rollout

Inspection commands:

~~~bash
kubectl -n rollout-lab get deployment web -o yaml
kubectl -n rollout-lab describe deployment web
kubectl -n rollout-lab get rs -l app=web
kubectl -n rollout-lab get pods -l app=web -o wide
~~~

**Hypothetical** status example for a Deployment desiring three replicas:

~~~yaml
metadata:
  generation: 4
spec:
  replicas: 3
status:
  observedGeneration: 4
  replicas: 4
  updatedReplicas: 2
  readyReplicas: 3
  availableReplicas: 3
  unavailableReplicas: 1
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
    - type: Progressing
      status: "True"
      reason: ReplicaSetUpdated
~~~

`status.replicas: 4` can appear during RollingUpdate because `maxSurge` permits creating extra Pods. `updatedReplicas: 2` indicates only two Pods use the new Pod template; `availableReplicas: 3` can include old Pods still serving. This rollout is **not** finished yet, even though `Available=True`.

| Field / Condition | How to read during rollout |
|---|---|
| `spec.replicas` | Desired Pods once converged, not necessarily the count at every transition moment. |
| `status.replicas` | Total replicas tracked by controller; can exceed `spec.replicas` due to surge. |
| `status.updatedReplicas` | Pods on the new template; not necessarily Ready/Available yet. |
| `status.readyReplicas` | Pods currently reporting Ready. |
| `status.availableReplicas` | Pods meeting Available criteria, including `minReadySeconds`. |
| `status.unavailableReplicas` | Signal of replicas lacking availability in controller's observed state. |
| `metadata.generation` | Spec change generation managed by API server. |
| `status.observedGeneration` | Spec generation processed by controller so far; may lag `generation`. |
| `conditions[Available]` | Whether minimum availability threshold is met; does not prove all Pods are updated. |
| `conditions[Progressing]` | Whether rollout is advancing, complete, or timed out per `status`, `reason`, `message`. |
| `conditions[ReplicaFailure]` | Indicates controller-detected replica creation/deletion errors (e.g., quotas), when present. |

Key point: `status.observedGeneration == metadata.generation` only proves the controller saw the new spec generation; **it does not prove** all Pods are Ready. Inspect replica counts, conditions, and rollout status as well.

### Distinguishing Complete from Merely Progressing

A Deployment can report `Progressing=True` with different reasons:

- `NewReplicaSetCreated` or `FoundNewReplicaSet`: created or located the ReplicaSet for the new Pod template.
- `ReplicaSetUpdated`: ReplicaSet is being scaled during rollout.
- `NewReplicaSetAvailable`: the new revision satisfied the controller's availability criteria.

If a rollout stalls past its deadline, the condition becomes:

~~~yaml
conditions:
  - type: Progressing
    status: "False"
    reason: ProgressDeadlineExceeded
~~~

Kubernetes **does not auto-rollback** merely because this condition appears. Operators or deployment automation decide whether to fix, roll back, or halt deployment after analysis.

## 7. `kubectl rollout undo`: Safe Revision Rollback

Commands:

~~~bash
# Revert Deployment to the previous eligible revision's Pod template
kubectl -n rollout-lab rollout undo deployment/web

# Revert to a specific retained revision
kubectl -n rollout-lab rollout undo deployment/web --to-revision=2
~~~

**Do not run both commands back-to-back in the same scenario without clear intent.** They are alternative choices. Before running undo, inspect:

~~~bash
kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab rollout history deployment/web --revision=2
kubectl -n rollout-lab get deployment web -o yaml
~~~

### What Does Rollback Actually Do?

`rollout undo` changes the Deployment's `spec.template` back to an old revision's Pod template. The Deployment controller then orchestrates a new rollout. It **does not directly** restore node container filesystems, repair database contents, or revert unrelated objects.

Specifically:

- Rollback can **reuse an old ReplicaSet** sharing the same Pod template instead of always creating a new ReplicaSet.
- When redeployed, the old Pod template may receive a higher revision number. Never assume the revision number after undo equals the target revision number you chose.
- Changes outside the Pod template (such as `spec.replicas`, some strategy fields, HPA, standalone ConfigMaps/Secrets, Services, PVCs, and external data) do not revert to historical states.
- If an old image tag now points to different bytes or was deleted from the registry, rollback can still fail. Image digests and artifact retention policies improve reproducibility.
- If database schemas changed incompatibly, running old code again may be unsafe even if Pods become Ready.

After undo, always verify:

~~~bash
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab get pods -l app=web -o wide
kubectl -n rollout-lab get endpointslices -l kubernetes.io/service-name=web
~~~

A successful API rollback is not proof the service meets functionality or SLOs; still verify health checks, metrics, real requests, and business data.

## 8. Pause, Resume, Restart, and Revision Increments

### Pause to batch changes

~~~bash
kubectl -n rollout-lab rollout pause deployment/web

# Apply approved Pod template edits.
# Inspect Deployment before resuming.

kubectl -n rollout-lab rollout resume deployment/web
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
~~~

While a Deployment is paused, the controller holds off rolling out Pod template changes until `resume`. This helps batch multiple template edits without generating intermediate revisions. Remember to resume after reviewing configuration; avoid leaving Deployments paused unintentionally.

Never use pause to mask a broken rollout or replace controlled release halts in CI/CD.

### Restart without changing the image

~~~bash
kubectl -n rollout-lab rollout restart deployment/web
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
~~~

`rollout restart` updates an annotation in `spec.template.metadata.annotations` (typically a restart timestamp), triggering Pod replacement per Deployment strategy. Because this modifies the Pod template, it is recorded as a new revision. Do not use restart reflexively for image pull, storage, or RBAC errors.

### Operations That Can Overlap Rollouts

One pipeline waiting on revision A might have another pipeline overwrite the Pod template with revision B before A finishes. Default `rollout status` can silently shift to watching the newer revision; `--revision=A` helps detect when the target revision was superseded.

Good practices:

- Lock or serialize deployments targeting the same environment when multiple CI/CD runners exist.
- Use GitOps as the single source of truth for the Pod template; avoid out-of-band `set image`/`patch` calls.
- Record image tag/digest, commit, release ID, and actual revision for traceability.
- Grant least-privilege RBAC for Deployment updates rather than broad permissions to every actor.

## 9. Step-by-Step Hands-On: Observing Rollout, Revisions, and Rollback

**Environment:** a test Kubernetes cluster (kind/minikube or lab namespace), `kubectl` pointed to the right context, and permissions to create/delete namespaces and Deployments/Services. Never test broken images in production. Commands using JSON patches and single quotes follow Bash/zsh syntax; PowerShell/CMD quoting differs.

### Step 1 — Verify context and namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl create namespace rollout-lab
~~~

Create the namespace only if the context points to a lab environment. If you lack namespace creation permissions, use an assigned test namespace and update YAML/commands accordingly.

### Step 2 — Declare the initial Deployment revision

Save the following manifest as `web.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: rollout-lab
  labels:
    app: web
  annotations:
    kubernetes.io/change-cause: "Khoi tao Deployment web v1"
spec:
  replicas: 2
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 180
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
      annotations:
        training.example.com/release: "v1"
    spec:
      containers:
        - name: nginx
          image: nginx:stable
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
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: rollout-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Before applying:

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
kubectl apply -f web.yaml
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
~~~

`kubectl diff` may exit with code `1` when differences exist; that is not automatically an error. Acceptance of `apply` does not guarantee Pods are running. If rollout does not converge, use `describe` and Events.

### Step 3 — Confirm the first revision

~~~bash
kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab get deployment web -o wide
kubectl -n rollout-lab get replicasets -l app=web -o wide
kubectl -n rollout-lab get pods -l app=web -o wide
kubectl -n rollout-lab describe deployment web
~~~

On a new Deployment with no competing actors, history typically starts at **revision 1**. Record the ReplicaSet name, revision number, and Ready/Available Pods without inferring revision from the hash suffix.

### Step 4 — Create a second revision by updating the Pod template

First update the change description:

~~~bash
kubectl -n rollout-lab annotate deployment web \
  kubernetes.io/change-cause="Doi Pod template sang v2" --overwrite
~~~

Next patch the annotation **on the Pod template**, not top-level Deployment metadata:

~~~bash
kubectl -n rollout-lab patch deployment web --type=merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"training.example.com/release":"v2"}}}}}'

kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab get rs -l app=web -o wide
~~~

Even though only an annotation inside `spec.template` changed and the Nginx image stayed the same, Kubernetes still rolls out new Pods. In a clean lab without concurrent edits, the next revision is typically **2**.

If history confirms revision 2, inspect its Pod template:

~~~bash
kubectl -n rollout-lab rollout history deployment/web --revision=2
kubectl -n rollout-lab rollout status deployment/web --revision=2 --timeout=180s
~~~

Compare `training.example.com/release: v1` against `v2`, old/new ReplicaSet counts, and created Pods. If another actor intervened, the actual revision number may differ from the assumed number.

### Step 5 — Intentionally cause a failing rollout (lab only)

To see `rollout status` with a nonexistent image, set a dummy tag in the **lab**:

~~~bash
kubectl -n rollout-lab annotate deployment web \
  kubernetes.io/change-cause="Thu rollout loi do image tag gia" --overwrite

kubectl -n rollout-lab set image deployment/web \
  nginx=nginx:tag-khong-ton-tai-trong-lab

# Stop client waiting after 25 seconds if rollout has not finished
kubectl -n rollout-lab rollout status deployment/web --timeout=25s
~~~

This tag is strictly to induce an intentional error; different registries may return varying error messages. When the new image cannot be pulled, new Pods normally report `ErrImagePull` or `ImagePullBackOff`. Because `maxUnavailable: 0` and old Pods are healthy, the Deployment keeps old Pods serving while the new revision stalls.

~~~bash
kubectl -n rollout-lab get deployment web -o yaml
kubectl -n rollout-lab get rs -l app=web -o wide
kubectl -n rollout-lab get pods -l app=web -o wide
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
kubectl -n rollout-lab rollout history deployment/web
~~~

Pick the failing new Pod and inspect:

~~~bash
kubectl -n rollout-lab describe pod TEN_POD_MOI
~~~

Replace `TEN_POD_MOI` with an actual Pod name from `kubectl get pods`. When an image fails to pull, **container logs may not exist yet**; Events and Waiting state are better starting points.

**Timing note:** `--timeout=25s` is only the `kubectl` client wait timeout; in the manifest, `progressDeadlineSeconds=180`. If no progress occurs by the controller's deadline, `ProgressDeadlineExceeded` may appear. You do not need to wait the full 180 seconds to learn rollback, and never claim the Deployment exceeded its deadline solely from a 25-second CLI timeout.

### Step 6 — Roll back to a verified good revision

First inspect retained revisions:

~~~bash
kubectl -n rollout-lab rollout history deployment/web
kubectl -n rollout-lab rollout history deployment/web --revision=2
~~~

If revision 2 is the healthy Pod template you verified in Step 4, run:

~~~bash
kubectl -n rollout-lab rollout undo deployment/web --to-revision=2
kubectl -n rollout-lab rollout status deployment/web --timeout=180s
kubectl -n rollout-lab get deployment,replicasets,pods -o wide
kubectl -n rollout-lab rollout history deployment/web
~~~

The undo triggers a rollout back to the **old Pod template**. The v2 ReplicaSet may be reused while its revision number updates to a higher number upon redeployment. Never assume "after rollback, the current revision number must be 2."

To confirm the application recovered, also check:

~~~bash
kubectl -n rollout-lab get endpointslices -l kubernetes.io/service-name=web
kubectl -n rollout-lab get pods -l app=web -o wide
kubectl -n rollout-lab describe deployment web
~~~

Never run an automated rollback on workloads with incompatible database/schema changes without checking your data recovery plan.

### Step 7 — Cleanup

Verify context and resources again:

~~~bash
kubectl config current-context
kubectl -n rollout-lab get deployments,replicasets,pods,services
~~~

Only if you created `rollout-lab` yourself and no one else's workloads or data exist inside:

~~~bash
kubectl delete namespace rollout-lab
~~~

Deleting a namespace deletes all namespaced resources inside it. Never force-remove finalizers without understanding resource cleanup and impact on storage/controllers.

## 10. Layered Rollout Troubleshooting

`rollout status` tells you what it is waiting on, yet fixing the root cause requires tracing from Deployment down to ReplicaSet, Pod, and node:

~~~text
Deployment: spec / status / conditions / Events
    ↓
ReplicaSet: which revision, desired / current replicas
    ↓
Pod: Pending, image pull, readiness, container state
    ↓
Node / runtime / CNI / PVC / registry / dependencies
~~~

| Symptom | Possible causes | How to verify |
|---|---|---|
| `rollout status` waits on `updatedReplicas` | New ReplicaSet hasn't created enough Pods; scheduler or admission/quota blocked | `describe deployment`, `get rs`, Pod Events. |
| New Pod `Pending`, `FailedScheduling` | Insufficient node resources, incompatible taint/affinity/topology, or unbound PVC | `describe pod`, Node allocatable, Pod requests, and PVCs. |
| New Pod `ImagePullBackOff` | Bad image/tag, unreachable registry, auth or TLS failure | `describe pod`, Events, `imagePullSecrets`, and registry connectivity. |
| New Pod `CrashLoopBackOff` | App exits/restarts repeatedly, bad config/env/command/limits | `kubectl logs POD --previous` (when available), container status, and Events. |
| Pod Running yet not Ready | Readiness probe fails, unready dependency, readiness gate | `describe pod`, container logs, and probe path/port. |
| `readyReplicas` sufficient yet `availableReplicas` short | `minReadySeconds` not elapsed or readiness flapping | Monitor conditions and how long Pods stay Ready. |
| `ProgressDeadlineExceeded` | Deployment lacked progress within deadline | Conditions/Events, ReplicaSet, Pods; decide whether to fix root cause or roll back. |
| Rollout stalled even while old Pods are healthy | New Pod unready; `maxUnavailable: 0` retains old Pods, no surge headroom | Check `maxSurge`, capacity/quota, scheduler, and readiness. |
| `rollout history` missing old revisions | Old ReplicaSets pruned per retention or never existed | `revisionHistoryLimit`, ReplicaSet ownerRefs, Git/CI artifact history. |
| Right revision chosen yet `undo` still fails | Revision gone, RBAC/admission issue, or old image/dependency changed | History command, RBAC, Events, registry, and environment config. |
| Replicas keep changing unexpectedly | HPA, GitOps, users, and controllers contending on Deployment | Field managers, HPA target, pipelines, and source manifests. |
| Service still fails after rollout finishes | Service selector/port, EndpointSlice, DNS, Ingress, network policy, or business logic | `get svc`, EndpointSlices, request logs, metrics, end-to-end health checks. |

### Separating Rollback Decisions from Health Diagnosis

Common response mistakes:

- **Pod not Ready:** fix readiness/config/dependencies; rollback may not even be needed.
- **Newly changed image is buggy:** rolling back the Pod template makes sense if the old revision is compatible and its image remains pullable.
- **Crash from insufficient memory limit:** rollback may provide temporary relief, yet you still must fix requests/limits or the leak.
- **HPA scaling under load:** scaling is not a new revision; never run rollback hoping to reduce replica counts.
- **Incompatible PVC/data schema:** rolling back an image **does not** restore data state.

Before acting, note *current revision → target revision*, diffs between both templates, data impacts, and how recovery will be verified.

## 11. Monitoring Rollouts in Real Delivery Pipelines

A safe deployment pipeline typically follows these steps:

1. **Prepare artifacts:** explicit image tag/digest, reviewed manifests, schema and policy checks.
2. **Verify target:** `kubectl config current-context`, namespace, RBAC permissions, and GitOps source.
3. **Preview diffs:** `kubectl apply --dry-run=server -f` and `kubectl diff -f` as appropriate; confirm image/probe/resource edits are safe.
4. **Deploy:** apply manifests or let GitOps controller sync; record release ID/changelog in source system.
5. **Pin revision:** inspect `rollout history` or ReplicaSet revision; never guess from CI/CD build numbers.
6. **Wait for rollout:** `kubectl rollout status --revision=N --timeout=...` to guard against superseding rollouts.
7. **Evaluate runtime health:** Deployment conditions, Available replicas, Pod/Service endpoints, latency/error rate metrics, and smoke tests.
8. **Decide next step:** finalize release, halt further rollouts, fix forward, or conditionally roll back.

**Key distinction:** Kubernetes rollout completion is **one technical gate**, not the entire product acceptance criterion. Even after Pods are Ready, the app can still suffer business logic bugs or database compatibility errors.

### Telemetry Signals to Retain

| Data | Purpose |
|---|---|
| Context, namespace, Deployment name | Confirm exact target; prevent cross-environment mistakes. |
| Image digest, Git commit, release ID | Reproducibility and artifact traceability. |
| Saved revision and Pod template | Know which revision maps to which config. |
| Apply and rollout start/end timestamps | Measure rollout latency and correlate incidents. |
| `updatedReplicas`, `readyReplicas`, `availableReplicas` | Separate creating new Pods from truly ready capacity. |
| Deployment conditions and Events | Diagnose stalls, progress deadlines, replica creation errors. |
| Error rate, request latency, logs, traces | Assess application health beyond Kubernetes status. |

## 12. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "`kubectl apply` printed `configured`, so rollout succeeded." | API accepted the edit; check `rollout status` and app tests. |
| "Scaling replicas from 2 to 3 creates a new revision." | Deployment revisions track **Pod template** changes, not replica count alone. |
| "`generation` and `revision` are the same." | Generation tracks spec edits; revision tracks template history. |
| "`Available=True` proves all Pods run the new image." | Old Pods can hold availability while rollout is incomplete. |
| "`rollout history` stores all manifests and data." | It relies on retained Pod templates/ReplicaSets. |
| "`rollout undo` restores Service, ConfigMap, Secret, and database." | Undo primarily reverts Deployment `spec.template`. |
| "Rollback always creates a brand-new ReplicaSet." | Controller may **reuse an old ReplicaSet** and update its revision. |
| "`--timeout=30s` means `ProgressDeadlineExceeded` triggers after 30s." | `kubectl`'s client timeout differs from the controller's progress deadline. |
| "When `progressDeadlineSeconds` expires, Kubernetes auto-rolls back." | Controller sets a condition; it does not auto-rollback. |
| "`revisionHistoryLimit=5` means there are always 5 revisions." | It caps eligible old ReplicaSets during cleanup; actual count varies during lifecycle. |
| "Ready alone means the app meets its SLO." | Metrics, end-to-end health checks, and business verification are required. |

## 13. Self-Check Questions

1. When changing `spec.replicas` from 2 to 4, what changes on the Deployment and why doesn't that necessarily create a new Pod template revision?
2. How does `rollout status` reporting "successfully rolled out" differ from `kubectl apply` returning `configured`?
3. How can `updatedReplicas: 2`, `availableReplicas: 3` occur on a Deployment desiring three replicas?
4. Where does the `CHANGE-CAUSE` column in `rollout history` come from? Why might setting the annotation after creating a revision fail to populate older entries?
5. How can a low `revisionHistoryLimit` impact `rollout undo --to-revision`?
6. With `maxSurge: 1` and `maxUnavailable: 0`, when new Pods fail to pull their image, why can old Pods continue serving?
7. What is the difference between `kubectl rollout status --timeout=25s` and `progressDeadlineSeconds: 180`?
8. When another CI/CD run modifies the Deployment while you wait on a rollout, what benefit does `--revision=N` provide?
9. When rolling back to an old Pod template, which objects and data are **not** automatically reverted?
10. A Deployment shows `Available=True` yet `updatedReplicas` is below desired. Can you declare the release complete? What else must you check?
11. If a rollout is paused, why should progress tracking and deadlines be interpreted differently from an active rollout?
12. A new Pod is Running yet NotReady while old Pods remain Available. In what order will you inspect Deployment, ReplicaSet, Pod, and Service to find the cause?

**Takeaway:** `rollout status` reports **progress**, `rollout history` lists **retained Pod template revisions**, and `rollout undo` changes **desired state** to redeploy an earlier template. Always cross-check replica counts, generation, conditions, and Deployment/ReplicaSet/Pod Events—and verify RBAC, Service endpoints, and application health—before declaring a deployment or rollback successful. This is how to run Deployments traceably, control risk, and recover cleanly from incidents.
