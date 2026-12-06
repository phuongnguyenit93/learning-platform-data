# Modeling Networks, Subnets, Routes, and Deployment Zones with Resources

## 1. From Network Diagrams to Terraform Resources

Network infrastructure determines which resources can communicate with each other, which paths traffic takes, and which geographical scope services are deployed in. When modeling with Terraform, each network component is represented by a provider resource or data source: virtual network, subnet, route table, route, gateway, network interface, security rule, and the associations between them.

A sound network configuration must express both structure and dependency relationships. Simply creating a VPC/VNet and subnets is not enough; you need to specify which deployment zone a subnet belongs to, which route table applies, which gateway is used, and which access policies protect the traffic.

In this lesson, concrete examples use AWS VPC to illustrate resource names. Similar concepts exist in Azure Virtual Network, subnet, route table, and Network Security Group; and in Google Cloud VPC network, subnet, and route. Resource names, semantics, and provider dependency constraints must be verified against the documentation of the provider you are using.

## 2. Basic Network Components

| Component | Role | Example AWS Terraform resource |
| --- | --- | --- |
| Virtual network | Logical network boundary within a cloud scope | `aws_vpc` |
| Subnet | IP address segment within a deployment zone | `aws_subnet` |
| Route table | Rule set selecting the next hop for traffic | `aws_route_table` |
| Route | A route to a specific CIDR or prefix | `aws_route` |
| Route table association | Associates a subnet with a route table | `aws_route_table_association` |
| Internet gateway | Connects a VPC to the Internet according to routes and policies | `aws_internet_gateway` |
| NAT gateway | Allows private subnets to initiate outbound connections by design | `aws_nat_gateway` |
| Security group | Stateful firewall attached to a network interface/resource | `aws_security_group` |
| Network ACL | Stateless filter at the subnet level | `aws_network_acl` |
| VPC endpoint | Connects to supported services without traversing the Internet gateway/NAT over public paths | `aws_vpc_endpoint` |

Not all providers use the same model. When designing shared modules, keep the interface aligned with network concepts and separate implementations per provider if semantics differ significantly.

## 3. Designing the Diagram Before Writing HCL

Before creating resources, define data flows and network boundaries. A reference diagram for a workload with public and private subnets across two Availability Zones:

```mermaid
flowchart TB
  Internet((Internet)) --> IGW[Internet Gateway]
  IGW --> PublicRT[Public Route Table]
  PublicRT --> PubA[Public Subnet AZ-A]
  PublicRT --> PubB[Public Subnet AZ-B]
  PubA --> NAT_A[NAT Gateway AZ-A]
  PubB --> NAT_B[NAT Gateway AZ-B]
  NAT_A --> PrivateRT_A[Private Route Table AZ-A]
  NAT_B --> PrivateRT_B[Private Route Table AZ-B]
  PrivateRT_A --> PrivA[Private Subnet AZ-A]
  PrivateRT_B --> PrivB[Private Subnet AZ-B]
  PrivA --> AppA[Application AZ-A]
  PrivB --> AppB[Application AZ-B]
```

This diagram is only a pattern. Not every system needs a NAT Gateway per AZ; the choice depends on availability requirements, cost, traffic volume, and egress architecture. What matters is that a private subnet does not receive a direct default route to an Internet gateway if the goal is to prevent workloads from receiving direct Internet connections.

Define at a minimum:

- The virtual network CIDR and how subnets are partitioned.
- How many deployment zones are needed and how zones are selected.
- Which subnets are public, private, or isolated.
- Route tables and next hops for each subnet type.
- Required ingress/egress flows.
- Firewall/security group/NACL rules.
- Connectivity to other networks such as peering, VPN, transit gateway, or private endpoints.
- How DNS, IPv6, and IP addressing are managed if the workload requires them.

## 4. CIDR and IP Address Planning

CIDR defines an IP address range by prefix length. For example, `10.40.0.0/16` is a large IPv4 range that can be divided into smaller subnets such as `/20`, `/24`, or `/26`.

Example partitioning of a VPC:

| Scope | Example CIDR | Purpose |
| --- | --- | --- |
| VPC | `10.40.0.0/16` | Total address space |
| Public subnet AZ-A | `10.40.0.0/24` | Load balancer/NAT or approved public components |
| Public subnet AZ-B | `10.40.1.0/24` | Public components in another AZ |
| Private app AZ-A | `10.40.16.0/20` | Application workload |
| Private app AZ-B | `10.40.32.0/20` | Application workload |
| Isolated data AZ-A | `10.40.64.0/24` | Database or services that do not need Internet egress |
| Isolated data AZ-B | `10.40.65.0/24` | Data workload in another AZ |

