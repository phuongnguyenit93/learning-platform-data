# Evaluating `SkipDryRunOnMissingResource` When CRD Dependencies Are Not Yet Ready

## 1. Skipping a Check Does Not Make a Dependency Appear

When syncing custom resources, Argo CD needs to work with a resource type that the Kubernetes API server knows how to serve. If the `CustomResourceDefinition` has not been registered yet, a verification step may report that the corresponding resource type cannot be found.

`SkipDryRunOnMissingResource=true` handles a narrow case: skipping dry run for a resource whose type is not yet recognized by the API server in the corresponding sync flow. It does not create the CRD, does not install the operator, and does not wait for all dependencies to become ready.

For example, a controller might create a CRD after receiving another configuration object. Argo CD may need to get past an early check before the new API type appears. However, if by the time the real apply runs that API is still not served, the request to create the custom resource can still fail.

This lesson helps you distinguish the stages, choose the right option scope, and verify behavior using a simple lab CRD. The goal is to understand the conditions required for a custom resource to be accepted, rather than adding flags to make messages disappear.

## 2. Distinguishing a Missing Object from a Non-Existent API Type

| Case | Example | Is This a Missing Resource Type? |
|---|---|---|
| Deployment not yet created | No Deployment `api` exists | No, if `apps/v1 Deployment` API is already served by the cluster |
| CRD not installed | Cluster does not know kind `DeliveryNote` | Potentially a missing API type case |
| Manifest has wrong `apiVersion` | CRD has `v1` but CR requests unserved `v2` | An API/version mapping issue that must be fixed |
| Account lacks permissions | Forbidden when creating custom resource | Authorization, not solved by skipping dry run |
| CRD exists but webhook fails | Request calls conversion/admission unsuccessfully | Another dependency/API request issue to investigate |

A new resource that does not yet have a live object is a normal deployment situation. You do not need to add `SkipDryRunOnMissingResource` for every new `Deployment`, `Service`, or `ConfigMap`.

In a custom resource, `apiVersion` contains the group/version; `kind` identifies the object type. The plural name used in URLs and CLIs is defined by the CRD. Check group, version, kind, and scope completely instead of just looking for a similar CRD name.

If a manifest has a typo in `kind`, adding skip may merely shift the error to a later step. You must fix the API identity rather than turning a typo into a long-lived exception.

## 3. Stages to Separate Within a Single Sync

A useful mental model:

1. Fetch source and render desired manifests.
2. Check API types, resources, and required conditions of the sync flow.
3. Perform dry run according to the active mechanism when applicable.
4. Send the real apply/create/update request.
5. Track the resource, controller, and related health/functionality.

Steps may execute with different caching, strategies, and ordering depending on the version, but they should not be collapsed into a single "valid YAML" outcome. Successful rendering does not prove the API exists. A successful dry run does not prove the operator has finished its work. A successful apply does not prove business functionality is ready.

Kubernetes has a server dry-run mechanism to process a request without persisting changes. It still involves admission, validation, and authorization per API rules. That concept must be distinguished from Argo CD deciding to skip a dry-run step for an unknown type. See [Kubernetes API Concepts: Dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run).

Therefore, `kubectl apply --dry-run=server` is a probe against the current API, not a complete simulation of all Argo CD decisions inside a multi-resource operation.

## 4. When the CRD and CR Belong to the Same Sync

