# Auditing Secrets, Access Permissions, Costs, and Cleaning Up All Lab Resources

In the **Hands-on Project** chapter of the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lab guides learners through auditing a deployed Terraform environment, evaluating secrets, access permissions, and costs, and then cleanly tearing down all resources created for the lab. The goal is closing an infrastructure lifecycle in a controlled manner: knowing exactly what exists, who can access it, which data must be protected, what costs continue accruing, and what evidence confirms cleanup is complete.

A successful `terraform destroy` alone is not enough to declare an environment clean. That command handles only resources tracked in the current state that the provider can delete. Manually created resources, backups, snapshots, object versions, orphaned IP addresses, logs, or resources spawned by other services may remain. Conversely, accidentally deleting the state backend can destroy auditability and recovery capabilities. Therefore, this lab combines auditing configuration, state, permissions, costs, the destroy plan, and post-destroy verification.

## Learning Objectives

After completing this lab, learners will be able to:

- Inventory resources across Terraform code, state, and the live cloud environment.
- Detect hard-coded secrets, accidental commits, or exposed outputs, and understand the risks of sensitive data in state.
- Evaluate deployment identities, Terraform runner permissions, and workload runtime permissions under least privilege.
- Estimate costs, identify resources likely to keep billing, and enforce expiration mechanisms for lab environments.
- Generate, review, and apply a destroy plan in the right workspace.
- Detect leftover resources outside state, verify cleanup completion, and archive a completion record.

## 1. Lab Scenario and Scope

You are tasked with taking over a Terraform lab environment on AWS. The environment may include a VPC, subnets, route tables, security groups, virtual machines, volumes, load balancers, a test data bucket, and monitoring resources. Terraform code lives in a repository; state is stored in a remote backend. Authentication is supplied through CI environments or organizational login mechanisms.

In this lab, use a sandbox account or project authorized for creating and destroying resources. Choose a workspace and backend key dedicated to this exercise. Never run cleanup procedures against a production account, shared state, or another team's backend. If you lack permissions to confirm the account and state scope, stop and ask an administrator to verify before proceeding.

### Details to Record Before Starting

| Item | Value to Determine |
|---|---|
| Repository and root module | Path to the Terraform code under review |
| Backend and state key | Where state lives, bucket/container, key, or workspace path |
| Workspace | Active workspace and corresponding environment |
| Cloud account | Account, project, or subscription targeted by the provider |
| Region | Regions that may hold lab resources |
| Owner | Team or person accountable for the environment |
| Lab expiration | Planned cleanup time and expiration label |
| Approval channel | Authorized reviewer to inspect the destroy plan and confirm scope |

Before running any mutating command, verify your cloud identity using your platform's mechanism. With the AWS CLI, the following shows the active identity:

```bash
aws sts get-caller-identity
```

Cross-check the account ID against the assigned sandbox account. Never rely on profile names or workspace names to assume the cloud account is right.

## 2. Inventorying Source Code, State, and Live Resources

Three sources of truth must be reconciled: Terraform code, state, and the live cloud environment. Code describes desired state; state tracks resources managed by Terraform; cloud APIs show what actually exists. They can diverge due to drift, manual edits, interrupted applies, or resources created by external systems.

Run read-only commands inside the target root module:

```bash
terraform workspace show
terraform state list
terraform plan
```

Record the workspace, resource address list, and changes proposed by the plan. `terraform state list` reflects only objects recorded in the selected state; it does not list manually created resources or resources in other states. `plan` refreshes provider state and detects some drift, yet it is not a full cloud-account inventory tool.

Create a minimal reconciliation table:

| Resource Address | Resource Type | Live ID | In State? | In Cloud? | Owner / Label |
|---|---|---|---|---|---|
| `aws_vpc.lab` | VPC | VPC ID | Yes/No | Yes/No | Lab project |
| `aws_instance.web` | EC2 instance | Instance ID | Yes/No | Yes/No | Lab project |
| `aws_ebs_volume.data` | EBS volume | Volume ID | Yes/No | Yes/No | Lab project |
| `aws_lb.web` | Load balancer | ARN | Yes/No | Yes/No | Lab project |
| Non-Terraform resource | Per cloud inventory | ID | No | Yes/No | Identify owner |

