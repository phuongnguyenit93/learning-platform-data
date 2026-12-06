# Using terraform graph to Inspect Resource Relationships

Terraform builds a dependency graph to determine the required order when reading data, creating, updating, or deleting resources. This graph is formed from references in HCL expressions, explicitly declared dependency relationships, and internal steps Terraform must perform. When a configuration contains many resources, data sources, and modules, reading individual blocks alone may not suffice to see the full set of relationships.

The `terraform graph` command outputs a representation of the graph in DOT format. Combined with Graphviz, operators can convert DOT into an image to inspect relationships, spot unexpected dependencies, understand operation ordering, and aid in investigating dependency cycles. This lesson focuses on generating, reading, and using the graph in the Terraform review workflow.

## 1. Learning Objectives

After this lesson, learners can:

- Explain the dependency graph and its role during Terraform execution.
- Generate a DOT representation using `terraform graph` from a configuration or a saved plan.
- Use Graphviz to convert DOT into SVG or other image formats.
- Identify resources, data sources, modules, providers, and internal nodes in the graph.
- Read edge directions to understand dependency relationships between nodes.
- Distinguish implicit dependencies from references vs. explicit dependencies via `depends_on`.
- Use the graph to find cycles, redundant dependencies, and hard-to-understand relationships.
- Understand the graph's limitations and combine it with `terraform plan` when reviewing changes.

## 2. The Dependency Graph in Terraform

### 2.1. What Does the Graph Represent?

The dependency graph is a directed structure composed of nodes and edges. A node can represent a resource, data source, module, provider, or an internal step during Terraform's configuration processing. An edge indicates that one node requires another node to complete or supply data before it can be processed.

