# Express Connect and Dedicated Circuits

When an enterprise runs systems in an on-premises data center (IDC) while simultaneously deploying applications on Alibaba Cloud, the two environments need reliable, controlled data exchange. For instance, an order-processing service on **Elastic Compute Service (ECS)** needs to connect to an ERP hosted in the IDC; a data team synchronizes databases from on-premises to the cloud; or an enterprise uses **Container Service for Kubernetes (ACK)** on Alibaba Cloud yet still needs access to internal APIs. If all connectivity traverses the public Internet, the organization may struggle to control latency jitter, line quality, routing paths, and operational predictability.

Alibaba Cloud **Express Connect** connects an IDC network to Alibaba Cloud over a **dedicated circuit (Express Connect circuit)**, then forwards traffic between **customer network equipment**, **Virtual Border Routers (VBR)**, and **Virtual Private Clouds (VPC)** via appropriate connectivity components—typically **Express Connect Router (ECR)** and/or **Cloud Enterprise Network (CEN) Transit Router (TR)**.

This lesson belongs to the **Hybrid and Inter-Region Connectivity** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Learners will design hybrid network models for deploying and operating Alibaba Cloud applications—from RAM/VPC/ECS/OSS/databases to containers, serverless, monitoring, and cost control. The objective is to design **a dedicated connection with clear routing, security, redundancy, and verification procedures**.

> IP addresses, VLANs, ASNs, resource names, and configurations in the examples are simulated data for learning purposes. Provisioning a **physical connection**, signing carrier circuit contracts, and enabling inter-region links can incur real charges; in a lab, the design and verification exercises can be completed fully on paper prior to deployment.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish connectivity over the Internet, **IPsec VPN**, **Express Connect dedicated circuits**, and **hosted/shared connections**.
2. Explain the roles of **access point**, **physical connection**, **CPE**, **VBR**, **VLAN**, **BGP**, **ECR**, **CEN**, and **Transit Router** in hybrid networking.
3. Design IP addressing, point-to-point links, forward/return routes, and prefix filtering policies to avoid conflicts.
4. Walk through the end-to-end provisioning steps from port application, **Letter of Authorization (LOA)**, carrier coordination, and circuit activation to VBR setup and VPC attachment.
5. Build a model with **two independent circuits**, BGP/BFD, active/standby or load sharing, and failover test plans.
6. Control access, add encryption where required, monitor with CloudMonitor/ActionTrail, and estimate operating costs.
7. Investigate situations where the circuit shows `Up` yet applications still fail to connect from ECS to IDC.

## 2. Why Use a Dedicated Circuit in Hybrid Cloud Architecture?

An enterprise typically has four main types of traffic:

| Traffic Type | Example | Operational Requirement |
|---|---|---|
| **App → App** | ECS/ACK calling an ERP API in the IDC | Predictable latency, symmetric routing, security |
| **Data synchronization** | Replicating RDS data or backup systems | Throughput, bandwidth, and recovery speed |
| **Administration** | Bastion hosts in the IDC accessing internal cloud systems | Source restriction, authentication, auditing |
| **Multi-region connectivity** | IDC connecting to a Singapore VPC and a second region | Inter-region routing, fault isolation, cost control |

What an enterprise buys with Express Connect is not just "a cable to the cloud." A real-world architecture spans multiple layers:

- **Physical layer:** circuit from the IDC through the carrier to the access point, port, fiber, and termination hardware.
- **Link layer:** Ethernet, VLAN tagging, and port compatibility.
- **IP/routing layer:** link-side IPs, VBR, BGP or static routes, route propagation.
- **Security layer:** security groups, network ACLs, firewalls, route filtering, and data encryption where required.
- **Operations layer:** monitoring, redundancy setup, failover testing, SLAs, and cost allocation.

A physical circuit showing **Up** proves only part of this chain works. It does not guarantee the VPC knows the route back to the IDC or that applications have opened the required ports.

### Comparing Connectivity Options

| Option | Path | Suitable Scenario | Things to Watch |
|---|---|---|---|
| **Internet + TLS** | Public Internet | Public APIs, low traffic, rapid rollout | Latency/jitter depend on Internet; endpoints need access control |
| **IPsec VPN** | Encrypted tunnel usually over the Internet | Labs, initial connectivity, backup paths | Bandwidth and quality depend on tunnels/Internet; requires key management |
| **Express Connect dedicated** | Dedicated circuit to a dedicated port at an Alibaba Cloud access point | Workloads needing stable private connectivity, high bandwidth, clear governance | Physical lead time, carrier commitment, port fees, and outbound traffic fees |
| **Express Connect hosted/shared** | Connection through a partner already linked to an access point | IDC near a partner, aiming to shorten cable/port provisioning | Dependent on partner capacity, contract, and allocated bandwidth |
| **Express Connect + CEN/TR/ECR** | Dedicated circuit plus multi-VPC/multi-region fabric | Hybrid with many apps/accounts/regions | Route propagation, quotas, connection permissions, and extra network fees |

**A dedicated link does not provide end-to-end encryption by itself.** Express Connect keeps traffic off the public Internet along the provisioned circuit; if high data confidentiality is required, add TLS, IPsec overlay, or MACsec where endpoints/ports support it. Never equate "private" with "encrypted."

## 3. Components in an Express Connect Network

### 3.1. Physical Connection and Access Point

A **Physical connection** is the physical link between an IDC router/device and an **Alibaba Cloud access point**. An access point is a physical facility housing Alibaba Cloud network equipment, reached via fiber provisioned by carriers or partners.

Two common provisioning models exist:

- **Dedicated connection:** the customer leases a line from the IDC to the access point and uses a **dedicated physical port** at the Alibaba Cloud access point. Deployment can take around **1–3 months**, depending on location, carrier, LOA processing, and cabling work.
- **Hosted connection:** the customer uses a connection from a **network service provider / Express Connect partner** already connected to Alibaba Cloud; the partner allocates a sub-connection to the customer. Provisioning can be faster, depending on region and partner capacity.

