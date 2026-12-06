# Using -detailed-exitcode to Distinguish Errors, No Changes, and Changes

## 1. Why Distinguish the Outcome of terraform plan?

In the Terraform infrastructure management workflow, `terraform plan` is used to preview the operations Terraform intends to perform. The outcome can be that the configuration already matches infrastructure, that there are changes to apply, or that planning encountered an error. For operators, these three cases carry different meanings:

- No changes: the environment is currently in a state matching the configuration Terraform just evaluated.
- Changes present: Terraform built a valid plan and detected operations to perform.
- Error: Terraform could not produce a valid plan, such as due to invalid configuration, unreachable providers, or state/backend issues.

By default, `terraform plan`'s exit code does not distinguish between having changes and having no changes. Both can return `0` when planning succeeds. This makes it difficult for CI/CD or scripts to decide whether a downstream review/apply step is needed.

The `-detailed-exitcode` option solves this problem by returning three distinct exit codes: `0`, `1`, and `2`. This lets pipelines classify outcomes based on exit codes rather than trying to parse terminal display text.

## 2. Meaning of the Three Exit Codes

Run:

```bash
terraform plan -detailed-exitcode
```

Terraform returns one of these three codes:

| Exit Code | Meaning | Interpretation |
| ---: | --- | --- |
| `0` | Succeeded, no changes | Plan completed and no changes are needed |
| `1` | Error | Terraform could not generate a valid plan |
| `2` | Succeeded, changes present | Plan completed and one or more actions require review |

The crucial point is that code `2` does not mean the command failed. It is a successful result that detected changes. If a pipeline treats every non-zero exit code as a failure, it will mistakenly mark a valid plan as failed.

Conversely, code `1` indicates a real error. Read the error message to find the root cause and halt the apply workflow until the issue is resolved.

## 3. Comparing with Default Behavior

Without `-detailed-exitcode`, Terraform uses exit codes solely to indicate success or failure:

| Scenario | Default `terraform plan` | `terraform plan -detailed-exitcode` |
| --- | ---: | ---: |
| No changes | `0` | `0` |
| Changes present | `0` | `2` |
| Error | `1` | `1` |

This option does not alter plan contents and does not modify resources. It only clarifies the command's exit status. Terraform still reads configuration, refreshes information from providers per default behavior, compares against state, and computes proposed operations.

Thus, `-detailed-exitcode` is useful when automating next-step decisions. Operators must still read the plan to see which resources are created, updated, replaced, or deleted.

## 4. Checking Exit Codes in Bash

In Bash, `$?` holds the exit code of the command just executed. Capture this value immediately after `terraform plan`, before running any other command that would overwrite `$?`.

Example:

```bash
terraform plan -detailed-exitcode
plan_exit_code=$?

case "$plan_exit_code" in
  0)
    echo "No changes."
    ;;
  1)
    echo "Terraform plan encountered an error."
    exit 1
    ;;
  2)
    echo "Changes present for review."
    ;;
  *)
    echo "Unexpected exit code: $plan_exit_code"
    exit 1
    ;;
esac
```

Branch `2` is handled as a valid plan result. The pipeline can move on to saving artifacts, review, or approval. Branch `0` indicates no apply is needed because there are no changes. Branch `1` and unexpected codes should be treated as errors.

### 4.1. Combining with set -e

Many Bash scripts enable `set -e` to exit whenever a command returns non-zero. When using `-detailed-exitcode`, code `2` is also non-zero, so the script could abort right after `terraform plan` before handling the changes branch.

Wrapping the command in an `if` condition captures the exit code for explicit classification:

```bash
if terraform plan -detailed-exitcode; then
  plan_exit_code=0
else
  plan_exit_code=$?
fi

case "$plan_exit_code" in
  0)
    echo "No changes."
    ;;
  1)
    echo "Plan failed."
    exit 1
    ;;
  2)
    echo "Plan succeeded with changes."
    ;;
  *)
    echo "Unexpected exit code: $plan_exit_code"
    exit 1
    ;;
esac
```

In Bash, a command used as the condition of an `if` statement does not trigger immediate exit under `set -e` the way a standalone command does. The script receives code `2` in the `else` branch and handles it intentionally.

### 4.2. Do Not Lose the Exit Code Through a Pipe

Avoid writing patterns like:

```bash
terraform plan -detailed-exitcode | tee plan.log
```

In a shell pipeline, the default exit code is typically that of the last command (`tee`), not Terraform's exit code. If you need to save logs, understand `pipefail` rules and Bash's `PIPESTATUS` array. For deployment decision logic, a simpler and more controllable approach is to run Terraform directly, save the exit code immediately, and handle output separately.

Do not run `echo`, `grep`, or any other command before saving `$?`; doing so overwrites the exit code you need to inspect.

## 5. Checking Exit Codes in PowerShell

In PowerShell, the exit code of a native program like Terraform is stored in `$LASTEXITCODE`. Read this variable immediately after the Terraform command:

```powershell
terraform plan -detailed-exitcode
$planExitCode = $LASTEXITCODE

switch ($planExitCode) {
    0 {
        Write-Output "No changes."
    }
    1 {
        throw "Terraform plan encountered an error."
    }
    2 {
        Write-Output "Changes present for review."
    }
    default {
        throw "Unexpected exit code: $planExitCode"
    }
}
```

PowerShell does not use `$?` in place of `$LASTEXITCODE` when you need Terraform's exact numeric exit code. `$?` only indicates whether the previous command was considered successful or failed in PowerShell's context; it does not preserve all three states `0`, `1`, and `2`.

Do not run another native command before assigning `$LASTEXITCODE` to a separate variable, because the exit code can be overwritten by the next native command.

## 6. Using detailed-exitcode in CI/CD

A pipeline typically needs to separate three branches:

1. **No changes (`0`):** mark the plan step as complete; approval and apply steps can be skipped.
2. **Changes present (`2`):** store or export the plan, require review per policy, and apply only after approval.
3. **Error (`1`):** mark the plan step as failed, save logs for investigation, and do not proceed to apply.

Decision diagram:

```mermaid
flowchart TD
  A[Run terraform plan -detailed-exitcode] --> B{Exit code?}
  B -->|0| C[No changes]
  B -->|1| D[Plan error - stop pipeline]
  B -->|2| E[Changes present - save plan and review]
  B -->|Other| F[Unknown code - stop]
  E --> G{Approved?}
  G -->|Yes| H[Apply saved plan]
  G -->|No| I[Do not apply]
```

Do not configure a pipeline to treat code `2` as a failure by default. Instead, the step should translate the exit code into a business status the pipeline understands: `no_changes`, `changes`, or `error`. The exact representation depends on your CI/CD platform.

A pipeline can complete successfully when plan returns `0` or `2`, because both are valid planning outcomes. However, only branch `2` requires review and may proceed to apply. Approval must be based on the plan's contents, not merely the number `2`.

## 7. Combining with a Saved Plan

In approval-gated deployment workflows, save the plan using `-out`:

```bash
terraform plan \
  -detailed-exitcode \
  -out=tfplan
```

If the exit code is `2`, Terraform has generated a plan with changes. Inspect the plan file contents:

```bash
terraform show tfplan
```

Once an authorized reviewer inspects and approves it, apply that exact saved plan:

```bash
terraform apply tfplan
```

Do not generate a new plan between review and apply if the goal is deploying the exact approved plan. A saved plan is tied to the state and inputs at planning time; if state or the environment changes such that the plan is no longer valid, Terraform may reject applying it. In that case, create a new plan, re-review it, and request approval per procedure.

If the exit code is `0`, there are no changes to apply. If it is `1`, do not treat any plan file as a valid result for deployment; resolve the error first.

Saved plan files can contain sensitive input values and infrastructure details. Protect the file as a deployment artifact: restrict read permissions, do not commit to the repository, do not put it in public logs, and delete it per retention policy.

## 8. Exit Code 2 Does Not Describe the Type of Change

Exit code `2` only signals that the plan succeeded and changes are present. It does not specify whether those changes are creates, in-place updates, replacements, or deletions. Nor does it guarantee the changes are safe or approved.

For example, a plan might include:

- Creating a new subnet.
- Updating tags on a virtual machine.
- Replacing a server due to changing an attribute that cannot update in-place.
- Deleting a bucket or a network rule.
- Detecting drift from a resource edited directly outside Terraform and proposing to reconcile it back to declared configuration.

All of these scenarios can produce exit code `2`. Therefore, never auto-apply simply because exit code `2` was returned without an appropriate review mechanism. Pay special attention to replacement or destroy operations, permission changes, network configurations, and stateful data resources.

