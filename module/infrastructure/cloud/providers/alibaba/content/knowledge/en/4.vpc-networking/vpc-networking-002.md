# CIDR Planning and Avoiding Address Overlap in Alibaba Cloud VPC

## Learning Objectives

After completing this lesson, learners can:

1. Explain IPv4 addresses, CIDR, network prefixes, and how to calculate the size of a subnet.
2. Select address ranges for VPCs and vSwitches on Alibaba Cloud based on resource needs, Region, Availability Zones, and scalability.
3. Verify **containment** and **non-overlap** of CIDRs across vSwitches, VPCs, data centers, container networks, and systems connected via VPN, Express Connect, or CEN.
4. Use IP allocation tables and **IP Address Manager (IPAM)** to record, allocate, reserve, and detect conflicts.
5. Design an allocation plan with reserve headroom for ECS, RDS, ACK, VPC-connected serverless services, and network components.
6. Analyze the consequences of choosing wrong CIDRs, propose remediation approaches, and verify connectivity routes after changes.

## 1. Why Is CIDR an Upfront Architectural Decision?

In **CLOUD_PROVIDERS_ALIBABA** services, a Spring Boot application or sales API may run on ECS, ACK, or serverless platforms; data is stored in ApsaraDB RDS, images reside in OSS, and tasks are triggered via event services. Components connected through a **Virtual Private Cloud (VPC)** require private IP addresses, routing capabilities, and access control layers.

CIDR planning is an **address space** decision made before creating those components. Without a plan:

- The production VPC and disaster recovery VPC might be assigned the same **10.0.0.0/16** address.
- The corporate internal network already uses **192.168.1.0/24**, while a vSwitch is also given this exact range.
- Two teams both use **172.17.0.0/16**—one for a VPC, the other for Docker bridges.
- A vSwitch is too small, so when ACK adds nodes or pods, there are not enough IPs left.
- After connecting via **Cloud Enterprise Network (CEN)** or VPN, the router cannot tell which network to forward traffic to because destinations collide.

Consequences can include inability to reach RDS, traffic taking wrong paths, hard-to-diagnose DNS/routing errors, or having to recreate subnets and migrate workloads. Because a vSwitch's CIDR **cannot be modified after creation**, a good allocation table prevents costly migrations.

**Core principle:** Every network that needs to route traffic to and from one another must have an IP range that does not overlap with the relevant target networks. Planning must extend beyond a single VPC: include other VPCs, on-premises, third-party networks, and container pod/service ranges.

## 2. Background Knowledge: IPv4, Subnet Masks, and CIDR

### 2.1. IPv4 Consists of 32 Bits

An IPv4 address such as **10.64.18.25** has 32 bits, usually represented as four decimal numbers from 0 to 255. **CIDR** (*Classless Inter-Domain Routing*) is written in the form:

~~~text
10.64.18.0/24
^^^^^^^^^^ ^^^
Address    Prefix length: 24 network bits
~~~

In **/24**, the first 24 bits identify the network and the remaining 8 bits are the part that can vary within the range. Thus the range contains:

\[
2^{32-24} = 2^8 = 256\ \text{IPv4 addresses}
\]

Examples:

| CIDR | Subnet mask | First address | Last address | Total addresses |
| --- | --- | --- | --- | ---: |
| **10.64.0.0/16** | 255.255.0.0 | 10.64.0.0 | 10.64.255.255 | 65,536 |
| **10.64.16.0/20** | 255.255.240.0 | 10.64.16.0 | 10.64.31.255 | 4,096 |
| **10.64.18.0/24** | 255.255.255.0 | 10.64.18.0 | 10.64.18.255 | 256 |
| **10.64.18.0/25** | 255.255.255.128 | 10.64.18.0 | 10.64.18.127 | 128 |
| **10.64.18.128/25** | 255.255.255.128 | 10.64.18.128 | 10.64.18.255 | 128 |
| **10.64.18.64/26** | 255.255.255.192 | 10.64.18.64 | 10.64.18.127 | 64 |
| **10.64.18.128/27** | 255.255.255.224 | 10.64.18.128 | 10.64.18.159 | 32 |
| **10.64.18.160/28** | 255.255.255.240 | 10.64.18.160 | 10.64.18.175 | 16 |
| **10.64.18.176/29** | 255.255.255.248 | 10.64.18.176 | 10.64.18.183 | 8 |

**Do not confuse:** `/16` has a **larger** address space than `/24`; the larger the number after the slash, the smaller the range. A `/20` block contains \(2^{24-20}=16\) `/24` subnets if divided evenly.

### 2.2. Network Boundary Alignment

Not every sequence of numbers followed by `/24` or `/26` is a properly aligned network address.

Examples:

- **10.64.18.0/24** is a valid CIDR.
- **10.64.18.64/26** is a valid CIDR covering `.64–.127`.
- **10.64.18.128/26** is a valid CIDR covering `.128–.191`.
- **10.64.18.70/26** is a **host address inside** `10.64.18.64/26`; it is not the starting address of a `/26` subnet.

A `/26` block steps by multiples of 64 in the last octet: **0, 64, 128, 192**. A `/25` block starts at **0 or 128**. For `/23`, the third octet increases in multiples of **2**.

In validation tools, you must **normalize CIDRs** to the network address before comparing. Use an IP library rather than plain text string comparison.

### 2.3. Total Addresses vs. Assignable Addresses on Alibaba Cloud

In an Alibaba Cloud **IPv4 vSwitch**, the system reserves **the first address and the last three addresses**. These addresses cannot be assigned to ECS instances or standard cloud resources. For example, in vSwitch **192.168.1.0/24**:

~~~text
192.168.1.0/24: 256 addresses

System reserved:
  192.168.1.0
  192.168.1.253
  192.168.1.254
  192.168.1.255

Remaining assignable range:
  192.168.1.1 to 192.168.1.252
=> 252 addresses before service-specific restrictions or consumption.
~~~

For an IPv4 vSwitch with a valid prefix on Alibaba Cloud:

\[
\text{Assignable IPv4s in a vSwitch} = 2^{32-p} - 4
\]

