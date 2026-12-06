# Evaluating Helm Hooks, Randomly Generated Data, and Rendering Determinism

A chart that runs with Helm is not guaranteed to operate stably when rendered and reconciled continuously by Argo CD. Two aspects require careful evaluation: whether hooks preserve their intended meaning when moved into Argo CD's sync lifecycle, and whether identical inputs always produce identical manifests.

This lesson belongs to the **Helm** chapter of the `DEVOPS_ARGO_CD` module, helping you vet a chart before adopting it in GitOps: identifying hooks, analyzing side effects, spotting sources of randomness or time dependency, and verifying reproducible desired state.

## 1. Two Independent Properties to Verify

**Deterministic rendering** means the exact same set of inputs produces the exact same desired manifests. The input set includes chart, dependencies, values, release name, namespace, render tooling, and Kubernetes capabilities used by templates.

**Idempotent hooks (safe re-execution)** means that when an operation runs again, the system still reaches a valid state without unintended side effects. A hook can render completely deterministic manifests yet send an invoice or delete more data every time it runs; deterministic rendering alone does not prove a hook is safe.

| Case | Deterministic Render? | Safe to Re-run? | Assessment |
|---|---|---|---|
| Migration Job with fixed name, tool tracks migration versions | Possibly yes | Must verify locking and migration history | Can fit after evaluation |
| Job calling an API that creates a new transaction every run | Possibly yes | No, without deduplication | Side effects must be redesigned |
| Secret using `randAlphaNum` on every render | No | Can rotate credentials unintentionally | Data source must be stabilized |
| Config checksum computed from static content | Yes | Produces no side effect during render | Suitable for detecting config changes |

GitOps requires both properties. Desired state must be explainable from configuration, and deployment steps must withstand refreshes, resyncs, retries, and incident recovery.

## 2. Argo CD Uses the Sync Lifecycle Instead of the Helm Release Lifecycle

Argo CD uses Helm to render charts via `helm template`; it manages resource synchronization using Argo CD's own mechanisms. Helm hooks are supported through annotation mapping, not by running an entire `helm install`, `helm upgrade`, or `helm rollback` lifecycle. [Helm in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

A Helm hook is typically a Kubernetes resource with annotations:

```yaml
metadata:
  annotations:
    helm.sh/hook: pre-install,pre-upgrade
```

