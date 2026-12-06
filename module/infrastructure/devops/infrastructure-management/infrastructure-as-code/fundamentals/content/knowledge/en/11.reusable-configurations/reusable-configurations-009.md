# Example: Separating Shared Networking from Service Deployment Components

In a multi-service platform, networking components such as the VPC, subnets, route tables, and shared connectivity typically have a different lifecycle from applications. If each service creates its own network, configurations get duplicated, costs rise, and network policies can diverge. If the entire network and all services are combined into one large configuration block, a small change in one application can pull the whole platform into a complex deployment plan.

A common IaC organizational pattern is to separate the **shared network** into its own module or deployment configuration, then have each service deployment component receive network details through an input interface. This separation clarifies ownership, enables configuration reuse, and limits the blast radius of changes.

This lesson uses Terraform to illustrate a platform with a private network containing application subnets and an orders service running on servers inside that network. The example focuses on module partitioning, passing outputs, and choosing state boundaries when multiple services share a network.

## 1. Why Separate Shared Networking from Services?

Suppose a system has three components: an orders service, a payments service, and a notifications service. These services run in the same VPC, use private subnets, and follow shared routing and access-control policies.

Networking has a relatively stable lifecycle. Adding a new service usually does not require recreating the VPC. Meanwhile, each service can be deployed frequently, scaled, or rolled back independently.

If networking and applications are defined repeatedly in each service directory, the team can run into these problems:

- Each service builds VPCs, subnets, and network rules slightly differently.
- Changing a CIDR, DNS, or network policy requires updating multiple places.
- It is unclear which team owns shared network resources.
- An application change can accidentally affect another service's network.
- Change plans and state become hard to read when the management scope is too wide.

Separating shared networking from service deployment components gives each part a clear responsibility:

| Component | Primary responsibility | Example resources |
|---|---|---|
| Shared network | Create and manage shared connectivity foundation | VPC, subnets, route tables, NAT gateway, VPC endpoints |
| Service component | Deploy application workloads and service-specific config | EC2, ECS service, application security group, autoscaling |
| Edge or access component | Control inbound traffic to the system | Load balancer, listener, WAF, DNS |
| Observability component | Collect logs, metrics, and alerts | Log groups, dashboards, alarms |

Exact boundaries depend on the organization's architecture and ownership. For instance, a load balancer might belong to the platform team if shared, or to the service team if dedicated to a single application.

## 2. Designing a Reusable Code Structure

The repository can be organized with the following layout:

```text
infrastructure/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── application/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
├── live/
│   ├── shared-network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── orders/
│   │   ├── main.tf
│   │   └── variables.tf
│   └── payments/
│       ├── main.tf
│       └── variables.tf
└── README.md
```

The `modules/` directory holds reusable definitions. The `live/` directory holds root configurations (root modules) for each concrete deployment scope.

In this example:

- `modules/network` describes how to create the VPC and private subnets.
- `modules/application` describes how to deploy a workload into an existing network.
- `live/shared-network` calls the network module to provision the shared network.
- `live/orders` calls the application module and passes the network details required by the orders service.
- `live/payments` can reuse the application module or a specialized service module with inputs for the payments service.

A module is a unit for packaging code and interfaces. Creating a module does not automatically create an independent state or access boundary. State boundaries depend on the root module, backend, and deployment workflow the team selects.

## 3. Building the Shared Network Module

The network module should accept parameters that vary by environment, such as the VPC CIDR, availability zones, and CIDRs for private subnets. The module exports the values other components need without forcing services to know its internal details.

### 3.1. Module Inputs

File `modules/network/variables.tf`:

```hcl
variable "name" {
  description = "Network identifier name"
  type        = string
}

variable "vpc_cidr" {
  description = "VPC CIDR"
  type        = string
}

variable "availability_zones" {
  description = "List of Availability Zones"
  type        = list(string)
}

variable "private_subnet_cidrs" {
  description = "CIDRs for private subnets"
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_cidrs) == length(var.availability_zones)
    error_message = "Each Availability Zone must have exactly one private subnet CIDR."
  }
}
```

These variables define the module's input contract. Callers must supply complete details, and validation prevents mismatches between the number of subnet CIDRs and availability zones.

### 3.2. Creating the VPC and Subnets

