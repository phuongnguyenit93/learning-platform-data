# Detecting Drift by Re-Reading the Target System

Infrastructure as Code (IaC) describes the infrastructure state a team wants to maintain. However, actual resources can change after deployment: engineers edit directly in the cloud, another tool applies changes, a service updates attributes on its own, or a deployment only partially completes. When actual state differs from the agreed configuration and managed state, the system exhibits **configuration drift**.

One way to detect drift is to instruct the IaC tool to re-read resources from the target system via the provider's API. The tool retrieves current attributes, compares them with stored state and desired configuration, and reports the differences. With Terraform, refresh and related plan commands support this process.

Re-reading the target system is an important step because state may be stale. However, a successful read only reflects the resources, attributes, and permissions that the tool can observe at that moment. You need to understand what data is read, which differences are detected, and when to update state versus restore configuration.

## 1. What Is Configuration Drift?

Configuration drift is the difference between the actual state of resources and the state described or managed in IaC. Drift can occur in several ways:

- **Manual changes:** an operator opens a firewall port, changes a machine size, or edits a storage policy directly in the cloud console.
- **Changes from other tools:** another pipeline, configuration management tool, or automation system updates resources outside the current IaC scope.
- **Service-driven changes:** the platform adjusts attributes, updates default values, or alters operational status.
- **Incomplete changes:** a deployment is interrupted after the API modified a resource but before state was fully updated.
- **Unapplied code changes:** the configuration changed, while the infrastructure remains in the old state.

For example, Terraform declares a security group allowing only HTTPS from an internal network range. Later, an engineer adds an SSH rule from a broad IP range directly in the cloud. Because the new rule is not described in IaC, the actual state has drifted from the desired state.

Not every difference is drift that needs fixing. Some attributes are computed by the platform, change over time, or are intentionally managed by another system. The team needs to define which attributes are owned by IaC, which are permitted to change, and which exceptions have been approved.

## 2. Three States to Distinguish

To interpret re-read results, distinguish three sources of information:

1. **Desired configuration:** the IaC code and input data describing the state the team wants to maintain.
2. **Stored state:** the record linking resource addresses to actual resources and the attributes known at the last update.
3. **Target system state:** the current attributes read from the platform or service API.

State is not an always-up-to-date copy of the target system. If someone modifies a resource outside Terraform, state may still hold the old value. The refresh process re-reads resources and updates observed information in the run's working memory.

```mermaid
flowchart TD
    A[Desired configuration] --> D[Terraform Core]
    B[Stored state] --> D
    C[Target system API] -->|Provider reads resources| D
    D --> E[Compare attributes]
    E --> F[Plan and report differences]
    F --> G{Remediation decision}
    G --> H[Update state to match reality]
    G --> I[Restore infrastructure to desired configuration]
    G --> J[Accept controlled exception]
```

The comparison helps answer two different questions: whether actual resources differ from state, and whether actual resources differ from desired configuration. These two questions are related, but they are not the same.

## 3. How Does the Tool Re-Read the Target System?

In Terraform, the provider is the component that communicates with the platform API. During refresh, Terraform asks the provider to read information for managed resources. The provider calls the corresponding API, interprets the response, and returns the attributes it supports back to Terraform.

General flow:

1. Terraform identifies the resources present in state and configuration.
2. Terraform initializes the provider with the appropriate configuration and authentication identity.
3. The provider calls the API to read resources on the target system.
4. The platform returns IDs, attributes, and current status.
5. The provider transforms the data according to the resource schema.
6. Terraform compares the read data against state and desired configuration.
7. Terraform presents differences in a plan or refresh-only result.

For example, if the configuration declares `instance_type = "t3.small"` but an operator changes the machine in the cloud to `t3.medium`, the provider can read the current machine type. Terraform then compares the read value against the configuration and can propose a change to return the machine to the declared type, depending on the attribute and provider rules.

This process requires credentials with read permissions for the relevant resources. Read permissions can be separate from create, update, or delete permissions. An identity with appropriate read-only permissions can be used for periodic drift checks, reducing the risk of detection accidentally modifying infrastructure.

## 4. Detecting Drift with `terraform plan`

By default, `terraform plan` refreshes managed resources before comparing desired configuration against current state. Thus, plan is usually the direct way to detect changes outside Terraform and see what the tool proposes to converge to configuration.

```bash
terraform plan
```

If the target system differs from configuration, the plan may display operations such as:

- In-place updates.
- Resource replacement (destroy and create, or create and destroy, depending on resource and lifecycle rules).
- Creating new resources if the configuration requires them and no corresponding object exists.
- Deleting a managed resource if it is no longer in the configuration.

A plan only presents a proposal. Running `terraform plan` does not automatically apply the proposed changes. This is useful for drift detection workflows: the team can collect differences, review them, and decide how to proceed later.

To clearly distinguish no changes, changes present, and errors in scripts, you can use:

```bash
terraform plan -detailed-exitcode
```

