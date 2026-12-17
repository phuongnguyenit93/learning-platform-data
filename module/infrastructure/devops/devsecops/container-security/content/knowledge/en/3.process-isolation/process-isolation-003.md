# Network Namespaces and Network Isolation Scope

> **Chapter:** Process Isolation  
> **Module:** DEVSECOPS_CONTAINER_SECURITY

## Learning Objectives

After this lesson, learners will be able to:

1. Explain which components of the networking stack a Linux **network namespace (netns)** isolates and what remains shared.
2. Trace the path of a packet between two namespaces via **veth**, bridges, or network devices, thereby distinguishing *separating network spaces* from *blocking connections by policy*.
3. Understand the relationships among Linux network namespaces, **containers**, **Kubernetes Pods**, **Kubernetes Namespaces**, **CNI**, and **NetworkPolicy**.
4. Practice creating two network namespaces on Linux, inspecting IP addresses, routing tables, and loopback, and verifying connectivity.
5. Design and validate a **default deny + intentional allow** model for workloads, while identifying limitations involving `localhost`, `hostNetwork`, DNS, and application-layer traffic.

## 1. What Problem Does a Network Namespace Solve?

In a traditional Linux OS, multiple processes share visibility of the machine's network interfaces, the same routing table, and the same network stack. That is unsuitable when we want to run multiple workloads with independent network configurations on a single kernel.

A **Linux network namespace** creates a separate *network view* for a set of processes. Each namespace can have its own:

- List of **network interfaces**, including the loopback interface `lo`.
- IPv4/IPv6 addresses and interface configurations belonging to that namespace.
- Routing tables and policy routing rules.
- Sockets, bound addresses/ports, connection tracking tables, and most TCP/IP stack state tied to the namespace.
- `iptables`/`nftables` packet filtering rules and network processing state per namespace, depending on component/kernel support.
- Certain namespaced network settings, such as namespace-scoped `net.*` sysctls.

For example, processes A and B in two different network namespaces can both listen on `127.0.0.1:8080` without port conflicts, because each process has its own loopback and socket namespace. However, this **does not automatically prevent the two processes from communicating**: if there is connectivity between the two namespaces and policy permits, they can still exchange packets.

### 1.1. Two Concepts to Distinguish

**Network space isolation** answers: "Which interfaces, routes, sockets, and addresses can the process see?" Linux network namespaces primarily address this question.

**Network flow control** answers: "Which packets are allowed to travel from which source to which destination?" Firewalls, ACLs, Kubernetes NetworkPolicy, egress gateways, or equivalent mechanisms address this second question.

A container with its own network namespace connected to a bridge with an outbound route can still initiate network access. Conversely, two processes in the same network namespace may be constrained by process- or application-level controls, yet you cannot rely on Kubernetes NetworkPolicy to isolate `localhost` traffic between containers inside the same Pod.

> **Security principle:** A network namespace is a foundational layer for isolation. By itself, it does not guarantee data confidentiality, endpoint authentication, service authorization, kernel exploit mitigation, or blocking all network connections.

## 2. What Is Separated and What Remains Shared

| Component | When two processes are in **two network namespaces** | Security significance |
|---|---|---|
| `lo` interface and `127.0.0.1` address | Each namespace has its own loopback | Connecting to `localhost` in A does not reach `localhost` in B |
| `eth0`, veth interfaces, IP addresses | Only interfaces assigned to that namespace are visible | Reduces ability to directly manipulate or inspect interfaces in another namespace |
| Routing tables | Independent configurations | May lack a route to a destination unless configured |
| TCP/UDP sockets and port bindings | Separated by namespace | Two namespaces can bind the same port on their respective addresses |
| Firewall rules and network state | Scoped per netns for supported mechanisms | Different rules can be applied per namespace |
| User identities, filesystems, PIDs | **Not separated by network namespace alone** | Requires user/mount/PID namespaces and proper permissions |
| Kernel, drivers, and many host resources | **Still share the Linux kernel** | Kernel bugs, privileged configs, or host access can break isolation assumptions |
| Switches, routers, physical network, external DNS | Reachable via connected interfaces/routes | Requires transport security and access policies |
| Application-layer data | Not encrypted or authorized merely by netns | Requires TLS, authentication, authorization, secret management |

**Important note on DNS:** `/etc/resolv.conf` is a **file** read by processes to find DNS servers, affected by container mounts/configuration. Placing a process into a new netns does not automatically create a separate DNS config file. Furthermore, having a configured DNS server does not guarantee the Pod is permitted to send UDP/TCP port 53 packets to that server.

**Note on root:** A `root` user inside a container is not automatically entitled to modify host network devices; actual privileges depend on namespaces, Linux capabilities, user namespaces, and runtime configuration. However, do not treat "running in a network namespace" as sufficient protection if the container is `privileged` or has overly broad capabilities.

### 2.1. Loopback Example

Suppose:

- Namespace `app-ns` runs a server listening on `127.0.0.1:8080`.
- Namespace `db-ns` has its own `lo` interface.
- Both namespaces are connected by a veth pair, with each side assigned an IP address on its veth.

