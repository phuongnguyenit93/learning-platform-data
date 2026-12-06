# Evaluating Health of Deployments, StatefulSets, Jobs, and Common Resources

## Lesson Objectives

After this lesson, you will be able to read health per resource kind, connect Argo CD outcomes to spec/status/conditions, and choose appropriate investigation steps. You will also distinguish workload rollouts, task completion, storage provisioning, and providing application access paths.

This lesson belongs to the **Application Health** chapter of module `DEVOPS_ARGO_CD`. Specific rules below reference the Argo CD v3.6.3 implementation as an illustrative baseline; systems running different versions or custom health checks require verifying actual logic before applying conclusions.

## 1. The same Healthy label uses different criteria by kind

A Deployment, Job, and PVC cannot be evaluated with the same question "is it running yet?"

| Resource | Primary observation question |
| --- | --- |
| Deployment | Has the rollout for the current request met criteria? |
| StatefulSet | Do Pods and revisions satisfy the chosen update strategy? |
| Job | Has the task completed, failed, or been suspended? |
| DaemonSet | Do target nodes have matching Pods and state per strategy? |
| Pod | What are container state, readiness, and lifecycle intent? |
| PVC | Has the claim bound to storage? |
| Service/Ingress | Have configuration and status conditions used by the check been met? |

Health checks interpret data on the resource itself. They do not by default send user requests, verify database transactions, or validate every external network path.

Argo CD documentation provides built-in/custom health assessments for applicable resource types. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

## 2. Following the workflow: spec → status → message → root cause

```mermaid
flowchart TD
    S[What is spec requesting?] --> G[Has the controller observed current generation?]
    G --> T[What are status and conditions saying?]
    T --> H[Health check interprets into status/message]
    H --> C[Child resources, events, and logs for root cause]
    C --> V[Verify required behavior after remediation]
```

`metadata.generation` typically reflects the generation of the request; `status.observedGeneration` on supported APIs indicates how far the controller has observed. Reading them prevents drawing conclusions from status that has not yet reflected a recently changed spec.

Not all APIs share the same schema or always include `observedGeneration`. For CRs, inspect the controller contract; for built-in resources, read fields supported by that kind.

When documenting an incident, capture the timestamp/revision alongside resource identity. Do not pair a new spec with status from an earlier snapshot and conclude the controller misbehaved.

## 3. Deployment: distinguishing awaiting observation, awaiting update, and missing availability

At the illustrative implementation baseline, the Deployment check evaluates cases such as:

- A paused Deployment is classified as Suspended.
- If the controller has not observed the new generation yet, it remains Progressing.
- A condition with reason `ProgressDeadlineExceeded` is recognized as Degraded.
- Missing updated replicas, old replicas still terminating, or new replicas not yet available keep it Progressing.

Once inspected criteria are satisfied, the check returns Healthy. [Deployment health implementation v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_deployment.go).

Read the message to identify the wait type before acting. "Insufficient updated replicas" is not synonymous with "image pull failed"; inspect ReplicaSets/Pods to pinpoint the real cause.

A paused Deployment may be an intentional action, not a template error. An exceeded deadline is a rollout signal requiring investigation, not an automatic command to roll back or delete Pods.

## 4. Deployment: gathering evidence from both controller and new Pods

For real lab resources, substitute the appropriate context/namespace/name:

```bash
kubectl --context lab-cluster -n catalog-lab get deployment catalog -o yaml
kubectl --context lab-cluster -n catalog-lab describe deployment catalog
kubectl --context lab-cluster -n catalog-lab rollout status deployment/catalog --timeout=60s
kubectl --context lab-cluster -n catalog-lab get replicasets,pods -l app=catalog
```

The selector `app=catalog` is an example; use actual labels and cross-check owner/revision to avoid picking old Pods or a different workload.

A helpful investigation sequence:

