# Understanding Partial Success When a Resource Creation Fails

An Infrastructure as Code (IaC) deployment can successfully create several resources and then fail while creating another. For example, the tool may have created the network, subnet, and security group, only for the API to reject server creation due to quota exhaustion. Another situation is when the API accepts a database creation request and the resource actually exists, yet the tool times out before confirming the final status.

This is **partial success**. It happens because provisioning typically consists of multiple independent and dependent operations across multiple APIs that may run in parallel and are not wrapped in a single atomic transaction. When one operation fails, completed operations are not automatically rolled back in full.

It is critical to determine exactly which resources were created, which are in an intermediate state, what state records currently hold, and what changes the next step might trigger. Re-running apply immediately or deleting state without checking can cause duplicate resources, leave orphaned resources behind, or destroy a component already in use.

## 1. What Is Partial Success in IaC?

Partial success is a state where part of a deployment has completed while one or more other operations failed or have an undetermined outcome.

For example, an environment needs a VPC, subnet, security group, application server, and load balancer. If the VPC, subnet, and security group were created, but creating the server failed, the system already has partial infrastructure. The load balancer may not be created because it depends on the server or target group. The final state is not "nothing happened."

| Situation | Possible actual state | Clarification action needed |
|---|---|---|
| API rejected before creation | Resource does not exist | Fix root cause and retry |
| API accepted request but client timed out | Resource may be creating or already exist | Query API to determine status |
| Resource created but follow-up config step failed | Resource exists but is incomplete | Check attributes and missing steps |
| Resource created, dependent resource failed | Part of the graph completed | Keep valid resources, handle failed dependency |
| Provider errored after receiving ID | Resource may or may not be recorded in state | Reconcile state and actual state |
| Pipeline cancelled mid-run | Operations may still be running or resources created | Confirm process ended, then inspect |

Outcomes must be determined from logs, state, and the target platform. Looking only at a non-zero exit code or an apply failed message is not enough to conclude that no resources were created.

## 2. Why Is an Apply Not an Atomic Transaction?

An atomic transaction typically means all operations within the transaction either succeed together or roll back together. Infrastructure provisioning rarely provides such guarantees across multiple resources and multiple services.

A single apply may call APIs to create a VPC, wait for the VPC to become ready, create a subnet, create a security group, create a server, wait for the server to enter a running state, and register the server with a load balancer. These operations can span multiple APIs, each with its own state and processing time. Cloud providers often handle some requests asynchronously.

Therefore:

- Successfully created resources can remain present after a failure.
- A submitted operation can complete on the platform even if the client timed out.
- A resource may exist but not yet be ready for the application.
- Independent resources may be processed in parallel.
- Resources depending on the failed operation usually cannot proceed in order.
- Cleanup or rollback, if needed, must be an intentional process.

Do not assume the IaC tool will automatically delete every resource created prior to an error. Keeping or reclaiming each resource must be decided based on actual state, dependencies, and recovery goals.

## 3. How Does the Dependency Graph Affect Outcomes When a Resource Fails?

IaC tools use a dependency graph to determine operation ordering. A resource should only be processed after its required prerequisite components are ready.

~~~mermaid
flowchart TD
    V["VPC"] --> S["Subnet"]
    V --> G["Security group"]
    S --> I["Application instance"]
    G --> I
    I --> T["Target group registration"]
    T --> L["Load balancer"]
    V --> D["Database subnet"]
    D --> DB["Database"]
    DB --> APP["Application configuration"]
    I --> APP
~~~

Suppose database creation fails:

- The VPC and database subnet may already have been created successfully.
- The database is not created or its creation outcome is undetermined.
- Steps depending on the database, such as application connection configuration, may not run.
- The server creation branch or independent resources may have completed if they do not depend on the database.

In a graph with multiple branches, a single failure does not necessarily cause other branches to roll back. The scheduler may have already executed independent operations concurrently; operations already started may still complete while the tool handles the error. Exact behavior depends on the tool, provider, and timing of the failure.

When investigating, identify which node failed, whether prerequisite nodes completed, and which nodes had already started. Do not look only at the last line of the log.

## 4. Distinguishing Resource States After an Error

A resource can be in several different states after an API or provider reports an error.

