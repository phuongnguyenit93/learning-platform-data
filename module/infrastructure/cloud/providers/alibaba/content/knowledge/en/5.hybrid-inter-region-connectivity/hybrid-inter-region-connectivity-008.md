# Designing Redundant Connectivity and Avoiding Routing Loops on Alibaba Cloud

A link from an enterprise data center to Alibaba Cloud can run reliably for months and then break when a physical port, edge appliance, carrier, or routing session fails. Adding backup links reduces risk, yet uncontrolled configuration can bounce routes back to their origin, cause routes to oscillate continuously (*route flapping*), form forwarding cycles (*routing loops*), or push forward and return traffic onto incompatible paths.

This lesson belongs to the **Hybrid and Inter-Region Connectivity** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Learners apply **Express Connect, Virtual Border Router (VBR), Express Connect Router (ECR), IPsec-VPN, Cloud Enterprise Network (CEN), and Transit Router (TR)** to design connectivity across on-premises systems, VPCs, and regions. This underpins running ECS, OSS, databases, containers, serverless, and event-driven services on scalable, observable, and cost-controlled infrastructure.

> **Scope and principles:** this is a design lesson, not a set of copy-paste commands for production routers. Exact settings depend on TR/ECR/VPN edition, supported regions, CPE software, carriers, and existing route policies. CIDRs, ASNs, and names in examples are lab assumptions; replace them with planned addressing and inspect route tables before applying.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **device redundancy**, **physical link redundancy**, **VPN redundancy**, **routing redundancy**, and **inter-region redundancy**.
2. Choose between **active/standby** and **active/active (ECMP)** based on bandwidth needs, session stability, and failure domains.
3. Read relationships among VPC route tables, TR association, TR route learning/propagation, VBR/ECR, and BGP on the CPE.
4. Design **route advertisement/acceptance policies** to prevent routes from reflecting back to their origin, even with multiple data centers or backup VPNs.
5. Explain **longest prefix match**, route preference, BGP AS_PATH, local preference, MED, health checks, and BFD within the exact scope where each applies.
6. Plan per-link failure drills, measure convergence time, test bidirectional traffic, and detect blackholes, asymmetry, or flapping.

## 2. Understanding Redundancy and Loops Properly

| Concept | Meaning | Consequence If Ignored |
| --- | --- | --- |
| **Single point of failure (SPOF)** | A single component whose failure downs connectivity | One router or one fiber cut knocks out the entire service |
| **Failure domain** | Group of components that can fail together | Two fibers via the same carrier or same POP still fail simultaneously |
| **Active/standby** | One primary path carries traffic while backup has lower preference | Must prove backup routes are ready and converge when primary dies |
| **Active/active / ECMP** | Two or more equal-preference next hops forward traffic together | Can split sessions unevenly or cause asymmetry through firewalls |
| **Route convergence** | Process of updating routes after topology/peer changes | Outages, packet loss, and timeouts during failover |
| **Blackhole** | Route exists, yet next hop can no longer forward | Packets drop silently even though routes appear present |
| **Routing loop** | Packets bounce back and forth between routers | TTL expires, wastes bandwidth, service becomes unreachable |
| **Route flapping** | Routes are repeatedly advertised and withdrawn | Control-plane CPU spikes, sessions drop, paths turn unstable |
| **Asymmetric path** | Forward and return paths take different links | May be valid, yet breaks sessions on stateful firewalls/NAT |

**Two loop layers to distinguish:** Layer 2 loops (*Ethernet bridging loops*) require mechanisms such as STP, proper VLAN design, and Layer 2 split horizon; **Layer 3 loops** in this lesson stem from routes/next hops/BGP and must be solved in **route tables, advertisement config, and AS_PATH controls**. Turning up extra links without controlling route advertisement direction will not fix loops.

### Why Do Two Links Not Automatically Equal HA?

Two Express Connect circuits plugged into two ports on the **same CPE device**, the same carrier POP, and the same fiber conduit still share multiple failure points. Good redundancy separates as many **independent failure domains** as practical:

- Two edge routers/firewalls configured for HA.
- Two Express Connect circuits using diverse physical paths/access points and, where feasible, different carriers.
- Separate VBRs, BGP peers, and route policies per link.
- IPsec-VPN built over an independent Internet path if the design must survive losing both dedicated circuits.
- VPC applications and critical dependencies designed for multi-zone/region availability; redundant network links alone do not make an application HA.

No architecture guarantees switchover with **zero packet loss and zero dropped connections** under every condition; define network RTO, tolerable latency, and application session behavior before choosing.

## 3. Sample Topology: Two Express Connect Circuits, One Backup VPN, Two Regions

