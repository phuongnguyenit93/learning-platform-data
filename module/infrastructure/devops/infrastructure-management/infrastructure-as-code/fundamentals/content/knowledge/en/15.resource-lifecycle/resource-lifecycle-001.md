# Creating, Updating In-Place, Replacing, and Deleting Resources

An Infrastructure as Code (IaC) declaration describes a resource and its desired state. When the configuration changes or the actual state differs from the description, the IaC tool must decide how to bring the system to the target state. The primary actions in a resource lifecycle are **create**, **update in-place**, **replace**, and **delete**.

These actions carry different levels of impact. Updating a tag is usually less risky than replacing a server; deleting a bucket can directly affect data; replacing a network can impact many dependent resources. Therefore, operators need to understand why the tool chooses an action, which resources are affected, and the order of execution before applying a plan.

## 1. Resource Lifecycle in IaC

A resource typically goes through the following states:

1. **Unmanaged:** the resource does not exist yet or has not been brought into the tool's state.
2. **Created:** the tool calls an API or management mechanism to create the resource according to the configuration.
3. **Managed:** the state links the configuration address to the physical ID; the tool can read and reconcile attributes.
4. **Updated:** certain attributes change while the resource retains its identity and ID.
5. **Replaced:** the old resource is destroyed and a new resource is created to meet the requirements.
6. **Deleted:** the resource is removed from the target system and the management mapping is updated.

Not every resource supports every type of update. Whether an update can be performed in-place or requires replacement depends on the platform API, the resource type, the changed attribute, and how the provider implements its schema.

With Terraform, a resource block describes the desired state. The provider reads the current state, sends create/update/delete requests, and returns resource information for Terraform to record in state. State helps the tool recognize which objects are being managed; the target system remains where the actual resource exists.

## 2. Creating Resources

Creation occurs when a configuration declares a resource, but the tool does not yet have a mapping to a corresponding managed object. The tool resolves inputs, processes dependency relationships, and then calls the provider to create the resource on the platform.

For example, Terraform declares a bucket for storing logs:

~~~hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "example-application-logs"

  tags = {
    Purpose   = "application-logs"
    ManagedBy = "terraform"
  }
}
~~~

On the first apply, Terraform may propose creating the bucket if the resource does not yet exist and the configuration is valid. Upon successful creation, the provider returns attributes such as the resource name or ID; Terraform records the mapping in state.

Before creating a new resource, check:

- Is the name or identifier unique within the scope required by the platform?
- Does the resource depend on any network, role, encryption key, or foundational resource?
- Do the provider and execution identity have sufficient permissions to create the resource?
- Do quotas, regional limits, and organizational policies allow creation?
- Does the default configuration meet security and operational requirements?

If the resource already exists but is not yet managed by state, the tool may report a conflict instead of automatically taking ownership. When you want to bring an existing resource under IaC management, declare the matching configuration and then use the tool's import workflow. Do not create a duplicate resource just because the state lacks a mapping.

## 3. Updating In-Place

An in-place update occurs when the provider and platform can modify one or more attributes without needing to destroy the current resource. The resource's identity and primary identifier are usually preserved.

For example, changing a server's tags or updating certain parameters may be supported directly by the platform:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "application-web"
    Environment = var.environment
    Owner       = "platform-team"
  }
}
~~~

If only a tag is changed and the provider determines that the attribute can be updated in-place, the plan can show an update change rather than recreating the server.

An in-place update can still cause operational impact. Changing a database configuration, security group, or service capacity can interrupt connections, require a restart, or affect performance. Therefore, an update symbol should not be treated as a guarantee of zero downtime.

When evaluating an update, look at:

- Which attributes are changing and what are the old/new values?
- Does the API apply immediately or require convergence time?
- Does the service need a restart, failover, or client reconfiguration?
- Are workloads using the resource affected?
- Can the update be applied in stages or via a rolling strategy?

## 4. Replacing Resources

