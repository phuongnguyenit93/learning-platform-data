# Relationships Between New Resources and Lookups from Existing Resources

In Infrastructure as Code (IaC), a resource rarely operates in isolation. A server needs a subnet and security group; a subnet needs a virtual network; a load balancer needs a server pool; an application may need addresses, DNS names, or configuration details from other components. When writing IaC code, we must describe these relationships so the tool creates resources in the right order and passes the right information between components.

Two common scenarios arise:

- **A new resource depends on another resource managed by IaC.** The code can directly reference attributes of that resource, such as the ID of a newly created subnet.
- **A new resource needs information from an existing resource outside the current management scope.** The tool can look up the resource using a data source or an equivalent read mechanism. This lookup provides data to configure the new resource, but it does not grant ownership or lifecycle management over the looked-up resource.

Understanding both relationships properly keeps dependencies explicit in IaC code, reduces hard-coded values, and avoids accidentally modifying resources managed by another system.

## 1. A Resource Is a Component with Attributes and a Lifecycle

A resource represents an infrastructure object that the IaC configuration is responsible for managing, such as a virtual machine, subnet, disk, database, or DNS record.

A resource declaration typically specifies:

- **Resource type:** the kind of object the provider can create or manage.
- **Configuration identifier:** the name used to reference the resource elsewhere in the code.
- **Input attributes:** the values required to create or configure the object.
- **Output attributes:** information returned by the platform after the resource is created or read, such as an ID, IP address, or hostname.
- **Lifecycle:** rules for creating, updating, replacing, and destroying the resource.

The example below creates a subnet in an existing virtual network:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone

  tags = {
    Name        = "application-subnet"
    Environment = var.environment
  }
}
~~~

In this declaration, the subnet is a new resource managed by IaC. The `vpc_id` value comes from looking up a shared virtual network. The code does not need to know the virtual network's specific ID in advance, as long as the query uniquely identifies the right object.

Once the resource is created successfully, the provider can return attributes like IDs or addresses. Those attributes become inputs for other resources. For instance, a server can use the subnet ID returned by the configuration just created.

## 2. Direct References to Managed Resources

When two resources fall within the management scope of the same IaC configuration, the clearest approach is usually to directly reference the source resource's attributes.

In Terraform, the common reference format is:

~~~text
resource_type.local_name.attribute
~~~

Example:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone
}

resource "aws_security_group" "application" {
  name   = format("application-%s", var.environment)
  vpc_id = data.aws_vpc.shared.id
}

resource "aws_instance" "application" {
  ami                    = data.aws_ami.linux.id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.application.id
  vpc_security_group_ids = [aws_security_group.application.id]
}
~~~

The server references the IDs of the subnet and security group. These two IDs come from resources managed by the same configuration. The author does not have to manually order server creation after the subnet and security group: the tool infers dependencies from the reference expressions.

This approach offers several benefits:

- Values are passed directly from the actual output of the source resource.
- When the source resource is recreated and receives a new ID, dependent resources can receive the new value in the next plan.
- Dependency relationships are visible right in the code, helping readers understand why one resource needs another.
- Reduces errors from copying IDs or manually updating multiple places.

A local identifier such as `application` is meaningful only within the configuration. It does not necessarily match the display name of the resource on the cloud platform. When renaming an identifier, evaluate the impact on the resource's state address and existing references.

## 3. Looking Up Existing Resources with Data Sources

Not every component a system needs is created in the same deployment. An organization might have a shared network managed by a platform team, standard images published by a security team, or a DNS zone administered in a separate project.

A data source is a mechanism for reading information from an object outside the management scope of the current configuration. In Terraform, a data source is typically declared using a `data` block:

~~~hcl
data "aws_vpc" "shared" {
  filter {
    name   = "tag:Environment"
    values = [var.environment]
  }

  filter {
    name   = "tag:NetworkPurpose"
    values = ["shared"]
  }
}
~~~

After querying, the code can reference attributes of the result using the form:

~~~text
data.data_source_type.local_name.attribute
~~~

For example, the new subnet and security group can use the ID of the looked-up virtual network:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone
}

