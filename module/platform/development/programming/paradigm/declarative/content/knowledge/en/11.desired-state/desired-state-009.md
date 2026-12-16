# Previewing Changes and the Gap Between Plan and Reality

In desired-state systems, operators describe the target state to achieve, while a tool or controller compares that state with the currently observed state to determine what needs to be done. Before executing, many tools can generate a preview, diff, or plan showing the expected changes.

Previews help operators understand which resources the system intends to create, modify, replace, or delete. However, a plan only reflects the data the tool read and the assumptions at planning time. When the environment changes, permissions shift, APIs return different data, or execution hits errors, the actual outcome can differ from the plan.

This article explains how to read plans/diffs, distinguish preview from apply, recognize unknown values, detect drift, handle the gap between check time and execution time, as well as verify state after applying. Examples focus on Terraform and Kubernetes; the principles also apply to other configuration deployment tools and desired-state controllers.

## 1. Desired State, Current State, and the Delta

A desired-state system involves at least two concepts:

- **Desired state:** the state declared by users or management systems to reach.
- **Current/observed state:** the state the tool currently observes from resources, APIs, or target systems.

For example, configuration declares a service needs three replicas, while the Kubernetes cluster currently has only two Pods ready. The delta indicates the system has not reached the desired state.

~~~mermaid
flowchart LR
    D["Desired state"] --> C["Compare / compute diff"]
    O["Observed state"] --> C
    C --> P["Change plan"]
    P --> A["Apply / reconcile"]
    A --> O2["New observed state"]
    O2 --> C
~~~

A conceptual representation:

\[
\Delta = DesiredState - ObservedState
\]

Subtraction here is not necessarily arithmetic subtraction. It is a structural comparison to determine which attributes are missing, different, or no longer needed.

### 1.1. Why Preview?

Infrastructure and configuration changes can affect running services. Previews help:

- See which resources will be created, updated, replaced, or deleted.
- Catch unexpected changes before writing to a live environment.
- Understand cascading impacts caused by resource dependencies.
- Verify changes match requirements and permissions.
- Preserve evidence for review, approval, or audit.

Previews are especially valuable when changes involve networking, storage, access permissions, databases, server counts, or shared resources.

### 1.2. Preview Is Not the New State

When a tool generates a plan, it describes a set of intended actions. Resources have not necessarily been altered. Only after the apply step does the system begin issuing write operations or sending requests to APIs.

Thus, distinguish:

| Concept | Question answered |
|---|---|
| Preview/plan | If executed per this plan, what does the tool expect to do? |
| Apply | Which changes is the tool actually executing? |
| Reconcile | How does the system continue observing and adjusting toward desired state? |
| Verify | Does the actual post-execution state meet requirements? |

A successful preview command does not prove changes were applied. Even an apply command finishing successfully does not necessarily prove the application is ready to serve users.

## 2. Lifecycle from Declaration to Verification

A safe deployment workflow typically has these stages:

1. Read desired-state configuration and input variables.
2. Read current state from target systems or state stores.
3. Compute differences and dependencies.
4. Generate plan/diff along with warnings and unknown values.
5. Review impact, policies, and execution permissions.
6. Apply the approved plan.
7. Observe progress and resource states.
8. Verify actual state, then continue reconciling if needed.

~~~mermaid
flowchart TD
    A["Declare desired state"] --> B["Read current state"]
    B --> C["Compute diff / plan"]
    C --> D["Review and approval"]
    D --> E{"Plan still valid?"}
    E -->|No| B
    E -->|Yes| F["Apply"]
    F --> G["Observe resources"]
    G --> H{"Desired conditions met?"}
    H -->|Yes| I["Complete and store evidence"]
    H -->|No| J["Diagnose / continue reconciling"]
    J --> G
~~~

Not every tool exposes every step under the same command names. Some tools combine reading state and planning; some controllers continuously reconcile without a manual apply step. Despite differing interfaces, maintain clear boundaries among prediction, approval, execution, and verification.

## 3. What Do Plans and Diffs Show?

Plans typically list the changes a tool intends to execute. Common change types:

| Change type | Meaning |
|---|---|
| Create | Create a resource that does not yet exist |
| Update in-place | Modify attributes of an existing resource |
| Replace | Delete/recreate or create new then replace old resource |
| Delete | Delete a resource no longer declared or requested for deletion |
| No-op | No changes needed per current model |
| Read/refresh | Read data or refresh observed info; not necessarily a resource change |

