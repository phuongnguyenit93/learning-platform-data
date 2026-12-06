# Resource Destruction Order and Its Relationship to Creation Order

Infrastructure as Code (IaC) uses dependency relationships to determine the order of operations on resources. When creating infrastructure, a resource must be created before any resource that depends on it can function. When destroying infrastructure, the order is typically reversed: dependent resources must be removed first, followed by the resources they use.

For example, a virtual machine is placed in a subnet, and the subnet belongs to a VPC. When creating, the VPC must exist before the subnet, and the subnet must exist before the virtual machine. When destroying, the virtual machine is deleted first, then the subnet, and finally the VPC. If you try to delete the VPC first, the platform API may reject the request because subnets or virtual machines are still using it.

Understanding dependency direction and how the tool constructs its graph helps predict destruction plans, avoid errors from deleting in the wrong order, and protect critical data. It also forms the basis for handling resource replacements, shared resources, and cleanup steps in CI/CD.

## 1. Dependency Relationships in Infrastructure

Resource A depends on resource B when A requires B to exist or needs an attribute of B to be created or operated. B can be called the foundational resource (dependency) and A the dependent resource (dependent).

Examples:

- A subnet depends on the VPC or virtual network that contains it.
- A virtual machine depends on a subnet and may depend on a security group.
- A DNS record may depend on the address or name of a load balancer.
- A workload may depend on a service account, role, or secret.
- An application service may depend on a database, queue, or storage created beforehand.

This relationship is directional. If A depends on B, creating A requires B to exist first; deleting B requires A to be removed first. In the graph, this can be represented as an edge B → A, meaning B must be ready before A.

Not every operational relationship is a resource dependency that an IaC tool can automatically recognize. An application might need a database to have initialized its schema before running, yet if the configuration simply declares two independent resources, the tool cannot infer that condition. When such ordering is needed, it must be expressed through references, explicit dependency mechanisms, or deployment workflows.

## 2. Dependency Graphs and Creation Order

IaC tools represent dependency relationships as a directed acyclic graph (DAG). Each node represents a resource or operation; edges represent ordering relationships.

With the VPC, subnet, and virtual machine example:

```mermaid
flowchart TD
    V[VPC] --> S[Subnet]
    S --> I[Virtual machine]
```

Reading the edges in the direction from foundational resource to dependent resource:

1. Create the VPC.
2. Create the subnet inside the VPC.
3. Create the virtual machine inside the subnet.

In Terraform, referencing an attribute of another resource normally creates an implicit dependency. Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"

  tags = {
    Name = "app-vpc"
  }
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.1.0/24"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id
}
```

This example assumes `ami_id` and `instance_type` are already declared as input variables and the referenced resources reside within the same configuration or appropriate module.

Terraform recognizes that the subnet references `aws_vpc.main.id` and the virtual machine references `aws_subnet.app.id`. Consequently, the graph orders them as VPC → subnet → virtual machine. The order in which blocks are written in the file does not dictate creation order; the relationships in the configuration and graph do.

When two resources do not depend on each other, the tool can process them in parallel. For example, two different subnets belonging to the same VPC can be created simultaneously once the VPC is ready. This shortens deployment time, though it also means you should not rely on the accidental ordering of lines of code.

## 3. Why Is Destruction Order the Reverse of Creation Order?

When creating, the tool must ensure foundational resources exist before dependent resources. When destroying, the condition is inverted: a foundational resource can only be deleted after the resources that rely on it have been removed.

With the graph above, the typical destruction order is:

1. Delete the virtual machine.
2. Delete the subnet.
3. Delete the VPC.

```mermaid
flowchart TD
    I[Delete virtual machine] --> S[Delete subnet]
    S --> V[Delete VPC]
```

This is the reverse of the creation direction. If A depends on B, the creation edge is B → A; in a destruction plan, the ordering relationship becomes A → B. The tool can still execute independent branches in parallel, provided all dependency constraints are respected.

Reverse ordering avoids common errors:

- Unable to delete a network while subnets or interfaces are still attached to it.
- Unable to delete a security group while virtual machines or interfaces still reference it.
- Unable to delete a role or identity while a service still requires permissions or is attached to that identity.
- Unable to delete a database or storage while applications, replicas, or related resources still depend on them.

Platform APIs may have their own deletion rules. Some services automatically detach associations or delete child resources; others require the caller to delete each object beforehand. Providers often handle part of the waiting and state-checking logic, yet the IaC graph still needs to express the dependencies that the tool must coordinate.

## 4. How Does Terraform Determine Destruction Order?

Terraform builds its dependency graph from references, inter-module relationships, and explicit dependency declarations. When planning a destruction, Terraform reverses the necessary relationships so dependent resources are deleted before foundational ones.

You can preview a destruction plan before executing it:

```bash
terraform plan -destroy
```

This command displays the resources slated for deletion and related changes. Only after verifying the correct workspace, backend, environment, and resource scope should the operator decide whether to proceed.

To save a destruction plan and then apply that exact reviewed plan:

```bash
terraform plan -destroy -out=destroy.tfplan
terraform apply destroy.tfplan
```

The plan file may contain sensitive data and must be protected just like state. If the configuration or state changes in a way that invalidates the plan, Terraform may require generating a new plan.

You can view the graph representation of a destruction plan with:

```bash
terraform graph -type=plan-destroy
```

The command output is in Graphviz DOT format and can be visualized using compatible tools. The graph helps verify the relationships Terraform recognizes; it does not reflect every business condition or external dependency not declared in the configuration.

## 5. Implicit and Explicit Dependencies

### Implicit Dependencies

An implicit dependency forms when one resource references an attribute of another resource. This is usually the clearest method because the dependency sits right where the value is consumed.

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.1.0/24"
}
```