The ranges above are illustrative only. You must verify they do not overlap with on-premises, VPN, peered VPC/VNet, container networks, or organizational CIDRs. If you plan to connect multiple environments, reserve address space in advance to avoid having to change CIDRs after workloads are already running.

A few notes:

- A smaller prefix (for example `/16`) contains more addresses than a larger prefix (for example `/24`).
- Do not use the same CIDR for two networks that need to route directly to each other.
- Leave space for subnet expansion, endpoints, and management services.
- Clarify IPv4, IPv6, or dual-stack from the start.
- Some cloud providers reserve several addresses in each subnet; the number of usable IPs may be fewer than the total addresses in the CIDR.

## 5. Declaring the Provider and Virtual Network

Minimal example with the AWS provider:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  description = "Region where the network is deployed"
  type        = string
}

variable "vpc_cidr" {
  description = "IPv4 CIDR of the VPC"
  type        = string
  default     = "10.40.0.0/16"
}

resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "platform-main"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

The example assumes the `environment` variable is declared elsewhere in the root module. In real code, declare complete input variables, validations, and defaults according to the module's contract.

The virtual network is the foundational resource that subnets, gateways, and route tables will reference. Use the reference `aws_vpc.main.id` instead of hardcoding a VPC ID so Terraform builds the dependency graph.

## 6. Deliberate Availability Zone Selection

Subnets are typically placed in a specific Availability Zone (AZ). You should select AZs from provider data rather than assuming every account has the same set of AZs or the same AZ name mapping.

Example fetching the list of available AZs:

```hcl
data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  selected_azs = slice(
    data.aws_availability_zones.available.names,
    0,
    min(2, length(data.aws_availability_zones.available.names))
  )
}
```

The example selects up to two AZs. For production environments, verify the minimum number of AZs beforehand and fail explicitly if there are not enough rather than silently deploying to fewer AZs than designed.

An AZ name such as `us-east-1a` may map to different physical zones across accounts. When physical location consistency across multiple accounts is required, consider AZ IDs according to provider capabilities and network sharing design.

## 7. Creating Subnets from a Configuration Map

With multiple subnets, use `for_each` to declare them by stable keys instead of manually repeating resource blocks:

```hcl
variable "subnets" {
  description = "Map of subnets by logical name"
  type = map(object({
    cidr_block        = string
    availability_zone = string
    public            = bool
  }))
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id                  = aws_vpc.main.id
  cidr_block              = each.value.cidr_block
  availability_zone       = each.value.availability_zone
  map_public_ip_on_launch = each.value.public

  tags = {
    Name = each.key
    Tier = each.value.public ? "public" : "private"
  }
}
```

Example input:

```hcl
subnets = {
  public_a = {
    cidr_block        = "10.40.0.0/24"
    availability_zone = "ap-southeast-1a"
    public            = true
  }
  private_app_a = {
    cidr_block        = "10.40.16.0/20"
    availability_zone = "ap-southeast-1a"
    public            = false
  }
}
```

`for_each` creates resource addresses keyed by name such as `aws_subnet.this["public_a"]`. Stable keys ensure that changing map order does not alter instance addresses the way index-dependent `count` does.

Do not infer that a subnet is public solely from `map_public_ip_on_launch`. A subnet only has an Internet path when its route table and gateway are properly configured; auto-assigning public IPs does not replace routes or security policies.

## 8. Associating Subnets with Route Tables

A route table determines the next hop for packets leaving a subnet. A subnet uses the VPC's default main route table if it has no explicit association. In a clear architecture, create separate route tables for groups of subnets with different routing policies.

Example creating a route table for public subnets:

```hcl
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "platform-public"
  }
}

resource "aws_route_table_association" "public" {
  for_each = {
    for name, subnet in var.subnets : name => subnet
    if subnet.public
  }

  subnet_id      = aws_subnet.this[each.key].id
  route_table_id = aws_route_table.public.id
}
```

The association uses `for_each` to attach only subnets with `public = true`. Private subnets need their own route tables or associations matching the system's egress model.

Do not associate the same subnet with multiple route tables. In AWS, a subnet has one direct route table association at a time; a route table can serve multiple subnets if they share the same routing policy.