| Observation | Direction to inspect |
| --- | --- |
| Controller has not observed spec | Controller health/conditions and observation freshness |
| Pod not scheduled | Requests, quota, affinity, taints, and related events |
| Container not started | Image reference/pull credentials, volumes, and init containers |
| Container running but not Ready | Readiness, app configuration, and dependencies |
| New Pods available while old Pods wait | Rollout strategy, termination, and actual conditions |

The observation command's timeout only sets a stopping point to read evidence. It does not impose an SLA on the app or prove the workload is broken the moment 60 seconds elapse.

## 5. StatefulSet: health must be read alongside the update strategy

StatefulSets typically have stable Pod identities and update mechanics tied to ordinals/revisions. When investigating, read:

```text
metadata.generation / status.observedGeneration
spec.replicas / status.readyReplicas
spec.updateStrategy
rollingUpdate.partition if present
status.currentRevision / status.updateRevision / status.updatedReplicas
```

The illustrative implementation waits for the controller to observe spec, waits for enough Ready Pods, and then inspects the strategy type. For RollingUpdate with `partition`, update criteria relate to the number of Pods expected to change under the partition. For OnDelete, observation/Ready criteria may suffice for Healthy even without automatically replacing every Pod with the new template. [StatefulSet health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_statefulset.go).

Therefore, do not conclude "all Pods have received the new image" solely from a StatefulSet being Healthy. Compare each Pod's image/revision against the update plan, especially when using OnDelete or partitioned rollouts.

These behaviors reflect the semantics of the chosen strategy, not a reason to automatically force-delete all Pods just to make them uniform.

## 6. StatefulSet: inspecting Pods by ordinal and checking storage before acting

Illustrative read commands:

```bash
kubectl --context lab-cluster -n catalog-lab get statefulset catalog-db -o yaml
kubectl --context lab-cluster -n catalog-lab describe statefulset catalog-db
kubectl --context lab-cluster -n catalog-lab get pods,pvc
```

Match Pods belonging to the right StatefulSet via actual owner/labels. One unready ordinal Pod can pause the rollout by design while other Pods continue serving.

When Pods require volumes, read PVCs, attach/mount events, and application readiness. Never delete a PVC to "fix" a Progressing state whose cause is not yet understood.

