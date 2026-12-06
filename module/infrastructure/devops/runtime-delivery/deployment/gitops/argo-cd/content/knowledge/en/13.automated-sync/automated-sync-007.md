# Understanding the relationship between revision, application parameters, and previous syncs

When automated sync is enabled yet an Application remains OutOfSync, the question to answer is not merely "Does Git have a new commit?" Argo CD also evaluates the tracked source, manifest-generation settings, comparison results, and the most recent execution to decide whether to start another operation.

This lesson belongs to the **Automated Sync** chapter of the **DEVOPS_ARGO_CD** module. You will distinguish revisions from render inputs and deployment outcomes, accurately interpret the impact of the previous sync, and explain scenarios where the same SHA can deploy differently or a new SHA does not yet require a sync.

## 1. Separating four objects before reasoning

| Object | Example | Question it answers |
|---|---|---|
| Source revision | Git commit SHA, chart version | Which source version was selected? |
| Source configuration/parameters | Helm values/parameters, Kustomize images | How was the source rendered? |
| Desired manifests | Rendered Deployment, Service, ConfigMap | What state is Kubernetes asked to maintain? |
| Operation and result | Succeeded, Failed, resource results | How did the corresponding execution go? |

Revision is one piece of deployment evidence. By itself, it does not fully describe values, overrides, or other sources participating in the same render.

For instance, a chart at the same Git SHA can generate different ConfigMaps if the Application passes two different `message` values. Conversely, two different SHAs can generate identical manifests if the change was only in documentation or a value that was overridden.

### Comparison state is a separate condition

Changing a revision or parameter does not automatically prove there is new deployment work. If the desired output still matches live, the Application can remain Synced without a new operation.

This is why you should trace from inputs to manifests to status, rather than treating every commit as a mandatory release.

## 2. Distinguishing `targetRevision` from the resolved revision

In a Git source:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-config.git
  targetRevision: main
  path: environments/staging
```

`main` expresses tracking intent. After Argo CD reads the source, the specific SHA reveals which commit content was used for comparison or execution.

Common tracking forms include branches, tags, and commits; Helm repositories have corresponding chart version selection rules. Tracking choices affect how source content changes over time. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

| Observation | What cannot be inferred from it alone |
|---|---|
| Application still states `main` | Which current SHA was read |
| UI reports a new SHA | Whether an operation has deployed that SHA |
| Chart keeps the same version | Whether values or extra sources changed |
| Workload uses the same image tag | Whether the artifact under that tag was replaced |

To conclude a version was deployed, cross-check the operation's revision and live content. A revision line in current comparison results plays a different role from the revision in a previous operation's sync result.

## 3. "Application parameters" is broader than a CLI flag

In the context of generating desired state, parameters can reside in the Application spec:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-chart.git
  targetRevision: REPLACE_WITH_COMMIT_SHA
  path: charts/catalog
  helm:
    parameters:
      - name: message
        value: from-application
        forceString: true
```

Other inputs may include values files, `valuesObject`, Kustomize configurations, Jsonnet, or plugin settings depending on the tool used. To investigate accurately, inspect the full actual source configuration, not solely a field named `parameters`.

Argo CD supports overrides on the source and via Application configuration operations. If an override is stored only live outside Git, desired content becomes the combination of the repository and that override. [Parameter Overrides](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/).

### Same revision, different render output

```text
Revision A + message=first   → ConfigMap has message: first
Revision A + message=second  → ConfigMap has message: second
```

In this example, the change lies in the Application source configuration even though the workload repository keeps the same commit. If the new output differs from live and other conditions allow, there is basis to consider a new deployment.

### Precedence can prevent a source change from having effect

