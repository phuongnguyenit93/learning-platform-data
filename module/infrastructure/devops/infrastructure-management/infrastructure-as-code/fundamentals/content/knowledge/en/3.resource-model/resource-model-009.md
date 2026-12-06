# Minimal Model for Networking, Compute, and Access Control

Infrastructure as Code (IaC) describes infrastructure using resources, attributes, and relationships that can be managed as code. For an environment to operate, a team typically needs at least three groups of components: networking to connect and isolate traffic, compute servers or capacity to run applications, and access control to determine who or what component is allowed to perform actions.

A minimal resource model needs to answer three questions: which resources must exist, how each resource is configured, and which resources it depends on. This model is the foundation that lets IaC tools create resources in the right order, detect unexpected changes, and reproduce environments consistently.

## 1. Three Core Resource Groups

### Networking: Defining Boundaries and Traffic Paths

Networking provides address ranges, placement zones for resources, and rules governing permitted traffic flows. A minimal model usually includes:

- **Private network (VPC/VNet):** a logical network boundary for an environment or group of systems. The network has a private IP address range, such as `10.20.0.0/16`.
- **Subnet:** divides the network's address range into smaller segments for placing resources. For example, `10.20.1.0/24` for public-facing traffic components and `10.20.2.0/24` for internal application servers.
- **Route tables:** determine where traffic is forwarded. Private subnets typically carry internal routes; subnets needing Internet access may need a route through an Internet Gateway or suitable network appliance.
- **Traffic filtering rules:** security groups, firewalls, or network ACLs specifying allowed sources, destinations, protocols, and ports.
- **Inbound and outbound connectivity:** depending on the architecture, an Internet Gateway, NAT Gateway, VPN, peering, or private endpoints may be needed. Not every environment requires all of these components.

For example, a simple application environment might use one private network with two subnets: a public subnet hosting the load balancer and a private subnet hosting application servers. Application servers do not need public IP addresses if incoming traffic reaches them only via the load balancer.

```mermaid
flowchart TD
    Internet[Internet] --> IGW[Internet Gateway]
    IGW --> Public[Public subnet]
    Public --> LB[Load balancer]
    LB --> Private[Private subnet]
    Private --> App[Application server]
    App --> DB[Private data service]
```

The diagram shows only a conceptual flow. Actual implementations vary depending on cloud provider, load balancing service, and connectivity requirements. What matters is clearly identifying which components accept Internet traffic, which communicate strictly internally, and which network routes permit those flows.

### Compute: Defining Where Applications Run

Compute can be virtual machines, instances, nodes, or equivalent compute resources. A minimal definition should clarify:

| Attribute | Meaning | Example |
|---|---|---|
| Image or OS | Baseline used to boot the server | Approved Linux image |
| Size | CPU, memory, and compute capacity | 2 vCPU, 4 GiB RAM instance type |
| Network placement | Subnet and availability zone | Private subnet in zone A |
| Network access | Inbound and outbound rules | Accepts HTTPS only from load balancer or internal HTTP from upstream tier |
| Storage | Operating system and data disks | Encrypted disk, defined capacity |
| Initialization | Boot-time configuration | User data or bootstrap mechanism |
| Service identity | Permissions the workload needs at runtime | Instance role reading a group of objects in storage |
| Lifecycle | How updates, replacements, and protections work | Server can be replaced without losing application data |
| Governance tags | Ownership and classification metadata | `environment=dev`, `service=web` |

The model should separate server configuration from long-lived data. Application servers can typically be recreated from an image and configuration; data that must persist should live in a storage service or database with appropriate backups. Storing the sole copy of data on a disk tied to a replaceable server risks data loss during recreation.

Do not place passwords, private keys, or tokens directly inside user data or bootstrap code. Servers should retrieve secrets from a secret manager using a least-privilege service identity while avoiding printing secret values to boot logs.

### Access Control: Defining Who Can Do What

