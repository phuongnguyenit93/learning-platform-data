# Overview of IPv4, IPv6, Dual-Stack, and Infrastructure Support Requirements

A Kubernetes cluster can use **IPv4**, **IPv6**, or **dual-stack** (both address families). However, "the cluster supports dual-stack" does not merely mean the API server accepts two CIDR ranges. For Pods to actually communicate using both address families, multiple layers must align: Pod and Service IP ranges, CNI/IPAM and network routes, node/kernel, Service dataplane, DNS, NetworkPolicy, ingress/load balancers, and observability. **One layer working with IPv6 does not prove the entire end-to-end path supports IPv6.**

Within the **Cluster Networking** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, this lesson connects Pods, Deployments, and Services with networking, scheduling, RBAC, autoscaling, storage, and safe desired-state operations. You will learn to read network configurations, understand each IP family's limits, verify real support, and troubleshoot without arbitrarily altering cluster networking.

After this lesson, you can:

- Distinguish **IPv4**, **IPv6**, **single-stack**, and **dual-stack** in Kubernetes networking.
- Explain **Pod IP**, **Service ClusterIP**, **Node IP**, and **external addresses** as distinct layers.
- Accurately read `spec.ipFamilyPolicy`, `spec.ipFamilies`, `spec.clusterIPs` on Services and `status.podIPs` on Pods.
- Analyze the roles of CNI/IPAM, `kube-proxy` or alternative dataplanes, CoreDNS, EndpointSlices, NetworkPolicies, and load balancers.
- Recognize infrastructure requirements across nodes, routing paths, MTU, ICMPv6, firewalls, DNS, and ingress/egress.
- Practice creating a `PreferDualStack` Service in a lab namespace, inspecting dual address families if supported by the cluster, and distinguishing **declarative config** from **working connectivity**.
- Build an upgrade checklist from IPv4 to dual-stack, verify evidence, and resolve common errors.

## 1. IPv4, IPv6, and Dual-Stack at the Foundational Level

### 1.1. IPv4

IPv4 uses **32-bit** addresses, typically written as four dot-separated decimals, e.g., `192.0.2.10`. In clusters, private ranges such as `10.0.0.0/8`, `172.16.0.0/12`, or `192.168.0.0/16` are commonly used for Pods/nodes depending on network design.

Example address and network:

```text
IPv4 address:     10.244.1.12
IPv4 CIDR network:10.244.0.0/16
Service VIP:      10.96.12.30
```

These are **illustrative values**, not real cluster addresses. A `/16` CIDR describes network prefix bits, not a Kubernetes command or a Pod cap enforced by the scheduler.

### 1.2. IPv6

IPv6 uses **128-bit** addresses, typically represented as colon-separated hexadecimal groups, e.g., `2001:db8::25`. The `::` shorthand compresses a contiguous sequence of all-zero groups per IPv6 rules.

```text
IPv6 documentation address: 2001:db8::25
ULA example:                fd00:10:244:1::25
IPv6 loopback:              ::1
IPv6 link-local:            fe80::/10
```

The `2001:db8::/32` range is reserved for **documentation and examples**, never real Internet routing. ULA `fc00::/7` (commonly seen with `fd...` prefixes) serves internal addressing under organizational plans; **ULA does not automatically grant IPv6 Internet connectivity**. Link-local is scoped to a single link and typically requires interface context when used.

IPv6 is not merely "IPv4 with more addresses." It introduces operational requirements around Neighbor Discovery, ICMPv6, Path MTU Discovery, infrastructure IPv6 routing, and how applications pick addresses from DNS.

### 1.3. Single-Stack and Dual-Stack

| Model | Typical Pod IP | Typical Service IP | Infrastructure Dependencies |
| --- | --- | --- | --- |
| **IPv4-only** | One IPv4 address | One IPv4 ClusterIP | IPv4 CNI, routes, DNS A, and dataplane |
| **IPv6-only** | One IPv6 address | One IPv6 ClusterIP | IPv6 CNI, routes, DNS AAAA, and dataplane |
| **Dual-stack** | Can have both IPv4 and IPv6 | Service may receive one or two ClusterIPs per policy | Both IP families across required layers |

**Dual-stack does not mean every Service must have two ClusterIPs.** In a cluster supporting both IP families, a Service can still intentionally choose `SingleStack`; similarly, certain workloads or infrastructure layers may support only one family.

### 1.4. IPv6 in URLs and Logs

With literal IPv6 addresses in HTTP URLs, wrap the address in **square brackets** so address colons are not confused with the port separator:

```text
IPv4 URL:   http://192.0.2.10:8080/
IPv6 URL:   http://[2001:db8::25]:8080/
```

Both addresses are **documentation examples**, not for testing the Internet. Applications, proxies, logging, firewall rules, and metric labels must parse addresses cleanly; never split IP/port by naively splitting on the first colon.

## 2. Kubernetes Network Model: Distinguishing Four Address Layers

In Kubernetes, addresses serve distinct purposes:

1. **Node IP**: address of the machine running kubelet; may hold one or more addresses across one or two IP families.
2. **Pod IP**: address provided by CNI for the Pod's network namespace; containers inside the same Pod typically share networking.
3. **Service ClusterIP**: stable virtual IP of a Service, forwarded by the dataplane to eligible Pod endpoints.
4. **External access address**: IP/DNS of a LoadBalancer, Ingress, Gateway, or reverse proxy sitting in front of the cluster.

```mermaid
flowchart LR
    Client["IPv4 / IPv6 Client"] --> EDGE["Ingress / Gateway / LoadBalancer"]
    EDGE --> SVC["Service ClusterIP (1 or 2 IP families)"]
    DNS["CoreDNS: A and/or AAAA"] -. "Service name" .-> SVC
    SVC --> EP["EndpointSlice IPv4 / IPv6"]
    EP --> PA["Pod A: Pod IP(s)"]
    EP --> PB["Pod B: Pod IP(s)"]
    NODE["Node + CNI/IPAM + dataplane"] -. "Packet transport" .-> PA
    NODE -. "Packet transport" .-> PB
```