When a process in `db-ns` connects to `127.0.0.1:8080`, it reaches **`db-ns`'s loopback**, not `app-ns`'s server. To reach the server, the application must listen on an address/interface capable of receiving packets from the veth, such as `10.66.0.1:8080` or `0.0.0.0:8080` (if permitted and appropriate).

Switching to `0.0.0.0` can expose the application on more paths; that widens the attack surface and must be paired with policies restricting allowed connection sources.

## 3. Linux Mechanics: Network Namespaces, Veth, Bridges, and Routes

A new namespace typically starts with only its own loopback interface; interfaces for communicating with other networks must be intentionally created, moved, or attached. Common components:

| Component | Role | Notes |
|---|---|---|
| `ip netns` | Create, list, and execute commands inside named network namespaces | Requires appropriate privileges, often run with `sudo` in labs |
| `veth pair` | Two ends of a "virtual network cable"; packets entering one end exit the other | One end can reside in namespace A, the other in namespace B or the host |
| Linux bridge | Connects multiple interfaces at Layer 2 | Enables data exchange between namespaces; **not a firewall by itself** |
| Route / default gateway | Determines the next hop for packets | A namespace lacking a route to a destination may fail to send packets |
| NAT / IP forwarding | Enables or translates paths to external networks | Typically managed by the host, runtime, or CNI |
| Firewall / NetworkPolicy | Decides which traffic is permitted | Must be enforced along the path; individual configs require verification |

### 3.1. Visualizing Two Netns Connected via Veth

```mermaid
flowchart LR
  subgraph HOST["One Linux host sharing a kernel"]
    subgraph A["netns: app-ns"]
      APP["Process A"]
      ALO["lo: 127.0.0.1"]
      VA["veth-a: 10.66.0.1/30"]
      APP --- ALO
      APP --- VA
    end
    subgraph B["netns: db-ns"]
      DB["Process B"]
      BLO["lo: 127.0.0.1"]
      VB["veth-b: 10.66.0.2/30"]
      DB --- BLO
      DB --- VB
    end
  end
  VA <-->|"Veth pair: bidirectional packets"| VB
```

Here, the two namespaces have separate interface tables, IPs, and routes, yet **a link exists between them**. Being able to transmit packets says nothing about whether the application is authorized to read data from the other side. Application-layer authorization and firewalls remain necessary.

### 3.2. Typical Packet Transmission Sequence

When a process in `app-ns` sends a packet to `10.66.0.2`:

1. The process creates a socket in `app-ns`.
2. The kernel consults `app-ns`'s routing table and selects `veth-a`.
3. The packet enters `veth-a` and emerges at `veth-b` inside `db-ns`.
4. `db-ns`'s network stack processes the packet; firewalls and the receiving service decide whether to accept it.
5. Reply packets follow `db-ns`'s routing table back across the veth pair.

No NAT configuration is needed in this **direct veth-between-two-namespaces-on-the-same-subnet** model. To route packets outside the lab, you would need additional routes, a bridge/gateway, IP forwarding, and possibly NAT. Do not enable forwarding or add NAT rules on production hosts solely for lab exercises.

## 4. Linux Practice: Creating Two Network Namespaces

**Environment:** a dedicated Linux lab VM with `iproute2`, `ping`, and network administration privileges. These commands modify the lab machine's network configuration, so run them only in an authorized environment, never on production Kubernetes nodes. Choose names `lesson-a` and `lesson-b` after confirming no namespaces with those names already exist.

### 4.1. Create Namespaces and the Veth Pair

```bash
# Check existing named network namespaces first.
sudo ip netns list

sudo ip netns add lesson-a
sudo ip netns add lesson-b

# Create both ends of a single veth pair.
sudo ip link add veth-a type veth peer name veth-b

# Move each end into a network namespace.
sudo ip link set veth-a netns lesson-a
sudo ip link set veth-b netns lesson-b
```

Immediately after creation, the two namespaces have independent interfaces, though the veth interfaces are typically down and lack IP addresses. Host processes no longer see the two veth ends in the host's interface list once moved into their respective namespaces.

### 4.2. Assign Addresses, Bring Up Interfaces and Loopback

```bash
sudo ip -n lesson-a address add 10.66.0.1/30 dev veth-a
sudo ip -n lesson-b address add 10.66.0.2/30 dev veth-b

sudo ip -n lesson-a link set dev lo up
sudo ip -n lesson-b link set dev lo up
sudo ip -n lesson-a link set dev veth-a up
sudo ip -n lesson-b link set dev veth-b up

# View each namespace's separate interface status and routes.
sudo ip -n lesson-a address show
sudo ip -n lesson-b address show
sudo ip -n lesson-a route show
sudo ip -n lesson-b route show
```

Each namespace should have a directly connected route to `10.66.0.0/30` via its veth end. There is no default route to the Internet in this example. IPv6 link-local addresses may appear depending on the system, though the lab uses IPv4 for clarity.

### 4.3. Test Connectivity and Loopback Scope

