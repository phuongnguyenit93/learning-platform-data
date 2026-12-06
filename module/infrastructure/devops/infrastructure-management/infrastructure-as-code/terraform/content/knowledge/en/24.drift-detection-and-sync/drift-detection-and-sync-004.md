# Understanding the Impact of -refresh=false on Plan Reliability

Terraform plans based on HCL configuration, existing state, and information the provider reads from the target system. By default, `terraform plan` refreshes managed resources before computing changes. The refresh step helps Terraform detect discrepancies caused by operators, controllers, or other systems outside Terraform.

The `-refresh=false` option skips refreshing resources already managed in state during planning. Terraform must then rely more heavily on state data recorded from the previous run. If real infrastructure has changed, the plan may not reflect the current situation and may miss drift. In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, understanding this limitation is essential for evaluating plan reliability, especially before review or production deployment.

## Objectives

After this lesson, learners can:

- Explain the role of refresh in the `terraform plan` workflow.
- Describe how `-refresh=false` alters the plan's input data sources.
- Identify drift that can be missed when using stale state.
- Distinguish `-refresh=false` from refresh-only mode and `ignore_changes`.
- Evaluate impacts on plans, saved plans, applies, and CI/CD pipelines.
- Identify limited diagnostic scenarios where `-refresh=false` may be used.
- Choose the appropriate refresh and reconciliation workflow when drift is detected.

## 1. Three data sources Terraform uses for planning

Terraform needs to combine three sources of information:

1. **Configuration:** HCL describing the desired state, including resources, modules, variables, lifecycles, and dependencies.
2. **State:** data Terraform has recorded about resource addresses, provider identifiers, and resource attributes.
3. **Actual state (remote objects):** resources existing in the cloud or target system at the time the provider reads them.

A reliable plan needs to compare the configuration against state updated with the latest actual information obtainable from the provider.

| Source | Example | Role in plan |
| --- | --- | --- |
| HCL configuration | `instance_type = "t3.small"` | Describes the desired value. |
| Terraform state | `instance_type = "t3.small"` recorded in the last apply | Shows what Terraform currently records. |
| Remote object | Instance is currently `t3.large` after an edit outside Terraform | Shows the actual status the provider reads during refresh. |

If state and configuration match but the remote object changed, looking only at the first two sources will miss that difference. This is the scenario `-refresh=false` can obscure.

## 2. How does default refresh work?

When running a normal `terraform plan`, Terraform calls the provider to read the current state of managed resources. Terraform uses that read result to update the working state during planning, then compares it with the desired configuration to compute actions.

Overview workflow:

```mermaid
flowchart TD
    A[HCL configuration] --> D[Terraform plan]
    B[Existing state] --> D
    C[Remote resources] --> E[Provider refresh]
    E --> D
    D --> F[Compare desired and refreshed state]
    F --> G[Create / update / destroy / replace]
    G --> H[Review plan]
```

Refresh helps detect:

- Resources with attributes modified outside Terraform.
- Resources manually deleted or no longer existing.
- Attributes re-read by the provider whose values differ from state.
- Some changes to identifiers or metadata observable by the provider.

A normal `terraform plan` does not mean applying changes to remote infrastructure. Plan reads data and computes actions; new state is persisted by the appropriate apply workflow. Therefore, refresh during plan helps assess the current state without prematurely modifying infrastructure.

## 3. What does -refresh=false skip?

Example:

```bash
terraform plan -refresh=false
```

This option instructs Terraform to skip refreshing resources currently managed in state before computing the plan. Terraform uses the values recorded in state as the baseline for those resources.

This means:

- Terraform does not fully check managed resources to see if they have changed externally.
- Stale state may no longer reflect remote objects.
- The plan may report no changes even though real infrastructure has drifted.
- Computed values or dependencies relying on stale state may leave the plan missing current data.
- The result is unsuitable for concluding that the environment is in sync with HCL.

`-refresh=false` is not a strict offline mode. Terraform may still need to interact with providers for other planning activities, such as reading data sources when needed and inputs are known. This option focuses on skipping refresh of managed resources; it does not mean all API calls or provider queries are disabled.

## 4. Example: instance modified outside Terraform

Suppose HCL declares:

```hcl
resource "aws_instance" "application" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
}
```

State also records `instance_type = "t3.small"`. Later, an operator changes the instance type directly in the cloud console to `t3.large`.

