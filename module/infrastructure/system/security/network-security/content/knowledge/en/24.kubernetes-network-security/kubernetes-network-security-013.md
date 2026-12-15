# Node Network and `hostNetwork`

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Kubernetes Network Security  
> **Lesson:** Analyze **Kubernetes node networking** and the `hostNetwork` option from the perspective of operations, routing, isolation, firewalls, connection authentication, and defense in depth. Connects knowledge across segmentation, firewalls, VPNs, IDS/IPS, DNS, TLS/mTLS, container security, and cloud architecture.

## Learning Objectives

After this lesson, the reader can:

1. Distinguish **node network namespace**, **Pod network namespace**, **Pod IP**, **node IP**, **Service ClusterIP**, **host port**, and **node-local endpoints**.
2. Trace the packet path from a normal Pod to the node, another Pod, a Service, or the Internet, along with the roles of CNI, routing, NAT, and host firewalls.
3. Explain accurately the consequences of `hostNetwork: true` regarding `localhost`, IPs, socket/port namespaces, DNS, and traffic observability.
4. Distinguish `hostNetwork` from `hostPort`, Service `NodePort`, `LoadBalancer`, `hostPath`, `hostPID`, and `privileged`.
5. Identify valid host-networking use cases for node agents, CNI/observability, DNS, or infrastructure components; evaluate lower-privilege alternatives.
6. Design appropriate protections where **ordinary NetworkPolicy does not cover node/host paths as expected**.
7. Analyze risks to kubelet, runtime sockets, host-local admin APIs, cloud metadata, internal networks, and endpoints exposed on node interfaces.
8. Observe and test network paths, DNS, TLS, and authorization in authorized labs; build rollouts, incident playbooks, and checklists.

## 1. Why Are Node Networks and `hostNetwork` Security Boundaries?

A Kubernetes node is a physical machine or VM running kubelet, the container runtime, and networking components. It has network interfaces, IP addresses, routing tables, listening sockets, firewalls, and services holding privileges over the **entire node**. Ordinary Pods use an **isolated network namespace**, giving them their own addresses and loopback separate from the node.

When `hostNetwork` is enabled, a Pod uses the **node's network namespace** instead of a separate Pod network namespace under the standard model. This may be necessary for certain node agents, yet it introduces critical changes:

- The Pod can connect to listeners on the node's `127.0.0.1`/`::1`.
- The Pod shares the **port space** with other node processes/agents.
- A Pod listener bound to `0.0.0.0` can become reachable over node interfaces permitted by policy.
- Certain **Pod-level CNI/NetworkPolicy** controls no longer have the same effect as on Pods with isolated network namespaces.
- Traffic may carry the **node IP** instead of a distinct Pod IP, changing logging, source allowlists, and attribution.
- Combined with elevated Linux capabilities, host mounts, or high-privilege service accounts, the blast radius can grow substantially.

**Key message:** `hostNetwork` **is not automatically a container escape**, nor does it automatically grant root privileges, host filesystem access, or Kubernetes admin rights. It **changes the network surface and trust boundary**, so it must be evaluated alongside authentication, kernel capabilities, host firewalls, IAM, workload roles, and real network paths.

## 2. Terminology: Which IP and Namespace Belongs to Whom?

| Object | Meaning | Security Question |
|---|---|---|
| **Node IP** | Node address on internal/external interfaces per topology | Are node ports reachable from Pods, VPC, VPN, or the Internet? |
| **Host network namespace** | Node's network interfaces, routes, sockets, and loopback | Which Pods are allowed to share this space? |
| **Pod IP** | Address assigned to a Pod in the normal Pod network | Which namespace/identity does the Pod belong to? |
| **Service ClusterIP** | Virtual IP of a Kubernetes Service forwarded to endpoints by dataplane | Are there route/service policies beyond Pod IP? |
| **NodePort** | Port on nodes exposing a Kubernetes Service | Can direct node access bypass Ingress/WAF? |
| **hostPort** | Maps a node port to a Pod container port per implementation | Does it create an unintended listener/exposure? |
| **hostNetwork** | Pod shares the node's network namespace | Does it collide on ports or reach node loopback services? |
| **hostPath** | Mounts a host filesystem path into a container | Not equivalent to `hostNetwork`, though risk compounds when combined |
| **hostPID/hostIPC** | Shares host process or IPC namespaces per config | Not automatically enabled with `hostNetwork` |
| **CNI plugin** | Sets up Pod networking and optionally enforces policies | Does the policy engine cover host traffic and `hostNetwork`? |
| **Host firewall** | Rules enforced at the node network stack/hooks | Does it protect both IPv4/IPv6, all interfaces, and node-local flows? |
| **mTLS/service identity** | Verifies endpoints and workloads via credentials | What may the caller do, not merely where can it connect? |

### Three Directions to Distinguish

**Pod → node:** a normal Pod calls the node's IP or a node-local service. The node may **only forward** or act as the **final destination**.

**Node → Pod:** kubelet, a monitoring agent, or a host process connects to a Pod. NetworkPolicy for node-local/host traffic may have exceptions under Kubernetes and CNI semantics.

**`hostNetwork` Pod → node service:** a process inside the Pod shares the node network namespace and can call host `localhost` directly. This is **not** the same datapath as normal Pods traversing veth/overlays.

## 3. Linux Network Namespaces Determine `localhost`

A Linux network namespace contains network devices, routes, sockets, firewall state, and a loopback interface. Containers/Pods can share or isolate network namespaces depending on configuration.

```mermaid
flowchart LR
    subgraph HOST["Node: host network namespace"]
       HLO["Host lo 127.0.0.1 / ::1"]
       NIC["Node NIC / node IP"]
       HAPI["Node-local service / kubelet / agent"]
       HLO --> HAPI
       NIC --> HAPI
    end
    subgraph POD["Normal Pod network namespace"]
       PLO["Pod lo 127.0.0.1 / ::1"]
       ETH["Pod eth0 / Pod IP"]
       APP["App and sidecar"]
       APP --> PLO
       APP --> ETH
    end
    ETH <-->|"CNI veth/routing/overlay"| NIC
    HM["hostNetwork Pod process"]
    HM -->|"Shares host lo"| HLO
    HM -->|"Shares node interfaces"| NIC
```

### `localhost` Rules

- Normal Pod: `localhost` resolves inside **that Pod's network namespace**. Containers within the same Pod typically share loopback and Pod IP.
- Different Pods, even on the same node: hold **distinct network namespaces** unless using host networking.
- Node host processes: `localhost` resolves to the node loopback.
- `hostNetwork: true`: the Pod's `localhost` points to the **node loopback** by sharing the host network namespace.
- In Windows or alternative runtime environments, network/namespace configuration can differ; confirm supported OS and plugin behavior.

**Do not use** a `curl localhost` test inside an ordinary Pod to conclude whether node-local kubelet or agents are reachable. Identify the actual process, namespace, and target first.

## 4. Packet Path of an Ordinary Pod

Kubernetes typically deploys Pods with isolated network namespaces where each Pod sends/receives cluster traffic via CNI. Plugins may use veth, bridges, overlays, direct routing, or eBPF. There is no single fixed datapath diagram across all clusters.

```mermaid
flowchart LR
    P["Application Pod IP"]
    NS["Pod route / veth or equivalent"]
    DATAPATH["Node CNI dataplane"]
    H["Node-local host service"]
    S["Service VIP / endpoint Pod"]
    V["VPC/VNet/Internet"]
    SEC["CNI and host/cloud policy hooks"]
    P --> NS --> DATAPATH
    DATAPATH --> SEC
    SEC -->|"If destination is node IP"| H
    SEC -->|"If destination is Service/Pod"| S
    SEC -->|"If external route exists"| V
```

### Classify Flows by Final Destination

| Example | What Role Does the Node Play? | Controls |
|---|---|---|
| Pod A → Pod B same node | Node may handle local forwarding/datapath | CNI policy between both Pods when enforced |
| Pod A → Pod B different node | Node forwards packets to destination node | Routing/overlay, CNI policy, node network |
| Pod → ClusterIP | Node/datapath may DNAT to endpoint | Service routing, CNI policy, and app authz |
| Pod → node-private-IP:port | **Final destination may be a node socket** | Host firewall, CNI host policy, service auth |
| Pod → Internet SaaS | Node acts as gateway/forwarder | Pod egress + cloud firewall/proxy + IAM |
| Pod → cloud metadata | Provider-specific endpoint, typically internal | Metadata controls, host/CNI/firewall, and least-privilege IAM |

A packet traversing the node kernel does not mean a node process receives it; distinguish **local delivery** from **forwarding** before selecting firewall rules.

## 5. Nodes Have Multiple Interfaces and Multiple Trust Zones

A single node may simultaneously host:

- A management interface and IP address for internal control.
- A workload interface or primary VPC subnet.
- Loopback `lo` with `127.0.0.1`/`::1`.
- Overlay/CNI/bridge interfaces, tunnels, or veth pairs.
- Links to a service mesh node agent or egress proxy.
- VPN/peering/transit routes to other networks.
- IPv6 interfaces alongside IPv4.
- Public/LoadBalancer/secondary NIC addresses where provisioned by architecture.

### How This Affects Port Binding

A service binding `0.0.0.0:9443` listens on all eligible **IPv4 addresses** in the namespace; if the node holds addresses reachable from external networks, exposure may widen unintentionally. A listener on `[::]:9443` uses the IPv6 wildcard with dual-stack behavior depending on OS/socket options, requiring separate review.

