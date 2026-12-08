# VPC, vSwitch, and Subnet Distribution by Availability Zone on Alibaba Cloud

## 1. Problem Statement and Objectives

Initially, an application might only need a single ECS server connecting to a database. When moving the application to Production, the system must separate networks for the application and data, scale the number of servers, handle an Availability Zone (AZ) failure, and provide controlled connectivity to the Internet and shared services. If CIDR, vSwitch, and deployment zone designs are inconsistent from the start, adding ECS, RDS, or container clusters later may hit IP exhaustion, network conflicts, or single-AZ dependencies.

In the **VPC Networking Fundamentals** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson focuses on three foundational components:

- **Virtual Private Cloud (VPC):** A Region-level virtual private network that helps organize cloud resources within user-managed IP address ranges and routing configurations.
- **vSwitch:** An IPv4/IPv6 subnet unit (depending on service capabilities and configuration) that belongs to a VPC and is bound to **a single specific Availability Zone**.
- **Availability Zone (AZ):** An availability zone within a Region; distributing workloads across AZs helps design fault tolerance, though it does not automatically guarantee high availability.

After this lesson, learners can accurately explain the Region–AZ–VPC–vSwitch scopes, plan non-overlapping CIDRs, lay out subnets by application tier and AZ, distinguish routing from access permissions, build a sample network diagram for ECS/ACK/RDS, and evaluate scalability along with single points of failure.

## 2. Relationship Between Region, AZ, VPC, and vSwitch

### 2.1. Hierarchical Model

```text
Alibaba Cloud
  |
  +-- Region: region-x
        |
        +-- VPC: orders-prod-vpc  (10.42.0.0/16)
              |
              +-- AZ A
              |     +-- vSwitch app-a  (10.42.0.0/24)
              |     +-- vSwitch data-a (10.42.10.0/24)
              |
              +-- AZ B
                    +-- vSwitch app-b  (10.42.1.0/24)
                    +-- vSwitch data-b (10.42.11.0/24)
```

This diagram shows **management relationships**, not all network routes or security policies. A VPC can have multiple vSwitches across multiple AZs in the same Region; each vSwitch is bound to one AZ. A VPC does not span across multiple Regions on its own. When an application needs to operate across multiple Regions, corresponding VPCs and interconnect, routing, data, and traffic-failover solutions must be designed.

| Component | Scope | Key Decisions | What Not to Misunderstand |
| --- | --- | --- | --- |
| **Region** | Geographic/deployment area provided by Alibaba Cloud | Latency, data residency, available services, compliance | Not all Regions have the same AZs or features |
| **AZ** | Availability zone inside a Region | Infrastructure placement for fault-tolerance goals | Multiple AZs do not mean data is automatically replicated |
| **VPC** | One Region | Network address space, network administration scope, connectivity to other networks | Not a single subnet and not a global network |
| **vSwitch** | One AZ inside one VPC | Sub-range of addresses for attaching resources that require VPC networking | Not a physical router or a resource spanning multiple AZs |
| **Route Table** | Routing for associated vSwitches according to configuration | Which next hop packets go to based on destination | Having a route does not mean the Security Group allows it |
| **Security Group** | Set of access rules attached to supported network resource types | Allow or restrict inbound/outbound traffic | Does not replace CIDR planning and routing |
| **Network ACL** | vSwitch-level control based on supported features | Supplementary subnet traffic control | Does not automatically establish connectivity between subnets |

Each ECS instance is placed in one AZ and connects to a vSwitch in the matching AZ via a network interface. Other services such as RDS, ACK, ALB, or serverless systems have their own ways of selecting vSwitches/AZs; you must verify the actual multi-AZ capabilities of each service.

### 2.2. Can Two Resources in Two Different AZs Communicate?

Within the same VPC and the same Region, resources in different vSwitches can usually communicate over the private network if appropriate routes exist and access control layers permit it. This does **not** mean every port is open by default or that every service can be accessed without configuration.

For example, an ECS at `10.42.0.20` in `app-a` might need to connect to an RDS instance in the `10.42.11.0/24` range. When troubleshooting, you must check the destination address/endpoint, routes, Security Groups, Network ACLs if applicable, RDS access settings, DNS, and host firewalls.

