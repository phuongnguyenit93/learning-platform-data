# Desired State, Live State, and the Reconciliation Loop

In GitOps, a deployment does not end with an "apply command succeeded" message. The system must continue knowing **what configuration the application should have**, **what configuration it currently has**, and **whether correcting the discrepancy is permitted**. Argo CD places these three questions into a continuous control loop.

This lesson belongs to the **Overview** chapter of the `DEVOPS_ARGO_CD` module. It serves as the foundation for learning Application, ApplicationSet, Helm/Kustomize deployments, drift detection, and handling changes in Kubernetes with GitOps.

## 1. Objectives and Prerequisites

After this lesson, you will be able to:

- Distinguish desired state from live state and identify what data is compared.
- Explain why detecting a difference does not automatically mean correcting it.
- Independently read sync status, resource health, and operation status.
- Predict what happens when Git changes, a resource is edited directly, or a resource is deleted.
- Locate the right layer to inspect when an application does not converge.

You should be familiar with Git commits, Kubernetes Deployments, `spec`/`status`, and how to use `kubectl get`. The hands-on section assumes Argo CD and a test Application already exist; this lesson does not cover installation.

## 2. Desired State Is a Concrete Set of Resources

**Desired state** — or target state — describes the application configuration the team wants the system to maintain. **Live state** consists of the resources currently existing in the cluster. Argo CD uses **sync status** to represent alignment between the two sides, while **sync** is the operation that brings the application to its target state. [Argo CD Core Concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/)

Suppose Git contains the following Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: nginx:1.28.0
          ports:
            - containerPort: 80
```

The intent here includes: having a Deployment named `catalog-api`, declared replica count `2`, Pod template using the specified image, and matching labels/selectors. This is a target description. Git does not need to record a sequence of imperative steps like "create Pod A, wait 10 seconds, then create Pod B".

For Helm/Kustomize, the content being compared is the manifest rendered from the source and Application configuration. Therefore, saying "Git hasn't changed" is not enough to determine the output: you must inspect the exact revision, path, values, or parameters in use. The repository server is responsible for generating manifests from these inputs. [Argo CD Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

A helpful way to remember the inputs of desired state:

```text
Desired manifests = Render(source, revision, path, build configuration)
```

For example, two Applications pointing to the same repo and commit but using `overlays/dev` and `overlays/prod` can produce different replica counts. When analyzing an issue, you must identify which inputs the Application selects before concluding Git and the cluster are inconsistent.

## 3. Live State Is Not a Verbatim Match of YAML in Git

Kubernetes returns objects with operational metadata: UID, creation timestamp, `resourceVersion`, API-defaulted fields, `managedFields`, and `status`. Because of this, comparing two YAML files verbatim would produce many differences that do not reflect an actionable deployment change.

Distinguish two values on the same Deployment:

| Data | Meaning in the example |
|---|---|
| `spec.replicas: 2` | Number of replicas requested by the Deployment configuration |
| `status.readyReplicas: 1` | Number of ready replicas observed by the controller |

If both sides declare `spec.replicas: 2` while only one replica is ready, the configuration may already match while the rollout is still incomplete. Do not edit Git from `2` to `1` just to make the two numbers look alike.

Differences can also arise from invalid fields stripped by the API, webhooks/controllers mutating objects, or Helm generating random values on each render. Read diffs down to the field level before treating every `OutOfSync` as an unauthorized change. [Argo CD Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/)

## 4. How Does the Reconciliation Loop Work?

**Reconciliation** is the process of observing both sides, computing differences, evaluating policy, potentially executing corrective actions, and re-observing. In Argo CD, the application controller monitors applications, compares live state against target state, and detects `OutOfSync`; corrective action depends on configuration and operational requests. [Argo CD Application Controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/#application-controller)

```mermaid
flowchart TD
    G[Git: revision and application config] --> R[Render desired manifests]
    K[Kubernetes API: live resources] --> C[Compare and compute diff]
    R --> C
    C --> D{Differences to handle?}
    D -- No --> S[Update observed status]
    D -- Yes --> P{Allowed to sync?}
    P -- Not yet --> O[Keep OutOfSync and await decision]
    P -- Yes --> A[Execute sync]
    A --> K
    S --> W[Wait for changes or next check]
    O --> W
    W --> R
