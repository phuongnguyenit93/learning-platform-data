# Investigating a Failed Apply After Some Resources Were Created

## Lesson objectives

After this lesson, you can:

- Explain why a `terraform apply` run can create or update part of the resources before failing.
- Reconcile state with actual resources to determine which parts succeeded, which are missing, and which are in an ambiguous state.
- Choose the appropriate recovery approach: fix the cause and re-plan, import existing resources, or handle a controlled replacement change.
- Protect state, backend, and locks during investigation; avoid creating duplicate resources or losing data.
- Organize logs and CI/CD workflows so the next investigation has sufficient evidence.

## A failed apply does not mean all changes were rolled back

Terraform builds a dependency graph from the configuration and executes operations in the appropriate order. Resources that do not directly depend on one another may be processed in parallel. When an operation encounters an error, Terraform usually stops operations that have not started or are waiting on dependencies, but operations that already succeeded may still exist in the target system.

For example, a deployment needs to create a network, subnet, route table, and virtual machine. Terraform might finish creating the network, subnet, and route table, and then the provider API rejects creating the virtual machine due to quota exhaustion. The infrastructure is now partially modified. Terraform does not automatically delete all newly created resources to return the environment to its initial state.

This is essential behavior to understand when operating declarative infrastructure. `terraform apply` executes a potentially long-running sequence of operations relying on external APIs; it is not an atomic transaction spanning all providers. A mid-run failure does not guarantee a full rollback.

When a resource is created or updated successfully, Terraform typically records the result in state during apply and persists state when possible. If a subsequent operation fails, state may already contain the resources completed earlier. However, if the backend connection or state write process also fails, remote resources may already exist without being fully recorded. Therefore, you cannot deduce the state solely from the last error line in the terminal.

## Common root causes

| Cause group | Signs in logs or system | What to verify |
|---|---|---|
| Access permissions | API returns `AccessDenied`, `Forbidden`, `Unauthorized`, or similar | Identity running Terraform, policies, roles, tokens, and permission scope in the right account/project |
| Quotas and capacity | Quota errors, IP exhaustion, insufficient capacity, or unavailable machine types | Regional quotas, service limits, available IPs, and actual capacity |
| Configuration or parameters | API rejects attribute, invalid name, incompatible configuration | Input values, provider version, resource schema, and environment-specific settings |
| Network and dependent services | Timeout, DNS failure, unreachable endpoint, or unready service | Network path from runner, firewalls, DNS, endpoints, and dependent service health |
| Unstable API or rate limits | `429`, `5xx`, throttling, or transient errors | Request ID, retry policy, API limits, and when the service recovers |
| Timeouts | Provider reports operation timeout while provider-side operation may still be running | Operation status in target system, creation time, and configured timeouts |
| State or backend | Lock error, state write error, lost backend connection, or unexpected state version | Backend, read/write permissions, locks, versioning, state lineage, and serial |
| Dependencies or contention | Resource created before dependent service is ready, or concurrent runs modifying one state | Dependency graph, `depends_on` when truly needed, and locking/concurrency mechanisms |

A single error can have multiple related causes. For example, creating a node pool times out due to a slow API; meanwhile, another pipeline starts on the same workspace and waits on the lock. Correlate Terraform logs with provider event logs by timestamp, resource address, and request ID.

## Safe investigation workflow

When apply fails after changes have already been made, preserve evidence and establish the current state before running further mutating commands.

### 1. Record the failed run

Save:

- Commit or configuration version used, root module directory, and related modules.
- Workspace, backend, account/project, region, and execution identity.
- Command run, start/end times, exit code, and full relevant logs.
- Last resource address processed successfully and the resource address that errored.
- Terraform, provider, and runner versions; input variables needed to reproduce.
- Request ID or operation ID from the provider API if available.

Do not include tokens, passwords, private keys, or Secret values in reports. If logs must be shared, mask sensitive data before sending. With `TF_LOG`, verbose logs can contain configuration details or sensitive data; enable only briefly, restrict file access, and delete copies per retention policy.

### 2. Ensure you are inspecting the right state

Verify backend, workspace, and access identity before reading or modifying state. Operating on the wrong workspace or wrong account can compound the situation.

