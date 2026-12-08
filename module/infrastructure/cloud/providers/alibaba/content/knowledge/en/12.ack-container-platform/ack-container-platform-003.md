# Planning VPC, Pod Addressing, and Service Addressing

## 1. Why Must Addressing Be Planned Before Creating an ACK Cluster?

An e-commerce platform on **Alibaba Cloud** may run a frontend, Spring Boot APIs, event-processing workers, and background jobs on **Container Service for Kubernetes (ACK)**. Initially, a few dozen Pods run stably; six months later, the enterprise adds an Availability Zone (AZ), expands node pools, creates a staging cluster, and connects to RDS, OSS, and a payment system in its private data center. At that point, if **VPC addresses, Pod addresses, or Service addresses** overlap or are too small, Pods may fail to start, traffic may be misrouted, or scaling may force creating a brand-new cluster.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build applications on Alibaba Cloud spanning accounts, RAM, VPC, ECS, OSS, and databases through containers, serverless, events, monitoring, security, and cost optimization. This lesson belongs to the **ACK Container Platform** chapter and focuses on **IP address planning before cluster creation**, rather than writing complex application manifests.

After this lesson, you will be able to:

1. Distinguish **VPC CIDR**, **vSwitch/node IP**, **Pod IP**, and **Service ClusterIP**.
2. Understand the difference in Pod IP allocation between **Terway (ENI/VPC-native)** and **Flannel (separate Container CIDR, VPC routes)**.
3. Choose **non-overlapping** CIDRs with sufficient headroom for nodes, Pods, Services, rolling upgrades, and AZ failover.
4. Calculate address capacity, **ENI/private IP per ENI** limits, and **route table** limits; avoid confusing theoretical IP counts with runnable Pod counts.
5. Predict traffic paths for Pod→Pod, Pod→ClusterIP, Pod→RDS/OSS, and Pod→Internet.
6. Plan SNAT/NAT Gateway, Service/Ingress, DNS, NetworkPolicy, and security groups by CNI.
7. Evaluate the impact of multiple clusters, VPC peering/CEN/VPN, IPv6 dual-stack, and VPC secondary CIDRs.
8. Execute tests using the console, `kubectl`, DNS/TCP commands, and an IP-exhaustion troubleshooting runbook.

**Important warning:** choosing the **CNI**, **Service CIDR**, and **Flannel Container CIDR** are decisions that are difficult or impossible to change directly after cluster creation; Terway can **expand the Pod IP pool by adding pod vSwitches**, but that still does not allow switching the active CNI. Check limits of the current **edition/Region/ACK version** before finalizing the design.

## 2. Four-Layer Addressing Mindset

~~~mermaid
flowchart TB
    CLIENT["Client / Internet / corporate network"] --> IN["ALB / Ingress / Service LoadBalancer"]
    subgraph VPC["Region VPC: 10.80.0.0/16 (example)"]
      subgraph NODE["Node vSwitches across AZs"]
        ECS1["Worker node ECS A: node IP"]
        ECS2["Worker node ECS B: node IP"]
      end
      subgraph PODS["Pod networking: Terway or Flannel"]
        PA["Pod API A: Pod IP"]
        PB["Pod API B: Pod IP"]
      end
      ECS1 -. "runs Pod" .-> PA
      ECS2 -. "runs Pod" .-> PB
    end
    IN --> SVC["Kubernetes Service: virtual ClusterIP"]
    SVC --> PA
    SVC --> PB
    PA --> DB["Allowed RDS / Redis / OSS endpoint"]
~~~

| Concept | Allocation source | Scope and purpose | Characteristics |
| --- | --- | --- | --- |
| **VPC CIDR** | Alibaba Cloud VPC, e.g., `10.80.0.0/16` | Private IPv4 space for VPC resources | A VPC belongs to one Region; CIDR must strategically avoid colliding with connected networks |
| **Node IP** | Node vSwitch within VPC, e.g., `10.80.0.17` | Address of the ECS worker node | Replacing a node may change its IP |
| **Pod IP – Terway** | **Pod vSwitch** within VPC, via ENI/private IP | Pod IP on the VPC network | Consumes real VPC IPs; constrained by vSwitch + ENI/ECS limits |
| **Pod IP – Flannel** | Separate logical **Container/Pod CIDR**, e.g., `172.28.0.0/16` | Pod IP allocated per node by Flannel | Not allocated directly from vSwitch; ACK manages routes via VPC |
| **Service ClusterIP** | **Service CIDR**, e.g., `172.30.0.0/20` | Stable VIP for a Service inside the cluster | Not an ECS/ENI address; not exposed directly to the Internet |
| **Service DNS** | CoreDNS/Kubernetes Service discovery | `catalog.default.svc.cluster.local` | Enables Service lookup, avoiding hardcoded IPs |
| **External entrypoint** | ALB/NLB/CLB/EIP/Ingress per configuration | External entry for application access | Does not mean Pod IPs or ClusterIPs are public |

**Two principles:** (1) **Pod** IPs can change when Pods are recreated; (2) **Service** is the more stable abstraction for applications calling one another. Even when fixed Pod IP allocation is supported in a specific Terway mode, do not turn every Pod IP into a rigid dependency of the system.

## 3. CIDR, Subnets, and Overlap Checks

CIDR is written as `network/prefix`. With 32-bit IPv4:

\[
\text{Theoretical addresses in an IPv4 CIDR} = 2^{32-\text{prefix}}
\]

| CIDR | Theoretical addresses | Notes |
| --- | ---: | --- |
| `/24` | 256 | Usually sufficient only for a small group of resources |
| `/22` | 1,024 | Example node subnet in a lab |
| `/21` | 2,048 | Must subtract system/used addresses |
| `/20` | 4,096 | Example Service CIDR or large subnet |
| `/19` | 8,192 | Example Pod vSwitch with headroom |
| `/16` | 65,536 | Example VPC or Flannel Container CIDR |

This is only the **IPv4 address space size**, **not usable IP count**. VPC vSwitches reserve addresses; ENIs use private IPs; Kubernetes uses system IPs; runnable Pods depend on ECS/ENI capacity and quotas, not merely bit math.

### 3.1. When Do Two CIDRs Overlap?

Two CIDRs overlap if at least one IPv4 address belongs to **both**:

- `10.80.0.0/16` and `10.80.32.0/19`: **overlap**, because the `/19` subnet lies inside the `/16` VPC; this is the **intended** relationship between a VPC and its vSwitch.
- `10.80.32.0/19` and `10.80.64.0/19`: **non-overlapping**; can serve as two distinct vSwitches within the VPC.
- `10.80.0.0/16` and `172.30.0.0/20`: **non-overlapping**; suitable for VPC and Service CIDR.
- `172.28.0.0/16` and `172.28.16.0/20`: **overlap**; cannot be used as Flannel Pod CIDR and Service CIDR in the same cluster.

Do not judge overlap based on whether strings start with `10.` or `172.`. For instance, `172.16.0.0/12` spans **172.16.0.0 through 172.31.255.255**; a Pod CIDR of `172.20.0.0/16` will overlap if the VPC is `172.16.0.0/12`.

### 3.2. Private IPv4 Ranges and Long-Term Planning

Common private spaces are `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16`. Pick **a sufficiently large, unused slice** from the enterprise IPAM registry. You do not need to consume an entire `/8`; a `/16` VPC or a wider/multi-secondary-CIDR block as needed is usually easier to govern.

**Do not copy illustrative addresses from this lesson for production** if office networks, VPNs, CEN, other VPCs, or existing clusters already use them. Maintain a centralized allocation table with an approver.

## 4. Terway vs. Flannel: Differing from the Pod IP Allocation Source

ACK Managed Clusters use a **CNI plugin** to configure Pod networking. The two primary choices compared in Alibaba Cloud documentation are **Terway** and **Flannel**.

| Criterion | **Terway** | **Flannel in ACK** |
| --- | --- | --- |
| Pod IPv4 source | VPC **pod vSwitch**, via ENI/private IPs | Separate logical **Container CIDR** |
| Pod CIDR/VPC relation | Pod vSwitch belongs to VPC CIDR, consumes VPC IPs | Container CIDR must **not** overlap VPC CIDR |
| Routing | Pods via VPC/ENI per datapath | ACK adds routes for each node's Pod CIDR to the VPC route table |
| IP consumption | Can exhaust VPC/vSwitch IPs if sized too small | Needs enough per-node Pod subnets, plus route table limits |
| Pods/node limit | Based on ENI/private IP count and ECS ENI mode | Determined by **Number of Pods per Node** and subnet/route capacity |
| NetworkPolicy | Supported in **applicable Terway modes**, requires enabling/configuring | Native Kubernetes NetworkPolicy not supported in ACK Flannel per docs |
| IPv4/IPv6 dual-stack | Supported under conditions | Not supported |
| Fixed Pod IP, Pod-bound EIP | Supported mechanisms depending on mode | No direct equivalent |
| Multi-cluster routing | Pod IPs reachable across VPCs when routes/SGs/conditions align | Not directly supported across clusters by default |
| Expanding Pod IP range | Can add **pod vSwitches** matching AZ/conditions | Container CIDR is fixed; usually requires rebuilding the cluster to enlarge |
| Best suited for | Large microservices, fine-grained network control and isolation | Simple clusters, small scale, minimal Pod network control requirements |