Assume an enterprise runs an ordering system in its data center (IDC) and Alibaba Cloud in Singapore, plus a backup VPC in Tokyo.

| Zone / System | Hypothetical CIDR | Function |
| --- | --- | --- |
| Internal IDC | **172.20.0.0/16** | Internal users and business systems |
| Singapore VPC | **10.40.0.0/16** | Order system ECS, ACK, RDS |
| Tokyo VPC | **10.50.0.0/16** | Secondary services or cross-region recovery scenario |
| IDC router | **ASN 65020** | Advertises IDC network via BGP |
| Cloud router via ECR/VBR | **ASN per supported config** | BGP peering with IDC |

Networks in this example **do not overlap CIDRs**. In live operations, also check secondary VPN pools, subnets, partner networks, CEN-connected regions, NAT ranges, and planned future space. Overlapping CIDRs make routing ambiguous even when BGP is healthy.

~~~mermaid
flowchart LR
    subgraph IDC["IDC - 172.20.0.0/16"]
      R1["CPE/Router A"]
      R2["CPE/Router B"]
      LAN["Servers / Firewall"]
      LAN --- R1
      LAN --- R2
    end
    R1 == "Express Connect 1" ==> VBR1["VBR-1"]
    R2 == "Express Connect 2" ==> VBR2["VBR-2"]
    R2 -. "Backup IPsec VPN" .-> VPN["VPN attachment (2 tunnels)"]
    VBR1 --> ECR["ECR or direct VBR"]
    VBR2 --> ECR
    ECR --> TRSG["CEN Enterprise TR Singapore"]
    VPN --> TRSG
    TRSG --> VPCSG["VPC Singapore - 10.40.0.0/16"]
    TRSG == "CEN inter-region" ==> TRJP["CEN TR Tokyo"]
    TRJP --> VPCJP["VPC Tokyo - 10.50.0.0/16"]
~~~

**How to read the diagram:**

- Express Connect carries dedicated-circuit traffic. Each circuit binds to a VBR; VBRs can aggregate via **ECR** before connecting to **CEN Enterprise Edition TR**, or attach directly where supported by architecture/product.
- IPsec-VPN serves as a **backup link over a different transport medium**, typically with different latency and throughput than dedicated lines. For TR-attached VPNs, only **Enterprise Edition TR** supports it and regional availability must be checked.
- TR Singapore links the local VPC and TR Tokyo via an inter-region connection. **Express Connect redundancy does not automatically provide redundancy for CEN inter-region, VPC, or applications**.
- The VPN path in the diagram is a **dual-tunnel IPsec connection**; two tunnels do not fully replace two independent ISPs if both share the same CPE and Internet circuit.

## 4. Choosing Active/Standby vs. Active/Active

| Factor | Active/Standby | Active/Active (ECMP) |
| --- | --- | --- |
| Normal path | Primary preferred, backup stands by | Distributes flows across equal-cost next hops |
| Bandwidth utilization | Backup normally idle | Can utilize combined capacity across links when traffic hashes well |
| Operability | Easy to trace flows; requires testing failover/failback | Must check per-flow hashing, MTU, and firewall state |
| Asymmetric link quality | Fits Express Connect primary + VPN backup | Fits nearly equivalent paths supporting ECMP |
| SPOF reduction | Depends on physical and hardware independence | Still depends on physical and hardware independence |
| Risks | Backup undersized at takeover | Asymmetry, session drops if firewalls/NAT do not share state |

**Practical recommendation:** if Express Connect provides steady latency and VPN is strictly an emergency path, start with **Express Connect primary / IPsec standby**. With **two Express Connect circuits** of equal capacity at diverse POPs where both must be utilized, evaluate **ECMP** after confirming VBR/ECR/TR and CPE support. Avoid treating ECMP as a universal flag to toggle on across all product editions.

## 5. Bidirectional Routing: What Decides Whether Failover Actually Works

Physical link/tunnel **UP** confirms only part of the system. For IDC and ECS to communicate, valid routes must exist **in both forward and return directions**, while security groups, ACLs, firewalls, and applications also permit the traffic.

### 5.1 Route Tables Model

| Location | Minimum Route Needed | Meaning |
| --- | --- | --- |
| IDC router | **10.40.0.0/16** toward Express Connect/VPN; **10.50.0.0/16** per inter-region policy | IDC has paths to VPCs |
| VBR/ECR or VPN | **172.20.0.0/16** from IDC | Alibaba Cloud knows which link reaches on-premises |
| CEN TR Singapore | **172.20.0.0/16** → ECR/VBR or VPN; **10.40.0.0/16** → VPC Singapore; **10.50.0.0/16** → inter-region | TR selects an available next hop |
| Relevant VPC Singapore route table | **172.20.0.0/16** → TR and **10.50.0.0/16** → TR when needed | ECS replies to IDC and reaches Tokyo |
| CEN TR Tokyo | **10.40.0.0/16**, **172.20.0.0/16** → inter-region; **10.50.0.0/16** → VPC Tokyo | Reverse routing in the second region |
| Relevant VPC Tokyo route table | **172.20.0.0/16**, **10.40.0.0/16** → TR if allowed by design | Prevents blackholing on return traffic |