**Never treat "node IP" as a single security principal.** The same node can host multiple tenants and interfaces. Map paths by **source zone, destination interface, port, workload identity, and enforced policy**.

## 6. How Normal Pods Differ from `hostNetwork` Pods

| Attribute | Normal Pod Network | `hostNetwork: true` Pod |
|---|---|---|
| Network namespace | Dedicated to Pod (shared among Pod containers) | Uses node/host namespace |
| Workload IP | Pod IP via CNI | Typically reflects node IP; no separate Pod IP in standard way |
| `localhost` | Pod loopback | Node loopback |
| Port namespace | Independent across Pods | Shared with node processes and other `hostNetwork` Pods |
| Listener on `0.0.0.0` | Interfaces inside Pod namespace | Node interfaces; can be broadly exposed |
| CNI virtual interface | Typically Pod veth/overlay interface | Does not traverse standard Pod veth path |
| Standard NetworkPolicy | Generally enforced by CNI within noted bounds | Cannot assume identical semantics or coverage |
| Node process reachability | Via routing and host firewall | Directly over node loopback |
| DNS profile | Per `dnsPolicy`/kubelet config | Watch for `ClusterFirstWithHostNet` |
| Source IP logging | Pod IP tieable to identity | Many flows appear as node IP, needing extra attribution |

**"Typically" is intentional:** IPv4/IPv6, Windows nodes, container runtimes, CNIs, datapaths, and identity mechanisms vary across versions. Verify **actual facts** from `PodSpec`, node runtime, and flow logs.

## 7. What Does `hostNetwork: true` Do in `PodSpec`?

Minimal example for **reading configuration**, not a recommendation for direct production deployment:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostnet-observer
  namespace: lab-only
  labels:
    app: hostnet-observer
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  containers:
    - name: observer
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        runAsNonRoot: true
        runAsUser: 10001
```

### Precise Explanation

- `hostNetwork: true` shares the **host network namespace**.
- `dnsPolicy: ClusterFirstWithHostNet` is selected to support Kubernetes cluster DNS for `hostNetwork` Pods when appropriate.
- `capabilities.drop: ["ALL"]` and `runAsNonRoot` reduce some process rights, **but do not restore network namespace isolation**.
- The BusyBox image merely runs `sleep` in this example; **it grants no admin endpoint**.
- Clusters enforcing **Pod Security Admission Restricted/Baseline** may reject the `PodSpec` because of `hostNetwork`, despite tight `securityContext` settings.
- Neither `hostPID`, `hostIPC`, nor `hostPath` is in the manifest; those fields are not automatically enabled by `hostNetwork`.

**Do not run this manifest in a production cluster** without an approved requirement and exemption. When inspecting configurations, use `kubectl get pod -o yaml/jsonpath` without launching new Pods.

## 8. `localhost` in a `hostNetwork` Pod Can See Node Services

Suppose a node has a service listening on `127.0.0.1:9100` for internal metrics.

- Normal Pod: `127.0.0.1:9100` is the **Pod loopback**; it does not directly reach the node metrics service.
- `hostNetwork` Pod: `127.0.0.1:9100` is the **node loopback**; if socket permissions and credentials allow, processes in the Pod can connect.

### Associated Risks

- Host services may have been designed assuming "`localhost` is a trusted caller".
- A `hostNetwork` application vulnerable to SSRF can reach node-local HTTP endpoints impossible to hit from an isolated Pod namespace.
- An unauthenticated debug API or sensitive operation may be called by an unauthorized workload.
- When multiple `hostNetwork` Pods run on a node, ports and loopback are shared; exposing one listener affects multiple processes.

**Enforce authn/authz on host services, host-level policies, and strict workload permissions**, rather than relying on loopback binding when untrusted `hostNetwork` Pods exist.

### Loopback Isolation Is Not Authorization

Even when a node listener binds strictly to `127.0.0.1`, any Pod permitted into that network namespace becomes a local caller. Host-local control endpoints must be designed for **the real set of callers**, never assuming "only the host admin exists there".

## 9. DNS for `hostNetwork` Pods

Kubernetes offers `dnsPolicy` options in `PodSpec`. Common values:

| Value | Basic Meaning | Notes for `hostNetwork` |
|---|---|---|
| `ClusterFirst` | Prefers cluster DNS for Service names normally | Under `hostNetwork`, behavior may differ from normal Pods; see `ClusterFirstWithHostNet` |
| `ClusterFirstWithHostNet` | Cluster-first DNS supporting `hostNetwork` Pods | Apply only when cluster DNS is needed in host namespace |
| `Default` | Inherits node/kubelet DNS settings | Does not guarantee `*.svc.cluster.local` resolution unless node resolver supports it |
| `None` | Uses DNS settings declared in `dnsConfig` | Requires accurate explicit DNS configuration and management |

### Common Scenario

A `hostNetwork` node agent needs to call a Kubernetes Service via `telemetry.monitoring.svc.cluster.local`. With an unsuitable `dnsPolicy`, queries may hit the node resolver, which knows nothing about the Kubernetes service domain.

**Resolution:** Check `dnsPolicy`, `/etc/resolv.conf` inside the container if authorized, kubelet/CoreDNS/NodeLocal DNSCache configs, namespace search domains, and the network path to DNS. **Never enable `hostNetwork` merely to fix a DNS issue** on a Pod that does not need node network namespaces.

### DNS Security

- Govern permitted DNS resolvers; never treat internal names as access control.
- `hostNetwork` Pods may follow node routes/resolvers depending on configuration.
- CNI Pod egress policies may not govern that DNS path identically to normal Pods.
- When using TLS for services discovered by DNS, verify expected hostnames/SANs; never disable certificate verification to bypass DNS mismatches.
- Monitor DNS anomalies on node/`hostNetwork` agents and protect node-local DNS caches.

## 10. `hostNetwork` Differs from `hostPort`, `NodePort`, and `LoadBalancer`

| Mechanism | Purpose | App Pod Network Namespace | Primary Risk |
|---|---|---|---|
| **`hostNetwork`** | Pod uses host network namespace | **Shared with host** | Node loopback access, port collisions, host exposure |
| **`hostPort`** | Maps a node port to a container port | **Normally still isolated** | Host-facing port exposure, scheduling limits |
| **Service `NodePort`** | Exposes a Service via ports on nodes | **Normally still isolated** | Direct node-IP path potentially bypassing L7 gateway |
| **Service `LoadBalancer`** | Exposes a Service via external/internal cloud LB | **Normally isolated** | Public/private exposure via cloud and Service config |
| **Service `ClusterIP`** | Virtual IP to Pod endpoints inside cluster | **Isolated** | Overly broad internal reachability without policy |
| **Ingress / Gateway API** | L7/L4 routing per implementation | **Isolated for app Pod** | Auth/WAF policy drift, bypass via alternate Service |

A `hostNetwork` Pod does not need `hostPort` to listen on node ports because **it already uses the node's port namespace**. In Kubernetes, `hostPort` and `containerPort` carry validation/consistency rules under `hostNetwork`; **do not invent arbitrary port mappings**.

### Three Questions

1. **Who opens the socket?** Pod process, kube-proxy, CNI dataplane, cloud LB, or host process?
2. **Where is the namespace/network scope?** Isolated Pod IP or node namespace?
3. **Which sources are reachable?** Node loopback, cluster, VPC, VPN, or public Internet?

Merely answering "port 8443 is open" is insufficient for a security assessment.

## 11. Port Collisions and Pod Scheduling

When two `hostNetwork` processes on the same node try to bind **incompatible identical port/protocol/address combinations**, one fails to bind. For example, two DaemonSets or Deployment replicas both listening on TCP 9443 across all node interfaces.

### Key Facts

- Separate Pods with isolated network namespaces can bind **identical port numbers** without conflict.
- `hostNetwork` Pods share the port space with node processes and with one another.
- The scheduler accounts for declared `hostPort`s, yet **cannot infer every socket a program opens at runtime** if undeclared.
- A Pod may run on node A while failing on node B because node B already hosts a listener on that port.
- Scaling out must factor in node placement, DaemonSet scheduling, and port allocation.
- A UDP listener and a TCP listener on the same port number do not necessarily conflict; **protocol and bind address** matter.
- IPv4 wildcards and IPv6 wildcards can interact depending on kernel/socket dual-stack settings.

### Symptoms

- `bind: address already in use`.
- Pod status `Running` with container restart loops as the app fails binding its port.
- Health checks failing on only a subset of nodes.
- During rolling updates, the new replica fails starting before the old replica releases its socket.
- A node agent process gets disrupted when a new workload grabs its port.

### Operations

- Inventory ports used by node agents and `hostNetwork` workloads.
- Use **node labels, affinity, DaemonSets**, or disciplined port allocation.
- Configure rollout strategies so two instances do not claim the same port unless supported.
- Never run `kill -9` or stop system agents to resolve collisions without assessing impact.
- Collect service logs and socket ownership rather than immediately blaming NetworkPolicy.

## 12. DaemonSets and Legitimate Use Cases for Node Networking

Certain node-level workloads may genuinely need host networking because their duties belong to the node itself:

- DNS caching or dedicated node-local network services.
- CNI datapath/host network agents per plugin architecture.
- Network observability/IDS sensors authorized to observe specific interfaces.
- Host metrics/log collectors listening on node endpoints.
- BGP/route speakers or LB node agents in bare-metal/private cloud setups.
- Network troubleshooting DaemonSets inside **strictly governed operational environments**.

**Not every DaemonSet needs `hostNetwork`.** A log-shipping agent pushing to a collector can run on the normal Pod network; a sensor needing host interfaces might require alternative permissions or architectures. Verify actual requirements and pick the **least-privileged design**.

### Use-Case Approval Checklist

1. Why cannot normal Pod networking satisfy the requirement? Can the node service sit behind an authenticated gateway?
2. Is the host network namespace needed for an **inbound listener**, **packet visibility**, or merely DNS?
3. Does the agent require `NET_ADMIN`, `NET_RAW`, `hostPath`, or `privileged`? If so, what justifies each one?
4. Which ports bind on which interfaces? Can it bind restricted IPs/`localhost`?
5. Will Pod Security Admission reject it? Who approves the exemption?
6. Do logs/telemetry confirm the agent does not access metadata/kubelet outside its scope?
7. How do CNI host policies and host firewalls protect the node agent?
8. Do node replacements and rolling updates preserve policies without triggering port collisions?

## 13. Node Network Services Are Assets of Varying Sensitivity

| Service / Access Point | Risk If Reachable Uncontrolled | Controls |
|---|---|---|
| **Kubelet API** | Node/pod management, workload exposure per permissions | Authn/authz, host firewall, least privilege, audit |
| **Container runtime API/socket** | Container, image, mount, and runtime control | Never expose broadly via TCP; Unix socket ACLs and narrow proxies |
| **Node admin/SSH** | Lateral movement or OS administration | Bastion, MFA/PAM, management-zone firewalls |
| **Cloud metadata/identity service** | Credentials or host/workload config exposure | Provider metadata protections, scoped workload IAM |
| **NodeLocal DNSCache** | Service discovery, DNS visibility/abuse | Authorized callers only, resolver policy, quotas |
| **Metrics/log agent** | Topology/telemetry leakage and DoS risk | Auth, endpoint scoping, rate limits, secret redaction |
| **CNI/mesh control endpoint** | Altering policies, tunnels, or service routing | Block admin interfaces, workload separation |
| **Host database/cache** | Data leakage or state tampering | Narrow binding, TLS, ACLs, app authz |
| **Debug/profiling endpoint** | Exposing process state or admin actions | Disable in production or restrict to management only |
| **Generic node port listener** | Service reachability outside intended design | Host/cloud firewalls and admission |

**Network reachability to an endpoint does not prove caller authorization.** Risk assessment must separate reachability, server authentication, client authorization, and permitted operations.

## 14. Socket Binding in the Host Namespace: Exposure Expansion Points

A `hostNetwork` Pod binds sockets using the node's interfaces and routes:

```text
Host network namespace (example):
  lo       127.0.0.1 / ::1
  eth0     10.20.0.12
  eth1     192.0.2.10 (documentation address example only)
  cni0     CNI address managed by plugin

