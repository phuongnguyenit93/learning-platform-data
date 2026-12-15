# Network Namespaces and Interfaces in Containers: Foundations of Network Isolation and Security

## 1. What Problem Do Network Namespaces Solve?

A single Linux machine can run dozens or hundreds of containers simultaneously. If all applications saw the exact same interfaces, routing tables, IP addresses, and sockets as a single operating system, operating and isolating services would be difficult to control. A **network namespace (netns)** is a Linux kernel mechanism that provides **isolated network contexts**, so that processes in different contexts can have their own network interfaces, addresses, routes, sockets, and network states.

When an ordinary container is assigned its own netns, running `ip addr` inside it typically shows only the interfaces belonging to the **container's netns**, such as `lo` and `eth0`; it does not automatically see every interface on the host. A container can use `127.0.0.1` without directly colliding with a container in another netns. Two containers can both listen on TCP/8080 inside **two separate netns** without contending for the same port in the **host network namespace**.

However, **a network namespace is neither a firewall nor a separate-kernel virtual machine**. Different netns still share the Linux kernel and can be connected via **virtual Ethernet pairs (veth), Linux bridges, routing, NAT, overlays, or other network drivers**. If the network between them permits connectivity, data can still flow across. A system still requires firewalls, policies, identity, and access control to achieve security objectives.

### Learning Objectives

After completing this lesson, learners will be able to:

1. Explain **network namespaces**, network stack isolation, and how they differ from PID/user/mount namespaces.
2. Understand how **loopback, `eth0`, veth pairs, Linux bridges, virtual NICs, routes, DNS, and NAT** operate.
3. Distinguish container networking modes: **bridge, host, none, macvlan, ipvlan, overlay, and rootless** according to requirements.
4. Explain why **containers in the same Kubernetes Pod typically share a network namespace**, whereas separate Pods have separate network spaces under the standard model.
5. Understand the responsibilities of CNI, IPAM, Kubernetes Services, and data planes (iptables, nftables, IPVS, and eBPF when used).
6. Analyze the risks of publishing host ports, using `hostNetwork`, granting `CAP_NET_ADMIN`, misconfiguring NetworkPolicy, or misunderstanding `localhost`.
7. Use **read-only inspection** commands, build an isolated netns lab, and test allowed/denied flows.

Within the **SECURITY_NETWORK_SECURITY** module, this knowledge connects to **network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, TLS, DNS, cloud networking, and zero trust architecture**. Container networking is an important infrastructure layer, not a replacement for those upper layers.

> **Safety scope:** Labs use private example names and IPs and should only be run on a Linux VM owned by the learner or in an authorized environment; do not run commands that create/delete namespaces or modify routes, firewalls, or Docker networking on production nodes. When inspecting live environments, prefer read-only commands and avoid exporting logs containing internal details.

## 2. What Does Each Network Namespace Contain?

A Linux network namespace isolates multiple objects of the **network stack**. Notable groups of objects include:

| Object | Inside netns | Practical Impact |
|---|---|---|
| Network devices/interfaces | Each netns owns the interfaces placed into it | Container A's `eth0` is not Container B's `eth0` |
| IPv4/IPv6 addresses | Bound to interfaces per netns | Containers can use different network ranges |
| Routing tables / policy routing | Separate routing context | Different default gateways, even on the same host |
| Loopback interface | Has its own `lo` | `127.0.0.1` and `::1` are bound to the active netns |
| Sockets and port bindings | Sockets live in the process's network context | Two netns can bind the same port without direct conflict |
| Neighbor/ARP/ND state | Per interface and netns scope | Layer 2/Layer 3 reachability depends on each specific link |
| Netfilter/nftables state | Tables and network state scoped per netns/driver | Not every rule visible inside a container is a host policy |
| Network-specific sysctls | Many parameters are tied to a network namespace | Not **every** kernel sysctl is namespaced |
| Certain protocol-stack settings | Port ranges, socket settings, and relevant network info | Must be distinguished from DNS configuration files in the filesystem |

**Not all machine state is namespaced.** The kernel, hardware resources, and many administrative components remain shared. Other isolation mechanisms such as **user namespaces, mount namespaces, PID namespaces, cgroups, seccomp, and LSMs** provide complementary protection; using netns alone does not create a security boundary equivalent to an independent VM.

### 2.1. Host and Container Netns

~~~mermaid
flowchart TB
    subgraph NODE["One Linux host — shared kernel"]
        subgraph H["Host network namespace"]
            EN["Physical NIC / ens3"]
            BR["Bridge or routing"]
            FW["Host firewall / NAT"]
        end
        subgraph C1["Container A netns"]
            LA["lo"]
            EA["eth0 / 10.80.0.2"]
            APP1["Process A :8080"]
        end
        subgraph C2["Container B netns"]
            LB["lo"]
            EB["eth0 / 10.80.0.3"]
            APP2["Process B :8080"]
        end
        EA <-->|"veth pair A"| BR
        EB <-->|"veth pair B"| BR
        BR --> FW
        FW --> EN
    end
~~~

This is **one common bridge networking model**, not a mandatory implementation for every runtime or CNI. Containers may use host networking, rootless userspace networking, macvlan, SR-IOV, or overlays; in those cases, the placement of bridges/veths and the data path may differ.

### 2.2. Namespace Identity Is a Kernel Property, Not the Name `docker0`

A netns has an **identity via its namespace inode** displayed by `/proc/<pid>/ns/net`, for example `net:[4026532xxx]`. Two processes in the same netns share the same namespace identity under appropriate inspection. A `container-name`, an interface name `eth0`, or a Linux bridge `docker0` **is not an immutable identifier of a namespace**.

Namespaces created with `ip netns add` typically have **administrator-assigned names**; container runtimes usually create netns through their own management mechanisms and they may not appear in `ip netns list`. Do not use the list of named namespaces to infer all netns present on a host.

## 3. Loopback and the Concept of `localhost` in Containers

The **loopback interface (`lo`)** is bound to the active network namespace. Two familiar addresses are:

- IPv4: `127.0.0.1` (within the `127.0.0.0/8` loopback range).
- IPv6: `::1`.

If Container A and Container B are in **two separate netns**, a service bound only to `127.0.0.1:8080` inside A normally **cannot be reached directly by B via `127.0.0.1:8080`**. B will call B's own loopback. For B to call A over the network, A's service must listen on an appropriate address/interface, there must be network connectivity between the two netns, and firewalls/policies must allow it.

### 3.1. Binding `127.0.0.1` vs Binding `0.0.0.0`

~~~text
Container A netns:
  lo      127.0.0.1
  eth0    10.80.0.2

Application listens at 127.0.0.1:8080:
  A's own processes -> can connect via localhost
  B's network connection to 10.80.0.2:8080 -> normally not served

Application listens at 0.0.0.0:8080:
  A's own processes -> can connect
  B -> 10.80.0.2:8080 -> may connect if route + policy permit
  Internet -> A -> NOT automatically accessible
~~~

When used in a socket bind, `0.0.0.0` is a wildcard **within that specific netns**; it does not mean the application is exposed directly to the Internet. Public exposure also depends on published ports, routes, host firewalls, cloud security groups, and policies.

### 3.2. `localhost` Does Not Always Point to the Physical Host

When you enter a container shell and run `curl http://localhost:8080`, you are accessing a service in the **shell process's netns**. If the host has a service at `127.0.0.1:8080`, a standard bridge container cannot automatically reach that service via `localhost`.

**The path to reach the host** depends on the runtime/OS: the bridge gateway, host-specific DNS names, host network mode, or custom bridge/route configurations. Do not hardcode `127.0.0.1` as the "host address" inside a container.

### 3.3. An Important Exception: Containers in the Same Kubernetes Pod

In a standard Kubernetes Pod, application containers typically **share a single network namespace**; therefore:

- They see the same **Pod IP** and the same shared set of interfaces.
- If one container binds `127.0.0.1:8080`, another container in the Pod can call `localhost:8080`.
- They **cannot bind the exact same address/port/protocol simultaneously** if a socket conflict occurs in the shared netns.
- A Kubernetes namespace name (`metadata.namespace`) is used to organize API resources and policies, **not** a Linux network namespace.

A Pod with `hostNetwork: true` is a different case: the Pod uses the node's network namespace according to the environment's capabilities, introducing its own risks and port collisions. This is analyzed in the Kubernetes section.

## 4. Veth Pair: A "Virtual Ethernet Cable" Connecting Namespaces

A **veth pair** consists of two linked virtual interface ends. A frame entering one end can appear at the other end; the two ends can reside in **two different network namespaces**. This is a core building block of many container bridge networking models.

~~~mermaid
flowchart LR
    subgraph N1["Netns RED"]
        R["v-red / 10.200.0.1"]
    end
    subgraph N2["Netns BLUE"]
        B["v-blue / 10.200.0.2"]
    end
    R <-->|"veth peer — L2 link"| B
~~~

A veth pair **has no built-in cryptographic protection**. It is a local data-plane mechanism. If the two ends belong to two netns and routes/firewalls permit, both sides can exchange traffic. To share one physical uplink among multiple containers, one end of each veth is typically attached to a **Linux bridge or routing datapath on the host**.

### 4.1. Interface Names Are Not Security Identities

`eth0` is commonly the interface name inside a container; the peer end may be named `veth...` on the host. Names can change when a container restarts or is recreated. **ifindex** is the interface index within a netns; relying solely on a name or ifindex is insufficient to prove a trusted endpoint across a container's lifecycle.

When inspecting mappings, combine **container/pod identity, PID/netns inode, veth peer data, IPAM, bridge membership, and CNI logs**, rather than relying on a single MAC address or the name `eth0`.

### 4.2. What Does a Linux Bridge Do?

A **Linux bridge** acts as a Layer 2 virtual switch for the ports attached to it. It can forward frames between veth peers and an uplink according to kernel/bridge policy. With multiple containers on the same bridge, whether they can communicate directly depends on link state, VLAN/filtering, firewalls, and runtime configuration.

~~~mermaid
flowchart TB
    C1["Container A: eth0"] <-->|"veth A"| BR["Host Linux bridge"]
    C2["Container B: eth0"] <-->|"veth B"| BR
    C3["Container C: eth0"] <-->|"veth C"| BR
    BR --> RT["Host routing / netfilter"]
    RT --> NIC["Physical interface"]
~~~

Do not equate bridge networking with **container isolation**: containers attached to the same Docker bridge generally have connectivity between one another per network configuration unless blocked by policy. Containers on different bridges may still be connected through host routing or published services depending on configuration.

