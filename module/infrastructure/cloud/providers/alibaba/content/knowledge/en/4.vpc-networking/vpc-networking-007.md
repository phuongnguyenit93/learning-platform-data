# NAT Gateway with SNAT and DNAT on Alibaba Cloud

## 1. Context and Objectives

In an application running on Alibaba Cloud, **ECS** instances or container pods on a private network often need to download packages, call payment APIs, or send data to external services. Conversely, some internal services need to accept incoming requests from the Internet. Assigning public IP addresses to every server makes it difficult for operations teams to manage addresses, traffic flows, and costs.

**NAT Gateway** solves this problem by translating IP addresses and, when necessary, packet ports. With an **Internet NAT Gateway**, multiple private resources can share one or more **Elastic IP Addresses (EIPs)** to connect to the Internet. With a **VPC NAT Gateway**, addresses are translated to **private NAT IPs** for connecting to other private networks—commonly used in hybrid cloud setups or for handling overlapping CIDRs. This lesson is part of the **VPC Networking Fundamentals** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, helping learners deploy applications across ECS, OSS, RDS, containers, or serverless with secure network flows, observability, and cost control.

After this lesson, learners can:

1. Distinguish **SNAT** and **DNAT**, connection initiation direction, and which address fields are translated.
2. Design an Internet NAT Gateway for private ECS instances to access the Internet and receive inbound connections for a service.
3. Properly configure the components: VPC, vSwitch, route table, EIP, SNAT entries, DNAT entries, and Security Groups.
4. Explain return-connection handling, egress source priority, rule scopes, and port limits.
5. Distinguish Internet NAT Gateway from VPC NAT Gateway and from products such as directly attached EIPs or Load Balancers.
6. Diagnose route errors, firewall blocks, unmatched SNAT rules, wrong DNAT ports, port exhaustion, and unexpected charges.
7. Execute a lab covering creation, verification, monitoring, and resource decommissioning.

## 2. Foundational Concepts

| Concept | Practical Meaning |
|---|---|
| VPC | Region-scoped virtual private network |
| vSwitch | VPC subnet in a single zone |
| Private IP | Address inside a VPC; not routable from the Internet on its own |
| EIP | Public IPv4 address that can be associated with supported resource types |
| Internet NAT Gateway | Managed gateway translating between private IPv4 and EIPs for Internet traffic |
| VPC NAT Gateway | Managed gateway translating between private IPv4 and NAT IPs for communicating with other private networks |
| SNAT | **Source Network Address Translation**: translates the packet's source address on outbound traffic |
| DNAT | **Destination Network Address Translation**: translates the packet's destination address on inbound traffic |
| SNAT entry | Rule specifying which sources are translated to which address(es) |
| DNAT entry | Rule specifying which external address/port forwards to which private IP/port |
| Route table | Table specifying the next hop for traffic to a destination range |
| Security Group | Rule set allowing/denying traffic for attached resources |

**NAT is not a firewall, VPN, application proxy, or load balancer.** It translates address information. Actual reachability still depends on routes, Security Groups, network ACLs, host policies, and destination services. SNAT helps reduce direct exposure of private IPs, but is not a reason to skip outbound controls.

### 2.1. Distinguishing the Two Types of NAT Gateway

| Criterion | Internet NAT Gateway | VPC NAT Gateway |
|---|---|---|
| Primary target | Public Internet | Other private networks, including on-premises/hybrid |
| Translated address | Associated public EIP | NAT IP from a configured address range |
| SNAT | Uses EIP for Internet egress | Uses NAT IP to access private networks outside local source scope |
| DNAT | EIP:port forwards to private IP:port | NAT IP:port forwards to private IP:port |
| Required components | EIP, route to Internet NAT Gateway | Bidirectional routes, CEN/VPN/Express Connect or other private link if needed |
| Use cases | Private ECS calling SaaS APIs; exposing an internal service | Connecting to a datacenter expecting a fixed IP; handling overlapping CIDRs |
| Notes | EIP incurs separate charges; control Internet exposure | Does not create private links or open Internet access by itself |

Most subsequent examples use **Internet NAT Gateway**. The principles of translating source/destination fields are similar for VPC NAT Gateway, while addresses, routes, and communication scopes differ.

## 3. SNAT: Allowing Private Hosts to Initiate Internet Access

Suppose an ECS at private IP **10.20.1.10** wants to connect to an HTTPS service at **198.51.100.25:443**. The Internet NAT Gateway has EIP **203.0.113.10** and an SNAT rule covering the ECS. These public addresses belong to documentation-only ranges and are not usable live addresses.

~~~mermaid
flowchart LR
    ECS["Private ECS\n10.20.1.10:52346"] -->|1. Outbound packet\n10.20.1.10:52346| ROUTE["Route table\nNext hop: NAT Gateway"]
    ROUTE --> NAT["Internet NAT Gateway\nSNAT + session table"]
    NAT -->|2. Egress packet\n203.0.113.10:40001| API["Internet Service\n198.51.100.25:443"]
    API -->|3. Reply\nto 203.0.113.10:40001| NAT
    NAT -->|4. Reverse translate\nto 10.20.1.10:52346| ECS
~~~

**Processing flow**:

1. ECS opens a connection from **10.20.1.10:52346** to **198.51.100.25:443**.
2. The route table attached to the ECS's vSwitch directs Internet-bound traffic to the NAT Gateway.
3. The matching SNAT entry replaces the source IP with EIP **203.0.113.10** and may translate the source port to **40001** to avoid connection collisions.
4. The gateway records the session mapping; the external service sees the connection arriving from the EIP.
5. Replies arrive at the translated EIP:port. The gateway looks up the session, restores the private IP/port, and forwards back to the ECS.