Server binds:
  127.0.0.1:9443  -> host IPv4 loopback
  10.20.0.12:9443 -> specific host interface
  0.0.0.0:9443    -> all eligible host IPv4 addresses
  [::]:9443       -> IPv6 wildcard, dual-stack per socket settings
```

**The `192.0.2.0/24` block is TEST-NET-1 for documentation only**, not a production public IP.

### Host Service Exposure Review

- Is the listener meant only for local agents, or also remote Pods/VPC?
- Is binding `127.0.0.1` enough if untrusted `hostNetwork` Pods coexist?
- If binding `0.0.0.0`, do cloud security groups/host firewalls block external sources?
- Is an IPv6 wildcard listener active alongside IPv4?
- Are node addresses reachable across VPNs, peering, or partner networks?
- Does the service enforce strong authentication, or rely solely on source IP?
- Do NodePort/LoadBalancer/ingress paths expose additional routes to the same process?

**Never "fix" reachability bugs by switching every listener to `0.0.0.0`** without auditing traffic sources and firewalls.

## 15. Host Networking and Kubernetes NetworkPolicy

Standard Kubernetes `NetworkPolicy` primarily describes **Pod ingress/egress isolation** by labels, namespaces, IP blocks, and ports; the **specific CNI** performs enforcement.

### An Important Limitation

When a Pod uses the host network namespace, traffic may bypass the **same Pod-veth datapath** and normal Pod NetworkPolicy hooks. Some plugins provide dedicated host-policy mechanisms or recognize `hostNetwork` traffic differently; never assume **every CNI applies identical NetworkPolicy** semantics to `hostNetwork` Pods.

Furthermore, under the Kubernetes model, traffic between a Pod and the **node hosting it** is a special case, so **default-deny Pod NetworkPolicy is not portable proof that all Pod↔local-node traffic is blocked**.

### Coverage Matrix to Verify

| Flow | Standard NetworkPolicy | Extra Layers to Check |
|---|---|---|
| Normal Pod A → Pod B | Governed on ingress/egress when CNI supports it | mTLS and app authorization |
| Normal Pod → Service backend Pod | Typically governed, factoring in NAT | Service path tests and CNI flow logs |
| Normal Pod → local node service | Special cases/exceptions; do not assume complete block | Host firewall/CNI host policy, service auth |
| `hostNetwork` Pod → node loopback | Cannot assume Pod-level NP protects | Host firewall/endpoint permissions/auth |
| `hostNetwork` Pod → normal Pod | Depends on CNI identity/node traffic semantics | Host controls, app authz, effective-flow tests |
| Pod → metadata/peered VPC | Depends on routing/CNI/cloud | Cloud firewalls, node policies, workload IAM |
| Internet → node listener | Beyond Pod NP acting as general firewall | Cloud SG/NACL, host firewall, WAF/gateway |

**A valid `NetworkPolicy` YAML file is not a node-network safety certificate.** Test empirically whenever `hostNetwork` is involved.

## 16. Host Firewalls, Netfilter, and eBPF

On Linux, network filtering occurs across multiple hooks and layers:

- **INPUT:** local delivery to sockets in the host network namespace along typical netfilter paths.
- **FORWARD:** host forwarding packets between interfaces/networks.
- **OUTPUT:** packets originating from the host network namespace along netfilter paths.
- **PREROUTING/POSTROUTING:** routing/NAT processing depending on kernel configuration.
- **Bridge netfilter, tc/eBPF, XDP, and CNI hooks:** may enforce at layers different from the `iptables` chain an operator expects.

**Never declare "Pod-to-host always hits INPUT" or "`hostNetwork` Pod-to-Pod always hits OUTPUT" for every plugin.** CNI, NAT, overlays, eBPF, node-local redirection, and service meshes alter packet paths. Rely on **datapath flow tracing/counters**.

### Secure Deployment Model

- Restrict management ports by node zone and source identity.
- Permit only necessary agent/service ports rather than broad inbound access.
- Block direct access to runtime/kubelet debug/admin ports from application zones.
- Enable consistent policies for both IPv4 and IPv6.
- Keep stateful return flows working for legitimate traffic.
- Apply node-protection policies **outside Pod NetworkPolicy** whenever `hostNetwork` exists.
- Prevent auto-generated agent/Docker/CNI rules from accidentally overriding host firewall policy.
- Use IaC/versioning/rollback and canaries before cluster-wide rule changes.

### Enforcement Is Not Source-IP Identity

An allow rule `src=10.244.0.0/16` may permit far too many cluster Pods, and source IPs may be NATted. Protect management endpoints with **credentials/service identity and authorization**, not subnet-based trust.

## 17. Service Routing, kube-proxy, eBPF, and Node-Local Traffic

A Service ClusterIP is delivered to Pod endpoints by the dataplane—via `iptables`/IPVS kube-proxy or eBPF/CNI replacements depending on cluster setup.

```mermaid
flowchart LR
    SRC["Caller Pod"]
    VIP["ClusterIP / NodePort / LoadBalancer Service"]
    NAT["Service dataplane / NAT / routing"]
    DST["Endpoint Pod"]
    FW["Host firewall / CNI hooks"]
    SRC --> VIP --> NAT --> FW --> DST
