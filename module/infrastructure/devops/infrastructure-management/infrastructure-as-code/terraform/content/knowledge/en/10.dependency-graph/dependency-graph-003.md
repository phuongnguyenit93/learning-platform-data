# Using depends_on for Relationships Not Expressed by Data

Terraform builds the dependency graph from references among resources, data sources, and modules. When one resource uses an attribute of another resource, Terraform usually infers the required relationship and sequences operations in the right order. However, there are operational relationships that configuration data does not directly express. In such cases, the `depends_on` meta-argument lets you explicitly declare objects that must complete beforehand.

`depends_on` must be used selectively. Declaring explicit dependencies helps Terraform understand the right order when a hidden dependency exists, but overly broad dependencies can make plans more conservative, leave more values determinable only during apply, and make configurations harder to read. This lesson focuses on identifying hidden dependencies, declaring `depends_on` properly, and inspecting its impact on the graph in Terraform modules.

## 1. How Does Terraform Determine Execution Order?

Terraform does not execute HCL files sequentially from top to bottom. It analyzes declarations, expressions, and references to build a directed acyclic graph (DAG). Each resource, data source, or module is an element in the graph; edges represent dependency relationships.

For example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.1.0/24"
}
```

The subnet's `vpc_id` attribute references `aws_vpc.main.id`. Terraform infers that the VPC must be created before the subnet. This is an **implicit dependency** because the relationship is expressed by using output data from another resource.

When a resource has multiple dependencies, Terraform can execute independent branches in parallel. It only has to wait for objects that the graph indicates are dependencies. When destroying resources, the order is typically reversed so dependent resources are processed before the resources they require.

## 2. Implicit vs. Explicit Dependencies

There are two main ways to describe dependency relationships:

| Type | How Terraform Recognizes It | When to Use |
| --- | --- | --- |
| Implicit dependency | Referencing an attribute or output of another object | When a resource actually needs data from that object |
| Explicit dependency | Declaring the object in `depends_on` | When ordering is required but no data reference expresses the relationship |

For example, if a virtual machine uses a subnet ID in its `subnet_id` attribute, reference `aws_subnet.private.id`. There is no need to add `depends_on` for the subnet just to repeat a relationship Terraform has already inferred.

Conversely, a resource may require an IAM policy to already be attached to a role before calling the API to create the resource. That resource only needs the role's ARN, not the contents or ID of the policy attachment. Without a reference to the policy attachment, Terraform does not automatically know about this ordering requirement. This is an appropriate situation to consider `depends_on`.

## 3. depends_on Syntax

`depends_on` is a meta-argument that accepts a list of static references to resources or modules that the current object must wait for:

```hcl
resource "example_service" "application" {
  name = "catalog-api"

  depends_on = [
    example_iam_role_policy.application,
    example_network_acl_rule.application,
  ]
}
```

Key rules:

- The value is a list of references to Terraform objects, not a list of strings containing addresses.
- References must be statically determined in the configuration; do not construct dependency lists using dynamic expressions or arbitrary conditions.
- Multiple objects can be declared in the same list.
- Dependencies must point to resources or modules within a scope that the current module can reference.
- Declaring a dependency does not pass data or replace attribute references; it only adds an ordering relationship to the graph.

Writing `depends_on = ["aws_iam_role_policy.application"]` is incorrect because the element is a string, not a Terraform reference. The correct syntax is `depends_on = [aws_iam_role_policy.application]`.

## 4. Practical Example: Waiting for an IAM Policy Before Creating a VPC Flow Log

Suppose a VPC needs to send traffic logs to CloudWatch Logs. The Flow Log resource uses the ARNs of an IAM role and a log group. Those references tell Terraform that the role and log group must exist before creating the Flow Log.

However, AWS also requires the policy granting log-writing permissions to already be attached to the role. The Flow Log resource does not directly reference the policy attachment; it only receives the role ARN. Therefore, without an additional declaration, Terraform could start creating the Flow Log right after the role and log group are ready, while the policy attachment operation has not yet completed.

For example:

```hcl
resource "aws_iam_role" "flow_logs" {
  name = "example-vpc-flow-logs"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "vpc-flow-logs.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_cloudwatch_log_group" "vpc_flow_logs" {
  name              = "/network/vpc-flow-logs"
  retention_in_days = 30
}

resource "aws_iam_role_policy" "flow_logs" {
  name = "allow-write-vpc-flow-logs"
  role = aws_iam_role.flow_logs.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogStream",
          "logs:PutLogEvents",
          "logs:DescribeLogStreams",
        ]
        Resource = "${aws_cloudwatch_log_group.vpc_flow_logs.arn}:*"
      },
      {
        Effect   = "Allow"
        Action   = ["logs:DescribeLogGroups"]
        Resource = "*"
      }
    ]
  })
}