File `modules/network/main.tf`:

```hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name      = var.name
    ManagedBy = "Terraform"
    Component = "network"
  }
}

resource "aws_subnet" "private" {
  count = length(var.private_subnet_cidrs)

  vpc_id            = aws_vpc.main.id
  cidr_block        = var.private_subnet_cidrs[count.index]
  availability_zone = var.availability_zones[count.index]

  map_public_ip_on_launch = false

  tags = {
    Name      = "${var.name}-private-${count.index + 1}"
    ManagedBy = "Terraform"
    Component = "network"
    Tier      = "private"
  }
}
```

Subnets reference `aws_vpc.main.id`, so Terraform automatically infers that the VPC must be created before the subnets. No explicit `depends_on` is needed for this relationship.

This is a simplified resource example. Production networks also need route tables, NAT gateways or VPC endpoints, DNS, flow logs, load balancer subnets, and appropriate security policies. Those components should be added according to the system's connectivity requirements and threat model.

### 3.3. Exporting Network Information

File `modules/network/outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID of the shared VPC"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "List of private subnet IDs"
  value       = aws_subnet.private[*].id
}

output "vpc_cidr" {
  description = "VPC CIDR"
  value       = aws_vpc.main.cidr_block
}
```

Outputs form the module's output interface. Service components only need the VPC ID and list of subnet IDs; they do not need direct access to internal resource names like `aws_vpc.main` or how subnets are created.

## 4. Building the Service Deployment Module

The application module receives network details through input variables. It is responsible for creating service-specific resources and attaching them to the existing network.

### 4.1. Application Module Inputs

File `modules/application/variables.tf`:

```hcl
variable "service_name" {
  description = "Service name"
  type        = string
}

variable "vpc_id" {
  description = "ID of the target VPC"
  type        = string
}

variable "private_subnet_ids" {
  description = "Private subnets permitted for deployment"
  type        = list(string)

  validation {
    condition     = length(var.private_subnet_ids) > 0
    error_message = "At least one private subnet is required."
  }
}

variable "load_balancer_security_group_id" {
  description = "Load balancer security group allowed to call the application"
  type        = string
}

variable "app_port" {
  description = "Application port"
  type        = number
  default     = 8080
}

variable "ami_id" {
  description = "Approved AMI"
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.small"
}
```

The module receives `vpc_id`, `private_subnet_ids`, and the load balancer security group. As a result, the module does not have to create a VPC itself or discover subnets by name. The caller decides which network the service deploys into.

### 4.2. Creating Service-Specific Resources

File `modules/application/main.tf`:

```hcl
resource "aws_security_group" "app" {
  name        = "${var.service_name}-app"
  description = "Allow application traffic from the approved load balancer"
  vpc_id      = var.vpc_id

  ingress {
    description     = "Application traffic from load balancer"
    from_port       = var.app_port
    to_port         = var.app_port
    protocol        = "tcp"
    security_groups = [var.load_balancer_security_group_id]
  }

  tags = {
    Name      = "${var.service_name}-app"
    ManagedBy = "Terraform"
    Component = "application"
  }
}

resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.private_subnet_ids[0]
  vpc_security_group_ids = [aws_security_group.app.id]

  tags = {
    Name      = "${var.service_name}-app"
    ManagedBy = "Terraform"
    Service   = var.service_name
  }
}
```

The application security group accepts traffic only from the load balancer security group on the application port. The instance is created in a private subnet and uses the security group managed by the service module itself.

This example picks the first element of the subnet list for illustration. Real systems can distribute multiple instances across multiple subnets or use Auto Scaling, ECS, or EKS for high availability. Egress rules, routes, endpoints, OS patching, and IAM permissions must also be designed for the application; these are omitted to focus on module boundaries.

### 4.3. Exporting Service Information

File `modules/application/outputs.tf`:

```hcl
output "instance_id" {
  description = "ID of the application instance"
  value       = aws_instance.app.id
}

output "security_group_id" {
  description = "Application security group"
  value       = aws_security_group.app.id
}
```

The application module exports information other systems might need, such as the instance ID or security group. Avoid exporting secrets or unnecessary data.

## 5. Composing Modules in a Root Module

If the network and service are managed within the same deployment scope, a root module can invoke both modules and pass network outputs as inputs to the service.

