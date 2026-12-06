# Understanding How Resource Status Contributes to Application Health

## Lesson Objectives

After this lesson, you will be able to trace from overall Application health down to the resources contributing to that status, distinguish directly declared resources from child objects in the tree, and read messages/statuses as evidence. You will also understand the limitations of using Healthy as a deployment completion criterion.

This lesson belongs to the **Application Health** chapter of module `DEVOPS_ARGO_CD`. The focus is on the aggregation model and observation methods; writing custom health checks for a specific operator is not yet required.

## 1. Overall health originates from resource evaluations

Argo CD evaluates the health of supported resource types, then uses eligible results to determine the health of the Application.

```text
Live resource state
       → health check for the resource type/configuration
         → resource health and message
           → aggregated for the Application
```

An Application containing multiple Deployments, Services, and PVCs is not evaluated solely by whether the Application object exists. You must inspect which resources are contributing and what data their health checks read.

Argo CD documentation describes Application health as derived from resources directly represented in the source; resource health is computed from information on that object itself. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#health-checks).

Here, "directly" refers to the relationship with the set of resources managed by the Application, not that every resource has a Kubernetes ownerReference pointing to the Application object.

## 2. Distinguishing health, sync, and operation

| Information | Primary question |
| --- | --- |
| Sync status | Does live state match target according to current comparison rules? |
| Resource health | What state is the object in according to the applicable health check? |
| Application health | What overall result are the resources participating in aggregation producing? |
| Operation | How did a sync operation finish, or is it still in progress? |
| Functional check | Does the application exhibit the behavior requiring verification? |

For example, a Deployment may have received the new image so target/live match, yet the rollout does not have enough ready replicas. Synced and Progressing can validly appear together.

Conversely, the old version remains healthy while Git has already requested a new unsynced image. The Application can be OutOfSync while live resources are still Healthy per their checks.

Do not interpret a successful operation as every resource achieving functionality. Nor should you treat overall health as proof that the displayed revision has been deployed; cross-check operation/history and live state.

## 3. Health statuses carry distinct information

| Status | Initial reading |
| --- | --- |
| Healthy | Resource satisfies applicable health criteria |
| Suspended | Resource is stopped/paused per corresponding criteria |
| Progressing | Resource is not yet Healthy but is in a state that can progress toward it |
| Missing | Expected resource has no matching live object in the evaluated situation |
| Degraded | Check detected an error or a state failing expected criteria |
| Unknown | Health could not be determined from the current evaluation |

These are Argo CD classification codes, not a uniform set of Kubernetes phases shared across every kind. Read the message and resource type for exact meaning. [Health status codes](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health.go).

Progressing is not a promise of self-healing after a fixed interval. Suspended is not by default an incident if pausing was intentional. Unknown requires investigating evaluation conditions; it proves neither that the app is broken nor completely healthy.

## 4. Aggregation uses precedence, not averaging

The health model uses an ordering from healthier to worse:

```text
Healthy → Suspended → Progressing → Missing → Degraded → Unknown
```

Among results participating in aggregation, a worse-precedence status can determine Application health. Ten Healthy resources do not average out one Degraded resource.

Hypothetical examples assuming all resources below have results and qualify to participate:

| Resource A | Resource B | Resource C | Inferred result |
| --- | --- | --- | --- |
| Healthy | Healthy | Progressing | Progressing |
| Healthy | Progressing | Degraded | Degraded |
| Healthy | Degraded | Unknown | Unknown |

Do not treat that ordering as a formula applied blindly to every node visible in the UI. You must determine the set of eligible resources and version/configuration exceptions before inferring the result.

A per-resource status table helps identify contributing actors; it does not replace each resource type's message or check rules.

## 5. Not every resource visible in the tree is aggregated directly

Suppose the source declares Deployment `catalog` and Service `catalog`:

```text
Application
├── Deployment catalog                  ← directly declared resource
│   ├── Serving ReplicaSet              ← controller-created
│   │   └── Ready Pod
│   └── Old-revision ReplicaSet         ← controller-created
│       └── Failing/stopped old Pod
└── Service catalog                     ← directly declared resource
```

The resource tree aids in investigating relationships, but there is no rule saying "if any Pod at any depth is red, the Application is always red." Deployment health is evaluated from Deployment data; the rollout/replica info reflected by the controller is the relevant input.

For example, an old ReplicaSet kept for rollout history may not represent the requested version's state. When seeing a failing node, determine its revision/owner/role before blaming it as the cause of overall health.

This does not make a failing Pod unimportant. It simply changes how you prove the path of impact: failing Pod → workload/controller status → direct resource's health check, or a directly declared Pod with its own check.

## 6. Not every resource has an identical contributing check

Some types have built-in checks, some have custom health checks, and some return no individual health result. Having no check does not automatically give a resource Unknown and drag down the entire Application.

