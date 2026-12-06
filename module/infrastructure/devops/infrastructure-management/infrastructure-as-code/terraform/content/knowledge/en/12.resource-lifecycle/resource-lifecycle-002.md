# Using create_before_destroy and Evaluating Naming or Capacity Constraints

When a resource attribute forces Terraform to replace a resource, the default order is typically to destroy the old object and then create the new object. For services that must maintain availability, the interval with no resource present can cause disruption. The `create_before_destroy` lifecycle rule reverses that order: Terraform creates the replacement object first and then destroys the old object.

This ordering is only feasible when the system allows two objects to coexist for a period of time. Resource names may need to be unique within a given scope; quotas, capacity, IP addresses, licenses, or service limits may be insufficient to hold both the old and new versions simultaneously. Therefore, before enabling `create_before_destroy`, you must evaluate both naming rules and temporary provisioning capacity.

After this lesson, learners will be able to:

- Explain the difference between an in-place change and resource replacement.
- Use `create_before_destroy` to change the order of creation and destruction.
- Determine resource name uniqueness scope and choose a naming strategy that allows two versions to coexist.
- Estimate the capacity and quotas needed during the replacement phase.
- Understand how lifecycle rules affect the dependency graph and dependent resources.
- Read a plan to assess safe replacement and handle failures during creation of the new object.

## 1. How Does Terraform Replace a Resource?

The provider defines which attributes can be updated in-place and which attributes force recreating the resource. When a change falls into the replacement category, Terraform plans two operations: creating a new object and removing the old object.

Under the default order, Terraform usually destroys the old object first and then creates the new one. This suits cases where the platform does not allow two objects to coexist, where the name must stay unchanged, or where capacity is only enough for one object. However, a service gap may occur during the transition.

For example, changing the AMI of an EC2 instance usually requires replacing the instance. The following configuration illustrates a resource that may be replaced when `ami` changes:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id

  tags = {
    Name = var.application_name
  }
}
```

If the plan shows that `aws_instance.application` needs replacement, inspect the change symbol and reason for replacement before applying. Not every change requires replacement; many attributes can be updated in-place depending on the provider schema and service API.

### `create_before_destroy` Changes the Order

Declare the lifecycle rule inside the resource:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id

  tags = {
    Name = var.application_name
  }

  lifecycle {
    create_before_destroy = true
  }
}
```

When Terraform needs to replace the instance, the order becomes:

1. Create the new instance.
2. Wait for the creation operation to complete according to the provider contract.
3. Destroy the old instance.

The resource address in configuration and state remains `aws_instance.application`; Terraform switches that address to the new object once replacement completes. During the transition, both the old and new objects coexist on the platform.

```mermaid
flowchart TD
    A[Detect change forcing replacement] --> B{create_before_destroy?}
    B -- No --> C[Destroy old object]
    C --> D[Create new object]
    B -- Yes --> E[Create new object]
    E --> F[Destroy old object]
    D --> G[Complete replacement]
    F --> G
```

`create_before_destroy` only controls the order once Terraform has decided a resource must be replaced. The lifecycle rule itself does not turn a normal attribute into one that forces replacement, nor does it create a new deployment on its own.

## 2. When Should `create_before_destroy` Be Used?

This rule is useful when a service can run the old and new versions concurrently, and keeping the old version running while creating the new version reduces outage duration.

Common use cases include:

- Replacing a virtual machine with a new image while keeping the old instance running until the new instance is created.
- Replacing a security group, launch template, or infrastructure component that can create a new object with a distinct identifier.
- Updating certificates, endpoints, or infrastructure components where the platform allows two versions to coexist during transition.
- Deploying resources in a blue/green model where two groups of resources need to run simultaneously before traffic shifts.

This rule does not automatically guarantee zero downtime. Terraform only knows that resource creation has completed according to the provider response; it does not necessarily know that the application has booted, health checks have passed, data has synchronized, or traffic has shifted to the new version. If those conditions must be enforced, combine it with rollout mechanisms, health checks, load balancers, or an appropriate blue/green workflow for the service.