**Do not assume ACK Flannel uses VXLAN overlay by default like every upstream installation.** Alibaba Cloud uses a modified Flannel integrated with VPC routing. Underlying networking details differ from self-managed Flannel tutorials on bare-metal machines.

### 4.1. Terway Also Has Multiple ENI Modes

- **Shared ENI:** Pods use private IP addresses of an ENI on the worker node. Efficient for Pod density and can use DataPath V2 depending on OS/kernel/edition conditions.
- **Exclusive ENI:** Each Pod gets a dedicated ENI, improving isolation and workload performance at the cost of consuming far more ENI quota; Pods/node may be much lower.
- **Trunk ENI/PodNetworking:** Assigns dedicated networking attributes to specific Pods, such as separate vSwitches, SGs, and static IPs when supported by mode/version.

**Note:** **NetworkPolicy** support is not uniform across all Terway modes; current documentation states shared ENI supports native NetworkPolicy, whereas exclusive ENI has limitations. When designing Pod-tier Zero Trust, verify the selected mode.

### 4.2. CNI Selection Is a Pre-Creation Decision

There is no hot switch from Flannel to Terway merely by changing a `CNI` YAML field. You must design a **new cluster and migrate workloads** if changing the network model is mandatory. Therefore, the CNI decision must account for 12–24 months of growth, compliance, and network integration.

## 5. Planning VPC, vSwitches, and Availability Zones

A VPC is a **Region-scoped** resource, while a vSwitch belongs to **one AZ**. Multi-AZ ACK clusters select vSwitches from the corresponding AZs; node pools need enough IPs in each AZ. With Terway, there must also be **pod vSwitches in the same AZ as the nodes** so ENIs assign Pod IPs on the right network.

~~~mermaid
flowchart TB
    VPC["VPC 10.80.0.0/16 - selected Region"]
    VPC --> NA["AZ-A: node vSwitch 10.80.0.0/22"]
    VPC --> PA["AZ-A: pod vSwitch 10.80.32.0/19"]
    VPC --> NB["AZ-B: node vSwitch 10.80.4.0/22"]
    VPC --> PB["AZ-B: pod vSwitch 10.80.64.0/19"]
    NA --> N1["ECS nodes AZ-A"]
    NB --> N2["ECS nodes AZ-B"]
    PA --> P1["Terway Pod IPs AZ-A"]
    PB --> P2["Terway Pod IPs AZ-B"]
    N1 -. "Worker runs Pod" .-> P1
    N2 -. "Worker runs Pod" .-> P2
    P1 --> SVC["Service CIDR 172.30.0.0/20 (logical VIP)"]
    P2 --> SVC
~~~

### 5.1. Designing for Single-AZ Failure

- Spread node pools and Pod replicas across at least **two AZs where possible**; use topology spread constraints/pod anti-affinity to avoid placing all replicas on one node/AZ.
- Calculate IP counts **per AZ**, not just total VPC IPs. If AZ-A runs out of Pod IPs, abundant free IPs in AZ-B will not help Pods constrained to AZ-A.
- Reserve IPs for **rolling node pool upgrades, autoscaler bursts, failover**, secondary ENIs, system pods, and other resources sharing the vSwitch.
- Having enough IPs does not guarantee **ECS instance stock**, vCPU quota, or database/Ingress serving capacity.
- If full-Region recovery is required, provision a VPC/cluster in another Region; a VPC cannot span Regions.

## 6. Example A – Terway VPC-Native Plan for Two AZs

Assume an ACK cluster named `ack-shop-terway` is built and no other VPCs use the ranges below.

| Type | AZ | Illustrative CIDR | Used for |
| --- | --- | --- | --- |
| Primary VPC | Region | `10.80.0.0/16` | Encompasses all node and Pod subnets |
| Node vSwitch A | AZ-A | `10.80.0.0/22` | ECS worker nodes A |
| Node vSwitch B | AZ-B | `10.80.4.0/22` | ECS worker nodes B |
| Pod vSwitch A | AZ-A | `10.80.32.0/19` | Pod ENIs/private IPs in A |
| Pod vSwitch B | AZ-B | `10.80.64.0/19` | Pod ENIs/private IPs in B |
| Service CIDR | Cluster-wide | `172.30.0.0/20` | ClusterIP Service VIPs |
| Sample node IP | AZ-A | `10.80.0.25` | Example ECS node |
| Sample Pod IP | AZ-A | `10.80.32.50` | Example Pod allocated from pod vSwitch |
| Sample Service IP | Logical | `172.30.0.11` | Example `catalog` Service |

The **vSwitch ranges do not overlap each other** and all reside inside the VPC. Service CIDR sits **outside** the VPC and does not overlap pod vSwitches. A `/19` provides 8,192 theoretical addresses per pod subnet; actual capacity depends on used/reserved IPs, vSwitch, and ENI/ECS limits.

### 6.1. Network Path with Terway

~~~text
Client → ALB/Ingress → Service/Pod backend
                          ↓
           Pod IP 10.80.32.50 inside VPC
                          ↓
      Appropriate ENI/private IP and security group
                          ↓
               RDS private endpoint
~~~

Terway gives Pods addresses within the VPC space; private connectivity to ECS/RDS or Pods in connected networks can be established when routes and SGs/ACLs permit. This **does not** mean every Pod is automatically public on the Internet or permitted to access every RDS. IAM, security groups, NetworkPolicies, and DB whitelists remain independent.

### 6.2. Why Use Separate Pod vSwitches?

Separating node and Pod subnets simplifies capacity estimation, network control enforcement, and prevents excessive contention over a shared address pool. Depending on configuration/edition, Pods can use dedicated vSwitches; each pod vSwitch must still be in the **same AZ as the node**. In production, pick subnets with substantial headroom; ACK's Pod pool expansion guide suggests `/19` or larger subnets to avoid IP exhaustion as Pod density grows.

### 6.3. A Scaling Scenario

A node pool scales from 20 to 100 workers, and Pods grow from 500 to 4,000. If the Pod vSwitch is only `/24`, **256 theoretical addresses** cannot support thousands of Pods, even if the `/16` VPC has plenty of IPs in other subnets. Simply raising `maxNodes` will not fix it; you must add pod vSwitches per the guide, update network configuration, and verify new ENIs actually draw from the expanded pool.

## 7. Example B – Flannel with Container CIDR Separate from VPC

For an independent Flannel cluster, use **a completely separate set of CIDRs**:

| Type | Illustrative CIDR | Notes |
| --- | --- | --- |
| VPC | `10.90.0.0/16` | Worker node IPs from VPC |
| Node vSwitch AZ-A | `10.90.0.0/22` | ECS nodes AZ-A |
| Node vSwitch AZ-B | `10.90.4.0/22` | ECS nodes AZ-B |
| Container/Pod CIDR | `172.28.0.0/16` | Pod IPs are logical addresses, **not** part of the VPC |
| Service CIDR | `172.29.0.0/20` | ClusterIP VIPs independent of the two ranges above |

When **Flannel** is chosen, ACK divides the **Container CIDR** into per-node subnets and adds routes for each Pod subnet into the **VPC route table**. Theoretically, dividing `172.28.0.0/16` into `/24` subnets yields:

\[
2^{24-16}=256 \text{ theoretical /24 subnets.}
\]

Each `/24` subnet has 256 theoretical addresses, yet that **does not** automatically allow 256 workload Pods on every node. **Number of Pods per Node**, ACK quotas, system pods, reserved IPs, CPU/memory, and VPC route table limits can all cap it lower. ACK supports per-node Pod settings of 16, 32, 64, 128, or 256 per documentation, and the chosen value **cannot be directly changed after cluster creation**.