| Packet Field | Before SNAT | After SNAT |
|---|---|---|
| Source IP | 10.20.1.10 | 203.0.113.10 |
| Source port | 52346 | 40001 (illustrative) |
| Destination IP | 198.51.100.25 | 198.51.100.25 |
| Destination port | 443 | 443 |
| Protocol | TCP | TCP |

A session is typically identified by protocol, source IP/port, and destination IP/port (**5-tuple**). Return traffic for an established session is reverse-translated via the session table. **SNAT does not turn an ECS into a public server accepting arbitrary new connections from the Internet**; exposing a service requires an inbound solution such as DNAT or a load balancer.

### 3.1. SNAT Entry Scope

An Internet NAT Gateway can create SNAT rules at these scopes:

| Scope | Covered Targets | When Appropriate? |
|---|---|---|
| VPC | Sources inside the VPC per rule conditions | Small environments with a shared egress policy |
| vSwitch | Instances/ENIs inside the selected vSwitch | Allowing only application subnets out to the Internet |
| ECS instance/ENI | A specific instance or interface | Per-workload controlled egress |
| Custom CIDR | User-defined source range | Hybrid networks, multi-VPC, or custom ranges |

Selecting an SNAT scope only defines **which sources are eligible for translation**. A host can actually reach the Internet via NAT only when **its route leads to the NAT Gateway** and network/destination controls permit it.

If multiple SNAT entries have overlapping source ranges, **longest prefix match** applies: a `/32` for a specific ECS IP takes priority over a `/24` vSwitch; `/24` takes priority over a `/16` VPC. In design, avoid unnecessary overlapping rules because they complicate operations and cost attribution.

### 3.2. Egress Address and Priority

An ECS may have multiple paths to the Internet: its own public IP, a directly attached EIP, an address from DNAT IP mapping, or SNAT on a NAT Gateway. For Internet NAT Gateway, current documentation defines egress precedence as follows:

1. Static public IP of the ECS or EIP directly bound to the ECS/ENI.
2. EIP of a DNAT **IP mapping (Any Port)** if the ECS uses IP mapping.
3. EIP chosen in the matching **SNAT entry**.

Therefore, if an ECS has its own EIP, adding an SNAT entry does not make its Internet traffic use the NAT Gateway's EIP. When verifying IP whitelists with third parties, always measure the **actual public egress IP** instead of guessing from rules alone.

### 3.3. Configuring Multiple EIPs

An SNAT entry can use one or more EIPs bound to the gateway. Alibaba Cloud distributes sessions across those EIPs via connection distribution; **it does not guarantee traffic is split evenly**.

The **EIP Affinity** option helps a private IP consistently use the same EIP for a given destination IP under supported conditions. This helps when partner systems require a consistent egress IP, though it can increase port exhaustion risk when many sessions hit the same destination. Monitor **ErrorPortAllocationCount** and consider adding more EIPs or optimizing connection reuse.

## 4. DNAT: Exposing a Private Service Externally

DNAT is used when an Internet client must initiate connections to a service inside the VPC. For example, a web host at private IP **10.20.2.20** listens on TCP/8443. We want clients to access HTTPS via EIP **203.0.113.10**, public port **443**.

~~~mermaid
flowchart LR
    CLIENT["Internet Client\n198.51.100.80"] -->|1. TCP to\n203.0.113.10:443| NAT["Internet NAT Gateway\nDNAT"]
    NAT -->|2. Translate dst to\n10.20.2.20:8443| ECS["Private ECS\n10.20.2.20:8443"]
    ECS -->|3. Session reply| NAT
    NAT -->|4. Reverse translate\nto client| CLIENT
~~~

| Packet Field | Before DNAT | After DNAT |
|---|---|---|
| Source IP | 198.51.100.80 | Preserved along forwarding flow; verify source IP in actual logs |
| Destination IP | 203.0.113.10 | 10.20.2.20 |
| Destination port | 443 | 8443 |
| Protocol | TCP | TCP |

DNAT is identified by **EIP + protocol + public port** on the receiving side and **private IP + private port** on the backend side. NAT Gateway maintains mappings so connection replies return to the exact client.

### 4.1. Port Mapping vs. IP Mapping

| Mode | How It Works | Example |
|---|---|---|
| **Specific Port / Port Mapping** | Forwards one external port and protocol to a specific private port | EIP:443/TCP → 10.20.2.20:8443/TCP |
| **Any Port / IP Mapping** | Translates all traffic sent to the EIP to a single private backend | EIP → 10.20.2.20 for all supported ports |

**Port mapping** is suitable for exposing specific ports and can share an EIP across multiple services on different ports within product limits. **IP mapping** dedicates the EIP to one backend, and **that EIP cannot be used for SNAT entries or other DNAT entries**.

In an **Internet NAT Gateway**, one EIP can be shared between **SNAT and port-mapping DNAT**; however, port collisions and SNAT port allocation rules must be avoided. External DNAT ports **greater than 1024** sharing an EIP with SNAT may require configuring **port break / Remove Port Limits** per product documentation, and changing that setting may interrupt active SNAT connections. A safe learning practice is using public port 443 and restricting allowed sources; if multiple services are needed, evaluate separate EIPs or a load balancer.

### 4.2. Can DNAT Replace a Load Balancer?

DNAT forwards packets by IP/port. It **does not provide multi-host backend selection, application health checks, or HTTP traffic routing** like ALB. If a service needs multiple ECS/pods, TLS termination, health checks, and host/path routing, consider **Application Load Balancer (ALB)** or **Network Load Balancer (NLB)** depending on the architecture.

DNAT fits single-host services, custom ports, appliances, or labs needing address translation. In production, exposing admin ports such as SSH/RDP directly to the Internet carries high risk; use Workbench, VPN, bastion hosts, or properly authenticated internal access instead.