## 9. Distinguishing Configuration Changes from Drift

`terraform plan -detailed-exitcode` can return `2` either when configuration changes require updates or when refresh detects that actual state has drifted from state/configuration. The exit code does not categorize the cause.

When a plan has changes, read Terraform's output descriptions to determine:

- Whether changes originate from recent commits or configuration edits.
- Whether resources were modified directly outside Terraform.
- Whether a provider or API returned values differing from prior state.
- Whether any attributes are updated or replaced due to differences between configuration and reality.

If out-of-band changes were intentional, update source code to reflect the desired state and re-plan. If it is unwanted drift, evaluate the plan to restore the resource to the standard configuration. Do not use code `2` as a standalone drift indicator; read the plan contents and compare against code changes, state, and the cloud platform.

## 10. Common Mishandling Pitfalls

| Mishandling | Problem | Correct Practice |
| --- | --- | --- |
| Treating code `2` as an error | Pipeline fails even though plan succeeded with changes | Handle `2` as a branch with changes needing review |
| Treating code `0` as having changes | Apply runs unnecessarily | Skip apply when plan has no changes |
| Checking `$?` after running other commands | Terraform's exit code has been overwritten | Save exit code immediately after the Terraform command |
| Using `set -e` without handling code `2` | Bash exits before classifying the result | Wrap command in `if` or handle exit codes explicitly |
| Using `tee` and checking pipeline exit code carelessly | Gets exit code of the last command instead of Terraform | Handle pipelines carefully or run Terraform directly |
| Parsing only "No changes" text | Display text can vary across versions or locales | Use exit codes for branching and plan output for review |
| Applying every plan returning code `2` | Could delete or replace critical resources | Review plan contents and approve before applying |
| Creating a fresh plan after approval | Applied plan may differ from approved plan | Apply the exact reviewed saved plan |

## 11. Practice Workflow

You can observe all three exit codes without creating real cloud resources using a simple test root module. Declare a variable and a local resource, or use an authorized sandbox provider/resource configuration. Run through these scenarios:

1. Initialize the directory with `terraform init` and run the first plan with `-detailed-exitcode`; record the exit code when changes are present.
2. Apply the configuration in the authorized test environment.
3. Re-run `terraform plan -detailed-exitcode`; if there are no changes, the expected exit code is `0`.
4. Modify a mutable attribute in the configuration and run plan; if Terraform plans a change, the expected exit code is `2`.
5. Test an invalid configuration or a controlled error condition to observe exit code `1`.
6. Use Bash or PowerShell to capture the exit code and handle all three branches separately.
7. Try saving the plan with `-out=tfplan`, inspecting it with `terraform show tfplan`, and applying the saved plan only after review.

Record the exit code, corresponding plan output, and pipeline decision. You do not need to apply a destructive change just to test code `2`; use a minor change in a test environment or stop at the plan step.

## 12. Checklist Before Pipeline Adoption

- [ ] Running in the target environment's exact root module directory, backend, and workspace.
- [ ] Using `terraform plan -detailed-exitcode` to distinguish the three states.
- [ ] Saving the exit code immediately after the Terraform command.
- [ ] Handling `0` as no changes and skipping apply.
- [ ] Handling `1` as an error and halting the pipeline.
- [ ] Handling `2` as changes present, saving the plan, and requiring review.
- [ ] Preventing `set -e`, shell pipes, or wrappers from mistakenly treating code `2` as an unhandled error.
- [ ] Reviewing create, update, replacement, and destroy actions before apply.
- [ ] Applying the exact approved saved plan.
- [ ] Protecting saved plans, logs, and state because they may contain sensitive data.

## 13. Conclusion

`terraform plan -detailed-exitcode` automates distinguishing three outcomes: `0` is a successful plan with no changes, `1` is an error, and `2` is a successful plan with changes. Code `2` is a valid result requiring review, not a Terraform failure.

When integrating into Bash, PowerShell, or CI/CD, capture the exit code immediately after the command, handle each branch explicitly, and avoid letting shells or pipelines discard the return code. If changes are present, inspect the plan contents, approve per policy, and apply the exact saved plan. This ensures infrastructure deployment workflows distinguish states accurately, avoid unnecessary applies, and stop safely on errors.