Replacement is the action of destroying the current resource and creating a new one to satisfy the desired configuration. Replacement typically occurs when a changed attribute cannot be updated in-place, or when another condition requires the provider to recreate the resource.

Some common causes:

- An attribute is defined by the platform as immutable after creation.
- Changing an image or boot configuration requires creating a new server.
- Changing an identifier or attachment relationship does not support updates.
- A resource is intentionally forced to be replaced in the configuration.
- A meta-argument or trigger in IaC requires recreation when a related value changes.

For example, changing the AMI of an EC2 instance usually causes Terraform to propose replacing the instance because the image is used at machine launch time. The plan needs to be inspected to see whether the new instance will be created before or after the old instance is destroyed.

In a Terraform plan, some common symbols appear:

| Symbol | Meaning |
|---|---|
| + | Create resource |
| ~ | Update resource in-place |
| - | Delete resource |
| -/+ | Replace: destroy old resource then create new resource |
| +/- | Replace: create new resource then destroy old resource |

Displayed symbols help identify the action type, but reviewers still need to read the changed attribute details, dependencies, and plan summary. A plan can contain multiple interrelated actions, not just a single resource block.

## 5. Replacement Order: Destroy First or Create First

By default, many replacement scenarios in Terraform use the order of destroying the old resource first and then creating the new resource. This avoids having two resources exist simultaneously, but it can create an outage window or make the service unavailable during the transition.

Terraform supports the `create_before_destroy` lifecycle rule to request creating the replacement resource before destroying the old resource:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
~~~

With this option, the tool attempts to create the new instance first and then delete the old instance. This approach can reduce downtime, but it is only suitable when the platform allows both resources to coexist during the transition phase.

Conditions to check:

- Does the resource name or address require uniqueness such that two versions cannot coexist?
- Is there enough quota to hold both the old and new resources simultaneously?
- How can dependent resources switch to the new ID?
- Can the load balancer or routing mechanism shift traffic to the new resource before the old one is deleted?
- Does data need to be synchronized or migrated between the two resources?

`create_before_destroy` does not automatically build a complete zero-downtime strategy. It controls lifecycle ordering in the Terraform graph; traffic shifting, health checks, data synchronization, and rollback still need to be designed.

This option can propagate through dependencies. When a dependent resource also needs to be created first to support the new resource, Terraform may apply corresponding behavior to dependencies according to lifecycle rules. Therefore, read the entire plan rather than only looking at the resource where `create_before_destroy` is declared.

## 6. Deleting Resources

Deletion occurs when a resource is requested to be removed from the target system. In the declarative model, this typically happens when a resource block is removed from the configuration or when an operator requests destroying resources within management scope.

For example, if a bucket is no longer declared and is being managed by Terraform, the plan may propose deleting the corresponding bucket. The impact depends on the resource type and platform policies:

- Virtual machines may be stopped and deleted; data on ephemeral disks may be lost.
- Volumes may be deleted or retained depending on the configuration and platform.
- Databases may lose data if appropriate backups or retention are not in place.
- Buckets may fail to delete if objects still exist, or may delete data if the provider and API perform that operation.
- Deleting a DNS record can prevent clients from resolving the service name.

Before deleting, identify the owner, data, dependent resources, retention policies, and recovery capabilities. For critical resources, there should be verified backups and a separate approval process.

### Protecting Resources from Accidental Deletion

Terraform has the `prevent_destroy` lifecycle rule:

~~~hcl
resource "aws_db_instance" "primary" {
  identifier        = "application-primary"
  allocated_storage = 100
  engine            = "postgres"
  instance_class    = "db.t3.medium"

  lifecycle {
    prevent_destroy = true
  }
}
~~~

While the resource block still exists with `prevent_destroy = true`, Terraform rejects plans that would destroy that resource. This mechanism helps catch some accidental deletions.