This diagram shows a **logical structure**. A Service address is not a physical NIC attached to Pods by default; forwarding may be handled by `kube-proxy` or compatible dataplanes like eBPF/mesh per platform configuration.

### 2.1. Pod IPs and `status.podIPs`

Pods expose relevant status fields:

| Field | Meaning |
| --- | --- |
| `status.podIP` | **Primary** published Pod address, usually the first address |
| `status.podIPs[]` | List of IPs allocated to the Pod across supported families |
| `spec.nodeName` | Node to which the scheduler assigned the Pod |
| `status.hostIP` / `hostIPs[]` if supported by cluster | Node addresses published in Pod status |

In a properly configured dual-stack environment, `status.podIPs` can hold **one IPv4 and one IPv6 address**. Do not conclude "Pods are dual-stack" just because a Service has two ClusterIPs; inspect the actual Pods.

```bash
# Substitute real namespace/labels or use the lab below
kubectl -n network-families-lab get pods -l app=web-families -o wide
kubectl -n network-families-lab get pods -l app=web-families \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.podIPs[*]}{.ip}{" "}{end}{"\n"}{end}'
```

These commands only return data after deploying the lab. `kubectl get pods -o wide` usually prints only one primary IP, so it is **not enough to confirm dual addresses**.

### 2.2. CNI/IPAM Determines Pod Addressing

The platform's Container Network Interface (CNI) and IP Address Management (IPAM) system allocate addresses and build Pod connectivity. For dual-stack:

- Non-overlapping **Pod IPv4 and IPv6 ranges** must be planned and allocatable per node/pool.
- CNI/IPAM must support allocating and managing **both address families** on Pods needing dual-stack.
- Inter-node routing, overlays/underlays, firewalls, and network policies must handle both IPv4 and IPv6.
- Platform architecture may use bridges, overlays, BGP, VPC-native IPAM, eBPF, or other technologies depending on the product.

**Merely enabling IPv6 on the node OS does not automatically give Pods IPv6.** CNI, IPAM, and cluster config must coordinate; some managed Kubernetes platforms have constraints by region, cluster type, or plugin.

## 3. Service IP Family: Three Crucial Configuration Fields

For applicable Services, Kubernetes uses three primary fields:

| Field | Example | Role |
| --- | --- | --- |
| `spec.ipFamilyPolicy` | `SingleStack`, `PreferDualStack`, `RequireDualStack` | Policy selecting one or two IP families |
| `spec.ipFamilies[]` | `["IPv4", "IPv6"]` | Service IP families, in **order** |
| `spec.clusterIPs[]` | One IPv4 and one IPv6 | List of allocated ClusterIPs; order matches `ipFamilies` |

The singular `spec.clusterIP` field remains for backward compatibility with older Service specs and normally holds the **first/primary ClusterIP**. Consequently, reading only `kubectl get svc` can miss the second ClusterIP.

### 3.1. `SingleStack`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-ipv4-only
spec:
  type: ClusterIP
  ipFamilyPolicy: SingleStack
  ipFamilies:
    - IPv4
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

This snippet requests an IPv4 single-stack Service when the cluster has an IPv4 Service CIDR. **Do not apply as-is if the cluster only has an IPv6 Service CIDR.** In many clusters, Services default to `SingleStack`; the default family depends on the primary service IP family config.

Setting `ipFamilies: [IPv6]` on an IPv6-capable cluster allocates **one IPv6 ClusterIP**. Ability to serve traffic still depends on matching Pod endpoints and dataplane support.

### 3.2. `PreferDualStack`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-prefer-dual
spec:
  type: ClusterIP
  ipFamilyPolicy: PreferDualStack
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

On a dual-stack cluster with matching Service CIDRs, this policy **prefers** allocating two address families. If the cluster supports only one family, `PreferDualStack` is designed to **accept single-stack operation** rather than failing if two families are unavailable.

In a concrete environment, read the actual result from the **Service stored by the API server**; never claim a Service has two addresses solely because the YAML states `PreferDualStack`.

### 3.3. `RequireDualStack`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-require-dual
spec:
  type: ClusterIP
  ipFamilyPolicy: RequireDualStack
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
```

`RequireDualStack` fits only when the cluster can allocate **both IPv4 and IPv6 for the Service**. On clusters lacking support, creating/updating the Service will be rejected or fail allocation. **Never treat it as a toggle that automatically enables dual-stack on CNI, nodes, or cloud networks.**

### 3.4. Decision Table

| Product Requirement | Policy Typically Considered | What to Verify |
| --- | --- | --- |
| Require one specific IP family | `SingleStack` with matching `ipFamilies` | Cluster supports that family and Pods/backends have matching paths |
| Want both families if infra supports, allow fallback | `PreferDualStack` | Actual ClusterIP count; per-family DNS and endpoints |
| Release cannot tolerate missing either family | `RequireDualStack` | Cluster Service CIDRs, CNI, dataplane, and end-to-end paths |
| No architecture change needed, prioritize compatibility | Current single-stack or controlled gradual rollout | Avoid breaking legacy clients or losing network policies |

**Family order matters:** the first element is the **primary family**, matching the primary ClusterIP. When converting an existing Service, never arbitrarily swap the primary family by hand-editing `clusterIPs` or reordering; these fields carry API constraints and specific change procedures.

## 4. Pod IP, Service IP, and EndpointSlice Must Align

A Service receiving two ClusterIPs does not by itself prove it has usable endpoints on both families.

### 4.1. EndpointSlice Has `addressType`

Kubernetes uses EndpointSlice to represent Service endpoints, including:

```yaml
# Condensed illustration only, not a manifest to apply
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
addressType: IPv6
metadata:
  labels:
    kubernetes.io/service-name: web-prefer-dual