Check whether another apply is currently running. With backends supporting locking, leave locks held by valid active processes intact. Do not use `terraform force-unlock` simply because the previous command failed; first confirm the lock-holding process has stopped and the lock is genuinely orphaned. If multiple pipelines exist, check concurrency controls so two applies never operate on the same state simultaneously.

Before any recovery action that could modify state, ensure an appropriate backup exists. With backends supporting versioning, identify the state version before and after the failed run. You can retrieve the current state with `terraform state pull` and store it in a separately protected location, noting that this file may contain sensitive data; restrict read permissions, encrypt it, and follow retention policies. Do not put state snapshots into Git or pipeline logs.

### 3. Read state to see what Terraform manages

Common read-only commands:

```bash
terraform workspace show
terraform state list
terraform state show 'module.network.aws_subnet.private[0]'
terraform show
```

`terraform state list` shows the resource addresses currently in state. `terraform state show` displays recorded attributes of a specific resource. `terraform show` presents the current state snapshot. These commands help answer which bindings Terraform holds, what remote IDs exist, and which attributes were recorded.

Compare results against the apply log. If the log confirms the subnet was created successfully and state has the matching resource address and ID, that is strong evidence Terraform recorded the subnet. If the log reports the operation succeeded yet state lacks the resource, investigate state writing or the backend further before re-running.

### 4. Inspect actual resources at the provider

State is the record Terraform uses to link resource addresses to remote objects; it does not replace verifying the target system. Use the provider's console, API, or observability tools to check:

- Does the object exist and does its ID match state?
- Is the object status ready, creating, failed, or deleting?
- Do critical attributes match the desired configuration?
- Do provider events record failed, timed-out, or canceled operations?
- Does the resource have unready dependencies or risk impacting running workloads?

If the provider reported a timeout, do not assume the provider-side operation stopped. Some APIs process asynchronously: Terraform may time out while the operation continues. Verify the operation status and wait for the target system to stabilize before deciding the next step.

### 5. Generate a new plan and read the full impact

After verifying access permissions, backend, and remote resources, run `terraform plan` to see what Terraform intends to do next. Plan performs a refresh per provider and configuration behavior, so API read errors must also be resolved before trusting the result.

You can save the plan for consistent review:

```bash
terraform plan -out=recovery.tfplan
terraform show recovery.tfplan
```

Carefully read `create`, `update`, `delete`, and `replace` actions. Pay special attention to whether resources created during the failed apply are proposed for re-creation or replacement. If the plan proposes deleting or replacing resources holding data, stop and investigate why before applying.

A new plan is a snapshot of configuration, state, and provider data at planning time. If configuration, input variables, provider versions, or environment state changed after the failed apply, results may differ from the earlier plan. Only apply a plan that was reviewed in the right context and remains valid for the current state.

## Choosing a recovery approach based on actual status

### Case A: Resource created and already in state

This is the simplest case. For example, the network and subnet were created successfully, both appear in state, while the virtual machine failed due to quota.

1. Verify the network and subnet exist with the right IDs and configuration.
2. Resolve the quota cause by requesting a limit increase, picking a suitable machine type, or making an approved configuration adjustment.
3. Run a new plan and confirm Terraform only performs the remaining needed changes.
4. Review and apply the new plan.

Terraform typically recognizes resources already recorded in state and does not recreate them if no changes are needed. Even so, always read the plan because refresh may detect drift or remote state changes since the last run.

### Case B: Resource exists remotely but is missing from state

This can happen if the API created the object, yet the provider or backend errored before the binding was fully saved. If apply is re-run immediately, Terraform may propose creating another object for the same purpose. The API might reject it due to a duplicate name, or inadvertently create duplicate resources if the provider allows it.

First verify the remote object is genuinely the resource the configuration intends to manage: right account, region, ID, attributes, and purpose. Then import it into the right resource address. With modern Terraform, an `import` block can be declared so the import is reviewed alongside configuration:

```hcl
import {
  to = aws_s3_bucket.application_logs
  id = "company-production-application-logs"
}
```

The example above uses the ID of an existing bucket; ID format depends on the provider and resource type. `terraform import` can be used per provider guidance in an appropriate workflow. After importing, run `plan` to compare configuration with actual attributes. Adjust configuration to match or plan intentional changes. Import only creates the binding in state; it does not by itself prove all resource attributes are correct.

Do not import an object merely because its name resembles the expected resource. Importing the wrong ID or wrong resource address can cause Terraform to manage the wrong object.

