# Implicit Dependencies via References and Explicit Dependencies

When describing infrastructure with Terraform, resources often need to be created or updated in a specific order. An application server needs a subnet and security group before initialization; an instance profile needs an IAM role; an application may require permission policies to be attached to the role before running its startup script.

Terraform builds a dependency graph to determine the execution order of operations. Most relationships are inferred automatically from attribute references in the configuration. When a behavioral relationship exists that cannot be expressed through a data reference, the author can declare it explicitly using `depends_on`.

Understanding the difference between implicit and explicit dependencies keeps configurations concise, properly ordered, easy to review, and free from errors such as premature resource creation or dependency cycles.

## 1. The Dependency Graph in Terraform

An IaC configuration can declare many independent resources alongside interrelated ones. Terraform represents these relationships as a directed graph. Each node represents a resource or step to be executed; an edge indicates that one node must be processed before another.

For example, a web server needs a subnet and a security group. Terraform must create the network components before creating the server that uses them. If two resources have no dependency relationship, Terraform can process them in parallel.

The dependency graph helps Terraform:

- Determine the order for creating and updating resources.
- Identify operations that can run concurrently.
- Determine the destruction order in reverse to avoid deleting a component while another still needs it.
- Compute the change plan based on relationships between resources.
- Detect dependency cycles that prevent determining a valid order.

For an edge A → B, A can be understood as a prerequisite of B: Terraform must process A before processing B during the relevant creation or update operation.

## 2. Implicit Dependencies via Attribute References

An implicit dependency arises when one resource's configuration references an attribute of another resource. Terraform sees the reference and automatically creates an ordering relationship in the graph.

Example:

```hcl
resource "aws_security_group" "web" {
  name        = "orders-web"
  description = "Allow HTTPS to the orders web tier"
  vpc_id      = aws_vpc.main.id
}

resource "aws_instance" "web" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.app.id
  vpc_security_group_ids = [aws_security_group.web.id]
}
```

In this example:

- The security group references `aws_vpc.main.id`, so the VPC must be ready before creating the security group.
- The instance references `aws_subnet.app.id`, so the subnet must be ready before creating the instance.
- The instance references `aws_security_group.web.id`, so the security group must be ready before creating the instance.

Terraform can infer these relationships without the author adding `depends_on`.

A corresponding simplified graph:

```mermaid
flowchart TD
    VPC["aws_vpc.main"] --> SG["aws_security_group.web"]
    VPC --> SUBNET["aws_subnet.app"]
    SG --> EC2["aws_instance.web"]
    SUBNET --> EC2
```

Attribute references both supply the required data and express the dependency relationship. This is the preferred approach whenever a downstream resource genuinely needs a value from an upstream resource.

### 2.1. References Through Variables and Module Outputs