```

The diagram illustrates the principle, not every internal queue, cache, and worker detail. In operations, Git webhooks, resource updates, and configured polling intervals can trigger new processing rounds. Expect latency between when a change occurs and when the UI reflects the result; do not infer from a single status snapshot that the controller has stopped working.

### Refresh and Sync Answer Two Different Questions

- **Refresh:** "Given the newly observed data, where do the two sides differ?"
- **Sync:** "Perform the operation to bring the application to the target configuration."

A refresh command is not a deployment request. However, when auto-sync is enabled, a new comparison result may cause the controller to initiate sync automatically per policy. Thus, refresh is also not a mechanism to freeze the cluster in an environment where automated sync is permitted.

You can request re-observation via:

```bash
argocd app get catalog-dev --refresh
```

When you also need to clear the target manifests cache:

```bash
argocd app get catalog-dev --hard-refresh
```

`--hard-refresh` has a broader refresh scope; it is not a "stronger sync". Do not use it repeatedly as a substitute for finding the root cause of bad inputs or connectivity issues. [argocd app get command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

## 5. Two Control Layers to Distinguish

Argo CD does not replace Kubernetes controllers. The two layers coordinate as follows:

```text
Git desires Deployment.spec.replicas = 2
               |
               | Argo CD syncs resource configuration
               v
Deployment in Kubernetes has spec.replicas = 2
               |
               | Deployment/ReplicaSet controller manages workload
               v
Pods are created and maintained per configuration
```

Kubernetes controllers continuously work to bring current state toward the desired state of the resources they manage. Argo CD adds a reconciliation loop from deployment sources to resource configurations in the cluster. [Kubernetes Controllers](https://kubernetes.io/docs/concepts/architecture/controller/)

Two scenarios illustrate the difference:

1. **Deleting a Pod belonging to a Deployment:** the Deployment configuration still requests two replicas. The ReplicaSet controller can create a replacement Pod; this does not prove Argo CD performed a sync.
2. **Changing `Deployment.spec.replicas` directly from 2 to 5:** live configuration differs from the desired manifest. Argo CD can detect drift and, if policy permits, restore the field to `2`.

Deployment manages ReplicaSets and Pods to execute rollouts, maintain replica counts, and replace Pods when needed. When investigating a newly created Pod, inspect Kubernetes ownership relationships and events rather than assuming every change was made by Argo CD. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

## 6. Detecting Drift and Deciding to Correct Drift

**Drift** is a divergence of live state from desired state within the managed and compared scope. It can occur due to manual edits, another controller, a second deployment process, or a deleted resource. Changing Git also creates a temporary discrepancy, though that may be an approved change awaiting deployment.

Consider a simple case: a single-source Application, no HPA, no ignored `replicas` field, previous sync succeeded, and no concurrent operations running.

| Policy | When Git configuration changes | When only `replicas` is edited directly in the cluster |
|---|---|---|
| Manual sync | Can detect `OutOfSync`; requires sync request | Can detect `OutOfSync`; requires handling decision |
| Auto-sync, no self-heal | Can automatically deploy new revision/config | Does not trigger re-sync by default solely from live changes |
| Auto-sync and self-heal | Can automatically deploy new revision/config | Can automatically sync to restore Git configuration |

Auto-sync does not automatically enable resource deletion or fixing all live changes. `prune: true` allows automatic deletion of managed resources no longer present in desired manifests; `selfHeal: true` allows automatically fixing live drift. With multi-source Applications, changes to another source can still trigger sync even when self-heal is off. [Argo CD Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Three policies must be understood individually:

```yaml
spec:
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
      allowEmpty: false