From the `aws_vpc.main.id` reference, Terraform knows the subnet needs the VPC. During destruction, the subnet is processed before the VPC.

### Explicit Dependencies

Sometimes a resource operationally needs another resource to finish first even without directly using an attribute of that resource. Terraform provides `depends_on` to declare explicit dependencies.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id

  depends_on = [aws_iam_role_policy_attachment.application]
}
```

This example assumes the subnet, input variables, and `aws_iam_role_policy_attachment.application` are declared in the relevant configuration. The application server references the subnet and is instructed to wait for the policy attachment. The subnet reference creates an implicit dependency; `depends_on` adds the operational relationship that attribute references do not express. During deletion, the attachment is processed after the application server according to this relationship.

Only use `depends_on` when there is a genuine dependency that cannot be expressed via data references. Declaring too many explicit dependencies enlarges the graph, reduces parallel execution, and can bind unrelated changes together. A dependency cycle will prevent the tool from finding a valid order.

## 6. Destruction Order with Shared Resources

One resource can serve as the foundation for multiple dependent resources. For example, a VPC has multiple subnets, and each subnet has multiple virtual machines. The graph may look like this:

```mermaid
flowchart TD
    V[VPC] --> S1[Subnet A]
    V --> S2[Subnet B]
    S1 --> I1[Virtual machine A1]
    S1 --> I2[Virtual machine A2]
    S2 --> I3[Virtual machine B1]
```

When destroying the entire stack, virtual machines are processed before their respective subnets, and both subnets are processed before the VPC. Independent branches can be processed in parallel. There is no need to force every resource through a single linear sequence when the graph only requires per-branch ordering.

Shared resources require more careful management. If a VPC is used by multiple applications but each application has its own state, the graph within one state does not automatically see all resources in other states. Pipelines or operational procedures must coordinate stopping and removing workloads before deleting a shared network. Separating the lifecycle of foundational infrastructure from applications helps prevent an application destroy from accidentally deleting shared resources.

## 7. Resource Deletion and Resource Replacement Are Different Situations

A configuration change can cause Terraform to update a resource in place or replace it. Replacement typically involves creating a new object and deleting the old one, or deleting the old object before creating the new one, depending on the changed attributes, provider, and lifecycle rules.

By default, certain changes force a resource to be replaced. The plan normally highlights replacement actions clearly. Reviewers should check:

- Which resources will be replaced and which identifiers will change?
- Does the resource store data or currently receive live traffic?
- Could creating the new one first cause name collisions, exceed quotas, or exhaust IP addresses?
- Would deleting the old one first cause service disruption?
- In what order will dependent resources be updated or recreated?

Terraform provides `create_before_destroy` inside a `lifecycle` block to request creating the replacement resource before deleting the old one, when permitted by the provider and resource model:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
```

This approach can reduce downtime, but requires sufficient quota and the ability for two versions to coexist simultaneously. It may also be unsuitable when resource names must be unique or when dependent resources have special constraints. Do not enable it on every resource without inspecting the actual plan.

## 8. Protecting Data and Critical Resources Before Deletion

Deleting infrastructure resources can cause data loss or service disruption. Before destroying, classify resources by impact:

| Resource group | Deletion risk | What to check |
|---|---|---|
| Compute instances | Service stops, active sessions lost | Drain workloads, shift traffic, save necessary local data |
| Networking and security | Loss of connectivity or changed access boundaries | Check remaining dependent resources, routes, firewalls, and interfaces |
| Databases | Data loss or application outage | Backups, snapshots, retention, replicas, and recovery procedures |
| Object storage and file systems | Data loss or mass deletion | Versioning, retention, independent replicas, and deletion policies |
| IAM, roles, and secrets | Services lose permissions or cannot authenticate | Check workloads still using them, secret rotation, and revocation order |
| Logging and monitoring | Loss of investigation capability after deletion | Export logs, retain metrics, and archive required evidence |

Terraform supports `lifecycle { prevent_destroy = true }` to reject plans that would destroy a resource while that lifecycle declaration remains in the configuration:

```hcl
resource "aws_db_instance" "primary" {
  # Lifecycle snippet; must be placed inside a complete database resource.

  lifecycle {
    prevent_destroy = true
  }
}
```

This is a useful guardrail for critical resources. However, it does not replace backups and does not guarantee a resource cannot be deleted through every path. If the entire resource block is removed from the configuration, the `prevent_destroy` rule is no longer present to block that deletion. Combine it with approvals, permissions, platform policies, and backup procedures.

