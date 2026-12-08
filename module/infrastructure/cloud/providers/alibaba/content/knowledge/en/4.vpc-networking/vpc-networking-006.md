# Private IP, Public IP, and Elastic IP Address on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud—from accounts and permissions to VPC, ECS, OSS, databases, containers, serverless, and event integration. To design secure, scalable, observable, and cost-controlled infrastructure, you must first understand **which IP addresses are used inside private networks, which enable Internet access, and how to expose services without exposing unnecessary components**.

For example, consider a system with an ECS running a web app, RDS storing data, and a sync job calling an external API. All three components can communicate over **private IPs** inside the VPC. Only points needing Internet communication require an appropriate **public IP** mechanism, such as an **Elastic IP Address (EIP)**, a public load balancer, or an **Internet NAT Gateway**.

> This lesson focuses on **IPv4**. IPv6 on Alibaba Cloud has separate allocation, routing, and security mechanisms; do not treat an IPv4 EIP as a solution for assigning an IPv6 address to a resource.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **private IPv4**, **static public IPv4 attached directly to ECS**, and **Elastic IP Address (EIP)**.
- Explain how VPC, vSwitch, ENI, route tables, and security groups affect a network flow.
- Trace packet paths when an ECS uses a direct EIP or accesses the Internet via an Internet NAT Gateway with SNAT; distinguish SNAT from DNAT.
- Choose the right Internet access mechanism for application servers, outbound-only systems, public web services, and workloads requiring failover.
- Create, associate, test, disassociate, and release an EIP safely in a test environment.
- Diagnose common errors: wrong Region, missing route, security group denial, service not listening, wrong DNS/endpoint, or unassociated EIP.
- Evaluate EIP and Internet bandwidth costs, avoiding idle retained resources or overly broad port exposure.

## 2. Three Common Address Types

### 2.1. Private IP Address (Private IPv4)

A **Private IP** is an address used for communication within a private network; it cannot be routed directly from the public Internet. The private IPv4 ranges defined by RFC 1918 are:

| CIDR Range | Address Span | Usage Example |
| --- | --- | --- |
| `10.0.0.0/8` | `10.0.0.0` to `10.255.255.255` | Large corporate VPC networks split into many subnets |
| `172.16.0.0/12` | `172.16.0.0` to `172.31.255.255` | Application networks, internal networks |
| `192.168.0.0/16` | `192.168.0.0` to `192.168.255.255` | Small environments, office networks |

In Alibaba Cloud VPC, every ECS instance receives a **primary private IPv4** on its **primary Elastic Network Interface (ENI)**, allocated from the CIDR of the vSwitch where the ECS resides. If not explicitly specified, the platform picks an available address. Some ECS types and ENIs also support **secondary private IPs** within instance type limits.

Example:

```text
Region: Singapore (ap-southeast-1)
VPC:          10.20.0.0/16
vSwitch app:  10.20.1.0/24, Zone A
ECS app-1:    10.20.1.10     (private IPv4)
vSwitch data: 10.20.2.0/24, Zone B
ECS worker:   10.20.2.10     (private IPv4)
```

Two ECS instances can communicate over private IPs inside the same VPC when routes, security groups, ACLs, and service conditions permit. Placing them in **two Zones** does not turn a private IP into a public IP. Internal networking allows applications to communicate without exposing servers directly to the Internet.

**Subnet note:** a vSwitch has a sub-CIDR within the VPC CIDR and belongs to **one Zone**. Alibaba Cloud reserves **the first address and the last three addresses** in every vSwitch IPv4 CIDR. In `10.20.1.0/24` with 256 theoretical addresses, **252** can be assigned to resources. Therefore, subtract system addresses when calculating capacity, especially when ENIs, containers, or managed services consume extra IPs.

### 2.2. Public IP Address (Public IPv4)

A **Public IPv4** is an address used for Internet traffic—for example, users accessing a website over TCP/HTTPS or a server calling public APIs. On Alibaba Cloud, an ECS in a VPC can receive:

- **Static public IP:** Alibaba Cloud allocates a public IP attached to the ECS upon instance creation or when enabling public bandwidth per supported features. This IP is bound to **a specific instance**, not an independent IP resource you can freely detach and move to another ECS.
- **EIP:** a public IPv4 that is an **independent resource**. You can allocate, manage, associate, disassociate, and reassign an EIP to other compatible cloud resources, typically within the **same Region**.

"Static public IP" does **not** mean **kept forever**: it can be reclaimed when the instance is released, bandwidth is reduced to 0, or under certain stop modes. Changing public IP addresses must follow official guides. An EIP is more convenient when you need a stable public address across instance replacements.