## 9. Internet Gateway and Public Routes

Public subnets typically need a default route to an Internet gateway. First create the gateway and attach it to the VPC:

```hcl
resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "platform-igw"
  }
}

resource "aws_route" "public_internet" {
  route_table_id         = aws_route_table.public.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.main.id
}
```

Referencing `aws_internet_gateway.main.id` creates an implicit dependency between the route and the gateway. Terraform understands the route requires the gateway to be created first.

A route to `0.0.0.0/0` is only one part of the path. For resources to receive Internet connections, you also need public addresses or appropriate mapping mechanisms, permitting security groups/NACLs, listening services, and other network conditions.

Do not create public routes for every subnet by default. Only subnets that require public ingress/egress should be associated with a route table that has an Internet gateway default route.

## 10. NAT Gateway for Private Subnets

Private subnets often need to initiate outbound connections to the Internet to download packages or call public APIs, without accepting direct inbound connections from the Internet. A NAT gateway can provide an egress path according to the cloud architecture.

Example of a NAT gateway in a public subnet:

```hcl
resource "aws_eip" "nat_a" {
  domain = "vpc"
}

resource "aws_nat_gateway" "az_a" {
  allocation_id = aws_eip.nat_a.id
  subnet_id     = aws_subnet.this["public_a"].id

  depends_on = [aws_internet_gateway.main]
}

resource "aws_route_table" "private_a" {
  vpc_id = aws_vpc.main.id
}

resource "aws_route" "private_a_egress" {
  route_table_id         = aws_route_table.private_a.id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.az_a.id
}
```

In the example, `depends_on` makes explicit that the NAT gateway requires the Internet gateway attachment to finish before creation. Dependencies via references already express relationships with the EIP and subnet; additional explicit dependencies should only be used when an execution relationship cannot be expressed via attribute references.

NAT gateways incur hourly and data-processing costs. If a single NAT gateway serves multiple AZs, traffic may cross AZs, increasing cost and creating cross-AZ dependency. Production environments often consider per-AZ NAT gateways to improve fault tolerance and keep traffic zonal, weighed against cost and availability requirements.

## 11. Route Tables for Private and Isolated Subnets

Not every private subnet needs a default route through NAT. They can be divided into:

- **Private application subnet:** workloads do not receive Internet inbound traffic but need controlled egress via NAT, proxy, or firewall.
- **Isolated data subnet:** databases or data systems do not need an Internet route; they only accept connections from permitted subnets/apps.
- **Private service subnet:** accesses cloud services via VPC endpoints/private endpoints instead of public Internet egress.

Example isolated route table retaining only the VPC's default local routes:

```hcl
resource "aws_route_table" "isolated_data" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "platform-isolated-data"
  }
}

resource "aws_route_table_association" "isolated_data" {
  for_each = {
    for name, subnet in var.subnets : name => subnet
    if startswith(name, "isolated_data_")
  }

  subnet_id      = aws_subnet.this[each.key].id
  route_table_id = aws_route_table.isolated_data.id
}
```

The example uses a key prefix for illustration. For shared modules, declare an explicit `tier` or `route_table_group` attribute rather than relying on naming conventions.

## 12. Security Groups and Network ACLs

Route tables determine paths; security groups and Network ACLs decide which traffic is permitted across protection boundaries.

| Characteristic | Security group | Network ACL |
| --- | --- | --- |
| Scope | Attached to network interface/resource | Applied at subnet level |
| Statefulness | Stateful | Stateless |
| Rules | Allow rules; responses are allowed based on connection state | Separate ordered inbound and outbound rules |
| Used for | Workload-level access control | Additional subnet-level filtering layer |
| Ownership | Usually tied to application/resource group | Usually tied to network zone |

Example security group allowing HTTPS only from an internal CIDR:

```hcl
resource "aws_security_group" "app" {
  name        = "platform-app"
  description = "Allow HTTPS from approved internal range"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "HTTPS from internal network"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.40.0.0/16"]
  }

  egress {
    description = "Restricted application egress"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.40.0.0/16"]
  }
}
```

The example only illustrates a narrow policy; real applications may need DNS, database ports, endpoints, or egress to other services. Avoid `0.0.0.0/0` rules for all ports without clear justification and approval.

With Network ACLs, remember that stateless rules must allow both outbound and return directions, including appropriate ephemeral ports. Do not use a NACL as a replacement for security groups; the two layers have different roles and semantics.