ports:
  - name: http
    port: 80
    protocol: TCP
endpoints:
  - addresses:
      - "fd00:10:244:1::25"
```

For a Service with dual-stack backends, the controller can create **separate EndpointSlices per IP family**, commonly showing both `addressType: IPv4` and `addressType: IPv6`. Addresses are illustrative; real Kubernetes controllers manage additional metadata/conditions.

### 4.2. Why Two ClusterIPs Are Not Enough

Distinguish:

```text
Service ClusterIPs: [IPv4, IPv6]       ← frontend
             ↓
IPv4 EndpointSlice and IPv6 EndpointSlice
             ↓
IPv4 / IPv6 Pod IPs and listening process
             ↓
NetworkPolicy + CNI + dataplane + real routes
```

If Pods have only IPv4, you cannot **blindly assume** the IPv6 Service VIP works through an invisible NAT64 layer. Kubernetes provides no universal guarantee that IPv6-to-IPv4 paths are translated; any translation mechanism must be explicitly designed into infrastructure/proxies.

If a Pod has IPv6 yet the app binds `127.0.0.1` or `0.0.0.0` in a way that ignores IPv6, IPv6 connections still fail. **Network capability, endpoint availability, and socket listening** are three separate checks.

### 4.3. Fields to Inspect

```bash
kubectl -n network-families-lab get service web-families -o yaml
kubectl -n network-families-lab get endpointslices \
  -l kubernetes.io/service-name=web-families -o yaml