| vSwitch Prefix | Total IPv4 | System Reserved | Remaining by Formula |
| --- | ---: | ---: | ---: |
| **/23** | 512 | 4 | 508 |
| **/24** | 256 | 4 | 252 |
| **/25** | 128 | 4 | 124 |
| **/26** | 64 | 4 | 60 |
| **/27** | 32 | 4 | 28 |
| **/28** | 16 | 4 | 12 |
| **/29** | 8 | 4 | 4 |

This is the **theoretical address limit after reservation**, not a guarantee of the maximum number of ECS instances, ENIs, or pods: actual capacity also depends on instance type limits, quotas, ENI allocation mechanisms, product rules, and resources already consuming IPs. Do not mechanically apply this IPv4 formula to IPv6.

## 3. Private Address Ranges and Alibaba Cloud Limits

### 3.1. RFC 1918

Three private IPv4 ranges are commonly used for VPC planning:

| RFC 1918 Range | Theoretical Address Count | VPC Example |
| --- | ---: | --- |
| **10.0.0.0/8** | 16,777,216 | 10.64.0.0/16 |
| **172.16.0.0/12** | 1,048,576 | 172.20.0.0/16 |
| **192.168.0.0/16** | 65,536 | 192.168.100.0/24 |

Private addresses are **not directly routable on the public Internet**, but can connect internally over VPN/Express Connect or private interconnects when appropriate routes are configured. Just because two VPCs do not currently see each other does not mean it is safe to assign them the same CIDR: if they need to connect in the future, conflicts will arise.

**Alibaba Cloud-specific notes:**

- VPC documentation recommends using RFC 1918 ranges, often choosing **/16** for a VPC to leave room for expansion. Some product documents describe supported prefixes ranging from **/8 to /28** depending on the range and creation method; check exact limits rather than treating the `/16` recommendation as a strict requirement.
- Alibaba Cloud **disallows** using **100.64.0.0/10**, **224.0.0.0/4**, **127.0.0.0/8**, **169.254.0.0/16** (and their sub-ranges) as VPC IPv4 CIDRs.
- Avoid overlapping with office networks, on-premises, other clouds, partner VPNs, the default Docker network **172.17.0.0/16**, Kubernetes pod/service ranges, and networks to be connected later.
- Only use public addresses as private space if the product supports it and the organization has a genuine requirement/proper authorization; in hands-on exercises, use RFC 1918.

### 3.2. VPCs and vSwitches Have Different Limits

| Component | Definition Level | Key CIDR Rules |
| --- | --- | --- |
| **VPC** | Belongs to one **Region** | Has a primary IPv4 CIDR; plan for multiple vSwitches and growth; avoid colliding with connected VPCs/networks |
| **vSwitch** | Belongs to one **Availability Zone** in a VPC | CIDR lies **inside** the VPC's primary or secondary CIDR; **must not overlap** with other vSwitches in the same VPC |
| **Route table** | Defines paths for destination prefixes | Routing cannot automatically disambiguate two destination networks with identical addresses by looking at hostnames or project names |
| **VPC Secondary IPv4 CIDR** | Additional range for a VPC | Must **not overlap with primary or existing secondary CIDRs**; create vSwitches from the additional range as supported |
| **IPAM pool** | Managed allocation space | Allocates CIDRs from pools by rule, helping prevent duplicate assignments within the managed scope |

Alibaba Cloud network planning documentation states that the mask of an IPv4 vSwitch is typically between **/16 and /29**. A vSwitch CIDR **must not be identical** to the VPC CIDR; it must be a **proper subset**. For example:

~~~text
VPC: 10.64.0.0/16

Valid:
  vSwitch A: 10.64.0.0/24
  vSwitch B: 10.64.1.0/24
  vSwitch C: 10.64.2.0/23

Invalid:
  vSwitch X: 10.65.0.0/24     # Outside VPC
  vSwitch Y: 10.64.0.128/25   # Overlaps with vSwitch A
  vSwitch Z: 10.64.0.0/16     # Identical to entire VPC CIDR
~~~

**Modifiability:** After creating a vSwitch, its IPv4/IPv6 CIDR cannot be edited in place. A VPC's primary IPv4 CIDR also **cannot be modified via the console**; current documentation describes the **ModifyVpcAttribute** API with conditions to expand/shrink the primary CIDR within supported limits. Do not rely on that operation as a primary error-recovery plan. Secondary CIDRs can expand a VPC's address space, but do not eliminate routing conflicts with external networks.

## 4. Understanding "CIDR Overlap" Accurately

Two CIDRs **overlap** when the intersection of their two address sets is **non-empty**. It does not require the two ranges to be identical.

| Range A | Range B | Overlap? | Why? |
| --- | --- | --- | --- |
| **10.64.0.0/16** | **10.65.0.0/16** | No | Different second octet; two independent /16 networks |
| **10.64.0.0/16** | **10.64.128.0/17** | **Yes** | Every IP in the /17 lies inside the /16 |
| **10.64.1.0/24** | **10.64.1.128/25** | **Yes** | The /25 range is half of the /24 |
| **10.64.1.0/25** | **10.64.1.128/25** | No | Two adjacent halves of a /24, sharing no IPs |
| **10.64.0.0/23** | **10.64.2.0/23** | No | First block is .0–.1, second is .2–.3 in the third octet |
| **172.16.0.0/12** | **172.17.0.0/16** | **Yes** | 172.17/16 lies inside 172.16–172.31/12 |
| **192.168.10.0/24** | **192.168.11.0/24** | No | Two adjacent and disjoint /24s |

### 4.1. Visualizing Address Space Partitioning

~~~text
VPC A: 10.64.0.0/16
├── 10.64.0.0/24       vSwitch web AZ A
├── 10.64.1.0/24       vSwitch web AZ B
├── 10.64.16.0/24      vSwitch app AZ A
├── 10.64.17.0/24      vSwitch app AZ B
├── 10.64.32.0/26      vSwitch data AZ A
├── 10.64.32.64/26     vSwitch data AZ B
├── 10.64.48.0/23      vSwitch pod AZ A
└── 10.64.50.0/23      vSwitch pod AZ B