resource "aws_security_group" "application" {
  name   = format("application-%s", var.environment)
  vpc_id = data.aws_vpc.shared.id
}
~~~

A data source serves a read-only role. It does not create the virtual network, assume ownership of it, or delete it when the configuration is destroyed. The lifecycle of the looked-up object still belongs to the system or team managing it.

Another example is looking up a server image:

~~~hcl
data "aws_ami" "linux" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.linux.id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.application.id
}
~~~

This query searches for images matching the filters and picks the most recent image from the results. This reduces hard-coding image IDs, but carries a risk: when a new image appears, the lookup result may change in a future plan. For production, teams should consider pinning image versions, constraining filters by release date, or passing tested image IDs via deployment variables.

## 4. Distinguishing Resource References and Data Source Lookups

Both approaches obtain attributes to configure other components, but they represent two different management boundaries.

| Criterion | Resource reference | Data source lookup |
|---|---|---|
| Target | Resource managed by the current configuration | Existing object read from a provider or external system |
| Purpose | Use the result of a resource within the same management model | Find and read attributes of an object matching criteria |
| Terraform syntax | `resource_type.name.attribute` | `data.data_type.name.attribute` |
| Lifecycle impact | Can be created, updated, replaced, or destroyed per configuration | Read-only information; does not manage the looked-up object's lifecycle |
| Dependency relationship | Usually inferred from reference expressions | Can create dependencies when query arguments reference other resources |
| Example | Server uses ID of a newly created subnet | New server uses ID of an existing shared virtual network |

If a resource is created and managed within the same configuration, reference that resource directly. Looking up a resource that was just created in the same configuration makes the model harder to read and can make the query sensitive to when the resource becomes readable.

If the object is managed by another team or system, a data source can serve as a suitable boundary: the current configuration consumes only the required information without interfering with that object's lifecycle.

## 5. Dependency Graph and Execution Order

References between resources form a dependency graph. Each resource or read operation is a node; a dependency edge indicates that one node needs results from another node.

Example:

~~~mermaid
flowchart TD
    VPC["Existing Virtual Network"] --> LOOKUP["Data source looking up virtual network"]
    AMI["Existing Image"] --> AMI_LOOKUP["Data source looking up image"]
    LOOKUP --> SUBNET["Create subnet"]
    LOOKUP --> SG["Create security group"]
    AMI_LOOKUP --> VM["Create server"]
    SUBNET --> VM
    SG --> VM
    VM --> OUTPUT["Output server information"]
~~~

In this graph, the virtual network and image already exist before the configuration runs. Data sources read those objects. The new subnet and security group use the virtual network ID. The server can only be fully configured once the image, subnet, and security group are available.

The IaC tool uses the graph to determine the proper execution order. Branches that do not depend on one another can be processed in parallel. When destroying resources, the order is typically reversed so dependent components are destroyed before the components they rely on.

### Implicit Dependencies

Implicit dependencies are inferred from attribute references. For example, if a server uses a subnet's ID, the tool knows the subnet result is needed before creating the server.

~~~hcl
resource "aws_instance" "application" {
  subnet_id = aws_subnet.application.id
}
~~~

This is generally the best way to express dependencies because the data relationship and ordering relationship are expressed in the same place.

### Explicit Dependencies

Sometimes a resource depends on another operation without directly using an attribute from it. In those cases, an explicit dependency can be declared using `depends_on`:

~~~hcl
resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.application.arn
}

resource "aws_iam_instance_profile" "application" {
  name = "application"
  role = aws_iam_role.application.name
}