## 5. Packet Path from a Container to an External Network

Example of a rootful Docker IPv4 bridge model on a Linux host (illustrative, not describing every configuration):

~~~text
Container A
  process opens TCP connection to 203.0.113.80:443
       |
       v
  eth0 / 10.80.0.2
       |
       v
  veth peer -> Linux bridge
       |
       v
  Host routing + forwarding/filtering
       |
       v
  SNAT/MASQUERADE if configured
       |
       v
  Host physical NIC -> external network
~~~

### 5.1. Addressing and Default Gateway

A container needs a path to its destination. In a bridge network setup, it typically has an IP in a dedicated subnet along with a default route pointing to the container network's gateway, for example:

~~~text
Container eth0: 10.80.0.2/24
Default gateway: 10.80.0.1
Destination: 203.0.113.80

Route lookup:
  10.80.0.0/24 -> eth0
  0.0.0.0/0    -> via 10.80.0.1 dev eth0
~~~

Not every container has a default route; `none` mode, specific network policies, or a Pod configured with additional interfaces may differ.

### 5.2. Where Are NAT and Firewalls Applied?

In a traditional rootful Docker bridge model, the host may perform **SNAT/MASQUERADE** for outbound traffic and **DNAT or an equivalent proxy mechanism** for published inbound ports. These rules are configured by the runtime or networking tool within the appropriate scope and may use an iptables or nftables backend.

**Do not assume NAT automatically blocks all inbound traffic or protects the application.** A container with a published port can still receive external requests through the host; other ports may be blocked or reachable only internally depending on the bridge and rules. When a bridge container successfully calls the Internet, that proves **egress** only—not that it should be granted unrestricted outbound access.

### 5.3. East–West and North–South Connectivity

| Traffic Type | Example | Required Control Points |
|---|---|---|
| **East–west** | Container A → Container B or Pod → Pod | Microsegmentation, NetworkPolicy, service identity, TLS/mTLS |
| **North–south inbound** | Internet → LB/ingress → Pod | Firewall, WAF, ingress, TLS, authentication |
| **North–south outbound** | Pod/container → external API | Egress policy, DNS, NAT/proxy, firewall, identity |
| **Host↔container** | Node agent/host process → container network | Node firewall, namespaces, runtime policy |

**Separating netns** is the technical foundation for creating distinct network interfaces and paths; allow/deny decisions still require controls at the exact boundaries.

## 6. Docker Networking: bridge, host, none, and Other Options

Docker provides **network drivers/modes** with different connectivity mechanisms. Operators must understand **which mode is selected**, rather than assuming every Docker container has `docker0` and an `eth0` connected via veth.

| Mode | Typical Structure | Purpose | Risks or Limitations |
|---|---|---|---|
| **bridge** | Separate netns, veth, and host bridge in a rootful Linux model | Standalone applications on a single host | Peer-to-peer connectivity and published ports must be controlled |
| **host** | Container uses the **host's network namespace** | Tasks requiring direct host networking or specific performance/network traits | Reduced network isolation; ports can collide with the host |
| **none** | Container has a netns without a standard external network interface; loopback may be available | Network-less jobs, local data processing | Does not replace process/filesystem/capability isolation |
| **overlay** | Connects endpoints across multiple hosts using an appropriate overlay dataplane | Multi-host service networks | Underlay paths, tunnels, encryption, and policies require review |
| **macvlan** | Endpoint has an interface with its own MAC on the physical/logical network | Integration with certain existing L2 networks | Can increase L2 exposure; requires switch/uplink controls |
| **ipvlan** | Shares parent interface characteristics, handling L2/L3 depending on mode | Host-network integration model distinct from macvlan | Routing, IPAM, and isolation depend on mode |
| **rootless networking** | Docker/runtime runs without root using backends such as a userspace stack depending on version | Reduces daemon/runtime privileges | Dataplane, source IP, port handling, and performance differ from rootful bridge |

**There is no absolute security ranking across modes.** You must evaluate who has permission to use them, topology, firewall policies, workload identity, TLS, kernel privileges, observability, and application needs.

### 6.1. Docker Default Bridge vs User-Defined Bridge

In a traditional rootful Linux model, Docker provides a default bridge network. A **user-defined bridge** generally offers more convenient discovery/name resolution and operational control for container-to-container communication, but firewalls and which networks a container is attached to must still be reviewed.

A container attached to two Docker networks can become a **bridge/pivot point** if the application or processes inside have permission to forward traffic. Segmenting across multiple bridges is only meaningful when no alternative path allows bypass and runtime/host enforcement is properly configured.

### 6.2. Host Networking Breaks the "Container-Local `localhost`" Assumption

With `--network host` on platforms supporting host networking with those semantics, the container **does not have an independent netns in the same way bridge mode does**. It sees the host network stack; ports bound by its processes can collide with applications on the host.

~~~text
Bridge mode:
  Container A localhost:8080 != Host localhost:8080

Host networking mode:
  Container process and host process share the network namespace
  Port binding shares the same socket space and network policy
~~~

This choice significantly affects security posture. Do not use host networking merely to "fix a DNS/port forwarding issue" without identifying the root cause.

### 6.3. Is `--network none` a Complete Sandbox?

No. `none` removes standard driver-configured network connectivity, but if a process has elevated kernel privileges, sensitive filesystem mounts, the host Unix socket, the host PID namespace, or other privileged capabilities, it can still pose risks. A job without networking still requires **user namespaces, minimal capabilities, filesystem permissions, seccomp, LSMs, secrets protection**, and resource limits.

### 6.4. Rootless Differs from Rootful

In a **rootless Docker/container runtime**, processes do not run with host root privileges like a traditional rootful Docker daemon. Some environments use **slirp4netns, pasta, or other backends** for networking, so you should not expect `docker0`, iptables rules, and packet paths to match rootful Docker identically.

When troubleshooting rootless environments, inspect **runtime version, host OS, network backend, published port behavior, and client source-IP visibility**; do not draw conclusions solely from rootful veth/bridge diagrams.

## 7. Published Ports: Container Ports and Host Ports Are Different

An application inside a bridge Docker container may listen on TCP/80 at the container IP, yet **the Internet cannot automatically reach it just because it listens on `0.0.0.0:80` inside its netns**. When a port is published, the runtime creates a corresponding host→container connection path (via NAT/proxy or another mechanism).

Docker syntax example in a lab:

~~~bash
# Syntax illustration; run only on a lab VM with an approved image.
# Creates a container and may pull an image; not a read-only command.
docker run --rm --name web-lab \
  --publish 127.0.0.1:18080:80 \
  nginx:alpine
~~~

In common configurations, `127.0.0.1:18080:80` requests binding the host listener to loopback, whereas `-p 18080:80` without a specified host IP may publish across host interfaces depending on defaults/runtime. **Do not rely on loopback publishing as your sole protection:** check the Docker version, host firewall, network path, and how the runtime implements port mapping; certain versions/designs have specific reachability behaviors.

### 7.1. Reading Port Mapping Notation

~~~text
HOST_BIND_ADDRESS : HOST_PORT : CONTAINER_PORT

127.0.0.1 : 18080 : 80

Client (via allowed path)   -> Host 127.0.0.1:18080
Runtime port mapping        -> Container IP:80
Application listens         -> Container port 80
~~~

Do not confuse `EXPOSE 80` in a Dockerfile with `--publish`: `EXPOSE` is typically **documentation metadata for ports** and does not automatically open host ports externally.

### 7.2. Common Misconfigurations

| Symptom | Common Cause | What to Verify |
|---|---|---|
| Host `curl localhost:18080` fails | Container not running, app not listening, wrong mapping | `docker ps`, `docker port`, app logs |
| Host can connect but external machine cannot | Bound only to `127.0.0.1`, host firewall, cloud SG, or route | Host bind address, IPv4/IPv6, ACLs |
| Host port cannot bind | Another host app/container already uses the port | `ss -lnt` on host, published mappings |
| Container listens on `127.0.0.1` and publish fails | App binds loopback **inside netns**, mapping targets another IP | Listener inside netns, container IP, runtime path |
| Adding `-p` with host network does not work as expected | Host networking does not perform bridge-style mapping | Runtime mode and port bindings |
| Reachable via unexpected public IP | `-p` omits host IP, overly permissive host firewall/SG | Actual listen/mapping, firewall, authorized exposure scan |

**Takeaway:** check **network namespace, socket bind, published mapping, and firewall** together. A single attribute is insufficient to conclude whether a port is public or not.

## 8. Linux Namespace Lifecycle: Who "Owns" the Network Stack?

### 8.1. How Does a Process Join a Netns?

The kernel associates each thread/process with specific namespaces. Syscalls such as `clone`, `unshare`, and `setns` can create or join a network namespace when permissions/capabilities allow. Container runtimes orchestrate this alongside other namespaces.

It is not the container name that keeps a namespace alive; a namespace persists as long as **an active process, reference, or open handle remains**. Names listed by `ip netns list` typically come from namespaces bound at `iproute2`'s management location, not all anonymous netns managed by container runtimes.

### 8.2. Interfaces When a Netns Is Removed

When the last reference to a network namespace is destroyed, **veth interfaces** inside it are handled according to kernel pair semantics (typically causing the peer to disappear when one veth end is destroyed). Some physical device types behave differently and may return to the initial network namespace. On container platforms, the CNI/runtime must properly clean up **addresses, routes, device references, policies, and IPAM allocations**.

If cleanup fails, stale rules, IPAM leaks, or orphaned virtual interfaces can occur. Do not manually delete interfaces on a production node just because their names "look like old veths" without checking ownership and runtime state.

### 8.3. Do Not Confuse a Network Namespace with a Kubernetes Namespace

| Term | Layer | Example |
|---|---|---|
| **Linux network namespace** | Kernel network stack | Separates interfaces, routes, sockets |
| **Kubernetes namespace** | API resource scope | `team-a`, `production`, `kube-system` |
| **Docker network** | Runtime network abstraction | `bridge`, `app-net` |
| **Pod** | Kubernetes scheduling/lifecycle unit | Group of containers sharing Pod networking |
| **Node** | Machine running workloads | Kernel, CNI agents, interfaces |
| **VPC subnet** | Cloud network address segment | Subnet CIDR containing node or Pod IPs per CNI |

A Kubernetes namespace can contain many Pods, each owning its own netns under the standard model. Conversely, multiple containers in the same Pod share a single netns, **even though they are distinct containers**.

## 9. Lab 1 — Creating Two Network Namespaces Connected by a Veth Pair