Access control governs both infrastructure administration and application operations. A minimal model must distinguish:

- **Human identities:** operators, developers, or auditors logging in to view, modify, or approve resources.
- **Workload identities:** servers, applications, or pipelines needing to call APIs or access other services.
- **Roles:** sets of permissions that an identity can assume within a defined scope and duration.
- **Policies:** describe permitted or denied actions on specific resources.
- **Trust relationships:** define which identities are allowed to assume a role.

For example, a web server may need to read configuration from a secret manager and write logs to a logging service. The identity attached to the server should only be granted permission to read the exact needed secrets and write to the right log group. It does not need full administrative permissions over the entire cloud account.

For humans, use individual identities, groups, and role-based permissions. Avoid sharing a single admin account across a team because it obscures accountability for actions. Production deployment permissions should be scoped by environment, gated by approvals, and logged.

## 2. Connecting Resources Through Dependency Relationships

A resource model is not a flat list of independent objects. A server needs a subnet to reside in, the subnet belongs to a network, security rules permit communication paths, and service identities allow the workload to call required APIs.

| Resource | Depends on | Relationship to express |
|---|---|---|
| Subnet | VPC/VNet and address range | Which network the subnet belongs to, and which CIDR it uses |
| Route table | VPC/VNet, subnet, and route targets | Which route table attaches to the subnet, and where traffic goes |
| Security group/firewall | VPC/VNet and source/destination groups | Which sources may connect to which ports |
| Server | Subnet, image, machine type, access profile | Where the server is placed and what config it runs with |
| Instance role/profile | Policies and trust relationships | Which workload may assume which role |
| Load balancer | Subnets, listeners, certificates, target groups | How traffic is received and forwarded to servers |

Dependency relationships enable IaC tools to determine the order for creating and updating resources. For instance, the network must exist before subnets; subnets and network rules must be ready before creating servers that need them. When code directly references outputs of another resource, the tool can usually infer the dependency from that reference.

```mermaid
flowchart TD
    VPC[VPC / VNet] --> SUB[Subnet]
    VPC --> SG[Security group / Firewall]
    SUB --> VM[Application server]
    SG --> VM
    ROLE[Service role + policy] --> PROFILE[Instance profile / workload identity]
    PROFILE --> VM
    SUB --> LB[Load balancer]
    SG --> LB
    LB --> VM
```

This diagram is a reference model: some platforms bind identities directly to workloads, whereas others require an instance profile or similar mechanism. Some network rules may also reference security groups instead of individual servers.

In IaC code, prefer referencing resource attributes or outputs rather than hard-coding manually created IDs. For instance, server configuration should use the subnet ID exported by the subnet resource. This expresses the relationship in the model, reduces errors when provisioning new environments, and lets the tool construct the dependency graph.

Declare explicit dependencies only when there is a real relationship that the tool cannot infer from data references. Adding excessive `depends_on` declarations or unnecessary links complicates the graph, slows down deployments, and can restrict independent updates.

## 3. Modeling Network Flows by Least Privilege

To define network rules, start from the traffic flows the application actually requires. For a simple web service:

| Source | Destination | Protocol/port | Purpose |
|---|---|---|---|
| Internet users | Public load balancer | TCP 443 | HTTPS access |
| Load balancer | Application server | TCP 8080 | Forward requests to application tier |
| Application server | Private data service | Configured service port | Read and write required data |
| Application server | Secret manager and logging | HTTPS 443 | Fetch secret config and ship logs |

Do not open all ports from all addresses "just to be safe." Every rule needs a clear source, destination, protocol, port, and justification. If a service only accepts traffic from the load balancer, the inbound rule should reference the load balancer's security group or an equivalent controlled network source.

When designing CIDRs, avoid overlapping address ranges across VPCs/VNets, office networks, VPNs, and other environments that might connect in the future. Split subnets based on address demand, availability zones, workload types, and security boundaries. There is no need to create excessive tiny subnets if they serve no concrete operational purpose.