File `live/orders/main.tf`:

```hcl
module "network" {
  source = "../../modules/network"

  name                = "orders-staging"
  vpc_cidr            = "10.40.0.0/16"
  availability_zones  = ["ap-southeast-1a", "ap-southeast-1b"]
  private_subnet_cidrs = ["10.40.1.0/24", "10.40.2.0/24"]
}

module "orders_application" {
  source = "../../modules/application"

  service_name                    = "orders"
  vpc_id                           = module.network.vpc_id
  private_subnet_ids               = module.network.private_subnet_ids
  load_balancer_security_group_id  = var.load_balancer_security_group_id
  app_port                         = 8080
  ami_id                           = var.ami_id
  instance_type                    = "t3.small"
}
```

References to `module.network.vpc_id` and `module.network.private_subnet_ids` create implicit dependencies. Terraform knows the application module needs outputs from the network module and processes the network before creating dependent resources.

Conceptual graph:

```mermaid
flowchart TD
    ROOT["Root module: orders"]
    NET["Module network"]
    APP["Module orders_application"]
    VPC["VPC and private subnets"]
    SERVICE["Security group and EC2 for orders"]
    ROOT --> NET
    ROOT --> APP
    NET --> VPC
    APP --> SERVICE
    VPC -. "outputs: vpc_id, subnet_ids" .-> APP
```

This composition approach is simple and works well when the network and service have close deployment lifecycles, share an owner, or need a single unified change plan. However, all resources in the root module are typically managed in one state. When a network is shared by many independent services, a shared state can widen the permission scope and blast radius of each deployment.

## 6. When Networking and Services Have Independent States

In a platform with multiple teams or services, networking is usually managed by the platform team. The network can be deployed once via its own root module, while each service has its own root module and state.

Example:

```text
live/
├── shared-network/
│   └── terraform.tf
├── orders/
│   └── terraform.tf
└── payments/
    └── terraform.tf
```

Each directory is a root module with its own state backend:

| Root module | Owning team | State | Lifecycle |
|---|---|---|---|
| `shared-network` | Platform | `shared/network/terraform.tfstate` | Controlled, infrequent changes |
| `orders` | Orders team | `services/orders/terraform.tfstate` | Follows service release schedule |
| `payments` | Payments team | `services/payments/terraform.tfstate` | Follows service release schedule |

When state is separated, service root modules must obtain network details through a published interface. Options include remote state, Parameter Store, a service catalog, or an internal registry mechanism.

### 6.1. Sharing Outputs via Remote State

Example of a service root module reading outputs from the network state:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = var.network_state_bucket
    key    = "shared/network/terraform.tfstate"
    region = var.state_region
  }
}

module "orders_application" {
  source = "../../modules/application"