### Case C: State has the resource but the remote resource no longer exists

An operator may have deleted the resource outside Terraform, the provider may have automatically cleaned up a failed resource, or the earlier operation partially completed and then rolled back on the API side.

Inspect events and the cause of resource disappearance. Then read the plan to see whether Terraform will recreate, update, or replace the object. If the resource is a database, volume, or stateful resource, verify backup policies and restore capabilities before allowing recreation or replacement.

Do not use `terraform state rm` as a generic fix for missing resources. This command removes the binding from state without deleting the remote object. It fits an intentional ownership handoff decision after understanding the consequences and having another management process in place.

### Case D: Resource exists but is in an incomplete state

An API may create the primary object and then fail while configuring a subsequent part. For example, a service is created but fails to attach a policy or finish network integration. The provider may report an error even though the primary object appeared.

Verify detailed status and provider documentation to understand which part of the object the resource address represents. You may need to wait for an operation to finish, fix permissions, or configure dependencies and then re-plan. If the provider cannot read/import the current state, follow the provider's runbook to complete or clean up the object; record all out-of-band actions and synchronize state afterward.

Do not manually delete an incomplete resource without identifying dependencies and impacts on successfully created resources.

### Case E: Backend or state write operation failed

If apply errored while saving state, first verify the backend can read the current state and whether any version was written after the failed run. Check locks, write permissions, network connectivity, storage space, or backend limits. Do not overwrite a backend that has newer changes with an old state file.

Compare lineage, serial, and backend versions if available. An older state may omit resources created during the apply; a newer state may have already been written even though the runner lost connection before receiving the response. Only restore or write state after confirming which version is the source of truth and ruling out another process actively updating it.

If restoring from a previous version is necessary, follow organizational backend procedures, keep the current version for comparison, and plan to resynchronize remote resources. This is a high-impact operation because state determines which resources Terraform associates with configuration.

## Decision diagram

```mermaid
flowchart TD
    A[Apply fails after some operations] --> B[Preserve logs and identify backend/workspace]
    B --> C[Check lock and state]
    C --> D[Reconcile remote resources]
    D --> E{Does resource exist remotely?}
    E -->|No| F{Is binding still in state?}
    F -->|Yes| G[Check drift, plan recreation or recovery]
    F -->|No| H[Fix root cause then plan]
    E -->|Yes| I{Already in state?}
    I -->|Yes| J[Check status and plan remaining changes]
    I -->|No| K[Verify ID then import to right address]
    G --> L[Review plan and apply with control]
    H --> L
    J --> L
    K --> M[Plan after import and review diffs]
    M --> L
```

If you have not yet confirmed whether state is the latest version or whether remote resources belong to the right environment, stop at the investigation step. Do not use `apply` as an experiment to discover what state the system is in.

## Example: network creation succeeds but virtual machine fails

Suppose a configuration deploys a private network, subnet, route table, and virtual machine. The dependency graph causes Terraform to create the network first, then the subnet, and finally the virtual machine. The provider returns a quota error at the virtual machine step.

After apply fails, the operations team inspects logs and sees:

- The network resource had a successful create operation and its ID appears in state.
- The subnet had a successful create operation and its ID appears in state.
- The virtual machine was not created; the API returned a quota error.
- The route table was also created, though associations should be checked to ensure network configuration is complete.

The team does not immediately re-run apply. They verify the IDs in the provider console, check routes and associations, and then inspect a new plan. If the plan only creates the virtual machine and shows no unexpected changes to the network, the team resolves the quota and reviews the plan. If the plan proposes recreating the network or subnet, they investigate why state and target system mismatch before proceeding.

Another variant is that the virtual machine was created remotely, yet the runner lost connection while the provider waited for the API response. State lacks the virtual machine resource. In that case, find the virtual machine ID in provider events, verify the exact object, and import it into the corresponding resource address. If the object is missing or in an error state, handle it according to its actual status rather than assuming success.

## Diagnostic commands and their limitations