Do not enable the rule by default for every resource. If the name must be unique and cannot change, or if the platform lacks quota to hold two copies at once, the create-first plan may fail.

## 3. Evaluating Resource Naming Constraints

Naming constraints are one of the most critical barriers. Some services allow multiple resources with the same display name; other services require unique names within a project, account, region, or globally. The uniqueness scope depends on the specific service and API.

Examples:

- Bucket names in some object storage services must be globally unique.
- Security group names must be unique within a VPC.
- Certain IAM objects or configuration resources must be unique within an account or namespace.
- Display tags such as `Name` on an EC2 instance are usually not unique keys, so they can overlap during replacement.

If the new version must use the exact name held by the old version, creation may be rejected by the API due to a naming conflict. `create_before_destroy` cannot resolve this conflict on its own.

### Using Versioned Names or Unique Suffixes

When supported by the service, generate different names for the old and new versions. You can use:

- A release ID or deployment version provided by the pipeline.
- A short suffix from a commit, build number, or deployment identifier.
- The `name_prefix` attribute if supported by the provider to auto-generate a unique suffix.
- Blue/green names such as `application-blue` and `application-green`.

For example, with an AWS security group, the provider supports `name_prefix` to create a name with a distinguishing suffix:

```hcl
variable "security_group_prefix" {
  type    = string
  default = "application-sg"
}

resource "aws_security_group" "application" {
  name_prefix = "${var.security_group_prefix}-"
  description = "Security group for application"
  vpc_id      = var.vpc_id

  lifecycle {
    create_before_destroy = true
  }
}
```

When the resource needs replacement, the provider can create a new security group with a prefix-generated name before Terraform deletes the old security group. Check the schema and behavior of the AWS provider version in use; not every resource supports `name_prefix`.

### Using a Stable Release Identifier

If a service only accepts a `name` field, you can embed a version identifier in the name:

```hcl
variable "service_name" {
  type = string
}

variable "release_id" {
  type = string
}

resource "example_service" "application" {
  name = "${var.service_name}-${var.release_id}"

  lifecycle {
    create_before_destroy = true
  }
}
```

`release_id` should be supplied by the build or release process and follow the service's naming format and length rules. This identifier must remain stable within a single deployment so repeated plans do not continuously propose replacements.

Avoid using `timestamp()` directly in resource names. The timestamp changes on every evaluation, easily producing diffs on every plan and causing continuous replacements. If a unique identifier is needed, generate it during the release step and pass it in as a controlled input.

### Checking Naming Rules Before Enabling the Rule

| Question | Implication for `create_before_destroy` |
| --- | --- |
| Within what scope is the name unique? | Determines whether two resources can coexist. |
| Can the name change during replacement? | If the name must stay fixed, another mechanism is needed to avoid collision. |
| Does the provider have `name_prefix`? | May allow automatic creation of a new name, but schema must be verified. |
| Does the name have length or character limits? | A version suffix could push the name past limits or violate character rules. |
| Is the name referenced by external systems? | DNS, policies, client configs, or dependent links must be updated when switching versions. |

Renaming can affect systems outside Terraform. Determine how consumers discover the new resource and how references transition before deploying.

## 4. Evaluating Temporary Capacity and Quotas

With `create_before_destroy`, the system needs enough resources to hold both the old and new versions until replacement completes. Calculate capacity for the transition window, not just steady-state post-deployment usage.

For example, a new instance may temporarily require:

- One unit of instance or vCPU quota in the region.
- One private IP address in the subnet.
- One or more network interfaces.
- An additional EBS volume if a new volume is created alongside the instance.
- An Elastic IP or related quota if the architecture attaches static addresses.
- Licenses or concurrency limits enforced by third-party software.

Other resource types have similar limits: number of load balancers, security groups, snapshot capacity, database instances, storage capacity, available IPs, API quotas, or account-level limits.