**Example addresses:** `203.0.113.10` and `198.51.100.20` below belong to ranges reserved for **documentation examples**; they **are not real EIPs and must not be used to configure production services**.

### 2.3. Elastic IP Address (EIP)

An **EIP** is an independently purchased/allocated and managed public IPv4 that can be **associated** with supported resources such as:

- ECS in a VPC.
- Elastic Network Interface (ENI).
- Internet NAT Gateway.
- Supported Server Load Balancer types (CLB, ALB, NLB) following product configuration flows.
- High-availability Virtual IP (HaVip) in applicable cases.

Each EIP is a resource with an **Allocation ID**, **public IPv4 address**, **Region**, **association status**, **bandwidth**, **billing method**, and **target resource**. In principle, an EIP associates with one target at a time; to use it elsewhere, disassociate and reassociate it within product limits.

The "elastic" property refers to **independent lifecycle management and reassociation**, not automatic failover of the EIP to a healthier ECS when an instance dies. Automatic failover additionally requires monitoring, orchestration, and handling of active connections.

## 3. How Do Private IPs Work Inside a VPC?

### 3.1. VPC, vSwitch, Route Table, and ENI

| Component | Role Regarding IP Addresses |
| --- | --- |
| **VPC** | Region-level private network domain; contains CIDRs, route tables, and one or more vSwitches. |
| **vSwitch** | Zone-level subnet; allocates private IP ranges to ECS/ENIs and compatible resources. |
| **ENI** | ECS network interface; holds primary/secondary private IPv4s; some EIP mechanisms bind via ENIs. |
| **Route table** | Determines traffic destinations; subnets in the same VPC have appropriate local routes, while other traffic may need custom routes. |
| **Security group** | Filters inbound/outbound traffic on resources by rules and connection state; does not grant public IPs. |
| **Network ACL** | Adds vSwitch-level filtering when used; must check both forward and return directions. |
| **Private DNS / endpoint** | Resolves domain names to private network addresses per configuration; DNS records do not grant access permissions. |

~~~mermaid
flowchart TB
  subgraph VPC["VPC 10.20.0.0/16 — Region R1"]
    RT["vRouter / route table"]
    subgraph AZ1["Zone A — vSwitch 10.20.1.0/24"]
      WEB["ECS app — 10.20.1.10"]
    end
    subgraph AZ2["Zone B — vSwitch 10.20.2.0/24"]
      WORK["ECS worker — 10.20.2.10"]
    end
    WEB <--> RT
    WORK <--> RT
  end
  SG["Security group / ACL"] -.-> WEB
  SG -.-> WORK
~~~

Being in the **same VPC** enables vSwitches to connect internally across Alibaba Cloud's network, yet application connections can still be rejected by security groups, ACLs, or OS firewalls. Two ECS instances in **different VPCs** do not automatically see each other's private IPs; you must design interconnects such as VPC Peering or Cloud Enterprise Network (CEN) with non-overlapping CIDRs.

### 3.2. CIDR Planning Before Deployment

Suppose a system plans to expand to containers and use multiple Zones:

| Tier | Illustrative CIDR | Notes |
| --- | --- | --- |
| Application VPC | `10.20.0.0/16` | Room to create multiple subnets |
| Application vSwitch A | `10.20.1.0/24` | App ECS in Zone A |
| Application vSwitch B | `10.20.2.0/24` | App ECS in Zone B |
| Data vSwitch A | `10.20.11.0/24` | Database/cache depending on service config |
| Data vSwitch B | `10.20.12.0/24` | Supports multi-zone scenarios |
| Shared services VPC | `10.30.0.0/16` | Distinct range, ready for peering/CEN |

These ranges are a **sample design** and must be validated against all corporate networks, on-premises networks, and connected services prior to creation. Never choose a CIDR arbitrarily just because "my team isn't using it yet," as it could collide with partner networks, VPNs, or future VPCs.

**Private IP does not mean automatically safe:** if an instance is compromised or a trusted network link is abused, private IPs can still suffer unauthorized access. RAM, segmentation, SGs/ACLs, encryption, and patch management are still required.

## 4. Comparing Static Public IP and EIP