This is not a standalone data protection mechanism. If the resource block is removed completely from the configuration, the `prevent_destroy` rule is also no longer in the configuration to prevent the proposed deletion action. The platform may provide additional deletion protection, policies, or IAM permissions to prevent deletion; for critical resources, layers of protection and backups should be combined.

## 7. Common Lifecycle Meta-Arguments in Terraform

Terraform provides the `lifecycle` block to adjust certain resource management behaviors:

| Meta-argument | Effect | Notes |
|---|---|---|
| create_before_destroy | Create replacement resource before destroying old resource | Requires quota, naming, and transition design that allow coexistence |
| prevent_destroy | Block destruction plans while the rule remains applied to the resource | Does not replace platform deletion protection and backups |
| ignore_changes | Ignore changes to specified attributes when planning updates | Can mask drift if used too broadly |
| replace_triggered_by | Force resource replacement when a specified resource or attribute changes | Ensure the replacement is actually necessary |
| precondition | Check conditions before executing the related operation | Should be used to detect invalid assumptions early |
| postcondition | Check conditions after reading or creating the resource | Does not replace end-to-end operational checks |

Example using `replace_triggered_by`:

~~~hcl
resource "terraform_data" "application_release" {
  triggers_replace = var.release_id
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [
      terraform_data.application_release
    ]
  }
}
~~~

When the release value changes, `triggers_replace` causes `terraform_data.application_release` to be replaced; `replace_triggered_by` then triggers replacement of the instance. This is a mechanism to use intentionally because it can generate large changes even when other configuration attributes have not changed.

`ignore_changes` must be used cautiously. For example, if an external system outside IaC regularly writes a tag onto a resource, you can ignore a specific tag attribute according to the appropriate schema. If you ignore attributes broadly, the tool may no longer detect changes that the team genuinely needs to manage.

## 8. Dependencies Determine Creation and Deletion Order

Resources often depend on each other. A server needs a subnet; a subnet needs a VPC; an instance may need a role and a security group. The IaC tool builds a dependency graph to determine the order of operations.

~~~mermaid
flowchart TD
    A["VPC"] --> B["Subnet"]
    B --> C["Server"]
    D["Security group"] --> C
    E["IAM role"] --> C
    C --> F["Target group / health check"]
    F --> G["Load balancer routing"]
~~~

When creating, the tool typically creates foundational components first and dependent components afterward. When deleting, the order is usually reversed so a resource is not deleted while another component still needs it.

For example, a server needs a subnet, so the subnet must exist before the server is created. When tearing down an environment, the server needs to be removed before the subnet. Attribute references usually allow Terraform to infer implicit dependencies; `depends_on` can be used when there is a real dependency relationship that cannot be expressed through direct references.

If a change replaces a foundational resource, dependent resources may need to be updated or replaced as well. Therefore, a small change to a root resource can sometimes produce a large plan. Reviewers need to inspect the entire action graph and indirectly affected resources.

## 9. Reading and Reviewing a Change Plan

A plan shows what the tool intends to do before changing the target system. With Terraform, the basic workflow is:

~~~bash
terraform validate
terraform plan -out=tfplan
terraform show tfplan
~~~

After review and approval, the exact saved plan can be applied:

~~~bash
terraform apply tfplan
~~~

In a real pipeline, protect the plan artifact and tie it to the commit, environment, workspace/backend, and identity used to generate the plan. Do not apply a stale plan after the configuration or actual state has changed significantly.

When reading a plan, check:

1. How many resources are created, updated, replaced, and deleted?
2. Which resources are replaced and which attributes cause the provider to require replacement?
3. Is the replacement order destroy-first or create-first?
4. Are any data-bearing or shared resources impacted?
5. Do any dependencies cause actions to cascade to other resources?
6. Are there sensitive values or access permission changes that require separate review?
7. Does the plan target the right environment, backend, and execution identity?

If the plan contains unexpected deletions or replacements, stop and investigate the cause. Do not apply just because the `plan` command exited successfully.

## 10. Drift and Lifecycle Actions

