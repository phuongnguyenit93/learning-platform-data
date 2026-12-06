# Do Not Confuse Updating State with Modifying Resources

When detecting that actual infrastructure differs from Infrastructure as Code (IaC) configuration, the team needs to determine what has drifted and what state the system should reach. A common misconception is assuming that updating state is synonymous with modifying resources. These two actions have different purposes and effects: updating state records what the platform currently has; modifying resources sends operations to the platform to change infrastructure.

In Terraform, a refresh operation reads actual state through the provider and then updates the information Terraform stores in state. This operation does not itself modify servers, networks, databases, or target services. Conversely, a normal apply plan can send requests to create, update, replace, or delete resources to bring infrastructure back to the declared state.

In the `DEVOPS_IAC_FUNDAMENTALS` module, clearly distinguishing state refresh from resource change helps handle configuration drift safely. Teams can choose to record an out-of-band change, revert resources to desired configuration, or import an existing resource into state without accidentally creating, deleting, or replacing infrastructure.

## 1. Three States to Distinguish

When managing a resource with IaC, there are three related perspectives:

1. **Desired configuration:** the state described in IaC code, such as which machine type a server should use, which subnet it sits in, and which tags it has.
2. **Remote reality (actual state):** the attributes currently existing on the cloud platform or target system.
3. **Terraform state:** the record Terraform stores to map resource addresses in configuration to identifiers and attributes observed by the provider.

The three states can differ. For example, code declares a `small` server, an operator manually changes it to `medium` in the cloud, while state still records `small` from the previous apply.

| Perspective | Example | Role |
| --- | --- | --- |
| Desired configuration | instance_type = small | Describes what the team wants to maintain |
| Actual state | Server running as medium | Reflects infrastructure currently existing on the platform |
| Terraform state | instance_type = small | Records the latest observation stored in state |

State is neither the infrastructure itself nor the place storing desired configuration. It is management data helping Terraform know which resource corresponds to which object on the platform and which attributes were observed last time.

## 2. What Is Refresh?

Refresh is the process where Terraform calls the provider to re-read resource information from the platform and then compares the read data with the stored state. Providers typically perform API read operations to fetch IDs, current attributes, and resource existence status.

For example, state records a server with size `small`. After an operator changes the machine to `medium` outside Terraform, refresh reads the API and receives the value `medium`. When refresh results are saved, state reflects `medium`.

This process updates Terraform's management data. It does not send a command to change the server from `medium` back to `small`. The resource on the platform remains `medium` after refresh.

### 2.1. What Can Refresh Detect?

Refresh can help Terraform recognize:

- Resource attributes modified externally.
- Resources deleted or no longer found.
- IP addresses, IDs, tags, or computed attributes that changed.
- Resource state being running, stopped, or in another condition.
- Certain values re-read by the provider from the target service.

How much information can be read depends on the schema and provider implementation. Not every out-of-band change is detected or fully represented in state by the provider.

### 2.2. Refresh Does Not Fix Drift Automatically

Suppose the configuration requires a `small` machine while reality is `medium`:

- Refresh-only updates state to record `medium`.
- A normal plan afterwards compares configuration `small` against state `medium` and may propose reverting the machine to `small`, if the provider supports that change.
- Applying the normal plan is what sends the required operation to the platform.

If you only refresh and stop there, drift still remains in infrastructure. Terraform has merely updated the information it stores about the resource.

## 3. Distinguishing Common Terraform Operations

Terraform commands can affect state, infrastructure, or both. Clarify the impact before running them.

| Operation | Reads Platform API | Modifies State | Modifies Remote Resources |
| --- | --- | --- | --- |
| terraform plan | Usually yes, to refresh and read data sources | Generates proposed plan; does not persist new state like an apply | Makes no resource changes |
| terraform plan -refresh-only | Yes | Generates a plan to update state | No |
| terraform apply -refresh-only | Yes | Saves state reflecting actual state | No |
| Normal terraform plan | Yes, unless refresh is explicitly disabled | Generates a change plan | No |
| Normal terraform apply | Yes | Updates state per operation results | Can create, modify, replace, or delete |
| terraform import; or applying an import block | Yes, to read and identify the resource | Adds resource mapping into state | Does not create a new resource |
| terraform state mv | No need to modify remote resource | Moves resource address in state | No |
| terraform state rm | No need to modify remote resource | Removes resource mapping from state | Does not delete actual resource |