kubectl -n network-families-lab get pods -l app=web-families -o wide
```

Do not rely solely on legacy `Endpoints` lists or a single `CLUSTER-IP` column to judge full dual-stack health. EndpointSlices clearly expose **`addressType`** and endpoint conditions.

## 5. DNS: When Do A and AAAA Records Exist?

CoreDNS or equivalent cluster DNS serves Service names. For a standard **ClusterIP Service**:

- **A** is an IPv4 address record.
- **AAAA** is an IPv6 address record.
- A single-stack Service publishes only its corresponding family per Service config and state.
- A dual-stack Service allocated two ClusterIPs can publish **both A and AAAA** for the Service name.

Ideal example:

```text
web-families.network-families-lab.svc.cluster.local.   A     10.96.12.30
web-families.network-families-lab.svc.cluster.local.   AAAA  fd00:10:96::30
```

These are **illustrative addresses**, not real query results. Cluster domain may **differ from `cluster.local`**; within the same namespace, test the short name `web-families` instead of assuming the DNS suffix.

### 5.1. DNS Returning Two Addresses Does Not Guarantee Apps Can Connect via Both

Applications or libraries may:

- Prefer IPv6 or IPv4 depending on OS resolver, settings, and Happy Eyeballs behavior.
- Open only IPv4 sockets even when DNS returns AAAA.
- Hit timeouts on the IPv6 path first, delaying fallback to IPv4.
- Cache DNS longer than TTL or hold connection pools to a stale address.

Verify **both name resolution and actual TCP/HTTP connectivity per family**. `nslookup` confirms DNS only; it does not prove network paths/Service dataplanes/backends work.

### 5.2. Headless Services Behave Differently

With `clusterIP: None`, the Service **does not allocate a virtual ClusterIP** like a regular Service; DNS publishes eligible Pod/endpoint addresses. In dual-stack clusters, both A and AAAA records may appear for supporting endpoints. Inspect `EndpointSlice.addressType` and exact DNS output, especially for StatefulSets or direct Pod discovery.

Never use a headless Service as proof that dual-stack Service VIPs or `kube-proxy` have been tested, since that path bypasses the VIP/proxy.

## 6. Support Requirements from Control Plane to CNI

Reliable dual-stack deployment requires **end-to-end** planning:

| Layer | Condition / Point to Verify | Example Failure If Missing |
| --- | --- | --- |
| Kubernetes/API server | Version/features support dual-stack, IPv4+IPv6 Service CIDRs, `ipFamilyPolicy` supported | Service fails to get two ClusterIPs |
| IP/CIDR controllers | Matching Pod CIDR ranges and node allocation, controller/IPAM config | Nodes or Pods lack IPv6 |
| Node/kernel | IPv6 enabled and configured cleanly, matching addresses/routes/veths/bridges | Pods get IPv6 yet cross-node fails |
| CNI/IPAM | Can allocate IPv4/IPv6 and route across nodes; compatible policies | Only one Pod IP, broken routes |
| Service dataplane | `kube-proxy` or replacement programs VIPs and backends for both families | DNS works yet IPv6 Service fails |
| DNS | CoreDNS/cluster DNS serves A and AAAA matching Service state | AAAA missing or wrong |
| NetworkPolicy | CNI enforces policies properly for both IPv4 and IPv6 | IPv6 bypasses IPv4-only rules or gets blocked wrongly |
| Node/underlay routing | Node-to-node IPv6 path, tunnels/MTU, firewalls/ICMPv6 | Cross-node Pods time out, large packets fail |
| Ingress/Gateway/LB | Controller/provider supports IPv6 listeners and frontends where needed | Internal IPv6 works, external IPv6 clients fail |
| External egress/NAT/DNS | IPv6 routes to dependencies and matching firewalls or proxies | Pods have AAAA yet cannot reach Internet |
| Monitoring/CI | Logs, metrics, probes, and tests cover both families | IPv6 outages masked by passing IPv4 |

### 6.1. Pod CIDR and Service CIDR Planning

An illustrative architecture:

```text
Pod IPv4 CIDR:      10.244.0.0/16
Pod IPv6 CIDR:      fd00:10:244::/56
Service IPv4 CIDR:  10.96.0.0/12
Service IPv6 CIDR:  fd00:10:96::/112
```

These are **illustrative** ranges, not mandatory defaults. Pick IPv6 prefixes per your addressing plan and platform; Pod/Service ranges must avoid overlapping or colliding with VPCs, VPNs, on-prem, customer addresses, and other systems. Never copy example ranges into production without review.

On self-managed clusters, the control plane exposes settings for **service cluster IP ranges**, **cluster CIDRs**, and node address allocation; two ranges (one per family) can be configured where versions/components support it. **Never edit API server/controller-manager flags on a running cluster** from a generic guide: changing cluster CIDRs is high-risk infrastructure work that may require a new cluster/migration per platform procedures.

### 6.2. Dual-Stack Nodes Do Not Guarantee Dual-Stack Pods

A node may advertise an IPv4 and an IPv6 address while CNI still allocates only IPv4 to Pods. Conversely, an overlay solution may give Pods IPv6 while underlay and nodes have specific transport configurations.

Verify both:

```bash
kubectl get nodes -o wide
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.addresses[*]}{.type}={.address}{" "}{end}{"\n"}{end}'
```

Then compare against **`status.podIPs`** of live Pods and inter-node paths. An IPv6 `InternalIP` on a node **is not a certificate that CNI supports dual-stack**.

### 6.3. `kube-proxy` and Alternative Dataplanes

Many clusters use `kube-proxy` to manage Service VIPs via iptables/IPVS/nftables depending on version and mode, while other platforms replace part or all of it with eBPF dataplanes or custom mechanisms.

Check **which dataplane** your infrastructure uses, dual-stack support in that exact mode, and compatibility with Services/EndpointSlices. **Do not delete or modify network DaemonSets** just because sample docs mention `kube-proxy`: a cluster using an alternative dataplane validly lacks that component.

### 6.4. Managed Kubernetes May Have Provider Constraints

Cloud/managed Kubernetes providers can restrict dual-stack by cluster type, region, VPC/subnet, node image, CNI mode, load balancer, or Kubernetes version. Some platforms allow internal dual-stack Pods/Services yet **do not provide external IPv6 LoadBalancers identically to IPv4**.

Never assume identical behavior across clusters just because both run Kubernetes. Consult the capability matrix and docs for your **exact provider, version, and network mode** before finalizing production manifests.

## 7. IPv6 Routing, MTU, and ICMPv6

### 7.1. Having an Address Does Not Guarantee a Route

A Pod with IPv6 `fd00:...` connecting to an IPv6 Pod on another node needs routes handled by CNI/underlay. Overlays add tunnel encapsulation and MTU considerations; direct/BGP routing requires advertising matching prefixes and routes.

Common failures:

- Node has an IPv6 address yet lacks a proper default IPv6 route.
- Security groups/firewalls permit IPv4 traffic only, dropping IPv6.
- Pod IPv6 prefixes are not advertised between nodes or lack a return path.
- CNI configures IPv6 on a single node without cross-node connectivity.
- Upstream systems drop return packets or lack NAT64/proxies when calling IPv4-only services.

### 7.2. MTU and Path MTU Discovery

IPv6 relies on Path MTU Discovery and mandates a **minimum link MTU of 1280 bytes** in the IPv6 specification. If CNI uses encapsulation, effective Pod MTU is lower than physical interface MTU due to tunnel overhead.

A network can pass small packets while hanging on large payloads if:

- Pod/tunnel MTU is misconfigured.
- ICMPv6 **Packet Too Big** messages are blocked by firewalls.
- Proxies or network appliances mishandle fragmentation/PMTU.

**Never block all ICMPv6 under the mindset "ICMP is only for ping."** Neighbor Discovery, Router Advertisements (depending on design), and Path MTU Discovery rely on specific ICMPv6 messages. Use targeted firewall policies—neither wide open nor totally blocked.

### 7.3. Do Not Assume IPv6 Needs NAT66

IPv4 commonly uses NAT at private network boundaries, whereas IPv6 can use global or ULA addresses with appropriate routing/NAT/proxy strategies. Kubernetes **does not guarantee** IPv6 Pods have Internet egress simply from having IPv6 addresses. If Pods use ULA, the organization needs dedicated routing, proxies, or engineered translation/egress to reach external networks.

In particular, reaching **IPv4-only** dependencies from an **IPv6-only** environment may require NAT64/DNS64 or compatible proxies; these are **not** deployed automatically by Kubernetes on every cluster.

## 8. NetworkPolicy and Security in Dual-Stack Environments

A network policy designed/tested strictly for IPv4 may **not cover IPv6 traffic properly** once dual-stack is enabled.

### 8.1. Both Address Families Must Be Considered Separately

Illustrative example using **documentation ranges**, not production networks:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: example-egress-cidrs
spec:
  podSelector:
    matchLabels:
      app: example-client
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 203.0.113.0/24
        - ipBlock:
            cidr: 2001:db8:abcd::/48
```

`203.0.113.0/24` and `2001:db8::/32` are **documentation** ranges, never usable as "real application allowlists." This manifest also **omits DNS egress** and should not be applied as-is: it merely illustrates that `ipBlock` rules must account for **both families** as needed.

`NetworkPolicy` enforcement depends on the CNI/dataplane. Verify IPv6 policy support, especially when CNI uses eBPF, `kube-proxy` replacement, or VPC-native networking.

### 8.2. Rules Cannot Rely Solely on IPs

- `podSelector`/`namespaceSelector` NetworkPolicies are generally cleaner than hard-coded CIDRs for internal workload segmentation.
- Egress to DNS, registries, API server, logging, metadata endpoints, and external dependencies must be analyzed for both families under default-deny policies.
- If a workload has both IPv4 and IPv6, ensure **one path does not accidentally bypass policies meant for the other**.
- External IPv6 firewalls and Kubernetes NetworkPolicies are **two distinct layers**; neither replaces the other by default.
- `hostNetwork: true` Pods or special traffic paths may encounter CNI-specific policy enforcement differences; test in practice.