```

**Diagram is illustrative and does not assert exact ordering** between NAT and security checks across all CNIs.

### How `hostNetwork` Changes Observation

- A `hostNetwork` caller's source IP may be the node IP rather than a dedicated Pod IP.
- A `hostNetwork` listener can receive requests directly via node interfaces without any Kubernetes Service.
- A Service targeting `hostNetwork` Pods can exhibit non-standard endpoint semantics.
- Kube-proxy/Service routing may deliver remote Pod traffic to a node service over paths needing separate control.
- NodePort/LoadBalancer source IPs may change due to SNAT or cloud LBs; never treat HTTP-header IPs as L3 proof.
- Conntrack/firewall state can behave differently during route shifts in rolling updates/HA events.

### Do Not Confuse Control-Plane Objects with Data-Plane Reality

Kubernetes API `Service`/`EndpointSlice` objects express traffic distribution intent; **flow logs** reveal actual packet paths, and application logs/identities show who was authorized to act.

## 18. Kubelet, Runtime APIs, and Node Privileges

Kubelet and the container runtime wield major authority over nodes and workloads. Management interfaces must be locked down at both the network boundary and service authorization layer.

### Kubelet

- Never expose the kubelet API to Pods or the Internet beyond governed operational needs.
- Enforce enabled authentication/authorization, TLS, and appropriate RBAC/node authorization.
- Disable legacy read-only/insecure ports if present or lingering from old configs.
- Do not assume one default kubelet port holds across all clusters; verify ports/listeners from **live configuration**.
- Enable auditing and alert on anomalous connection sources.

### Container Runtime Sockets

Sockets such as `/run/containerd/containerd.sock` or Docker sockets are **highly sensitive control interfaces**, depending on the runtime. Mounting them into a container via `hostPath` or exposing TCP APIs grants immense power far exceeding an HTTP metrics endpoint.

**Never mount runtime sockets into untrusted Pods** merely to "list running containers". Use a narrowly scoped read agent/API with real authorization when business logic genuinely needs metadata.

### Relationship Between `hostNetwork` and `hostPath`

- `hostNetwork` does not automatically mount the host filesystem.
- `hostPath` does not automatically place a Pod in the host network namespace.
- **Combining** them or adding `privileged`/`NET_ADMIN`/`NET_RAW` multiplies risk dramatically.
- Evaluate **Pod Security Admission, RBAC, workload identity, host firewalls, and kernel privileges** together.

## 19. Cloud Metadata, IAM, and Container-to-Node Reachability

A Pod can reach cloud metadata services via provider-specific routes, node-local/link-local addresses, or identity proxies depending on the cloud. This is not always a connection to a listening process inside the node.

### Threat Model for a `hostNetwork` Pod

If a Pod can reach metadata or local identity agents, an SSRF bug or HTTP client misconfiguration can steer requests to unintended endpoints. Impact depends on:

- Permissions attached to the workload/node IAM role.
- Enabled metadata protections (session tokens, hop limits).
- IPv4/IPv6 provider routes and endpoints.
- Token/service-account credentials accessible in the Pod filesystem.
- Host/CNI/firewall restrictions blocking unneeded paths.
- Whether API/metadata endpoints enforce credentials, session tokens, and authorization.

### Defenses

1. Separate node instance roles from Pod identities under least privilege.
2. Never attach high-privilege cloud credentials to URL fetchers, renderers, or public APIs.
3. Enforce provider metadata hardening mechanisms as designed.
4. Apply host/CNI/cloud network restrictions around metadata ranges where viable.
5. Isolate untrusted workloads and deny `hostNetwork` unless strictly required.
6. Monitor anomalous identity usage via node/network sensors.
7. Maintain credential revocation/rotation runbooks for suspected exposure.

**Never probe production metadata endpoints outside authorized scope.** Use stub/mock endpoints or control-plane policy checks in labs.

## 20. Service Mesh, mTLS, and `hostNetwork` Bypass Risks

Service meshes typically provide mTLS/workload identity, traffic routing, and L7 authorization via sidecars or ambient datapaths.

### Points Requiring Verification

`hostNetwork` Pods may bypass **traffic interception, sidecar redirection, or identity attachment** applied to normal namespace-isolated Pods. Support and exclusions vary by mesh product.

| Question | Why It Matters |
|---|---|
| Does the mesh identify/issue identity to `hostNetwork` Pods? | Do not assume solely from injection labels |
| Does outbound traffic traverse the proxy/ambient datapath? | Bypasses strip mTLS, policies, and audits |
| Do host-bound listeners require client mTLS? | Node reachability does not verify peer trust |
| Does mesh authorization enforce on node-local/loopback flows? | Many meshes enforce only on intercepted traffic |
| Do CNI NetworkPolicies cover direct node-IP routes? | One layer's gap requires another layer to compensate |
| Does proxy failover fail open to direct paths? | Loses PEP enforcement during proxy outages |

**mTLS alone does not grant business authorization.** Target services must still check principals and allowed operations/resources, while NetworkPolicy and host firewalls restrict where connections can go.

## 21. STRIDE Threat Modeling for Node Networks

A `hostNetwork` Pod shifts attacker preconditions: compromising the workload places the adversary in the same network namespace as node agents. **Reachability does not automatically execute privileged actions**, yet expands the reachable endpoint surface.

| STRIDE | Practical Risk | Controls |
|---|---|---|
| **Spoofing** | Process in `hostNetwork` Pod impersonates local agent or spoofs identity headers | mTLS/workload identity, verify caller principal at host service |
| **Tampering** | With `NET_ADMIN`/`privileged`, workload attempts editing routes/firewalls/network settings | Reduce Linux capabilities, admission, host integrity monitoring |
| **Repudiation** | Host logs show only node IP, obscuring which Pod/process called | Per-Pod/process identity, eBPF auditing, runtime metadata correlation |
| **Information Disclosure** | Host debug/metrics, metadata, or internal APIs expose sensitive data | Host firewall, isolate listeners, authz, secret redaction |
| **Denial of Service** | Pod exhausts node ports, floods node agents, or saturates conntrack/bandwidth | Port governance, quotas, rate limiting, resource isolation |
| **Elevation of Privilege** | Abusing weakly secured kubelet/runtime sockets or admin APIs | Hide admin interfaces, least privilege, strong authn/authz |

### Threat Statement

> A Pod processing user URLs/HTML is deployed with `hostNetwork: true` to "work around DNS". The node runs an unauthenticated loopback debug API assuming only admins can call it. Following an SSRF bug, worker requests reach the node loopback service. Mitigate by removing `hostNetwork`, fixing DNS properly, disabling/authenticating debug endpoints, enforcing host firewalls/policies, and monitoring socket events.

**Never claim host compromise solely because a Pod uses `hostNetwork`.** Gather evidence of the connection path, target receipt, caller rights, and real impact.

## 22. Pod Security Standards and Pod Security Admission

**Pod Security Standards (PSS)** define configuration baselines commonly called Privileged, Baseline, and Restricted. **Pod Security Admission (PSA)** uses namespace labels to `enforce`/`warn`/`audit` at the chosen level and version.

### Why Is This Relevant to `hostNetwork`?

Standard Kubernetes Baseline and Restricted profiles block unapproved host namespace sharing, including `spec.hostNetwork: true`, unless governed by separate exemptions. Strict namespace enforcement can block legitimate node agents that require `hostNetwork`.

| Level / Policy | Intent | Treatment of `hostNetwork` |
|---|---|---|
| **Privileged** | Minimal Pod Security restrictions | Allowed if other controls permit |
| **Baseline** | Blocks known dangerous escalations | Host namespace sharing such as `hostNetwork` is disallowed by profile |
| **Restricted** | Stricter hardening for regular workloads | `hostNetwork` disallowed |
| **Policy exception** | Approved infrastructure agent | Must manage dedicated exemptions without losing monitoring |

### Illustrative Namespace Labels

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: applications
  labels:
    pod-security.kubernetes.io/enforce: "restricted"
    pod-security.kubernetes.io/audit: "restricted"
    pod-security.kubernetes.io/warn: "restricted"
```

**Do not apply this template mechanically to every system namespace.** CNI, DNS, or node agents with legitimate host network/mount requirements need scoped exemptions per design.

### What Should Admission Policies Check?

- Who is permitted to create `hostNetwork` Pods/DaemonSets?
- Which namespaces are exempted, and which workloads/Images/ServiceAccounts are allowed?
- Are `privileged`, `hostPID`/`hostIPC`, and unneeded `hostPath` disallowed?
- Are Linux capabilities and seccomp/AppArmor/SELinux constrained per OS/plugin?
- Are owner, reason, expiry, and change ticket recorded for every exception?
- Are tenants prevented from scheduling Pods into privileged namespaces?
- Are admission allow/deny events logged for triage?

**Pod Security Admission differs from NetworkPolicy.** PSA inspects **manifests at create/update time**; it does not filter packets on the datapath.

## 23. RBAC, Node Affinity, and Node Agent Governance

A multi-tenant cluster may host hundreds of workloads. Allowing tenants to launch `hostNetwork` Pods freely lets them reach host loopback and node interfaces, increasing exposure of host services.

### Layered Defense

1. **RBAC:** restrict creating/editing workloads and related subresources.
2. **Admission/PSA:** reject `hostNetwork` outside approved namespaces and use cases.
3. **Trusted controllers:** manage node-level DaemonSets via GitOps/IaC, image provenance, and approvals.
4. **Node placement:** use `nodeSelector`/affinity/tolerations so privileged workloads run only on approved node pools.
5. **Host firewalls:** block app/tenant callers from node management interfaces even inside the same cluster/VPC.
6. **Workload identity:** assign dedicated minimal-scope ServiceAccounts/credentials per agent.
7. **Observability:** track `hostNetwork` Pod counts, images, owners, node placement, and config drift.

### Do Not Place Blind Trust in Pod Labels

A Pod carrying `role=node-agent` is not automatically a trusted node agent. Labels can be edited by controllers or authorized users; if labels gate network/auth decisions, protect label creation and mutation.

**Trusted `hostNetwork` use cases** should bind together **service account, namespace policy, image signature, and node placement** as one control package—not a single YAML field.

## 24. Node Pool Segmentation and Special Environments

Clusters often segregate node pools for:

- **System nodes** running CNI, DNS, kubelet, and control-plane-adjacent agents.
- **General application nodes** running standard workloads.
- **Untrusted rendering/build nodes** processing untrusted inputs.
- **Data-intensive nodes** holding routes to private databases/storage.
- **Edge nodes** running ingress/LBs or network agents.
- **GPU/compute nodes** with specialized networks and resources.

### When Does Node Pool Separation Help?

- A `hostNetwork` agent needs special privileges where co-located workloads are untrusted.
- Certain nodes carry private routes and sensitive metadata/management endpoints.
- A group of workloads cannot guarantee equivalent host-network isolation.
- CNI/node host policies differ across Linux/Windows or environments.
- The organization must shrink the blast radius of a node or workload compromise.

### Layers to Keep Synchronized

