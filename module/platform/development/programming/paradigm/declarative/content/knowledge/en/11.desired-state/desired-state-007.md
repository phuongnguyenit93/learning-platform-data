# Creating, Updating, Replacing, and Deleting Resources

In the desired-state model, users declare the resource state that should exist, while the system manages the resource lifecycle to drive the actual state toward that state. A resource can be a Deployment, Service, database, storage bucket, virtual machine, service account, or a business entity managed via an API.

The lifecycle typically includes four types of changes: **create, update, replace, and delete**. These terms sound familiar like CRUD, but in declarative systems they carry an extra layer of meaning: the system must compare desired state with current state, determine the needed operation, execute changes safely, and continue reconciling when discrepancies arise.

A command sent successfully does not necessarily mean the resource has reached its final state. For instance, creating a Deployment only creates the control object; Pods may still be starting. Deleting a resource with a finalizer may only mark a deletion request and wait for cleanup. Therefore, distinguish **change request**, **API operation**, **observed state**, and **converged state**.

## 1. Desired State and Resource Lifecycle

### Desired State vs. Actual State

A desired-state system typically maintains two sets of information:

- **Desired state:** configuration declared by the user or an upstream system, such as desired replica count of 3, image to run **app:v2**, volume size 100 GiB.
- **Observed state:** the state the system currently has, such as 2 Pods ready, currently running image **app:v1**, volume currently 50 GiB.

A controller or reconciler compares the two states and determines the actions to take. After an action finishes, it re-observes and continues until the state satisfies convergence criteria or encounters an error needing handling.

~~~mermaid
flowchart TD
    A[Desired state] --> C[Compare desired and observed]
    B[Observed state] --> C
    C --> D{Difference?}
    D -- No --> E[Converged]
    D -- Yes --> F[Choose create, update, replace or delete]
    F --> G[Apply change]
    G --> H[Observe actual result]
    H --> C
~~~

This process can repeat many times. One API call may only initiate work; the controller keeps retrying if the resource is not yet ready or a dependency has not completed.

### Resource Identity

Before creating, updating, or deleting, the system must know which resource is being referenced. Identity can consist of:

- Resource type or API group/version/kind.
- Namespace or organizational scope.
- Stable name or business key.
- Some systems also use a server-assigned ID.

In Kubernetes, an object is typically identified by API group/version/kind, namespace, and name. In Terraform, resource addresses and state link configuration to real objects. In business APIs, the key may be `customerId`, `accountId`, or a unique resource code.

If identity changes, the system may mistake an old resource for a different resource and create a new one instead of updating. Thus, names and identity keys should remain stable across deployments.

## 2. Creating Resources (Create)

### Creating When a Resource Does Not Exist

Create expresses the intent to introduce a new resource into the system. The declarer supplies type, identity, and initial configuration. The API checks permissions, validity, name conflicts, and related constraints before persisting the object.

Example Kubernetes Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:v1
          ports:
            - containerPort: 8080
~~~

The YAML document describes that Deployment `web` needs three replicas and containers running image `example/web:v1`. It does not dictate step-by-step Pod creation instructions. The Kubernetes Deployment controller observes the object and creates or adjusts ReplicaSets/Pods to progress toward the requested state.

### Create vs. Apply

In CRUD-style APIs, `create` usually means creating a new object and returning an error if the identifier already exists. Kubernetes example:

~~~bash
kubectl create -f deployment.yaml
~~~

If an object with the same namespace and name already exists, `create` typically reports a conflict. This behavior is useful when the caller wants to guarantee it is truly creating a brand-new object.

With the declarative command:

~~~bash
kubectl apply -f deployment.yaml
~~~

`apply` creates the object if absent or updates managed fields if the object already exists. It fits workflows that repeatedly apply the same configuration. However, `apply` is not simply overwriting the entire object; merge mechanics, field ownership, and apply mode affect which fields are modified.

### Defaults and Server-Generated Fields

Not every field needs to be declared. The API server may populate defaults, assign IDs, timestamps, or status fields. Users usually declare the configuration portion they own; controllers and servers update status fields.

For example, Kubernetes distinguishes:

- **spec:** the section describing desired configuration.
- **status:** the section where controllers/servers report observed state.