Replace examples with actual resources. For each item, determine its origin, owner, dependencies, criticality, and whether to retain or destroy it. Never pull shared resources into lab cleanup scope simply because they reside in the same account.

### Tagging to Identify Lab Resources

Tags help locate resources and reconcile costs. With the AWS provider, declare default tags for resources supporting `tags`:

```hcl
variable "environment" {
  type        = string
  description = "Environment of the hands-on lab"
}

variable "owner" {
  type        = string
  description = "Team accountable for the environment"
}

locals {
  common_tags = {
    Project     = "terraform-security-cost-cleanup-lab"
    Environment = var.environment
    Owner       = var.owner
    ManagedBy   = "Terraform"
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.common_tags
  }
}
```

This example assumes `aws_region` is declared in shared configuration. `default_tags` is supported by the AWS provider on compatible resource types; check per service, as not all resources support tags identically. Never treat tags as sole proof of ownership: tags can be missing, inaccurate, or modified outside Terraform.

## 3. Auditing Secrets and Sensitive Data

Audit secrets across source code, Git history, environment variables, pipelines, outputs, logs, and state. Look for access keys, secret keys, database passwords, API tokens, private keys, kubeconfigs with tokens, and URLs embedding credentials.

### Checking Common Exposure Locations

- `.tf`, `.tfvars`, `.tf.json`, YAML, shell scripts, and application config files.
- Example or template files containing real values instead of placeholders.
- Git commit history: removing a secret from the latest file does not erase earlier commits.
- CI/CD variables, job logs, artifacts, caches, and saved outputs.
- Terraform state, plan files, crash logs, and state backups.
- Terraform outputs or provider diagnostic logs.

You can run secret scanners like Gitleaks or TruffleHog against repositories and commit history. Review findings in context to separate false positives from real credentials. Never upload state or logs containing secrets to unapproved public scanning services.

If real credentials were committed or leaked in logs, revoke or rotate them immediately per platform procedures. Removing a string from the current file neither invalidates old credentials nor purges copies from Git history, caches, or artifacts. After rotating, update secret stores and verify old credentials no longer work.

### Handling Sensitive Variables Properly

Never place secret values in source code or defaults. Example database password declaration:

```hcl
variable "db_password" {
  description = "Password supplied from a secrets management system"
  type        = string
  sensitive   = true
}
```

Values can be injected from a CI/CD secret store or environment variables like `TF_VAR_db_password`. Never put real secrets into committed `.tfvars` files. If a local variable file is needed, list it in `.gitignore`, restrict read permissions, and ensure proper deletion afterward.

`sensitive = true` masks values in some CLI and UI outputs, yet does not exclude values from state or plan files. Whenever a provider passes a secret into a resource attribute, state stores that value. Encrypt backends, enable state locking, restrict read access to state and plans, protect backups, and consider integrating a secrets manager so workloads fetch secrets at runtime.

Never expose passwords, tokens, or private keys in outputs. When verifying an application received its secret, inspect service health or masked logs per policy; never print secret values directly for comparison.

## 4. Auditing Identities and Access Permissions

Distinguish at least two identity types: the Terraform runner identity used to manage infrastructure and the runtime identity used by applications or virtual machines while operating. They serve different purposes and require separate permissions.

| Identity | Responsibility | Permissions to Audit |
|---|---|---|
| Terraform runner | Read state, read resources, and create/update/destroy lab resources | Action and resource permissions scoped to the assigned sandbox and region |
| Workload role | Let applications read secrets, write logs, or call backing services | Runtime permissions only; no infrastructure admin rights |
| Operator | Review plans, approve apply/destroy, investigate and recover | Role-based permissions; destructive operations controlled separately |
| Auditor/read-only | Inspect configurations, logs, tags, and status | Read permissions only; no write or delete rights |

Review the following:

- Does the pipeline use short-lived identities or OIDC/role assumption rather than long-lived access keys?
- Does the Terraform runner hold broad account-admin rights exceeding lab needs?
- Is `iam:PassRole` restricted strictly to roles intended for workloads?
- Does the workload role hold unnecessary permissions to delete resources or alter IAM?
- Who can read state, plan files, secret stores, and CI logs?
- Are there stale accounts or access keys lacking an owner?
- Are there overly permissive rules in security groups, bucket policies, or network ACLs?