With Helm, parameters take higher precedence than related regular values. A change in `values.yaml` can be shadowed by an Application value, so inspect the final manifests rather than just the edited file. [Helm values precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

In a GitOps workflow, store the Application configuration itself in a clear owning source so others can reproduce the inputs used.

## 4. The auto-sync decision model requires multiple conditions

You can use the following conceptual model to ask questions:

```text
Input I = revision or revision set + source config producing desired

D = render(I)

Auto-sync is only considered when:
- policy and operational conditions permit;
- comparison shows sync is needed;
- the most recent execution does not cause the controller to skip this input;
- checks such as prune scope / empty set are satisfied.
```

This is a learning model, not the name of a single key permanently stored in the API or describing every execution branch across all versions.

Automated sync documentation describes avoiding repeated syncs for the same combination of revision and parameters, with exceptions/links to self-heal and retry. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

```mermaid
flowchart TD
    A[Current revision and source config] --> B[Render and compare]
    B --> C{OutOfSync?}
    C -- No --> D[No new operation needed yet]
    C -- Yes --> E[Read policy and operational conditions]
    E --> F[Compare against most recent execution]
    F --> G{Already attempted same input?}
    G -- No --> H[Consider creating operation]
    G -- Yes --> I[Read prior result and self-heal/retry]
    I --> J[Continue, wait, or skip per conditions]
```

If you inspect only the SHA while ignoring manifests or the previous operation's phase, you may misdiagnose an intentional controller decision as a sync failure.

## 5. Prior sync success vs. failure carry different meanings

Assume the Application is OutOfSync, policy is enabled, and no other condition blocks it:

| Input vs. most recent attempt | Previous result | How to read |
|---|---|---|
| Different revision or relevant source config | Any, with valid status data | Different input to consider deploying |
| Same input | Succeeded, self-heal off | Do not expect a new operation solely because live drifted |
| Same input | Succeeded, self-heal on | Automatic drift correction mechanism applies per its conditions/timing |
| Same input | Failed after retry handling | Do not assume the controller will endlessly initiate new operations |
| Operation in progress | Not yet finished | Read the ongoing operation first |
| Operation/result status missing data | Undetermined | Investigate message and actual status |

Read the table in context; do not turn it into a promise that simply changing a SHA bypasses every source error or operational condition.

### Current controller behavior inspects recorded sources and results

In the current controller, the check for already-attempted sync compares revision and source/source list against information in the operation sync result. The code also includes an optimization branch when a new revision is not considered to contain changes directly relevant to the Application. This is why version, optimization settings, and real status must be verified during deep analysis. [alreadyAttemptedSync](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/appcontroller.go).

Do not build a script concluding auto-sync decisions solely from comparing two SHA strings and use it in place of the controller's messages.

## 6. Distinguishing auto-sync of new inputs, self-heal, and retry

Three processes can appear close together yet answer three needs:

| Mechanism | Typical scenario |
|---|---|
| Auto-sync of new inputs | Desired changes per tracked source/configuration |
| Self-heal | Live drifts after a successful deployment of the same inputs |
| Retry | Retries failed steps per operation policy |

Example:

```text
10:00  A + P1 deployed successfully
10:05  Someone edits live to L2
10:06  Desired is still A + P1
```

If self-heal is off, do not wait for an auto-fixing operation simply because OutOfSync appears in this scenario. If a new input triggers another sync, processed resources can still be brought back to desired.

### `selfHeal: false` is not a promise to keep all live edits

```text
10:10  Source changes to B + P1, creating new desired
10:11  Auto-sync B + P1 runs per selected scope
```

Prior live edits can be overwritten during the new deployment. This is especially important to remember with multi-source Applications: a change in one source can trigger a sync affecting resources from another source.

### Retries must be read inside the operation

When an operation is waiting for its next attempt, the absence of a brand-new operation is not inherently abnormal. Read retry count, message, and timestamps before concluding the controller is not retrying.

The `retry.refresh` policy also allows fetching a new revision during retries as supported by Argo CD. Therefore, when investigating retries, record the actual revision used in the current state rather than assuming every attempt stays on the initial revision.

## 7. Loop prevention is not a "deployed once, never deploy again" history rule

A flawed deduction is finding SHA A in history and concluding every return to A is blocked.

Example:

```text
Run 1: A + P1 → succeeded
Run 2: B + P1 → succeeded
New intent: return to A + P1 content
```

The most recent execution reflects B + P1. A change intending to return desired to earlier content is evaluated against the current state and the most recent run, not merely whether A appeared earlier in history.

Similarly, a Git revert usually creates a new commit containing the reverse diff. "Same content as before" and "same commit SHA" are not identical facts.

### Manual sync has its own control scope

Operators can send an appropriate manual sync request to handle an investigated situation. The CLI provides revision, scope, retry, and sync strategy options that must be reviewed per specific action. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Do not create meaningless commits, add random parameters, or use force just to alter the attempt identifier. Fix the root cause or request an intentional, explainable action.

## 8. When does a new revision not yet create a new sync?

Common situations:

| Change | Why there might be no new operation yet |
|---|---|
| Commit edits only docs | Desired state unchanged |
| Values edit a field overridden by parameters | Render output unchanged |
| Commit on another branch | Application does not track that content |
| Application pins an old SHA | Source intent not updated |
| Argo CD has not read new revision | Observation/cache/source read timing needs checking |
| Render failed | No valid desired state to compare |
| Another operation running | System cannot be treated as idle |
| Policy or window disallows | Execution conditions not met |

These examples show "new commit exists" is repository-level information. To understand deployment behavior, connect it to the revision Argo CD is reading and the manifests the Application actually generates.

### Health degrades while configuration still matches

A Pod failing due to a dependency or an issue in an external cluster service does not necessarily create a desired/live discrepancy. Health status must be investigated by root cause; auto-sync is not a machine that restarts every workload whenever it sees red.

## 9. With multiple sources, record the full revision set and corresponding configuration

Multi-source Applications must be described by source/revision pairs:

```text
Source chart:  chart version 3.2.1 + Helm config
Source values: Git SHA V1
Source extra:  Git SHA M1
```

When values change from V1 to V2, the chart version may stay the same while desired has changed. Looking only at the chart version can make an operator miss the exact input that changed deployment.

Argo CD supports combining multiple sources in one Application; source configs and revisions must be read according to their corresponding list positions. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Illustrative log table:

| Run | Chart | Values | Extra manifests | What changed |
|---|---|---|---|---|
| 1 | 3.2.1 | V1 | M1 | Initial state |
| 2 | 3.2.1 | V2 | M1 | Environment config |
| 3 | 3.2.2 | V2 | M1 | Chart source |
| 4 | 3.2.2 | V2 | M2 | Extra resource |

Each row also needs related parameters/overrides. Do not reorder revision sets and break the mapping between values and the source they belong to.

## 10. Reading evidence in the right locations

Data regions to cross-check:

| Location | Role during investigation |
|---|---|
| `spec.source` or `spec.sources` | Current source intent and configuration |
| `status.sync.revision` or `status.sync.revisions` | Revision of current comparison result |
| `status.sync.status` | Whether desired/live match or differ |
| `status.conditions` | Current errors/warnings |
| `status.operationState.phase/message` | Retained operation progress or result |
| `status.operationState.syncResult` | Revision, sources, and outcome of execution |
| `status.history` | Deployments still retained in history |

Read commands:

```bash
argocd app get catalog-staging --refresh --show-operation
argocd app get catalog-staging -o yaml
argocd app history catalog-staging
```

`app get` supports operation details and structured output; use them to cross-check instead of parsing a single terminal column. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

PowerShell example:

```powershell
$appState = argocd app get catalog-staging -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Application' }
$appState.spec.source
$appState.status.sync
$appState.status.operationState |
    Select-Object phase, startedAt, finishedAt, message
$appState.status.operationState.syncResult
```

With multiple sources, read the corresponding `sources/revisions`. A missing field is not by itself proof something was never deployed; verify what data and operations are retained.

History helps trace deployments but should not be treated as a complete audit log of every failed attempt or every action. [argocd app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/).

## 11. Helm lab: same SHA changing parameters, then changing revision

The lab uses a ConfigMap, a chart in Git, and a standalone Application. The `gitops-input-lab` namespace already exists. The Application file is managed outside the chart directory so Application inputs can be changed while keeping the workload SHA fixed.

### 11.1. Create the chart at revision A

Structure:

```text
labs/revision-input/
  Chart.yaml
  values.yaml
  templates/configmap.yaml
```

`Chart.yaml`:

```yaml
apiVersion: v2
name: revision-input
version: 0.1.0
type: application
```

`values.yaml`:

```yaml
message: default-from-git
```

`templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: revision-input-demo
  namespace: {{ .Release.Namespace }}
data:
  message: {{ .Values.message | quote }}
  schema: lab-v1
```

Commit, push, and record real SHA A.

### 11.2. Deploy A with parameter `first`

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: revision-input-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: REPLACE_WITH_SHA_A
    path: labs/revision-input
    helm:
      parameters:
        - name: message
          value: first
          forceString: true
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-input-lab
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: false
      allowEmpty: false
```

Replace repository/SHA with real sources, verify project/permissions/version, and apply per the lab workflow. Observe auto-sync:

```bash
argocd app get revision-input-lab --refresh --show-operation
kubectl get configmap revision-input-demo -n gitops-input-lab -o yaml
```

Proceed only when the operation succeeds, ConfigMap has `message: first`, and the executed revision matches A.

### 11.3. Keep A, change parameter to `second`

Edit the Application's owning source:

```diff
         - name: message
-          value: first
+          value: second
```

Keep `targetRevision` at A. Apply the change per the lab model, then read operation, sync result, and ConfigMap.

Result to explain: desired changed even though the source commit stayed the same. Record the new operation timestamp, revision A, and parameter `second` used. Do not issue a manual sync command during this auto-sync observation run.

### 11.4. Create drift at the same A and parameter `second`

In the isolated lab, run a command to edit the ConfigMap:

```bash
kubectl edit configmap revision-input-demo -n gitops-input-lab
```

Change only `data.message` to `live-edit`, without editing sources or tracking metadata. Refresh observation:

```bash
argocd app get revision-input-lab --refresh --show-operation
```

Desired remains A with parameter `second`. Because the previous attempt succeeded and self-heal is off, record OutOfSync status along with no new auto-fixing operation for this case. If another actor intervenes, identify it before interpreting results.

### 11.5. Revision B with a real manifest change

In the chart, change `schema: lab-v1` to `schema: lab-v2`, commit, and record SHA B. Update the Application to B, keep parameter `second`, and apply the Application's owning source.

Monitor auto-sync and live data:

```bash
argocd app get revision-input-lab --refresh --show-operation
kubectl get configmap revision-input-demo -n gitops-input-lab -o yaml
```

Expected results to verify are `schema: lab-v2` and `message: second`. The earlier live edit may be overwritten back to desired during sync B even though self-heal remains disabled.

### 11.6. Revision C where render output does not change

After B succeeds, edit the default in `values.yaml` to another value, for example:

```yaml
message: another-default
```

Commit as C, update the Application to C while keeping parameter `message: second`. Read manifests/diff and observe status.

Because the parameter still determines the final value in this example, desired may remain unchanged. If the Application stays Synced with no new operation, explain this via the render output rather than assuming Argo CD missed C.

Compare comparison revision C against revision B in the most recent operation. Two differing values can be completely reasonable when content does not need reapplying.

## 12. Practice table for reasoning from evidence

| Fact | Conclusion to avoid | Appropriate interpretation |
|---|---|---|
| Same SHA, different `valuesObject` | "No new deploy possible" | Render can differ due to source configuration |
| New SHA, app still Synced | "Auto-sync is broken" | Check whether desired differs from live |
| Same input, prior run failed | "Enabling selfHeal retries forever" | Read retry settings and specific error result |
| Live edit persists while selfHeal off | "It will survive every deploy" | Syncing new inputs can overwrite it |
| SHA previously appeared in history | "Cannot return to that SHA" | Check most recent attempt, current desired, and action |
| Multiple refreshes yield no operation | "Cache must be stuck" | Check loop-prevention rules and messages |
| Chart version unchanged | "Application has no new inputs" | Read values/extra sources |
| History shows a successful release | "Most recent attempt also succeeded" | Read current operation state |

These conclusions must be tied to the exact Application, namespace, instance, and timestamp. Two environments with the same chart name or commit can still have different parameters and outcomes.

## 13. Handling when the current input previously failed

A useful troubleshooting workflow:

1. Read current revision and sources.
2. Read inputs and message of the most recent operation.
3. Determine whether the operation is retrying, ended in failure, or never actually started.
4. Locate the specific resource/hook and failure cause.
5. Fix the source, permissions, or dependency per the cause.
6. Choose an appropriate retry/re-run mechanism and monitor it as an accountable execution.

Merely changing retry options or toggling policy does not by default make them a new source version forcing the controller to replay the same error. Check the rules of the running version alongside the operation message.

Do not edit status directly or delete operation traces to make the controller look as though it never tried. That state is evidence for investigation and handover.

## 14. Completing analysis with an explainable chain

A good report connects four milestones: which source the Application is selecting, which configuration generates desired state, how desired differs from live, and how the prior execution affects the current decision.

When keeping revisions alongside parameters and operation outcomes in the same context, you can explain both why a sync ran and why one has not run yet. That keeps GitOps automation predictable and traceable, instead of relying on the assumption that every commit must create a new deployment.