| Criterion | Private IPv4 on ECS | ECS Static Public IPv4 | EIP |
| --- | --- | --- | --- |
| Scope | Inside private network | Internet | Internet |
| Source | From vSwitch CIDR | ECS platform when configuring public bandwidth | Allocated independently as an EIP resource |
| Bound to | ENI of ECS | ECS instance | One supported association target (ECS/ENI/NAT gateway/SLB…) |
| Detach and move to another ECS | Not as a portable public IP | Cannot freely move | Can disassociate and reassociate subject to conditions |
| When ECS is released | Instance's private address is reclaimed | Static public IP bound to instance is reclaimed | EIP remains an independent resource until released |
| Visible inside OS | Usually visible on network interface | Public IP is usually NAT-mapped, not necessarily visible inside OS | When directly bound to ECS in NAT mode, OS usually **sees only private IP** |
| Cost | Per associated network/instance resources; check traffic type | ECS public bandwidth/traffic fees | Bandwidth/traffic fees; possible EIP retention and related fees |
| Scenario | ECS ↔ RDS, ECS ↔ ECS, internal workloads | Simple single ECS needing public Internet | Public IP needing independent lifecycle, backend swaps, or NAT/SLB |

### 4.1. Basic Constraints When Associating an EIP with ECS

- The ECS must belong to a **VPC** and reside in the **same Region** as the EIP.
- With **direct EIP-to-ECS association**, an ECS typically supports **one EIP**; the ECS must not simultaneously have a static public IP or another EIP. If multiple EIPs are needed on one ECS, **secondary ENI** options exist with specific limits and policy routing.
- The ECS must be in an allowed state, such as Running or Stopped per product documentation.
- An EIP directly attached to an ECS works in **NAT mode**: the public address maps to the private IP via Alibaba Cloud infrastructure, so running `ip addr` or `ipconfig` inside the host typically **does not show the EIP**.
- Associating an EIP does not automatically open application ports. Security groups, OS firewalls, listeners, and routes must match.

### 4.2. EIP Does Not Replace Private Addresses

An ECS has private IP `10.20.1.10` and illustrative EIP `203.0.113.10`:

```text
Inside ECS:
  eth0 -> 10.20.1.10            [private IPv4]

At Alibaba Cloud public gateway layer:
  203.0.113.10 <-> 10.20.1.10   [EIP NAT mapping]

Outside Internet:
  Requests to 203.0.113.10 -> can reach ECS
  If route/SG/OS/app allow and service is listening.
```

Do not manually configure `203.0.113.10` as an IP on `eth0` in normal NAT mode. Other ENI-attachment modes such as cut-through behave differently and have Region availability conditions; read the guide before applying.

## 5. Packet Flows: Direct EIP, SNAT, DNAT, and Load Balancers

### 5.1. Attaching an EIP Directly to ECS

This is the simplest method when a single server must expose a service or needs a fixed public address:

~~~mermaid
flowchart LR
  U["Internet Users"] -->|"HTTPS to EIP (example)"| EIP["EIP 203.0.113.10"]
  EIP -->|"NAT mapping"| ECS["Web ECS 10.20.1.10"]
  ECS -->|"Reply via EIP"| U
  SG["SG + OS firewall + web listener"] -.-> ECS
~~~

When a client connects to `203.0.113.10:443`, the network layer maps traffic to the ECS. The **Security group** must allow TCP/443 from the desired client set, the OS firewall must permit the port, and the application must listen on `0.0.0.0:443` or the appropriate private IP. Even if SG permits it, clients still cannot connect if the app is not running.

When replacing the ECS, keep the EIP and **reassociate** it to the new instance. Reassociation can interrupt active connections; to meet high SLAs, consider a load balancer with multiple backends and active failover procedures.

### 5.2. Private ECS Needing Outbound Internet Only: Internet NAT Gateway + SNAT

For instance, a worker does not serve Internet users yet must call a payment API or fetch updates. There is no need to attach an EIP directly to the worker. You can use an **Internet NAT Gateway** in the VPC:

~~~mermaid
flowchart LR
  subgraph VPC["VPC"]
    A["Worker ECS A 10.20.2.10"]
    B["Worker ECS B 10.20.2.11"]
    RT["Route table"]
    NAT["Internet NAT Gateway + SNAT"]
    A --> RT
    B --> RT
    RT --> NAT
  end
  NAT -->|"Source IP translated to EIP"| PUB["EIP 203.0.113.20"]
  PUB --> API["Public API on Internet"]
~~~

**SNAT (Source Network Address Translation)** replaces the packet's private **source IP** with an EIP (and usually changes the source port), recording connection state to route replies back to the right source machine. Multiple ECS instances can share one or more EIPs as their **egress** address.

Flow example:

1. ECS `10.20.2.10` sends a request to Internet host `198.51.100.20:443`.
2. The matching VPC route sends traffic to the Internet NAT Gateway.
3. SNAT translates the source IP to EIP `203.0.113.20` and records the session mapping.
4. The target host sees the request arriving from `203.0.113.20` and replies to this EIP.
5. NAT Gateway looks up the state table to forward the reply packet back to `10.20.2.10`.

**SNAT does not allow Internet hosts to initiate inbound connections to the worker**; this is a helpful property for keeping servers on private networks. You still need outbound SGs, OS routes, DNS, proxy/endpoint controls, and accurate NAT/route configuration.

### 5.3. Exposing One Port on a Private ECS: DNAT

**DNAT (Destination Network Address Translation)** on an Internet NAT Gateway translates the **destination IP/port** from an EIP to the private IP/port of an ECS. Example mapping:

```text
Internet: 203.0.113.20:8443
           |
           v (Internet NAT Gateway / DNAT)
Private:  10.20.1.10:443
```

DNAT is useful when exposing a specific service to the Internet without binding an EIP directly to the ECS. **Port mapping** forwards only selected ports; **IP mapping** has broader exposure and requires careful protection.

One NAT Gateway can have both SNAT and DNAT rules per service rules, yet **routes, rule scopes, and address/port conflict limits** must be verified. The DNAT backend ECS and NAT Gateway can reside in different Zones **within the same Region/VPC** subject to product conditions.

### 5.4. Production Web Services: Consider ALB/NLB

For web applications with multiple instances or multiple Zones, a generally better approach is an **Internet-facing ALB/NLB** with EIPs integrated/managed by the product per configuration. Internet traffic enters the load balancer; backend ECS instances keep **private IPs** and receive internal connections only from the load-balancing tier per security rules.

~~~mermaid
flowchart TB
  USERS["Internet Users"] --> DNS["Domain DNS"]
  DNS --> LB["Public ALB/NLB — EIP per service config"]
  subgraph VPC["Same-Region VPC"]
    LB --> A["App ECS A — private IP, Zone A"]
    LB --> B["App ECS B — private IP, Zone B"]
    A --> DB["RDS — private endpoint"]
    B --> DB
  end
  MON["Health checks"] -.-> LB
~~~

Load balancers provide request distribution and health checks, though **true HA** still depends on backends, data, Zones, and ALB/NLB deployment topology. Never bind a single EIP to one ECS and assume the system is multi-Zone fault tolerant.

### 5.5. Internet Access Mechanism Selection Table

| Requirement | Typically Suitable Option | What to Check |
| --- | --- | --- |
| Single lab ECS needing external SSH/Web | Static public IP or EIP on ECS | Restrict source IPs, ports, MFA/bastion; avoid `0.0.0.0/0` for SSH if unneeded |
| Single long-lived ECS that may be replaced | EIP attached to ECS | Same Region; prepare EIP transfer runbook and backend health verification |
| Multiple workers needing only Internet API calls | Internet NAT Gateway + EIP + SNAT | Routes, SNAT scope, connection limits, NAT/EIP costs |
| Expose only one port on a private ECS | NAT Gateway + EIP + DNAT | Port mapping, inbound SG, and OS firewall |
| Multi-backend / multi-zone website | Internet-facing ALB/NLB | Service-managed EIP, backend private IPs, health checks, TLS |
| ECS talking only to same-Region OSS/RDS | Prefer private endpoint / internal path if supported | No need for public IP just to connect to intra-region cloud services |
| Private connection between two VPCs | Peering/CEN or suitable private connectivity solution | Avoid overlapping CIDRs; configure routes and security groups |

## 6. Hands-On Procedure to Allocate and Attach an EIP to ECS

**Prerequisites:** an Alibaba Cloud account with permission to create and manage EIPs; an ECS **in a VPC** with no static public IP or EIP attached; a test budget and suitable security groups. Select the **same Region** for ECS and EIP.

### Step 1 — Identify Current Addresses

In the ECS Console, open the instance and note:

- `RegionId`, `InstanceId`, VPC ID, and vSwitch ID.
- Primary private IPv4, e.g., `10.20.1.10`.
- Public IP Address field: confirm there is no static public IP/EIP yet.
- Security group and operating system; which port the target service is listening on.

You do not remove the private IP to use an EIP; the EIP maps to the network interface in standard NAT mode.

### Step 2 — Allocate an EIP

In the **Elastic IP Addresses Console**, choose the matching Region and create an EIP:

1. Select the EIP type and ISP line supported in that Region.
2. Select `PayAsYouGo` or a suitable billing plan; configure bandwidth and `PayByTraffic` vs. `PayByBandwidth` based on actual needs.
3. Name/tag it by environment—e.g., `lab-eip-web-a`, owner, and planned release date.
4. Confirm allocation; record the **Allocation ID** and actual public IP.