```

This is an illustrative snippet to embed in an Application, not a complete manifest. In this example: automated sync and self-healing are permitted, automatic pruning is not permitted, and protection against empty desired manifests is retained. You cannot infer "deleting a file in Git guarantees the resource is deleted" solely from seeing auto-sync enabled.

The reconciliation loop also does not mean "if sync fails, retry infinitely." When resolving deployment failures, inspect operation results and retry configurations rather than merely waiting longer.

## 7. Sync Status, Health, and Operation Status Are Three Independent Signals

Read state through three questions:

| Signal | Question to answer | Example interpretation |
|---|---|---|
| Sync status | Does live configuration match the target? | `Synced`, `OutOfSync`; can be `Unknown` when undetermined |
| Health | Do resources meet evaluated health conditions? | `Healthy`, `Progressing`, `Degraded`, `Missing` |
| Operation status | How is a specific sync running or how did it finish? | Running, succeeded, or failed |

Health is based on resource kind and supported/configured checks. For example, Deployment evaluation checks whether the controller observed the current generation and updated replicas. This is a useful operational signal, but it does not replace functional tests, real queries, or application SLOs. [Argo CD Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Common combinations:

| Observed combination | Interpretation in a specific situation | Next check |
|---|---|---|
| `Synced` + `Progressing` | Manifests applied; rollout has not met health conditions yet | Check rollout, Pods, events, and missing resources |
| `Synced` + `Degraded` | Configuration matches Git, but workload is failing | Check image, probes, app config, dependencies |
| `OutOfSync` + `Healthy` | Current workload is still healthy; configuration mismatch exists | Read diff and determine if it is a new change or drift |
| Unknown sync with comparison error | Could not compute full target or live state | Check source, render, or API access error messages |

Example: Git requests a nonexistent image. Argo CD may have applied that exact image name to the Deployment, so the configuration matches the target. Pods still fail to pull the image. Re-syncing the same configuration will not create the missing image; fix the configuration source or registry issue instead.

## 8. Convergence and Conditions That Prevent Convergence

**Convergence** means that over processing iterations, live state moves toward the target configuration and maintains that alignment when inputs are stable. This concept does not guarantee every request is achievable.

With `catalog-api`, this can be pictured as:

```text
t0: Git requests 2 replicas; cluster has spec.replicas = 2
t1: operator changes live to 5
t2: Argo CD observes diff 2 ↔ 5
t3: policy allows sync; Argo CD reapplies 2
t4: Kubernetes adjusts Pod count to match new config
t5: re-observe sync status and health
```

The sequence above is for root-cause analysis, not a latency guarantee. Many issues can block a step:

- Unable to read repo or revision: no reliable target input for comparison.
- Helm/Kustomize render error: cannot generate the manifest set to deploy.
- Insufficient permissions or admission rejection: cannot apply changes.
- Quota exhaustion or insufficient node resources: manifests may be accepted, yet workload is not ready.
- Another controller continuously writing back to the same field: values oscillate between two intents.
- Configuration source changing continuously: target state keeps moving before the system stabilizes.

For example, Team A always sets `replicas: 2` in Git while another automation tool always sets `replicas: 5`. Increasing sync frequency only makes both sides overwrite each other faster. Decide which party owns that field.

## 9. HPA, Webhooks, and Comparison Scope

If an HPA is entrusted with changing replicas, a live value differing from Git can be intentional architecture. Determine who owns the field first before choosing how to express desired state and diff rules.

Argo CD supports ignoring differences by JSON pointer or other criteria. The snippet below narrows this down to one Deployment:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: catalog-api
      namespace: catalog-dev
      jsonPointers:
        - /spec/replicas
```

