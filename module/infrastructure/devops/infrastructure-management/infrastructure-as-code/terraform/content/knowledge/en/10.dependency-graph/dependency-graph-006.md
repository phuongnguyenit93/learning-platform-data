# Reading Dependency Cycle Errors and Splitting Configurations to Eliminate Loops

## What Is a Dependency Cycle?

Terraform builds a dependency graph from references in the configuration and explicitly declared relationships. Each resource or module is an element in the graph; edges represent which operations must wait on other operations. Terraform uses this graph to determine the order for reading data, creating, updating, or deleting resources, while executing independent operations in parallel when possible.

A configuration has a **dependency cycle** when an element depends directly or indirectly on itself. For example, resource A needs the result of resource B, while B needs the result of A. In that case, no valid execution order exists: Terraform cannot create A before B, nor can it create B before A. Terraform stops and reports a `Cycle` error rather than guessing an order.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, knowing how to read dependency cycle errors helps you design executable resources, modules, and dependency graphs. You need to identify the exact edge causing the loop, separate objects with different lifecycles, and keep data flowing in one direction. Splitting configurations into multiple `.tf` files in the same directory does not change the graph; what matters are the relationships between resources and modules.

## How Does Terraform Infer and Add Dependency Edges?

Terraform normally infers dependencies from attribute references. If a resource uses the ID of another resource, Terraform knows the referenced resource must exist first:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.110.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.110.1.0/24"
}
```

`aws_subnet.app` references `aws_vpc.main.id`, so Terraform creates a dependency relationship ensuring the VPC is ready before creating the subnet. This is an implicit dependency, expressed directly in the HCL expression.

When there is no value reference yet an actual dependency exists, you can declare `depends_on`:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  depends_on = [aws_iam_role_policy_attachment.application]
}
```

`depends_on` adds an explicit dependency edge. Terraform must complete the listed objects before processing the current resource. This edge may be necessary when a resource must wait for another operation without directly referencing an attribute of that operation.

Every added edge affects execution order. If `depends_on` is declared too broadly or unnecessarily, the configuration can lose parallelism, make plans more complex, and even create a cycle. In particular, module-level `depends_on` can create waiting relationships across many resources inside a module; only use it when the dependency genuinely applies to the entire module.

## Identifying a Cycle Error

When the graph contains a loop, Terraform typically displays a message similar to:

```text
Error: Cycle

Cycle: aws_security_group.application, aws_security_group.database
```

The list in the message indicates the addresses involved in the cycle that Terraform detected. In large configurations, the error may list additional resources, data sources, or modules. Do not fix only the first element mentioned; trace the entire relationship until you find a path leading back to the starting point.

A useful diagnostic workflow:

1. Read the full `Cycle` error message and note all listed Terraform addresses.
2. Locate each corresponding `resource`, `data`, or `module` block in the configuration.
3. Trace attribute references in `value`, resource arguments, `for_each`, `count`, and module inputs.
4. Check `depends_on` on resources and modules; identify which edges were explicitly added.
5. Sketch the dependency path until you see an element returning to an element that already appeared.
6. Split or reverse that relationship, then re-run `terraform plan` to confirm the cycle has been eliminated.

`terraform validate` is useful for catching syntax errors and internal configuration consistency issues, but it does not replace the planning step. Cycle errors typically appear when Terraform builds the graph for planning or the corresponding operation. Therefore, a configuration that passes validate still needs to be checked with `terraform plan`.

## Viewing the Graph to Trace Relationships

The `terraform graph` command outputs the dependency graph in DOT format. You can use the `-draw-cycles` option to highlight edges participating in cycles in the graph output:

```bash
terraform graph -draw-cycles > dependency-graph.dot
```

If Graphviz is installed, convert DOT to an SVG image for inspection:

```bash
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
```

You can combine both commands in a shell pipeline:

```bash
terraform graph -draw-cycles | dot -Tsvg -o dependency-graph.svg
```

The graph of a large project can contain many internal nodes such as provider configurations, module expansions, and resource instances. Focus on the nodes in the cycle and trace edges related to their configuration. Node names may be represented by Terraform in more detail than short HCL addresses, especially when modules or `count`/`for_each` are present.