Symbols and display formats depend on the tool. For example, Terraform uses plan symbols for create, update, destroy, or replace; Kubernetes diff shows differences between the submitted configuration and the current object per apply mechanics.

### 3.1. Reading Changes by Attribute

Suppose configuration desires a Deployment with three replicas, image version 2.4, and CPU limit 500m. Current state has two replicas, image 2.3, and CPU limit 300m.

A conceptual diff:

~~~diff
replicas: 2 -> 3
image: app:2.3 -> app:2.4
cpu_limit: 300m -> 500m
~~~

Do not just count changed lines. Inspect:

- Which resources are affected?
- Which attributes are mandatory or sensitive?
- Do any changes force resource recreation?
- Which dependent resources are also affected?
- Are any attributes removed or reset to defaults?
- Does the change affect availability or data?

### 3.2. Replacement Changes Can Be Riskier Than Updates

One attribute can update in-place, while another requires recreating the resource. For example, changing a network identifier or an immutable volume attribute may cause the tool to propose replacement.

Replacement can lead to:

- Service disruption.
- Data loss if storage resources are deleted improperly.
- Changes in IP addresses, endpoints, or identities.
- Cascading impacts on dependent resources.
- Higher costs from creating new resources before deleting old ones.

When a plan shows replace or delete, carefully inspect ordering and lifecycle policies. Never infer safety solely because the tool is capable of executing the operation.

### 3.3. Plans Can Contain Indirect Changes

A small input change can impact many resources. For example, changing a subnet can cascade to route tables, network interfaces, firewall rules, or addresses attached to VMs.

Therefore, reviews must examine the entire plan and dependency relationships, not just the configuration line the author just edited.

## 4. Terraform Example: Plan Before Apply

Terraform describes infrastructure via declarative configuration. A small configuration:

~~~hcl
variable "instance_count" {
  type    = number
  default = 2
}

resource "example_instance" "app" {
  count = var.instance_count

  name = format("app-%d", count.index + 1)
  size = "small"
}
~~~

Suppose current state has two instances, and the operator changes `instance_count` to 3. Run:

~~~bash
terraform plan
~~~

Plan reads configuration, state, and provider data to compute intended operations. In this simple case, it shows creating one additional instance.

To save the plan for review and apply that exact plan:

~~~bash
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
~~~

Notes:

- Standard `terraform plan` only generates a plan; it does not alter infrastructure.
- The `-out` flag saves a saved plan for reuse.
- `terraform show` reads the saved plan's contents.
- `terraform apply tfplan` instructs Terraform to execute the saved plan, rather than generating a fresh plan from scratch as `apply` without a plan file does.

Saved plans connect review to a specific apply. Even so, they do not freeze the outside world: APIs, permissions, resources, state, or environmental conditions can still change and cause apply to fail or behave differently per Terraform/provider guarantees.

### 4.1. Plan Without Saved File vs. Saved Plan

Two common workflows:

~~~bash
terraform plan
terraform apply
~~~

In this workflow, `apply` without a saved plan builds a new plan based on the state it reads at apply time. Thus, the previously reviewed plan is not necessarily the plan executed.

For workflows requiring exact review:

~~~bash
terraform plan -out=tfplan
terraform show tfplan
terraform apply tfplan
~~~

Saved plans tie review to a specific plan artifact. If relevant state changes after the saved plan was created, Terraform can reject the apply because the plan is stale. When that happens, generate and review a new plan rather than forcing an outdated one.

### 4.2. Saved Plans Are Sensitive Data

Plan files can contain configuration values and sensitive data Terraform needs to represent the plan. Marking a value as sensitive in output does not mean every saved artifact omits that value.

Practices:

- Restrict read permissions on plan files.
- Never place plan files in public storage.
- Do not attach plans to public logs or tickets without reviewing.
- Use appropriate retention limits and deletion procedures.
- Protect state and backends at the same sensitivity level.

### 4.3. Unknown Values

Some values are only known after another resource is created or the provider returns results. For example, a provider-assigned IP address or ID may be unknown at plan time.

Plans may display those attributes as `unknown` or `known after apply`. This is not an error; it is information the tool cannot determine at planning time.

However, if `unknown` sits on an attribute critical to review, approvers must understand the limitation:

- Final values cannot be verified prior to apply.
- An attribute depending on an unknown may prevent downstream changes from being computed accurately.
- Values must be verified after the resource is created.
- If unknowns could affect safety, access permissions, or cost, split changes into multiple phases.

## 5. Kubernetes Example: Diff and Server-Side Dry-Run

Kubernetes uses the API server to accept and store objects like Deployment, Service, and ConfigMap. Manifests express desired state; controllers in the cluster continue observing and adjusting dependent objects toward that state.

Example manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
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
          image: example/web:2.4
~~~

### 5.1. Viewing Differences

You can run:

~~~bash
kubectl diff -f deployment.yaml
~~~

This command displays expected differences between the supplied configuration and the object currently stored on the API server using server-side apply/dry-run mechanics employed by `kubectl`.

It helps review:

- Replica changes.
- Image or container config changes.
- Label, annotation, or selector changes.
- Which fields are added, modified, or removed per apply semantics.

### 5.2. Server-Side Dry-Run

An apply request can be sent in server-side dry-run mode:

~~~bash
kubectl apply --dry-run=server -f deployment.yaml
~~~

The API server processes the request as a trial operation, running supported validation, defaulting, and admission logic without persisting object changes to cluster storage.

Comparing three operations:

| Command | Purpose | Persists object to cluster? |
|---|---|---|
| `kubectl diff -f ...` | View expected differences | No |
| `kubectl apply --dry-run=server -f ...` | Test request at API server without saving | No |
| `kubectl apply -f ...` | Submit actual change | Yes, if accepted |

Server-side dry-run does not replace real apply. It does not guarantee controllers will create Pods successfully, images can be pulled, volumes can mount, or the application will become Ready.

### 5.3. Admission Webhooks and Dry-Run

Kubernetes admission webhooks declare their side effects. To be dry-run compatible, a webhook must declare appropriate side effects, typically `None` or `NoneOnDryRun` per the API contract. If a webhook does not support dry-run, the API server can reject dry-run requests instead of invoking a webhook that might cause side effects.

This shows that dry-run depends on the components handling the request. A successful dry-run confirms certain API steps accepted the request, not that the entire downstream deployment will succeed.

## 6. Preview Does Not Carry the Same Guarantees Across Tools

The words "dry-run" or "plan" carry different meanings depending on the system.

| Preview type | What it typically checks | Limitations |
|---|---|---|
| Local/static plan | Analyzes config, expressions, and local dependencies | May lack data from target environment |
| Provider-aware plan | Reads state and queries providers to predict changes | Providers/APIs can change afterward |
| Server-side dry-run | Sends trial request to API server and runs compatible validation/admission | Does not persist objects or simulate full controllers/runtime |
| Client-side dry-run | Simulates partial processing client-side | Does not reflect full defaulting, policies, or server state |
| Mock/simulation | Runs against simulated data or environments | Accuracy depends on simulation model and data |

When reading preview results, ask:

1. Did the tool read real current state?
2. Did it call real APIs or providers?
3. Did it run server-side admission, validation, or policies?
4. Did it execute any side effects?
5. Does it include controllers and asynchronous tasks?
6. Which parts are merely predictions or simulations?

Do not assume "dry-run has no side effects" solely from the command name. Read the contract of the tool and its plugins.

## 7. Drift: Reality Has Diverged from Configuration or State

**Configuration drift** occurs when actual state differs from the state expected by configuration or management systems.

Drift can arise when:

- An operator edits resources directly in the console.
- Another system updates the same resource.
- Another controller modifies a shared field.
- A provider automatically updates attributes or status.
- Resources are created/deleted outside the management tool.
- The state file no longer accurately reflects infrastructure.
- A manual change occurs while a pipeline is running.

### 7.1. Drift Between Desired State and Observed State

For example, a manifest desires three replicas, but an operator edits the Deployment to five replicas. The next reconciliation pass can restore replicas to three if that field is controller-managed.

In Terraform, if infrastructure is modified outside Terraform, a plan with refresh can detect discrepancies between state/configuration and the provider. The tool can propose updating or restoring the resource per configuration.

### 7.2. Distinguishing Drift from Desired Changes

Not every difference is an error. A difference may be:

- Out-of-band drift.
- A valid approved change not yet updated in configuration.
- System-generated values.
- Fields owned by another controller.
- Temporary divergence during convergence.

