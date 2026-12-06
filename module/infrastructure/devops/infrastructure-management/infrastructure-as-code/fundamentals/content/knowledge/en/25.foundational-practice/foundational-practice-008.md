# Creating Controlled Drift and Choosing a Resolution Strategy

Configuration drift is a difference between the actual state of infrastructure and the state described in Infrastructure as Code (IaC). Drift can arise from manual edits, another tool, automatic platform changes, or a deployment that only partially completed. Not every drift case should be resolved the same way: some changes require immediate restoration, some valid changes should be codified into source, and some must be held temporarily as controlled exceptions.

A great way to learn is to introduce a small drift in a sandbox environment, watch the tool detect it, and decide how to respond based on the change source, operational goal, and ownership. This lab uses an S3 bucket managed by Terraform. We modify a tag directly via the AWS CLI, then compare three paths: restoring configuration, adopting the change by updating IaC, or maintaining a time-bound exception.

## 1. Objectives and Safety Principles

Upon completing this lab, learners can:

- Distinguish desired configuration, saved state, and actual state.
- Introduce a small-scope, reversible drift.
- Detect drift using `terraform plan` and `terraform plan -refresh-only`.
- Read plans to understand which attributes changed and which actions are proposed.
- Choose between restore, adopt, exception, or transferring management ownership.
- Verify post-resolution state and store evidence.

Execute only in a sandbox account/project with resources dedicated to this lesson. Never create drift in production, and never alter IAM, network routes, firewalls, databases, or resources containing real data in this foundational lab. Before making edits, confirm the bucket contains no important data, record the original values, and ensure you have permissions to revert.

## 2. Three States to Reconcile

A drift check involves comparing three sources of truth:

1. **Desired configuration:** Terraform code describing the state the team wants to maintain.
2. **State:** the record Terraform keeps of resources and attributes known from the last update.
3. **Actual state:** current attributes read by the provider from the cloud API.

Initial example:

| Source | `purpose` tag |
|---|---|
| Terraform configuration | `artifact-storage` |
| Terraform state | `artifact-storage` |
| Actual S3 bucket | `artifact-storage` |

When all three sources match, Terraform proposes no changes for this attribute. If an operator edits the tag directly on AWS to `artifact-debug`, configuration and state remain unchanged, while actual state now differs.

| Source | `purpose` tag after inducing drift |
|---|---|
| Terraform configuration | `artifact-storage` |
| Terraform state before refresh | `artifact-storage` |
| Actual S3 bucket | `artifact-debug` |

Terraform must re-read the target system to detect the difference. State does not automatically update the moment someone edits a resource in the console or calls an API outside Terraform.

## 3. Preparing Sandbox Resources with Terraform

Create a dedicated lab directory, configure the AWS provider, and declare a bucket reserved for this lesson. Example:

```hcl
variable "bucket_name" {
  description = "Unique name of the practice bucket"
  type        = string
  nullable    = false
}

provider "aws" {
  region = "us-east-1"
}

resource "aws_s3_bucket" "drift_lab" {
  bucket = var.bucket_name

  tags = {
    owner       = "team-platform"
    environment = "sandbox"
    purpose     = "artifact-storage"
  }
}
```

Bucket names must be globally unique. Supply `bucket_name` via an uncommitted local variable file or sandbox environment input mechanism. Real-world configurations should pin provider versions and use an organization-approved state backend for team collaboration.

Initialize and check:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
```

Read the plan and confirm it creates only the expected bucket in the sandbox account and region. Once confirmed, apply:

```bash
terraform apply
```

Inspect the bucket and save the initial tag values:

```bash
aws s3api get-bucket-tagging --bucket "$BUCKET_NAME"
```

At this point, `purpose` must be `artifact-storage`. If the bucket already exists or is managed by another state, stop the lab and verify ownership; never import or overwrite just to force the example forward.

## 4. Inducing Controlled Drift Outside Terraform

We will change only the `purpose` tag directly via the AWS CLI. `put-bucket-tagging` replaces the bucket's entire TagSet, so we must resend all tags we intend to keep. Do not send only the new tag unless you want to wipe out the remaining tags.

Create `tags-drift.json` in the lab directory:

```json
{
  "TagSet": [
    { "Key": "owner", "Value": "team-platform" },
    { "Key": "environment", "Value": "sandbox" },
    { "Key": "purpose", "Value": "artifact-debug" }
  ]
}
```

Apply the out-of-band change:

```bash
aws s3api put-bucket-tagging \
  --bucket "$BUCKET_NAME" \
  --tagging file://tags-drift.json
