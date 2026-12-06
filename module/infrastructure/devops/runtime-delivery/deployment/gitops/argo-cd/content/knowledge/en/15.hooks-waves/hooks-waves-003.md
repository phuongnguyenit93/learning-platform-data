# Ordering Resources with the sync-wave Annotation

Sync waves divide the resources of a deployment into ordered groups. This annotation expresses that one group of configurations or workloads should be processed before another, while giving operators a clear place to inspect when an operation is waiting.

A useful wave plan must describe dependencies and step-transition conditions. Simply assigning numbers to every file does not create a reliable deployment workflow.

This lesson belongs to the **Hooks and waves** chapter of the **DEVOPS_ARGO_CD** module, focusing on designing, declaring, and verifying resource ordering within a Kubernetes Application delivered via GitOps with Argo CD.

## 1. Identify Dependencies Before Choosing Numbers

Suppose an application has configuration, an API, and a component that depends on the API. You can start with a needs diagram:

```mermaid
flowchart LR
    A[Base configuration] --> B[API and rollout conditions]
    B --> C[Component requiring ready API]
```

Then ask questions about each arrow:

| Downstream group | What does it need from the upstream group? | What evidence is sufficient? |
|---|---|---|
| API | Configuration provided with the right name/values | Config resource present, workload references it properly |
| Dependent component | API ready according to contract | Readiness/health or appropriate check |
| Post-deployment task | Release met criteria | Concrete check result |

If the API simply retries connections during startup, you may not need multiple waves. If a step truly must wait, identify the wait signal rather than picking a larger number.

### One Wave per Meaningful Boundary

Do not create a separate wave for every single object just to impose a total ordering on the list. That makes the plan verbose, increases group-transition overhead, and obscures the important boundaries.

Independent resources can belong to the same group. Groups that must wait should have a reason that others can explain from the manifests and runbooks.

## 2. Annotation Syntax and Default Value

Example ConfigMap at wave -10:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
data:
  environment: staging
```

The annotation goes in the metadata of the resource that Argo CD processes. The value is an integer represented as a string.

| Value | Meaning within the same phase |
|---|---|
| `"-20"` | Before `"-10"` |
| `"-10"` | Before `"0"` |
| `"0"` | Normal default group |
| `"10"` | After `"0"` |
| `"20"` | After `"10"` |

Regular resources and hooks without a wave assignment are placed in wave 0. Numbers do not need to be contiguous; gaps allow adding groups later. Wave 20 does not mean waiting 20 seconds. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

For sources with Helm hooks/weights, verify the mapping and final rendered output. The wave-reading mechanism handles integer annotations and related weight paths. [Reading sync waves](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/syncwaves/waves.go).

### Avoid Confusing Values

Do not use `first`, `1.5`, or duration strings like `10s`. Declare explicit integers and review the rendered manifests.

Quoting the annotation value also prevents type confusion when YAML tools parse the input.

## 3. Wave Is Part of Ordering, Not the Entire Order

Nominal sorting model:

```text
phase → wave → kind → name
```

Lower waves are evaluated first within the same phase. Regular resources belong to Sync; a PreSync hook still precedes the Sync stage even if its wave is numerically larger.

After phase and wave, the engine sorts by kind and name, and also performs special dependency handling such as Namespace or CRD. Do not use kind/name as a contract that the first resource is ready to serve the next. [Task sorting and dependencies](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_tasks.go).

Example:

| Resource | Phase | Wave |
|---|---|---|
| Preparation Job | PreSync | 50 |
| ConfigMap | Sync | -20 |
| Deployment | Sync | 0 |
| Verification Job | PostSync | -50 |

Phase order still applies before comparing waves. Do not lower a ConfigMap's wave to try to supply a dependency for PreSync if that dependency still lives in Sync.

### Same Wave Does Not Guarantee Per-Object Waiting

If a Service, Deployment, and Job are all in wave 0, names `a-service` and `z-job` do not prove the Job runs only after the endpoint has a ready backend.

Each resource has its own controller and progress. When one group must wait for another, express that boundary with appropriate waves/phases and observable readiness conditions.

## 4. Wave Transitions Are Tied to Resource State

Argo CD does not treat apply as a fire-and-forget sequence of API write requests. In a multi-step plan, the state of earlier tasks affects advancing to later groups.

How to read a running operation:

```text
Previous group not yet applied   → investigate apply/permissions/schema
Previous group applied, waiting  → investigate health or running tasks
Previous group failed            → read root cause before considering later groups
```

In the sync engine, tasks can be updated based on health or hook results before proceeding. Resources without a health assessment do not provide the same kind of gate as a Deployment or Job. [Sync task processing loop](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

### Choose Signals That Match the Dependency

| Previous step type | Signal to understand |
|---|---|
| Deployment | Rollout/availability per assessed health |
| Job | Did the task complete or fail? |
| Custom resource | Status/conditions and health check for that kind |
| ConfigMap/Secret | Object presence does not mean an external system has consumed it |
| Service | Object presence alone does not prove business requests succeed |

A custom resource reporting Ready too early can let the workflow proceed before the desired point. A health check stuck in Progressing can prevent subsequent groups from ever being processed.

Verify the health contract of the controller in use. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

## 5. Number Conventions Should Express Responsibility Groups

Example convention for a specific Application:

| Wave | Group | Reason |
|---|---|---|
| -20 | Base configuration managed by the app | Supplies required inputs |
| -10 | Foundational component with clear Ready condition | Subsequent resources depend on it |
| 0 | Main workload | Primary rollout milestone |
| 10 | Post-rollout dependent resources | Documented dependency |

This is an organizational suggestion, not an official Argo CD wave standard. Another team might choose 0, 1, 2 or a different scheme if it is clearer.

During review, there should be an explanation sentence for each boundary:

```text
"Wave 10 must wait for the Deployment in wave 0 because this component only starts
once the API meets its defined readiness condition."
```

The explanation must match the real mechanism. If you put in a dummy readiness probe that always succeeds, the wave boundary does not prove the business dependency was satisfied.

### Avoid Circular Dependencies

Example:

```text
Deployment wave 0 becomes Ready only when ConfigMap wave 10 is created
ConfigMap wave 10 waits for Deployment wave 0 to be Ready
```

This plan cannot advance on its own as intended. Fix the dependency or resource grouping; do not raise the ConfigMap's wave from 10 to 100.

## 6. Place Annotations on the Directly Managed Resource

For a Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  # Full Deployment configuration for the application
```