**Node placement is a supplementary control**, not absolute access control. Kubernetes scheduling does not replace host firewalls or kernel isolation. Combine:

- Admission rejecting `hostNetwork` outside approved use cases.
- Taints/tolerations and node affinity assigning workloads to the proper pool.
- Cloud security groups/host firewalls restricting north-south and east-west flows.
- IAM/service accounts and metadata controls.
- Cluster autoscaling/node replacement verifying new nodes keep identical policies.
- Continuous drift detection and negative connectivity testing.

**Prevent toleration abuse:** if namespace users can attach arbitrary tolerations/`nodeSelector`s without RBAC/admission constraints, they can land Pods onto restricted node pools.

## 25. IPv4, IPv6, and Easily Overlooked Listeners

For `hostNetwork` Pods, IPv6 listeners and dual-stack nodes create a **direct node surface**, not just a Pod egress concern.

### Analysis Examples

| Address / Type | Identification | Risk / Action |
|---|---|---|
| `127.0.0.0/8` | IPv4 host loopback | `hostNetwork` callers can reach node-local listeners |
| `::1/128` | IPv6 loopback | Do not omit protecting IPv6 local services |
| Node private IPv4 | VPC/LAN node interface | Audit security groups, host firewalls, and VPN routes |
| Node global/private IPv6 | Node IPv6 interface | Audit exposure independently of IPv4 rules |
| `0.0.0.0`/`::` wildcard binds | Listens on every interface in family | Can expose extra node network paths |
| PodCIDRs/ServiceCIDRs | CNI/Service-managed ranges | Never treat as caller identity alone |
| Link-local/metadata paths | Local/provider-specific | Audit special provider and host routes |

### Dual-Stack Checklist

- Which node IP addresses are assigned, and is public IPv6 present?
- Do `hostNetwork` listeners bind IPv4, IPv6, or both?
- Do node security groups/firewalls support and enforce IPv6 rules properly?
- Does DNS return AAAA records for host agents or Services?
- Do mTLS certificate SANs/hostnames remain valid across both families?
- Do IPv6 VPN/peering routes open unintended zones?
- Does CNI/host firewall telemetry record the real address family?

**Never assume an IPv4-only rule blocks an entire dual-stack node listener.**

## 26. VPN, VPC Peering, and Admin Paths Expanding Reachability

Even in a private VPC subnet, Kubernetes nodes often hold routes to:

- Remote sites over site-to-site VPNs.
- Peered VPCs/VNets or transit/hub networks.
- Bare-metal management interfaces.
- Private cloud-managed services or metadata.
- Partner networks via private link.
- Bastion/SSH hosts or network monitoring collectors.

### How `hostNetwork` Expands Reach

Ordinary Pods can also egress through node gateways if policies allow. However, `hostNetwork` Pods interact more directly with the node's network namespace, routes, interfaces, and source IP, and some Pod-identity-based CNI egress controls may not cover them. Therefore, **routes reachable from the node belong inside the `hostNetwork` Pod threat model**.

### Principles

- Never equate "no public IP" with "safe private network".
- Restrict route reachability to management/data zones and review default routes.
- Filter by both source **and** destination, not solely node IP when multiple workloads share it.
- Enforce mTLS/authorization at partner or internal target services.
- Capture process/workload source identity when NAT obscures Pod attribution.
- Verify IPv4/IPv6 as well as return paths/asymmetric routing during failover.

## 27. Egress and SSRF When Workloads Use `hostNetwork`

Applications fetching URLs, webhooks, or external content face **Server-Side Request Forgery (SSRF)** risks. With `hostNetwork`, targets formerly unreachable from Pod loopback become **host-local endpoints**.

### Secure Design

- **Never run public URL fetchers with `hostNetwork`** unless strictly mandatory with compensating controls.
- Run URL fetchers in isolated Pods/node pools with minimal IAM.
- Block egress to host management, metadata, data zones, and unnecessary private endpoints.
- Route public URL fetches through an authenticated egress proxy and block direct socket fallback.
- Validate schemes, hosts, ports, DNS resolution, resolved destination IPs, redirects, and IPv6.
- Enforce authn/authz on host-local services rather than blindly trusting loopback.
- Never attach high-privilege AWS/GCP/Azure node roles to public-facing workloads.
- Log request/job identity and connected endpoints while redacting URLs/query credentials.
- Test against **mock node services** rather than live production kubelet/metadata.

### Two Distinct Defense Layers

- **Egress control:** prevents requests from leaving toward disallowed addresses.
- **Host service authorization:** if a request arrives anyway, the server verifies caller principal and resource scope.

Enforcing both reduces both SSRF probability and impact. **TLS to a node does not automatically mean the caller is authorized to manage the node.**

## 28. Ingress to `hostNetwork` Pods and Gateway Bypass Risks

Ordinary Pods normally receive external traffic via Service/Ingress/Gateway paths; `hostNetwork` Pods can **listen directly on node addresses**.

### Risk Scenarios

- An API is intended to sit behind Ingress/WAF, yet a new `hostNetwork` release also binds `0.0.0.0:8080`.
- Node IPs are reachable from VPC/peering/VPN, letting clients hit node ports **bypassing Ingress**.
- WAF, rate limits, and OIDC live at the gateway, leaving direct node requests unprotected.
- Application handlers trust `X-Forwarded-For` or internal headers, causing spoofed source/identity decisions.
- Node security group edits accidentally expose the port, or a new node pool misses baseline firewall rules.

### Defenses

1. Open `hostNetwork` listeners only when strictly needed; bind narrow interfaces and ports.
2. Restrict cloud SGs/NACLs/host firewalls strictly to approved sources.
3. Never rely on "obscure private node IPs" as security.
4. Keep API authentication/authorization **inside the service**, not solely at the gateway.
5. Where mTLS is used, verify peers and trust domains properly.
6. Block internet-facing workloads from enabling `hostNetwork` via admission and GitOps.
7. Run negative tests against direct node-IP/IPv6/alternate ports in authorized labs.
8. Correlate WAF/gateway logs against host/service flow logs to spot bypass paths.

**`hostNetwork` is not itself a WAF bypass vulnerability.** Risk arises when a listener/route circumvents mandatory PEP enforcement; verify actual topology before drawing conclusions.

## 29. Architecture Pattern for Protecting Node-Level Agents

```mermaid
flowchart LR
    C["Approved controller / collector"]
    FW["Host firewall / network zone policy"]
    P["hostNetwork node agent"]
    IAM["Agent authn / mTLS / RBAC"]
    N["Node interfaces / local metrics"]
    APP["Ordinary app Pods"]
    X["Untrusted workloads"]
    C -->|"Restricted port and source"| FW --> P
    P -->|"Least privilege"| N
    P -->|"Verify identity/operation"| IAM
    APP -->|"Approved service paths only"| FW
    X -. "Denied management access" .-> FW
```

### Security Invariants

- Only approved DaemonSets/service accounts deploy with `hostNetwork`.
- Agents listen strictly on required endpoints.
- Host firewalls block unauthorized callers across **every node address**.
- Agents authenticate clients or require mTLS for any state-changing or sensitive request.
- Sensitive operations/data require authorization, not merely TCP connectivity.
- Runtime sockets or read-write host filesystems are never mounted unnecessarily.
- DNS/PKI/credential rotation works cleanly as new nodes join.
- Logs capture node + process/Pod identity alongside policy verdicts.

### Target Policy Intent (Not a Kubernetes Manifest)

```yaml
policyId: HOST-NETWORK-NODE-013
module: SECURITY_NETWORK_SECURITY
scope: approved-node-agents
defaultDecision: deny
admission:
  hostNetwork:
    allowedNamespaces: ["system-agents"]
    requireApprovedServiceAccount: true
    requireReviewedOwner: true
    restrictPrivilegedAndHostMounts: true
network:
  permit:
    - source: "approved-monitoring-gateway"
      destination: "node-agent"
      protocol: TCP
      port: 9443
      requireMtls: true
  denyUntrustedToNodeManagement: true
  applyToIpv4AndIpv6: true
identity:
  nodeAgentLeastPrivilege: true
  authorizePerOperation: true
  rotateCredentials: true
observability:
  recordSourceWorkload: true
  recordNodeIdentity: true
  auditPolicyChanges: true
failover:
  requireEquivalentNodeFirewall: true
  doNotFailOpen: true
```

**Note:** The YAML above models **intent and controls**, not an executable `NetworkPolicy`, Gatekeeper, Kyverno, Cilium, Calico, `nftables`, or cloud SG manifest. Each layer must be implemented with appropriate tools and empirically tested.

## 30. Configuration Comparison: Ordinary Pod vs. `hostNetwork` Pod

### Ordinary Pod: No Host Networking

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: normal-network-demo
  namespace: lab-only
spec:
  hostNetwork: false
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
```

### `hostNetwork` Pod: For **Studying Differences** in a Lab

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostnet-demo
  namespace: lab-only
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 10001
        capabilities:
          drop: ["ALL"]
```

**These YAML files are syntactically illustrative `PodSpec`s.** The `lab-only` namespace must exist, images must be available, and PSA may reject the `hostNetwork` Pod. Never run `hostNetwork` examples directly in production clusters; **reading the manifests suffices** to learn semantics.

### Expected Lab Comparison