**Port status = Up** typically indicates the physical connection is ready following activation/billing steps. It does not verify that all routes and firewall rules are correct.

### 3.2. Customer Premises Equipment (CPE)

**CPE** is the router or network appliance at the IDC. The CPE must support port configuration, VLANs, point-to-point IPs, and required routing. Before applying for a circuit, the network team should verify:

- Optical port/transceiver type and carrier handoff compatibility.
- Port speed and required bandwidth.
- BGP or static routing, plus BGP MD5 if using peer authentication.
- MTU, VLAN tagging, and interface monitoring capabilities.
- HA design for IDC routers, power, firewalls, and transport links.

### 3.3. Virtual Border Router (VBR)

**VBR** is Alibaba Cloud's virtual router attached to a circuit to exchange routes with the IDC's CPE. The VBR provides the border forwarding layer; it maintains its own route table, VLAN configuration, peer gateway IPs, and supports **BGP dynamic routing**.

A VBR is not a VPC, does not replace security groups, and does not grant default access to all cloud resources. After creating a VBR, you must **connect the VBR to VPCs via ECR, CEN/TR, or an Alibaba Cloud–supported model** and verify bidirectional routes.

### 3.4. ECR, CEN, and Transit Router

**Express Connect Router (ECR)** provides high-performance connectivity among IDCs, VBRs, and supported VPC/TR resources. **Cloud Enterprise Network (CEN)** interconnects VPCs and hybrid networks; **Transit Router (TR)** acts as the hub forwarding/distributing routes among network attachments.

Different topologies may be used:

1. **VBR → CEN/TR → VPC:** common model connecting an IDC to one or more VPCs.
2. **VBR → ECR → VPC:** uses ECR to manage dedicated-line flows to VPCs where supported.
3. **VBR → ECR → TR → VPC:** suits architectures using ECR as the circuit management layer and TR to connect multiple VPCs/regions.

Do not assume every deployment needs both ECR and CEN simultaneously. The choice depends on product capabilities, region, route types, supported features, cross-account permissions, and network governance requirements.

~~~mermaid
flowchart LR
    subgraph DC["IDC / On-premises"]
      APP["ERP / Database 172.20.10.20"]
      CPE["CPE Router / Firewall"]
      APP --> CPE
    end
    CPE --> CARRIER["Carrier / leased line"]
    CARRIER --> POP["Alibaba Cloud Access Point"]
    POP --> VBR["Virtual Border Router"]
    VBR --> ECR["ECR (if used)"]
    VBR --> TR["CEN Transit Router"]
    ECR --> TR
    TR --> VPC["VPC: 10.60.0.0/16"]
    VPC --> ECS["ECS / ACK / Services"]
~~~

*The diagram illustrates connectivity options; you do not deploy both VBR → TR and VBR → ECR → TR simultaneously in the same path. Pick one branch matching your actual configuration.*

## 4. Sample Scenario: IDC Connecting to a Singapore VPC

Suppose an enterprise runs an ERP in its IDC and an order-processing application in Singapore:

| Component | Sample Address / Value | Role |
|---|---|---|
| IDC network CIDR | `172.20.0.0/16` | Internal systems |
| IDC ERP server | `172.20.10.20` | On-prem API/database |
| Singapore VPC | `10.60.0.0/16` | Cloud network |
| App vSwitch | `10.60.1.0/24` | Application subnet |
| App ECS | `10.60.1.20` | Client sending requests to ERP |
| Circuit A | `pc-example-a` | First dedicated circuit |
| VBR A | `vbr-example-a` | Alibaba Cloud border for circuit A |
| VLAN ID A | `101` | Subinterface identifier on the circuit |
| Point-to-point link A | `172.31.255.0/30` | CPE IP and VBR IP |
| VBR gateway | `172.31.255.1` | Alibaba Cloud IP on link A |
| CPE gateway | `172.31.255.2` | IDC IP on link A |
| VBR/ECR ASN | `45104` in example | Sample default ASN per corresponding config |
| CPE ASN | `65010` | IDC private ASN |
| Business port | TCP `443` | HTTPS from ECS to ERP |

The two CIDRs `172.20.0.0/16` and `10.60.0.0/16` **do not overlap**. The point-to-point range `172.31.255.0/30` also avoids colliding with the IDC/VPC networks. Express Connect documentation advises **not using `100.64.0.0/10` for IDC networks or VBR interconnect IPs**, as this block is reserved by Alibaba Cloud for internal use.

This is a learning diagram only. In production, use **real IPs, prefix lengths, ASNs, VLANs, and port specs from your approved order and confirmed config**. Both ends must match IP, mask, tagging, and peer settings.

### Expected Packet Flow

~~~text
ECS 10.60.1.20
  -> route 172.20.0.0/16 via VPC attachment / TR
  -> VBR A
  -> Express Connect circuit A
  -> CPE at IDC
  -> ERP 172.20.10.20:443

ERP 172.20.10.20
  -> route 10.60.0.0/16 via CPE / circuit A
  -> VBR A
  -> TR / VPC attachment
  -> ECS 10.60.1.20
~~~

**Routes must exist in both directions.** If the ECS delivers packets to the IDC successfully yet the IDC lacks a return route to `10.60.0.0/16`, the application still times out. Even with valid routes, security groups, network ACLs, or IDC firewalls can still block traffic.

## 5. Planning Before Ordering a Circuit

This step largely determines project stability: wrong IP addressing, missing carrier support, or a poor access point choice can delay deployment by weeks.

### 5.1. Selecting an Access Point and Carrier

Verify:

- **Geographic proximity:** an access point near the IDC typically reduces fiber length and latency, though it does not replace checking actual fiber routing.
- **Availability:** location, carrier options, port speeds, optical interfaces, and regional support.
- **Fault isolation:** does the carrier share fiber conduits or hardware with the backup line?
- **Construction timeline:** contract, fiber pulling, cross-connect, LOA, data center access schedules, acceptance testing.
- **Cost:** carrier loop from IDC, in-building cabling fees, port resources, and outbound data transfer.
- **Availability/HA:** ability to place two circuits at **two different access points** if SLA/HA demands it.

Do not select purely on port price: a cheaper line sharing the same physical path as your backup can knock out both links during a single fiber cut or hardware failure.

### 5.2. IP Address and VLAN Planning

| Check | Why It Matters |
|---|---|
| IDC and VPC CIDRs do not overlap | Routers cannot disambiguate identical destination prefixes as intended |
| Avoid `100.64.0.0/10` for IDC/link | Prevents collision with Alibaba Cloud reserved space |
| Point-to-point link subnet separate from app CIDRs | Simplifies BGP peering and diagnostics |
| VLAN matches on CPE and VBR | VLAN mismatch can leave physical status Up with zero IP exchange |
| Consistent MTU within service limits | Prevents oversized packets from dropping or fragmenting badly |
| Clear source/target identification in firewalls | Restricts direction and enforces least privilege |
| Route summarization when IDC has multiple sites | Prevents overly broad prefix leaks and loops |

If historical CIDRs already overlap, never push overlapping ranges blindly into CEN. Consider renumbering, route partitioning, NAT, or a separate architecture—noting every option impacts applications and observability.

### 5.3. Target Bandwidth and Latency

Size for **peak** traffic, not just averages. If applications need 300 Mbps at peak, synchronous backups need 200 Mbps, and you keep 30% headroom, a reference formula is:

\[
B_{\mathrm{required}} = (B_{\mathrm{app}} + B_{\mathrm{backup}}) \times (1 + h)
\]

With `B_app = 300 Mbps`, `B_backup = 200 Mbps`, `h = 0.3`:

\[
B_{\mathrm{required}} = (300 + 200) \times 1.3 = 650\,\mathrm{Mbps}
\]

This figure is only a **capacity estimate**. Also account for protocol overhead, bursts, port/VBR/ECR/TR caps, inbound vs. outbound asymmetry, failover routing, and active parallel circuits. A 1 Gbps circuit does not guarantee an application always achieves 1 Gbps throughput if downstream systems cap it.

### 5.4. Distinguishing Inter-Region Requirements

If the IDC connects in Singapore while applications have VPCs in another region, **IDC → VBR** only enters the first region. Reaching a second region generally requires a **CEN/TR inter-region connection** with appropriate inter-region bandwidth and billing configuration.

Never assume Express Connect into one region automatically interconnects all Alibaba Cloud regions or provides free cross-region transfer.

## 6. Dedicated Physical Connection Provisioning Process

Physical provisioning requires coordination among **the customer**, **the carrier/ISP**, **the IDC operator**, and **Alibaba Cloud**. It cannot be completed solely with CLI commands from a laptop.

### Step 1 — Select an Access Point

In the **Express Connect Console**, choose the region, access point, connection method, and port specification. Verify support scope, service enablement terms, quotas, and approval/registration requirements. For HA, pick access points/circuits matching your redundancy design before ordering.

### Step 2 — Submit a Physical Connection Application

Under **Physical Connection**, select a supported creation mode such as classic or high-reliability and submit the request. Specify connection info, access point, port type, IDC details, and advanced options if needed (e.g., BFD, MPBGP, QoS, MACsec, VBR-HA) subject to inventory and support.

**Billing may begin depending on component status and billing cycle**, so review port terms, outbound data rates, and billing start triggers carefully.

### Step 3 — Request a Letter of Authorization (LOA)

An **LOA** authorizes the carrier/cabling contractor to perform cross-connect work at the access point. Once the application is approved, download the LOA and pass it to the cabling vendor per procedure.

Per official docs, LOA review steps take business days; facility access and installation windows can shift due to holidays or maintenance freezes. For dedicated circuits, **total lead time can be around 1–3 months**, so plan well ahead of application cutover windows.

### Step 4 — Cabling and Line Acceptance

The carrier pulls fiber/connects to the access point port; field engineers verify physical parameters and report completion. Alibaba Cloud performs corresponding activation steps. Verify **port Up**, optical power/counters (per hardware), negotiated speed, and absence of CRC errors or packet drops before proceeding.

**Never treat port Up as application acceptance**: this verifies only the physical layer.

### Step 5 — Create a VBR

Create a VBR bound to the physical connection, entering the VLAN ID (if using tagged subinterfaces), Alibaba Cloud–side gateway IP, customer-side gateway IP, and subnet mask. The VBR has its own route table; settings must match the CPE.

In our example:

| VBR A | Illustrative Value |
|---|---|
| Physical connection | `pc-example-a` |
| VLAN ID | `101` |
| Alibaba Cloud side IPv4 address | `172.31.255.1` |
| Customer side IPv4 address | `172.31.255.2` |
| Subnet mask | `255.255.255.252` |
| Routing mode | BGP after L3 verification |
| VBR ARN/ID | Record from Console; do not use example IDs |

If either side enters the wrong gateway IP or subnet mask, **ARP/IP reachability** fails even while the physical port stays Up. Verify L3 reachability between CPE and VBR before opening business routes.

### Step 6 — Configure Routing Between IDC and VBR

Choose **static routes** or **BGP** per design. With BGP, create BGP groups/peers on the VBR, configure AS numbers, peer addresses, authentication, and matching prefix filters on the CPE. Advertise only authorized networks.

### Step 7 — Connect the VBR to VPCs