```bash
# From lesson-a to lesson-b's veth address:
sudo ip netns exec lesson-a ping -c 2 -W 1 10.66.0.2

# From lesson-b to lesson-a:
sudo ip netns exec lesson-b ping -c 2 -W 1 10.66.0.1

# Each side tests its own loopback:
sudo ip netns exec lesson-a ping -c 1 127.0.0.1
sudo ip netns exec lesson-b ping -c 1 127.0.0.1
```

**Expected results:** the two namespaces can ping each other over the veth pair if the lab machine permits ICMP and the interfaces are up. Each side can ping its own loopback address. Neither automatically has a path to the Internet because there is no default gateway or external network connection.

If `ping` fails, check addresses, `UP` state, routes, firewalls, the `ping` utility, and permissions needed to send ICMP. Do not hastily conclude "namespaces provide absolute security" just because ping fails; routing errors, missing interfaces, or firewall rules produce the same result.

### 4.4. Clean Up the Lab

```bash
# Delete only the namespaces created by this lab.
sudo ip netns del lesson-a
sudo ip netns del lesson-b
```

When both veth ends still belong to these namespaces, they are destroyed along with the namespaces once no processes hold references to them. If a process is still using a namespace, resources may persist until it exits; verify before assuming the environment is completely cleaned up.

### 4.5. Takeaways from the Lab

- **Separation:** the two namespaces have separate interface tables and routing tables.
- **Loopback address:** `127.0.0.1` does not reach processes in another namespace.
- **Intentional connectivity:** veth lets packets cross namespace boundaries.
- **Not synonymous with security policy:** once veth is connected, both sides can send packets; to allow only specific services/ports, you must add filtering or authentication at the appropriate layer.
- **No kernel isolation:** both namespaces still use the lab machine's Linux kernel.

## 5. In Containers: How Netns Is Provisioned and Shared

Container runtimes usually combine multiple Linux namespaces (PID, mount, user, network, UTS, IPC, ...) with cgroups, capabilities, and other security controls. Specifically, the **network namespace determines the process's network context**, yet does not govern file permissions, CPU/RAM quotas, secret readability, or Kubernetes API access.

### 5.1. Containers with Dedicated Netns

In standard container networking modes, the runtime creates/attaches a netns, places an interface inside it, and configures IP, routes, DNS, and attachment to a bridge or plugin-managed network. Two containers in different netns normally have separate loopback and port spaces, yet can still communicate across connected networks.

Examples of networking choices in Docker Engine on Linux:

| Run mode | Network view | Consequence |
|---|---|---|
| Bridge network | Container gets its own netns, interface connected to a Docker-managed bridge | Container gets its own IP; connectivity and NAT depend on bridge/network configuration |
| `--network none` | Container is not attached to external networks; essentially loopback only | Greatly reduces inbound/outbound paths; does not block kernel risks or data exposure via other resources |
| `--network host` | Container uses the host's network namespace (on Linux Engine) | No host/container network boundary like bridge; host-wide port conflicts and interface visibility |
| Sharing another container's netns | Both containers share IP, socket, and loopback space | Fits sidecar patterns, yet removes network isolation between the two processes |

Implementation details vary by runtime, rootless mode, Docker Desktop, and OS. Do not assume all container platforms handle `host` networking identically.

### 5.2. A Linux Namespace Is Not a Kubernetes Namespace

| Concept | Layer | Primary scope |
|---|---|---|
| **Linux network namespace** | Linux kernel | Network stack of a process group: interfaces, IPs, routes, sockets, loopback |
| **Kubernetes Namespace** | Kubernetes API | Logical scope for resource naming, quotas, RBAC, and policy target selection |
| **Pod** | Kubernetes deployment unit | Group of containers sharing IP address and network namespace, and potentially volumes |
| **NetworkPolicy** | Kubernetes API + enforcing plugin | Declares allowed ingress/egress traffic for selected Pods |
| **CNI** | Container network integration interface | Plugin that configures/tears down network namespaces, interfaces, IPs, and networking; enforcement depends on plugin |

A Kubernetes Namespace **does not inherently isolate network connectivity** between Pods in different namespaces. Nor does RBAC restrict TCP/UDP traffic. Control layers serve distinct purposes and must work together.

## 6. Kubernetes Pods and Practical Isolation Scope

### 6.1. Containers in the Same Pod Share Networking

In the standard Pod model, containers within the same Pod **share a single network namespace**:

- Same **Pod IP**, network interfaces, and routes.
- Same port space. Two processes binding the same address/port/protocol cannot run simultaneously unless explicit socket sharing is engineered.
- Can reach each other over `localhost` when a service listens on that address.
- No separate NetworkPolicy boundary between an application container and a sidecar inside the same Pod.

Pods also typically use a **sandbox/infra container** to hold the network namespace and network setup; workload containers join that network space. This is a common implementation detail; for security analysis, the key point is that **the Pod is the unit of network sharing**, not each individual container having an independent netns.