### Estimating Peak Usage During Replacement

Suppose there are currently 8 instances and each uses 4 vCPUs. When replacing one instance using create-before-destroy, the temporary count rises to 9 instances, corresponding to 36 vCPUs instead of 32 vCPUs. If 3 instances are replaced simultaneously, the peak could reach 11 instances and 44 vCPUs.

Across multiple resource types, calculate each quota separately:

| Resource | Current | Temporary Increase | Peak to Provision For |
| --- | ---: | ---: | ---: |
| Instance | 8 | 3 | 11 |
| vCPU (4 per instance) | 32 | 12 | 44 |
| Subnet IP (1 per instance) | 8 | 3 | 11 |
| Data volume (1 per instance) | 8 | 3 | 11 |

This is a simplified calculation example. In practice, capacity may also be needed for interfaces, snapshots, load balancer targets, public addresses, and supporting resources. If multiple resources are replaced in parallel, peak usage also depends on the dependency graph, parallelism limits, and how the provider executes API calls.

### Multi-Layer Capacity Checks

1. **Account or region quotas:** allowed number of instances, vCPUs, databases, load balancers, volumes, or IPs.
2. **Subnet or network capacity:** available IPs, ENIs, static addresses, and connection limits.
3. **Parent resource limits:** storage pools, cluster capacity, node pools, target counts, or attachment counts.
4. **External service limits:** licenses, active session counts, API rate limits, or per-tenant quotas.
5. **Application load tolerance:** new resources may add temporary load to databases, queues, caches, or backends while both versions run.

If current quotas are insufficient, request a quota increase, batch replacements, reduce parallel rollouts, or use a different rollout strategy. Do not expect Terraform to schedule operations around all service limits automatically.

## 5. Example: EC2 Replacement with Distinguishing Names and Capacity

Suppose an application runs on an EC2 instance. When the AMI changes, Terraform must replace the instance. We want to create the new instance first and use a release identifier to distinguish the two instances during transition.

```hcl
variable "ami_id" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

variable "subnet_id" {
  type = string
}

variable "application_name" {
  type = string
}

variable "release_id" {
  type = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name    = "${var.application_name}-${var.release_id}"
    Release = var.release_id
  }

  lifecycle {
    create_before_destroy = true
  }
}
```

When `ami_id` changes to a new image, Terraform creates the new instance before destroying the old one. The `Name` tag helps distinguish both versions in the console and logs. Because tags are not unique EC2 identifiers, they do not cause API collisions.

Before applying, the operator should verify:

- vCPU and instance quotas are sufficient for the new instance.
- The subnet has at least one available IP for the new instance.
- Required volumes and interfaces can be provisioned concurrently.
- Security groups, IAM profiles, key pairs, and dependencies are ready.
- Monitoring or load balancers have a way to recognize the new instance and verify application health.

In this example, `create_before_destroy` does not automatically wait for the application to become healthy. If the new instance is created at the infrastructure level while the application is not yet ready, destroying the old instance can still cause disruption. Add readiness checks and proper traffic-shifting procedures, or use Auto Scaling/blue-green deployments if high availability is required.

## 6. Impact on the Dependency Graph

Lifecycle rules participate in how Terraform builds the dependency graph. When `create_before_destroy` is enabled on a resource, Terraform propagates this behavior to that resource's dependencies when necessary. In other words, a resource depending on another resource can cause Terraform to create a new dependency before destroying its old version.

For example, if an application resource depends on a foundational resource that must be replaced, Terraform must establish an ordering so both corresponding versions can exist during transition. This propagation of lifecycle behavior can affect resources that do not explicitly declare `create_before_destroy`.

This avoids certain dependency cycles, but it also expands the scope of changes beyond what might be expected. When enabling the rule, inspect upstream resources and the dependency graph, especially if foundational resources have unique names or tight quotas.

