# Reading Healthy, Progressing, Degraded, Suspended, Missing, and Unknown Statuses

Health in Argo CD is the evaluation result of a resource based on health check logic and the observed Kubernetes data. It helps answer whether a resource has reached its desired operational state, though it does not replace checking diffs, sync results, or application functionality.

This lesson guides you through reading the six health statuses, distinguishing resource status from Application status, and tracing from a high-level label down to concrete evidence. The lab uses Jobs to observe statuses that can be created in a controlled manner without standing up a multi-component system.

Repository names, namespaces, and images in the examples are illustrative. Before running the lab, use an image approved by your environment that includes the tools required by the Job commands.

## 1. Reading health alongside sync and operation

An Application answers three independent questions:

| Axis | Question | Example values |
| --- | --- | --- |
| Sync status | Does the live configuration match the desired state according to comparison rules? | Synced, OutOfSync, Unknown |
| Health status | How is the resource evaluated by the health check? | Healthy, Progressing, Degraded |
| Operation state | What stage is a deployment operation in, and what is its outcome? | Running, Succeeded, Failed, Error |

For example, a Deployment may have received the exact image and replica count from Git while its Pods are not yet ready. Configuration may already match while health remains Progressing or Degraded depending on the rollout state.

Conversely, a workload serving traffic properly may be Healthy yet OutOfSync because Git just selected a new image that has not been deployed yet. Healthy does not mean the latest version in the source is already running.

An Operation Succeeded state is evidence of an operation recorded at that point in time. It does not guarantee the workload will stay healthy afterward. When reading an old operation, cross-check its revision and timestamp against the current state.

## 2. Meaning of the six statuses

| Health | How to interpret when reading | First inspection step |
| --- | --- | --- |
| `Healthy` | Meets the applicable health check criteria | Confirm the correct revision and verify necessary functionality |
| `Progressing` | Has not met healthy criteria yet; still waiting or transitioning | Read the message and look for signs of progress over time |
| `Degraded` | Health check detected a failure condition or exceeded a deadline per resource logic | Look for conditions, events, logs, and workload impact |
| `Suspended` | Resource is paused or suspended as recognized by the health check | Verify whether this state was intentionally requested |
| `Missing` | Expected resource is not present in cluster observations | Verify identity, namespace, apply status, and deletion |
| `Unknown` | Health could not be reliably evaluated, or evaluation failed | Read the message, conditions, health logic, and observed data |

These status codes are defined in [the GitOps engine health status used in Argo CD](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/health/health.go).

This is not a mandatory sequence that every resource must pass through. A new resource may go from Missing to Progressing and then Healthy; a paused resource may transition to Suspended; a failing health check may produce Unknown without passing through Degraded.

Do not infer root cause from the label alone. Two resources both showing Progressing might be waiting on an image pull, waiting on a volume, or waiting for a controller to record observed generation — requiring different remediation steps.

## 3. Healthy means meeting the health check criteria