- **Not created:** the API rejected the request before creating the resource. You can fix the cause and retry.
- **Creating:** the API accepted the request, though asynchronous provisioning is not yet finished. Wait or poll status rather than sending a duplicate creation request.
- **Created and ready:** the resource exists and works, but a subsequent step failed. You can keep the resource and continue handling the remainder.
- **Created with incomplete configuration:** the resource exists but lacks rules, associations, attachments, or required settings. Complete the missing steps.
- **Created but not properly recorded in state:** the resource exists on the cloud while state lacks the corresponding mapping. Consider importing or an appropriate sync method.
- **Created and recorded but in a failed state:** state may know about the resource while the target service reports failed or degraded. Fix, replace, or reclaim according to plan.

Some providers may record a resource ID before a post-create wait or read step fails; others may return an error before state receives the identifier. Therefore, there is no universal rule that a failed resource is always present or always absent in state.

## 5. Role of Terraform State in Partial Success

Terraform state links resource addresses in configuration to identifiers and attributes managed by the provider. It lets Terraform know which resources exist and compute changes on subsequent runs.

After a failed apply, state may already record resources created successfully beforehand. Depending on the resource, provider, and stage where the error occurred, state may also contain information for resources whose creation or post-create read did not finish.

Keep three points in mind:

1. **A failed apply does not mean state is unchanged.** Completed resources may already be recorded.
2. **A resource absent from state may still exist.** The API may have created the resource while the provider did not finish recording it.
3. **State does not replace observing actual state.** Cross-check with platform APIs or inventory.

State is critical data and may contain sensitive information. When backing up or inspecting state, use the backend and proper protection procedures. Never paste state contents into unprotected logs, tickets, or chats.

## 6. Example: Server Creation Fails After Network Is Created

Consider a Terraform configuration:

~~~hcl
resource "aws_vpc" "app" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name = "app-test-vpc"
  }
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.app.id
  cidr_block = "10.40.1.0/24"
}

resource "aws_security_group" "app" {
  name   = "app-test-sg"
  vpc_id = aws_vpc.app.id
}

resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.app.id
  vpc_security_group_ids = [aws_security_group.app.id]
}
~~~

Suppose the VPC, subnet, and security group are created successfully, but the instance creation API returns an error due to quota or instance type unavailability.

The outcome may be that the VPC, subnet, and security group exist on the cloud. The instance does not exist, or the instance creation request is still processing if the error was a timeout. Terraform state may record the three completed resources. The next plan may propose creating only the instance, provided actual state and state are in sync.

Do not immediately delete the VPC and subnet just because the instance failed. The network resources may still be valid and reusable on the next attempt. Verify they belong to the right run and are not used by another system.

## 7. Example: API Times Out Yet the Resource Was Created

A trickier scenario occurs when the provider sends a database creation request. The platform accepts the request and starts creating the instance, but the client times out before receiving the full response.

If apply is re-run immediately, the tool might send a second creation request, hit a duplicate identifier error, create another resource if names are auto-generated, or hit a quota error because the first resource is still provisioning.

The right workflow is to query the platform by expected identifier, tag, request ID, or audit log to learn what the prior request created. If the resource is still creating, wait for its final state using the service's mechanism. If it is ready, determine how to bind it to state. Only consider resending the request if the API confirms no resource exists.

A timeout is an uncertain outcome state; it is not proof that the creation operation completely failed.

## 8. Investigation Runbook After a Failed Apply

When apply reports an error, follow these steps in order to avoid altering the situation before understanding the state.

### Step 1: Stop Duplicate Apply Runs

- Do not re-run the same pipeline repeatedly.
- Confirm the previous apply process has terminated.
- Check whether another job is using the same backend or state.
- Do not `force-unlock` before verifying the lock-holding process has stopped.
- Pause automation that might continue modifying the same resources if permitted by the runbook.

### Step 2: Preserve Evidence

- Keep the full apply log.
- Record start time, error timestamp, and provider/API error codes.
- Record resource addresses, resource IDs, and request IDs if available.
- Record workspace, backend, environment, and commit being deployed.
- Protect plan files, state backups, and logs if they contain sensitive data.

Do not copy secrets or full state into incident tickets. Store only identifiers and necessary evidence per policy.

### Step 3: Identify Which Resources Completed

- Read logs from the beginning to identify operations that succeeded.
- Identify which operation was running when the error occurred.
- Identify which resources were blocked by dependencies.
- Check outputs and IDs returned by the provider.
- Distinguish resource creation errors from health check or post-creation configuration errors.

### Step 4: Inspect State and Actual State

- Check resource addresses in state.
- Use state reading commands or interfaces to determine recorded resources.
- Query cloud inventory or APIs in read-only mode.
- Match IDs, tags, names, accounts, regions, and creation timestamps.
- Look for orphaned resources or resources still in provisioning state.