If `terraform plan` stops immediately because of a cycle, `terraform graph` can still help observe the dependency structure from the configuration. Depending on the graph type and evaluation stage, output may vary; use it as a diagnostic aid alongside error messages rather than treating the visual as the sole evidence.

## Example Causing a Loop: Two Security Groups Referencing Each Other

A common scenario is two security groups that need to allow traffic from each other. If ingress rules are embedded directly inside each security group and reference the other security group's ID, the two resources can depend on each other:

```hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = aws_vpc.main.id

  ingress {
    description     = "Allow application to receive connections from database"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.database.id]
  }
}

resource "aws_security_group" "database" {
  name   = "database"
  vpc_id = aws_vpc.main.id

  ingress {
    description     = "Allow database to receive connections from application"
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [aws_security_group.application.id]
  }
}
```

The `application` resource needs the ID of `database` to construct its ingress configuration; the `database` resource needs the ID of `application`. Terraform cannot create either security group first because its configuration requires the other group's ID. The result is a dependency cycle between the two resources.

## How to Split the Configuration: Create Security Groups First, Rules Later

To eliminate the loop, separate security group creation from ingress rule creation. Both groups are created independently in the same VPC; standalone rule resources then reference both IDs. The example uses the AWS provider's standalone `aws_vpc_security_group_ingress_rule` resources:

```hcl
resource "aws_security_group" "application" {
  name        = "application"
  description = "Security group for application"
  vpc_id      = aws_vpc.main.id
}

resource "aws_security_group" "database" {
  name        = "database"
  description = "Security group for database"
  vpc_id      = aws_vpc.main.id
}

resource "aws_vpc_security_group_ingress_rule" "application_from_database" {
  security_group_id            = aws_security_group.application.id
  referenced_security_group_id = aws_security_group.database.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "Allow database to connect to application"
}

resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
  description                  = "Allow application to connect to database"
}
```

The graph now has a clear direction:

```mermaid
flowchart TD
  VPC[aws_vpc.main] --> APP[aws_security_group.application]
  VPC --> DB[aws_security_group.database]
  APP --> RULE1[rule application_from_database]
  DB --> RULE1
  APP --> RULE2[rule database_from_application]
  DB --> RULE2
```

Both security groups depend only on the VPC. Each rule depends on both the target group and the referenced group, while the security groups themselves do not need to wait for rules to be created. Therefore, Terraform can create both groups first, and then create the rules without any reverse path forming a cycle.

When migrating from inline rules to standalone rule resources, choose a consistent management model for each security group. Do not simultaneously declare the same rule in inline `ingress`/`egress` and a standalone rule resource because the two mechanisms can conflict over rule ownership. For the AWS provider, consult the documentation for the version in use to pick the appropriate rule resource; the example above uses `aws_vpc_security_group_ingress_rule`.

## Other Ways to Eliminate Cycles

Not every dependency cycle comes from security groups. Several other approaches can be applied depending on the cause:

### Separate Object Creation from Association

If two resources must reference each other solely because of an association configuration, create the two foundational objects independently first and then create the association resource afterward. This pattern fits security groups and rules, networks and associations, or primary resources and attachments.

### Pass Data in One Direction Through Module Interfaces

A module should receive inputs from the calling module and expose outputs for the calling module to use. Avoid having two modules call each other or having module A need an output from B while B also needs an output from A. Instead, define a foundational layer that is created first; modules in later layers receive IDs or attributes of the foundational layer via input variables.

Example of a directed dependency flow:

```text
root module
   |
   v
network module
   | output: vpc_id
   v
application module
   | output: service_endpoint
   v
root module outputs
```

The `network` module does not need to receive an endpoint from `application`; the `application` module receives `vpc_id` to deploy. Unidirectional data flow keeps the graph understandable and limits circular dependencies.

### Remove Unnecessary depends_on Declarations

If a resource already references an attribute of another resource, Terraform has already inferred the dependency. Do not add a duplicate `depends_on` for the same relationship without a specific reason. In particular, module-level `depends_on` can force an entire module to wait on another module, introducing unnecessary edges.

Prefer representing dependencies with actual data references. Keep `depends_on` only when waiting on an operation that cannot be expressed via attributes, such as a policy attachment needing to complete before another operation is considered ready.