  service_name                   = "orders"
  vpc_id                          = data.terraform_remote_state.network.outputs.vpc_id
  private_subnet_ids              = data.terraform_remote_state.network.outputs.private_subnet_ids
  load_balancer_security_group_id = var.load_balancer_security_group_id
  app_port                        = 8080
  ami_id                          = var.ami_id
}
```

Remote state lets the service root module read outputs published by the network root module. Backend access and read permissions must be configured separately, and the pipeline must know the exact bucket, key, and environment.

An important security point: read access to remote state typically means the ability to read the entire state file in the backend, not just the referenced outputs. Therefore, do not grant network state read permissions to teams that should not view other data inside that state. If stricter access boundaries are needed, publish only the required values via AWS Systems Manager Parameter Store, a registry, or an internal API with least-privilege read access.

### 6.2. Publishing Information via Parameter Store

Another option is for the network configuration to write shared identifiers into Parameter Store. For example, after the VPC and subnets are created, the network configuration can publish:

- `/platform/network/staging/vpc-id`
- `/platform/network/staging/private-subnet-ids`

Service root modules read these parameters using data sources. This lets teams grant read permissions solely to the required parameters rather than the entire state file. Names, formats, versioning, and update workflows must be agreed upon; when subnets or the VPC change, the network team must maintain the published interface.

Whether using remote state or Parameter Store, teams must clarify who owns the outputs, how changes are announced, and when new values take effect. Dependent services should not guess resource IDs or access the network team's internal state outside granted scopes.

## 7. How Module, Root Module, and State Boundaries Differ

These three concepts are often confused:

| Concept | Role | What it does not guarantee by itself |
|---|---|---|
| Module | Packages code, input variables, and outputs for reuse | Does not automatically create an isolated state or permission boundary |
| Root module | Entry point of a Terraform run | Does not necessarily map 1:1 to a service or team |
| State/backend | Tracks resources managed by a configuration scope | Does not define module architecture or business permissions |

One repository can hold many modules yet have only one root module and one state. Conversely, the same module can be called from multiple root modules, each managing a separate deployment in an independent state.

Splitting state is beneficial when networking and services have different owners, permissions, and lifecycles. However, multiple states increase coordination demands: teams must manage interface versions, compatible change ordering, output read permissions, and procedures when a foundational component needs updates.

Do not split state just to have more directories. Choose boundaries based on ownership, change frequency, blast radius, and security needs.

## 8. Managing Interface Changes Between Networking and Services

Outputs of the network module are a contract consumed by services. Renaming an output, removing a subnet, or changing data formats can break service root modules.

When changing the interface, the platform team should:

1. Identify which services currently consume existing outputs.
2. Assess compatibility of the new output with existing root modules.
3. If needed, publish the new output alongside the old output during a transition period.
4. Update and deploy each service according to plan.
5. Remove the old output only after consumers have migrated.
6. Record module versions or output contracts so service teams know which interface they rely on.

Similarly, the service module should declare clear inputs, validate values, and avoid depending on internal details of the network module. For instance, a service needs `private_subnet_ids`, not knowledge of whether subnets were created with `count`, `for_each`, or specific resource names.

## 9. CI/CD Workflows for Shared Networking and Services

Once state and lifecycles are separated, each root module can have its own pipeline. The network pipeline runs when network code or inputs change; a service pipeline runs when the service module or configuration changes.

A reference workflow:

```mermaid
flowchart TD
    A["Module or config change"] --> B["Pull request"]
    B --> C["Format, validate, and test"]
    C --> D["Generate plan for target root module"]
    D --> E["Review scope and dependencies"]
    E --> F["Approve per environment"]
    F --> G["Apply to corresponding state"]
    G --> H["Publish or read outputs"]
    H --> I["Verify service post-deployment"]
```

For shared network changes, evaluate the impact on every consumer. The network may need to be deployed first, new outputs verified, and only then dependent services deployed. For a single service's changes, its pipeline should only hold permissions to update the state and resources within that service's scope.

Key principles:

- Separate write permissions for network state and service states.
- Use dedicated roles per root module or environment.
- Review network plans as foundational changes with wide blast radius.
- Protect remote state and published outputs.
- Pin shared module versions or reference tested commits/tags.
- Do not deploy services when the network interface is not ready or incompatible.
- Monitor drift and record out-of-band network changes made outside IaC.

## 10. Common Mistakes When Separating Shared Configurations

- **Duplicating network code per service:** produces many nearly identical copies that are hard to keep consistent.
- **Stuffing everything into one huge module:** makes the interface complex, hard to test, and hard to change independently.
- **Confusing modules with state:** creating a separate module does not automatically isolate permissions or lifecycles.
- **Exposing too much information:** unnecessary outputs widen the access surface, especially when using remote state.
- **Consumers depending on internal details:** referencing internal resource names directly or assuming how subnets are created makes refactoring difficult.
- **Not versioning interfaces:** output changes can break deployments across multiple services.
- **Splitting state without coordination processes:** changing the network before services are ready can cause outages or connectivity failures.
- **Granting overly broad state read permissions:** consumers only need a few outputs yet gain read access to the entire state.
- **Using `depends_on` instead of interfaces:** explicit dependencies do not pass data and cannot replace exposing a VPC ID or subnet ID.

## Conclusion

Separating shared networking from service deployment components keeps IaC code well-structured, reduces duplication, and limits the blast radius of changes. The network module accepts inputs like CIDRs and Availability Zones, then exposes the VPC ID and subnet IDs through a stable interface. The service module consumes those values to deploy workloads without needing to know how the network was constructed. When the two parts have different owners or lifecycles, they can live in separate root modules and states, sharing data via remote state or a least-privilege registry. Good design balances reusability, independence, state security, and change coordination workflows between the platform and services.