VPC B: 10.65.0.0/16     # Does not overlap VPC A
VPC C: 10.64.128.0/17   # Overlaps VPC A, as it is a subset of A
~~~

VPC C has a "different-looking" CIDR string yet still **conflicts** with VPC A. Therefore, simply comparing CIDR strings—for example **10.64.0.0/16 != 10.64.128.0/17**—is **not enough** to conclude safety.

### 4.2. Checking Using Numeric Intervals or an IP Library

Algorithmically, two CIDRs A and B intersect when:

\[
A_{\mathrm{start}} \le B_{\mathrm{end}}
\quad\text{and}\quad
B_{\mathrm{start}} \le A_{\mathrm{end}}
\]

CIDRs must be converted into normalized start/end addresses before comparison. Standard IP libraries provide overlap-checking functions so you do not need to compute bits manually in production systems.

Python example **for illustration and self-study execution only**, using the standard **ipaddress** library:

~~~python
from ipaddress import ip_network

networks = {
    "onprem": ip_network("10.0.0.0/12"),
    "shop-prod": ip_network("10.64.0.0/16"),
    "shop-dev": ip_network("10.65.0.0/16"),
    "future-dr": ip_network("10.64.128.0/17"),
}

names = list(networks)
for index, name_a in enumerate(names):
    for name_b in names[index + 1:]:
        if networks[name_a].overlaps(networks[name_b]):
            print("OVERLAP:", name_a, name_b)

vpc = ip_network("10.64.0.0/16")
vswitch = ip_network("10.64.16.0/24")
print("vSwitch belongs to VPC:", vswitch.subnet_of(vpc))
print("Two blocks conflict:", vpc.overlaps(ip_network("10.64.128.0/17")))
~~~

Expected output: **shop-prod** and **future-dr** are reported as overlapping; the vSwitch is a valid subnet of the VPC. **ip_network** with its default strict mode also catches inputs that are not aligned to a network address rather than silently accepting a host/prefix.

## 5. System-Wide CIDR Planning Process

When deploying Alibaba Cloud services, plan **from broad scope to narrow scope**.

### Step 1 – Inventory All Potentially Connected Networks

List:

- VPCs across all accounts and Regions that need connectivity.
- Office networks, data centers, branches, and developer networks connected via VPN.
- Ranges in other clouds and partner networks via VPN, Express Connect, or CEN.
- Pod and Service CIDRs in ACK, Docker bridges, or overlay networks.
- CIDRs already reserved for backups, disaster recovery, Region expansion, or future projects.

Build an inventory table with owner, account, Region, CIDR range, purpose, status, allocation date, and expected connections. Do not check only active networks: **reserved** ranges must also be protected against overlapping allocations.

### Step 2 – Partition Address Pools by Administrative Domain

Suppose an organization decides to use **10.0.0.0/8** as its overall private space. This is an **illustrative plan** and must be checked against the organization's actual networks before deployment:

| CIDR Block | Intended Purpose | Status |
| --- | --- | --- |
| **10.0.0.0/12** | Existing on-premises network | In use / not assigned to VPCs |
| **10.16.0.0/12** | Reserved for branch expansion | Reserved |
| **10.32.0.0/12** | Reserved for third-party systems | Reserved |
| **10.64.0.0/12** | Pool for multiple Alibaba Cloud projects | Managed allocation |
| **10.80.0.0/12** | Future pool for other clouds or recovery | Reserved |

Within the **10.64.0.0/12** pool, VPCs can be divided into **/16** blocks for readability and interconnect readiness:

| VPC | Region/Role | CIDR | Notes |
| --- | --- | --- | --- |
| **vpc-shop-prod-sg** | Singapore, shop production | **10.64.0.0/16** | Stability priority |
| **vpc-shop-dev-sg** | Singapore, shop development | **10.65.0.0/16** | Isolated from prod |
| **vpc-analytics-prod-sg** | Singapore, analytics production | **10.66.0.0/16** | Separate project |
| **vpc-shop-dr-hk** | Hong Kong, disaster recovery | **10.67.0.0/16** | Planned CEN connection |
| **10.68.0.0/14 range** | Reserve for additional VPCs | **10.68.0.0–10.71.255.255** | Unallocated |

These CIDRs do not overlap with each other or with **10.0.0.0/12**. Regions are illustrated by geographic names; when creating actual resources, verify the Region ID, products, features, and available zones.

### Step 3 – Divide the VPC into vSwitches by AZ and Purpose

A VPC belongs to **one Region**; vSwitches belong to AZs within that Region. Use multiple vSwitches in different AZs to design fault-tolerant applications as supported by the products, while assigning a **distinct CIDR** to each vSwitch.

Example inside **vpc-shop-prod-sg = 10.64.0.0/16**:

| vSwitch | Logical AZ | CIDR | Total / Assignable IPs by -4 Rule | Role |
| --- | --- | --- | --- | --- |
| **vsw-shop-web-a** | AZ A | **10.64.0.0/24** | 256 / 252 | ALB and related front-end components per service requirements |
| **vsw-shop-web-b** | AZ B | **10.64.1.0/24** | 256 / 252 | Scalability / failover dispatch |
| **vsw-shop-app-a** | AZ A | **10.64.16.0/24** | 256 / 252 | Application ECS instances, workers |
| **vsw-shop-app-b** | AZ B | **10.64.17.0/24** | 256 / 252 | Application ECS instances, workers |
| **vsw-shop-db-a** | AZ A | **10.64.32.0/26** | 64 / 60 | DB and data infrastructure matching configuration |
| **vsw-shop-db-b** | AZ B | **10.64.32.64/26** | 64 / 60 | DB address group in the other AZ |
| **vsw-shop-pod-a** | AZ A | **10.64.48.0/23** | 512 / 508 | Pod IP pool if ACK uses Terway and dedicated vSwitches |
| **vsw-shop-pod-b** | AZ B | **10.64.50.0/23** | 512 / 508 | Pod IP pool in AZ B |
| **Unallocated** | Reserve | **10.64.64.0/18** | 16,384 total IPs | Reserved for future growth / DR capabilities |