<table>
  <thead>
    <tr><th>Source</th><th>Value</th></tr>
  </thead>
  <tbody>
    <tr><td>HCL</td><td>`t3.small`</td></tr>
    <tr><td>Old state</td><td>`t3.small`</td></tr>
    <tr><td>Remote object</td><td>`t3.large`</td></tr>
  </tbody>
</table>

With a default plan, the provider refreshes the instance and reads `t3.large`. Terraform can propose bringing the attribute back to `t3.small` per HCL (the exact action depends on the resource schema and update/replace behavior).

With `terraform plan -refresh=false`, Terraform does not re-read the managed instance during the refresh step. State still records `t3.small`, matching HCL, so the plan can report no changes. This plan missed the `t3.large` drift existing in the cloud.

This is a false negative: the plan output looks clean but does not accurately reflect infrastructure.

## 5. Example: resource deleted outside Terraform

Suppose state records that a bucket or instance exists, and HCL still declares that resource. An operator deletes the resource directly in the cloud.

With default refresh, the provider can confirm the resource no longer exists. Terraform calculates actions to align the environment with the configuration, typically proposing to recreate the resource if the configuration remains.

When using `-refresh=false`, state still tells Terraform the resource existed. If HCL did not change, the plan may fail to detect that the resource was deleted and may omit the need to recreate it.

If the deleted resource is a dependency of other resources, stale state data can also cause related references and plans to inadequately reflect reality.

## 6. Types of drift that can be missed

`-refresh=false` reduces the ability to detect any change that the provider can only learn by reading the remote object.

| Drift scenario | Default refresh | With `-refresh=false` |
| --- | --- | --- |
| Operator changes resource attribute | Provider has a chance to read the new value | May continue using the old value in state |
| Resource deleted outside Terraform | Provider can detect resource absence | May still treat the resource as existing |
| Resource metadata/tags changed | Detectable if the provider reads that attribute | May ignore the new change |
| Resource security configuration changed | Detectable if schema/provider reads it | May miss security drift |
| Resource modified by controller/autoscaler | Can observe current value | May rely on stale value and produce an incomplete plan |
| Computed attribute changed | Can update data read from provider | May continue using stale computed value |

Drift detection capability still depends on providers and APIs. Even with refresh enabled, Terraform only detects attributes that the provider reads and models. `-refresh=false` removes that check altogether for managed resources.

## 7. Impact on plan reliability

A plan with refresh disabled can fail to reflect actual state in several ways:

- **Missed drift:** fails to show changes that occurred outside Terraform.
- **Unnecessary proposed changes:** stale state differs from the remote object, causing actions to be computed from outdated data.
- **Incomplete dependency context:** attributes from other resources may no longer be accurate.
- **Skewed risk assessment:** reviewers cannot see actual changes in networking, IAM, encryption, sizing, or availability.
- **Increased risk of unintended changes:** applying a plan based on invalid assumptions can cause operational errors or replacements.

Therefore, "No changes" from a plan with `-refresh=false` only means Terraform found no changes based on the configuration and existing state under that mode. It does not prove remote infrastructure is in sync.

## 8. Comparing default plan and plan with -refresh=false

| Criterion | `terraform plan` | `terraform plan -refresh=false` |
| --- | --- | --- |
| Refresh managed resources | Yes, by default | Skipped |
| Detect drift from remote objects | Can detect based on provider-readable data | May miss drift |
| Baseline data | HCL, state, and refresh results | HCL and existing state for managed resources |
| Reliability for reviewing environment changes | Higher when provider/API reads completely | Lower if state may be stale |
| Suitable for drift detection | Yes | No |
| Use as final plan before production | Normally the required choice | Should not be used |

Default refresh does not guarantee catching every issue, but it is a necessary mechanism for giving a plan the opportunity to reconcile state against remote infrastructure.

## 9. -refresh=false is not a tool to fix drift

A common misconception is using `-refresh=false` to "leave infrastructure untouched" or prevent Terraform from altering resources. In reality, this option only skips the refresh step during planning; it is not a policy protecting resources from changes.

If HCL differs from state, Terraform can still propose changes based on stale state. If the remote object has drifted, the plan may fail to detect it and still propose actions unsuited to current conditions.

Do not use `-refresh=false` to replace:

- `lifecycle.ignore_changes` when an attribute is intentionally delegated to another system.
- `terraform plan -refresh-only` when viewing how state would update to match remote objects.
- Periodic drift detection workflows.
- Pre-apply review/approval workflows.
- State backup and locking mechanisms.

## 10. Distinguishing -refresh=false from ignore_changes

`-refresh=false` affects reading managed resources prior to planning. `ignore_changes` is a lifecycle rule declared inside a resource block telling Terraform to ignore certain attributes when comparing changes against configuration in applicable updates.

Example:

```hcl
resource "aws_autoscaling_group" "application" {
  min_size         = 2
  max_size         = 10
  desired_capacity = 3

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
```

In this example, the team intentionally delegates adjusting `desired_capacity` to the autoscaler. Terraform can still refresh the resource and observe the current value; the lifecycle rule specifies which attribute Terraform should not adjust to match configuration during corresponding updates.

| Criterion | `-refresh=false` | `ignore_changes` |
| --- | --- | --- |
| Scope | A single plan/apply invocation with the flag | A resource block and declared attributes |
| Refresh remote resource | Skips refreshing managed resources | Can still refresh normally |
| Intent | Use existing state without refreshing resources | Delegate management of specific attributes to another system |
| Drift detection | May miss drift more broadly | Can still observe remote state, but ignores specified attribute changes in management diffs |
| Persistence | Per-invocation option | Policy in configuration |

Do not use `ignore_changes` too broadly to hide security drift or unexpected changes. Only ignore attributes with a clear owner and separate oversight mechanisms.

## 11. Distinguishing -refresh=false from refresh-only mode

Refresh-only mode evaluates or updates state according to the current state of remote objects without requiring Terraform to alter remote infrastructure to match HCL.

Create a refresh-only plan:

```bash
terraform plan -refresh-only -out=refresh.tfplan
```

Review the plan, then apply to record refreshed values in state:

```bash
terraform show refresh.tfplan
terraform apply refresh.tfplan
```

Refresh-only mode is useful when the team accepts certain external changes and wants state to record the actual situation. Afterward, decide whether to update HCL to reflect the new state.

| Criterion | `-refresh=false` | `-refresh-only` |
| --- | --- | --- |
| Refresh remote managed resources | Skipped | Executed |
| Goal | Plan based on existing state | Plan state updates to match remote objects |
| Remote infrastructure changes | Not the purpose of refresh | Proposes no remote resource changes to match HCL |
| State after apply | Does not sync skipped drift | Records refreshed changes in state |
| Used when | Limited diagnostics with state known to be fresh enough | Syncing state after accepted out-of-band changes |

`terraform refresh` is a legacy command that can modify state directly; the refresh-only plan/apply workflow enables prior review and is the recommended approach in modern workflows.

## 12. Data sources can still be read

Do not interpret `-refresh=false` as meaning Terraform will not call providers or access APIs. Data sources have their own reading rules during planning.

Example:

```hcl
data "aws_ami" "application" {
  most_recent = true

  owners = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*"]
  }
}
```

Terraform may need to read the data source to retrieve the appropriate AMI during planning if inputs are known. Therefore, a plan using `-refresh=false` can still interact with providers and target systems.

If a data source depends on values unknown until apply, reading may be deferred. Inspect plan output to understand which data sources were read and which were not.

This option is not an offline mode, does not guarantee avoiding API rate limits, and does not guarantee plans will run when providers/backends experience outages.

## 13. When might -refresh=false be considered?

Limited situations where it may be considered:

- Quick diagnostics of a configuration difference in a lab environment where the operator knows state was just confirmed.
- Comparing behavior between a refreshed plan and an unrefreshed plan to understand the source of a change.
- Investigating a provider read issue in a test environment, aiming to produce diagnostic information rather than approve a deployment.
- Reducing managed resource reads in a temporary operation with a clear assessment of state completeness.

Even in these cases, clearly note that the plan was generated with refresh disabled and do not use it as proof that the environment is synchronized.

Do not use `-refresh=false` when:

- Preparing a production apply.
- Performing periodic drift detection or audits.
- Changes occurred outside Terraform since the last apply/refresh.
- State was just restored or backend was just migrated.
- Resources carry high risk in IAM, networking, encryption, databases, or availability.
- Multiple systems have permission to modify resources.
- Reviewers need to confirm exact impact on real infrastructure.