~~~mermaid
flowchart TB
    VPC["VPC 10.90.0.0/16"]
    VPC --> NA["Node-A: 10.90.0.10"]
    VPC --> NB["Node-B: 10.90.4.10"]
    P["Flannel Container CIDR 172.28.0.0/16"] --> PA["Node-A: subnet 172.28.0.0/24"]
    P --> PB["Node-B: subnet 172.28.1.0/24"]
    PA --> NA
    PB --> NB
    NA --> ROUTE["VPC route table: Pod subnet → node"]
    NB --> ROUTE
    PA --> SVC["Service VIP 172.29.0.0/20"]
    PB --> SVC
~~~

**The diagram only illustrates the routing concept**, not an actual ACK route dump. Mapping `/24` subnets to nodes depends on actual configuration. Do not manually add/delete Flannel routes managed by ACK without understanding Cloud Controller Manager; manual route edits can be overwritten by the controller.

### 7.1. Why Is Flannel Scaling Limited by the VPC Route Table?

Each node needs a route for its Pod range. As nodes increase, route entries increase accordingly. Therefore, a Flannel design must check **route table quotas** and edition-specific max node limits. ACK comparison docs note that default route quotas and quota-increase eligibility vary; do not derive max node count from `/16` division while ignoring route quotas.

### 7.2. What Cannot Be Changed?

Flannel's **Container CIDR** cannot be expanded in-place after cluster creation. If IPs or subnet allocation slots run out, you must design a **new cluster with a suitable CIDR** and migrate workloads; merely adding a new VPC vSwitch does not expand the logical Container CIDR.

## 8. Service CIDR Is Not Pod CIDR

A Kubernetes **Service** provides a stable endpoint abstracting a set of Pods. For a **ClusterIP** Service, Kubernetes allocates a virtual IP from the **Service CIDR**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: default
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Once created in an ACK cluster:

~~~text
Pod calls: http://catalog.default.svc.cluster.local:80
                  ↓ DNS/CoreDNS
ClusterIP from Service CIDR (e.g., 172.30.0.11)
                  ↓ kube-proxy/datapath/service balancing
Pod backend A (e.g., 10.80.32.50:8080)
     or Pod backend B (e.g., 10.80.64.70:8080)
~~~

A Service IP is a **cluster-internal virtual IP**; it does not consume an ENI address in the pod vSwitch and is not a node IP. Recreated Pods A/B may change IPs, while the Service name and ClusterIP generally persist until the Service is deleted/recreated.

### 8.1. Related Service Types

| Type | Has Service ClusterIP? | Purpose |
| --- | --- | --- |
| **ClusterIP** | Yes, by default | Internal cluster communication |
| **NodePort** | Usually has ClusterIP plus a node port | Access via node IP + NodePort |
| **LoadBalancer** | Usually has ClusterIP plus cloud LB | Exposes application to VPC/Internet per LB type and config |
| **Headless** (`clusterIP: None`) | **No** VIP | DNS returns endpoint/Pod IPs for direct service discovery |
| **ExternalName** | Does not allocate normal VIP | DNS CNAME to another domain name |

**Ingress** is an HTTP/HTTPS routing resource, commonly backed by the ALB/Nginx controller in ACK; it is not a peer IP range alongside Service CIDR. Use Ingress/LoadBalancer to expose supported entrypoints—**do not** give `172.30.0.11` to an Internet client expecting it to connect.

### 8.2. Rules for Choosing Service CIDR

- Must not overlap with **VPC node/pod vSwitches** (Terway) or with **VPC + Container CIDR** (Flannel).
- Must not overlap with corporate/VPN/CEN networks that Pods need to call, avoiding misrouting traffic to a `ClusterIP` instead of a real host.
- Must have enough capacity for the **maximum number of Services**, including system Services and future namespaces.
- **Service CIDR cannot be changed directly after cluster creation**, so project future growth.
- Two **isolated clusters** can use the same Service CIDR because ClusterIPs are cluster-local; however, for multi-cluster/hybrid clarity, allocate distinct ranges if address space permits. **Do not** infer that ClusterIPs in cluster A are directly reachable from cluster B regardless of whether their CIDRs match or differ.

A `/20` Service CIDR has 4,096 **theoretical** addresses. Actual allocatable VIPs are lower due to system/reserved addresses and Kubernetes allocation rules. An app with 1,000 Deployments but only 200 Services needs Service IPs closer to 200 than to Pod count.

## 9. Selecting CIDRs with a Conflict-Avoidance Table

Before clicking **Create ACK Cluster**, build a table with these columns:

| Network / purpose | CIDR in use | Region / owner | Routable to ACK? | Reusable? |
| --- | --- | --- | --- | --- |
| Production VPC | `10.80.0.0/16` | Singapore, Platform | Yes | No |
| Staging VPC | `10.81.0.0/16` | Singapore, QA | Via peering if configured | No |
| Corporate IDC | `10.200.0.0/16` | On-premises | Via VPN/CEN | No |
| Terway Pod vSwitch | `10.80.32.0/19`, `10.80.64.0/19` | ACK production | Within VPC | No |
| ACK production Service VIP | `172.30.0.0/20` | ACK production | Cluster-internal only | Do not use as real network |
| Another Flannel cluster Container CIDR | `172.28.0.0/16` | Independent lab cluster | Per cluster routes | Do not reuse on connected networks |

All values in the table are **hypothetical** for design practice; a real deployment must account for partner networks, remote developer VPNs, networks imported via Express Connect/CEN, RDS whitelists, and legacy clusters.

### 9.1. Acceptable vs. Unacceptable Overlap Rules

- **VPC and its own vSwitches:** must overlap in a **subset** relationship (vSwitch inside VPC).
- **Two different vSwitches in the same VPC:** must not overlap.
- **Terway Pod IP and VPC:** subset relationship because Pod IPs come from the VPC—**not an error**.
- **Flannel Container CIDR and VPC:** must **not** overlap.
- **Service CIDR and node/Pod addresses:** must **not** overlap.
- **Connected VPC/VPN/CEN/on-prem networks:** avoid overlap across all routed paths; if unavoidable, design address translation/service separation rather than assuming peering/CEN resolves conflicts automatically.

## 10. Calculating Pod IP Capacity Before Choosing Subnets

Address planning should be based on **maximum nodes**, **realistic Pod density**, **system Pods**, **rollout surge**, and **AZ loss risk**, rather than current replica count alone.

An approximate planning formula:

\[
\text{Pod IPs to reserve} \approx
\left\lceil
N_{\text{nodes max}}\times P_{\text{pods/node (including system)}}\times
(1+h)
\right\rceil
\]

Where `h` is the growth/surge factor, e.g., 0.30 for 30%. **This is a planning model**, not an official OSS/ACK quota formula. You must also account for AZ distribution, ENIs, and reserved IPs.

**Example:** a cluster plans for at most 120 nodes, averaging 35 Pods/node including workloads and system pods, with 30% headroom:

\[
120\times 35\times 1{,}30=5.460\text{ Pod addresses.}
\]

Split evenly across two AZs, the average demand is **2,730 Pod IPs/AZ**. A `/20` offers 4,096 theoretical addresses/AZ, whereas a `/19` provides **8,192 theoretical addresses/AZ**, adding headroom for growth, failover, and reserved IPs. If the surviving AZ is expected to absorb most Pods during an AZ outage, recalculate **for the surviving-AZ scenario** rather than treating the average as an HA guarantee.

### 10.1. Account for Node IPs and ECS Capacity Too

With Terway, total Pod IPs alone are not enough to determine whether 5,460 Pods can run. Suppose a worker type supports up to **8 ENIs** and **30 private IPs/ENI**:

~~~text
Shared ENI mode (ACK reference formula):
max container-network Pods/node = (EniQuantity - 1)
                                  × EniPrivateIpAddressQuantity
                                = (8 - 1) × 30
                                = 210 theoretical Pods/node per ECS type

Exclusive ENI mode:
max Pods/node = EniQuantity - 1 = 7 Pods/node
~~~

These are **product examples from documentation**, not applicable to every instance family/mode. Kubelet, CPU/RAM resources, hostNetwork/system Pods, quotas, and other limits can make **actual runnable Pods lower**. Before selecting an instance family, inspect **Terway Mode (Supported Pods)** in the ACK Console and ECS ENI limits.

### 10.2. Calculating Service IPs

If expecting up to 600 business Services and 100 system/other Services, that totals ~700 Service VIPs. A `/22` CIDR has 1,024 theoretical IPs, leaving tight margin for multi-year growth. A `/20` with 4,096 theoretical IPs is more reasonable if CIDR space is available. These numbers are **sizing exercises only** and do not replace checking Kubernetes/ACK `services` quotas.

### 10.3. Essential Capacity Checklist Table

