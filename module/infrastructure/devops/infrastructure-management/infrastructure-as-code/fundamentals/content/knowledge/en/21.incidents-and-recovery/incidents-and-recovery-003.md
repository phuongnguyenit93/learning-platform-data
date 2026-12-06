# Reading Actual State Before Re-running or Making Manual Fixes

When an Infrastructure as Code (IaC) deployment fails, you cannot assume all changes were rolled back. Some resources may have been created successfully, some partially updated, and another request may have been processed by the API while the runner never received the response. Immediately re-running or making direct console edits without knowing what happened can cause duplicate resources, accidental data deletion, Terraform state divergence, or two processes managing the same resource concurrently.

Before retrying or intervening manually, examine three perspectives: what the IaC configuration requests, what Terraform state records, and what actually exists on the platform. Then cross-check logs, audit events, and API results to determine how far the previous operation progressed. That forms the basis for choosing the right action: continuing deployment, updating state, importing resources, fixing configuration, or performing a controlled recovery.

In the DEVOPS_IAC_FUNDAMENTALS module, reading actual state enables incident handling while preserving the relationship between code, state, and infrastructure. The goal is to restore consistent management before making further changes.

## 1. Why Shouldn't You Re-run Immediately After a Failed Apply?

Terraform executes multiple operations according to a dependency graph. A single apply may create a network, subnet, security group, server, and supporting components in order. If a step in the middle fails, operations completed earlier are not automatically rolled back in full.

For example:

1. Terraform creates the network successfully.
2. Terraform creates the subnet successfully.
3. Terraform sends a request to create an instance.
4. The API creates the instance, but the response times out on the return path.
5. The job reports a failure before it can confirm the final result.

After this failure, the network and subnet may already be recorded in state. The instance may already exist on the platform without state recording it yet, or the API may never have created the instance. Looking solely at the job exit code is insufficient to distinguish these cases.

Blindly retrying can lead to:

- Creating a second instance because the first instance was not recognized as existing.
- Duplicate name errors or identifier conflicts.
- Recreating supporting resources that already exist but were not imported into state.
- Deleting or replacing resources actively used by the application.
- Writing inconsistent state because another pipeline is running.
- Losing trace of the cause and sequence of operations from the previous deployment.

Therefore, the first step is to halt competing changes and verify actual state.

## 2. Three Sources of Information to Cross-Check

During investigation, clearly distinguish three sources:

| Source | Question to answer | Example |
| --- | --- | --- |
| IaC configuration | What state is the system requested to reach? | Module declares one instance with machine size medium |
| Terraform state | Which resources is Terraform managing and what attributes are recorded? | Address `example_instance.app` maps to ID `i-123` |
| Actual state | Which resources exist on the platform and what are their current attributes? | API shows instance `i-123` is running, size medium |

These three sources can diverge after a failed apply. State is management data, not a flawless mirror of infrastructure at every moment. APIs are the source for verifying current state, though how providers read and represent data also has limits.

A reliable conclusion typically combines:

- The deployed configuration and commit.
- Current state and state version history if supported by the backend.
- The plan or saved plan from the previous run.
- Terraform/provider logs and exit codes.
- Platform read-only APIs or CLIs.
- Audit logs, request IDs, or correlation IDs.
- Information about other pipelines or manual actions occurring around the same time.

Do not rely on a single source if an operation can affect critical data or resources.

## 3. First Step: Halt Competing Changes and Preserve Evidence

Before reading state or calling APIs, determine whether any other job is operating on the same environment.

### 3.1. Prevent Multiple Processes from Modifying State Together

- Pause new deployment pipelines targeting the same backend/workspace until the incident is understood.
- Check running jobs, Terraform processes, and state lock status.
- Do not run concurrent applies from a personal machine while the pipeline is still active.
- Do not remove the lock manually just to clear the way for a retry.

State locking prevents concurrent writes when supported by the backend. If a lock persists, determine whether the process holding the lock has exited. Only consider `force-unlock` after confirming the lock is genuinely orphaned and no apply is running; improper execution can allow two processes to write state simultaneously.

### 3.2. Preserve Evidence from the Failed Run

Record:

- Commit, branch, and source code version.
- Terraform CLI, provider, and module versions.
- Backend, workspace, account/project, region, and execution identity.
- The last command run and affected resource addresses.
- Logs from the start of apply until the job stopped.
- Error codes, HTTP status codes, request IDs, and correlation IDs if available.
- The saved plan used, if one exists.
- Operation timestamps and platform audit events.