### Step 5: Choose a Recovery Path

For each resource, decide whether to keep and continue using it, wait for an asynchronous operation to finish, import an existing resource into state, fix configuration and retry, replace a broken resource, or reclaim temporary resources no longer needed. Each decision should be reviewed against dependencies and data risk.

## 9. Useful Terraform Commands During Investigation

The following commands assist with state inspection; they do not automatically solve every partial success case.

List resources managed by state:

~~~bash
terraform state list
~~~

Inspect details of a resource in state:

~~~bash
terraform state show aws_instance.app
~~~

View stored state and outputs:

~~~bash
terraform show
~~~

Generate a plan to reconcile configuration, state, and actual state:

~~~bash
terraform plan
~~~

Generate a refresh-only plan to view state updates based on information read by the provider:

~~~bash
terraform plan -refresh-only
~~~

A refresh-only plan does not modify cloud resources. It helps review how state will be updated to match observed reality. If a resource is missing from state, standard refresh will not automatically discover and manage every orphan resource.

State can be backed up prior to state management operations using the backend's protection procedures. For example, `terraform state pull` outputs current state; the output must be saved in an encrypted location with restricted access since state can contain secrets.

Do not delete state files, remove resource mappings, or hand-edit state JSON to clear errors. Such actions can cause Terraform to lose track of resources still running on the cloud.

## 10. When a Resource Exists Yet Is Missing from State

If investigation confirms a resource was created while state lacks the corresponding address, importing the resource may be necessary for Terraform to continue managing it.

On Terraform versions supporting `import` blocks, configuration can declare:

~~~hcl
import {
  to = aws_instance.app
  id = "i-0123456789abcdef0"
}
~~~

Before importing:

- Identify the exact resource ID and account/region.
- Write a resource block describing the existing resource.
- Check that the resource is not already managed under another state address.
- Verify no other state owns the same resource.
- Generate an import plan and review accompanying changes.

Importing only links an existing resource to a state address. It does not automatically generate a complete configuration and does not guarantee Terraform will not propose updates or replacements afterward. After importing, run a plan and inspect carefully which attributes differ from desired configuration.

If the resource is only temporary and needs deletion, still verify owner, dependencies, and reclamation method. Do not import a resource merely to delete it if another process or tool owns that resource.

## 11. When a Resource Is Recorded in State Yet Gone from Actual State

The opposite case occurs when state still holds a resource address and ID, yet the resource was manually deleted or no longer exists on the platform.

A normal plan may detect the missing resource and propose recreating it if configuration still declares that resource. Before applying, determine:

- Was the resource deleted intentionally or by incident?
- Is there data or an attachment that needs recovery?
- Do dependent resources still reference the old ID?
- Will recreation generate a new endpoint or ID affecting other systems?
- Is restoring from a snapshot or backup needed instead of creating an empty resource?

If the resource is a database or storage holding data, do not assume recreation alone suffices. Restoring, recovering, or migrating data may be required before bringing the application back up.

If the resource was replaced outside IaC, determine whether the new resource should be imported into the old address or managed as a new resource. Execute via supported state operations and review the plan before applying.

## 12. Fix the Cause and Perform a Controlled Retry

After understanding the state, fix the root cause of the error before retrying.

| Root cause | Example | Remediation direction |
|---|---|---|
| Quota/capacity | Instance or IP quota exhausted | Check quota, scale down, or request limit increase |
| Invalid input | Overlapping CIDR, invalid naming convention | Fix variables and validation |
| Permission | Role lacks permission to create resource | Grant appropriate least privilege |
| Dependency not ready | API errors because subnet or policy not ready | Check dependencies and readiness |
| Provider/API timeout | Resource creation exceeds timeout | Verify actual state, adjust timeout when justified |
| Unsupported Region/AZ | Instance type unavailable | Choose a supported configuration |
| Service limit | Exceeded rules, attachments, or API rate | Reduce concurrency or adjust design |
| Policy rejection | Resource fails security requirements | Fix configuration to meet approved policies |

After fixing:

1. Confirm no old apply is still running.
2. Verify resources created on the previous attempt.
3. Sync or import state if needed.
4. Generate a new plan.
5. Review create, update, replace, and destroy actions.
6. Apply only when the plan reflects the right state and target.

Do not repeatedly retry a timed-out operation without knowing whether the prior request was accepted. For APIs supporting idempotency tokens, use the proper mechanism to avoid duplicate creation when resending requests.