With this option, exit code `0` typically indicates the plan has no differences; `1` indicates an error; `2` indicates changes are proposed. The pipeline should handle all three cases separately, avoiding treating exit code `2` as a regular execution failure or treating `0` as proof that all out-of-scope attributes are correct.

Do not use `-refresh=false` for a standard drift check. This option skips re-reading resources from the target system and can cause the plan to rely on stale state, losing the ability to detect changes outside Terraform.

## 5. Using Refresh-Only to Inspect Changes on the Target System

Sometimes the immediate goal is to update state information based on current resources without asking Terraform to change infrastructure to match configuration yet. Terraform supports refresh-only mode for this scenario.

Generate a refresh-only plan:

```bash
terraform plan -refresh-only
```

This command re-reads resources and displays the state updates needed to reflect the observed state. It does not propose directly modifying resources to match desired configuration during that refresh-only plan.

If the team confirms the out-of-band changes are valid and wants to record them in state, they can apply:

```bash
terraform apply -refresh-only
```

Applying refresh-only updates state to reflect the actual state read from the provider; it does not apply resource changes from configuration like a normal apply. Afterwards, a normal `terraform plan` should be run to see whether desired configuration still differs from the newly recorded state.

Before updating state, determine whether the drift is acceptable. If someone just opened an unauthorized access port, recording that change in state does not make the configuration safe. Updating state only records reality; it does not resolve the reason for the change.

> Note: the legacy `terraform refresh` command can update state directly without providing a clear plan review step. Modern workflows should prefer `terraform plan -refresh-only` to preview and `terraform apply -refresh-only` after confirmation.

## 6. Reading Results and Identifying the Source of Drift

When a plan shows differences, do not apply immediately. First, classify the root cause:

| Cause | Observable Signs | Direction to Handle |
|---|---|---|
| Manual change | Audit logs record a user or console/API update | Verify reason, update code, or restore configuration |
| Managed by another tool | Actor is another pipeline or service identity | Clarify resource ownership and prevent two tools writing |
| Self-adjusting service | Attribute changes with state or platform policy | Determine if it is a dynamic attribute or needs modeling |
| Unapplied code change | Configuration differs from state while API matches state | Review and apply approved changes |
| Provider reads differently than expected | Values normalized, missing, or schema differs | Check provider version, API, and resource docs |
| Interrupted previous apply | Partial resources changed, state out of sync | Check API and state, generate a new plan before continuing |

Platform audit logs help identify the actor, timestamp, and API action. Combining this information with commits, pipeline runs, and plans helps distinguish intentional changes from unauthorized ones.

If the difference is a valid exception, document the owner, scope, reason, and expiration. If the change must persist long-term, update IaC code to describe the new state and review it like a standard change. If the change is invalid, create a plan to restore configuration after assessing impact.

## 7. Limitations of Re-Reading the Target System

Reading APIs is an important source of information, but it does not always reveal the complete state or behavior.

### Only Reads Resources Within Management Scope

A root module's plan typically focuses on resources known to that scope's state and configuration. Resources created outside IaC, resources in other states, or external services may not appear. Detecting them requires inventory, cloud configuration services, or separate import and management workflows.

### Providers Only Read Supported Attributes

Providers map the API to a resource schema. If an attribute is not read by the provider, not represented in the schema, or not exposed by the API, Terraform cannot compare it completely. Older provider versions may also not recognize new platform attributes yet.

### Lack of Read Permissions Produces Incomplete Results

If the execution identity lacks permission to describe certain resources or attributes, refresh may fail. Permission errors must not be treated as "no drift". Distinguish between a successful check, detected changes, and an incomplete check.

### APIs May Have Latency or Eventual Consistency

After a change, read APIs may not return the new value immediately. Some services process asynchronously or have consistency lag. Providers may retry or wait, but wait times are bounded. Reading too early may not reflect the final state.

### Dynamic Attributes and Computed Values

Some attributes are assigned automatically by the platform, updated by status, or change during operations. Without distinguishing user-managed values from service-managed values, the team may receive meaningless diffs or try to enforce an inappropriate value.

### `ignore_changes` Reduces Visibility of Certain Differences

Terraform's `lifecycle.ignore_changes` tells Terraform to ignore differences on specified attributes during update planning. This helps when another system is allowed to manage a specific attribute, but it also means changes to that attribute may not surface as proposed fixes in normal plans. Use it only when there is a clear owner and explanatory documentation.

### One Read Does Not Prove Runtime Behavior

An API can confirm security group configuration, but it does not prove the application has no vulnerabilities or cannot be accessed through another path. Re-reading configuration must be combined with testing, observability, and runtime security assessments.

## 8. Re-Reading Resources Is Not Full Cloud Inventory

Terraform refresh focuses on resources Terraform manages in the current run's state. It is not a comprehensive inventory tool for every resource in an account or subscription.

If the goal is to find resources created outside the IaC workflow, combine it with platform inventory or posture management tools. When an unmanaged resource is discovered, the team needs to decide:

- Is the resource valid and needed to remain in existence?
- Should it be brought into IaC and state via import?
- Should it be deleted through an approved workflow?
- Who owns and is responsible for operating that resource?

