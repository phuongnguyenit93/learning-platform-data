# Connecting Health with Waves, Hooks, and Wait Conditions in Deployment Workflows

In Argo CD, application order is only part of the deployment workflow. Sending a resource to Kubernetes does not guarantee it is ready for the next step to use. Health, sync waves, and hooks together determine when an operation may advance, what conditions it waits on, and how it must finish on failure.

This lesson belongs to the **Application Health** chapter of module **DEVOPS_ARGO_CD**, focusing on designing meaningful wait steps and avoiding dependency cycles. You will connect phases with waves, use health as a convergence gate, and build a lab workflow with pre-sync checks, a main workload, and post-deployment verification.

## 1. Three questions for reading a deployment step

| Concept | Question it answers | Example |
|---|---|---|
| Phase | Which stage of the operation does this step belong to? | `PreSync`, `Sync`, `PostSync` |
| Wave | Within the same stage, which ordering group runs first? | `-1`, `0`, `1` |
| Completion/health condition | Are criteria met for the next step to proceed? | Job completes, Deployment converges, CR reports Ready |

A wave annotation does not create a business check by itself. A health check does not automatically construct a full dependency graph either. The design must express both ordering and readiness conditions across dependent steps.

Example intent:

```text
Verify prerequisites exist
    → apply baseline configuration
    → deploy workload and wait for convergence
    → run verification step through Service
    → record operation outcome
```

## 2. Phase is evaluated before wave

Commonly used deployment phases:

| Phase | Common purpose |
|---|---|
| `PreSync` | Hook for checks or prep before applying main resources |
| `Sync` | Application resources and hooks in the main deployment stage |
| `PostSync` | Verification after required sync and health criteria are met |
| `SyncFail` | Hook handling failed operation cleanup/notification |

Resources without hook annotations belong to the main sync flow. `Skip` indicates a resource is excluded from that sync mechanism; Application deletion hooks have their own lifecycle outside this lesson's main release flow.

Argo CD orders by phase first, then wave, then criteria such as kind and name. Lower waves are processed before higher waves within the same phase. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Therefore:

```text
PreSync, wave 10
    still runs before
Sync, wave -100
```

Lowering the wave on a regular Secret will not move it ahead of a PreSync Job because the two sit in different phases. This is a common reason an initial bootstrap fails while re-syncing in an environment with pre-existing resources seems to work.

## 3. Waves group order; health gates progression

Declaring a wave on a resource:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
```

The annotation value is a string representing an integer. Numbers do not need to be consecutive; pick intervals clear enough for readers to understand dependencies.

An illustrative design within the Sync phase:

| Wave | Resource | Condition required by consumers |
|---|---|---|
| `-1` | ConfigMap configuration | Configuration data present as declared |
| `0` | Deployment | Workload converged per health check |
| `1` | Dependent resource or step | Previous step conditions met |

If a resource in an earlier wave is not yet healthy per the criteria used by the operation, later waves may wait before processing. Do not treat waves like sending requests separated by a fixed sleep interval.

Argo CD includes a delay between waves to give other controllers time to react; this setting does not replace application readiness checks. Do not increase wave delay to mask a misconfigured health check contract.

### Resources without health checks do not become dependency checks

A ConfigMap existing does not prove a server loaded the config. A Custom Resource being applied does not guarantee its operator finished provisioning the backend system unless suitable health logic exists.

When you need to "wait until the database is truly ready," identify the status/condition or verification step reflecting that requirement. Do not place a CR in a negative wave and assume external resources are ready.

## 4. Hook Job completion differs from long-running services

Jobs fit finite tasks: checks, bounded migrations, or smoke tests. A Job's Pod may be Running while the hook has not finished; completion or failure status of the work is required.

Hook example:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: release-check
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "0"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: registry.example.com/platform/release-check:1.0.0
          args: ["check-prerequisites"]
```

The image and command interface represent an illustrative contract; replace with your team's real tooling. The command must exit with a code matching the check result; a script that logs an error and exits `0` feeds false evidence to both the Job and Argo CD.