### 8.3. RBAC and Secrets Do Not Replace Network Policies

RBAC governs who can create/modify API objects; NetworkPolicy governs traffic between CNI-managed endpoints. Restricting who creates Pods does not prove IPv6 egress is restricted. Likewise, protecting a Secret with RBAC does not stop a Pod granted those credentials from exfiltrating data over IPv6.

In safe release pipelines, evaluate **RBAC/admission, NetworkPolicy, cloud firewalls, Secrets, ServiceAccounts, and dual-family network paths** together rather than treating IPv6 purely as an addressing task.

## 9. Ingress, Gateway, LoadBalancer, and External Connectivity

### 9.1. Dual-Stack Frontend Differs from Dual-Stack Backend

An app can have a dual-stack internal Service while its **public** endpoint remains IPv4-only if the load balancer/Ingress controller lacks IPv6 listeners. Conversely, a gateway may accept external IPv6 and proxy to IPv4 backends in a supported architecture even without end-to-end dual-stack Services/backends.

```text
IPv6 Client ──> Public IPv6 LB/Gateway ──> proxy layer ──> IPv4 Pod
                                                or
IPv6 Client ──> Public IPv6 LB/Gateway ──> IPv6 Service ──> IPv6 Pod
```

These two flows **are not equivalent** architecturally or in fault domains. Identify which layer performs termination, translation, or proxying, and whether client source IP is preserved via appropriate headers/protocols.

### 9.2. Questions Before Opening Public IPv6

1. Does public DNS publish AAAA pointing to a real IPv6 listener?
2. Does the LoadBalancer/Gateway/Ingress controller support IPv6 on the **frontend**, **backend**, or both?
3. Do security groups, ACLs, DDoS/WAF, firewalls, and TLS cover IPv6 equivalently to IPv4?
4. Which IP family do LB health checks probe, and do they detect unhealthy IPv6 backends?
5. Do real clients use AAAA and succeed, or silently fall back to IPv4?
6. Do logs, rate limiters, and security analytics store/parse IPv6 cleanly?
7. If NodePort is used, do node listeners and implementations actually serve the desired IPv6 family?

**Never publish public AAAA records** before confirming the IPv6 listener works; clients preferring IPv6 will experience failures even while IPv4 remains healthy.

### 9.3. Egress Also Needs Verification

Having an IPv6 address on a Pod does not guarantee reaching external APIs or databases with AAAA records. Inspect outbound policies, default routes, proxies, firewalls, DNS sources, VPC IPv6 routing, and destination readiness. Many faults appear only on **outbound** or **return** legs, so two-way TCP checks should accompany network flow inspection.

## 10. Safe Hands-On Practice: Testing a `PreferDualStack` Service

This lab creates only a namespace, an nginx Deployment, a ClusterIP Service, and a simple client Pod. **Never modify CIDRs, CNI, `kube-proxy`, routes, IPv6 sysctls, firewalls, or cloud infrastructure.** The goal is reading actual cluster output and understanding why `PreferDualStack` may allocate **one or two IPs**.

**Prerequisites:** `kubectl`, permissions to create namespaces/Deployments/Services/Pods and read Pods, EndpointSlices, and nodes (node access may be read-only or denied by RBAC). Nodes can pull `nginx:stable-alpine` and `busybox:1.36`. On clusters enforcing Pod Security Restricted, the nginx image typically needs an unprivileged variant and port; never disable security policies just to run a lab.

### 10.1. Verify Cluster and Capabilities

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl api-resources | grep -E 'services|endpointslices'
```

`grep` uses Unix/Bash shell syntax. In PowerShell, use:

```powershell
kubectl api-resources | Select-String "services|endpointslices"
```

**Do not conclude the cluster supports dual-stack just because the API lists Service/EndpointSlice resources.** Single-stack clusters have those too. Inspect allocated Service IPs, Pod IPs, and actual connectivity.

Create a dedicated namespace:

```bash
kubectl create namespace network-families-lab
kubectl auth can-i create deployments.apps -n network-families-lab
kubectl auth can-i create services -n network-families-lab
kubectl auth can-i create pods -n network-families-lab
```

If the namespace exists or is managed by someone else, choose an authorized personal namespace name and update all manifests/commands consistently. Never use `kube-system` for exercises.

### 10.2. Save Manifest `network-families-lab.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-families
  labels:
    app: web-families
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web-families
  template:
    metadata:
      labels:
        app: web-families
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web-families
spec:
  type: ClusterIP
  ipFamilyPolicy: PreferDualStack
  selector:
    app: web-families
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: dns-tool
  labels:
    app: lab-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: toolbox
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 1800"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Explanation:

- The Deployment creates **one nginx Pod** to observe Pod IPs and endpoints.
- The Service requests `PreferDualStack` without **forcing `ipFamilies`**, letting the API server choose the primary family and allocate the secondary when available.
- The Service selector matches the Deployment's Pod; once the Pod is Ready, EndpointSlice reflects matching endpoints.
- Pod `dns-tool` runs internal DNS and HTTP checks with no ServiceAccount API token or host privileges.
- Default nginx config varies by image/version; basic HTTP readiness **does not test IPv4 and IPv6 independently**. End-to-end validation requires testing each family if supported by the cluster.

### 10.3. Validate and Deploy

```bash
# Validate against API server without saving resources
kubectl -n network-families-lab apply --dry-run=server \
  -f network-families-lab.yaml

# Deploy only after dry-run passes and cluster is verified as test
kubectl -n network-families-lab apply -f network-families-lab.yaml
kubectl -n network-families-lab rollout status deployment/web-families --timeout=180s
kubectl -n network-families-lab wait --for=condition=Ready \
  pod/dns-tool --timeout=120s

kubectl -n network-families-lab get deployments,pods,services -o wide
```