The names **AZ A/B are logical labels**, not default actual zone IDs on Alibaba Cloud. The vSwitch list is an exercise to learn allocation; each service (RDS, ALB, ACK) has its own vSwitch/AZ selection requirements to verify during deployment. None of the allocated ranges overlap with any other range.

### Step 4 – Estimate Addresses with Growth Headroom

Do not count only today's ECS instances. IPs may be needed for:

- ECS instances and **Elastic Network Interfaces (ENIs)**, including secondary private IPs.
- RDS or services with private endpoints/networking.
- ACK nodes, pods, ENIs, and IPs during rolling upgrades; calculation differs between **Terway** and **Flannel**.
- Network components, endpoints, operations hosts, staging, and temporary resources spawned during scale-out.

Suppose one AZ requires **180 addresses** at peak load and the organization applies a **40%** buffer:

\[
180 \times 1.4 = 252\ \text{addresses}
\]

A **/24** vSwitch has 252 addresses left under the -4 reservation rule, meaning it is **right at the threshold** with zero margin for estimation errors, already-consumed IPs, ENI needs, or design changes. Choosing **/23** with **508 calculated assignable addresses** provides a safer margin, if project forecasts and scale permit.

For containers, estimate based on **peak pod count** and the CNI's IP allocation behavior, not just node count. Set aside separate buffers for rolling updates, autoscaling, and version transitions. Choosing an undersized vSwitch creates a bottleneck even when CPU remains idle.

### Step 5 – Reserve Ranges for the Future

Reserves must be recorded in the **inventory/IPAM** with an owner and purpose. Simply leaving a blank area on a diagram without locking the allocation process is not enough, because another team may use it.

Examples:

- Reserve several subsequent `/24`s for apps and background jobs.
- Reserve large properly aligned blocks for pod vSwitches across two AZs.
- Set aside unused `/16`s for DR Regions and new VPCs.
- Set aside dedicated ranges for partner networks planned for connectivity.

Check Alibaba Cloud policies and quotas before creating too many vSwitches: a very large CIDR is not necessarily effective if it makes later subdivision awkward.

## 6. CIDRs When Connecting a VPC to Other Networks

### 6.1. Interconnect Paths to Plan Ahead

| Connection Type | Purpose | CIDR Issues to Verify |
| --- | --- | --- |
| **VPC peering** | Private connectivity between two supported VPCs | Both sides routing to private addresses must have distinct, non-overlapping destination networks |
| **Cloud Enterprise Network (CEN)** | Organizes connectivity across multiple VPCs, Regions, accounts, or private networks | Duplicate CIDRs/vSwitch routes can cause advertisement or routing conflicts |
| **VPN Gateway** | Connects office/on-premises networks over VPN | Remote and local networks must avoid overlap, alongside proper routes and tunnel policies |
| **Express Connect** | Private connectivity to data centers | Must check cloud CIDRs, data center CIDRs, and routing policies |
| **ACK Flannel/Terway** | Connects nodes, pods, and Services | Pod/Service/vSwitch CIDRs must suit the plugin and not overlap routed networks |
| **Multi-cloud environments** | Connects applications to other clouds | RFC 1918 ranges in other clouds cannot be assumed safe by default |

Choosing valid CIDRs **does not create connectivity on its own**. You still need to configure peering/CEN/VPN/Express Connect, route tables, policies, security groups, and firewalls. However, if CIDRs overlap, simply adding routes generally cannot make two identically addressed networks communicate directly and deterministically.

### 6.2. Why Does CEN Struggle When Addresses Overlap?

Suppose:

~~~text
VPC shop:       10.64.0.0/16
  vSwitch A:    10.64.1.0/24

VPC analytics:  10.65.0.0/16
  vSwitch B:    10.64.1.0/24   # Invalid in this example: outside analytics CIDR
~~~

The example above has **two errors**: vSwitch B falls outside its own VPC CIDR and overlaps with vSwitch A. That is a design error detectable **before creating any resources**.

Now consider another case that is valid within each individual VPC, yet conflicts upon interconnection:

~~~text
VPC shop:        10.64.0.0/16
  vSwitch A:     10.64.1.0/24

VPC analytics:   10.64.0.0/16
  vSwitch B:     10.64.1.0/24

Each vSwitch lies within its own VPC CIDR.
However, routes to 10.64.1.0/24 cannot distinguish the two destinations.
~~~

Alibaba Cloud CEN documentation describes how vSwitches in two VPCs advertising the **same subnet** prevent the transit router from deciding which target VPC to route to; connectivity between the conflicting vSwitches can fail. In some **partial** overlap scenarios, **non-overlapping** subnets may still communicate, but designs should prioritize **unique VPC CIDRs** from the start for ease of operation and expansion.

### 6.3. Default Routes Cannot Fix Duplicate Addresses

A route to **10.64.1.0/24** only says the destination belongs to that network; it does not say "this is the shop network" or "this is the analytics network." Two hosts in two VPCs sharing IP **10.64.1.10** cannot be distinguished solely by destination IP when traversing the same routing domain.

**NAT** can be considered as an address-translation workaround for legacy systems that cannot renumber CIDRs immediately. However, NAT adds mappings, connection state, cost, and complexity; bidirectional paths, DNS, logs, and applications containing static IPs must be checked. NAT is a tactical workaround, not a substitute for a non-overlapping CIDR plan.

### 6.4. Container Systems Are an Easy-to-Miss Source of Overlap

In ACK, distinguish between:

- **VPC CIDR:** Underlying network space for vSwitches.
- **Node vSwitch:** IPs of ECS nodes and related components.
- **Pod CIDR/Pod vSwitch:** Depends on the CNI. With **Flannel**, pods use a virtual container CIDR routed via Flannel's mechanism; with **Terway**, pod IPs come from pod vSwitches and ENIs per product architecture.
- **Service CIDR:** Allocates Kubernetes internal ClusterIP addresses; not a vSwitch subnet.

