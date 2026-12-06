# Choosing Client-Side Apply and Server-Side Apply Based on Field Management Ownership

Choosing an apply method must start with a question: who is supposed to maintain which fields on a resource? If Git, HPA, an operator, and other tools all write to the same field without an agreement, changing the apply mode will not automatically resolve the ownership conflict.

This lesson belongs to the **Sync Options** chapter of the **DEVOPS_ARGO_CD** module. You will compare client-side apply with server-side apply, read field management traces, and choose an Argo CD configuration based on the actual management scope.

## 1. Distinguishing Three Meanings of Permissions and Ownership

| Concept | Question | Common Evidence |
|---|---|---|
| Kubernetes/RBAC permissions | Is this identity allowed to create, patch, or update the resource? | Role, binding, Forbidden message |
| Argo CD resource tracking | Which Application is tracking this resource? | Tracking annotation/label per instance configuration |
| Field management | Which workflow is managing which fields? | `metadata.managedFields` and apply behavior |

A resource belonging to an Application does not mean every field is decided by that Application. For example, a Deployment has its Pod configuration from Git, its replica count adjusted by HPA, and its status written by a Kubernetes controller.

Conversely, having a manager name in `managedFields` does not grant additional RBAC permissions. Field ownership is a mechanism for coordinating data updates, not a field-level security authorization boundary.

### Start with a Responsibility Matrix

| Field or Field Group | Decision Source | Writing Workflow |
|---|---|---|
| Application image and container configuration | Deployment repository | Argo CD |
| Replica count when using autoscaling | HPA policy and metrics | HPA / corresponding controller |
| A dedicated operational annotation | The system managing that annotation | That system's workflow |
| Status and runtime conditions | Actual state | Kubernetes controller / operator |

This table is a design example. On a real system, you must verify the specific fields, schema, and active writers before choosing an apply method.

## 2. Client-Side Apply Computes Changes on the Client

With client-side apply, the tool computes a patch based on the desired manifest, the live object, and the configuration stored in the annotation:

```text
kubectl.kubernetes.io/last-applied-configuration
```

These three data sources help the tool identify which fields to set or remove when the configuration changes. Kubernetes documentation describes this mechanism under declarative management using configuration files. [Declarative Management of Kubernetes Objects](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/).

```mermaid
flowchart LR
    A[New manifest] --> D[Client computes patch]
    B[Live object] --> D
    C[Last-applied configuration] --> D
    D --> E[API server receives patch]
    E --> F[Updated object]
```

Characteristics to evaluate:

- The annotation stores a previous copy of the configuration, so its size and history have an impact.
- A field removed from the configuration may be handled differently from a field that was never declared.
- A live change made outside the apply flow needs to be understood alongside the previous configuration data.

Client-side apply still works with the API server; the term "client-side" refers to where the apply logic is computed, and does not mean bypassing Kubernetes validation, admission, or permissions.

### `managedFields` Can Still Exist

Do not use the presence of `managedFields` as sole proof that a resource was applied using SSA. Other write operations can also be recorded by the API server with `operation: Update`.

To understand the current mode, read the policy/options, the executed operation, `last-applied`, and the relevant `managedFields` entries.

## 3. Server-Side Apply Sends Intent and Lets the API Server Manage the Merge

Server-side apply, abbreviated SSA, sends the portion of the object representing management intent along with a field manager. The API server performs the merge and records field management information on the object.

Key concepts to understand:

| Concept | How to Read It |
|---|---|
| Field manager | Identity of the apply workflow, not necessarily a user account |
| Managed fields | Set of fields recorded as associated with a manager/operation |
| Conflict | Apply wants to change a field currently managed by another manager |
| Forced conflict resolution | Allows overwriting conflicting values and taking corresponding ownership |

If multiple managers declare the same value, shared ownership may be formed. Removing a field from one manager's intent must also account for other managers and default values. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

```mermaid
flowchart LR
    A[Intent of manager A] --> C[API server merges by schema and ownership]
    B[Intent of manager B] --> C
    C --> D[Live value]
    C --> E[Managed fields]
```

SSA provides information to coordinate multiple parties. Designing how those parties behave when they want different values for the same field still requires an operational decision.

## 4. Comparing by Real-World Problem to Solve