If you put the annotation only inside `spec.template.metadata.annotations`, that annotation belongs to the Pod template and does not set the wave of the Deployment that Argo CD directly applies.

For a custom resource, the wave goes on the custom resource's metadata. Child resources created by an operator do not automatically become independent wave tasks in the Application.

### Filename Order Does Not Replace Annotations

```text
00-config.yaml
10-deployment.yaml
20-other.yaml
```

Filenames help humans read the repository, but they are not a dependency plan executed by the engine in directory-read order.

Likewise, document position inside a multi-document YAML file does not express a wait condition between those resources.

## 7. When Helm or Kustomize Generates Manifests

The goal is for the annotation to be present accurately on the final resource. Example Helm template:

```yaml
metadata:
  name: catalog-api
  annotations:
    argocd.argoproj.io/sync-wave: {{ .Values.delivery.wave | quote }}
```

Illustrative values:

```yaml
delivery:
  wave: "0"
```

Verify that no chart logic or other override changes the value.

Example Kustomize patch targeting the exact resource:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
patches:
  - target:
      group: apps
      version: v1
      kind: Deployment
      name: catalog-api
    patch: |-
      - op: add
        path: /metadata/annotations
        value:
          argocd.argoproj.io/sync-wave: "0"
```

This illustrative patch assumes the Deployment does not already have annotations to preserve at that path. If annotations already exist, add the specific key using an appropriate patch operation to avoid unintentionally replacing the entire map.

### Do Not Apply a Common Wave That Erases Groupings

If a generator/commonAnnotations config applies the same wave to every resource, distinct groups can collapse onto the same number. Review the final rendered manifests rather than looking only at a single intended patch.

Rendering tools and options must match your Argo CD environment. [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/), [Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

## 8. Respect Application and Operation Scope

Waves orchestrate tasks within the executing scope. They do not establish a global clock across all Applications in the cluster.

```text
App A / wave 0
App B / wave 10
```

Those two numbers do not make App B automatically wait for App A. If a parent layer manages child Applications, you must identify which resources and health the parent sees, along with the associated orchestration mechanism.

### Selecting a Subset Can Skip Needed Steps

A selective sync by resource can affect only the selected subset, and has distinct semantics regarding hooks/history. Do not treat it as running the same whole-Application plan while skipping "unimportant" things. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

If you use an option that filters applies by diff, the number of apply tasks can also differ from reapplying all objects. When investigating ordering, document the exact options and resource scope of the operation.

### Adding a Wave Does Not Automatically Trigger an Operation

A new annotation is a configuration change. It must reach the effective manifests/deployment path and an appropriate operation to take effect.

Do not treat a locally saved YAML line as proof that live ordering changed. Check the revision and the operation that subsequently ran.

## 9. Consider Resource Decommissioning Order as Well

A plan that applies in ascending wave order by group does not mean pruning deletes in ascending order. Argo CD documentation notes that wave order is reversed during prune, so higher-wave resources are processed for deletion before lower-wave ones within the applicable scope.

Example dependency design:

```text
Base config wave -10 → workload wave 0 → consumer wave 10
```

During teardown, evaluate so the consumer is processed before the component it depends on. You still must verify prune scope, options, finalizers, and resources outside the Application.

### Wave Is Not Deletion Permission

Allowing pruning is a separate decision. Do not enable prune just to observe an annotation, and do not assume negative waves protect a resource from deletion.

If the plan includes Namespaces, PVCs, or custom resources managing off-cluster assets, deletion impact must be explicitly described. Choosing an order does not replace data recovery capability.

## 10. Reviewing the Plan Before Syncing

A short review checklist:

| Question | Evidence |
|---|---|
| Which resources have custom waves? | Rendered manifests |
| Are all in the same phase or are there hooks? | Hook annotations on resources |
| What are the dependency boundaries? | Description of needs and Ready/Complete conditions |
| Do dependencies already exist at the right version? | Live state, provider source, and revision |
| Are there resources in other namespaces? | Full identity after rendering |
| Are there any wait cycles? | Dependency diagram |
| What scope will the operation run with? | Sync request and options |
| Are there prune or lifecycle effects to consider? | List of deletion candidates |

Inspection commands:

```bash
argocd app manifests wave-order-lab
argocd app diff wave-order-lab
argocd app get wave-order-lab --refresh --show-operation
```

If you need to pin the source, use the corresponding revision when inspecting manifests/diff and requesting sync. For multi-source Applications, keep the complete set of revisions and their mapping to each source.

## 11. Lab: A Later Wave Waits for Deployment Readiness

The lab uses an existing `gitops-wave-order-lab` namespace, a dedicated repository, and an Application that has never deployed the resource names below. The goal is to observe gating via readiness, not to test a real business service.

### 11.1. ConfigMap at Wave -10

In path `labs/wave-order`, create the input ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: wave-gate
  namespace: gitops-wave-order-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
data:
  gate: closed
```