resource "aws_instance" "application" {
  ami                  = data.aws_ami.linux.id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
~~~

This example illustrates a case where attaching the IAM policy must finish before creating the server, even though the server configuration does not directly reference an attribute of the attachment. Exact behavior in practice also depends on permission propagation and how the service uses the role.

Only use `depends_on` when there is a real relationship that the tool cannot infer from data. Overly broad declarations can reduce parallelism and cause many values to remain unknown until the apply phase. It also does not guarantee that an external service is operationally ready; readiness checks or service wait mechanisms may still be needed.

### Avoiding Circular Dependencies

A valid graph must have a clear execution order. If A needs an attribute from B while B needs an attribute from A, the configuration creates a circular dependency.

For instance, two resources that both need IDs generated by each other may have no feasible creation order. You must redesign resource boundaries, split configurations, use independent inputs, or alter how the relationship is represented. Adding `depends_on` does not resolve a circular dependency because it only adds edges to the graph.

## 6. When to Use Outputs, Modules, and Shared State?

Within a single configuration, direct references connect resources. When splitting code into modules, use outputs to expose the attributes other modules need.

For example, a network module outputs a subnet ID:

~~~hcl
output "application_subnet_id" {
  description = "Subnet ID for the application"
  value       = aws_subnet.application.id
}
~~~

An application module can receive that ID via an input variable. This allows the network module to retain control over its internal structure while the application module depends only on the published interface.

If two parts of infrastructure are managed by two independent states, information can be exchanged through a controlled interface, such as remote state outputs or a platform lookup mechanism. Considerations:

- **Remote state:** convenient when one state needs to read outputs of another state, though state read permissions may be broader than necessary since state can contain sensitive data.
- **Provider data sources:** suitable when finding an object via platform attributes or filters while maintaining management boundaries between teams.
- **Published inputs:** suitable when pipelines or configuration systems already have mechanisms to pass verified IDs, names, or endpoints.

Never allow multiple states to manage the same resource in an overlapping manner. A resource needs a clear ownership boundary; other configurations should consume published attributes or look it up read-only.

## 7. Designing Stable and Predictable Queries

A data source is only useful when its query identifies the exact right object. An overly broad query can return multiple results, select the wrong resource, or change results over time.

Principles to apply:

**Use sufficiently specific identifiers.** Prefer IDs, standardized names, tags, project/account, region, state, and appropriate resource types. If querying by tags, enforce consistent tagging conventions and avoid generic tags that could collide.

**Enforce uniqueness.** If exactly one virtual network is required, the query must identify a single virtual network. If none or multiple results are found, let planning fail clearly and fix the input data rather than arbitrarily picking one result.

**Restrict provider scope.** Verify account, project, subscription, region, and provider aliases. A query with the right name running in the wrong account or region can return an unintended object.

**Control changes over time.** Queries like fetching the latest image, latest version, or resources with frequently updated tags can yield different results across runs for the same code. For critical environments, pin versions or pass vetted results as explicit inputs.

**Do not treat a successful lookup as a readiness guarantee.** A data source confirms that an object's attributes could be read at query time. It does not prove the application is ready, permissions have propagated everywhere, or dependent services are healthy.

## 8. Read Timing and Unknown Values

In Terraform, data sources are generally read during planning if their query arguments are already known. If a data source's arguments depend on a value available only after a resource is created, the read may be deferred until the apply phase.

In that case, the plan may show some attributes as unknown (`known after apply`). This is not necessarily an error; the tool lacks sufficient data to know the result before execution. However, a plan with many unknown values reduces the ability to review changes beforehand. Design inputs so critical queries can be resolved early whenever feasible.

For example, if an image lookup depends on an ID created by another resource in the same run, consider whether you can reference that resource directly or pass a more stable value. Avoid building multi-layered lookup chains when a direct reference already expresses the relationship cleanly.

## 9. Access Permissions, Secrets, and State

Read-only lookups still require appropriate access permissions. The identity used by a developer workstation or pipeline needs read permission for the right resource types in the right scope. Do not grant full account administrator privileges just to fetch a network ID or image details.

Additionally, data source results can be stored in state or appear in plans and logs depending on the provider and attributes. Therefore:

- Protect state and plan files with proper access control, encryption, and retention policies.
- Do not print tokens, passwords, private keys, or sensitive data into logs.
- Use dedicated secret management mechanisms and short-lived credentials where the platform supports them.
- Expose only necessary outputs; mark sensitive values according to the tool's capabilities.
- Verify data source read permissions when changing pipeline execution identities or switching environments.

Never assume that because a block is a data source, its results are non-sensitive. A read query can retrieve data that anyone with access to state or plans can also reach.

## 10. End-to-End Example: Building an Application on a Shared Network

Suppose the platform team created a shared virtual network and tagged it by environment. The application team is responsible for creating the subnet, security group, and web server. The application team does not own the virtual network, but needs its ID.

~~~hcl
variable "environment" {
  type = string
}

variable "application_subnet_cidr" {
  type = string
}

variable "availability_zone" {
  type = string
}

variable "instance_type" {
  type = string
}

data "aws_vpc" "shared" {
  filter {
    name   = "tag:Environment"
    values = [var.environment]
  }

  filter {
    name   = "tag:NetworkPurpose"
    values = ["shared"]
  }
}

data "aws_ami" "linux" {
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone

  tags = {
    Name        = format("application-%s", var.environment)
    Environment = var.environment
  }
}

resource "aws_security_group" "application" {
  name   = format("application-%s", var.environment)
  vpc_id = data.aws_vpc.shared.id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "application" {
  ami                    = data.aws_ami.linux.id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.application.id
  vpc_security_group_ids = [aws_security_group.application.id]

  tags = {
    Name        = format("application-%s", var.environment)
    Environment = var.environment
  }
}

output "application_instance_id" {
  value = aws_instance.application.id
}
~~~

The dependency flow forms as follows:

1. The virtual network data source finds the network with tags matching the environment.
2. The image data source finds an image matching owner, name, and availability conditions.
3. The new subnet and security group use the looked-up virtual network ID.
4. The new server uses the image ID, subnet ID, and security group ID.
5. The output publishes the server ID for use by other systems or modules.

In this example, the application configuration only reads the existing virtual network; it neither creates nor destroys the virtual network. The new resources created within this configuration's scope are the subnet, security group, and server. Before using in production, the team must add image filters matching tested architectures and versions, network rules aligned with actual policy, and required environment variables and constraints. The CIDRs and access rules in the example only illustrate how data connects, not a universal security configuration for every system.

## 11. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Hard-coding source resource IDs | Code is hard to reuse across accounts and environments; IDs may change | Reference directly or look up with stable conditions |
| Using a data source to re-read a resource just created | Longer model and can create unsuitable read timing | Use the resource's attributes directly |
| Overly broad lookup filters | May find nothing or select the wrong object | Add identifying filters and enforce uniqueness |
| Picking latest version without constraints | Same code can produce different infrastructure on later runs | Pin versions or vet inputs |
| Using `depends_on` instead of data references | Data relationships are obscured; graph is harder to follow | Reference the actual attribute needed |
| Creating circular dependencies | Tool cannot determine execution order | Redesign boundaries or data flows |
| Multiple states managing one resource | State conflicts and unintended destructive operations | Assign one owner, publish outputs, or read-only lookup |
| Giving pipelines overly broad read permissions | Increases blast radius if credentials are compromised | Apply least privilege per resource and environment |
| Assuming lookup success means service readiness | Deployment can run before dependent services function | Add health checks, readiness checks, and integration tests |

## Checklist for Connecting New Resources to Existing Resources

- [ ] Clearly identify whether the source resource is within the current configuration's management scope or owned by another system.
- [ ] Use direct references for resources managed within the same configuration.
- [ ] Use data sources or appropriate published interfaces to read external resources.
- [ ] Ensure queries have sufficiently tight filters, specifying the right account, region, and environment.
- [ ] Output attributes are used with the right types and for the intended purpose.
- [ ] The dependency graph has no cycles; `depends_on` is used only when a real relationship cannot be inferred from data references.
- [ ] Time-varying values, such as latest images, are controlled.
- [ ] Read permissions and data in state, plans, and logs are protected.
- [ ] Resource ownership boundaries across modules, states, and operations teams are explicitly documented.
- [ ] The plan shows the exact resources to be created or changed before applying.

When relationships between new resources and looked-up data are modeled properly, IaC code becomes a readable and predictable dependency graph. Each component receives data from the right source, is created in the right order, and respects management boundaries. This is the foundation for reusing configurations across environments, collaborating across teams, and operating infrastructure consistently.