```mermaid
flowchart LR
  subgraph NODE["Kubernetes node: shared kernel"]
    subgraph PODA["Pod A — shared network namespace (IP A)"]
      API["API Container :8080"]
      SIDE["Sidecar / proxy"]
      API <-->|"localhost"| SIDE
    end
    subgraph PODB["Pod B — separate network namespace (IP B)"]
      DB["Database Container :5432"]
    end
  end
  API <-->|"Pod network; policy if supported"| DB
```

**Security consequence:** a compromised sidecar can send requests to the application's `localhost` port inside the same Pod; a NetworkPolicy between two Pods cannot block this internal traffic. You must assess the trust level of every sidecar container, shared permissions, mounted secrets, and application-level authentication.

### 6.2. When a Pod Uses `hostNetwork: true`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: host-network-example
spec:
  hostNetwork: true
  containers:
    - name: demo
      image: registry.example.com/demo@sha256:REPLACE_WITH_REAL_DIGEST
```

The illustrative manifest above **is not recommended for standard applications**. With `hostNetwork: true`, the Pod uses the node's network namespace. This expands reachable interfaces, routes, and ports; whether NetworkPolicy applies to host-network Pods **depends on the CNI and deployment**. Never assume policies written for normal Pods block traffic in the same way.

Distinguish this from `hostPort`: `hostPort` maps a Pod's port onto the node via runtime/CNI mechanisms, expanding exposure without necessarily placing the container into the host network namespace. Both `hostNetwork` and `hostPort` require reviewing actual business need and exposure rules.

### 6.3. Pod Networking and CNI

In the standard Kubernetes networking model, Pods have their own IP addresses and can communicate over the Pod network when infrastructure provides connectivity. The **CNI (Container Network Interface)** sets up and tears down network connectivity, allocates IPs, configures routes, and provides additional functions depending on the plugin.

Real-world implementations may use:

- Bridges or veth pairs connected to the node network.
- Overlays (e.g., encapsulation) to carry packets across nodes.
- Native routing or directly routable IP allocation.
- Packet processing via `iptables`/`nftables`, eBPF, or specialized dataplanes.

**CNI establishing connectivity** and **CNI enforcing NetworkPolicy** are two separate capabilities to verify. Having a working Pod network does not guarantee NetworkPolicy rules are enforced.

## 7. NetworkPolicy: Restricting Traffic Between Pods

The Kubernetes `NetworkPolicy` object describes allowed traffic for a set of Pods matched by label selectors. With an enforcing plugin, standard NetworkPolicy primarily handles **ingress** (entering Pods) and **egress** (leaving Pods) at the **network/transport layer**, such as IP, TCP, UDP, and SCTP where supported.

### 7.1. Rules to Remember

1. **No policy selecting a Pod by default:** the Kubernetes NetworkPolicy API does not block traffic for that Pod on its own; actual connectivity still depends on infrastructure/CNI and other controls.
2. **A Pod is isolated per direction:** once a policy selects a Pod and includes `Ingress` or `Egress` in `policyTypes`, only connections permitted in that direction are allowed under standard NetworkPolicy semantics.
3. **Allows are additive:** if multiple policies select the same Pod, permitted traffic sets are **unioned**. Standard NetworkPolicy provides no ordered "deny" rule to override another allow.
4. **Evaluated at both ends if both are isolated:** Pod A → Pod B traffic requires A's egress to allow it **and** B's ingress to allow it.
5. **A policy lives in a Kubernetes Namespace** and `podSelector` selects Pods within that same Namespace; `namespaceSelector` selects Namespaces by label to allow cross-namespace flows.
6. **NetworkPolicy does not provide application authentication, TLS, or L7 authorization.** An allowed TCP connection can still carry unauthorized requests if the service does not verify identity and permissions itself.

### 7.2. Illustrative Model

Suppose namespace `inventory` has three workloads:

- `frontend`: calls `inventory-api` over TCP 8080.
- `inventory-api`: processes requests and calls `postgres` over TCP 5432.
- `postgres`: accepts connections only from `inventory-api`.

Goal: default-deny ingress/egress and **open only required flows**. In this lab, assume all three workloads are in the same namespace with labels `app=frontend`, `app=inventory-api`, and `app=postgres`. Other flows such as ingress controller traffic, probes, DNS, and monitoring must also be configured according to your architecture.

```mermaid
flowchart LR
  F["frontend (app=frontend)"]
  A["inventory-api (app=inventory-api)"]
  D["postgres (app=postgres)"]
  F -->|"TCP 8080"| A
  A -->|"TCP 5432"| D