### 11.2. Deployment at Wave 0

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: wave-worker
  namespace: gitops-wave-order-lab
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  replicas: 1
  progressDeadlineSeconds: 300
  selector:
    matchLabels:
      app: wave-worker
  template:
    metadata:
      labels:
        app: wave-worker
    spec:
      automountServiceAccountToken: false
      containers:
        - name: worker
          image: busybox:stable
          command: ["sh", "-c", "while true; do sleep 3600; done"]
          readinessProbe:
            exec:
              command:
                - sh
                - -c
                - test "$(cat /etc/wave-demo/gate)" = open
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 1
          volumeMounts:
            - name: gate-config
              mountPath: /etc/wave-demo
              readOnly: true
      volumes:
        - name: gate-config
          configMap:
            name: wave-gate
```

The simulated probe only succeeds when the gate file contains `open`. Kubernetes uses readiness to indicate whether a Pod is ready to receive traffic per probe configuration; in this lesson, it serves as the signal controlling a lab scenario. [Readiness Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Substitute an allowed image and any Pod settings required by your environment. Do not use this file-checking probe as a template for business criteria in production applications.

### 11.3. ConfigMap at Wave 10

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: wave-after
  namespace: gitops-wave-order-lab
  annotations:
    argocd.argoproj.io/sync-wave: "10"
data:
  stage: after-worker-ready
```

This resource only marks that the later wave has been processed. It does not make the Deployment ready and must not be used as a reverse dependency of the Deployment.

### 11.4. Single-Source Application Without Automated Sync

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: wave-order-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/wave-order
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-wave-order-lab
```

Replace the repository with your real source, verify project/permissions, and create the Application per lab procedure. Commit/push, and record SHA A for the `gate: closed` configuration.

### 11.5. Observing the Wait Point

Review, then trigger sync at A:

```bash
argocd app diff wave-order-lab --revision REPLACE_WITH_SHA_A
argocd app sync wave-order-lab --revision REPLACE_WITH_SHA_A --async
argocd app get wave-order-lab --show-operation
kubectl get configmap wave-gate -n gitops-wave-order-lab -o yaml
kubectl get deployment wave-worker -n gitops-wave-order-lab
kubectl get pods -n gitops-wave-order-lab -l app=wave-worker
kubectl get configmap wave-after -n gitops-wave-order-lab
```

On the first lab run, verify:

- `wave-gate` is present at wave -10.
- The Deployment has been processed at wave 0, but its Pod is not Ready due to the probe.
- `wave-after` at wave 10 has not been created while the preceding step is waiting.
- The operation message explains the wait rather than reporting the later resource as randomly missing.

If the Deployment has image, scheduling, or volume errors, resolve/record those first. To demonstrate the lab gate, the Pod needs to reach a state where the container is running but readiness fails because the file is `closed`.

If waiting continues too long, the rollout deadline may cause the Deployment to be assessed as failed/degraded; this does not automatically advance the later wave.

### 11.6. Fix Desired State and Run a New Sync

Collect evidence of the wait point before making changes. If operation A is still active, request its termination per lab procedure:

```bash
argocd app terminate-op wave-order-lab
argocd app get wave-order-lab --show-operation
```

Keep reading until the operation has ended; do not treat `terminate-op` returning as proof that every Kubernetes controller has stopped. The command controls the Argo CD operation; it does not revert an already applied Deployment. [argocd app terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/).

Edit the ConfigMap source in Git:

```diff
 data:
-  gate: closed
+  gate: open
```

Commit/push as SHA B, then review and sync the new run:

```bash
argocd app diff wave-order-lab --revision REPLACE_WITH_SHA_B
argocd app sync wave-order-lab --revision REPLACE_WITH_SHA_B --async
argocd app get wave-order-lab --show-operation
kubectl get deployment wave-worker -n gitops-wave-order-lab
kubectl get configmap wave-after -n gitops-wave-order-lab -o yaml
```

A ConfigMap mounted as a volume updates inside the Pod over time; `subPath` is not used in this example. Therefore, there is a delay before the file and the next probe execution reflect the new value. [ConfigMaps mounted as volumes](https://kubernetes.io/docs/concepts/configuration/configmap/).

Cross-check revision B, the `gate: open` value, Pod Ready status, Deployment health, and the creation of `wave-after`. Read the final operation result; do not rely solely on the presence of the wave-10 ConfigMap.

### 11.7. Record Conclusions from Both Runs

```text
Run A: wave -10 processed, wave 0 waiting on readiness, wave 10 not reached.
Run B: desired state fixes gate, workload meets condition, wave 10 processed.
```

Include timestamps and revisions. An object remaining from an earlier run does not by itself prove its corresponding wave ran during the new run.

## 12. Investigating When Ordering Differs from Predictions

| Observation | Check first |
|---|---|
| Negative wave still runs after a positive-wave Job | Are they in different hook phases? |
| Every resource looks like it is in the same wave | Did rendering overwrite them with common annotations? |
| Deployment annotation is right, Pod annotation differs | Are you reading the parent resource or the Pod template? |
| Later-wave resource has not appeared | Is the earlier resource waiting on health or already failed? |
| Changing numbers does not resolve it | Is there a circular dependency or broken health check? |
| Two apps do not wait for each other | Are they in the same operation/orchestration layer? |
| Resource exists, but new version has not arrived | Which run created it, and what are its revision/data? |
| Subset sync skipped preparation steps | Did the scope and hook semantics change? |
| A custom resource does not hold the gate | Does the health check reflect the state to wait for? |
| Deletion does not match apply direction | How are prune and propagation being observed? |

When investigating, find the first group that has not met its goal. Later resources may have no error of their own; they simply have not reached their turn to be processed.

### Useful Evidence

```bash
kubectl describe deployment wave-worker -n gitops-wave-order-lab
kubectl describe pod -n gitops-wave-order-lab -l app=wave-worker
kubectl get events -n gitops-wave-order-lab --sort-by=.metadata.creationTimestamp
argocd app get wave-order-lab -o yaml
```

Read messages alongside the full `group/kind/namespace/name` identity. Do not draw conclusions solely from the position of a single line on screen.

## 13. Making Wave Plan Changes Traceable

A PR adjusting waves should state the new dependency and post-change behavior:

```text
Before: consumer was deployed in the same group as API, so it could start
before the API met its readiness condition.
After: consumer is at wave 10, API is at wave 0 with verified health.
```

Attach appropriate evidence: final manifests, wait milestones, rollout outcomes, and failure impact. If moving many resources at once, separate ordering intent changes from workload content changes.

When rolling back a plan, also consider resources already applied. Reverting wave numbers back to previous values does not automatically undo data changes, already-executed Jobs, or already-sent deletion requests.

## 14. Expected Outcomes When Using sync-wave

You should be able to explain why each group is at its position, the condition that allows the next group to start, and the evidence that a resource was processed in the right revision/operation.

`sync-wave` is useful when it expresses observable dependency boundaries. Combining correctly placed annotations, reliable health checks, and clear deployment scopes turns Kubernetes delivery order into a reviewable, operable part of GitOps.