Do not edit `status` as if it were user-desired configuration. In other APIs, field names may differ, yet the principle of separating spec and status remains useful.

### Creating Resources with Dependencies

An application may need a Network, Secret, Database, and Service before becoming ready. Creating the Deployment object first does not mean all dependencies are ready. Systems should declare dependency relationships, stable references, and readiness conditions.

If a resource references a Secret that does not exist yet, the controller can wait and retry. This is normal in convergent systems; you do not necessarily need to write a rigid command sequence for everything, yet critical dependencies and error reporting still must be defined.

## 3. Updating Resources (Update)

### Updating to Change Desired State

Update applies when a resource remains the same entity while one or more attributes must change. For instance, changing replicas from 3 to 5, upgrading image from `app:v1` to `app:v2`, raising CPU limits, or updating management labels.

A full manifest after updating:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 5
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:v2
~~~

When the new configuration is applied, the Deployment controller adjusts the workload per rollout policy. Updating a Deployment may create a new ReplicaSet and replace Pods gradually; it does not necessarily delete the entire Deployment and recreate it.

### PUT and PATCH in APIs

At the HTTP/API level, two common update styles are:

- **PUT:** usually sends a complete representation of the resource at a specific URI. Under HTTP semantics, PUT is idempotent; create-if-absent vs. replace details depend on the API contract.
- **PATCH:** sends a partial change or a patch document. PATCH is not idempotent by default; that depends on the patch format and requested operation.

Example patching one field:

~~~bash
kubectl patch deployment web -n demo \
  --type=merge \
  -p '{"spec":{"replicas":5}}'
~~~

Patch targets only the `replicas` field per the patch payload. With arrays, nested relationships, and different patch types, merge semantics can be complex; read API documentation rather than assuming all patches merge the same way.

### Apply and Field Management

Kubernetes client-side `kubectl apply` and Server-Side Apply use different field-tracking mechanisms. Server-Side Apply stores field ownership in `managedFields`; each field manager owns the fields it manages. If two managers attempt to modify the same field, the API server can report a conflict to avoid silently overwriting another party's ownership.

Example:

~~~bash
kubectl apply --server-side \
  --field-manager=platform-deployer \
  -f deployment.yaml
~~~

Field managers should have stable names reflecting the system's role. Do not constantly rename managers or use `--force-conflicts` as a default workaround; forcing can seize field ownership from another controller or team.

### Avoiding Overwriting Concurrent Changes

Two clients can read the same resource version and then both update. If the second client submits the entire old object with a different change, it may accidentally overwrite the first client's change.

APIs typically use versions, ETags, or compare-and-swap to detect stale updates. In Kubernetes, `metadata.resourceVersion` supports optimistic concurrency control; clients must re-read the new version and retry when receiving a conflict.

In business APIs, a version column can be used:

~~~sql
UPDATE resources
SET configuration = :new_configuration,
    version = version + 1
WHERE resource_id = :resource_id
  AND version = :expected_version;
~~~

If updated row count is 0, the record changed version or no longer exists. The application must re-read and decide whether to merge changes or require user conflict resolution.

## 4. Replacing Resources (Replace)

Replace is used in two related but distinct senses:

1. **Replacing an object's representation:** updating the entire object with new contents, often close to PUT.
2. **Replacing a resource entity:** deleting or retiring the old resource and creating a new resource because a change cannot be applied in-place.

Clarify which sense is meant before choosing an operation.

### Replacing the Entire Representation

An API may provide a replace command requiring the caller to send the complete object. Fields omitted from the representation may be reset to defaults or deleted depending on the API contract. Thus, replace requires callers to know the schema and field ownership thoroughly.

Kubernetes example:

~~~bash
kubectl replace -f deployment.yaml
~~~

This command updates an existing object according to the submitted representation and may require a valid `resourceVersion`. It differs from `kubectl apply` in how declared content and managed fields are handled. Do not use replace with a file containing only a few fields if the API expects the full object.

### Replacing an Entity Due to Immutable Fields

Some attributes cannot be changed after a resource is created. For example, a Kubernetes Deployment has certain immutable selector fields. If changing the selector is necessary, handling may involve creating a new Deployment and migrating workload, or deleting and recreating depending on design.