## 14. Impact on saved plans and apply

A saved plan contains the computed outcome at the time the plan was created, along with state information and related decisions. If a plan was created with `-refresh=false`, managed resources were not refreshed before computation. When applying that saved plan, Terraform executes the actions recorded in the plan; it does not automatically run another refresh and re-plan cycle to compensate for skipped data.

Example:

```bash
# This plan does not refresh managed resources
terraform plan -refresh=false -out=fast.tfplan

# Inspect the saved plan
terraform show fast.tfplan

# Apply the exact saved plan contents
terraform apply fast.tfplan
```

The example above illustrates behavior, not a recommendation for production. If remote objects change after the plan is created, the saved plan may no longer reflect current reality. Terraform performs some validity checks on state/plan, but those checks do not replace refreshing remote resources right before review and deployment.

For production:

1. Create a fresh plan with default refresh.
2. Review the plan and verify backend/workspace/account.
3. Save the plan if approval is required.
4. Apply the exact reviewed saved plan in the same context.
5. If out-of-band changes occur or the plan becomes stale, generate a new plan and re-review.

Do not use a saved plan created with `-refresh=false` as a production approval artifact just because the plan shows fewer changes.

## 15. Relationship with -target and other options

`-target` restricts the portion of the graph processed, while `-refresh=false` skips refreshing managed resources. These options have different purposes and can leave a plan with an incomplete view if used carelessly.

| Option | Purpose | Risks to understand |
| --- | --- | --- |
| `-refresh=false` | Skip refreshing managed resources before plan | May miss drift and rely on stale state. |
| `-target=ADDRESS` | Focus plan on an address and related dependencies | Output does not reflect the full configuration. |
| `-replace=ADDRESS` | Force replacement of a specific resource | May cause downtime or extra cost. |
| `-refresh-only` | Plan state updates to match remote objects | Requires review and deciding whether to accept drift. |

Do not combine options just to make plans shorter while ignoring what each mode means. For a normal change, prefer a full plan with refresh enabled and no target restrictions.

## 16. Drift detection and handling workflow

When drift is suspected, follow this workflow:

1. Confirm the right root module, backend, workspace, and cloud identity.
2. Run `terraform plan` with default refresh.
3. Identify modified resources and attributes.
4. Check audit logs, cloud activity logs, controllers, or operators behind the change.
5. Determine whether the change should be accepted or reverted.
6. If accepting remote state, create a refresh-only plan and review it.
7. Apply the refresh-only plan to update state once approved.
8. Update HCL to reflect the new desired state if accepted long term.
9. If not accepting drift, use a default plan to evaluate bringing remote resources back to HCL.
10. Apply the reviewed plan and run a fresh plan to confirm convergence.

```mermaid
flowchart TD
    A[Out-of-band change detected] --> B[Default plan with refresh]
    B --> C{Is the change accepted?}
    C -->|Yes| D[Refresh-only plan]
    D --> E[Review and apply refresh-only]
    E --> F[Update HCL if needed]
    C -->|No| G[Plan to bring remote to configuration]
    G --> H[Review impact]
    H --> I[Controlled apply]
    F --> J[Default plan confirms convergence]
    I --> J
```

Do not use `-refresh=false` as the first step in a drift detection workflow because it can conceal the very discrepancies you need to find.

## 17. CI/CD practices to keep plans reliable

Deployment pipelines should keep default refresh enabled at the planning stage. Explicit policies can be put in place to prevent environment variables or CLI configurations from inadvertently adding `-refresh=false`.

Pipeline checklist:

- Identify the exact commit, root module, and environment.
- Initialize the right backend and workspace.
- Authenticate cloud identity and provider permissions.
- Use appropriate state locking/concurrency.
- Run `plan` with default refresh.
- Store plans and logs securely; plans may contain sensitive data.
- Review create/update/destroy/replace actions and drift.
- Apply the exact approved saved plan.
- Generate a new plan if out-of-band changes occur between review and apply.
- Record Terraform/provider versions, commit, workspace, timestamp, and approvers.

Check settings such as `TF_CLI_ARGS` or `TF_CLI_ARGS_plan` in the runtime environment. These variables can automatically inject options into Terraform commands. If a pipeline inadvertently has `-refresh=false`, reviewers might not realize the plan was built from stale state.

