# Pausing, Resuming, and Rolling Back Rollouts

## Learning Objectives

In the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, learners master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; while practicing deploying, updating, monitoring, and troubleshooting cluster workloads based on **desired state** and **safe operational** principles.

In the **ReplicaSets and Deployments** chapter, this lesson focuses on three operations for controlling Deployment updates:

- **Pausing a rollout** with `kubectl rollout pause` to batch multiple Pod template edits without immediately starting a new rollout.
- **Resuming a rollout** with `kubectl rollout resume` so the Deployment controller processes the latest Pod template after a pause.
- **Rolling back a rollout** with `kubectl rollout undo` to restore a prior revision's Pod template when an update fails or misses its target.

After this lesson, you will be able to explain the Deployment–ReplicaSet–Pod relationship, distinguish `pause` from scaling or suspending other workload kinds, read revision history and conditions, practice a successful rollout followed by rolling back a broken update, and recognize production rollback limitations.

> **Scope:** Commands that mutate workloads should only be run on an authorized **lab** cluster/namespace. Never copy `pause`/`undo` commands to production without a change plan, data assessment, and user monitoring. Exercises use `kubectl` with Bash-style shell syntax.

## 1. Reviewing the Deployment, ReplicaSet, and Pod Model

A Deployment declares the **desired state** of a stateless application via a Pod template, replica count, and update strategy. The Deployment controller manages **ReplicaSets**; each ReplicaSet maintains the Pods matching a specific Pod template.

```mermaid
flowchart TD
    D["Deployment: replicas, selector, Pod template"]
    D --> OLD["ReplicaSet A: old template"]
    D --> NEW["ReplicaSet B: new template"]
    OLD --> OP1["Old version Pod"]
    OLD --> OP2["Old version Pod"]
    NEW --> NP1["New version Pod"]
    NEW --> NP2["New version Pod"]
    S["Service selector"] -. "selects Pods with matching labels" .-> OP1
    S -. "selects Pods with matching labels" .-> NP1
```

When a field in `spec.template` of a Deployment changes, the controller typically creates a new ReplicaSet (or reuses an existing ReplicaSet matching an old template during rollback) and adjusts replica counts across ReplicaSets. **Changing `spec.replicas` alone is not a Pod template change**, so normal scaling does not create a new rollout revision.

Each object has distinct responsibilities:

| Component | Responsible for | Key rollout takeaway |
| --- | --- | --- |
| Deployment | Update strategy, desired template, total replicas, history, and progress conditions | Primary control point for pause/resume/undo |
| ReplicaSet | Maintaining Pod counts matching its template and selector | Revision history is represented through retained ReplicaSets |
| Pod | Running containers on specific nodes | Old and new Pods can coexist during RollingUpdate |
| Service | Selecting backends by label and endpoint readiness | Service does not distinguish revisions unless selectors or traffic rules specify it |
| Scheduler/kubelet | Scheduling Pods and running containers per spec | Rollouts can stall due to capacity, image, volume, or readiness even when Deployment spec is valid |

**Do not directly edit a Deployment-managed ReplicaSet** to force a rollback. The Deployment controller may overwrite that edit on its next reconciliation loop. Operate through the Deployment or the GitOps/Helm system managing it.

### 1.1. What Is a Revision?

A Deployment **revision** corresponds to a **Pod template** version processed by the Deployment controller. History is usually viewed via:

```bash
kubectl rollout history deployment/rollout-demo -n rollout-lab
kubectl rollout history deployment/rollout-demo \
  -n rollout-lab --revision=2
```

The second command illustrates inspecting **revision 2 if it actually exists**; never assume fixed revision numbers across every cluster.

Key points:

- A revision is **not** a Git commit, nor is it a history of every Deployment field.
- Rollback focuses on restoring the **Pod template**—it does not automatically revert replica count, Deployment-level annotations, or external Services, ConfigMaps, Secrets, or PVCs.
- Revision numbers increment as Pod templates change; during undo, the controller may trigger a new update cycle back to an old template, so do not infer current revision solely from image tags.
- If old ReplicaSets were pruned per `revisionHistoryLimit` or history was never retained, you may **no longer have a revision** to roll back to with `rollout undo`.

## 2. How Does a Normal Rollout Proceed?

Under `RollingUpdate`, the Deployment controller replaces old Pods with new Pods incrementally. Key parameters:

| Field | Role | Notes |
| --- | --- | --- |
| `spec.replicas` | Desired replica count | HPA or another controller may adjust via the scale subresource |
| `strategy.type: RollingUpdate` | Gradual transition between old and new ReplicaSets | Standard default mechanism for Deployments |
| `maxSurge` | Max Pods allowed **above** desired replicas during rollout | Requires capacity and quota to start new Pods |
| `maxUnavailable` | Max Pods allowed unavailable during rollout | 0 lowers capacity-drop risk yet does not prove zero downtime |
| `minReadySeconds` | How long a Pod must stay Ready before counting as available | Transient readiness is not enough |
| `progressDeadlineSeconds` | Limit on lack of rollout progress before marking progress failed | Does **not** auto-trigger rollback |
| `revisionHistoryLimit` | Number of old ReplicaSets kept as history (per controller rules) | Setting too low can prevent rollback |

For example, a Deployment with `replicas=3`, `maxSurge=1`, and `maxUnavailable=0` aims to preserve at least three available replicas while temporarily adding up to one new Pod before scaling down an old Pod. Yet if images fail, readiness fails, quotas block a fourth Pod, or Service/networking breaks, the rollout will not progress as hoped.

### 2.1. Statuses to Inspect Together

```bash
kubectl get deployments -n rollout-lab
kubectl get deployment rollout-demo -n rollout-lab -o wide
kubectl describe deployment rollout-demo -n rollout-lab
kubectl get replicasets -n rollout-lab -l app=rollout-demo -o wide
kubectl get pods -n rollout-lab -l app=rollout-demo -o wide
```

In Deployment status, distinguish:

- `.spec.replicas`: desired replicas.
- `.status.replicas`: total replicas observed by the controller.
- `.status.updatedReplicas`: replicas running the current Pod template.
- `.status.readyReplicas`: replicas in Ready state.
- `.status.availableReplicas`: replicas meeting availability criteria.
- `.status.conditions`: conditions like `Available` and `Progressing` with `reason`/`message`.
- `.metadata.generation` and `.status.observedGeneration`: indicate whether the controller has observed the latest spec.

**`Available=True` does not always mean the new version finished rolling out.** Old Pods may still serve while new Pods are stuck in `ImagePullBackOff`. To wait for **revision rollout completion**, prefer `kubectl rollout status` rather than just checking `Available`.

## 3. Pausing a Rollout with kubectl rollout pause

### 3.1. Syntax

```bash
kubectl rollout pause deployment/rollout-demo -n rollout-lab
```

This marks the Deployment as paused (via `spec.paused`) so the Deployment controller **does not initiate a new rollout revision** for Pod template edits batched during the pause window.

For example, suppose you need to simultaneously change:

1. The image from version A to B.
2. CPU/memory requests and limits.
3. Probe settings or Pod template annotations.

If edited piecemeal without pausing, each Pod template change can cause the controller to start processing a separate revision, wasting resources and producing unwanted intermediate states. **Pause, apply multiple edits, then resume** to consolidate changes into one target Pod template.

### 3.2. Pause Does Not Freeze the Entire Deployment

| Question | Answer |
| --- | --- |
| Are existing Pods stopped upon `pause`? | **No**; pausing does not stop running Pods—they continue operating normally |
| Can you edit `spec.template` while paused? | **Yes**; edits are saved to the Deployment spec, without triggering a new rollout while paused |
| Can you scale replica count while paused? | **Yes**; pause does not lock scaling. HPA can also keep updating scale depending on config |
| Does pause block the scheduler, kubelet, or Service? | **No**; those components continue managing existing Pods |
| Does pause protect the app from infra failures? | **No**; containers/nodes can fail and Pods may be replaced by controllers per active constraints |
| Does pause cancel an already-running rollout? | **Not a cancel/rollback button**; never rely on pause to undo a bad release |
| Can you run `rollout undo` while a Deployment is paused? | **No**; resume first so the controller can process the rollback |

Pause is **not** a traffic freeze, not a `PodDisruptionBudget`, not `HPA scale-to-zero`, and not a lock blocking every controller from touching Pods.

### 3.3. Checking Pause Status