In infrastructure tools like Terraform, changing an attribute marked `ForceNew` can cause a resource to be destroyed/created or created/destroyed per replacement strategy. This ordering affects downtime, resource names, IP addresses, volumes, and data.

### Create-Before-Destroy and Destroy-Before-Create

Two common strategies:

- **Create-before-destroy:** create the new resource first, confirm it is ready, switch traffic/references, and then delete the old resource. Can reduce downtime, but requires enough quota, non-conflicting names or addresses, and a clear cutover step.
- **Destroy-before-create:** delete the old resource first and then create the new one. May be required when names/addresses must be unique or two copies cannot exist simultaneously, but can cause disruption.

Not every resource type supports create-before-destroy. For databases, volumes, or stateful resources, backups, migrations, and data compatibility are needed before replacing.

In Terraform, a lifecycle meta-argument can request creating before destroying:

~~~hcl
resource "example_service" "web" {
  name     = "web"
  replicas = 3

  lifecycle {
    create_before_destroy = true
  }
}
~~~

This instructs Terraform on operation ordering; it is only feasible if the provider and platform allow both resources to coexist temporarily. If names must be unique or the new resource cannot bind to the old endpoint simultaneously, the plan may fail or require extra transition steps.

### Replacement Is Not the Same as Rollout Update

Upgrading a container image in a Deployment typically updates the Pod template and triggers a rollout. The controller creates a new ReplicaSet and replaces Pods using a `RollingUpdate` or `Recreate` strategy. The Deployment object itself remains the same resource.

Conversely, replacing a database instance or a resource with an immutable identity can create a brand-new entity. The two cases carry different risks, ordering, and rollback approaches. Do not call every major change a replace.

### Checks Before Replacing

Before choosing replacement, know:

- Which attributes cannot be updated in-place?
- Does the old resource hold data or state that must be migrated?
- Can the new resource coexist temporarily?
- When will references, DNS, endpoints, or access permissions be switched?
- Which readiness conditions permit shifting traffic?
- If creating the new resource fails, is the old resource still usable?
- When is deleting the old resource permitted?

## 5. Deleting Resources (Delete)

### Desired State Can Express Absence

In the desired-state model, deletion can be interpreted as desired state no longer containing a system-managed resource. The reconciler detects that the resource exists while absent from owned configuration and decides to delete per policy.

However, how removing an item from a manifest is interpreted depends on the tool:

- In Terraform, removing a resource from managed configuration usually causes the plan to propose destroying that resource, unless an appropriate state/ownership transfer mechanism is used.
- With `kubectl apply`, merely removing an object from a manifest file does not automatically guarantee the object will be deleted. Pruning must be enabled and scoped appropriately.
- In custom-built APIs, clearly define whether "no longer declared" means delete, stop managing, or retain.

Do not deduce deletion behavior merely from an object disappearing from a configuration file.

### Explicit Deletion

Kubernetes:

~~~bash
kubectl delete deployment web -n demo
~~~

The API receives a request to delete the object. For controller-managed resources, dependent objects like ReplicaSets and Pods can be cleaned up according to owner references and garbage collection policy.

In REST APIs, DELETE typically targets an identifying URI. Under HTTP semantics, DELETE is idempotent with respect to the request's intended effect: repeated calls do not bring the resource back. However, the second call's response may differ (e.g., 404), and side effects outside the API still must be managed separately.

### Deletion Is Not Always Immediate

A resource may have a cleanup procedure before full deletion:

- Draining connections or shifting traffic.
- Deleting dependent data.
- Revoking IPs, credentials, or permissions.
- Waiting for backups or verifying retention policies.
- Removing the resource from external systems.

In Kubernetes, `deletionTimestamp` indicates a deletion request has been recorded. Finalizers can keep the object alive until controllers finish cleanup work and remove the finalizer. If a controller fails or loses permissions, the resource can stay in `Terminating` indefinitely.

Do not remove finalizers manually just to make the object vanish; first understand what cleanup work is blocked and what data might be left behind.

### Cascade, Orphan, and Deletion Ordering

A resource can own or reference other resources. When deleting a parent, the system can:

- **Cascade delete:** delete child objects following ownership relationships.
- **Orphan:** keep child objects while removing ownership links.
- **Foreground deletion:** wait for dependent objects to be cleaned up before finishing parent deletion.
- **Background deletion:** delete the parent and let controllers clean up children in the background.