Argo CD has health checks for many standard Kubernetes resources and supports custom health checks. Each kind has different criteria. See [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

For a Deployment, the logic may consider the generation observed by the controller, updated replicas, replicas still pending termination, and available replicas. For a PVC, the Bound phase is key information. For a Job, success is evaluated by completion, not by keeping a Pod running indefinitely.

Therefore, Healthy should be read as: "the resource meets the currently applied check logic." It does not by itself verify that:

- External users can reach every endpoint.
- Returned data is business-accurate.
- External dependencies are available.
- All performance requirements or SLOs are met.
- No errors exist in resources outside the health aggregation scope.

A Deployment with a proper readiness probe provides a more useful signal than a container that is merely running but not ready to serve. Even so, readiness must be designed around the application's goals rather than becoming an end-to-end test itself.

When release verification is needed, combine health with smoke tests, metrics, and logs as defined by your process.

## 4. Progressing must be read over time

Progressing can be a normal state during a rollout:

~~~text
Controller has not observed the new generation yet
    → New Pod is created
    → Container starts
    → Readiness is met
    → Replicas become available
    → Healthy
~~~

These conditions do not necessarily complete on a fixed schedule. Image pulls, volume attachments, startup probes, and cluster capacity all affect timing.

A message like "waiting for updated replicas to be available" is a clue for investigation. Compare replica counts, conditions, and events at two points in time to tell whether progress is happening or the rollout is stuck.

Progressing does not mean Argo CD is continuously applying manifests. A Kubernetes controller may be working after a single spec change. Repeatedly syncing will not necessarily speed up the rollout.

Distinguish between a wait command timeout and a resource deadline. A CLI command timing out does not automatically mark a Deployment as Degraded. The Deployment may still be Progressing, or it may already have an exceeded-deadline condition according to Kubernetes logic.

## 5. Degraded indicates failure according to resource logic

For a Deployment, when a rollout condition has reason `ProgressDeadlineExceeded`, the health check may evaluate it as Degraded. Before that condition is reached, the same issue of missing ready Pods may still be shown as Progressing. See [Deployment health implementation](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/health/health_deployment.go).

Common causes to investigate:

- Image pull failure or container crash.
- Readiness/startup probe failure.
- Insufficient resources to schedule.
- PVC or dependency not ready.
- Job failure.
- Resource controller recording an error condition.

A Pod label showing `ImagePullBackOff` does not necessarily flip the Deployment label to Degraded at the exact same instant. Deployment health is evaluated from the Deployment object; the controller must update the corresponding rollout status.

Do not simply increase the progress deadline just to delay the label transition when the root cause is a bad image. Examine which condition is actually preventing the resource from reaching its target.

Similarly, a Deployment reporting an exceeded deadline does not mean Kubernetes automatically rolls back the entire application. Recovery procedures and deciding to revert the deployment source are separate work. Refer to [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#failed-deployment).

## 6. Suspended may reflect operational intent

Suspended is typically associated with a paused or suspended resource. For example, a Deployment with `spec.paused: true`, or a Job with `spec.suspend: true` recorded as suspended by the controller in supported versions.

Ask:

1. Who requested the pause or suspension?
2. Is the request in Git or a live direct change?
3. Is this state part of the current deployment plan?
4. What conditions allow resuming?

Suspended does not mean all Pods have stopped or no traffic is being served. Pausing a Deployment rollout differs from scaling replicas to 0. Suspending a Job also has its own semantics defined by the Job controller.

Do not equate disabling auto-sync, an active blocking sync window, or a skip-reconcile annotation with a resource health of Suspended. Those mechanisms control how Argo CD processes an Application; they do not automatically turn workload health into Suspended.

For a Job, the configuration field name is `suspend`. Verify that the controller has recorded the change, rather than only looking at a newly edited line in spec. See [Kubernetes Job suspension](https://kubernetes.io/docs/concepts/workloads/controllers/job/#suspending-a-job).

If the paused state is intentional, document the reason and resume plan. Do not modify a health check to report a paused state as Healthy just to turn a dashboard green.

## 7. Missing is the state of an expected resource

A resource present in desired manifests that does not yet exist in live state may be shown as Missing. For example, a newly created Application that has not been synced yet.

Causes to distinguish:

| Situation | Evidence to look for |
| --- | --- |
| Not yet deployed for the first time | No corresponding apply operation |
| Apply rejected | Validation, policy, or permission error message |
| Resource deleted out-of-band | Events, audit logs, or tool history |
| Wrong namespace/cluster | Destination and live identity do not match expectations |
| Renamed in source | Desired has the new name; old resource may remain or await pruning |
| Incomplete cluster observation | Connection/cache/read-permission errors requiring investigation |

Missing is not synonymous with a missing file in Git. It describes the relationship between an expected resource and the live observation of that resource.

A missing child Pod also differs from a Deployment directly in the source being Missing. The Deployment controller can recreate the Pod; an Application does not need standalone Pod manifests to manage a Deployment.

A Missing resource does not guarantee the aggregated Application will always carry the Missing label. Aggregation also involves exceptions, eligible resources, and version-specific behavior. Read the individual resource rows, sync status, and conditions rather than using overall health as the sole proof of presence.

## 8. Unknown is not a catch-all name for every unfamiliar resource

Unknown indicates Argo CD does not have a reliable health result in the current context. It may relate to a health check execution error, unparseable resource data, or custom health logic explicitly returning Unknown.

Separate three situations:

- A health check returned Unknown with an explanatory message.
- The resource has no applicable health assessment, so it has no individual health value.
- Sync status is Unknown because the source or cluster cannot be compared.

These three situations are not synonymous. A CRD without a health check does not necessarily become an Unknown resource. It may simply not contribute a health status in the way you might expect during aggregation.

If an Application displays an Unknown label, check exactly which field is Unknown: `status.health.status` or `status.sync.status`. A Git fetch error typically requires investigating comparison/conditions; it should not be called an application runtime error.

Do not force every CRD to Healthy before understanding its controller. First read the resource's status/conditions and documentation, then determine whether a custom health check is needed.

## 9. Application aggregates health from its evaluated scope

The documentation describes Application health as being aggregated from resources directly belonging to the Application, rather than averaging every node shown in the UI tree. The general precedence order documented is:

~~~text
Healthy → Suspended → Progressing → Missing → Degraded → Unknown
~~~

A worse-precedence result among evaluated resources affects the aggregated health. However, exceptions exist such as hooks, health-check skip annotations, resources without a health assessment, and version-specific Missing handling. See [Health Checks](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#health-checks) and [health aggregation controller](https://github.com/argoproj/argo-cd/blob/master/controller/health.go).

More important than memorizing the order is understanding the scope:

~~~text
Application
└── Deployment from source
    ├── Current ReplicaSet
    │   └── Serving Pod
    └── Old ReplicaSet
        └── Failing old Pod
~~~

A Deployment's health is computed from the Deployment's data. It does not recursively inherit the individual health labels of every ReplicaSet and Pod in the tree.

A failing Pod from an old rollout does not necessarily make the current Deployment unhealthy. Conversely, a CRD that spawns child resources might be evaluated as Healthy even when child resources fail if the controller has not reflected the error in status or the health check does not inspect the right data.

When child health needs to affect the parent resource, the controller must expose appropriate signals in the parent's status and the health check must consume those signals. Argo CD does not automatically infer arbitrary business relationships from ownerReferences.

## 10. Different resource types must be read differently

| Resource | Health signals typically checked | Limits to remember |
| --- | --- | --- |
| Deployment | observed generation, replicas, availability, rollout conditions | Not an external HTTP check |
| Job | Complete, Failed, Suspended, and message | A running Pod does not mean the Job is complete |
| Service LoadBalancer | Address in status loadBalancer | Having an address does not prove traffic succeeds |
| Ingress | Address status per health check | Some controllers publish status differently |
| PVC | Phase and binding events | Bound does not confirm the app reads/writes data properly |
| Pod | Readiness, termination, restart policy, and container state | Logic differs between long-lived Pods and run-to-completion Pods |
| CRD | Built-in or custom health logic per controller | No universal status schema across all CRDs |

For Ingress or LoadBalancer Services, an endpoint may work according to the environment design while health remains Progressing if the controller does not populate status as the check expects. Investigate the integration before concluding there is a network failure or overriding it to Healthy arbitrarily.

For a Job, success usually means finishing its work. A Pod running `sleep` forever is not how to make a Job Healthy.

These details depend on the health implementation version and installation overrides. When upgrading Argo CD, review relevant health checks rather than assuming every resource type keeps identical behavior forever.

## 11. Reading status from the UI and CLI

An observation sequence:

~~~powershell
argocd app get orders-dev
argocd app get orders-dev --show-operation
argocd app get orders-dev --output tree=detailed
~~~

In the UI, start from aggregated health, open resources with abnormal health, and read their messages and live state. The resource tree helps navigate relationships, but it does not mean every child resource directly counts toward Application health.

If a project or display setting filters out a resource type, you may not see every Pod or ReplicaSet in the tree. Use the Kubernetes CLI in the proper namespace to investigate further, within your granted permissions.

You can inspect an Application snapshot:

~~~powershell
$appSnapshot = kubectl -n argocd get application orders-dev -o json | ConvertFrom-Json

[pscustomobject]@{
  Sync = $appSnapshot.status.sync.status
  Health = $appSnapshot.status.health.status
  HealthMessage = $appSnapshot.status.health.message
  Operation = $appSnapshot.status.operationState.phase
  OperationFinished = $appSnapshot.status.operationState.finishedAt
  ReconciledAt = $appSnapshot.status.reconciledAt
}

$appSnapshot.status.resources |
  Select-Object group, kind, namespace, name, status,
    @{Name='Health'; Expression={$_.health.status}},
    @{Name='HealthMessage'; Expression={$_.health.message}}

$appSnapshot.status.conditions | Select-Object type, message
~~~

Some installations do not store full per-resource health in status the same way; when fields are missing, check the API/UI and version configuration. Do not fill in Healthy for absent values.

Messages may contain infrastructure names or error details. Only share necessary portions after stripping sensitive information.

## 12. Tracing from Deployment to Pod root cause

When a Deployment is Progressing or Degraded:

~~~powershell
kubectl -n orders-dev get deployment orders-api -o yaml
kubectl -n orders-dev describe deployment orders-api
kubectl -n orders-dev get replicasets,pods -l app.kubernetes.io/name=orders-api
kubectl -n orders-dev get events --sort-by=.metadata.creationTimestamp
~~~

Once you locate the right Pod, use describe and logs for that Pod/container. Do not pick an old Pod name or a different namespace just because they share the application label.

Questions to answer:

1. Has the Deployment controller observed the current generation yet?
2. How many replicas are updated and available?
3. Is the new Pod Pending, pulling an image, starting up, or failing readiness?
4. Which resource does the latest event relate to?
5. Do the live image and configuration match the desired revision?

If no Pod has been created yet, look for ReplicaSet, admission, quota, or service account errors. If the Pod is created but unscheduled, check scheduler events. If the container is running but not ready, inspect probes and the application.

Refreshing can update observed data; it does not fix quota, images, probes, or node capacity. Only sync again after understanding what change needs to be applied.

## 13. Waiting on conditions with bounded timeouts

Example:

~~~powershell
argocd app wait orders-dev --sync --health --timeout 300
~~~

The command waits for the selected conditions; it does not decide to fix the source or trigger sync on your behalf. Flags for sync, health, operation, degraded, or suspended are documented in [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

Choose the timeout based on your workflow and workload behavior. On timeout, capture resource states, conditions, and operation state rather than merely reporting "deploy failed after 300 seconds."

Waiting solely on `--sync` does not replace `--health`. If health passes and then the Application receives a new source commit, verify which revision you actually checked.

In automation, check the exit code and collect proper failure evidence. Do not treat an earlier log line saying Healthy as proof for the release currently running now.

## 14. Job Lab: observing Progressing, Healthy, and Degraded

Prepare a lab repository with a `health-lab` directory. The image needs `sh` and `sleep`; replace the placeholder with an internal or approved image.

`health-lab/job-success.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: health-success
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: registry.example.com/training/shell:REPLACE_WITH_APPROVED_TAG
          command:
            - sh
            - -c
            - sleep 20; echo completed; exit 0
~~~

`health-lab/job-failed.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: health-failed
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: registry.example.com/training/shell:REPLACE_WITH_APPROVED_TAG
          command:
            - sh
            - -c
            - echo expected-lab-failure; exit 1
~~~

The two Jobs use different names; do not edit the template of an already created Job to switch scenarios. A Job's template fields have update restrictions; using separate names avoids confusing immutable field errors with health errors.

Sample Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: health-lab
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/runtime-config.git
    targetRevision: main
    path: health-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: health-lab
~~~

Prepare the namespace, a project allowing Jobs, and repository read access. Auto-sync is disabled on the Application. Both Jobs are regular resources, not hooks.

Steps:

1. Inspect desired state before sync; non-existent Jobs may appear as Missing at the resource level.
2. Sync in the prepared lab environment.
3. Observe `health-success` while running and after completion.
4. Read conditions and logs of `health-failed`.
5. Compare each Job's health against the aggregated Application health.

Inspection commands:

~~~powershell
argocd app get health-lab --show-operation
kubectl -n health-lab get jobs,pods
kubectl -n health-lab describe job health-success
kubectl -n health-lab describe job health-failed
kubectl -n health-lab logs job/health-failed
~~~

If the image fails to pull, the test is stuck at the image/runtime layer; that is not proof the Job executed `exit 1`. Check events and the image before interpreting results.

## 15. Lab on Suspended and observing Missing

Add `health-lab/job-suspended.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: health-suspended
spec:
  suspend: true
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: task
          image: registry.example.com/training/shell:REPLACE_WITH_APPROVED_TAG
          command:
            - sh
            - -c
            - echo resumed; exit 0
~~~

Commit and review the diff. After deploying, wait for the Job controller to record suspension, then read resource health according to your Argo CD version.

If the Application remains Degraded due to `health-failed`, the suspended Job can still carry its own Suspended label. This illustrates that Application health does not cycle sequentially through every resource state.

You can resume the lab Job by changing `suspend: false` in Git and syncing per workflow. Do not make direct live edits in a shared environment just to make a label change.

To observe Missing, prefer checking state before the first sync or adding a new resource to the source and refreshing with auto-sync disabled. There is no need to delete serving resources.

If you want to test deleting a completed lab Job, first confirm the Application will not recreate it unexpectedly via sync policy. After deleting, observe the resource status and sync status; do not assume aggregated health must hold one fixed value across all versions.

Unknown can be studied from an actual incident with a failing health message or from fixtures used to test health logic. Do not break system Lua configuration or revoke cluster read permissions just to force Unknown in an introductory lab.

## 16. Health checks for CRDs and custom overrides

CRDs do not share a universal status format across all controllers. One kind has a `Ready` condition, another has phases, observed generation, or multiple dependent conditions.

When adding a custom health check, understand:

- What data shows the controller has processed the new spec.
- What true success criteria are.
- Whether a False condition represents failure or waiting.
- Which message helps operators troubleshoot.
- Whether child resources are reflected in the parent's status.

A check that merely verifies "object exists" and returns Healthy masks many unready states. A check that sees an old Ready condition without checking generation may report success for the previous spec.

Also check existing overrides for standard types. Argo CD allows custom health logic to replace built-in logic via configuration. As a result, the same Deployment on two installations may be evaluated differently if their health overrides differ.

Do not use health-check skip annotations as a fix for every Degraded resource. Excluding a resource from aggregation is only justified when you understand why it should not govern Application health and have an alternative observation mechanism.

Customization mechanisms and excluding resource health are described in [Custom Health Checks](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#custom-health-checks). This lesson focuses on reading statuses and does not require changing system health logic.

## 17. Response patterns by status and handing off results

| Status | What to avoid | Evidence-based action |
| --- | --- | --- |
| Healthy | Concluding all functionality/SLOs are met | Verify revision and run required application validation |
| Progressing | Repeatedly syncing without reading the message | Compare progress, replicas, conditions, and events |
| Degraded | Only changing timeouts or force applying | Identify failure cause, impact, and corrective change |
| Suspended | Resuming without knowing pause intent | Check source, owner, and resume plan |
| Missing | Manually creating the resource without checking ownership | Verify desired identity, apply result, and target cluster |
| Unknown | Forcing Healthy to clear alerts | Investigate observed data and health check logic |

Brief investigation record:

~~~text
Application and namespace:
Observed time:
Source revision(s):
Sync status:
Application health/message:
Operation phase and timestamps:
Resource causing concern:
Resource health/message:
Relevant Kubernetes conditions/events:
Observed generation:
Runtime validation:
Next corrective change and owner:
~~~

The lab is complete when you can distinguish the three axes of sync/health/operation, read each resource's reason, and explain why aggregated health can differ from what you might guess from a single Pod.