```

Read back to confirm the API accepted the edit:

```bash
aws s3api get-bucket-tagging --bucket "$BUCKET_NAME"
```

Now `purpose` on the bucket is `artifact-debug`, while Terraform configuration still specifies `artifact-storage`. This is intentional drift for learning detection and handling. Record the timestamp, actor, before/after values, and reason for creating drift so it is not mistaken for an unauthorized change.

## 5. Detecting Drift with Terraform Plan

Run a normal plan:

```bash
terraform plan
```

By default, Terraform refreshes managed resources before comparing actual state against configuration. If the provider can read tags and the bucket resides in current state, the plan recognizes that `purpose` differs. Terraform will propose updating the tag from `artifact-debug` back to `artifact-storage`.

A plan is a proposal; it has not modified the bucket yet. Read carefully:

- Which resources are affected?
- Which attributes change?
- Is the operation an in-place update, a replacement, or destroy/create?
- Are any attributes outside the lab scope changing?
- Does the plan touch any resource beyond the sandbox bucket?

If the plan proposes unexpected replacements or deletions, do not apply. Verify provider, state, workspace, input variables, and plan scope before proceeding.

To distinguish no-change plans, plans with changes, and errors during automation, use:

```bash
terraform plan -detailed-exitcode
```

Exit code `0` normally indicates no changes, `1` indicates an error, and `2` indicates proposed changes. In this lab, drift causes a plan with changes, so the exit code is typically `2`.

## 6. Inspecting State Changes Separately with Refresh-Only

To observe how Terraform would update state based on reading actual status, run:

```bash
terraform plan -refresh-only
```

A refresh-only plan displays the state updates needed to match data read from the provider. It does not propose editing the bucket to match configuration within that plan.

If an out-of-band change is verified valid and you want to record actual status in state, you can apply a refresh-only plan:

```bash
terraform apply -refresh-only
```

This command updates state to match actual status; it does not change the tag on the S3 bucket. Afterward, state records `purpose = artifact-debug`, while Terraform code still declares `artifact-storage`.

Here is the crucial distinction: **refresh-only does not adopt the change as desired state**. If configuration retains the old value, the next normal `terraform plan` will still propose reverting the resource back to `artifact-storage`.

Run `apply -refresh-only` only after reviewing and confirming that recording actual state into state is appropriate. For this lab, inspect the refresh-only plan first and cancel to preserve the old state, then test each resolution option in a separate pass.

## 7. Classifying Drift Before Choosing a Resolution

Detecting drift only tells you a difference exists. It does not tell you whether the change is right, wrong, urgent, or approved. Before fixing it, determine:

1. Who or which system made the change?
2. Is there a related request, ticket, or approval?
3. Does it impact security, data, availability, cost, or compliance?
4. Do other services or teams depend on the new value?
5. Are this resource and attribute owned by Terraform or another system?
6. Should the change be kept long-term, reverted immediately, or allowed temporarily?

Cross-check cloud audit logs, pipeline runs, commits, and owner details to identify the source of the change. Never assume every discrepancy is a bug; nor assume a manual edit is valid simply because the service keeps running.

## 8. Option A: Restore Declared Configuration

Choose this option when drift is unapproved, lacks operational justification to persist, or reduces security and reliability.

In our example, Terraform declares `purpose = artifact-storage`, and the direct edit to `artifact-debug` was created only for practice. We want to restore the original value.

Procedure:

1. Confirm Terraform configuration remains the desired source and `artifact-storage` is correct.
2. Run `terraform plan` to see Terraform propose restoring the tag.
3. Confirm the plan touches only the sandbox bucket with no unexpected replacement or deletion.
4. Save the reviewed plan if process requires it.
5. Apply the exact plan once approved.
6. Re-read the tag via AWS CLI and run plan again.

Example:

```bash
terraform plan -out=restore-drift.tfplan
terraform show restore-drift.tfplan
terraform apply restore-drift.tfplan

