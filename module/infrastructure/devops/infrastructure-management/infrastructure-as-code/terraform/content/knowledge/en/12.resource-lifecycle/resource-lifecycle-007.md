# Distinguishing Resource Lifecycle from Execution Dependencies

## 1. Two Distinct Questions When Terraform Manages Infrastructure

When deploying infrastructure with Terraform, operators must answer two questions:

- **Resource lifecycle:** according to what rules is an object created, updated, replaced, or deleted?
- **Execution dependencies:** in what order must Terraform perform those operations across interrelated objects?

The two concepts are related but not identical. Lifecycle describes how Terraform handles a resource when configuration or state changes. The dependency graph determines the order of operations across resources, data sources, and modules so required values are available at the right time.

For example, a virtual machine may need to be newly created before the old machine is deleted to reduce outage duration. That is a lifecycle decision, typically configured with `lifecycle.create_before_destroy`. At the same time, the virtual machine needs its subnet and security group to exist before creation. That is an execution dependency inferred by Terraform from attribute references.

Confusing the two concepts can produce configurations with the right creation order that still replace resources disruptively, or appropriate lifecycle rules that lack required dependencies between resources.

## 2. Lifecycle of a Resource in Terraform

A Terraform resource represents an object that a provider can create, read, update, or delete on a target platform. Across runs, Terraform compares the desired configuration with state and information read by the provider to determine the required actions.

Common actions include:

| Action | Meaning |
|---|---|
| Create | Create a new object when the resource is not yet in state or must be provisioned |
| Read | Read object state from the provider to refresh information |
| Update | Update an existing object if the provider supports in-place modification |
| Delete | Delete an object when configuration no longer requests it or when replacement is needed |
| Replace | Delete and recreate an object when a change cannot be applied in-place or lifecycle rules require replacement |

Not every argument change leads to the same action. Behavior depends on the provider's schema and implementation. One attribute may be updatable in-place; another attribute may force the provider to replace the resource.

For example, when resizing a virtual machine, the provider may support an in-place update. But when changing an attribute fixed at resource creation time, the provider may require replacing the VM. Terraform shows this in the plan as an update or replace action.

Lifecycle can be viewed as the set of rules governing how Terraform handles a resource in those situations.

## 3. Execution Dependencies and the Dependency Graph

The dependency graph is a directed graph Terraform builds from configuration. Attribute references typically create implicit dependencies. If resource B uses a value from resource A, Terraform knows it must process A before it can process B.

Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.110.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.110.1.0/24"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.app.id
}
```

These references create a dependency chain:

```mermaid
flowchart TD
    VPC["aws_vpc.main"] --> SUBNET["aws_subnet.app"]
    SUBNET --> EC2["aws_instance.app"]
```

Terraform needs the VPC before the subnet, and the subnet before the virtual machine. This relationship is inferred from the expressions `aws_vpc.main.id` and `aws_subnet.app.id`.

The dependency graph helps Terraform:

- Order create and update operations based on data relationships.
- Determine destroy ordering in reverse of creation order when resources depend on each other.
- Execute independent operations in parallel.
- Detect dependency cycles where no valid ordering exists.

The dependency graph answers "which operation must wait for which operation?" It does not decide on its own whether every resource is created anew or updated in-place; that decision also depends on configuration diffs, state, the provider, and lifecycle rules.

## 4. Comparing Lifecycle and Dependencies

| Aspect | Resource Lifecycle | Execution Dependencies |
|---|---|---|
| Scope | Behavior of a single resource when modified or deleted | Ordering relationships across resources or modules |
| Core question | How should it be created, updated, replaced, or deleted? | Which component must be processed first? |
| Common mechanism | `lifecycle` block | Attribute references and `depends_on` |
| Example | `create_before_destroy`, `prevent_destroy`, `ignore_changes` | Subnet resource referencing VPC ID |
| Plan impact | Alters actions or conditions permitting an action | Alters ordering and concurrency |
| Example failure | Resource replacement causes downtime or is blocked | Resource created before its dependency is ready |

Both mechanisms can work together. For example, a VM needs a subnet before creation (dependency), and when the VM must be replaced, the team wants the new machine created before the old one is deleted (lifecycle). Both requirements can appear in the same configuration.

## 5. The lifecycle Block Controls Resource Behavior

Terraform provides the `lifecycle` meta-argument inside a resource to customize lifecycle handling. Common rules include:

- `create_before_destroy`: create the replacement resource before deleting the old one.
- `prevent_destroy`: reject plans that delete the resource while this rule remains declared.
- `ignore_changes`: ignore changes to specified attributes during update planning.
- `replace_triggered_by`: require replacing the resource when a referenced resource or attribute has a qualifying planned change.
- `precondition` and `postcondition`: validate conditions before or after resource operations.

Example:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id

  lifecycle {
    create_before_destroy = true
    prevent_destroy       = true

    ignore_changes = [
      tags["ManagedByExternalTool"]
    ]
  }
}
```