| Limit | Terway | Flannel | Where to inspect |
| --- | --- | --- | --- |
| Node IP vSwitch | Must be sufficient | Must be sufficient | VPC Console, available IPv4 addresses |
| Pod IP pool | Pod vSwitch in VPC | Container CIDR per node | VPC Console / ACK cluster network |
| Pods/node | ENI + secondary private IP limits, ENI mode | Number of Pods per Node | ACK node pool / ECS instance family |
| Nodes/cluster | Cluster quotas/edition | Cluster quotas + VPC route quota | ACK Quota Center / VPC route table |
| AZ failover | Sufficient nodes + Pod IPs in **surviving AZ** | Sufficient node IPs + Pod subnet/node quota | Node pool distribution and testing |
| Service VIP | Service CIDR and service quota | Service CIDR and service quota | `kubectl get svc -A` and ACK |

## 11. Node Autoscaling, Rollouts, and Easily Forgotten IPs

When HPA increases replicas, the scheduler may need new Pod IPs. When Cluster Autoscaler provisions nodes, the system needs **node IPs**, **ENIs/private IPs for Pods (Terway)**, CPU/RAM, quotas, and AZ stock. A node that joins successfully while Pods stay Pending/ContainerCreating can indicate IP/ENI exhaustion rather than compute shortage.

Components you must add to the count:

- `kube-system` such as CoreDNS, CNI, metrics/monitoring, controllers, and DaemonSets.
- **Deployment rolling updates** with `maxSurge`, creating new Pods before terminating old ones.
- Temporary extra nodes during **node pool upgrades/drains**, redistributing Pods from old nodes.
- Concurrent Job/CronJob Pods, topology-bound StatefulSets, service mesh sidecars (sidecars **do not consume a separate Pod IP**).
- `hostNetwork: true` Pods have different IP and quota usage; do not assume every hostNetwork Pod gets a separate Pod IP.
- Cloud services sharing vSwitch IPs, such as ENIs for ECS/Load Balancers/NAT or other supported resources.

**Capacity must be verified per vSwitch/AZ** and on each scale event. Alert before "available IPs" hits 0.

## 12. DNS and Service Discovery: Applications Should Call by Name

CoreDNS resolves Service names into ClusterIPs or endpoints depending on Service type:

~~~text
catalog.default.svc.cluster.local → catalog ClusterIP
catalog.default.svc                → same Service, depending on search domains
catalog                            → within the same namespace if DNS search matches
~~~

The `cluster.local` domain is a **common default** and can differ based on cluster configuration. Do not hardcode the suffix if the platform team uses a custom cluster domain. When the API app calls `catalog`, DNS and Service continue working seamlessly as backend Pods are replaced.

### 12.1. Four Request Paths

| Request | Target | What to check |
| --- | --- | --- |
| Pod A → Pod B by Pod IP | Specific Pod IP | CNI, route/ENI, NetworkPolicy/SG; Pod IPs are ephemeral |
| Pod A → ClusterIP Service | VIP from Service CIDR | CoreDNS if using name, endpoints, kube-proxy/datapath, backend readiness |
| Pod A → RDS private endpoint | VPC IP/hostname | Routes, SG/DB whitelist, namespace policy, DNS |
| Internet → app on ACK | ALB/Ingress/LoadBalancer | Public DNS, TLS, listener, routing, Service endpoints; **never** point to ClusterIP |

**Do not use `ping` to a ClusterIP as a standard Service test.** Ping uses ICMP whereas Services typically forward TCP/UDP. Test DNS resolution, connection to the exact **port/protocol**, and confirm endpoints are Ready.

## 13. Ingress and Egress: Pod IP Does Not Equal Public IP

### 13.1. Inbound Path (North–South)

A web service can be exposed via **ALB Ingress** or `Service type: LoadBalancer` integrated by ACK with the corresponding SLB service. ALB receives HTTP/HTTPS from clients and forwards to backends per supported modes.

~~~mermaid
flowchart LR
    U["Internet client"] --> DNS["DNS api.example.com"]
    DNS --> LB["ALB HTTPS + Ingress rules"]
    LB --> S["Kubernetes Service / backend endpoints"]
    S --> P1["Backend Pod A"]
    S --> P2["Backend Pod B"]
~~~

**Do not assume ALB Ingress behaves identically with Terway and Flannel.** CNI comparison docs note that on Flannel, ALB Ingress can only forward to **NodePort/LoadBalancer Services** within supported scope, rather than forwarding directly to ClusterIP as in certain Terway modes. Check controller version and backend selection before designing.

### 13.2. Outbound Path (Egress)

For private Pods to reach image registries, Internet APIs, or download packages, an **Internet NAT Gateway + EIP + SNAT** or supported private endpoints may be needed.

| CNI | Ranges requiring SNAT coverage | Why |
| --- | --- | --- |
| **Terway** | **Node vSwitch and Pod vSwitch** | Pods egress using Pod/ENI private addresses per supported datapath |
| **Flannel** | **Node vSwitch** | Outbound Pod traffic is typically SNATed via the node IP |

If you add a new pod vSwitch and forget SNAT, Pods can **start and call internal Services** yet fail to reach the Internet. Likewise, RDS whitelists/SGs may see **Pod IPs** (Terway) or **node IPs** (Flannel); changing datapath or secondary CIDRs can alter the actual source IP. Verify via flows/logs/tests rather than always assuming one source IP.

### 13.3. Do Not Use NAT to Replace Routes or Security

- An **egress** NAT Gateway does not make a ClusterIP Service reachable from the Internet.
- If RDS resides in the same-Region VPC, prefer its private endpoint; do not hairpin internal traffic out an EIP and back.
- For image pulls, use supported ACR/private endpoints where applicable to reduce Internet dependency.
- Monitor NAT SNAT connections/ports, public bandwidth, and partner IP allowlists.

## 14. NetworkPolicy, Security Groups, and RAM at Different Layers

**Security groups** control traffic on Alibaba Cloud VPC/ENI/node resources; **Kubernetes NetworkPolicy** controls traffic between Pods/namespaces when supported by the CNI; **RAM** governs cloud/ACK API permissions; **RBAC** governs who can modify Kubernetes objects.

| Layer | Example | Does not replace |
| --- | --- | --- |
| VPC CIDR/route | Pod CIDR does not collide with IDC, vSwitch matches AZ | Does not automatically block malicious apps |
| SG / NACL | Only allows Pods or nodes to reach RDS port 3306 per real source | Does not know which user may view an order |
| NetworkPolicy | Frontend only calls backend TCP 8080 inside namespace | Does not grant cluster modification permissions |
| Kubernetes RBAC | Devs only update Deployments in their own namespace | Does not replace encryption/TLS |
| RAM / STS | Node/Pod identity only calls OSS API on approved bucket/prefix | Does not replace network rules or RDS privileges |
| TLS/application auth | Encryption, JWT, mTLS, user permissions | Does not fix CIDR conflicts or IP exhaustion |

### 14.1. Illustrative NetworkPolicy for Eligible Terway Modes

The resource below allows TCP 8080 ingress to Pods labeled `app: catalog` only from Pods labeled `role: frontend` in the **same namespace**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-allow-frontend
  namespace: default
spec:
  podSelector:
    matchLabels:
      app: catalog
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

**Note:** this sample policy may block other sources, including probes/controllers, from reaching the application. Evaluate paths from ALB/kubelet, metrics, and co-existing policies. Before applying in production, verify **Terway shared ENI/NetworkPolicy enabled** and run smoke tests. **Do not** just apply a NetworkPolicy to a Flannel cluster and assume it takes effect.

### 14.2. Permission Planning as Cluster Count Grows

Never open an SG to `0.0.0.0/0` simply because you are unsure which Pod source IPs are used. Document node vSwitches, pod vSwitches, namespaces, applications, owners, and approved flows. For multi-tenant production, consider namespace + NetworkPolicy + RBAC isolation, or separate VPCs/clusters when stronger isolation is needed.

## 15. Multiple ACK Clusters, Cross-VPC Connectivity, and On-Premises Networks

An enterprise may run multiple clusters:

- `ack-shop-prod`: processes orders in the production VPC.
- `ack-shop-staging`: runs testing, possibly in a staging VPC.
- `ack-analytics`: consumes events and connects to on-premises data sources.

When **VPC peering, Cloud Enterprise Network (CEN), VPN Gateway, or Express Connect** connects networks, **all actually routed CIDRs** must be allocated without overlap. With Flannel, ACK injects **Pod subnets** into the VPC route table; with Terway, Pod IPs are VPC IPs. Route connectivity differs, so map paths in both directions.

### 15.1. Sample Connectivity Matrix