The controller flow also handles cases like hooks, health-ignored resources, or missing resources. For instance, v3.6.3 source code handles resources without live state and cases where the entire expected set lacks live state separately. Therefore, do not assert that any Missing resource always makes parent health Missing across every version. [Application health aggregation flow v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/controller/health.go).

A running system must be checked against its exact version and customizations. Use version-specific source to explain exceptions rather than applying simplified rules from an outdated snapshot.

When an existing ConfigMap has no dedicated check, the fact that it does not make the Application Degraded does not prove its configuration keys are business-valid. That is an observability limit requiring consumer/functional checks.

## 7. Deployment surfaces rollout signals on its own object

When investigating a Deployment, inspect:

- Current request's spec and `metadata.generation`.
- `status.observedGeneration` showing which generation the controller has observed.
- Relevant updated/available/ready replica counts.
- Rollout conditions, reason, and message.
- ReplicaSets/Pods of the requested revision.

Stale status that does not yet reflect a new spec can cause premature wrong conclusions. `observedGeneration` and counters must be read together with controller state, not total replicas alone.

The Kubernetes Deployment controller manages rollouts and records progress info; for detailed causes, inspect status/conditions and child resources. [Deployment status](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

If a new Pod fails to pull its image, investigate the image reference/credentials/networking accordingly. If the Pod runs but is not Ready, examine readiness and application conditions. Two different causes can both stall a rollout while requiring completely different fixes.

## 8. The same Progressing label can come from very different resources

| Waiting resource | Question to ask |
| --- | --- |
| Deployment | Has the controller observed the spec and has the rollout met criteria? |
| PVC | What state is storage provisioning/binding in? |
| Service LoadBalancer | Has the load balancer provider recorded an appropriate address status? |
| Job | Has the task completed, is it running, failing, or suspended? |
| Custom resource | Which conditions is the operator reflecting and how does the check interpret them? |

The overall status label does not indicate which infrastructure layer failed. An Application Progressing due to storage needs a different investigation path from a Deployment waiting on a Ready Pod.

In an actual incident, build a table containing resource identifier, health, message, observation timestamp, and next question. That table prevents editing the workload while the signal is coming from a storage provisioner or another controller.

Specific check criteria must be cross-checked against version/customization, rather than assuming every resource type is checked by the same replica count.

## 9. With operators, parent resource status governs observability quality

An operator model might look like:

```text
Application
└── CustomResource database             ← declared in source
    └── StatefulSet created by operator
        └── Pod database
```

If a custom health check merely says "CR exists means Healthy," the Application can miss signals when the underlying database system encounters issues. There is no automatic mechanism that recursively traverses every node and fixes a CR's check semantics.

The design requires the operator to reflect necessary conditions in the CR's status/conditions, and the health check to interpret that contract properly. If status is stale or fails to surface child errors, tweaking a line in Application aggregation will not fix input data quality.

For example, design may require a Ready condition matching the current generation with a meaningful reason/message. Exact reading depends on the real API/operator; there is no mandatory uniform conditions schema across all CRs.

During investigation, read the CR, operator state, and child resources to distinguish a bad check, an un-updated controller, or an actually failing workload.

## 10. App of Apps and ApplicationSet have two status layers

With App of Apps, direct resources of the parent may be child Application objects. Do not assume child workload health always propagates automatically up to the parent. Check whether a health check for the Application resource is configured and working as designed.

With ApplicationSet, generating the right child Applications also differs from those Applications being synced/healthy. The controller generating Applications and the controller managing workloads hold different responsibilities.

When reporting status, state the exact layer:

```text
Are all child Applications declared?
→ Which revision has each Application rendered/synced to?
→ Which resources are contributing to each Application's health?
→ Which functional checks have passed?
```

A root Application being Synced may only confirm child specs match Git. Do not use that result as proof that every service across every cluster is ready.

If using health as a deployment gate in waves or pipelines, verify the state propagation mechanism of your actual setup first.

## 11. Ignoring health changes the meaning of the overall signal

Certain configurations can exclude a direct resource's health from aggregation, such as the `ignore-healthcheck` annotation in supported versions. That changes the input set for the overall result; it does not make the resource healthy on its own.

Before ignoring, document:

- Which resource is excluded from the signal and why.
- Who still monitors failures on that resource.
- What Application Healthy will prove specifically after the change.
- Which pipelines or sync logic depend on overall health.
- When this decision should be reviewed.

Do not add ignore-health just to let a wait step pass. If the check is unsuitable, evaluate fixing the check per the resource contract; if the resource truly fails, fix the root cause and verify.

Similarly, excluding a whole kind from discovery or ignoring fields in diff has a different meaning from dropping health contribution. Do not mix up mechanisms simply because they all reduce noisy statuses in the UI.

## 12. Tracing from Application down to resource via read commands

Example with an existing Application in the lab:

```bash
argocd app get catalog-health-lab --refresh
argocd app get catalog-health-lab -o tree=detailed
argocd app get catalog-health-lab --show-operation
```

The detailed tree helps locate resources and relationships; inspect messages on evaluated nodes/resources. How per-resource health is stored or displayed may vary by version/configuration, so do not assume every release puts the same data in the exact same Application YAML field. [app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Then inspect the resource on the right cluster/namespace. For example, replace `lab-cluster` with the actual context:

```bash
kubectl --context lab-cluster -n catalog-lab get deployment catalog -o yaml
kubectl --context lab-cluster -n catalog-lab describe deployment catalog
kubectl --context lab-cluster -n catalog-lab get replicasets,pods -l app=catalog-health-lab
```

The selector in the command is illustrative for that lab workload; do not use it to conclude Pods are missing if the real app uses different labels. Locate the exact direct resource first, then follow child relationships and actual labels.

No re-sync is needed just to read health. Refreshing/observing is a separate step from mutating the cluster.

## 13. Lab exercise: building a health contribution table

Choose a test Application containing a Deployment and supporting resources that you are permitted to observe. This exercise does not require inducing failures in production.

Build a table from real data:

| Resource | Direct from source? | Observed health/message | Participates in aggregation? | Next evidence |
| --- | --- | --- | --- | --- |
| Deployment catalog | Verify | Record meaningful status verbatim | Per check/config | status/conditions |
| Service catalog | Verify | Record as observed | Per check/config | spec and status |
| ConfigMap catalog-settings | Verify | May have no dedicated check | Do not guess from blank mark | Consumers and data |
| Pod of new ReplicaSet | Usually controller-created | Record if tool displays it | Do not assume direct input | Pod conditions/events |
| Old ReplicaSet | Usually controller-created | Record if relevant | Check rollout role | Revision/owner |

Names in the table illustrate the recording format; substitute real resources. Cross-check source manifests and tracking to determine the managed set. Do not alter tracking metadata just to make a node appear or disappear from the result.

The exercise output must explain which status the Application holds because of which eligible resources, and which statuses/messages support that assessment.

## 14. Observing a controlled lab deployment

If you have a reviewed lab change and appropriate deployment permissions, observe before/during/after the sync allowed by your workflow. Record timestamps and revisions to avoid mixing state from two separate deployments.

You can use `wait` with clear conditions and a timeout suitable for the exercise, e.g., 60 seconds as an initial checkpoint:

```bash
argocd app wait catalog-health-lab --sync --health --timeout 60
```

This timeout is not a guarantee that the workload must become healthy within 60 seconds. If it expires, inspect the waiting resource and actual progress instead of increasing the timeout indefinitely or dropping the check. The wait command observes conditions; it does not repair workloads. [app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

Compare before/after tables:

```text
Have the manifests been synced?
Which resources changed status?
Has the controller observed the new generation?
Which resource is keeping the Application in Progressing/Degraded/Unknown?
What functional checks are still missing?
```

When reading Pods, distinguish phase, container state, and conditions. Running does not automatically mean Ready or that the app serves properly. [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

## 15. Interpreting results with clear boundaries

A useful report might read:

> Application is Synced to the selected revision. Deployment `catalog` is Progressing because status has not met rollout criteria; need to inspect new Pods and controller messages. The Service is not holding the current status.

Or:

> Checked resources participating in aggregation are Healthy. Functional checks and dependencies outside the Application's scope have not been executed yet.

Avoid overly broad conclusions:

| Inference | What still needs verification |
| --- | --- |
| Every node in the tree governs parent health | Direct resource set, checks, and exceptions |
| One failing old Pod means the new release failed | Revision role and Deployment status |
| Missing health on ConfigMap means Unknown | Whether a dedicated check/result exists |
| Parent Healthy means all child Applications are healthy | Health mechanism of the Application resource |
| Synced means the service is ready | Workload health and functional checks |
| Adding ignore-healthcheck fixes the app error | Real resource state and what observed signal changed |

If health does not reflect reality, isolate whether the issue is in status data, check logic, aggregation scope, or observation freshness. Each layer has a different fix.

## 16. Self-check

An Application declares a Deployment, a Service, and a database CR. The tree shows a failing Pod from an old ReplicaSet, the Deployment is currently Healthy, and the CR has a custom check returning Healthy even though the operator has not reflected a child StatefulSet error. An existing ConfigMap has no dedicated health check.

Explain:

1. Which objects should be examined as direct inputs to Application health?
2. Why does the failing old Pod not automatically force the Application to Degraded?
3. What signal propagation path is missing from the child database to the CR/check?
4. Why is the ConfigMap without a check neither automatically Unknown nor proof that configuration is valid?
5. What additional evidence is needed before announcing the service is ready for users?

You complete this lesson when you can trace **overall health → contributing resources → active checks → actual status/messages**, while clearly stating what falls outside the signal's scope. That forms the basis for using Application health verifiably in deployments and incident response.