| Test | Ordinary Pod | `hostNetwork` Pod |
|---|---|---|
| Pod IP / host IP | Typically dedicated Pod IP | Typically node IP per environment |
| `localhost` | Pod namespace | Host/node namespace |
| Node loopback mock service | Isolated loopback | Reachable if listener and auth allow |
| Bind same port as node listener | Normally no conflict due to isolated namespace | Can collide |
| Pod NetworkPolicy selectors | CNI enforces within Pod scope | Inspect CNI separately; do not assume coverage |
| DNS `*.svc.cluster.local` | `ClusterFirst` per normal config | Needs `ClusterFirstWithHostNet` for cluster DNS |
| Logged source IP at host service | Pod IP/NAT per path | Commonly node IP/loopback; harder attribution |

### Admission Is an Important Test

A `hostNetwork` Pod rejected by a namespace enforcing `restricted` is **expected protective behavior**, not "broken Kubernetes networking". If a node agent truly requires an exception, follow dedicated approval and isolation workflows.

## 31. Layered Incident Investigation: Routing, Binding, Policy, TLS

If a `hostNetwork` Pod fails connecting to a node-local or remote service, do not hastily conclude "NetworkPolicy blocked it".

### Inspection Order

1. **`PodSpec`:** is `hostNetwork` configured as intended? What is `dnsPolicy`?
2. **Node placement:** which node runs the Pod? Do nodes differ in network configuration?
3. **Address scope:** which namespace does `localhost` target? Is the destination IP a node IP?
4. **DNS:** does the resolver return expected A/AAAA records? Is `ClusterFirstWithHostNet` needed?
5. **Listeners:** is the host/Pod process bound to the right address family and port?
6. **Routing/NAT:** is traffic local delivery, Service VIP, overlay, or peering?
7. **Host firewall/CNI:** are deny rules hitting? Which hook/verdict appears in flow logs?
8. **Protocol:** are TCP/UDP ports and return routes valid?
9. **TLS:** are CA trust, expected SNI/hostname, peer certificates, and mTLS client identity valid?
10. **Authorization:** did the API return 401/403 or permission denied?
11. **Lifecycle:** did a recent Pod/DaemonSet rollout, port collision, or node replacement occur?
12. **Observability:** was attribution lost because source IP became node IP?

### Symptoms

| Symptom | Possible Cause | Quick Check |
|---|---|---|
| `localhost` works in `hostNetwork` Pod but not ordinary Pod | Different network namespaces | `PodSpec` and mock loopback test |
| Service DNS name fails in `hostNetwork` Pod | Differing DNS policy/host resolver | `dnsPolicy`, `resolv.conf` |
| `address already in use` | Co-located node/`hostNetwork` processes bind same port | Socket listeners and port ownership |
| TCP refused | Listener absent or bound to wrong interface | Authorized `ss -lnt` on node |
| TCP timeout | Route/firewall/CNI drop or unresponsive target | Flow verdict + return path |
| TLS hostname mismatch | Connecting via IP/alias outside SAN | Expected FQDN, certificate |
| HTTP 401/403 | Reached server, rejected credentials/permissions | Server auth logs and principal |
| Succeeds on one node, fails on another | Drift in node policies/listeners/routes/labels | Compare effective per-node configs |
| IPv4 works, IPv6 fails | IPv6 bind/route/firewall discrepancy | Check v6 listeners and dual-stack tests |
| Pod NetworkPolicy exists yet node-local traffic passes | Host/node exception or CNI semantics | Host firewall/CNI host policy tests |

**A timeout or connection refused does not prove policy denial.** Maintain a control check confirming a healthy mock listener, valid routes, and explicit policy verdicts.

## 32. Read-Only Observation Commands in Authorized Environments

The commands below inspect `PodSpec` and host network state without modifying firewalls or exploiting nodes. Run only in namespaces/clusters you are authorized to inspect.

```bash
# Inspect Pod networking settings and node placement.
kubectl get pod hostnet-demo -n lab-only \
  -o jsonpath='{.spec.hostNetwork}{"\n"}{.spec.dnsPolicy}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}{.status.hostIP}{"\n"}'

# List Pods with network configuration in test namespace.
kubectl get pods -n lab-only -o wide

# Inspect Pod Security Admission labels (if present).
kubectl get namespace lab-only --show-labels

# List NetworkPolicies in authorized namespace.
kubectl get networkpolicy -n lab-only

# Inspect Services to distinguish Pod IP/Service VIP/NodePort.
kubectl get services -n lab-only
```

Where authorized to inspect Linux node state **through approved administrative channels**:

```bash
# Inspect node addresses, routes, and listening sockets without altering the system.
ip address show
ip route show
ip -6 route show
ss -lnt
ss -lnu

# Only when authorized and genuinely needing effective host firewall state:
sudo nft list ruleset
```

### Warnings

- Never use SSH or privileged debug Pods to enter nodes outside your authorization.
- Never run commands modifying/flushing firewalls or `nsenter` into hosts merely to check DNS if simpler read-only options exist.
- Host firewall rulesets can reveal topology and internal IPs; share strictly with authorized staff and redact when necessary.
- Never dump full environment variables, service account tokens, or runtime secrets into logs/tickets.
- In clusters using eBPF CNIs, `nft list ruleset` **does not display all enforcement hooks**; inspect CNI-specific telemetry.

## 33. Safe Lab: Validating Namespaces and Port Binding

### Objectives

- Demonstrate differing `localhost` scopes between ordinary Pods and `hostNetwork` Pods.
- Verify cluster DNS inside `hostNetwork` Pods when properly configured.
- Observe host port conflicts on a **harmless mock listener inside a lab node**, without touching production services.
- Verify one permitted request and one denied request across host firewall and application auth.

### Prerequisites

- Organization-owned lab cluster or minikube/kind/test nodes.
- Test namespace explicitly permitted to run `hostNetwork` Pods **with clear approval**.
- A harmless mock HTTP/TLS service on the node built strictly for the lab.
- Never target real kubelet, runtime sockets, SSH admin, or live cloud metadata.
- Bound bandwidth, concurrency, and request counts to avoid disruption.

### Test Matrix

| Case | Expected Behavior | Evidence |
|---|---|---|
| Ordinary Pod calls mock `localhost` running elsewhere | Different namespaces, unreachable over loopback | `PodSpec` and app logs |
| `hostNetwork` Pod calls node-local mock | Reaches mock if listener and firewall allow | Node mock access log |
| Ordinary Pod calls node-IP mock | Follows routing/host policy, not shared loopback | Flow logs and listener |
| `hostNetwork` Pod binds port held by node process | Fails with `address already in use` | Process logs and socket inventory |
| `hostNetwork` Pod uses wrong DNS policy | Cluster service DNS fails | `resolv.conf`/DNS logs |
| `hostNetwork` Pod uses `ClusterFirstWithHostNet` | Resolves Service DNS when cluster DNS is healthy | Successful DNS query in lab |
| Caller without mTLS/token hits node mock | Service denies privileged operation | HTTP/TLS auth logs |
| Unapproved caller hits node admin mock | Host firewall/node policy drops traffic | Firewall/CNI verdict |
| Out-of-scope IPv6 listener | Blocked identically to IPv4 per policy | v6 flow verdict |
| ServiceAccount/namespace unapproved for `hostNetwork` | Admission rejects Pod | Kubernetes admission event |

### Drawing Conclusions

A **positive test** proves the authorized path works (DNS, TCP, TLS, authorization). A **negative test** proves unauthorized paths are blocked **by the intended control layer**. Collect both from the **exact source namespace/Pod/node**; never generalize from a single spot check.

## 34. Gherkin Acceptance Scenarios for Node Networks and `hostNetwork`

```gherkin
Feature: Kubernetes host networking retains node security boundaries

  Scenario: Normal Pod localhost remains its own namespace
    Given an application Pod uses an ordinary Pod network namespace
    And a harmless node mock service listens only on host loopback
    When the Pod calls localhost at the node mock port
    Then the request is evaluated in the Pod loopback namespace
    And it does not reach the node mock merely because the names match

  Scenario: HostNetwork workload shares node loopback by design
    Given an explicitly approved hostNetwork Pod runs on a lab node
    And the node exposes a harmless localhost mock service
    When that Pod calls localhost at the mock service port
    Then the request reaches the node-local listener when permitted
    And application authorization is still enforced

  Scenario: Admission rejects unapproved host networking
    Given a namespace enforces an appropriate Pod Security profile
    When an unauthorized workload requests hostNetwork true
    Then the admission policy denies the Pod
    And the rejection is auditable

  Scenario: Node agent requires a reviewed exception
    Given a system node agent has a documented hostNetwork requirement
    When its deployment is reviewed
    Then its namespace, service account, image and node placement are approved
    And only the needed host interface, port and capabilities are granted

  Scenario: HostNetwork Pod cannot claim node admin rights
    Given a host service requires authenticated principal and resource scope
    When an untrusted Pod reaches the mock host service without credentials
    Then the protected operation is denied
    And network reachability does not grant administrative permission

  Scenario: Node listener is not exposed through unexpected IPv6 path
    Given host firewall rules restrict a node mock API
    When an unapproved caller connects over IPv4 and IPv6
    Then both address families apply the intended restrictions
    And no alternate node interface bypasses the policy

  Scenario: Port collision is detected before rollout
    Given a lab node already has a listener on a reserved port
    When a new hostNetwork Pod attempts the same conflicting bind
    Then the container reports a bind failure
    And the rollout is stopped or rescheduled without killing the node service

  Scenario: Cluster DNS is configured for hostNetwork workload
    Given a hostNetwork Pod needs Kubernetes Service discovery
    And cluster DNS is healthy
    When the Pod is configured with ClusterFirstWithHostNet
    Then it resolves the intended Service name
    And DNS follows the approved cluster resolver path

  Scenario: Ordinary NetworkPolicy is not assumed to block local node services
    Given a workload is isolated by a standard NetworkPolicy
    When it attempts to reach a mock service on its own node
    Then actual CNI and host policy behavior is inspected
    And success of Pod policy creation is not counted as host isolation proof

  Scenario: SSRF input cannot reach node admin mock
    Given an isolated public URL fetcher cannot use host networking
    And its egress is restricted from node management destinations
    When untrusted content attempts an outbound request toward a node mock
    Then the approved network enforcement boundary denies the request
    And the event is logged without secrets

  Scenario: Direct node listener cannot bypass the required API gateway
    Given a production API must pass an approved gateway
    When a proposed hostNetwork listener would expose a direct route
    Then admission, network and application policy checks prevent the bypass
    And public traffic remains on the approved path

  Scenario: Node migration preserves network and identity controls
    Given a node agent is moved to a replacement node
    When it starts on the new node under approved configuration
    Then port availability, firewall, DNS and TLS identity are verified
    And protected host services remain restricted to authorized principals
```

