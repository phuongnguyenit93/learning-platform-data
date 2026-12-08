# Choosing Container Networking with Terway or Flannel on Alibaba Cloud ACK

## 1. Context and Learning Objectives

When migrating a Java/Spring Boot system from traditional ECS to Alibaba Cloud's **Container Service for Kubernetes (ACK)**, architects must decide not only node counts, CPU, and memory, but also the **Pod networking model**. This decision governs IP address allocation, VPC traffic flow, security policy enforcement, load balancing, scaling limits, and integration with RDS, OSS, or on-premises networks.

ACK provides two common Container Network Interface (**CNI**) options for **ACK managed clusters**:

- **Terway:** A CNI developed by Alibaba Cloud that integrates ECS **Elastic Network Interfaces (ENIs)** and VPC IP addresses for Pods. Built for high performance, IP management, and granular network control.
- **Flannel:** An open-source CNI integrated by ACK using a **VPC routing** model for a separate Pod CIDR, convenient for small clusters and simple connectivity needs.

**Critical decision:** In ACK, **you cannot directly switch a cluster's CNI plugin after creation**. Moving from Flannel to Terway or vice versa generally requires creating a **new cluster** and migrating workloads and data according to plan. Therefore, CNI selection must happen **before** deploying production.

This lesson sits in the **ACK Container Platform** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. It connects VPC, vSwitch, ECS, RAM, OSS, and database knowledge with operating highly available, observable, and cost-controlled container platforms.

After this lesson, learners can:

1. Explain **Pod network, Node network, Service CIDR, CNI, ENI, and VPC routes**.
2. Compare Terway and Flannel across IPAM, data path, security, scalability, and ALB integration.
3. Distinguish **Terway shared ENI**, **exclusive ENI**, **Trunk ENI**, and **DataPath V2**.
4. Identify when **Kubernetes NetworkPolicy** is actually enforced.
5. Plan VPCs/vSwitches/CIDRs with enough addresses for scale-out without overlapping other systems.
6. Select a CNI for a Spring Boot application connecting to RDS/OSS, verify connectivity, and troubleshoot Pods failing to receive IPs.
7. Design a migration plan when the initial plugin choice no longer fits.

## 2. Kubernetes Networking Concepts to Understand First

### 2.1. Nodes, Pods, and Container Network Interface

A **Node** is a machine running Kubernetes workloads; in ACK managed clusters, nodes are typically ECS instances managed by a node pool. A **Pod** holds one or more containers sharing a network namespace and Pod IP.

Kubernetes defines the networking contract: Pods must be able to communicate across the cluster, while the **CNI plugin** handles creating interfaces, assigning addresses, and programming forwarding paths.

An application with multiple Spring Boot Pods may have different addresses:

~~~text
ACK cluster:
  Node ecs-worker-a: 10.20.10.11
    Pod learning-api-1:  <pod-ip-1>
    Pod learning-api-2:  <pod-ip-2>

  Node ecs-worker-b: 10.20.20.12
    Pod learning-api-3:  <pod-ip-3>
~~~

How `<pod-ip-n>` is allocated and whether it belongs to the VPC or a virtual Pod range is the core difference between Terway and Flannel.

### 2.2. Service IP Is Not Pod IP

- **Pod IP:** Address of a specific Pod; can change when the Pod is replaced.
- **ClusterIP:** Stable virtual IP of a **Kubernetes Service** used to distribute traffic to selector-matched Pods.
- **Node IP:** Network address of the ECS/worker node.
- **Ingress / load balancer endpoint:** HTTP(S) or TCP entrypoint from outside or other applications.

Example:

~~~text
learning-api.learning.svc.cluster.local
        |
        v
ClusterIP: 172.21.0.30:80
        |
        +--> Pod A: <pod-ip-a>:8080
        +--> Pod B: <pod-ip-b>:8080
~~~

**Do not hardcode Pod IPs in Spring Boot applications.** Call via Kubernetes Service DNS for in-cluster service discovery. Depending on Service/Ingress type and CNI, traffic from an external load balancer to backends may traverse NodePort or reach Pods directly.

### 2.3. Three Permission Layers to Control

| Layer | Mechanism | Target |
| --- | --- | --- |
| Cloud network | VPC, route table, vSwitch, Security Group, NACL | ENI/node/Pod per CNI mode |
| Kubernetes network | NetworkPolicy when supported by CNI | Ingress/egress traffic between Pods/destinations |
| Cloud API & app permissions | RAM role, RRSA/workload identity when supported, RDS user, Spring Security | OSS/API access, DB, student data permissions |

**NetworkPolicy does not replace RAM**; a RAM role with OSS access does not automatically open network paths; a Security Group allowing TCP 3306 does not grant database login rights.

## 3. Terway Network Model: Pods Use VPC Addresses

### 3.1. How Does Terway Work?

**Terway** uses **ENI** resources and IP addresses assignable from **VPC vSwitches** for Pods. This direct integration provides a VPC-native path, avoiding a mandatory VXLAN tunnel layer between Pods.

~~~mermaid
flowchart LR
    subgraph VPC["Alibaba Cloud VPC 10.20.0.0/16"]
      subgraph A["Zone A"]
        NODEA["ECS Node A<br/>10.20.10.11"]
        PA["Pod Spring Boot A<br/>10.20.100.21"]
        PB["Pod Worker A<br/>10.20.100.22"]
        NODEA -. "ENI / Pod IP" .-> PA
        NODEA -. "ENI / Pod IP" .-> PB
      end
      subgraph B["Zone B"]
        NODEB["ECS Node B<br/>10.20.20.12"]
        PC["Pod Spring Boot B<br/>10.20.104.33"]
        NODEB -. "ENI / Pod IP" .-> PC
      end
      PA <-->|"VPC-native routing"| PC
      PB --> DB[("RDS private address")]
    end
~~~

The diagram is logical. Exact IPs are assigned from vSwitches/pools, with no guarantee a Pod gets these exact sample IPs. Node and Pod subnets must be planned according to region/cluster conditions.

**Practical consequence:** in applicable VPC access scenarios, Pods can preserve their **Pod source IP**, helping logs and allowlists distinguish workloads better than SNATing to node IP. Still, allowing RDS/OSS access requires checking network paths, Security Groups, DNS, and IAM.

### 3.2. Shared ENI: Multiple Pods Share One ENI

In **shared ENI mode**, multiple Pods share a Terway-managed ENI, each receiving its own dedicated IP. The goal is **high Pod density** and efficient ENI utilization.

Characteristics:

- Typically suitable for **general microservices**, Spring Boot APIs, workers, and multi-replica apps.
- Assignable Pod count depends on attachable ENIs, private IPs per ENI, free vSwitch IPs, and node/cluster limits.
- Supports **Kubernetes NetworkPolicy** when the feature is enabled and compatible with CNI/OS versions.
- Can use **DataPath V2** with eBPF to optimize data forwarding paths under supported conditions.
- Enabling **Trunk ENI** enables granular Pod networking features such as fixed IPs, dedicated vSwitches, and dedicated Security Groups per supported workflow.

**Do not confuse "Pods share ENI" with "Pods share IP":** each Pod still needs its own address; the shared ENI is the node-level network interface.