| Command | Purpose | Notes |
|---|---|---|
| `terraform workspace show` | Confirm current workspace | Workspace does not replace verifying backend and target account |
| `terraform state list` | List resource addresses in state | Does not prove remote objects still exist |
| `terraform state show ADDRESS` | View saved binding and attributes | Not a live check of all current API attributes |
| `terraform state pull` | Read current state snapshot | Output may contain secrets; protect file and access permissions |
| `terraform plan` | Refresh via provider and view proposed actions | Does not apply; may still fail if API is unreadable |
| `terraform show PLANFILE` | Read saved plan contents | Plan files can also contain sensitive data |
| `terraform import` | Create binding between resource address and existing object | Must use exact ID, address, and provider import syntax |
| `terraform force-unlock` | Remove an orphaned state lock | Only use after confirming no valid process holds the lock |

`-target` is sometimes used during troubleshooting to limit an operation, yet it alters planning scope and can skip configuration parts needed to bring the whole system to a consistent state. Use only with clear justification, full understanding of dependencies, and a plan to run a full plan afterward. Do not use `-target` as a default reflex after every failed apply.

Similarly, lowering `-parallelism` can help when the problem is identified as API limits or concurrent operations, yet it will not fix permission, quota, misconfiguration, or state drift errors. Base changes to parallelism on evidence.

## Improving observability and CI/CD workflows

A good pipeline must allow operators to answer which run modified state and which resources were processed before the error occurred.

- Associate every run with commit, workspace, backend, runner, Terraform version, and provider versions.
- Save complete apply logs along with exit code, timestamps, and failing resource address; scrub sensitive info before storing or sharing.
- Collect provider request IDs/operation IDs to correlate Terraform logs with audit logs and service events.
- Use concurrency groups or locking mechanisms so two pipelines never apply the same state simultaneously.
- Store plan artifacts with access controls, review plans before apply, and ensure plans are applied in the exact context where they were created.
- Protect the backend with encryption, versioning, least privilege, and rehearsed recovery procedures.
- When apply fails, halt automatic retries. Transition to inspecting state and remote resources before deciding to re-run.
- Record out-of-band recovery actions, such as imports or console edits, so reviewers understand why state changed.

If enabling `TF_LOG=DEBUG` or provider logs is needed, enable only for a controlled investigative run. Limit duration, storage location, read access, and retention; check for sensitive data exposure before attaching to tickets.

## Mistakes to avoid

**Immediately re-running apply upon seeing an error.** The next run can create duplicate objects if the resource already exists without being recorded in state. Reconcile state and target system first.

**Assuming Terraform automatically rolls back all created resources.** Apply is not an atomic transaction across provider APIs. Completed operations can remain.

**Manually editing state to make the plan clean.** State is critical management data. Direct edits can break bindings or lose information; prefer Terraform-supported state commands and procedures.

**Using `state rm` for every errored resource.** This command removes the binding from state without deleting the remote object. Misuse can cause Terraform to propose creating new resources while old ones still exist.

**Removing locks without verifying running processes.** If another apply is still running, `force-unlock` can allow two processes to write to the same state.

**Applying a plan without reading delete/replace actions.** A syntactically valid plan can still cause data loss or service disruption. Review impact before applying.

**Ignoring provider logs.** Errors shown by Terraform are often only the final message layer. Request IDs and audit events help locate the root cause in the actual API.

## Recovery checklist before re-applying

- [ ] Saved logs, commit, workspace, backend, provider versions, and timestamp of the failed run.
- [ ] Confirmed right account, region, workspace, and execution identity.
- [ ] Verified no other apply is running and current lock status is valid.
- [ ] Inspected current state and secured a protected backup when recovery operations are needed.
- [ ] Reconciled each relevant resource against actual status at the provider.
- [ ] Classified resources: exists and in state, exists but missing binding, no longer exists, or in incomplete state.
- [ ] Resolved root cause such as permissions, quotas, network, timeout, or backend error.
- [ ] Generated a new plan and reviewed all create/update/delete/replace actions.
- [ ] Obtained appropriate review for changes affecting data or running services.
- [ ] Documented imports, manual actions, and recovery decisions so state and configuration continue to be managed consistently.

## Conclusion

When `terraform apply` fails after some resources have been created, the environment may be in an intermediate state. Safe handling starts by preserving logs, confirming the right backend and workspace, reading state, and reconciling each object with the target system. From there, choose between fixing the root cause and re-planning, importing existing objects missing bindings, or recovering missing or incomplete resources.

State, locks, and plans are critical evidence during investigation. Protecting them and reviewing every proposed action helps the next apply resume from the actual state, minimizing duplicate resource creation, data loss, and service disruption.