| Criterion | Client-Side Apply | Server-Side Apply |
|---|---|---|
| Basis for computing apply | Manifest, live, and last-applied | Manager intent, live, schema, and field management |
| Important trace | Last-applied along with API write info | ManagedFields along with manager/operation |
| Multiple writers | Requires understanding patches and config history | Requires understanding ownership, conflicts, and force policy |
| Very large resources | May hit annotation size limits | Avoids depending on config copy in last-applied for SSA |
| Removing a field from manifest | Must consider previous configuration | Must consider prior ownership and other managers |
| What needs to be proven | Patch does not delete/overwrite wrong fields | Intent and ownership acquisition match the intended scope |

Argo CD uses client-side apply by default; SSA can be selected via a sync option. One motivation for using SSA is when a resource is too large for storing configuration in an annotation or when managing a partial resource. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Do not choose a mode merely based on the idea that "newer is better." For a stable resource, choosing to switch requires identifying the specific problem and how to verify the outcome.

## 5. Important Point: SSA in Argo CD Can Take Ownership via `force-conflicts`

A regular `kubectl` SSA command can report a conflict when attempting to change a field owned by another manager. In Argo CD's current SSA apply path, the apply mechanism enables force conflict handling. Therefore, do not assume that enabling SSA will cause Argo CD to stop before every field managed by another tool. [ApplyOptions configuration in GitOps Engine](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/utils/kube/resource_ops.go).

Conceptual example:

```text
Live replicas = 8, managed by HPA
Git declares replicas = 3
Argo CD applies intent containing replicas = 3
```

The first question must be whether Git should declare this field at all. Simply enabling SSA does not express the intent to yield replica count to HPA.

### Distinguishing `force-conflicts` from Delete/Recreate

Force conflicts in SSA controls ownership conflict resolution at the API level. It is different from options that may delete/create or replace the resource.

An apply operation that successfully takes ownership may keep the existing object intact while changing a critical field. "Not recreating the resource" does not prove there is no operational impact.

### A Design Choice Must Be Explicitly Documented

If Argo CD is the authority for a field, the desired manifest must contain the correct value and other writers must stop competing for that field. If another controller decides the field, the manifest and diff/sync policy must reflect the corresponding boundary.

Do not rely on conflicts as the sole coordination mechanism when the deployment path actively forces conflicts.

## 6. Reading `managedFields` on a Real Object

Example read command:

```bash
kubectl get deployment catalog -n catalog-staging -o yaml --show-managed-fields
```

Commonly useful fields in an entry:

```yaml
manager: example-workflow
operation: Apply
apiVersion: apps/v1
fieldsType: FieldsV1
fieldsV1:
  f:spec:
    f:replicas: {}
```

This is a structural illustration, not a manifest to copy into Git. The actual manager name must be taken from the resource under investigation.

When reading, identify:

1. Which entry contains the field of interest.
2. Whether `operation` is `Apply` or `Update`.
3. Whether other managers also own the same field.
4. The live value, the Git value, and subsequent writes.
5. Whether the API version and schema affect the field structure.

Do not read timestamps as a complete log of every write. `managedFields` serves current field management, not a full historical audit system.

### Manager Name Does Not Replace Finding the Owner

A name like a controller or CLI tool indicates the technical workflow. You still need to know which team operates that workflow and why it writes that field.

Two tools using the same `field-manager` name can make responsibility boundaries harder to observe. In labs, use distinct names for each workflow so the behavior can be clearly seen.

## 7. Schema Determines the Granularity of Field Management

Not every map/list can have ownership split at the element level in the same way. One group of data may be treated as atomic by the schema, while another allows management per key or item.

Conceptual example:

```text
An atomic list:
  a manager may manage the entire list as a single unit

A list mapped by key:
  different items may have different managers
```

For custom resources, you must read the CRD schema and the corresponding topology/merge declarations. Do not infer behavior merely because the YAML looks like a regular list. [CustomResourceDefinitions and schema](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/).

This is especially important when both an operator and Git supply configuration to a custom resource. A change that looks like adding a single element can affect management ownership over a larger region than expected.

When upgrading a CRD/operator, re-verify the boundaries that relied on the schema rather than only confirming that the manifest still parses.

## 8. Declaring Apply Options in Argo CD

Enable SSA at the Application level:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
```

Enable for a single resource:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=true
data:
  mode: staging
```