Example designed to be **non-overlapping**:

| Component | CIDR | Notes |
| --- | --- | --- |
| ACK VPC | **10.64.0.0/16** | VPC network |
| Node vSwitch AZ A | **10.64.16.0/24** | Node range |
| Node vSwitch AZ B | **10.64.17.0/24** | Node range |
| Terway Pod vSwitch AZ A | **10.64.48.0/23** | Range inside VPC |
| Terway Pod vSwitch AZ B | **10.64.50.0/23** | Range inside VPC |
| Service CIDR | **172.21.0.0/20** | Does not overlap VPC/pod vSwitch |
| Flannel pod CIDR (alternative to Terway) | **172.20.0.0/16** | Only used if choosing Flannel; does not overlap VPC and service |

**Do not configure both CNI models simultaneously just because the table lists both Terway and Flannel.** When choosing a CNI, follow the plan for that model and check the requirements of the ACK version. Pod/service CIDRs across multiple clusters and on-premises networks must be cross-checked depending on connectivity scenarios. Service CIDRs and Flannel container CIDRs typically **cannot be changed after cluster creation**, so they must be selected before deployment.

**Real-world scenario:** Docker uses its default bridge **172.17.0.0/16** on ECS, while a target vSwitch that needs to be reached has CIDR **172.17.0.0/24**. Linux may pick the local route via `docker0` instead of sending packets into the VPC, causing the application to lose connectivity. The root fix is designing Docker/container ranges so they do not overlap with any network that needs to be reached.

## 7. IP Address Manager (IPAM) and Large-Scale CIDR Governance

According to Alibaba Cloud documentation, **IP Address Manager** supports designing pools, allocating CIDRs to VPCs, reserving ranges, monitoring utilization, and detecting overlaps. In multi-account/multi-Region systems, IPAM reduces the risk of teams independently picking conflicting ranges.

~~~mermaid
flowchart TB
    ROOT["IPAM"]
    ROOT --> SCOPE["Private scope: IPv4"]
    SCOPE --> POOL["Top-level pool: 10.64.0.0/12"]
    POOL --> SG["Singapore Pool"]
    POOL --> DR["DR/Hong Kong Pool"]
    SG --> P1["Allocate VPC shop-prod: 10.64.0.0/16"]
    SG --> P2["Allocate VPC shop-dev: 10.65.0.0/16"]
    DR --> P3["Allocate VPC shop-dr: 10.67.0.0/16"]
    ROOT -. "Resource discovery" .-> AUDIT["Detect overlap & track utilization"]
~~~

### 7.1. Scope, Pool, Allocation, and Reservation

| IPAM Component | Function | Example |
| --- | --- | --- |
| **IPAM instance** | Place to organize IP management and operating Regions | One IPAM managed by the platform team |
| **Private scope** | Private IPv4 address space | All corporate private networks expected to connect |
| **IPAM pool/sub-pool** | Hierarchy of ranges used for allocation | 10.64.0.0/12 → pools by Region/project |
| **Allocation** | Records ranges allocated to VPCs or other purposes | 10.64.0.0/16 for shop-prod |
| **Custom allocation/reservation** | Reserves ranges in advance, including on-premises or other clouds | 10.0.0.0/12 is the on-premises network |
| **Resource discovery** | Identifies VPCs/vSwitches within authorized scope | Finds unmanaged or overlapping ranges |

IPAM can split **multiple private scopes** and allow identical CIDRs to exist across separate scopes when independent isolation is needed. However, **separating scopes in IPAM does not make two identically addressed networks routable to each other**. When environments are expected to connect, a single policy for the shared address space is required.

### 7.2. Practical Usage

1. Inventory CIDRs used across VPCs, data centers, other clouds, and containers.
2. Create an IPAM instance and select the appropriate operating Regions.
3. Build private scopes/pools by Region, business unit, or environment.
4. Record CIDRs outside Alibaba Cloud as custom allocations/reservations to prevent duplicate assignment.
5. Allocate VPC CIDRs **from IPAM pools** following approved prefixes and rules.
6. Enable/configure resource discovery to find unmanaged VPCs/vSwitches and track utilization.
7. Use RAM permissions/control policies and change-request workflows to restrict creating VPCs with arbitrary CIDRs when standardization is needed.

For learning purposes, a tightly managed inventory table can also illustrate these principles; however, as account and Region counts grow, IPAM automates allocations and reduces manual errors. Check IPAM availability, quotas, and usage conditions in the target Region.

### 7.3. Sample Address Inventory Table

~~~yaml
# Illustrative inventory manifest, NOT an official IPAM API configuration
address-plan:
  owner: team-platform
  primary-space: 10.0.0.0/8
  reservations:
    - cidr: 10.0.0.0/12
      purpose: onprem
      status: in-use
    - cidr: 10.16.0.0/12
      purpose: future-branch-offices
      status: reserved
  cloud-pool: 10.64.0.0/12
  allocations:
    - name: vpc-shop-prod-sg
      region: ap-southeast-1
      cidr: 10.64.0.0/16
      owner: team-commerce
      environment: prod
    - name: vpc-shop-dev-sg
      region: ap-southeast-1
      cidr: 10.65.0.0/16
      owner: team-commerce
      environment: dev
    - name: vpc-shop-dr-hk
      region: cn-hongkong
      cidr: 10.67.0.0/16
      owner: team-platform
      environment: dr
~~~

For real-world use, also record **managing account ID, approval source, allocation region, status, allocation date, vSwitch list, associated connections, and point of contact**. Avoid placing credentials or secrets in the inventory.

## 8. Detecting Overlaps and Capacity Shortfalls Before Deployment

### 8.1. Technical Checklist

Before creating a VPC or vSwitch:

1. **Valid:** The CIDR is an IPv4 network aligned on its prefix boundary and within product-permitted ranges.
2. **No VPC overlap:** The planned CIDR does not intersect other VPCs needing connectivity or reserved ranges.
3. **No on-premises/multi-cloud overlap:** Compare against VPN, Express Connect, CEN, and planned peers.
4. **Containment:** Each vSwitch lies completely inside its VPC's primary/secondary CIDR, without matching the entire VPC CIDR.
5. **No vSwitch overlap:** Within the same VPC, every vSwitch has a distinct range.
6. **Sufficient addresses:** Account for IPs needed at peak load plus growth, system-reserved addresses, and upgrade IPs.
7. **No container overlap:** Check Flannel pod, Terway pod vSwitch, Kubernetes Service, and Docker bridge ranges.
8. **Owner and reservation recorded:** Record all allocated/reserved ranges in IPAM or a managed catalog.
9. **Reserve plan:** Set aside blocks for new AZs, new clusters, scale-out, or DR.
10. **Verifiable:** After creation, inspect VPC/vSwitch details, route tables, IPAM resource discovery, and required connections.

### 8.2. Automated Checks Using an Address Library

When IPAM is unavailable or when validating IaC files before deployment, a small script can detect conflicts. This is **illustrative Python code**, not an Alibaba Cloud command:

~~~python
from ipaddress import ip_network

vpcs = {
    "shop-prod": "10.64.0.0/16",
    "shop-dev": "10.65.0.0/16",
    "analytics-prod": "10.66.0.0/16",
    "dr": "10.67.0.0/16",
}

vswitches = {
    "web-a": "10.64.0.0/24",
    "web-b": "10.64.1.0/24",
    "app-a": "10.64.16.0/24",
    "app-b": "10.64.17.0/24",
    "data-a": "10.64.32.0/26",
    "data-b": "10.64.32.64/26",
}

def find_overlaps(cidr_map):
    items = [(name, ip_network(cidr)) for name, cidr in cidr_map.items()]
    return [
        (name_a, name_b)
        for i, (name_a, a) in enumerate(items)
        for name_b, b in items[i + 1:]
        if a.overlaps(b)
    ]

vpc_net = ip_network(vpcs["shop-prod"])
for name, cidr in vswitches.items():
    subnet = ip_network(cidr)
    assert subnet.subnet_of(vpc_net) and subnet != vpc_net, name

assert not find_overlaps(vpcs), "VPC CIDR conflict"
assert not find_overlaps(vswitches), "vSwitch CIDR conflict"

print("CIDR plan: valid for the checked IPv4 overlap rules")
~~~

The script only checks **declared** ranges; if on-premises networks, pod/service ranges, or VPCs in other accounts are omitted, it cannot detect conflicts against the missing items. It also does not check quotas, per-product limits, system reservations, actual routes, or RAM permissions. To use it as a deployment gate, expand the input data and integrate it into official address management workflows.

### 8.3. Measuring IP Utilization

A vSwitch with 256 total addresses does not mean 256 usable IPs are available. When monitoring, calculate:

\[
\text{Utilization} =
\frac{\text{Allocated IPs}}{\text{Assignable IPs per service}} \times 100\%
\]

For example, a `/24` vSwitch has **252 address-level usable IPs** after reservation, and **189** are allocated:

\[
\frac{189}{252} \times 100\% = 75\%
\]

Alert thresholds should reflect growth velocity and the lead time required to add a vSwitch, rather than relying solely on a static percentage. Keep in mind that IPs allocated to ENIs/pods can still occupy capacity even when the application has low request volume.

## 9. Handling Discovered CIDR Overlaps

### 9.1. Isolating the Conflict

A connectivity failure can stem from many causes. When overlap is suspected:

1. Collect CIDRs from both sides: VPC primary/secondary, vSwitch, on-premises, container, and service networks.
2. Read the VPC **route table** and CEN/transit router/VPN/Express Connect route information (if any).
3. Check intersecting CIDRs using overlap logic rather than eyeballing strings or resource names.
4. Check actual source/destination IP addresses, expected paths, and security groups/ACLs/firewalls.
5. For ACK, check pod CIDR, service CIDR, CNI, and node internal routes; check for conflicts with `docker0`.
6. Determine which network can be renumbered and assess the impact on data, DNS, applications, and external connections.

### 9.2. Prioritized Remediation Options

| Solution | When to Use | Limitations/Risks |
| --- | --- | --- |
| **Re-allocate a non-overlapping CIDR for a new VPC** | Not yet deployed or no critical data yet | Must update IaC, routes, allowlists, and IP records |
| **Create a new non-overlapping vSwitch and migrate workloads** | Conflict in a vSwitch that already holds resources | May require changing ENIs/IPs, app configs, cutover plan, and downtime |
| **Add a secondary CIDR and create new vSwitches** | VPC lacks addresses or needs an alternate non-overlapping range | Does not change old CIDRs; still requires migrating workloads and checking routes |
| **Adjust on-premises/container networks** | Target range can be changed at the partner or Docker/ACK layer | Requires cross-team coordination; may affect active endpoints |
| **NAT address translation** | Both legacy sides cannot renumber CIDRs in the short term | Increases complexity; requires bidirectional mapping and log/DNS checks |
| **Keep unconnected routing domains separate** | Both environments are genuinely independent permanently | Does not meet future interconnection needs; still requires logging an IPAM exception |

**Do not delete an active vSwitch and immediately recreate it.** Create a migration plan, back up data, provision new resources, shift traffic in a controlled manner, verify IPs/DNS/routes, and prepare a rollback. Adding a secondary CIDR solves **capacity shortages**, but does not automatically resolve collisions in existing networks.

### 9.3. Sample Migration Plan

Suppose the prod VPC uses **10.64.0.0/16**, and the DR VPC also uses **10.64.0.0/16** and needs to connect via CEN:

1. Pick a new non-overlapping CIDR, such as **10.67.0.0/16**, and reserve it in IPAM.
2. Create a new VPC/vSwitches for DR using the new range; if using a secondary CIDR in an existing VPC, check product capabilities and limits.
3. Prepare workloads, data backups/replication, database configurations, and appropriate DNS endpoints.
4. Establish the CEN connection and required routes to the new range; check security groups, firewalls, and permissions.
5. Test application connectivity, performance, and recovery before switching traffic.
6. Shift traffic according to plan, monitor logs and errors; complete handover and decommission old resources per procedure.
7. Update the inventory/IPAM, network diagrams, and incident response documentation.