If the required CRD is in the same sync flow and recognized by Argo CD, Argo CD has a mechanism to automatically skip the early dry run for the corresponding custom resource so the CRD can be applied first. Documentation notes this as one of the two primary scenarios for custom resources not yet known to the cluster. See [Skip Dry Run for new custom resources types](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#skip-dry-run-for-new-custom-resources-types).

This does not mean simply placing two files in the same repository is enough. You must confirm the CRD is actually in the manifest output, the source/path selects it properly, and the operation does not omit required resources.

For example, a chart might not emit CRDs under the current configuration; a CRD file might sit outside a Kustomize overlay; or an operator might run a selective operation covering only a subset of resources. Inspect the target manifests and actual operation scope.

You can use waves to express explicit ordering, such as placing the CRD in a negative wave and the custom resource in a later wave. However, wave numbers do not fix a broken CRD, an unserved version, or a non-functioning webhook.

Do not add a broad option merely because an initial installation includes a new CRD. First verify whether the default mechanism handles the manifest set within the same sync.

## 5. When the CRD Is Created Outside the Application

Some systems create CRDs via another controller or a separate platform Application. An example in Argo CD documentation is Gatekeeper creating constraint kinds based on a `ConstraintTemplate`. When Argo CD checks the custom resource, the corresponding CRD may not exist yet.

This case requires answering a series of questions:

- Which component is responsible for creating the CRD?
- Has it been deployed and does it have the necessary permissions?
- When will the API/version be served, and based on what evidence?
- Is the timing of applying the custom resource coordinated, or is it just a race?
- If the dependency never appears, how will the operation terminate or be retried?

Skipping dry run can be part of a bootstrap design, but it does not replace those answers. If no component creates the CRD, skipping simply causes the request to fail at a different moment.

For two separate Applications, a wave in the Application containing the CR does not create a global ordering across two Application reconciliations. You need a bootstrap flow with proper readiness checks or staged deployment by procedure.

If the dependency can instead be installed and verified beforehand, that usually yields cleaner inputs for the CR sync. Using the option needs a specific reason, not merely the presence of an operator.

## 6. Configuring Per Resource or Per Application

Narrow scope on the custom resource:

```yaml
apiVersion: lessons.example.com/v1alpha1
kind: DeliveryNote
metadata:
  name: demo
  namespace: crd-lab
  annotations:
    argocd.argoproj.io/sync-options: SkipDryRunOnMissingResource=true
spec:
  message: example-only
```

Or configured on the Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - SkipDryRunOnMissingResource=true
```

The second snippet is only a configuration fragment, not a full Application. An Application-level option broadly affects any resource hitting a missing-type case within that scope. When only one CR type needs the exception, a per-resource annotation makes intent easier to review.

If there are already multiple sync options in the annotation, declare them using the comma-separated syntax supported by your version while preserving existing choices. Do not overwrite the whole annotation to add one option and accidentally drop other prune or apply policies.

With an `ApplicationSet` or Git-managed Application, edit the authoritative source and then confirm live configuration. A temporary edit on a generated object may not survive reconciliation.

The option changes only one part of the sync flow. It grants no permission to create CRDs, does not alter the `AppProject`, and does not create destination namespaces.

## 7. Narrow Conditions of the Skip Dry-Run Branch

In the `gitops-engine` source code bundled with Argo CD v3.6.3, when discovery returns `NotFound`, a task can be marked to skip dry run if the corresponding option is enabled or the CRD is recognized in the sync. Other discovery errors follow error-handling branches. See [`sync_context.go` at v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/sync/sync_context.go).

The takeaway is not to use `SkipDryRunOnMissingResource` as a "skip all checks" flag. Forbidden errors, unreachable APIs, TLS errors, or a policy rejecting the request do not become valid simply because this flag is present.

Once the CRD is present and the API type is known, documentation notes that dry run is still executed. Thus, the annotation may remain on the resource without meaning every future sync skips dry run.

When diagnosing, record which stage reported the error and whether discovery already knew the API type at that moment. Merely searching for the string "resource not found" without context can confuse a non-existent type with a specifically named object not existing yet.

## 8. CRD Presence Differs from System Readiness

Readiness layers to distinguish:

| Layer | Example Evidence |
|---|---|
| CRD persisted | `CustomResourceDefinition` object exists with the right name |
| API registered | `Established` condition and discovery sees group/version/resource |
| Right version served | CRD has the requested version with `served` appropriately set |
| Webhook usable if present | Service/endpoints/certificates and related requests work |
| Controller/operator active | Deployment/Pod/controller in appropriate state |
| Custom resource processed | Status/conditions per the controller's contract |
| Business functionality achieved | Real check of the associated service |

Kubernetes notes that a new endpoint can take time to appear after CRD creation; observing discovery is how to confirm the API type is ready for use. See [Extend the Kubernetes API with CRDs](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/).

A CRD only defines an API and schema; it does not automatically create reconciliation logic for an arbitrary operator. In a lab without an operator later in this lesson, successfully creating a CR only proves the API accepted the object—not that any business workload was deployed.

If custom health is used as a wave condition, you must identify which contract it reflects. An aggregated `Healthy` status should not be interpreted beyond the checks actually implemented.

## 9. Waves, Readiness Gates, and Retries Have Different Roles

Ordering within the same Application can be expressed:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
```

Place the appropriate annotation on the CRD or foundational resource, and place the CR in a later wave. Argo CD orders by phase/wave and related rules; the mechanism is described in [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

However, a wave is not a "all external dependencies are ready" condition. If a controller just started running and needs time to create a CRD, you must identify the right wait signal: API discovery, a condition on the CRD-creating resource, or another designed check.

A readiness-checking hook must have clear timeouts, permissions, and criteria. If using selective sync, remember hooks do not run under selective sync; do not rely on a gate that gets skipped in an actual operation.

Retry can help when a dependency appears late, but it must be bounded and observable. It does not replace a missing CRD installation component or a manifest with the wrong `apiVersion`.

Putting in a fixed sleep and hoping it is long enough does not prove readiness. In a multi-cluster system, initialization times can vary and failures need clear reporting.

## 10. Do Not Confuse with `Validate=false` or Server-Side Apply

| Option/Mechanism | Problem It Relates To |
|---|---|
| `SkipDryRunOnMissingResource` | Dry-run exception when a resource type is not yet known in an eligible flow |
| `Validate=false` | Adjusts apply tool validation per Argo CD's option |
| `ServerSideApply=true` | How the API server processes apply intent and field management |
| Retry/backoff | How operations are retried on error |
| Custom health | How resource status is evaluated once observed |

Do not add every option to an Application just because one CR could not be created. Each option must be tied to a verified cause.

If the API already exists but the schema requires `spec.message` to be a string, sending an integer can be rejected. Skipping dry run does not fix that data type. If a conversion webhook is broken, fix the webhook. If Argo CD lacks permissions, fix authorization within the proper scope.

Similarly, switching to SSA does not create a missing API type. It changes the apply strategy and introduces its own ownership considerations to evaluate.

A simple, explainable configuration is easier to operate than a cluster of flags masking failure stages. Keep useful checks enabled so errors are caught before causing further impact.

## 11. Hands-On Lab: A Missing CRD Still Causes Real Apply to Fail

### Scope and Prerequisites

Use a dedicated lab cluster with permission to create a new CRD for this lesson. Namespace `crd-lab` already exists. Application `crd-lab` is created, pointing to Git directory `labs/crd-missing`, targeting the right cluster/namespace, using manual sync, and with automatic retry unconfigured for this test run.

Argo CD context `lab-argocd` and Kubernetes context `lab-cluster` are illustrative names. Replace them with verified real contexts. A CRD is a cluster-scoped resource; even though the CR in this lesson is namespaced, the CRD affects the cluster-wide API.

Verify CRD `deliverynotes.lessons.example.com` does not already exist and does not belong to any installation in the environment. If a resource with the same name exists outside this test run, use a new consistent lab group/kind instead of deleting or overwriting that CRD.

This lesson installs no operator, creates no Pods, and uses no external services. Do not delete a shared CRD to manufacture a missing-dependency scenario.

### Step 1: Put Only the CR in the Source

In the Application source directory, create `delivery-note.yaml`:

```yaml
apiVersion: lessons.example.com/v1alpha1
kind: DeliveryNote
metadata:
  name: example
  namespace: crd-lab
spec:
  message: hello-from-git
```

Commit/push A. Inspect target manifests and Application info. Attempt to sync via your environment's workflow and read the error/conditions/operation:

```sh
argocd app get crd-lab --argocd-context lab-argocd --refresh
argocd app manifests crd-lab --argocd-context lab-argocd
argocd app sync crd-lab --argocd-context lab-argocd
argocd app get crd-lab --argocd-context lab-argocd --show-operation
```

Expect the CR cannot be created yet because the cluster does not serve that API type. The stage reporting the error may vary by version, cache, and strategy; record the actual message, not just an assumed phase.

### Step 2: Add the Per-Resource Exception Without Installing the CRD

Add the annotation to the CR manifest:

```yaml
metadata:
  name: example
  namespace: crd-lab
  annotations:
    argocd.argoproj.io/sync-options: SkipDryRunOnMissingResource=true
```

Keep `apiVersion`, `kind`, and `spec`, and commit/push B. Refresh, verify the target has the annotation, and sync again once the previous operation has ended.

Observe the result. The option may let the flow pass the missing-type dry-run step under the described mechanism, yet no CRD is created by this operation. If the real apply request runs while the endpoint is still missing, it still cannot create the custom resource.

This is the core point of the experiment: do not treat passing an earlier check as proof the dependency is resolved. If an error still appears at an early stage, check the exact version and discovery/comparison mechanism; do not add other flags to force the described outcome.

### Step 3: Create the Lab CRD via a Separate Administrative Step

Create a local file `deliverynote-crd.yaml` outside the Application source directory containing the CR:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: deliverynotes.lessons.example.com
spec:
  group: lessons.example.com
  scope: Namespaced
  names:
    plural: deliverynotes
    singular: deliverynote
    kind: DeliveryNote
  versions:
    - name: v1alpha1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required:
                - message
              properties:
                message:
                  type: string
```

In a lab run permitted to manage this CRD, apply and wait for the condition:

```sh
kubectl --context lab-cluster apply -f deliverynote-crd.yaml
kubectl --context lab-cluster wait --for=condition=Established --timeout=60s crd/deliverynotes.lessons.example.com
kubectl --context lab-cluster api-resources --api-group=lessons.example.com
```

Verify discovery sees `deliverynotes` with the right version/scope/kind. If waiting times out or discovery does not show the expected type, investigate the CRD and API server before sending another operation.

This step intentionally manages the CRD outside the Application containing the CR to illustrate a platform dependency. Do not switch CRD ownership to another Application mid-lesson without a plan.

### Step 4: Re-Sync Once the API Is Ready

Once the CRD is `Established` and discovery recognizes the type, refresh and sync the Application:

```sh
argocd app get crd-lab --argocd-context lab-argocd --refresh
argocd app sync crd-lab --argocd-context lab-argocd
argocd app get crd-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n crd-lab get deliverynotes.lessons.example.com example -o yaml
```

Expect the CR to be created with `spec.message: hello-from-git`. Check the actual operation revision and the object's namespace, not just that the Sync command returned success.

The skip annotation may still remain in the manifest, but once the API type is known, normal mechanisms can still dry-run per documentation. What changed here is that the API exists—not that the annotation installed the CRD.

### Step 5: Verify Schema via a Separate Server Dry Run

Create a local file `invalid-delivery-note.yaml` outside Git:

```yaml
apiVersion: lessons.example.com/v1alpha1
kind: DeliveryNote
metadata:
  name: invalid-example
  namespace: crd-lab
  annotations:
    argocd.argoproj.io/sync-options: SkipDryRunOnMissingResource=true
spec:
  message: 123
```

Probe with:

```sh
kubectl --context lab-cluster apply --dry-run=server -f invalid-delivery-note.yaml
```

Expect a data-type error because the schema requires a string. The dry-run request does not create the `invalid-example` object. The Argo CD annotation in `metadata` does not tell `kubectl` to skip validation or make the API server accept invalid data.

If you want to verify separately in Argo CD, design a run with explicit source changes and operations; do not assume a `kubectl` command passed through the exact same pipeline as Argo CD. This lesson uses only a non-persisting schema probe.

### Step 6: Draw Scoped Conclusions

| Stage | What Changed | What Was Observed |
|---|---|---|
| A | Only CR, no CRD yet | Cannot create an object of an unserved type |
| B | Added skip annotation | Does not automatically create the missing API |
| After admin step | CRD created and recognized by discovery | Applying CR now has its prerequisite met |
| Schema probe | Sent wrong type for `message` via dry run | API still enforces data types |

Because there is no operator in this lab, the final result only proves the API persisted the CR matching the schema. No workload or application delivery system was created from this hypothetical CR.

The lesson does not require deleting the CRD. Deleting a CRD removes the endpoint and can delete all custom objects of that type; recreating the CRD does not restore deleted objects. Only clean up the environment using a procedure scoped to the lab run's resources and data.

## 12. Variant: CRD and CR in the Same Application

To verify CRD recognition within the same sync, use a separate lab run with an unregistered group/kind. Place the real CRD and its corresponding CR in the same source output, initially keeping the custom resource without the skip annotation.

You can put the CRD in wave `-1` and the CR in wave `0`. Verify target manifests include both, source/version are right, and the Application has necessary permissions. After sync, verify the CRD, discovery, CR, and operation.

This is a different experiment from the main lesson. Do not delete the CRD from the earlier section to recreate a missing-type condition if other resources are already using it. Do not use a run where the CRD already existed beforehand to conclude you tested the bootstrap branch.

If in a real installation a CRD is generated dynamically by a controller, do not copy a manual CRD into the Application just to mimic this variant. You must follow that system's CRD management location and upgrade mechanism.

## 13. Evidence-Based Diagnosis

Commonly useful inspection commands:

```sh
kubectl --context lab-cluster get crd deliverynotes.lessons.example.com -o yaml
kubectl --context lab-cluster api-resources --api-group=lessons.example.com
argocd app get crd-lab --argocd-context lab-argocd --show-operation
argocd app get crd-lab --argocd-context lab-argocd -o yaml
```

| Message/Symptom | Question to Answer |
|---|---|
| `No matches for kind` or requested resource does not exist | Are group/version/kind right, and has discovery seen the API yet? |
| CRD exists yet CR still fails to create | Are served version, scope, schema, webhook, and permissions right? |
| Forbidden | Who sent the request, and which verb/resource/namespace was denied? |
| Conversion/admission webhook error | Are the Service, endpoints, certificates, and platform controller working? |
| Sync succeeded yet resource is not ready | Does an operator exist, and what is the status/conditions contract? |
| Prolonged waiting/retrying | Which component will actually create the dependency, and are there bounds and alerts? |

Do not repeatedly hard-refresh and treat that as fixing the error. If cache has not picked up a new API, refreshing observation may be necessary, but first confirm the API server actually serves the type and the controller has access.

Nor should you delete and reinstall a CRD to deal with discovery errors before understanding existing data. A CRD is a cluster-wide API boundary, not a temporary cache to clear at will.

## 14. Documenting Reasons for Keeping the Option

If keeping `SkipDryRunOnMissingResource` long-term, document which resources need it, which component creates the CRD, readiness conditions, and behavior if the dependency does not appear. An undocumented annotation easily gets copied to Applications that do not need it.

Review it again after bootstrap structure or operators change. An exception once needed may no longer apply, or the dependency may have moved to a separate platform Application requiring a different gate.

Deployment records should distinguish "dry run skipped because type was unknown," "real apply succeeded," and "controller finished processing." Those three sentences describe three different levels of evidence.

If an error occurs after some resources were already applied, inspect the actual state before retrying. A failed sync does not automatically roll back all resources to their previous state.

## 15. Self-Check Questions

1. Does a brand-new Deployment with no live object yet need `SkipDryRunOnMissingResource` just because it hasn't been created?
2. Why does having a CRD in the repository—but missing from an overlay's output—fail to help the CR sync?
3. Does the skip option automatically create a CRD or wait for an operator to become ready?
4. Once a CRD exists, why do you still need to check served version, scope, and webhooks?
5. Does a higher wave automatically create a dependency between two separate Applications?
6. What two different problems do `Validate=false` and `SkipDryRunOnMissingResource` solve?
7. The lab has no operator; what does successfully creating `DeliveryNote` prove, and what does it not prove?
8. Why should you not delete a CRD to make a discovery error disappear?

Using this option properly means understanding which step is skipped and what evidence is still required before real apply. A bootstrap flow that can explain dependencies, permissions, readiness, and outcomes is easier to troubleshoot than simply adding exceptions to every custom resource.