Depending on architecture, attach the VBR and VPCs to a **CEN Transit Router** or connect via **ECR**. Inspect **route tables across VBR, TR/ECR, VPC, and CPE**. Configure RAM permissions and cross-account authorization if resources span accounts.

### Step 8 — End-to-End Testing and Acceptance

From an IDC host, test reaching a VPC endpoint; from an ECS, test the reverse direction. Verify:

- Forward and return routes, security groups/NACLs/firewalls.
- MTU, packet loss, latency, and live throughput against design targets.
- BGP neighbors, advertised/received prefixes, and failover behavior if redundant.
- Monitoring/alerting and team response times when a circuit goes Down.

Only after tests pass acceptance criteria should production traffic shift onto the circuit.

## 7. Routing: VBR, BGP, and Static Routes

### 7.1. Static Routes Are Simple but Limited

You can start with static routes in labs or small networks:

- On the CPE: route `10.60.0.0/16` to next hop `172.31.255.1`.
- On the VBR/cloud: route `172.20.0.0/16` to next hop `172.31.255.2`, and ensure the route distributes to the VPC via ECR/TR.
- The ECS VPC subnet must have valid routes/route propagation to the IDC.
- IDC firewalls must permit traffic from source `10.60.0.0/16` on required business ports.

**Static routes do not detect end-to-end failures automatically.** If the physical path breaks while the route stays installed, traffic blackholes until an administrator updates the route or a next-hop tracker intervenes.

### 7.2. BGP for Evolving Hybrid Networks

**Border Gateway Protocol (BGP)** dynamically exchanges prefixes between the CPE and VBR. Per Express Connect guides, BGP on VBR supports peering with the IDC; the commonly seen default Alibaba Cloud ASN is **45104** (ECR can be configured with an appropriate ASN per product features and constraints).

Example parameters:

| BGP Parameter | Sample |
|---|---|
| VBR / Alibaba-side peer | `172.31.255.1` |
| CPE / on-premises peer | `172.31.255.2` |
| VBR ASN | `45104` |
| CPE ASN | `65010` |
| Prefix advertised by CPE | `172.20.0.0/16` |
| Cloud prefix received | `10.60.0.0/16` or subset per design |
| Authentication | BGP MD5 if supported by config/hardware |
| Policy | Accept/advertise only approved prefix lists |

The **pseudocode** snippet below illustrates intent, not vendor-specific CLI syntax you can paste into any router:

~~~yaml
# Illustrative BGP design on CPE, NOT vendor-specific config.
bgp:
  local_asn: 65010
  neighbor: 172.31.255.1
  remote_asn: 45104
  local_interface: 172.31.255.2/30
  advertise:
    - 172.20.0.0/16
  import_only:
    - 10.60.0.0/16
  authentication:
    md5_secret: "<use organization secret vault, never commit to Git>"
~~~

BGP does not define application access permissions. It decides only **which prefixes flow through which next hop**. Accidentally advertising `0.0.0.0/0` or an overly broad CIDR can attract unintended traffic, causing outages or unintended paths. Apply **prefix filtering** on both ends.

### 7.3. Checking BGP Layer by Layer

1. **Link:** both ports Up on the right VLAN.
2. **Layer 3:** point-to-point IPs can reach each other.
3. **BGP session:** neighbor is `Established` with matching ASN/MD5/peer IP.
4. **Route import/export:** needed prefixes are advertised and accepted by the peer.
5. **Route installation:** prefixes are installed in the forwarding route table, not merely sitting in the BGP table.
6. **Data plane:** packets take the right next hop, pass security groups/NACLs/firewalls, and get replies.

For example, if the BGP neighbor is `Established` yet the IDC router does not receive `10.60.0.0/16`, inspect route advertisement/import policies and TR/ECR attachments. Do not troubleshoot by disabling all route filtering.

### 7.4. BFD and Route Convergence

**Bidirectional Forwarding Detection (BFD)** detects link failures faster than standard BGP timers, aiding backup switchover. Actual failover speed still depends on hardware, network topology, route configuration, and feature support on the circuit/VBR/ECR.

Certain **VBR failover group** setups target sub-second convergence when BFD is supported, yet you must **measure in controlled tests** rather than treating product targets as guaranteed SLAs for every application.

## 8. Connecting to Multiple VPCs and Multiple Regions

### 8.1. One IDC, Multiple VPCs in the Same Region

Suppose an enterprise has these VPCs:

| VPC | CIDR | Purpose |
|---|---|---|
| `vpc-app` | `10.60.0.0/16` | Application ECS/ACK |
| `vpc-data` | `10.61.0.0/16` | Data services |
| `vpc-shared` | `10.62.0.0/16` | DNS, bastion, logging |

Using **CEN Transit Router** to connect the VBR to the same fabric as the VPCs centralizes route governance instead of building point-to-point connections for each VPC. Each attachment still maintains its own route table and propagation rules; attaching everything to one TR **does not mean every segment should reach every other segment**.

Architecture model:

~~~mermaid
flowchart LR
    IDC["IDC: 172.20.0.0/16"] --> VBR["Express Connect → VBR"]
    VBR --> TR["CEN Transit Router Singapore"]
    TR --> AP["VPC app: 10.60.0.0/16"]
    TR --> DP["VPC data: 10.61.0.0/16"]
    TR --> SP["VPC shared: 10.62.0.0/16"]
~~~

Define the **exact set of prefixes the IDC is allowed to receive** based on business needs. For instance, the IDC might only reach `vpc-app` and `vpc-shared`, without automatically receiving routes to all of `vpc-data`.

### 8.2. IDC to a VPC in Another Region

To connect a Singapore IDC to a VPC in a second region, the path may look like:

~~~text
IDC -> Express Connect circuit -> VBR Singapore
    -> TR Singapore
    -> CEN inter-region connection
    -> TR region B
    -> VPC region B