**Warning:** the table lists the **desired state**, not routes that magically populate in every attachment mode. On **Enterprise Edition TR**, examine **association**, **route learning/propagation**, **route synchronization**, and each VPC/VBR/VPN route table individually. CEN may auto-add certain routes depending on advanced attachment options; inspect live state instead of assuming.

### 5.2 How Does Association Differ from Route Propagation?

On Enterprise Edition TR:

1. **Associated forwarding (association)**: each attachment binds to **one** TR route table to look up next hops when traffic enters **into** the TR.
2. **Route learning/propagation**: a TR route table can **learn** routes from one or more attachments; each attachment can propagate routes into multiple TR route tables when enabled.
3. **Route synchronization / route distribution**: determines whether TR routes push down into attached networks/connections where supported by features and options.
4. **Routing policy**: filters and alters attributes of advertised routes on **Ingress Regional Gateway** (entering TR) or **Egress Regional Gateway** (leaving TR) on the relevant TR route table.

For example, the Singapore VPC attachment associates with table **prod**, yet table **prod** has not learned **172.20.0.0/16** from VBR/VPN. ECS instances can still send packets into the TR only to be blackholed. Alternatively, the TR knows `172.20.0.0/16` while the VPC lacks a route back to the TR; packets drop before the TR even sees them.

### 5.3 Longest Prefix Match Precedes Route Preference

A router generally prefers a route with a **longer prefix** before applying other path preferences, for example:

~~~text
Destination: 172.20.10.15

172.20.0.0/16   -> Express Connect (primary)
172.20.10.0/24  -> VPN (backup)

Result: /24 via VPN is selected for destination 172.20.10.15.
~~~

That is why you cannot engineer failover simply by saying "prefer Express Connect over VPN" if **the two paths do not advertise the exact same prefix set with matching prefix lengths**. Verify route aggregation, more-specific prefixes, and route filtering.

## 6. Express Connect and IPsec-VPN Redundancy Using BGP

### 6.1 Express Connect Primary Path

**BGP** enables VBR/ECR and CPE to exchange routes dynamically. When BGP adjacency drops or a route is withdrawn, route tables know to drop the primary path. With two dedicated circuits, configure each circuit/VBR per plan and confirm peering along with live prefixes.

Components to check:

- **BGP peer state** is stable, with matching ASNs, peer IPs, authentication if used, and reasonable maximum-prefix limits.
- **Outbound prefix list from IDC** contains only networks genuinely owned by the IDC, e.g., **172.20.0.0/16**; never recklessly advertise a default route **0.0.0.0/0** or all of RFC 1918.
- **Inbound prefix list at IDC** accepts only VPCs the IDC is authorized to reach, e.g., **10.40.0.0/16** and **10.50.0.0/16** if cross-region policy allows.
- **A BGP route does not automatically mean a healthy path**: the next hop may stay up while the remote service fails, or MTU, ACLs, or firewalls break application health checks.
- **ECR** supports route maps to filter, modify attributes, and control primary/backup selection. If using direct VBR attachments, check exact control and route-preference rules in that topology's docs.

### 6.2 TR-Attached VPN as Backup

Alibaba Cloud supports the **Express Connect primary + IPsec-VPN backup** architecture. In product guidelines for **TR**:

- The IPsec attachment uses **BGP or static routing**; the vendor recommends BGP.
- On a single IPsec connection, **use only one routing method** without mixing static and BGP; both tunnels should use the same method. When using BGP, both tunnels share the same local ASN on each side.
- With **static routing**, the on-prem CPE must support **static ECMP** across both tunnels; otherwise asymmetric routing can occur.
- New IPsec connections default to **dual-tunnel mode since November 26, 2024**, yet dual tunnels protect only the VPN link and do not guarantee two independent ISPs.

For routes with the same destination prefix via Express Connect (VBR/ECR) and an IPsec attachment, **TR prefers VBR/ECR over IPsec under Alibaba Cloud's primary/backup route selection rules**. The IDC side must **configure preference independently** so it selects Express Connect as primary for IDC → cloud. Product docs illustrate:

~~~text
IDC -> Cloud:
  Preferred: BGP route learned via Express Connect
  Standby  : BGP route or static route via IPsec

