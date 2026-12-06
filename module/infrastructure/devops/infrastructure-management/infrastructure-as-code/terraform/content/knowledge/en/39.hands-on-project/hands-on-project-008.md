# Simulating Drift and Choosing to Restore or Accept Justified Changes

## 1. Lab Objectives

In a Terraform environment, HCL configuration describes the desired state, state stores the mapping between resource addresses and real objects, and cloud provider APIs reflect live running status. These three sources can diverge when operators modify resources via console, CLI, API, or another automated system.

A discrepancy between live state and Terraform's expected state is called **configuration drift**. Drift does not automatically mean an incident. It may be:

- An out-of-process change that should be restored.
- An approved emergency change not yet codified in HCL.
- An attribute managed by an autoscaler or another controller.
- A default normalization performed by the cloud provider or API.
- A transient mismatch caused by eventual consistency or read errors.
- A new resource created outside Terraform lacking a clear owner.

This lab simulates an out-of-band change outside Terraform, detects drift using `plan`, investigates the cause, and chooses one of the responses: restoring to configuration, accepting the change with justification, delegating attribute ownership, or adopting a new resource into management.

After this lesson, learners will be able to:

- Distinguish drift from intentional configuration changes.
- Read Terraform plans to identify drifted resources and attributes.
- Use refresh-only plans to inspect state updates without altering infrastructure.
- Assess risks before applying.
- Update HCL when accepting changes.
- Design ownership boundaries when another controller manages attributes.
- Record evidence, approvals, and remediation decisions.
- Avoid using state operations to conceal discrepancies.

## 2. The Three-State Model

To investigate drift, understand the three states involved:

| Component | Role | Question |
|---|---|---|
| HCL configuration | Declared desired state | What is Terraform asked to maintain? |
| Terraform state | Latest mapping and attributes recorded by Terraform | How does Terraform remember the resource? |
| Remote object | Live state returned by the provider API | What state is the real infrastructure currently in? |

When Terraform runs `plan`, the provider refreshes remote object details and compares them with configuration. If an operator modifies a resource outside Terraform, the remote object diverges from HCL and state.

For example:

- HCL declares tag `Owner` as `platform`.
- Latest state also records `Owner` as `platform`.
- An operator edits the tag in the cloud console to `operations`.
- The next plan reads the remote object and sees a value differing from HCL.

Terraform may propose changing the tag back to `platform`. This is drift detected during refresh and planning.

State is not a real-time mirror of the cloud. Without running a plan, refresh, or suitable state operation, state continues holding values from the last apply.

## 3. How Drift Differs from Routine Configuration Changes

An intentional HCL edit also produces a plan diff, yet that is not drift caused by out-of-band changes.

| Scenario | HCL | State | Remote | Classification |
|---|---|---|---|---|
| User edits HCL | New | Old | Old | Configuration change |
| User edits cloud console | Old | Old | New | Drift |
| Successful apply | New | New | New | In sync |
| Resource deleted in cloud | Old | Old | Gone | Drift/deletion |
| New resource created outside Terraform | Absent | Absent | Present | Unmanaged resource |
| Controller alters delegated field | May differ | Old | New | External ownership or drift requiring classification |

Do not choose remediation solely because a plan shows changes. Determine where the change originated, who owns the attribute, and which state was approved.

## 4. Setting Up a Safe Simulation Environment

Perform this lab in a test account/project or isolated sandbox. Never deliberately introduce drift in production to practice operations.

Prepare:

- A small Terraform root module.
- A dedicated backend/state for the lab.
- A provider identity scoped only to lab resources.
- A resource holding no critical data.
- Permission to read audit logs or activity history.
- A change record to log out-of-band actions.
- A verified cleanup method.

Record the account, region, workspace, commit, and provider version before starting. Verify the active identity to avoid operating on the wrong environment.

If no dedicated cloud account is available, use a sandbox or mock provider per organizational guidance. Do not use resources that incur heavy costs or affect shared networking.