VPC helps organize internal connectivity within a Region; HA design additionally requires instance distribution, load balancing, data replication, and AZ failure testing.

## 3. CIDR: The Foundation of vSwitch Subnetting

### 3.1. Understanding CIDR and Subnet Sizes

CIDR is written as `network-address/prefix-length`, such as `10.42.0.0/16`. For IPv4, a `/p` prefix has `2^(32-p)` total **theoretical** addresses. The number of IP addresses assignable to ECS/ENIs is smaller because the platform reserves some addresses for system purposes and due to product limits.

| CIDR | Theoretical Total IPv4 Addresses | Common Use |
| --- | ---: | --- |
| `/16` | 65,536 | Relatively large VPC address space |
| `/20` | 4,096 | Subnet groups needing many IPs |
| `/22` | 1,024 | Higher-density application or container tiers |
| `/24` | 256 | Medium-scale application or database subnets |
| `/26` | 64 | Small subnets; requires evaluating available IPs |
| `/28` | 16 | Very small range; prone to IP exhaustion when scaling |

The numbers above are **not usable IPs** available for resource allocation. Before finalizing a subnet, check the CIDR ranges permitted by Alibaba Cloud for VPCs/vSwitches, system-reserved addresses, quotas, and the IP consumption of services running in that subnet.

Suppose the VPC is `10.42.0.0/16`. The two subnets `10.42.0.0/24` and `10.42.1.0/24` do not overlap. In contrast, `10.42.0.0/23` covers both `10.42.0.0/24` and `10.42.1.0/24`; they cannot be used simultaneously as independent vSwitches within the same address space as planned.

### 3.2. Rules to Follow

1. **The vSwitch CIDR must fall within the address space allocated to the VPC**, subject to Alibaba Cloud's supported constraints.
2. **vSwitch CIDRs in the same VPC must not overlap**. This holds even when the vSwitches are in two different AZs.
3. **The network address must align on the prefix boundary**: `10.42.1.0/24` is valid; `10.42.1.7/24` is not the network base address of a `/24` subnet.
4. **Avoid overlapping with networks planned for future connection**, such as other VPCs, offices, VPNs, and on-premises data centers. CIDR conflicts complicate routing or cross-VPC service integration.
5. **Reserve headroom for growth**: ENIs, secondary IPs, container pods, gateways, and managed service resources can consume IPs beyond the visible ECS count.

For IPv6, addressing mechanisms and product limits differ from IPv4; do not use an IPv4 `/24` calculation table to infer IPv6 design. Plan IPv6 separately when needed and confirm feature support on the VPC, vSwitch, and relevant resource types.

### 3.3. Why Not Use Just One Large vSwitch?

A single large vSwitch might reduce initial IP allocation effort, but it makes it difficult to control resource placement by AZ and workload type. If there is only one vSwitch in AZ A, ECS instances attached to that vSwitch cannot simultaneously be placed in AZ B using that same vSwitch.

Splitting into multiple vSwitches by AZ and network tier provides clearer structure. However, **multiple vSwitches do not create security isolation by default**: if internal routes and policies allow it, subnets can still exchange data. To restrict access, you must configure Security Groups, ACLs, service permissions, and related controls.

## 4. Designing Subnet Distribution Across Availability Zones

### 4.1. Three Network Tiers Across Two AZs

Suppose we design an `Orders` application in a Region with two AZs that support the required resource types. Divide the `10.42.0.0/16` VPC into three vSwitch types in each AZ:

| vSwitch Role | AZ A | AZ B | Expected Components |
| --- | --- | --- | --- |
| **Ingress** | `ingress-a: 10.42.20.0/24` | `ingress-b: 10.42.21.0/24` | Traffic entry components, load balancers when the feature requires a vSwitch |
| **Application** | `app-a: 10.42.0.0/24` | `app-b: 10.42.1.0/24` | ECS instances or ACK nodes/pods depending on the networking model used |
| **Data** | `data-a: 10.42.10.0/24` | `data-b: 10.42.11.0/24` | RDS or data services supporting the corresponding vSwitch/AZ configuration |

This addressing example groups ranges by purpose for readability, though ranges of the same type are not required to be contiguous. All six subnets belong to the `10.42.0.0/16` VPC and do not overlap.