In Kubernetes, garbage collection uses `ownerReferences` and propagation policies. This is an ownership relationship; an ordinary configuration reference does not necessarily mean the referenced object will be cascade-deleted.

In infrastructure, deleting a network may be blocked while VMs or load balancers still depend on it. The system should surface clear dependency errors rather than forcibly deleting a foundational resource.

### Retain, Backup, and Data Protection

Some resources should not be automatically deleted simply because configuration changed. Persistent volumes, databases, buckets, or encryption keys can hold critical data. Retention policies, backups, snapshots, soft deletes, or approval workflows must be defined.

In Terraform, lifecycle `prevent_destroy` can protect certain resources from unintended destroy plans. This mechanism does not replace backups and does not guard against every deletion path outside Terraform.

## 6. Comparing Create, Update, Replace, and Delete

| Change type | Meaning | Common signal | Risks to manage |
|---|---|---|---|
| Create | Create a new resource identity | Resource does not exist yet | Name collisions, missing dependencies, quota |
| Update | Keep same entity, change mutable fields | Different config, unchanged identity | Concurrent overwrites, rollout, downtime |
| Replace | Replace full representation or swap old entity for new | Immutable fields or change requiring recreate | Data loss, disruption, switching references |
| Delete | Drive resource to absent state | Deletion request or no longer managed per policy | Cascade, finalizers, orphans, retention |

A controller can step through multiple change types during a single convergence. For example: create a new database, update a Secret holding the endpoint, switch the Deployment to the new endpoint, wait for readiness, and then delete the old database. This is a multi-step workflow, not a single atomic operation.

## 7. Idempotency and Retries in the Resource Lifecycle

### Why Must Reconcilers Be Safe to Re-run?

Controllers can receive the same event multiple times, restart after process crashes, or retry when APIs time out. If each run creates a new resource, the system will spawn duplicates and drift out of state.

An idempotent operation is one where repeatedly applying the same intent does not alter the final state after the first application. In desired-state systems, reconciliation should aim for idempotency:

- If the resource already exists with the right config, do not create another.
- If replicas already match, do not keep incrementing.
- If the resource is already absent, repeated deletion requests do not cause unexpected business errors.
- If an update was already applied, retries do not produce unwanted extra side effects.

Idempotency does not mean no repeated requests or no repeated logs. It refers to state outcomes and defined side effects.

### Timeouts Create Uncertain States

Suppose a client sends a create request, and the server creates the resource, but the network drops the response. The client does not know whether the command succeeded. If it sends a new create with a random ID, it may create a duplicate. Using a stable identifier lets the client re-read the resource and compare state before deciding.

For critical operations, use idempotency keys or unique business keys so the server recognizes repeated requests. Do not rely solely on whether the client received HTTP 200 to conclude actual state.

### Retries with Backoff and Limits

When dependencies are not ready or APIs transiently fail, controllers can retry with exponential backoff and jitter to avoid many workers flooding an overloaded service. Distinguish transient errors (timeouts, 429, 5xx) from configuration or permission errors (400, 403) requiring operator fixes.

Unbounded infinite retries can mask errors and generate background load. Record error status, last attempt time, next retry time, and conditions required to recover.

## 8. Drift and Reconciliation

### What Is Drift?

Drift occurs when actual state differs from desired state. Causes can include:

- Operators editing directly in the console.
- Another controller changing the same field.
- Resources self-adjusting via autoscaling.
- A previous deployment succeeding only partially.
- An external system modifying managed attributes.

Reconcilers must decide which fields are managed and who has authority to modify them. If the system always overwrites every field, it may break valid changes by other controllers. If it fixes no drift, state can diverge increasingly from policy.

### Field Ownership and Management Authority

In Kubernetes Server-Side Apply, field managers track fields managed by each actor. One controller may own `spec.replicas`, while an autoscaler manages the replica field per configured policy. If two actors write to the same field, conflicts can highlight an ownership issue that needs resolving.

In Terraform, state and resource addresses link resource blocks to real objects. If modified outside Terraform, the next `plan` can detect drift and propose updates to align infrastructure with configuration. However, state can go stale or be lost; protect backend state, locking, and import/move workflows.