## 13. When Should a Failed Resource Be Replaced?

A resource may have been created in a failed state, with invalid configuration, or in an unrecoverable condition. In that case, replacement may be the right path.

Before replacing, verify whether the resource stores unique data or state, whether the new resource can be created in parallel, whether traffic or attachments must be migrated, which dependencies reference the old ID, whether deletion protection or lifecycle guards exist, and whether a snapshot is needed before reclamation.

Terraform supports the `-replace` option to request replacing a specific resource in a plan:

~~~bash
terraform plan -replace=aws_instance.app
~~~

Read the plan to confirm the expected destroy/create operations. Apply only after assessing dependencies, data, and cutover strategy. Replace is not a fix for every create failure; if the resource does not exist or state is incorrect, resolve the mapping first.

For databases or volumes, replacement carries far higher data risk than stateless servers. Choose an appropriate restore, migration, or failover approach.

## 14. Roll Forward and Rollback After Partial Success

There are two common recovery paths.

**Roll forward** means fixing the root cause and continuing to bring the system to the desired state. For example, VPC and subnet were created successfully; the team resolves the quota issue and creates the missing instance.

**Rollback** means returning the system to its pre-change state by reclaiming created resources or restoring previous configuration. For example, a test environment was partially created and is no longer needed; the team generates a destroy plan to reclaim resources from that run.

Rollback is not always safe:

- Resources may have already received new data.
- Other resources may have already started using them.
- Deletion may be irreversible.
- Snapshots or backups may be required before reclamation.
- Some actions outside IaC have no automatic rollback.

In production, roll forward is often preferred if the right state can be restored without destroying data. For isolated ephemeral environments, rollback/destroy may be simpler. The decision depends on incident goals, dependencies, and data policies.

## 15. Avoid Dangerous Actions to Mask Partial Success

Some actions can cause severe divergence between state and infrastructure if misused.

- **Deleting state:** do not delete state to force Terraform to start over. Resources may still exist and become orphaned.
- **`terraform state rm`:** this command removes a resource from state without deleting the cloud resource. Only use it when intentionally stopping management of that resource with another ownership plan in place.
- **Force unlock:** do not force-unlock while an apply is still running or its status is unclear. It can allow two processes to update state concurrently.
- **Repeated blind apply:** can create duplicates or cause more errors if the prior API call is still processing.
- **Arbitrary targeting:** `-target` can skip dependencies or necessary changes in the overall plan. It is a tool for deliberate exceptions, not a default fix for every failed apply.
- **Disabling refresh:** skipping actual state information can hide drift and prevent the plan from reflecting current resources.
- **Manual console deletion:** console actions can break state mappings or dependencies. If intervention is required, document and reconcile via the proper process.

## 16. Recovery Runbook by Outcome Group

After gathering logs, state, and actual state, apply the following decision table:

| Recorded in state? | Actual resource exists? | Status | Remediation direction |
|---|---|---|---|
| Yes | Yes | Healthy resource | Keep and continue processing remaining items |
| Yes | Yes | Resource creating | Wait or poll status; do not send duplicate create |
| Yes | Yes | Failed resource | Evaluate in-place fix, restore, or replace |
| No | Yes | Resource ready | Consider import and reconciliation plan |
| No | Yes | Resource creating/incomplete | Monitor, determine whether to complete or reclaim |
| Yes | No | Resource missing | Determine if intentional; plan recreate or data restore |
| No | No | Not created | Fix root cause and retry |
| Unknown | Unknown | Timeout or lost connection | Query API/audit log before retrying |

Short runbook:

1. Stop retries and confirm the old apply has terminated.
2. Preserve logs, request IDs, and environment details.
3. Inspect state and actual state in read-only mode.
4. List succeeded, failed, creating, and skipped resources.
5. Assess dependencies and data.
6. Choose keep, wait, import, fix and retry, replace, or cleanup.
7. Fix the root cause.
8. Generate a new plan and review all actions.
9. Apply using the right backend, workspace, and identity.
10. Verify services and state post-deployment.
11. Record the incident, decisions, and lessons learned.

## 17. Combined Example: Application Environment Deployment Fails at Database

A pipeline creates a test environment consisting of network, database, and application. The network is created successfully. The database API accepts the request, yet the provider times out waiting for the database to become available. The application is not configured because it depends on the database endpoint.

**Step 1 — Stop retries:** confirm the first pipeline has ended and no other job is using the same state.