Cloud -> IDC (on TR, for identical prefixes):
  Preferred: VBR/ECR route
  Standby  : IPsec route

When primary fails:
  Primary route is withdrawn / marked unavailable
  -> TR and IDC select the remaining available backup next hop
  -> Packets traverse VPN under the backup's new constraints
~~~

**Do not declare redundancy successful from tunnel status alone.** Test bidirectional application access, inspect active Next Hops on TR and IDC, and check whether firewall state or MTU drops sessions after switchover.

### 6.3 Two Express Connect Circuits: Simultaneous or Primary/Standby?

With two VBRs connected to ECR/CEN, you can design:

- **Primary/standby:** use route policy priority or supported BGP path attributes to favor one VBR; the second stands ready when the primary withdraws routes.
- **ECMP:** select multiple equal-cost paths to distribute flows where supported by topology and products. Forward and return paths need not hit the same circuit; stateful devices must tolerate asymmetric link traversal.
- **Fast failover group:** when two VBRs reside in the same region under the same ECR/CEN with **BFD** enabled as required, a failover group can speed convergence after failure. Must meet product limits and be tested live.

For example, an **ECR route map** can apply **AS_PATH prepend** on one path to make it less preferred in route selection. Never apply prepending blindly: its effect depends on route comparison policies at both ends; on CEN TR, routing policies can also adjust attributes and **Route Priority**, so inspect effective routes after applying.

### 6.4 Choosing Failure Detection Mechanisms

| Mechanism | What It Detects | Scope and Caveats |
| --- | --- | --- |
| **BGP peer state / hold timer** | BGP session loss | Does not verify application or DNS health |
| **BFD** | Rapid reachability loss between two BFD endpoints | Both ends must support compatible configs; tune timers to avoid false positives |
| **VBR health check** | ICMP probes over Express Connect from Alibaba Cloud to IDC | Can pair with **Switch Route** to shift between eligible Express Connect circuits |
| **Fast failover group** | Coordinates VBR failover using BFD per product specs | Two VBRs in same region, same ECR/CEN, meeting group prerequisites |
| **VPN tunnel / DPD / BGP monitoring** | IPsec tunnel or peer stops responding | Does not replace end-to-end tests over the backup path |
| **Synthetic application probes** | Real app endpoint access from both sides | Catches app-layer failures and broken return paths |

**Critical limitation:** **VBR health check + Switch Route** is documented for switching between **Express Connect circuits**—it **cannot be used directly to switch between Express Connect and IPsec-VPN**. For EC/VPN hybrid failover, path switching relies on **TR route selection, route/BGP state, and IDC preference** per the chosen design.

## 7. Preventing Routing Loops and Route Flapping

### 7.1 How Loops Form

Suppose IDC-A and IDC-B already share a private WAN, and then both connect to CEN:

~~~mermaid
flowchart LR
    A["IDC-A / AS 65020"] -->|"Advertises prefix A"| VA["VBR-A"]
    VA --> TR["CEN TR"]
    TR --> VB["VBR-B"]
    VB -->|"Re-advertises prefix A"| B["IDC-B / AS 65030"]
    B -->|"Inter-IDC WAN advertises prefix A back"| A
~~~

If IDC-B advertises prefix A back to IDC-A over the WAN and routers prefer the indirect route over the origin, the network may continuously **withdraw and re-advertise the prefix**. Because certain access devices/VBRs **do not preserve the full original AS_PATH**, you cannot rely solely on BGP detecting its own ASN in `AS_PATH` to prevent loops. Alibaba Cloud explicitly warns against connecting multiple IDCs, VBRs, and VPNs to CEN in ways that cause **route flapping**.

The same issue occurs if an on-prem prefix learned via **VBR-1** gets exported by CEN out **VBR-2/VPN** and feeds back into the same IDC as a cloud-originated route—especially right as Express Connect recovers after backup VPN has been carrying traffic.

### 7.2 Prevention Principles

1. **Clear single origin for every prefix**: IDC prefixes advertise only from legitimate IDC connections; VPC prefixes advertise only from authorized cloud endpoints.
2. **Never re-advertise on-prem routes back to on-prem via another path**, unless intentional transit is explicitly designed, verified, and governed by dedicated policies.
3. **Filter inbound and outbound via prefix lists/route maps/policies**: match origin, source instance type, source/destination attachment, region, CIDR, and ASN; enforce explicit allowlists.
4. **Ensure all backup paths advertise the exact intended prefix set**: prevent a more-specific backup route from hijacking the primary via longest-prefix match.
5. **Check AS_PATH and AS_PATH prepend**, while **never assuming the cloud preserves AS_PATH** across every VBR/access device/ECR/TR.
6. **Never blindly redistribute all routes across BGP, OSPF, static, CEN, and VPN**. When redistribution is needed, add prefix filters, route tags, and anti-reimport policies.
7. **Never use a default route as a lazy shortcut** for the whole hybrid network; advertise `0.0.0.0/0` only where explicitly supported and backed by verified egress/firewall design.
8. **Control auto-generated CEN/TR routes** when creating attachments, enabling propagation, prefix lists, or inter-region sync. Compare route tables **before and after** every change.