If the API server rejects `ipFamilyPolicy`, check version/supported schema and platform policy. **Never modify cluster infrastructure just to force a dual-stack example to run.** If Pods hit Pending/ImagePullBackOff, troubleshoot image, node, quota, and scheduling separately before testing DNS.

### 10.4. Inspect Actual Allocated Service IPs

```bash
kubectl -n network-families-lab get service web-families -o yaml

kubectl -n network-families-lab get service web-families \
  -o jsonpath='{.spec.ipFamilyPolicy}{"\n"}{range .spec.ipFamilies[*]}{.}{" "}{end}{"\n"}{range .spec.clusterIPs[*]}{.}{" "}{end}{"\n"}'
```

Expected **if the Service receives two IP families**:

```text
PreferDualStack
IPv4 IPv6
10.96.12.30 fd00:10:96::30
```

This is a **hypothetical example**, not real output, and the primary family could be IPv6 before IPv4. On a single-stack cluster, you may see only **one** family/one ClusterIP despite `PreferDualStack`. Verify reality from API server output.

### 10.5. Inspect Pod Addresses and EndpointSlice

```bash
kubectl -n network-families-lab get pods -l app=web-families -o wide

kubectl -n network-families-lab get pods -l app=web-families \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.podIPs[*]}{.ip}{" "}{end}{"\n"}{end}'

kubectl -n network-families-lab get endpointslices \
  -l kubernetes.io/service-name=web-families -o yaml
```

Record three **independent** facts:

1. **How many ClusterIPs does the Service have, and which families?**
2. **How many Pod IPs does the Pod have, and which families?**
3. **Which `addressType` values exist in EndpointSlice, and are matching endpoints Ready?**

Proceed to connectivity tests only when layers align. If only one family appears on Pods or Services, that is **evidence of limited dual-stack support**, not yet proof of a specific root cause; check CNI/platform capabilities.

### 10.6. Test DNS A/AAAA and HTTP with the Client Pod

In the lab namespace, the resolver normally finds the short Service name:

```bash
kubectl -n network-families-lab exec pod/dns-tool -- \
  nslookup web-families

# If your BusyBox nslookup build supports -type:
kubectl -n network-families-lab exec pod/dns-tool -- \
  nslookup -type=A web-families

kubectl -n network-families-lab exec pod/dns-tool -- \
  nslookup -type=AAAA web-families

# Test HTTP via Service name; client picks an address family itself
kubectl -n network-families-lab exec pod/dns-tool -- \
  wget -qO- http://web-families/
```

**Note:** some BusyBox `nslookup` builds vary in query-type flags or IPv6 support; if `-type=AAAA` is rejected by the binary, use an operations-approved DNS client rather than concluding DNS is broken.

If the Service name returns both A and AAAA while `wget` succeeds, that **does not prove both families connect**: the resolver/client may have used only one family. Explicitly test IPv4 and IPv6 with a supporting client while monitoring routes/EndpointSlices.

### 10.7. Per-Family Connectivity Test (Optional)

If your cluster has an approved client Pod supporting `curl -4`/`curl -6`, you may test:

```bash
# Example syntax run INSIDE a container with curl supporting IPv4/IPv6
curl -4 --fail --show-error http://web-families/
curl -6 --fail --show-error http://web-families/
```

These two commands **do not assume** lab BusyBox has `curl`. Run them only inside a container with `curl` and compatible stacks. When using literal IPv6 addresses, remember square brackets:

```text
http://[<actual-IPv6-ClusterIP>]:80/
```

Substitute the real Service address **before** running the tool. If `curl -4` succeeds while `curl -6` fails, do not blame CNI right away: inspect Pod IP, IPv6 EndpointSlice, Service dataplane, DNS, policies, listening sockets, and routes.

**Never use `kubectl port-forward` as end-to-end IPv6 Service proof**, because it tunnels over API/kubelet mechanisms that may skip the IPv6 Pod-to-Service routing path you intend to verify.

### 10.8. Lab Cleanup

```bash
kubectl -n network-families-lab delete -f network-families-lab.yaml
```

Delete the namespace only when **created solely by you** and confirmed to hold no one else's resources or data:

```bash
kubectl delete namespace network-families-lab
```

Never delete system services, change CIDRs, or swap CNI to "clean up a lab"; this exercise owns only resources created inside its dedicated namespace.

## 11. Migrating from IPv4-Only to Dual-Stack Layer by Layer

Production transitions must be treated as a **network/infrastructure project**, not a one-line Service patch.

### 11.1. Inventory Before Deciding

1. Identify current Kubernetes version, provider, CNI/IPAM, and dataplane.
2. Audit Node IPs, Pod CIDRs, Service CIDRs, VPC/on-prem subnets, routes, and firewalls.
3. Identify workloads with hard-coded IPs, IPv4-only allowlists, URL parsers broken on IPv6, IPv4-only binds, or IPv4-only API dependencies.
4. Inspect Ingress/Gateway/LBs, external DNS, NetworkPolicy, service mesh, and egress proxies.
5. Classify traffic across **Pod-to-Pod**, **Pod-to-Service**, **Pod-to-Internet**, **Internet-to-Service**, and **cross-cluster**.
6. Define SLO/rollback requirements and determine whether the platform supports **in-place dual-stack upgrade** or requires provisioning a new cluster and migrating workloads.

### 11.2. Recommended Rollout Sequence

```text
Inventory + CIDR design
          ↓
Verify cloud/VPC/node/CNI/dataplane IPv6 support
          ↓
Test dual-stack on a dedicated staging cluster/pool
          ↓
Measure Pod IPv4/IPv6 + Service ClusterIPs + EndpointSlices
          ↓
Test DNS A/AAAA + TCP HTTP per family
          ↓
Test NetworkPolicy/firewalls/MTU/ICMPv6
          ↓
Test Ingress/Gateway/LB and egress dependencies
          ↓
Canary workloads + monitor SLOs by address family
          ↓
Gradual production cutover per approved runbook
```