The table above describes typical behavior. Providers, backends, and tool versions can affect execution details; read the output and documentation for the version in use.

## 4. Using Refresh-Only for Controlled State Updates

Terraform supports refresh-only mode to plan and record differences read by the provider from the platform.

### 4.1. Generating a Refresh-Only Plan

~~~bash
terraform plan -refresh-only
~~~

This command instructs Terraform to re-read actual state and generate a plan describing state updates. The plan can show which attributes changed or which resources are no longer found.

At this step, Terraform has neither changed remote resources nor saved the proposed state updates. Operators need to read the plan carefully before approving.

### 4.2. Applying a Refresh-Only Plan

~~~bash
terraform apply -refresh-only
~~~

This command executes refresh-only mode and writes the read results to state. It updates management data to reflect current reality; it does not modify remote resources to match desired configuration.

You can generate a saved plan first and apply the exact reviewed plan:

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show -no-color refresh.tfplan
terraform apply refresh.tfplan
~~~

Plan files can contain sensitive information and must be protected similarly to state. Only use artifacts tied to the exact verified commit, backend, workspace, and environment.

### 4.3. When Is Refresh-Only Appropriate?

Refresh-only is appropriate when the team intentionally wants state to reflect a change that happened outside Terraform, such as:

- A manual change was approved and the team decided to keep the new state.
- A recovery operation or change from another system completed.
- State needs to be synchronized after resources were edited out of band.
- Determining which resources were deleted before planning next steps.

Refresh-only is not the default choice for fixing all drift. If an external change is unauthorized and infrastructure must be returned to the declared configuration, the team still has to generate a normal plan and apply changes after review.

## 5. When Should Actual Resources Be Modified?

If the desired configuration remains valid and the out-of-band change is unapproved, the goal is to bring actual resources back to the declared configuration.

Examples:

- Configuration requires a security group to allow access only from the internal network, but an operator opened ports to the entire Internet.
- Configuration requires storage encryption, but encryption was disabled outside Terraform.
- Configuration requires three replicas, but actual count dropped to two.
- Configuration requires a `small` server, but the resource was changed to `medium` outside the workflow.

Standard workflow:

1. Confirm the configuration is the current desired state.
2. Re-read actual state and state using plan.
3. Analyze proposed changes in the normal plan.
4. Check the impact of update, replace, or destroy operations.
5. Approve based on risk level.
6. Apply the approved plan.
7. Re-read the API and run post-change verification.

~~~bash
terraform plan -out=drift-fix.tfplan
terraform show -no-color drift-fix.tfplan
terraform apply drift-fix.tfplan
~~~

A normal apply is the step that can modify resources. If the plan proposes replacing or deleting, clearly understand the impact before proceeding.

## 6. Example: Manual Server Resize

Suppose the configuration declares:

~~~hcl
resource "example_instance" "app" {
  name          = "app-server"
  instance_type = "small"
}
~~~

State before drift also records `instance_type` as `small`. Later, an operator changes the server in the cloud to `medium`.

### 6.1. Case: Keeping the Manual Change

If the resize was approved and the team decides to update configuration to maintain `medium`:

1. Update IaC code to declare `medium`.
2. Run plan to read actual state and compare against the new configuration.
3. Confirm there are no unintended infrastructure changes.
4. Apply per the team's workflow if changes still need recording.
5. Verify the next plan no longer proposes changes for this attribute.

Refresh-only can be used to update state before or during evaluation, but configuration must be updated if source code is meant to reflect the new state long-term.

### 6.2. Case: Restoring the Original Configuration

If the manual change is unapproved and `small` remains the requirement:

1. Keep the `small` configuration unchanged.
2. Run a normal plan so Terraform reads the `medium` state.
3. Confirm the plan proposes changing back to `small` and assess impact.
4. Apply after approval.
5. Re-read the API to verify the server returned to `small`.

In this case, refresh-only does not fix the server. It can only record `medium` into state; a normal apply is what performs the action to bring the server back to `small`.

## 7. When a Resource Is Deleted Outside Terraform

Another scenario is when a resource remains in configuration and state but was deleted directly on the platform.

During refresh, the provider may report that the resource no longer exists. A refresh-only plan may propose removing that resource's mapping from state. If refresh-only is applied, Terraform records that the resource is no longer managed as an existing object in state.