### 7.3 What Does the Default Reject Policy Between VBR/VPN Do?

On CEN **Enterprise Edition TR**, when attaching a VBR or IPsec connection, the system can auto-create an **Egress Regional Gateway routing policy** with **Policy Priority 5000 / Reject** to block certain **VBR/VPN → VBR/VPN** paths. This acts as a safeguard against mutually re-advertising routes into a loop.

**Do not delete or override that default just because two data centers want to see each other.** If business truly requires IDC-A ↔ IDC-B transit through the cloud, design transit deliberately with prefix filters, strict policies, and loop testing. Custom TR routing policies using lower priority numbers can override the default in permitted cases; carefully inspect **Ingress vs. Egress**, source instance types, and destination attachments.

A **route authorization matrix** should be approved beforehand:

| Source | Allowed Destination | Exported Routes | Routes to Block |
| --- | --- | --- | --- |
| IDC | VPC Singapore | 172.20.0.0/16 ↔ 10.40.0.0/16 | Any prefix outside scope |
| IDC | VPC Tokyo (if approved) | 172.20.0.0/16 ↔ 10.50.0.0/16 | Unauthorized Tokyo VPC networks |
| IDC via VBR-1 | IDC via VBR-2 | **No default reverse transit** | Prefix 172.20.0.0/16 re-learned from IDC itself |
| VPC Singapore | VPC Tokyo | 10.40.0.0/16 ↔ 10.50.0.0/16 if needed | Routes to other networks |

This is a **target matrix**, not an auto-deployed config. **Routing policies** filter routes; **security groups, ACLs, and firewalls** still decide whether packets pass. Advertising a route never grants application permissions.

### 7.4 Vendor-Neutral Route Filter Design Example

~~~text
IDC-owned prefix       : 172.20.0.0/16
VPC-SG prefix          : 10.40.0.0/16
VPC-Tokyo prefix       : 10.50.0.0/16

On CPE, outbound toward cloud:
  ALLOW: 172.20.0.0/16 (IDC-owned origin)
  DENY : Routes learned from cloud, default route, and prefixes outside allowlist

On CPE, inbound from cloud:
  ALLOW: 10.40.0.0/16
  ALLOW: 10.50.0.0/16 (if Tokyo region is permitted)
  DENY : 172.20.0.0/16 bouncing back from cloud and unauthorized prefixes

On TR, egress toward VBR/VPN:
  ALLOW: Approved VPC prefixes
  DENY : IDC prefixes learned from VBR/VPN exported back out VBR/VPN
         (retain default anti-loop policy unless custom-designed)
~~~

These **ALLOW/DENY** lines are **pseudo-policy** for design and review. Do not paste them as router CLI or CEN API JSON. Exact policy ordering, match semantics, and prefix lengths must be verified against your CPE vendor and Alibaba Cloud product version.

## 8. Multi-Region Connectivity: Avoid Accidentally Turning CEN into a Transit Network

Expanding to Tokyo multiplies potential paths. For example, the IDC can reach Tokyo **via TR Singapore ↔ TR Tokyo**, and later the enterprise adds a direct Express Connect circuit in Tokyo. Two paths now exist to the same **172.20.0.0/16** or **10.50.0.0/16**.

Document these decisions explicitly:

- **Is CEN permitted to transit traffic cross-region?** Enable route learning and synchronization only for necessary routes; never blindly advertise all IDC/VPC prefixes to all regions.
- **Which region is the preferred ingress for on-premises?** With two IDC entry points, choose via locality, latency, and product-supported **AS_PATH/MED/ECR/TR preference**, then verify live routes.
- **Do backup routes create cross-region hairpins?** For instance, Tokyo → Singapore → IDC → Tokyo wastes money, inflates latency, and risks loops.
- **Do CIDRs overlap across VPCs and on-premises?** Never paper over overlap by advertising extra routes; fix addressing, use proper proxies/NAT, or redesign.
- **Do cross-region and cross-border links** satisfy data residency rules, latency targets, and CEN/CDT budgets?

In topologies with **ECR connecting multiple TRs/regions**, ECR offers path-preference controls such as **MED/default path** per product guides. However, route selection precedence follows distinct rules in **TR** and **ECR**: do not assume "lowest MED always wins" or that every CPE BGP attribute survives every hop. Use **Route Entry, Route Attributes, Next Hop, Candidate/Available status**, and version-matched docs to verify active paths.