## 5. How Does NAT Gateway Work Together with Route Tables?

**Routes determine where packets travel; SNAT/DNAT determines how address fields are rewritten once packets reach the gateway.** Configuring a rule while forgetting the route is a very common error.

### 5.1. Routes for Internet NAT Gateway

Suppose:

- VPC: **10.20.0.0/16**.
- Application vSwitch: **10.20.1.0/24**.
- Source ECS: **10.20.1.10**.
- Internet NAT Gateway resides in the same VPC and has an EIP.
- Goal: ECS reaches the Internet via SNAT.

The route table applied to the ECS's vSwitch must have a route directing Internet traffic to the Internet NAT Gateway. Common entries:

| Destination CIDR | Next Hop | Purpose |
|---|---|---|
| 10.20.0.0/16 | Local/system route | Intra-VPC communication |
| 0.0.0.0/0 | Internet NAT Gateway | Reach IPv4 addresses outside more specific routes |

Alibaba Cloud may **automatically add a 0.0.0.0/0 route to the system route table** when creating the first Internet NAT Gateway in a VPC if no default route exists yet. If the vSwitch uses a **custom route table**, or the system route table already has a default route, you must check and add/update the path per policy. Do not assume creating a gateway automatically routes every vSwitch through it.

When multiple routes match, **longest prefix match** picks the more specific destination. For instance, a **198.51.100.0/24** route to another appliance takes precedence over default route **0.0.0.0/0**. If unintended, fix the routing design.

You can use specific destination CIDRs when only a known public range is required instead of opening `0.0.0.0/0` to everything. This narrows egress scope, though it does not replace Security Groups, firewalls, or application authorization.

### 5.2. VPC NAT Gateway Must Have Bidirectional Routes

For private/hybrid connectivity, VPC NAT Gateway does not create VPN, CEN, or leased lines on its own. You need:

- A route from ECS to the peer network range with **next hop = VPC NAT Gateway** to perform SNAT.
- A route inside the peer network back to the **NAT IP/CIDR** so replies and DNAT requests reach the gateway.
- Actual interconnectivity between the two networks via CEN, VPN Gateway, Express Connect, or a supported private link.
- Security rules, non-overlapping CIDRs by design, and verified bidirectional routing.

If packets travel outbound yet the peer has no return route to the NAT IP, connections still fail. This causes many hybrid-cloud failures that editing SNAT/DNAT rules alone cannot fix.

## 6. Prerequisites Before Configuration

| Requirement | Internet NAT Gateway + SNAT | Internet NAT Gateway + DNAT |
|---|---|---|
| VPC/vSwitch | Suitable VPC and vSwitches for gateway and sources | VPC and reachable private backend |
| NAT Gateway | Created and available | Created and available |
| EIP | Same region, bound to gateway, sufficient bandwidth | Same region, bound to gateway |
| Route | Source vSwitch routes to gateway | Return path and network conditions satisfied |
| Rule | SNAT entry covers source IP | DNAT entry has right EIP/protocol/port/backend |
| Security Group | Permits egress and corresponding return traffic | Permits ingress to backend port from intended sources |
| Application | Valid DNS and reachable destination service | Service listening on private IP/port; proper host firewall |
| Observability | Session/port metrics, traffic, cost | Backend logs, gateway metrics, connection traces |

**NAT Gateway uses a vSwitch to allocate private IP addresses for the gateway itself.** When binding EIPs, newer gateways may consume private addresses from the gateway's vSwitch, so leave enough free IPs. Choosing a vSwitch when creating a NAT Gateway **does not limit SNAT scope to only that vSwitch**: SNAT scope is controlled by SNAT entries, while source vSwitch route tables decide whether packets reach the gateway.

## 7. Configuring SNAT via the Alibaba Cloud Console

Goal: two private ECS instances in the same vSwitch access the Internet through one shared EIP. Steps follow the Alibaba Cloud NAT Gateway interface; button labels may vary by Console version and region.

**Sample data:**

| Item | Example Value |
|---|---|
| Region | Singapore (ap-southeast-1) |
| VPC | 10.20.0.0/16 |
| Application vSwitch | 10.20.1.0/24 |
| ECS-A | 10.20.1.10, no direct EIP/public IP |
| ECS-B | 10.20.1.11, no direct EIP/public IP |
| NAT EIP | 203.0.113.10 (illustrative address; allocate real EIP) |
| SNAT scope | Application vSwitch |
| Egress route | 0.0.0.0/0 → Internet NAT Gateway |

### Step 1 — Verify Network and Account

1. In the VPC Console, verify the VPC/vSwitch and the route table attached to the application vSwitch.
2. Confirm ECS instances have no direct public IP/EIP if the goal is using the gateway as the sole egress IP.
3. Check that Security Groups permit outbound TCP 443/80 per policy and DNS works.
4. Estimate NAT Gateway, EIP, and traffic costs and verify regional service quotas.

### Step 2 — Create an Internet NAT Gateway

1. Open **NAT Gateway → Internet NAT Gateway → Create Internet NAT Gateway**.
2. Select region, VPC, a vSwitch for the NAT Gateway, billing method, and disaster recovery option.
3. For multi-zone systems, evaluate cross-zone mode; do not pick single-zone solely for lower fees if availability requirements prohibit it.
4. Allocate a new or select an existing **same-region EIP** and bind it to the Internet NAT Gateway.
5. Verify the gateway is active and the EIP shows successfully bound.

An EIP bound to a NAT Gateway cannot be simultaneously bound directly to another ECS.

### Step 3 — Create an SNAT Entry

1. On the gateway page, choose **Configure SNAT → Create SNAT Entry**.
2. Choose **Specify vSwitch** scope and select **10.20.1.0/24**.
3. Pick the EIP bound to the gateway and give the rule a descriptive name.
4. Create the rule and wait for status **Available** before testing connectivity.