Kubernetes separately documents StatefulSet RollingUpdate, partition, and OnDelete; use these details when comparing what occurred against what operators expected. [StatefulSet update strategies](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/#update-strategies).

For quorum-based databases/clusters, Pod replacement plans and data compatibility must follow application/operator guidance. A resource health check does not replace data-safety requirements or service validation.

## 7. Job: still running usually means incomplete

Jobs are designed for finite tasks. A Running Job Pod does not automatically mean "the Job is Healthy because its process is alive."

In the illustrative implementation, Job health relies on completion/failure/suspension conditions. Without an appropriate completion outcome it is Progressing; on failure it is Degraded; when suspension is effective it is Suspended; and upon successful completion it is Healthy. [Job health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_job.go).

Read these details:

```text
spec.suspend, completions, parallelism, and applicable limits
status.conditions, active, succeeded, failed
Run Pods and termination/exit codes
Condition reason/message
```

A Job configured with retries has not necessarily suffered final failure on the first failing Pod. Conversely, a Pod still visible in the namespace does not prove the task achieved its goal.

Do not force an incomplete migration Job to Healthy just to let sync proceed. You must understand the side effects, idempotency, and execution conditions of that task.

## 8. Job and CronJob require additional lifecycle context

Example inspecting an existing lab Job:

```bash
kubectl --context lab-cluster -n catalog-lab get job catalog-check -o yaml
kubectl --context lab-cluster -n catalog-lab describe job catalog-check
kubectl --context lab-cluster -n catalog-lab get pods -l batch.kubernetes.io/job-name=catalog-check
kubectl --context lab-cluster -n catalog-lab logs job/catalog-check
```

Check actual Pod labels if your version/tooling uses a different key. When reading logs, maintain proper access controls and sensitive-data hygiene.

Job retries, deadlines, completion policies, and cleanup can affect what you observe. A Job cleaned up by the TTL controller differs from a Job still present yet incomplete; inspect its lifecycle and how it is declared in the Application. [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

CronJobs additionally involve schedules, suspend settings, spawned Jobs, and history policies. Do not apply a single "one completed Job" rule directly to a whole CronJob; verify the health check supported by your version/customization and inspect relevant runs.

Hook Jobs also require reading operation/phase and cleanup policies. Do not rely solely on final resource state after cleanup to infer the entire operation outcome.

## 9. DaemonSet: comparing against scheduled node targets per spec

DaemonSets are not evaluated by a fixed replica count like Deployments. Inspect `desiredNumberScheduled`, `updatedNumberScheduled`, `numberAvailable`, and generation, along with the update strategy.

The illustrative implementation waits for generation observation and, under the applicable update strategy, waits for enough updated/available Pods relative to desired scheduled nodes. OnDelete has its own evaluation rules, so Healthy does not automatically prove every Pod on every node has been replaced with the new template. [DaemonSet health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_daemonset.go).

When a node appears missing, check actual Pods/nodes to confirm whether that node falls in the eligible set. Node selectors, taints/tolerations, or scheduling constraints can make an expectation of "one Pod per node" mismatch the declared spec.

Do not force-delete agent Pods across all nodes just because one count differs. Narrow down to the specific node and wait reason before choosing a remediation step.

## 10. Pod: Running, Ready, and task completion are separate things

Inspect at least phase, conditions, `containerStatuses`, and `initContainerStatuses`. For long-running processes, readiness differs from whether containers were created. For finite tasks, `Succeeded` is the proper lifecycle completion outcome.

The Pod check at the illustrative baseline examines `restartPolicy` alongside container/phase states; a Pod with `restartPolicy: Always` hitting errors like backoff can be Degraded, whereas a finite Pod currently running can be Progressing. [Pod health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_pod.go).

Sample root-cause questions:

| Observation | Next question |
| --- | --- |
| Pending | Is it scheduled yet, and what resources/volumes is it waiting on? |
| ImagePullBackOff | Which image, credential, or registry connection is failing? |
| CrashLoopBackOff | How are process/command/config/resources causing exit? |
| Running but not Ready | What probe/condition or application check is waiting? |
| Succeeded | Is this indeed a finite task with the expected business result? |

A Deployment's Pod does not automatically become a direct input to Application health simply because it appears in the tree. Inspect both parent workload status and the Pod's role in the current revision.

## 11. PVC: Bound is a binding condition, not a data check

The illustrative implementation maps PVC `Pending` to Progressing, `Bound` to Healthy, and `Lost` to Degraded; unrecognized phases may become Unknown. [PVC health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_pvc.go).

When a PVC is still waiting:

```bash
kubectl --context lab-cluster -n catalog-lab get pvc catalog-data -o yaml
kubectl --context lab-cluster -n catalog-lab describe pvc catalog-data
```

Inspect `storageClass`, access modes, capacity requests, and events from the provisioner/scheduler. Some provisioning modes intentionally wait for a consumer/scheduling match; do not treat every Pending PVC as an error requiring an immediate StorageClass change.

Bound confirms API-level binding, not that a Pod successfully mounted it, that the app reads/writes properly, that data is uncorrupted, or that backups suffice for recovery. Reclaim/retention policies of storage must also be understood before deleting claims. [Persistent Volumes and Claims](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

Do not use a PVC's Healthy status to dismiss volume or database errors reported by the workload.

## 12. Service and Ingress: an assigned address does not prove requests succeed

For a LoadBalancer Service, the illustrative implementation waits for `status.loadBalancer.ingress` to hold information per check criteria. Other Service types may evaluate as Healthy without the check calling backends or executing user requests. [Service health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health_service.go).

Therefore, when a Service is Healthy yet unreachable, check selectors, Pod readiness, EndpointSlices, port/targetPort, and the actual network path. How a Service connects to backends must be evaluated independently of its health label. [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).

Ingress also depends on the controller and how it updates status. Healthy based on having an address does not prove DNS, TLS, host/path, auth, and upstreams are all correct. If a controller does not update status as expected, inspect the contract and customizations rather than guessing fixes on the workload.

A successful functional request from an appropriate vantage point provides additional proof of the application path; it should target an endpoint with no unintended side effects.

## 13. ConfigMap, Secret, and custom resources have distinct evaluation limits

Having no dedicated health check on an existing resource does not mean it is Unknown or business-valid. A ConfigMap with valid YAML syntax can still hold the wrong endpoint; an existing Secret can still be expired or missing a key the app needs.

For custom resources, identify the built-in/bundled/custom check applying to that kind. Read conditions, reason/message, and `observedGeneration` if the API uses it properly; do not invent a generic Ready rule across all operators.

Custom health checks can override how built-in resources are evaluated. If health differs from what you compute from the illustrative implementation, inspect the active running configuration before blaming a controller bug.

Also distinguish changing check status from changing real state. Writing a check that always returns Healthy makes the UI greener without fixing the resource or service.

## 14. Practice reading snapshots, then cross-check on a real lab

The facts below are abbreviated snapshots for reasoning practice, not manifests to apply:

| Scenario | Facts | Assessment to verify |
| --- | --- | --- |
| Deployment A | generation 12, observedGeneration 11 | Status does not reflect new spec yet; read messages/controller |
| Deployment B | Updated version still missing available replicas | Rollout has not met criteria; investigate new Pods |
| StatefulSet C | OnDelete, Pods Ready but old image | Healthy may fit the check; Pod replacement plan is not auto-completed |
| Job D | Has matching successful Complete condition | Task achieved check result; check needed business confirmation |
| Job E | Failed with reason/message | Degraded; inspect Pods/logs and retry policy |
| PVC F | Bound | Binding succeeded; still need to check consuming workload |
| Service G | ClusterIP shows Healthy | No proof yet that backends or requests work |

Select matching real resources in a test environment you are allowed to observe; there is no need to create every kind or deliberately break storage/databases.

Create a table capturing resource, desired spec, status/conditions, health message, evidenced root cause, and missing checks. If a resource is absent from your lab, keep that case as a snapshot exercise instead of deploying extra out-of-scope systems.

## 15. Connecting results to the Application and verifying completion

Start from the actual Application:

```bash
argocd app get catalog-health-lab --refresh
argocd app get catalog-health-lab -o tree=detailed
argocd app get catalog-health-lab --show-operation
```

Identify eligible direct resources contributing to overall status. A failing child node in the tree is an investigation lead, though it does not replace parent aggregation rules or checks.

After an approved/reviewed lab deployment, you can observe conditions with an explicit timeout:

```bash
argocd app wait catalog-health-lab --sync --health --timeout 60
```

If it expires, return to the specific kind/message rather than merely increasing the timeout or disabling checks. Observation commands do not auto-recover applications.

A completion statement should specify revision, operation, passing resources/checks, and relevant functional/data checks. For example, "Deployment rollout met criteria, Service has matching backends, and read requests succeeded" is more concrete than "everything is green."

Do not use Sync/Healthy as a substitute for migration or backup verification in a data-impacting upgrade.

## 16. Self-check

An Application contains a Deployment, an OnDelete StatefulSet, a migration Job, a PVC, and a ClusterIP Service. The Deployment is Synced yet Progressing, the StatefulSet is Healthy with some Pods still on the old image, the Job is still Running, the PVC is Bound, and the Service is Healthy while requests fail.

Explain:

1. Why is there no universal criterion "a running Pod is healthy" across this entire set?
2. How should a Deployment waiting on generation, updated replicas, or available replicas be distinguished?
3. Does StatefulSet Healthy prove the new image rollout under OnDelete is complete?
4. What evidence are Job Running and PVC Bound still missing for the application's goal?
5. With the Service Healthy, which backends and request paths must be checked to confirm functionality?

You complete this lesson when you can read **each kind's health criteria, the status/messages supporting it, and the limits of a Healthy conclusion**. From there, troubleshooting starts at the right controller/resource with verifiable evidence.