## 9. Step-by-Step Safe Deployment Workflow

### Step 1 — Lock Down Targets and Failure Domains

Document network SLO/RTO, peak traffic, minimum bandwidth during VPN takeover, MTU, latency, protocols requiring session persistence, and faults to survive. Verify the backup **does not depend on the same ISP/CPE/POP** as primary, or document residual risk.

### Step 2 — Plan Prefixes and ASNs

Inventory all prefixes across IDCs, VPCs, regions, partners, and tunnels; remove overlaps. Record each side's ASN, peer IPs, private ASN usage, export/import policies, and max-prefix limits. **Never use a broad summary route to mask missing IP inventory.**

### Step 3 — Create Connections and Bind Route Tables

Provision Express Connect circuits, VBRs, ECR (if used), CEN Enterprise Edition TR, VPC attachments, inter-region connections, and VPN attachments per product docs. On the TR, explicitly verify:

1. Which attachment is **associated** with which route table.
2. Which route table **learns** routes from VBR/ECR, IPsec, VPC, and inter-region links.
3. Which routes **propagate/synchronize** back to each attachment/VPC.
4. Which routes are permitted/rejected by **routing policies**.
5. That the default anti-loop **VBR/VPN-to-VBR/VPN** policy remains active.

### Step 4 — Configure Primary/Backup on Both Sides

Ensure advertised prefixes match cleanly in scope. Verify Cloud → IDC prefers Express Connect per current route selection, and IDC → Cloud prefers Express Connect per CPE config. When shutting down primary, both sides must switch to VPN; upon recovery, inspect failback and active session impact.

### Step 5 — Apply Traffic Policies

Align security groups, network ACLs, CPE firewalls, VPN encryption domains/traffic selectors, and DNS. Open only genuinely needed ports and CIDRs; test both **permitted** and **denied** flows, including post-failover states.

### Step 6 — Validate Routes Before Production Cutover

Minimum verification checklist:

| Check | Expected Result |
| --- | --- |
| IDC → Singapore | Primary over Express Connect |
| Singapore → IDC | Return path over Express Connect |
| IDC → Tokyo | Follows approved inter-region route |
| IDC route learned via VPN | Present as backup, does not hijack primary via more-specific prefix |
| VBR/VPN export to IDC | VPC prefixes only; IDC does not receive its own prefix back |
| CEN TR route table | No unexpected routes or blackholes for target prefixes |
| Observability platform | BGP state, tunnels, link traffic, route changes, and app probes report metrics |

## 10. Failure Drills and Proving Failover

**Never rely on one-way ping as sole proof.** Ping can succeed while TLS sessions, RDS connections, RPCs, or event queues break due to MTU, stateful firewalls, or policies.

### Recommended Test Scenarios

| Scenario | Controlled Action | Mandatory Observation |
| --- | --- | --- |
| **F0: Baseline** | Measure baseline before cutting links | BGP UP, primary Next Hop, RTT/loss/throughput, app healthy |
| **F1: Loss of primary Express Connect** | Shut down BGP session or circuit in lab / maintenance window | Primary route withdrawn, VPN active, IDC & cloud switch next hop, RTO measured |
| **F2: One VPN tunnel down** | Disable one IPsec tunnel during VPN backup operation | Remaining tunnel continues; route table and sessions remain stable |
| **F3: Both Express Connect circuits down** | Simulate losing all dedicated links per plan | VPN sustains minimum load; no blackhole |
| **F4: Primary recovery** | Restore BGP/circuit | Traffic fails back to Express Connect as designed; no flapping or routing loop |
| **F5: Route leak test** | In lab, attempt advertising a non-allowlisted prefix | Router/TR rejects it; does not propagate to other VPCs or IDCs |
| **F6: Inter-region disruption** | In lab, isolate the inter-region connection | Tokyo routes withdraw or become unavailable; app executes fallback |
| **F7: Asymmetric firewall test** | Route across heterogeneous links during switchover | No session drops exceeding SLO; logs clarify forward/return paths |

**Measuring convergence time:**

~~~text
t0 = time primary link is faulted
t1 = time BGP/health detector confirms fault
t2 = time best-path route switches to backup on both sides
t3 = time synthetic application probes succeed steadily

Detection time      = t1 - t0
Route switch time   = t2 - t1
E2E recovery time   = t3 - t0
~~~

Do not equate **BGP convergence time** with **application RTO**. Queries can still time out or retry even after new routes enter the FIB. Record packet loss, latency, application RTO, and connection-pool impact.

### Drill Approval Checklist