### 3.3. Exclusive ENI: One Pod Gets Its Own ENI

In **exclusive ENI mode**, each Pod uses a dedicated ENI. This architecture reduces forwarding overhead and suits workloads with special throughput/latency requirements.

Trade-offs:

- Maximum Pods per node is tightly constrained by the number of ENIs allowed on the ECS instance type.
- Consumes more ENI and IP resources per Pod.
- Prioritizes performance and ENI-level network isolation over maximum Pod density.
- According to Terway documentation updated **30/10/2026**, **exclusive ENI mode does not support Kubernetes NetworkPolicy**; design controls using Security Groups/ENIs and other layers.

**Do not conclude "picking Terway means every Pod supports NetworkPolicy."** It depends on **shared ENI and having the NetworkPolicy option enabled**, not just the plugin name.

### 3.4. Trunk ENI and Pod Networking Policy

**Trunk ENI** is an extended mechanism for managing Pod network interfaces on nodes per product capabilities. With Terway shared ENI, it can allow workloads to:

- Receive a **fixed Pod IP** in supported scenarios.
- Use a **Pod-specific vSwitch**.
- Use a **Pod-specific Security Group**.
- Differentiate network requirements across APIs, batch jobs, and sensitive-data systems.

2026 Terway docs state that newly created **ACK managed clusters running Kubernetes 1.31 or later** may enable Trunk ENI automatically per current rules. However, **instance type/region, network mode, quotas, and node pool configuration** must still be verified.

Do not manually edit Terway-managed ENIs in the ECS console to "free IPs": changes outside the plugin's orchestration can break Pod connectivity or cause Pod creation failures.

### 3.5. DataPath V2 and eBPF

**DataPath V2** is an acceleration option in **Terway shared ENI** under supported conditions. It uses eBPF to optimize certain Pod/Service traffic flows, shortening traversal through the node networking stack compared to legacy mechanisms.

Potential benefits:

- Lower forwarding overhead between Pods/Services.
- Improved TCP request/response, UDP packets per second, latency, or bandwidth for suitable workloads.
- eBPF-based NetworkPolicy enforcement on corresponding versions.

However, verify:

- **Terway** version, kernel, and ECS instance type.
- DataPath V2 support on the current **node pool**.
- eBPF connection-tracking maps and **LRU** eviction behavior under overload.
- Measured API p95/p99, packet drops, and connection errors under real load.

**Do not treat published benchmarks of one ECS family as an SLA for every cluster.** Latency depends on vCPU, ENI capability, network, connection count, service mesh, TLS, and the application itself.

### 3.6. Newer Versions: Mode Selectable Per Node Pool

Terway docs updated 30/10/2026 note that **since Terway v1.11.0, ENI mode can be chosen per node pool rather than only cluster-wide**.

This means choosing Terway at the cluster level **does not force** every node pool to share the exact same ENI mode on supported versions. Even so, **the cluster's CNI plugin still cannot be switched from Terway to Flannel after creation**. Before configuring, confirm component versions and constraints across managed/dedicated/virtual-node scenarios.

## 4. Flannel Network Model in ACK: Pod CIDR and VPC Routes

### 4.1. How It Works

**Flannel** is a simpler CNI; Alibaba Cloud's integrated version for **ACK managed clusters** uses **VPC routing** mode to forward Pod traffic via corresponding routes. Pods receive IPs from a **virtual container/Pod CIDR** declared at cluster creation, rather than directly from VPC vSwitches like Terway.

~~~mermaid
flowchart LR
    subgraph VPC["Alibaba Cloud VPC 10.20.0.0/16"]
      NODE1["ECS Node A<br/>10.20.10.11<br/>Pod subnet 172.20.1.0/24"]
      NODE2["ECS Node B<br/>10.20.20.12<br/>Pod subnet 172.20.2.0/24"]
      P1["Pod A: 172.20.1.10"] --> NODE1
      P2["Pod B: 172.20.2.15"] --> NODE2
      NODE1 <-->|"VPC route table forwarding"| NODE2
    end
~~~

**Terminology note:** open-source Flannel docs frequently discuss **VXLAN overlay**. However, **Flannel deployed by ACK for managed clusters uses VPC route mode**, so do not assume all ACK Flannel packets traverse VXLAN. Likewise, **ACK Edge** differs from ACK managed clusters; read the product-specific docs.

### 4.2. Advantages

- Simple configuration and learning curve when requirements are just Pod-to-Pod and Service connectivity.
- Does not allocate a new VPC IP address per Pod, reducing direct pressure on node vSwitch IP pools from Pod IP allocation.
- Fits small clusters or workloads that do not require per-Pod Security Groups/vSwitches.
- Supports Kubernetes Deployments, Services, CoreDNS, and Ingress within supported feature scope.

### 4.3. Key Limitations

- **Does not support Kubernetes NetworkPolicy** in ACK Flannel. Applying a NetworkPolicy YAML does not mean traffic will be blocked.
- **Does not support attaching dedicated Security Groups per Pod** as in Terway Pod networking.
- **Does not support static Pod IPs** per the current comparison table.
- **Does not support IPv4/IPv6 dual-stack** per the ACK managed cluster CNI comparison table.
- **VPC route limits apply:** node count and scalability are constrained by route entry quotas/cloud limits, not just available IPs.
- When Pods access certain VPC endpoints, **source IP may be SNATed to the node IP**, affecting RDS allowlists and IP-based workload attribution.
- ACK's CNI comparison docs note that with **ALB Ingress + Flannel**, backends only support **NodePort/LoadBalancer Services**, not **ClusterIP Services** along that integration path.

This is a **limitation of the CNI choice in ACK**, not a claim that Flannel apps cannot use ClusterIP Services inside Kubernetes. **Internal ClusterIP remains a core Kubernetes concept**; the specific restriction applies to ALB Ingress backends.

### 4.4. Pod CIDR Is Not an "Infinite" IP Range

For instance, choosing **172.20.0.0/16** provides 65,536 theoretical IPv4 addresses. However, actual deployable Pods also depend on:

- How the system allocates a **dedicated Pod CIDR per node**.
- The per-node Pod limit chosen at cluster creation.
- VPC route quotas and node count limits.
- Overlap with VPN, on-premises, other VPCs, or service networks.
- CPU, RAM, kubelet, and worker node resource limits.

**Do not treat /16 = 65,536 simultaneously runnable Pods** as a real capacity conclusion.

## 5. Comparing Terway and Flannel by Operational Requirements