Before "fixing drift", verify the source of truth for that attribute. If two controllers co-manage a field, they may continuously overwrite each other.

### 7.3. Refresh and Reconcile

Refresh reads current state to update the tool's knowledge. Reconcile compares observed state with desired state and takes action to reduce discrepancies.

The two activities are related but not synonymous:

- Refresh may only update stored state or observed data.
- Reconcile may create/modify/delete resources to move toward desired state.

A refresh alone does not fix drift. A single reconcile also does not guarantee every resource converges immediately.

## 8. The Time Gap Between Plan and Apply

A plan is generated at one moment. Apply happens later. During that gap, the environment can change.

For example:

1. Pipeline A reads available quota and plans creating two VMs.
2. Pipeline B creates other VMs, consuming quota.
3. Pipeline A applies the old plan.
4. Provider rejects VM creation because quota is no longer sufficient.

The initial plan may have been completely valid given data at creation time, yet conditions changed before execution.

### 8.1. Time-of-Check to Time-of-Use (TOCTOU)

This is the gap between checking a condition and using the check result. If resources change between the two moments, decisions built on the stale check may no longer hold.

Risk mitigation:

- Use saved plans or artifacts tied to a specific review.
- Use state locking when supported by backend and tool.
- Limit time elapsed between plan and apply.
- Generate a fresh plan if relevant changes occur.
- Re-check state and permissions right before sensitive operations.
- Coordinate pipelines to prevent concurrent modifications to the same resource set.

Locks generally protect only a state scope or operations managed by that tool. They do not block manual cloud console changes or changes from external systems.

### 8.2. Plans Can Become Stale

A stale plan is one generated from a state that no longer matches the current environment. Signs:

- State serial/version has changed.
- Dependent resources were modified.
- Providers return different data.
- Variables or configuration files changed.
- Permissions or policies no longer match planning time.

When a plan becomes invalid, refresh/replan and re-review. Do not force using an old artifact merely because it was once approved.

### 8.3. Approvals Also Have Expiration

An approval is not a permanent license. If the plan changes, resources drift, or wait time grows too long, the risk scope may differ from what the approver inspected.

Workflows can enforce:

- Plan validity expiration windows.
- Mandatory replan conditions.
- Change thresholds requiring re-approval.
- Designated signers confirming data-destructive changes.

## 9. Apply Is Not an Atomic Transaction

A plan may contain many operations. During apply, some operations succeed before another fails.

For example:

- New network created.
- First VM created.
- Second VM fails due to quota.
- DNS configuration not updated yet.

The outcome can be a partial state rather than rolling back all changes like a database transaction.

### 9.1. Handling Partial States

When apply fails:

1. Read logs and identify succeeded/failed operations.
2. Re-read current state instead of assuming all operations rolled back.
3. Check for partially created or leftover resources.
4. Determine whether the error can be fixed and retried or needs intervention.
5. Generate a new plan from the current state.
6. Re-review changes before proceeding.

Do not blindly re-run a script with side effects without knowing the state after the previous run.

### 9.2. Operation Order and Dependencies

Engines can order operations via a dependency graph. Even so:

- Not all operations can run in parallel.
- Created resources may need time to become ready.
- APIs can return success before services are actually operational.
- Some changes must wait for propagation or eventual consistency.

Plan reviews should pay attention to replace, destroy, dependencies, and lifecycle ordering. Post-apply verification must inspect application state, not just command exit codes.

## 10. Desired-State Controllers and the Reconciliation Loop

In the controller model, the system continuously:

1. Observes current state.
2. Compares against desired state.
3. Computes required actions.
4. Executes actions.
5. Re-observes and repeats.

This is the **reconciliation loop**. A controller does not run just once to "apply config"; it maintains state over time.

Kubernetes Deployment example:

- Desired state: `replicas = 3`.
- Observed state: only 2 Pods ready.
- Deployment controller/ReplicaSet controller adjusts Pod count.
- Scheduler and kubelet handle placing Pods and running containers.
- Controller keeps observing until conditions are met or errors arise.

### 10.1. Object Preview Differs from System Convergence Preview

`kubectl diff` focuses on differences of the object submitted to the API server. It is not a full simulation of every action all controllers, schedulers, kubelets, storage plugins, and applications will perform afterward.

For example, a manifest is valid and saved successfully, yet:

- Nodes lack sufficient CPU/memory.
- Image registry is unreachable.
- Referenced Secret does not exist.
- Persistent volume cannot attach.
- Readiness probes continuously fail.

Therefore, after apply, inspect rollouts, events, Pod conditions, logs, and application signals.

### 10.2. Eventual Consistency

Some distributed systems do not update every component simultaneously. After apply, different APIs or controllers may observe the new state at different times.

Hence, verification should include:

- Reasonable timeouts.
- Specific readiness conditions.
- Bounded retries.
- Distinguishing in-progress states from error states.
- Final evidence of achieved state.

Do not merely wait a fixed duration and assume everything has converged.

## 11. Idempotency and Retryability

An idempotent operation has the property that executing the same request repeatedly under the same conditions does not change the final outcome after the first run.

In desired-state systems, reconciliation is usually designed to be idempotent: if current state already matches desired state, the controller needs no further changes.

For example:

- Setting `replicas` to 3 multiple times should not spawn more than 3 replicas.
- Ensuring a label has a specific value should not duplicate the object.
- Creating a resource by stable identity must handle the case where the resource already exists.

### 11.1. Idempotent Does Not Mean Free of Side Effects

A reconciliation run may send API requests, write logs, emit events, or trigger external systems. Even if final state matches, call counts and side effects can still differ.

For example, a script that emails every time it runs can keep config accurate while being non-idempotent in user impact.

### 11.2. Retrying After Errors

Retries are safer when:

- Operations carry idempotency keys or stable identifiers.
- Controllers can re-read state before creating.
- APIs support version/`resourceVersion` conditional updates.
- It is possible to determine whether the prior operation succeeded.
- External side effects are isolated and controlled.

Do not assume every provider action is idempotent simply because the tool uses desired state.

## 12. Field Ownership Policies and Multiple Controllers

In multi-actor systems, know who owns each attribute.

For example:

- Terraform manages networks and databases.
- Kubernetes operator manages database config inside the cluster.
- Autoscaler manages replica counts.
- Operators may update annotations for investigation.

If multiple controllers write to the same field, this can happen:

- Controller A sets `replicas = 3`.
- Controller B sets `replicas = 5`.
- Controller A reconciles back to 3.
- Controller B sets back to 5.

The system fails to converge because two desired sources conflict.

### 12.1. Field Ownership

Some APIs, such as Kubernetes Server-Side Apply, track field managers and field ownership. This helps catch conflicts when multiple managers try to control the same field.

Field ownership does not automatically resolve every business conflict. Operations teams still must decide:

- Which controller is the primary owner?
- Which fields may be overridden?
- Which fields are managed by autoscalers or operators?
- Is intentional ownership handoff needed?

### 12.2. Drift Caused by Other Controllers

A difference in a diff is not necessarily a change to apply. It may be an attribute managed by another controller or a value defaulted by the API server.

Before adding configuration to "fix" a difference, check field ownership and semantics. Otherwise, the tool may continually fight against another controller.

## 13. Reviewing Plans Before Approval

Reviewers should inspect plans by impact level.

### 13.1. Scope

- Are workspace, project, cluster, namespace, and environment right?
- Are account, region, or subscription right?
- Are configuration version and input variables right?
- Does the plan include resources outside the requested scope?

### 13.2. Impact

- Are there any destroy or replace operations?
- Are there changes to networking, firewalls, IAM, or secrets?
- Does it affect persistent storage or long-lived data?
- Does it alter capacity, quotas, cost, or availability?
- Are dependent resources indirectly affected?

### 13.3. Certainty

- Are any critical values unknown?
- Was the plan generated from the latest state?
- Are there provider or admission warnings?
- Did any changes happen after planning time?
- Does a fresh plan need to be generated before apply?

### 13.4. Recoverability

- Are appropriate backups or snapshots in place?
- Is there a rollback or forward-fix path?
- Could apply leave a partial state?
- Who monitors the rollout and halt criteria?
- Is there a plan if the service fails to converge?

Never approve merely because the change count is small. A single change to access permissions or storage can carry greater impact than hundreds of metadata edits.

## 14. CI/CD Workflows for Plan and Apply

A common pipeline separates jobs into:

~~~mermaid
flowchart TD
    A["Commit configuration"] --> B["Validate and lint"]
    B --> C["Generate plan/diff"]
    C --> D["Save artifact and report"]
    D --> E["Review / approval"]
    E --> F{"Artifact still valid?"}
    F -->|No| C
    F -->|Yes| G["Apply exact artifact"]
    G --> H["Verify / rollout"]
    H --> I{"Conditions met?"}
    I -->|Yes| J["Record completion"]
    I -->|No| K["Halt rollout / diagnose"]
~~~

### 14.1. Binding Plans to Commits and Environments

Plan artifacts should carry metadata:

- Configuration commit or revision.
- Workspace/environment/cluster.
- Tool and provider versions.
- Plan creation timestamp.
- Triggering user or pipeline.
- Related input variables and state source.
- Artifact hash or identifier to guarantee applying the exact reviewed build.

This prevents accidentally applying a plan from another branch, workspace, or environment.

### 14.2. Do Not Arbitrarily Reuse Stale Artifacts

If new commits arrive, state changes, or the plan expires, regenerate the plan. Approvals bind to a specific diff; if the diff changes, re-review per policy.

### 14.3. Separating Plan and Apply Permissions

In critical environments, read/plan permissions can be broader than apply permissions. Reviewers can inspect proposed changes without write access to target systems. Apply jobs run under controlled identities and privileges.

Separating permissions reduces the risk of unreviewed changes going straight to production.

## 15. Rollback, Forward-Fix, and Recovery

Not every desired-state change can be rolled back by re-running the old configuration.

For example:

- Deleting a database can cause data loss.
- Schema changes may not be backward-compatible.
- Deploying a new image may execute irreversible migrations.
- Deleting a volume may not be recoverable via manifest alone.
- An IP address or resource identity may not be reallocated identically.

### 15.1. Rollback Is Not Always Symmetric

A plan creating a resource can be reversed by deleting the resource, yet a plan deleting data cannot always be reversed by recreating an object with the same name.

Before applying, determine:

- Is the operation data-destructive?
- Are backups restorable and verified?
- Does rollback require preserving the exact identity?
- Have external dependencies changed?

### 15.2. Forward-Fix

In some cases, better recovery comes from making a new change that moves the system to a desired state rather than undoing every step. For example, if a new image fails, redeploy the previous image via a new plan after inspecting current state.

Both rollback and forward-fix must build upon the latest current state. Do not assume pre-apply state remains intact.

## 16. Post-Apply Observation and Verification

After apply, verify across multiple layers:

| Layer | What to check |
|---|---|
| Deployment tool | Apply status, provider errors, incomplete operations |
| Resources | Do objects/instances/volumes/networks exist with right attributes? |
| Controllers | Did reconciliation finish? Any conflicts or continuous retries? |
| Workloads | Are Pods, services, processes, or jobs ready? |
| Application | Health checks, real requests, logs, and metrics |
| Business flows | Are critical user flows or tasks working? |

Kubernetes example:

~~~bash
kubectl rollout status deployment/web
kubectl get deployment web
kubectl get pods -l app=web
kubectl describe deployment web
~~~

These commands provide evidence of rollout and workload state. If the application exposes health endpoints or smoke tests, verify at the application layer too.

### 16.1. Apply Success Does Not Equal Convergence

An API may accept an object while controllers have not finished work. The apply command may exit 0 while Pods are Pending or the app is not Ready.

Thus, completion criteria should be defined by target states, such as:

- Sufficient Ready replicas.
- Health endpoint returns success.
- No new errors in logs.
- Business probe requests succeed.
- Resources do not keep drifting over an appropriate observation window.

## 17. Example: Analyzing a Plan Before Applying

Suppose a plan displays:

| Resource | Change | Initial assessment |
|---|---|---|
| Deployment/web | replicas 2 → 3 | Increase capacity |
| Deployment/web | image 2.3 → 2.4 | Upgrade app version |
| Service/web | Unchanged | No expected difference |
| PersistentVolumeClaim/data | Replace | Change may impact data |
| NetworkPolicy/web | Add ingress rule | Alters access surface |

Do not approve the whole plan merely because the stated goal was upgrading the image. Investigate why the PVC is being replaced and which sources the new ingress rule allows.

Review workflow:

1. Confirm whether PVC replacement genuinely belongs to the requested change.
2. Inspect the immutable attribute causing the tool to propose replace.
3. Verify backups, retention, and data impact.
4. Check whether the ingress rule restricts namespaces, labels, and ports properly.
5. Confirm the new image has been tested.
6. Regenerate the plan after edits if the diff changes.
7. Apply the exact approved artifact.
8. Verify rollout and inspect data after apply.