```bash
kubectl get deployment rollout-demo -n rollout-lab \
  -o jsonpath='{.spec.paused}{"\n"}'

kubectl get deployment rollout-demo -n rollout-lab -o yaml
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

If `.spec.paused` is `true`, you need an intentional `resume` step to roll out accumulated template edits. **Do not treat a `rollout status` timeout as proof the new template reached Pods while the Deployment is paused**: check revisions, ReplicaSets, Pods, and actual container images.

## 4. Resuming a Rollout with kubectl rollout resume

After finishing Pod template updates and reviewing the manifest, run:

```bash
kubectl rollout resume deployment/rollout-demo -n rollout-lab

kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s
```

`resume` clears the paused flag and lets the Deployment controller process the template **currently stored in the API**. It does not pick an arbitrary earlier revision, nor does it guarantee the new image pulls or passes readiness probes.

### 4.1. When Should You Not Resume Immediately?

If during the pause you entered a wrong image, deleted an important environment variable, or set excessive resource requests, **resuming will roll out that exact broken template**. Therefore:

1. Compare the Pod template against your reviewed target change.
2. Fix mistakes **while still paused** if you spot any.
3. Confirm capacity, quotas, image registry access, probes, and rollout strategy.
4. Only then resume and monitor each ReplicaSet and Pod.

If paused in production, also verify **who else modified the Deployment in the meantime**, especially when GitOps/Helm or CI/CD may concurrently reconcile desired state.

## 5. Rolling Back a Rollout with kubectl rollout undo

When an update fails acceptance criteria, you can revert to a **previous revision's Pod template**, provided it remains in history:

```bash
# View retained revisions
kubectl rollout history deployment/rollout-demo -n rollout-lab

# Revert to the previous revision in rollout history
kubectl rollout undo deployment/rollout-demo -n rollout-lab

# Watch status after rolling back
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s
```

To target a specific revision, verify first that it actually exists:

```bash
kubectl rollout history deployment/rollout-demo -n rollout-lab
kubectl rollout history deployment/rollout-demo -n rollout-lab --revision=1

# Only when revision 1 is desired and still retained
kubectl rollout undo deployment/rollout-demo \
  -n rollout-lab --to-revision=1
```

`rollout undo` does not "turn back cluster time." It sets a new desired state on the Deployment based on historical **Pod template** data, and the controller takes time to reconcile enough Pods for that template. API acceptance of undo **does not mean** rollback finished or the application is healthy again.

### 5.1. What Gets Rolled Back vs. What Does Not?

| Change | Handled by `kubectl rollout undo`? | Additional actions needed |
| --- | --- | --- |
| `spec.template.spec.containers[].image` | Yes, if old template remains in history | Watch new/old Pods, actual images, readiness |
| `spec.template` resources, env, probes, annotations | Yes, per restored template | Check external dependencies and Pod rollout |
| `spec.replicas` | **Not part of Pod template history** | Use scale/HPA/manifest to adjust separately |
| `strategy.rollingUpdate`, `minReadySeconds` | Not reverted solely by template rollback | Review active Deployment spec |
| Service selector, Ingress, Gateway, NetworkPolicy | No | Revert each networking resource manifest if it caused the issue |
| ConfigMap/Secret referenced by name | Does not automatically revert old **contents** | Maintain separate config versioning/rollback plans |
| Database schema, data, or migrations | No | Design backward-compatible migrations and independent data recovery |
| Resources deleted outside the Deployment | No | Restore from appropriate source of truth/backups |

**Data warning:** a new app version may have written data in a new schema before rollback. Bringing back the old image does not repair schemas or undo written records. For stateful systems or migrations, use **expand–migrate–contract**, backward compatibility, and separate data recovery procedures.

### 5.2. When Does Undo Fail or Fall Short?

- The Deployment is `paused`: you must **resume** first; if a draft broken Pod template is staged, fix it before reopening rollout.
- `revisionHistoryLimit` is too low or old ReplicaSets were removed: target revision may already be pruned.
- Revision history exists yet the old image tag was deleted from the registry: new Pods still hit `ImagePullBackOff`.
- The fault lies in a database, Secret, ConfigMap, CNI, CSI, Node, or Service: reverting Pod template does not fix the root cause.
- GitOps/Helm has a different desired state: after `kubectl rollout undo`, the reconciler may reapply the "broken" version unless the source of truth is fixed.
- Incompatible app changes: rolling back the image can break data parsing or communication with newer services.

In production, after restoring service, **resync your desired-state source** (Git/Helm/CI/CD), log the incident, and verify the rollback will not be overwritten automatically.

## 6. Comparing Pause, Resume, Undo, and Restart

| Command | Purpose | Creates new revision? | What not to confuse it with |
| --- | --- | --- | --- |
| `kubectl rollout pause deployment/NAME` | Defer rolling out new template edits | No, from pause itself | Does not block scaling, scheduler, or Pod failures |
| `kubectl rollout resume deployment/NAME` | Allow controller to process edits made while paused | Can create new revision if Pod template changed | Does not guarantee rollout progress or health |
| `kubectl rollout undo deployment/NAME` | Restore an old revision's template | Controller performs update to chosen template | Does not revert data or resources outside template |
| `kubectl rollout restart deployment/NAME` | Trigger fresh Pods by editing Pod template annotation | Usually creates a new rollout revision | Does not switch image back to an older revision |
| `kubectl rollout status deployment/NAME` | Watch rollout completion or failure | No, read-only observation | Success is not an end-to-end test |
| `kubectl scale deployment/NAME` | Change desired replica count | No, from scaling alone | Does not switch between old and new images |

Commands in this lesson target **Deployments**. Other workload kinds like StatefulSet and DaemonSet have their own rollout strategies and subcommand support; do not assume every Deployment behavior applies identically to them.

## 7. Exercise A: Pause to Batch Changes, Then Resume

### 7.1. Preparation

You need a lab cluster with CNI, sufficient node capacity, permissions to create namespaces/Deployments, reachable image registry, and `kubeconfig` pointing to the right cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create deployments.apps -n default
```