**Never enter the example `203.0.113.10` as a requested address from Alibaba Cloud.** Real EIPs are allocated by the platform from available pools.

### Step 3 — Associate the EIP with ECS

1. In the EIP Console, select the allocated EIP and click **Associate with Resource**.
2. Choose resource type **ECS**, then pick the exact instance in the **same Region**.
3. Confirm association and monitor status. The `AssociateEipAddress` API is **asynchronous**: receiving a Request ID does not mean binding has finished.
4. Re-check in the Console or via `DescribeEipAddresses`. When `Status` returns `InUse`, the EIP is bound per API.

If the ECS has a static public IP, an EIP cannot be attached directly at the same time. Evaluate converting the static public IP to an EIP or adjusting public bandwidth properly; converting a **static public IP to an EIP can be irreversible**, so read product terms beforehand.

### Step 4 — Open Only Genuinely Required Ports

Suppose the ECS serves HTTPS on TCP/443. Check:

- **Security group inbound:** allow `TCP/443` only from intended client scopes; SSH `TCP/22` admin via bastion or a restricted trusted IP list.
- **OS firewall:** Linux/Windows rules allow the served port.
- **Web server:** process listens on the right address and port, with a valid TLS certificate.
- **Routing/DNS:** `A` record points to the active public IP; verify Internet routes and dependent network settings.
- **App restrictions:** never expose RDS, Redis, RabbitMQ, or data admin ports publicly just for convenience during testing.

**An EIP does not automatically configure HTTPS or firewalls.** Associating an EIP only provides addressing/Internet reachability, not application security.

### Step 5 — Verify Paths from Multiple Perspectives

On Linux ECS, check local IPs and listener states:

```bash
# Check private IP in the OS.
ip -4 addr show

# Check listening application ports.
ss -lntp

# Check routes and default gateway.
ip -4 route
```

Checking the **outbound public IP** requires a reliable independent service, e.g.:

```bash
curl -4 --connect-timeout 5 https://ifconfig.me
```

The result could be the ECS's EIP, a NAT Gateway's EIP, or another address depending on **routes, proxies, and egress policies**. Do not conclude inbound EIP works solely from `curl`'s output.

From a host **outside the VPC**, test the app endpoint on the exact port, e.g.:

```bash
# Replace <ACTUAL_EIP> with the public IP allocated by Alibaba Cloud.
curl -v --connect-timeout 5 https://<ACTUAL_EIP>/
```

When testing HTTPS by raw IP, the TLS certificate name may not match the IP; test using a **domain with a valid DNS record** and a certificate issued for that domain. Do not disable TLS checks in production tests to hide certificate errors.

### Step 6 — Detach the EIP When Finishing the Lab

Before disassociating:

1. Check applications, webhooks, VPNs, firewall allowlists, or DNS entries relying on the EIP.
2. Update DNS or stop the public service and wait for connections to drain as designed.
3. **Disassociate** the EIP from the ECS; verify it is detached.
4. If the public address is no longer needed, **Release** the EIP per its billing type. An **unassociated** EIP can still incur **address retention fees**, so disassociating alone **is not enough** to stop all charges.
5. Check billing, remaining resources, and old DNS `A` records so they do not point to an IP reassigned to someone else.

## 7. Terraform Example: Attaching an EIP to an Existing ECS

The HCL snippet below focuses on **creating an EIP and associating it** with an existing VPC ECS. The target ECS is passed via variable so Terraform neither creates nor destroys the ECS in this example. Authenticate with properly scoped credentials and keep secrets in supported Terraform Provider auth mechanisms.

```hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
      # Pin version to a provider release tested in your environment.
    }
  }
}

variable "region" {
  type    = string
  default = "ap-southeast-1"
}

variable "ecs_instance_id" {
  type        = string
  description = "VPC ECS ID in the same Region without an existing public IP"
}

provider "alicloud" {
  region = var.region
}

resource "alicloud_eip_address" "web" {
  address_name         = "lab-web-eip"
  payment_type         = "PayAsYouGo"
  internet_charge_type = "PayByTraffic"
  bandwidth            = "5"
}

resource "alicloud_eip_association" "web_to_ecs" {
  allocation_id = alicloud_eip_address.web.id
  instance_id   = var.ecs_instance_id
  instance_type = "EcsInstance"
}

output "eip_allocation_id" {
  value = alicloud_eip_address.web.id
}
```

**Explanation:**