Do not automatically import or delete every unfamiliar resource just because it does not appear in the repository. A resource might belong to another system, be managed by another team, or be a shared component.

## 9. Periodic Drift Detection Workflow

A periodic workflow should prioritize observability and safety. It can be organized as follows:

1. Select the right root module, workspace, backend, and environment to check.
2. Use locked or controlled Terraform and provider versions.
3. Grant an identity read permissions for resources and access to state; avoid granting apply permissions if the job only detects drift.
4. Run `terraform plan` or `terraform plan -refresh-only` depending on the check's objective.
5. Record exit code, plan summary, timestamp, commit, and resource scope.
6. If differences exist, create an alert or ticket for the owner instead of automatically applying.
7. Cross-check audit logs and inventory to find the change source.
8. Classify the drift: accept, update IaC, restore, or transfer ownership.
9. Generate a new plan and require review before modifying infrastructure.
10. Store evidence and track exceptions until resolved.

The schedule can be daily or tuned to criticality and change frequency. Production may need more frequent checks, while accounting for API limits, runtime, and state locking. Avoid running multiple refresh/apply jobs concurrently on the same state.

## 10. Automating Checks Without Auto-Fixing Every Drift

Detection and remediation are two separate decisions. A scheduled job can run a plan with read permissions, save the summary, and trigger alerts when changes appear. This reduces the risk of an automated job overwriting an emergency or valid change.

Only auto-remediate cases that have been thoroughly evaluated, have clear rules, limited scope, and a rollback mechanism. For example, a mandatory cost tag might be auto-added if the organization confirms that operation is safe. Changes to network routes, IAM, databases, or storage require review because they can affect connectivity, access, or data.

Before applying to fix drift, check:

- Does the plan replace or delete resources?
- Can the change cause downtime or data loss?
- Is the resource managed by another tool?
- Is an emergency exception still active?
- Is state properly updated and locked?
- Is there a recovery plan if the change causes an incident?

## 11. Example: Detecting Security Group Changes Outside Terraform

A module declares a security group for application servers:

```hcl
resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Allow HTTPS from approved network"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS from internal range"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
```

After deployment, an operator adds an SSH rule from a broad network range in the console. Terraform state does not know about this rule yet. When running:

```bash
terraform plan
```

The provider reads the current security group and Terraform compares it against the configuration. The plan may propose deleting the undeclared SSH rule, depending on how the provider represents and manages security group rules.

The team should not apply immediately just because the plan wants to delete the rule. First check audit logs to identify who added the rule and why. If the rule is an approved emergency change, update the IaC configuration and review it; if invalid, confirm there is no operational impact and then apply the remediation plan. Afterwards, run plan again to verify configuration and reality are aligned.

This example illustrates the detection and remediation decision process; exact security group schemas depend on the AWS provider version and how the team declares rules.

## 12. Evidence and Metrics for Tracking Drift

Each check should store enough information for traceability:

- Check timestamp and job identifier.
- Commit, Terraform version, and provider version.
- Environment, workspace, root module, and state reference.
- Identity used to read the target system.
- Plan outcome: no diff, diff detected, or error.
- Affected resources/attributes at a level that does not expose secrets.
- Ticket, owner, and remediation decision.
- Detection time, remediation time, and re-verification result.

Useful metrics include:

| Metric | Meaning |
|---|---|
| Drifts detected | Level of out-of-band changes within observed scope |
| Drift age | How long drift exists before being resolved |
| Time to detect | Duration from when the change occurred to when it was identified |
| Time to remediate | Duration from detection to closure of remediation |
| Check failure rate | Level of missing permissions, API errors, or toolchain issues |
| Active exceptions | Number of approved differences and remaining validity |

Do not optimize solely for a "zero drift" metric. The goal is timely detection, accurate classification, and risk-based handling. Some differences are intentional; what matters is that they are documented and controlled.

## 13. Key Takeaways

- Drift is the difference between actual state and agreed configuration or managed state.
- Distinguish desired configuration, stored state, and state read from the target system's API.
- Terraform refresh uses providers to re-read managed resources.
- `terraform plan` refreshes by default before proposing changes; `-refresh=false` disables re-reading during that plan run.
- `terraform plan -refresh-only` previews updating state to match reality; `terraform apply -refresh-only` records approved state updates.
- Refresh-only does not modify infrastructure; it only updates management information in state.
- Read permissions, state scope, provider schemas, and API availability limit detection capability.
- `ignore_changes` can hide differences in specified attributes from normal update planning.
- Terraform refresh is not a full cloud inventory; resources outside state require separate tools and workflows.
- Detecting drift does not mean auto-applying; identify the root cause, owner, and impact before fixing.

Re-reading the target system helps IaC detect changes that stale state cannot reveal. When combining plans, refresh-only, appropriate read permissions, audit logs, and review workflows, teams can detect drift early while maintaining control over decisions to update state or restore infrastructure. Detection capability always depends on the scope and quality of observable data, so IaC must be paired with inventory, testing, and continuous monitoring.