For example, a subnet needs a VPC ID to be created. When the configuration writes `vpc_id = aws_vpc.application.id`, Terraform infers that the subnet depends on the VPC. That relationship is placed into the graph so Terraform knows to process the VPC before the subnet during creation.

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.40.1.0/24"
}
```

The graph helps Terraform sequence operations by dependencies and run nodes that do not depend on each other in parallel, within concurrency limits and execution rules.

### 2.2. The Graph Contains More Than Just Cloud Resources

When viewing a graph, you may see many nodes that do not correspond directly to an object in the cloud. Terraform may include nodes in the graph such as:

- Resource instances or expansion steps for resources with `count`/`for_each`.
- Data sources queried by providers.
- Provider configurations required to call APIs.
- Module expansions or nodes representing module boundaries.
- Root nodes and internal nodes used for processing, validation, or orchestration.

Therefore, a `terraform graph` diagram can be more complex than an infrastructure architecture diagram. It describes how Terraform processes the configuration and the dependency relationships Terraform recognizes, rather than just drawing servers, networks, or services from an architect's perspective.

### 2.3. Implicit and Explicit Dependencies

Terraform normally infers implicit dependencies from reference expressions. For example, `aws_subnet.application` references `aws_vpc.application.id`, so Terraform automatically creates a dependency relationship.

When there is a real dependency not expressed through expressions, you can declare `depends_on`. For instance, the VPC and subnet above already express an implicit dependency: the `vpc_id` attribute references the VPC's ID. If an operation genuinely depends on another resource without any attribute expressing that relationship, `depends_on` can represent the hidden dependency. Do not add dependencies just to “be safe”; redundant dependencies make the graph harder to read and can cause Terraform to defer certain operations.

## 3. Preparing Before Generating a Graph

To ensure the graph reflects the configuration you want to inspect:

1. Change into the right root module directory.
2. Check the Terraform version and confirm the active workspace/backend or environment.
3. Run `terraform init` if the configuration has not been initialized.
4. Validate the configuration and required providers/modules.
5. If you want to inspect a specific change, create a plan and save it to a file.

For example:

```bash
terraform version
terraform init
terraform validate
terraform plan -out=tfplan
```

`terraform graph` needs to run in the appropriate Terraform configuration context. When the configuration has a remote backend or providers requiring authentication, verify the current identity and access permissions for the right environment. Generating a graph does not replace reviewing the account, region, or plan contents.

## 4. Generating DOT with `terraform graph`

### 4.1. Exporting the Default Graph

The basic command is:

```bash
terraform graph
```

This command writes content in the DOT language to standard output. To save it to a file, redirect the output:

```bash
terraform graph > dependency-graph.dot
```

A `.dot` file is text describing nodes, edges, labels, and layout hints. You can open it in an editor to inspect or pass it to Graphviz to render as an image.

### 4.2. Choosing the Graph Type

The `terraform graph` command supports different graph types via `-type`. The default type is `plan`. Common types include:

| Type | Inspection Purpose |
|---|---|
| `plan` | Graph used for normal change planning; this is the default type |
| `plan-destroy` | Graph for a resource destruction plan |
| `apply` | Execution graph for apply |
| `validate` | Graph used for configuration validation |
| `refresh` | Graph used for refresh |
| `input` | Graph related to input processing |

Examples of exporting graphs for plan and destroy:

```bash
terraform graph -type=plan > plan-graph.dot
terraform graph -type=plan-destroy > destroy-graph.dot
```

Graph types can differ in nodes and edges because they describe different processing stages. Run `terraform graph -help` on your installed CLI version to see supported options and exact syntax.

### 4.3. Generating a Graph from a Saved Plan

When you need to inspect an exact reviewed plan, save the plan first:

```bash
terraform plan -out=tfplan
terraform graph -type=plan -plan=tfplan > reviewed-plan.dot
```

The `-plan` option lets you generate the graph from a saved plan instead of relying solely on the current configuration and state when running the command. Protect plan files because they may contain sensitive data; generated DOT files can also expose resource names, module structure, and architectural details.

### 4.4. Highlighting Cycles

When you need to investigate a dependency cycle, use the `-draw-cycles` option to ask Terraform to mark edges belonging to cycles in the DOT output:

```bash
terraform graph -draw-cycles > graph-with-cycles.dot
```

This option highlights circular relationships in the visual diagram. It does not fix the configuration, does not remove the cycle, and does not make the plan valid. When Terraform detects a dependency cycle, return to the HCL to identify and break the dependency loop.

## 5. Rendering DOT with Graphviz

### 5.1. Installing and Checking Graphviz

`terraform graph` only outputs DOT; to produce an image you need a tool that understands this format. Graphviz provides the `dot` command-line program to render graphs.

Check whether the program is available:

```bash
dot -V
```

If the system cannot find `dot`, install Graphviz using your operating system's or development environment's package manager. After installing, open a new terminal if needed so `PATH` picks up the program.

### 5.2. Exporting SVG

SVG is well suited for zooming in, searching for nodes, and embedding in technical documentation:

```bash
terraform graph -type=plan > dependency-graph.dot
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
```

### 5.3. Exporting PNG or PDF

You can choose other formats using Graphviz's `-T` flag:

```bash
dot -Tpng dependency-graph.dot -o dependency-graph.png
dot -Tpdf dependency-graph.dot -o dependency-graph.pdf
```

PNG works well for documents or tools that only support raster images. PDF is convenient for multi-page documents or sharing printable copies. For large graphs, SVG is usually easier to zoom into and inspect in detail.

### 5.4. Overall Workflow

```mermaid
flowchart TD
  A[Select root module] --> B[Init and validate]
  B --> C[Create plan if inspecting changes]
  C --> D[terraform graph outputs DOT]
  D --> E[Graphviz dot renders SVG]
  E --> F[Read nodes and edges]
  F --> G[Compare against HCL and plan]
  G --> H[Adjust dependencies if needed]