- `alicloud_eip_address` creates an independent EIP, and `alicloud_eip_association` binds the EIP to the ECS.
- Both EIP and ECS must be in the same `region` managed by the provider; the ECS must not have another static public IP/EIP when binding directly.
- `PayAsYouGo` and `PayByTraffic` are **billable illustrative choices**, not fixed rates. `bandwidth` is a cap; check actual Region, account, and provider version limits.
- This code does not create security group rules, DNS, or a web server. **Attaching an EIP alone is not enough to serve HTTPS requests.**
- Check documentation for the **provider version in use** to confirm schemas and limits still match.

Execution workflow:

```bash
terraform init

# Pass a real ECS ID in the right Region, e.g. via CLI var or tfvars.
terraform plan -var='ecs_instance_id=i-xxxxxxxx'

# Apply only after reviewing plan, permissions, and cost.
terraform apply -var='ecs_instance_id=i-xxxxxxxx'

# When finishing the lab, preview which resources will be destroyed first.
terraform plan -destroy -var='ecs_instance_id=i-xxxxxxxx'
terraform destroy -var='ecs_instance_id=i-xxxxxxxx'
```

With this template, `destroy` disassociates and requests releasing the Terraform-managed EIP. **Do not** bundle production ECS data, DNS, or live serving resources into an unreviewed destroy. If using a Subscription EIP, release rules differ; inspect billing and actual status carefully.

## 8. Safe Operations, Cost, and Scalability

### 8.1. Separating Public and Private Tiers

Example e-commerce system on Alibaba Cloud:

```text
                    INTERNET
                        |
               Public ALB/NLB
                        |
                 VPC 10.20.0.0/16
                  /            \
         app-vSwitch A        app-vSwitch B
          ECS API A            ECS API B
             |                   |
             +-------RDS---------+     (private endpoint)
             |
        worker-vSwitch
         ECS worker (no public IP)
             |
         Route -> NAT Gateway -> EIP -> External API
```

Keep the **web entry** tier handling public traffic, the **application/database** tiers on private IPs, and workers using SNAT. Avoid attaching EIPs to individual servers merely because internal network routing has not been designed. For Alibaba Cloud services such as OSS/RDS, look for **private endpoints** or internal connectivity options where available to avoid routing through the Internet unnecessarily.

### 8.2. Security Groups and Least Privilege

| Resource | Traffic to Allow | What to Avoid |
| --- | --- | --- |
| Web ECS via EIP | Inbound 443 from intended clients; outbound per need | Opening SSH/RDP and admin ports to the whole Internet |
| Worker ECS via SNAT | Outbound to required domains/IPs/ports; DNS/proxy controls | Assuming SNAT replaces all outbound policies |
| Private app ECS | Traffic from ALB/NLB or service mesh per rules | Using public IPs for traffic between tiers |
| Private database | Only from permitted app security groups/addresses | Attaching a public IP for easier internal app access |
| NAT Gateway | Only scoped SNAT/DNAT rules | Creating "all ports" DNAT when only HTTPS is needed |

When external ECS administration is needed, use a **bastion host**, secure console management access, or a private VPN solution. Enable access logs and alerts for security group changes, EIP attachments/detachments, and public bandwidth spikes.

### 8.3. EIP Costs to Evaluate Before Provisioning

EIPs offer several billing models, typically including:

- **Pay-by-data-transfer** (`PayByTraffic`): billed per GB of outbound public Internet transfer; suited for unpredictable traffic and requires periodic monitoring.
- **Pay-by-bandwidth** (`PayByBandwidth`): billed by provisioned bandwidth cap over time; suited for steady traffic patterns.
- **EIP configuration/public IP retention fee:** may apply when an EIP is allocated but unassociated, or on association types ineligible for fee waivers. Waiver conditions depend on resource type and thresholds under current policies.
- **Additional charges:** Internet NAT Gateway has instance/CU fees, ALB/NLB has service fees, and data transfers and shared bandwidth may be billed per related product.

**Never assume "an unattached EIP is free."** Under pay-as-you-go, holding an idle EIP can still incur charges. Furthermore, two resources in the same VPC communicating via **public EIPs** may be billed as public traffic, whereas accessing via private IPs/endpoints has different costs and paths.

Terms and unit prices vary by **Region, time, billing method, account type, quotas, and pricing plans**. When budgeting, use the Alibaba Cloud Pricing/Billing Console with your exact configuration; do not hardcode a USD/hr figure in long-term designs.

### 8.4. Technical Scope and Limits