## 35. Case Study A — Wrongly Fixing DNS Using `hostNetwork`

**Simulated context:** An API Deployment failed resolving `internal-api.default.svc.cluster.local`. Operators flipped `hostNetwork: true` to "use host DNS", shifting Pod `localhost` to the node and exposing node-local ports to those Pods.

### Why Was That Wrong?

- DNS failures stem from egress NetworkPolicy, CoreDNS, NodeLocal DNSCache, resolver configs, or missing Service endpoints.
- `hostNetwork` expands the trust boundary far beyond what fixing DNS requires.
- A `hostNetwork` Pod's DNS can remain broken if `dnsPolicy` is still wrong.
- Existing network policies and logging attribution lose effectiveness.

### Proper Remediation

1. Inspect live Service/DNS state, CNI policies, and actual resolvers inside an ordinary Pod.
2. Fix DNS egress/Service/`dnsPolicy` for the **ordinary Pod**.
3. Keep `hostNetwork` off unless business functionality genuinely needs node interfaces.
4. Validate DNS, HTTPS/TLS, app authorization, and negative host-access tests.
5. Audit all Deployments previously switched to `hostNetwork` during past troubleshooting.

**Takeaway:** A DNS failure is never proof you need to share the host network namespace.

## 36. Case Study B — Node Agent Grabs a Host Service Port

**Simulated context:** A network observability DaemonSet uses `hostNetwork` and binds TCP 9443. During a rolling update, two versions overlap briefly on one node, or another host process already binds that port.

### Indicators

- Containers fail with `bind: address already in use`.
- Failures occur strictly on nodes hosting a colliding listener.
- Traffic or monitoring drops briefly during rollouts.
- Readiness failures may get misdiagnosed as Pod NetworkPolicy denies.

### Improvements

- Maintain a node-agent port inventory and explicit bind-address configs.
- Design update policies, graceful port release, and node drains to prevent colliding listeners.
- Track scheduler placement and DaemonSet state per node.
- Enforce static policy/convention checks ahead of deployment where available.
- Never resolve conflicts by adding `privileged` or picking random ports ad hoc.
- Keep rollback plans and audits for node-agent disruptions.

**Takeaway:** `hostNetwork` creates a **shared socket namespace**, posing both availability and security hazards.

## 37. Case Study C — Pod Bypasses Gateway via Node Listener

**Simulated context:** An API service sits behind an Ingress enforcing JWT checks and WAF. A test build was deployed with `hostNetwork`, listening directly on a node interface. Cloud security groups permitted a broad internal network to reach that node port.

### Causes

- The service exposed an unguarded **node-IP:port** path outside Ingress.
- Authentication was enforced solely at the gateway; backend endpoints skipped caller verification.
- Node firewall and host listener inventories were missing.
- Admission failed to forbid `hostNetwork` in application namespaces.

### Remediation Plan

1. Remove `hostNetwork` from the application Pod and restore exclusive Ingress/Gateway routing where feasible.
2. Block unapproved node listeners at host/cloud firewalls.
3. Enforce API authn/authz at the backend or behind a non-bypassable identity-aware gateway.
4. Audit IPv4/IPv6/alternate interfaces and VPN/peering routes.
5. Configure admission and CI checks catching `hostNetwork` in app workloads.
6. Correlate gateway/WAF logs with node/service traffic to assess evidence-based impact.

**Takeaway:** Having a WAF does not protect requests traveling an **off-WAF path**.

## 38. Case Study D — `hostNetwork` Agent With Overly Broad Cloud Identity

**Simulated context:** A monitoring agent runs with `hostNetwork`, holds routes to metadata/identity services, uses a broad node instance role, and accepts plugins/inputs across multiple teams.

### Risks

- The agent combines broad host network reachability with far broader cloud permissions than metric collection needs.
- An SSRF flaw in a plugin/input can pivot outbound requests to internal endpoints.
- Shared node IPs hinder attribution when looking solely at VPC flow logs.
- Unauthenticated local management APIs accepting node loopback traffic further weaken boundaries.

### Mitigations

- Separate service accounts/workload identities and shrink cloud IAM roles.
- Prevent agents from executing user-controlled remote URLs/plugins outside sandboxes.
- Enforce host firewalls/metadata hardening and authn/authz on local services.
- Capture process/Pod attribution alongside CNI/host telemetry and IAM audits.
- Revoke/rotate credentials and assess business impact upon evidence of abuse.

**Takeaway:** `hostNetwork` does not itself leak credentials, yet can **amplify impact** when combined with broad network reachability and over-privileged identities.

## 39. Multi-Node Operations, Upgrades, and Failover

`hostNetwork` Pods are tightly coupled to node lifecycles. Node rotations, upgrades, autoscaling, and DaemonSet updates can introduce node-to-node drift.

### When Nodes Change

- IPv4/IPv6 interfaces, routes, and management zones can differ.
- Host firewalls/node CNI policies may not finish syncing before workloads start on newly joined nodes.
- Node agent certificates/secrets may be unissued or expired.
- Host port conflicts emerge from differing system process versions.
- `ClusterFirstWithHostNet` DNS and node-local DNS paths can break.
- IAM roles or metadata controls may differ across node pools.
- Observability loses attribution if agents stay bound to stale node IDs.
- Return routes and conntrack states shift during node failovers.

### Rollout / Failover Checklist

1. Define **security invariants** upfront: only approved `hostNetwork` agents, narrow ports, protected host admin, scoped IAM.
2. Verify target node pools enforce matching firewall, PSA, and GitOps policies.
3. Check port reservations, existing sockets, and DaemonSet rollout overlap behavior.
4. Confirm TLS certificates/hostnames, credential rotation, and node identity.
5. Execute smoke tests for DNS, approved agent APIs, and denials on mock management/metadata endpoints.
6. Inspect flow logs, host firewall counters, app authorization, and business error rates.
7. Maintain rollbacks to proven secure configs—never open `0.0.0.0/0` or grant `privileged` as a quick fix.
8. Audit listening ports and routes on replaced or decommissioned nodes.

**Never call failover "successful" solely from `Pod Running` or HTTP 200.** Administrative protection and isolation invariants must hold intact.

## 40. Observability: Where Is `hostNetwork` Traffic Visible?

A `hostNetwork` process sends traffic directly through the host stack using the node IP. **VPC flow logs may display only node source/destination IPs**, making Pod identification hard without node process telemetry.

```mermaid
flowchart TD
    POD["PodSpec/DaemonSet + admission events"]
    NODE["Host socket/process maps"]
    FLOW["CNI/eBPF host flow logs"]
    FW["nftables/iptables/cloud firewall"]
    IAM["Service account/IAM audit"]
    API["Host service request logs"]
    CORR["Correlation: time + node + pid/container + identity + port"]
    SOC["SIEM/incident investigation"]
    POD --> CORR
    NODE --> CORR
    FLOW --> CORR
    FW --> CORR
    IAM --> CORR
    API --> CORR
    CORR --> SOC
```

### Illustrative Log Schema

```json
{
  "eventTime": "2026-11-28T06:30:00Z",
  "cluster": "training-lab",
  "node": "node-02",
  "namespace": "system-agents",
  "pod": "hostnet-agent-demo",
  "hostNetwork": true,
  "processAttribution": "runtime-or-host-agent",
  "sourceIp": "10.20.0.12",
  "destinationIp": "10.20.0.15",
  "destinationPort": 9443,
  "protocol": "TCP",
  "policyBoundary": "host-firewall",
  "decision": "deny",
  "reason": "not-approved-client",
  "traceId": "hostnet-lab-013"
}
```

**Synthetic data**, not a standard Kubernetes or CNI schema. Several fields depend on endpoint agents, eBPF socket attribution, or application principal logging; never infer workload identity from node IP alone.

### Key Metrics to Monitor

| Metric | Meaning |
|---|---|
| `hostNetwork` Pod count by namespace/node/owner | Bounds exception scope |
| New host listeners per node | Detects unexpected port exposure or debug listeners |
| Port collisions / restart loops | Tracks availability and agent conflicts |
| Denied flows to mock kubelet/runtime/metadata | Confirms blocking of management paths |
| mTLS/authn failures on node services | Tracks identity control enforcement |
| CNI/host firewall policy drift | Detects nodes diverging from baseline |
| IPv4/IPv6 direct-node traffic | Ensures address-family parity |
| `hostNetwork` DNS failure rates | Spots misconfigured resolver policies |
| Node IAM actions per workload | Investigates credential/identity abuse |
| Direct host API requests bypassing gateway | Detects security path bypasses |