~~~

Across different product modes, attachment types and route propagation behavior can differ. **Inter-region connectivity requires separate capacity settings and billing under the active CEN/TR model**; do not confuse it with Express Connect port fees. Check data residency and compliance rules before enabling inter-region paths.

### 8.3. Multiple Alibaba Cloud Accounts

Some organizations keep networking in a **network account**, workloads in **application accounts**, and auditing in a **security account**. When VBR/ECR/TR and VPCs reside in different accounts, complete **cross-account authorization** per product docs and apply least-privilege RAM policies.

If one physical connection is shared across accounts, enforce bandwidth fairness and route boundaries. Sharing a dedicated line **does not eliminate security isolation** between application accounts.

## 9. Redundancy and High Availability

### 9.1. Why Is a Single Circuit a Single Point of Failure?

A single circuit can go down due to fiber cuts, optical transceiver faults, port failures, router issues, POP events, routing errors, or carrier incidents. Even though Alibaba Cloud uses redundant hardware inside an access point, a single circuit still follows a specific physical route and operational contract.

For critical workloads, design **two independent circuits**:

~~~mermaid
flowchart TB
    IDC["IDC / Two CPEs or HA routers"]
    IDC --> A["Carrier A / Circuit A"]
    IDC --> B["Carrier B / Circuit B"]
    A --> PA["Access Point A"]
    B --> PB["Access Point B"]
    PA --> VA["VBR A"]
    PB --> VB["VBR B"]
    VA --> E["ECR or CEN/TR"]
    VB --> E
    E --> VPC["VPC / Alibaba Cloud applications"]
~~~

**Two circuits terminating at two different access points** provide a far better fault boundary than two ports at the same access point. Whenever possible, use different carriers and diverse fiber paths. Beyond the cloud, eliminate single points of failure in IDC CPEs, switches, power feeds, and firewalls.

### 9.2. Active/Standby vs. Active/Active

| Architecture | Behavior | Advantages | Items to Check |
|---|---|---|---|
| **Active/standby** | One preferred path; secondary stands ready on failure | Simple operations, easy primary path control | BGP/route-map preference, failover speed, backup capacity |
| **Active/active / ECMP** | Traffic distributes across multiple equal-cost paths | Utilizes aggregate bandwidth, improves fault tolerance | Asymmetry, per-flow hashing, stateful firewalls, QoS |
| **Dedicated + IPsec VPN backup** | Dedicated circuit as primary; VPN as backup if supported | Physically independent backup transport | More complex failover, differing latency/bandwidth, security/routing |

When using a **VBR failover group**, per Alibaba Cloud documentation, the group combines **two VBRs** in the same region, with **BFD**, attached to the same ECR or CEN, meeting specific product prerequisites. Operations must test and confirm whether active/standby or load balancing is actually taking effect.

### 9.3. Testing Failover Before Production

A verification drill should measure and record:

1. BGP neighbors stable across both paths (if used).
2. Normal traffic taking the expected path; baseline app latency/error metrics recorded.
3. With approval, shut down one circuit or simulate a failure from an authorized endpoint during a maintenance window.
4. Confirm BFD/BGP detects Down, selects the alternate route, and restores traffic via the remaining link.
5. Measure **actual RTO**, packet loss, and failed requests; verify backup bandwidth suffices.
6. Restore the primary circuit and observe failback; check for route flapping or dropped TCP sessions.

**Never unplug cables or shut down live production circuits just for lab practice.** Without execution privileges, use simulated diagrams and route tables to evaluate paths.

## 10. Security on Dedicated Circuits

Express Connect **carries traffic over a dedicated path**, yet switching/routing layers still require access and trust-zone controls. Design measures:

| Layer | Control | Why |
|---|---|---|
| **Routing** | Prefix allowlists, no arbitrary default route ads, import/export filtering | Prevents route leaks and unintended bridging |
| **VPC/ECS** | Security groups, network ACLs, host firewalls | Opens only business IPs/ports |
| **IDC** | Internal firewalls, segmentation, IDS/IPS where appropriate | Limits lateral movement across environments |
| **Encryption** | TLS/mTLS, IPsec overlay, or MACsec where supported/configured | Protects data confidentiality in transit |
| **IAM/RAM** | Separate privileges for circuits/VBR/ECR/TR edits from read-only monitoring | Reduces misconfiguration risk |
| **Observability** | ActionTrail, CloudMonitor, app/Network Intelligence Service logs | Tracks who edited routes and when faults began |
| **Operations** | Change review, secrets management, periodic failover drills | Sustains resilience and compliance |

### 10.1. MACsec and Its Limitations

Alibaba Cloud supports **MACsec** on eligible **physical connections/ports**. MACsec provides **Layer 2** encryption per IEEE 802.1AE across the supported link; the peer endpoint requires matching keys and settings.

MACsec documentation notes **must-encrypt mode**: if key negotiation with the CPE fails, the link goes down and traffic is blocked. Under current constraints, MACsec must be selected **when creating a new port** and cannot be toggled arbitrarily onto every legacy port. Verify CPE hardware support, encryption capacity, key storage, and rotation procedures.

Even with MACsec enabled, **application-level TLS/mTLS** remains valuable to protect traffic end-to-end across intermediate hops, load balancers, and proxies. Never treat link-layer encryption on one circuit segment as proof that every hop end-to-end is encrypted.

### 10.2. Application-Layer Policy Example

Suppose an ECS app only needs to call ERP `172.20.10.20:443`. A sound policy includes:

- ECS security group permits outbound to the ERP IP / TCP port 443 at supported granularity.
- IDC firewall permits inbound from the app subnet `10.60.1.0/24` to the ERP IP / TCP port 443.
- Internal DNS resolves the ERP hostname to the right IDC IP.
- TLS server identity is validated with trusted certificates.
- Backend IAM grants only required cloud permissions; private circuit connectivity never converts network requests into Alibaba Cloud API authorization.