| Source | Destination | Recommended connectivity | What must not be inferred |
| --- | --- | --- | --- |
| Terway Pod → RDS in VPC | Private RDS endpoint | VPC route + SG/database whitelist | Not every Pod is automatically permitted by the DB |
| Flannel Pod → ECS in same VPC | ECS private IP | ACK-managed VPC route, SG | Does not mean ECS sees the exact Pod source IP |
| Cluster A → Service in Cluster B | Private LB/Ingress or supported service mesh/multicluster solution | Identified endpoint and explicit routes | Do not directly call Cluster B's **ClusterIP** from A |
| Production VPC → IDC | CEN/VPN/Express Connect with intentional routes | Non-overlapping CIDRs, bidirectional routes, and policies | Creating CEN does not automatically make all Pod routes work |
| Internet → API on ACK | ALB/Ingress/Service LoadBalancer | DNS/TLS/access policy | Do not access Service CIDR directly |

**Service CIDRs in two clusters may overlap since Service VIPs are cluster-local**, but for multi-region operations, cross-cluster DNS, or hybrid services, distinct allocations avoid confusion. Even though Service CIDR is not routed like a VPC, still avoid colliding with addresses **that Pods must reach** (e.g., RDS/IDC).

### 15.2. Are Static Pod IPs the Solution for Partner Whitelists?

In Terway, supported Trunk ENI/PodNetworking modes can assign **static IPs** and dedicated subnets/SGs to specific Pods. However, a static IP couples into scheduling, AZs, ENI quotas, and failover behavior. When external partners require a single public IPv4 allowlist source, **SNAT via a NAT Gateway EIP** combined with application controls is usually more practical than trying to turn all Pods into public static IPs.

## 16. When a VPC Runs Short on Addresses: Secondary CIDRs and Adding Pod vSwitches

A **VPC primary CIDR** is chosen at VPC creation. When space runs low, Alibaba Cloud supports configuring **secondary IPv4 CIDRs** under product conditions. You can create **new vSwitches from the secondary CIDR** and add them to node pools or Terway pod pools per documentation.

~~~mermaid
flowchart LR
    FULL["AZ-A Pod vSwitch low on IPs"] --> CHECK{"Free CIDR space in VPC?"}
    CHECK -->|Yes| VSW["Create new pod vSwitch in same AZ"]
    CHECK -->|No| SEC["Evaluate VPC secondary CIDR"]
    SEC --> VSW
    VSW --> CNI["Update Terway network config"]
    CNI --> NEW["New ENIs/nodes receive IPs from new vSwitch"]
    NEW --> TEST["Verify Pod IPs, routes, SNAT, and SGs"]
~~~

**Common pitfall:** with Terway, updating vSwitch settings **does not migrate addresses of existing ENIs**. Newly created Pods/ENIs can use the new configuration; some older nodes may require planned rolling restarts/controlled ENI recreation to pick up the new pool. **Do not** arbitrarily delete ENIs or network Pods in production.

When adding subnets from a secondary CIDR, verify:

1. VPC routes and CEN/VPN/peering routes for the new CIDR (both outbound and return paths).
2. Node pools include new node vSwitches; Pod vSwitches match the node AZs.
3. NAT Gateway SNAT covers the new subnets; for Terway, typically both **node and pod vSwitches**.
4. SG/NACL/DB whitelists cover the new sources without accidentally over-exposing access.
5. Quota/IPv4 available count, ENI limits, ECS stock, and DNS/endpoints.
6. Clusters created on older versions may require **product support** before adding nodes from a secondary CIDR; check current docs.

**If using Flannel**, adding vSwitches from a secondary CIDR can expand **node IPs**, yet **does not** expand the fixed Pod Container CIDR. Track these two limits separately.

## 17. Does IPv6 Dual-Stack Solve IPv4 Exhaustion?

ACK supports **IPv4/IPv6 dual-stack in Terway** under qualifying versions/Regions/OSes, which does not apply identically to ACK Flannel. When dual-stack is enabled:

- VPC/vSwitches must support IPv6; nodes/Pods receive IPv6 addresses per the applicable Terway model.
- An **IPv6 Service CIDR** provides virtual IPv6 addresses for Services.
- Per network planning guidance, the IPv6 Service CIDR can use **ULA from `fc00::/7`** with an appropriate prefix (ACK docs cite **`/112` to `/120`**), sized consistently with the IPv4 Service pool.
- Verify `ipFamilies`, `ipFamilyPolicy`, CoreDNS, SDKs, health checks, security groups, routes, and whether applications listen on IPv6.
- IPv6 does not automatically grant Internet bandwidth/public reachability: configure permissions, routes, and public bandwidth when required.

**Do not enable dual-stack merely to patch a mis-sized IPv4 subnet** without evaluating backend impact: RDS/OSS endpoints, service dependencies, and applications may remain IPv4-only. IPv6 connectivity requirements should be decided before cluster creation.

## 18. Planning Document to Prepare Before Create Cluster

An ACK network design can be reviewed in structured form:

~~~yaml
# Illustrative IPAM document, NOT a manifest sent directly to ACK OpenAPI.
cluster:
  name: ack-shop-prod
  region: ap-southeast-1
  cni: terway
  ipFamily: ipv4
  vpcCidr: 10.80.0.0/16
  serviceCidr: 172.30.0.0/20
  zones:
    - name: zone-a
      nodeVSwitchCidr: 10.80.0.0/22
      podVSwitchCidr: 10.80.32.0/19
      plannedMaxNodes: 60
      plannedPeakPods: 2730
    - name: zone-b
      nodeVSwitchCidr: 10.80.4.0/22
      podVSwitchCidr: 10.80.64.0/19
      plannedMaxNodes: 60
      plannedPeakPods: 2730
  connectivity:
    onPremisesCidr: 10.200.0.0/16
    egressViaNatGateway: true
    podAndNodeSnat: true
  controls:
    requireRbac: true
    networkPolicyMode: terway-shared-eni
    ipExhaustionAlertThresholdPercent: 20
  owner: platform-team
~~~

The two AZ names in the YAML are **logical variables**; during deployment, obtain **actual** AZ/vSwitch IDs supported by the Region. `plannedMaxNodes`, `plannedPeakPods`, and alert thresholds are assumptions to validate through load tests and IP usage tracking.

### 18.1. Pre-Creation Design Checklist

- [ ] Chosen **Region** based on services, latency, data regulations, and budget.
- [ ] Chosen **VPC** and checked all networks currently/planned to connect via CEN/VPN/peering.
- [ ] Chosen **Terway or Flannel** based on NetworkPolicy, EIP, IPv6, and scaling requirements.
- [ ] Node vSwitches reside in **correct AZs**, have non-overlapping CIDRs, and have available IPs.
- [ ] If Terway, provisioned **matching pod vSwitches in each AZ**, sized even for failover scenarios.
- [ ] If Flannel, **Container CIDR** does not overlap VPC or Service CIDR.
- [ ] Service CIDR does not overlap VPC/Pod/reachable external networks.
- [ ] Calculated **max nodes, max pods/node, surge/headroom, ENI quotas, and route quotas**.
- [ ] Estimated Service count (including system Services) and namespace/workload quotas.
- [ ] Designed **NAT/SNAT**, private endpoints, DNS, and Ingress matching the CNI.
- [ ] Configured SGs, appropriate NetworkPolicies, RBAC, and least-privilege RAM.
- [ ] Reviewed how IPs can be expanded and which parameters require **cluster migration** to change.
- [ ] Assigned owner, change record, test plan, budget, and capacity review schedule.

## 19. Configuration Steps in the ACK Console

This is a **descriptive** guide, not creating real resources. Screen names and options vary by console version:

1. Go to **Virtual Private Cloud (VPC)**, create/select the VPC and node vSwitches across approved AZs.
2. If choosing **Terway**, create **pod vSwitches** in the same AZs with sufficient address space; confirm they do not overlap node vSwitches or Service CIDR.
3. Open **Container Service for Kubernetes (ACK) → Clusters → Create**, choose **ACK Managed Cluster** (and the target edition).
4. Select Region/VPC, vSwitches, security group/initial node pool, and verify available IPs.
5. Under Network, select **Terway** or **Flannel**; for Terway select pod vSwitches per AZ, for Flannel enter **Container CIDR** and **Number of Pods per Node**.
6. Enter the allocated **Service CIDR**. If enabling IPv6 dual-stack, check IPv6 pools and Terway support as well.
7. Choose how to create/configure **NAT Gateway** or Internet access integration. If reusing an existing NAT, ensure node/pod vSwitches are included in SNAT policies.
8. Review details before confirmation: **VPC CIDR, CNI, Container CIDR, Service CIDR, AZs, quotas, and cost**.
9. Create the cluster and node pools; wait for system components, CNI, and DNS to reach Running/Ready.
10. Verify actual addresses and traffic per Sections 20–21. **Do not** treat cluster Running status as proof that all Pods have IPs or Internet access.