Logs and plans may contain sensitive data. Store them with proper access controls, scrub secrets before sharing, and never post state or tokens in public channels.

### 3.3. Confirm the Right Environment

Before reading or running any command, verify:

- The backend matches the environment under investigation.
- The workspace or state key is correct.
- The provider targets the right account, subscription/project, and region.
- The identity in use has permissions to read the required state.
- Resource IDs in logs belong to the right scope.

Reading the wrong account or region can cause an existing resource to be mistaken as missing. Do not apply state changes before confirming the exact target.

## 4. Reading Terraform State Before Deciding

State shows which resources Terraform is currently tracking, which addresses map to which IDs, and which attributes the provider has recorded.

### 4.1. List Managed Resources

~~~bash
terraform state list
~~~

This command lists resource addresses present in the state of the current backend/workspace. Cross-check the list against the resources the recent apply operated on.

If a resource intended for creation does not appear in state, that does not prove the resource does not exist on the platform. The API may have created it before the client could record the result.

### 4.2. Inspect Details of a Resource

~~~bash
terraform state show example_instance.app
~~~

This command displays attributes stored in state for the resource address. Compare the ID, name, zone, subnet, tags, and key attributes against logs and data read from the platform.

`terraform state show` is a read-only state operation; it does not modify remote resources. However, output may contain sensitive data. Do not copy full output into broadly accessible logs or tickets.

### 4.3. Inspect Overall State

~~~bash
terraform show
~~~

This command shows the configuration and state known to Terraform from the current state. JSON output can be used for automated analysis:

~~~bash
terraform show -json
~~~

JSON state can contain secrets, sensitive values, or internal data. Export and store only when needed, restrict access, and avoid printing full contents into CI logs.

### 4.4. Back Up State When Necessary

For backends supporting version history, identify the state versions before and after the failed apply. When a copy is needed for investigation, you can use:

~~~bash
terraform state pull
~~~

This command exports current state. `state pull` does not modify resources, though returned data may contain secrets. Store the copy in a protected, encrypted repository with restricted access.

Do not hand-edit state JSON to make the resource list resemble the desired state. If state needs recovery or migration, use supported procedures and state commands with clear backups and reviews.

## 5. Reading Actual State on the Platform

After learning what Terraform records, verify resources directly via platform APIs or read-only tools.

### 5.1. Query by Identifier

Prefer querying by resource ID obtained from state, logs, or API responses. Check:

- Does the resource exist?
- Are the ID, name, account, and region correct?
- Is the current status provisioning, ready, failed, deleting, or terminated?
- Do key attributes match requirements?
- Does the resource have tags/labels identifying owner or deployment run?
- Were any resources with duplicate names or purposes created during the incident window?

If the resource does not yet have an ID in state, search by stable identifiers such as request ID, naming conventions, environment tags, or audit events. Do not delete a resource merely because no mapping is found in state.

### 5.2. Read Audit Logs and Operation History

Audit logs help determine:

- Which APIs were called.
- Which identity made the request.
- Whether the request succeeded, was denied, or timed out.
- When the operation occurred and on which resource ID.
- Whether another person or system modified the resource after the apply.

If the API provides a request ID or correlation ID, use it to link provider logs with service logs. This is especially useful when the client times out while the platform may have processed the request.

### 5.3. Distinguish Intermediate States from Terminal States

A resource may be created without being ready. For example, a VM may be provisioning, a database may be initializing, or a newly created role may not have propagated across all IAM services yet.

Do not treat a resource in an intermediate state as failed and immediately create another one. Use status-reading APIs, waiters, or health checks with timeouts to determine when the resource reaches a ready state.

## 6. Reconciling State and Actual Infrastructure

After collecting enough evidence, classify each resource into one of the following cases:

| State | Actual infrastructure | Interpretation | Potentially appropriate action |
| --- | --- | --- | --- |
| Resource present | Matching resource exists | Mapping may still be valid | Check attributes, refresh/plan, then decide next step |
| Resource absent | Resource exists | Resource may have been created outside Terraform or apply did not record it | Verify ID, then import or follow management onboarding process |
| Resource present | Resource absent | Resource deleted outside Terraform or ID no longer valid | Verify account/region and refresh-only; then assess whether config needs recreation |
| Resource present | Resource exists with different attributes | Drift exists or provider does not yet reflect reality | Confirm desired state, generate appropriate plan |
| Resource present | Multiple similar resources exist | Possible duplicate creation or old/new versions coexist | Determine owner and dependencies before deleting or importing |
| Unknown | Undetermined | Insufficient evidence or API failing | Halt write operations and continue investigation |