| Criterion | Terway | Flannel on ACK managed cluster |
| --- | --- | --- |
| Pod IP model | VPC/vSwitch IPs via ENI | Virtual container CIDR IPs |
| Cross-node forwarding | VPC-native via ENI, avoiding mandatory overlay | VPC routing for Pod subnets |
| Pod source IP in VPC | Generally preserves Pod IP per real-source model | Cases exist where SNAT shifts to node IP |
| NetworkPolicy | **Shared ENI** supported if enabled; **exclusive ENI unsupported** | Not supported |
| Per-Pod SG/vSwitch | Supported per ENI/Trunk ENI/mode | Not directly supported |
| Static Pod IP | Supported in specific modes | Not supported |
| IPv4/IPv6 dual-stack | Available in supported configs | No per ACK comparison table |
| Multi-cluster Pod communication | Possible when routes/SGs/conditions align | Not listed as supported in comparison table |
| ALB Ingress integration | Can use direct Pod backend path when supported | Restricted to NodePort/LoadBalancer backends |
| IP constraints | vSwitch IPs, ENIs/IPs per ENI, quotas | Pod CIDR, per-node allocation, route table quota |
| Pod density | Shared ENI relatively high; exclusive ENI low | Per-node Pod CIDR and limits |
| Performance | Multiple optimizations; DataPath V2 in shared ENI | Simple, possible routing/SNAT overhead depending on flow |
| Operational complexity | Higher when configuring Pod vSwitches, policies, ENIs | Simpler in small clusters |
| Post-creation plugin change | Cannot switch directly | Cannot switch directly |

**Neither choice is "always faster and cheaper" in every situation.** Terway fits most production environments with strong security and network requirements; Flannel makes sense when architecture is simple and fits within the limits above.

## 6. Planning VPC, CIDRs, and Pod Counts Before Cluster Creation

### 6.1. Designing Address Spaces

Suppose the organization plans:

~~~text
VPC:                 10.20.0.0/16
Node vSwitch Zone A: 10.20.10.0/24
Node vSwitch Zone B: 10.20.20.0/24

If choosing Terway:
  Pod vSwitch Zone A: 10.20.100.0/22
  Pod vSwitch Zone B: 10.20.104.0/22

If choosing Flannel:
  Pod CIDR:           172.20.0.0/16
  Service CIDR:       172.21.0.0/20
~~~

This is a **comparative mock model**; you do not create Terway and Flannel simultaneously in one cluster. CIDRs must be checked against all other VPCs, CEN, VPNs, on-premises, and Kubernetes clusters the organization actually connects to.

Rules:

1. **Node vSwitches** must be in the right zones with enough IPs for ECS nodes, autoscaling, and companion resources.
2. **Terway Pod vSwitches** must have enough free IPs for Pods; prepare multiple vSwitches if load is large.
3. **Flannel Pod CIDR** needs sufficient addresses for per-node allocated Pod subnets.
4. **Service CIDR** must be separate and non-overlapping with Pod/VPC/on-premises ranges.
5. Check route propagation, VPC route limits, and other network access flows.
6. Key CIDRs and CNI generally **cannot be changed after cluster creation**; build growth headroom upfront.

Do not count only **current Pods**. Include temporary Pods created during rolling updates, scale-out, system pods, daemonsets, and Pods rescheduled when a zone fails.

### 6.2. Terway ENI-Based Capacity

In **shared ENI mode**, ECS-based Pod network limits relate to:

~~~text
Pod IP capacity / node (reference framework) =
  (Max ENIs supported by instance - 1)
  × (Max private IPs per ENI)
~~~

This is the reference formula noted in ACK docs for **container-network Pods** in shared ENI. Actual outcomes also depend on:

- Quotas and actual **ENI attachment capability** of the instance type.
- Free IPs in the **Pod vSwitch**.
- Kubelet/node pool **max pods / node** limits.
- IPs/ENIs reserved or consumed by other components.
- Special features like trunk, exclusive ENI, or node pool limits.

**Hypothetical example:** a node type supports 4 ENIs and 10 IPs/ENI. The formula yields **(4 − 1) × 10 = 30 Pod IPs** at the ENI layer. Do not conclude the node is guaranteed to run 30 Pods: kubelet, daemonsets, CPU/RAM resources, and quotas may cap it lower.

With **exclusive ENI**, each Pod needs its own ENI; do not apply the shared ENI formula to estimate density for that mode.

### 6.3. Flannel Route and Pod CIDR Capacity

Flannel splits Pod CIDR across nodes. Scaling a node pool creates additional managed routes in the VPC. Therefore:

- Check **max nodes** per VPC route table/ACK quotas.
- Set **Pod CIDR per node** at cluster creation time.
- Project node counts during scale-out and rolling upgrades.
- Ensure Pod CIDR does not collide with hybrid networks.
- Do not assume plenty of IPs in Container CIDR means unlimited nodes can be added.

### 6.4. Address Consumption Comparison Table

| Consumption source | Terway | Flannel |
| --- | --- | --- |
| ECS node private IP | Node vSwitch | Node vSwitch |
| Pod IP | Pod vSwitch/VPC pool | Container/Pod CIDR |
| Adding a node | Node IP + ENI/Pod IPs per configuration | Node IP + Pod subnet and routes |
| Adding 100 Pods | Needs ~100 valid Pod IPs and corresponding ENI capacity | Needs Pod CIDR on nodes and resources; does not require 100 more node vSwitch IPs |
| Emergency scale in a zone | May bottleneck on Pod vSwitch IPs/ENI quota | May bottleneck on route/node quotas |
| Risk when connecting on-premises | VPC-native Pod IPs need valid routes/allowlists | Virtual Pod CIDR risks colliding or being unroutable |

Quantities are a **qualitative model**, not a forecast of a specific account's quotas.

## 7. Choosing CNI for Security and RDS/OSS Access

### 7.1. Security Groups vs. NetworkPolicy

A **Security Group** is Alibaba Cloud's stateful network filter for resources/ENIs. A **Kubernetes NetworkPolicy** is a Kubernetes object specifying which Pods can communicate with which Pods by ingress/egress and port.

| Problem | Mechanism |
| --- | --- |
| Only allow ALB to send HTTP 8080 to backend | Load balancer networking + SG, optionally paired with NetworkPolicy |
| Only allow namespace `learning` to call internal API | NetworkPolicy in Terway shared ENI |
| API Pod accesses private RDS 3306 | Route/VPC, SG/RDS whitelist, egress NetworkPolicy if applied |
| Pod uploads to OSS | Network/DNS/TLS + appropriate RAM/STS/RRSA |
| Per-student document access control | Spring Security and business logic |
| Prevent user from creating Kubernetes resources | Kubernetes RBAC/Admission policy |
| Prevent workload from using admin AccessKey | RAM identity and secret management |

**Having Terway NetworkPolicy support does not mean a policy is enabled or protecting a namespace.** The cluster must install/configure Terway in a supported mode, and policies must be created with exact selectors and ports.

### 7.2. NetworkPolicy Works in Terway Shared ENI

ACK documentation on **Use network policies** updated 20/08/2026 states:

- Applies to Terway **shared ENI** nodes when the NetworkPolicy feature is enabled.
- **Does not apply to exclusive ENI** node pools.
- Modern Terway versions can use **eBPF** as the enforcement mechanism.
- For eBPF NetworkPolicy, `ipBlock` has limitations when matching Pods **inside the cluster**; match Pods using **podSelector/namespaceSelector**.
- Kernel and component versions must be compatible; do not treat NetworkPolicy YAML as proof of security when the dataplane does not enforce it.

With **Flannel**, `kubectl apply` on a NetworkPolicy may succeed because the Kubernetes API accepts the object, yet **network traffic is not blocked**. Verify with connectivity tests from both allowed and disallowed Pods.