If enabled at the Application level, a resource can declare an exception:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=false
```

Annotations and options should be stored in the authoritative source of the manifest. Check other options: `Replace=true` takes precedence over SSA according to documentation, so look at the entire effective configuration instead of checking only for a single `ServerSideApply` line.

### Strategy Is Different from Operation Triggering Cadence

Manual sync and automated sync determine how operations are requested. CSA/SSA determines how the corresponding resources are applied.

Changing the apply mode does not automatically trigger an operation if the Application is already `Synced`. If the goal is to transfer management ownership, there must be a requested and explicitly tracked deployment step per the environment's process.

## 9. Migrating from CSA to SSA Must Be Evaluated Separately

On existing resources, field management history and `last-applied` affect the transition. A migration assessment should include:

- Whether the old manager is still active.
- Which fields actually need to be transferred to Argo CD.
- Whether another manager must retain ownership of any fields.
- Whether live and desired values differ unintentionally.
- How to roll back operationally if the result is unsuitable.

Argo CD supports client-side apply migration. Current stable documentation describes migrating eligible entries from the client-side manager to the SSA manager; the exact implementation depends on the version. In the current codebase, there is a migration handling path prior to SSA apply. [Migration mechanism in sync context](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

According to stable documentation at the time of reference, the option to disable migration is:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
      - ClientSideApplyMigration=false
```

Verify the option and mechanism for your installed Argo CD version before using it. Do not assume an option name from an older article has the same effect in every release.

### Ownership Acquisition Must Be Intentional

Migration is not a reason to take over all fields from an operator that is still active. If a handoff is intended, update the previous owner, design the new field intent, and verify the result after sync.

Do not manually delete `managedFields` as a routine way to make conflicts disappear. Doing so destroys information needed for coordination and does not fix the root cause of multiple writers.

## 10. When Yielding a Field to Another Controller

The example of HPA managing replica count illustrates how to divide responsibility:

```text
Git/Argo CD: workload configuration to retain
HPA: adjusts replica count within autoscaling bounds
```

You need to evaluate the manifest, current ownership, and comparison policy together. Removing a field that a manager previously owned can change its value or ownership; therefore, handoffs must be observed in an appropriate environment rather than deleting a YAML line and assuming everything stays intact.

Specific questions:

| Question | Evidence to Collect |
|---|---|
| Who is managing replicas? | `managedFields`, HPA, and controller activity |
| Does Git still render replicas? | Final manifest from Argo CD |
| Does the field have a default or removal behavior? | Schema, controlled testing |
| Does Argo CD still send that field during sync? | Policy/options and execution results |
| Does autoscaling continue working? | HPA conditions and replica count after the change |

### Ignoring Diff and Apply Ownership Are Two Separate Decisions

Ignoring a difference so the Application stops reporting drift does not by itself prove Argo CD stops sending the field during every sync. If relying on `ignoreDifferences`/`RespectIgnoreDifferences`, you must check the effective policy along with the manifest and live state.

Similarly, server-side diff is a comparison method; it does not mean SSA is enabled for the apply step. The two choices must be read separately. [Diff Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/diff-strategies/).

## 11. Evaluating Before Switching a Group of Resources

You can use the following decision table:

| Situation | What to Clarify Before Choosing |
|---|---|
| Resource managed by a single workflow, CSA is working fine | Is there a specific problem that requires changing? |
| Hitting `last-applied`/annotation size limits | Size, SSA, and migration plan |
| Resource has multiple writers | Field ownership table and force policy |
| Complex custom resource | Schema, topology, and operator behavior |
| Wanting to apply a partial object | Partial intent and whether object is valid on merge/create |
| Encountering an immutable field | Cause of immutability and resource change plan |
| API returns Forbidden | Execution identity permissions, not just apply mode |
| Fields being overwritten back and forth | Competing sources and boundaries that need fixing |

SSA does not automatically bypass immutable fields, admission, or API validity requirements. `Validate=false` is also not permission to write data the API server rejects.

For partial manifests, it is especially important to distinguish patching a fully structured existing object from creating a new object missing required fields.

### Targeted Preview

`kubectl apply --server-side --dry-run=server` helps test API processing without persisting changes. The field manager and force options must match the evaluation goal. [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/).

Example using a separate manager to observe conflicts in a lab:

```bash
kubectl apply --server-side --dry-run=server --field-manager=lab-review -f proposed.yaml
```