```mermaid
flowchart TB
    U["Internet Users"] --> L["Service Entry Point / Load Balancer"]
    subgraph R["Region: VPC 10.42.0.0/16"]
      subgraph ZA["Availability Zone A"]
        IA["ingress-a\n10.42.20.0/24"]
        AA["app-a\n10.42.0.0/24\nECS / ACK"]
        DA["data-a\n10.42.10.0/24"]
      end
      subgraph ZB["Availability Zone B"]
        IB["ingress-b\n10.42.21.0/24"]
        AB["app-b\n10.42.1.0/24\nECS / ACK"]
        DB["data-b\n10.42.11.0/24"]
      end
    end
    L --> IA
    L --> IB
    IA --> AA
    IB --> AB
    AA --> DA
    AB --> DB
```

The diagram shows **deployment intent**; it does not assert that every Load Balancer or database type uses vSwitches in the exact way drawn. When provisioning actual services, select AZs and vSwitches per product requirements, configure health checks/failover, and verify that components can deploy multi-AZ in the chosen Region.

### 4.2. Separation by AZ vs. Separation by Tier

The two allocation axes serve different purposes:

- **By AZ:** Reduces dependency on a single availability zone; for example, `app-a` and `app-b` host application replicas across two AZs.
- **By Tier:** Helps organize IPs, access permissions, and operations; for example, application ECS instances are not in the same range as data components.

More or fewer vSwitches may be chosen based on actual needs. A small system might start with `app-a` and `app-b`, while the database uses its own vSwitch mechanism as required by the service. An ACK cluster requiring a large number of IPs may need dedicated subnets for nodes/pods depending on the cluster's supported network mode.

### 4.3. Common Mistake: One AZ Has a Subnet, the Other AZ Does Not

If there are two application replicas, yet both use a vSwitch in AZ A, the system still depends on AZ A. Similarly, placing ECS across two AZs while RDS, NAT, or storage shares a single point of failure can still prevent the application from recovering when that AZ fails.

Therefore, multi-AZ design must be evaluated **across the complete request flow**, from DNS/load balancer to application, data, queues, outbound paths, and other dependencies.

## 5. "Public Subnet" and "Private Subnet" in Alibaba Cloud

In network design documentation, subnets are often labeled *public* or *private*. These are **architectural labels describing access intent**, not a vSwitch type that automatically gives or blocks Internet access for resources.

- **Ingress/public-facing tier:** Contains service components configured to receive public traffic, such as a Load Balancer with the appropriate Internet access type. Public exposure depends on the endpoint, EIP/gateway, and access rules—not the vSwitch name `ingress-a`.
- **Private application tier:** ECS instances or containers use private addresses; external Internet users cannot call them directly without a configured access path. The application may still need outbound access to update software or call external APIs.
- **Private data tier:** Data services accept connections only from approved application identities and networks; avoid exposing databases directly to the Internet unless there is an approved requirement.

For example, `orders-api` needs to accept HTTP(S) from the Internet, while RDS does not need to be public:

```text
Internet
  |
  v
Internet-facing load balancer / endpoint
  |
  v
ECS or ACK on application vSwitch (private IP)
  |
  v
RDS private endpoint on data network
```

For a private ECS instance to initiate outbound access to the Internet, an outbound solution such as NAT Gateway/SNAT with appropriate routing, or another service-supported Internet access mechanism, is typically required. NAT does not automatically allow inbound connections from the Internet to the machine. EIPs, public endpoints, and security policies must be designed separately; naming a subnet `public` does not automatically assign public addresses to ECS instances.

## 6. Routing, Security Groups, and Network ACLs

### 6.1. Route Tables Determine the Path

A VPC has internal network routing mechanisms; designers use route tables associated with vSwitches according to supported service features. Each route typically has a destination (destination CIDR) and a next hop. Routes may serve intra-VPC communication, NAT Gateway, VPC peering, Cloud Enterprise Network (CEN), VPN, or dedicated connections depending on the architecture.

| Flow | What to Check on the Network |
| --- | --- |
| ECS `app-a` to ECS `app-b` | Both belong to the right VPC, destination address is correct, intra-VPC route is active |
| Private ECS to Internet | Outbound mechanism (e.g., NAT/SNAT), route, quota, Security Group, and DNS |
| Orders VPC to Shared Services VPC | Supported CEN/peering or interconnect, non-conflicting CIDRs, bidirectional routes |
| ECS to office network | VPN/Express Connect/CEN per design, return routing, firewall |
| Internet users to application | Public endpoint/load balancer, listener, health check, policy, and backend |