### 7.3. NetworkPolicy Example: Allow Only Frontend to Call Spring Boot

Suppose in namespace `learning`, frontend Pods carry label `app: learning-web`, backend Pods carry `app: learning-api`, listening on TCP 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: learning-api-ingress
  namespace: learning
spec:
  podSelector:
    matchLabels:
      app: learning-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: learning-web
      ports:
        - protocol: TCP
          port: 8080
~~~

Explanation:

- The policy selects Pods with `app=learning-api` in namespace `learning`.
- TCP 8080 ingress from `learning-web` Pods in the **same namespace** is allowed by the policy.
- Other sources not permitted by this policy to the selected Pods are blocked (unless allowed by another NetworkPolicy, since rules are additive).
- **Pod egress is not isolated by this policy**, because `policyTypes` only lists Ingress.

**To allow ingress from load balancers, health checks, or another namespace**, model the exact traffic sources and add corresponding rules. Do not apply an illustrative policy to production only to discover health checks/Ingress are blocked.

### 7.4. Default-Deny Egress and DNS

A default-deny egress policy can stop Pods from resolving DNS or reaching RDS/OSS. When writing egress policies, allow **CoreDNS/kube-dns**, required DNS, specific service ports, and business endpoints. DNS/path details also vary by dataplane.

An **intent-only** policy sketch (do not apply verbatim):

~~~text
learning namespace:
  allow ingress to learning-api:8080 from learning-web
  allow egress DNS to CoreDNS over UDP/TCP 53
  allow egress database to approved RDS address/port
  allow egress HTTPS to approved OSS/services as required
  deny all other flows where dataplane/policy supports enforcement
~~~

Standard Kubernetes NetworkPolicy **has no explicit firewall-style Deny rule**; it defines **allow** lists with isolation triggered by selecting the Pod. Saying "deny others" describes the effect of **default-deny + explicit allow rules**, not a direct `Action: Deny` field in standard Kubernetes YAML.

### 7.5. Pod Source IP When Connecting to RDS

Example scenario:

- API Pod on Terway has IP `10.20.100.21`.
- API Pod on Flannel has IP `172.20.1.10`, yet traffic to RDS may be SNATed to node IP `10.20.10.11`.

When configuring an **RDS IP whitelist**:

- Terway: consider Pod IP/vSwitch ranges, SGs, and actual network rules.
- Flannel: may need to allowlist **node private IPs/CIDR**, not necessarily the virtual Pod CIDR.
- Do not copy a Terway allowlist template straight to Flannel without observing real source IPs on the wire.

**IP is not a secure business identity.** Database credentials, TLS, and data permissions are still required. With multiple namespaces/tenants, isolate at the application and RDS privilege levels rather than relying solely on source CIDRs.

## 8. External Connectivity: VPC, CEN, VPN, OSS, and On-Premises

### 8.1. Pod-to-Pod Within the Cluster

- With **Terway**, Pod IPs are VPC-native under supported modes; paths depend on ENIs/SGs/NetworkPolicies and service forwarding components.
- With **Flannel**, Pods receive addresses from the container CIDR and ACK sets up VPC route table entries so Pods across nodes communicate.

In both cases, **Kubernetes Service** gives clients a stable address/DNS name. Do not rely on fixed Pod IPs when apps roll out frequently.

### 8.2. Pod-to-VPC Resources

Example `learning-api` calling an RDS private endpoint:

~~~text
Spring Boot Pod -> Service DNS / Private endpoint
 -> route / ENI / node forwarding
 -> Security Group + RDS whitelist
 -> RDS authentication + TLS
~~~

If DNS resolves yet TCP times out, inspect routes/SGs/whitelists. If TCP connects yet the database returns Access denied, check username/database privileges. Never tweak CNI to fix an IAM or DB auth error.

### 8.3. Hybrid and Cross-Region Connectivity

- With Terway, VPC-native Pod IPs can traverse appropriate routes across CEN, VPN, or Express Connect, provided **return paths** and security policies are checked.
- With Flannel, virtual Pod CIDRs may be unknown to external networks; advertised routes or SNAT/Service endpoints may be required depending on architecture. Do not assume on-premises hosts can call Pod IPs directly.
- Design **non-overlapping CIDRs** upfront; overlapping Pod/Service and on-prem ranges cause ambiguous routes or unreachability.
- Across regions, check quotas, product support, security, and data transfer fees.

### 8.4. Accessing OSS and Alibaba Cloud APIs

Whether using Terway or Flannel, calling OSS requires:

1. **Correct regional endpoint** and working DNS resolution.
2. Valid network path: NAT/EIP or supported private endpoint.
3. NetworkPolicy (if enforced) and Security Groups allowing the flow.
4. **RAM role/workload identity or STS credentials** with needed OSS Action/Resource permissions.
5. TLS, timeouts, retries, and HTTP error monitoring.

CNI does not grant `oss:GetObject`; switching between Terway and Flannel will not make an expired AccessKey valid.

## 9. Service and ALB Ingress Integration

### 9.1. Service Types

Kubernetes defines several Service types:

- **ClusterIP:** cluster-internal endpoint across Pods.
- **NodePort:** opens a port on worker nodes forwarding to backends.
- **LoadBalancer:** integrates with a cloud-provider load balancer.
- **Headless Service:** direct Pod/endpoint discovery via DNS.
- **ExternalName:** DNS CNAME mapping to an external hostname.

Declaring a Service type **does not guarantee** the load balancer is provisioned or can reach backends. Check the ACK cloud controller/ALB Ingress controller, SGs, and CNI connectivity.

### 9.2. How CNI Affects the ALB Ingress Path

**Terway** supports backend Pod connectivity models per controller/network plugin capabilities, reducing extra node-forwarding hops.

**Flannel** in the current ACK comparison table has a restriction: **ALB Ingress can only forward to NodePort or LoadBalancer Services; ClusterIP is not supported as a backend along that integration path**.

Do not confuse that statement with ClusterIP failing completely on Flannel. Microservices **can still call one another via ClusterIP Services** inside the cluster.

### 9.3. Ingress Selection Diagram

~~~mermaid
flowchart TD
    CLIENT["HTTPS client"] --> ALB["Alibaba Cloud ALB Ingress"]
    ALB --> CHOICE{"ACK CNI?"}
    CHOICE -->|"Terway per supported mode"| POD["Pod backend / applicable traffic model"]
    CHOICE -->|"Flannel"| NP["NodePort / LoadBalancer backend"]
    NP --> NODE["Worker node"]
    NODE --> FB["Pod backend"]
    POD --> APP["Spring Boot API"]
    FB --> APP
~~~

Verify controller version, Service config, backend target type, and SGs/health checks before production rollout.

## 10. Decision-Making: When to Choose Terway vs. Flannel?

### 10.1. Quick Questionnaire