- Test in lab/staging first; production drills require an approved maintenance window and authorized operators.
- Snapshot **route tables/next hops/propagations/routing policies** before changes.
- Maintain an out-of-band management path so cutting a link never locks you out of devices.
- Define abort and rollback triggers: e.g., outage exceeding RTO or loss of return path.
- Compare packet captures/flow logs on both sides during blackholes/asymmetry; scrub sensitive data from shared logs.

## 11. Monitoring, Alerting, and Cost

| Telemetry Source | Signals to Collect | Action on Anomaly |
| --- | --- | --- |
| **Express Connect/VBR/ECR** | Port/circuit UP-DOWN, BGP neighbors, health checks, per-circuit traffic | Isolate physical fault, peer fault, or route selection issue |
| **VPN** | Tunnel UP/DOWN, Phase 1/2, BGP neighbors, packet loss/throughput | Check if backup can carry load; alert early if backup fails |
| **CEN/TR** | Available/Candidate route entries, source/next hop, propagation, routing policy hits | Diff routes before/after and catch leaks/blackholes |
| **CloudMonitor** | Bandwidth, packets, connections, product alarms | Detect traffic shifting to backup, saturation, or drops |
| **Network Intelligence Service (NIS)** | Path analysis and connection diagnostics where supported | Pinpoint the hop/route/firewall breaking connectivity |
| **CPE/IdP/Firewall logs** | BGP notifications, rejected ASNs/prefixes, session drops, NAT state | Identify root cause and correlate both directions |
| **Application synthetic probes** | Availability, RTO, RTT, TLS/DB/RPC errors | Prove service recovery, not just link UP |
| **Billing** | Express Connect hours, TR attachments, VPN, inter-region CDT, data processing | Control total HA cost and failover traffic spikes |

Traffic rerouted onto VPN may experience **lower throughput, higher latency, and Internet charges**. Inter-region CEN connectivity incurs **connection fees, data processing fees, and inter-region traffic/bandwidth charges** per config. Redundancy planning must budget for **backup capacity and extended failover operation costs**, not just steady-state days.

For continuous operations, configure alerts for both **primary down** and **backup down while primary is healthy**; the latter goes unnoticed until failover day. Track route-change/flap frequency and alert on unexpected routes or abnormal prefix counts in route tables.

## 12. Common Faults and Remediation

| Symptom | Possible Cause | Verification / Fix |
| --- | --- | --- |
| VPN tunnel UP yet ECS ping fails | TR hasn't learned route, VPC lacks return route, SG/ACL blocks | Inspect route tables IDC → VPN → TR → VPC and reverse |
| Express Connect cut yet traffic doesn't shift to VPN | IDC lacks backup route, TR hasn't learned VPN route, wrong preference | Check BGP, next hops, and bidirectional equal-prefix routes |
| Only one subnet fails | More-specific prefix on another route, different VPC custom table/policy | Check longest prefix match, not just aggregate routes |
| Intermittent drops after primary recovers | Route re-advertised to origin, AS_PATH not preserved, flapping | Block VBR/VPN-to-VBR/VPN re-advertisement, review prefix filters and ASNs |
| Enabling propagation changes production path | CIDR overlap or static route conflict; route selection shifted | Diff route tables, inspect active/candidate routes, roll back per plan |
| VBR does not learn another VBR's routes | CEN's default Egress Reject policy | Override only if transit is truly needed; add allowlists and loop tests |
| ECMP drops RDS or TLS sessions | Return path hits different firewall state, mismatched MTU/MSS | Check flow pinning, session sync, symmetry, MSS/MTU |
| BGP Established yet application still fails | Route missing from FIB, ACL/firewall, DNS, return path, app fault | Run path analysis + probes from both IDC and ECS |
| Tokyo hairpins via Singapore despite direct link | Route preference/MED/default path misconfigured | Inspect ECR/TR route attributes, policy, and measure latency |
| Sudden bill spike after failover | Traffic shifted onto VPN/inter-region CEN or logs | Inspect CloudMonitor + billable items by connection, region, GB |

## 13. Architecture Design Exercise

**Context:** an enterprise has an IDC in Vietnam using prefix **172.20.0.0/16**, two Express Connect circuits from two ISPs into Singapore, and an IPsec-VPN over the Internet as backup. The Singapore production VPC is **10.40.0.0/16**, and the Tokyo recovery VPC is **10.50.0.0/16**. The IDC also connects to a second data center via a private WAN.

**Tasks:**