resource "aws_flow_log" "vpc" {
  log_destination      = aws_cloudwatch_log_group.vpc_flow_logs.arn
  log_destination_type = "cloud-watch-logs"
  traffic_type         = "ALL"
  iam_role_arn         = aws_iam_role.flow_logs.arn
  vpc_id               = aws_vpc.main.id

  depends_on = [
    aws_iam_role_policy.flow_logs,
  ]
}
```

This example assumes the `aws_vpc.main` resource is already declared in the same module. The references in `aws_flow_log.vpc` create implicit dependencies on the VPC, role, and log group. `depends_on` adds an edge to `aws_iam_role_policy.flow_logs`, ensuring Terraform completes the policy attachment operation before creating the Flow Log.

This is an example of a hidden dependency: the role ARN indicates which role the Flow Log uses, but does not express that the policy attached to the role must also be applied beforehand. `depends_on` expresses that missing part of the relationship.

## 5. How Does depends_on Change the Graph?

Before adding the explicit dependency, the simplified graph of the example can be visualized as follows:

```mermaid
flowchart TD
  VPC[aws_vpc.main] --> FLOW[aws_flow_log.vpc]
  ROLE[aws_iam_role.flow_logs] --> FLOW
  LOG[aws_cloudwatch_log_group.vpc_flow_logs] --> FLOW
  ROLE --> POLICY[aws_iam_role_policy.flow_logs]
  LOG --> POLICY
```

After declaring `depends_on`, an edge is added from the policy attachment to the Flow Log:

```mermaid
flowchart TD
  VPC[aws_vpc.main] --> FLOW[aws_flow_log.vpc]
  ROLE[aws_iam_role.flow_logs] --> FLOW
  LOG[aws_cloudwatch_log_group.vpc_flow_logs] --> FLOW
  ROLE --> POLICY[aws_iam_role_policy.flow_logs]
  LOG --> POLICY
  POLICY --> FLOW
```

Terraform can create the role and log group first, then attach the policy; the Flow Log is only created after the required dependencies finish. Operations without direct dependency relationships can still run in parallel.

`depends_on` is not a command to run the entire module sequentially. It only adds edges to the DAG. Terraform still uses the graph to identify branches that can execute concurrently.

## 6. Module-Level Dependencies

You can declare `depends_on` inside a module block when an entire child module must wait for an object outside that module:

```hcl
resource "aws_iam_role_policy" "application" {
  name = "application-permissions"
  role = aws_iam_role.application.id

  policy = data.aws_iam_policy_document.application.json
}

module "application" {
  source = "./modules/application"

  name = var.application_name

  depends_on = [
    aws_iam_role_policy.application,
  ]
}
```

With this declaration, Terraform treats the application module as depending on the policy. Operations involving resources and data sources inside the child module will have to wait for the dependency to be processed according to the graph.

Module-level dependencies have a broad scope. If only one resource inside the child module needs to wait for the policy, consider designing the module interface so the needed data or reference can be passed to that specific resource. Using `depends_on` at the module level can force many unrelated components to wait as well and make plans less precise.

## 7. depends_on with Data Sources

Data sources are normally read during the plan stage if their inputs are already known. You can use `depends_on` when reading data only makes sense after another resource has been created or updated.

General example:

```hcl
resource "example_configuration" "application" {
  name  = "catalog-api"
  value = "enabled"
}