This example illustrates that preview is most valuable when reviewers understand the business meaning of each change rather than merely reading tool symbols.

## 18. Common Mistakes When Using Previews

### 18.1. Treating Preview as a Guarantee

A plan is a prediction based on current data and models. Providers/APIs can change, resources can be modified, or operations can fail.

### 18.2. Reviewing One Plan and Applying Another

If apply builds a fresh plan on its own, it may perform changes never reviewed. In workflows needing strict approval, apply the saved plan or artifact tied to the review and verify its validity.

### 18.3. Ignoring Unknown Values

Unknowns can sit on critical attributes. When post-apply values are unknown, note what could not be reviewed and define follow-up verification steps.

### 18.4. Confusing Object Diff with System-Wide Diff

`kubectl diff` does not simulate all behavior of schedulers, kubelets, CSI drivers, and applications. Terraform plans also do not guarantee runtime behavior of services once infrastructure is provisioned.

### 18.5. Not Checking Drift Before Apply

Out-of-band changes can invalidate an old plan. Re-read state and generate a new plan whenever relevant changes occur.

### 18.6. Assuming Apply Has Atomic Rollback

Part of the operations may have succeeded before a failure. Always re-read actual state and build the next plan from that state.

### 18.7. Not Defining Field Ownership

Two controllers writing the same attribute can create overwrite loops. Assign owners per field or resource scope.

## 19. Practical Workflow and Checklist

Before previewing:

1. Confirm the right environment, account, region, cluster, and namespace.
2. Confirm configuration revision and tool/provider versions.
3. Verify input variables, secrets, and data sources.
4. Identify source of truth and field ownership.

During review:

1. Inspect all affected resources.
2. Look for deletes, replaces, and access permission changes.
3. Check unknown values and warnings.
4. Examine dependencies and indirect changes.
5. Confirm the plan is not stale.
6. Record reasons for approval or rejection.

Before applying:

1. Confirm the artifact matches the right commit and environment.
2. Confirm approval is still valid.
3. Check state/locks and out-of-band changes.
4. Use the exact reviewed artifact.
5. Prepare backups, rollback, or forward-fix as needed.

After applying:

1. Inspect operation status and errors.
2. Re-read actual resources.
3. Wait for controllers to converge per specific conditions.
4. Verify workload and application health.
5. Check for remaining drift.
6. Store logs, plans, approvals, and verification evidence per policy.

## 20. Self-Check Exercises

### Exercise 1: Distinguishing Plan and Apply

A plan command states it will create two VMs. Explain what has been verified and what has not happened yet. State what evidence is needed to conclude the VMs have been created.

### Exercise 2: Unknown Values

A plan shows an IP address as `unknown until apply`. What limitations must the reviewer note and what must be verified after creating the resource?

### Exercise 3: Drift

A manifest declares `replicas = 3`, but the cluster currently has `replicas = 5` due to a manual edit. Identify potential sources of drift and how to find the owner of the `replicas` field.

### Exercise 4: TOCTOU

A plan was approved at 9:00, yet another pipeline altered the same resource at 9:10. The first pipeline intends to apply at 9:15. State the conditions to check before applying and when a new plan must be generated.

### Exercise 5: Partial Apply

A plan has five operations; the first three succeed and the fourth fails. Describe how to determine current state and plan recovery.

### Exercise 6: Kubernetes Dry-Run

`kubectl apply --dry-run=server` succeeds, yet after apply the Pod stays in `Pending`. Why are the two results not contradictory? List next diagnostic steps.

### Exercise 7: Reviewing a Plan

An image-upgrade plan also includes replacing a `PersistentVolumeClaim` and expanding a `NetworkPolicy`. Draft a review checklist before approving.

## 21. Key Takeaways

Previews, diffs, and plans predict changes from desired state and current state at check time. They are review and planning tools, not proof that changes have been executed or that the system has converged.

The gap between plan and apply can introduce stale plans, drift, and TOCTOU issues. Apply can partially fail, produce side effects, or only complete persisting configuration while controllers are still working. Therefore, bind approvals to exact artifacts, re-verify conditions before execution, clarify field ownership, and verify resource and application states after apply.

A reliable desired-state workflow always clearly distinguishes what was declared, what was observed, what was planned, what was actually done, and what has been verified.