Do not automatically delete resources absent from state. They could be managed by another team, shared resources, or newly created resources awaiting import.

## 7. Using Refresh-Only to Update State After Verification

Terraform can re-read actual state via providers and propose state updates using refresh-only mode.

### 7.1. Create a Refresh-Only Plan

~~~bash
terraform plan -refresh-only
~~~

This command reads platform state and displays proposed state changes. It does not modify remote resources. Inspect which resources are updated or considered no longer present.

If the provider reports a resource not found, first verify the right account, region, permissions, and ID. A permission error or misconfigured endpoint can be misinterpreted as a missing resource.

### 7.2. Apply Refresh-Only Once Approved

~~~bash
terraform apply -refresh-only
~~~

This command records what the provider observed into state. It does not bring resources back to the desired configuration. If reality differs from configuration, a normal plan afterward may still propose modifying resources.

You can save and review the plan before writing state:

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show -no-color refresh.tfplan
terraform apply refresh.tfplan
~~~

Plan files and outputs may contain sensitive data. Use only within the verified environment, backend, and workspace.

### 7.3. Refresh-Only Is Not Mandatory for Every Incident

Standard `terraform plan` normally performs a refresh during planning. If the goal is restoring infrastructure to the desired configuration, you can generate a standard plan after verifying state and remote reality.

Refresh-only is suitable when recording an approved out-of-band change or syncing state after verifying resources. Do not use refresh-only merely to silence drift alerts without deciding whether to keep the actual change.

## 8. When a Resource Exists Yet Is Missing from State

This situation can occur when:

- The API created the resource while the runner timed out before recording it.
- Someone created the resource outside Terraform.
- State lost the mapping during a refactor.
- Another tool created the resource for the same purpose.

If verification confirms the resource belongs within Terraform's management scope, an import may be needed.

### 8.1. Importing via Command

Example:

~~~bash
terraform import example_instance.app i-0123456789abcdef0
~~~

The `import` command links an existing resource to a resource address in state. It does not create a new instance. After importing, inspect configuration and run a plan to see if Terraform wants to change any attributes.

Do not import based solely on similar names. Verify ID, account, region, owner, and resource type to avoid binding the wrong resource.

### 8.2. Importing via Import Block

On Terraform versions supporting `import` blocks, onboarding can be declared in configuration:

~~~hcl
import {
  to = example_instance.app
  id = "i-0123456789abcdef0"
}
~~~

Then run plan and review the import plan. This approach makes management onboarding visible in code and the review workflow.

### 8.3. Verify Configuration After Import

Importing only creates the mapping in state. It does not automatically generate the full desired configuration or guarantee the resource has no drift.

After importing:

1. Inspect state to confirm the address maps to the right ID.
2. Compare actual attributes against configuration.
3. Generate a normal plan.
4. Inspect update, replace, or destroy actions carefully.
5. Apply only when the impact is understood and approved.

## 9. When State Has a Resource Yet Infrastructure Is Gone

If the provider confirms the resource was deleted, refresh-only can propose removing that mapping from state. After updating state, a normal plan will reconcile against configuration.

If configuration still declares the resource, Terraform may propose recreating it. Before applying, determine:

- Was the resource deleted intentionally or by incident?
- Does data need to be recovered from backup?
- Is there a replacement resource or another replica serving traffic?
- Was the resource misreported as deleted due to wrong account/region or missing read permissions?
- Will recreation alter endpoints, IDs, or application dependencies?

Recreating an empty database does not equal recovering a database that lost data. If the resource holds data, execute a separate restore/migration procedure before concluding it is safe to recreate.

## 10. When Are Manual Console or Platform CLI Edits Permitted?

Manual edits may be necessary in emergencies, such as isolating an exposed network rule, restoring access, or stopping an impacting resource. However, manual edits introduce out-of-band changes that can cause configuration, state, and infrastructure to diverge.

### 10.1. Preconditions Before Manual Edits

- An incident or change request is recorded.
- Exact account, project, region, and resource ID are verified.
- Owner and blast radius are identified.
- It is known which attributes will change and whether downtime or data loss could result.
- Backups or recovery options exist if the action affects data.
- Pipelines that could overwrite the change during handling are paused.
- Someone is assigned responsibility for verifying and updating IaC afterward.

Do not manually edit state via the backend console or edit state JSON directly. State must be managed through the backend and appropriate Terraform commands.

### 10.2. Record Out-of-Band Changes