### Intentional Ignores

Not every difference must be auto-fixed. Some fields are managed by other systems, allowed to vary dynamically, or populated by the server. Ignore/ownership configuration must document which fields are excluded and why. Ignoring too broadly disables drift detection; managing too broadly causes controllers to fight over authority.

## 9. Dependency Order and Readiness

### Creating According to the Dependency Graph

Suppose an application needs:

1. Network and firewall rules.
2. Database and credentials.
3. Deployment referencing the database.
4. Service and ingress pointing to the Deployment.

This is a dependency graph. Resources can be created in parallel if independent; steps needing references must wait for corresponding dependencies to exist or reach readiness conditions.

~~~mermaid
flowchart TD
    N[Network] --> D[Database]
    N --> W[Workload]
    D --> S[Secret / connection config]
    S --> W
    W --> V[Service]
    V --> I[Ingress]
~~~

Creation order is not necessarily readiness order. An API may return success once an object is persisted while the database is not yet accepting connections or Pods are not Ready. Controllers need observable conditions like readiness probes, endpoint health, or provider status.

### Deleting in Reverse Order When Needed

When tearing down an application, you may need to stop traffic first, stop workloads, delete auxiliary resources, and then delete the network or database. Exact ordering depends on data retention policies and ownership relationships.

Do not assume every dependency graph can simply be reversed. A resource may be shared across multiple applications; deleting one consumer does not authorize deleting a shared provider.

### Avoiding Dependency Cycles

If A waits for B to be ready while B waits for A, the controller may never converge. Detect cycles in the dependency graph or design bootstrap protocols allowing one side to initialize in an incomplete state.

## 10. Terraform Example: Plan, Apply, and Replacement

Terraform is an example of a desired-state tool for infrastructure. Users declare resource blocks; Terraform reads current state, refreshes info from providers, and builds an execution plan before applying.

Conceptual example:

~~~hcl
resource "example_service" "web" {
  name     = "web"
  replicas = 3
  image    = "example/web:v1"
}
~~~

When changing configuration:

~~~hcl
resource "example_service" "web" {
  name     = "web"
  replicas = 5
  image    = "example/web:v2"
}
~~~

Common workflow:

~~~bash
terraform plan
terraform apply
~~~

`plan` shows which resources Terraform expects to create, update, replace, or destroy. Operators can review before applying. This is crucial for high-impact infrastructure changes.

If a provider marks an attribute as requiring recreation, the plan will show replacement. A specific resource can be targeted for replacement when needed using the replace option, after inspecting the plan first:

~~~bash
terraform plan -replace=example_service.web
~~~

Do not use auto-approve or apply blindly in critical environments when procedures require review. Creating new/deleting old, preserving data, and downtime depend on providers and lifecycle rules.

### State Is Not Desired Configuration

Terraform state records links between resource addresses in configuration and real-world objects, along with attributes needed for future runs. Configuration describes what is desired; state is operational tracking data. If state is lost or corrupted, Terraform may fail to recognize resources and propose unexpected create/destroy operations.

When adopting an existing resource, use the appropriate import workflow to bring it under management. Do not add a new resource block and assume the tool automatically recognizes the old resource.

## 11. Safety When Changing and Deleting Resources

### Classifying Impact Levels

Before applying changes, distinguish:

- Configuration changes that can be rolled back quickly.
- Changes requiring rollouts or restarts.
- Changes replacing entities, which may change endpoints or identities.
- Deleting resources with data or dependent relationships.

Changing replicas from 3 to 5 carries different risk than deleting a database or replacing a storage volume. Review workflows should be based on impact type, not just diff line counts.

### Pre-Change and Post-Change Checks

Before applying:

- Inspect diff/plan and identify which resources are created, updated, replaced, or deleted.
- Check permissions, quotas, dependencies, and immutable fields.
- Verify backups/retention for stateful resources.
- Check rollout, readiness, and rollback strategies.
- Check whether changes affect shared resources.

After applying:

- Re-read actual state.
- Confirm readiness or health conditions.
- Check metrics, logs, events, and controller errors.
- Confirm no unintended resources were created or deleted.
- Save results and configuration versions for traceability.

### Rollback Is Not Always Applying the Old Config

