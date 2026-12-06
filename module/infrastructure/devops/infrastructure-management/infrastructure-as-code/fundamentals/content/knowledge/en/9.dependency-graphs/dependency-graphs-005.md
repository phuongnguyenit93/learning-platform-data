# Identifying and Resolving Dependency Cycles

An IaC system typically consists of many resources that must be created in the right order. A network must exist before subnets; subnets must be ready before servers; roles and instance profiles must be prepared before servers use them. IaC tools represent these relationships as a **dependency graph** to determine which operations can execute first and which must wait.

A valid dependency graph must contain no cycles. If resource A requires B before creation, and B simultaneously requires A before creation, the tool cannot find an execution order that satisfies both requirements. This situation is called a **dependency cycle**. Identifying and breaking dependency cycles allows configurations to be planned, deployed, and destroyed consistently.

## 1. The Dependency Graph and Execution Order

A dependency graph describes objects and the relationships required between them. Each resource can be viewed as a node, and each dependency relationship as a directed edge.

In this article, arrows go from the **prerequisite** to the **dependent resource**. For example, VPC → subnet means the VPC must be ready before creating the subnet.

~~~mermaid
flowchart TD
    A["VPC"] --> B["Subnet"]
    B --> C["Application server"]
    D["Security group"] --> C
    E["IAM role"] --> F["Instance profile"]
    F --> C
    C --> G["DNS record"]
~~~

A graph without cycles is called a Directed Acyclic Graph (DAG). A DAG allows the tool to find an appropriate operation order using topological sorting. Nodes that do not depend on each other can execute in parallel, while dependent nodes must wait for their prerequisites to complete.

When creating resources, the tool typically processes from prerequisites to dependent resources. When destroying, the order is typically reversed: dependent resources are removed first, followed by the resources they rely on. For example, a server must be removed before deleting the subnet containing it.

## 2. Implicit and Explicit Dependencies

### Implicit Dependencies via References

In Terraform, when an attribute references another resource, Terraform can infer a dependency relationship from that expression.

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.70.1.0/24"
}

resource "aws_instance" "application" {
  ami           = var.application_ami
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.application.id
}
~~~

From these references, Terraform infers the order VPC before subnet and subnet before server. The author does not need to manually specify each creation step with a list of commands. References also pass actual ID values returned by the provider, enabling the configuration to adapt across environments.

### Explicit Dependencies

Sometimes a resource must wait for another resource for operational reasons even without directly using an output attribute of that resource. Terraform supports the `depends_on` meta-argument to declare this relationship.

~~~hcl
resource "aws_instance" "application" {
  ami           = var.application_ami
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.application.id

  depends_on = [
    aws_iam_role_policy_attachment.application_permissions
  ]
}
~~~

This example illustrates a required dependency beyond ordinary attribute references: the server should only be created after the policy attachment has been established. In a concrete design, verify that resources and relationships align with actual service behavior.

Only use `depends_on` when a relationship cannot be clearly expressed via data references. Declaring overly broad dependencies can reduce parallelism, obscure the true design, and increase the risk of creating cycles. Direct references usually express far more accurately what value one resource needs from another.

## 3. What Is a Dependency Cycle?

A dependency cycle occurs when following directed edges from a node can lead back to that very same node. Example:

~~~mermaid
flowchart LR
    A["Resource A"] --> B["Resource B"]
    B --> C["Resource C"]
    C --> A
~~~

In this example, A needs B, B needs C, and C needs A. No node can be processed first while satisfying all relationships. The graph is no longer a DAG, so the tool cannot generate a valid execution order.

A cycle can involve two nodes or many nodes. It can also span across modules rather than just resource blocks. Dependency cycles are not always obvious when reading individual files in isolation, because edges may stem from variables, outputs, data sources, or `depends_on` spread across multiple places.

A dependency cycle typically halts Terraform during planning with an error such as:

~~~text
Error: Cycle: aws_security_group.application, aws_security_group.database
~~~

The list in the message helps identify the nodes participating in the cycle. For long cycles, the message may list many resources, modules, or data sources. Treat it as a starting point for tracing relationships, not always proof that every listed node needs changes.

## 4. Example Creating a Dependency Cycle Between Two Security Groups

Suppose two services need separate security groups and have allowed traffic flows per application policy: the application group accepts a flow from the database group, and the database group accepts connections from the application group.

A declaration pattern that easily creates a cycle is placing ingress rules inside both security groups while referencing the other group's ID:

~~~hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = aws_vpc.main.id

  ingress {
    description     = "Application traffic from database group"
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [aws_security_group.database.id]
  }
}

resource "aws_security_group" "database" {
  name   = "database"
  vpc_id = aws_vpc.main.id

  ingress {
    description     = "Database traffic from application group"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.application.id]
  }
}
~~~