Terraform does not allow overriding propagated behavior on a dependency with `create_before_destroy = false` if doing so would create a dependency cycle. If the design cannot create a dependency beforehand, reconsider resource boundaries or how dependencies are expressed.

### Lifecycle Meta-Arguments Require Static Values

Lifecycle rules are evaluated early during graph construction. Therefore, values inside `lifecycle` must be statically declared and cannot depend on runtime variables as in the following invalid example:

```hcl
# Invalid: lifecycle meta-arguments do not accept dynamic conditions
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"

  lifecycle {
    create_before_destroy = var.enable_create_before_destroy
  }
}
```

If two environments require different lifecycle strategies, express them through explicit static configurations or modules rather than passing conditional expressions into lifecycle meta-arguments.

## 7. Interaction with Other Lifecycle Rules

`create_before_destroy` is often used alongside other lifecycle rules, but each rule solves a different problem.

| Rule | Purpose | Considerations When Combining |
| --- | --- | --- |
| `create_before_destroy` | Create the new resource before destroying the old one on replacement. | Requires naming and capacity for two resources to coexist. |
| `prevent_destroy` | Block plans that destroy the resource while the rule is declared. | Can cause replacement plans to fail because replacement still destroys the old copy. |
| `ignore_changes` | Ignore changes to specified attributes when planning updates. | Can hide configuration changes intended by operators; do not use to evade replacement decisions. |
| `replace_triggered_by` | Require resource replacement when a specified resource or attribute changes. | When replacement is triggered, ordering is still affected by `create_before_destroy`. |

Example combining `replace_triggered_by` (using `terraform_data`, available since Terraform 1.4):

```hcl
resource "terraform_data" "application_release" {
  triggers_replace = var.release_id
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
    replace_triggered_by  = [terraform_data.application_release]
  }
}
```

When `terraform_data.application_release` changes, the instance is planned for replacement. `create_before_destroy` specifies creating the new instance before destroying the old instance. This configuration still requires coexisting names/identifiers and sufficient quota during transition.

If `prevent_destroy = true` is added to the resource, Terraform will reject plans that need to destroy that resource, including the step that deletes the old version after creating the new one. `prevent_destroy` is a safeguard, not a non-disruptive replacement mechanism.

## 8. What Happens When Creating the New Resource Fails?

One benefit of create-before-destroy is that the old resource remains intact if creating the new resource fails before Terraform reaches the destroy step. For example, if the API rejects creating the instance due to insufficient quota or a duplicate name, Terraform reports an error and the old instance usually remains running so the service stays available.

However, distinguish between scenarios:

- **Failure before the new object is created:** the old resource still exists; fix the cause and re-run plan/apply.
- **New creation succeeds but a subsequent step fails:** state may reflect partial progress; read diagnostics and state to determine which resources were created.
- **New object is created but the application is unhealthy:** Terraform may still consider resource creation successful if the provider does not check application health; a separate readiness check is required.
- **Cannot destroy the old object:** both versions may continue existing and incurring cost; resolve the deletion failure and plan again.

When apply fails, do not manually delete old or new resources based solely on display names. First inspect the plan, diagnostics, state, and actual platform identifiers to avoid drifting state or deleting a serving resource by mistake.

## 9. Reading a Plan to Assess Replacement

The plan is the critical step to confirm whether Terraform creates first or destroys first and which resources are affected via dependency propagation.

Run:

```bash
terraform plan
```

When reviewing, look for:

- Which resources are marked for replacement and which attribute triggered replacement.
- Whether the `create` and `destroy` order reflects `create_before_destroy`.
- Whether the new resource name can coexist alongside the old name.
- Whether dependency resources are being replaced due to lifecycle propagation.
- Whether any data sources or outputs become unknown due to the changed order.
- Whether peak resource usage exceeds quotas or subnet/cluster capacity.
- Whether deleting the old resource is blocked by `prevent_destroy` or other dependencies.