1. Is **Kubernetes NetworkPolicy** needed to isolate microservices/tenants?
2. Are **VPC-native Pod IPs**, source IP preservation, or Pod-specific SGs/vSwitches needed?
3. Are **static Pod IPs**, dual-stack, or inter-cluster Pod communication required per supported features?
4. Is there high throughput/low latency demand requiring DataPath V2 or exclusive ENI?
5. Will projected node/Pod counts exceed Flannel's route table limits?
6. Does the VPC have sufficient **Pod vSwitch IPs and ENI quotas** for Terway?
7. Which **Service backend** type will ALB/Ingress target?
8. Does the ops team have capacity to monitor ENIs/IPAM, policies, and quotas?
9. Is on-premises or multi-VPC/multi-region connectivity planned?
10. What level of scalability and security will the cluster need over 12–24 months?

### 10.2. Quick Selection Matrix

| Scenario | Priority option | Reason |
| --- | --- | --- |
| Production Spring Boot microservices, multiple namespaces | **Terway shared ENI** | NetworkPolicy (when enabled), VPC IPs, and scalability |
| Special low-latency workload, few Pods/node | **Terway exclusive ENI** | Dedicated ENI, high performance; **no NetworkPolicy** in this mode |
| Small cluster to learn basic Kubernetes | **Flannel** may fit | Simple config, minimal policy requirements |
| Many APIs needing per-Pod ingress/egress control | **Terway shared ENI** | Suitable NetworkPolicy and Pod network controls |
| Need Pod-specific SG/vSwitch/static IP | **Terway** with compatible mode/feature | Trunk/exclusive ENI, requires quotas and IPs |
| Large node count exceeding route table limits | **Terway** usually better | Flannel hits route-table constraints |
| VPC very low on Pod vSwitch IPs | **Evaluate capacity first**, don't pick by name | Terway can stall on Pod IPs; Flannel depends on Pod CIDR/routes |
| Running ALB Ingress with ClusterIP backend | **Check Terway controller mode** | Flannel has limitations on this integration path |
| Direct Pod connectivity across VPCs/clusters | **Terway** under valid route/SG conditions | VPC-native Pod IPs are more favorable |
| No policy/Pod SG needs and moderate traffic | **Flannel** may suffice | Avoids unnecessary complexity |

**Design recommendation:** for production environments needing segmentation, many services, RDS connectivity, and high scalability, **Terway shared ENI** is typically the preferred candidate. Final choice must still rest on **Pod density, ECS type, quotas, region, cost, benchmarks, and operations**.

### 10.3. Decision Flowchart

~~~mermaid
flowchart TD
    START["Design new ACK cluster"] --> POLICY{"Need standard Kubernetes NetworkPolicy?"}
    POLICY -->|"Yes"| SHARED["Terway shared ENI<br/>Enable NetworkPolicy"]
    POLICY -->|"No"| PERF{"Need dedicated ENI / ultra-low latency?"}
    PERF -->|"Yes"| EXCL["Terway exclusive ENI<br/>Check ENI count and SGs"]
    PERF -->|"No"| SCALE{"Large cluster, VPC Pod IP, or ALB Pod backend?"}
    SCALE -->|"Yes"| GENERAL["Terway shared ENI"]
    SCALE -->|"No"| SIMPLE["Flannel may fit"]
    SHARED --> VERIFY["Verify IPs, quotas, region, versions"]
    EXCL --> VERIFY
    GENERAL --> VERIFY
    SIMPLE --> VERIFY
~~~

Do not pick exclusive ENI just thinking "Terway beats Flannel": when **Kubernetes NetworkPolicy** is required, exclusive ENI does not meet that requirement per current docs.

## 11. Practice: Deploying Spring Boot on ACK with Terway

### 11.1. System Requirements

An online learning platform consists of:

- **learning-web:** frontend or web gateway.
- **learning-api:** Spring Boot API calling private RDS and reading OSS.
- **learning-worker:** asynchronous report processor.
- **RDS:** course/student data.
- **OSS:** documents and reports.

Security requirements: only `learning-web` may call `learning-api` over TCP 8080 inside namespace `learning`; backend must have proper OSS permissions; personal data is not public.

**Hypothetical** initial sizing:

| Resource | Sample value |
| --- | --- |
| VPC | 10.20.0.0/16 |
| Node vSwitch Zone A/B | 10.20.10.0/24, 10.20.20.0/24 |
| Terway Pod vSwitch Zone A/B | 10.20.100.0/22, 10.20.104.0/22 |
| Kubernetes Service CIDR | 172.21.0.0/20 |
| API replicas | 3 at normal load, scaling to 12 at peak |
| API listener | TCP 8080 |
| NetworkPolicy | Shared ENI mode, feature enabled |
| Database | Private RDS, username/password or appropriate auth mechanism |
| OSS | GetObject permission on one prefix only, via appropriate workload identity |

Figures, IPs, and names are for exercise purposes only, not existing resources.

### 11.2. Choosing CNI When Creating the Cluster

In the **ACK Console**:

1. Create an **ACK managed cluster**, selecting the region/zones and VPC.
2. Plan and select **node vSwitches** with free IPs across at least two zones if HA requires it.
3. Under **Network Plug-in**, choose **Terway**.
4. Select **Pod vSwitches** with enough IPs for projected scale-out, distributed across matching zones.
5. Select **shared ENI** in the corresponding supported option (newer Terway versions allow per-node-pool selection).
6. **Enable NetworkPolicy support** per docs/version.
7. Confirm Service CIDR does not overlap VPC/on-premises.
8. Pick ECS node types with sufficient ENI/IP capacity; check quotas and budget.
9. Create the cluster and wait for node pools/Terway components to become healthy before deploying apps.

UI fields may vary by ACK version. **Do not hand-edit system fields in `eni-config` or Terway CRDs** to work around IP exhaustion without official guidance.

### 11.3. Creating Namespace and Deployment

Minimal Deployment for the lab:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: learning
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: learning-api
  namespace: learning
spec:
  replicas: 3
  selector:
    matchLabels:
      app: learning-api
  template:
    metadata:
      labels:
        app: learning-api
    spec:
      containers:
        - name: api
          image: registry.example.com/learning/api:1.0.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: learning-api
  namespace: learning
spec:
  type: ClusterIP
  selector:
    app: learning-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

**This is an illustrative file**; replace with a real image registry and add ServiceAccount, workload permissions, ConfigMap/Secret, PodSecurityContext, proper probes, and quota checks. Never store database passwords directly in Git-tracked YAML manifests.

### 11.4. Applying NetworkPolicy

In a lab environment with **Terway shared ENI NetworkPolicy** enabled, apply the `learning-api-ingress` policy from Section 7.3. Verify from:

- A `learning-web` Pod with the matching label: connection to `learning-api:80` succeeds if backend is healthy.
- Another Pod in the same namespace lacking the `learning-web` label: connection to `learning-api` must be blocked by the policy.
- Verify paths from ALB/healthchecks if present, as ingress policies may block external sources if undeclared.
- Verify egress to RDS/OSS when deploying a separate default-deny egress policy.

**NetworkPolicy is only at the network layer.** Spring Security must still validate tokens and business permissions.

### 11.5. Observing Pod IPs

Once `kubectl` is connected to an authorized cluster:

~~~bash
# Read-only status checks; makes no workload changes.
kubectl get nodes -o wide
kubectl get pods -n learning -o wide
kubectl get svc -n learning -o wide
kubectl get networkpolicy -n learning

# Check which node scheduled the Pod and any IP allocation events.
kubectl describe pod -n learning <pod-name>

