# Why Narrowing Execution Scope Can Miss Dependency Relationships

An infrastructure system typically consists of many interconnected resources. Servers need networks and subnets; applications need database endpoints; load balancers need target groups; services may need IAM policies attached before accessing resources. When one component changes, related components sometimes must also be updated in the proper order.

Terraform models these relationships as a **dependency graph** to determine the order for reading, creating, updating, and destroying resources. However, when an operator narrows execution scope—for example, using the `-target` flag—part of the graph may be excluded from the plan. Terraform can process the necessary prerequisites of the selected target, yet it does not necessarily process every resource that depends on that target. As a result, a partial deployment may be valid within a narrow scope while failing to bring the entire system to the desired state.

Understanding dependency direction, how Terraform selects portions of the graph, and the boundaries of each state helps avoid missing related updates.

## What Does a Dependency Graph Represent?

A dependency graph is a model composed of nodes and edges. In Terraform, nodes typically represent resources, data sources, modules, or configuration elements; edges represent that one component needs information or a condition from another component.

If resource B requires resource A before it can be created, the relationship is commonly pictured as:

```text
A (condition or foundational resource)
        |
        v
B (resource using A)
```

Terraform uses this relationship for scheduling. During creation or updates, the referenced component generally must be ready before the component using it. During destruction, the order reverses so the consumer is processed before the component it depends on.

A system can have multiple dependency branches:

```text
                 VPC
                  |
          +-------+-------+
          |               |
        Subnet         Security Group
          |               |
          +-------+-------+
                  |
               Instance
                  |
             Target Group
                  |
             Load Balancer
```

This diagram illustrates a conceptual order. The actual graph built by Terraform may include providers, data sources, modules, outputs, and other dependency edges. Resources that do not depend on one another can be processed in parallel; Terraform does not have to run every operation in a fixed sequential list.

## How Does Terraform Detect Dependency Relationships?

### Implicit Dependencies via References

Most dependencies are inferred by Terraform from expression references. When an attribute uses an output of another resource, Terraform knows the referenced resource is an input to the current resource.

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.1.0/24"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = aws_subnet.app.id
}
```

In this example, `aws_subnet.app` references `aws_vpc.main.id`, and `aws_instance.app` references `aws_subnet.app.id`. Terraform infers the dependency chain VPC → subnet → instance. During creation, the VPC is processed before the subnet, then the instance. During destruction, the instance is processed before the subnet and VPC.

This is an implicit dependency because the author does not need to declare a separate ordering list. References both supply required data and inform Terraform of relationships between components.

### Explicit Dependencies with `depends_on`

Not every operational relationship is expressed through a referenced value. For example, an application needs an IAM policy attached before booting, yet the application configuration does not directly read an attribute of the policy-attachment resource. Terraform cannot infer that relationship from expressions alone.

In this case, `depends_on` can be used:

```hcl
resource "aws_iam_role_policy_attachment" "app_access" {
  role       = aws_iam_role.app.name
  policy_arn = aws_iam_policy.app_access.arn
}

resource "aws_iam_instance_profile" "app" {
  name = "app-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [
    aws_iam_role_policy_attachment.app_access
  ]
}
```

This example only illustrates how to express an ordering relationship. In real deployments, ensure the role and instance profile are also configured and attached to the instance properly; `depends_on` does not itself grant permissions to the application, nor does it guarantee external services have finished propagating the policy.

Only declare explicit dependencies when a genuine relationship exists that Terraform cannot infer from references. Overly broad dependencies reduce parallelism, force plans to wait on many components, and make the graph harder to understand.

### Dependencies Through Modules

Modules can publish outputs for other modules to consume. When the application module receives `network_id` from the network module, the output reference expresses the data relationship between the two modules:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source   = "./modules/application"
  subnet_id = module.network.private_subnet_ids[0]
}
```

Terraform can infer that the application module needs the network module's output. This expresses dependencies much more clearly than relying on resource names or conventions in documentation.

If the calling module does not consume any output yet still has a genuine operational dependency, consider `depends_on` on the module block. Check whether the relationship can be expressed more cleanly via inputs/outputs before adding a broad dependency.