**A route tells packets where to go; it does not grant security permission.** If the route is right but a Security Group blocks TCP/443, the connection still fails. If a return route is missing, timeouts can also occur even when the sender is configured properly.

### 6.2. Distinguishing Security Groups and Network ACLs

| Characteristic | Security Group | Network ACL |
| --- | --- | --- |
| Target | Access control for network resources such as ECS/ENI as supported | Traffic control at the vSwitch boundary |
| Attachment mechanism | Attached to resources/network interfaces | Associated with vSwitches per supported features |
| Connection state | Typically designed as stateful | ACL rules do not track connection state (stateless) |
| Practical scope | Allow load balancer to call app, app to call DB on specific ports | Add control boundaries between subnet groups |
| When diagnosing | Check ingress/egress and security groups on both ends | Check both outbound and inbound directions, including return ports |

For example, the flow from `app-a` to RDS over TCP/3306 must be permitted by security rules and RDS access controls. With a stateless Network ACL, both request and response traffic must pass the respective rules. With a Security Group, verify stateful behavior and the actual configuration on the resources in use.

Do not treat multiple vSwitches as a default "firewall." Splitting subnets is a **network organization tool**, while access policies are configured using specific security mechanisms.

## 7. IP Capacity Planning and Scalability

### 7.1. Forecasting Based on Actual IP Consumption

For each vSwitch, estimate the number of IPs needed for resources under normal operation and during scaling:

```text
Required IPs =
  IPs for current workloads
  + IPs for scale-out / rolling deployments
  + Secondary IPs for ENIs or containers
  + IPs for load balancers / managed services if any
  + Buffer capacity per operational requirements
```

This formula is a planning aid, not an Alibaba Cloud allocation rule. Subnet size decisions must be based on **usable addresses** and actual quotas.

For example, `app-a` currently has 30 ECS instances, is projected to scale to 80 ECS instances, and needs temporary capacity during new version deployments. If the architecture also uses secondary ENIs, pods with dedicated IPs, or standby nodes, a `/24` subnet might suffice or might need to be larger; you must check how each service consumes addresses rather than just multiplying the ECS count.

### 7.2. Special Considerations for ACK and Managed Services

IP allocation in Alibaba Cloud Container Service for Kubernetes (ACK) depends on the networking/CNI model—for example, ENI and pod address requirements when using relevant configurations. Placing all workloads and pods into a vSwitch that is too small can lead to address allocation failures even when CPU and RAM are still available.

Similarly, managed database or load balancer services have specific requirements regarding vSwitches, AZs, and IP capacity. Read the service requirements before locking in CIDRs; do not assume every resource only needs a single IPv4 address.

### 7.3. Leaving Space for the Future

In the `10.42.0.0/16` VPC, the lesson example only uses `10.42.0.0/24`, `10.42.1.0/24`, `10.42.10.0/24`, `10.42.11.0/24`, `10.42.20.0/24`, and `10.42.21.0/24`. The remaining space can be planned for new services, though not all unused addresses are automatically free if there are configuration constraints or secondary CIDRs.

Maintain a CIDR allocation table with columns `VPC`, `CIDR`, `AZ`, `Role`, `Owner`, `Purpose`, `Status`, and `Capacity`. Check for overlaps before creating new vSwitches and when connecting the VPC to external networks.

**Operational rule:** changing the CIDR or AZ of a running vSwitch is not a "label edit"; migrating resources may require creating a new vSwitch and moving workloads through a proper process. Leave spare address space and check VPC/vSwitch CIDR modification capabilities on the service version in use before deploying.

## 8. High Availability When Using Multiple AZs

### 8.1. A Multi-AZ Diagram Is Not Yet a Multi-AZ System

A diagram with `app-a` and `app-b` only truly improves fault tolerance if:

1. Active instances/pods run in **both AZs**, rather than merely pre-creating empty vSwitches.
2. The entry point can route traffic to healthy backends and performs health checks.
3. The database has an appropriate HA, backup, replication, or recovery plan; verify that the RDS type/engine/configuration supports multi-AZ.
4. Dependencies such as NAT, caches, queues, DNS, and deployment pipelines do not introduce single points of failure.
5. The remaining AZ has enough capacity to handle the load if the other AZ is lost, taking quotas and provisioning capacity into account.
6. Scenarios for losing an AZ, losing network connectivity, unresponsive instances, and data rollback have been tested.

For example, an application with 2 ECS instances in AZ A and 2 ECS instances in AZ B, backed by a single-AZ database in A, is still at risk of downtime if AZ A suffers an outage. The solution is to design HA specifically for the database and verify actual failover behavior, not simply create `data-b`.

### 8.2. AZ Placement Affects Latency and Cost

Placing the application and database in different AZs still works within the VPC, though cross-AZ traffic may incur latency or charges depending on the service and pricing schedule. In return, AZ distribution helps build better fault tolerance. Balance RTO/RPO targets, latency, cost, IP density, and service capabilities.

AZ names and available AZ counts vary by Region, and resource provisioning availability can change over time. Do not hardcode a Zone ID learned from an example into every environment; check supported AZs for ECS/ACK/RDS/Load Balancer and the corresponding instance types.

### 8.3. One VPC or Multiple VPCs?

A single VPC with multiple vSwitches is a good fit when components are in the same Region and share the same network governance domain. If Production needs an independent trust boundary from Development, you can design **separate accounts and VPCs** for each environment. Resource Directory and RAM support organizational governance, while VPCs/vSwitches serve network architecture.

When two VPCs must exchange data, use an Alibaba Cloud-supported interconnect service—such as VPC Peering or Cloud Enterprise Network (CEN)—along with routing, security, DNS, and CIDR checks. Do not assume two VPCs in the same account or the same Region automatically communicate with each other.

## 9. Infrastructure as Code Example with Terraform

The following template creates one VPC and six vSwitches according to the design in Section 4. It only describes the **foundational network**; it does not create ECS, RDS, security groups, NAT, or load balancers yet. `zone_a` and `zone_b` are input variables for the selected Region; verify AZ availability and service support before deploying.

```hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "region" {
  type        = string
  description = "Alibaba Cloud Region, e.g. cn-hangzhou"
}

variable "zone_a" {
  type        = string
  description = "First available AZ in the selected Region"
}

variable "zone_b" {
  type        = string
  description = "Second available AZ in the selected Region"
}

provider "alicloud" {
  region = var.region
}

resource "alicloud_vpc" "orders" {
  vpc_name   = "orders-prod-vpc"
  cidr_block = "10.42.0.0/16"
}

locals {
  vswitches = {
    "app-a"     = { cidr = "10.42.0.0/24",  zone = var.zone_a }
    "app-b"     = { cidr = "10.42.1.0/24",  zone = var.zone_b }
    "data-a"    = { cidr = "10.42.10.0/24", zone = var.zone_a }
    "data-b"    = { cidr = "10.42.11.0/24", zone = var.zone_b }
    "ingress-a" = { cidr = "10.42.20.0/24", zone = var.zone_a }
    "ingress-b" = { cidr = "10.42.21.0/24", zone = var.zone_b }
  }
}

resource "alicloud_vswitch" "tier" {
  for_each     = local.vswitches
  vpc_id       = alicloud_vpc.orders.id
  vswitch_name = format("orders-prod-%s", each.key)
  cidr_block   = each.value.cidr
  zone_id      = each.value.zone
}
```

In a real project, manage provider versions and credentials securely, use an appropriate state backend, and review changes before applying. Example per-environment `terraform.tfvars` file:

```hcl
region = "cn-hangzhou"
zone_a = "<zone-id-a>"
zone_b = "<zone-id-b>"
```

The strings `<zone-id-a>` and `<zone-id-b>` are **placeholders**, not valid Zone IDs. Retrieve real Zone IDs from the console/API for the Region in use. For accompanying resources, verify quotas, service conditions, and potential costs.