```

### 7.3. Step 1 — Default Deny in Both Directions

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: inventory
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

`podSelector: {}` selects every Pod in namespace `inventory`. The policy has no `ingress` or `egress` allow rules, so when enforced by the CNI, all selected Pods have no NetworkPolicy-permitted ingress or egress traffic, except traffic outside the scope of the API/CNI. This serves as the baseline for opening permissions connection by connection.

**Do not apply abruptly to production:** this policy can break DNS, service calls, and gateway ingress. Stage it in a test namespace first and verify dependencies.

### 7.4. Step 2 — Allow Frontend to Call API

Both source and destination are under default deny, so **two policies** are needed:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-egress-to-api
  namespace: inventory
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: inventory-api
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-from-frontend
  namespace: inventory
spec:
  podSelector:
    matchLabels:
      app: inventory-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

These are the two allowed ends of **one communication requirement**. The first policy selects source `frontend` and allows egress to Pods labeled `inventory-api`; the second selects target `inventory-api` and allows ingress from `frontend`.

### 7.5. Step 3 — Allow API to Call Database

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-egress-to-postgres
  namespace: inventory
spec:
  podSelector:
    matchLabels:
      app: inventory-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: postgres-ingress-from-api
  namespace: inventory
spec:
  podSelector:
    matchLabels:
      app: postgres
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: inventory-api
      ports:
        - protocol: TCP
          port: 5432
```

Expected results if selectors match and the CNI enforces properly:

| Source → destination | Port | Expected result | Reason |
|---|---:|---|---|
| frontend → inventory-api | TCP 8080 | Allowed | Source egress and destination ingress are both open |
| inventory-api → postgres | TCP 5432 | Allowed | Corresponding pair of policies exists |
| frontend → postgres | TCP 5432 | Blocked | Neither allowed from frontend nor accepted by postgres |
| postgres → frontend | TCP 8080 | Blocked | No rule permits this flow |
| inventory-api → Internet | TCP 443 | Blocked | No matching egress rule |
| frontend → DNS | UDP/TCP 53 | Blocked until DNS flow is opened | Default deny egress still applies |

**Reply packets** for an established connection permitted by NetworkPolicy are treated as part of that connection in stateful implementations as required by policy semantics. No reverse-direction policy is needed solely for reply traffic. However, initiating a **new connection** in the reverse direction is a separate flow and requires its own policy.

### 7.6. Step 4 — Accounting for DNS and Hidden Dependencies

If workloads resolve DNS names instead of raw IPs, you must ensure a path to the DNS resolver. The example below is **only a template for clusters where DNS Pods live in `kube-system` with label `k8s-app=kube-dns`**; not all clusters use the same topology or labels.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: app-egress-to-cluster-dns
  namespace: inventory
spec:
  podSelector:
    matchExpressions:
      - key: app
        operator: In
        values:
          - frontend
          - inventory-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

`namespaceSelector` and `podSelector` within the **same list element** under `to` have an **AND** relationship: selecting only DNS Pods with matching labels **inside** the selected namespace. Writing them as two separate `to` list items creates an **OR** relationship and can widen access beyond expectations.

Verify:

- Does cluster DNS run with those Pods/labels, or does it use another service, NodeLocal DNSCache, or external DNS?
- Is policy applied before or after NAT and Service IP translation by the active CNI?
- Does the application also need external DNS, proxies, metadata endpoints, registries, or telemetry sinks?

Never open `egress: - {}` to "fix DNS," because that allows egress to all destinations. Permit only verified destinations and ports, or use platform-managed egress policies suited to your environment.

### 7.7. Selecting Cross-Namespace Sources/Destinations

Hypothetical example:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: reporting
        podSelector:
          matchLabels:
            role: consumer
    ports:
      - protocol: TCP
        port: 8080