**Step 2 — Inspect logs:** find the resource address, request ID, and timeout timestamp. Determine whether the provider timed out during creation or while waiting for readiness.

**Step 3 — Inspect actual state:** query the database by identifier, account, and region. If the database is creating, wait for completion. If already available, record the actual ID and endpoint.

**Step 4 — Inspect state:** verify whether Terraform has already recorded the database. The created network may already be in state.

**Step 5 — Reconcile:** if the database exists yet is missing from state, prepare an appropriate resource block and import per process. If it is already in state, use a plan to see how Terraform observes its state.

**Step 6 — Generate a new plan:** verify the plan does not create a second database, makes no unexpected network changes, and can proceed with application configuration.

**Step 7 — Apply and verify:** complete dependent resources, verify application connectivity to the database, health checks, and test data.

If the database does not exist because the API rejected the request, the team fixes the cause and retries. If the database exists in an unrecoverable state, evaluate snapshots and data before replacing or reclaiming.

This example shows that a timeout error alone is not enough to conclude a resource was not created. Only after cross-checking state and actual state can the team choose a safe recovery path.

## 18. Preventing Partial Success and Reducing Impact

Partial failures cannot be completely eliminated when provisioning across multiple services, but their probability and impact can be reduced.

- Split deployments into components with clear responsibilities and lifecycles.
- Run syntax checks, validate, policy checks, and plan reviews before apply.
- Use an explicit dependency graph and avoid implicit dependencies.
- Check quotas, capacity, and permissions before creating major resources.
- Choose timeouts aligned with realistic provisioning durations.
- Use idempotency tokens if supported by the API.
- Limit concurrency to match API rate limits.
- Apply tags containing owner, environment, and deployment ID.
- Protect the state backend with locking and backups per policy.
- Design stateful resources with backups, retention, and restore procedures.
- Use isolated test environments to rehearse failures.
- Log resource addresses, request IDs, and operation IDs.
- Maintain cleanup jobs for ephemeral resources left behind after failures.
- Build runbooks for import, retry, replace, and rollback.

These measures do not guarantee every apply will succeed. They help the team observe what happened and handle the remainder in a controlled manner.

## 19. Common Misconceptions

**Apply failed means no resources were created.** Some resources may have already completed or may still be creating asynchronously.

**Terraform automatically rolls back all changes prior to an error.** Provisioning is not an atomic transaction across services. Already created resources may remain.

**A resource absent from state definitely does not exist.** The API may have created the resource while the provider did not finish recording it.

**Re-running apply immediately will fix itself.** If the prior request was accepted, the new run may create duplicates or hit conflicts.

**Refresh-only finds all orphan resources.** Refresh mainly reads resources already managed by state; resources outside state require inventory checks and separate import or cleanup.

**Once imported, configuration is automatically right.** Import only links the resource to state. A matching resource block and plan review are still needed.

**Deleting state is a fast recovery method.** It can lose mappings to existing resources and increase orphan resources.

**Targeting the failed resource is enough.** A change can affect dependencies and related resources. Review the full plan and use `-target` only for specific reasons.

## 20. Checklist After a Resource Creation Failure

Immediately after the error:

- Has the old apply ended?
- Is any other pipeline or process using the state?
- Do logs include resource address, request ID, and provider/API error?
- Did the operation fail before or after the API accepted the request?
- Did any independent operations already complete or are they still running?

During investigation:

- Which resources are already in state?
- Which resources currently exist on the cloud?
- Are any resources still provisioning or in a failed state?
- Are there orphan or duplicate resources?
- Which dependencies are blocked by the error?
- Is there data, snapshots, or attachments that need protection?

Before retrying or cleaning up:

- Has the root cause been fixed?
- Do existing resources need to be imported?
- Do we need to wait for an asynchronous operation to finish?
- Could a retry create duplicate resources?
- Will replace or destroy impact data and services?
- Has the new plan been fully reviewed?
- Are backend, workspace, account, region, and credentials confirmed?

After recovery:

- Does state accurately map to actual resources?
- Have dependencies completed?
- Does the service pass health checks and business checks?
- Have temporary or orphan resources been reclaimed?
- Does the incident record capture root cause, decisions, and outcomes?

Understanding partial success prevents teams from equating a deployment error with nothing having happened. When apply fails, stop retries, cross-check logs, state, and actual state, and then choose to keep, wait, import, fix and retry, replace, or clean up according to dependencies. Evidence-based handling restores infrastructure safely and avoids turning an initial failure into a larger incident.