In this example:

- Referencing `aws_subnet.app.id` creates a dependency so the subnet is processed before the VM.
- `create_before_destroy` changes the ordering when the VM needs replacement.
- `prevent_destroy` blocks deletion while the resource remains in configuration with this rule.
- `ignore_changes` ignores differences on the specified tag during update planning.

Thus, a single resource can both participate in the dependency graph and define its own lifecycle rules. The two mechanisms address different dimensions of the same deployment workflow.

## 6. create_before_destroy: Ordering During Replacement

By default, when a resource requires replacement, Terraform usually deletes the old object and then creates the new one. With `create_before_destroy = true`, Terraform tries to create the replacement object first and then delete the old object.

Example:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

If an attribute change forces replacement of the VM, the conceptual flow is:

```mermaid
flowchart TD
    A["Start replacement"] --> B["Create new VM"]
    B --> C{"Creation succeeded?"}
    C -- Yes --> D["Delete old VM"]
    C -- No --> E["Keep old VM"]
    D --> F["Complete"]
```

This approach can reduce outage duration because the old object remains in place while the new object is provisioned. However, it only works if the platform allows two objects to coexist during transition.

Consider these limits:

- Resource names may have to be unique, preventing creation of the new copy while the old one still exists.
- Account quotas may be insufficient to run two objects simultaneously.
- IP addresses, DNS, volumes, or external links may require a separate cutover step.
- The application may need health checks or traffic-shifting mechanisms before deleting the old copy.
- Costs may temporarily increase while both resources coexist.

`create_before_destroy` only alters ordering within the replacement operation. It does not automatically confirm the new machine is healthy, does not shift traffic, and does not replace deployment or health-check procedures.

### Impact on Dependent Resources

Terraform may propagate `create_before_destroy` to required dependencies to preserve a valid ordering. When this behavior is propagated, you cannot arbitrarily disable it on a dependency if doing so breaks the ordering required by the graph.

Therefore, when enabling `create_before_destroy`, review the entire chain of related resources, not just the resource with the lifecycle block. A change that appears to affect only a VM can influence how Terraform handles its dependencies.

## 7. prevent_destroy: Guarding Against Unintended Deletion

`prevent_destroy = true` instructs Terraform to return an error if a plan needs to delete the resource while this rule remains active.

```hcl
resource "aws_db_instance" "production" {
  identifier        = "production-db"
  allocated_storage = 100
  engine            = "postgres"
  instance_class    = "db.t3.medium"

  lifecycle {
    prevent_destroy = true
  }
}
```

If a configuration change forces replacing the database or the resource is excluded from configuration while the block remains, Terraform can reject the corresponding destroy plan.

This rule is useful for databases, data buckets, or resources with high recovery costs. However, it is not a backup or comprehensive protection mechanism:

- It does not prevent someone from deleting the resource directly in the cloud console.
- It does not replace backups, retention policies, or IAM permissions.
- If the entire resource block is deleted from configuration, the `prevent_destroy` rule is no longer present in configuration to guard the resource against deletion due to no longer being declared.
- It does not protect state from loss or modification.

For critical resources, combine lifecycle rules with backups, platform deletion protections, access controls, and plan review workflows.

## 8. ignore_changes: Sharing Attribute Management

`ignore_changes` tells Terraform to ignore changes to certain attributes during update planning. This is useful when another tool is assigned ownership of part of a resource's attributes.