Implicit dependencies can also flow through module outputs. For example, a network module exports a subnet ID and an application module takes that value as an input:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source    = "./modules/application"
  subnet_id = module.network.private_subnet_id
}
```

The expression `module.network.private_subnet_id` creates a dependency from the network module to the application module. Terraform knows that the application module requires an output provided by the network module.

This keeps the module structure's data flow clear. When one module needs the output of another, pass the output directly rather than only enforcing order with `depends_on`.

## 3. Explicit Dependencies with `depends_on`

Some dependency relationships are not expressed through a referenced value. A resource may need another operation to complete first for behavioral or operational reasons, even though it does not read any output attribute from that resource.

In such cases, Terraform provides the `depends_on` meta-argument to declare an explicit dependency.

Basic syntax:

```hcl
resource "some_resource" "later" {
  # Resource attributes

  depends_on = [
    some_resource.prerequisite
  ]
}
```

`depends_on` tells Terraform that the current resource depends on the listed resources. Terraform will sequence operations according to that relationship, even though there is no direct attribute reference between the two resources in the configuration.

Use `depends_on` when:

- There is a behavioral prerequisite relationship with no suitable output value to reference.
- A resource must wait for a configuration or permission-attachment operation on another resource to complete.
- A module can only function properly after another module completes a set of operations not represented by outputs.
- Provider or service documentation requires explicit ordering for a specific scenario.

Do not use `depends_on` just "to be safe" when an attribute reference already expresses the relationship sufficiently. Overly broad dependencies can make plans more conservative, forcing Terraform to wait on unnecessary operations and increasing the number of values unknown at plan time.

## 4. Example: Server Requiring an IAM Policy Attached Before Boot

Suppose an orders service runs on EC2. The server needs an IAM role and an instance profile to assume an AWS identity. Additionally, the server's startup script needs to read some objects from S3 as soon as the instance starts running.

The resources involved include:

- An IAM role for EC2.
- An instance profile containing the role.
- A policy attachment granting S3 read permissions to the role.
- An EC2 instance using the instance profile and running the startup script.

There are clear data references:

- The instance profile references the IAM role.
- The policy attachment references the IAM role.
- The EC2 instance references the instance profile.

However, the EC2 instance does not directly reference the policy attachment resource. Relying only on existing references, Terraform knows the instance profile needs the role, but it does not know the policy attachment must also finish before creating the server.

Example:

```hcl
data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "app" {
  name               = "orders-app-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

resource "aws_iam_instance_profile" "app" {
  name = "orders-app-profile"
  role = aws_iam_role.app.name
}

resource "aws_iam_role_policy_attachment" "app_s3_read" {
  role       = aws_iam_role.app.name
  policy_arn = var.s3_read_policy_arn
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.app.name
  user_data            = file("${path.module}/bootstrap.sh")

  depends_on = [
    aws_iam_role_policy_attachment.app_s3_read
  ]
}
```

In the example, `var.s3_read_policy_arn`, `var.ami_id`, and `var.instance_type` are provided from the environment configuration. The role and policy attachment are separate components, so the EC2 instance has no direct data reference to the attachment. `depends_on` adds the needed ordering relationship: the policy attachment operation must complete before Terraform creates the EC2 instance.

Corresponding graph:

```mermaid
flowchart TD
    ROLE["aws_iam_role.app"]
    PROFILE["aws_iam_instance_profile.app"]
    ATTACH["aws_iam_role_policy_attachment.app_s3_read"]
    EC2["aws_instance.app"]
    ROLE --> PROFILE
    ROLE --> ATTACH
    PROFILE --> EC2
    ATTACH -. "Explicit depends_on" .-> EC2
```

Without `depends_on`, Terraform could create the instance profile and policy attachment in parallel after the role is ready. The instance could then be created as soon as the profile is ready, while the policy attachment is still in progress. This could cause the startup script to run before the permissions are attached.

`depends_on` guarantees the order of Terraform operations in the graph. It does not guarantee that every external service has propagated permission changes instantaneously. AWS IAM can have eventual consistency delays; the starting application should still implement appropriate retries when calling dependent services.

## 5. Comparing Implicit and Explicit Dependencies

| Criterion | Implicit dependency | Explicit dependency |
|---|---|---|
| How declared | Attribute or output reference | `depends_on` meta-argument |
| Inferred by Terraform | From data flow in the configuration | From the specified list of resources/modules |
| Passes values | Yes, the reference expression provides a value | No, only declares ordering |
| Readability | Usually clearly shows what data a resource needs | Requires reading descriptions/comments to understand the reason |
| When to use | When there is a real data relationship | When there is a behavioral relationship that cannot be expressed via reference |
| Risk of overuse | Usually low if referencing the right attributes | Can create broad constraints, reduce parallelism, and make plans less precise |

A useful rule of thumb: if resource B needs a value produced by resource A, reference that value. If B only needs A to finish an action without needing output data, consider `depends_on` and document the reason clearly.

## 6. Impact on Creation, Update, and Destruction Order

Terraform uses the graph to coordinate operations:

- **Create:** processes prerequisites before dependent resources.
- **Update:** considers dependency relationships to determine the order matching the plan.
- **Replace:** if a resource must be replaced, Terraform may need to coordinate creating the new one and deleting the old one with related resources.
- **Destroy:** typically processes dependent resources first, then destroys the resources they rely on.

Nodes with no dependency relationship can be processed in parallel, up to Terraform's configured parallelism limit. Thus, the graph determines not only ordering but also deployment duration.

Do not rely on line order in HCL files. The fact that one resource block appears before another in a file does not mean Terraform will always process it first. Order is determined by the relationships in the graph.

## 7. Circular Dependencies and How to Resolve Them

A dependency graph must have a valid ordering. If A depends on B and B also depends on A, Terraform encounters a dependency cycle and cannot determine which node must run first.

Conceptual example:

```mermaid
flowchart LR
    A["Resource A"] --> B["Resource B"]
    B --> A
```

A cycle can occur when:

- Two resources reference each other's output attributes.
- Two modules consume each other's outputs.
- `depends_on` is added in both directions.
- Resource design couples two initialization steps that should be separated.

Resolution should start from the design:

1. Identify the exact nodes and edges forming the cycle.
2. Check whether one reference can be replaced by an independent input value or an appropriate data source.
3. Split resources or modules into stages with clear responsibilities.
4. Keep only truly necessary dependency relationships.
5. Re-run `plan` to confirm the cycle is gone and the planned changes remain correct.

You cannot resolve a cycle by adding another `depends_on` in the opposite direction. That only adds an edge and leaves the problem unchanged or worse.

## 8. Designing Understandable and Maintainable Dependencies

A good graph reflects the real relationships in the system. When designing modules and resources, teams should:

- Use attribute references instead of hardcoding IDs or names of resources created by another resource.
- Use module outputs to pass required data between modules.
- Only declare `depends_on` when a behavioral relationship exists that cannot be expressed through a data reference.
- Add brief comments explaining the reason for an explicit dependency, especially when related to initialization order or permissions.
- Avoid depending on an entire module if only a specific resource needs to be waited on; overly broad dependencies reduce parallel execution.
- Avoid using `depends_on` as a substitute for designing clean input/output interfaces.
- Review the plan when modifying resources, modules, or providers, because small changes can alter the graph.

For example, if an application module needs a subnet ID, pass `module.network.private_subnet_id`. Do not make the application module depend on the entire network module just to enforce order if the output already establishes the needed data relationship.

## 9. Reading and Inspecting the Dependency Graph

Terraform provides the `terraform graph` command to output a graph representation in DOT format. You can use this command to inspect relationships and find unexpected dependency edges:

```bash
terraform init
terraform validate
terraform graph
```

The DOT output can be passed to a Graphviz-compatible tool for visualization. Real graphs may contain many internal nodes for reading data, providers, variables, and replacement operations; not every node corresponds directly to a resource block.

During review, focus on these questions:

- Which resources must be created first?
- Which relationships are inferred from data references?
- Are there any explicit dependencies without a clear explanation?
- Do any two resources depend on each other to form a cycle?
- Are there unnecessary edges forcing independent resources to wait on each other?
- During destruction or replacement, could the ordering affect running services or data?

In CI/CD pipelines, plan outputs and graphs can be archived as review evidence for high-complexity changes. It is not necessary to visualize the entire graph for every minor change; the goal is to help reviewers understand relationships that affect ordering and deployment impact.

## Conclusion

Terraform infers implicit dependencies when one resource references an attribute or output of another resource. This approach both passes data and expresses ordering, making it the preferred choice whenever there is a real data flow. When a behavioral dependency exists without a data reference to represent it, `depends_on` allows explicit ordering declarations. Using both mechanisms appropriately ensures the graph accurately reflects requirements, leverages parallel execution, and prevents errors caused by creating resources before their prerequisites. Teams should review dependency edges, detect cycles, and inspect plans before applying changes.