```

## 6. How to Read DOT and Graph Images

### 6.1. Nodes and Labels

In a DOT file, each node has an identifier and may have a display label. Node names may include a `[root]` prefix, module path, or internal markers. Illustrative example:

```dot
digraph {
  "aws_subnet.application" -> "aws_vpc.application"
  "aws_vpc.application" -> "provider.aws"
}
```

This is simplified DOT to explain how to read it. Actual graphs generated by Terraform may contain full node names, display attributes, subgraphs, and additional internal nodes.

Common node types can be recognized by their addresses:

| Node Form | How to Recognize | Meaning |
|---|---|---|
| Resource | `aws_vpc.application` | Resource in the current module |
| Data source | `data.aws_vpc.shared` | Data queried by a provider |
| Child module | Has prefix `module.<name>` | Configuration component in a child module |
| Provider | `provider["registry.../aws"]` or similar label | Provider configuration being used |
| Internal node | May contain `(expand)`, `(close)`, `root`, or metadata | Terraform orchestration step |

Do not assume every node is a resource created in the cloud. Read the node's address and context before interpreting it.

### 6.2. Edge Direction

In Terraform's graph, edges are typically drawn from the dependent node to the node it requires. For example:

```dot
"aws_subnet.application" -> "aws_vpc.application"
```

This means the subnet depends on the VPC. When creating, the VPC must be processed before the subnet. When destroying, the dependency order is reversed so the dependent object is removed before the foundational object.

When reading a large graph, trace edges outward from the resource of interest to identify which nodes it requires. Then trace backward from foundational nodes to see which resources depend on them.

### 6.3. Edges Do Not Always Represent Direct Links Between Two Services

An edge can connect a resource to a provider, module boundary, or internal expansion node. That is a relationship in Terraform's execution model, not necessarily a network connection or direct API call between two services.

For example, a resource depends on a provider configuration so Terraform knows which plugin and credentials to use. That edge does not mean the cloud resource “connects” to the provider as a runtime service.

## 7. Inspecting Implicit Dependencies

Implicit dependencies appear when an expression references an attribute of another node. For example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id
}
```

The graph shows that both the subnet and route table depend on the VPC. These two resource groups do not necessarily depend on each other, so Terraform can process them in parallel when other conditions allow.

When a resource has many referenced attributes, the graph helps make inferred dependencies visible without having to inspect every expression individually. This is a useful way to verify whether HCL properly expresses the required relationships.

## 8. Inspecting Explicit Dependencies via `depends_on`

There are cases where two resources require an ordering relationship without any direct data reference. In those situations, `depends_on` can add an edge to the graph:

```hcl
resource "aws_iam_role" "application" {
  name = "application-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_policy" "application" {
  name = "application-read-artifacts"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject"]
      Resource = "arn:aws:s3:::application-artifacts/*"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.application.arn
}

resource "aws_iam_instance_profile" "application" {
  name = "application-profile"
  role = aws_iam_role.application.name
}

resource "aws_instance" "application" {
  ami                  = var.ami_id
  instance_type        = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.application.name

  # The instance needs to be created after the policy is attached to the role.
  depends_on = [aws_iam_role_policy_attachment.application]
}
```

In this example, the instance references the instance profile, so Terraform automatically infers a dependency on the profile and role. However, the instance does not directly reference the resource attaching the policy to the role. `depends_on` expresses the hidden requirement: the policy must be attached before the instance boots so the workload has the necessary permissions. In real systems, IAM may require propagation time; the dependency graph only controls Terraform's operation order and does not guarantee external services synchronize instantaneously.

When a graph has many explicit edges, check whether they express genuine hidden dependencies or were merely added to work around a mistaken assumption about ordering. Specific data references generally yield a more accurate and maintainable graph.

## 9. Using the Graph to Find Dependency Cycles

### 9.1. What Is a Cycle?

A cycle occurs when a node depends on another node through a chain of relationships that loops back to the original node. Logically, for example: A needs B to finish, B needs C to finish, and C needs A. Terraform cannot find a valid order to process those nodes.

Cycles commonly stem from:

- Two resources referencing each other through attributes.
- `depends_on` blocks creating bidirectional relationships.
- Module A depending on module B while module B depends on module A.
- Module or resource boundaries split improperly.

### 9.2. Displaying Cycle Edges

Export the graph with `-draw-cycles` and render it:

```bash
terraform graph -draw-cycles > cycles.dot
dot -Tsvg cycles.dot -o cycles.svg
```

Observe the highlighted edges to locate the group of nodes participating in the dependency loop. The result narrows down the investigation scope, though you still need to read the HCL expressions and `depends_on` declarations of the involved nodes.

### 9.3. How to Break a Cycle

Once you have identified the dependency loop, review the data boundaries and responsibilities of each resource:

1. Determine which attribute truly needs to be created first.
2. Check whether one resource can receive an independent input instead of referencing the other resource back.
3. Extract shared configuration into a foundational resource or module that can be created first.
4. Replace bidirectional dependencies with meaningful unidirectional relationships.
5. If necessary, split one resource into sub-resources according to the model supported by the provider.
6. Re-run `terraform validate` and `terraform plan` to confirm the cycle has been eliminated.

Do not mechanically delete `depends_on` just to make the graph cycle-free. Retain genuinely necessary relationships so Terraform does not execute out of order.