Components like NAT Gateways, centralized firewalls, and private endpoints should be added only when traffic flows demand them. For instance, servers in private subnets needing access to public package repositories may require a controlled Internet egress path; if accessing only internal cloud services, private endpoints may be more suitable. This choice impacts cost, attack surface, and traffic observability.

## 4. Binding Permissions to the Right Identity and Resource

A well-crafted permission policy restricts along four dimensions:

1. **Principal:** which user or workload receives the permission?
2. **Action:** which operations may the principal perform—such as read, write, start, or delete?
3. **Resource:** which specific objects does the permission apply to?
4. **Condition:** is the permission constrained by environment, time, source network, or attributes?

For example, a dev application deployment pipeline might be allowed to update dev resource groups, yet forbidden from modifying core networks or production resources. An application server may only read one secret path and write logs to one named log group.

Apply the following principles:

- Grant least privilege sufficient to complete the task.
- Separate human permissions, pipeline permissions, and workload permissions.
- Prefer federated identities or short-lived credentials over long-lived access keys.
- Scope resource access via ARNs, resource IDs, projects, subscriptions, resource groups, or vendor equivalents.
- Separate read/plan permissions from apply permissions where workflows and platforms support it.
- Record and periodically audit broad permissions, unused permissions, and trust relationships.
- Never store secrets in source code, committed variable files, or broadly accessible CI/CD outputs.

An easily overlooked detail is that an infrastructure-provisioning pipeline needs different permissions from the application running on the server. The pipeline may need permissions to create subnets, instances, and roles; the application on the instance usually only needs permissions to read configuration, write logs, or access a data service. Never attach broad deployment permissions to a workload merely to simplify initial setup.

## 5. IaC Model Example with Terraform

The following example illustrates part of an AWS model: creating a private network, subnet, security group, workload role, and application server. This is an instructional snippet demonstrating relationships between resources; a production system would need input variables, vetted images, storage encryption, logging, monitoring, backups, and network rules aligned with the architecture.

```hcl
resource "aws_vpc" "app" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "app-vpc"
    Environment = "dev"
  }
}

resource "aws_subnet" "app_private" {
  vpc_id            = aws_vpc.app.id
  cidr_block        = "10.20.2.0/24"
  availability_zone = "ap-southeast-1a"

  tags = {
    Name = "app-private-a"
  }
}

resource "aws_security_group" "app" {
  name        = "app-server"
  description = "Allow application traffic from approved source"
  vpc_id      = aws_vpc.app.id

  ingress {
    description = "Application traffic from the internal load balancer"
    from_port   = 8080
    to_port     = 8080
    protocol    = "tcp"
    cidr_blocks = ["10.20.10.0/24"]
  }

  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}

resource "aws_iam_role" "app" {
  name = "app-workload-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_instance_profile" "app" {
  name = "app-workload-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                    = var.approved_ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.app_private.id
  vpc_security_group_ids = [aws_security_group.app.id]
  iam_instance_profile   = aws_iam_instance_profile.app.name

  tags = {
    Name        = "app-server"
    Environment = "dev"
  }
}
```

In this example:

- `aws_subnet.app_private` references `aws_vpc.app.id`, so the subnet depends on the network.
- `aws_security_group.app` uses the same VPC to define the scope where traffic filtering rules apply.
- `aws_instance.app` references the subnet, security group, and instance profile; Terraform can infer these dependency relationships.
- `aws_iam_role.app` defines which workload may assume the role. Permission policies for specific operations must be attached separately and scoped to required resources.
- `var.approved_ami_id` and `var.instance_type` are inputs that must be declared, validated, and supplied per environment.

The security group example uses an internal CIDR to clarify network flows, but in real environments prefer referencing a source security group or equivalent source identity mechanism where appropriate. Egress rules must also be tailored to actual required destination services; do not treat the example CIDR ranges as a complete policy. The snippet omits route tables, Internet/NAT Gateways, or load balancers, as those components depend on the environment's connectivity goals.