## 5. Initial Example Configuration

This example uses an S3 bucket to demonstrate tag drift. The bucket name must be globally unique across AWS and created in a lab environment.

~~~hcl
variable "bucket_name" {
  description = "Bucket name dedicated to this lab"
  type        = string
}

variable "environment" {
  description = "Environment of the lab resource"
  type        = string
  default     = "lab"
}

resource "aws_s3_bucket" "lab" {
  bucket = var.bucket_name

  tags = {
    Environment = var.environment
    Owner       = "platform"
    Purpose     = "terraform-drift-lab"
  }
}
~~~

This configuration declares one bucket and three tags. In real deployments, configure encryption, public access blocking, logging, versioning, and policies per organizational standards. The lab focuses on tags to avoid introducing unrelated changes into the plan.

Never use production bucket names or reuse buckets containing real data.

## 6. Establishing the Baseline State

In the root module directory, initialize backend and provider, then generate a plan for review.

~~~bash
terraform init
terraform validate
terraform plan -out=initial.tfplan
terraform show initial.tfplan
~~~

If the plan creates only the lab bucket and no out-of-scope resources, apply following the test environment's approval process.

~~~bash
terraform apply initial.tfplan
~~~

After applying, record:

- HCL commit used.
- Terraform CLI and provider versions.
- Workspace/backend key.
- Resource ID or ARN.
- Actual tags.
- Run ID and apply timestamp.
- State version or serial as reported by the backend.

This establishes the baseline for comparison after simulating drift.

## 7. Simulating Out-of-Band Drift

Once the resource exists, modify a tag via the cloud console or authorized API in the lab environment.

For example, change:

~~~text
Owner = platform
~~~

to:

~~~text
Owner = operations
CostCenter = cc-042
~~~

Do not edit HCL during simulation. The goal is creating a gap between HCL and the remote object while state still reflects the previous apply.

Record:

- The person or identity making the change.
- Channel used: console, CLI, or API.
- Timestamp.
- Resource ID.
- Old and new values.
- Reason for the change.
- Ticket or approval, if any.

A documented simulation helps learners distinguish authorized lab drift from unauthorized changes.

## 8. Detecting Drift with `terraform plan`

Run a normal plan. Terraform refreshes managed resources and computes the diff between remote state and configuration.

~~~bash
terraform plan -out=drift.tfplan
terraform show drift.tfplan
~~~

In the tag example, the plan may show `Owner` changing back from `operations` to `platform` and the `CostCenter` tag being removed because it is not declared in HCL.

Read plan output with three questions:

1. Which resource is affected?
2. Which attributes differ from the desired configuration?
3. Does Terraform propose an in-place update, replacement, or destroy/create?

Some providers represent tag diffs as additions, deletions, or value replacements. Do not assume output formatting from an example applies identically across all provider versions.

If `plan` detects no drift, verify that the resource is actually in state, the provider alias points to the right account/region, and the attribute is read by the provider.

## 9. Using Detailed Exit Codes in CI

Use the detailed exit code flag so pipelines distinguish no changes, changes, and errors.

~~~bash
terraform plan -detailed-exitcode
~~~

Exit codes:

| Exit Code | Meaning |
|---:|---|
| 0 | Plan succeeded with no changes |
| 1 | Error generating plan |
| 2 | Plan succeeded with changes |

In a pipeline, exit code `2` alone does not prove drift. It only indicates the plan proposes changes. Classifying drift requires inspecting refresh/change details, baseline HCL, run history, and audit logs.

Do not configure pipelines to treat exit code `2` as a technical failure and ignore results. Save the plan and trigger review per policy.

## 10. Distinguishing Update, Replacement, and Destroy

Not all drift carries the same risk.