After manual intervention, record:

- Operator and timestamp.
- Resource ID and environment.
- Attributes before and after the change.
- Reason and approval.
- Request ID or audit event.
- How the service was verified post-change.
- Decision on whether to keep the change in code or revert to prior configuration.

If the manual change becomes the newly approved state, update IaC code to describe it. If the change is only a temporary emergency measure, set a deadline and plan to return the system to normal management.

### 10.3. Reconcile IaC After Manual Edits

After modifying resources:

1. Re-read actual state via API.
2. Determine whether the change should be kept or reverted.
3. Update configuration if the new state is approved.
4. Run plan or refresh-only plan matching the objective.
5. Review diffs and state updates.
6. Verify the next plan shows no unintended changes.

Do not leave manual changes lingering without an owner or matching code. Otherwise, subsequent pipelines may overwrite the change or create additional drift.

## 11. Do Not Hand-Edit State to Resolve Incidents

State is structured data containing relationships between resource addresses, providers, IDs, and attributes. Editing the state file directly can corrupt its structure or create mappings inconsistent with infrastructure.

Prefer appropriate tools:

| Goal | Common approach | Impact |
| --- | --- | --- |
| Read managed resources | `terraform state list`, `terraform state show` | Read-only on state |
| Record actual state | `terraform plan/apply -refresh-only` | Updates state; does not modify remote resources |
| Onboard existing resource | `terraform import` or `import` block | Adds mapping to state |
| Move address after refactor | `moved` block or `terraform state mv` | Moves state mapping |
| Stop managing while keeping resource | `terraform state rm` | Removes mapping, does not delete actual resource |
| Recover corrupted state | Controlled backend/state restore process | Can modify state; requires backup and review |

`terraform state rm` is not a resource deletion command. If configuration still declares the resource after removing the mapping, the next plan may propose creating another resource. Use it only when intentionally transferring management ownership or preparing to re-import.

`terraform state push` and state replacement operations carry high risk. Use them only when the exact recovery state version has been identified, lineage/serial are verified per process, a backup exists, and backend owners are coordinated.

## 12. Deciding Whether to Retry

Retrying is only safe when the status of the previous call is understood and the error cause may have been resolved.

| Situation | Decision |
| --- | --- |
| Validate failed due to missing variable | Fix input/code and re-run checks |
| API returned 403 due to missing permission | Fix identity/policy; do not retry same request |
| API returned 429 | Reduce concurrency, honor `Retry-After`, bounded retry |
| API returned 5xx on read | May retry with backoff if transient |
| Timeout during resource creation | Query API/state/audit log before resending |
| Apply created some resources then failed | Reconcile each resource before generating a new plan |
| State lock held by running job | Wait or handle the process; do not arbitrarily force-unlock |
| Uncertain whether resource exists | Halt write operations and continue investigation |

### 12.1. Retry with Backoff

For transient errors, use bounded retry counts and increasing wait intervals. Exponential backoff combined with jitter prevents many jobs from sending requests simultaneously.

If the API provides `Retry-After`, respect that value. If a write request may have been processed while the response was lost, query resource status before retrying. Use an idempotency key when supported by the service.

### 12.2. Always Generate a New Plan After State Changes

An old plan may no longer be valid if state or resources changed after it was created. After importing, refresh-only, manual fixes, or state restoration, generate a new plan to evaluate the current state.

Do not reuse an old saved plan simply because the previous apply failed. Do not generate a new plan and auto-apply if changes have not been reviewed per policy.

### 12.3. Be Cautious with `-target`

The `-target` option restricts operations to a subset of the resource graph, yet it should not be used by default to bypass errors or force a pipeline forward. Targeting can leave other required changes unapplied and make overall state harder to understand.

Use it only with a specific reason, clear understanding of affected dependencies, and a plan to run a full plan afterward. Never use `-target` to hide resources in an undetermined state.

## 13. Example: Apply Creates Subnet Yet Times Out Creating Server

Suppose configuration requires creating a subnet and a server in that subnet. The pipeline reports a timeout at the server creation step.

**Step 1 — Preserve the scene:** pause other pipelines on the same state, save logs and request IDs. Confirm backend, workspace, account, and region.

**Step 2 — Read state:** use `terraform state list` and `terraform state show` to check whether the subnet is already in state and whether the server has a mapping.

**Step 3 — Read API:** query the subnet and server by ID, name, or tags. Check whether the server exists or is provisioning; cross-check audit logs to see how far the prior request got.

**Step 4 — Classify:**