Drift (configuration drift) occurs when the actual state differs from the described or tracked state. Drift can arise from manual operations, other tools, automatic platform policies, or changes outside the IaC workflow.

When re-reading state, the tool may detect:

- Attributes modified outside the source code that require an in-place update.
- Resources deleted externally on the platform that need to be recreated if still declared.
- Resources changed in a way that causes the provider to require replacement.
- New resources created externally that are not yet managed in state.

Not every difference should be automatically overwritten. The team must determine whether the manual change is valid, whether source code should be updated to reflect the new intent, or whether the old state needs to be restored. If a resource was changed intentionally, update the configuration and test the plan before applying.

## 11. Safe Changes for Stateful or Data-Bearing Resources

Resources with persistent data such as databases, volumes, and buckets require stricter processes than easily replaceable servers.

Before replacing or deleting:

- Identify what data resides in the resource and who is responsible for it.
- Verify the latest backup and perform a restore test when needed.
- Check retention, versioning, deletion protection, and storage policies.
- Determine the allowable downtime and transition plan.
- Check dependent clients, workloads, and other systems.
- Plan data migration, synchronization, and endpoint cutover.
- Prepare a rollback or recovery plan if the new resource fails to function.

For a database, a replacement strategy may involve creating a new database, copying or restoring data, testing the application, switching connections, and only then decommissioning the old database. `create_before_destroy` only assists with create/destroy ordering at the resource layer; it does not automatically perform data migration or guarantee transactional consistency.

## 12. Recovering When a Lifecycle Operation Fails

An apply can stop midway due to timeouts, quotas, API errors, or lost connectivity. In that case, some resources may have been created or updated while other steps remain incomplete.

The recovery process should:

1. Read the error and identify the last completed action.
2. Re-read the state and actual status on the platform.
3. Check which resources have been created, updated, or deleted.
4. Do not re-run manual creation commands without first verifying whether the resource already exists.
5. Generate a new plan to reconcile the current state with the desired configuration.
6. Review the remaining actions before proceeding.

Do not edit the state directly to make a plan look clean without understanding the resource mappings. If you need to import, move, or manipulate state, use commands supported by the tool, back up the state, and adhere to locking mechanisms.

## 13. Example of Reading a Change That May Cause Replacement

Suppose an application server is running with an old AMI. The team updates the `ami_id` variable to a new image. The plan shows that the instance will be replaced:

~~~hcl
variable "ami_id" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "application-web"
  }
}
~~~

Reviewers need to verify:

- Does the new AMI contain the right operating system and application version?
- Does the server store local data that needs to be preserved?
- Will the IP address or DNS change?
- Can the load balancer continue serving from the old instance while the new instance initializes?
- Will health checks confirm the new instance is ready before shifting traffic?
- Is there enough quota for two instances to coexist if using create-before-destroy?

If the application is stateless locally and sits behind a load balancer, a rolling or staged replacement deployment can be designed. If the instance holds critical data or has a fixed endpoint, a dedicated migration and transition strategy is needed.

## 14. Principles of Resource Lifecycle Management

- Understand clearly which attributes the provider supports updating in-place and which require replacement.
- Review the plan to distinguish create, update, replace, and delete.
- Check the create/destroy order along with dependent resources.
- Use `create_before_destroy` when parallel execution is possible and a complete transition plan exists.
- Use `prevent_destroy` as a guardrail in configuration, combined with platform deletion protection and backups.
- Limit `ignore_changes` so it does not mask drift that needs to be managed.
- Consider data, downtime, quotas, identity, and endpoints before replacing or deleting.
- Verify actual status and state after applying or after an incident.
- Retain plans, approvals, and change history to trace the resource lifecycle.

Creating, updating in-place, replacing, and deleting are the fundamental actions that determine how infrastructure changes over time. When understanding the cause and impact of each action, operators can read plans more accurately, protect data-bearing resources, and deploy changes under control.