The application group needs the database group's ID to define its rule; the database group in turn needs the application group's ID. The two resources depend on each other, so Terraform cannot create either group first.

### Separating Resources and Rules into Independent Objects

One solution is to create both security groups independently first, then declare ingress rules using separate resources. The rules reference both the target group and the source group, while the security groups themselves no longer reference each other.

~~~hcl
resource "aws_security_group" "application" {
  name        = "application"
  description = "Application security group"
  vpc_id      = aws_vpc.main.id
}

resource "aws_security_group" "database" {
  name        = "database"
  description = "Database security group"
  vpc_id      = aws_vpc.main.id
}

resource "aws_vpc_security_group_ingress_rule" "database_from_application" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.application.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  description                  = "Allow database traffic from application"
}

resource "aws_vpc_security_group_ingress_rule" "application_from_database" {
  security_group_id            = aws_security_group.application.id
  referenced_security_group_id = aws_security_group.database.id
  ip_protocol                  = "tcp"
  from_port                    = 8080
  to_port                      = 8080
  description                  = "Allow application traffic from database"
}
~~~

In this example, each ingress rule resource depends on both security groups. Both groups can be created independently first; then the rules are created once both IDs exist. The dependency model becomes a DAG:

~~~mermaid
flowchart TD
    V["VPC"] --> A["Application security group"]
    V --> D["Database security group"]
    A --> R["Ingress rule"]
    D --> R
~~~

This is a common design pattern: separating foundational objects from the connection relationships between objects. When a provider supports dedicated resources for associations, bindings, or rules, use them to model relationships without forcing two base resources into circular dependencies.

This example uses the AWS provider and separate rule resources; exact resource names, attributes, and behaviors must match the provider version in use. If inline rules are already managed inside the security group, transition ownership carefully to avoid two resources managing the same rule.

## 5. Common Sources of Cycles

Dependency cycles can emerge from several parts of a configuration:

| Source of cycle | Symptom | How to inspect |
|---|---|---|
| Two resources referencing each other's IDs | A uses an attribute of B and B uses an attribute of A | Look for cross-references in attributes |
| Indirect dependency chain | A depends on B, B depends on C, C depends on A | Trace each edge until returning to the starting node |
| Bidirectional `depends_on` | Two resources or modules declare waiting on each other | Review all `depends_on` and remove unnecessary relationships |
| Modules referencing each other's outputs | Module A needs output from B, module B needs output from A | Inspect input/output interfaces and inter-module dependency direction |
| Reverse dependency between data source and resource | Data source queries an object created by a resource, while the resource needs the data source result | Identify which resource must exist first and split stages if needed |
| Provider configuration depending on resources in the same configuration | Provider needs an endpoint or credentials from a resource that the provider itself must create | Separate bootstrap and subsequent resource management steps |
| Reverse dependency in `count` or `for_each` expressions | The collection to expand depends on an output of a resource waiting on that collection | Review expressions determining instance counts and keys |

Not every circular data reference produces the same error type. What matters is the execution relationship Terraform infers from expressions and meta-arguments. Use the `Cycle` error message together with actual references to pinpoint the cycle in the graph.

## 6. How to Identify and Trace a Cycle

When Terraform reports a cycle error, investigate systematically:

1. **Read the entire error message:** record all listed resources, data sources, or modules.
2. **Determine dependency directions:** for each node, find attributes referencing other nodes and any `depends_on` declarations.
3. **Trace the path:** start from a node in the error and follow relationships until returning to that node.
4. **Find separable relationships:** identify which part is a base resource and which part is a relationship between resources.
5. **Check module boundaries:** see if inputs/outputs create bidirectional relationships between modules.
6. **Fix the structure:** remove unnecessary edges or split linking relationships into separate resources.
7. **Re-plan:** run `validate` and `plan` to confirm the cycle is eliminated and intended operations remain accurate.

You can run `terraform graph` in an initialized working directory to export the graph description in DOT format. If Graphviz is installed, you can convert DOT into an image to inspect relationships:

~~~bash
terraform graph > dependency-graph.dot
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
~~~

Visualization helps when configurations have many modules and relationships. However, the `Cycle` message remains the most direct clue when a graph cannot be processed; the `graph` command may fail to produce useful output if graph construction halts on a cycle. In that case, starting from the nodes listed in the error and tracing through the source code is essential.

## 7. Strategies for Resolving Dependency Cycles

### Separate Base Resources from Association Relationships

If two resources only depend on each other because each contains configuration referencing the other, check whether that relationship can be modeled as an independent resource. The security group and ingress rule example above shows how both groups can be created separately while the rules linking them are created afterward.

This pattern also applies to:

- IAM resources and policy attachments.
- Networks and route table associations.
- Compute resources and identity bindings.
- Services and link configurations, if the provider offers a separate resource for that link.

Split only when the provider and platform model support that representation. Avoid creating two management sources for the same association or rule.

### Remove Unnecessary `depends_on`

If a resource already references an attribute of another resource, Terraform usually infers the dependency automatically. `depends_on` adds extra edges; if used broadly or declared bidirectionally, it can introduce unnecessary cycles.

Remove explicit relationships that do not reflect real conditions. Do not delete a `depends_on` just to make a plan pass if the system truly requires that ordering; instead, remodel resource boundaries to preserve correct behavior.

### Design Unidirectional Dependencies Between Modules

Modules should have clean interfaces: take inputs from the foundational layer or parent module, create the resources they own, and publish outputs for the next dependent layer.

For example, the network module exports VPC IDs and subnet IDs; the application module receives these IDs to create servers. The network module should not need outputs from the application module just to complete network configuration if doing so creates a backward dependency.

If two modules need to exchange too many values in both directions, consider merging them into a single module with clearer responsibility or extracting the shared portion into a third module. The goal is to establish an understandable dependency direction.

### Separate Bootstrap and Operational Phases

Some resources must exist before a provider or tool can operate, such as authentication identities, state backends, control clusters, or management endpoints. If a provider needs information from a resource it must itself create, the configuration can form a cycle.

This can be solved using two phases with clear boundaries:

1. **Bootstrap:** create or prepare the foundational components needed for the tool to connect and manage resources.
2. **Workload:** use the handed-off outputs from bootstrap to configure the provider and manage remaining resources.

The two phases can use two separate root modules or deployment workflows. Define where state is stored, how outputs are passed, and who owns each layer. Do not rely on temporary files or manually copying IDs without a clear update procedure.

### Use Data Sources for Resources Owned by Other Systems

If a resource already exists and belongs to another team's responsibility, the current module can query it with a data source or receive its ID via input. This avoids re-declaring the lifecycle of that resource in the current state.

Data sources are not a workaround for cycles if the queried resource itself depends on the resource waiting for the query result. Identify which resource is the source of truth and ensure input data is available before planning.

## 8. Approaches That Do Not Fix the Root Cause

Some actions change error symptoms without fixing the dependency structure:

- **Reducing parallelism:** only limits concurrent operations; it cannot produce a valid order for a DAG that still contains a cycle.
- **Adding `depends_on`:** adds edges to the graph; if two sides already depend on each other, new relationships may complicate the cycle further.
- **Renaming resources:** changes addresses or local names without removing the circular reference.
- **Using `-target` as a routine fix:** may help in controlled recovery scenarios, but does not replace a valid graph design for subsequent runs.
- **Deleting state or arbitrarily recreating resources:** can break management mappings or impact the environment without fixing the cycle in source code.

Do not use these as default troubleshooting measures. First understand which edges create the cycle and fix dependency boundaries at the source.

## 9. Verification After Breaking a Cycle

After fixing the configuration, verify both graph structure and infrastructure behavior:

1. Run the formatter and validator to catch syntax or structural errors.
2. Run `plan` with the target environment's actual variables and providers.
3. Confirm the resources mentioned in the cycle error are resolved and no cycles remain.
4. Review creation, update, and destruction ordering.
5. Check that separated rule, attachment, or association resources have the right scope and ownership.
6. Check whether the plan proposes replacing or deleting existing resources.
7. Run appropriate tests in a safe environment before applying to critical environments.

When migrating from inline rules to standalone rule resources, inspect existing state and provider migration guidance. If both an inline block and a separate rule resource manage the same rule, they may overwrite or conflict with each other. Breaking a cycle must go hand-in-hand with a state and resource ownership migration plan.

## 10. Design Principles to Prevent Dependency Cycles

- Express natural dependencies through attribute references.
- Use `depends_on` only for genuinely required relationships that cannot be expressed through references.
- Keep inter-module dependency directions unidirectional and publish outputs intentionally.
- Separate base resources from rules, bindings, or associations if their interactions create circular references.
- Move bootstrap components out of the workload layer when providers require them before execution.
- Clearly define which state and team owns shared resources.
- Avoid duplicating ownership of the same resource across multiple modules or tools.
- Review plans and dependency graphs when adding new resources, modules, or `depends_on`.
- Verify both creation order and destruction order to ensure safe resource lifecycles.

The dependency graph allows the tool to determine operation order and safe levels of parallelism. A cycle indicates that resource or module boundaries are creating ordering requirements that cannot be satisfied simultaneously. By tracing cycle-forming edges, separating linking relationships from base resources, and designing unidirectional dependencies, IaC configurations become easier to plan, deploy, and maintain.