This lab directly demonstrates how netns and interfaces remain independent. **Run only on an isolated Linux lab VM with sudo privileges, never on a production/Kubernetes node, and verify no existing resources are named `lab-red-w3`, `lab-blue-w3`, `v-red-w3`, or `v-blue-w3`.** It does not modify host default routes or firewalls, but it **creates network resources in the kernel** and requires cleanup.

### 9.1. Topology and Expectations

~~~mermaid
flowchart LR
    RED["netns lab-red-w3<br/>v-red-w3 10.200.0.1/30"] <-->|"veth pair"| BLUE["netns lab-blue-w3<br/>v-blue-w3 10.200.0.2/30"]
    RED -. "No default route configured" .-> OUT["Internet"]
~~~

The `10.200.0.0/30` range is used strictly inside the lab netns. Choose a prefix that does not conflict with existing networks to avoid confusion; in this lab, the namespaces are not connected to any host bridge or uplink.

### 9.2. Create the Two Namespaces and Pair

~~~bash
# Use exclusively on an isolated lab VM; these commands MODIFY network state.
sudo ip netns add lab-red-w3
sudo ip netns add lab-blue-w3

# Create a veth pair, then move each end into a separate netns.
sudo ip link add v-red-w3 type veth peer name v-blue-w3
sudo ip link set v-red-w3 netns lab-red-w3
sudo ip link set v-blue-w3 netns lab-blue-w3

# Assign addresses to each interface inside its respective namespace.
sudo ip -n lab-red-w3 address add 10.200.0.1/30 dev v-red-w3
sudo ip -n lab-blue-w3 address add 10.200.0.2/30 dev v-blue-w3

# Bring up loopback and both veth ends.
sudo ip -n lab-red-w3 link set lo up
sudo ip -n lab-blue-w3 link set lo up
sudo ip -n lab-red-w3 link set v-red-w3 up
sudo ip -n lab-blue-w3 link set v-blue-w3 up
~~~

**Safety mechanism:** The two netns are directly connected to each other, yet **are not attached to any host uplink, have no NAT, and have no default Internet route** in the lab design. This illustrates **network reachability via interfaces/routes**, not that netns serves as a strong security sandbox when a process holds high kernel privileges.

### 9.3. Observe Both Netns

~~~bash
# The commands below only read/observe state.
sudo ip -n lab-red-w3 -br addr
sudo ip -n lab-blue-w3 -br addr
sudo ip -n lab-red-w3 route
sudo ip -n lab-blue-w3 route

# ICMP across the veth pair: sends only 2 probe packets in the lab.
sudo ip netns exec lab-red-w3 ping -c 2 -W 1 10.200.0.2

# Test independent loopback, strictly inside the lab.
sudo ip netns exec lab-red-w3 ping -c 1 -W 1 127.0.0.1
~~~

**Expected result:** RED sees `v-red-w3`, BLUE sees `v-blue-w3`, and they have connectivity within the `/30` subnet. RED does not see `v-blue-w3` as its own interface. If ping fails, inspect link states, addresses, netns, and ICMP settings of the lab kernel; do not alter host iptables before understanding the cause.

### 9.4. Clean Up the Lab Namespaces

~~~bash
# Run only on the lab VM just created after verifying no needed app processes remain.
# Never run these commands on production container namespaces.
sudo ip netns pids lab-red-w3
sudo ip netns pids lab-blue-w3

# Once no processes need to be preserved in the lab namespaces:
sudo ip netns del lab-red-w3
sudo ip netns del lab-blue-w3

# Verify lab resources have been cleaned up.
ip netns list
~~~

If a namespace still has active processes/references, handle them according to lifecycle rather than forcing deletion or killing arbitrarily. The lab veth pair typically disappears when the netns ends are cleaned up under kernel semantics; verify on the VM instead of guessing.

### 9.5. Takeaways Learners Should Record

- `lo` and `v-red-w3` belong to RED, not BLUE.
- Each netns has its own routes; only prefixes with matching routes have a path.
- `127.0.0.1` is the loopback of the **process's netns**, not shared across all containers on the host.
- A veth pair can connect two namespaces even though they remain **separate namespaces**.
- You cannot conclude from this lab that a firewall denies traffic between two namespaces; if the veth test succeeds, they **are reachable** over the created link.

## 10. Read-Only Observation on a Docker Host

### 10.1. Inspect Container Mode, IP, and Networks

~~~bash
# Run only on a Docker host you are authorized to administer.
docker ps
docker network ls
docker network inspect bridge

# Replace CONTAINER_NAME with an authorized container name.
docker inspect CONTAINER_NAME
docker port CONTAINER_NAME

# If the image includes iproute2, these commands only inspect network interfaces/routes.
docker exec CONTAINER_NAME ip -br address
docker exec CONTAINER_NAME ip route
docker exec CONTAINER_NAME ip -6 route
~~~

`docker inspect` can expose **environment variables, mount paths, network addresses, runtime configurations, and sensitive details**. When sharing reports, extract only relevant fields, redact secrets, and restrict audience access. Do not use `docker exec` to run networking-mutation commands during read-only inspection.

### 10.2. Compare Namespace Inodes via PID

~~~bash
# Read the network namespace identity of a host process.
readlink /proc/1/ns/net

# Command to retrieve PID from Docker in common rootful Docker Linux setups.
docker inspect --format '{{.State.Pid}}' CONTAINER_NAME

# With the returned PID and when authorized to inspect /proc:
readlink /proc/CONTAINER_PID/ns/net

# List namespaces visible to the host.
lsns -t net
ip netns list
~~~

In rootful Linux Docker setups, `State.Pid` is usually meaningful in the host PID namespace. With **rootless, containerd/CRI, remote Docker daemons, nested containers, or other runtimes**, mappings and `/proc` read permissions may differ. `lsns` is not complete proof when permissions are restricted, and `ip netns list` does not list every anonymous netns.

### 10.3. Inspect State Inside a Netns Without Modifying It

If you have privileges on a Linux lab VM, you can use:

~~~bash
# Read-only inspection from an identified and approved process PID.
# nsenter requires appropriate privileges; these commands only read netns state.
sudo nsenter --target CONTAINER_PID --net ip -br addr
sudo nsenter --target CONTAINER_PID --net ip route
sudo nsenter --target CONTAINER_PID --net ss -lnt
~~~

**Distinction:** `nsenter` temporarily enters the namespace for the **inspection command being run** without itself changing network configuration. However, if you replace `ip route` with a write command, it can alter the container's networking; use only the read-only commands above. Do not run `nsenter` arbitrarily on multi-tenant/production hosts.

### 10.4. Why Does a Container Lack `ip` or `ss`?

Many minimal or distroless images do not include `iproute2`, `ss`, `ping`, or a shell. This **is not a networking error**. When diagnosing issues, prefer runtime/CNI logs, API metadata, or organization-approved debugging tools; do not install packages into production containers just to view routes.

## 11. Kubernetes Pod: Multiple Containers Sharing One Network Namespace

In the standard Kubernetes Pod model, the **Pod** is the primary unit of scheduling and networking. Each Pod has a **Pod network identity** and the containers inside share a network stack; containers in the same Pod communicate via **`localhost`** when a service binds appropriately.

~~~mermaid
flowchart TB
    subgraph NODE["Kubernetes node"]
        subgraph POD1["Pod frontend: shared network namespace"]
            F["Frontend container :8080"]
            SIDE["Sidecar container :15001"]
            LOOP["lo / localhost"]
            ETH["eth0 / Pod IP 10.244.1.10"]
            F <--> LOOP
            SIDE <--> LOOP
        end
        subgraph POD2["Pod backend: another network namespace"]
            API["API container :8080"]
            E2["eth0 / Pod IP 10.244.1.20"]
        end
        DATA["Node CNI dataplane"]
        ETH --> DATA
        E2 --> DATA
    end
~~~

**The model above assumes standard Pod networking without `hostNetwork`.** A Pod may have a sidecar or multiple application containers, yet they still share the TCP/UDP port space inside the netns. Therefore, two containers in the **same Pod** both binding `0.0.0.0:8080` typically cause a port conflict, even though they have separate filesystem and process isolation.

### 11.1. Pod IP and Service IP Are Different

| Concept | Scope | Nature |
|---|---|---|
| **Pod IP** | Assigned to the Pod by CNI/IPAM under the networking model | Address tied to the Pod's networking; can change when the Pod is recreated |
| **Container port** | Port bound by an application inside the shared Pod netns | Declaring a name/port in the manifest does not create a listener |
| **Service ClusterIP** | Virtual service destination | Typically handled by the dataplane/Service proxy; not inherently a dedicated interface inside the Pod |
| **Node IP** | Address of the host/node | Used for node networking; not identical to Pod IP |
| **Ingress / Gateway** | Traffic entry point depending on implementation | Can route to Services/Pods; requires TLS/authz/filtering |
| **Kubernetes namespace** | API resource namespace | Does not automatically create a separate subnet or Linux netns |

A Kubernetes Service can provide a **stable address** for a group of backend Pods while individual Pod IPs change. How traffic is selected and forwarded depends on the implementation—potentially using iptables, IPVS, nftables, or an eBPF datapath; **you cannot assume an interface like `kube-ipvs0` or bridge `cni0` exists on every cluster**.

### 11.2. A Sidecar Using `localhost` Does Not Mean Every Request Is Safe

A service mesh sidecar can intercept inbound/outbound traffic and use `localhost` to communicate with the app in the same Pod. However:

- **App → sidecar traffic over loopback** is not necessarily TLS-protected like sidecar → sidecar traffic.
- mTLS between workloads depends on mesh policies, certificate rotation, identity, and proxy configuration.
- Another container in the same Pod **shares local ports and the network stack**, so trust among co-located Pod containers must be considered.
- A sidecar does not automatically replace API authentication, application authorization, or data policies.

**Do not treat containers in the same Pod as separate tenants for network security.** If an independent network boundary is needed, consider **separate Pods + NetworkPolicy + service identity**.

### 11.3. `hostNetwork: true` in Kubernetes

~~~yaml
# ANTI-PATTERN regarding isolation if applied without review.
apiVersion: v1
kind: Pod
metadata:
  name: example-host-network-pod
  namespace: sandbox-app
spec:
  hostNetwork: true
  containers:
    - name: service
      image: example.invalid/approved-service:1.0
~~~