aws s3api get-bucket-tagging --bucket "$BUCKET_NAME"
terraform plan
```

Expected result: the `purpose` tag returns to `artifact-storage`; the final plan proposes no further tag edits. If state or resources change while waiting for approval, the saved plan may become stale. Generate a new plan and review again rather than forcing an old plan.

Plan artifacts can contain sensitive data from other resources in the same state. Store them privately with restricted access and expiry limits.

## 9. Option B: Adopt the Change and Update IaC

Choose this option when the out-of-band change has been evaluated, has valid justification, and must become the long-term desired state.

For example, the team decides this bucket genuinely serves debug artifacts long-term and `purpose = artifact-debug` is the newly approved classification.

Procedure:

1. Verify the owner and reason for the change.
2. Update Terraform configuration so `purpose` becomes `artifact-debug`.
3. Review the code and generate a plan on the right workspace/backend.
4. If state must record the change already present out of band, inspect `terraform plan -refresh-only`; apply refresh-only only after approval.
5. Run a normal `terraform plan` to verify code and actual state converge.
6. Apply if the plan still proposes necessary changes.
7. Re-read the tag and store evidence.

In this situation, if the actual bucket already holds `artifact-debug` and code is updated to match, a normal plan after refresh may require zero remote resource edits. State must still be updated and verified according to backend procedures.

Never edit state alone just to silence alerts. If a change must persist, IaC code must reflect the new decision; otherwise, future plans may revert the resource to its old value.

## 10. Option C: Maintain a Controlled Exception

Sometimes a change is valid short-term yet cannot be codified into main configuration immediately. For instance, operations needs a temporary tag for an investigation, or an emergency change awaits a maintenance window.

An exception must explicitly record:

- Resource and attribute permitted to differ from configuration.
- Current value and standard value.
- Business or technical justification.
- Requester and approver.
- Owner responsible for tracking.
- Residual risk and mitigating controls.
- Start date, expiration date, and termination criteria.
- Related ticket or evidence.

If another system is delegated management of an attribute, establish clear ownership boundaries. Avoid broad `lifecycle.ignore_changes` rules covering all `tags` merely to make plans quiet. Broad ignores can mask unauthorized tag edits and degrade drift detection.

If `ignore_changes` is used for a delegated attribute, keep its scope narrow, documented, owned, and independently monitored. Expired exceptions must be reviewed, revoked, or promoted into formal IaC configuration.

For this lab, you do not need to enable `ignore_changes`. Record a simulated exception in a note or mock ticket, then pick an end time and either restore or update the configuration.

## 11. When a Resource Is Not in State

Another scenario involves a resource created outside Terraform and not yet tracked in current state. This is not merely attribute drift; it may be an unmanaged resource.

First, determine:

- Does the resource belong to the right account/project and environment?
- Does it have a valid owner and purpose?
- Does another state or tool already manage it?
- Should the resource be retained or deleted via standard procedure?

If it should be managed long-term by Terraform, write matching configuration and use the appropriate import workflow to bring it into state. After importing, run plan and adjust code so Terraform proposes no unexpected changes. If the resource is invalid, its owner must assess dependencies and approve deletion using the authoritative tool.

Never import a resource simply to clear an inventory mismatch, and never delete a resource solely because it is absent from current state. It may belong to another system or team.

## 12. Deciding Based on Drift Type

| Situation | Usually appropriate resolution | What to verify |
|---|---|---|
| Unauthorized or obsolete change | Restore per IaC | Impact, owner, plan, and safe window |
| Valid change needing persistence | Update IaC and review | New requirement, module callers, policies, and docs |
| Approved temporary change | Time-bound exception | Scope, owner, mitigations, and expiry |
| New unmanaged resource | Import or delete after assessment | Ownership, dependencies, and existing state source |
| Attribute managed by another system | Delineate ownership | How to avoid dual writers and how to monitor |
| Diff from provider/API or computed attribute | Investigate schema and behavior | Provider version, API, and readable data |

There is no single default choice for every case. Decisions depend on approved goals, impact, and the authoritative management source.

## 13. Post-Resolution Verification

After restoring or adopting drift, verify both actual resources and management status:

1. Re-read attributes via API or console.
2. Run `terraform plan` to confirm configuration, state, and reality have converged.
3. Confirm the plan contains no unexpected changes.
4. Check logs/audit events and record the resolution action.
5. Update tickets, owners, and exception status if applicable.
6. Verify dependent applications or components are unaffected.

A plan with no changes only proves Terraform detects no differences within current configuration, state, provider, and permission scope. It does not prove every cloud resource is right or the entire service is healthy.

## 14. Evidence to Retain

A drift-handling record should capture:

- Detection timestamp and pipeline/run ID.
- Repository, commit SHA, and Terraform/provider versions.
- Workspace, backend/state reference, and environment.
- Resource address and drifted attribute.
- Configuration, state, and actual values if safe to record.
- Change source: actor, API, console, or external system.
- Decision: restore, adopt, exception, import, or delete.
- Reviewer/approver and rationale.
- Plan artifact ID/checksum if available.
- Apply/refresh-only outcome and post-resolution verification.
- Exception expiry and owner.

Never store credentials or secrets in tickets, logs, or manifests. State and saved plans must be protected under organizational sensitive-data policies.

## 15. Common Mistakes When Handling Drift

- **Applying immediately upon seeing a plan:** may overwrite an urgent or valid change.
- **Running refresh-only and assuming the issue is fixed:** state updates, yet desired configuration still differs from reality.
- **Editing state without updating code:** drift reappears in the next normal plan.
- **Editing code without reviewing impact:** may accidentally accept unsafe changes.
- **Using broad `ignore_changes`:** hides unwanted edits and weakens control.
- **Running plans against the wrong workspace or backend:** results do not represent the target environment.
- **Ignoring state locks or stale saved plans:** risks colliding with another deployment.
- **Skipping post-apply checks:** unclear whether actual resources reached desired state.
- **Failing to record owners and change sources:** drift may recur with no accountability.

## 16. Practice Exercise

Run in a sandbox with a dedicated bucket:

1. Create a bucket with Terraform using tags `owner=team-platform`, `environment=sandbox`, `purpose=artifact-storage`.
2. Verify initial tag values via AWS CLI.
3. Use `put-bucket-tagging` to change `purpose` to `artifact-debug`, resending all tags.
4. Run `terraform plan` and record proposed changes.
5. Run `terraform plan -refresh-only` and describe how state would update.
6. Choose restore: keep existing code, apply plan after review, re-read tag, and confirm clean plan.
7. Re-induce drift in sandbox and choose adopt: update code to the new value, review, sync state as needed, and confirm clean plan.
8. Write a mock exception record with owner, reason, scope, and expiry; explain why ignoring all tags is discouraged.
9. Collect evidence and confirm no out-of-scope resources were touched.
10. Clean up the bucket per sandbox procedure after confirming no data needs retention.

You do not need to apply all three options to a single drift occurrence. Reset to initial state between passes so each decision can be observed cleanly.

## 17. Key Takeaways

- Drift is a difference between desired configuration and actual state; state may not yet know about out-of-band changes.
- Induce drift only in a sandbox, with small, reversible resources and recorded initial values.
- `terraform plan` refreshes and proposes actions to converge back to configuration.
- `terraform plan -refresh-only` shows how state would update to match reality; `terraform apply -refresh-only` updates only state, not resources.
- Restore when changes are unapproved; update IaC when valid changes must persist; use time-bound exceptions when permitted temporarily.
- `ignore_changes` does not resolve drift; it can hide discrepancies from plans.
- Resources outside state require ownership verification before importing or deleting.
- Review plans, check state locks, and verify targets before applying.
- After resolution, re-read APIs and run plans to confirm convergence.
- Record actor, reason, decision, approval, and evidence to prevent recurring drift.

Practicing controlled drift helps operators realize that detecting a difference is only the first step. Making the right decision depends on identifying who made the change, which state is approved, and who owns the resource. Knowing when to restore, when to update code, and when to manage exceptions enables teams to keep IaC consistent while handling real operational needs.