resource "example_access_policy" "application" {
  service_name = example_configuration.application.name
  policy       = "read"
}

data "example_service_status" "application" {
  service_name = example_configuration.application.name

  depends_on = [
    example_access_policy.application,
  ]
}
```

The `service_name` reference creates an implicit dependency on the configuration resource. The data source also depends on the policy resource, even though it reads no attribute from that policy; `depends_on` ensures that reading the service status waits for the policy to be applied first. The `example_*` resources are illustrative names for a hypothetical provider; in a real module, replace them with data sources and resources provided by the provider in use.

When a data source depends on a resource that is changing, Terraform may defer reading the data source until the apply stage. The data source result may therefore be unknown during plan. Resources using that result may also receive undetermined values, making the plan more conservative or displaying more changes than expected.

This is an important reason not to add `depends_on` to a data source when simply referencing a resource attribute suffices. Use direct data references whenever they fully express the relationship.

## 8. When Should You Use depends_on?

Consider an explicit dependency when all of the following conditions hold:

1. There is a genuine ordering requirement between two objects.
2. The dependent object does not reference data from the object that must complete first.
3. Terraform cannot infer that relationship from existing references.
4. Completing the earlier object's operation is a prerequisite for the next operation to succeed or be safe.

Common scenarios:

- A resource must wait for an IAM policy or policy attachment to be created even though it only references the role's ARN.
- A configuration operation must wait for a foundational resource set up via another resource that has no directly used output.
- A data source must be read after a specific change has completed.
- A child module must wait for a preparatory resource in the root module before performing its internal operations.

Do not use `depends_on` just to make code "look ordered." Block declaration order or file order does not control deployment order; if there is no actual dependency requirement, do not add edges to the graph.

## 9. When Should You Not Use depends_on?

Do not declare explicit dependencies in the following cases:

- The resource already references an attribute of the other resource and Terraform infers the relationship.
- You just want to force all resources to run one by one for easier observation.
- Using a broad dependency on a module when only one specific resource needs to wait.
- Wanting to guarantee an external service is functionally ready when the provider's create operation only confirms the API accepted the request.
- Trying to substitute for proper input/output design or data references.

`depends_on` only controls the order of Terraform operations in the graph. It does not check health endpoints, does not wait for an application to finish starting beyond what the provider confirms, and does not eliminate eventual consistency of the target API. If the system needs to wait for readiness, use health checks, retries, timeouts, or a separate check appropriate for the platform.

## 10. Impact on Plan and Apply

Explicit dependencies give Terraform additional ordering information. This can make plans more accurate when a hidden dependency is declared properly, but it can also make Terraform more conservative.

Effects to keep in mind:

- The dependent resource is only created or updated after the objects in `depends_on` complete their required operations.
- During destroy, Terraform normally processes the dependent resource first and then the object it depends on.
- If a dependency changes, Terraform may have to re-plan objects downstream of the dependency edge.
- With data sources or broad module dependencies, Terraform may defer reads and leave some values in an unknown state during plan.
- Many redundant dependency edges reduce parallelism and make the graph harder to understand.

Therefore, after adding `depends_on`, run plan and see which resources are affected. If the plan becomes much broader, check whether the dependency is declared at too wide a scope.

## 11. Avoiding Dependency Cycles

The Terraform graph must be a DAG, meaning it cannot contain cycles. If A depends on B, B depends on C, and C depends back on A, Terraform cannot determine a valid execution order.

Example illustrating a cycle:

```hcl
resource "example_a" "one" {
  depends_on = [example_b.two]
}