When `hostNetwork: true` is set, the Pod uses the node's network namespace under the Kubernetes model; consequently, assumptions about **an isolated Pod IP/netns, port binding, and network isolation** no longer hold as for ordinary Pods. Kubernetes NetworkPolicy enforcement for host-networked Pods may **depend on the CNI implementation and should not be assumed to apply identically to normal Pods**.

The YAML is an illustrative example only; the image uses a `.invalid` domain and is not a real deployable image. Security teams should restrict/admission-control host networking as needed and review host firewalls, capabilities, routing, and node isolation.

## 12. CNI, IPAM, and the Pod-to-Pod Path

**CNI (Container Network Interface)** defines how container runtimes and cluster orchestrators integrate network plugins to configure network connectivity for a container/pod sandbox. **IPAM (IP Address Management)** manages address allocation and reclamation. Kubernetes networking relies on a suitable CNI implementation to create **interfaces, addresses, routes, policies, or dataplane hooks**.

### 12.1. CNI Does Not Mean a Single Architecture

Different CNI solutions may use:

- **Linux bridge + veth** in basic deployments.
- **Direct routing** between Pod CIDRs across nodes.
- **VXLAN/Geneve overlays** running over the node underlay network.
- **eBPF dataplanes** handling forwarding, load balancing, and policy at appropriate kernel hooks.
- **Cloud VPC-native IPs** associating Pod IPs with VPC networking based on provider capabilities.
- **SR-IOV or multiple interfaces** in specialized environments.

**The CNI spec does not mandate that every Pod have an interface named `eth0`, a `cni0` bridge, or a VXLAN tunnel.** In practice many platforms name the primary interface `eth0`, but that is a convention/implementation detail. With Multus or multi-interface plugins, a Pod can have `net1` and multiple addresses/routes.

### 12.2. Cross-Node Pod-to-Pod Model

~~~mermaid
flowchart LR
    subgraph N1["Node A"]
        P1["Pod A / 10.244.1.10"]
        C1["CNI dataplane A"]
        P1 --> C1
    end
    subgraph N2["Node B"]
        C2["CNI dataplane B"]
        P2["Pod B / 10.244.2.20"]
        C2 --> P2
    end
    C1 <-->|"Underlay routing or overlay tunnel"| C2
    POL["NetworkPolicy / network controls"] -. "Enforcement per CNI" .-> C1
    POL -. "Enforcement" .-> C2
~~~

The Kubernetes networking model generally expects Pods to communicate via Pod IPs across the cluster, though **NetworkPolicy and other controls can restrict this**. The inter-node path depends on CNI, routers, firewalls, MTU, and tunnels, and Pod IPs may not be routable outside the cluster.

### 12.3. Overlay vs Underlay: Differences When Inspecting Packets

With an overlay, a Pod-to-Pod packet may be **encapsulated inside a tunnel packet** between two nodes. The underlay host sees node source/destination IPs and the tunnel protocol; the Pod application sees the destination Pod IP. With direct routing or VPC-native models, the path differs.

**Do not assume an overlay is encrypted just because it uses a tunnel.** VXLAN/Geneve provide encapsulation, not automatic confidentiality. If encryption in transit is required, use TLS/mTLS or a properly configured encryption mechanism supported by the CNI/underlay.

### 12.4. MTU and Fragmentation

Overlays add encapsulation overhead, which can make the **effective MTU smaller** than the underlay. If MTU/PMTUD is misconfigured, small connections may work while TLS handshakes or requests with large payloads stall. When troubleshooting, examine:

- MTU inside the Pod and on the node uplink/tunnel;
- ICMP Packet Too Big/fragmentation behavior for IPv4/IPv6;
- Whether security controls drop required PMTU messages;
- Alternate inter-node paths or VPN/cloud transit links;
- CNI tunnel mode and link overhead.

Do not raise MTU or alter fragmentation settings in production without evidence and a change plan.

## 13. NetworkPolicy in Kubernetes Is Not a Network Namespace

A **Kubernetes NetworkPolicy** declares which **L3/L4 Ingress/Egress** connections are permitted for Pods selected by its selector, provided the **network plugin supports and enforces policies**. It adds workload-level network isolation; **it does not create new Linux network namespaces**.

### 13.1. No Policy Selecting a Pod Usually Means No Policy Isolation Yet

By default under the NetworkPolicy API, if no NetworkPolicy selects a Pod for a given direction, that Pod is **not isolated by NetworkPolicy in that direction**. Policies have **additive allow rules**: a flow permitted by one policy cannot be "overridden with a deny" by another standard Kubernetes NetworkPolicy.

For Pod A to connect to Pod B when both sides are isolated, both are required:

1. **Egress from A is allowed** by policies applying to A;
2. **Ingress to B is allowed** by policies applying to B.

In addition, other firewalls, cloud controls, or CNI-specific policies may still deny traffic. Kubernetes NetworkPolicy must not replace workload authentication or user RBAC.

### 13.2. Default Deny for a Kubernetes Namespace

~~~yaml
# Apply only in an approved lab cluster and sandbox-app namespace.
# This NetworkPolicy may cut off all Pod traffic if deployed to production.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress-egress
  namespace: sandbox-app
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

On a CNI that properly enforces NetworkPolicy, this policy selects **all Pods in the `sandbox-app` Kubernetes namespace** and marks them isolated in both directions with no allow rules. This can block **DNS, API calls, and dependencies**; do not apply it to production without preparing allow rules and management paths.

**Distinction:** `metadata.namespace: sandbox-app` is a **Kubernetes API scope**, not an `ip netns` named `sandbox-app`. Each normal Pod still has its own Pod network namespace.

### 13.3. Allow API Ingress from a Designated Frontend

~~~yaml
# Illustrative example; namespace/pod labels must match the lab environment.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: sandbox-app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8443
~~~