For example, an external system applies operational tags:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Environment = var.environment
    Owner       = "platform"
  }

  lifecycle {
    ignore_changes = [
      tags["LastScannedAt"]
    ]
  }
}
```

Terraform continues managing other attributes and tags not listed as ignored. The `LastScannedAt` tag can be updated by an inventory tool without Terraform constantly proposing to revert the value.

You can use `ignore_changes = all` so Terraform does not propose updating the resource based on attribute changes after creation. This significantly reduces Terraform's ability to reconcile the resource with configuration and requires careful consideration.

Key points to remember:

- `ignore_changes` applies to updates; when creating a new resource, Terraform still uses configuration for initial values.
- Ignoring an attribute does not mean Terraform stops managing the resource altogether.
- If too many attributes are ignored, drift can persist undetected in plans.
- Do not use `ignore_changes` to hide configuration errors or bypass review of unwanted changes.

Only ignore attributes with clear ownership boundaries, document which tool manages them, and periodically audit actual state.

## 9. replace_triggered_by: Replacing Based on Changes to Another Resource

Some scenarios require replacing a resource when another resource or attribute changes, even if the current resource's direct arguments do not themselves force replacement.

`replace_triggered_by` expresses that rule:

```hcl
resource "aws_launch_template" "app" {
  name_prefix   = "app-"
  image_id      = var.ami_id
  instance_type = var.instance_type
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    replace_triggered_by = [
      aws_launch_template.app.latest_version
    ]
  }
}
```

When the launch template version has a qualifying planned change, Terraform can require replacing the VM declared with `replace_triggered_by`.

This mechanism relies on references to managed resources or their attributes. If you want to trigger replacement from a pure value such as an input variable, use the `terraform_data` resource to bring that value into the resource model and reference that resource in `replace_triggered_by`.

Do not use replacement triggers if an in-place update suffices. Replacing resources can cause disruption, increase costs, and create extra work on dependent resources.

## 10. precondition and postcondition Checks

Lifecycle also supports `precondition` and `postcondition` to validate configuration assumptions.

- **Precondition** is evaluated before Terraform performs the corresponding operation. It rejects configuration if input conditions or assumptions fail.
- **Postcondition** is evaluated after Terraform obtains the required result. It verifies actual attributes of the object after the operation.

Example:

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr

  lifecycle {
    precondition {
      condition     = can(cidrnetmask(var.subnet_cidr))
      error_message = "subnet_cidr must be a valid CIDR."
    }

    postcondition {
      condition     = self.vpc_id == aws_vpc.main.id
      error_message = "Subnet must belong to the specified VPC."
    }
  }
}
```

The precondition checks that the input CIDR can be parsed. The postcondition checks that the created subnet belongs to the desired VPC.

Conditions validate assumptions during plan/apply. They do not replace the dependency graph. Referencing `aws_vpc.main.id` in `vpc_id` still creates the dependency; conditions simply add validation checks on result validity.

## 11. depends_on Specifies Execution Relationships

`depends_on` declares an explicit dependency when a required ordering relationship is not expressed via an attribute reference.

For example, a VM needs to wait for a policy attachment to complete before being created, yet no argument of the VM directly references the policy attachment:

```hcl
resource "aws_iam_role" "app" {
  name = "app-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "app" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "app" {
  name = "app-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = "t3.micro"
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [
    aws_iam_role_policy_attachment.app
  ]
}
```

Referencing `aws_iam_instance_profile.app.name` creates a dependency on the instance profile. `depends_on` adds an edge to the policy attachment so Terraform waits for the attachment to complete before creating the VM.

`depends_on` controls execution order. It does not by itself request resource replacement, ignore attributes, or protect resources from deletion. Those behaviors belong to lifecycle rules or other Terraform/provider mechanisms.

Prefer implicit dependencies via attribute references. Use `depends_on` only when a genuine dependency exists that cannot be expressed through data flow.

## 12. Creation/Deletion Order Differs from Replacement Strategy

The dependency graph typically produces opposite operation orders for creation and deletion. If a subnet depends on a VPC, Terraform must create the VPC before the subnet; when deleting both, the subnet must be deleted before the VPC.

```mermaid
flowchart TD
    subgraph Create["On Creation"]
      A["Create VPC"] --> B["Create subnet"] --> C["Create VM"]
    end
    subgraph Destroy["On Deletion"]
      F["Delete VM"] --> E["Delete subnet"] --> D["Delete VPC"]
    end
```

When a resource needs replacement, Terraform must coordinate two kinds of rules:

1. Dependencies determine in what order related resources are created or deleted.
2. Lifecycle rules determine whether the old or new object is handled first during a replace operation, if rules like `create_before_destroy` are set.

For example, if changing a subnet forces a VM to be replaced, Terraform respects the relationship between subnet and VM while also applying each resource's lifecycle rules. You cannot look at a single `depends_on` line alone to conclude create-new/delete-old order in every scenario.