Do not select VPC scope if only one vSwitch is permitted Internet access; an overly broad rule could cover hosts in data or management zones.

### Step 4 — Verify the Route Table

Open the route table associated with the ECS vSwitch:

- If a default route to the exact NAT Gateway ID already exists, keep it.
- If the vSwitch uses a custom route table without a matching route, add destination **0.0.0.0/0**, next hop **NAT Gateway**, and pick the exact gateway.
- If a default route already points to a different next hop, do not add a duplicate route; update the routing design intentionally.
- Verify no longer-prefix route accidentally diverts test traffic elsewhere.

### Step 5 — Test from Private ECS

Run in the ECS terminal (via Workbench or an approved management channel):

~~~bash
# Test DNS and outbound HTTPS to the Internet.
curl -I --connect-timeout 5 --max-time 15 https://www.alibabacloud.com

# Check the public IPv4 seen by external websites.
curl -4 --connect-timeout 5 --max-time 15 https://api.ipify.org
~~~

The second command should return the **NAT Gateway's real EIP** if the ECS routes via SNAT without another higher-priority egress path. If the IP-echo service is unreachable, check against an enterprise-controlled egress test endpoint. Never treat a failed `ping` as proof that SNAT is broken: many networks drop ICMP even while HTTPS works.

Inspect NAT Gateway CloudMonitor metrics for new traffic and sessions. Test from ECS-B as well to prove both sources share the egress IP.

## 8. Configuring DNAT to Accept Inbound Traffic to a Service

Goal: Internet clients access **HTTPS via EIP:443**, and the gateway forwards traffic to private ECS app **10.20.2.20:8443**. In production, ALB/NLB is recommended if load balancing, certificate handling, or multi-backend health checks are needed.

### Step 1 — Prepare the Backend

1. ECS `10.20.2.20` runs an app listening on TCP **8443** with TLS configured per design.
2. Test internally over a valid private path to confirm the service works before exposing it.
3. Security Groups and host firewalls permit the backend port only from intended source scopes. To restrict access, ingress policy must account for the actual forwarded source address and app capabilities; never open to the whole Internet out of habit.
4. Distinguish the instance's private IP from the public EIP bound to the NAT Gateway.

### Step 2 — Create a DNAT Entry

1. In **Internet NAT Gateway → Configure DNAT → Create DNAT Entry**, choose the gateway's EIP.
2. Select **Specific Port**.
3. Set **Public Port / Frontend Port = 443**, **Private Port / Backend Port = 8443**, **Protocol = TCP**.
4. Select the backend ECS/ENI or enter private IP **10.20.2.20**.
5. Name and create the rule; wait for status **Available**.

A DNAT entry is uniquely keyed by **EIP + public port + protocol**. You cannot declare the exact same tuple for two backends on the same gateway to load balance. For multiple backends, use a load balancer.

### Step 3 — Test from an External Network

Use a test host **outside the VPC**, such as an Internet-connected test machine permitted to access the service. With the real EIP and valid TLS setup:

~~~bash
# Replace <REAL_EIP> with the EIP assigned to the gateway.
curl -v --connect-timeout 5 --max-time 15 https://<REAL_EIP>/
~~~

If the TLS certificate is issued for a domain, use a domain pointing to the EIP and validate domain/certificate matching rather than expecting raw IP access to validate cleanly. For endpoints on another port, specify the port in the URL.

**Inspect backend logs** to confirm requests actually reached the ECS: NAT Gateway reporting `Available` does not prove the app is healthy. Tests must verify both responses and connection security.

### Step 4 — Verify the Return Path

If requests reach the backend yet responses never reach the client:

- Check session state and routing/security rules.
- Check that the backend does not force an anomalous outbound path or use multiple interfaces causing asymmetric return routing.
- Inspect application logs, host firewalls, and NAT metrics.
- Do not blindly add duplicate SNAT rules or change all default routes before identifying root cause.

DNAT is stateful per session; ensuring proper round-trip routing is more important than merely seeing SYN arrive at the application port.

## 9. Infrastructure as Code Example for Internet NAT Gateway

IaC makes changes reviewable, reproducible, and less prone to manual mistakes. The Terraform snippet below illustrates **VPC → vSwitch → Internet NAT Gateway → EIP association → SNAT** using Alibaba Cloud Terraform provider resources. This is a learning example for an authorized sandbox with quotas; it omits ECS, Security Groups, custom route tables, budget guards, or org policies.