With Helm directly, events like install and upgrade have separate lifecycles. When evaluating for Argo CD, shift the question from "does the hook run on Helm upgrade?" to "which sync phase does this resource run in, and what prerequisites are already ready?". [Helm Chart Hooks](https://helm.sh/docs/topics/charts_hooks/).

Do not assume Argo CD remembers whether this is an initial install or an upgrade using Helm release history. If a chart has two separate Jobs—one `pre-install` and one `pre-upgrade`—both can be placed into `PreSync` during a single sync. A single Job declaring both events must also be treated as one step of a sync phase rather than two separate business workflows.

## 3. Important Hook Mappings

The table below describes notable mappings in current stable documentation. When operating a specific Argo CD version, verify against documentation for that version, especially for application deletion hooks.

| Helm Annotation | Corresponding Argo CD Behavior |
|---|---|
| `helm.sh/hook: pre-install` | `PreSync` |
| `helm.sh/hook: pre-upgrade` | `PreSync` |
| `helm.sh/hook: post-install` | `PostSync` |
| `helm.sh/hook: post-upgrade` | `PostSync` |
| `helm.sh/hook: pre-delete` | `PreDelete` in supported versions |
| `helm.sh/hook: post-delete` | `PostDelete` in supported versions |
| `helm.sh/hook-weight` | Ordering via sync waves |
| `helm.sh/hook-delete-policy` | Hook cleanup policy per Argo CD semantics |
| `pre-rollback`, `post-rollback` | No supported mapping |
| `test-success`, `test-failure` | No supported equivalent mapping |

Do not assume an unsupported hook will still execute its side effects the same way Helm does. An annotation present in a chart only reflects the chart author's intent; verify whether Argo CD executes that intent. [Argo CD Helm Hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-hooks).

### Avoid Unintentionally Mixing Both Annotation Systems

Per Argo CD documentation, when an application has native Argo CD hooks, Helm hooks are ignored. Therefore, adding an `argocd.argoproj.io/hook` to a chart is not an isolated edit guaranteed to leave remaining hooks untouched. Standardize on one hook mechanism per application or migrate deliberately, checking the full rendered manifests. [Rules for combining Helm and Argo CD hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-hooks).

## 4. Execution Phases, Ordering, and Readiness Conditions

```mermaid
flowchart LR
    A[Render and determine resources] --> B[PreSync]
    B --> C[Sync main resources]
    C --> D[Wait for Healthy status]
    D --> E[PostSync]
    B -->|Error| F[Sync failed]
    C -->|Error| F
    E -->|Error| F
```

`PreSync` runs before main manifests are applied. `PostSync` runs only after the sync step succeeds and resources reach Healthy status. Hooks do not execute during selective sync. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Three design consequences:

1. A `PreSync` Job must not depend on a Secret or Service created only in the `Sync` phase of the very first deployment. The Job's prerequisites must already exist or be ordered into an appropriate step.
2. A `PostSync` Job cannot be the sole step creating data required for the workload to become Healthy, if the workload waits on that data. That creates a dependency deadlock where `PostSync` never gets its turn to run.
3. Do not use selective sync of only the Deployment to test a release workflow requiring migration hooks; selective sync skips hooks.

Waves control ordering within deployment execution. Phases are evaluated before waves, so a negative wave on a `Sync` resource does not place it ahead of `PreSync`. When dependencies exist, map out both phases and waves of providers and consumers clearly.

## 5. Example Evaluation of a Migration Hook

The following is an illustrative Job for design review. Images, migration commands, and Secret names must be replaced with real implementations; this lesson does not assume all migration tools share the same interface.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: payments-migrate
  annotations:
    helm.sh/hook: pre-install,pre-upgrade
    helm.sh/hook-weight: "-1"
    helm.sh/hook-delete-policy: before-hook-creation,hook-succeeded
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 300
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: migrate
          image: registry.example.com/team/payments-migrations:2026.11.0
          args: ["migrate", "up"]
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: payments-migration-access
                  key: database-url
```

Evaluate the example with concrete questions:

- **When does it run?** Maps install/upgrade to `PreSync`.
- **What is needed beforehand?** Reachable database, existing `payments-migration-access` Secret, and appropriate network permissions.
- **What happens on re-run?** The tool must recognize already-applied migrations and have locking or concurrency controls.
- **How long can it wait?** The Job has a deadline instead of hanging indefinitely.
- **Where is the trail?** Succeeded Jobs are cleaned up per policy; failed Jobs must be observable and logs must be retained appropriately.

`before-hook-creation` lets a fixed-name hook be recreated on the next run instead of trying to update an existing Job. However, deleting the old Job does not undo SQL already executed. If part of a migration took effect before failing, migration logic must handle that state.

Likewise, aborting an Argo CD operation should not be interpreted as rolling back all work outside Kubernetes. A remote database or API may already have been mutated; recovery procedures must inspect actual state on those systems.

### Testing Migration Idempotency

In a test environment with representative data:

1. Run the migration the first time and record the resulting version/schema.
2. Resync the exact same configuration; verify no duplicate records are added or unnecessary actions re-applied.
3. Simulate a mid-flight failure within controlled scope, then retry per runbook.
4. Check concurrency behavior if the workflow allows two executions to overlap.
5. Confirm the older application version remains compatible while the migration runs.

Do not treat "Job exited `0`" as the sole proof that data changes are safe.

## 6. Cleanup Is Part of Hook Design

For native Argo CD hooks, common policies are:

| Argo CD Policy | Intent |
|---|---|
| `BeforeHookCreation` | Delete the old hook before recreating a fixed-name hook |
| `HookSucceeded` | Clean up the hook upon sync cycle success condition |
| `HookFailed` | Clean up the hook when the hook fails |

These are values for `argocd.argoproj.io/hook-delete-policy`; Helm uses forms like `before-hook-creation` and `hook-succeeded` in its corresponding annotation. Do not mix syntax between the two systems.

Argo CD's hook cleanup semantics can differ from Helm's event lifecycle. In particular, a `ServiceAccount` or `ConfigMap` has no completion state like a Job; do not attach a policy and assume it stays around for the exact window a Job needs. For supporting resources that should live stably, managing them as regular declarative resources is usually clearer. [Hook lifecycle and cleanup](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/#hook-lifecycle-and-cleanup).

An overly aggressive cleanup policy can also erase failure evidence. Avoid combining multiple independent cleanup mechanisms without testing the entire sync cycle, such as a hook policy alongside a very short Job TTL. Argo CD must read the Job result to determine whether the deployment step finished.

Application deletion hooks are a separate lifecycle. `PreDelete`/`PostDelete` in supported versions do not mean they run when pruning a resource during a normal sync. Destructive operations placed in deletion hooks must be reviewed alongside Application deletion workflows.

## 7. Randomly Generated Data Mutates Desired State

The following ConfigMap template example is problematic as long-lived desired state:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payments-runtime-marker
data:
  nonce: {{ randAlphaNum 12 | quote }}
```

Two renders of the exact same chart and values can emit two different strings. The cluster just synced string A, yet the next render creates string B, so Argo CD sees a difference again even though Git has not changed. [Random Data in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#random-data).

```mermaid
sequenceDiagram
    participant G as Git and fixed values
    participant R as Chart render
    participant A as Argo CD
    participant K as Cluster
    G->>R: Same input set
    R->>A: Manifest containing value A
    A->>K: Sync A
    G->>R: Still the same input set
    R->>A: Manifest containing value B
    A->>K: Compare B with A
    K-->>A: Difference detected
```

If randomness sits in a Secret's password, impact can go beyond an `OutOfSync` status: credentials between the application and dependent services can drift out of sync. If randomness sits in a Pod template annotation, every sync can also trigger a new rollout.

Not every difference is drift caused by humans or controllers editing the cluster. Distinguish **desired state changing itself during rendering** from **live state changed after apply**.

## 8. Choosing Deterministic Sources for Data

Evaluate options based on the chart's capabilities:

| Need | Design to Consider |
|---|---|
| Public configuration identifier | Set value explicitly in values, change via Git |
| Application password or token | Use a Secret provisioned by a secrets management mechanism and reference it |
| Credential created once | Decouple provisioning from rendering; define owner and rotation schedule |
| Trigger rollout when config changes | Compute checksum from deterministic config content |
| Create a new hook object per run | Design hook lifecycle with deliberate naming/policy or `generateName` |

Illustrative values example when a chart supports an existing Secret:

```yaml
auth:
  existingSecret: payments-runtime-auth
```

`auth.existingSecret` is purely an assumed contract of the example chart. Verify which field a real chart supports, which Secret keys it expects, and who owns creating, updating, and deleting that Secret.

For non-sensitive data, randomness can be replaced with a required input:

```yaml
# Values
runtimeMarker: "payments-staging-v1"
```

```yaml
# Inside ConfigMap template
nonce: {{ required "runtimeMarker is required" .Values.runtimeMarker | quote }}
```

The same `runtimeMarker` value produces the same field content. The `required` function turns a missing input into a visible render error rather than silently generating new data. [Helm Chart Development Tips and Tricks](https://helm.sh/docs/howto/charts_tips_and_tricks/).

For credentials, a deterministic source does not mean putting plaintext in Git. The goal is clear identity and provisioning lifecycle while keeping secret delivery aligned with your system. [Argo CD Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

## 9. Other Non-Deterministic Sources to Look For

Do not stop at `randAlphaNum`. When reviewing a chart, inspect dependencies and helper templates for:

- Functions generating random data or new keys/certificates on render.
- `now` or current timestamps injected into annotations or data.
- Any ever-changing value intended to force rollouts.
- Reliance on external data ordering without sorting/normalization.
- Artifacts or dependencies whose content can change while the reference stays fixed.
- Template branches dependent on API capabilities, Kubernetes version, or render tool version.

Not every checksum is a source of instability. A hash computed from identical configuration content is reproducible; it changes only when inputs change. Conversely, hashing a block containing random or time values will still change even though the hash function itself is deterministic.

Kubernetes version and API capabilities are meaningful inputs. If a cluster upgrade shifts a template branch, that is a change in the render environment to explain, distinct from accidental entropy generated within the same environment.

### lookup Is Not a Default Way to Reuse Live Data in Argo CD

Some charts call `lookup` to read an existing Secret and only generate new data if missing. This function relies on Kubernetes connectivity during Helm rendering. Standard `helm template` rendering does not have the same cluster-querying behavior as a Helm command permitted to contact the API server. [Helm lookup function](https://helm.sh/docs/chart_template_guide/functions_and_pipelines/#using-the-lookup-function).

Therefore, do not assume "the chart uses lookup so passwords will definitely be preserved" and skip testing through Argo CD. If `lookup` returns nothing in that render context, the random-generation fallback branch can still execute. Prefer explicit input contracts like referencing an existing Secret when the chart supports it.

## 10. Verifying Deterministic Rendering

### 10.1. Comparing Two Local Renders

Prepare a clean checkout of the exact chart revision and test values. Illustrative commands from the checkout root:

```bash
helm template payments-lab ./charts/payments --namespace gitops-lab --values ./env/lab.yaml > render-a.yaml
helm template payments-lab ./charts/payments --namespace gitops-lab --values ./env/lab.yaml > render-b.yaml
git diff --no-index -- render-a.yaml render-b.yaml
```

Keep release name, namespace, values, dependencies, and Helm version identical. If differences appear, inspect the changed fields before concluding. YAML formatting order differences must be distinguished from changed resource values.

`helm template` produces manifests for review; it does not prove hooks ran, the API server accepted resources, or migrations are idempotent. [helm template](https://helm.sh/docs/helm/helm_template/).

`git diff --no-index` returns a non-`0` exit code when files differ. In a determinism check pipeline, that may be the exact finding you are detecting rather than a Git execution error.

### 10.2. Verifying via Argo CD

Once the lab application points to the test source:

```bash
argocd app get payments-lab --hard-refresh
argocd app manifests payments-lab > argocd-render-a.yaml
argocd app get payments-lab --hard-refresh
argocd app manifests payments-lab > argocd-render-b.yaml
git diff --no-index -- argocd-render-a.yaml argocd-render-b.yaml
```

Hard refresh re-checks the source and manifests instead of reading an existing cached result. However, two identical outputs in one trial are not mathematical proof that the chart is always deterministic: combine observation with reading templates and checking conditional branches.

Outputs may contain Secrets or sensitive configuration. Store and compare within authorized boundaries; shared evidence only needs changed field names or appropriate hashes, without exposing secret values.

### 10.3. Verifying Hook Lifecycle in a Lab Cluster

In a test namespace, run a full sync so hooks participate. Observe operations, Jobs, Pods, and logs, for example:

```bash
argocd app get payments-lab
kubectl get jobs -n gitops-lab
kubectl describe job payments-migrate -n gitops-lab
kubectl logs job/payments-migrate -n gitops-lab
```

Job names must match actual manifests. With post-success cleanup policies, the Job may already be deleted; if detailed evidence is needed, arrange log collection beforehand or use centralized logging.

Test success paths, intentional failures, and re-running the same configuration. In each case, clearly verify whether the hook is recreated, whether prerequisites remain intact, what side effects occur, and how the sync finishes.

## 11. Diagnosing OutOfSync and Stuck Hooks

| Symptom | Hypothesis to Check | Evidence to Gather |
|---|---|---|
| No new commits yet Secret data changes every render | A random-generation branch exists | Manifest diff and template line generating the field |
| Pods roll out again though Git config is unchanged | Annotation uses timestamp or random data | Diff of Deployment `spec.template` |
| Sync waits forever on migration | Job waits on dependency, network error, or lacks a deadline | Pod status, events, Job logs |
| Fixed-name hook Job does not run as expected | Recreate and cleanup policies mismatch intent | Annotations, existing Job resource, operation history |
| Test hook never runs | Helm hook has no mapping or selective sync was used | Annotation type and actual sync method |
| Adding an Argo CD hook makes Helm hooks disappear | Both hook systems were mixed | All annotations across application manifests |
| After failed migration, resync corrupts data | Side effects lack idempotency | Migration history and database state |
| Desired manifest is stable yet live still differs | Controller/webhook/API server mutates field | Desired-live diff, managed fields, and controller docs |

`ignoreDifferences` is meant for differences with a clear owner and reason. Ignoring random fields only weakens comparison signals, does not create a stable data source, and does not prevent overwrites during sync. Before adding diff exceptions, identify whether the field belongs to the chart or another controller. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 12. Practice Exercise: Evaluating a Chart

Select a test chart under your control and write an evaluation record covering:

1. List of hooks with annotations, corresponding phases, and dependencies.
2. Recreate policy, cleanup policy, deadlines, and log retention location.
3. Side effects outside Kubernetes and their idempotency mechanisms.
4. Comparison of two renders with identical inputs, noting any differing fields.
5. How the chart generates or references credentials and the rotation workflow.
6. Outcomes of initial full sync, resync, intentional failure, and recovery.

To observe the issue clearly, you can add a `randAlphaNum` ConfigMap to a lab chart and compare two manifests. Then replace it with a deterministic input, re-render, and explain why the diff disappears. This tests public data; do not use production credentials.

A chart suitable for Argo CD must let you answer two independent questions with evidence: "do identical inputs produce identical desired state?" and "can deployment steps tolerate re-execution?". These two answers are the foundation for meaningful drift detection and a recoverable GitOps workflow.