## 10. Inspecting Modules and Configuration Boundaries

When a project uses multiple child modules, the graph can show relationships crossing module boundaries. For example:

```hcl
module "network" {
  source   = "./modules/network"
  vpc_cidr = var.vpc_cidr
}

module "application" {
  source     = "./modules/application"
  subnet_ids = module.network.private_subnet_ids
}

module "monitoring" {
  source       = "./modules/monitoring"
  service_name = module.application.service_name
}
```

Output references create relationships between the application module and network, and between monitoring and application. The graph makes the dependency flow across configuration parts visible, helping evaluate which module is becoming a foundational dependency for many components.

If a module has too many dependencies on other modules, check whether its input/output interface is overly broad or responsibilities have been mixed together. You may need to split out a foundational module, restrict outputs, or pass data through a clearer interface.

Do not use the graph as the sole tool to decide module boundaries. Combine it with module purpose, state ownership, deployment lifecycle, and reuse needs.

## 11. Using the Graph in Plan Reviews and Incident Investigations

### 11.1. Graph and Plan Answer Two Different Questions

`terraform plan` shows the specific changes Terraform intends to make: creating, updating, replacing, or deleting resources. `terraform graph` shows the dependency relationships and processing structure Terraform uses to organize operations.

| Tool | Primary Question |
|---|---|
| `terraform plan` | What does Terraform intend to change? |
| `terraform graph` | How are steps and resources related and dependent on one another? |
| Graphviz | How can a DOT graph be viewed as an image? |

The graph does not replace the plan and does not by itself confirm a change is safe. A valid graph can still accompany a plan that accidentally deletes a database or replaces a critical resource. Always review the plan to evaluate actual actions.

### 11.2. Using the Graph to Explain Execution Order

When a resource can only be created after another resource, the graph helps explain why Terraform chose that order. This is useful when investigating resource creation failures caused by a missing dependency or understanding why a data source is only read during apply.

For example, if a data source depends on an ID available only after a resource is created, Terraform may defer the data source query. Both the graph and the plan help pinpoint which node causes the result to be unknown during the plan stage.

### 11.3. Using the Graph to Review Structural Changes

When moving resources to a new module, changing outputs, or changing `depends_on`, generate graphs before and after the change to compare dependency structure. Pay attention to:

- Which nodes newly appear or disappear?
- Which dependency edges are added or removed?
- Has any module become a dependency of more components?
- Are there explicit edges reducing parallel execution?
- Have any cycles or hard-to-explain relationships appeared?

Before/after graphs only assist structural review. You still need to inspect the HCL diff and plan to determine whether the change affects state or real infrastructure.

## 12. Large Graphs and Presentation

### 12.1. Start from a Specific Question

The graph of a large module can have hundreds or thousands of nodes. Rather than trying to read the whole diagram at once, start with a specific question:

- What does this resource depend on?
- Which data sources supply data to this module?
- Why is a group of resources deferred to apply?
- Which module is the foundational dependency of the workload?
- Which nodes are involved in the cycle?

Pick the appropriate graph type, then zoom into the relevant area in SVG or inspect the DOT file to locate node addresses. If you need to filter a graph for presentation, keep the relevant edges and clearly note that it is a filtered excerpt, not the full Terraform graph.

### 12.2. Storing Artifacts Under Control

You can save DOT and SVG files as artifacts for reviews or architecture documentation. Name them by module, environment, graph type, and timestamp or revision to avoid mixing up versions:

```text
artifacts/
  dependency-graph-plan.dot
  dependency-graph-plan.svg
  dependency-graph-destroy.svg
```

Graphs can expose resource names, modules, account aliases, environment structure, and internal relationships. Before sharing outside the team, inspect contents and restrict access permissions. Do not upload plan or graph files containing sensitive metadata to public locations.

### 12.3. Generating Graphs in CI When Helpful

A pipeline can generate DOT or SVG in a check step so reviewers can inspect dependencies after a major change. However, you do not have to generate images on every run: large graphs can be hard to read and artifacts can add noise without a clear review goal.

For significant module or dependency changes, a pipeline can:

1. Initialize the configuration with locked provider versions.
2. Validate and generate a plan for the selected environment.
3. Generate DOT from the configuration or saved plan.
4. Render SVG and attach it as an access-controlled internal artifact.
5. Require reviewers to cross-check the graph against HCL and the plan.

