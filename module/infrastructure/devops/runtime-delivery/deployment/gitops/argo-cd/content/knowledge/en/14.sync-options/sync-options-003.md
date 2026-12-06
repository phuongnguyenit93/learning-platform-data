# Controlling `managedFields` Conflicts When Migrating to Server-Side Apply

## 1. Changing the Apply Method Also Changes How Fields Are Managed

A Kubernetes resource can be updated concurrently by multiple actors: Argo CD, HPA, operators, mutating webhooks, or human operators. When migrating to server-side apply, you must verify not only the final values, but also which fields belong to which actor's responsibility.

For example, Argo CD manages a Deployment's image and environment variables, while HPA manages the replica count. If the Git manifest continues asserting a fixed replica value and the apply flow reclaims that field, the two controllers may continuously overwrite the same field.

`metadata.managedFields` helps observe the field management history recorded by the API server. It does not automatically design responsibility boundaries for an application, nor does it guarantee every ownership dispute becomes a sync-blocking error.

This lesson focuses on reading ownership, understanding conflicts, evaluating migration from client-side apply, and testing behavior on a lab ConfigMap before modifying a real Application.

## 2. Where Do Client-Side Apply and Server-Side Apply Differ?

| Aspect | Client-Side Apply | Server-Side Apply |
|---|---|---|
| Where apply intent is processed | Client computes changes via apply mechanism | API server processes apply and manages fields |
| Familiar trace | `kubectl.kubernetes.io/last-applied-configuration` annotation | `metadata.managedFields` with manager/field entries |
| Multiple writers | Requires tracking update history and merge | Has ownership conflict detection/handling for apply |
| During migration | Must inspect old annotations and managers | Must inspect the set of fields claimed or relinquished |

Do not read this table as meaning client-side apply has no `managedFields` entries. Create/update/patch requests can still be recorded by the API server in field management. What you must inspect is `operation`, the manager, and the actual field set—not just whether this metadata is present.