**Corresponding return traffic must be allowed** per stateful/stateless semantics of each device; stateless network ACLs or firewalls may need explicit return rules.

## 11. Operational Monitoring and Fault Tracing

### 11.1. Signals to Track

| Telemetry Source | Information | Operational Action |
|---|---|---|
| **Express Connect Console** | Physical connection Port Status / port attributes | Detect Down events, track repair progress |
| **VBR Console** | VBR / route status | Separate physical faults from L3/routing faults |
| **CloudMonitor** | Bandwidth, circuit/VBR state, supported alarms | Track faults, saturation, and trends |
| **BGP peer/event monitoring** | Peer Up/Down, route count changes | Detect route loss or route leaks |
| **ActionTrail** | Who updated physical connections/VBR/CEN and when | Audit pre-incident config changes |
| **ECS/VPC network telemetry** | Reachability, Flow Logs, counters | Check whether packets reach ENIs |
| **Application** | Error rates, latency, timeouts, TLS/DB errors | Measure end-user impact |
| **Carrier/NOC** | Interface counters, optical power, carrier tickets | Resolve physical faults outside Alibaba Cloud |

Alerting only when a port goes `Down` is insufficient. A VBR/BGP session can stop exchanging routes while the physical port stays Up, or traffic may survive failover only to saturate an undersized backup link.

### 11.2. Sample Operational Thresholds

- **Critical** alert if both redundant circuits drop, or all routes to the IDC vanish.
- **Warning** alert when one BGP peer drops and traffic runs solely on backup.
- **Capacity** alert when bandwidth nears designed caps, before packet drops start.
- Monitor **BGP flapping**—excessive route updates over a short window.
- **Configuration change** alert whenever routes, VBR, ECR, or TR change outside maintenance windows.

Exact numeric thresholds must come from real baselines considering port speeds, subscribed bandwidth, traffic seasonality, active/standby mode, and target RTO.

## 12. Investigation Runbook: Port Up Yet ECS Cannot Call ERP

**Hypothetical incident:** after the carrier confirms circuit A is Up, ECS `10.60.1.20` calls `https://erp.internal.example` and times out.

Do not jump to "Express Connect is broken" from a single HTTP timeout. Walk through layer by layer:

### Step 1 — Verify DNS and Endpoint

On an authorized ECS:

~~~bash
# Read-only lookup, changes nothing
getent hosts erp.internal.example

# Time-bounded application connectivity check
curl --connect-timeout 5 --max-time 10 -vk https://erp.internal.example/
~~~

`-k` here is strictly for transport/TLS troubleshooting in test environments; **omit `-k` when validating certificates properly in production**. If DNS returns a public IP or wrong IP, fix DNS/split-horizon rather than altering Express Connect routes blindly.

### Step 2 — Check Routes on Every Device

| Device / Layer | Expected State |
|---|---|
| ECS/VPC route table | Route `172.20.0.0/16` has a valid next hop toward the hybrid path |
| TR/ECR | Path to VBR is selected and permitted for distribution |
| VBR | Route to IDC has a valid next hop / BGP peer |
| CPE | Return route `10.60.0.0/16` points toward the circuit/VBR |
| IDC Firewall | Permits traffic from the ECS subnet to ERP/port 443 and return replies |

**Common pitfall:** the IDC route exists in the VBR's BGP table yet is not imported/propagated into the TR; or the IDC learns other prefixes while missing `10.60.0.0/16`.

### Step 3 — Check Peers and Physical Link

Verify port `Up`, BGP `Established`, advertised/received prefixes, interface counters, and physical errors. Link status and BGP status are distinct layers. If BGP is not Established, verify IPs/ASN/MD5/VLAN/mask and any firewall blocking TCP/179 in your environment.

### Step 4 — Check Security Policies and Data Plane

If bidirectional routes are valid yet traffic times out:

- Check ECS security groups, vSwitch network ACLs, and host firewalls.
- Check IDC firewalls/NAT and whether source IPs are being translated unexpectedly.
- Inspect VPC Flow Logs on the ECS ENI if enabled to see whether flows are `ACCEPT` or `REJECT` at the observation point.
- Verify the ERP listens on TCP 443, has valid TLS, and check application logs on the IDC server.

**Flow Log `ACCEPT` does not prove the app returned HTTP 200.** Likewise, missing Flow Log entries do not prove drops if log scope or time windows are mismatched.

### Step 5 — Gather Evidence and Route to the Right Owner

Record UTC timestamps, port state, circuit/VBR IDs, BGP peer state, route tables, error counts, source/destination IPs, carrier ticket IDs, and impact. Triage by domain:

- **Carrier/physical** faults → work with carrier and IDC ops.
- **VBR/BGP/route** faults → cloud network and IDC network teams together.
- **SG/NACL/firewall/DNS** faults → policy or application platform owners.
- **TLS/API/database** faults → application and target system owners.

## 13. Common Issues and Isolation Guide