### 19.1. Settings Not to Change After the Cluster Is Running

- **CNI network plugin** cannot be switched directly.
- **Flannel Container CIDR** and per-node Pod limit chosen at creation have strict modification restrictions.
- **Service CIDR** cannot be edited directly after creation.
- **Terway pod vSwitch pool** can be expanded conditionally; existing ENIs do not automatically switch subnets.

If immutable parameters were misconfigured, build a **plan to create a new cluster + migrate apps + test cutover** rather than hand-editing system networking tables.

## 20. Lab Exercise: Inspecting Pod and Service Addresses with kubectl

**Objective:** create a Deployment and Service in a **lab namespace** of an authorized cluster, confirm the ClusterIP belongs to Service CIDR, Pod IPs belong to the Terway/Flannel pool, and apps communicate via DNS.

**Prerequisites:** working sandbox ACK cluster, `kubectl` with kubeconfig and namespace RBAC, valid image pull path, do not install test workloads into production.

### 20.1. Observe Networking Before Deployment

~~~bash
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get svc -A -o wide
kubectl get endpointslices -A

# Cross-check total Pods per node and inspect events if scheduling fails.
kubectl describe node <node-name>
kubectl get events -A --sort-by=.lastTimestamp
~~~

Replace `<node-name>` with a real node name. Do not post kubeconfigs, tokens, or private keys in public tickets.

### 20.2. Sample Deployment and ClusterIP Service

Save the following into a manifest file in your **own managed lab environment**; this lesson creates no extra files in the workspace:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ack-net-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: ack-net-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: ack-net-lab
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 80
~~~

**Lab note:** public Nginx images may fail to pull if the cluster lacks egress or registry policies; in production use digest-pinned approved images from a same-region ACR/private mirror. This is just an HTTP test app.

### 20.3. Verify Results

~~~bash
kubectl apply -f ack-net-lab.yaml

kubectl -n ack-net-lab get deployments,pods,svc -o wide
kubectl -n ack-net-lab get endpointslices
kubectl -n ack-net-lab rollout status deployment/catalog

# Run a temporary test pod in sandbox; requires image pull and RBAC permission.
kubectl -n ack-net-lab run netcheck \
  --rm -it --restart=Never --image=busybox:1.36 -- sh

# Inside the netcheck pod shell:
nslookup catalog.ack-net-lab.svc.cluster.local
wget -qO- http://catalog.ack-net-lab.svc.cluster.local/
~~~

**Expected results:**

- Deployment reaches **3 Ready replicas**, each with a Pod IP.
- Service `catalog` gets a **ClusterIP** within the cluster's Service CIDR, distinct from any Pod IP.
- With **Terway**, Pod IPs belong to a **pod vSwitch** in the VPC matching each node's AZ.
- With **Flannel**, Pod IPs belong to the **logical Container CIDR**, not a VPC vSwitch.
- Service DNS resolves and HTTP requests return a response from a Ready backend.

If Nginx is not Ready, EndpointSlice may lack backends and Service requests will fail; that failure alone is **insufficient** to conclude CIDR overlap.

### 20.4. Clean Up the Lab

After recording outputs, if the namespace contains **only** the lesson's sandbox resources, delete it via approved procedures:

~~~bash
# Only in a lab cluster; never run on namespaces with other teams' workloads.
kubectl delete namespace ack-net-lab
~~~

Record IP allocation tables/counts before and after; confirm no leftover demo Pods or unintended LoadBalancer/EIP charges remain.

## 21. Design Exercise: Terway and Flannel for the Same Workload

Suppose a system needs:

- 80 nodes at normal load, scaling up to **120 nodes**.
- Up to **35 Pods** per node including system/DaemonSet Pods.
- **30%** additional Pod capacity for upgrades.
- Two AZs (planning to add a third AZ in the future).
- Roughly **500 Kubernetes Services**, projected to reach 900.
- Connectivity to private RDS, OSS/ACR, and on-prem IDC `10.200.0.0/16`.

**Terway design:**

1. Use VPC `10.80.0.0/16`; assign non-overlapping node vSwitches and pod vSwitches per AZ.
2. Compute **5,460 Pod IPs** total from Section 10; for single-AZ loss, recalculate single-AZ demand if the app must recover there.
3. Choose **`/19` Pod vSwitches per AZ** in the example; verify actual IP usage and room for the third AZ.
4. Choose ECS instance types with enough ENI/private IP quota for 35 Pods/node; do not check only `CPU/RAM`.
5. Choose Service CIDR `172.30.0.0/20` non-overlapping with IDC/VPC/Pods.
6. Check NAT SNAT for both **node and pod vSwitches**, plus SGs/DB whitelists based on real source IPs.

**Flannel design:**

1. Use VPC `10.90.0.0/16` and Container CIDR `172.28.0.0/16`.
2. Choose an appropriate Number of Pods per Node: **64** is a candidate for max 35 Pods/node with margin, though not automatically optimal.
3. Calculate **node subnet** count from Container CIDR, required VPC routes, and cluster limits.
4. Choose Service CIDR `172.29.0.0/20`.
5. Check NAT SNAT for **node vSwitches**—do not confuse with Terway pod vSwitches.
6. Document explicitly: increasing Container CIDR or switching CNI requires planning a cluster migration.

**Exercise conclusion:** both choices can handle the 120-node demo **if real quotas suffice**, yet differ in Pod source IPs, NetworkPolicy, IPv6, egress path, expansion mechanics, and operations.

## 22. ACK Network Acceptance Test Matrix

| ID | Test | Expected result |
| --- | --- | --- |
| N01 | `kubectl get nodes -o wide` | Node IPs belong to node vSwitches in the right AZs |
| N02 | `kubectl get pods -A -o wide` on Terway | Pod IPs belong to VPC pod vSwitches matching AZs |
| N03 | Pod IPs on Flannel | Pod IPs fall within Container CIDR, nodes have matching routes |
| N04 | `kubectl get svc -A` | ClusterIPs fall within Service CIDR, no overlap with Pods/nodes |
| N05 | Pod A calls Service DNS | CoreDNS resolves and traffic reaches Ready endpoints |
| N06 | Pod calls RDS private endpoint | Routes/SG/DB whitelist valid; TLS/auth work |
| N07 | Pod calls allowed Internet service | SNAT via CNI-appropriate node/pod ranges; no timeout |
| N08 | Scale Deployment to add Pods | New Pods receive IPs, become Ready, no IP exhaustion |
| N09 | Scale node pool/add AZ | Nodes and Pods receive IPs from new AZ pools |
| N10 | Lose one node in sandbox | Replicas reschedule to another node, sufficient Pod IPs remain |
| N11 | Allow/deny NetworkPolicy in Terway | Enforced accurately by labels/ports without unintentionally blocking DNS |
| N12 | Internet client calls ClusterIP directly | **Not** reachable by design; use ALB/Ingress |
| N13 | Pod hits image pull error | Check DNS/NAT/ACR before blaming CNI/IPs |
| N14 | Add Terway pod vSwitch | **New ENIs/Pods** receive IPs from expanded pool; old ENIs unchanged |
| N15 | Check CIDR conflicts with IDC | No overlapping routes, bidirectional connectivity per policy |

**Note:** these are acceptance criteria, not measurements taken on a live cloud. Only run destructive, failover, or strict NetworkPolicy tests in approved sandbox/staging environments.

## 23. Troubleshooting: Pod Pending, ContainerCreating, and Unreachable Services

### 23.1. Symptom and Cause Table