If you want to test a specific resource in a non-production environment, you can use `-replace` to ask Terraform to plan a replacement:

```bash
terraform plan -replace=aws_instance.application
```

This command only generates a plan; it does not perform replacement until apply is confirmed. Use it only against the appropriate workspace and state, and carefully review all related changes before deploying.

## 10. Strategies When Names Cannot Change or Quotas Are Insufficient

If a resource must keep the exact same name and the service does not allow two resources with that name, or quotas cannot be increased, there are several alternative designs.

### Accept Controlled Destroy-Before-Create

If the service tolerates a brief interruption and two copies cannot run at once, use the default ordering. Schedule a maintenance window, notify consumers, back up data, and confirm recovery readiness before applying.

### Use Blue/Green with Two Separate Identifiers

Create two resource groups or modules with distinct names, such as `blue` and `green`. Provision and verify the new version in the inactive group, then switch DNS, listeners, or routing rules. Once stability is verified, destroy the old group. This approach requires designing traffic-switching state and managing the lifecycle of both groups.

### Batch Replacements

If quotas only cover partial capacity, limit how many resources are replaced simultaneously by splitting the rollout into groups or separate apply runs. Do not rely solely on global parallelism flags to mitigate risk; explicitly define which group deploys first and the criteria to proceed.

### Increase Quotas or Reserve Capacity

If create-before-destroy is a hard requirement, request a quota increase or reserve capacity for the transition window. Verify the quota increase has taken effect in the right account and region before running apply.

## 11. Safe Design and Deployment Workflow

When considering `create_before_destroy`, follow this sequence:

1. **Identify the cause of replacement.** Check provider schema and plan output to see which attribute forces recreation.
2. **Assess service impact.** Determine outage duration under default ordering and required availability level.
3. **Check naming rules.** Determine uniqueness scope, renameability, `name_prefix`, and length/character limits.
4. **Choose an identification strategy.** Use release IDs, unique suffixes, or blue/green if two copies must coexist.
5. **Calculate peak capacity.** Sum old and new versions, including quotas, IPs, volumes, interfaces, licenses, and supporting services.
6. **Inspect dependency propagation.** Check which upstream resources might be affected by lifecycle rules.
7. **Declare lifecycle statically.** Set `create_before_destroy = true` on the resource needing replacement and verify related rules.
8. **Run plan and review.** Confirm create/destroy order, new names, dependent resources, and quota limits.
9. **Prepare readiness and traffic switching.** Use health checks, load balancers, or blue/green workflows if resource creation alone does not prove service readiness.
10. **Apply and observe.** Monitor resource status, application health, and costs until the old version is successfully destroyed.
11. **Reconcile post-deployment.** Verify state, resource counts, names, remaining quotas, and external integrations.

## 12. Review Checklist

Before enabling `create_before_destroy`, confirm:

- Does the change actually require replacement?
- Does creating first solve the desired service availability gap?
- Does the new version's name differ from the old one within the service's uniqueness scope?
- Does the provider support `name_prefix` or another unique identifier mechanism?
- Does the version suffix comply with naming limits?
- Are quotas and capacity sufficient to hold both versions simultaneously?
- Are dependencies receiving unexpected propagated lifecycle behavior?
- Is `prevent_destroy` blocking deletion of the old version?
- Does the application have health checks or a readiness verification procedure?
- Do consumers have a way to switch to the new resource and stop using the old one?
- Does the plan show the expected create-first, destroy-second ordering?
- Is there a contingency plan if creating the new resource fails or deleting the old one fails?

## Conclusion

`create_before_destroy` lets Terraform create a replacement resource before destroying the old one, reducing availability gaps during replacement. To use it safely, ensure both versions can coexist: names must be distinguishable and the system must have enough quota, IPs, storage, and supporting resources. Lifecycle rules also affect the dependency graph and do not verify application health on their own. Combine naming, capacity, dependency, plan, and readiness assessments before applying to select the right replacement strategy.