Kubernetes Jobs have their own retry and deadline mechanics. `backoffLimit` controls retry limits; `activeDeadlineSeconds` bounds Job execution time in Kubernetes. [Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

Hooks must be idempotent. Re-syncing or retrying must not cause uncontrolled side effects such as applying a migration twice, sending duplicate transactions, or deleting extra data.

## 5. PostSync has entry conditions, not a dumping ground for late tasks

PostSync runs only after sync and health conditions required by the deployment flow are satisfied. It suits verifying the app after the workload is ready per Argo CD health.

A valid dependency:

```text
Deployment reaches health
    → PostSync calls verification API
```

A dependency cycle to avoid:

```mermaid
flowchart LR
    A[Deployment waits on data to become Ready] --> B[PostSync creates data]
    B --> C[PostSync waits for Deployment Healthy before running]
    C --> A
```

If data is a prerequisite for readiness, data creation must be designed earlier or in the proper flow. Putting it in PostSync makes the operation wait on a condition that only the blocked step can produce.

Likewise, a PreSync Job cannot rely on a Service created during Sync on initial install. A lower wave number on the Service cannot cross phase boundaries.

## 6. Map dependencies before assigning wave numbers

Consider listing each step in a table:

| Step | What is needed first? | Completion criteria | What if it fails? |
|---|---|---|---|
| Preflight | Credentials and infra exist | Explicit check result | Stop before main rollout |
| Baseline config | Valid rendered source | Right resources observable | Fix source or permissions |
| Workload | Required Config/Secret and dependencies | Rollout/health for right generation | Inspect Pods/controller |
| Smoke test | Target access path exists | Expected response and version | Record operation error, follow runbook |

Assign phases and waves afterward. Steps with no real dependency can share a group; numbering every single resource into a long chain adds coupling without clear value.

Every edge in the graph should have an observable reason: "B needs A Available" beats "A usually takes 20 seconds." Bounded timeouts remain necessary, though they never replace conditions.

## 7. Health checks form the gate contract

Argo CD evaluates health by resource kind and configured custom health rules. For CRDs, logic must rely on operator-published status and distinguish current configuration state from stale state, e.g., via `observedGeneration` when supported by the contract. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Two dangerous deviations:

- **Reporting healthy too early:** downstream steps start before dependencies are ready.
- **Never reporting healthy despite meeting requirements:** downstream waves/hooks block indefinitely or time out.

Do not force a health check to always return Healthy just to unblock an operation. If a controller cannot provide suitable signals, design an explicit gate or verification step.

With app-of-apps, child Applications are resources inside the parent Application. Wave annotations on child Applications do not guarantee the parent understands inner workload health unless health checks for the Application CR are properly configured. Cross-application orchestration designs must verify that contract rather than relying on wave numbers alone.

## 8. Bounded timeouts at each layer

| Limit | What it controls | What to clarify on expiration |
|---|---|---|
| Single check request timeout | One HTTP/API call | What failed, and is a retry appropriate? |
| Job deadline and retries | Hook task in Kubernetes | Has Job Failed, any Pods left, what side effects occurred? |
| Workload progress deadline | Controller reporting rollout progress | Which step stalled workload progress? |
| Wait command timeout | Client or pipeline | Client stopped waiting; what is current operation/resource state? |

A CLI timeout does not mean cluster Jobs or external changes were halted or rolled back. Runbooks must verify actual task state before retrying.

A wait command can specify explicit conditions:

```bash
argocd app wait wave-health-lab --sync --health --operation --timeout 300
```

This command does not replace internal Job deadlines or request retry logic. Use finite timeouts so pipelines exit for clear reasons and operators receive actionable evidence. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

## 9. Hook lifecycle and preserving failure evidence

For fixed-name hooks, a policy like:

```yaml
argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
```

manages resources across runs and cleans up on success. Cleanup policies must be designed alongside log retention. Once a hook is deleted, on-call engineers still need a way to look up what happened.

Avoid combining multiple independent cleaners with overly short TTLs before testing the full operation. Argo CD must observe the hook's result to decide the next step; prematurely vanishing resources make evaluation confusing.

Supporting resources like ServiceAccounts or ConfigMaps have no task completion state like Jobs. If a hook needs them across multiple runs, managing them as regular stable resources can be clearer than poorly understood hook cleanup.

### A failing hook does not mean auto-rollback

A failing PostSync smoke test can fail the operation while the new workload has already been applied and remains running. Recording an operation error does not reverse images, schema changes, or prior side effects.

Release plans must define the next step: roll forward, revert configuration to a known-good state, or remediate data per runbook. Never equate "Job failed" with "cluster returned to its old state."

## 10. Lab: deployment with three phases and multiple waves

This lab uses only public data and a test HTTP server. Pre-create namespace `gitops-wave-lab` via your environment's platform mechanism, because the PreSync Job needs that namespace from the start.

Assume the repository holds directory `labs/wave-health` with the following manifests. Illustrative image tags may be replaced with permitted internal artifacts; pin digests if your workflow requires strict reproducibility.

### 10.1. PreSync ordering mock check

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: wave-preflight
  namespace: gitops-wave-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "0"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 30
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: preflight
          image: busybox:stable
          command: ["sh", "-c", "echo lab-preflight; sleep 3; exit 0"]
```

This is a mock step to observe phases, not a real business prerequisite check. In real environments, replace it with conditional checks and clear outputs.

### 10.2. ConfigMap in negative wave

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: wave-web-content
  namespace: gitops-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
data:
  index.html: |
    wave-lab-v1
```

With no hook annotation, this belongs to the Sync phase. Wave `-1` ensures it is processed before the workload in the same phase.

### 10.3. Deployment in wave 0

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: wave-web
  namespace: gitops-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  replicas: 1
  progressDeadlineSeconds: 120
  selector:
    matchLabels:
      app: wave-web
  template:
    metadata:
      labels:
        app: wave-web
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
          volumeMounts:
            - name: content
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: content
          configMap:
            name: wave-web-content
```

Readiness hits the container's own endpoint directly rather than depending on the Service created in a later wave. This avoids making a health prerequisite rely on a step not yet processed.

### 10.4. Service in wave 1

```yaml
apiVersion: v1
kind: Service
metadata:
  name: wave-web
  namespace: gitops-wave-lab
  annotations:
    argocd.argoproj.io/sync-wave: "1"
spec:
  selector:
    app: wave-web
  ports:
    - port: 80
      targetPort: http
```

In this example, placing the Service after the Deployment lets you observe the gate between two waves. A production design may place the Service earlier if real dependencies require it and no wait cycle occurs.

### 10.5. PostSync checking content through Service

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: wave-smoke
  namespace: gitops-wave-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/sync-wave: "-5"
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: smoke
          image: busybox:stable
          command:
            - sh
            - -c
            - wget -T 5 -qO- http://wave-web/ | grep -qx 'wave-lab-v1'
```

Wave `-5` on this Job does not pull it ahead of the Sync phase. It remains PostSync and executes only after that phase's conditions pass. The check validates served content through the Service, going beyond merely knowing the container is Running.

This uses an internal cluster path inside the lab; it does not verify public DNS, TLS, or ingress. Add checks from consumer vantage points if your deployment target requires those layers.

### 10.6. Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: wave-health-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/wave-health
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-wave-lab
```

Replace the URL with your real repository, ensure appropriate source/project/cluster permissions, and verify the namespace is prepared. Leave automated sync off in this lab so you can observe each transition intentionally.

## 11. Observing a successful run

After creating the Application per lab workflow:

```bash
argocd app get wave-health-lab --refresh
argocd app diff wave-health-lab
argocd app sync wave-health-lab
```

While the operation runs, use the UI or another read session:

```bash
argocd app get wave-health-lab
kubectl get jobs -n gitops-wave-lab
kubectl get deployment wave-web -n gitops-wave-lab -o yaml
kubectl get pods -n gitops-wave-lab
kubectl get service wave-web -n gitops-wave-lab
```

Record the evidenced sequence: preflight finished, ConfigMap present, Deployment reached health, Service present, smoke test returned expected output. Succeeded hooks may already be cleaned up per policy; prepare log collection if detailed history is needed.

Do not merely read creation timestamps of remaining resources to infer the entire order. Reused or deleted resources can leave the final snapshot missing intermediate steps you need to prove.

## 12. Controlled failure tests to understand wait conditions

Run each scenario individually in the lab Git repo and revert before moving to the next.

| Experiment | Expected observation | Lesson |
|---|---|---|
| Change preflight `exit 0` to `exit 1` | Hook fails; main steps are not released as a successful full sync | PreSync acts as a gate before main sync |
| Change Deployment readiness to missing path | Deployment fails to reach health; later Service wave may wait | Unhealthy earlier wave can block progression |
| Change Service selector to nonexistent Pod label | Workload can be healthy while PostSync request fails | Smoke test additionally measures serving path |
| Smoke test expects wrong content | Job fails after workload was already deployed | Failed operation does not mean auto-rollback |
| Preflight exceeds Job deadline | Job hits a clear failure bound | Wait conditions must be finite and diagnosable |

During the broken-readiness test, do not assume the old Service disappears: if the Service already existed from a prior sync, it may still remain. Distinguish newly applied resources in an operation from resources carried over from prior state.

Similarly, a failing PreSync during an upgrade does not delete the running workload of the previous version. Halting a new deployment and the state of an existing service are two separate questions.

## 13. Diagnosing a stalled operation

Recommended investigation order:

1. Read the operation message to see which phase, resource, or hook is waiting.
2. Identify that resource's wave and any dependent steps not yet reached.
3. Read health/conditions matching the current generation of the waiting resource.
4. For Jobs, inspect Pods, events, logs, deadlines, and retry counts.
5. For workloads, inspect rollouts, readiness, scheduling, and dependencies.
6. Re-draw dependencies if a prerequisite provider sits in a later phase or wave.
7. Fix the declared source or broken component, then retry per runbook.

Illustrative read commands:

```bash
kubectl describe job wave-preflight -n gitops-wave-lab
kubectl logs job/wave-preflight -n gitops-wave-lab
kubectl describe deployment wave-web -n gitops-wave-lab
kubectl logs job/wave-smoke -n gitops-wave-lab
kubectl get events -n gitops-wave-lab --sort-by=.metadata.creationTimestamp
```

If a Job was cleaned up, no resource remains to read logs from directly; rely on collected evidence or a proper logging system. Do not skip health or attach `Skip` just to break out of a wait without assessing the skipped work.

## 14. Boundaries to keep in mind

### Full sync, selective sync, and optimizing by syncing only OutOfSync resources

Hooks do not run during selective sync as documented. If a release depends on migration or smoke hooks, workflows selecting individual resources to sync must be evaluated explicitly instead of treating them as equivalent to a full sync.

`ApplyOutOfSyncOnly` is a sync option distinct from manually picking individual resources; current documentation notes hooks still run under this optimization. Check your exact version and workflow before building gates on assumptions. [Apply Resources OutOfSync Only](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#apply-resources-outofsync-only).

### Multiple Applications do not automatically share one wave scheduler

Waves on resources within one Application do not create global transactions or ordering across separate Applications. When cross-application dependencies are needed, pick an appropriate orchestration model and verify health at the orchestrated layer.

### Helm hooks must be mapped properly

Charts with Helm hooks can be mapped by Argo CD to corresponding phases, though sync-cycle semantics differ from the full Helm release lifecycle. When an app also uses Argo CD hooks, review interaction rules with Helm hooks in your running version; do not mix both mechanisms assuming every hook keeps behaving identically. [Helm Hooks](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-hooks).

## 15. Criteria for an operable wait workflow

A good workflow states clearly what each step waits on, what condition it checks, whether that condition belongs to the current config, the maximum wait duration, and where failure evidence lives. It must also document what side effects occurred if the operation fails or stops.

Health provides the convergence signal, waves organize order inside a phase, and hooks attach tasks to operation milestones. When all three reflect real dependencies, Argo CD stops at the right failure point and operators can explain why the next step did not run.
