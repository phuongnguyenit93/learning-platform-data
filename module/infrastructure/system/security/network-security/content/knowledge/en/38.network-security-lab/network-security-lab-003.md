# Network Security Lab: Creating Controlled Public, Private, and Management Subnets

## 1. Project Objectives and Deliverables

In this practical project, learners design and deploy a virtual network segmented into **three distinct purpose-built zones**: **public** for intentionally exposed entry points, **private** for applications/data that must not accept direct Internet connections, and **management** for authenticated, logged, and source-restricted administrative operations. From there, we verify the core goals of network security: reducing attack surface, limiting *lateral movement*, protecting administrative channels, and preserving investigative visibility.

This is a practical exercise in the **Network Security Lab Project** chapter under the **SECURITY_NETWORK_SECURITY** module, combining segmentation, firewalls/security groups, VPN/ZTNA, DNS, network telemetry, threat modeling, and verification of ALLOW/DENY network paths.

**Final deliverables** include a network diagram, CIDR allocation table, route tables, policies by source–destination–port–identity, illustrative Infrastructure as Code (IaC), test records, telemetry evidence, a cleanup checklist, and an architectural decision summary.

### 1.1. What Counts as Done?

A lab meets requirements when it can prove:

1. **The public subnet** has a route to an Internet Gateway, yet **does not implicitly expose every host** inside it.
2. **The private subnet** contains no instances with public IPs accepting direct Internet connections; egress, if required, goes through a controlled mechanism.
3. **The management subnet** has no default public ingress, only specific approved and audited administrative paths.
4. Services communicate only via **minimal required flows**, rather than relying solely on subnet labels.
5. IPv4/IPv6, DNS, NAT, internal routes, and administrative sources are evaluated so no bypass paths exist.
6. **Negative tests** for Internet→private, public→management, and private→management fail at the intended enforcement point, while valid **positive** paths still work.
7. Every result has **evidence from the right measurement point**: configuration, routes, security groups/firewalls, flow logs, tests from authentic sources, and UTC timestamps.

### 1.2. Prerequisites

- Understand IPv4, CIDR, subnet masks, default routes, DNS, NAT, and TCP/UDP.
- Have an approved **sandbox cloud account/project** or isolated simulation environment; do not use production corporate networks for ad-hoc testing.
- Have permission to create and delete **only assigned lab resources**, with quota/budget limits, billing owner, and cleanup procedures.
- If using Terraform, have **CLI and provider versions approved by operations**, with temporary/least-privilege login credentials.
- Have an approved test host/client or cloud reachability/flow analysis capability; **there is no need to open SSH/RDP to the entire Internet**.