A conflict from a separate review manager does not automatically prove Argo CD will hit the same error, because the manager and force policy may differ. Conversely, a successful preview using force does not prove taking ownership was intended.

Argo CD has its own dry-run handling path; in the current implementation, SSA selection for apply differs from the dry-run step. Do not treat a single `app sync --dry-run` as sole proof of every SSA ownership transition that will occur.

## 12. Kubernetes Lab: Two Managers and One Conflict

The lab uses the existing `gitops-field-lab` namespace and a dedicated ConfigMap. The commands below are only for observing field management and do not affect production workloads.

### 12.1. Manager A Manages `message`

File `manager-a.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: field-owner-lab
  namespace: gitops-field-lab
data:
  message: from-a
```

Apply:

```bash
kubectl apply --server-side --field-manager=lab-a -f manager-a.yaml
kubectl get configmap field-owner-lab -n gitops-field-lab -o yaml --show-managed-fields
```

Record which manager owns `data.message` and its current value.

### 12.2. Manager B Manages a Different Key

File `manager-b.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: field-owner-lab
  namespace: gitops-field-lab
data:
  integration: from-b
```

```bash
kubectl apply --server-side --field-manager=lab-b -f manager-b.yaml
kubectl get configmap field-owner-lab -n gitops-field-lab -o yaml --show-managed-fields
```

Inspect both keys and each manager's field entries. The goal is to see two workflows managing the same object with different parts of intent.

### 12.3. B Requests Changing A's Field

Edit file B, keeping the key B already manages and adding a different `message`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: field-owner-lab
  namespace: gitops-field-lab
data:
  integration: from-b
  message: from-b
```

```bash
kubectl apply --server-side --field-manager=lab-b -f manager-b.yaml
```

With the observed ownership, a non-forced command is expected to report a conflict on the contested field. Read the message, check the live value, and identify which manager currently holds ownership of that field.

Do not remove the `integration` key during this change: it is part of the intent B manages, and removing it would introduce an extra variable into the exercise.

### 12.4. Observing Intentional Ownership Acquisition in the Lab

After confirming this is only a lab resource and deciding B should take over management of `message`:

```bash
kubectl apply --server-side --force-conflicts --field-manager=lab-b -f manager-b.yaml
kubectl get configmap field-owner-lab -n gitops-field-lab -o yaml --show-managed-fields
```

Compare the `message` value and ownership before/after. After the handoff, update workflow A so it stops asserting the old value for the transferred field.

This is an intentional transfer of responsibility, not a trick to silence every conflict message.

## 13. Argo CD Lab: Enabling SSA for a Single Resource

Use an independent lab repository and Application, with the `gitops-field-lab` namespace already created. Create another ConfigMap in the workload source:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argo-apply-lab
  namespace: gitops-field-lab
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=true
data:
  release: lab-v1
```

Example Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: argo-apply-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/argo-apply
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-field-lab
```

Replace the repository/path with your actual source, verify permissions, and create the Application following lab procedures. The example leaves automated sync disabled so each run can be observed deliberately.

Review the manifest/diff and then sync:

```bash
argocd app diff argo-apply-lab
argocd app sync argo-apply-lab
argocd app get argo-apply-lab --show-operation
kubectl get configmap argo-apply-lab -n gitops-field-lab -o yaml --show-managed-fields
```

Verify the requested mode, operation result, and actual manager/fields. Create a commit changing `release` to `lab-v2`, sync, and observe the update.

This resource is created fresh to separate learning SSA configuration from migrating an existing resource. If you want to test migration, do it in a separate run: record the CSA state, check the version-appropriate migration option, and then transition.

### Connection to the Conflict Lab

Do not take the conflict from the non-forced `kubectl` command in the earlier lab as a prediction that Argo CD will automatically stop in the same way. Cross-check the manager, force policy, and field scope of Argo CD's own apply path.

## 14. Conclusion: Choices Require Ownership Evidence

A sound decision specifies which resources change mode, which fields Argo CD manages, which fields belong to other controllers, how migration is handled, and how to verify after sync.

CSA must be understood alongside `last-applied` and patches; SSA must be understood alongside schema, `managedFields`, and force policy. Once field boundaries are clear, choosing an apply method becomes a verifiable part of operational design, enabling Git and other controllers to coordinate according to defined responsibilities.