```

This sample ingress policy allows only Pods with `role=consumer` **in Kubernetes Namespaces labeled `team=reporting`**. Namespace labels are critical governance metadata: if an untrusted actor can edit namespace labels, they can alter which sources are allowed by the policy. Restrict and audit label modification permissions in multi-tenant designs.

`ipBlock` can be used with CIDRs for IP addresses; its effectiveness for Pod IPs, Services, SNAT/DNAT, and external traffic depends on the plugin and actual packet path. Avoid using `ipBlock` as a wholesale replacement for workload identity in Pod-to-Pod flows when selectors can be used.

## 8. Security Boundaries You Must Not Infer from Netns

### 8.1. Shared Kernel

Two network namespaces have separate network interfaces yet still share the same kernel. If a process acquires special privileges or exploits a kernel/runtime vulnerability, the netns boundary may not hold. Complementary measures:

- Run workloads as non-root whenever feasible.
- Drop unnecessary capabilities, paying special attention to `CAP_NET_ADMIN`, `CAP_NET_RAW`, and `privileged`.
- Use seccomp and AppArmor/SELinux as supported by the system.
- Keep the kernel, container runtime, and nodes patched.
- Restrict `hostPath`, host namespaces, and access to system sockets.

`CAP_NET_ADMIN` can let a process administer interfaces, routes, or network rules within its privilege/namespace scope. `CAP_NET_RAW` allows certain operations to create raw sockets and send low-level packets. Granting these privileges can increase the ability to observe, spoof, or alter traffic within the namespace; do not grant them merely for debugging convenience.

### 8.2. Kubernetes NetworkPolicy Does Not Filter Everything

Typical limitations of standard NetworkPolicy:

- **Does not block `localhost` traffic between containers in the same Pod**, because they share a network namespace.
- **Does not replace TLS, mTLS, JWT, authorization checks, or secret protection.**
- **Not an API for filtering HTTP paths, methods, or user identities.** Application-layer policies require a gateway, service mesh, or equivalent capability.
- **Does not automatically act as a firewall for all external services**, nor define policies by FQDN. Some CNIs offer extensions, though those are not guaranteed features of standard NetworkPolicy.
- **Does not guarantee identical semantics for `hostNetwork`/host traffic across all CNIs.** Check plugin documentation and test host, NodePort, load balancer, hairpin, and NAT paths.
- **Does not prevent creating high-privilege Pods**; requires RBAC, Pod Security Admission, and admission policies.
- **Does not isolate connections just because Pods are in different namespaces.** Without an active policy, separate namespaces are not evidence of "network isolation."

### 8.3. Connection to Network Threat Modeling

For each flow, record:

| Flow | Trust boundary | What to control |
|---|---|---|
| Internet → gateway → Pod | Untrusted network to workload | TLS, authentication, input validation, rate limiting, ingress policy |
| Frontend Pod → API Pod | Two distinct workloads/identities | Bidirectional NetworkPolicy, workload identity, API authorization |
| API Pod → database | Workload to sensitive data | Selective egress/ingress, TLS, database permissions, secret rotation |
| Pod → Kubernetes API | Workload to control plane | Service account, RBAC, token scope, auditing |
| Pod → node/host | Container to kernel/host | Security context, minimal capabilities, no `hostNetwork` unless needed |
| Pod → metadata/Internet | Workload to external systems | Egress policy, proxy, destination authentication, credential protection |
| Pod/node → SIEM | Runtime to monitoring system | Log integrity, limiting sensitive data, read permissions, and retention |

For instance, a Pod compromised via HTTP could still try calling a metadata endpoint, the Kubernetes API, or a database if networking and credentials permit. Netns defines only the network view; **privileges and reachable paths** govern lateral movement. Therefore, every trust boundary should be checked with both network policies and identity/authorization controls.

## 9. Observing and Verifying on Kubernetes

### 9.1. Read Configuration Before Testing Connectivity

```bash
# List Pods and labels that NetworkPolicy will select.
kubectl get pods -n inventory --show-labels

# Inspect all active NetworkPolicies in the namespace.
kubectl get networkpolicy -n inventory
kubectl describe networkpolicy -n inventory
kubectl get networkpolicy -n inventory -o yaml

# Check networking fields and security context of a workload.
kubectl get pod -n inventory <pod-name> -o yaml
```

In the last command, replace `<pod-name>` with a valid Pod name. Look for indicators such as `hostNetwork`, `hostPort`, service account, container ports, labels, and `securityContext`. Verify policy selectors against **actual Pod labels**, not just Deployment names.

### 9.2. Verifying Namespace from the Process Perspective

In Linux, `/proc/<pid>/ns/net` links allow observing the network namespace identity by namespace inode. If a container includes the needed utilities, a reference command:

```bash
# Inside a container shell that has /proc and readlink:
readlink /proc/self/ns/net