- **EIP is a Region-level resource.** An EIP cannot be moved from one Region to another by changing a setting; cross-Region DR requires planning IP/DNS and public endpoints in the standby Region.
- **A single EIP does not provide HA.** If bound to a stopped ECS, traffic has no live backend. Use a multi-backend load balancer or automated failover per SLA targets.
- **One direct EIP per ECS** is the standard rule; needing multiple public IPs requires configuring ENIs/secondary private IPs, checking quotas, and policy routing.
- **SNAT has port/connection limits.** Many workers hitting one target concurrently can exhaust source ports or bandwidth; monitor the NAT Gateway and add EIPs/adjust configs as needed.
- **Bidirectional paths:** a server calling the Internet successfully does not prove external clients can initiate connections into the server. Verify inbound and outbound independently.

## 9. IP and EIP Troubleshooting Table

| Symptom | Possibilities to Check | Verification Direction |
| --- | --- | --- |
| ECS has private IP yet no Internet access | No public egress, missing NAT/SNAT, missing route | Check EIP/static public IP, NAT Gateway, SNAT rule, `0.0.0.0/0` route |
| Newly allocated EIP cannot reach ECS | EIP association incomplete, wrong ECS/Region | Check Allocation ID, target instance, `Status: InUse` |
| EIP missing from `ip addr` output | EIP bound to ECS in NAT mode | Normal behavior; verify in Console/API and test outbound public IP |
| Cannot bind EIP to ECS | Region mismatch, ECS already has static public IP/EIP, unsupported state | Compare RegionId, existing public IP, ECS status |
| Reachable only via private IP | Inbound SG, OS firewall, listener, DNAT, DNS, or wrong EIP | Test from outside VPC; check which interface/port app listens on |
| Domain DNS points wrong | `A` record points to old IP or TTL/cache | Check authoritative DNS, current record, and TTL |
| Outbound API sees different IP than expected | ECS goes via NAT Gateway/proxy, or has multiple ENIs/routes | Check routes, proxy, source IP mapping, and egress NAT |
| Internet NAT Gateway has EIP yet workers lack Internet | Missing SNAT, route not pointing to NAT Gateway, outbound SG | Check layer by layer: route → SNAT → EIP → security |
| DNAT to ECS rejected | Wrong private port/IP mapping or SG/OS firewall closed | Check EIP:port → privateIP:port, TCP listener, and inbound rules |
| EIP stops working after replacing server | Not re-associated or stale sessions remain | Check association; expect session interruption during swap |
| Costs keep rising after detaching EIP | EIP still exists and incurs retention fee | Check unassociated EIPs, billing, and release if unused |
| Same-region RDS/OSS slow over EIP | App uses public endpoint instead of private endpoint | Check endpoint docs, Region, and actual traffic path |

**Recommended investigation sequence:** trace **client → target (IP:port) → protocol → Region/VPC → route → NAT/EIP → SG/ACL → OS firewall → application → logs**. If an API returns permission errors, add the **RAM/bucket policy** layer; if the domain is wrong, add the **DNS** layer. Keeping layers distinct avoids opening entire security groups just to "retry."

## 10. Scenario Exercise: Designing Public/Private IPs for an Application

**Context:** an enterprise deploys an online learning platform on Alibaba Cloud comprising:

- Two web ECS instances in Zone A and Zone B behind a public HTTPS load balancer.
- One RDS MySQL serving only the two ECS instances and internal business systems.
- Two worker ECS instances needing to call a public payment API yet **accepting no Internet-initiated inbound connections**.
- One jump host ECS for operations staff, accessible only to approved personnel.
- Resources reside in VPC `10.20.0.0/16`; the company plans to open another VPC later for staging.

### 10.1. Design Requirements

1. Divide the VPC CIDR into at least four vSwitches by Zone and role; calculate usable IPv4 addresses in a `/24` vSwitch after subtracting system IPs.
2. Select Internet access mechanisms for **web**, **worker**, **RDS**, and **jump host**. Explain which components need a direct EIP and which use ALB/NLB or SNAT.
3. Draw the flow of an HTTPS request from the Internet to backend web ECS; separately draw the flow of a worker ECS calling an external Internet API.
4. State minimal SG rules and ports; explain how the Internet is prevented from connecting directly to RDS and workers.
5. One web ECS must be replaced without changing the domain's IP. Would you pick a direct EIP on ECS or a load balancer? State conditions for failover and potential downtime.
6. Operations notices `curl` on an ECS returns a different IP than the EIP they just bought. List at least four possible causes and the sequence of commands/console checks to perform.
7. When ending the test, describe step by step how to drain traffic, detach the EIP, release the EIP, and audit DNS/billing.
8. If peering the staging VPC with the production VPC later, what must be checked regarding **non-overlapping CIDRs**, routes, and security groups?