To adopt this model in a project, extract environment-varying values into variables, use modules for repeating components, and manage provider versions. State must be stored in a secure backend with access control and locking. Secrets should be fetched from a secret manager via workload identity rather than passed as static strings in code.

## 6. Organizing the Model by Modules and Environments

A simple structure separates foundation modules from environment configurations:

```text
infra/
  modules/
    network/
    application-server/
    workload-identity/
  environments/
    dev/
      main.tf
      variables.tf
      terraform.tfvars.example
    staging/
      main.tf
      variables.tf
    production/
      main.tf
      variables.tf
```

The `network` module can output VPC IDs and subnet IDs; the `application-server` module takes those IDs as inputs; the `workload-identity` module creates roles and policies for the application. Each environment configuration wires the modules together with environment-specific values such as CIDRs, machine types, images, server counts, and access policies.

Avoid creating modules just to wrap a single trivial resource if doing so obscures the interface. A module is valuable when it encapsulates a meaningful group of resources, exposes clear inputs and outputs, and can be reused or managed as a unit. Modules should avoid hiding broad permissions or critical network rules from reviewers.

## 7. Reviewing the Model Before Deployment

Before applying, verify both the resource structure and the behavior the model permits:

| Review question | What to confirm |
|---|---|
| Is the network segmented with proper boundaries? | Non-overlapping CIDRs, subnets in right zones and types |
| Are network flows restricted? | Only necessary sources, destinations, protocols, and ports open |
| Is the server configured adequately to run? | Clear image, size, subnet, storage, bootstrap, and health checks |
| Does the workload have a dedicated identity? | Role or identity attached to the right workload, no shared accounts |
| Are permissions properly scoped? | Only required actions and resources allowed |
| Are dependency relationships clear? | Uses output references, avoids hard-coded IDs and redundant dependencies |
| Can resources be replaced safely? | Persistent data stored separately, with backups and recovery plans |
| Is the model repeatable? | Provider/module versions, environment variables, and state are managed |

Pipelines can run formatting, validation, static analysis, policy checks, and plan generation. Reviewers must read create, update, replace, or delete actions—paying special attention to changes to subnets, routes, security groups, roles, and policies since they can disrupt connectivity or inadvertently widen permissions.

After applying, verify resources exist in the right network and region, servers receive the intended security groups and identities, the application reaches only required services, and logs and alerts function. A syntax-error-free plan does not prove the model is secure; verify network flows and permissions via live testing or policy evaluation tools.

## 8. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Placing servers directly in public subnets when direct access is unnecessary | Increases attack surface | Place workloads in private subnets and expose only needed entry points |
| Opening all ports from `0.0.0.0/0` | Allows unwanted sources to reach services | Restrict sources, ports, and protocols to application flows |
| Attaching broad admin permissions to servers | If a workload is compromised, blast radius is huge | Use dedicated roles and least-privilege policies |
| Sharing one account across humans and pipelines | Hard to audit and hard to scope accountability | Separate human, pipeline, and workload identities |
| Hard-coding resource IDs | New environments are hard to reproduce, easy to misreference | Use outputs and resource references |
| Declaring excessive explicit dependencies | Complicates deployment graph, limits independent updates | Declare only necessary dependencies and prefer data references |
| Storing critical data on replaceable servers | Risk of data loss when servers are recreated | Separate persistent data and maintain backup/restore |
| Putting secrets into user data or committed variable files | Secrets can leak into state, logs, or code history | Use secret manager and workload identities |

A good minimal model is not about having the fewest resources at all costs. It is a model containing only the components required to meet requirements, clearly expressing network flows and access controls, and establishing sufficient relationships for IaC to manage resource lifecycles predictably. When networking, compute, and identity are described together, teams can see what the system contains, why components connect, and what changes can impact the environment.