## 13. Using VPC Endpoints / Private Endpoints

Endpoints can help workloads access cloud services over a private network, reducing reliance on NAT/Internet gateways and constraining network paths. In AWS, there are gateway endpoints and interface endpoints for supported services.

Example gateway endpoint for S3:

```hcl
resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.main.id
  service_name      = "com.amazonaws.${var.aws_region}.s3"
  vpc_endpoint_type = "Gateway"

  route_table_ids = [
    aws_route_table.private_a.id,
  ]
}
```

Endpoint policies and service resource policies still need to be configured appropriately. An endpoint does not automatically grant data access; IAM and service policies still govern which principals are permitted to operate.

With interface endpoints, choose appropriate subnets, security groups, and DNS settings. Hourly/traffic costs and service limits must be considered during design.

## 14. Representing Multiple Deployment Zones with for_each

When a module needs to create subnets across multiple AZs, use a configuration map to link CIDRs with AZs and subnet tiers:

```hcl
variable "network_subnets" {
  type = map(object({
    cidr_block = string
    az_name    = string
    tier       = string
  }))

  validation {
    condition = alltrue([
      for subnet in values(var.network_subnets) :
      contains(["public", "private", "isolated"], subnet.tier)
    ])
    error_message = "tier must be public, private, or isolated."
  }
}

resource "aws_subnet" "network" {
  for_each = var.network_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.az_name

  tags = {
    Name = each.key
    Tier = each.value.tier
  }
}
```

This example uses `for_each` to create stable addresses such as `aws_subnet.network["private_app_a"]`. Validation enforces allowed tier values, though it does not replace checking for CIDR overlaps or verifying that an AZ actually exists; those conditions must be checked using appropriate tools or data sources.

If subnets need to be spread across AZs, route tables and associations can be created using comprehensions based on `tier`. Keep logical keys stable so changing a CIDR or AZ does not unnecessarily make Terraform treat the resource as a different instance.

## 15. Dependency Graph and Network Creation Order

Terraform builds a dependency graph from references between resources. For example:

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.16.0/20"
}

resource "aws_route_table" "app" {
  vpc_id = aws_vpc.main.id
}

resource "aws_route_table_association" "app" {
  subnet_id      = aws_subnet.app.id
  route_table_id = aws_route_table.app.id
}
```

Terraform knows the subnet and route table depend on the VPC, and the association depends on both the subnet and route table. There is no need to add `depends_on` when references already express the full dependency.

Only use `depends_on` when there is a real dependency that Terraform cannot infer from expressions—for example, a resource must wait for an attachment or policy to finish even though it does not directly use its output. Adding `depends_on` broadly can reduce graph parallelism, make plans harder to read, and create unnecessary ordering constraints.

## 16. Multiple Regions or Multiple Cloud Accounts

When deploying networks across multiple regions or accounts, provider aliases clearly identify where resources are created:

```hcl
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "secondary"
  region = var.secondary_region
}

resource "aws_vpc" "primary" {
  cidr_block = "10.50.0.0/16"
}

resource "aws_vpc" "secondary" {
  provider   = aws.secondary
  cidr_block = "10.60.0.0/16"
}
```

A provider alias selects a provider configuration; it does not create account isolation on its own. When using multiple accounts, credentials and assume-role settings must be configured explicitly; do not rely on region names or workspaces to enforce permissions.

For child modules, pass provider aliases via the `providers` map and declare `configuration_aliases` in the module if the module needs to receive aliases. Document clearly which region/account each module instance targets.

## 17. Validating CIDR and Deployment Zone Inputs

Input validation helps catch certain errors before making API calls:

```hcl
variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR of the VPC"

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}