Some platforms **forbid changing CIDRs or IP modes on existing clusters**. In that case, the right path may be provisioning a new dual-stack cluster and migrating workloads via release/traffic cutover, rather than hand-editing control-plane settings.

### 11.3. Existing Services and Primary Family

Kubernetes allows adjusting certain `ipFamilyPolicy` settings once a cluster has two matching Service CIDRs, e.g., migrating a Service from single-stack to dual-stack. However:

- An existing Service's **primary family** has constraints and should not be changed arbitrarily.
- Inspect `clusterIPs` before and after to verify whether the secondary ClusterIP was allocated.
- Headless, ExternalName, NodePort/LoadBalancer Services, and cloud controllers carry distinct behaviors and constraints.
- Cluster upgrade and Service transition steps vary by version/setup.

**Never apply sample `ipFamilies`/`clusterIPs` patch commands on production** without a runbook, manifest backups, proper permissions, and confirmed platform upgrade support.

### 11.4. Rollback Strategy

Dual-stack rollback is not merely reverting a Service manifest. Once public AAAA records or IPv6 client paths are live, you need:

- A tested fallback path back to IPv4, accounting for external DNS TTL/caching.
- Valid IPv4 NetworkPolicies/firewalls and tracking of active sessions.
- Understanding that Service IPs can change on recreate; clients must rely on DNS names rather than static IPs.
- Saved CNI/node/LB configs and image versions to restore via **vendor-supported procedures**.
- Restraint against hastily tearing down IPv6 infrastructure while workloads/clients still depend on it or active sessions remain open.

Small Service changes may revert policies per API rules; IPAM/underlay/CNI changes may require a **separate reverse migration** rather than instant rollback.

## 12. Common Failure Matrix and Diagnosis

| Symptom | Likely Cause | Right Layer to Inspect |
| --- | --- | --- |
| `RequireDualStack` Service creation fails | Cluster lacks one Service CIDR family, schema/admission, or allocation failure | API errors, version, Service IP config |
| `PreferDualStack` gets only one ClusterIP | Platform is single-stack or cannot allocate secondary family | `spec.ipFamilies`/`clusterIPs` and actual capabilities |
| Node has IPv6, Pod has only IPv4 | CNI/IPAM not dual-stack yet or Pod networking restricted | `status.podIPs`, CNI/node pool config |
| Pod has two IPs, Service has only one | `ipFamilyPolicy: SingleStack` or Service IP allocation/policy | `spec.ipFamilyPolicy`, `ipFamilies`, `clusterIPs` |
| DNS returns A only, no AAAA | Service is IPv4-only, DNS config, or wrong client query | Service IP family and DNS lookup |
| DNS A/AAAA right, IPv6 HTTP fails | Pod endpoint/listener, proxy/dataplane, routes, or policies | IPv6 EndpointSlice, Pod IP, sockets, CNI |
| IPv6 works same-node, fails cross-node | Underlay routes, overlays, BGP, firewalls, or MTU | CNI and per-node routing |
| Small packets pass, large packets time out | MTU/PMTU, ICMPv6 Packet Too Big blocked | Actual MTU, tunnel overhead, firewalls/ICMPv6 |
| IPv6 fails to Internet, Pod-to-Pod IPv6 works | Egress routes, ULA/global IPv6, proxy/NAT64, or firewalls | Node/egress gateway, external DNS, return path |
| IPv4 works, IPv6 blocked by NetworkPolicy | IPv4-only rules or CNI mishandling IPv6 | Per-family policies and connectivity tests |
| IPv6 traffic bypasses expected policy | Firewalls/cloud ACLs lack matching IPv6 rules | Security groups, firewalls, CNI enforcement |
| Public hostname has AAAA yet users fail | LB/Gateway lacks IPv6 listener, TLS/firewalls, routes | Public DNS and independent frontend checks |
| `kubectl get svc` shows only one IP | Column displays primary ClusterIP only | Read `spec.clusterIPs` before jumping to conclusions |
| IPv6 Service has IP yet no IPv6 endpoints | Pod/CNI lacks IPv6 or EndpointSlice unready | `status.podIPs` and `EndpointSlice.addressType` |
| Dual-stack enabled, metrics/logs drop addresses | IPv4-only parsers, cardinality/wrong labels | Logging/tracing, URL/IP parsers, dashboard filters |

### 12.1. Runbook from API Down to Dataplane

**Step 1 — Context and resources**

```bash
kubectl config current-context
kubectl -n network-families-lab get pods,services -o wide
kubectl -n network-families-lab describe service web-families
```

**Step 2 — Cross-check Service, Pod, and EndpointSlice**

```bash
kubectl -n network-families-lab get service web-families -o yaml
kubectl -n network-families-lab get pods -l app=web-families -o yaml
kubectl -n network-families-lab get endpointslices \
  -l kubernetes.io/service-name=web-families -o yaml
```

**Step 3 — Check DNS, connectivity, and Events**

```bash
kubectl -n network-families-lab exec pod/dns-tool -- \
  nslookup web-families
kubectl -n network-families-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl -n network-families-lab describe deployment web-families
```

**Step 4 — With infrastructure permissions once the fault is scoped:** inspect logs/metrics of CNI, `kube-proxy` or alternative dataplane, CoreDNS, Node conditions, MTU/routes/firewalls, cloud LBs, and network flows. Never modify iptables/eBPF/routing in production without an approved procedure.

### 12.2. Three Scenario Analyses

**Scenario A — `PreferDualStack` Service receives only IPv4.** This can be a **valid fallback** if the cluster currently has one Service IP family. Verify API/capabilities first; never treat the declared policy as proof the cluster is dual-stack.