| Change Type | Meaning | Risk to Assess |
|---|---|---|
| In-place update | Provider can modify attributes on the existing resource | Runtime impact or brief disruption |
| Replacement | Old resource is replaced with a new resource | Data loss, endpoint change, downtime |
| Destroy | Resource will be deleted | Service or data loss |
| Create | New resource will be created | Cost, quota, exposure |
| No-op | No changes required | Does not guarantee external systems are healthy |

Replacement indicators in plans typically appear as `-/+` or a notice that the resource must be replaced. Read the entire plan, including dependent resources, before choosing remediation.

If drift involves databases, volumes, networks, IAM, or public exposure, pause to assess impact and obtain confirmation from the relevant owner.

## 11. Verifying Drift Before Deciding

A plan shows what Terraform observes via the provider. It does not explain who made the change, why it happened, or whether it is valid.

Before making fixes:

- Inspect cloud audit logs/activity logs.
- Identify the principal or automation identity.
- Compare timestamps with Terraform runs.
- Check change tickets and approvals.
- Identify whether another controller or service writes that attribute.
- Confirm provider refresh returned up-to-date data.
- Verify remote resource ID and account/region.

If audit logs show no corresponding change, the cause may be provider normalization, eventual consistency, API defaults, or read errors. Never automatically revert without understanding the source.

## 12. Choosing Remediation: Restore or Accept?

After verification, select a path with a clear owner and justification.

| Option | When Appropriate | Action Required |
|---|---|---|
| Restore to configuration | Unapproved or out-of-process change | Keep HCL, review plan, and apply to return remote to desired state |
| Accept and codify | Approved change becoming the new desired state | Update HCL, review plan, and apply |
| Delegate ownership | Another controller is the authoritative owner of the attribute | Define field boundaries and configure Terraform appropriately |
| Import/adopt | Existing resource not yet managed by Terraform | Write HCL, import into state, and review plan |
| Remove from Terraform management | Resource intentionally handed off to another owner | Perform reviewed state/resource handoff without unintended deletion |

There is no single answer for all drift. Decisions depend on change origin, owner, risk, policy, and business requirements.

## 13. Case A: Restoring Remote to Match HCL

Suppose the `Owner` tag was changed outside Terraform without approval. HCL remains the source of truth and organizational policy requires `Owner` to be `platform`.

Workflow:

1. Verify the change was unapproved.
2. Identify the drifted resource and attributes.
3. Confirm the plan touches only the lab bucket.
4. Review any dependent changes.
5. Record required evidence and approvals.
6. Apply the reviewed plan.
7. Run a new plan to confirm no diff remains.

~~~bash
terraform plan -out=restore-drift.tfplan
terraform show restore-drift.tfplan
terraform apply restore-drift.tfplan
terraform plan -detailed-exitcode
~~~

After applying, remote tags return to configuration if the provider supports updating them as planned. If the plan proposes replacement or destroy, do not follow this workflow blindly.

## 14. Case B: Accepting the Change and Updating HCL

Suppose `Owner` was transferred to `operations` under an approved ticket and the new `CostCenter` tag is required metadata.

Update HCL:

~~~hcl
resource "aws_s3_bucket" "lab" {
  bucket = var.bucket_name

  tags = {
    Environment = var.environment
    Owner       = "operations"
    Purpose     = "terraform-drift-lab"
    CostCenter  = "cc-042"
  }
}
~~~

Run `plan` to confirm the updated HCL accurately reflects remote state. If the remote resource already holds those values, the plan should show no diff for those tags.

Update related documentation or module interfaces at the same time if `Owner`/`CostCenter` are reusable inputs. Never update only local HCL while leaving other environments declaring outdated values.

Record the change ticket, approver, reason, and effective date so future reviewers understand why desired state changed.

## 15. Case C: Delegating Attribute Ownership to Another Controller

Some attributes are continuously adjusted by external systems. For example:

- An autoscaler adjusting instance count.
- Kubernetes HPA tuning replica counts.
- A controller attaching metadata or status fields.
- A platform service managing a subset of tags.
- An automated policy system normalizing settings.