# Inspect interfaces/routes if the image includes iproute2.
ip address show
ip route show
```

Two processes showing the same netns inode on the same host normally share a network namespace. Do not infer from two containers having the same Pod IP that they are network-isolated from each other. For minimal images lacking a shell or `ip`, use platform-approved observability tools or controlled debug containers; avoid adding shells and admin tools into production images solely for debugging convenience.

### 9.3. Building a Traffic Verification Matrix

Before rolling out policies, prepare test cases:

| Test case | Source | Destination/port | Expectation |
|---|---|---|---|
| T1 | frontend | inventory-api:8080 | Allowed |
| T2 | frontend | postgres:5432 | Blocked |
| T3 | inventory-api | postgres:5432 | Allowed |
| T4 | inventory-api | Internet:443 | Blocked unless an exception exists |
| T5 | frontend | DNS resolver:53 | Allowed when proper DNS policy is present |
| T6 | Pod in another namespace | inventory-api:8080 | Blocked if no ingress policy allows that source |
| T7 | One container in a Pod | Another container in the same Pod via `localhost` | May connect if service listens and no other control blocks it |
| T8 | Pod requesting `hostNetwork` | Node interface | Must be reviewed separately; do not extrapolate from T1–T6 |

Tests should run from a controlled client **in the exact namespace, Pod labels, and network path** being verified. If the target image is distroless without `sh`/`curl`/`nc`, use a separate authorized test Pod assigned appropriate labels; check that the test Pod does not inadvertently match other policies.

Example using `nc` from a test container:

```bash
# Illustrates testing TCP connectivity from inside a test Pod.
nc -z -w 3 inventory-api 8080
nc -z -w 3 postgres 5432
```

In the lab, T1/T2 results are meaningful only when **the test Pod actually carries label `app=frontend` and is subject to the same policies**. Running a command from an administrator's workstation or from the host node is not equivalent to testing egress from the source Pod.

For diagnostics, combine:

1. Does DNS resolve the service address correctly?
2. Do packets traverse the expected CNI path and NetworkPolicy?
3. Is the failure a **timeout from network/policy**, **connection refused from no listener**, or **HTTP 401/403 from application authorization**?
4. Do the Pod and Namespace carry the right labels?
5. On both source and destination, does the corresponding policy direction permit the flow?
6. Do NAT, mesh proxies, `hostNetwork`, node-local DNS, or custom rules affect the path?

A successful connection does not prove encryption, authentication, or proper data authorization. Nor does a failed connection automatically prove NetworkPolicy is working: you must verify the root cause.

## 10. Incident Scenarios and Team Responsibilities

### Scenario A — NetworkPolicy "Created" Yet Pod Still Calls Everywhere

An application team adds a `NetworkPolicy` to a namespace and tests calling an unexpected external API; the connection still succeeds.

**Investigation direction:**

- Check whether the policy selects the right Pods and includes the `Egress` direction.
- Verify whether the CNI supports/enforces Kubernetes NetworkPolicy.
- Check whether another policy already grants broader egress; allows are additive.
- Determine whether traffic actually leaves via the Pod network or via `hostNetwork`/proxy/tunnel.
- Inspect IPs, Services, DNS, and NAT to confirm the destination is understood accurately.

**Role split:** Developers describe legitimate flows and workload needs; Platform verifies enforcement, dataplane, and policies; Security assesses gaps, impact, and deployment approval conditions.

### Scenario B — API Breaks After Enabling Default Deny

After enabling default deny, `frontend` cannot call `inventory-api`, or `inventory-api` cannot connect to `postgres`.

**Investigation direction:**

1. Confirm both **source egress** and **destination ingress** are opened for the right port.
2. Check Pod labels and running namespaces, and whether the application's actual port differs from `Service.port`/`targetPort`.
3. Check DNS; if DNS is blocked, the app may report "name resolution failed" before even attempting TCP.
4. Test connectivity against the actual IP/port and inspect CNI/policy logs if supported.
5. Add precise allow rules, review with service owners, and re-test blocked cases.

Do not resolve the issue by switching default deny to long-term allow-all. If an operational exception is unavoidable, bound its scope, owner, and expiration time.

### Scenario C — Sidecar and Application Share `localhost`

The `api` app binds only `127.0.0.1:9000` assuming "nothing outside this container can reach it." However, a sidecar in the same Pod can call that port because both containers share a netns.

**Remediation direction:**

- Evaluate whether the sidecar is truly trusted at the same level as the app, and who manages the sidecar's image/credentials.
- If privilege separation is needed, enforce authentication/authorization on the endpoint, appropriate socket permissions, or a different workload boundary rather than relying solely on loopback.
- Scope secrets mounted per container and read access on shared filesystems/volumes.
- Monitor and review sidecar changes as part of the trust boundary.

**Lesson:** A Pod is the unit sharing a network namespace. Pod-to-Pod NetworkPolicies do not protect container-to-container traffic inside a Pod.

### Scenario D — Pod Uses `hostNetwork` to "Fix Networking"

A service switches to `hostNetwork: true` to work around connectivity errors. Immediately, the service can observe node interfaces and use host ports.

**Remediation direction:**

- Identify the root cause: CNI error, route, DNS, MTU, policy, or service discovery.
- Restore the standard Pod network model if there is no mandatory technical requirement.
- If a special task requires `hostNetwork`, define the owner, node boundaries, capabilities, egress rules, and monitoring aligned with the CNI implementation.
- Security evaluates the expanded attack surface; Platform builds guardrails to prevent widespread adoption.

## 11. Prevention Guide Across the DevSecOps Lifecycle

Because DEVSECOPS_CONTAINER_SECURITY covers security from image builds, SBOMs, and registries to runtime, understanding network namespaces must align with pre- and post-deployment steps:

| Stage | Network questions and responsibilities |
|---|---|
| **Application design** | Developers define required inbound/outbound flows, ports, protocols, destinations, and secrets; avoid unverified dependencies |
| **Image build** | Inspect base image/dependencies; omit unnecessary privileged networking tools; run non-root, drop capabilities; do not bake in tokens |
| **CI/CD and SBOM** | Platform restricts runner egress, dependency download and registry push rights; generates SBOM tied to the exact image digest |
| **Registry** | Restrict push/pull identities, verify provenance and artifacts; control node/runner registry connection paths |
| **Kubernetes admission** | Control `hostNetwork`, `hostPort`, `privileged`, capabilities, and image sources; enforce baseline Pod policies |
| **Runtime** | CNI enforces NetworkPolicy; verify actual routes, DNS, source/destination; pair with RBAC, TLS, and API permissions |
| **Monitoring/response** | Watch abnormal egress, unusual DNS lookups, lateral movement traffic; maintain owners to isolate, revoke credentials, and recover |

### 11.1. Pre-Production Checklist

- [ ] Enumerate legitimate ingress/egress with destination, port, protocol, owner, and justification.
- [ ] Application containers run with least privilege, not requiring `CAP_NET_ADMIN`/`CAP_NET_RAW`/`privileged` unless needed.
- [ ] `hostNetwork` or `hostPort` is not enabled merely to work around network misconfigurations.
- [ ] Checked whether the Pod has sidecars sharing `localhost` and secret access.
- [ ] NetworkPolicies have appropriate default deny and minimal allows; both source and destination are checked.
- [ ] Verified Pod/Namespace labels, permissions to edit labels, and additive policy effects.
- [ ] CNI enforces policies; tested at least one **allowed** flow and one **blocked** flow.
- [ ] DNS, telemetry, registry, service discovery, and ingress gateway are included in the dependency table.
- [ ] Application authentication/authorization, credential protection, and encryption are in place when sensitive data traverses the network.
- [ ] Abnormal traffic monitoring, alerts, runbooks, and traceability from Pod → image digest → owner are in place.

## 12. Self-Check Exercises

### Exercise 1 — Identifying Netns Scope

Two containers X and Y run in separate network namespaces, each with a process bound to `127.0.0.1:8080`. An administrator connects the two namespaces using a veth pair.

Answer:

1. Do the two processes have a port conflict? Why or why not?
2. If X calls `127.0.0.1:8080`, which process does it reach?
3. Can X call Y's veth address? What conditions are required?
4. Does the veth pair automatically guarantee only X can call Y?

**Hint:** Each namespace has its own loopback/sockets; reaching across veth requires IP addresses, routes, a listening service, and permitting rules. Veth only provides a link, not a permission filter.

### Exercise 2 — Analyzing NetworkPolicy by Direction

Namespace `inventory` has default deny ingress/egress. A new policy allows ingress to `inventory-api` from `frontend` on TCP 8080, but there is no egress policy for `frontend`.

1. Can `frontend` successfully initiate a connection to the API under standard NetworkPolicy?
2. Which direction and which Pods need an additional rule?
3. If another policy already opened egress to all destinations for `frontend`, does a narrower allow shrink egress back down?
4. Why does testing connectivity from the host node not substitute for testing from the `frontend` Pod?

**Guided answer:** The source is egress-isolated, so it remains blocked; you must allow `frontend` egress to the API. Allows are unioned and do not narrow broader existing allow policies. The host and Pod have different network paths and identities.

### Exercise 3 — Finding Flawed Assumptions

A team claims: "Two containers in the Pod are isolated because Kubernetes has NetworkPolicy. The app binds localhost so the sidecar cannot reach it. Pods in other namespaces cannot see this Pod. We don't need to check DNS or hostNetwork."

Identify **at least four false assumptions** and rewrite a short threat model paragraph covering: assets, trust boundaries, potential attack paths, required controls, and verification methods.

### Exercise 4 — Designing Policy for a New Service

A service `report-api` needs to:

- Receive HTTPS via an ingress controller.
- Call `postgres` on TCP 5432.
- Call an external third-party API on TCP 443.
- Resolve DNS and send telemetry.

Create a **flow table** including source, destination, port, protocol, justification, identity, and owner; then identify which parts use standard NetworkPolicy, which need an egress proxy/destination control, and which need TLS and authorization. Finally, define "allowed" and "blocked" test cases for each flow group.

**Hint:** Standard NetworkPolicy works well with pod/namespace selectors and CIDRs; FQDN-based policies or HTTP-level API permissions require supplementary platform-dependent solutions.

## 13. Core Knowledge Summary

1. **Network namespaces** separate interfaces, IPs, routes, loopback, and sockets across process groups; they still share the kernel.
2. **Veth, bridges, routes, and CNI** establish connectivity between network spaces. They do not inherently restrict which applications may exchange data.
3. **A standard Kubernetes Pod is the unit sharing a network namespace.** Containers in the same Pod share IP/`localhost`; a Kubernetes Namespace is a governance concept distinct from a Linux network namespace.
4. **NetworkPolicy requires CNI enforcement** and generally operates on an additive allow model, isolating ingress or egress independently. When both Pods are isolated, both sender and receiver must allow the flow.
5. **Network isolation scope has limits:** `hostNetwork`, host traffic, NAT, DNS, intra-Pod `localhost` traffic, container privileges, and the application layer require additional controls.
6. **Verify with experiments and evidence:** a single passing or failing connection is insufficient. Reconcile Pod labels, policies, CNI, routes, DNS, TCP listeners, logs, and authorization outcomes.

## References

- [Linux manual — network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html): network resources separated by namespaces and how namespaces persist.
- [Linux manual — veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html): principles of virtual Ethernet pairs.
- [Linux manual — ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html): creating, inspecting, and running commands in namespaces.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): how containers in a Pod share networking and resources.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress, egress, selector semantics, and policy limits.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): configuring privileges, capabilities, and permissions.
- [Docker — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): connecting containers over a bridge network.

**Key message:** Network namespaces let Linux separate a process's network view, while **controlling who can connect to whom** is the responsibility of network policies, identities, and application protection mechanisms. When designing container security, model both the packet path and privilege boundaries, then verify each case with real observations.