Do not use a graph image as the sole approval gate. Resource changes must still be evaluated using the plan and the environment's deployment policies.

## 13. Common Mistakes When Using terraform graph

| Mistake | Cause | Fix |
|---|---|---|
| Running graph from the wrong directory | Terraform reads a different root module than the one you want to inspect | Change into the right directory and verify workspace/backend |
| Cannot render DOT | Graphviz is not installed or `dot` is not in PATH | Check `dot -V` and install Graphviz |
| Assuming every node is a cloud resource | The graph includes providers and internal nodes | Identify node types via address and label |
| Reading edge direction backward | Treating edges as creation order rather than dependency relationships | Read edges from the dependent node to the node it requires |
| Using graph instead of plan | Graph does not present actual changes in a plan-review format | Use plan to evaluate create/update/replace/destroy |
| Adding too many `depends_on` | Trying to force order even when expressions already express dependencies | Prefer direct references and only add genuine hidden dependencies |
| Trying to fix a cycle by arbitrarily deleting edges | Not understanding the cause of the circular relationship | Review inputs/outputs and resource/module boundaries |
| Graph is too large to read | Configuration has many resources and internal nodes | Choose the graph type, question, and target region to inspect |
| Sharing graphs without review | DOT/SVG can expose infrastructure structure | Check metadata and restrict access permissions |

## 14. Practice Workflow

You can practice in a sandbox root module:

| Stage | Exercise | What to Observe |
|---|---|---|
| 1. Create implicit dependencies | Create a VPC, subnet, and route table referencing the VPC ID | Graph shows resources depending on the VPC |
| 2. Export DOT | Run `terraform graph -type=plan` and save to a file | Receive a non-empty DOT file |
| 3. Render SVG | Use `dot -Tsvg` to convert DOT into an image | Can zoom in and read node/edge labels |
| 4. Try modules | Connect an application module to an output of a network module | Graph shows cross-module dependency |
| 5. Try explicit dependency | Add a needed `depends_on` in the sandbox | Observe the added edge and evaluate its validity |
| 6. Inspect destroy | Export the `plan-destroy` graph | Recognize how dependency direction affects destruction order |
| 7. Try a cycle | Intentionally create a circular dependency in a separate test copy | Graph with `-draw-cycles` highlights the cycle; plan reports an error |
| 8. Compare before/after | Change a reference or module boundary | Identify changed nodes/edges and compare with plan |

Do not apply a configuration with an intentional cycle. Use a sandbox environment, keep a valid copy of the configuration, and revert the exercise after observing the error.

## 15. Dependency Graph Review Checklist

- [ ] Ran graph from the right root module and environment.
- [ ] Identified the graph type being inspected (`plan`, `plan-destroy`, `apply`, or another suitable type).
- [ ] Used the exact saved plan if inspecting a specific plan.
- [ ] Distinguished resources, data sources, modules, providers, and internal nodes.
- [ ] Read edges as dependent node pointing to the node it requires.
- [ ] Implicit dependencies are expressed via clear references.
- [ ] `depends_on` appears only when there is a genuine hidden dependency.
- [ ] No unresolved dependency cycles exist.
- [ ] Modules have explainable boundaries and dependency directions.
- [ ] Cross-checked the graph against HCL and `terraform plan`.
- [ ] Checked metadata before sharing DOT/SVG files.
- [ ] Saved graph with environment/revision info if used as a review artifact.

## 16. Self-Assessment Questions

1. What does the dependency graph represent in Terraform?
2. Why can a graph contain nodes that do not correspond to cloud resources?
3. What format does `terraform graph` output and which tool is commonly used to render it?
4. What relationship does the edge `aws_subnet.application -> aws_vpc.application` express?
5. When does Terraform infer an implicit dependency from an expression?
6. When should `depends_on` be used and why should it not be overused?
7. What does `-draw-cycles` help with and what does it not solve?
8. How does a graph differ in purpose from `terraform plan`?
9. Why does a valid graph not prove a plan is safe?
10. When a graph is very large, how do you inspect a specific relationship?

Learners are ready to use `terraform graph` on the job when they can generate DOT from the right configuration, render and read node/edge relationships, spot confusing dependencies or cycles, and cross-check findings with HCL and the plan before deciding on changes.