Least privilege does not mean starving the runner of permissions needed to finish its job. The runner must have the permissions designed for plan/apply/destroy in the sandbox. If permission is denied, identify the exact action, resource ARN, principal, and policy causing the error, then adjust thoughtfully. Never resolve errors by attaching `AdministratorAccess` to every identity.

Inspect effective identities and policies using platform tools, IAM Access Analyzer, or policy simulators where appropriate. Review CloudTrail or audit logs to confirm which actions occurred, which principal executed them, and when. Revoke temporary permissions after the lab ends per organizational policy.

## 5. Evaluating Costs Before Cleanup

Costs do not come solely from running instances. Many resources continue accruing charges after virtual machines stop or applications go idle:

| Resource | Ongoing Charge or Risk | What to Check |
|---|---|---|
| EC2 instance | Compute, licensing, or instance-type charges | Whether instances are running, stopped, or retained |
| EBS volume | Storage capacity even when detached | Attached volumes, detached volumes, and related snapshots |
| EBS snapshot | Snapshot capacity and retained data | Lab-created snapshots, retention, and AMI dependencies |
| Elastic IP / public IPv4 | May incur charges when unattached or per regional pricing | Whether addresses are released |
| NAT Gateway | Hourly charges and data processing | Gateways, routes, and deletion timing |
| Load balancer | Hourly and capacity-unit charges | Whether listeners, target groups, and load balancers remain |
| S3 bucket | Storage, requests, object versions, and stored data | Objects, versions, delete markers, replication, and multipart uploads |
| CloudWatch logs | Storage and ingestion | Log groups, retention, and exports |
| Databases/clusters | Compute, storage, backups, and snapshots | Instances, clusters, backup windows, and automated snapshots |

### Estimating and Tracking

Use estimators like Infracost or cloud provider calculators to evaluate configuration costs before deployment. Compare against Cost Explorer or billing reports to understand actual incurred costs. `terraform plan` describes resource changes; it does not fully compute charges, taxes, data transfer fees, actual usage, or costs from unmanaged resources.

For lab environments, attach `Project`, `Owner`, `Environment`, and expiration tags. Set up budgets or cost alerts to catch forgotten environments. Budget alerts normally do not terminate resources automatically; an authorized person or approved automation must act when thresholds trip.

Record main cost drivers, pre-deploy estimates, and post-cleanup billing comparisons. Some billing metrics lag behind resource deletion, so a deleted state does not immediately drop billing dashboards to zero.

## 6. Preparing the Cleanup Plan

Before creating a destroy plan, confirm which resources will be deleted and which must stay. In particular, the Terraform state backend usually must be preserved for auditing, reconciliation, and recovery periods. Never include shared backends or state stores for other projects in a lab teardown.

### Classifying Resources

| Group | Examples | Pre-Destroy Decision |
|---|---|---|
| Terraform-managed lab resources | VPC, subnet, EC2, security group, load balancer | Destroy if strictly within lab scope |
| Test data | Databases, objects, volumes, uploaded files | Confirm safe to delete; back up if the lab requires keeping evidence |
| Auxiliary cost-bearing resources | Snapshots, log groups, NAT Gateways, Elastic IPs | Verify owner, retention, and ongoing charges |
| Shared resources | State backend, shared networks, shared roles, shared DNS zones | Retain; never destroy with the lab without separate approval |
| Resources outside state | Created manually or by controllers/other services | Identify owner and separate cleanup workflow |

Inspect protective settings like `prevent_destroy`, termination protection, database/load balancer deletion protection, bucket retention policies, and lifecycles. These safeguards can block deletion or require explicit steps. Never strip protections blindly just to make `destroy` succeed; first verify purpose, ownership, and data impact.

### Final Confirmation of Workspace and Account

Immediately before generating the destroy plan, re-run verification commands:

```bash
terraform workspace show
aws sts get-caller-identity
terraform state list
```

Compare results against the initial record. If workspace, account ID, region, backend, or resource list mismatches the approved scope, stop. Never guess the target environment from directory names or environment variable names.