Reverting an image to an older version can be a simple rollback if schemas and data are compatible. Yet rolling back database migrations, replacing volumes, or deleting resources that lost data is not as simple as restoring a manifest file.

For irreversible changes, prepare backups, snapshots, bidirectional migrations, or tested recovery procedures. Never promise that every desired-state operation can be automatically undone.

### Least Privilege and Management Scope

Controllers should only hold permissions for the resource types, namespaces, or cloud accounts they need. A misconfiguration deleting the wrong resource can spread widely if a controller holds organization-wide admin privileges. Use scopes, policies, admission controls, and approvals for high-risk operations.

## 12. Testing the Resource Lifecycle

A test should not merely confirm a command returns exit code 0. State and behavior after each change type must be verified.

| Scenario | What to verify |
|---|---|
| First-time create | Resource appears with correct identity and configuration |
| Repeated create | No duplicates spawned; conflicts handled per contract |
| Unchanged config apply | No unnecessary changes; controller converges |
| Single-field update | Only managed field changes; other actors' fields are preserved |
| Concurrent update | Conflict detected; caller re-reads and handles properly |
| Replace | Correct create/delete order; data and references protected |
| Repeated delete | Absent state preserved; no unintended repeated side effects |
| Delete with finalizer | Cleanup completes or errors are clearly observable |
| Drift | Reconciler fixes, alerts, or ignores per ownership policy |
| Dependency not ready | Controller waits and retries with backoff |
| Timeout after sending command | Re-read state before resending non-idempotent operation |

### Testing Convergence

For a fixed desired state, run reconciliation multiple times. Once converged, subsequent runs should produce no new changes unless drift or input changes occur. This is an essential test for idempotency.

### Failure Injection Testing

Simulate API timeouts, lost permissions, full quotas, deleted dependent resources, controller restarts, or incomplete finalizers. Observe whether the system reports accurate state, retries safely, and recovers when conditions are fixed.

### Testing Breaking Changes

Attempt to update an immutable field, alter schemas, or delete a referenced resource. The system must return understandable errors, generate a clear replacement plan, or halt before executing dangerous changes.

## 13. Common Misconceptions

**"Apply is create."** Incorrect. Apply typically creates if absent and updates managed fields if present. Create typically reports a conflict when the identity already exists.

**"Apply always replaces the whole object."** Incorrect. Apply follows merge and field-ownership rules; behavior differs from full-representation replace.

**"Removing a resource from a manifest automatically deletes it."** Not true across all tools. Kubernetes `apply` does not auto-prune solely because an object leaves a file; Terraform proposes destroying managed resources when resource blocks are removed from config, governed by state and lifecycle.

**"Update and replace are the same."** Incorrect. Update keeps the same entity and modifies mutable fields; replace may swap the whole representation or destroy/create a new entity.

**"Delete succeeded means data vanished immediately."** Not necessarily. Finalizers, cascades, providers, and async cleanup jobs can extend the process.

**"Re-running commands is always safe."** Incorrect if operations generate new IDs, send notifications, or execute non-idempotent side effects. Stable identifiers and duplicate detection are required.

**"A reconciler can fix every drift."** It should not. Fields may be owned by other actors or allowed to change dynamically. Ownership must be clear.

**"Rollback is always re-applying the old manifest."** Incorrect for data-destructive changes, schema migrations, or irreversible replacements.

## 14. Check Your Understanding

1. How does desired state differ from observed state? Why must controllers repeat reconciliation?
2. When do you use create, apply, update, patch, and replace? How do they differ?
3. Why can changing an immutable field require replacement?
4. How do create-before-destroy and destroy-before-create affect downtime and data?
5. Why does removing an object from a manifest not necessarily make Kubernetes delete it?
6. What problems do finalizers and owner references solve during deletion?
7. How does field ownership prevent conflicts between controllers?
8. An API times out after create. How do you avoid creating duplicates on retry?
9. Which conditions should be checked before deleting a database or volume?
10. How do you test that a reconciler is idempotent and convergent?

When managing resource lifecycles via desired state, clearly define identity, field ownership, create/update/replace/delete semantics, and convergence conditions. Separate change requests from observed results, inspect diffs before applying, and design safe retries. Doing so makes systems repeatable, resilient to failures, and consistent across changes.