Do not make `-refresh=false` the default in shared team aliases or wrappers. If a special diagnostic operation is needed, pass the option explicitly in that command, document the reason, and do not use that artifact for production approval/apply.

## 18. Performance and cost of refresh

Refresh can slow down plans because Terraform must call providers to read many resources. In large environments, APIs with rate limits, or slow-reading providers, plan time can increase substantially.

However, skipping refresh trades information completeness for speed. If incomplete data is used for review or apply, the cost of an erroneous change can far exceed API read time.

Before considering `-refresh=false`, consider safer improvements:

- Split state along appropriate management and lifecycle boundaries.
- Reduce unnecessary resources in a root module.
- Optimize providers/APIs and set reasonable concurrency limits.
- Use caching or appropriate data sources if the provider supports them and semantics allow.
- Address API errors, timeouts, and rate limits at the root cause.
- Run drift detection on a dedicated schedule and review process.

Do not frequently rely on `-target` or `-refresh=false` as a substitute for sound state design.

## 19. Common issues and troubleshooting

| Symptom | Possible cause | Remedy |
| --- | --- | --- |
| Plan reports `No changes` but cloud console differs from HCL | Plan ran with `-refresh=false` or provider cannot read attribute | Run default plan and check provider read behavior. |
| Drift does not appear in plan | Managed resources were not refreshed | Create a new plan with default refresh. |
| Applying a saved plan yields unexpected results | Saved plan was created from stale state or remote changed after plan | Stop promotion, generate a new plan, and re-review. |
| Plan is slow due to refresh | Many resources or slow API/provider | Investigate APIs, state boundaries, and concurrency before disabling refresh. |
| Data sources still call APIs with `-refresh=false` | Option does not disable all provider interaction | Read logs and distinguish data source reads from managed resource refreshes. |
| `ignore_changes` used, yet drift still appears on other attributes | Ignore applies only to listed attributes | Verify ownership and exact ignore scope. |
| Stale state after out-of-band change | Not refreshed/refresh-only applied or reconciled | Run default plan; choose refresh-only if accepting remote change. |
| CI always produces unrefreshed plans | `TF_CLI_ARGS_plan`, wrapper, or alias injects flag | Check pipeline environment and remove flag from production flows. |

## 20. Lab exercise

The goal is to observe the difference between a default plan and a plan with `-refresh=false` when a resource attribute is modified outside Terraform. Practice in a limited-privilege lab account; do not test on production.

Example AWS S3 bucket configuration:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

resource "aws_s3_bucket" "lab" {
  bucket = "replace-with-unique-lab-bucket-name"

  tags = {
    Environment = "lab"
    Owner       = "terraform"
  }
}
```

Steps:

1. Initialize a separate backend/state for the lab and run `terraform init`.
2. Run `terraform plan` and then apply to create the test bucket.
3. Change the `Owner` tag directly in the cloud console from `terraform` to `console`.
4. Run a default `terraform plan` and observe the detected drift.
5. Run `terraform plan -refresh=false` and compare the output; explain why the plan may fail to show the out-of-band tag change.
6. Do not apply the plan generated with `-refresh=false`; this is only a diagnostic comparison.
7. Run `terraform plan -refresh-only` to see how state would be updated to match the remote object.
8. If accepting the tag change, apply the refresh-only plan and update HCL accordingly; otherwise, use a default plan to bring the tag back to the desired configuration.
9. Run a default plan again to confirm HCL, state, and the remote object have converged.
10. Use `terraform destroy` in the lab state to clean up the test bucket per data policies.

If you do not have a cloud lab account, complete the exercise by analyzing the hypothetical scenario and tabulating expected outputs for the three plan commands. Never use production for experimentation.

## Self-check

- What does default refresh help Terraform detect before planning?
- Which step does `-refresh=false` skip, and what type of provider queries can it still execute?
- Why can a plan report `No changes` even when remote infrastructure has drifted?
- What can happen if a resource is deleted outside Terraform while a plan uses stale state?
- How does `-refresh=false` differ from `ignore_changes`?
- How does `-refresh=false` differ from refresh-only mode?
- Why should a saved plan created without refresh not be used for production approval?
- When can `-refresh=false` be considered for diagnostic purposes?
- How should accepted drift be handled using a refresh-only plan?
- Which settings should a pipeline check to avoid accidentally disabling refresh?