If Terraform repeatedly forces those values back to HCL, it creates a continuous tug-of-war loop.

Before delegating ownership:

1. Identify the specific controller and operational owner.
2. Select the exact delegated attributes.
3. Confirm which remaining attributes stay managed by Terraform.
4. Assess auditability and drift visibility.
5. Add `lifecycle.ignore_changes` strictly for the delegated field if appropriate.
6. Document how the controller is monitored and verified.

Example with HPA managing replica counts:

~~~hcl
resource "kubernetes_deployment" "app" {
  metadata {
    name      = "app"
    namespace = "lab"
  }

  spec {
    replicas = 2

    selector {
      match_labels = {
        app = "lab-app"
      }
    }

    template {
      metadata {
        labels = {
          app = "lab-app"
        }
      }

      spec {
        container {
          name  = "app"
          image = "example.invalid/lab-app:1.0"
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [
      spec[0].replicas
    ]
  }
}
~~~

This illustrates an ownership boundary. Verify the resource schema and provider version in use. Once `ignore_changes` applies to `replicas`, Terraform no longer enforces that value; HPA and metrics/alerts must own it.

Never use `ignore_changes` on an entire resource or broad attribute sets simply to get a clean plan. Doing so hides critical drift.

## 16. What Does a Refresh-Only Plan Do?

Refresh-only planning lets Terraform read remote objects and propose state updates to match reality, without proposing changes to remote infrastructure.

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
~~~

Use this mode to answer:

- Which new values did the provider read?
- Which resources changed outside Terraform?
- How would state be updated if the refresh result is accepted?
- Do any resources no longer exist?

A refresh-only plan does not declare drift valid. It only previews how state would change to reflect remote objects.

After reviewing, apply a saved refresh-only plan under an approved process:

~~~bash
terraform apply refresh.tfplan
~~~

This updates state with the refreshed result; it does not restore the remote object to HCL. If HCL still holds old values, a subsequent normal plan will still propose modifying remote infrastructure back to HCL.

## 17. When to Use Refresh-Only

Refresh-only fits when you want to record changed remote state and update state in a controlled step, such as:

- An out-of-band change was approved.
- An attribute managed by another system needs to be reflected in state.
- A resource was deleted in the cloud and the mapping needs updating.
- You want to separate observing state changes from modifying infrastructure.

Never use refresh-only to "fix" drift when the real goal is restoring remote infrastructure. Refresh-only does not alter cloud resources.

Before applying refresh-only, inspect HCL. If HCL retains old values, the next normal plan will keep proposing updates. Decide whether to update HCL, delegate ownership, or choose another remediation.

## 18. Comparing Three Key Commands and Workflows

| Workflow | Remote Infrastructure | Terraform State | Purpose |
|---|---|---|---|
| Normal `terraform plan` | Unchanged | Reads/refreshes during planning; does not write state like an apply | Detect diffs and plan convergence |
| `terraform plan -refresh-only` | Unchanged | Computes necessary state updates | Review remote state changes |
| `terraform apply` (refresh-only plan) | Unchanged per refresh-only plan | Writes state to match current remote | Accept refreshed values into state |
| `terraform apply` (normal plan) | Executes update/create/delete per plan | Updated afterward | Converge remote to desired configuration |

State locking protects concurrent state writes via the backend lock mechanism. It does not stop users from modifying cloud resources via the console while Terraform runs.

## 19. Resources Deleted Outside Terraform

If a resource in state is manually deleted, a normal plan detects the missing remote object and proposes recreating it to satisfy HCL.

Before applying, determine:

- Was the deletion intentional?
- Did management transition to another system?
- Will recreation impact data?
- Does the resource hold identifiers or endpoints used by other systems?
- Are backup/restore requirements involved?

If the resource must exist, the recreation plan may be right. If the resource was retired, remove it from HCL following your workflow so Terraform stops trying to recreate it.

Never use `state rm` to make a resource vanish from a plan before understanding the remote object and ownership. `state rm` only drops the state mapping; it neither deletes remote objects nor updates HCL.

## 20. New Resources Created Outside Terraform

Terraform detects drift only on resources it already manages. A newly created resource outside state will not appear in a root module's plan.

To detect unmanaged resources, combine:

- Cloud inventory or asset discovery.
- Audit logs.
- Tag/label policies.
- Config management or security posture tools.
- Account/project-level resource audits.
- Import/adoption workflows.

When deciding to adopt an existing resource:

1. Identify owner and purpose.
2. Verify resource ID and account/region.
3. Write HCL describing the resource.
4. Determine the import ID per provider docs.
5. Import into state in the right workspace.
6. Run `plan` and resolve diffs.
7. Apply only after confirming no unintended replacements.

`terraform import` binds a remote object to a resource address; it does not automatically generate a complete, well-structured HCL configuration. Review the plan after importing.

## 21. Import Blocks and the Adoption Workflow

In Terraform versions supporting `import` blocks, declare imports in configuration:

~~~hcl
import {
  to = aws_s3_bucket.lab
  id = "existing-lab-bucket-name"
}
~~~

The corresponding resource block must exist in HCL describing desired attributes. Then run `plan` to inspect the import outcome and any projected changes.

`import` blocks fit pull-request review workflows well. The imperative `terraform import` CLI command remains usable where appropriate, provided state is backed up and actions are logged.

Never import a resource already managed by another state. One remote object should never have two independent Terraform states acting as owners.

## 22. Drift from Provider Defaults and Normalization

Not every diff comes from human edits.

Some providers/APIs may:

- Return default values omitted from HCL.
- Normalize letter casing or list ordering.
- Populate computed fields.
- Return empty values differently from `null`.
- Exhibit eventual consistency after updates.
- Read unsynchronized state across regional APIs.
- Change behavior across provider versions.

If drift recurs after every apply:

1. Check provider version and schema.
2. Read relevant changelogs or issues.
3. Inspect the actual API response.
4. Confirm whether another controller writes the attribute.
5. Determine whether it is a bug, normalization, or ownership conflict.
6. Document evidence before adding `ignore_changes`.

Do not mask provider bugs with `ignore_changes` without understanding the cause. Upgrading providers also requires lock file updates, plan reviews, and compatibility checks.

## 23. Drift and Eventual Consistency

Some cloud APIs take time before every endpoint returns consistent state after an update. A plan run immediately after an action may read stale or partial state.

How to handle:

- Wait for propagation times specified in service documentation.
- Re-read the resource via official API/CLI.
- Compare multiple reads if the API is eventually consistent.
- Check request IDs and timestamps.
- Avoid repeatedly running `apply` blindly while state is unsettled.
- Generate a fresh plan once state stabilizes.

Never blindly retry an old saved plan after remote state changes. A saved plan may be stale; generate a new plan and review it.

## 24. Drift on Sensitive and Security-Critical Attributes

Drift involving security groups, firewalls, public access, encryption, IAM policies, KMS keys, or network routes requires high priority.

Examples:

- A new rule opening SSH/RDP from the Internet.
- Public access enabled on a bucket.
- Encryption disabled or key changed.
- Administrator privileges added to an IAM role.
- Route table sending traffic through an unexpected gateway.
- Logging or auditing disabled.

In these cases:

1. Assess exposure scope and duration.
2. Collect audit logs and identify the principal.
3. Trigger incident response if needed.
4. Contain risk per security runbook.
5. Choose restore or accept per policy.
6. Verify via API and security scans after remediation.

Do not wait for a scheduled drift check when drift risks data exposure or unauthorized access.

## 25. Prioritizing Drift by Severity

Use a simple severity matrix:

| Level | Examples | Response |
|---|---|---|
| Critical | Public exposure, encryption off, unauthorized admin privilege | Incident response and immediate action per policy |
| High | Misconfigured network routes, firewalls, or IAM | Urgent owner verification, approved remediation |
| Medium | Instance size, storage settings, or tags affecting operations | Review in the nearest change window |
| Low | Descriptions/tags not impacting policy | Log and update on schedule |

Priority must reflect data sensitivity, workload criticality, exposure, and business impact. A seemingly minor tag may drive chargeback or backup policies; never judge solely by attribute name.

## 26. Accepting Drift Requires Justification

Accepting drift does not mean ignoring it. A sound record includes:

- Resource address and remote ID.
- Changed attribute.
- Before/after values.
- Source of change.
- Principal and timestamp.
- Business justification.
- Approver.
- Updated HCL configuration or attribute owner.
- Impact on security, cost, and compliance.
- Post-change verification plan.
- Review date if it is a temporary exception.

If a change is accepted only temporarily, record an expiration date and the owner responsible for returning the configuration to standard.

Never put secrets, access tokens, or credential contents in change records.

## 27. HCL Remains the Source of Desired State After Acceptance

If a change is accepted permanently and Terraform continues owning the attribute, update HCL to describe the new state.

Example:

~~~hcl
tags = {
  Environment = "lab"
  Owner       = "operations"
  Purpose     = "terraform-drift-lab"
  CostCenter  = "cc-042"
}
~~~

Then:

- Open a pull request.
- Reference the change ticket and justification.
- Review the plan.
- Confirm no out-of-scope resources are affected.
- Merge per process.
- Run `plan`/`apply` in the target workspace.
- Save evidence and confirm no-op afterward.

Never edit files directly on a runner or update only state while forgetting HCL. If HCL retains old values, the next apply will revert the accepted change.

## 28. Using `ignore_changes` with Strict Limits

`ignore_changes` expresses that an attribute is managed by another system. However, it instructs Terraform to skip diffs for that attribute during planning.

Rules:

- Ignore only the exact field whose ownership is delegated.
- Document the owning controller/team.
- Record the reason and expiration if it is an exception.
- Maintain independent monitoring for that field.
- Re-evaluate whenever the controller or provider changes.
- Never ignore security-critical attributes without an approved compensating policy.
- Never use `ignore_changes = all` to mask resource-wide drift.

If the external controller stops working, Terraform will not detect drift on the ignored field. Alerts from the controller or an inventory system are required.

## 29. State Locking Does Not Prevent Out-of-Band Drift

Backend locking prevents two Terraform operations from writing state concurrently per the backend lock mechanism. It is not a distributed lock across the entire cloud account.

For example:

- `terraform apply` is running and holds the state lock.
- A user with cloud console access can still alter a tag or security group.
- Terraform may read the remote object before or after that edit depending on timing.
- The lock does not make remote resources immutable during `plan`/`apply`.

To reduce race conditions:

- Restrict permissions for out-of-band edits outside pipelines.
- Use change windows.
- Assign clear ownership per resource.
- Avoid letting multiple systems manage the same field.
- Re-run `plan` if remote edits occur during review.
- Monitor audit logs and run timestamps.

State locks remain essential, yet they do not replace IAM controls, operational discipline, and change management.

## 30. Scheduled Drift Detection

The Terraform CLI does not run continuously in the background to detect drift. For regular detection, teams need scheduled plans or drift-detection tooling.

A reference schedule:

| Workload | Reference Cadence |
|---|---|
| Production IAM/network/public endpoints | Multiple times daily or continuous policy/security tooling |
| Production compute/storage | Daily |
| Staging | Daily or per release |
| Development | Business days or pre-release |
| Rarely changed resources | Weekly |

Scheduled plans require:

- A read-only identity when the sole goal is detection.
- Backend access and state locking.
- Locked provider versions.
- Secure storage for plans and logs.
- Drift classification and owner notifications.
- No blind auto-apply of all diffs without an approved policy.

Never publish raw plans openly; plans and state can contain sensitive values.

## 31. Using Plan JSON and Protecting Sensitive Data

Terraform can export plans in JSON for policy engines or pipelines. Example:

~~~bash
terraform show -json drift.tfplan
~~~

Plan JSON can contain sensitive values even when human-readable plan output marks fields as sensitive. Requirements:

- Store artifacts in access-controlled storage.
- Restrict readers.
- Never commit plan JSON to repositories.
- Never print full JSON to public logs.
- Expire artifacts per retention rules.
- Pass only needed fields to policy checks.

Drift reports should highlight resource address, action, field path, and classification while avoiding printing secret values.

## 32. Lab: Detecting and Restoring Drift

Follow these steps in a test account.

**Step 1 — Baseline**

- Provision the lab bucket with Terraform.
- Confirm the post-apply plan shows no diffs.
- Record commit, state/workspace, and resource ID.

**Step 2 — External Change**

- Use the console/API to change the `Owner` tag.
- Add a `CostCenter` tag.
- Record principal, timestamp, and simulated reason.

**Step 3 — Detect**

- Run a normal plan.
- Save plan output.
- Identify which tags will be updated or removed.
- Confirm account/region/provider alias.

**Step 4 — Classify**

- Determine whether the change was approved.
- Inspect audit events.
- Confirm whether Terraform or another system is the owner.

**Step 5 — Restore**

- Keep original HCL.
- Generate a fresh plan.
- Review target resources and fields.
- Apply the plan in the lab.
- Re-run `plan` and verify no-op.

This lab finishes when remote tags match HCL and evidence is saved.

## 33. Lab: Accepting Drift with Justification

Reuse the lab environment or create a separate workspace.

**Step 1 — Approved External Change**

- Change `Owner` to `operations`.
- Add `CostCenter`.
- Record change ticket and approver.

**Step 2 — Update HCL**

- Update tags in HCL to match the approved values.
- Leave other attributes unchanged.
- Open a pull request explaining the reason.

**Step 3 — Review Plan**

- Confirm Terraform does not try to revert the tags.
- Confirm other resources remain unaffected.
- Verify provider alias and workspace.

**Step 4 — Apply and Verify**

- Apply the reviewed saved plan.
- Run a normal plan again.
- Confirm no unexpected diffs remain.
- Record the change record and owner.

This lab finishes when HCL, state, and the remote object align with the new decision.

## 34. Lab: Refresh-Only and State Reconciliation

The goal is observing a state update without modifying remote infrastructure.

**Step 1 — Create Observable Drift**

- Change a tag outside Terraform.
- Keep old HCL so normal plans propose restoring.

**Step 2 — Generate Refresh-Only Plan**

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
~~~

**Step 3 — Review State Changes**

- Identify which remote attributes changed.
- Check audit logs.
- Decide whether to record that state into Terraform state.

**Step 4 — Apply Refresh-Only Plan If Approved**

~~~bash
terraform apply refresh.tfplan
~~~

**Step 5 — Run Normal Plan**

~~~bash
terraform plan
~~~

If HCL still holds old values, the normal plan continues proposing converging remote infrastructure back to HCL. This illustrates that refresh-only updates state rather than accepting drift into desired configuration.

## 35. Comprehensive Practice Scenario

An operations team receives an alert that an application's security group gained a broad-CIDR SSH rule. `terraform plan` shows this rule does not exist in HCL.

The team should:

1. Verify resource address, VPC, account, and region.
2. Inspect audit logs for principal and timestamp.
3. Determine whether the rule was added during an active incident response.
4. Assess exposure and escalate to security processes if needed.
5. Check HCL and module ownership.
6. If unauthorized, remediate per security runbook and review the plan.
7. If approved, codify in HCL with a narrow CIDR and documented justification.
8. Apply following approval.
9. Run security scans and a normal plan.
10. Record evidence, owner, and finding closure timestamp.

Never automatically apply a restore plan if emergency access currently used by an incident commander must stay open. Coordinate decisions with the incident coordinator and security policy.

## 36. End-to-End Remediation Workflow

A consistent workflow can follow this path:

~~~mermaid
flowchart TD
    A["Scheduled or manual plan"] --> B{"Has diff?"}
    B -->|No| C["Record no-op"]
    B -->|Yes| D["Verify remote and audit"]
    D --> E{"Valid change source?"}
    E -->|No| F["Assess risk and restore"]
    E -->|Yes| G{"Who owns the attribute?"}
    G -->|Terraform| H["Update HCL and review"]
    G -->|Another controller| I["Define field boundary"]
    F --> J["Approve and apply remediation"]
    H --> J
    I --> K["Update ownership / policy"]
    K --> L["Monitor controller"]
    J --> M["Re-plan and verify"]
    L --> M
    M --> N["Save evidence and close finding"]
~~~

Each branch requires an accountable owner. Never rely on a single auto-apply pipeline for every kind of drift when risk levels and ownership differ.

## 37. Common Mistakes When Handling Drift

| Mistake | Consequence | Better Approach |
|---|---|---|
| Applying immediately upon seeing a diff | Reverts emergency changes or causes outages | Verify source and owner first |
| Treating every exit code `2` as drift | Confuses config changes with external changes | Read refresh details and history |
| Using refresh-only to restore remote | Remote retains its current drifted state | Use normal `plan`/`apply` against HCL |
| Running refresh-only without updating HCL | Next normal plan proposes reverting again | Sync HCL if drift was accepted |
| Setting `ignore_changes` too broadly | Masks critical drift | Delegate only the exact field |
| Using `state rm` to clear diffs | Resource becomes unmanaged | Clarify ownership and lifecycle |
| Checking only a single workspace | Misses other states or accounts | Check full inventory and ownership |
| Applying stale saved plans | Applies against outdated remote state | Generate a new plan |
| Failing to save audit evidence | Cannot explain historical changes | Record principal, timestamp, and ticket |
| Letting two states manage one resource | Applies conflict with each other | Enforce one state owner per resource |

## 38. Checklist Before Accepting or Restoring Drift

**Verification**

- Are account, project, region, and workspace confirmed?
- Does the resource belong to the state under inspection?
- Have remote values been verified via provider/API?
- Do audit logs identify principal and timestamp?
- Is there a related ticket or approval?

**Impact**

- Is the plan an in-place update, replacement, or destroy?
- Is data or availability affected?
- Does it alter IAM, public exposure, encryption, or routing?
- Are dependent resources affected?
- Could the provider be performing normalization or hitting eventual consistency?

**Decision**

- Does Terraform or another controller own the field?
- Restore, accept, delegate, or adopt?
- Does HCL need updating?
- Is refresh-only needed?
- Who approves and who owns the outcome?

**Post-Remediation**

- Is the saved plan still valid for current state?
- Did apply succeed?
- Does the subsequent normal plan produce a no-op?
- Do security and integration checks pass?
- Are evidence and change records stored?
- Does any temporary exception have a review deadline?

## 39. Key Takeaways

Drift is a discrepancy between desired configuration and remote state observed by Terraform. Normal plans detect drift; refresh-only plans preview how state updates without altering remote infrastructure. Applying a normal plan converges remote infrastructure toward HCL, while applying a refresh-only plan only records remote values into state.

When drift appears, verify the account, resource, audit logs, change origin, and owner before acting. If a change is unauthorized, restore it according to configuration and security/change policies. If accepted, update HCL or explicitly delegate attribute ownership to another controller. For new unmanaged resources, use inventory and an import/adoption workflow.

Every decision needs a rationale, an approver, evidence, impact assessment, and post-remediation verification. Never use `ignore_changes`, `state rm`, or refresh-only to hide an unexplained change. A solid drift workflow keeps Terraform accurately reflecting infrastructure ownership and desired state.