This policy permits **TCP/8443 Ingress** to `app=api` Pods from `app=frontend` Pods **within the same `sandbox-app` namespace** (because `podSelector` matches only within the policy's namespace when `namespaceSelector` is omitted). If the frontend is also egress-isolated, a separate egress allow policy is needed; an ingress policy does not grant outbound permission at the source.

### 13.4. DNS Egress Must Be Designed, Not Opened Broadly

In a cluster with default-deny egress, DNS queries can be blocked without an appropriate policy. Example:

~~~yaml
# Lab ONLY; DNS Pod labels depend on the cluster/CNI distribution.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-to-cluster-dns
  namespace: sandbox-app
spec:
  podSelector:
    matchLabels:
      needs-dns: "true"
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
~~~

The policy selects only Pods with `needs-dns: "true"` and relies on **assumed labels** for cluster DNS. Clusters using CoreDNS/NodeLocal DNSCache or different network dataplanes have different DNS addresses and labels; DNAT when accessing a Service IP can also affect how network policies are enforced depending on the CNI. **Do not copy this policy into production without verifying DNS topology and plugin behavior**.

### 13.5. Limitations of NetworkPolicy

Standard NetworkPolicy focuses on **L3/L4 Pod traffic**; it does not fully cover:

- HTTP methods/paths, JWT subjects, SQL roles, or API authorization;
- Host firewalls for all node processes and `hostNetwork` across every CNI;
- Portable standard-policy DNS/FQDN allowlists;
- Enforcing all external cluster egress at cloud gateways;
- Packet encryption (TLS/mTLS) and certificate trust.

Some CNIs add **extended policies** such as FQDN, L7, global policies, host endpoints, or encryption, but those are **product-specific features**, not part of the standard NetworkPolicy API by default.

## 14. Why Must Pod Network Security Also Examine Services and Ingress?

A private Pod with only an internal Pod IP can still be reached by Internet users through an **Ingress Controller, Gateway API, or external LoadBalancer Service** if those components are configured to publish the application. This follows the same principle as **a private workload still having a public application entry point** in cloud networking.

### 14.1. Typical Request Chain

~~~mermaid
flowchart LR
    U["Internet client"] --> W["Cloud LB / WAF"]
    W --> IG["Kubernetes Ingress / Gateway"]
    IG --> SVC["Service virtual IP / routing"]
    SVC --> POD["Private Pod IP / app listener"]
    NP["NetworkPolicy / CNI enforcement"] -. "Allow/deny by Pod and direction" .-> POD
    TLS["TLS / service identity"] -. "Protect each TLS hop" .-> IG
~~~

TLS can terminate at multiple points: cloud LB, ingress controller, service mesh sidecar, or the application. Simply having `https://` at the edge **does not mean** the hop to the Pod is TLS-protected. You must identify where plaintext is permitted, where mTLS applies, and the policies for client/server identity.

### 14.2. ClusterIP Is Not a Security Boundary

`ClusterIP` describes a Service virtual address type routed within the cluster under normal configuration—**not a firewall rule**. Other Pods in the cluster can call the Service if network policies and routing allow it, even when the Service has no external IP.

A Pod not selected by a NetworkPolicy (or in a cluster whose CNI does not enforce policies) can **receive connections from more Pods than intended**, even though Services/Pods use private addresses. Negative tests such as **Pod in another namespace → API/DATA** are needed, not just Internet→Pod tests.

### 14.3. `hostPort`, `NodePort`, and `LoadBalancer` Are Not Equivalent

| Mechanism | Concept | Risks to Review |
|---|---|---|
| **Pod containerPort** | Metadata describing a container port | Does not automatically publish to the node or Internet |
| **hostPort** | Exposes a port on the host network per CNI/kubelet implementation | Can create node-level exposure and port conflicts |
| **NodePort Service** | Makes a Service reachable on a node port under configuration conditions | Node firewall and external routing/allowed IP ranges |
| **LoadBalancer Service** | Integrates external/internal LB per cloud/controller configuration | Must verify public vs private LB and inbound policies |
| **Ingress / Gateway** | HTTP/HTTPS or supported-protocol routing per controller | TLS termination, host/path routing, WAF, authentication |

**Do not conclude a service is safe simply because its Pod IP is in RFC 1918 space.** Evaluate the entire ingress path, source allowlists, network policies, listeners, DNS, and TLS/authz.

## 15. Threat Modeling: What Does Netns Isolate and What Does It Not?

### 15.1. Assets and Trust Boundaries

In a cluster with frontend, API, database, and node agents, assets requiring protection include:

- **Application content and sensitive data** flowing between Pods/Services or out to the Internet.
- **Workload identities, service account tokens, TLS keys, and secrets**.
- **Kernel/node network stack**, CNI dataplane, IPAM, policy engine, and network control plane.
- **Cloud metadata endpoints**, DNS resolvers, kube-apiserver, and control-plane services.
- **Logs/flow telemetry** containing IPs, Pod names, DNS queries, or user activity.

Trust boundaries to mark:

1. From the Internet to the **public load balancer / ingress**.
2. From ingress to **frontend/API Pods**.
3. From frontend to **API** and **DATA** across Pod namespaces.
4. From Pods to the **node/host network** and cluster-level services.
5. From Pods to the **Internet and cloud APIs**.
6. Between workloads across **different nodes, clusters, or tenants**.

### 15.2. Threat Matrix

| Risk | Mechanism | Mitigations | Limitations |
|---|---|---|---|
| Container thought isolated but uses host netns | `--network host`, `hostNetwork: true` | Admission/runtime policies, host firewall, privilege review | Depends on runtime/CNI |
| Lateral access between Pods | Pod IPs reachable and no NetworkPolicy | Default deny + label/namespace allowlists, app authorization | CNI must enforce policies |
| Co-located Pod containers access each other's local ports | Shared Pod netns and loopback | Place only same-trust-boundary containers in the same Pod; app auth | NetworkPolicy does not separate localhost within a Pod |
| Unintended public port | Docker publish, NodePort/LB, hostPort | Inventory, host firewall, cloud SG, admission | Service must still be hardened and authenticated |
| Data egress externally | Overly broad Pod NAT/routing to Internet | Egress policy/gateway, DNS controls, workload identity | NAT is not DLP |
| Access to node/cloud metadata | Network path to metadata endpoint + workload permissions | Metadata protections, workload identity, SSRF defense, egress deny | Enforcement varies by CNI/cloud |
| ARP/ND manipulation on shared L2 segment | Shared network segment without peer restrictions | L2 isolation where needed, proper network driver, drop `NET_RAW` as assessed | Not every dataplane shares the same broadcast domain |
| Altering interfaces/routes inside container | Unnecessary `CAP_NET_ADMIN`/privileged granted | Drop capabilities, admission, userns/LSM | Netns does not protect against host compromise |
| Host compromise | Kernel exploit or runtime privileges | Patch kernel/runtime, seccomp, LSM, rootless/userns, isolate nodes | Shared kernel does not equal VM isolation |
| Pod identity/IP spoofing | Misconfigured enforcement, IPAM/route config, or high privileges | CNI policy, anti-spoofing controls, service identity/mTLS | IP alone is insufficient as user identity |
| DNS spoofing/route bypass | Misconfigured resolver, CNI routing, or proxy | DNS policy, TLS identity validation, route audit | Valid DNS does not authenticate an application |
| Overlay eavesdropping on underlay | Encapsulation without encryption | TLS/mTLS, CNI/underlay encryption where needed | Overlay alone does not prove confidentiality |
| Missing log trail | Traffic bypasses enforcement point or CNI logging disabled | Source flow logs, workload traces, audit | A single vantage point cannot observe all traffic |
| IPv6 bypass | Dual-stack enabled while policy covers only IPv4 | IPv4/IPv6 route/policy parity and tests | Plugin support must be verified |

**Security conclusion:** Namespace boundaries separate **network state**, but service authorization and confidentiality still require **identity, TLS, segmentation, secrets management, and host security**.

## 16. Capabilities, Privileged Mode, and Kernel Protection Boundaries

### 16.1. What Does `CAP_NET_ADMIN` Allow?

In Linux, the **`CAP_NET_ADMIN`** capability permits various network administration operations within the scope of the process's privileges, such as modifying addresses, interface states, routes, or certain firewall settings. If granted unnecessarily to a container, a compromised application can **alter the internal network topology of its netns** and exploit other permissions if the environment is misconfigured.

`CAP_NET_RAW` is commonly associated with raw/packet socket operations; an ordinary HTTP application rarely needs it. Do not assume dropping one capability blocks every attack technique, but the **principle of least privilege** reduces the surface for abuse.

### 16.2. `--privileged` Is Not a Network Fix

A container running in **privileged mode** may receive far broader kernel/device access than an ordinary container, depending on the runtime. If combined with host namespaces or mounted container management sockets, its impact can **extend beyond the default netns**.

Actions to avoid during production troubleshooting:

- Enabling `--privileged` to run `ping`, `ip`, or an agent that only needs to read logs.
- Enabling `hostNetwork` to cure a DNS error without inspecting CNI/DNS.
- Mounting the host container runtime socket into an untrusted workload.
- Granting `CAP_NET_ADMIN` so an app can add routes/NAT itself without design review.
- Disabling all NetworkPolicies and treating restored connectivity as "fixed."

Use **controlled debugging, platform tools, and logs** to identify the root cause, then apply the minimal change.

### 16.3. Network Namespaces Do Not Separate Kernel Vulnerability Domains

Containers differ from VMs because they typically **share a single kernel** with the host. If the kernel or networking subsystems contain a vulnerability, netns does not guarantee protection against every attack between workload and host. For untrusted workloads or independent tenants, consider **node isolation, additional virtualization/sandboxing, and syscall/capability restrictions** per your threat model.

### 16.4. Sysctls Must Be Classified by Scope

Some network sysctls can be configured per netns, while other parameters or operations affect the entire host. Kubernetes classifies sysctls as safe or unsafe depending on runtime capabilities and pod policies. **Do not modify `/proc/sys` or enable IP forwarding on production nodes** merely to test container routing.

Sysctl and routing changes should be managed by node/CNI administration with review, not decided arbitrarily by application Pods.

## 17. Defense in Depth for Container Networking

### 17.1. Separating Ingress, Application, Data, and Management

~~~mermaid
flowchart TD
    U["Internet / Users"] --> W["Public WAF / Ingress"]
    subgraph CL["Kubernetes cluster"]
        W --> FE["Frontend Pod / namespace web"]
        FE --> API["API Pod / namespace app"]
        API --> DB["Database Pod or managed DB"]
        AG["Node agents / control plane"] -. "Controlled management access" .-> API
        CNI["CNI NetworkPolicy dataplane"] -. "Allow/deny between Pods" .-> FE
        CNI -. "Allow/deny" .-> API
        CNI -. "Allow/deny" .-> DB
    end
    API -. "Allowlisted egress" .-> E["Egress gateway / firewall"]
    E --> EXT["Approved external services"]
~~~

Security intent:

- **Ingress:** publish only Services/gateways that truly require Internet exposure, using TLS, WAF, rate limiting, and identity.
- **Application:** accept traffic only from authorized Pods/source identities; enforce ingress and egress NetworkPolicies.
- **Data:** accept connections only from API on the designated port, with database credentials/authorization, TLS, and backup policies.
- **Node/management:** restrict access to node administrators, kubelet/kube-apiserver APIs, container runtime sockets, and control-plane routes.
- **Egress:** services needing Internet access do so via designated gateways/destinations; do not open all namespaces.

### 17.2. NetworkPolicy Is One Layer; mTLS Is Another

| Protection | Question Addressed |
|---|---|
| Network namespace | Which network interfaces, routes, and socket state does a process see? |
| Kubernetes NetworkPolicy / CNI policy | Which IPs/Pods may connect at L3/L4? |
| Cloud SG/NSG/firewall | Which nodes/LBs/subnets/zones may communicate with other networks? |
| TLS/mTLS | Is data encrypted and which peer identity is authenticated? |
| Application authn/authz | Which actions may a user/service perform? |
| DNS security | Where do service names resolve and how trustworthy is resolution? |
| WAF/IDS/IPS/observability | Are anomalous behaviors detected/blocked at points of visibility? |

**A Pod with a private IP, in its own Kubernetes namespace, and covered by a CNI can still process a valid malicious request arriving through public ingress.** Protecting data requires multiple layers rather than relying solely on a network label.

### 17.3. Service Mesh and Workload Identity

A service mesh can provide **workload-to-workload mTLS**, certificate rotation, and identity-based authorization policies. However, you must determine:

- Which sidecar or ambient dataplane acts as the TLS endpoint?
- Are requests from the node/host network or a bypassed sidecar controlled?
- Do mesh policies govern egress to external services?
- Is identity mapped to a namespace/service account/Pod or another principal?
- Do logs and flow telemetry capture both CNI denials and mesh denials?

Do not call a setup "zero trust" merely because a mesh enables mTLS: **identity, segmentation, continuous policy verification, and least privilege** must work in concert.

## 18. Observing Kubernetes Networking with Read-Only Commands

The following commands are intended only for clusters you are authorized to access. API calls such as `get` and `describe` generally **do not alter state**, though output may reveal internal addresses, images, environment references, service accounts, host networking, and sensitive topology.

### 18.1. Pod Identity and Network Mode

~~~bash
# List Pod IPs, nodes, and status in the lab namespace.
kubectl get pods -n sandbox-app -o wide

# Inspect Pod metadata/spec/events; check hostNetwork, containers, DNS policy.
kubectl describe pod POD_NAME -n sandbox-app

# Specific fields to inspect; output depends on live resources.
kubectl get pod POD_NAME -n sandbox-app \
  -o jsonpath='{.spec.hostNetwork}{"\n"}{.status.podIP}{"\n"}{.spec.nodeName}{"\n"}'
~~~

Do not assume a Pod has an isolated netns simply because it appears in `kubectl get pods`: check `hostNetwork`, CNI sandbox state, and runtime configuration when authorized. Do not assume a Pod always has **a single IP** because dual-stack or multi-network implementations can assign additional addresses.

### 18.2. Inspecting Interfaces/Routes Inside a Pod When Tools Exist

~~~bash
# Only read state from an authorized application container.
kubectl exec -n sandbox-app POD_NAME -c CONTAINER_NAME -- ip -br address
kubectl exec -n sandbox-app POD_NAME -c CONTAINER_NAME -- ip route
kubectl exec -n sandbox-app POD_NAME -c CONTAINER_NAME -- ip -6 route
kubectl exec -n sandbox-app POD_NAME -c CONTAINER_NAME -- ss -lnt
~~~

If an image lacks `ip` or `ss`, **do not treat that as a network failure**. Use CNI/cluster telemetry, node runtime inspection within authorized bounds, or a dedicated debugging workflow. Do not arbitrarily spawn ephemeral debug containers in production just to "get tools."

### 18.3. Checking Services, Endpoints, and NetworkPolicies

~~~bash
# View service endpoints a Pod may need to call.
kubectl get services -n sandbox-app -o wide
kubectl get endpointslices -n sandbox-app

# List NetworkPolicies.
kubectl get networkpolicies -A

# View the policy applying to the API Pod in the lab namespace.
kubectl describe networkpolicy allow-frontend-to-api -n sandbox-app

# Inspect Pod/namespace labels to verify selectors.
kubectl get pods -n sandbox-app --show-labels
kubectl get namespaces --show-labels
~~~

**Important:** `kubectl get networkpolicies -A` proves only that the objects exist; **it does not prove the CNI is enforcing them** or that traffic cannot bypass them via node/`hostNetwork` paths. Verify CNI compatibility, flow logs, and connectivity tests from the actual source/destination Pods.

### 18.4. Read-Only Node Inspection When Authorized

~~~bash
# On a Linux lab node; read-only commands that may require sudo.
ip -br link
ip -br address
ip route
ip -6 route
lsns -t net
ss -lntup

# View rules in the node network stack; output may be sensitive.
sudo nft list ruleset
~~~

Reading `nft list ruleset` alone may not suffice: the dataplane may use an **iptables backend, IPVS, eBPF, or cloud network enforcement**, and a host firewall does not show how the application authenticates connections. Do not modify rules during read-only diagnostics.

### 18.5. How to Tell If Two Containers Share a Netns

If you have access to a lab node and can identify the host PIDs corresponding to each container, compare `/proc/<pid>/ns/net` identities. Two containers in the same standard Pod typically have **matching netns inodes**, while possibly having distinct PID/mount namespaces. When the runtime uses a sandbox/pause container, that process may hold the Pod's network namespace for the Pod's lifecycle.

Do not use a namespace inode as a long-term business identity: Pod restarts or recreations can produce a new netns, new Pod IP, and new process IDs. Auditing requires **Pod UID, node, timestamp, workload identity, and CNI mapping** to correlate events.

## 19. Verification Matrix for Netns, Interfaces, and Network Isolation

To confirm a container/Pod is properly isolated, looking only at `ip addr` or a NetworkPolicy YAML is insufficient. A test suite must distinguish **network context, actual reachability, L3/L4 policy, and application outcome**.

| Test ID | Question to Verify | How to Test in an Authorized Lab | Expected Result |
|---|---|---|---|
| **NS-01** | Do two separate bridge containers have distinct netns? | Compare `/proc/<pid>/ns/net` and interfaces per runtime | Distinct netns if runtime isolates them |
| **NS-02** | Do containers in the same Pod share a netns? | Compare Pod IP/netns identity of containers in a standard Pod | Same network namespace and port space |
| **NS-03** | Does a `hostNetwork` Pod use host networking? | Inspect Pod spec and netns on lab node | Identify exception; do not claim false isolation |
| **LO-01** | Is loopback isolated between two netns? | Test service binds `127.0.0.1`, attempt scoped connection | No `localhost` confusion across namespaces |
| **LO-02** | Can co-located Pod containers use `localhost`? | Test app in Pod uses loopback on designated port | Connects if service listens and app policy permits |
| **IF-01** | Is the lab veth pair connected properly? | `ip -n ... addr`, `ip link`, limited ping | Both netns communicate over the created veth pair |
| **ROUTE-01** | Does the container have the right default route? | `ip route` and network metadata | Next hop matches CNI/runtime design |
| **ROUTE-02** | Is cross-node Pod-to-Pod path valid? | Controlled connectivity + CNI route/overlay telemetry | Connects per design without bypassing security policy |
| **MTU-01** | Does overlay cause an MTU blackhole? | Authorized payload-size app test | No stalls from misconfigured PMTUD/MTU |
| **PUB-01** | Does Docker published port match host bind? | `docker port`, host `ss`, host firewall | Only approved host interfaces accept traffic |
| **PUB-02** | Are unpublished ports non-public? | Mapping/route review + controlled reachability | No unintended public ingress outside design |
| **HOST-01** | Is host networking restricted? | Inventory Pod specs/Docker modes and admission | No non-allowlisted workload uses host networking |
| **CAP-01** | Do containers lack unnecessary `NET_ADMIN`? | Review Pod security context/runtime config | No excessive network/admin capabilities granted |
| **NP-01** | Is default-deny ingress effective? | Controlled Pod A→Pod B after policy + positive control | Unauthorized ingress is denied |
| **NP-02** | Is default-deny egress effective? | Controlled Pod→external lab destination | Unauthorized egress is denied |
| **NP-03** | Is Frontend→API TCP/8443 still allowed? | Properly labeled frontend source Pod→API | Allowed when both ingress+egress rules match |
| **NP-04** | Is an unrelated Pod→API denied? | Unprivileged Pod from another namespace→API | Connection blocked by enforcement policy |
| **DNS-01** | Does the Pod have proper DNS egress? | Resolver query from policy-governed Pod | Only approved DNS destination/port permitted |
| **DNS-02** | Does NetworkPolicy avoid breaking app DNS? | Compare DNS logs and app resolution | App dependency works while policy still restricts |
| **SERVICE-01** | Does ClusterIP avoid public exposure? | Review Service/ingress/LB associations | No public path outside designated entry points |
| **SERVICE-02** | Are NodePort/LoadBalancer controlled? | Inventory Service types, node/LB firewalls | Only approved public listeners active |
| **IPV6-01** | Does dual-stack avoid creating bypass paths? | Compare IPv4/IPv6 routes, Pod IPs, controlled tests | Equivalent allow/deny intent across both stacks |
| **EGRESS-01** | Can Pods not reach unintended metadata/APIs? | Policy review + controlled mock-endpoint test | No overly broad unauthorized path |
| **OBS-01** | Do logs accurately reflect Pod/network identity? | Correlate CNI flows, Pod UID, node, IPAM, app logs | Not reliant on stale Pod IP after restart |
| **REG-01** | Do policies survive restarts/migrations? | Repeat tests after Pod restart/node move in lab | Policies and network paths remain intact |

### 19.1. PASS, FAIL, and INCONCLUSIVE

- **PASS:** supported by evidence from **namespace/interface state, runtime/CNI configuration, and actual tests** from the proper source/destination. For example, two Pods have distinct netns, frontend→API test succeeds, and an unauthorized Pod→API test is rejected by CNI policy.
- **FAIL:** policy-violating traffic succeeds, a published port opens unexpectedly, a Pod uses `hostNetwork`/`NET_ADMIN` outside the allowlist, or a policy exists in API state without CNI enforcement.
- **INCONCLUSIVE:** a test fails because the target Pod is not Ready, DNS is misconfigured, routing is broken, `ip` is absent from the image, the test ran in the wrong namespace/Pod, or telemetry is missing to confirm why denial occurred.

**Negative tests require a positive control.** If Pod B is not listening on TCP/8443, every request may time out or be refused even if NetworkPolicy is not blocking anything. Prove the target service works from an authorized source first, then conclude that traffic from the unauthorized source was properly blocked.

### 19.2. Sample Evidence Record for a Test

~~~yaml
test_id: NP-API-DENY-LAB-01
environment: authorized-isolated-cluster
time_utc: pending
source:
  namespace: sandbox-other
  pod: unapproved-client
destination:
  namespace: sandbox-app
  service: api
  protocol: TCP
  port: 8443
expected: deny
positive_control:
  source_namespace: sandbox-app
  source_pod_label: app=frontend
  expected: allow
evidence:
  - pod-uid-and-node
  - pod-network-namespace-or-runtime-identity
  - service-and-endpoints
  - networkpolicy-and-pod-labels
  - cni-policy-enforcement-logs
  - positive-and-negative-connectivity-results
result: pending-validation
~~~

This example **has not been executed**; never record user data, service tokens, or private keys in evidence files. In some CNIs, flow logs are not enabled by default; without logs, alternative verification methods are required.

## 20. Case Study: Separating Kubernetes Namespaces Without Preventing Lateral Movement

### 20.1. Hypothetical Scenario

A team runs an application with three workload groups:

~~~text
Kubernetes namespace web:
  frontend Pod, HTTP ingress

Kubernetes namespace app:
  api Pod, TCP/8443

Kubernetes namespace data:
  internal datastore, TCP/5432
~~~

The deployment team assumes the three Kubernetes namespaces **automatically form three isolated network segments**, so they create no NetworkPolicies. The cluster CNI supports NetworkPolicy, but **no policy selects the Pods**, and Pod-to-Pod routing is enabled across the cluster model.

During an authorized exercise, a test Pod in `web` opens a TCP connection to the datastore in namespace `data` via its Pod IP or Service. This is a **segmentation gap**, even though the datastore has no public IP or public LoadBalancer.

### 20.2. Actual Path vs Assumed Boundary

~~~mermaid
flowchart TD
    PUB["Internet ingress"] --> FE["Frontend Pod / namespace web"]
    FE --> API["API Pod / namespace app"]
    API --> DATA["Datastore / namespace data"]
    FE -. "Unapproved path, reachable when policy is missing" .-> DATA
    NET["CNI pod routing"] -. "Connects Pod netns" .-> FE
    NET -. "Connects" .-> API
    NET -. "Connects" .-> DATA
~~~

**Conceptual error:** Linux netns isolates each Pod's network stack; Kubernetes namespaces merely **group API resources**. Pods in two different Kubernetes namespaces **are not automatically blocked** from communicating when the CNI routes between them and no network controls forbid it.

### 20.3. Layer-by-Layer Analysis

| Layer | False Assumption | What Is Actually Needed |
|---|---|---|
| Kubernetes namespace | `web` and `data` are automatic firewall zones | NetworkPolicy/CNI enforcement and cloud/network controls |
| Linux network namespace | Separate netns means no routing between them | CNI can connect them via veth, routing, or overlay |
| Service | Datastore ClusterIP blocks Pods outside its namespace | ClusterIP is not an authorization mechanism |
| Firewall | Private Pod IP is secure enough | Ingress/egress rules by source identities |
| Application | Not public, so no DB auth needed | DB still needs credentials, roles, TLS, and audit |
| Observability | No Internet requests to DB means it is safe | Inspect east–west traffic and negative tests |

### 20.4. Remediation Plan

1. **Scope impact:** inventory Pod labels, Services/Endpoints, routing paths, CNI capabilities, and existing policies.
2. **Define trust boundaries:** `web → app TCP/8443`, `app → data TCP/5432`, plus DNS/identity/monitoring dependencies.
3. **Add default-deny per namespace/Pod group** in a controlled rollout; avoid breaking DNS and health probes due to missing allow rules.
4. **Add exact allowlists:** frontend allowed to API; API allowed to datastore; frontend denied direct access to datastore.
5. **Protect the data plane:** TLS/mTLS where needed, DB authentication/authorization, and workload identities, avoiding reliance on IP/namespace as sole identity.
6. **Restrict public ingress:** expose only approved frontend/API gateways; audit NodePort, LoadBalancer, `hostPort`, `hostNetwork`, and cloud LBs.
7. **Run positive/negative tests:** test from exact source labels/namespaces and ports, covering both service DNS and direct Pod IP where permitted.
8. **Post-deployment monitoring:** watch CNI flow logs, app errors, DNS resolution, Pod readiness, policy changes, and rollout rollback triggers.

### 20.5. Desired Before/After State

~~~text
BEFORE (lab scenario):
  web/frontend -> app/api TCP/8443: ALLOW
  app/api -> data/db TCP/5432: ALLOW
  web/frontend -> data/db TCP/5432: ALLOW (violates goal)

AFTER (design requiring verification):
  web/frontend -> app/api TCP/8443: ALLOW
  app/api -> data/db TCP/5432: ALLOW
  web/frontend -> data/db TCP/5432: DENY
  unrelated namespace -> app/api: DENY
  approved DNS/identity dependencies: ALLOW
  unauthorized Internet egress: DENY where policy requires

Status: PROPOSED, not executed
~~~

**Lesson:** Creating a Kubernetes namespace or Linux netns builds only an **organizational scope or separate network stack**; preventing lateral movement requires **designing and verifying allowed/denied paths** at the proper CNI/network enforcement points.

## 21. Troubleshooting Container Networking by Layer

| Symptom | Plausible Hypothesis | Evidence to Inspect |
|---|---|---|
| Container has no `eth0` | `none` network mode, different interface name, CNI failure, or multi-network | Container mode, `ip -br link`, runtime state |
| `localhost` from container A cannot reach B | Two containers in separate netns; A calls A's own loopback | Netns identity, listener bind, Pod membership |
| Sidecar cannot connect to app over `localhost` | App not listening on expected port/IPv4-IPv6 or readiness issue | `ss -lnt`, app logs, shared Pod networking |
| Two containers in the same Pod hit port conflict | Shared network namespace and socket bind space | Pod containers, listener ports |
| Docker host cannot reach container | Missing/wrong published port, app bound to container loopback | `docker port`, `docker inspect`, app listener |
| Container has IP but cannot reach Internet | Missing default route, NAT/forwarding/firewall/DNS failure | Routes, host rules, DNS vs IP connectivity |
| Container reaches IP but DNS fails | `/etc/resolv.conf`, upstream DNS, NetworkPolicy egress | DNS configuration, resolver logs, DNS tests |
| Same-node Pod A reaches Pod B, cross-node fails | CNI routing/overlay/underlay firewall, MTU | Pod/node IPs, CNI logs, tunnels/routes |
| Small HTTP works, large requests stall | MTU/PMTUD/fragmentation or proxy limits | Interface MTU, packet-too-big handling, app logs |
| NetworkPolicy exists but does not deny | CNI lacks support/enforcement, policy selects wrong Pods, wrong direction | CNI docs, labels, `policyTypes`, flow evidence |
| Ingress allowed but API receives nothing from frontend | Source egress policy denies or app/Service unhealthy | Both-side policies, endpoints, health |
| Pod fails only after enabling default-deny | Missing DNS, API dependency, health probe, or egress rule | DNS/service flows, allowed destination inventory |
| Pod IP changes after restart | IPAM reallocates when sandbox/Pod is recreated | Pod UID, EndpointSlices, DNS/caches |
| NodePort exposed unexpectedly | Service type, node firewall/LB path | Service spec, node exposure, security groups |
| `hostNetwork` Pod has port conflict | Uses host netns and host socket port space | Pod spec, host listeners, scheduling |
| Rootless Docker differs from rootful logs | Userspace networking backend and port forwarding differ | Docker info, runtime version, rootless backend |
| Host sees veth but container does not | Veth peer on host; container sees other end/different name | Netns mapping, peer ifindex/link data |
| Egress policy bypassed via IPv6 | Dual-stack routing/policy mismatch | IPv6 Pod addresses, CNI capabilities, logs |
| NetworkPolicy blocks app when using Service IP | DNAT/service IP handling or wrong policy selector | Service routing, CNI policy semantics, source/dest |
| TLS fails despite network allow | Certificate/hostname mismatch or wrong protocol/port | Handshake logs, SNI, endpoint identity |
| Flow logs do not match app logs | NAT, overlay, proxy/sidecar, or missing telemetry | Socket peer, Pod UID, time, CNI path |

### 21.1. Recommended Diagnostic Sequence

1. **Identify source and destination:** Pod UID/container, network namespace, node, IP, port, protocol, timestamp.
2. **Check listener:** is the service running, and is it bound to `127.0.0.1`, `0.0.0.0`, Pod IP, or IPv6?
3. **Inspect interfaces/addresses/routes** in the right netns: `lo`, veth, default gateway, secondary interfaces.
4. **Inspect Service/Endpoints** in Kubernetes: Ready backend addresses, ClusterIP, NodePort, or LB mappings.
5. **Check DNS** from the exact source workload, including NodeLocal DNSCache/cluster resolver.
6. **Check CNI/bridge/overlay/NAT** and node-to-node paths; do not assume `docker0` always exists.
7. **Check NetworkPolicy on both ends** and other network/firewall policies; verify selectors/labels.
8. **Separate TLS/app errors** from routing/firewall errors using a positive control.
9. **Collect evidence/metrics:** CNI flow logs, app traces, host listeners, config diffs; redact sensitive data.
10. **Remediate with rollback:** never enable `privileged`/`hostNetwork` or open all ingress simply because a test times out.

### 21.2. Distinguishing REFUSED, TIMEOUT, and DNS Failure

- **Connection refused** can happen because no service listens on that address/port, or a network/proxy actively rejects it; do not assume it is a policy deny.
- **Timeout** can result from a firewall drop, missing route, network blackhole, unhealthy endpoint, or PMTU issue.
- **DNS failure** typically happens before opening a connection to the target IP and may stem from egress NetworkPolicy or the resolver.
- **HTTP 401/403/5xx** proves an application layer responded, but does not confirm Pod networking is secure or the app is properly authorized.

Do not treat a single error code as final proof of security enforcement. You need **exact source/destination, timestamp, and reason from policy/route/application logs**.

## 22. Runbook for Deploying Secure Container Networking

### Step 1 — Identify Trust Boundaries and Business Flows

List **services, Pods/containers, users, node agents, cloud dependencies, and API endpoints**. For each flow, record source, destination, port/protocol, purpose, and owner. Distinguish **same-Pod container→container**, **Pod→Pod**, **node→Pod**, **Internet→ingress**, and **Pod→Internet** connections.

### Step 2 — Inventory Network Modes and Privileges

Inspect Docker/Kubernetes/CRI runtimes, CNI, IPAM, network attachments, namespace identities, `hostNetwork`/`hostPort`, Docker published ports, bridge/overlay/IPv6. Filter out workloads with **privileged mode, `CAP_NET_ADMIN`, `CAP_NET_RAW`, host sockets, or access to the node network stack** lacking business justification.

Do not change everything at once without assessing impact: some network appliances, monitoring agents, or plugins require special capabilities; verify **exact required privileges** by design rather than enabling them across all workloads.

### Step 3 — Choose the Connectivity Model

Decide:

- Which containers need only loopback/same-Pod communication?
- Which services need dedicated Pod IPs, Service VIPs, or Ingress/Gateway?
- Which CNI handles cross-node Pod-to-Pod traffic via overlay, direct routing, or VPC-native networking?
- Are **secondary interfaces/SR-IOV** or host networking truly needed?
- Does the Pod IP range overlap with VPC/VNet/VPN/on-premises ranges?
- Does access to cloud APIs go through egress NAT, private endpoints, or proxies?

With overlay networks, check MTU, underlay reachability, tunnel filtering, and appropriate traffic protection. Do not substitute a "veth + docker0" diagram for the actual mechanics of a cloud CNI.

### Step 4 — Design Deny/Allow Policies

For Kubernetes with a CNI supporting NetworkPolicy:

1. Identify Pod groups/namespaces requiring **default-deny ingress or egress**.
2. Create allow rules for **exact business flows**, avoiding letting an entire namespace reach DATA unnecessarily.
3. Ensure the source application has egress allow and the destination has ingress allow when both are isolated.
4. Add required policies for **DNS, identity services, monitoring, health probes, and service discovery**.
5. Review NodePort/LoadBalancer/`hostNetwork` traffic and network controls outside NetworkPolicy.
6. For cloud/VPC environments, maintain corresponding node/subnet firewalls and egress controls.

**Note:** Standard Kubernetes NetworkPolicy uses **additive allowlists** and depends on the plugin. You cannot create a "deny overriding allow" rule in the style of traditional ACLs by stacking standard NetworkPolicies.

### Step 5 — Protect Identity and the Data Plane

Even when Pod A can reach Pod B under network policy, connections must still be **authenticated and authorized** per operation. Use TLS/mTLS with proper certificates/identities, securely managed tokens, API RBAC, and database privileges. A network namespace does not authenticate users or services, and Pod IPs can change when Pods are recreated.

### Step 6 — Controlled Pilot

Select a representative lab namespace or Pod group, enable minimal policies, and gather:

- Network namespace/interface/route and listener state;
- Pod/Service/EndpointSlice/NetworkPolicy labels;
- Positive flows: frontend→API, API→DATA on designated ports, DNS;
- Negative flows: unrelated Pod→API, frontend→DATA, unauthorized egress;
- CNI flow logs, app latency/errors, DNS, and readiness;
- IPv6/cross-node behavior if supported by the cluster.

If failures occur, pinpoint **source egress, destination ingress, routing, Service NAT, and listener state**. Do not disable all policies before collecting evidence.

### Step 7 — Rollout, Post-Verification, and Rollback

~~~mermaid
flowchart TD
    D["Inventory runtime/CNI/netns and flows"] --> P["Design policy + baseline"]
    P --> L["Lab: positive and negative tests"]
    L --> G{"Correct policy, app SLO, DNS?"}
    G -- "No" --> F["Fix selectors/routing/allowlist"]
    F --> L
    G -- "Yes" --> C["Canary rollout"]
    C --> O["Observe CNI logs, app/errors, DNS"]
    O --> H{"Regression or bypass path?"}
    H -- "Yes" --> R["Controlled rollback"]
    R --> F
    H -- "No" --> A["Expand rollout + audit"]
~~~

A change plan should include **owner, version control, test environment, affected workloads, test evidence, rollback point, and post-check window**. In particular, changing CNI plugins or networking modes can affect the entire node/cluster, so evaluate per node/zone and verify application resilience.

### Step 8 — Ongoing Monitoring

An audit baseline should track:

- Share of workloads using **`hostNetwork`/privileged/network capabilities** outside the allowlist.
- New Services with **external LoadBalancer/NodePort/`hostPort`**.
- Pod networks lacking effective NetworkPolicy enforcement for their environment.
- Denied/allowed flows by namespace/workload identity and port.
- Anomalous DNS/egress, unintended metadata or internal admin endpoints.
- CNI failures, IPAM exhaustion, MTU blackholes, Pod-to-Pod latency.
- Namespace/Pod label edits that unexpectedly widen or narrow policy selectors.
- Subnet/firewall/cloud NAT changes affecting container connectivity.

IPs and Pod identities are **ephemeral**. During audits, correlate telemetry with **Pod UID, workload owner, API namespace, node, timestamp, and network policy revision** to avoid misattribution after Pod recreation.

## 23. Practice Exercises and Suggested Answers

### Exercise 1 — Two Containers Binding the Same Port

Container A and Container B in two separate Docker bridge-mode network namespaces both listen on TCP/8080. Must a port conflict occur on the host?

**Hint:** No; they belong to two separate netns with distinct socket spaces. However, if you **publish the exact same host IP:port** for both, the host mapping will conflict.

### Exercise 2 — `localhost` Across Two Pods

Pod `frontend` and Pod `api` are in the same Kubernetes namespace `sandbox-app`. Frontend uses `http://localhost:8443` to call API in the other Pod. Why does it fail?

**Hint:** Same Kubernetes namespace **does not mean same Linux netns**. Frontend's `localhost` points to the frontend Pod itself. Use Service DNS/Pod IP appropriately along with policies.

### Exercise 3 — `localhost` Within the Same Pod

A sidecar and an application container share a Pod; the app binds `127.0.0.1:8080`. Can the sidecar call this `localhost` address?

**Hint:** Under the shared Pod network namespace model, yes, if the listener/protocol/port and application permit; the two containers share loopback.

### Exercise 4 — Veth and Bridge

Each Docker container has `eth0`, while the host shows many `veth...` interfaces attached to a bridge. Explain the path of a packet between two containers on the same bridge.

**Hint:** `eth0` → veth peer → bridge → destination veth peer → destination `eth0`, governed by link state, routes, policy, and implementation; encryption is not present by default.

### Exercise 5 — `--network host`

An application uses host networking to reduce port-mapping complexity. How does this change affect `127.0.0.1`, port binding, and network isolation?

**Answer:** The application shares the host network namespace per runtime; `localhost` and the port space are no longer isolated; you must review host firewalls, privileges, and exposure.

### Exercise 6 — `--network none`

A container runs with network mode `none`. Can it be considered a complete sandbox against all compromise?

**Answer:** No. Networking is restricted per that mode, but the process still shares the kernel, filesystem, permissions, and other mechanisms. Defense in depth is required.

### Exercise 7 — Docker `EXPOSE`

An image's Dockerfile specifies `EXPOSE 8080`. Does this automatically make the node or public IP accept TCP/8080 connections?

**Answer:** No. That is primarily metadata; an actual listener, publish/ingress/network path, and firewall are required.

### Exercise 8 — Pod Without Policy

Kubernetes has a namespace `data` containing a database Pod, with no NetworkPolicy selecting that Pod. Another namespace has a route to the Pod IP and the app is listening. Does namespace `data` automatically block the connection?

**Answer:** Not by default. Kubernetes namespaces organize API resources; NetworkPolicy/CNI/network controls and application authentication are what restrict connections.

### Exercise 9 — Bidirectional NetworkPolicy

An API Pod allows ingress from frontend, but frontend has a default-deny egress policy with no rule for API. What happens to the connection?

**Answer:** Source egress can still be blocked. Both source egress and destination ingress are needed when both directions are isolated.

### Exercise 10 — Default Deny and DNS

After adding default-deny egress, a Pod cannot reach `api.service.local` even though routing to API still exists. What should be checked first?

**Hint:** DNS resolver access, EndpointSlice/Service, CNI DNAT behavior, and NetworkPolicy egress for DNS; `NXDOMAIN`/DNS timeout differs from a TCP timeout to the API.

### Exercise 11 — Is a Policy Actually Enforced?

`kubectl get networkpolicies` shows a `deny-all` object, yet a Pod can still call a forbidden destination. What extra facts are needed before concluding?

**Hint:** Does the policy select the right Pod/namespace and direction, does the CNI support enforcement, are peer/`hostNetwork` paths or existing additive rules involved, and was the test run from the actual workload?

### Exercise 12 — Overlay and MTU

Same-node Pod-to-Pod works well; cross-node HTTPS sometimes hangs on large responses. Which layer deserves inspection beyond NetworkPolicy?

**Hint:** MTU/PMTUD and overlay tunnel overhead, underlay routes/firewalls, then TLS/application logs.

### Exercise 13 — Purpose of mTLS

If NetworkPolicy already allows frontend→API TCP/8443, is mTLS still useful?

**Answer:** Yes. NetworkPolicy governs L3/L4 connectivity, whereas mTLS encrypts the channel and authenticates service identity per configuration. The API still needs authorization.

### Exercise 14 — Kernel Capabilities

A Pod is granted `CAP_NET_ADMIN` so the app can modify routes. Why is this a security review item?

**Hint:** The app can alter network state within its privilege scope, break routes/policies, or increase blast radius if compromised; reduce privileges and rely on the CNI control plane instead.

### Exercise 15 — Private Pod IP vs Public App

A Pod has a private IP, but a `LoadBalancer`-type Service creates a public endpoint. Can you state the app is not Internet-facing?

**Answer:** No. The public LB can forward requests to the Pod; review source exposure, ingress rules, TLS, and app auth.

### Exercise 16 — Layered Design

Design a Kubernetes cluster with frontend, API, and database. Describe **two ALLOW flows, two DENY flows**, Pod/namespace layout, DNS egress, and a service authentication mechanism.

**Hint:** frontend→API TCP/8443 ALLOW; API→DATA TCP/5432 ALLOW; frontend→DATA DENY; unrelated Pod→API DENY; default deny + exact allows, dedicated DNS egress, mTLS/TLS, and DB roles.

## 24. Checklist for Container Network Namespaces and Interfaces

- [ ] Identify the actual **container/network runtime, CNI, IPAM, and network modes** in use.
- [ ] Distinguish **Linux network namespaces**, Kubernetes namespaces, Pods, Docker networks, and VPC subnets.
- [ ] Verify that each netns has separate **interfaces, IP addresses, routes, loopback, and sockets**, as well as shared exceptions.
- [ ] Maintain an inventory of **Pod IPs, nodes, netns inode/UID where needed, veth peers or equivalent dataplane details**; do not rely on immutable interface names.
- [ ] Never confuse `127.0.0.1` inside a container with `localhost` of the host or another Pod.
- [ ] Understand that containers in the **same Pod share a network namespace and port space** under the standard networking model.
- [ ] Review all uses of **`hostNetwork`, `hostPort`, `NodePort`, external `LoadBalancer`, and Docker published ports**.
- [ ] Restrict **privileged containers, `CAP_NET_ADMIN`, `CAP_NET_RAW`, and runtime socket access** strictly to functional needs.
- [ ] Evaluate **overlay/underlay, MTU, DNS, NAT, IPv4/IPv6, and cloud routes** according to the actual CNI.
- [ ] Do not treat NAT, overlays, or private Pod IPs as **automatic encryption or firewalls**.
- [ ] Apply **default deny + workload allowlists** when the CNI supports NetworkPolicy; test selectors and both traffic directions.
- [ ] Maintain policies for required **DNS, identity, health probes, external dependencies, and egress**.
- [ ] Do not assume a separate Kubernetes namespace blocks lateral movement by itself.
- [ ] Verify both direct Pod IP and Service routing against policy, not only an ingress path.
- [ ] Keep **TLS/mTLS, API authentication/authorization, database permissions, and secrets protection** separate from IP-based policies.
- [ ] Block unintended **direct-to-node/host bypasses** using cloud firewalls, node hardening, and admission policies.
- [ ] Account for **rootless networking** and runtime-specific differences when comparing troubleshooting results.
- [ ] Collect **flow logs, Pod UID, workload identity, namespace, node, timestamps, and policy revisions** within authorized access bounds.
- [ ] Maintain **positive/negative tests** for localhost, cross-Pod, cross-node, ingress, egress, IPv6, DNS, and Pod/node changes.
- [ ] Require **canary rollout, rollback, alerts, and post-checks** after every CNI/NetworkPolicy/ingress/cloud-route change.

**Conclusion:** Linux network namespaces isolate **a process's network view and state**, while interfaces such as veths, bridges, routes, and CNIs are the **mechanisms that actively connect those spaces**. In container security, the question is not merely "does it have a separate netns?" but **who is permitted to connect where, which enforcement points traffic traverses, how identity is authenticated, and whether test evidence exists**. Combining netns with NetworkPolicy, firewall/cloud segmentation, TLS/mTLS, least privilege, and monitoring establishes meaningful protection.

### References

- [Linux manual — network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html): scope of networking isolation in Linux.
- [Linux manual — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): namespace lifecycle and inspection.
- [Linux manual — veth(4)](https://man7.org/linux/man-pages/man4/veth.4.html): virtual Ethernet pairs.
- [Linux manual — ip-netns(8)](https://man7.org/linux/man-pages/man8/ip-netns.8.html): managing named network namespaces.
- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): scope of `CAP_NET_ADMIN`, `CAP_NET_RAW`, and other capabilities.
- [Docker Docs — Network drivers](https://docs.docker.com/engine/network/drivers/): bridge, host, none, overlay, macvlan, ipvlan.
- [Docker Docs — Publishing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): distinguishing container ports and published host ports.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): rootless runtime and limitations.
- [Kubernetes Docs — Networking model](https://kubernetes.io/docs/concepts/services-networking/): core networking for Pods/Services.
- [Kubernetes Docs — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): selectors, ingress/egress, and policy isolation.
- [Kubernetes Docs — Pods](https://kubernetes.io/docs/concepts/workloads/pods/): containers sharing a network namespace in a Pod.
- [Kubernetes Docs — Services](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP, NodePort, and LoadBalancer.
- [CNI Specification](https://www.cni.dev/docs/spec/): container networking integration interface and lifecycle.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): threat model, container platforms, and runtime security.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): identity-based protection and least privilege.
- [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Kubernetes security practices.