Create a dedicated namespace:

```bash
kubectl create namespace rollout-lab
```

If this namespace **already exists with someone else's data**, do not proceed with that name; use a separate authorized lab namespace, updating commands and manifests consistently.

### 7.2. Write a sample Deployment

Create `rollout-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollout-demo
  namespace: rollout-lab
  labels:
    app: rollout-demo
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 180
  minReadySeconds: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: rollout-demo
  template:
    metadata:
      labels:
        app: rollout-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
              name: http
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "200m"
              memory: "128Mi"
```

Image tags used in this lab are illustrative; in real deployments, pick maintained, vulnerability-scanned images and consider digest pinning to avoid tag drift. This manifest omits a Service to focus on Pod template updates; real traffic verification requires adding a Service and smoke tests.

Apply:

```bash
kubectl apply -f rollout-demo.yaml
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s
kubectl get deployment,replicaset,pods -n rollout-lab -o wide
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

Once the initial rollout completes, the Deployment has three Ready/available replicas matching the manifest criteria. If not, check Events and readiness before intentionally creating a broken revision.

### 7.3. Pause and edit multiple Pod template fields

```bash
kubectl rollout pause deployment/rollout-demo -n rollout-lab

# Update image of container web
kubectl set image deployment/rollout-demo \
  web=nginx:1.28-alpine -n rollout-lab

# Update requests/limits of the same container
kubectl set resources deployment/rollout-demo \
  -n rollout-lab -c web \
  --requests=cpu=100m,memory=64Mi \
  --limits=cpu=300m,memory=128Mi
```

These `set image`/`set resources` commands edit `spec.template` **on the Deployment**, yet while paused, the controller does not roll out a new revision for them.

Inspect:

```bash
kubectl get deployment rollout-demo -n rollout-lab \
  -o jsonpath='{.spec.paused}{"\n"}'

kubectl get deployment rollout-demo -n rollout-lab \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'

kubectl get replicasets -n rollout-lab -l app=rollout-demo -o wide
kubectl get pods -n rollout-lab -l app=rollout-demo \
  -o custom-columns='NAME:.metadata.name,IMAGE:.spec.containers[0].image'
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

Expected when pause is active and no other actor modifies the Deployment:

- `spec.paused=true`.
- Deployment spec shows the new image `nginx:1.28-alpine` and new resources.
- Existing Pods still run the old template `nginx:1.27-alpine`, and no new ReplicaSet has started rolling out from those two edits.

**Inspecting only while paused** is not enough to know how edits behave when resumed. Verify immediately after unpausing.

### 7.4. Resume and watch the new revision

Open **Terminal A**:

```bash
kubectl get pods -n rollout-lab -l app=rollout-demo --watch -o wide
```

In **Terminal B**:

```bash
kubectl rollout resume deployment/rollout-demo -n rollout-lab
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s

kubectl get deployment,replicaset,pods -n rollout-lab -o wide
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

Verify new Pods run `nginx:1.28-alpine` with updated resources while old Pods scale down per update strategy. When CI/CD runs concurrent deployments, watching a specific revision with `--revision=N` avoids misreading status if someone triggers another revision mid-run.

Stop the watch with **Ctrl+C** when finished. Never rely on hardcoded revision numbers: read actual output since the environment may have prior runs.

## 8. Exercise B: Inducing a Failed Update and Rolling Back

Begin only after Exercise A's Deployment completed its `nginx:1.28-alpine` revision. Now intentionally switch to a nonexistent tag to watch the Deployment fail to reach readiness:

```bash
kubectl set image deployment/rollout-demo \
  web=nginx:lesson-no-such-tag-999 -n rollout-lab

kubectl get pods -n rollout-lab -l app=rollout-demo -w
```

Watch briefly, then press **Ctrl+C**. Because the image does not exist in the registry, new Pods hit `ErrImagePull` or `ImagePullBackOff`. Old Pods stay available per `maxUnavailable=0`, so any Service still has backends while the new version **fails to finish deploying**.

In another terminal, inspect:

```bash
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=45s

kubectl describe deployment rollout-demo -n rollout-lab
kubectl get pods -n rollout-lab -l app=rollout-demo -o wide
kubectl get events -n rollout-lab \
  --sort-by=.metadata.creationTimestamp
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

`rollout status` returns a **nonzero exit code** on timeout because the new revision never became available. If you wait beyond `progressDeadlineSeconds` and the controller finds no progress, the Deployment reports `Progressing=False`, `reason=ProgressDeadlineExceeded`. **Kubernetes does not auto-rollback just because the deadline expires**; operators or deployment tooling must choose the response.

### 8.1. Roll back to the most recent good revision

```bash
kubectl rollout undo deployment/rollout-demo -n rollout-lab
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s

kubectl get deployment,replicaset,pods -n rollout-lab -o wide
kubectl rollout history deployment/rollout-demo -n rollout-lab
```

If the prior revision was the `nginx:1.28-alpine` template from Exercise A, the Deployment transitions back to that template. After the controller reconciles, verify Pods actually run the expected image and resources—never assume success merely from the `rolled back` message.

Lab-specific note: `rollout-demo.yaml` on disk still contains the original `nginx:1.27-alpine` image. If you immediately run `kubectl apply -f rollout-demo.yaml` after undo, you will trigger **another** rollout back to the file's image. This clearly illustrates why **your source of truth must stay synced** with desired state.

### 8.2. Target a specific revision intentionally

To revert to an older revision, inspect history first and verify the actual revision number:

```bash
kubectl rollout history deployment/rollout-demo -n rollout-lab
kubectl rollout history deployment/rollout-demo \
  -n rollout-lab --revision=1
```

Only if revision 1 still exists and is the intended target, run:

```bash
kubectl rollout undo deployment/rollout-demo \
  -n rollout-lab --to-revision=1
kubectl rollout status deployment/rollout-demo \
  -n rollout-lab --timeout=180s
```

Never run `--to-revision=1` out of habit: revision 1 might be incompatible, already pruned, or have its image deleted from the registry.

## 9. When a Deployment Stalls Between Pause, Resume, and Undo

### 9.1. Inspect conditions and ReplicaSets before acting

```bash
kubectl get deployment rollout-demo -n rollout-lab -o yaml
kubectl describe deployment rollout-demo -n rollout-lab
kubectl get replicasets -n rollout-lab -l app=rollout-demo -o wide
kubectl get pods -n rollout-lab -l app=rollout-demo -o wide
kubectl get events -n rollout-lab \
  --sort-by=.metadata.creationTimestamp
```

Ask:

1. Is `spec.paused` set to `true`?
2. Has `status.observedGeneration` caught up to `metadata.generation`?
3. What are `updatedReplicas`, `readyReplicas`, and `availableReplicas`?
4. Which ReplicaSet holds the new template, and which still has serving Pods?
5. Are new Pods unready due to `ImagePullBackOff`, `CrashLoopBackOff`, readiness probes, scheduling, quotas, CNI, or volumes?
6. Is another person or tool continuously reapplying manifests or changing `spec.replicas`?

### 9.2. Common Failure Scenarios