# Inspect CNI system components; actual DaemonSet/Pod names depend on ACK version.
kubectl get pods -n kube-system -o wide
~~~

On Terway, match Pod IPs against the configured **Pod vSwitch CIDR**. On Flannel (in another cluster), match IPs against the **virtual Pod CIDR**. Do not attempt to "fix" a Pod IP by modifying interfaces directly inside ECS.

### 11.6. Testing DNS, Service, and Outbound Connectivity

Test from an authorized Pod equipped with curl/dns tools:

~~~bash
# Example executed from a test Pod in namespace learning.
# Run only if the container has the tools and policies permit.
kubectl exec -n learning <test-pod> -- \
  nslookup learning-api.learning.svc.cluster.local

kubectl exec -n learning <test-pod> -- \
  curl --fail --connect-timeout 3 --max-time 10 \
  http://learning-api.learning.svc.cluster.local/actuator/health/readiness
~~~

When a Pod calls the Service on port 80, traffic is forwarded to `targetPort: 8080`; NetworkPolicy must check the **port and flow at the enforcement point** per supported policy rules. Do not infer from one successful curl that all network rules are right; **negative tests** are also essential.

### 11.7. Observing During Scale-Out

Try scaling replicas from 3 to 12 only in an environment with quota/budget:

~~~bash
# Run only on an authorized lab cluster.
kubectl scale deployment learning-api -n learning --replicas=12

kubectl rollout status deployment/learning-api -n learning
kubectl get pods -n learning -o wide
~~~

Observe:

- Do Pods transition from Pending/ContainerCreating to Running/Ready?
- Are there enough **Pod IPs** in the vSwitch and ENIs/private IPs on nodes?
- Does the node pool need to autoscale for CPU/RAM capacity?
- Does API p95/p99 improve, or are RDS/OSS the bottleneck?
- Are there `FailedCreatePodSandBox`, `failed to allocate IP`, or `CNI ADD` errors?
- Do ECS, ENI-related, NAT, or data transfer costs change?

Scale replicas back down once evidence is collected; avoid leaving lab environments consuming high capacity unnecessarily.

## 12. Practice Comparing Flannel in Another Test Cluster

Since a running cluster cannot switch plugins, comparison requires **two separate lab clusters**, in the same region with equivalent workloads where feasible.

### 12.1. Flannel Setup

1. Create a new ACK managed cluster choosing **Flannel**.
2. Choose non-overlapping **Pod CIDR** and **Service CIDR**.
3. Check VPC route table quotas, node count, and Pod limits.
4. Deploy the same Spring Boot image, resource requests, replicas, and test database.
5. Compare Pod IPs (in container CIDR) against node IPs (in VPC).
6. Test Service-to-Service, Pod-to-RDS, DNS, and load balancer path.
7. **Do not rely on NetworkPolicy YAML as an effective control**; Flannel does not enforce this resource in ACK.

### 12.2. Comparison Measurement Matrix

| Measurement | Terway | Flannel | Interpretation |
| --- | --- | --- | --- |
| Pod IP | VPC/vSwitch | Virtual Pod CIDR | Check `kubectl get pods -o wide` |
| Pod-to-Pod RTT | Measure with approved tools | Measure under identical conditions | Do not rely solely on vendor benchmarks |
| Pod-to-RDS | Inspect source IP and timeouts | Inspect source IP/SNAT | Compare whitelists and audits |
| NetworkPolicy deny | Effective in enabled shared ENI | No enforcement | Creating the resource is not enough |
| ALB Ingress backend | Per supported Service/mode | NodePort/LoadBalancer | Check controller and backend |
| Pod density | By ENI/IP/instance | By Pod CIDR/node/route | Measure before scale-out |
| Node scale | By cluster limits | By route quotas | Test each expansion step |
| Cost | ECS, network, add-ons, LB | ECS, network, add-ons, LB | Per actual billing |

**Do not publish fabricated RTT or throughput pairs as official Alibaba Cloud measurements.** Valid comparisons require holding instance class, region/zone, CPU requests/limits, app build, data, concurrency, and timing constant.

## 13. Troubleshooting ACK Networking Layer by Layer

### 13.1. General Diagnostic Flow

~~~mermaid
flowchart TD
    START["Pod not Ready or request timeout"] --> POD{"Does Pod have an IP and Running status?"}
    POD -->|"No"| CNI["Check Pod events, CNI, ENI/IP/route quotas"]
    POD -->|"Yes"| DNS{"Does DNS/Service name resolve?"}
    DNS -->|"No"| CORE["CoreDNS, Service, DNS egress policy"]
    DNS -->|"Yes"| TCP{"Does TCP to target succeed?"}
    TCP -->|"No"| NET["Routes, SG, NetworkPolicy, NACL, source IP"]
    TCP -->|"Yes"| APP["HTTP status, RDS auth, IAM, application logs"]
~~~

Before changing anything, identify **source Pod, destination Pod/Service, protocol, port, namespace, node, timestamp, and exact error**.

### 13.2. Common Issues Table

| Symptom | Possible cause | Priority check |
| --- | --- | --- |
| Pod Pending long | Node lacks CPU/RAM, taints, quota, IPAM | `kubectl describe pod`, scheduler events, node allocatable |
| FailedCreatePodSandBox | CNI ADD error, Terway out of IP/ENI, Flannel route/IP allocation | Pod events, CNI component logs, cloud quotas |
| Terway Pod IP fails to allocate | Pod vSwitch out of IPs, instance out of ENIs/private IPs, ENI status | Remaining IPs, instance ENI limits, Terway logs |
| Flannel node addition fails | VPC route quota, Pod CIDR per node, subnet conflict | VPC route table, ACK quotas, Pod CIDR |
| Same-node Pod-to-Pod works, cross-node fails | VPC routing, SG, ENI, or CNI forwarding | Node locations, routes, SG, dataplane |
| DNS lookup timeout | CoreDNS unhealthy, egress policy blocks 53, UDP/TCP | `kubectl get pods -n kube-system`, NetworkPolicy, DNS Service |
| Service ClusterIP timeout | Wrong selector, EndpointSlice has no ready addresses | Service selector, EndpointSlices, probes |
| RDS timeout from Terway | SG, route, RDS whitelist missing Pod IP | Pod IP/vSwitch CIDR, TCP port, private endpoint |
| RDS timeout from Flannel | SNAT/source node IP differs from allowlist | Observe real source IP, node subnet, route |
| NetworkPolicy does not block | Flannel, exclusive ENI, or Terway shared feature disabled | CNI mode, component version, policy selector |
| NetworkPolicy blocks frontend too | Wrong selector/namespace or ALB healthchecks unpermitted | Effective policy, negative/positive tests |
| ALB fails to reach Flannel backend | Unsupported Service type, health/NodePort/SG | ALB controller, NodePort/LoadBalancer config |
| Has IP but no Internet access | Missing NAT/EIP, route, SG, or egress NetworkPolicy | VPC route, NAT, DNS, security |
| OSS returns AccessDenied | Insufficient RAM policy/workload credentials | Action/Resource/STS, bucket policy |
| Pod IP change breaks clients | Clients hardcoded IP, missing Service/endpoint handling | Service DNS, retries, readiness, rolling deploy |
| Performance drops with DataPath V2 | Kernel/conntrack limits, policies, or eBPF behavior | Compatibility, eBPF metrics, TCP retries, app SLO |