**Scenario B — Service has IPv4 and IPv6, DNS returns A and AAAA; IPv4 HTTP works, IPv6 HTTP times out.** Inspect IPv6 EndpointSlice and IPv6 Pod IP, followed by IPv6 listening socket, dataplane, NetworkPolicy, routes/MTU, and firewalls. **Never assume right DNS equals healthy network.**

**Scenario C — Internal IPv6 works, external Internet users cannot connect.** Inspect public AAAA DNS, LB/Gateway IPv6 listeners, cloud firewalls/ACLs, TLS, and return paths. **Internal dual-stack does not automatically enable Internet-facing IPv6.**

## 13. Principles for Safe Dual-Stack Operations

1. **Do not substitute field names for evidence:** verify Service `clusterIPs`, Pod `podIPs`, and EndpointSlices.
2. **Test each IP family separately:** DNS A/AAAA, TCP/HTTP, TLS, and real paths; use `-4`/`-6` clients where appropriate.
3. **Separate frontend from backend:** a dual-stack Service does not guarantee a public dual-stack LB, and vice versa.
4. **Respect your platform's CNI/dataplane:** never apply instructions for plugin A onto plugin B.
5. **Manage IPAM/CIDRs deliberately:** avoid overlapping Pod/Service/VPC/on-prem ranges, and size capacity for scale-out and node pools.
6. **Verify MTU/ICMPv6:** do not block essential network control messages, especially Path MTU Discovery.
7. **Audit security across both families:** NetworkPolicies, firewalls, egress, WAF, and audits/metrics must cover both IPv4 and IPv6.
8. **Avoid hard-coded IPs:** use DNS/Service discovery with sensible client fallback and caching.
9. **Keep applications compatible:** bind IPv6 sockets where needed, handle `[IPv6]` in URLs/logs, and test IPv4-only dependencies.
10. **Watch rollout effects:** new Pods may select different families, Service endpoints shift, and HPA/scheduling/capacity must remain healthy.
11. **Maintain a realistic rollback plan:** including DNS TTLs, LBs, routes, CNI, and inter-cluster migration if needed.
12. **Do not modify infrastructure just for a lab:** create isolated Services/Pods and gather evidence before requesting control-plane/CNI changes.

## 14. Self-Check Questions

1. How do IPv4 and IPv6 differ in address length, notation, and common infrastructure requirements?
2. Does dual-stack mean every Service and Pod in the cluster gets two addresses?
3. How do `status.podIP` and `status.podIPs[]` differ when inspecting dual-stack Pods?
4. Why might `kubectl get service -o wide` hide a dual-stack Service's full ClusterIPs?
5. Distinguish `SingleStack`, `PreferDualStack`, and `RequireDualStack`. Which policy allows falling back to one family?
6. How do `spec.ipFamilies` and `spec.clusterIPs` relate in ordering?
7. A Service has IPv4 and IPv6 ClusterIPs while Pods have only IPv4. Can you assume the IPv6 frontend works?
8. What does `EndpointSlice.addressType` help diagnose?
9. What are DNS A and AAAA? Why does returning AAAA not prove IPv6 HTTP works?
10. Is an IPv6 `InternalIP` on a Node enough to guarantee CNI allocates IPv6 to Pods?
11. Why can an IPv6 connection pass small packets yet time out on large payloads?
12. If a NetworkPolicy checks only IPv4 `ipBlock`s, what risk arises when Pods gain IPv6?
13. Why does a dual-stack Service not imply LoadBalancer/Ingress has public IPv6?
14. In an IPv6-only environment needing to call an IPv4-only API, what extra mechanism may be needed?
15. For an existing IPv4-only cluster, which verification steps are mandatory before enabling dual-stack in production?
16. A `PreferDualStack` Service has one IPv4 ClusterIP. What must you check before calling this a bug?

**Answer hints:** (1) IPv4 is 32-bit; IPv6 is 128-bit and requires proper routing/Neighbor Discovery/ICMPv6/PMTU. (2) No, individual Pods/Services depend on policies and CNI/infrastructure. (3) `podIP` is primary; `podIPs` lists all allocated addresses. (4) The column normally shows only primary; check `clusterIPs`. (5) `SingleStack` uses one family, `PreferDualStack` prefers two with fallback, `RequireDualStack` mandates both. (6) Matching ordered family-to-IP mapping; the first element is primary. (7) No; endpoints and cross-family routing mechanisms matter. (8) Distinguishes IPv4 vs. IPv6 endpoints and readiness. (9) A returns IPv4, AAAA returns IPv6; dataplane, sockets, policies, and routes still matter. (10) No; verify CNI/IPAM and Pod IPs. (11) MTU/PMTUD and ICMPv6 Packet Too Big. (12) It may fail to block IPv6 traffic or block unexpectedly depending on policy/CNI. (13) Public frontends need separate listeners/LBs and firewalls. (14) NAT64/DNS64 or a supporting proxy if architected. (15) Inventory, CIDR design, CNI/node/dataplane, DNS/EndpointSlice, policies, routing, LBs, load tests, and rollback. (16) Check cluster dual-family Service CIDR support, platform capability, `ipFamilies`/`clusterIPs`, and live cluster state.

**Key takeaway:** **IPv4/IPv6 dual-stack is a capability of the entire networking chain, not just a YAML field.** Verify in order: **Pod IPs → Service IP families/ClusterIPs → EndpointSlices → DNS A/AAAA → per-family connectivity → CNI/routes/MTU/NetworkPolicy → Gateway/LB/egress**. `PreferDualStack` allows fallback, while `RequireDualStack` asserts a strict requirement for the Service on supporting clusters. API acceptance of a configuration is only the **first step**; real connectivity and safe operability determine whether dual-stack is truly ready.