## 7. Generating and Reviewing the Destroy Plan

Generate a dedicated destroy plan and store it in a controlled workspace:

```bash
terraform plan -destroy -out=destroy.tfplan
```

Inspect the saved plan details:

```bash
terraform show destroy.tfplan
```

Plan files can contain sensitive data. Restrict access, never commit to Git, and delete per policy once finished. Never attach raw plan files to tickets or share them broadly.

Before approving, check:

- Do all resource addresses and IDs belong to the assigned lab environment?
- Are any shared, production, or other teams' resources in the deletion list?
- Do any databases, volumes, buckets, or snapshots hold data that must be kept?
- Are any resources blocked by `prevent_destroy` or deletion protection?
- Could any dependencies cause deletion failures or leave orphaned resources outside Terraform?
- Will any resource be replaced or removed due to drift outside lab cleanup scope?
- Are required data backups and approvals documented prior to destruction?

Only after the accountable owner confirms scope and plan, apply that exact reviewed plan:

```bash
terraform apply destroy.tfplan
```

Interactive `terraform destroy` may be used in some workflows, but for labs requiring review, saving and inspecting a dedicated plan shows the exact change set before execution. Avoid `-auto-approve` in environments holding data or shared infrastructure.

Terraform normally deletes resources in reverse dependency graph order. However, resources spawned outside Terraform, Kubernetes finalizers, non-empty buckets, snapshots, or cross-service links may require extra steps. Never manually drop a resource from state just to clear the list: that removes management tracking without deleting the live object.

## 8. Cleaning Up Leftover Resources Outside State

After applying destroy, conduct an independent check using the cloud console, APIs, or inventory tools. Focus on resources that can persist outside state or continue incurring charges.

### Virtual Machines, Volumes, and Network Addresses

- Confirm lab EC2 instances are in `terminated` state.
- Check for unattached EBS volumes and identify which must be deleted.
- Check lab-created snapshots and AMIs plus associated snapshots; retain copies only if required by policy.
- Check Elastic IPs / public IPv4 addresses and release unused ones.
- Confirm NAT Gateways are deleted and route tables no longer reference lab resources.
- Check for leftover load balancers, listeners, and target groups.

### Buckets, Logs, and Stored Data

Versioned buckets may still hold object versions and delete markers even after current objects are deleted. Some buckets retain incomplete multipart uploads or replication dependencies. Review retention rules, legal holds, and storage policies before deleting data. Never wipe data merely to make `destroy` succeed without confirming ownership.

Log groups, metrics, alarms, and log copies may outlive compute resources. Review retention and audit policies. If logs must be retained for investigation or compliance, move them to approved storage and verify access controls before cleaning up the source.

### Resources Created by Other Systems

Controllers, autoscalers, Kubernetes operators, managed services, or operators may create resources outside Terraform state. Check owner tags, event/audit logs, and dependencies to identify the originating system. Use the cleanup process of the system that created the resource; never delete manually if a controller still manages the object.

Whenever deleting non-Terraform resources, record ID, owner, reason, and outcome. When retaining a resource, document the exception and accountable owner. The goal is leaving no forgotten lab resources while never deleting shared resources by mistake.

## 9. Post-Cleanup Verification

A completed cleanup requires evidence across state, cloud inventory, and billing.

### Verifying State

Run:

```bash
terraform state list
terraform plan
```

Once all state-managed resources are destroyed, `terraform state list` should show no lab resource instances. The state object in the backend may still exist with empty metadata or outputs; that does not indicate cloud resources are still running. Keep the backend and state history per policy rather than deleting the backend right after `destroy`.

A subsequent normal plan after cleanup should not propose recreating destroyed lab resources. If `plan` still wants to create resources, HCL likely still declares them; if it proposes updates, deletes, or replacements, identify why. Never apply just to produce an empty plan without understanding the changes.

### Verifying Cloud Inventory

Check across all recorded accounts and regions. Confirm no instances, volumes, snapshots, IP addresses, NAT Gateways, load balancers, databases, buckets/objects, log groups, or other resources remain for the lab project. Filter by both tags and saved inventory IDs, as some resource types do not support tags or may lack them.