### 13.3. Questions to Isolate the Fault Layer

**`FailedCreatePodSandBox` error:** check **Pod events/CNI agent** first. Do not try to fix it by opening all Security Groups or escalating RAM role privileges.

**HTTP 403 from OSS:** if DNS and TLS already reach OSS, inspect **STS/RAM/bucket policy**—do not jump to blaming Terway/Flannel.

**NetworkPolicy not taking effect:** check **active CNI, shared/exclusive ENI, feature toggle, kernel/Terway version**. On Flannel, NetworkPolicy is unsupported.

**`CrashLoopBackOff` after Pod gets an IP:** likely app config, JVM/heap, readiness, or dependency errors; use `kubectl logs` and application metrics rather than focusing solely on CNI.

### 13.4. Safe Evidence-Collection Commands

~~~bash
kubectl get pod -A -o wide
kubectl get nodes -o wide
kubectl get svc -A
kubectl get endpointslice -A

# Target the failing Pod specifically:
kubectl describe pod -n learning <pod-name>
kubectl logs -n learning <pod-name> --tail=100

# Read-only policy and event checks:
kubectl get networkpolicy -A
kubectl get events -n learning --sort-by=.lastTimestamp
~~~

These commands are for **observation**; do not run `kubectl delete pod -n kube-system` as a "quick fix." Deleting Terway/Flannel system pods or editing CRDs can disrupt Pods cluster-wide.

## 14. Switching from Flannel to Terway in Production

### 14.1. Do Not Upgrade by Hacking CNI Parameters

ACK does not support an **in-place network plugin switch** between the two plugins after creation. Never:

- Install Terway on top of an active Flannel cluster to try swapping the dataplane.
- Directly edit CNI files on ECS nodes or ACK-managed ENI configs.
- Alter Pod CIDR/Service CIDR by editing ConfigMaps without a supported workflow.
- Move Pod IPs by manipulating container network namespaces.
- Delete the Flannel DaemonSet in production expecting Pods to automatically migrate to Terway.

The safe approach is **building a new ACK cluster with Terway**, then migrating workloads with thorough testing.

### 14.2. Blue/Green Migration Runbook

1. **Inventory** deployments, services, ingress, ConfigMaps, Secrets, ServiceAccounts, volumes, autoscaling rules, network policies, monitoring, and resource quotas.
2. **Plan VPC/CIDRs:** Pod vSwitch IPs, zones, SGs, routes, RDS/OSS connections, and hybrid networks; check for overlap.
3. **Create the target cluster** with Terway shared ENI/NetworkPolicy if security requires it.
4. **Configure IAM/workload identity:** RAM permissions and ServiceAccounts matching the new model.
5. **Deploy staging apps** with the same images, health checks, database/OSS endpoints, and secret configs.
6. **Test networking:** ingress, Pod-to-Pod, DNS, Pod-IP-based RDS whitelists, OSS, negative NetworkPolicy tests.
7. **Load/HA tests:** Pod and node scale-out, Pod IP pool, ENI quotas, single-zone outage, API p95/p99.
8. **Prepare data:** for stateful workloads, define DB migration/replication, StorageClass/PV, and RPO/RTO plans.
9. **Shift traffic gradually** via DNS/Ingress/load balancer per system capabilities; watch 4xx/5xx/p99 and connection draining.
10. **Rollback:** retain the old cluster through a safety window, ensuring data and DNS fallback paths remain viable.
11. **Decommission:** delete the old cluster only after reconciling workloads, data, keys, billing, and backups.

**Switching CNI changes more than Pod IPs.** RDS allowlists, hybrid firewall rules, audit source IP logs, and ALB backend types may all need updating together.

## 15. Security, Availability, and Operational Cost

### 15.1. Multi-Zone HA Design

- Distribute node pools across vSwitches in at least two zones when architecture and product support it.
- With Terway, **Pod vSwitches** must have free IPs in every zone where the scheduler can place Pods.
- Use pod anti-affinity or topology spread constraints so Spring Boot replicas do not pack onto one node/zone.
- Verify RDS, ALB, OSS endpoints, and redundant network paths, not just Pod replica counts.
- Define PodDisruptionBudgets for critical workloads and appropriate rollout strategies.
- Monitor IPAM under heavy load and during bulk node replacements in node pool upgrades.

### 15.2. Which Costs Relate to CNI?

| Item | Terway | Flannel |
| --- | --- | --- |
| CNI plugin | Per Terway docs, the plugin charges no separate fee | Open-source plugin; no default license fee |
| Node resources | CPU/memory for plugin/agent and workloads | CPU/memory for plugin/agent and workloads |
| IP/ENI/network capacity | Must account for IP/ENI quotas, node instance classes | Must account for VPC route quotas, node sizing |
| ECS instances / node pools | Compute, disk, bandwidth fees per selection | Similar |
| ALB/CLB, NAT, EIP | Per product and actual traffic | Similar |
| Cross-zone / cross-region traffic | May apply depending on traffic paths | May apply depending on traffic paths |
| Metrics, logs, tracing | Collection/storage costs | Similar |
| Migration between CNIs | May require running two clusters in parallel temporarily | Similar |

**Do not infer that "Terway is free" means operating an ACK cluster/network has no cost.** Account for the full bill: ECS, ACK control plane plan, data transfer, NAT, LBs, monitoring, and operations.

### 15.3. Defense in Depth

- **Kubernetes RBAC**: who can create/edit deployments, secrets, network policies, and namespaces.
- **RAM**: who can manage ACK, ECS, VPC, ENI, OSS, RDS; workloads receive short-lived identities.
- **Security Groups**: allow only necessary paths between nodes/Pods/ALB/RDS.
- **NetworkPolicy**: isolate ingress/egress between Pods when using Terway shared ENI with the feature enabled.
- **TLS and application authorization**: protect student data in transit and in business logic.
- **Audit**: track changes to SGs, CNI add-ons, network policies, roles, VPC routes, and scaling operations.
- **Secrets**: never embed AccessKeys or database passwords in public images/manifests.

When a namespace NetworkPolicy is active, test both **positive and negative paths**. A "default deny" namespace with an overly broad allow rule can silently defeat segmentation.

## 16. Common Misconceptions

**"Flannel on ACK is always VXLAN."** Incorrect for managed clusters per CNI selection docs: ACK uses **VPC route mode**. Distinguish it from upstream Flannel and ACK Edge.

**"Terway supports NetworkPolicy in every mode."** False. **Shared ENI** supports it when enabled; **exclusive ENI does not support** NetworkPolicy per current Terway docs.

**"Creating a NetworkPolicy object guarantees Pods are isolated."** False. If the CNI does not enforce policies, YAML is stored without blocking traffic.

**"Pod IPs are always inside the VPC."** True only for VPC-native Terway; Flannel uses a virtual Pod CIDR.