### 10.2. Evaluation Rubric

A solid answer should demonstrate:

| Criterion | Signs of Mastery |
| --- | --- |
| IP scope | Private IPv4 inside vSwitch, public IP/EIP for Internet; no direct EIP on internal RDS |
| Paths | Distinguishes direct EIP on ECS, Internet NAT Gateway SNAT, and DNAT; never confuses ingress with egress |
| Security | Worker ECS and RDS have no exposed public ports; SG/OS firewall directions are accurate |
| HA | Web has multiple ECS instances and LB/health checks; recognizes swapping an EIP does not guarantee HA |
| Math | A `/24` vSwitch yields 252 assignable IPv4 addresses under system reservation rules |
| Operations | Checks Region, EIP status, routes, DNS, and costs before/after testing |

### 10.3. Self-Check Questions

1. An ECS has private IP `10.20.1.10` with no EIP or public NAT egress. Can it reach the Internet directly using this IP?
2. Must an EIP appear in `ip addr` output when attached to an ECS in NAT mode?
3. What is the main difference between an ECS static public IP and an EIP?
4. Why consider ALB/NLB over a single EIP bound to one ECS when serving HTTPS across two ECS instances in two Zones?
5. Is an EIP on a NAT Gateway enough for all private ECS instances to reach the Internet, or what else is required?
6. If you disassociate an EIP and forget to release it, what type of charge can still accrue?
7. Can an EIP in the Singapore Region be associated with an ECS in another Region simply by changing `InstanceId`?
8. An ECS has an EIP yet port 443 remains unreachable; what are the first three layers to check?

**Answer guidance:** (1) No, an Internet egress mechanism is needed; (2) no, NAT mode usually hides the EIP from the OS; (3) EIP has an independent lifecycle and can be reassociated; (4) multiple backends, health checks, and controlled failover; (5) matching routes and SNAT rules are needed; (6) EIP retention fee, depending on policy; (7) no, EIP and target must share the same Region; (8) association/route, SG/OS firewall, and application listener, plus DNS if accessing by domain.

## 11. Key Takeaways and Reference Sources

**Private IPs operate inside the VPC; static public IPs allocated to ECS are tied to instance lifecycle; EIPs are public IPv4 addresses with independent lifecycles that can move between compatible resources in the same Region.** Direct EIPs suit exposing a single endpoint; Internet NAT Gateway + SNAT typically suits multiple private hosts needing outbound Internet; ALB/NLB suits multi-backend production web apps. Always pair addressing with routes, security groups, DNS, monitoring, and cost control.

### Official Documentation

- [Alibaba Cloud ECS — ECS instance IP addresses](https://www.alibabacloud.com/help/en/ecs/user-guide/ip-address/)
- [Alibaba Cloud VPC — VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch)
- [Alibaba Cloud ECS — VPC overview](https://www.alibabacloud.com/help/en/ecs/user-guide/vpc/)
- [Alibaba Cloud EIP — What is an Elastic IP Address?](https://www.alibabacloud.com/help/en/eip/product-overview/what-is-eip)
- [Alibaba Cloud ECS — Static public IP](https://www.alibabacloud.com/help/en/ecs/user-guide/public-ip-address)
- [Alibaba Cloud ECS — Convert static public IP to EIP](https://www.alibabacloud.com/help/en/ecs/user-guide/convert-the-public-ip-address-of-an-instance-in-a-vpc-to-an-eip)
- [Alibaba Cloud EIP — Associate an EIP with a resource](https://www.alibabacloud.com/help/en/eip/bind-an-eip-to-a-cloud-resource/)
- [Alibaba Cloud EIP — EIP billing](https://www.alibabacloud.com/help/en/eip/billing-overview)
- [Alibaba Cloud EIP — EIP features and limits](https://www.alibabacloud.com/help/en/eip/support/faq-on-features-benefits-and-limits)
- [Alibaba Cloud NAT Gateway — Internet access with SNAT/DNAT](https://www.alibabacloud.com/help/en/nat-gateway/user-guide/use-internet-nat-gateway-for-public-network-access)
- [Alibaba Cloud EIP — AssociateEipAddress API](https://www.alibabacloud.com/help/en/eip/developer-reference/api-vpc-2016-04-28-associateeipaddress-eips)
- [Terraform Registry — alicloud_eip_address](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/eip_address)
- [Terraform Registry — alicloud_eip_association](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/eip_association)