Trial deployment workflow (in an authorized lab environment):

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
# Review the plan before considering terraform apply in the lab.
```

The IaC template highlights an important constraint: **all vSwitches reference the same VPC ID, but each vSwitch is bound to a single AZ's Zone ID**. Even with six distinct CIDRs, Terraform cannot overcome insufficient capacity or a service type that does not support the chosen AZ.

## 10. Step-by-Step Process for Designing VPCs and vSwitches from Scratch

### Step 1: Identify Scope and Dependencies

List the target Region, data residency requirements, workload types (ECS, ACK, RDS, OSS, serverless), Internet flows, corporate networks, and shared networks. Distinguish services placed directly inside a VPC from services accessed via endpoints; do not assume every cloud service requires a vSwitch.

### Step 2: Choose a VPC Strategy

Define VPCs by environment, administrative unit, or security boundary. For Production systems, consider placing the VPC in a dedicated Production account to isolate blast radius from Dev. Check integration compatibility with existing VPCs or on-premises CIDRs.

### Step 3: Allocate CIDR Space

Select a non-conflicting VPC CIDR; allocate ranges by AZ and application tier while reserving headroom. For each subnet, calculate the IPs needed for normal load, scale-out, failover, pods/ENIs, and service resources, then choose prefixes according to Alibaba Cloud rules.

### Step 4: Select AZs and Build a Placement Table

Choose at least two AZs if HA goals require it and services support it. Create a `Workload → AZ → vSwitch → CIDR → Owner` table. Verify that instance types, RDS editions, ACK, and load balancers support the planned AZs; account for insufficient AZ capacity when scaling.

### Step 5: Design Connectivity and Security Boundaries

Clearly map inbound, east-west (intra-VPC), outbound, and hybrid/inter-VPC connectivity. Select route tables, NAT, load balancers, CEN/peering, VPN, and endpoints based on actual flows. Define Security Groups and Network ACLs if used; open only required ports.

### Step 6: Deploy via IaC and Test

Create VPCs/vSwitches first, then configure routes, access permissions, application resources, and databases. Run connectivity tests from the exact sources to the exact destinations. Evaluate failover by stopping one backend in the lab and observing health checks, traffic paths, the database, and logging.

### Step 7: Monitor and Manage Changes

Monitor available IPs, ENI/pod growth, network events, route changes, connection failures, and outbound/cross-AZ costs. Manage CIDR changes, AZ additions, and vSwitch expansions via change requests and reviewed plans. Maintain updated diagrams along with owners and account lists.

## 11. Connectivity Testing and Troubleshooting

When a machine in `app-a` cannot connect to the database in `data-b`, inspect layer by layer to avoid fixing the wrong thing:

| Symptom | What to Check | How to Verify |
| --- | --- | --- |
| Cannot create ECS in subnet | AZ does not support the ECS type, quota, vSwitch IP exhaustion | Check provisioning error, IP/ENI list, and AZ/instance type |
| VPC created, but vSwitch rejected | CIDR outside VPC, overlapping, or invalid prefix | Cross-check CIDR table and existing subnets |
| ECS in same VPC cannot communicate | Wrong destination IP, Security Group, Network ACL, OS firewall, route | Test exact port from exact source; trace network path |
| App cannot connect to RDS | RDS whitelist/security controls, endpoint, port, route, DNS | Test from an ECS in the app subnet with valid credentials |
| Private ECS has no Internet access | NAT/SNAT not configured, outbound route, DNS, or SG | Test DNS resolution and path to an allowed endpoint |
| Internet cannot reach application | Missing public endpoint, wrong listener/health check, SG blocking | Check DNS, EIP or LB, health check, and backend |
| Two VPCs cannot communicate | Missing peering/CEN, bidirectional routes, overlapping CIDRs, or policy block | Compare CIDRs, connections, route tables, and policies on both ends |
| ACK cannot scale pods | Out of IPs in vSwitch/ENI or node/network quota | Check pod/node status, vSwitch addresses, and CNI limits |
| System still goes down when AZ A fails | Backends, database, gateway, or dependencies still concentrated in AZ A | Trace entire flow; run AZ failure drill and verify health checks |

**Recommended troubleshooting workflow:**

1. Record the exact **source** (account, VPC, vSwitch, AZ, IP), **destination** (IP/endpoint, port, Region), and timestamp.
2. Verify DNS and the destination address; distinguish connections to private endpoints from Internet endpoints.
3. Verify routes for both forward and return paths, including NAT/CEN/VPN next hops if present.
4. Check Security Groups, Network ACLs, and destination service permissions.
5. Check the application process, OS firewall, listeners, and resource status.
6. Use logs, metrics, and supported network diagnostics in the environment to determine root cause, then re-test the exact failing flow.

Do not assume a failed `ping` means TCP/443 is broken: ICMP may be blocked while the application still connects fine. Conversely, having an open intra-VPC route does not prove the service port is reachable.

## 12. Hands-On Lab: Designing the Network for a Two-AZ Orders System

**Context:** A company runs the Orders API on ECS or ACK, stores data in RDS, needs to receive HTTPS, requires controlled outbound access, and must tolerate a single-AZ failure. The target Region has at least two AZs supporting the chosen resources; the team is provided a dedicated lab account.

**Tasks:**

1. Choose VPC `10.42.0.0/16` and build a table of six vSwitches as in Section 4 with name, CIDR, AZ, role, and planned IP capacity. Prove that no two CIDRs overlap.
2. Draw the flow `Client → Internet-facing endpoint/LB → ECS/ACK → RDS`; specify which subnet hosts each component, where private IPs are used, and where public endpoints are provisioned.
3. Create the VPC and vSwitches via Terraform or the console in the lab. Verify that all vSwitches belong to the same VPC, yet have two different Zone IDs.
4. Propose Security Groups: the Internet can only reach the entry point over HTTPS; the application backend accepts only necessary traffic; the database accepts DB port traffic only from approved sources. Add Network ACLs if there is a specific objective.
5. Design the outbound path for private ECS instances and the path from the Orders VPC to a Shared Services VPC, stating the interconnect service and verifying non-overlapping CIDRs.
6. Create a scaling plan from 20 to 120 instances/pods, including rolling updates, ENIs, reserve IPs, and load distribution when one AZ is lost.
7. Build at least four tests: allowed connection, blocked connection, scale test, and failover of one backend/AZ in the lab. Document measurement methods and pass/fail criteria.

**Sample acceptance table:**

| Test | Execution Condition | Pass Criteria |
| --- | --- | --- |
| T01 — placement | Inspect VPC/vSwitch details and ECS addresses | Correct VPC, two AZs, six non-overlapping CIDRs |
| T02 — valid access | Send HTTPS request to configured public endpoint | Backend responds; path to app matches design |
| T03 — blocked access | Attempt direct RDS access from an unauthorized source | Connection blocked per intended policy |
| T04 — outbound | Private ECS calls an allowed endpoint via NAT | Succeeds; ECS does not need its own public IP |
| T05 — failover | Stop one backend in AZ A from receiving traffic | LB shifts to healthy backend in AZ B within target threshold |
| T06 — scaling | Provision additional workloads in lab subnet | Does not run out of IPs before target; alerts/quotas monitored |

**Expected deliverables:** network diagram, CIDR/AZ table, Terraform or console configuration, network flow matrix, and test report. Do not leave paid services running unnecessarily if the learning objective only requires design; when using a real lab, delete resources after verification per policy to control costs.

## 13. Key Takeaways

- **A VPC belongs to one Region; a vSwitch belongs to one AZ in that VPC.** To distribute an application across multiple AZs, you must create and use appropriate vSwitches in each AZ.
- **vSwitch CIDRs must not overlap and must lie within the VPC's valid range.** Forecast IPs for ENIs, pods, scale-out, and managed services before locking subnet sizes.
- **Splitting subnets does not automatically isolate security.** Route tables determine paths, while Security Groups, Network ACLs, and service mechanisms control access.
- **Public/private represents connectivity intent, not an automatic property of a vSwitch name.** Internet inbound and Internet outbound require separate components and configurations.
- **Multiple AZs are only the foundation for HA.** Applications, data, load balancers, gateways, and dependencies must each have fault-tolerance plans and be tested.
- **Network design must go hand in hand with account governance, RAM, monitoring, and cost management**, because Alibaba Cloud infrastructure can span from ECS, OSS, and RDS to containers and serverless.

When applying in practice, verify specifications against current Alibaba Cloud documentation for **Virtual Private Cloud (VPC)**, **vSwitch**, **Route Table**, **Security Group**, **Network ACL**, **NAT Gateway**, **CEN**, and the network/AZ requirement pages for ECS, ACK, RDS, and Load Balancer. Regions, Zone IDs, quotas, pricing policies, and product capabilities may vary.