| Symptom | Causes to check | Investigation direction |
| --- | --- | --- |
| Pod **Pending** | Insufficient CPU/RAM, affinity/taint mismatch, pod quota | `kubectl describe pod`, `kubectl get events`; not yet proof of an IP error |
| Pod stuck **ContainerCreating** on Terway | Pod vSwitch out of available IPs, ENI private IP quota, or API error | `kubectl describe pod`, Terway logs, VPC available IPs |
| `InvalidVSwitchId.IpNotEnough` | vSwitch lacks free addresses | Expand IP pool via pod vSwitch/secondary CIDR in same AZ |
| One AZ cannot assign Pod IPs | Missing pod vSwitch in that AZ or subnet exhausted | Compare node AZ and Terway vSwitch mapping |
| Added pod vSwitch but Pods still use old subnet | Existing ENIs retain prior subnet | Check new ENIs, controlled node rollout/replacement per guide |
| Flannel Pods cannot talk across nodes | Missing/conflicting VPC route or route limit | Check Flannel/CCM, VPC route table; do not edit routes arbitrarily |
| Pod calling ClusterIP times out | Service lacks Ready endpoints, kube-proxy/datapath, blocking policy | `get svc,endpointslices,pods`, network policies |
| Service DNS fails to resolve | CoreDNS failure, egress policy blocking UDP/TCP 53, or search domain | Check CoreDNS, `nslookup`, DNS config |
| Pod calling RDS gets 403/timeout | SG/DB whitelist missing pod/node CIDR or route | Identify actual source IP, routes, and policies |
| Pod cannot reach Internet | NAT SNAT omits new pod vSwitch (Terway) or node vSwitch (Flannel) | NAT Console, EIP, routes, DNS, policies |
| ALB Ingress fails to route to backend | ALB controller CNI/mode, wrong Service type, or EndpointSlice | Compare Terway/Flannel, Service target, listener logs |
| CIDR overlaps with VPN/IDC | Conflicting routes, traffic misrouted | Audit IPAM and bidirectional routes; plan renumbering |

### 23.2. Layered Diagnostic Runbook

1. **Pinpoint scope**: Pod, namespace, node, AZ, cluster ID, UTC timestamp, and failing request; distinguish new Pod creation from an already-Running Pod losing connectivity.
2. **Check scheduler**: `kubectl describe pod -n <ns> <pod>`; if Pending due to insufficient CPU/memory/taints, fix that root cause first.
3. **Check CNI**: Terway or Flannel, add-on version, and DaemonSet Pods; inspect `FailedCreatePodSandBox`/IP allocation events if present.
4. **Check subnets/IPs**: VPC Console → vSwitches → available IPs, broken down by AZ and node/pod pool. For Terway, inspect ENI quota/secondary IPs.
5. **Check routes**: VPC route table and CEN/VPN/peering routes; for Flannel check CCM-managed routes without ad-hoc edits during incidents lacking a change plan.
6. **Check Service**: `kubectl get svc/endpointslices`, labels/selectors, readiness, targetPort, policies.
7. **Check DNS**: CoreDNS Ready, `nslookup` with right namespace/domain, DNS port 53 not blocked.
8. **Check security**: SG, NACL, NetworkPolicy, RDS whitelist, actual source IP, source NAT.
9. **Check egress**: NAT SNAT covering right CNI and new vSwitches, EIP/bandwidth, ACR/image registry, and private endpoints.
10. **Controlled recovery**: apply the smallest fix (pool, rule, route, DNS, workload), re-measure Pod startup/HTTP/TCP, record root cause, and avoid deleting clusters without a plan.

### 23.3. Safe Information-Gathering Commands

~~~bash
kubectl -n ack-net-lab describe pod <pod-name>
kubectl -n ack-net-lab get events --sort-by=.lastTimestamp
kubectl -n ack-net-lab get svc catalog -o yaml
kubectl -n ack-net-lab get endpointslices -o wide
kubectl get nodes -L topology.kubernetes.io/zone -o wide

# Networking components; Deployment/DaemonSet names depend on ACK version.
kubectl -n kube-system get pods -o wide
kubectl -n kube-system get daemonsets
~~~

For Terway, inspect logs of the Terway Pod on the affected node and IP allocation error codes. Never delete the entire Terway DaemonSet or edit system ConfigMaps impulsively, as doing so can cause cluster-wide network outages.

## 24. Observing IP Capacity, Performance, and Cost

### 24.1. What Should Be Measured?

| Subject | Metric | When to alert |
| --- | --- | --- |
| VPC node vSwitch | Available IP addresses/node IP usage | Drops below headroom needed for autoscaling and upgrades |
| Terway pod vSwitch | Available Pod IP pool, allocated ENIs and private IPs | Trending toward exhaustion before peak scaling |
| ECS worker | ENI quota, max Pods, CPU, memory | Pods hit quota even while VPC still has IPs |
| Flannel | Allocated Container CIDR, route entries/VPC quota | Nearing subnet/node slot limits or route quota |
| Service CIDR | ClusterIP Service count, Service quota | Approaching capacity, unable to create Services |
| Kubernetes | Pending/ContainerCreating Pods, FailedCreatePodSandBox | Sudden spike lasting beyond SLO |
| DNS/CoreDNS | Error rate, latency, request load | Service discovery slow or failing |
| NAT/EIP | SNAT coverage, connections, bandwidth, cost | Pods start but cannot egress |
| Security/routes | Changes to SGs, routes, vSwitches, CNI config | Unapproved change or cross-region routing fault |

Example threshold: alert when a Pod vSwitch has **under 20% free addresses**, while also comparing against **IPs needed for the largest autoscaling wave**. On an 8,192-IP subnet, 20% is plenty; on a small subnet of a few hundred IPs, 20% might not cover one rollout. Better yet, track **time to exhaustion** based on Pod IP growth rate and peak-hour forecasts.

### 24.2. Cost Implications

- VPCs, vSwitches, and CIDRs are logical network resources; major costs come from **ECS nodes, EIPs, NAT Gateways, ALB/NLB, cross-zone/cross-region data transfer, logs**, and paid add-ons.
- Terway can increase demand for **VPC addresses and ENIs**, though private IPs are not individually billed like EIPs.
- Flannel reduces VPC IP usage per Pod, yet routing/quota limits and reduced network control can raise operational overhead.
- Expanding pod vSwitches does not automatically raise your bill for unused IPs; **additional Pods/ECSs, NAT traffic, and cloud LBs** are the cost drivers to forecast.
- When running across multiple AZs, factor in inter-AZ data transfer per product rules alongside single-AZ recovery capacity.

Tag resources with `environment`, `cluster`, `owner`, `cost-center`; monitor ECS/EIP/NAT/LB/CloudMonitor/SLS bills and store network blueprints alongside budgets. Do not pick overly tiny CIDRs just to "save" when it yields no real savings.

## 25. Case Study: Online Store with Three AZs and IDC

**Hypothetical scenario:** a retail company in Vietnam runs Spring Boot APIs and a frontend in an ACK Managed Cluster. Resources reside in an Alibaba Cloud Region meeting data residency requirements with three supported AZs. The company has private RDS, Redis, OSS/ACR, and an IDC at `10.200.0.0/16` connected via CEN/VPN. Expecting hundreds of worker nodes over three years, needing NetworkPolicy and possible IPv6 expansion.

**Choice:** choose **Terway** over Flannel because of VPC Pod IPs, NetworkPolicy in supported mode, pod vSwitch expansion capability, and network integration needs.

### 25.1. Illustrative IPAM

| Component | AZ | CIDR | Explanation |
| --- | --- | --- | --- |
| Production VPC | Region | `10.100.0.0/16` | Non-overlapping with IDC `10.200.0.0/16` |
| Node vSwitch A | A | `10.100.0.0/22` | Node IP pool A |
| Node vSwitch B | B | `10.100.4.0/22` | Node IP pool B |
| Node vSwitch C | C | `10.100.8.0/22` | Node IP pool C |
| Pod vSwitch A | A | `10.100.32.0/19` | Terway Pod IP pool A |
| Pod vSwitch B | B | `10.100.64.0/19` | Terway Pod IP pool B |
| Pod vSwitch C | C | `10.100.96.0/19` | Terway Pod IP pool C |
| Service CIDR | Cluster | `172.27.0.0/20` | Virtual IPs, not a VPC subnet |
| IDC | On-prem | `10.200.0.0/16` | Routed via CEN/VPN as needed |

Subnets within one VPC do not overlap. Even with remaining space in the `/16` VPC, reserve contiguous blocks for other departments/products and avoid fragmentation.

### 25.2. Application Traffic Path

~~~mermaid
flowchart TB
    USER["Shoppers"] --> ALB["ALB HTTPS / ACK Ingress"]
    ALB --> SVC["shop-api Service ClusterIP"]
    SVC --> PA["Pod shop-api AZ-A"]
    SVC --> PB["Pod shop-api AZ-B"]
    SVC --> PC["Pod shop-api AZ-C"]
    PA --> DB["Private RDS / Redis"]
    PB --> DB
    PC --> DB
    PA --> NAT["NAT Gateway (if Internet needed)"]
    PB --> NAT
    PC --> NAT
    PA --> IDC["IDC via CEN/VPN (private path)"]
    PB --> IDC
    PC --> IDC
~~~