- If both subnet and server exist, verify IDs and attributes; do not create another server.
- If the subnet exists and the server does not, generate a new plan to continue the missing portion.
- If the server exists yet is missing from state, verify owner and import the right ID before planning.
- If the API cannot determine status yet, continue investigating and do not resend write requests.

**Step 5 — Reconcile:** after state and infrastructure are reconciled, generate a new plan. Check that the plan performs only the remaining necessary operations.

**Step 6 — Verify:** after deployment completes, verify the server, network interface, subnet, routes, security groups, and health checks. Run a follow-up plan to confirm no unexpected changes remain.

This example shows how the exact same timeout message can lead to different actions. Decisions must rest on actual state and Terraform state, not solely on the last error line.

## 14. Standard Recovery Workflow for IaC Pipelines

A runbook can be structured into stages:

~~~mermaid
flowchart TD
    A["Apply or pipeline failed"] --> B["Stop competing changes"]
    B --> C["Save logs, plan, request ID"]
    C --> D["Verify backend, workspace, identity"]
    D --> E["Read Terraform state"]
    E --> F["Read API and audit logs"]
    F --> G["Reconcile state with remote reality"]
    G --> H{"Status determined?"}
    H -->|No| I["Halt writes, continue investigation"]
    I --> F
    H -->|Yes| J{"Need state update?"}
    J -->|Yes| K["Refresh-only or appropriate import/state move"]
    J -->|No| L["Generate normal plan"]
    K --> L
    L --> M["Review new plan"]
    M --> N{"Approved?"}
    N -->|No| O["Fix config or draft recovery plan"]
    N -->|Yes| P["Controlled apply"]
    P --> Q["Verify API, state, and service"]
    Q --> R["Document and close incident"]
~~~

Detailed sequence:

1. Acknowledge the error and assess impact.
2. Stop competing operations on the same state/resources.
3. Save logs, plan, request ID, and run metadata.
4. Verify environment, identity, and backend.
5. Read current state and state history if available.
6. Query actual state via APIs or read-only tools.
7. Reconcile each resource and determine what completed.
8. Choose state update, import, code fix, data recovery, or approved manual action.
9. Generate a new plan and review all impacts.
10. Apply with the right identity and scope.
11. Verify resources, application, and follow-up plan.
12. Record root cause, remediation, and preventive measures.

## 15. Mistakes to Avoid

- Assuming a failed apply means no resources were created.
- Retrying immediately after a timeout without querying the API.
- Removing a state lock while the old job is still running.
- Hand-editing state JSON to eliminate diffs.
- Using `state rm` when the true intent is deleting the resource.
- Importing resources based only on name without verifying ID and owner.
- Applying refresh-only before deciding whether to accept out-of-band changes.
- Reusing an old plan after state or infrastructure has changed.
- Running commands in the wrong workspace, account, or region.
- Making manual console edits without updating IaC code or logging an exception.
- Using `-target` to dodge errors without an overall reconciliation plan.
- Repeatedly retrying unfixed 4xx or quota errors.

## 16. Checklist Before Retrying or Making Manual Fixes

- Have other pipelines capable of writing to the same state been paused?
- Have backend, workspace, account, region, and identity been verified?
- Have logs, request IDs, plans, and tool versions been safely preserved?
- Have the resource list and state details been read?
- Has the API been queried to confirm whether resources exist and their current state?
- Have audit logs been checked to see if the prior request was processed?
- Has it been determined whether apply may have partially completed?
- Is there a clear decision on whether to update state, fix resources, or update configuration?
- If a resource exists yet is missing from state, have ID and owner been verified before importing?
- If editing manually, are approval, backup, and a reconciliation plan in place?
- Was a new plan generated after any state or infrastructure changes?
- Does the new plan contain unexpected replace/destroy or data changes?
- Were the API, state, application, and follow-up plan verified after apply?
- Have the root cause and preventive actions been documented?

## Conclusion

After a failed apply, Terraform state and actual infrastructure may no longer align. Before retrying or making manual fixes, halt competing changes, verify the right environment, read state, query APIs, and cross-check audit logs. This evidence shows which operations completed, which resources exist, and what remains to be continued or recovered.

Refresh-only records actual state into state without modifying resources; import onboards existing resources into management; normal plan/apply changes infrastructure according to configuration. Manual fixes should only be used with clear justification and authorization, followed by reconciling code, state, and resources. Retry only after determining the outcome of the prior call, generating a new plan, and reviewing impact. This keeps recovery traceable and prevents a deployment failure from escalating into a larger incident.