**Zero proxy logs do not prove zero traffic.** Flows may bypass gateways or stay host-local. Combine telemetry sources and evaluate logging coverage.

## 41. Common Misconceptions

**"`hostNetwork` automatically grants host root to the Pod."** No. It shares the network namespace; OS privileges and mounts keep their own limits. However, new network reachability can raise risk substantially.

**"`hostNetwork` equals `hostPort`."** No. `hostPort` mainly maps a node port to an isolated Pod namespace, whereas `hostNetwork` shares the host network namespace.

**"`hostNetwork` and `NodePort` are the same thing."** No. `NodePort` is a Service exposure mechanism that normally does not require `hostNetwork` on app Pods.

**"A `hostNetwork` Pod always needs `privileged`."** No. Many tasks run unprivileged; actual privileges depend on the use case.

**"A Pod without `hostNetwork` cannot call the node IP."** False. It can reach the node over routing if controls allow; that differs from sharing the loopback namespace.

**"`localhost` in every Pod is always host `localhost`."** False. Ordinary Pods have isolated loopbacks; `hostNetwork` Pods share the node loopback.

**"A service bound strictly to host `localhost` can never be called by a Pod."** False if a `hostNetwork` Pod shares that namespace and authz is absent.

**"Default-deny NetworkPolicy always blocks `hostNetwork` and node-local traffic."** Never assume this; CNI/host-specific enforcement and tests are mandatory.

**"Having a NetworkPolicy object guarantees the datapath blocks traffic."** No. API storage is not network enforcement.

**"Pod Security Admission Restricted only emits warnings."** No. `enforce` mode rejects non-compliant Pods; `warn`/`audit` behave differently.

**"`ClusterFirst` always gives correct Service discovery under `hostNetwork`."** Do not assume; check `ClusterFirstWithHostNet` and actual resolvers.

**"A private node IP means a `hostNetwork` Pod cannot be reached externally."** Not automatically. NAT, LBs, VPNs, peering, and firewalls govern reachability.

**"Binding `0.0.0.0` exposes only one Pod."** In the host network namespace, wildcards bind across eligible node IPv4 interfaces, potentially widening exposure.

**"Different Pod names prevent port collisions."** `hostNetwork` Pods share one port namespace with host processes.

**"Having TLS means a host API is properly authorized."** TLS authenticates peers/channels; per-operation authorization must still be enforced.

**"A `hostNetwork` Pod is always protected by the service mesh."** Depends on interception/ambient datapaths and plugin support; verify explicitly.

**"VPC flow logs always identify which Pod made a call."** `hostNetwork` traffic may show only the node IP, needing process/Pod correlation.

**"Zero firewall drop logs prove zero bypasses."** Traffic may skip sensors or logging may be disabled; assess coverage.

**"Use `hostNetwork` whenever DNS or network debugging gets hard."** That changes a major security boundary; diagnose DNS, routes, policies, and listeners first.

## 42. Implementation Checklist for Secure `hostNetwork` Usage

- [ ] Inventory all Pods/DaemonSets with `hostNetwork: true` by namespace, owner, node, and purpose.
- [ ] Distinguish Pod network namespaces, node network namespaces, and normal Pod→node paths.
- [ ] Never use `hostNetwork` solely to bypass unproven DNS, `localhost`, or latency guesses.
- [ ] Enforce Pod Security Standards Baseline/Restricted or admission policies blocking unapproved usage.
- [ ] Record owner, justification, scope, expiry, and approval for every `hostNetwork` exception.
- [ ] Use RBAC/admission to block tenants from arbitrarily creating `privileged`/`hostNetwork`/`hostPID`/`hostPath` Pods.
- [ ] Assign least-privilege ServiceAccounts/identities to node agents without broad unneeded credentials.
- [ ] Require explicit justification for Linux capabilities/host mounts; apply `drop ALL`/seccomp where compatible.
- [ ] Verify `dnsPolicy: ClusterFirstWithHostNet` whenever `hostNetwork` workloads need cluster Service DNS.
- [ ] Never assume `localhost` targets the same endpoint across ordinary and `hostNetwork` Pods.
- [ ] Inventory node listeners by IP, address family, protocol, port, and owning process.
- [ ] Bind host services narrowly, avoiding `0.0.0.0`/`[::]` when unnecessary.
- [ ] Enforce host firewalls/CNI host policies and cloud firewalls blocking unapproved sources to node management/services.
- [ ] Never expose kubelet, runtime APIs, or debug endpoints to application networks.
- [ ] Never mount runtime management sockets into untrusted workloads.
- [ ] Enforce authentication, quotas, and scoped operations on NodeLocal DNS/metrics agents.
- [ ] Ensure cloud metadata controls and IAM least privilege hold for `hostNetwork` workloads.
- [ ] Understand and directly test CNI Pod NetworkPolicy host exceptions.
- [ ] Confirm `hostNetwork` traffic is covered by flow telemetry and IDS/IPS.
- [ ] Inventory `hostPort`/NodePort/LoadBalancer/Ingress paths to eliminate gateway bypasses.
- [ ] Prevent direct node listeners from bypassing mandatory WAF/OIDC/rate-limiting controls.
- [ ] Validate TLS server hostnames/certificates and client identities where required.
- [ ] Always authorize host APIs by caller principal/resource, never trusting loopback or node IPs alone.
- [ ] Apply unified IPv4/IPv6 firewall rules and audit VPN/peering/transit routes.
- [ ] Never equate Pod labels or node IPs with cryptographic identity.
- [ ] Plan DaemonSet port allocations to prevent rolling-update collisions.
- [ ] Audit node affinity, tolerations, and taints protecting privileged node pools.
- [ ] Execute positive tests for approved node-agent paths and negative tests against mock management/metadata endpoints.
- [ ] Never target real kubelet, Docker sockets, or production cloud metadata in unauthorized lab tests.
- [ ] Ensure logs tie Pod/process/node IP/port/decision together without exposing secrets.
- [ ] Alert on `hostNetwork` changes, new host listeners, node firewall drift, and auth failures.
- [ ] Re-verify DNS, mTLS, ports, firewalls, dual-stack parity, and CNI enforcement after node replacements or cluster upgrades.
- [ ] Maintain incident playbooks for unauthorized `hostNetwork` Pods or abnormal calls to node services.
- [ ] Never trade away security invariants for uptime during RTO/availability drills.
- [ ] Update threat models whenever adding node agents, VPN/peering links, or external traffic paths.

## 43. Conclusion

**Node networking and `hostNetwork`** form one of the sharpest boundaries in Kubernetes container network security. Ordinary Pods normally run in isolated network namespaces, whereas `hostNetwork` Pods **share the node's network namespace**, including loopback, interfaces, routing context, and port space. While essential for certain node agents and networking infrastructure, doing so widens reachability to **host-local services**, introduces port collisions, and alters NetworkPolicy, mesh interception, firewall, DNS, and observability behavior.

A secure architecture must answer four questions simultaneously: **who may use `hostNetwork`**, **which node listeners are reachable over which addresses**, **what enforces host-level policy**, and **how target services authenticate and authorize callers**. Combine **Pod Security Admission, RBAC, node pool isolation, host/CNI/cloud firewalls, TLS/mTLS, IAM, and application authorization**, verified via both permitted and denied test paths.

Host networking must be a **governed, evidence-backed decision**, not an improvised troubleshooting switch. After every change to CNI, node images, DNS, VPNs, or cloud routing, re-verify **`localhost` semantics, port exposure, actual connected IPs, IPv4/IPv6 coverage, and security invariants**. Defense in depth shrinks blast radius while keeping operations resilient.

### References and Further Study

- **Kubernetes documentation:** *Pod and Node Networking*, *DNS for Services and Pods*, *PodSpec hostNetwork*, *Network Policies*, *Services and NodePort*, *EndpointSlices*, *DaemonSets*.
- **Kubernetes Pod Security Standards / Pod Security Admission:** Baseline/Restricted profiles, host namespaces, and `audit`/`warn`/`enforce` modes.
- **Kubernetes RBAC, Admission Controllers, Security Context:** governing workload privileges and policy mutations.
- **Linux man-pages:** `network_namespaces(7)`, `veth(4)`, `ip-netns(8)`, socket binding, and nftables/netfilter references.
- **CNI specification and active plugin documentation:** effective host policies, eBPF/iptables hooks, NodeLocal DNSCache, route/NAT semantics, and flow logging.
- **NIST SP 800-190 — Application Container Security Guide:** host/container isolation and network segmentation.
- **NIST SP 800-207 — Zero Trust Architecture:** service identity and authorization independent of network addresses.
- **OWASP Kubernetes Security Cheat Sheet, SSRF Prevention Cheat Sheet:** workload hardening and host/network egress control.
- **RFC 1918, RFC 4193, IANA Special-Purpose Address Registries:** private/IPv6 addressing; **RFC 8446 TLS 1.3** for peer authentication and channel protection.
- Vendor documentation for your **cloud/VPC, service mesh, container runtime, and CNI** matching the **exact running versions**, especially covering `hostNetwork`, IPv6, firewalls, and metadata.

**General boundary:** Linux host networking descriptions here guide sound reasoning rather than substituting for testing a specific implementation. One successful configuration or a single TCP timeout is **insufficient** to prove a trust boundary safe; verify CNI/host firewall policy verdicts, application authorization, workload identity, and live network paths.