Traffic to RDS/IDC travels over **controlled private routing**; NAT is used only for Internet egress when required. The real blueprint must verify return routes from IDC back to Pod IPs/VPC, SGs/NACLs, and target service whitelists. Isolate **NetworkPolicies** by namespace and app, without treating them as replacements for RBAC or TLS.

### 25.3. Decisions Requiring Acceptance Sign-Off

1. Confirm VPC/IDC CIDRs do not overlap, CEN/VPN routes are scoped properly, and Service CIDR is never advertised as a real VPC network.
2. Select shared ENI mode if NetworkPolicy is required and verify version eligibility.
3. Place node vSwitches and pod vSwitches in the **same AZ** at every AZ; track used/free IPs independently.
4. Pick ECS instance families with sufficient ENI quotas, then load-test to validate pods/node and autoscaling headroom.
5. Ensure NAT SNAT covers all node+pod pools; pull images via ACR/private endpoints where supported.
6. Use Service DNS/Ingress, never hardcode Pod IPs; verify replicas stay Ready across node replacements.
7. Rehearse scale-out and single-AZ failure **in staging or an approved drill**, measuring RTO/SLO.
8. Save the network blueprint, configure IP exhaustion alerts, and review capacity ahead of each growth campaign.

**Trade-off:** Terway consumes more VPC IPs/ENIs, yet delivers the granular network controls required. Size subnets generously and do not mistake theoretical address counts for actual ECS instance capacity.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Pod IPs always lie inside the VPC CIDR." | False for Flannel | Check CNI: Terway uses VPC, Flannel uses Container CIDR |
| "Service IP is an ENI IP." | Wrong address pool sizing | ClusterIP is a VIP from Service CIDR |
| "If the VPC has free IPs, Pods will always start." | One AZ's pod vSwitch/ENI quota may be exhausted | Check each vSwitch/AZ and ECS limits |
| Sizing CIDRs only for current load | Rollouts/scale-out exhaust IPs | Include surge, growth, and AZ failover in sizing |
| Terway pod vSwitch in a different AZ than nodes | ENIs/Pods fail to provision | Match pod vSwitch AZ to node AZ |
| Flannel Pod CIDR overlaps VPC | Routing failure/cluster creation error | Allocate an independent Container CIDR |
| Service CIDR overlaps reachable IDC | ClusterIP routes conflict with external network | Pick Service CIDR non-overlapping with reachable networks |
| Assuming Flannel uses VXLAN by default | Wrong path assumptions and route errors | Learn ACK Flannel VPC route mode |
| Assuming adding a pod vSwitch moves old ENI IPs | Pods stay on the old subnet | Wait for new ENIs/controlled node rollout |
| Enabling NAT only for Terway node vSwitch | Pods fail to egress | Add Pod vSwitch to appropriate SNAT |
| Raising kubelet maxPods above ENI quota | Pods fail IP allocation | Match instance type/real ENI capacity |
| Giving ClusterIP to Internet clients | Unreachable | Use ALB/Ingress/LoadBalancer |
| Applying NetworkPolicy on Flannel thinking traffic is blocked | May have zero effect | Choose a CNI supporting NetworkPolicy and test |
| Not distinguishing Pending vs. ContainerCreating | Misdiagnosing CPU shortage as IP exhaustion | Inspect scheduler/events/CNI logs by layer |
| Forgetting system Services | Service CIDR exhaustion later | Plan max Services and quotas |
| Drawing two AZs on diagrams without spreading Pods | Single-AZ outage stops the service | Use topology spread/replicas/capacity and drills |

## 27. Self-Check Questions

**1. Are VPC CIDR, Pod CIDR, and Service CIDR always three independent ranges?** No. With **Terway**, Pod IPs come from pod vSwitches inside the VPC; **Service CIDR** is independent. With **Flannel**, Container/Pod CIDR is independent from both VPC and Service CIDR.

**2. How many vSwitch groups are needed for a two-AZ Terway cluster?** You need node vSwitches and pod vSwitches in **the exact selected AZs** with sufficient capacity; exact vSwitch count per AZ depends on topology/edition.

**3. Why is `/19` larger than `/24`?** A smaller prefix represents a larger address space: `/19` holds 8,192 theoretical addresses, `/24` holds 256.

**4. A new Pod gets no IP while the VPC still has IPs in another AZ—why does it fail?** Because Pods/ENIs are allocated within a specific AZ/vSwitch and ECS instance limits; another AZ's pool cannot automatically supply IPs across zones.

**5. Can ClusterIP be used directly by Internet frontends?** No. ClusterIP is a cluster-internal service address; use ALB/Ingress or LoadBalancer per configuration.

**6. Why does Terway scaling also depend on ENIs?** Pods consume IPs from ENI/private IPv4 pools; each ECS instance family limits ENI count and IPs per ENI.

**7. If Flannel Container CIDR is too small, can adding a vSwitch immediately expand it?** No. Adding node vSwitches does not enlarge the fixed logical Container CIDR; a new cluster may be needed.

**8. Why don't Service CIDRs have to differ between two isolated clusters?** Because ClusterIPs are virtual networks **local to each cluster**. Still, maintain multi-cluster IPAM to avoid confusion and conflicts with real reachable networks.

**9. Why might a Terway Pod lack Internet access despite having a VPC IP?** The Pod only has a private IP; it needs egress SNAT/routes or appropriate endpoints and permissions.

**10. Does adding a new Pod vSwitch automatically move existing Pods to new IPs?** No. Existing ENIs typically keep their old vSwitch; new settings take effect when new ENIs are created.

**11. If HPA scales replicas and many Pods stay Pending, does that mean IP exhaustion?** Not necessarily. It could be insufficient CPU/RAM, affinity, taints, or quotas; read Events.

**12. Can Terway replace Flannel after a cluster is already running?** Not via a direct setting toggle; design a new cluster and migrate when switching CNIs.

## 28. Official Alibaba Cloud and Kubernetes Documentation

Review current documentation for your edition/Region/ACK version before creating production clusters. Features such as static Pod IPs, IPv6, and NetworkPolicy vary by Terway mode, node pool, and version:

1. [Alibaba Cloud – Plan your ACK managed cluster network](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-cluster-network-planning): VPC, node/pod vSwitch, Container CIDR, Service CIDR, Terway/Flannel, and multi-VPC.
2. [ACK – Terway vs. Flannel CNI plugins](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/comparison-between-terway-and-flannel): Pod IP source, node quotas, networking features/NetworkPolicy.
3. [ACK Managed Cluster – Parameters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/description-of-configuration-items-for-ack-managed-clusters): network parameters at creation, immutable fields.
4. [ACK – Work with Terway](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-terway): ENI modes, pod vSwitches, DataPath, and network security.
5. [ACK – Work with Flannel](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-flannel): Pod subnet routing via VPC route table and limits.
6. [ACK – Adjust available pods per node](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/adjusting-the-number-of-node-pods): ENI formula and Number of Pods per Node.
7. [ACK – Add a pod vSwitch for Terway](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/increase-pod-vswitches-in-a-terway-cluster): expanding Pod IP pools, same-AZ rule, existing ENIs.
8. [ACK – Expand with a VPC secondary CIDR](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/add-a-vswitch-to-a-cluster-based-on-a-secondary-cidr-block): adding subnets and legacy cluster compatibility.
9. [ACK – Enable Internet access for an existing cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-an-existing-ack-cluster-to-access-the-internet): SNAT for node and Pod vSwitches by CNI.
10. [ACK – Configure a Pod to access an external network](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-a-pod-to-access-an-external-network): egress traffic and EIPs.
11. [ACK – Use NetworkPolicy](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-network-policies): Pod networking controls in supported modes.
12. [ACK – Configure PodNetworking](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-a-static-ip-address-a-separate-vswitch-and-a-separate-security-group-for-each-pod): static Pod IPs and pod-level vSwitches/SGs.
13. [ACK – Configure per-node Terway network settings](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-network-settings-for-individual-nodes-in-a-terway-cluster): per-node vSwitch/SG customization.
14. [ACK – Container networking FAQs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-container-networks): IP exhaustion, routing, and DNS troubleshooting.
15. [Kubernetes – Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP/NodePort/LoadBalancer/ExternalName and discovery.
16. [Kubernetes – DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): service DNS, Pod DNS, namespaces, and cluster domain.

**Summary:** ACK network planning is more than picking three "different" CIDRs. **Terway uses real VPC Pod IPs via vSwitches/ENIs; Flannel uses a separate Container CIDR with per-node routes; Service ClusterIP is a cluster-internal VIP**. A durable design must account for **node/Pod/Service capacity, AZs, route and ENI quotas, NAT/SNAT, security, hybrid connectivity, post-creation change limits, and recovery testing** before creating the cluster.