~~~hcl
terraform {
  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "region" {
  type = string
}

variable "zone_id" {
  type = string
}

provider "alicloud" {
  region = var.region
}

resource "alicloud_vpc" "lab" {
  vpc_name   = "nat-lab-vpc"
  cidr_block = "10.20.0.0/16"
}

resource "alicloud_vswitch" "lab" {
  vswitch_name = "nat-lab-vswitch"
  vpc_id       = alicloud_vpc.lab.id
  zone_id      = var.zone_id
  cidr_block   = "10.20.1.0/24"
}

resource "alicloud_nat_gateway" "internet" {
  nat_gateway_name = "nat-lab-internet"
  vpc_id           = alicloud_vpc.lab.id
  vswitch_id       = alicloud_vswitch.lab.id
  payment_type     = "PayAsYouGo"
  network_type     = "internet"
  nat_type         = "Enhanced"
}

resource "alicloud_eip_address" "egress" {
  address_name = "nat-lab-egress"
}

resource "alicloud_eip_association" "egress" {
  allocation_id  = alicloud_eip_address.egress.id
  instance_id    = alicloud_nat_gateway.internet.id
  instance_type  = "Nat"
}

resource "alicloud_snat_entry" "lab" {
  snat_table_id     = alicloud_nat_gateway.internet.snat_table_ids
  source_vswitch_id = alicloud_vswitch.lab.id
  snat_ip           = alicloud_eip_address.egress.ip_address

  # Entry must be created only after the EIP is bound to the gateway.
  depends_on = [alicloud_eip_association.egress]
}
~~~

**Important points:**

- **network_type = internet** identifies the gateway type in the illustrated provider version. Other provider versions may change parameters.
- **source_vswitch_id** limits SNAT to sources inside the lab vSwitch; it does not necessarily cover sources in other vSwitches of the VPC.
- **depends_on** ensures the EIP is associated before creating the SNAT entry. Referencing the EIP's IP address alone does not create an explicit dependency guaranteeing EIP attachment to the NAT Gateway.
- No custom route entry or ECS is included here. Verify the route table per Section 5 before concluding the app has Internet access.
- When adding DNAT, use **alicloud_forward_entry** with `forward_table_id`, `external_ip`, `external_port`, `ip_protocol`, `internal_ip`, and `internal_port`; create it only after backend IP validity, EIP association, and port-opening approval are confirmed.

Supplemental DNAT skeleton example, **illustrative only** once a real ECS exists at the chosen IP:

~~~hcl
resource "alicloud_forward_entry" "web" {
  forward_table_id   = alicloud_nat_gateway.internet.forward_table_ids
  external_ip        = alicloud_eip_address.egress.ip_address
  external_port      = "443"
  ip_protocol        = "tcp"
  internal_ip        = "10.20.2.20"
  internal_port      = "8443"
  forward_entry_name = "web-https"

  depends_on = [alicloud_eip_association.egress]
}
~~~

**Important:** ECS `10.20.2.20` belongs to a different vSwitch than the lab vSwitch in the snippet above. Without provisioning that backend, the template does not form a complete working system. In real runs, create the corresponding vSwitch/backend, ensure routing/security, pin provider versions, review plans, and estimate costs.

~~~bash
terraform init
terraform fmt -check
terraform validate

# Choose a real supported region and zone; carefully inspect billable changes.
terraform plan -var="region=ap-southeast-1" -var="zone_id=<ZONE_ID>"
~~~

Never run `apply` before knowing how EIP, NAT Gateway, and planned components will be billed. Manage credentials via roles/short-lived tokens and protect Terraform state.

## 10. VPC NAT Gateway in Hybrid/Private Connectivity

VPC NAT Gateway follows the same SNAT/DNAT principles yet **does not use public EIPs** as translated addresses. It uses **NAT IPs** belonging to a configured CIDR to communicate with other private networks.

**Scenario:** An ECS at `10.20.1.10` in VPC-A wants to reach datacenter server `172.16.10.25`. The datacenter permits only IPs in `10.99.0.0/24`. The VPC NAT Gateway holds NAT IP `10.99.0.10`; assume that range is planned, supported, and properly routed across networks.

~~~mermaid
flowchart LR
    ECS["ECS 10.20.1.10"] --> ROUTE["Route to VPC NAT Gateway"]
    ROUTE --> NAT["VPC NAT Gateway\nSNAT to 10.99.0.10"]
    NAT --> CONN["CEN / VPN / Express Connect"]
    CONN --> IDC["Datacenter\n172.16.10.25"]
    IDC -->|reply to NAT IP| CONN
    CONN --> NAT
    NAT --> ECS
~~~

The datacenter sees connections arriving from source IP **10.99.0.10**, not `10.20.1.10`. With DNAT, the datacenter can reach a mapped NAT IP:port translating to an ECS IP/port. Success requires **private link connectivity**, a route to the datacenter from the source VPC, and a return route to the NAT IP on the datacenter side.

When two VPCs have overlapping CIDRs, NAT can help represent sources/destinations using non-conflicting ranges, yet full mapping, bidirectional routing, DNS, and IP planning are needed to avoid loops, source confusion, or loss of traceability. NAT cannot make every arbitrary overlapping-CIDR pair connect cleanly on its own.

When to use:

- Translate sources to **fixed private IPs** for partner/datacenter whitelisting.
- Translate addresses in hybrid environments when all legacy CIDRs cannot be renumbered.
- Expose a private service via **DNAT on a NAT IP** rather than a public EIP.

Do not use VPC NAT Gateway as the default way for ECS to reach the public Internet; that case belongs to **Internet NAT Gateway**.

## 11. Performance, Session Limits, and High-Availability Design

### 11.1. Why Can SNAT Ports Run Out?

When many ECS instances share one EIP, the gateway must distinguish connections. One EIP has a finite number of source ports; high concurrency—especially many connections to the **same destination IP and destination port**—can cause port allocation failures. Increasing bandwidth does not automatically add NAT ports.

Example: 100 ECS instances open massive short-lived HTTP connections to a single partner IP. Once port allocation capacity is exceeded, new connections fail even if ECS CPU is low and bandwidth is not saturated.

Mitigations:

1. **Monitor port allocation failures**, concurrent connections, and new connection rates.
2. Reduce unnecessary short-lived connections; use HTTP connection pooling/keep-alive where app and partner support it.
3. Add more EIPs to the SNAT entry or split workloads appropriately; verify NAT Gateway and bandwidth quotas.
4. If EIP affinity is enabled, re-evaluate session concentration per destination and partner IP whitelist stability.
5. Curb uncontrolled retries, since aggressive retry storms worsen port exhaustion.
6. When using multiple egress IPs, provide the full list to any receiving system enforcing IP whitelists.

**Session limits, quotas, and timeouts** vary by gateway edition, region, and current documentation. Do not design production around unverified hardcoded numbers. When investigating long-lived idle drops, check idle timeouts at the protocol, client, and application layers as well.

### 11.2. High-Availability Strategy

Internet NAT Gateway currently supports **cross-zone disaster recovery** and **single-zone disaster recovery** options depending on region/feature availability. Cross-zone is typically the right default for workloads spanning multiple zones; single-zone may cost less yet has narrower redundancy and availability guarantees.

When designing:

- Choose the gateway mode based on RTO/RPO and availability goals, not cost alone.
- Check routes on vSwitches in every zone; a single vSwitch with a broken custom route loses egress even when the NAT Gateway is healthy.
- If running multiple Internet NAT Gateways across different vSwitches, use **custom route tables** to control target gateways and maintain a clear failover runbook.
- Set alerts on port failures, bandwidth, new connections, and drop counts; periodically test egress from each zone.
- Plan EIP/gateway changes carefully, since external partners may whitelist specific IPs; changing egress IPs can cause outages even when routing works.

Do not assume a single Internet NAT Gateway meets cross-region recovery goals; cross-region failover and routing require separate design if the application demands it.

## 12. SNAT/DNAT Security and Access Governance

### 12.1. SNAT Reduces Public Exposure but Does Not Block Every Risk

SNAT hides private ECS source IPs when reaching the Internet. However:

- ECS can still connect to malicious destinations if egress policies allow.
- All ECS instances in an SNAT rule scope may share an EIP; tracing the exact origin is harder without source-level logs/metrics.
- If an ECS is compromised, SNAT does not stop data exfiltration.
- A shared EIP can be blocklisted by external services if one workload behaves abusively.

Combine **egress Security Groups**, DNS/domain policies where available, appropriate network firewalls/proxies, least-privilege RAM roles, and application logs. NAT Gateway cannot inspect full HTTPS application payloads like an application proxy.

### 12.2. DNAT Opens Intentional Inbound Paths

Every DNAT rule opens an entry into a private service. Before enabling one, verify:

1. There is a clear business requirement and endpoint owner.
2. Only necessary protocols/ports are opened, preferring HTTPS with valid certificates.
3. Security Groups, host firewalls, and network ACLs match actual sources and ports.
4. The service has authentication, patches, logging, and rate limiting in place.
5. RDS, SSH, Redis, admin consoles, or debug APIs are not accidentally exposed to the Internet.
6. There is a quick revocation runbook if an attack is detected.
7. ALB/NLB or WAF is used when L7 protection, load balancing, and dedicated TLS termination are needed.

Do not confuse NAT Gateway with WAF. When configuring backend allowlists, verify source IP behavior in real logs instead of assuming one forwarding behavior fits every topology.

### 12.3. Operational Permissions

Minimum separation of duties:

| Role | Relevant Permissions |
|---|---|
| Network platform | Create/modify gateways, routes, SNAT/DNAT with review |
| Application owner | Request endpoints, specify backends and ports, verify health |
| Security | Review public exposure, exception rules, and logs |
| FinOps | Track gateway, EIP, bandwidth costs; budget threshold alerts |
| Auditor | Inspect configurations and change history via audit tools |

Scope RAM policies for NAT and VPC operations to the APIs needed. Changes to `0.0.0.0/0` routes or production DNAT should require a ticket and verification/rollback plan; never embed long-lived admin AccessKeys in Terraform source.

## 13. Monitoring and Incident Analysis

Useful signals in **CloudMonitor**, NAT Gateway Console, and logging systems:

| Metric | Interpretation |
|---|---|
| Inbound/outbound traffic | Shows direction and bandwidth consumption |
| Concurrent connections | Detects high simultaneous active sessions |
| New connections per second | Detects sudden bursts of new connections |
| Port allocation failures | Indicates SNAT/EIP port exhaustion toward destinations |
| Dropped new connections | Indicates exceeding CPS limits or anomalous configuration |
| Dropped concurrent connections | Indicates hitting concurrent session limits |
| EIP bandwidth | Checks bottlenecks from EIP/bandwidth plan caps |
| NAT CU and EIP charges | Detects traffic spikes or forgotten resources |

**NAT Gateway traffic logs** integrated with **Simple Log Service** can be enabled where supported to trace traffic sources. **Network Intelligence Service (NIS)** can diagnose certain config, connectivity, and performance issues. **ActionTrail** reveals who changed rules or routes; **Cloud Config** checks supported configuration compliance. Available metrics/logs depend on gateway type and enabled features.

### 13.1. SNAT Troubleshooting Table

| Symptom | Check First | How to Verify / Fix |
|---|---|---|
| Private ECS has no Internet | vSwitch route table; does NAT Gateway have an EIP? | Verify default/specific route to exact NAT Gateway |
| Only ECS in a new vSwitch fails | SNAT entry does not cover new CIDR; missing custom route | Add/update SNAT rule and matching route |
| ECS has Internet yet public IP differs from NAT EIP | ECS has its own public IP/EIP or DNAT IP mapping | Check egress precedence and addresses bound to ECS/ENI |
| DNS fails while direct IP connections succeed | DNS resolver and Security Group/route to DNS | Verify domain name and required DNS port |
| HTTPS times out yet DNS succeeds | Egress SG, route, proxy, destination/whitelist, port | Test another endpoint and inspect logs/metrics |
| Frequent failures under high load | SNAT port exhaustion, EIP bandwidth, or connection limits | Check `ErrorPortAllocationCount`, sessions; add EIPs / tune pooling |
| Cannot select EIP for SNAT entry | EIP in wrong region, unbound, or bound elsewhere | Choose same-region EIP and associate with exact NAT Gateway |

**Diagnostic workflow:** identify source ECS/vSwitch and destination → confirm active route table → inspect SNAT entry and EIP → check Security Group/host firewall/DNS → inspect logs/metrics → fix exact failing layer → re-test. Avoid changing multiple settings at once, which hides root cause.

### 13.2. DNAT Troubleshooting Table

| Symptom | Possible Cause | Check |
|---|---|---|
| Client cannot reach EIP:port | Missing/wrong DNAT rule, gateway/EIP inactive | Verify EIP, protocol, frontend port, and Available status |
| DNAT works yet backend does not reply | Service not listening, SG/ACL, OS firewall | Test private connection to backend port; read server logs |
| Rule creation rejected | Duplicate EIP+public port+protocol or Any-Port EIP | Check mappings/limits; select another rule/EIP |
| Only some ports fail when sharing SNAT EIP | DNAT port conflicts with allocated SNAT range | Check port break; consider dedicated EIP and controlled change |
| Inbound arrives yet no response returns | Asymmetric routing, host firewall, app crash | Trace bidirectional flows and sessions |
| HTTPS reports certificate error | Accessed by IP while cert is for domain; TLS mismatch | Check hostname, SNI, app certificate |
| Service attacked after opening rule | Unprotected public exposure | Restrict ingress, add auth, rate limits, WAF/LB as appropriate |

Separating **network path**, **address translation**, **transport**, and **application** errors speeds up diagnosis. For instance, "curl HTTPS certificate mismatch" usually means TCP already connected—do not conclude NAT failed to forward packets.

## 14. NAT Gateway Cost and Lifecycle

Alibaba Cloud bills NAT Gateway and EIP across separate components. Under current policy (refer to **NAT Gateway billing**, updated October 2026):

- **NAT Gateway instance fee:** accrues while the gateway exists, per billing cycle.
- **Capacity Unit (CU) fee:** effective September 26, 2025, billed by traffic volume processed by the NAT Gateway per hour across directions per product metering rules—unlike the older model based on the maximum across traffic/connection dimensions.
- **EIP:** billed for address configuration, bandwidth, or Internet traffic depending on the EIP billing method; EIP charges are separate from NAT Gateway charges.
- **Log storage, data transfer, and auxiliary services:** may incur separate charges when enabled or used.

General formula over a time period:

\[
C_{\text{total}} \approx C_{\text{NAT instance}} + C_{\text{NAT CU}} + C_{\text{EIP}} + C_{\text{logging/related}}
\]

Do not double-count items already included in EIP or other service pricing models. For real budgeting, pull **region, DR mode, EIP count, billing method, bandwidth, bidirectional traffic, and ancillary charges** from the current pricing page. Sample prices found online may no longer be accurate at deployment time.

**Common mistake:** stopping ECS instances and assuming NAT Gateway fees drop to zero. In reality, the NAT Gateway **instance fee** continues until the gateway is deleted/released. Unbinding an EIP may not stop EIP retention fees either; release the EIP when no longer needed.

### 14.1. Lab Decommissioning Procedure

1. Verify whether any ECS, ACK pod, service, or app still uses SNAT/DNAT.
2. Save configurations and test results; drain new traffic and notify users if leaving a sandbox.
3. Delete associated **SNAT entries** and **DNAT entries** once sure no workloads rely on them.
4. Remove custom routes pointing to the NAT Gateway being decommissioned if no longer needed.
5. Disassociate the EIP from the NAT Gateway; if no longer needed, **release the EIP** in the EIP service.
6. Delete the NAT Gateway, confirm completion, and verify charges in Billing/Cost Analysis for the usage period.
7. Decommission lab ECS, vSwitches, and VPC **in dependency order** only when certain no shared resources or data remain.

Some force-delete actions also wipe dependent rules; use them only after assessing impact on live sessions and dependent workloads. Never release a shared EIP used to control egress for another production application.

## 15. Real-World Scenario: E-Commerce Application

A team operates **shop-api** with two private ECS instances in an app vSwitch, a private RDS, OSS for image storage, and an external payment service. Requirements: all ECS instances must use **one or more centrally managed egress EIPs** for payment partner whitelisting; customers access the app over public HTTPS.

Recommended design:

~~~mermaid
flowchart TD
    U["Internet Customers"] --> ALB["Public ALB / HTTPS"]
    ALB --> APP["Two private ECS / shop-api"]
    APP --> DB["Private RDS"]
    APP --> OSS["OSS per app permissions"]
    APP --> NAT["Internet NAT Gateway / SNAT"]
    NAT --> EXT["Internet Payment API"]
    APP -. "logs/metrics" .-> MON["CloudMonitor, SLS"]
    NAT -. "traffic/cost" .-> MON
~~~

In this diagram, **ALB** handles multi-backend inbound HTTPS, while **NAT Gateway SNAT** serves outbound calls from ECS. There is no need to use DNAT to expose both ECS instances directly. If a separate diagnostic tool runs on one host, consider DNAT only after security review—or replace it with Workbench/VPN access.

When adding a new vSwitch to expand into a second zone, always **re-verify the route table and SNAT entry scope**. The gateway does not automatically cover new vSwitches. If a partner whitelists one EIP and the SNAT entry expands to multiple EIPs, update the whitelist alongside a cutover plan; do not treat scaling EIPs as transparent to partners.

## 16. Controlled Hands-On Lab

**Objective:** prove that private ECS instances reach the Internet via SNAT and a private service can be reached via DNAT port mapping. Use an approved sandbox; verify quotas and budget before provisioning. If no test account is available, complete on paper or with packet-simulation diagrams.

### Part A — Design

1. Diagram VPC `10.20.0.0/16`, `vSwitch-app` `10.20.1.0/24`, ECS-A `10.20.1.10`, NAT Gateway, and allocated EIP.
2. Specify the `0.0.0.0/0` route to the NAT Gateway and the SNAT scope of `vSwitch-app`.
3. Use a table to show source/destination IPs and ports before/after SNAT for a TCP/HTTPS request.
4. Add ECS-B `10.20.2.20`, service TCP/8443, and DNAT `EIP:443 → ECS-B:8443`.
5. List Security Group rules and permitted source boundaries.

### Part B — Implement SNAT

1. Create the Internet NAT Gateway, attach the EIP, and create an SNAT entry for `vSwitch-app`.
2. Inspect `vSwitch-app`'s route table; add the route if needed.
3. From ECS-A without a public IP, run `curl` HTTPS and an egress-IP check command.
4. Save command outputs, IDs for gateway/EIP/route/SNAT entry, and traffic metrics.
5. Simulate a missing SNAT entry or wrong route **inside the authorized sandbox**, then restore and document the differing symptoms.

### Part C — Implement DNAT

1. Configure a test service on ECS-B on port 8443 with an appropriate app/certificate.
2. Test private reachability first.
3. Create DNAT public TCP/443 to private TCP/8443.
4. From an external client, test connectivity, inspect backend logs, and compare packet mappings.
5. Disable inbound access per test procedure and confirm the private service still works internally.

### Part D — Monitor and Decommission

1. Record traffic volume, session counts, EIP bandwidth, port allocation failures, and cost estimate.
2. Explain why traffic fails to reach the Internet if an SNAT rule exists yet the route is wrong.
3. Describe how to avoid port conflicts when sharing an EIP between SNAT and DNAT.
4. Clean up DNAT/SNAT, related routes, EIP, NAT Gateway, and lab resources in order; verify no active charges remain.

**Pass criteria:** accurately explains both packet flows, states exact route/rule/EIP/SG prerequisites, proves egress IP, distinguishes NAT from load balancers, documents fault tests, and confirms full decommissioning.

## 17. Self-Assessment Questions

1. Which packet fields does SNAT modify? Which fields does DNAT modify?
2. Why is creating an SNAT entry insufficient if the ECS route table does not forward packets to the gateway?
3. Will an ECS that already has its own EIP go out to the Internet through a NAT Gateway if an SNAT entry also covers it?
4. Why does NAT Gateway need a session table for replies to an outbound connection?
5. If `/32` and `/24` SNAT rules overlap, which entry is evaluated first?
6. What is the difference between DNAT port mapping and IP mapping?
7. Can an EIP used for DNAT Any Port also be used for SNAT?
8. Why cannot two DNAT entries with the same EIP, public port, and protocol load balance across two ECS instances?
9. When an ECS in a new vSwitch lacks Internet access, which two configurations should be checked first?
10. Does VPC NAT Gateway translate to a public EIP or a private NAT IP? Does it still need an independent private network link?
11. What usually causes rising SNAT port allocation failures? Does increasing EIP bandwidth always fix it?
12. Why does stopping ECS instances not guarantee NAT Gateway and EIP charges stop?

**Answer hints:** (1) source IP/port vs. destination IP/port; (2) rules do not replace routing; (3) the ECS's own public IP/EIP takes priority; (4) look up session mapping to reverse-translate; (5) `/32` via longest prefix; (6) single protocol/port vs. full-IP mapping; (7) no; (8) NAT does not load balance across backends; (9) SNAT source scope and custom route; (10) private NAT IP, still needs CEN/VPN/Express Connect or equivalent private connectivity; (11) high session/port count to the same destination, needing connection pooling or extra EIPs; (12) resources have independent billing models and lifecycles.

## 18. Official Documentation and Further Reading

Alibaba Cloud documentation may update features, quotas, pricing, API names, and regional options. Before real deployment, verify against current product docs and the Terraform provider version in use.

- [What is NAT Gateway?](https://www.alibabacloud.com/help/en/nat-gateway/product-overview/what-is-nat-gateway) — distinguishes Internet NAT Gateway and VPC NAT Gateway.
- [Access the Internet using an Internet NAT Gateway](https://www.alibabacloud.com/help/en/nat-gateway/user-guide/use-internet-nat-gateway-for-public-network-access) — creating gateways, EIP, SNAT, DNAT, routes, and testing.
- [VPC NAT Gateway](https://www.alibabacloud.com/help/en/nat-gateway/user-guide/what-is-a-vpc-nat-gateway) — NAT IPs, private SNAT/DNAT, and hybrid routing requirements.
- [NAT Gateway FAQ](https://www.alibabacloud.com/help/en/nat-gateway/support/nat-gateway-faq) — SNAT precedence, egress errors, EIP rules, ports, and connections.
- [CreateSnatEntry API](https://www.alibabacloud.com/help/en/nat-gateway/developer-reference/api-vpc-2016-04-28-createsnatentry-natgws) — attributes and asynchronous status of SNAT entries.
- [CreateForwardEntry API](https://www.alibabacloud.com/help/en/nat-gateway/developer-reference/api-vpc-2016-04-28-createforwardentry-natgws) — DNAT attributes, uniqueness, and entry status.
- [Monitor and maintain Internet NAT gateways](https://www.alibabacloud.com/help/en/nat-gateway/user-guide/view-monitoring-data) — traffic, session, and port error metrics.
- [NAT Gateway billing](https://www.alibabacloud.com/help/en/nat-gateway/nat-gateway-billing) — instance fee, CU fee, and EIP.
- [Terraform alicloud_nat_gateway](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/nat_gateway) — parameters for Internet/VPC NAT creation.
- [Terraform alicloud_snat_entry](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/snat_entry), [alicloud_forward_entry](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/forward_entry), and [alicloud_eip_association](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/eip_association) — declaring rules and EIP associations via IaC.

NAT Gateway is a key component of VPC design: **SNAT** standardizes outbound flows and egress addresses, while **DNAT** forwards inbound connections to private services by explicit rules. Systems run reliably when combining proper NAT rules, route tables, Security Groups, application checks, session monitoring, and cost control.