variable "availability_zones" {
  type        = set(string)
  description = "AZs used for deployment"

  validation {
    condition     = length(var.availability_zones) >= 2
    error_message = "At least two AZs are required for a multi-zone configuration."
  }
}
```

The validations above check CIDR syntax and input AZ count. They do not prove that subnets do not overlap, do not exceed the parent CIDR, or that the AZs exist in the account/region. Additional checks are needed in module design, tests, or appropriate policies.

## 18. Network Changes and Lifecycle

Changing CIDRs, routes, gateways, or subnets can directly impact connectivity. Some attributes cannot be modified in place and may force resource replacement. Before applying, read the plan to identify:

- Which resources are created, updated, replaced, or destroyed.
- Which subnets might be replaced and which workloads are running in them.
- Which routes change default paths or next hops.
- Which gateways are removed and which services depend on them.
- Which security rules widen or narrow traffic flows.
- Whether there is risk of connectivity disruption, IP changes, or loss of administrative access.

Do not treat a CIDR change as a simple text edit. Network migrations typically require creating new subnets, moving workloads, updating routes/DNS/firewalls, verifying traffic, and only then removing old subnets.

For resources that must be preserved during migration, use a phased rollout and appropriate state workflow. Do not add `create_before_destroy` mechanically if two resources cannot coexist due to CIDR, name, or cloud limits.

## 19. Post-Deployment Verification

After applying, verify both Terraform state and actual network behavior:

- Subnets reside in the correct VPC/VNet and AZ.
- CIDRs do not overlap and usable IP counts meet requirements.
- Route table associations match the intended subnets.
- Default routes point to the expected gateway/next hop.
- NAT/endpoints operate according to egress policies.
- Security groups/NACLs/firewalls allow the expected flows.
- DNS resolution and IPv6 work if configured.
- Workloads across AZs can communicate as designed.
- No unintended public access paths exist.
- Cloud audit logs and flow logs are enabled as required.

`terraform plan` can detect certain drift on state-managed resources, but it does not replace end-to-end connectivity checks, cloud flow logs, or account-wide inventory. Combine connectivity testing, policy checks, and post-deployment traffic observation.

## 20. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Subnet CIDR overlap | Subnets cannot be created or do not route properly | Plan overall CIDRs and check overlap before apply |
| Assuming AZ names match across accounts | Workloads are not in the desired physical zones | Use AZ IDs when cross-account alignment is needed |
| Enabling public IP alone and calling a subnet public | Missing suitable routes or gateway | Check route tables, gateways, and policies together |
| Attaching an Internet default route to all subnets | Larger attack surface and uncontrolled egress | Separate public/private/isolated route tables |
| One NAT gateway serving all AZs without evaluation | Cross-AZ traffic, cost, and AZ dependency | Evaluate per-AZ NAT, cost, and availability requirements |
| Using `depends_on` everywhere | Unnecessary graph serialization | Use direct references; add explicit dependencies only when needed |
| Using count indexes for frequently changing networks | Reordering can shift resource addresses | Use `for_each` with stable keys |
| Relying solely on NACLs | Misses workload-level security policy and return paths | Combine security groups and NACLs by role |
| Assuming VPC endpoints grant permissions | Requests still fail IAM/resource policies or open wrong access | Review endpoint policies, IAM, and service policies |
| Changing CIDRs directly in production | Can force replacement and outage | Plan phased migration |

## 21. Terraform Network Design Checklist

- [ ] VPC/VNet CIDRs do not overlap with networks that need to connect.
- [ ] Diagram exists covering subnets, tiers, AZs/regions, and traffic flows.
- [ ] Public, private, and isolated subnets have clear purposes.
- [ ] Each subnet is associated with the right route table.
- [ ] Gateways and next hops match ingress/egress flows.
- [ ] NAT/endpoints are chosen based on cost, availability, and network requirements.
- [ ] Security groups, NACLs/firewalls, and IAM policies are reviewed.
- [ ] `for_each` keys are stable and input validations are meaningful.
- [ ] Provider aliases specify region/account when deploying across multiple locations.
- [ ] Dependency graph relies on resource references; `depends_on` is used only when necessary.
- [ ] Plan is reviewed for replacements, destroys, and network path changes.
- [ ] Connectivity tests and actual cloud checks are run after apply.
- [ ] Logging/flow monitoring and owners exist for each network zone.
- [ ] Migration/rollback plan exists when changing CIDRs or routes.

## 22. Conclusion

Terraform models network infrastructure using resources with clear relationships: virtual networks, subnets, route tables, routes, gateways, endpoints, and security controls. Start from a network diagram and CIDR plan, then represent subnets by AZ/tier using structured inputs and `for_each` with stable keys. Route tables and gateways must accurately reflect ingress/egress paths; security groups and NACLs protect traffic at different scopes.

Resource references let Terraform construct the dependency graph automatically, while `depends_on` should only be added when execution order cannot be inferred from attributes. When deploying across multiple regions or accounts, use provider aliases and clearly scoped identities. Before applying, review replacement/destroy impacts and network path changes; after applying, verify routes, security, DNS, and actual connectivity. Modeling these relationships properly makes network infrastructure reproducible, scalable, and controllable through change.