| Symptom | Possible Cause | Next Step |
|---|---|---|
| Physical port `Down` | Activation/billing incomplete, fiber/SFP/carrier fault | Check order status, ISP ticket, and optical port levels |
| Port `Up` but point-to-point ping fails | Wrong VLAN, IP/mask, interface, or device blocks ICMP | Verify link config, peer IPs, and interface counters |
| BGP peer fails to establish | Wrong ASN, peer IP, MD5, or TCP/179 blocked | Verify BGP group settings and CPE config |
| BGP Established yet no IDC routes | CPE not advertising, or prefixes filtered | Check advertised/received routes and prefix policies |
| VBR has routes yet VPC cannot see IDC | Missing VBR/VPC attachment, propagation, or TR/ECR association | Inspect route tables and attachment statuses |
| IDC cannot send replies back to ECS | Missing return route, firewall block, or wrong NAT | Verify route `10.60.0.0/16` on CPE and firewall |
| Works in one direction only | Asymmetric routing, stateless ACL, firewall session mismatch | Trace both directions, especially with 2 circuits |
| Network works yet large transfers crawl | Bandwidth cap, congestion, MTU, QoS | Monitor utilization/drops and run controlled tests |
| Two circuits yet failover fails | Shared failure domain, missing BFD/health checks, or route preference | Inspect real paths, test failover and route selection |
| Region B cannot reach IDC | Missing inter-region attachment/capacity or route propagation | Inspect CEN/TR and inter-region links/fees |
| ERP returns 401/403 | Application auth, IAM, or API policy | Inspect app/auth logs instead of changing physical links |

## 14. Cost Design and Rollout Planning

Express Connect has charges across multiple layers. Per current billing docs, **dedicated lines can incur third-party and Alibaba Cloud fees**, including:

| Fee Category | Cost Item to Budget | Typically Billed By |
|---|---|---|
| **Line from IDC to POP** | Circuit lease, fiber pulling, installation | Carrier/ISP or partner |
| **In-building cross-connect** | Cabling inside IDC/access point, rack/patch fees | Data center / third party |
| **Port resource** | Express Connect port by speed and term | Alibaba Cloud |
| **Outbound data transfer** | Traffic **from Alibaba Cloud to IDC** over the circuit per tariff | Alibaba Cloud |
| **Hosted service** | Shared/leased service fee from NSP, plus applicable cloud fees | Partner / Alibaba Cloud per contract |
| **ECR/CEN/TR and inter-region** | Attachments, processing/forwarding, inter-region bandwidth/data transfer per mode | Alibaba Cloud |
| **Monitoring/logging** | SLS, CloudMonitor per service, log retention | Alibaba Cloud |
| **Redundancy** | Second circuit/port, independent carrier, backup CPE | Carrier / Alibaba Cloud / enterprise |

Never assume "dedicated circuit" means **free data transfer** or a one-time installation fee. Check tariffs by account/region/circuit, traffic direction, subscription package, and partner agreements.

### Budgeting Formula Without Invented Unit Prices

\[
C_{\text{month}} \approx
C_{\text{carrier}} +
C_{\text{crossconnect}} +
C_{\text{ports}} +
C_{\text{outbound}} +
C_{\text{ECR/CEN}} +
C_{\text{monitoring}}
\]

Where:

- `C_carrier` and `C_crossconnect` come from carrier/IDC contracts.
- `C_ports` depends on port speed, port count, and lease term.
- `C_outbound` depends on cloud-to-IDC data volume and regional unit rates.
- `C_ECR/CEN` adds feature and inter-region link fees if used.
- `C_monitoring` depends on log/metric volume and retention.

For sound decisions, compare **12–36 month TCO**, factoring in provisioning lead time, outage downtime cost, and redundancy overhead. A cheaper circuit is poor value if repairs take months or backups saturate during failover.

### Phased Rollout Plan

1. **Design:** network diagram, IPs/CIDRs, bandwidth, regions, routing, and security.
2. **Approve/procure:** carrier, access point, LOA, SLA, budget, and owners.
3. **Provision:** circuits/ports, VBRs, ECR/TR/CEN, routes, and permissions.
4. **Verify:** L1/L2, BGP, routes, security, HTTP/TCP, throughput, and failover.
5. **Cutover:** shift a small share of traffic, monitor, keep rollback ready to legacy path.
6. **Operate:** dashboards/alerts, carrier tickets, runbooks, capacity/cost reviews.

## 15. Design Exercise: Dual-Circuit Hybrid Connectivity

**Scenario:** an order system runs ECS inside Singapore VPC `10.60.0.0/16`, with an ERP in the IDC at `172.20.0.0/16`. The service requires dedicated connectivity, must recover if one circuit fails, and must prevent arbitrary IDC hosts from freely accessing every ECS.

### Part A — Complete the Addressing Table and Topology

Use these simulated parameters:

| Component | Circuit A | Circuit B |
|---|---|---|
| Carrier | ISP A | ISP B |
| Access point | POP A | POP B, distinct from POP A |
| VBR | VBR A | VBR B |
| VLAN | `101` | `102` |
| Link subnet | `172.31.255.0/30` | `172.31.255.4/30` |
| VBR IP | `172.31.255.1` | `172.31.255.5` |
| CPE IP | `172.31.255.2` | `172.31.255.6` |
| VBR ASN | `45104` | `45104` |
| CPE ASN | `65010` | `65010` |
| Mode | Active | Standby |

Draw the diagram **IDC → 2 CPEs/circuits → 2 VBRs → ECR or TR → VPC → ECS**. If only one IDC router exists, explicitly mark the remaining **single point of failure**.

### Part B — Propose the Route Table

| Where Checked | Destination | Next Hop / How Learned | Expected Behavior |
|---|---|---|---|
| CPE A | `10.60.0.0/16` | BGP via VBR A | Preferred path A |
| CPE B | `10.60.0.0/16` | BGP via VBR B | Standby |
| VBR A | `172.20.0.0/16` | BGP from CPE A | Forwarded to TR/ECR |
| VBR B | `172.20.0.0/16` | BGP from CPE B | Backup route |
| VPC/TR | `172.20.0.0/16` | Valid VBR/attachment | ECS can send to IDC |
| IDC firewall | `10.60.0.0/16` | Exact route from CPE | Permits replies |

Note this is a **logical model**: exact route placement, association, propagation, and preference depend on ECR/CEN/TR modes. Never copy one identical route table across all components without consulting product docs.

### Part C — Write a Test Checklist

For both scenarios, record **expectations and evidence to collect**:

**Scenario 1: normal operation.** Ports A/B Up, BGP A/B Established, ECS connects to `172.20.10.20:443` successfully, path A preferred, monitoring reports zero alerts.

**Scenario 2: circuit A failure.** BFD/BGP and monitoring detect path A down; routes shift to B, app sees brief disruption at most and recovers within RTO. Verify backup handles throughput, return routes also shift, and firewalls allow it.

Fill in results:

| Test Item | Expected Result | Actual Observation / Evidence |
|---|---|---|
| Ports A and B | `Up` before test | … |
| BGP peers A and B | `Established` | … |
| BGP advertised/received routes | Only approved prefixes | … |
| ECS → ERP TCP 443 | Connection succeeds | … |
| Circuit A down | Path B carries traffic | … |
| Failover RTO | Within design target | … |
| Security groups/firewalls | Block ports outside allowlist | … |
| Alerts and ActionTrail | State changes/events recorded | … |
| Cost estimate | Covers ports/carrier/outbound/CEN | … |

### Part D — Analysis Questions

1. Why can two circuits with the same carrier and same access point still form a shared point of failure?
2. Why does having `172.20.0.0/16` in the VPC without `10.60.0.0/16` on the CPE cause timeouts?
3. Are Port `Up` and BGP `Established` enough to conclude the ERP application works?
4. A CPE receives too many unintended prefixes: which policy should be inspected?
5. Primary is 1 Gbps, backup is 200 Mbps, peak traffic is 650 Mbps: what can happen during failover?
6. Why does traffic over dedicated Express Connect still need TLS or appropriate encryption?
7. If a Singapore IDC accesses a VPC in another region, what extra components and fees are required?
8. When the API returns 403 despite clean TCP connectivity, which layer should be checked next?

**Completion criteria:** the lab includes an independent dual-path diagram, non-overlapping CIDRs, clear bidirectional routing, restricted access controls, measurable failover tests, and a budget covering every major component.

## 16. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| "Express Connect is an Internet VPN." | Express Connect uses dedicated circuits; IPsec VPN is a separate tunneling solution. |
| "Port Up means ECS can reach the IDC." | You still need VLANs, IPs, VBR, bidirectional routes, firewalls, and the application. |
| "A private link is always encrypted." | Encryption requires configuring TLS/IPsec/MACsec if required by architecture. |
| "A VBR is a VPC." | VBR is the circuit border router; VPC is the cloud resource network. |
| "BGP Established means prefixes reached the VPC." | Routes still need advertisement/import acceptance, installation, and propagation through TR/ECR. |
| "Two ports automatically give HA." | You need diverse paths, health checks, route preference, backup capacity, and testing. |
| "A leased line has unlimited bandwidth." | Limits still apply at ports, VBRs, CEN/TR, QoS, and carrier contracts. |
| "Connecting one region connects all regions." | Inter-region connectivity requires separate attachments/routing and billing. |
| "Using a dedicated circuit suffices to allow all subnets." | Security groups/firewalls, permissions, and network segmentation are still mandatory. |
| "Deleting a circuit stops all fees immediately." | Check port subscription status, carrier contracts, and related services. |

## 17. Official References and Next Steps

**Alibaba Cloud sources to cross-check during live deployment:**

- [What is Express Connect](https://www.alibabacloud.com/help/en/express-connect/product-overview/what-is-express-connect/): roles of physical connections, VBR, and ECR in hybrid networks.
- [Physical Connection](https://www.alibabacloud.com/help/en/express-connect/user-guide/what-is-a-physical-connection/): dedicated connections and hosted connections.
- [Dedicated connection provisioning process](https://www.alibabacloud.com/help/en/express-connect/user-guide/process-of-creating-a-dedicated-physical-connection/): port application, LOA, carrier coordination, acceptance, and VBR creation.
- [Create and manage VBRs](https://www.alibabacloud.com/help/en/express-connect/user-guide/create-and-manage-a-vbr): VLANs, gateway IPs, VBR routing.
- [Configure and manage BGP](https://www.alibabacloud.com/help/en/express-connect/user-guide/configure-and-manage-bgp): ASNs, peers, BGP configuration.
- [Connect to a VPC](https://www.alibabacloud.com/help/en/express-connect/user-guide/connect-to-a-vpc): connecting VBR, CEN, and VPCs.
- [Create and manage ECR](https://www.alibabacloud.com/help/en/express-connect/user-guide/create-and-manage-the-leased-line-gateway-ecr): connecting via Express Connect Router and ASN rules.
- [Active/standby Express Connect circuits](https://www.alibabacloud.com/help/en/express-connect/use-cases/create-active-or-standby-physical-connections): dual-circuit model and failover.
- [Configure a VBR failover group](https://www.alibabacloud.com/help/en/express-connect/user-guide/configure-a-failover-group): BFD, VBR group prerequisites, configuration workflow.
- [MACsec](https://www.alibabacloud.com/help/en/express-connect/user-guide/macsec): Layer 2 encryption and constraints.
- [Billing overview](https://www.alibabacloud.com/help/en/express-connect/product-overview/billing-overview/): carrier, port, and outbound data transfer fees.
- [Monitor and create alerts for physical connections](https://www.alibabacloud.com/help/en/express-connect/user-guide/monitoring-and-alerting-for-connections-over-express-connect-circuits): port monitoring and alerting.

Express Connect underpins many **hybrid cloud** and **inter-region** architectures: an IDC can interact with ECS/ACK and data services inside VPCs while CEN/TR/ECR handle route distribution and scaling across multiple VPCs, accounts, or regions. When taking real systems into production, always verify **addressing and bidirectional routes, access controls, encryption sources, backup link independence, monitoring, and costs**. Product specs, quotas, fees, and features vary by region and over time, so consult official docs and the Console before purchasing or cutting over.