| Symptom | Hypothesis | Remediation |
| --- | --- | --- |
| Ran `set image` yet no new ReplicaSet appeared | Deployment is paused | Check `spec.paused` and decide when to resume |
| Resumed yet Pods still aren't created | Quota/capacity/taint/affinity or invalid template | Read Events, Deployment conditions, and `describe pod` |
| `rollout status` timed out yet `Available=True` | Old Pods still available, new Pods unready | Compare updated vs. available replicas and inspect new revision status |
| `ProgressDeadlineExceeded` | No progress for longer than `progressDeadlineSeconds` | Fix root cause, consider fixing template or undo; do not wait for auto-rollback |
| `rollout undo` refuses while paused | Deployment not resumed yet | Review pending edits, fix if needed, then resume before rollback |
| `rollout undo` reports revision not found | Old ReplicaSet pruned, missing history, or wrong revision number | Inspect `rollout history`, `revisionHistoryLimit`, and Git/Helm history |
| Rolled back yet app still fails | Fault is in ConfigMap/Secret/DB/Service/network or old image is incompatible | Restore dependent components using dedicated plans |
| Broken image returns after undo | CI/CD, Helm, or GitOps reconciled broken spec | Fix source of truth and coordinate with pipeline owners |
| Rollout stalls due to lack of room | `maxSurge` needs capacity or `maxUnavailable` is too strict | Review Pod requests, quotas, node capacity, and downtime trade-offs |
| HPA changes replica count while paused | Pause does not lock scaling | Check HPA and autoscaling policy rather than assuming pause is broken |

### 9.3. Separating Rollout Causes from Workload Causes

The Deployment controller adjusts ReplicaSets; it does not pull images or execute readiness probes itself. Once the new ReplicaSet creates Pods:

- Pods unscheduled: check `FailedScheduling`, resources, taints/tolerations, node selectors, and storage topology.
- Pods waiting on images: check container Events, image/tag/digest, registry credentials, node networking, and rate limits.
- Pods in `CrashLoopBackOff`: check `kubectl logs`, exit codes, command/args, liveness/startup probes, and configuration.
- Pods `Running` yet unready: check readiness probes, dependencies, ports, policies, and application logs.

Only by identifying the exact failing layer can you choose cleanly between fixing the spec, adding capacity, or rolling back.

## 10. Production Operations: Controlled Rollback

A reliable operational workflow is more than "see an error and hit undo":

1. **Define rollout halt signals:** HTTP errors, latency, SLOs, readiness, crash counts, unavailable Pods, infrastructure alerts, and business feedback.
2. **Identify the deployed revision and target recovery revision:** record image digests, chart/Git commits, config variables, and executed migrations.
3. **Check Deployment state and dependencies:** Services, EndpointSlices, ConfigMaps/Secrets, networking, storage, DBs, and HPA.
4. **Assess data safety:** were incompatible migrations or writes applied, and can the old version safely handle current data? If not, choose roll-forward or dedicated recovery.
5. **Execute rollback from a single clear control source:** via GitOps/Helm or `kubectl rollout undo` per runbook; avoid multiple operators editing the spec concurrently.
6. **Wait for controller convergence:** run `kubectl rollout status` with a bounded timeout, monitoring Pod revisions and real conditions.
7. **Run end-to-end verification:** test Service/Ingress/Gateway paths, databases, message processing, and SLO dashboards; rollout completion does not guarantee app correctness.
8. **Update the source of truth:** after emergency `kubectl` actions, sync Git/Helm manifests so the broken state is not redeployed.
9. **Record the incident and prevent recurrence:** root cause, detection signals, canary/progressive delivery plans, and retention policies.

For critical systems, consider canary/blue-green or dedicated progressive delivery controllers; Deployment `pause/resume/undo` are foundational primitives—they **do not provide percentage-based traffic analysis or SLO-driven auto-rollback out of the box**.

### 10.1. Why Retaining Revision History Is Not a Backup

`revisionHistoryLimit` keeps ReplicaSets per Deployment controller rules for convenient Pod template rollback. It **does not back up**:

- Prior contents of Secrets or ConfigMaps.
- Database schemas/data, PVCs/PVs, or application volumes.
- Gateways, Ingresses, Services, NetworkPolicies, or other cluster resources.
- Every revision indefinitely, especially once history is pruned.

Production requires Git/Helm history, container registries with digest retention, data backups, and recovery drills independent of `kubectl rollout undo`.

### 10.2. Declarative Desired-State Systems

In GitOps setups, manually editing `spec.template` or running `undo` directly on the cluster can be overwritten by the reconciler. A structured workflow:

- **Normal:** edit manifests in Git, review, deploy via pipeline, monitor rollout.
- **Emergency:** execute runbook-approved actions, log timestamps/revisions, restrict concurrent writers, verify service recovery.
- **Post-emergency:** update commits/charts/source of truth to match the stable state and review why pre-deployment tests missed the defect.

When HPA is present, separate HPA-managed replica changes from rollout-managed template changes; if other controllers mutate images or annotations, clarify field ownership and sync policies.

## 11. Lab Cleanup

Run the commands below only when `rollout-lab` **was created solely by you** and contains no resources that must be kept:

```bash
kubectl delete -f rollout-demo.yaml
kubectl delete namespace rollout-lab
```

`kubectl delete -f` deletes the resources named in the manifest—it does **not** revert to an old image version. Deleting the namespace deletes all namespaced resources inside. If the namespace is shared, delete only the lab Deployment and omit deleting the namespace.

## 12. Checklist Before Pause / Resume / Undo

- [ ] Confirmed correct kubeconfig context, namespace, and target Deployment not belonging to someone else's workload.
- [ ] Understood current Pod template, serving revision, and source of truth (Git/Helm/CI/CD).
- [ ] Clarified goal: **batch edits** (pause), **deploy batched edits** (resume), or **revert to prior Pod template** (undo).
- [ ] If paused, verified all pending template edits are valid before resuming.
- [ ] Reviewed requests/limits, `maxSurge`/`maxUnavailable`, node capacity, quotas, and readiness.
- [ ] Checked `rollout history`, `revisionHistoryLimit`, and image digest of the target recovery revision.
- [ ] If database migrations or ConfigMap/Secret/Service edits occurred, prepared separate recovery plans.
- [ ] Set timeouts and assigned responsibility for monitoring `rollout status`, Events, and app metrics.
- [ ] Prepared smoke tests and decision criteria for continuing, rolling back, or rolling forward.
- [ ] Once done, synced the source of truth so the next reconciliation does not reintroduce the bug.

## 13. Self-Check Questions

1. Why can a Deployment hold multiple ReplicaSets while having only one current desired `spec.template`?
2. When changing image and requests while a Deployment is paused, are old Pods replaced immediately? Why or why not?
3. Does pausing stop HPA from scaling, Services from routing, or kubelet from restarting containers?
4. What different kinds of information do `spec.paused` and `status.observedGeneration` convey?
5. If `Available=True` yet the new image hits `ImagePullBackOff`, is the rollout actually complete? Which commands verify this?
6. When `progressDeadlineSeconds` is exceeded, does Kubernetes automatically run `rollout undo`?
7. Why doesn't `kubectl rollout undo` restore old Secrets, Service selectors, or database schemas?
8. If a Deployment is paused and you want to revert to an old revision, what should you check before resuming?
9. How does `kubectl rollout restart` differ from `kubectl rollout undo`?
10. Why can a successful rollback in the Kubernetes API still get reverted back to the broken image by GitOps?

**Hints:** (1) Old ReplicaSets hold history/transitioning Pods while the Deployment declares one latest template; (2) no, pause prevents the controller from initiating a new template rollout; (3) no; (4) `spec.paused` expresses intent to defer rollouts, while `observedGeneration` indicates which generation the controller has observed; (5) no—inspect `rollout status`, updated/ready replicas, and Events; (6) no; (7) undo only restores the Pod template from a revision; (8) resuming immediately deploys pending draft edits, so inspect/fix them first; (9) restart creates fresh Pods by modifying the template, whereas undo reverts to a recorded historical template; (10) external declarative source differs from live state and must be synced.

## Summary

In Kubernetes, a Deployment holds an application's desired state and drives ReplicaSets/Pods according to a rollout strategy. **`kubectl rollout pause`** defers initiating a revision from Pod template edits, **`kubectl rollout resume`** lets the controller process the latest template, and **`kubectl rollout undo`** restores a prior revision's Pod template if history remains.

These three operations are not interchangeable: pause does not freeze the cluster; resume does not guarantee rollout success; undo does not restore data or external dependent resources. To operate safely, monitor **revisions, Deployment conditions, Pod/ReplicaSet states, and application health**, set timeouts, respect `revisionHistoryLimit` boundaries, and sync your source of truth afterward. That turns rollback into a controlled step in delivery and incident response rather than a gamble.