1. Draw a diagram with at least **two independent physical failure domains**; explain how plugging both circuits into one CPE still leaves a SPOF.
2. Choose **active/standby** or **ECMP** for the two Express Connect circuits; specify where the VPN fits and the minimum bandwidth required during takeover.
3. Build the required route tables on **IDC CPE, VBR/ECR, TR Singapore, VPC Singapore, TR Tokyo, and VPC Tokyo** for both forward and return flows.
4. Propose **inbound/outbound prefix allowlists** so **172.20.0.0/16** is never re-learned from the second VBR or the second IDC WAN.
5. Explain why a **172.20.5.0/24 route via VPN** can override a **172.20.0.0/16 route via Express Connect**, even when Express Connect has higher preference for identical prefixes.
6. State the role of **CEN default Egress Reject policy**, the consequences of overriding it carelessly, and how to detect route flapping when primary recovers.
7. Design test cases for **one Express Connect down**, **both Express Connect circuits down**, **one VPN tunnel down**, **route leak**, and **Tokyo inter-region disruption**. Define RTO measurement criteria and at least two end-to-end application probes.
8. List costs that can increase when traffic shifts onto VPN/inter-region paths and the metrics needed to prove it.

**Completion criteria:** learners can explain *why* a backup path is selected, prove **bidirectional routes**, prevent **routes bouncing back to origin**, size backup limits, observe route states, and prepare a rollback plan if failover fails.

### Reference Verification Answers

- IDC prefix **172.20.0.0/16** is advertised to the cloud on authorized links; when the IDC receives its own prefix back from the cloud, **reject** it to avoid reverse-route feedback.
- VPC prefixes **10.40.0.0/16** and **10.50.0.0/16** are advertised to the IDC if policy permits; inter-region syncs only this approved CIDR set.
- When primary Express Connect withdraws routes, both **TR and CPE** must pick the active VPN. If only one side switches, applications break due to blackholes or firewall state.
- **Longest prefix match** causes the more specific **172.20.5.0/24** to beat **172.20.0.0/16**, regardless of differing BGP path preferences.
- **Default Reject** for VBR/VPN-to-VBR/VPN stays intact unless intentional inter-DC transit is engineered; if overridden, add strict allowlists, monitoring, and loop tests.

## 14. Official References for Configuration Lookups and Updates

- [Cloud Enterprise Network — How transit routers work](https://www.alibabacloud.com/help/en/cen/product-overview/how-transit-routers-work) — route tables, association, learning, propagation, and default Egress Reject policy.
- [CEN — Route propagation](https://www.alibabacloud.com/help/en/cen/user-guide/route-learning) — which routes are learned from VPC/VBR/VPN/inter-region and propagation effects.
- [CEN — Routing policies](https://www.alibabacloud.com/help/en/cen/user-guide/routing-policy-overview/) and [Use routing policies](https://www.alibabacloud.com/help/en/cen/user-guide/work-with-routing-policies) — Ingress/Egress, permit/reject, priority, AS_PATH, and communities.
- [VPN Gateway — Express Connect and IPsec-VPN as primary and backup links](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/use-cases/express-connect-as-primary-and-ipsec-vpn-as-backup) — hybrid architecture, bidirectional precedence, failover/failback drills.
- [VPN Gateway — Configure routes for an IPsec-VPN connection (Transit Router)](https://www.alibabacloud.com/help/en/vpn/sub-product-ipsec-vpn/user-guide/configure-a-route-for-an-ipsec-vpn-connection) — dynamic BGP/static routes, dual tunnels, and ECMP requirements.
- [CEN — Create VPN connection](https://www.alibabacloud.com/help/en/cen/user-guide/attach-an-ipsec-vpn-connection-to-a-transit-router) — Enterprise Edition TR–attached VPN and dual-tunnel mode.
- [Express Connect — Configure health checks](https://www.alibabacloud.com/help/en/cen/user-guide/configure-health-checks-1) and [Configure a failover group](https://www.alibabacloud.com/help/en/express-connect/user-guide/configure-a-failover-group) — VBR probes, Switch Route, BFD, and fast failover.
- [Express Connect — Route map for ECR](https://www.alibabacloud.com/help/en/express-connect/user-guide/ecr-route-map) — route filtering and AS_PATH prepend.
- [Express Connect — Scenarios in which you need to avoid attaching VBRs to CEN](https://www.alibabacloud.com/help/en/express-connect/scenarios-in-which-you-need-to-avoid-attaching-vbrs-to-cen) — BGP loop/route flapping warnings when devices do not preserve AS_PATH.
- [Express Connect — FAQ](https://www.alibabacloud.com/help/en/express-connect/support/faq-about-connections-over-express-connect-circuits) — dual-circuit redundancy and ECMP.
- [Express Connect — Configure multi-path routing with MED](https://www.alibabacloud.com/help/en/express-connect/use-cases/multi-path-routing-between-ecr-and-tr-by-setting-med) — path steering between ECR and multiple TRs/regions.