Before deleting a database, bucket, or volume, confirm that backups are restorable and retention periods meet requirements. A backup that has never been tested for restoration does not prove the data can be recovered.

## 9. Distinguishing Resource Deletion from Untracking in State

In Terraform, removing a resource from the configuration usually causes the plan to propose destroying the object managed in state. This behaves differently from merely stopping tracking of the object.

The `terraform state rm` command removes the resource address from state without calling the API to delete the resource on the platform. The actual object continues to exist and may become an unmanaged resource relative to the current configuration. If the configuration still declares that resource, the next plan may propose creating a new object.

Therefore, before choosing an approach, clarify the objective:

- **Want to delete the resource:** review the destroy plan, protect data, obtain approval, and let the tool execute the deletion.
- **Want to transfer management to another tool or state:** plan the handoff, remove from the old state via a controlled procedure, and import into the new management location.
- **Want to keep the resource but stop managing it:** confirm the new owner, maintenance approach, and drift risks before untracking.

Do not use `state rm` as a routine fix for an unwanted deletion plan. It alters the relationship between configuration and state without addressing why the resource was slated for destruction.

## 10. Reasons Destruction Ordering Fails

Even when the graph is declared accurately, destruction can still fail:

- **Unmodeled dependencies:** external resources or workflows are still using the object about to be deleted.
- **Shared resources in another state:** the current graph cannot see dependencies outside its state scope.
- **API rejects deletion:** the service still has attachments, replicas, snapshots, interfaces, or protection policies.
- **Asynchronous operations:** the API accepts the request, but the resource has not transitioned to a state allowing the next deletion step.
- **Insufficient permissions:** the deployment identity has permission to create but lacks permission to delete or detach associations.
- **Drift:** actual state differs from state or configuration due to out-of-band changes.
- **Mid-run failure:** some resources deleted successfully while the rest failed.

When encountering an error, read the provider and API messages, verify which resources were deleted, re-read state, and generate a new plan to assess the remaining state. Do not assume the entire destroy failed or succeeded based solely on a single step's exit code.

If a dependency is a business condition—such as shutting down an application and confirming no active connections remain before deleting a database—incorporate that condition into the workflow. The resource graph only coordinates relationships known to the tool; the pipeline must orchestrate external checks and approvals.

## 11. Pre-Destruction Review Process

A controlled destroy process may include:

1. Confirm the exact workspace, backend, account, and environment.
2. Identify the resource scope and the reason for deletion.
3. Verify whether other applications, shared resources, or other states still depend on them.
4. Check backups, snapshots, retention, and restore capability for critical data.
5. Generate a destroy plan and inspect every resource to be deleted or replaced.
6. Check ordering, parallel operations, permissions, and service impact.
7. Require approval proportional to impact; production and critical data require strict controls.
8. Apply the approved plan using an identity with least-privilege permissions.
9. Verify resources were deleted or retained as intended, state is updated, and no unexpected orphaned resources remain.
10. Retain logs, results, and necessary recovery information.

Do not automate production destruction based solely on a simple trigger such as a deleted Git branch. Deletion signals must be tied to scope, approval, data verification, and recoverability.

## 12. Real-World Scenario

A team has a shared VPC, two subnets, and three application servers. A test environment needs to be cleaned up, while the VPC is still used by another service team.

If both the VPC and the application servers are managed in the same state, the graph helps Terraform delete the servers before the subnets and the subnets before the VPC. However, if the shared VPC is managed in a separate platform state, the application state's destroy plan will not delete the VPC; the pipeline still needs to confirm that the application servers and associations have been removed before the platform team considers deleting the network.

During an update, an application server has an attribute modified that forces replacement. The team inspects the plan and sees the replacement action. If quota permits, `create_before_destroy` can create the new server before deleting the old one; the pipeline continues checking health and shifting traffic before completing cleanup. If the old server held local data that must be kept, that data must be backed up or moved to independent storage before replacement.

This scenario shows that destruction order is governed by the dependency graph within the managed scope, while deleting shared infrastructure and confirming applications have stopped require coordination across states and workflows.

## 13. Key Takeaways

- If A depends on B, B is created before A and A is normally deleted before B.
- Terraform constructs the graph from references and `depends_on`; during destruction, ordering relationships are reversed.
- Independent resources can be processed in parallel; do not rely on line order in files.
- `terraform plan -destroy` lets you preview the scope and expected order of operations.
- `create_before_destroy` alters how resources are replaced; check quotas, unique naming, and operational impact.
- `prevent_destroy` is a useful guardrail but does not replace backups, access controls, and approvals.
- `terraform state rm` removes tracking from state and does not delete the resource on the platform.
- The graph in one state does not automatically represent dependencies belonging to other states or external workflows.
- Before deleting, review data, backups, shared resources, permissions, and recoverability.

By understanding the dependency graph in both directions, teams can create infrastructure in the right order and destroy it in a controlled manner. A good destruction plan clearly shows which resources are affected, which dependencies have been handled, and what data has been protected before the platform API receives a deletion request.