Server-side apply lets you express only the portion of intent a workflow is responsible for. If a client sends extra fields simply because they were in an exported object, the client may inadvertently claim ownership of fields it did not intend to manage. How intent is split when building controllers is explained in [Kubernetes' SSA GA introduction](https://kubernetes.io/blog/2021/08/06/server-side-apply-ga/).

Therefore, do not take an entire live YAML containing `status`, `managedFields`, `resourceVersion`, and runtime fields and commit it to Git to prepare a migration.

## 3. Reading `managedFields` by Entry and Field Path

Fetch the object along with management info:

```sh
kubectl --context lab-cluster -n ssa-lab get configmap ownership-demo -o yaml --show-managed-fields
```

`lab-cluster`, the namespace, and the resource name are illustrative. `kubectl get` normally omits `managedFields` in YAML/JSON output unless the corresponding flag is requested.

An abbreviated output snippet may look like:

```yaml
metadata:
  managedFields:
    - manager: lab-owner
      operation: Apply
      apiVersion: v1
      fieldsType: FieldsV1
      fieldsV1:
        f:data:
          f:shared: {}
          f:owner-note: {}
```

This is illustrative observation data, not something to put into a manifest to apply. Reading the components:

- `manager`: workflow/client name recorded in the field management request.
- `operation`: distinguishes management type such as `Apply` or `Update`.
- `apiVersion`, `subresource` if present: API context the entry relates to.
- `fieldsV1`: set of fields recorded for the entry, not the current value of each field.

In the example, `f:data` leads to the `data` map; `f:shared` represents the `shared` key. For keyed lists, the structure can be more complex. Do not apply a "one YAML line equals one owner" rule across all resource types.

The manager name is not a login identity or a security role. You must combine proper authorization and auditing to determine who sent a request. Never use the manager name as sole proof of permission or trustworthiness.

## 4. An SSA Conflict Is Not Equivalent to Every 409 Error

An SSA conflict occurs when an apply wants to change the value of a field managed by another manager. When not forcing overwrites, the request can be rejected with details of the involved field and manager.

Three options to consider are keeping the old manager's ownership and removing the field from the new intent; using the same value when sharing responsibility via SSA; or intentionally taking ownership and overwriting when a handoff is agreed upon. With `--force-conflicts`, ownership of conflicting fields can be transferred in that apply. See [Server-Side Apply: Conflicts](https://kubernetes.io/docs/reference/using-api/server-side-apply/#conflicts).

Do not treat shared ownership as a way to avoid designing responsibilities. When two parties share ownership of a field at the same value, either party wanting to change the value later still requires resolving that relationship.

You must also distinguish ownership conflicts from optimistic concurrency errors due to stale `resourceVersion`, immutable field errors, forbidden errors, or schema errors. Adding `force-conflicts` does not handle all of those error categories.

Non-SSA update/patch requests also behave differently. A controller can still write a field via its own mechanism, causing the value to change even after an SSA call succeeded. Success at apply time does not prove ownership contention will not recur afterward.

## 5. Argo CD SSA Uses `force-conflicts` Per Current Documentation

Enable SSA for an Application with this configuration snippet:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
```

Or restrict it to a single resource:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=true
```

According to current documentation, Argo CD applies SSA with behavior equivalent to `kubectl apply --server-side --force-conflicts`. This is very important: a resource having fields managed by another manager will not always produce a sync-blocking error to warn the operator beforehand. See [Argo CD Server-Side Apply](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#server-side-apply).

The v3.6.3 implementation also sets `ForceConflicts` with SSA mode, as shown in [resource_ops.go](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/utils/kube/resource_ops.go). When operating a different version, verify the corresponding documentation and behavior.

Therefore, before enabling SSA, decide which fields Git is allowed to assert. Do not rely on hoping the API server will block every unintended takeover.

A non-forced `kubectl` SSA dry run is very useful for detecting ownership contention, but it does not fully simulate Argo CD's force behavior. You must explain the limits of that test accurately.

## 6. Distinguishing `force-conflicts`, `Force`, and `Replace`

| Mechanism | Meaning to Understand |
|---|---|
| SSA `force-conflicts` | Resolves field management conflicts by forcing the apply intent per the request |
| `Force=true` | Sync flow force option, with behavior according to the corresponding apply/replace strategy |
| `Replace=true` | Uses create/replace instead of apply per Argo CD's mechanism |
| `FailOnSharedResource=true` | Checks whether a resource is already managed by another Argo CD Application |

Do not use `Force=true` as another name for field ownership transfer. Nor is it a flag to disable SSA's `force-conflicts`. In current documentation, `Force=true` alone does not mean the same thing as client-side force when SSA is used.

`Replace=true` has higher precedence than `ServerSideApply=true`, so a configuration containing both may not execute the SSA flow you intend to test. Read the Application's actual sync options and resource annotations before drawing conclusions from a sync result.

`FailOnSharedResource` addresses management conflicts between Applications, not field-level ownership policies across Kubernetes managers. A resource not belonging to another Application can still have fields written by HPA, an operator, or another client.

Do not add replace/force to make a migration "guaranteed to succeed" without evaluating resource recreation, downtime, and related data. The goal is transferring responsibility properly, not merely eliminating error messages.

## 7. Migration from Client-Side Apply Must Be Considered Separately

Argo CD has a client-side apply migration mechanism to assist transferring field ownership from legacy workflows to SSA. Per current documentation, this feature is enabled by default and can be disabled via:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
      - ClientSideApplyMigration=false
```

This is an illustrative configuration snippet to isolate behavior in a lab or when you already have another migration plan; it is not a recommendation to disable the feature for every Application.

You can specify the source manager for migration using an annotation on the Application:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/client-side-apply-migration-manager: legacy-deployer
```

This manager is an input for migrating from a legacy client-side workflow, not a way to arbitrarily rename Argo CD's primary SSA manager. Current documentation describes inspecting `operation: Update` entries, transferring field ownership to Argo CD's SSA manager, and performing the apply after migration. See [Client-Side Apply Migration](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#client-side-apply-migration).

Implementation details have changed across versions. Do not mix old migration instructions with assumptions about newer releases without checking. You should test against the exact Argo CD, Kubernetes, and resource types of your environment.

Only take over fields from an old manager after confirming that workflow no longer manages them or a handoff plan is in place. A migration annotation will not stop an operator that is still running.

## 8. Omitting a Field Can Be a Handoff, or Removal of Prior Intent

There is no simple rule that "removing a field from Git always preserves the live field." In SSA, the outcome depends on whether the previous manager already owned the field, whether another manager co-owns it, API defaults, and the resource type's schema.

For example, if a workflow previously owned `data.temporary` and omits that key from the manifest in a subsequent apply, and no other party manages the field, the key can be removed from the live object. This differs from a new manager that never owned that field simply sending a manifest without it.

Therefore, when handing off a field, plan clear state transitions: who currently owns it, whether the receiver is ready, when the previous owner stops asserting the value, and how live state is verified after each step.

The `spec.replicas` case with HPA is a common example. Removing `replicas` from Git may be the right goal for splitting responsibility, but transitioning a field with management history must be tested to avoid an unexpected replica count change.

Do not treat turning off SSA as an ownership undo. Switching back to client-side apply does not automatically restore the previous managers, annotations, and control history.

## 9. Schema Determines Ownership Granularity

Not every map or list can be managed independently down to each element. The schema can define a structure as atomic, granular, or a keyed list. That affects both recorded field scope and conflict scope.

For example, with an atomic list, two workflows wanting to manage two different elements can still collide on the same ownership unit—the entire list. With a properly keyed list map, different elements can be distinguished per the schema.

This especially requires attention with custom resources. Do not extrapolate from how a ConfigMap behaves in a lab to assume an operator's CR will behave the same way. Read the CRD schema and inspect actual `managedFields` after applying.

If a CRD upgrade changes field topology, re-evaluate ownership and active writers. API/schema changes can alter the contention scope even when field names do not look very different.

Kubernetes documentation describes schema markers and custom resource limitations in [Server-Side Apply: Merge Strategy](https://kubernetes.io/docs/reference/using-api/server-side-apply/#merge-strategy). Field boundary design must be based on the actual schema, not just YAML appearance.

## 10. `ignoreDifferences` Does Not Solve Management Ownership on Its Own

Argo CD allows ignoring differences by JSON pointer, JQ, or `managedFieldsManagers`. By default, that adjusts comparison; it does not guarantee the field will remain untouched during every sync.

If you want ignored fields respected during the sync step, you need to evaluate `RespectIgnoreDifferences=true`. This mechanism transforms output based on the current live resource; it is not a general ownership handoff protocol between two controllers.

Example of a narrow ignore scope for a field owned by another controller:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: api
      namespace: application-lab
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
      - RespectIgnoreDifferences=true
```

This is an example of adjusting comparison/sync, not a complete HPA migration procedure. You must verify live `replicas`, the manager, and behavior on both initial creation and updates. Do not assume an ignored field will not appear in the request or will no longer have ownership shared by Argo CD.

The code handling `RespectIgnoreDifferences` can copy live values into the target being applied, so checking ownership after sync remains necessary. See [`normalizeTargetResources` in v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/controller/sync.go).

Avoid broadly ignoring all fields of a manager across an entire resource just to make the UI stop showing `OutOfSync`. A manager name is not a security identity and can cover multiple fields that do not share the same business meaning. Configuration syntax is covered in [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 11. A Verifiable Transition Process

Before enabling SSA on a real Application, select a representative set of resources and determine:

1. Which fields Git should manage and which belong to other controllers.
2. Current managers, operation types, and legacy client-side annotations.
3. Which annotations/resource options use `Force`, `Replace`, or SSA overrides.
4. Whether migration is enabled and which source manager is selected.
5. Schema/list topology, immutable fields, and relevant admission conditions.
6. How revisions are tracked, operations monitored, and live state verified after the change.

Temporarily control automation on the test scope to prevent automatic application before review. If the Application is generated by an `ApplicationSet`, edit the authoritative place managing policy/options; do not rely on editing a child object that gets overwritten.

Start with a low-impact resource, observing values and ownership before and after. When errors occur, classify them accurately as field ownership, schema, permissions, or another control loop before trying additional options.

Success is not merely sync reporting `Succeeded`. You must confirm fields outside Argo CD's responsibility remain accurate, controllers are not fighting over writes, and the application continues operating as required.

## 12. Hands-On Lab: Two Managers and One Argo CD Field Takeover

### Preparing the Lab Scope

Use the pre-created `ssa-lab` namespace and Kubernetes context `lab-cluster`. The `ssa-lab` Application already exists, points to Git directory `labs/ssa-ownership`, targets that namespace, uses manual sync, and does not yet manage a resource with this lesson's name.

Do not use another Application's objects. Before creating, verify ConfigMap `ownership-demo` does not already exist or belongs exclusively to a controlled lab run. If an object with an unknown owner exists, pick a new lab name instead of overwriting it.

The apply/sync commands below write to the cluster when executed. The lesson uses only illustrative string data and creates no workloads or storage resources.

### Step 1: Create the Resource with the First Manager

Create a local file `owner.yaml`, outside Argo CD's source directory:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
  namespace: ssa-lab
data:
  shared: owner-a
  owner-note: retained-by-owner
```

Apply using a dedicated manager:

```sh
kubectl --context lab-cluster apply --server-side --field-manager=lab-owner -f owner.yaml
kubectl --context lab-cluster -n ssa-lab get configmap ownership-demo -o yaml --show-managed-fields
```

Record the UID, data values, and `lab-owner` entry. Confirm the relevant fields are recorded before testing another manager.

### Step 2: Probe a Conflict Using a Non-Forced Dry Run

Create a local file `candidate.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
  namespace: ssa-lab
data:
  shared: candidate-b
```

Test server-side apply without saving:

```sh
kubectl --context lab-cluster apply --server-side --dry-run=server --field-manager=lab-candidate -f candidate.yaml
```

Expect the API server to report a conflict regarding `data.shared` managed by another manager. Read the actual message and verify live data is still `owner-a`. If the request does not report a conflict, inspect current metadata/fields; do not proceed assuming the first manager still owns the field.

Do not add `--force-conflicts` in this probing step. It is intentionally designed to show how a standard SSA client detects ownership contention. The `server-side`, `field-manager`, `force-conflicts`, and `dry-run` flags are described in the [`kubectl apply` reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/).

### Step 3: Test a Non-Overlapping Field

Create a local file `candidate-extra.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
  namespace: ssa-lab
data:
  candidate-note: independent-field
```

Apply using the second manager:

```sh
kubectl --context lab-cluster apply --server-side --field-manager=lab-candidate -f candidate-extra.yaml
kubectl --context lab-cluster -n ssa-lab get configmap ownership-demo -o yaml --show-managed-fields
```

Expect `shared` and `owner-note` to keep their previous values while `candidate-note` is added. Inspect the entries to see that two workflows can manage different data keys on the same ConfigMap under this schema.

Do not generalize that conclusion to all maps/lists in custom resources; schema limits were noted earlier.

### Step 4: Prepare the Portion Argo CD Will Manage

In the Git directory `labs/ssa-ownership`, create only the relevant lab manifest:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
  namespace: ssa-lab
data:
  shared: git-c
  git-note: managed-by-git
```

Commit/push and record the revision. The manifest intentionally asserts `shared` while omitting `owner-note` and `candidate-note` from Argo CD's intent.

In the lab Application, configure:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
      - ClientSideApplyMigration=false
```

Keep automated sync disabled during the test run. Migration is disabled so this lesson isolates SSA on a resource originally created with SSA in Step 1; this is not a client-side apply migration experiment.

Ensure there is no `Replace=true`, `Force=true`, or resource annotation altering the expected flow. Re-read the Application YAML, target manifests, and diff before executing the operation.

### Step 5: Intentionally Claim the Field Within the Lab Scope

After verifying the source, destination, and that handing over `shared` is intentional, sync the Application:

```sh
argocd app get ssa-lab --argocd-context lab-argocd --refresh
argocd app manifests ssa-lab --argocd-context lab-argocd
argocd app diff ssa-lab --argocd-context lab-argocd
argocd app sync ssa-lab --argocd-context lab-argocd
argocd app get ssa-lab --argocd-context lab-argocd --show-operation
```

`lab-argocd` is an illustrative Argo CD context that must be replaced with your real value. Do not add force or replace to the command to help this step; you need to observe the exact configured SSA behavior of Argo CD.

### Step 6: Check Values and Ownership After Sync

```sh
kubectl --context lab-cluster -n ssa-lab get configmap ownership-demo -o yaml --show-managed-fields
```

Verify:

| Check Item | Lab Run Expectation |
|---|---|
| `data.shared` | Becomes `git-c` per Argo CD intent |
| `data.git-note` | Has value from Git |
| `data.owner-note` | Retains value from the first manager |
| `data.candidate-note` | Retains value from the second manager |
| Ownership of `shared` | Recorded under Argo CD's SSA manager after field takeover |
| ConfigMap UID | Unchanged if only SSA was performed on the existing object |

Argo CD's primary SSA manager is typically recorded as `argocd-controller` depending on the verified version/configuration. Read the actual output instead of grepping a single string and concluding the entire object belongs to that manager.

The key takeaway is: the non-forced dry run in Step 2 can report a conflict, whereas Argo CD SSA in Step 5 can still sync successfully and take over the field. The two results do not contradict each other because their conflict-handling behaviors differ.

### Step 7: Prove Contention Has Not Disappeared on Its Own

Reuse `candidate.yaml` to run a non-forced dry run on `shared` after Argo CD has taken ownership:

```sh
kubectl --context lab-cluster apply --server-side --dry-run=server --field-manager=lab-candidate -f candidate.yaml
```

Expect to continue seeing ownership contention with the current manager. Do not turn this step into a loop where a client continuously forces back against Argo CD.

Conclude with a record of managers/fields before and after, the Argo CD revision used, and the UID. The lesson does not require deleting the namespace or editing `managedFields` directly.

## 13. Testing Client-Side Migration in a Separate Run

If you need to verify migration, use a differently named ConfigMap dedicated to that run. Create it using client-side apply with a defined field manager, read the `last-applied` annotation and `managedFields`, and record the baseline state.

Then configure Argo CD SSA with migration according to the exact documentation for your version. If using a custom migration manager, ensure the name matches the legacy workflow and that workflow has stopped managing the handed-over fields.

Observe three groups of evidence: data values, old/new manager entries, and the resource UID. Inspect fields absent from Argo CD's source to detect unexpected ownership claims or removals.

Do not use the result of the two-SSA-managers lab in the previous section to conclude you have tested client-side migration. `operation: Apply` from an SSA manager and `operation: Update` targeted by the migration mechanism are two distinct cases.

Do not delete the `last-applied` annotation, wipe all `managedFields`, or arbitrarily rename managers to make a confusing error disappear. Such actions can destroy needed traces and alter how legacy clients handle the object.

## 14. Diagnosing and Evaluating Transition Outcomes

| Symptom | What to Check |
|---|---|
| `kubectl` dry run reports conflict | Specific field, owning manager, handoff intent, and whether force is used |
| Argo CD sync reports no conflict yet value changes | SSA's `force-conflicts` behavior, actual manifest set, and migration |
| Enabled SSA yet object is recreated | `Replace`/`Force`, strategy, immutable fields, and operation details |
| Field flips back and forth after sync | Another controller still writes the same field or overlapping management sources exist |
| Field lost after removing from Git | Ownership history, defaults/schema, and intent of the same manager |
| Old manager still present | Does it still own other fields, what operation type, did migration apply to this case? |
| Ignore makes status look clean yet writes still fight | Ignore only adjusts observation/sync per mechanism; actual responsibility must be designed |

A satisfactory transition preserves needed values, maintains the resource per its expected lifecycle, and establishes stable management boundaries. You do not need to remove every other manager from an object; multiple managers are normal when responsibilities are clearly divided.

After the change, observe long enough for relevant controllers to reconcile. Verify application health and functionality, not just one successful apply.

If you need to roll back to the previous apply method, evaluate current configuration, annotations, and ownership separately. Setting `ServerSideApply=false` does not restore a snapshot of the entire pre-migration state.

## 15. Self-Check Questions

1. How does `managedFields.manager` differ from a Kubernetes-authenticated account identity?
2. Why does an object having multiple managers not automatically prove a conflict exists?
3. Why can a non-forced SSA dry run fail while Argo CD SSA still succeeds?
4. Is `Force=true` another way of calling `--force-conflicts`?
5. Is the custom migration manager on an Application a new primary SSA manager name?
6. When removing a field you previously managed from a manifest, what must you check before predicting the live outcome?
7. Why must you read the CRD schema before splitting ownership on a list?
8. Do `ignoreDifferences` and `RespectIgnoreDifferences` replace an HPA/operator handoff plan?

Controlling conflicts during an SSA transition begins with deciding who is responsible for each field. `managedFields`, rendered manifests, apply strategy, and before/after evidence help verify that decision instead of relying only on a successful sync result.