## Distinguishing Upstream Dependencies from Downstream Dependents

Edge direction matters greatly when narrowing scope.

- **Upstream dependency:** the target resource needs another resource. For instance, an instance needs a subnet. The subnet is an upstream dependency of the instance.
- **Downstream dependent:** another resource uses the target resource. For instance, an instance is registered into a target group; the target group is downstream of the instance.

```text
VPC -> Subnet -> Instance -> Target Group -> Load Balancer
       upstream       target        downstream
```

When selecting the instance as the target, Terraform must evaluate upstream dependencies such as the subnet and VPC. However, the target group or load balancer that depends on the instance is not necessarily included in the plan merely because the instance was selected. They lie downstream of the target.

This is a critical point when evaluating narrowly scoped executions: prerequisites required to complete the target may be processed, while components that need to react to changes in the target may be left out of scope.

## How Does Narrowing Scope with `-target` Work?

Terraform provides the `-target=ADDRESS` option on commands such as `terraform plan` and `terraform apply`. This flag tells Terraform to focus on a specific resource, module, or instance address. To process the target, Terraform also evaluates the target's required prerequisites.

Example:

```bash
terraform plan -target=aws_instance.app
```

This plan focuses on `aws_instance.app` along with the dependencies Terraform needs to handle it. If the instance depends on a subnet and VPC, those components can fall within the plan's scope. However, other resources that depend on the instance—such as target group attachments or outputs consumed elsewhere—are not automatically included just because they sit downstream of the instance in the graph.

If you then run:

```bash
terraform apply -target=aws_instance.app
```

Terraform applies the target-limited plan. This command is not equivalent to applying all pending changes in the root module. Parts of the configuration may remain out of sync with the desired state.

### Why Does Terraform Not Automatically Expand to Every Related Component?

A target may have many downstream dependents. If Terraform always expanded outward from a target to every component that uses it, editing one small resource could pull in nearly the entire system. `-target` is intentionally designed to restrict scope, so excluding all downstream dependents is a direct consequence of that scoping choice.

This means operators must understand the impact of targeting. Selecting one resource does not mean selecting the entire chain of changes that resource can influence.

### `-target` Is Not a Directory Name Filter

The target address is an address in the Terraform configuration, for example:

```text
aws_instance.app
module.network
module.application.aws_instance.web[0]
aws_subnet.private["app-a"]
```

When targeting a module, the scope covers resources within that module plus their required prerequisites. When targeting an instance created with `count` or `for_each`, the address must specify the exact element. Always use the actual address Terraform displays in state or plans; do not guess from source directory names.

## Example: Changing a Subnet While Missing Downstream Resources

Suppose a configuration has a VPC, subnet, instance, and target group:

```text
VPC
 |
 v
Subnet
 |
 v
Instance
 |
 v
Target Group
 |
 v
Load Balancer
```

An engineer modifies the subnet configuration and wants to deploy only the subnet first:

```bash
terraform apply -target=aws_subnet.app
```

Terraform can evaluate the VPC because the subnet needs the VPC. Yet the instance depending on the subnet may not be updated in that targeted run; the target group and load balancer may also be excluded. If the subnet change forces the instance to be replaced or moved to a new subnet, downstream resources may continue referencing old state or remain only partially configured.

When a full plan is run afterward, Terraform may propose those missing changes. If an operator looks solely at the targeted apply result and concludes the entire system is deployed, drift can go unnoticed.

A safer workflow is to use `-target` only for a specific reason, review the selected scope and actions, apply what is needed, and then run a normal plan to catch all remaining changes. Never treat a targeted apply as the endpoint of synchronization.

## Dependencies That Can Be Missed Even Without `-target`

Narrowing scope is not the only reason a graph can lack edges. Terraform can only schedule based on relationships declared in configuration or recognized by providers.

### Hidden Dependencies in Scripts and External Commands

A `local-exec` provisioner may call an API to register DNS, create users, or update a system outside Terraform. If another resource needs that operation to finish yet lacks a reference or `depends_on`, Terraform is unaware of the relationship.