### Split Workflows into Independent Stages

Some infrastructure has genuine bootstrap dependencies: needing to create an identity or storage repository first to configure a backend, or needing to deploy a platform layer before installing workloads. If it cannot be modeled as an acyclic graph within a single root module, it can be split into independent root configurations or pipeline stages.

For example, the first stage creates networking and foundational identities; the second stage takes the published VPC ID or role ARN as input to deploy the application. When using separate states, clearly define resource ownership, how outputs are passed between states, backends, locking, change workflows, and destruction order. Never let two states manage the same resource.

Splitting root configurations or states is a decision about lifecycle and operational boundaries, not a default fix for every cycle. First check whether foundational resources and association resources can be separated within the same configuration.

## Approaches That Do Not Resolve Dependency Cycles

**Merely moving a resource to another `.tf` file in the same directory.** Terraform merges configuration files in a directory into one module. Moving a block from `main.tf` to `rules.tf` does not change references or edges in the graph, so the loop remains.

**Adding another `depends_on` to force order.** `depends_on` adds a dependency edge; it does not remove a reverse edge. If the graph already has a cycle, adding edges usually makes relationships more complex or creates additional cycles.

**Using `-target` to bypass the error.** `-target` restricts part of a plan in special operational scenarios, but it does not fix the configuration's dependency design. Do not use it as a long-term solution for a cycle; fix the HCL structure and verify with a full plan.

**Using `ignore_changes` to mask attributes.** Lifecycle `ignore_changes` only adjusts how Terraform plans certain attribute changes. It does not remove the reference relationships that create a dependency cycle in the graph.

**Merely creating intermediate local values or outputs.** Locals and outputs help organize expressions or expose values, but if expressions still reference two resources bidirectionally, the dependency edges remain. To eliminate a cycle, you must change the data flow or separate resources with circular relationships.

## Verifying After Refactoring

After fixing, verify both validity and impact on state and infrastructure:

1. Run `terraform fmt` to standardize HCL formatting.
2. Run `terraform validate` to check configuration structure and types.
3. Run a full `terraform plan`, without relying on `-target`, and confirm the cycle error is gone.
4. Read the create, update, replace, and destroy actions; verify whether splitting inline rules causes Terraform to want to replace security groups or delete rules unexpectedly.
5. If migrating resource ownership from inline to standalone, carefully review the plan and provider migration guide; avoid having the same rule managed by two configurations.
6. Review the graph with `terraform graph -draw-cycles` if you need to confirm remaining edges.
7. Only apply after the plan has been reviewed and approved according to the environment's process.

In CI/CD, you can automate running `fmt -check`, `validate`, and `plan` in the verification step. A good pipeline should save plans for review, restrict apply permissions, and store state/plan data in protected storage. When changing module or state structure, verify both migration impact and deployment order across stages.

## Quick Diagnostic Checklist

| Question | What to Verify |
|---|---|
| Which addresses appear in the `Cycle` error? | Resources, data sources, or modules participating in the cycle |
| Which edges are inferred from references? | Resource attributes, outputs, data sources, module inputs |
| Are there any unnecessary `depends_on` declarations? | Duplicate explicit edges or overly broad dependencies |
| Do two objects need each other's ID to initialize? | Separate foundational objects from association/attachment/rule resources |
| Can the data flow be redirected? | Designate a foundational module that exposes outputs for dependent modules |
| Is splitting root configurations/states truly needed? | Only split when there are independent lifecycle boundaries and operational workflows |
| Is the post-fix plan safe? | Check replacements, destroys, state ownership, and apply permissions |

## Conclusion

A `Cycle` error occurs when resources or modules depend on each other in a closed path, preventing Terraform from finding a valid execution order. Read the addresses in the error message, trace references and `depends_on`, and identify the edge creating the loop. A common fix is separating foundational objects from the rules or associations linking them; other approaches include reorienting module interfaces, removing redundant explicit dependencies, or splitting workflows into independent stages when operational boundaries require it. Moving resources to another `.tf` file, adding `depends_on`, or using `-target` does not eliminate the root cause. After refactoring, run a full plan and review the impact before applying to keep the dependency graph clear and the infrastructure lifecycle controlled.