Renumbering addresses for a production system is typically a high-impact change; therefore, **preventing overlap before deployment** is a primary goal of this lesson.

## 10. CIDR Planning and System Security

CIDR helps classify networks and define route scopes, but **does not replace network security**.

- Use **security groups**, network ACLs, and access policies to control actual flows between ECS, ACK, RDS, and other services.
- Restrict RAM permissions for creating VPCs, vSwitches, route tables, IPAM pools, and CEN connections.
- For shared VPCs, separate network administration permissions from workload administration permissions.
- Record CIDR/route changes in administrative logs and architecture diagrams.
- Use CloudMonitor or appropriate observability capabilities to track resources and alert on IP exhaustion.
- In multi-AZ designs, distinct CIDRs per AZ are a prerequisite for deployment; you must still configure load balancing, replication, backups, and failover.

Do not equate **"private addresses"** with **"automatically secure."** Any mis-authorized private connection can still create unintended access paths.

### 10.1. IPv6 When Using Dual-Stack

IPv6 CIDRs use **128-bit** addresses, so do not use IPv4's \(2^{32-p}\) formula. Alibaba Cloud supports IPv6 on corresponding VPCs/vSwitches and products. When designing dual-stack, allocate IPv6 prefixes and verify IPv6 vSwitch limits, security rules, DNS, upstream connectivity, and IPv4-only systems.

Alibaba Cloud reserves **the first IPv6 address and the last nine addresses** of each IPv6 vSwitch CIDR. Avoid applying IPv4's "minus four" rule to IPv6. To plan IPv6 accurately, follow the IPv6 documentation for the specific VPC type and Region in use.

## 11. Practice: Designing the Network for Shop on Alibaba Cloud

**Scenario:** An enterprise is preparing to migrate the **shop** application to Alibaba Cloud with:

- One production VPC and one development VPC in Singapore.
- One DR VPC in another Region with CEN connectivity requirements.
- Two AZs in production running ECS/ACK and databases.
- An existing on-premises network **10.0.0.0/12** already in use.
- ACK with pod networking requirements, and application load expected to double.
- The platform team wants managed allocation, tracking of available addresses, and overlap prevention.

### Task A – Calculate Address Ranges

1. State the theoretical address counts for **/16, /23, /24, /26**.
2. Calculate the remaining IPs after Alibaba Cloud's reservation rule for each vSwitch.
3. With **180 IPs** at peak load and a **40%** buffer, compare **/24** vs. **/23**.
4. Prove that **10.64.0.0/16** does not overlap **10.65.0.0/16**, but overlaps **10.64.128.0/17**.

### Task B – Design the Allocation Table

Propose a table with the following fields:

| Field | Example Entry |
| --- | --- |
| Owner/Account | team-commerce, production account |
| Region and AZ | ap-southeast-1, logical AZ A/B |
| VPC CIDR | 10.64.0.0/16 |
| vSwitch CIDR | 10.64.16.0/24 |
| Workload type | ECS API, database, ACK node/pod |
| Used / assignable IPs | Measured from console/IPAM |
| Associated connections | CEN to DR, VPN to on-premises |
| Status | In use, reserved, planned |

Explain why each vSwitch lies within the VPC CIDR, does not overlap, and has sufficient IPs. List Service CIDR and pod CIDR separately if using ACK; verify the CNI model before allocation.

### Task C – Spot the Mistakes

Review the following four proposals:

| Proposal | Valid? | Explanation |
| --- | --- | --- |
| VPC A 10.64.0.0/16, VPC B 10.65.0.0/16 | **Valid regarding overlap** | Two networks do not intersect; still verify policies and Region |
| vSwitch A 10.64.1.0/24, vSwitch B 10.64.1.128/25 in same VPC | **No** | B lies inside A |
| VPC 10.64.0.0/16, vSwitch 10.64.1.0/24 | **Valid regarding containment** | Subnet inside VPC; check against other vSwitches |
| VPC 10.64.0.0/16, Flannel pod 10.64.200.0/24 | **Unsuitable** | Flannel pod CIDR overlaps the VPC space |

If an enterprise already uses **172.17.0.0/16** for Docker, propose how to avoid colliding with a planned vSwitch at **172.17.0.0/24**. State a verification plan before modifying configurations.

### Task D – Trial Deployment in the Console (if a lab environment is available)

1. Check existing VPCs/vSwitches and compare against the CIDR table before creating anything new.
2. If authorized, create an IPAM pool or simulate using an inventory table, reserving the on-premises ranges.
3. In the VPC console, choose the Region and create the VPC/vSwitches using the verified ranges.
4. Inspect the CIDR in VPC details, the route system, assignable IPs, and confirm no overlaps appear.
5. Try adding a **non-overlapping** vSwitch CIDR per the rules; for conflicting examples, analyze the reason using a verification tool without needing to provision invalid resources.
6. Read the results in IPAM/Resource Discovery or the inventory, recording the owner and allocated range.
7. Decommission test resources under your management per procedure; verify no leftover connections or auxiliary resources remain.

**Completion criteria:** Allocation table includes owner, Region, VPC, vSwitch, pod/service, reservations, and overlap checks; address calculations are accurate; headroom is reserved for two AZs and growth; and learner can explain why wrong CIDRs cause CEN/VPN/ACK connectivity failures.