For example, a script registering a service in a discovery system might run after a server is created. If a service health-check configuration is deployed in another resource, Terraform does not automatically know it must wait for the registration step.

Prefer managing objects through providers or appropriate declarative tools. When scripts are unavoidable, declare explicit dependencies and ensure scripts are safe to re-run, verify state, and return reliable errors.

### Dependencies from External Service Latency

An API may return success before a change has propagated to all components. For instance, an IAM policy is attached yet permissions do not take effect immediately at every enforcement point. A dependency edge in Terraform only defines operation order; it does not guarantee the external service has reached operational readiness.

Where needed, add readiness checks, bounded retries, or application-level verification steps. Avoid using `depends_on` as a substitute for checking actual state.

### Dependencies Across Separate Root Modules or States

Terraform builds its graph within the scope of the configuration and state currently being processed. If networking is managed in one root module while the application resides in another root module with a separate state, Terraform does not automatically construct a unified graph across both runs.

Independent units must exchange data via published outputs, `terraform_remote_state`, Parameter Store, DNS, APIs, or an equivalent contract. Deployment workflows must establish ordering between pipelines and define how to handle upstream output updates.

Example:

```text
Network pipeline (state: platform/network)
        |
        | publishes network_id and subnet_ids
        v
Controlled exchange channel
        |
        v
Application pipeline (state: workloads/app)
```

A targeted apply in the application state cannot deploy networking residing in a different state. If input outputs are stale or the network pipeline has not finished, the application side may receive outdated values.

## Impact of Targeted Plans and Targeted Applies

### A Plan May Not Show All Configuration Changes

A targeted plan is generated to answer questions about the chosen target scope. It is not a full assessment of every change in the configuration. Reading only a targeted plan can hide changes to downstream resources or parts outside the target's dependency closure.

Therefore, do not use a targeted plan as the sole evidence to approve a routine deployment. When evaluating the full impact of a code change, run a full plan.

### Partial Applies Can Leave Non-Converged State

After a targeted apply, state may reflect part of a change while other resources remain in their prior state. This is not necessarily a Terraform bug; it is the result of requesting only part of the graph to be applied.

Operators must run a full plan afterward to inspect the rest of the configuration. If pending changes appear, triage and review them. Do not automatically run a full apply if the new plan contains unexpected replacements or deletions.

### Outputs May Not Reflect the System-Wide Desired State

Outputs are computed from configuration and state values. After a targeted execution, related outputs may not yet reflect the full pending configuration. External systems reading outputs immediately after a targeted apply may consume values that do not represent a complete deployment.

If outputs serve as an inter-pipeline contract, publish or consume values only after the provider unit's complete deployment workflow has finished and been verified.

## When Should `-target` Be Used?

`-target` is an exception-handling tool, not a routine deployment-splitting mechanism. Cases where it may be considered include:

- Recovering after a previous operation failed and a specific piece must be addressed before re-running the full workflow.
- Handling a special situation where the dependency graph and blast radius are thoroughly understood.
- Supporting a controlled migration or repair where Terraform requires an intermediate step.
- Gathering information or inspecting a subset of configuration during an investigation.

Before using it, identify the reason, exact target address, upstream dependencies, downstream components that may be omitted, and post-operation verification steps. Terraform documentation recommends against using resource targeting as a regular operational workflow because it can mask drift between configuration and actual state.

## Safe Process When Partial Execution Is Unavoidable

If narrowing scope is strictly necessary, follow these steps:

1. **Document the cause:** record why a full plan/apply cannot run and why targeting is required.
2. **Inspect the graph and addresses:** identify the target resource or module, upstream prerequisites, and related downstream components.
3. **Create a targeted plan:** run `terraform plan -target=...`, read every proposed action, and check which dependent resources are included.
4. **Review the impact:** identify which parts of the configuration remain unapplied, especially downstream dependents and externally consumed outputs.
5. **Apply in a controlled manner:** only apply if the plan matches the defined recovery or repair objective.
6. **Run a full plan:** drop `-target` so Terraform re-evaluates the entire root module configuration.
7. **Handle remaining changes:** review and apply missing changes through the approval process.
8. **Verify state:** run a full plan again if needed, check actual resources, and confirm no unexpected changes remain.
9. **Record the exception:** archive the reason for targeting, address, plans, approver, and post-recovery results.