## 13. Combined Example of Lifecycle and Dependencies

Suppose a system consists of a VPC, a subnet, and a web VM. The VM references the subnet, creating an implicit dependency. When the AMI changes, the team wants to create the new VM before deleting the old machine.

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.120.0.0/16"
}

resource "aws_subnet" "web" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.120.1.0/24"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.web.id

  lifecycle {
    create_before_destroy = true
  }
}
```

The two rule types work together as follows:

- The VPC must be processed before the subnet due to the `aws_vpc.main.id` reference.
- The subnet must be processed before the VM due to the `aws_subnet.web.id` reference.
- When the VM needs replacement, Terraform applies `create_before_destroy` to create the new machine before deleting the old one, provided the platform allows two instances to coexist.

Data relationship graph:

```mermaid
flowchart LR
    VPC["VPC"] --> SUBNET["Subnet"] --> WEB["Web instance"]
```

Replacement sequence for the VM:

```mermaid
flowchart TD
    A["Old VM running"] --> B["Create new VM"]
    B --> C["Verify creation result"]
    C --> D["Delete old VM"]
```

In practice, add health checks and traffic-switching mechanisms if application-level disruption must be minimized. Terraform only guarantees resource operation ordering per the graph and lifecycle rules; it does not confirm end users can reach the new machine successfully.

## 14. Common Misconceptions

- **"depends_on causes a resource to be created before another resource is deleted."** Incorrect. `depends_on` declares execution dependencies; create/delete order is derived by Terraform from the dependency graph.
- **"create_before_destroy creates a dependency between two resources."** Not its primary purpose. It adjusts create and delete order during resource replacement; dependencies between resources are still defined by references or `depends_on`.
- **"prevent_destroy protects resources in all cases."** Incorrect. It only blocks destroy plans while the lifecycle rule remains in configuration and does not replace backups or platform-level permissions.
- **"ignore_changes stops managing the entire resource."** Incorrect. It ignores specified attributes during update planning; Terraform continues managing the remaining parts.
- **"create_before_destroy guarantees zero downtime."** Incorrect. Unique names, quotas, traffic cutover, and readiness can still cause outages.
- **"Having a dependency means the application is ready."** Incorrect. Dependencies only sequence Terraform operations; readiness requires dedicated checks.
- **"Every resource change is an update."** Incorrect. Providers can require replacement if the changed attribute does not support in-place updates.
- **"Lifecycle rules can replace the dependency graph."** Incorrect. Lifecycle and dependencies answer two different questions and often work together.

## 15. Pre-Apply Verification Workflow

When reviewing a Terraform change, inspect both aspects separately.

**Regarding lifecycle:**

1. Which attributes changed?
2. Does the provider plan an in-place update or replacement?
3. Do any lifecycle rules alter behavior?
4. If replacing, can the old and new resources coexist?
5. Are `prevent_destroy` or `ignore_changes` blocking or masking changes that should be visible?
6. Are precondition/postcondition checks needed?

**Regarding execution dependencies:**

1. Which resources reference attributes of other resources?
2. Are there hidden relationships requiring `depends_on`?
3. Is deletion order safe and consistent with dependency relationships?
4. Can independent resources run in parallel?
5. Are there dependency cycles or overly broad dependencies?
6. Is dependency ordering being confused with application readiness?

Useful commands include:

```bash
terraform fmt -recursive
terraform validate
terraform plan
terraform graph
```

`terraform plan` shows planned resource actions, while `terraform graph` lets you inspect dependency relationships. The two outputs complement each other: plan helps review create/update/delete/replace; graph helps understand ordering and relationships between components.

Do not rely solely on `terraform validate` passing to conclude a change is safe. Review the plan, verify state/workspace/backend, and assess operational impact before applying.

## 16. Key Takeaways

Resource lifecycle describes how Terraform creates, updates, replaces, or deletes a resource. The dependency graph describes operation ordering across resources based on attribute references or `depends_on`. Lifecycle meta-arguments such as `create_before_destroy`, `prevent_destroy`, `ignore_changes`, and `replace_triggered_by` adjust resource behavior; they do not replace declaring data relationships and execution order.

When designing configurations, define lifecycle behavior and dependencies separately. Use attribute references to express data flow, add `depends_on` only for hidden relationships, and select lifecycle rules matching replacement, protection, or shared attribute ownership requirements. Review both the plan and the dependency graph before applying to understand what Terraform will do and in what order.