**"Adding nodes increases Pod capacity infinitely."** False. Terway has vSwitch IP/ENI quotas, Flannel has Pod CIDR/node route quotas, and both are bound by CPU/RAM and cluster limits.

**"Having 1,024 IPs in a /22 means you can run exactly 1,024 Pods."** False. Subtract reserved IPs, per-node ENI limits, system Pods, and rollout surge.

**"RDS whitelists are identical for Flannel and Terway."** Not by default. Source IP may be Pod IP or SNATed node IP depending on egress path.

**"ClusterIP doesn't work on Flannel."** False as a general statement: ClusterIP works internally; the specific limit applies to **ALB Ingress backends** in the ACK comparison table.

**"After cluster creation, you can switch Flannel to Terway with one click."** Direct CNI switching is unsupported. Migration to a new cluster is required.

**"Once a Pod has an IP, it can call OSS."** Not enough: DNS, routes, SGs, TLS, RAM roles, bucket policies, and endpoints all matter.

**"To fix IP allocation errors, delete Terway CRDs or edit ENIs manually."** Dangerous; can break cluster networking.

**"DataPath V2 guarantees fixing every latency issue."** Incorrect: Java GC, RDS queries, connection pools, and TLS can be bigger bottlenecks than the dataplane.

## 17. Design Checklist and Review Questions

### 17.1. Pre-Creation Checklist for Production Clusters

- [ ] Identified cluster type, region, Kubernetes/ACK version, and supported CNI.
- [ ] Selected **Terway or Flannel before cluster creation**; documented rationale and limits.
- [ ] VPC CIDR, node vSwitches, Pod CIDR/Pod vSwitches, and Service CIDR are non-overlapping.
- [ ] Sufficient node IPs, Pod IPs, ENIs/private IPs, and route quotas for projected growth.
- [ ] For Terway, determined **shared/exclusive ENI** and version/node-pool modes.
- [ ] If NetworkPolicy is required, selected **Terway shared ENI**, enabled the feature, and planned negative tests.
- [ ] If Trunk ENI/pod SG/vSwitch/static IP is needed, confirmed support conditions.
- [ ] Enable DataPath V2 only when kernel, version, and monitoring align.
- [ ] If using Flannel, accepted lack of NetworkPolicy support and ALB Ingress backend limitations.
- [ ] Verified actual ingress/egress source IPs to RDS/OSS/on-premises.
- [ ] Tested CoreDNS, ClusterIP, cross-node Pod networking, and external endpoints.
- [ ] Configured Security Groups, RAM identities, TLS, and application authorization independently.
- [ ] Added health checks, logs, and alerts for CNI/IPAM/ENI, Pod scheduling, and application SLOs.
- [ ] Tested pod/node scale-out and rolling upgrades without exhausting IP pools.
- [ ] Evaluated multi-AZ HA and headroom costs.
- [ ] Prepared runbooks for Pod IP exhaustion, CNI errors, and migrating to a new cluster.

### 17.2. Self-Assessment Questions

1. How does CNI differ in responsibility from a Kubernetes Service?
2. Where do Pod IPs come from in Terway vs. Flannel?
3. Why can't an ACK cluster switch directly from Flannel to Terway after creation?
4. How do shared ENI and exclusive ENI differ in Pod density and NetworkPolicy?
5. What mechanism does DataPath V2 use and in which mode is it available?
6. Why is Trunk ENI useful when a Pod needs its own SG or vSwitch?
7. Why must both node IPs and Pod IPs be planned in Terway?
8. Why can Flannel hit VPC route table limits even when Pod CIDR has plenty of IPs left?
9. When can a NetworkPolicy YAML be accepted by Kubernetes yet have no effect?
10. Why does default-deny egress often break application DNS if no exception is added?
11. Why might RDS whitelists differ between Terway and Flannel?
12. Is "Flannel doesn't support ClusterIP" true or false, and what context qualifies it?
13. When a Pod is Pending, why shouldn't you immediately blame CNI IP exhaustion?
14. If Terway fails to allocate an IP for a Pod, which quotas/resources should be inspected?
15. When changing CNI in production, how would you design cutover and rollback?
16. Which metrics demonstrate that the chosen CNI meets performance and cost targets?

**Suggested answers:** (1) CNI sets up Pod networking, Service provides stable endpoints/discovery. (2) Terway: VPC/vSwitch via ENI; Flannel: container Pod CIDR. (3) Plugin is chosen at creation and immutable; requires a new cluster. (4) Shared ENI gives high density and supports NetworkPolicy; exclusive ENI gives one ENI per Pod without NetworkPolicy per docs. (5) eBPF, in shared ENI when supported. (6) To isolate networking per Pod. (7) Pod IPs consume vSwitch pools and ENI quotas. (8) Routing Pod subnets consumes route quotas. (9) On Flannel or non-enforcing Terway modes. (10) DNS UDP/TCP 53 is blocked. (11) Source can be Pod IP or SNATed node IP. (12) False internally; true specifically for ALB Ingress backends on Flannel per docs. (13) Insufficient CPU/RAM, taints, quotas, or image issues also cause Pending. (14) Pod vSwitch IPs, ENI count and private IPs per ENI, kubelet/node limits. (15) New cluster, test, shift traffic, keep rollback window. (16) RTT, throughput, p95/p99, IPAM errors, Pod startup time, node/ENI utilization, billing.

## 18. Alibaba Cloud Reference Documentation

Features and limits are summarized from official **2026** ACK documentation. Before deploying, verify the exact **ACK managed/dedicated/edge**, CNI version, Kubernetes version, and region:

- [ACK: Terway vs. Flannel CNI plugins](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/comparison-between-terway-and-flannel) — official comparison table, updated 14/07/2026; note modes, policies, ALB backends, and source IPs.
- [ACK: Plan the network for managed clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/kubernetes-cluster-network-planning) — CIDRs, node/pod subnets, quotas, and plugin selection.
- [ACK: Cluster network overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/network/) — CNI, Services, Ingress, and DNS.
- [ACK: Terway network plugin](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-terway) — shared/exclusive ENI, Trunk ENI, DataPath V2, and NetworkPolicy; updated 30/10/2026.
- [ACK: Use Kubernetes NetworkPolicy](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-network-policies) — enforcement conditions, kernel, shared ENI, and policy examples; updated 20/08/2026.
- [ACK: Adjust number of available Pods per node](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/adjusting-the-number-of-node-pods) — ENI/IP limits and Pod CIDR.
- [ACK: Container networking FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-container-networks) — Pod networking errors and practical scenarios.
- [ACK: Network management FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-network-management) — questions on IPAM, ENIs, networking modes, and Services.
- [ACK: Terway release notes](https://www.alibabacloud.com/help/en/ack/product-overview/terway) — feature changes by CNI version.

**Conclusion:** choosing **Terway or Flannel** is a long-term architectural decision affecting Pod addressing, security, routing, and cluster scale. For production microservices needing NetworkPolicy, Pod-level network control, and scalability, **Terway shared ENI** is usually a better fit. For small clusters with simple networking and no NetworkPolicy isolation needs, **Flannel** remains reasonable if route quotas suffice. Whichever you choose, test Service, RDS, OSS, scaling, and recovery flows end-to-end before going live on Alibaba Cloud.