Example command sequence:

```bash
# 1. Preview the plan limited to the identified target
terraform plan -target=aws_instance.app -out=targeted.tfplan

# 2. After review, apply that plan
terraform apply targeted.tfplan

# 3. Drop target to evaluate the full configuration
terraform plan -out=full.tfplan

# 4. Review the full plan before applying remaining changes
terraform show full.tfplan
```

Do not skip reviewing `full.tfplan`. If the full plan proposes replacing or deleting critical resources, understand the reason and assess the risk before applying.

## How to Inspect the Dependency Graph

Terraform provides `terraform graph` to output a DOT representation of the dependency graph. You can save the output and use Graphviz to generate an image for analysis.

```bash
terraform graph -type=plan > dependency-graph.dot
```

If Graphviz is installed, convert DOT to an image:

```bash
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
```

Large graphs can become very complex. During investigations, focus on nodes involved in the change and trace both directions: what the target depends on, and what consumes the target. The `-draw-cycles` option helps visualize cycles when diagnosing circular dependencies.

The graph reflects only relationships Terraform knows from configuration, providers, and the requested graph context. It does not automatically display out-of-band dependencies such as manual steps, script side effects, or readiness conditions in external services.

## Designing Configurations to Reduce Missed Dependencies

### Express Dependencies Through Real Data

Prefer referencing actual IDs, ARNs, endpoints, or outputs instead of relying on resource names or block ordering. Explicit references help Terraform construct accurate dependency edges.

### Use `depends_on` in the Right Places

When an operational relationship cannot be expressed through data, declare `depends_on` at the smallest necessary scope. Document in a comment why the dependency exists so maintainers understand it is an operational requirement rather than arbitrary ordering.

### Split States by Ownership and Lifecycle Boundaries

If a large system frequently requires partial deployments, revisit how root modules and states are divided. Separate networking foundations, data layers, and workloads into units with appropriate owners, permissions, and lifecycles. Each boundary needs a clear output contract and cross-pipeline orchestration.

Splitting state reduces the blast radius of a single apply, yet shifts dependency management onto contracts and orchestration. It does not eliminate dependencies; teams still must manage output versioning, deployment order, and upstream provider changes.

### Use Full Plans in Routine Workflows

CI/CD pipelines should generate a full root-module plan after every change and retain it for review. When a targeted operation occurs due to an incident, mark it as an exception and require a full plan before declaring the environment stable.

### Test Dependency Relationships

In test environments, verify these scenarios:

- Fresh creation: resources are created in the right order and reference valid IDs.
- Upstream updates: identify whether downstream resources need updates or replacements.
- Destruction: consumer resources are processed before foundational resources.
- Targeted changes: observe which upstream parts are included and which downstream parts are excluded.
- Mid-run failures: run a full plan after recovery to detect missing items.
- Hidden dependencies: verify `depends_on`, readiness checks, or orchestration steps capture the required conditions.

## Pre-Scoping Checklist

Before using `-target` or a partial deployment workflow, answer:

- What is the specific reason requiring a narrowed scope?
- Does the target address match current state accurately?
- Which upstream dependencies are required to process the target?
- Which downstream resources consume or must react to the target?
- Are there hidden dependencies via scripts, APIs, external services, or other root modules?
- Could published outputs fail to reflect the complete desired state?
- Which resources might be replaced or deleted when applying the remainder?
- Who reviews the targeted plan and who confirms the subsequent full plan?
- Are there checks for actual state and readiness after apply?
- Is the exception documented so it does not become routine practice next time?

Narrowing execution scope helps address a specific target, yet it selects only part of the dependency graph. Terraform may include required upstream prerequisites in the plan, while downstream dependents or cross-state relationships can remain unprocessed. Only by understanding both directions of the graph, checking hidden dependencies, and running a full plan after partial operations can teams verify the entire configuration has converged to the desired state.