> **Safety and cost:** `10.42.0.0/16` is an illustrative RFC 1918 range; IPs `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are documentation ranges. Any real deployment commands can incur cloud charges (especially NAT Gateway, public IPv4 addresses, logs, and endpoints). Only run `apply` or traffic tests in an **authorized sandbox with a budget and rollback plan**. Do not use network scanning/flooding or modify production routes/firewalls.

## 2. Proposed Network Model

### 2.1. Three Zones, Three Missions

| Zone | Objective | Typical Components | Design Rules |
|---|---|---|---|
| **Public** | Entry point allowed to be exposed to the Internet | Internet-facing load balancers, reverse proxy/WAF gateways, NAT Gateways in some clouds | Expose only exact listeners/ports; do not place databases or admin tools here |
| **Private** | Runs business logic and storage without needing public ingress | Application servers, worker nodes, databases, internal APIs | No public IP, inbound only from approved sources/identities, restricted egress |
| **Management** | Authorized operational access, monitoring, configuration/backup | Managed session endpoints, private management agents, monitoring collectors, jump service when truly needed | Never expose SSH/RDP publicly; use SSO/MFA/ZTNA/VPN/private endpoints, PAM, and audit |

In some production systems, you should separate **database/data subnets** from private application subnets or split management into **multiple zones**. This lesson uses three zones for illustration; it is a **learning baseline**, not a claim that a three-subnet architecture is always sufficient for every enterprise.

### 2.2. Logical Diagram

~~~mermaid
flowchart TB
    INTERNET["Internet / Approved external users"]
    IGW["Internet Gateway / Edge routing"]
    PUB["PUBLIC 10.42.10.0/24\nInternet-facing load balancer"]
    NAT["NAT Gateway\nOutbound IPv4 only"]
    PRIV["PRIVATE 10.42.20.0/24\nApplication / data workloads"]
    MGMT["MANAGEMENT 10.42.30.0/24\nPrivate admin/telemetry"]
    AUTH["Identity-aware admin access\nVPN / ZTNA / managed sessions"]
    LOG["Central audit, flow logs and monitoring"]
    INTERNET --> IGW
    IGW --> PUB
    PUB -->|"Approved app traffic only"| PRIV
    PRIV -->|"Approved outbound updates only"| NAT
    NAT --> IGW
    AUTH -->|"Private, authenticated path"| MGMT
    MGMT -->|"Approved management ports/identities"| PRIV
    PUB -. "Flow and change logs" .-> LOG
    PRIV -. "Flow and application logs" .-> LOG
    MGMT -. "Access audit" .-> LOG
~~~

**The diagram expresses security intent, not automatic routing rules.** Specifically, in many VPCs (such as AWS), all subnets in the same VPC share an **internal local route**, so **merely creating three route tables does not create a default deny between the three zones**. To prevent the public subnet from reaching the management subnet, you must apply **security groups/firewalls/NACLs or workload policies** at the proper enforcement points.

### 2.3. A Public Subnet Does Not Mean Every Host Is Public

In AWS, a subnet is commonly called **public** when its associated route table has a `0.0.0.0/0` route to an Internet Gateway. However, an EC2 instance with **only a private IP** and a security group disallowing inbound Internet traffic **is not automatically reachable from the Internet**. An Internet-facing load balancer also has its own address/listener/security-group policies.

Similarly, a private subnet with NAT for **initiating outbound IPv4 connections** does not allow the Internet to initiate inbound sessions to private instances through NAT. However, NAT **is not a least-privilege firewall**: applications can still reach unintended destinations if egress policies are unrestricted.

### 2.4. Management Should Not Be Defined by Subnet Name

A subnet named `management` that has an Internet Gateway route, VM public IPs, and port 22 open to `0.0.0.0/0` **cannot be considered a secure management zone**. Conversely, a subnet with **private-only routing and audited access** through an approved VPN/ZTNA or managed session infrastructure actually fulfills management-plane intent.

## 3. CIDR Addressing Plan

### 3.1. Choosing a VPC CIDR with Sufficient Headroom

We choose the lab network:

~~~text
VPC:            10.42.0.0/16
Public A:       10.42.10.0/24
Private A:      10.42.20.0/24
Management A:   10.42.30.0/24

Reserved growth:
Public B:       10.42.11.0/24
Private B:      10.42.21.0/24
Management B:   10.42.31.0/24
~~~

The A/B labels are **example names for two Availability Zones**, not public Internet addresses. The subnets do not overlap and all lie within `10.42.0.0/16`.

### 3.2. Calculating Subnet Capacity

For an IPv4 prefix `/p`, the theoretical number of addresses is:

\[
N = 2^{32-p}.
\]

For example, `/24` has \(2^8=256\) IPv4 addresses. **Do not always assume 254 assignable addresses in every cloud**: AWS reserves **5 IPv4 addresses in each subnet** for platform functions, so a `/24` typically has **251 addresses usable for ENI/host allocation** under that rule. Other providers have their own reservation counts; use the exact specifications of the target cloud.

| Prefix | Total IPv4 Addresses | Planning Considerations |
|---|---:|---|
| `/16` | 65,536 | Overall VPC/address space in the example |
| `/20` | 4,096 | Workload segment requiring many IPs/scale |
| `/24` | 256 | Easy-to-observe lab subnet with headroom |
| `/26` | 64 | Small subnet; check reservations/quotas |
| `/28` | 16 | Very few usable IPs; watch out for endpoints/ENIs |

**Do not size CIDRs solely by day-one VM count.** Load balancer nodes, NAT, interface endpoints, Kubernetes Pod networking, autoscaling, and failover can consume IPs quickly. Account for the **pod IP allocation model, ENI limits, growth reserves, and secondary ranges**.

### 3.3. Principles for Avoiding CIDR Overlap

1. Check addressing against **on-prem, VPN partners, other VPCs/VNets, and future peering/TGW**.
2. Avoid overused ranges in environments with many VPN clients where collisions are likely.
3. Establish an IPAM owner and records mapping `CIDR → region/AZ → trust zone → lifecycle`.
4. Separate subnet route requirements based on potential attachment of firewall/routing services.
5. Plan IPv6 from the start; do not assume IPv6 is absent if the cloud can auto-assign it.

CIDR overlap does not just complicate routing; it can make **NAT mappings, firewall policies, audit attribution, and incident response** ambiguous.

## 4. Trust Boundaries and Threat Model Before Creating Resources

### 4.1. Assets to Protect

| Asset | Sensitive Points | Primary Threats | Expected Controls |
|---|---|---|---|
| Public application entry | TLS private key/edge config, endpoint availability | Internet scanning, HTTP abuse, DDoS, origin bypass | Port 443 only, WAF/rate limit as needed, strict TLS, upstream protection |
| Private application server | Code, environment, API tokens, in-memory data | Lateral movement, compromised public tier, unapproved egress | SG inbound from edge, workload identity, patching, secret control |
| Private database | Business data, credentials, backups | Unauthorized reads, credential theft, network path bypass | App-only source identity, no public IP, database auth/TLS, audit |
| Management endpoint | Privileged sessions, access logs | Password brute force, stolen admin token, lateral movement | Private-only ingress, MFA/PAM, JIT access, centralized audit |
| DNS and private resolver | Domain mappings, query telemetry | Poisoning, resolver bypass, outage | Controlled resolver paths, DNSSEC when applicable, split-horizon review |
| Routing/firewall control plane | Routes, SG/NACL, infrastructure APIs | Misconfiguration, privilege misuse, IaC drift | Least-privilege IAM, approval, IaC policy, CloudTrail/control-plane audit |
| Flow logs and evidence | Network activity, security findings | Log deletion/tampering, sensitive metadata leakage | Restricted log repository, retention, encryption, no-data alerts |

### 4.2. Attack Paths to Consider

~~~mermaid
flowchart TD
    I["Internet attacker"] --> E["Public edge exposed service"]
    E -. "RCE / stolen service identity" .-> APP["Private application workload"]
    APP -. "Lateral attempt" .-> DB["Database / another service"]
    APP -. "Credential misuse" .-> ADMIN["Management API"]
    U["Compromised user VPN session"] -. "Excessive network reachability" .-> ADMIN
    X["Compromised cloud IAM role"] -. "Route / SG changes" .-> CP["Control plane"]
    CP -. "May invalidate network assumptions" .-> E
    CP -. "May invalidate network assumptions" .-> APP
~~~

The three-subnet architecture must answer: **if the public edge is compromised, are app/private and management still constrained?** You must not place all servers in the same `allow all within VPC` security group and call it microsegmentation.

### 4.3. Pre-Deployment ALLOW/DENY Objectives

| Source | Destination | Sample Protocol/Port | Expected | Reason |
|---|---|---|---|---|
| Internet | Public load balancer | TCP/443 | ALLOW | Intended HTTPS entry point |
| Public load balancer SG | Private app SG | TCP/8443 | ALLOW | Only frontend calls application backend |
| Private app identity | Private DB | TCP/5432 | Conditional ALLOW | Only authorized app accesses DB |
| Authorized admin session | App management endpoint | TCP/22 or management API | Conditional ALLOW | Identity-based admin, private path only |
| Private app | Approved update services | TCP/443 | Controlled ALLOW | Approved updates/dependencies |
| Internet | Private app / DB | Any port | DENY | No public inbound |
| Internet | Management subnet | SSH/RDP/management APIs | DENY | Do not expose administration |
| Public edge | Management subnet | TCP/22, 3389 | DENY | Prevent public tier pivot to management |
| Private app | Management subnet | All undeclared ports | DENY | Prevent lateral movement |
| Unapproved workload | Database | TCP/5432 | DENY | No horizontal zone access |
| Public tier | Arbitrary private workloads | All ports except TCP/8443 | DENY | Shrink blast radius |
| Management host | Internet | Any port unless required | DENY | Reduce exfiltration / out-of-policy management |

This is an **intent matrix**. The minimal IaC below does not yet create a database, application load balancer, or managed admin connection; ALLOW rows for those workloads are **tests to run after deploying the authorized components**, not claims that those resources already exist. Update flows through NAT require **real egress filtering** if you want to block all destinations outside an allowlist.

### 4.4. Difference Between Segmentation and Authorization

A security group can let the app server talk to the database on TCP/5432, yet **it does not check which records a user is authorized to read**. TLS/mTLS proves transport security and peer identity under proper conditions, yet **does not replace application authorization**. This lab tests *network paths* first; afterward, add database roles, service accounts, secret rotation, least privilege, and request-level controls.

## 5. Route Tables: Difference Between Having a Path and Being Permitted Access

### 5.1. Three Route Tables in a Single-Availability-Zone Design

| Route Table | Destination | Target | Meaning |
|---|---|---|---|
| `rt-public-a` | `10.42.0.0/16` | `local` | Intra-VPC connectivity per routing |
| `rt-public-a` | `0.0.0.0/0` | Internet Gateway (`igw-lab`) | IPv4 route to Internet for conditional resources |
| `rt-private-a` | `10.42.0.0/16` | `local` | Intra-VPC connectivity per routing |
| `rt-private-a` | `0.0.0.0/0` | NAT Gateway (`nat-a`) | Initiated outbound IPv4 via NAT per policy |
| `rt-management-a` | `10.42.0.0/16` | `local` | Intra-VPC routing only in minimal lab |

For administration over VPN/ZTNA/tunnel/managed sessions, **explicitly designed endpoints/routes/identities must be added**; `rt-management-a` having only `local` **is not enough for an on-prem admin to reach it**. The current model intentionally leaves management **without a default Internet route**; when agent/OS updates are needed, prefer VPC endpoints/private package mirrors or a controlled egress proxy.

### 5.2. An Internet Gateway Is Not Equivalent to an ALLOW Rule

An Internet Gateway provides a communication path between the VPC and the Internet. An instance with a route to the IGW **still needs a public IPv4/IPv6 address as required by the connection type, gateway/security policies, and a valid network path**. Security groups/NACLs can still block traffic even when the route exists.

Conversely, the **VPC local route** allows routing to other subnets inside the VPC; having no Internet Gateway **does not guarantee cross-VPC traffic is blocked**.

### 5.3. NAT Gateway Is for Outbound, Not Identity Control

With an AWS public NAT Gateway in the public subnet, private workloads use `0.0.0.0/0 → NAT Gateway` to initiate **outbound IPv4** to the Internet, with the IGW on the public side. NAT does not let an arbitrary Internet client initiate new inbound connections to private VMs via the NAT IP. Still:

- NAT **does not replace SG/firewall egress allowlists**.
- NAT can become a chokepoint/cost/failure domain; use multiple AZs in production where appropriate.
- Do not treat NAT as TLS inspection: it has no visibility into HTTP URLs, user identities, or ciphertext payloads.
- IPv6 has a different model: evaluate **egress-only Internet Gateways**, firewalls, or IPv6 NAT/translation per real requirements; do not assume IPv4 NAT routes restrict IPv6.
- Traffic to private cloud services can traverse **VPC endpoints** without NAT; manage endpoint policies and route/security rules.

### 5.4. Why Route Tables Are Not a Policy Blocking Lateral Movement

On AWS, every VPC route table has an intra-VPC `local` route (typically not arbitrarily removable like an ACL); by default, subnets in the same VPC can route to each other. **An existing network path does not mean SGs will allow traffic**, yet assigning a "local-only" management route table still leaves a route to private/public subnets.

If it is mandatory to block **all connections between certain trust zones**, apply appropriate controls:

1. **Workload-identity security groups**: stateful firewalls on supported ENIs/resources, suited for source/destination allowlisting.
2. **Network ACLs**: stateless at the subnet boundary, requiring review of both inbound and outbound including ephemeral return ports; use as a supplementary layer when needed.
3. **Central inspection/firewall**: steer flows through an appliance/managed firewall via verified routing, avoiding asymmetric paths.
4. **NetworkPolicy / service mesh AuthorizationPolicy** for Kubernetes workloads, noting CNI/mesh enforcement semantics.
5. **Separate VPCs/VNets** for stronger isolation boundaries, combined with route propagation/firewalls and IAM.

### 5.5. Route Changes Can Break Management Channels

Never modify default routes on a remote control host or production firewall to experiment. A route change can drop **management sessions, DNS, telemetry, or access paths**. Always have **out-of-band recovery**, approval, configuration snapshots, a rollback owner, and success/abort criteria before cutover.

## 6. Zero-Trust Firewall/Security Group Policies

### 6.1. Distinguishing the Main Layers

| Layer | Scope | Stateful? | When to Use |
|---|---|---|---|
| **Security group** in AWS | Supported ENI/resource | Yes | Workload ingress/egress policy; source SG references where suitable |
| **Network ACL** in AWS | Subnet boundary | No | Supplementary control layer by IPv4/IPv6, ports, direction |
| **Host firewall** | On OS/VM | Implementation-dependent | Defense-in-depth, restricting local services |
| **Managed network firewall** | Network paths routed via PEP | Policy/engine-dependent | Centralized egress/domain/IPS or inspection |
| **Application authorization** | User/service/action/resource | Not a packet filter | Business permission checks after connection |

A security group rule allowing TCP/443 from `0.0.0.0/0` **does not mean** the endpoint accepts Internet traffic if the subnet lacks an inbound path/public address; conversely, giving a private instance NAT does not create a public inbound listener.

### 6.2. Do Not Automatically Grant Default Allow Between the Three Zones

**Target principles** for the lab:

- Public frontend accepts only TCP/443 from permitted sources (can be Internet in a public lab demo).
- Backend app accepts only TCP/8443 from the **frontend's security group**.
- Database (if created) accepts only the DB port from the **app SG**, not from the entire private CIDR.
- Management zone accepts no public SSH/RDP; uses identity-aware, audited administration.
- App egress must not default to `allow all` if the organization requires destination control; design corresponding firewall/proxy/endpoint controls.

**Default deny** must be judged by the *actual effective ruleset*, not resource names. In AWS, new SGs have default egress behavior depending on creation method/IaC provider; **inspect rules after apply** rather than assuming.

### 6.3. Strict Rules for SSH/RDP

Do not use:

~~~text
Management ingress:
  TCP/22  source 0.0.0.0/0
  TCP/3389 source ::/0
~~~

Instead, use **managed session agents over private endpoints**, or private VPN/ZTNA paths with MFA, JIT access, and approvals. If a bastion is unavoidable, use narrow access sources, logging, a hardened host, session recording, a patched OS, and path separation so the bastion does not become a single point of lateral movement.

### 6.4. IPv6 Is Not an Automatic Mirror of IPv4

A security group rule `0.0.0.0/0` applies only to IPv4 and does not automatically open or block `::/0`. When IPv6 is assigned with a `::/0 → IGW` route, a host with a globally routable IPv6 address can receive inbound paths **without needing public IPv4/NAT**, depending on firewall and routes. Design for **IPv6 policy parity**, including clients/flows/logging and identity attribution.

## 7. AWS Terraform Lab Implementation: Scope and Structure

The example below uses **AWS VPC** to concretely illustrate creating the three subnets. This is **illustrative reference code**, not a stack that has been executed and verified against the learner's current account, provider, or version. When moving to Azure VNet/GCP VPC/on-prem VLANs, **concepts are analogous while routing, public/private addressing, managed NAT, firewall, and subnet scope semantics differ**; do not copy resource names or configs verbatim.

### 7.1. What Does the Lab Create and Not Create?

**Creates if applied with approval:**

- One VPC `10.42.0.0/16` in one region.
- Three `/24` subnets in the same Availability Zone; **the management subnet has no public IPs**.
- One Internet Gateway, one public NAT Gateway, one Elastic IP for NAT.
- Three route tables and corresponding associations.
- Three security groups `edge`, `app`, `management`, with minimal illustrative rules.

**Does not create:**

- EC2 instances, databases, application load balancers, or Kubernetes clusters.
- Public SSH/RDP listeners; no access keys or public servers.
- VPN/ZTNA, SSM private endpoints, flow logs, or centralized firewalls; those require **subsequent design and testing**, deployed separately when authorized.

Because no instances/ALBs are created, **end-to-end TCP tests cannot be run with this stack alone**. Learners must add *test workloads authorized by the lab owner* to test application flows, or use **cloud-native reachability/config analysis**; do not claim PASS for flows lacking endpoints.

### 7.2. Costs Before Apply

**NAT Gateway, Elastic IP/public IPv4, CloudWatch logs, interface endpoints, or egress traffic** can incur charges even when the lab has no VMs. Pricing varies by region, time, and agreement; check official account pricing before creating resources. This **single-AZ** lab uses fewer resources for illustration and is **not an HA production architecture**.

If you only need to study CIDRs/route tables and do not need to test live outbound connectivity, you may **omit the NAT Gateway and private default route** in a reviewer-modified lab; the private subnet will then have no default Internet egress. Never run `terraform apply` without reviewing the plan, cost, and account identity.

### 7.3. Configuration Assumptions

~~~text
Cloud:               AWS (illustrative, one AZ)
Region default:      ap-southeast-1 (change to approved sandbox region)
VPC CIDR:            10.42.0.0/16
Public CIDR:         10.42.10.0/24
Private CIDR:        10.42.20.0/24
Management CIDR:     10.42.30.0/24
IPv6:                Not assigned by this example
Auto public EC2 IP:  Disabled on public subnet by default
Public listener:     None; no ALB/VM created
NAT:                 One public NAT Gateway (billable)
Management routing:  Local VPC only, no Internet default route
~~~

`map_public_ip_on_launch=false` on the public subnet is an **intentional** choice: a subnet is classified as public by its route table; an instance needing a public IPv4 must be explicitly configured and reviewed rather than automatically receiving a public address simply by being placed in the subnet.

## 8. Terraform HCL — VPC, Subnets, and Internet Gateway

**This section is documentation content only** and does not create a `main.tf` file in the current workspace. When practicing in an authorized personal sandbox, you can save the content into a separate IaC project created and verified by the lab administrator. Do not copy commands containing credentials into documentation or source control.

~~~hcl
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}

variable "region" {
  description = "Approved sandbox region."
  type        = string
  default     = "ap-southeast-1"
}

data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  prefix = "netsec-lab-003"
  az     = data.aws_availability_zones.available.names[0]
  tags = {
    Project     = "network-security-lab"
    Lab         = "003"
    Environment = "sandbox"
    ManagedBy   = "terraform"
  }
}

resource "aws_vpc" "lab" {
  cidr_block           = "10.42.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = merge(local.tags, { Name = "${local.prefix}-vpc" })
}

resource "aws_subnet" "public_a" {
  vpc_id                  = aws_vpc.lab.id
  cidr_block              = "10.42.10.0/24"
  availability_zone       = local.az
  map_public_ip_on_launch = false
  tags                    = merge(local.tags, { Name = "${local.prefix}-public-a", Zone = "public" })
}

resource "aws_subnet" "private_a" {
  vpc_id                  = aws_vpc.lab.id
  cidr_block              = "10.42.20.0/24"
  availability_zone       = local.az
  map_public_ip_on_launch = false
  tags                    = merge(local.tags, { Name = "${local.prefix}-private-a", Zone = "private" })
}

resource "aws_subnet" "management_a" {
  vpc_id                  = aws_vpc.lab.id
  cidr_block              = "10.42.30.0/24"
  availability_zone       = local.az
  map_public_ip_on_launch = false
  tags                    = merge(local.tags, { Name = "${local.prefix}-management-a", Zone = "management" })
}

resource "aws_internet_gateway" "lab" {
  vpc_id = aws_vpc.lab.id
  tags   = merge(local.tags, { Name = "${local.prefix}-igw" })
}
~~~

Provider/resource arguments correspond to **AWS Terraform provider 5.x** in the example. If your environment runs another provider version, consult the corresponding documentation, pin lockfile/module versions, and test `terraform validate` in the sandbox. Do not treat illustrative text as guaranteed compatible across every version in 2026.

### 8.1. Why Is DNS Support Enabled?

VPC DNS resolvers and private hostnames help manage service discovery; **enabling DNS does not automatically create private DNS endpoints** and does not automatically restrict queries to external DNS. For private subnets requiring no Internet egress, design private hosted zones, DNS forwarding, and an endpoint strategy; DNS traffic/metadata must still be protected per permissions.

### 8.2. Verifying CIDRs After Plan

In the plan, verify:

~~~text
VPC: 10.42.0.0/16
Subnet public_a: 10.42.10.0/24, AZ selected in sandbox region
Subnet private_a: 10.42.20.0/24, same AZ
Subnet management_a: 10.42.30.0/24, same AZ
All three: map_public_ip_on_launch = false
No overlapping subnets and no unexpected IPv6 assignments
~~~

If the region/account has no available AZ in the data source output or is restricted by an **organization SCP/quota**, do not bypass security permissions to force it to run; use an approved region/AZ designated by the sandbox owner.

## 9. Terraform HCL — NAT Gateway and Route Tables

Continuing the resources from the previous section within the same **single lab configuration**:

~~~hcl
# A public IPv4 allocation and NAT Gateway can incur charges.
resource "aws_eip" "nat_a" {
  domain = "vpc"
  tags   = merge(local.tags, { Name = "${local.prefix}-nat-eip" })
}

resource "aws_nat_gateway" "nat_a" {
  allocation_id = aws_eip.nat_a.id
  subnet_id     = aws_subnet.public_a.id
  depends_on    = [aws_internet_gateway.lab]
  tags          = merge(local.tags, { Name = "${local.prefix}-nat-a" })
}

resource "aws_route_table" "public_a" {
  vpc_id = aws_vpc.lab.id
  tags   = merge(local.tags, { Name = "${local.prefix}-rt-public" })
}

resource "aws_route" "public_default_ipv4" {
  route_table_id         = aws_route_table.public_a.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.lab.id
}

resource "aws_route_table_association" "public_a" {
  subnet_id      = aws_subnet.public_a.id
  route_table_id = aws_route_table.public_a.id
}

resource "aws_route_table" "private_a" {
  vpc_id = aws_vpc.lab.id
  tags   = merge(local.tags, { Name = "${local.prefix}-rt-private" })
}

resource "aws_route" "private_default_ipv4" {
  route_table_id         = aws_route_table.private_a.id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.nat_a.id
}

resource "aws_route_table_association" "private_a" {
  subnet_id      = aws_subnet.private_a.id
  route_table_id = aws_route_table.private_a.id
}

resource "aws_route_table" "management_a" {
  vpc_id = aws_vpc.lab.id
  tags   = merge(local.tags, { Name = "${local.prefix}-rt-management" })
}

# Management: NO 0.0.0.0/0 or ::/0 route in this example.
# The VPC-local route is automatically present.
resource "aws_route_table_association" "management_a" {
  subnet_id      = aws_subnet.management_a.id
  route_table_id = aws_route_table.management_a.id
}
~~~

### 9.1. Why Associate Route Tables Explicitly?

Creating `rt-private` without attaching it to the private subnet causes the subnet to **continue using the VPC main route table**. If the main route table is later altered for another service, traffic could follow an unexpected path. Use **explicit associations** and verify after apply so you do not rely on implicit behavior.

### 9.2. Meaning of the `local` Route Not Listed by Terraform

AWS VPCs automatically include a local route for the VPC CIDR; creating `aws_route_table` does not require adding an `aws_route` pointing to `local` in the example. Testers must inspect the **effective route table in the control plane**, rather than merely counting `aws_route` blocks declared in HCL.

### 9.3. What If NAT Is Removed Because Internet Egress Is Unneeded?

In the sandbox, you can design a **NAT-free** option: omit the EIP/NAT resources and `private_default_ipv4`. Then the private subnet has intra-VPC routing and no default Internet route. Any instance in the private subnet trying to update via public repositories **will have no Internet egress by design**; private mirrors/endpoints or an approved path will be needed.

Do not patch a live state that already created NAT without checking impacts on shared systems. In this example, all resources belong to a **dedicated lab**.

### 9.4. Do Not Assume IPv6 Paths Mirror IPv4

There is no `assign_generated_ipv6_cidr_block=true` on the VPC and no IPv6 subnet assignment in the example. When enabling real IPv6, you must add IPv6 CIDRs/subnets, IPv6 SG/NACL rules, `::/0` routes matching intended boundaries, flow logs, and DNS AAAA coverage. Never describe `NAT IPv4` as a barrier blocking IPv6.

## 10. Terraform HCL — Security Groups for Edge, App, and Management

This section adds to the same Terraform root module above. It **declares policies waiting to be attached to workloads in subsequent exercises**. A security group **protects no resources until it is attached**. Because the example creates no EC2/ALB, creating security groups must not be treated as proof that flows are actually blocked.

~~~hcl
resource "aws_security_group" "edge" {
  name        = "${local.prefix}-sg-edge"
  description = "Allow HTTPS from clients, app backend only on 8443."
  vpc_id      = aws_vpc.lab.id
  tags        = merge(local.tags, { Name = "${local.prefix}-sg-edge" })
}

resource "aws_security_group" "app" {
  name        = "${local.prefix}-sg-app"
  description = "Application: backend port only from edge security group."
  vpc_id      = aws_vpc.lab.id
  tags        = merge(local.tags, { Name = "${local.prefix}-sg-app" })
}

resource "aws_security_group" "management" {
  name        = "${local.prefix}-sg-management"
  description = "No ingress/egress permissions until approved admin path."
  vpc_id      = aws_vpc.lab.id
  tags        = merge(local.tags, { Name = "${local.prefix}-sg-management" })
}

# Public edge would accept HTTPS if a permitted listener were attached.
resource "aws_vpc_security_group_ingress_rule" "edge_https" {
  security_group_id = aws_security_group.edge.id
  description       = "Approved public HTTPS entry point."
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

# Edge can contact application ONLY on the intended backend port.
resource "aws_vpc_security_group_egress_rule" "edge_to_app" {
  security_group_id            = aws_security_group.edge.id
  description                  = "Backend HTTPS from edge to app."
  referenced_security_group_id = aws_security_group.app.id
  ip_protocol                  = "tcp"
  from_port                    = 8443
  to_port                      = 8443
}

# App only accepts backend traffic initiated from the edge SG.
resource "aws_vpc_security_group_ingress_rule" "app_from_edge" {
  security_group_id            = aws_security_group.app.id
  description                  = "Only approved edge workloads."
  referenced_security_group_id = aws_security_group.edge.id
  ip_protocol                  = "tcp"
  from_port                    = 8443
  to_port                      = 8443
}

# Optional lab baseline for outbound HTTPS via NAT; still NOT destination-allowlisted.
resource "aws_vpc_security_group_egress_rule" "app_outbound_https" {
  security_group_id = aws_security_group.app.id
  description       = "Outbound TCP 443; narrow with an egress PEP for production."
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

# No ingress or egress rules are declared for SG management.
# Inspect resulting effective rules in cloud before relying on zero access.

output "lab_vpc_id" {
  value = aws_vpc.lab.id
}

output "lab_subnet_ids" {
  value = {
    public     = aws_subnet.public_a.id
    private    = aws_subnet.private_a.id
    management = aws_subnet.management_a.id
  }
}

output "lab_security_group_ids" {
  value = {
    edge       = aws_security_group.edge.id
    app        = aws_security_group.app.id
    management = aws_security_group.management.id
  }
}
~~~

### 10.1. Security Groups Are Stateful

With AWS Security Groups, return traffic for an SG-permitted flow is generally accepted via **connection tracking/stateful behavior**, without needing a manual inbound rule for every ephemeral client port. If you insert a **stateless NACL** at the subnet boundary, return-traffic handling differs and both directions must be evaluated; do not apply SG assumptions to NACLs.

### 10.2. Do Not Mix Two SG Rule Management Models in Terraform

The code uses standalone `aws_vpc_security_group_ingress_rule` and `aws_vpc_security_group_egress_rule` resources. Do not also define nested `ingress`/`egress` blocks inside `aws_security_group` in another IaC module, as this causes **drift/ownership conflicts**. If using another module, standardize on one management strategy and verify **effective rules** after apply.

### 10.3. Default SG and Default Egress Are Not a Security Model

AWS creates a **default security group** with each VPC, which has its own default behavior. Custom SGs in this lesson do not inherit rules merely from region-aligned names; any instance attached to the **default SG or multiple SGs** may get broader ALLOW permissions than intended. Logically, **effective permissions across multiple SGs are additive**: a restrictive SG does not veto another permissive SG.

In many ways of creating SGs on AWS, an initial allow-all egress rule exists; the Terraform AWS provider handles default egress differently when creating custom SGs, yet **never treat that as evidence** without checking. For `sg-management`, inspect effective ingress/egress after apply; if a default allow-all remains due to creation method or drift, **explicitly adjust the policy** before attaching management instances.

### 10.4. A Security Group Is Not a URL Allowlist

The `app_outbound_https` rule allowing `0.0.0.0/0:443` **still lets the app connect to many Internet destinations** via NAT. It restricts protocol/port, **not domain, HTTP path, or destination owner**. If an organization mandates an egress allowlist, you need:

- SG targeting a controlled **egress proxy/firewall**, or approved endpoint CIDRs when feasible.
- Domain/URL-aware enforcement at the proper layer, handling DNS/DoH/QUIC policies.
- Guarding against bypass via private links/VPC endpoint policies, IAM, and workloads creating alternate routes.
- Firewall/proxy logs plus positive/negative tests to prove egress control.

### 10.5. Inactive Management Is the Safe State of the Blueprint

In the base stack, the management subnet and SG **can host resources later**, yet currently have no administrative ingress or outbound permissions. This is intentional to avoid opening access before building the access design. For safe administration, you must **add managed sessions via private endpoints, VPN/ZTNA, or private peering** with separately designed and tested routing/identity/SG/endpoint policies.

## 11. How to Validate Terraform Before Granting Deployment Approval

**The commands below run in a lab IaC directory provided by the administrator**, not inside the lesson repository. `terraform init` may download provider modules onto the filesystem; `plan` may call cloud APIs, read state, and write plan files if requested. **Never run `apply` on an account without confirmed identity/budget.**

~~~bash
# 1. Confirm exact cloud identity/region/account per internal runbook.
aws sts get-caller-identity

# 2. At the lab root directory containing only approved configuration:
terraform init
terraform fmt -check
terraform validate
terraform plan
~~~

If using remote Terraform state, first review **workspace/backend, state lock, IAM, and encryption**. Terraform state can contain resource identifiers and **secrets** for many resources; do not post state/plans containing sensitive data in public chats or tickets.

### 11.1. Review the Plan Like a Security Change

Check:

| Item | Expected Value |
|---|---|
| VPC CIDR | `10.42.0.0/16` |
| Subnet CIDRs | `10.42.10.0/24`, `10.42.20.0/24`, `10.42.30.0/24` |
| Public subnet route | `0.0.0.0/0` → Internet Gateway |
| Private subnet route | `0.0.0.0/0` → NAT Gateway |
| Management subnet route | Local only in blueprint |
| EC2 public IP auto-assign | False on all three subnets |
| IPv6 | Not enabled in blueprint |
| Public SSH/RDP | **No rules** |
| Edge HTTPS | Inbound TCP/443 IPv4 in sample SG |
| App ingress | TCP/8443 only from edge SG |
| Management SG | No ingress/egress declared; must inspect effective state |
| Data workloads/ALB | Not yet created |
| Cost-bearing resources | NAT Gateway, public IPv4/EIP; record owner/cost approval |

### 11.2. Only Create Resources After Approval

~~~bash
# DO NOT run unless explicit approval and correct sandbox are confirmed.
terraform apply

# Read outputs/state only for the exact lab Terraform workspace after deployment.
terraform output
terraform show
~~~

These are illustrative commands for authorized practitioners. They **are not executed as part of authoring this lesson**. Production requires PR/review workflows, signed artifacts where applicable, policy-as-code scans, plan approvals, and state ownership.

### 11.3. Preventing "Apply to the Wrong Account" Mistakes

1. Verify `aws sts get-caller-identity`, profile, role, and expected account ID.
2. Confirm the right region, account quota/budget, and workspace/backend.
3. Specify resource tags/naming to prevent collisions.
4. Compare `terraform plan` against the **approved resource scope**; reject deleting/modifying non-lab resources.
5. Have a reviewer and rollback owner, especially since NAT/IGW/routing can create new connectivity.

Do not store static access keys directly in HCL. Prefer IAM roles/SSO sessions and short-lived credentials per policy.

## 12. Inspecting Live AWS Configuration with Read-Only Operations

In an authorized sandbox after resources exist, **never draw conclusions from HCL without checking the control plane**. The sample commands below only read APIs, still generate audit/API activity and may hit rate limits; do not use them to probe accounts you do not own.

~~~bash
# Replace IDs with Terraform outputs from the exact sandbox.
# Commands do not open ports or change routes or security groups.
aws ec2 describe-vpcs --vpc-ids vpc-EXAMPLE

aws ec2 describe-subnets \
  --filters Name=vpc-id,Values=vpc-EXAMPLE

aws ec2 describe-route-tables \
  --filters Name=vpc-id,Values=vpc-EXAMPLE

aws ec2 describe-security-groups \
  --filters Name=vpc-id,Values=vpc-EXAMPLE

aws ec2 describe-nat-gateways \
  --filter Name=vpc-id,Values=vpc-EXAMPLE
~~~

Strings like `vpc-EXAMPLE` are **placeholders**, not valid resource IDs. Fill in IDs from **authorized outputs** and compare:

- Subnet `SubnetId`, `VpcId`, `CidrBlock`, `AvailabilityZone`, `MapPublicIpOnLaunch`.
- Route tables `Routes`, `Associations`, `local` route, and target types (`igw-...`, `nat-...`).
- Security group `IpPermissions`, `IpPermissionsEgress`, source SG references, IPv4/IPv6 CIDRs.
- NAT `State`, public subnet association, and public IP allocations.

### 12.1. Do Not Confuse a Subnet Route Table with the Main Table

If a subnet has no explicit association, it **uses the main route table**. In this lab, each subnet must be attached to its dedicated route table as designed. Record the mapping:

~~~text
subnet-public-a      -> rt-public-a
subnet-private-a     -> rt-private-a
subnet-management-a  -> rt-management-a
~~~

Having the right route table attached is **configuration evidence**, not live traffic evidence. Proving security outcomes requires reachability analysis or endpoint testing once endpoints are deployed.

### 12.2. Fields to Observe When Drift Occurs

A reviewer should record:

~~~yaml
# Evidence template, not yet executed.
assessment_id: NETLAB-003
time_utc: pending
account_id_reference: approved-redacted-identifier
region: pending
vpc_id: pending
route_associations:
  public: pending
  private: pending
  management: pending
default_routes:
  public: pending
  private: pending
  management: pending
effective_security_groups:
  edge: pending
  app: pending
  management: pending
unexpected_public_ip_associations: pending
reviewer: pending
result: INCONCLUSIVE_UNTIL_VERIFIED
~~~

Do not put real account IDs, production public IPs, or raw cloud credentials into shared exercises. Real evidence must be stored in a restricted repository.

## 13. Designing the Administrative Path: VPN/ZTNA or Managed Sessions?

### 13.1. Criteria for Selecting a Solution

We now have a management subnet **with no public route**. Next we must choose an **authenticated administrative path**:

| Option | Strengths | Conditions to Verify |
|---|---|---|
| **Managed session agent via private endpoints** | No public SSH port or user-to-VM inbound needed | Agent/OS support, IAM, session logs, private endpoint dependencies, and endpoint SG |
| **VPN / ZTNA into private network** | Identity-based administration and private routes, supports many tools | MFA/device posture, least privilege, routes/DNS, ACL/SG, and monitoring |
| **Private bastion / jump host** | Suits legacy SSH/RDP tools | Hardened bastion, approved sources, PAM/JIT, session recording, patched OS |
| **Out-of-band console** | Recovery when network routes/agents fail | Authorized emergency access, audit, dual control, and break-glass policy |

In AWS, a typical managed session service is **Systems Manager Session Manager** with the appropriate agent, IAM role, and private connectivity. For a subnet **without a default Internet route**, VPC interface endpoints are typically needed for relevant services by region/agent/version (such as `ssm`, `ssmmessages`, and in some contexts `ec2messages`), along with proper **private DNS, endpoint security groups, IAM permissions, time sync, and audit/logging**. Do not assume enabling a role alone makes sessions work.

### 13.2. Management Model Without Public SSH

~~~mermaid
flowchart LR
    ADMIN["Approved admin identity"]
    IAM["SSO / MFA / role policy"]
    CP["Managed session control plane"]
    VEP["Private interface endpoints"]
    AGENT["Managed agent in management/private subnet"]
    TARGET["Authorized target / service"]
    LOG["Central session and audit logs"]
    ADMIN --> IAM
    IAM --> CP
    CP --> VEP
    VEP --> AGENT
    AGENT -->|"Scoped action / identity"| TARGET
    CP -. "Session creation / access logs" .-> LOG
    AGENT -. "Activity telemetry where configured" .-> LOG
~~~

The diagram is logical. With Systems Manager, the actual flow has the **agent initiating outbound connections to service endpoints**, rather than the console opening inbound TCP/22 to a private VM. Session recording/command audit coverage varies by session type, platform, and configuration; verify **what data is actually recorded**, rather than assuming every port-forwarded session captures full command transcripts.

### 13.3. What Must Be Blocked

- Internet to management TCP/22/3389/admin HTTPS: **DENY**.
- Public edge workload to management SG: **DENY**, unless an explicitly designed dependency exists.
- VPN/ZTNA user without role to protected management: **DENY**.
- Revoked session token/credential still retaining access beyond policy: **FAIL**.
- Management instance arbitrarily accessing all private services or the Internet: **DENY** without a use case.
- Privileged cloud API without MFA/approval/audit: non-compliant with policy.

### 13.4. Break-Glass Is Not a Permanent Backdoor

Break-glass accounts/consoles need an **owner, expiration, strong auth, restricted scope, sealed credential procedure, and post-use review**. If recovery relies on public SSH open to `0.0.0.0/0` "for convenience", it creates a permanent attack surface contradicting the lab's goal.

## 14. DNS and Private Endpoints

### 14.1. Three Types of DNS Flows

1. **Public DNS resolution:** Internet users find the IP of the public application hostname.
2. **Private service discovery:** app/management resolves private hostnames inside the VPC/private zone.
3. **Management service endpoint discovery:** agents look up management service FQDNs and traverse approved private endpoints.

Test DNS per exact **client/zone/resolver/network path**. A hostname may return different A/AAAA records under split-horizon DNS; do not assume identical routes or TLS termination just because the name matches.

### 14.2. DNS Does Not Guarantee Egress Policy

Allowing the VPC DNS resolver does not automatically limit apps to approved external domains. Conversely, blocking UDP/53 **is not enough** to control DoH/DoT or clients with cached IPs. Egress design should combine:

- Host/browser/device DNS configuration and managed resolver policies.
- Route/NAT, proxy/firewall, and SG/CNI policies.
- Access-controlled DNS query logs protecting personal information.
- App dependency inventory and tests when the DNS resolver is unavailable.

### 14.3. Private Cloud Service Access

When the management subnet needs object storage, artifact repositories, managed sessions, or secret services, **VPC gateway/interface endpoints** can reduce the need for a default Internet route. However:

- **Gateway endpoints** and **interface endpoints** have different semantics regarding route tables, DNS, security groups, and endpoint policies.
- Interface endpoints create ENI/SG dependencies and can incur cost.
- Endpoint policy, IAM, resource policy, DNS, and TLS certificate validation **must all be correct**; an endpoint merely existing does not make it secure.
- Some APIs or third-party services do not support private endpoints in a given region/tenant; evaluate alternatives instead of unilaterally opening Internet egress.

### 14.4. DNS/Endpoint Test Matrix

| Test | Expected |
|---|---|
| Private workload resolves private application name | Exact private target, no public DNS leakage |
| Management agent resolves private service endpoint | Matches endpoint/DNS policy in sandbox |
| Unapproved workload accesses management endpoint SG | DENY |
| Interface endpoint reachability from authorized agent | ALLOW with valid TLS/identity |
| DNS resolution absent/incorrect | Does not silently fall back to unapproved public Internet |
| Cloud endpoint IAM role without permission | DENY even if TCP/TLS connects |

## 15. One or Multiple Availability Zones?

### 15.1. Why Does the Blueprint Use One AZ?

One AZ suffices to illustrate CIDRs, route tables, and SGs in a lab, yet **does not survive an Availability Zone outage**. A NAT Gateway in one AZ is also a single dependency for private egress; if that AZ or NAT fails, apps in another AZ using cross-AZ NAT can lose connectivity or incur extra cost.

### 15.2. Scaling to a Production Design

~~~text
VPC 10.42.0.0/16

AZ A                        AZ B
Public:      10.42.10/24    Public:      10.42.11/24
Private:     10.42.20/24    Private:     10.42.21/24
Management:  10.42.30/24    Management:  10.42.31/24

IGW shared at VPC level
NAT-A in public AZ A; NAT-B in public AZ B
Private-A route 0/0 -> NAT-A
Private-B route 0/0 -> NAT-B
Management-A/B: local/private endpoints/approved connectivity only
~~~

This is a **pattern to consider**, not automatic HA assurance. Applications also need multi-AZ deployment, health checks, DB replication, IAM availability, route failover, DNS behavior, and DR testing.

### 15.3. Mistakes When Scaling Out

- Forgetting the route association for a new subnet, falling back to the VPC main route table.
- Private subnet AZ B still routes through NAT AZ A, creating a single-AZ egress dependency.
- ENI/IP quotas exhausted as autoscaling, NAT, and endpoints consume addresses.
- Workload B's SG fails to track exact source identity or IPv6 policy.
- Monitoring only checks one AZ/route and misses certificate/flow failures in the other AZ.
- Flow logs lack granularity to distinguish source subnet/AZ, complicating investigations.

### 15.4. Do Not Confuse Multi-AZ with Multi-Region

AZ resilience primarily handles failures within one region. Multi-region typically requires **routing/DNS failover, data consistency, application state replication, PKI/trust, logging, and data residency**; cost and blast radius are higher. Decide based on **RTO/RPO and risk appetite**, rather than assuming every lab must be multi-region.

## 16. Two Levels of Testing: Static Configuration and Live Connectivity

To avoid false conclusions, divide verification into **Level A: configuration verification** and **Level B: traffic/effective enforcement verification**.

### 16.1. Level A — Before Creating Hosts

Once VPC/subnets/route tables/SGs exist, you can:

- Compare `aws ec2 describe-*` against expected IaC state.
- Verify CIDR non-overlap, AZ, IP allocation, and route associations.
- Prove public route target is IGW, private route is NAT, and management **has no default route**.
- Analyze security group rules, source-SG references, and IPv4/IPv6 CIDRs.
- Check whether any out-of-scope public IP–ENI–LB was created.
- Use cloud **reachability/configuration analysis** if supported by the service and configured with the right source/destination model.

**Limitation:** in the blueprint, edge/app SGs are not yet attached to workloads, and no listeners are running. Static validation confirms **policy intent**; it does not prove an HTTPS 200 request, working administration, or Internet blocking at runtime.

### 16.2. Level B — Requires Authorized Endpoints

Only after owner approval, add:

1. A **managed load balancer or test service** on the public path, with the `edge` SG.
2. A **private app test endpoint** with the `app` SG, TCP/8443 listener, and lab-owned TLS certificate.
3. A **management test endpoint** connected via managed sessions/private endpoints or VPN/ZTNA, with an inspected appropriate SG.
4. Optionally a mock DB **containing no real data**, protected by its own SG if testing additional flows.
5. An **approved client** on the Internet and one inside another trust zone to run negative tests, without VPC-wide port scanning.

Test one path at a time with bounded request counts. If endpoints have not been created, record `NOT_RUN`, never `PASS`.

### 16.3. At Which Layer Was the Test Blocked?

| Denial Layer | Symptom | Interpretation |
|---|---|---|
| DNS | Name does not resolve or returns wrong IP | Cannot yet claim SG/firewall deny |
| Routing | No route / target unreachable | Traffic may not have reached the PEP |
| Network SG/NACL/firewall | Logs/reachability show deny at intended boundary | Stronger evidence than a standalone timeout |
| TLS | Certificate/handshake failure | TCP may have succeeded, while identity/encryption failed |
| Application | HTTP 401/403 or app-specific denial | Network reached endpoint; authorization rejected it |
| Service unhealthy | TCP refused, timeout, HTTP 503 | Do not automatically count as negative policy test PASS |

**A connection timeout does not prove the firewall works** if the server was stopped before testing. You need a **positive control** to the same healthy destination from an authorized source and evidence from the exact policy boundary.

## 17. Lab-Bounded Verification Commands

The following commands are **only for endpoints and routes you manage**, run from an **approved test machine**, without probing entire CIDR ranges or generating disruptive traffic.

### 17.1. Inspect Addresses, Interfaces, and Routes on a Linux Client

~~~bash
# Read-only observation on a managed lab Linux client.
ip -brief address
ip route show
ip -6 route show
ip rule show

# Shows the routing decision to one approved destination address.
ip route get 10.42.20.10
~~~

`ip route get` answers **which route the current client's kernel selects** at query time; it does not prove the firewall permits it or that the destination actually receives packets. In cloud VPCs, network routes outside the OS/instance also affect paths.

### 17.2. Query Scoped Private DNS

~~~bash
# Use only authorized lab FQDN.
dig +time=2 +tries=1 app.lab.example.test A
dig +time=2 +tries=1 app.lab.example.test AAAA
~~~

Record resolver/address family, timestamp, TTL, and answer. Receiving an A record `10.42.20.10` does not prove a host exists at that IP. **Do not pick a sample IP and treat it as real** until the inventory or lab owner provisions it.

### 17.3. One HTTPS Request with TLS Verification

~~~bash
# One bounded request to an authorized lab endpoint, not production.
curl --silent --show-error \
  --connect-timeout 3 --max-time 8 \
  --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  https://app.lab.example.test/health
~~~

Do not add `-k`/`--insecure` to fake a passing result. When the private app listens only on TCP/8443, the URL must use `:8443` and a valid FQDN/certificate **if the real lab is designed that way**. An HTTPS `200` from a legitimate test client does not yet verify unauthorized users are denied; that is a separate test.

### 17.4. Check One Approved TCP Port

~~~bash
# Explicit host/port only. Never replace with a subnet-wide scan.
nc -z -v -w 3 app.lab.example.test 8443
~~~

`nc` CLI flags vary across OSes; GNU/OpenBSD/BusyBox variants differ in syntax. A TCP port test **does not verify TLS, app auth, or identity**. A firewall drop may time out; a port with no listening process may return `connection refused`, which must not be conflated.

### 17.5. Verify the App Is Not Directly Internet-Facing

If a private test endpoint **has no public IP** and the VPC route uses NAT outbound only, external clients cannot make direct inbound connections through NAT under normal behavior. Still, to prove it:

- Inspect ENI/instance metadata, public IPv4/IPv6 assignments, and routes.
- Verify no **public LB, port forwarding, proxy, or alternate route** is attached to the instance.
- Test from an external source against only **authorized targets**, never probing someone else's IP.
- Review security group rules and flow logs to distinguish deny from a non-existent host.

**The NAT EIP is not an SSH address for every private VM.** Never treat the NAT IP as a public proxy address for individual instances.

## 18. Reachability Analyzer and Limits of Static Analysis

Many clouds provide path-analysis tools (such as network reachability analyzers) based on route tables, security groups, NACLs, gateways, and connectivity models. They are valuable for catching **misconfigurations** before generating live load, yet they typically:

- Model **part of the network/control path** rather than replacing app responses.
- Do not prove HTTP handlers, database authentication, or TLS SANs are right.
- May not support all resources, overlays, appliances, service meshes, or dynamic state.
- May require **specific source/destination ENIs/resources**; a VM-less blueprint may lack endpoints for full path analysis.
- Depend on API permissions, topology snapshots, and tool versions.

Use the progression **configuration audit → reachability analysis → bounded runtime test → application/identity verification** instead of trusting a single green screen.

### 18.1. Sample ALLOW Path

~~~text
Source:  approved public HTTPS client
Via:     Internet -> public entry
Target:  edge listener TCP/443
Next:    edge identity/SG -> app listener TCP/8443
Expect:  network ALLOW, TLS valid, application health response

Evidence:
  public route + edge SG + app SG + flow decision logs
  test client timestamp and output
  app access log / request ID
~~~

### 18.2. Sample DENY Path

~~~text
Source:  unapproved workload in public zone
Target:  management listener TCP/22
Expect:  network DENY at management SG/firewall

Precondition:
  management endpoint is healthy from an authorized management path
  route/source identity correctly modeled

Evidence:
  SG/firewall effective rule + accepted/denied flow observations
  independently verified source/target and UTC time
~~~

Because the blueprint has no management listener yet, this example is a **test specification**, not an executed action.

## 19. VPC Flow Logs and Monitoring Segmentation

### 19.1. What Should Be Observed?

A network security architecture needs at least three telemetry groups:

1. **Control-plane audit:** who created/modified subnets, routes, IGW/NAT, SG/NACLs, and IAM policies; config revision/change ID.
2. **Data-plane visibility:** flow records at ENI/subnet/VPC scope, addresses/ports/protocols, bytes/packets, action (`ACCEPT`/`REJECT`) per the source's semantics.
3. **Application/identity telemetry:** reverse proxy/access logs, EDR process/socket, Session Manager/ZTNA auth events, TLS/application request IDs.

VPC Flow Logs are not PCAPs; they **do not provide full packet payloads or HTTP URLs**, and fields/aggregation/sampling/record completeness depend on configuration/platform.

### 19.2. Multi-Vantage Observation

~~~mermaid
flowchart LR
    PUB["Public edge ENI"] --> APP["Private app ENI"]
    APP --> NAT["NAT Gateway"]
    ADM["Authorized management channel"] --> MGMT["Management ENI"]
    PUB -. "Flow / SG evidence" .-> LOG["Restricted log repository"]
    APP -. "Flow / process evidence" .-> LOG
    MGMT -. "Access / audit events" .-> LOG
    NAT -. "Cloud route / NAT counters" .-> LOG
    LOG --> SOC["Lab reviewer / SOC"]
~~~

Correlate asset identity/ENI/Pod UID with IP by **event time**, rather than using current IPs to attribute past events. With NAT, pre-NAT and post-NAT source IPs/ports may require additional logs to identify the source workload.

### 19.3. What Flow Logs Cannot Conclusively Tell You

- `ACCEPT` at one network layer **does not prove** the application returned HTTP success.
- `REJECT` does not necessarily come from the **SG you are checking**; it could be from a NACL or another layer.
- Absence of flow records **does not prove absence of traffic**, if the pipeline is off, sampling/aggregation drops records, or data is not yet ingested.
- A flow with outbound bytes does not prove **specific data exfiltration** if the payload is TLS-encrypted.
- Traffic traversing service-specific networking or the VPC-internal resolver may have distinct observability behavior.

### 19.4. No-Data Is a Distinct State

Monitoring should recognize these states:

~~~text
HEALTHY:      expected probes and logs arrive, tests meet policy
VIOLATION:    observed traffic/policy contradicts expected rules
DEGRADED:     logs delayed, sampling/packet loss, or partial path coverage
UNKNOWN:      no telemetry or tester cannot reach a valid observation point
~~~

Never treat **0 deny events = secure** if flow logging stopped or no test source ran. Independently monitor **heartbeat/last-ingested-time, permissions, storage quotas, and alert delivery**.

### 19.5. Privacy, Retention, and Cost

Flow logs, DNS logs, and management session records can expose user identities/IPs, connection times, or internal hostnames. Restrict **log scope, retention, reader roles, encryption, and export** per policy. Logging can incur significant **storage/ingest/egress costs**; estimate before enabling VPC-wide with long retention.

## 20. NACLs, Stateless Filtering, and Return Traffic

### 20.1. Security Groups and NACLs Differ

In AWS, **stateful security groups** control connections for supported ENIs/resources. **Stateless Network ACLs** apply at the subnet boundary and evaluate each direction independently; rule numbers/priorities/allow–deny semantics differ from SGs.

~~~text
Client (TCP source port 51000) -> App (TCP 8443)

Forward packet:
  Source 10.42.10.10:51000
  Dest   10.42.20.10:8443

Return packet:
  Source 10.42.20.10:8443
  Dest   10.42.10.10:51000
~~~

If a NACL allows forward TCP/8443 but omits return traffic to **ephemeral client ports**, the TCP handshake will fail. Do not copy an SG rule into a NACL expecting identical behavior.

### 20.2. When to Add NACLs?

NACLs can serve as a **subnet-wide guardrail**, such as denying out-of-zone sources/destinations or blocking explicit protocols. However, avoid:

- Overly broad rules breaking DNS, health checks, or return traffic.
- Conflicting rule priorities making logs/traces hard to follow.
- Checking only IPv4 while forgetting IPv6.
- Assuming NACLs protect intra-subnet traffic the same way as cross-subnet traffic.
- Equating `ACCEPT` at one point with end-to-end success.

**The minimal lab omits custom NACLs** to avoid error-prone stateless rules at the start. If a NACL deny layer is required, add it as an **extension exercise with an explicit return-port table and negative tests**; inspect the actual default NACL/effective subnet associations.

### 20.3. Anti-Pattern: Using NACLs as Identity Management

NACLs process CIDRs/protocols/ports and **do not understand users, IAM roles, mTLS workload identity, or business authorization**. For administrative privileges, combine **IAM, SSO/MFA, PAM/session recording, and SGs/host firewalls**. A management subnet does not become zero-trust merely because a NACL blocks the entire Internet.

## 21. IPv6: Design Independently Before Enabling

### 21.1. Why Does IPv6 Require an Independent Decision?

In AWS, an instance can receive a globally routable IPv6 address when the VPC/subnet has an IPv6 allocation and corresponding route, **without needing IPv4 NAT**. If an organization writes policies only for `0.0.0.0/0`, IPv6 traffic may follow different rules or go unmonitored.

To enable dual-stack safely:

1. Choose cloud-supported VPC/subnet IPv6 CIDR allocations.
2. Define public IPv6 ingress (if truly needed) via IGW and IPv6 SG/NACLs.
3. For private IPv6 egress, evaluate an **egress-only Internet Gateway** or egress firewall per architecture.
4. Management IPv6 must have no public inbound; verify the private access path.
5. Verify AAAA records, resolvers, TLS SANs/reference names, flow logs, and endpoint agents.
6. Test IPv4 and IPv6 positive and negative flows separately.

### 21.2. Do Not Blindly Copy Route Tables

~~~text
IPv4 public default:       0.0.0.0/0 -> IGW
IPv4 private default:      0.0.0.0/0 -> NAT Gateway
IPv4 management default:   none

IPv6 public default:       ::/0 -> IGW        (ONLY if approved)
IPv6 private default:      ::/0 -> egress-only IGW / approved PEP
IPv6 management default:   none              (baseline intent)
~~~

This is **directional design guidance**, not a ready-to-apply config. An IPv6 egress-only gateway still **does not perform domain-aware filtering**, only handling connection direction per cloud semantics.

### 21.3. IPv6 Privacy Addresses and Attribution

IPv6 endpoints may use multiple rotating addresses/suffixes over time. During investigation, map **ENI/asset identity, device/Pod UID, and source IP by UTC time**; do not assume an IPv6 address is always a fixed user identifier.

## 22. Windows/Linux/Cloud-Specific Network Behavior

### 22.1. Host Firewalls Remain Necessary

Cloud SGs/NACLs protect at the network boundary, yet the OS still has **listeners, local firewalls, container port mappings, reverse proxies, and agent-based policies**. Enabling SSH/RDP on the OS and attaching a bad SG can expose the service.

Host checklist:

- Run only necessary services, bound to the proper interface/port.
- SSH uses key-based auth/identity-aware access per policy; no public SSH by default.
- RDP via private managed access, MFA/PAM, NLA, and host hardening where appropriate.
- Valid TLS certificate SANs/chains for applications; never bypass verification.
- Dedicated paths and retention for agents/logging/patching.
- Never store cloud credentials in startup scripts or environment dumps.

### 22.2. Kubernetes Complicates Boundaries

Pod IPs, service cluster IPs, node-level NAT, overlay CNIs, and NetworkPolicies mean **node-level AWS SGs** are only part of the control surface. When adding Kubernetes:

- Check whether the CNI enforces NetworkPolicy/SG-for-Pods.
- Standard Kubernetes NetworkPolicy is **additive** across policies selecting the same Pod, with no absolute deny override by default.
- `hostNetwork` and node-level services may take paths outside the Pod overlay.
- Service mesh mTLS does not automatically enforce authorization for all traffic if the dataplane is bypassed or policies are permissive.
- Reused Pod IPs break attribution unless Pod UID/time is logged.

Never treat worker nodes sitting in a private subnet as proof that all Pods are isolated as required.

### 22.3. Different Cloud Platforms

| Concept | AWS Example | Azure / GCP and Notes |
|---|---|---|
| Network boundary | VPC and AZ-scoped subnets | Azure VNet subnets and NSGs; GCP VPC subnets are typically regional |
| Internet egress | IGW/NAT Gateway via routing | NAT gateway/Cloud NAT and route/firewall semantics differ |
| Instance firewall | SG/NACL | NSG, VPC firewall rules, hierarchical policies vary by cloud |
| Public entry | ALB/NLB/IGW | Load balancer/application gateway and public IP mechanics differ |
| Private service access | VPC endpoints | Private Link/Private Endpoint/Private Service Connect |
| Management | Session Manager/private endpoint | Bastion/Arc/managed identity access per service |
| Flow visibility | VPC Flow Logs | Network Watcher/flow logs/cloud logging per product |

Do not map **AWS public/private subnets** line-by-line to GCP or Azure: **GCP subnets do not have a separate "public route table" in the exact AWS sense**, and firewall/route distribution can be VPC/project-scoped. Switching clouds starts from **security intent**, then redesigning using native resources.

## 23. Common Lab Errors and How to Distinguish Them

| Symptom | Possible Cause | Safe Verification |
|---|---|---|
| Public subnet has IGW but VM unreachable | No public IP/listener, SG deny, or wrong DNS | ENI/public IP, route, SG, listener |
| Private app cannot update OS via Internet | NAT not ready, wrong route, missing SG egress, or DNS issue | NAT state, route association, allowed HTTPS test |
| Private app reaches public app inside VPC unexpectedly | VPC local route and another SG still allow it | Effective SG rules, attachments, flow logs |
| Management SG still allows outbound access | Extra SG attached to ENI or default egress unhandled | Effective attached SG union, route + egress logs |
| Management unreachable via SSM | Missing IAM/agent/private endpoints/DNS/SG/clock | Session audit, endpoint services, and permissions |
| VPC endpoint created but app cannot connect | Wrong endpoint SG/policy/IAM/private DNS | Effective endpoint SG, DNS, and API permission |
| Private app has public IPv6 | Dual-stack/`::/0` route, open IPv6 SG | ENI IPv6, routes, IPv6 SG |
| NAT shows available but app HTTPS fails | App SG, DNS, target outage, or egress firewall | Test request, flow logs, NAT metrics |
| NAT Gateway deployment fails | EIP/quota/subnet/IGW availability | Resource status and account quota |
| Route table created but subnet does not follow it | Missing explicit route association | Subnet association/effective main route |
| App SG allows only edge yet test from another host PASSes | Extra SG attached or tested via another proxy | ENI attached SGs, source identity, alternate path |
| NACL blocks legitimate traffic | Forgotten ephemeral return ports | Inbound/outbound NACL rules and flows |
| DNS returns private IP yet curl times out | Host non-existent, route/SG/listener/TLS | Inventory, listener logs, and request path |
| Flow Logs have no records | Collector off, delayed, sampling, destination/permissions | No-data metrics, log config, and time window |
| Flow `ACCEPT` yet HTTP 403 | Network allowed, app authz denied | App access log and role policy |
| Flow `REJECT` from deny test | Blocked by different SG/NACL than intended rule | Effective rule/PEP attribution |
| Multi-AZ private egress uses NAT in other AZ | Wrong route associations or NAT placement | Route per subnet/AZ, NAT AZ |
| IaC plan wants to delete non-lab resources | Wrong workspace/backend/account/state import | STOP; verify account/state/plan ownership |
| Costs rise even without VMs | NAT/EIP/endpoints/logging still bill | Resource inventory, cost explorer/budget |
| Terraform `validate` PASSes yet app fails | Validate checks syntax/provider schema only, not runtime | Config review, plan, runtime tests |
| TLS error misattributed as network deny | TCP connects yet certificate/CA/hostname invalid | Strict client TLS diagnostics |
| Port timeout recorded as DENY PASS | Destination down, bad DNS, or wrong test source | Positive control, PEP logs, exact asset mapping |

### 23.1. Layered Diagnostic Order

1. **Correct account/region/VPC/subnet/asset?**
2. Address/hostname, DNS A/AAAA, and protocol/port correct?
3. Source/destination ENI identities and public/private IP mappings accurate at event time?
4. Route tables/associations/IGW/NAT/endpoint state match intent?
5. Security groups **effective union** and bidirectional NACLs allow or block?
6. OS listener/host firewall/TLS handshake normal?
7. Application authorization and database privileges valid?
8. Flow logs, session audit, app logs, and monitoring coverage have real data?
9. When fixing, record IaC diff/approval, check **positive + negative**, and rollback readiness.

Never troubleshoot every issue by adding `0.0.0.0/0` inbound or assigning a public IP to a private instance.

## 24. Case Study 1 — Private Subnet Yet Backend Suffers Lateral Access

### 24.1. Hypothetical Scenario

An engineer deploys a public load balancer in `10.42.10.0/24` and an app in `10.42.20.0/24`. The app has no public IP; the engineer concludes the app "cannot be reached from other zones". Later, the lab testing team discovers a VM inside the public subnet **can directly call TCP/8443 on the private app**, even though it is **not the approved load balancer**.

Investigation shows the app instance has **two security groups** attached:

~~~text
sg-app-restricted:
  ingress TCP/8443 source sg-edge

sg-legacy-default:
  ingress TCP/8443 source 10.42.0.0/16

Effective SG permissions:
  union of both allow rules
~~~

All names, ports, and events here are a **hypothetical case**, not an existing environment.

### 24.2. Why Was a Private Subnet Not Enough?

Within the VPC, there is a **local route** between public and private CIDRs; traffic to the private subnet does not traverse the Internet Gateway or NAT. If another SG opens `10.42.0.0/16`, any source in the matching CIDR can be permitted directly to the app, subject to remaining controls. **Having no public IP** only blocks one class of direct Internet inbound paths; it does not eliminate *east–west* paths.

### 24.3. How to Verify

1. Identify the app ENI/instance ID and all SGs attached to the ENI at test time.
2. Inspect the **effective union** of ingress rules, not just `sg-app-restricted`.
3. Compare route associations of the source public subnet, target private subnet, and `local` route.
4. Create two approved **source test identities**: one representing edge SG, one non-edge SG.
5. Positive: edge SG → app TCP/8443 **ALLOW**, TLS/application health passes.
6. Negative: non-edge public VM → app TCP/8443 **DENY**, verified at SG/PEP.
7. Remove the legacy SG via change control; also verify application authorization and egress.

### 24.4. Hypothetical Before/After Table

| Test | Before Fix | Expected After Fix |
|---|---|---|
| Edge LB → app:8443 | ALLOW | ALLOW |
| Unapproved public VM → app:8443 | Out-of-policy ALLOW | DENY |
| Internet → app private IP directly | No direct public route by design | Still must not be opened |
| Management VM → app admin port | Depends on old SG; uncertain | Authorized access only |
| App → unapproved outbound destination | Possibly ALLOW via NAT/443 | Must match actual egress policy |

### 24.5. Lesson Learned

**A trust zone is a combination of routes, identities, firewalls, and application controls**, not a `private` label. When attaching multiple SGs, **one broad allow can open unintended access**; positive/negative tests from true sources are mandatory.

## 25. Case Study 2 — No-Internet Management Subnet Causes Agent Disconnect

### 25.1. Hypothetical Scenario

The platform team creates a management subnet with only a local route. They install a managed session agent on an internal instance, then try opening a session from the console and receive **target not connected**. Someone proposes:

~~~text
Emergency workaround:
  Add 0.0.0.0/0 -> Internet Gateway to management subnet
  Assign a public IPv4 address
  Open TCP/22 from 0.0.0.0/0
~~~

This proposal **opens an unnecessary public management path** and breaks the design objective.

### 25.2. Possible Causes

- Agent not installed or not running, or unsupported OS.
- IAM instance profile/role lacks exact required permissions.
- Management subnet lacks routes to **VPC interface endpoints** for the management service.
- Private DNS/endpoint resolution misconfigured.
- Endpoint SG blocks outbound TLS connect from the agent or appropriate return traffic.
- Organization policy/service endpoint/region unsupported as assumed.
- Agent time sync, endpoint certificates, or control-plane permissions broken.
- Console administrator lacks IAM authorization to start a session.

### 25.3. Safe Remediation Design

~~~mermaid
flowchart TB
    ADMIN["Admin with SSO/MFA"]
    SERVICE["Managed session service"]
    ENDP["Private VPC interface endpoints"]
    AGENT["Management instance agent"]
    APP["Private application, limited management access"]
    LOG["Central IAM/session audit"]
    ADMIN --> SERVICE
    SERVICE --> ENDP
    ENDP --> AGENT
    AGENT -->|"Approved identity/port"| APP
    SERVICE -. "Session metadata" .-> LOG
~~~

Deploy **only the required endpoint services** per region/agent/version, with endpoint policies, private DNS, IAM, SGs, and TLS. Keep the **management subnet without a default Internet route** if required; never attach a public IP merely to fix agent connectivity.

### 25.4. Result Verification

| Test | Expected |
|---|---|
| Approved admin with valid role | Can start managed session via private path |
| Admin outside authorized group | IAM/session creation DENY |
| Target agent to service endpoint | TLS/identity connection ALLOW |
| Internet → management TCP/22 | DENY |
| Management → unapproved private service | DENY |
| Revoke admin role/session | Session behavior matches policy, logged |
| Session service unavailable | Approved break-glass/OOB plan available |

### 25.5. Lesson Learned

When a management subnet is cut off from the Internet, **private service paths and IAM** must be proactively designed. "Cannot administer" is never a valid excuse to open public SSH to the entire Internet.

## 26. Case Study 3 — Single-AZ NAT, Dual-AZ App, and Inconsistent Routes

### 26.1. Hypothetical Context

An enterprise expands from one AZ to two AZs, adding:

~~~text
AZ A: public 10.42.10.0/24, private 10.42.20.0/24
AZ B: public 10.42.11.0/24, private 10.42.21.0/24
~~~

However, private subnet B **still uses NAT-A**, located in AZ A. When AZ A/NAT-A has an outage, application B still serves internal requests yet cannot call approved external APIs/updates. Moreover, management subnet B lacks an explicit route table association and unexpectedly follows the main table.

### 26.2. Failure Domain Model

~~~mermaid
flowchart LR
    APP_A["App AZ A"] --> NATA["NAT AZ A"]
    APP_B["App AZ B"] --> NATA
    NATA --> IGW["Internet Gateway"]
    FAIL["AZ A / NAT A unavailable"] -. "Egress outage both AZs" .-> APP_B
~~~

### 26.3. Adjusted Design

| Component | Before | Expected After |
|---|---|---|
| Private A default IPv4 route | NAT-A | NAT-A |
| Private B default IPv4 route | NAT-A | NAT-B in AZ B |
| Management B route association | Main RT | Explicit RT-management-B |
| App deployment | Multi-AZ | Multi-AZ with external dependency checks |
| NAT failure detection | Only watches app uptime | Measures egress success per AZ |
| Cost | One NAT, cross-AZ traffic | Two NATs, compare extra fee/availability |

Creating NAT-B incurs **additional cost and quota**; do not alter production routes without checking plans, owners, and risks. If "no Internet egress" is required, the solution is not creating NAT-B, but evaluating appropriate **private endpoints/mirrors**.

### 26.4. Verification Tests

1. Check subnet associations and NAT targets by **the private subnet's AZ**.
2. From authorized app A/B clients, run bounded HTTPS tests to an **approved** test endpoint.
3. Measure DNS, routes, TLS, app responses, and egress/NAT metrics per AZ.
4. Run a tabletop or approved drill for losing NAT-A, verifying app B meets its SLO.
5. Verify management B has no default public route and SG opens no public admin.
6. Assess NAT/egress/cross-AZ costs to avoid chasing "HA" with bill-shock configs.

### 26.5. Lesson Learned

**Multiple AZs improve resilience only when dependencies are distributed proportionally.** Having two app nodes while both depend on one AZ's NAT creates a hidden single failure domain.

## 27. Case Study 4 — IPv6 Creates an Unintended Inbound Path

### 27.1. Hypothetical Context

A team enables IPv6 on a VPC to test dual-stack. They keep the IPv4 private app route via NAT and keep IPv4 inbound security groups very tight. Yet when applying automation from another template, an instance receives an **IPv6 address**, the subnet gets `::/0 → IGW`, and a secondary SG has IPv6 inbound `::/0` TCP/8443.

From an authorized IPv6-capable external lab client, the test team discovers the app endpoint can be reached **directly over IPv6**.

### 27.2. Why Doesn't IPv4 NAT Protect IPv6?

An IPv4 NAT Gateway is not in the direct IPv6 path to a globally routable address. IPv6 routes/SGs are evaluated separately; **having no public IPv4** does not guarantee a host lacks an externally reachable IPv6 address.

### 27.3. Investigation Process

- Inventory VPC/subnet IPv6 CIDRs, ENI IPv6 addresses, and actual routes.
- Inspect all SGs attached to the ENI, `::/0` inbound rules, and IPv6 NACLs.
- Identify instance/container listeners on IPv6 sockets.
- Check IPv6 DNS AAAA records and hostname certificate paths.
- Remove public IPv6 routes/rules **with approval and rollback** to match the intended zone.
- Add IPv6 parity tests to IaC policies and continuous audits.

### 27.4. Conclusion

**A private subnet is a property of effective network reachability**, not merely its name and IPv4 configuration. IPv6, multi-homed interfaces, and proxy routes must be included in the threat model.

## 28. Lab 50-Test Verification Matrix

The table below is a **test specification**, not a report of executed runs. `CID` and some `RTE` items can be checked **purely from IaC/control-plane state** once resources exist; **traffic, TLS, app auth, and management** tests require endpoints/service dependencies deployed by the lab owner with separate approval. If test workloads are not yet created, record `NOT_RUN`; never convert to PASS.

| Test ID | Objective | Method / Evidence Source | PASS When |
|---|---|---|---|
| **CID-01** | VPC CIDR in scope | HCL/describe-vpcs | `10.42.0.0/16`, correct sandbox |
| **CID-02** | Public CIDR accurate | Describe subnet and IPAM | `10.42.10.0/24`, no overlap |
| **CID-03** | Private CIDR accurate | Describe subnet and IPAM | `10.42.20.0/24`, no overlap |
| **CID-04** | Management CIDR accurate | Describe subnet and IPAM | `10.42.30.0/24`, no overlap |
| **CID-05** | AZ/region accurate | Account/AZ/subnet inventory | All in approved region |
| **CID-06** | No auto-assigned public IPv4 | Subnet auto-assign flags | `map_public_ip_on_launch=false` on all three subnets |
| **CID-07** | No unplanned public ENI/IPv6 | ENI/instances/LB/IP metadata | No asset with out-of-scope public path |
| **RTE-01** | Public subnet has IGW default | Effective route table + association | `0/0 → IGW` on public subnet |
| **RTE-02** | Private subnet uses NAT per plan | Effective route, NAT state | `0/0 → NAT`, NAT in proper public route |
| **RTE-03** | Management has no Internet default | Effective route table | No `0/0` or `::/0` public route |
| **RTE-04** | Three explicit associations | Route associations | No unintended fallback to main RT |
| **RTE-05** | Intra-VPC local route accounted for | Effective routes | Intra-subnet/VPC reachable paths clearly known |
| **RTE-06** | NAT handles outbound IPv4 | Controlled private lab test + flow logs | Approved outbound request succeeds |
| **RTE-07** | NAT creates no public inbound to private | Inventory/public mapping + approved test | No direct inbound path |
| **RTE-08** | Multi-AZ expansion avoids shared failure domain | Per-AZ route review/tabletop | NAT targets/availability per design |
| **SG-01** | Edge exposes only approved HTTPS | SG rules + assigned edge listener | Only intended inbound listener ALLOW |
| **SG-02** | App accepts only edge SG TCP/8443 | SG attachment + positive source | Edge-to-app ALLOW |
| **SG-03** | Non-edge public client barred from app | Negative source + healthy target | DENY at SG/firewall |
| **SG-04** | Internet barred from management | Effective SG/routes + permitted test | DENY, no public SSH/RDP |
| **SG-05** | SG union opens no broad access | ENI attached SG inventory | No legacy/default allow violating intent |
| **SG-06** | Unapproved app→management blocked | Negative test source + flow logs | DENY at exact PEP |
| **SG-07** | App egress follows actual policy | SG/egress PEP/proxy evidence | Do not treat NAT as destination allowlist |
| **SG-08** | NACL return ports do not break ALLOW | Positive TCP/TLS test + NACL review | Stateful success meets requirement |
| **ADM-01** | Approved admin has valid role | SSO/IAM + managed session audit | Admin connects via exact private path |
| **ADM-02** | Non-entitled admin denied | IAM negative test in lab | DENY at identity layer |
| **ADM-03** | Management agent has private endpoint path | Route/DNS/IAM/endpoint SG | Agent reaches exact service endpoint |
| **ADM-04** | Public SSH unnecessary | Public IP/SG/listeners review | No public 22/3389 bypass |
| **ADM-05** | Admin resource permissions scoped | IAM policy + approved/denied target tests | Cannot access arbitrary targets |
| **ADM-06** | Session revocation works | Tabletop/authorized lab test | Session/token behavior matches policy |
| **ADM-07** | Out-of-band recovery exists | Runbook/controlled drill | No need to open public admin |
| **DNS-01** | Private DNS resolves properly | Authorized private resolver query | A/AAAA target matches zone |
| **DNS-02** | Public DNS leaks no private-only names | Resolver zone config + scoped query | No unintended disclosure |
| **DNS-03** | DoH/alternate resolver policy | Managed client DNS config | No out-of-policy bypass |
| **DNS-04** | VPC endpoint policy and DNS valid | Endpoint reachability + IAM checks | Authorized service request ALLOW |
| **DNS-05** | Endpoint grants no automatic IAM rights | Unapproved role test | DENY even when TCP/TLS reachable |
| **OBS-01** | Network flow logs from right source | Flow log setup and sample records | Has appropriate source/target/time/action |
| **OBS-02** | Control-plane changes audited | Authorized route/SG change event | Actor, UTC, change ID traceable |
| **OBS-03** | Positive/negative logs match | Join test ID/time/PEP decision | Never inferred solely from timeout |
| **OBS-04** | No-data alarm functions | Lab log-forwarder interruption/tabletop | UNKNOWN/alert, no false green |
| **OBS-05** | Time-bound IP/NAT attribution | DHCP/ENI/NAT identity mapping | Exact workload and UTC window |
| **OBS-06** | Privacy/retention compliant | Access/encryption/retention review | Evidence restricted to right audience |
| **OPS-01** | IaC account/workspace accurate | STS/region/backend review | Never touches unrelated production |
| **OPS-02** | Terraform fmt/validate/plan reviewed | CI/read-only plan | No unexpected changes |
| **OPS-03** | No credentials in IaC/state exports | Secret/role governance review | No keys/tokens leaked in report |
| **OPS-04** | NAT/public IPv4 cost managed | Budget and resource inventory | Clear owner, threshold, cleanup plan |
| **OPS-05** | NAT/IGW failure has runbook | Tabletop/canary approved exercise | Impact/rollback known beforehand |
| **OPS-06** | IPv6 controls match intended zones | IPv6 address/route/SG review | No public management bypass |
| **OPS-07** | Critical service positive/negative outcomes | Authorized canary test | Exact ALLOW, exact DENY, healthy app |
| **OPS-08** | Drift detection and policy review | IaC diff + cloud inventory | No unexpected route/SG drift |
| **OPS-09** | Safe cleanup and billing stopped | Approved destroy plan + post-inventory | Deletes only lab, no chargeable leftovers |

### 28.1. Result Classification

| Status | When to Record |
|---|---|
| **PASS** | Sufficient evidence from exact asset, path, enforcement point, and timestamp proving expectation |
| **FAIL** | Out-of-policy flow ALLOWed, valid flow DENYed by config, secret leaked, or live finding violates requirement |
| **INCONCLUSIVE** | Test path missed intended PEP, target down, source identity uncertain, logs missing, or cloud API insufficient |
| **NOT_RUN** | Endpoints not deployed, unauthorized, or test carries unapproved risk |
| **N/A** | Condition inapplicable; includes reviewer, reason, and policy reference |

**A lab PASS does not equate to production regulatory or HA compliance.** The single-AZ blueprint still has dependencies/costs/management access to build before real-world use.

### 28.2. Test Record Template

~~~yaml
# Not yet executed. Replace placeholders with evidence during live testing.
lab_id: NETSEC-LAB-003
test_id: SG-03
status: NOT_RUN
time_utc: pending
source:
  role: non-edge-public-workload
  asset_identity: pending
  subnet: 10.42.10.0/24
target:
  role: private-test-app
  asset_identity: pending
  subnet: 10.42.20.0/24
  tcp_port: 8443
preconditions:
  - target-healthy-from-approved-edge-source
  - source-and-target-correctly-identified
  - no-extra-unreviewed-security-groups
expected:
  approved_edge_to_app: allow
  unapproved_public_to_app: deny
evidence_required:
  - effective-routes-and-sg-attachments
  - flow-decision-at-enforcement-point
  - client-test-time-and-exit-status
  - positive-control-at-same-destination
observed: pending
reviewer: pending
~~~

### 28.3. Testing from the Right Source Matters More Than Test Count

A test sent from **inside the app subnet** does not replace a test from the **Internet**, because routing/Security Group and NAT behavior differ. A test sent from a VM **with the edge SG** does not represent an unauthorized public source. In the record, document **source identity, network location, protocol, destination, route, and effective permissions**.

### 28.4. Do Not Run Stress Tests or Out-of-Scope Network Scans

Testing can use **1–3 bounded connections** to authorized lab endpoints, IaC diffs, and cloud-native reachability analysis. There is no need for VPC-wide port scanning, credential brute-forcing, DoS traffic, or disabling production firewalls to prove concepts.

## 29. Lab Deployment, Verification, and Teardown Runbook

This runbook is for an **isolated sandbox** with an owner, approved budget, and clear IaC backend/state. It grants no permission to touch real systems. If initial assumptions fail, stop at **preflight** and escalate to the lab manager rather than modifying account security controls unilaterally.

### Phase A — Pre-Deployment Preparation

**Step 1: Define scope.** Record cloud account/project, IAM role, region, AZ, VPC CIDR, owner, contact, and budget alerts. Reconcile against IPAM/peering/VPN routes to eliminate **CIDR overlap**.

**Step 2: Approve security intent.** Have tables for public/private/management, authorized sources/destinations/ports, NAT/IPv6 policy, private management path, and data classification.

**Step 3: Review IaC.** Code review must inspect Terraform root module/provider versions, remote state, SG rules, route associations, source references, resource tags, and cost-bearing resources.

**Step 4: Confirm identity.** Check SSO/IAM session, account/region/workspace, budget, and deletion permissions for exact resources. Do not proceed if `plan` modifies anything outside the sandbox.

### Phase B — Build the Network Skeleton

**Step 5: Deploy VPC/subnets.** Confirm CIDRs and AZ, disable auto public IP. Do not deploy workloads before route/security policies are reviewed.

**Step 6: Deploy IGW/NAT/routes.** Check associations and NAT status. On management, create no default public route; if private outbound is unnecessary, consider a NAT-less blueprint before apply.

**Step 7: Deploy SG policies.** Review edge→app source-SG references, app outbound policy, and actual management default deny; verify no unexpected SG attachments/default allows.

**Step 8: Configure observability.** Enable controlled audit/flow logs/alerts within budget and data policy when authorized, recording storage, retention, and reader permissions.

### Phase C — Verify Foundation Before Workloads

**Step 9: Configuration review.** Compare effective routes, SGs, NACLs, and subnet/public IP settings against the matrix, not merely `terraform validate`.

**Step 10: Threat and cost review.** Confirm Internet and management paths did not accidentally open, NAT billing is tracked, and no unapproved IPv6 routes exist.

**Step 11: Report accurate state.** The network skeleton reaches `CONFIGURATION_VERIFIED`; endpoint-less traffic tests are `NOT_RUN`, not "production-ready".

### Phase D — Controlled Workload Testing

**Step 12: Separate approval.** Only add load balancer/VM/test services if scope permits, using no real credentials/business data.

**Step 13: Positive tests first.** Edge HTTPS and edge→app backend health, management path with authorized identity, outbound updates if required.

**Step 14: Negative tests second.** Internet→private/management, non-edge→app, app→management, and IPv6/alternate paths per test plan.

**Step 15: Correlate evidence.** Match client exit codes, network PEP logs, route/SG decisions, app/TLS logs, and UTC; **timeout does not by itself prove DENY**.

**Step 16: Failure mode exercises.** When permitted, run tabletop exercises for NAT unavailable, broken log pipeline, management endpoint failure, AZ outage, IAM compromise; never run live chaos testing on production.

### Phase E — Wrap-Up and Cleanup

**Step 17: Seal evidence.** Save lessons learned, IaC plans/diffs, route/SG exports if needed, Test IDs, conclusions, and observational limitations. Keep raw credentials out of artifacts.

**Step 18: Review destroy plan.** Ensure **every resource in state belongs solely to the lab** and none are used by other teams. With mixed-system states or shared workspaces, **never run destroy**.

**Step 19: Clean up per approval.** In a dedicated lab Terraform workspace, after review:

~~~bash
# ONLY run inside the exact isolated lab IaC root, after owner approval.
# Never run on production/shared Terraform state.
terraform plan -destroy
terraform destroy
~~~

**Step 20: Check leftovers and billing.** Verify no unintended NAT Gateway/EIP, endpoints, load balancers, ENIs, log destinations, volumes, temporary IAM roles, or billable resources remain. Some logs or state may be preserved under retention/legal hold; do not delete evidence under active investigation.

### 29.1. Emergency Stop Criteria

Halt deployment or testing and escalate when:

- Account/region/workspace or state is out of scope.
- Plan wants to delete/modify routes, SGs, or IAM resources outside the lab.
- Public management SSH/RDP or private data services are unintentionally exposed.
- CIDR overlap conflicts with on-prem/partners.
- Test results violate security policy without a rollback owner.
- NAT/IPv4/public resources incur costs exceeding the approved budget.
- Cannot distinguish policy-caused traffic failure from a down host yet someone demands declaring PASS.

### 29.2. Recovery Never Means "Allow All"

If the app fails to connect, follow **DNS → route → SG/NACL → listener/TLS → application/identity**, then fix the exact cause. Never add `0.0.0.0/0` inbound to app/management or `all protocols/all ports` egress just to pass a test. If an emergency exception is made, it needs **narrow scope, approval, expiry, owner, and post-change negative tests**.

### 29.3. Handoff Template

~~~yaml
lab_id: NETSEC-LAB-003
state: CONFIGURATION_VERIFIED_NOT_PRODUCTION_READY
environment: approved-sandbox
vpc_cidr: 10.42.0.0/16
subnets:
  public: 10.42.10.0/24
  private: 10.42.20.0/24
  management: 10.42.30.0/24
routing:
  public_default: IGW
  private_default: NAT_Gateway
  management_default: absent
security:
  edge_https: planned
  app_from_edge: planned
  management_access: no-public-ingress
test_summary:
  static_review: pending-evidence
  runtime_positive: NOT_RUN
  runtime_negative: NOT_RUN
  management_session: NOT_RUN
observability:
  flow_logs: pending
  change_audit: pending
cost_and_cleanup:
  nat_gateway_billable: yes-if-created
  owner: pending
  destroy_approval: pending
limitations:
  - single-availability-zone-example
  - no-test-workloads-created-by-blueprint
  - no-automatic-logging-or-private-endpoints
  - no-production-security-certification
~~~

When live tests exist, the reviewer must replace **`pending/NOT_RUN` with evidence sources**, rather than inferring results from the template. No Terraform commands have been executed against the learner's account by this document.

## 30. Exercises and Self-Check Questions

### Exercise 1 — Capacity of a `/24` Subnet

How many theoretical IPv4 addresses does subnet `10.42.20.0/24` have? With AWS reserving five addresses per subnet, how many are assignable under that rule?

*Answer:* \(2^{32-24}=256\) total addresses; under AWS rules, typically \(256-5=251\) addresses usable for allocation in the subnet. Do not apply AWS's usable count to other clouds.

### Exercise 2 — Checking CIDR Overlap

Do the three subnets `10.42.10.0/24`, `10.42.20.0/24`, `10.42.30.0/24` overlap? Do they belong to `10.42.0.0/16`?

*Answer:* no overlap, all inside `/16`. To verify against other organizational subnets, consult IPAM/route inventories across all related VPCs/VPNs/peerings.

### Exercise 3 — Public or Private by Route

A subnet has `0.0.0.0/0 → IGW`, yet all instances have only private IPv4s and no public ingress SG. Can anyone on the Internet arbitrarily SSH to them?

*Answer:* no. Having an IGW route does not assign public IPs, open OS listeners, or permit SG inbound.

### Exercise 4 — Outbound NAT

A private instance has route `0.0.0.0/0 → NAT Gateway`. Does this let the Internet initiate SSH into the instance?

*Answer:* no. An AWS public NAT Gateway supports outbound IPv4 flows initiated by private hosts; it does not provide arbitrary inbound public port forwarding.

### Exercise 5 — Is NAT a Firewall Allowlist?

An app instance allows outbound TCP/443 to `0.0.0.0/0` through NAT. Has it restricted destinations to approved update repositories?

*Answer:* not yet. The rule only restricts ports, not domains/destinations. You need an approved proxy/firewall/endpoint policy and bypass checks.

### Exercise 6 — Local Route

The management route table has only `10.42.0.0/16 → local`. Does it automatically prevent management from connecting to private subnet `10.42.20.0/24`?

*Answer:* no. The local route provides intra-VPC reachability; SG/NACL/firewalls and workload policies determine ALLOW/DENY.

### Exercise 7 — SG Union

An app attaches `sg-restricted` allowing only the edge SG and `sg-legacy` allowing TCP/8443 from the entire VPC. Are effective permissions still restricted?

*Answer:* no. Security group rules are additive; `sg-legacy` opens sources outside the intended edge.

### Exercise 8 — Default SG

An engineer checks only `sg-app`, yet the instance still has the default SG attached. Can they conclude effective rules are just what `sg-app` allows?

*Answer:* no. You must inspect **all SGs attached to the ENI** and their effective ingress/egress rules.

### Exercise 9 — Stateless NACL

A client uses source TCP port 51000 to app TCP/8443. Why can a NACL that only allows destination port 8443 inbound cause the TCP session to fail?

*Hint:* return traffic uses destination port 51000; stateless NACLs need matching bidirectional rules, unlike stateful SGs.

### Exercise 10 — Security Groups Do Not Replace Application Authorization

The edge can call the app on TCP/8443. If the edge is compromised and sends an invalid bearer token, is the app automatically forced to grant an admin operation?

*Answer:* no. Network ALLOW only opens the channel; the app must still validate user/service identity, authorization, and token/session policy.

### Exercise 11 — Administration Without Public SSH

A management subnet has no Internet route yet needs a managed session agent. What components are required for the agent to connect to the service without opening a public IP?

*Hint:* IAM role, agent, private endpoints/routes/DNS, endpoint SG, time sync, service compatibility, session permissions, and audit, depending on platform.

### Exercise 12 — IAM Negative Test

An unauthorized admin still reaches an app over VPN. Can you conclude administrative privileges are enforced simply because the TLS/mTLS tunnel is encrypted?

*Answer:* no. VPN/mTLS network authentication differs from IAM/app authorization; you must test approved vs unapproved identities.

### Exercise 13 — Route Association

You created the private route table but have not associated it with the private subnet. What will the subnet use?

*Answer:* it typically uses the **main route table** of the VPC in AWS until explicitly associated. Always verify effective associations.

### Exercise 14 — Private Endpoints

A VPC interface endpoint for Secrets Manager exists, yet the instance IAM role lacks permission to read secrets. Will requests succeed merely because TCP/443 is reachable?

*Answer:* no. Network reachability does not replace IAM, endpoint/resource policies, and application authorization.

### Exercise 15 — IPv6

An instance has no public IPv4, yet receives a globally routable IPv6 address, subnet `::/0 → IGW`, and an IPv6 SG opening TCP/22 from `::/0`. Can it still be considered management-private per intent?

*Answer:* no. A public IPv6 path to the management port exists if conditions take effect; close paths/rules per policy.

### Exercise 16 — Multi-AZ NAT

App in AZ B reaches the Internet via NAT in AZ A. When NAT-A fails, app B still processes internal traffic yet loses egress. What should be adjusted?

*Hint:* route private B to NAT-B in AZ B when egress is required and budget/architecture fit; check other dependencies and test failover.

### Exercise 17 — Flow Logs

Flow Logs record `ACCEPT` for a TCP connection. Can you conclude the HTTP request returned 200 or data was written by the server?

*Answer:* no. Flow-level action differs from TLS/application status; you need app/access logs and client output.

### Exercise 18 — No-Data

A dashboard shows zero `REJECT` logs for 24 hours, yet the log pipeline stopped yesterday. Can negative tests be marked PASS?

*Answer:* no. Verify collector health/capture coverage and record `UNKNOWN/INCONCLUSIVE`.

### Exercise 19 — Port Timeout

An unapproved source cannot connect to TCP/8443, yet the target instance is powered off. Can you record a firewall deny PASS?

*Answer:* no. You need a positive control from an allowed source to a healthy target plus flow/PEP evidence.

### Exercise 20 — Public LB

The Terraform lab creates only subnets, routes, NAT, and SGs; no load balancer or instances exist. Is a report stating "HTTPS Internet→app PASS" valid?

*Answer:* no. No endpoints/listeners exist; you may record **configuration verified, runtime tests NOT_RUN**.

### Exercise 21 — VPC Flow Logs and Data Protection

Logs contain source IPs, device details, and timestamps. Should raw logs be posted to a public GitHub repo as examples?

*Answer:* no. Apply redaction, access control, retention, and use only synthetic examples in public documentation.

### Exercise 22 — IaC Wrong Account

`terraform plan` shows it will delete a VPC never created by the lab team. What is the right action?

*Answer:* **STOP**, inspect AWS account/role, region, backend/workspace, resource ownership, and state history. Never apply/destroy before resolving.

### Exercise 23 — Cost of a VM-Less Lab

All test EC2 instances are deleted, yet NAT Gateway and Elastic IP remain. Why can the bill keep rising?

*Hint:* NAT Gateways and public IPv4/EIP allocations can accrue per-resource/time/usage charges even without VMs; perform reviewed cleanup.

### Exercise 24 — Moving to Azure/GCP

Can you copy the AWS `public-subnet → IGW` route table pattern verbatim to GCP and assume identical semantics?

*Answer:* no. Cloud-native routing, subnet scope, and firewall constructs differ; map **security intent** to that cloud's resource semantics.

### Exercise 25 — Synthesis Design

You must build a sandbox with **an Internet-facing HTTPS service, private app, restricted management, two AZs, IPv6 if approved, logging, and cloud-native session access**. Present:

- CIDR plan and non-overlap/IPAM considerations.
- Per-subnet route tables, IGW/NAT/private endpoints/failover.
- Security group/host firewall policies for **4 ALLOW flows and 6 DENY flows**.
- Management IAM/SSO/MFA, session recording, and break-glass.
- Positive/negative tests with source/target/PEP/evidence, including IPv6.
- NAT/endpoint/logging costs, DR/cleanup, and `NOT_RUN` states.

*Hint:* Internet→edge443, edge→app8443, authorized admin→management/private app, and private app→approved service are conditional ALLOW paths; Internet→private, Internet→management, non-edge→app, public→management, unapproved app→DB, and IPv6 direct management are DENY paths. Place egress allowlisting at an appropriate enforcement point; never assume NAT blocks destinations. Only declare results after endpoints exist and live measurements run.

## 31. End-of-Lab Checklist

### 31.1. Preparation and Permissions

- [ ] Account/project is a dedicated approved sandbox; exact **account, region, IAM role, and Terraform workspace/backend** are known.
- [ ] Resource owner, apply/destroy approver, budget, time window, and support contact are assigned.
- [ ] No static access keys in HCL/Git/logs; use short-lived identities per policy.
- [ ] No real workloads, PII databases, or unapproved Internet-facing admin tools deployed in the lab.
- [ ] Reviewed that NAT/public IPv4/EIP, endpoints, logs, and LB/VMs **can all incur charges**.
- [ ] Cleanup plan exists, verifying no other resources share the state.

### 31.2. Network Design and CIDR

- [ ] VPC CIDR is clear; does not overlap on-prem/VPN/peering or future reserves.
- [ ] Public `10.42.10.0/24`, private `10.42.20.0/24`, management `10.42.30.0/24` do not overlap.
- [ ] CIDR/usable IP capacity accounts for cloud reservations, load balancers, NAT, and interface endpoints.
- [ ] Subnets sit in approved AZ/region; multi-AZ if present has dedicated route design.
- [ ] Public/default routes to **IGW** only in permitted zones.
- [ ] Private `0/0` to **NAT**, or no default route if egress is disallowed.
- [ ] Management **has no default public route** in the baseline.
- [ ] All three subnets have **explicit route table associations**, not accidentally falling back to main RT.
- [ ] Understood that **VPC-local routes do not block lateral movement**.
- [ ] Public subnet does not auto-assign public IPv4 to all instances.
- [ ] No unintended IPv6 allocation/`::/0`; IPv6 rules reviewed separately if enabled.

### 31.3. Firewall, Identity, and Data Security

- [ ] Edge SG allows only necessary inbound HTTPS; no public SSH/RDP open.
- [ ] App SG allows application port only from approved edge identity/SG.
- [ ] App has no legacy/default SG attached granting broad access outside the intended trust zone.
- [ ] Management SG has effective default deny; no extra SG attached opening Internet/admin.
- [ ] Every rule has an **owner, business justification, and review/TTL** when an exception.
- [ ] SG stateful behavior and NACL stateless return ports accurately understood.
- [ ] NAT is not treated as an egress allowlist; outbound destination policy checked if required.
- [ ] Database/service-to-service access scoped by identity/source/port with separate authorization.
- [ ] Host firewall, patching, TLS, secret management, and workload identity evaluated.
- [ ] CNI/NetworkPolicy, service mesh mTLS, and Pod/ENI flows also verified if Kubernetes is used.

### 31.4. Management Plane

- [ ] No public IP or `0.0.0.0/0`/`::/0` administrative inbound violating policy.
- [ ] Chosen an identity-aware mechanism: **managed sessions, VPN, ZTNA, or private bastion** when needed.
- [ ] IAM/SSO/MFA, PAM/JIT, target scoping, and appropriate logging present.
- [ ] If managing via private endpoints, **endpoint DNS, endpoint SG, IAM, agent, and service reachability** are all in place.
- [ ] Reaching an access path is not equated with permission to manipulate every resource.
- [ ] Break-glass/OOB plan exists and role/session revocation tested.
- [ ] Management subnet does not automatically egress to the Internet just to install packages.

### 31.5. Configuration and Operational Testing

- [ ] Terraform format/validation/plan reviewed from the right workspace; plan alters no out-of-scope resources.
- [ ] After apply, effective routes, SG attachments, NAT/IGW states, and subnets verified via cloud API.
- [ ] Separated **configuration VERIFIED** from **application traffic NOT_RUN** when workloads do not yet exist.
- [ ] Positive tests use a healthy target, exact source identity, and TLS/application verification.
- [ ] Negative tests have PEP evidence and positive controls, never inferring DENY solely from timeout.
- [ ] At least one check each for direct-to-private, direct-to-management, non-edge-to-app, and IPv6 bypass where applicable.
- [ ] Flow logs and control-plane audits have real data, UTC sync, and required source/target/rule details.
- [ ] `UNKNOWN/INCONCLUSIVE/NOT_RUN` accurately displayed when monitoring or endpoints are missing.
- [ ] Test traffic stays in scope, rate-limited, and never scans the entire VPC or production.
- [ ] Errors diagnosed along **DNS → route → firewall → listener/TLS → app/identity**, never relaxing all rules.

### 31.6. Resilience, Evidence, and Cleanup

- [ ] Documented the **single-AZ limitation** of the lab; no production HA claims made.
- [ ] When scaling multi-AZ, per-AZ NAT routes and dependencies verified.
- [ ] NAT/control plane/management endpoint outages have runbooks or tabletops.
- [ ] Logs and test outputs stored restricted, with no keys/tokens/PII in shared reports.
- [ ] Evidence inventory records UTC, tool/provider versions, asset IDs, config revisions, and test results.
- [ ] Independent reviewer or peer review verified security outcomes per scope.
- [ ] Destroy plan approved; state contains no non-lab resources.
- [ ] After cleanup, verified no unintended billable NAT Gateways/EIPs/endpoints/VMs/LBs remain.
- [ ] Retained evidence/state protected under retention/legal hold; not deleted if obligations remain.

### 31.7. Red Flags Requiring a Stop Before Publishing Results

Do not declare the lab passes security checks when:

1. **Only three subnets were created** without checking route associations and effective SG policies.
2. Public, private, and management all share an allow-all security group.
3. Management was forced to open public SSH because the session agent lacked private endpoints.
4. A NAT route is treated as proof that all outbound destinations are controlled.
5. IPv6 or a secondary interface creates ingress outside the intended trust boundary.
6. A negative test timed out due to a down target without positive controls or PEP decision logs.
7. IaC/state/report files contain cloud credentials or private keys.
8. The Terraform workspace holds shared production resources and the destroy plan lacks approval.

**Conclusion:** three subnets are merely an **addressing and routing skeleton**. A defensible network architecture must combine **proper CIDRs, proper routes, proper security groups/firewalls, identity-based management, outbound control, observability, and evidenced positive/negative tests**. Public does not mean every instance is exposed; private does not mean immune to lateral access; management does not mean secure if access is overly broad. This single-AZ/Terraform lab provides a baseline to learn and verify configurations, while application/SSM/HA behaviors require **approved expansion and live measurement** before claiming higher assurance.

## 32. References and Further Reading

The resources below provide background knowledge and documentation to **cross-check before deploying on specific cloud/provider versions**. This lesson does not claim to have run Terraform, created subnets, or measured a production network.

### 32.1. IP Addressing, Routing, and Segmentation

- [RFC 1918 — Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918): private IPv4 ranges.
- [RFC 4632 — Classless Inter-domain Routing (CIDR)](https://www.rfc-editor.org/rfc/rfc4632): address/prefix and route aggregation.
- [RFC 8200 — Internet Protocol Version 6 (IPv6)](https://www.rfc-editor.org/rfc/rfc8200): IPv6 packet model and addressing concepts.
- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall policy design and rule lifecycle.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): policy enforcement, identity, and least privilege.
- [NIST SP 800-125B — Secure Virtual Network Configuration for Virtual Machine Protection](https://csrc.nist.gov/pubs/sp/800/125/b/final): approach to protecting virtual/VM networks.

### 32.2. AWS VPC and Terraform

- [AWS VPC — What is Amazon VPC?](https://docs.aws.amazon.com/vpc/latest/userguide/what-is-amazon-vpc.html): VPC, subnets, and route concepts.
- [AWS VPC — Subnet CIDR blocks](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html): usable addresses and reservations.
- [AWS VPC — Route tables](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html): route associations, main/local/default routes.
- [AWS VPC — Internet Gateways](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Internet_Gateway.html): public IPv4/IPv6 connectivity.
- [AWS VPC — NAT Gateways](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html): NAT outbound, route behavior, and availability.
- [AWS VPC — Security groups](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html): stateful allow rules and SG references.
- [AWS VPC — Network ACLs](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html): stateless subnet-level filtering.
- [AWS VPC — VPC Flow Logs](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs.html): traffic visibility and limitations.
- [AWS VPC — Interface endpoints](https://docs.aws.amazon.com/vpc/latest/privatelink/create-interface-endpoint.html): private connectivity, SGs, and DNS.
- [AWS Systems Manager — Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager.html): managed sessions, prerequisites, and audit.
- [Terraform AWS Provider documentation](https://registry.terraform.io/providers/hashicorp/aws/latest/docs): resource/provider semantics; cross-check with pinned version.
- [Terraform — Plan](https://developer.hashicorp.com/terraform/cli/commands/plan): review proposed changes before apply.
- [Terraform — State](https://developer.hashicorp.com/terraform/language/state): state ownership and protecting sensitive data.

### 32.3. Application Security, Logging, and Incident Readiness

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): Pod traffic policies and CNI support.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): secure transport and peer authentication.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): log retention, access, and analysis.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident handling and recovery.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS verification and secure configuration.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting event logs and avoiding logging secrets.