resource "example_b" "two" {
  depends_on = [example_a.one]
}
```

The two resources depend on each other, so Terraform reports a cycle error. You need to review the architecture to eliminate the circular relationship, separate responsibilities, or change the data flow. A cycle cannot be resolved by rearranging block positions in a file.

Cycles can also arise indirectly through modules. When a module depends on a resource in the root module while that resource also references an output of the module, the graph can form a loop. Check both attribute references and `depends_on` edges when diagnosing.

## 12. Inspecting the Dependency Graph with terraform graph

The `terraform graph` command outputs the graph description in DOT format:

```bash
terraform graph
```

You can choose the graph type, for example:

```bash
terraform graph -type=plan
```

If Graphviz is installed, you can convert DOT to an image for visual inspection:

```bash
terraform graph -type=plan | dot -Tsvg -o dependency-graph.svg
```

The graph of a large project may contain many internal nodes and be hard to read. When investigating, focus on the relevant resources, look for new edges created by `depends_on`, and check for any unexpectedly broad or cyclic edges.

In addition to the graph, use `terraform plan` to check the actual actions Terraform intends to take. The graph explains ordering relationships; the plan shows proposed create, update, replace, and destroy operations.

## 13. Comparing depends_on with Other Mechanisms

| Mechanism | Purpose | Relationship to depends_on |
| --- | --- | --- |
| Attribute reference | Passes data and creates an implicit dependency | Preferred when there is data to consume |
| `depends_on` | Declares an ordering dependency not inferable from data | Adds an edge to the graph |
| `count` / `for_each` | Determines the count or set of instances of a resource/module | Not an ordering wait mechanism |
| `lifecycle.create_before_destroy` | Controls the order of creating new and destroying old during replacement | Does not replace dependency relationships between two resources |
| `-target` | Focuses operations on part of the graph in special situations | Should not be used as a routine way to manage order |

Each mechanism solves a different problem. Using the right mechanism keeps configurations clear in intent and makes plans more predictable.

## 14. Workflow for Reviewing an Explicit Dependency

When considering adding `depends_on`, you can follow these steps:

1. Identify which operation needs to wait and what condition must finish beforehand.
2. Check whether the resource already references data from the other object.
3. If there is no reference yet but an operational dependency exists, identify the exact resource or module to wait for.
4. Add static references to `depends_on` at the narrowest appropriate scope.
5. Run `terraform fmt -check` and `terraform validate`.
6. Run `terraform plan` and inspect the resulting actions and unknown values.
7. Use `terraform graph -type=plan` if you need to inspect dependency edges or investigate a cycle.
8. Review the reason for the dependency alongside configuration changes before applying.

You do not need to run apply just to check syntax or view the graph. Apply is an operation that modifies infrastructure and must follow the approval process of the respective environment.

## 15. Common Misconceptions

**"Terraform runs resources in the order they appear in the file."** Incorrect. Terraform builds the graph from references and explicit dependencies.

**"Using depends_on on every resource is safer."** Incorrect. Redundant dependencies widen the graph, reduce parallelism, and make plans more conservative.

**"depends_on passes values from one resource to another."** Incorrect. It only declares order; to pass data, you must reference attributes or outputs.

**"Using address strings in depends_on is valid."** Incorrect. The list must contain Terraform references, not strings.

**"depends_on guarantees the application is ready to receive traffic."** Incorrect. It waits for the dependency's Terraform operation to complete according to provider behavior, not for business readiness checks.

**"Circular dependencies can be fixed by reordering blocks."** Incorrect. You must eliminate the cycle in the graph.

## 16. Self-Check Questions

1. When one resource references an attribute of another resource, what type of dependency does Terraform create?
2. Give an example of a situation with an operational dependency but no direct data reference.
3. Why is `depends_on = ["aws_iam_role_policy.flow_logs"]` syntactically incorrect?
4. In the VPC Flow Log example, which references create implicit dependencies and which edge is added by `depends_on`?
5. Why can a module-level dependency make a plan more conservative than a resource-level dependency?
6. What can happen to a data source when it depends on a resource that is changing?
7. Does `depends_on` guarantee that an external service is functionally ready? Explain.
8. How can you inspect the graph and detect dependency cycles?

Once you can answer these questions, you can recognize relationships Terraform does not yet infer from data, add `depends_on` at a reasonable scope, interpret its impact on plans, and avoid cycles that prevent Terraform from determining execution order.