If multiple regions were involved, inspect every region in scope. For global resources like buckets or IAM roles, verify at the account level. Document any approved exceptions and their owners.

### Verifying Costs and Permissions

Monitor Cost Explorer or billing dashboards after data updates. Verify compute, storage, network, and backup charges tied to the lab stop accruing. Billing data lags behind deletions; note the verification timestamp and schedule a follow-up check if needed.

Revoke temporary credentials, access keys, or role trusts no longer required per procedure. Confirm any exposed secrets were rotated and old credentials no longer function. Archive audit logs, plans, inventory results, and approvals in controlled documentation storage.

## 10. Handling Destroy Failures

Never blindly re-run `terraform destroy`. Read the error and classify the cause:

| Symptom | Common Cause | Resolution |
|---|---|---|
| `AccessDenied` / `Forbidden` | Runner lacks permissions or session expired | Verify principal, session, and policies; grant required permissions and re-plan |
| `ResourceInUse` / `DependencyViolation` | Resource still has dependents or another service uses it | Identify dependencies, detach links per process, and generate a new plan |
| Bucket not empty | Remaining objects, versions, delete markers, or multipart uploads | Inspect retention and data; empty per policy then continue |
| Deletion protection enabled | Protection mechanism is active | Confirm owner and approval before disabling protection |
| State lock | Another process is operating on state | Identify the lock holder; never pass `-lock=false` to bypass |
| Provider timeout / throttling | Slow API, rate limiting, or service still converging | Check live status, wait deliberately, and generate a new plan |
| Partial deletion | Apply interrupted or some operations failed | Inspect current state and inventory, then generate a fresh plan from the verified state |

If a resource was manually deleted outside Terraform, check state and live APIs before continuing. If state still maps to a nonexistent ID, the provider may handle it differently on the next refresh or plan. Use state commands like `state rm` only within a well-understood procedure; that command removes the state mapping without deleting cloud resources.

## 11. Deliverables and Completion Criteria

Close out the lab with an auditable completion record containing:

1. **Pre-cleanup inventory:** workspace, backend key, account/region, resource addresses, IDs, and non-state resources.
2. **Secrets audit report:** inspected locations, scan findings, credentials rotated, and confirmation that no live secrets remain in active source code.
3. **Permissions audit report:** Terraform runner principal, runtime roles, notable permissions, revoked access, and approver.
4. **Cost report:** cost-bearing resource groups, estimates or billing figures, and items requiring post-cleanup monitoring.
5. **Reviewed destroy plan:** deletion scope, retained resources, rationale, and approval confirmation.
6. **Cleanup evidence:** post-destroy `state list`, per-account/region inventory results, documented exceptions, and billing status.
7. **Final record:** completion timestamp, operator, verifier, and follow-up items.

Use this checklist:

- [ ] Confirmed repository, root module, backend, workspace, account, and region.
- [ ] Reconciled source code, state, and cloud inventory.
- [ ] Scanned source and history for secrets per policy.
- [ ] Revoked or rotated any exposed secrets.
- [ ] Audited Terraform runner and runtime role permissions.
- [ ] Evaluated costs and commonly overlooked resources.
- [ ] Destroy plan reviewed and approved.
- [ ] Applied the scoped destroy plan.
- [ ] Checked for out-of-state resources and leftover storage items.
- [ ] Verified state, cloud inventory, and billing.
- [ ] Protected backend, audit logs, and retained backups.
- [ ] Revoked temporary credentials and unneeded lab permissions.

## 12. Self-Check

1. Why does a successful `terraform destroy` not prove every resource created for the lab is gone?
2. How does `sensitive = true` protect value display, and where does it not provide protection?
3. Why must the Terraform runner and runtime role be audited separately?
4. Name at least four resource types or data items that can keep incurring charges after an EC2 instance is terminated.
5. Why should you not delete the state backend immediately after cleanup?
6. How does `terraform state rm` differ from `terraform destroy`?
7. After cleanup, which evidence sources must be reconciled before closing the lab?

Close out the lab once secrets are handled, permissions are audited, remaining costs are accounted for, and lab resources are verified across both state and cloud inventory. Archive evidence and preserve the backend per policy so the team can audit, reconcile, and refine workflows for future deployments.