Afterwards, a normal plan compares configuration with the new state. If configuration still declares the resource, Terraform may propose recreating it.

Example:

1. Configuration declares a database.
2. State stores the database ID.
3. An operator deletes the database outside Terraform.
4. Refresh-only reads the API and detects the database no longer exists.
5. State is updated to reflect that the existing resource is gone.
6. A normal plan may propose creating a new database because configuration still requires it.

Before accepting refresh-only, verify the correct account, region, project, and provider identity. If a pipeline points to the wrong environment or the provider lacks read permissions, a resource might be misread as non-existent. Do not update state until the cause is confirmed.

If the database was deleted accidentally and data recovery is required, recreating from configuration does not replace backup restoration workflows. Evaluate data, snapshots, and restore procedures separately.

## 8. State-Only Operations That Do Not Modify Infrastructure

Some state management commands change how Terraform tracks resources without sending create or delete commands to remote resources. They are useful when refactoring configuration or adopting an existing resource, though they can change plans in subsequent runs.

### 8.1. Importing Existing Resources

Import links an existing resource on the platform to a resource address in state. It does not create a new resource.

Example with the `import` command:

~~~bash
terraform import example_instance.app i-0123456789abcdef0
~~~

This command asks the provider to read the resource with the given ID and add its mapping to state. After importing, write or adjust configuration to accurately describe the existing resource. Run plan to see whether Terraform wants to change any attributes.

With Terraform versions supporting `import` blocks, the import can be declared in configuration and its plan reviewed before applying. Either way, import is an operation to adopt an existing resource under management, not a command to create a resource.

### 8.2. Moving Resource Addresses in State

When refactoring code structure, a resource address may change even though the actual resource stays the same. The `state mv` command or `moved` block transfers the mapping from the old address to the new address.

Example:

~~~bash
terraform state mv example_instance.app module.application.example_instance.app
~~~

This operation changes the address in state. It does not rename the server, change regions, or create a new resource. Verify the target address matches the post-refactor configuration and run plan to ensure Terraform does not propose unintended replacements.

### 8.3. Removing Mappings from State

~~~bash
terraform state rm example_instance.app
~~~

The `state rm` command removes the resource mapping from state without deleting the resource on the platform. The actual resource still exists.

If configuration still declares that resource, the next plan may propose creating another resource because Terraform no longer knows the old resource corresponds to this address. To resume managing the old resource, re-import the exact ID or use an appropriate workflow.

### 8.4. Replacing Provider Sources in State

The `state replace-provider` command can update the provider source address recorded in state. It modifies provider management metadata without directly altering remote resources. After this operation, check dependencies, re-initialize the provider, and generate a plan to confirm compatibility.

### 8.5. Why Do State-Only Operations Still Need Review?

State-only operations do not send infrastructure change commands at runtime, but they affect how Terraform understands and manages resources in subsequent plan/apply runs. A wrong state operation can cause Terraform to create duplicates, drop management of a critical resource, or propose unexpected destroy/create actions.

Before running a state command:

- Confirm the correct backend, workspace, and resource address.
- Ensure no other process is writing to the same state.
- Back up state per procedure.
- Read the command's impact carefully.
- Run plan after the operation to verify the result.

## 9. Caution with the Legacy Refresh Command and Refresh-Skipping Options

Terraform previously offered a standalone `refresh` command to synchronize state with actual state. That command has been deprecated in favor of the refresh-only workflow because it could update state directly without the plan review step of modern workflows.

Prefer using:

~~~bash
terraform plan -refresh-only
terraform apply -refresh-only
~~~

This lets you preview state changes and decide whether to record them. Do not run the legacy `refresh` command as a routine drift cure, especially without verifying backend, workspace, and provider read permissions.

Terraform also provides an option to disable refresh during plan/apply. For example, `-refresh=false` skips re-reading state from the provider. This can be useful in certain intentional scenarios, but state will not reflect the latest changes from the platform. Plans may miss drift or make decisions based on stale data.

Do not use `-refresh=false` to hide drift or bypass provider errors. If it must be used, document the reason, understand the limitations, and perform a separate refresh/comparison step before critical changes.

## 10. Risks of Refreshing the Wrong Environment or Identity

Refresh depends on what the provider can read from the API. If connection details are wrong, results may not reflect the resources the team intends to manage.

Situations to watch for:

- Backend or workspace pointing to a different environment.
- Credentials belonging to another account or lacking read permissions.
- Misconfigured region, project, or subscription.
- API failing or returning incomplete data.
- Provider having a bug when reading state or interpreting attributes.
- Resources being migrated or deleted by another process.

If the provider reports a resource as not found, do not immediately apply refresh-only. First verify identifiers, account, region, permissions, and actual state through an authoritative source. An inaccurate read result can cause state to lose mappings to existing resources.

State can contain secrets and sensitive data. State backups, refresh-only plans, and logs must be protected with access control, encryption, and appropriate retention periods.

## 11. Safe Drift Handling Workflow

When drift is detected, teams can follow this workflow:

1. **Stop competing changes.** Check that no other pipeline is applying or modifying the same state.
2. **Verify the target.** Check backend, workspace, account, region, project, and provider identity.
3. **Define the goal.** Decide whether to keep the out-of-band change or return resources to desired configuration.
4. **Read logs and actual state.** Identify when the change happened, who made it, and which resources are affected.
5. **Generate the appropriate plan.** Use a normal plan to inspect infrastructure changes; use a refresh-only plan to inspect state updates.
6. **Review impacts.** Check unmapped resources, modified attributes, replace/destroy actions, and sensitive data.
7. **Back up state when needed.** Follow backend procedures before high-impact state operations.
8. **Approve.** Ensure decision-makers clearly understand whether the action only updates state or actually changes infrastructure.
9. **Execute the right type of operation.** Apply refresh-only to record reality; apply a normal plan to fix resources per configuration; or update code if the new change is approved.
10. **Verify.** Re-read the API, run the next plan, and check the service.

~~~mermaid
flowchart TD
    A["Drift detected"] --> B["Verify backend, workspace, and identity"]
    B --> C["Determine desired state"]
    C --> D{"Keep out-of-band change?"}
    D -->|Yes| E["Update configuration if needed"]
    E --> F["Refresh-only plan"]
    F --> G["Review and apply refresh-only"]
    G --> H["Normal plan"]
    D -->|No| I["Normal plan"]
    I --> J["Review resource remediation changes"]
    J --> K["Apply after approval"]
    H --> L["Verify API and service"]
    K --> L
~~~

This diagram distinguishes two goals: updating state to accept an approved reality, and modifying infrastructure to restore desired configuration. In both cases, planning and verification remain necessary.

## 12. Comprehensive Example: Manual Network Rule Change

Suppose IaC code declares a security group allowing only HTTPS from an internal network range. An operator opens a broader access source in the console to investigate an incident.

The team needs to decide whether to keep that change:

**If the change is unapproved:** run a normal plan to see Terraform close the out-of-band rule. Review impact and apply per workflow. After applying, re-check the rule via API and verify the service remains accessible from legitimate sources.

**If the change is approved:** update IaC code to express the new rule, then run plan and policy checks. Refresh-only can be used to record actual state into state, but refreshing alone without editing configuration will still cause the next normal plan to propose changes toward the old configuration.

In both cases, assess whether opening the access source creates a security risk. The decision to keep an out-of-band change must be based on approval and policy, not merely on whether state was updated successfully.

## 13. Checklist Before Updating State or Modifying Resources

- Have you clearly distinguished whether the goal is updating state or modifying actual resources?
- Are backend, workspace, account, region, and provider identity correct?
- Can the provider read actual state completely?
- Is the out-of-band change approved and does source code need updating?
- Does the refresh-only plan propose removing any resource mappings?
- Does the normal plan propose create, update, replace, or destroy operations?
- Is there any risk of data loss or access permission changes?
- Has state been backed up and locked when the operation requires it?
- Were state-only commands checked for addresses and targets before running?
- After the operation, do the API and next plan confirm a consistent state?

## Conclusion

Updating state and modifying resources are two distinct types of operations. Refresh reads state from the provider and helps Terraform record reality; refresh-only can persist those observations into state without modifying remote resources. Normal plan/apply can propose and execute changes to bring infrastructure back to desired configuration. Commands such as `import`, `state mv`, and `state rm` alter management mappings without directly creating or deleting resources on the platform.

When handling configuration drift, teams must decide clearly whether to accept out-of-band changes or restore declarative configuration. Then choose the right plan type, review impacts, protect state, and verify both management data and actual infrastructure. Separating these two layers prevents modifying the wrong resource, losing state mappings, or creating/deleting resources unexpectedly.