Ignoring diff here only changes how differences are evaluated; by default, it does not remove that field from apply operations. If you need to respect this rule during sync, look into `RespectIgnoreDifferences=true`; this option only takes effect when a live resource already exists, while initial creation still applies desired state. [Argo CD Sync Options: Respect ignore differences](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#respect-ignore-differences-configs)

Do not add overly broad ignore rules just to make the UI turn green. For every exception, document which field is ignored, which controller manages it, and how failures in that delegated portion are detected. Ignoring an entire critical structure renders `Synced` unable to answer the question the team thinks it answers.

## 10. Hands-On: Observing a Drift Cycle

### Preparation

Use a test cluster and Application `catalog-dev` managing Deployment `catalog-api` in namespace `catalog-dev`. The Application's repo contains the manifest from Section 2, is already successfully synced, and has no HPA or rules ignoring `replicas`.

In the first pass, the Application uses manual sync. If the Application is managed by an ApplicationSet or another Application, adjust policy at the owning source to avoid being overwritten. Verify your Kubernetes context before running commands that modify resources.

### Step 1 — Capture Initial State

```bash
argocd app get catalog-dev --refresh
argocd app diff catalog-dev
kubectl -n catalog-dev get deployment catalog-api
```

Confirm the revision tracked by the Application and the live replica count. If it is not initially `Synced`, resolve existing diffs first so multiple causes are not mixed into the same experiment.

### Step 2 — Introduce Drift Outside Git

The following command modifies the test cluster:

```bash
kubectl -n catalog-dev scale deployment catalog-api --replicas=3
argocd app get catalog-dev --refresh
argocd app diff catalog-dev
```

Git still requests `2`, while the live Deployment requests `3`. Locate the diff on `spec.replicas`. Since manual sync is active, expect Argo CD to report the difference instead of restoring it immediately.

### Step 3 — Request Sync and Re-Observe

```bash
argocd app sync catalog-dev
kubectl -n catalog-dev rollout status deployment/catalog-api --timeout=120s
argocd app get catalog-dev --refresh
```

Observe `spec.replicas` returning to `2`, then verify rollout health. If rollout times out, preserve the error message and investigate Kubernetes; do not treat it as proof that desired and live still differ.

### Step 4 — Compare with Self-Heal

At the Application's managing source, enable auto-sync and `selfHeal: true`, keeping `prune: false` for this experiment. Ensure the policy change has taken effect, then repeat the scale command from Step 2.

This time, observe the replica count returning to `2` without running `argocd app sync`. If the diff disappears too quickly, inspect the Application's operation history and resource events to reconstruct the causal chain. Conclude by returning the Application policy to the agreed test configuration and confirming a stable state.

Suggested observation log:

| Milestone | Desired replicas | Live spec replicas | Sync status | Health | Who made the change? |
|---|---:|---:|---|---|---|
| Before scale | 2 | 2 | Record observed | Record observed | Previous sync |
| After scale | 2 | 3 | Record observed | Record observed | `kubectl scale` |
| After sync/self-heal | 2 | 2 | Record observed | Record observed | Argo CD, then Kubernetes controller |

## 11. In Operations: Ask the Right Questions Before Acting

If `OutOfSync` appears, follow a short sequence:

1. **Verify target:** Right Application, cluster, namespace, source, revision, and parameters?
2. **Read diff:** Which resource, which field—addition, modification, deletion, or comparison error?
3. **Determine intent:** Did Git just change with approval, was there an emergency action, or is a valid controller managing that field?
4. **Check policy:** Manual or automated sync; what are current self-heal/prune settings and restrictions?
5. **Verify outcome:** Operation, sync status, health, and application signals after the change.

During an incident, hotfixing via `kubectl` may be necessary, but you must know which control loop might overwrite the change. A fix meant to persist must be reflected in the managed configuration source, or an explicit decision must be made to transfer ownership of that field/resource.

Rollback must also be understood relative to the active target: if you only revert live state to an old configuration while Git still requests the new configuration, the next reconciliation loop may push the system back to the new target. For a change confirmed to need permanent reversion, consider committing a proper configuration revert and tracking the full deployment outcome. Reverting manifests does not automatically revert data or guarantee schema compatibility.

## 12. Self-Check Your Understanding

Explain using the chain "desired → live → diff → policy → action → observation" for the following scenarios:

- Git changes the image while auto-sync is off: what changes in observed status, and what requires a manual decision?
- Git and live both have the wrong image: why does `Synced` not prove the service is serving properly?
- A Pod is deleted and a new Pod appears: what evidence shows whether a Kubernetes controller or Argo CD acted?
- A resource is deleted from Git while prune is off: why might syncing the rest not remove the old resource?
- HPA changes replicas while Argo CD keeps restoring them: what ownership must the team agree upon?

The key takeaway is the relationship between state and authority to act. Argo CD observes discrepancies within its configured scope; policy decides how to remediate; Kubernetes continues controlling workloads; health and business outcomes must be verified after configuration converges.