## 12. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Comparing only CIDR strings | Fails to detect /17 inside /16 | Compare two **address ranges**; use an overlap function |
| Assuming /24 always yields 254 usable IPs | Overestimates IPs on Alibaba Cloud | Subtract **4 reserved addresses** on IPv4 vSwitches and check quotas |
| Thinking /28 is larger than /24 | Picks a subnet that is too small | Remember: larger prefix means smaller subnet |
| Using the same CIDR for prod and DR VPCs | CEN/peering routes conflict upon connection | Assign unique VPC blocks across the entire interconnected domain |
| Picking a VPC CIDR while ignoring on-premises | VPN/Express Connect cannot reach targets | Inventory all on-prem/cloud/partner networks before allocating |
| Overlapping vSwitches | Cannot build valid topology; internal routes conflict | Assign distinct subnets; check containment and overlap |
| Undersized vSwitch for ACK pods/ENIs | Cannot scale even with free CPU | Estimate peak load, buffer, rolling updates, and CNI behavior |
| Docker 172.17/16 colliding with target network | Local `docker0` route hijacks traffic | Keep Docker/container ranges separate from VPCs and connected networks |
| Believing adding a secondary CIDR alone fixes conflicts | Old CIDR remains and routes still collide | Migrate workloads with a plan, update routes, and test |
| Creating VPCs in another account bypassing IPAM | Duplicate range assignments, hard to maintain inventory | Use central pools, approval workflows, and resource discovery |
| Confusing CIDR with security | Assuming a private subnet blocks all access | Add RAM, security groups, ACLs, policies, and monitoring |
| Not reserving future ranges | Expanding zones or adding AZs requires re-architecture | Reserve growth space and record reservations from the start |

## 13. Self-Check Questions

**1. Which addresses does CIDR 10.64.4.0/22 cover?**

The range has \(2^{10} = 1,024\) IPv4 addresses, from **10.64.4.0** to **10.64.7.255**. A `/22` block is aligned on multiples of 4 in the third octet.

**2. How many addresses remain in a /26 vSwitch after subtracting system reservations?**

`/26` has **64** addresses; subtracting Alibaba Cloud's four system addresses leaves **60** assignable addresses by calculation.

**3. Do 10.64.16.0/24 and 10.64.16.128/25 overlap?**

**Yes.** The `/25` range lies completely within the `/24`, even though they are represented by different strings.

**4. Why assign prod VPC 10.64.0.0/16 and DR VPC 10.67.0.0/16 instead of sharing 10.64.0.0/16?**

If connected via CEN/VPN/peering for recovery, two separate networks require distinct destination IPs. Unique VPC CIDRs prevent route conflicts.

**5. Can the IPv4 CIDR of a running vSwitch be changed?**

A vSwitch CIDR cannot be edited directly after creation. You need to design a new vSwitch/range and migrate workloads according to a plan.

**6. What should be noted for Flannel pod CIDR and Service CIDR?**

They must not intersect with each other or with related network CIDRs; Flannel pod CIDR must not overlap the VPC/vSwitch or routed networks. Depending on ACK configuration, these ranges may be immutable after cluster creation.

**7. Does IPAM allow two different scopes to contain overlapping IP ranges?**

Yes, across two separate administrative domains, but that **does not allow direct routing** if overlapping networks are later connected. Design must still be driven by interconnect requirements.

**8. Is choosing a /24 subnet for 180 projected addresses plus a 40% buffer safe?**

180 × 1.4 = **252**, which hits the exact calculated remainder of a `/24` vSwitch. You should leave extra headroom using a `/23` or another scaling design after evaluating quotas, ENIs, and workloads.

## 14. Key Terminology

| Term | Explanation |
| --- | --- |
| **CIDR** | Notation representing a network by its network address and prefix bit count, e.g., 10.64.0.0/16 |
| **Prefix length** | Number of IPv4 bits used for the network portion; larger value means smaller subnet |
| **Subnet mask** | Decimal representation of network bits, e.g., 255.255.255.0 |
| **RFC 1918** | The three standard private IPv4 ranges for internal networks |
| **VPC** | Virtual Private Cloud belonging to one Alibaba Cloud Region |
| **vSwitch** | Network segment (subnet) belonging to one AZ within a VPC |
| **Overlap** | Two CIDR ranges sharing at least one IP address |
| **Secondary CIDR** | Additional address range for a VPC to expand allocation space |
| **IPAM** | IP Address Manager, governing pools, allocations, reservations, and IP conflicts |
| **ENI** | Elastic Network Interface, a network interface that can use private IP addresses |
| **CEN** | Cloud Enterprise Network, a private interconnect system between networks/VPCs |
| **Pod CIDR** | Address space dedicated to Kubernetes pods per network plugin |
| **Service CIDR** | Address space dedicated to Kubernetes Service ClusterIPs |
| **Terway / Flannel** | Two container networking mechanisms with different IP allocation and routing behaviors |
| **IP utilization** | Ratio of allocated addresses to assignable addresses |

## Official References

Specifications and limits may vary by product, Region, and time. The pages below serve as checkpoints when designing or deploying in production:

1. [Alibaba Cloud – Plan networks for VPC](https://www.alibabacloud.com/help/en/vpc/vpc-network-planning).
2. [Alibaba Cloud – VPCs and vSwitches](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch).
3. [Alibaba Cloud – VPC frequently asked questions](https://www.alibabacloud.com/help/en/vpc/frequently-asked-questions).
4. [Alibaba Cloud – IP Address Manager](https://www.alibabacloud.com/help/en/vpc/ip-address-management-ipam/).
5. [Alibaba Cloud – Address planning with IPAM](https://www.alibabacloud.com/help/en/vpc/address-planning).
6. [Alibaba Cloud – Use IPAM to plan and create a VPC](https://www.alibabacloud.com/help/en/vpc/use-ipam-to-create-a-vpc).
7. [Alibaba Cloud – Resolve overlapping vSwitch CIDR blocks in CEN](https://www.alibabacloud.com/help/en/cen/what-do-i-do-if-the-cidr-blocks-of-vswitches-overlap-with-each-other).
8. [Alibaba Cloud – Connect VPCs across different regions using CEN](https://www.alibabacloud.com/help/en/cen/getting-started/inter-region-vpc-interworking).
9. [Alibaba Cloud – Plan networks for an ACK managed cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-cluster-network-planning).

**Remember:** Choose **non-overlapping CIDRs across the entire network domain that will be connected**, divide into sufficiently sized vSwitches by AZ and workload, reserve growth ranges, and record everything in an inventory or IPAM. Correct subnet math from the start makes building on Alibaba Cloud safer, more scalable, and easier to operate.
