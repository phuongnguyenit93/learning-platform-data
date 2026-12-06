# Veth Pairs, Linux Bridges, and Connecting Containers on the Same Host

In the **Container Networking, DNS, and Service Publishing** chapter, this lesson explains how containers on the same host exchange data through virtual interface pairs (veth) and a Linux bridge. This is the foundation of common bridge networking in Docker on Linux: each container has its own network namespace, one end of the veth pair resides in that namespace, and the other end connects to a bridge in the host's network namespace.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications using images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. Understanding veth pairs and bridges helps explain actual packet flows, how containers on the same subnet communicate, and the host's role when routing to external networks.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the roles of network namespaces, veth pairs, and Linux bridges.
- Describe how one end of a veth pair is placed inside a container network namespace and the other end is attached to a bridge on the host.
- Explain how a bridge learns MAC addresses and forwards frames between ports.
- Describe ARP, unicast, and broadcast flows when two containers on the same subnet exchange data.
- Distinguish Layer 2 switching within the same bridge from Layer 3 routing through a gateway.
- Understand the roles of the gateway address, IP forwarding, firewall, and NAT when a container accesses external networks.
- Create a bridge network with Docker and inspect devices using Linux commands.
- Identify common errors such as mismatched subnets, interfaces not up, missing routes, or firewall-blocked traffic.

## 1. Components in a Container Bridge Network

A container has its own network namespace. This namespace provides an independent network view consisting of interfaces, IP addresses, routing tables, neighbor tables, and other network settings. A container typically sees an Ethernet interface such as **eth0**, but that interface is not a dedicated physical network card.

On Linux, a typical bridge network consists of three components:

- **Network namespace:** Isolates the network configuration of each container.
- **Veth pair:** A pair of virtual Ethernet interfaces connecting two network namespaces or connecting a namespace to the host.
- **Linux bridge:** A Layer 2 switching device in the kernel that connects multiple virtual Ethernet ports into the same network segment.

Conceptual diagram:

~~~mermaid
flowchart TB
    subgraph HOST["Host network namespace"]
      direction TB
      BR["Linux bridge br-app"]
      VAH["veth-a-host"] --- BR
      VBH["veth-b-host"] --- BR
      GW["Gateway address on bridge"]
      GW --- BR
    end
    subgraph NSA["Container A network namespace"]
      AETH["eth0"]
      AAPP["Application A"]
      AAPP --- AETH
    end
    subgraph NSB["Container B network namespace"]
      BETH["eth0"]
      BAPP["Application B"]
      BAPP --- BETH
    end
    AETH --- VAH
    BETH --- VBH
~~~

The diagram illustrates connectivity relationships. Each link between a container's eth0 and a bridge port on the host is a veth pair: two ends of the same pair, not a physical cable.

A bridge operates like a Layer 2 switch. It forwards Ethernet frames based on destination MAC address and its forwarding database (FDB). IP addresses and subnets are configured on container interfaces; a bridge does not require an IP address to perform switching. An IP address on the bridge is typically used as the gateway for the subnet and the access point from the host.

## 2. Network Namespaces Create Network Boundaries for Containers

A Linux network namespace isolates the network resources of a group of processes. Two containers in two different network namespaces can both use the interface name eth0, yet each interface belongs to a distinct namespace.

Commonly isolated components:

- Network interfaces and link states.
- IPv4/IPv6 addresses assigned to interfaces.
- Routing tables.
- Neighbor tables used for ARP or IPv6 Neighbor Discovery.
- Socket and port namespaces.
- Certain network parameters such as namespace-scoped forwarding settings.

When a container is created and attached to a network, the runtime or network plugin sets up the namespace, creates interfaces, assigns addresses, and configures routes according to the network driver. Processes inside the container see the configuration of the namespace they belong to.

A network namespace does not create a separate kernel. Namespaces still share the host's Linux kernel; they isolate network views and resources through kernel mechanisms.

You can observe a container process's network namespace on a Linux host. With Docker, retrieve the PID of the main process:

~~~bash
docker inspect --format '{{.State.Pid}}' web-a
~~~

Then use nsenter to run commands inside that process's network namespace:

~~~bash
PID=$(docker inspect --format '{{.State.Pid}}' web-a)
sudo nsenter -t "$PID" -n ip addr
sudo nsenter -t "$PID" -n ip route
~~~

The PID must be a valid PID of a running container. When a container stops, the main process may no longer exist to serve as a namespace reference.

Not every network namespace appears under an obvious name in **ip netns**. A runtime may hold namespaces via file descriptors or private paths. Therefore, not seeing a namespace in **ip netns list** does not mean the container lacks a network namespace.

## 3. What Is a Veth Pair?

Veth (virtual Ethernet) is a pair of virtual network devices always created as two linked ends. When a frame is sent into one end, the kernel delivers it to the other end as though the two ends were connected by a virtual Ethernet cable.

A pair can be pictured as follows:

~~~text
Container A namespace             Host network namespace

eth0  <====== veth pair ======>  veth-a-host
                                   |
                                   +---- Linux bridge br-app
~~~

Key characteristics:

- The two ends of a veth are two independent network interfaces paired together.
- Each end can be placed in a different network namespace.
- One end can be renamed to eth0 inside the container; the other usually has a runtime-generated name.
- The link states of the two ends are tied together: if one end is deleted, its peer disappears as well.
- Veth transfers Ethernet frames between the two ends; routing, filtering, and switching are handled by other network components.

When a runtime creates a container on a bridge network, it typically creates a veth pair, moves one end into the container's network namespace, renames it to eth0, and attaches the other end to the bridge. The runtime then assigns an IP, brings the interface up, and configures routes.

Veth does not allocate IPs on its own, nor does it decide which containers are allowed to communicate. IPAM or a network manager assigns addresses; bridges, routing, firewalls, and network policies decide how traffic is forwarded or filtered.

## 4. A Linux Bridge Is a Layer 2 Switch in the Kernel

A Linux bridge is a virtual network device acting as an Ethernet switch. It can have multiple ports, each typically a network interface such as a veth, tap, or physical interface. When a frame enters a port, the bridge decides which port to forward it to based on the destination MAC address and forwarding state.

Example:

~~~text
                  br-app
              /      |      \
         veth-a    veth-b   veth-c
            |         |        |
        Container A Container B Container C
~~~

Containers attached to the same bridge can sit in the same broadcast domain. If their IPs belong to the same subnet and policy permits, they can communicate directly at Layer 2 without requiring the host to route packets between subnets.

### Does a Bridge Need an IP Address?

It does not need an IP address to perform Layer 2 switching. A bridge can still forward frames between ports even with no IP assigned.

In container networking, the host typically assigns an address to the bridge, such as 172.20.0.1/16. That address acts as the gateway for containers and allows the host to communicate with addresses in the subnet. Therefore, distinguish clearly between:

- The bridge device performing Ethernet switching.
- The IP address assigned to the bridge representing the host on that subnet and usually serving as the default gateway.
- Routing and NAT, which are separate functions handled by the IP stack, firewall, and corresponding rules on the host.

## 5. How Does a Bridge Learn MACs and Forward Frames?

A Linux bridge maintains a forwarding database (FDB) that maps MAC addresses to the bridge port where each address was seen. When receiving a frame, the bridge learns the source MAC on the receiving port. It then uses the destination MAC to determine the outgoing port.

General process:

1. A frame enters the bridge from a port.
2. The bridge records the source MAC and receiving port in the FDB.
3. The bridge looks up the destination MAC in the FDB.
4. If the destination port is known, the bridge forwards the frame to that port, unless the destination port is the same as the receiving port.
5. If the destination MAC is unknown, the bridge floods the frame to appropriate ports in the same VLAN/broadcast domain, except the receiving port.
6. Broadcast and certain multicast traffic are forwarded according to their respective rules.

Example FDB:

| MAC address | Bridge port |
|---|---|
| 02:42:ac:14:00:02 | veth-a-host |
| 02:42:ac:14:00:03 | veth-b-host |
| 02:42:ac:14:00:04 | veth-c-host |

You can view the FDB on the host:

~~~bash
bridge fdb show br br-app
~~~

View ports attached to bridges:

~~~bash
bridge link
~~~

A bridge can re-learn a MAC location when a device moves or network state changes. The FDB has an aging mechanism; dynamic entries do not necessarily persist forever. When diagnosing, check the current state rather than assuming the MAC table is always static.

## 6. Packet Flow Between Two Containers on the Same Bridge

Suppose:

- Container A has IP 172.20.0.2/16.
- Container B has IP 172.20.0.3/16.
- Both connect to bridge br-app.
- The bridge has address 172.20.0.1/16 on the host.

Because A and B are on the same subnet, A determines B is a direct destination. A needs B's MAC address to build an Ethernet frame. If no neighbor entry exists yet, A sends a broadcast ARP request asking who owns IP 172.20.0.3.

Exchange flow:

1. A sends an ARP request on eth0 in A's network namespace.
2. The frame travels through A's namespace veth end to the host-side veth peer.
3. The bridge receives the broadcast frame and floods it to appropriate ports, including the port connected to B.
4. B receives the ARP request and sends an ARP reply containing B's MAC address.
5. The reply travels through B's veth, into the bridge, and is forwarded back to A's port.
6. A stores the IP-to-MAC mapping in its neighbor table.
7. A sends a unicast Ethernet frame to B's MAC address.
8. The bridge learns the source MAC and forwards the frame to B's port according to the FDB.

~~~mermaid
sequenceDiagram
    participant A as Container A
    participant VA as Veth A
    participant BR as Linux bridge
    participant VB as Veth B
    participant B as Container B
    A->>VA: Broadcast ARP request for B's IP
    VA->>BR: Frame via host-side peer
    BR->>VB: Flood broadcast to port B
    VB->>B: Deliver frame into namespace B
    B->>VB: ARP reply containing B's MAC
    VB->>BR: Reply via host-side peer
    BR->>VA: Forward reply to port A
    VA->>A: A caches neighbor entry
    A->>VA: Unicast frame to B's MAC
    VA->>BR: Frame enters bridge
    BR->>VB: FDB selects port B
    VB->>B: B receives frame
~~~

Once ARP is resolved, subsequent packets typically do not need an ARP broadcast for every packet. The neighbor entry is reused until it expires or changes.

For IPv6, neighbor discovery uses the Neighbor Discovery Protocol (NDP) rather than ARP. The principles of veth and bridge forwarding Ethernet frames remain similar, though multicast address types and neighbor discovery messages differ.

## 7. Same Bridge, Same Subnet vs. Different Subnet

A bridge performs Layer 2 switching; the IP subnet determines whether a host/container sends directly to the destination MAC or through a gateway.

### Two Containers on the Same Subnet

For example, A is 172.20.0.2/16 and B is 172.20.0.3/16. A determines B is on the same subnet, resolves B via ARP, and sends frames directly across the bridge. Host IP forwarding is not required for this east-west flow.

### Two Containers on Different Subnets

If A is 172.20.0.2/16 and B is 10.30.0.3/24, A determines B is not on its local subnet. A sends packets to its default gateway according to its routing table. A router with a route to B's subnet and a policy allowing forwarding is then required.

You can connect containers to multiple networks so each participates in multiple subnets, or configure routing between networks per architecture. Do not assume two independent bridges will automatically forward traffic between each other.

### A Bridge Does Not Replace a Router

A bridge connects ports within one Layer 2 domain. A router forwards packets between different IP networks. A Linux host can perform both roles: the bridge acts as a switch, while the host's IP stack acts as a router when IP forwarding and routing are configured.

## 8. Gateway, IP Forwarding, and NAT When Containers Go Outbound

A container typically has a default route pointing to the bridge address on the host. For example:

~~~text
default via 172.20.0.1 dev eth0
172.20.0.0/16 dev eth0 scope link
~~~

When a container accesses an IP outside its subnet:

1. The container determines the destination is not on its local network.
2. The container creates an Ethernet frame whose destination MAC is the gateway's MAC.
3. The frame goes through the veth pair to the bridge and up to the host network stack.
4. The host receives the packet and can route it onward if IP forwarding is enabled.
5. The firewall evaluates rules to allow or deny forwarding.
6. NAT/masquerading may replace the container's private source IP with a host address so external networks can reply.
7. Return packets are reverse-translated by conntrack and NAT and delivered back to the container.

Three functions must be separated:

- **Gateway:** The next-hop address to which the container sends packets leaving its subnet.
- **IP forwarding:** Allows the kernel to forward packets between interfaces.
- **NAT/masquerade:** Translates source/destination addresses when required, commonly so containers use a host address when going to external networks.

A bridge network can connect containers on the same host even when outbound forwarding is disabled. Accessing the Internet or other subnets still depends on routing, forwarding, firewall rules, NAT, and upstream networks.

Docker usually configures part of the bridge, IP forwarding, and firewall rules when using bridge networks. If an administrator alters these rules or disables forwarding, containers may still communicate internally while losing outbound connectivity.

## 9. Published Ports Are Not Veth or Bridges

When running:

~~~bash
docker run -d --name web \
  --network app-net \
  -p 8080:80 \
  nginx:alpine
~~~

The publish option maps host port 8080 to container port 80. On Linux, Docker typically uses firewall/NAT rules, such as DNAT, to forward traffic to the container's IP address and port; some configurations or platforms may use a proxy process.

The veth pair and bridge provide the internal network link between the container and the host. Port publishing is an additional mechanism to expose a container service on a host address/port. The two concepts are related but not identical.

If containers A and B share a bridge, A can reach B's service using its IP/container DNS and internal port provided the application listens on the right address and firewall rules permit it. You do not need to publish a port solely for containers on the same network to call one another.

## 10. Creating a User-Defined Bridge with Docker

Docker creates a default bridge usually named docker0. Users can also create user-defined bridges to group containers by application or environment.

Create the network:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.25.0.0/24 \
  --gateway 172.25.0.1 \
  app-net
~~~

Run two containers:

~~~bash
docker run -d --name app-a \
  --network app-net \
  alpine:3.20 sleep 3600

docker run -d --name app-b \
  --network app-net \
  alpine:3.20 sleep 3600
~~~

Inspect addresses:

~~~bash
docker inspect app-a
docker inspect app-b
docker network inspect app-net
~~~

You can test connectivity between the two containers by running a command inside container A:

~~~bash
docker exec app-a ping -c 3 app-b
~~~

The alpine image may not include every networking utility across all variants. If ping is unavailable, use an image with appropriate tools or test TCP/HTTP with a test application. On a user-defined bridge, the name app-b is typically resolved via Docker's embedded DNS.

A user-defined bridge is usually more convenient than the default bridge because it provides DNS by container/service name on the network and lets you group containers by specific networks. On the default bridge, container name resolution does not have the same automatic DNS behavior as a user-defined bridge in modern Docker versions.

## 11. Observing Bridges and Veth Interfaces on a Linux Host

After creating the network and containers on Linux, you can observe the devices:

~~~bash
ip -br link
ip -br addr
ip route
bridge link
bridge fdb show
~~~

A bridge created by Docker for a user-defined network typically has a name formatted as br- followed by the network ID; the default bridge is typically docker0. Runtime-generated veth interface names can change when containers are recreated.

Inspect a specific network:

~~~bash
docker network inspect app-net
~~~

The output provides subnet, gateway, driver, options, and endpoint/container lists. Combine this with ip link and bridge link to map endpoints to host devices.

You can filter bridge device information:

~~~bash
ip -d link show type bridge
bridge link show
bridge fdb show br br-app
~~~

If your bridge has a different name, replace br-app with the actual name. Do not assume every system uses the same prefix or interface naming scheme; drivers and runtime versions can differ.

## 12. Hands-On: Manually Creating a Linux Bridge and Veth Pairs

The following lab illustrates low-level kernel mechanics. A Linux host with iproute2 and root or sudo privileges is required. Commands creating namespaces, interfaces, and modifying routes affect the host's networking, so run them on a recoverable lab machine and use dedicated interface names.

### Step 1: Create the Bridge

~~~bash
sudo ip link add br-lab type bridge
sudo ip addr add 10.50.0.1/24 dev br-lab
sudo ip link set br-lab up
~~~

The bridge gets address 10.50.0.1/24 to act as the gateway for the two namespaces in the lab.

### Step 2: Create Namespaces for Two Simulated Containers

~~~bash
sudo ip netns add ns-a
sudo ip netns add ns-b
~~~

Each namespace has its own network stack. Initially, a namespace has only an inactive loopback interface.

### Step 3: Create a Veth Pair for Namespace A

~~~bash
sudo ip link add veth-a type veth peer name veth-a-br
sudo ip link set veth-a netns ns-a
sudo ip link set veth-a-br master br-lab
sudo ip link set veth-a-br up
~~~

The veth-a end is moved into ns-a. The veth-a-br end stays on the host and is attached as a bridge port.

### Step 4: Create a Veth Pair for Namespace B

~~~bash
sudo ip link add veth-b type veth peer name veth-b-br
sudo ip link set veth-b netns ns-b
sudo ip link set veth-b-br master br-lab
sudo ip link set veth-b-br up
~~~

The bridge now has two ports connected to the two namespaces.

### Step 5: Bring Up Loopback, Assign IPs, and Enable Interfaces

~~~bash
sudo ip -n ns-a link set lo up
sudo ip -n ns-a addr add 10.50.0.2/24 dev veth-a
sudo ip -n ns-a link set veth-a up
sudo ip -n ns-a route add default via 10.50.0.1

sudo ip -n ns-b link set lo up
sudo ip -n ns-b addr add 10.50.0.3/24 dev veth-b
sudo ip -n ns-b link set veth-b up
sudo ip -n ns-b route add default via 10.50.0.1
~~~

Both namespaces share the 10.50.0.0/24 subnet. Address 10.50.0.1 on the bridge acts as the gateway.

### Step 6: Test Connectivity

~~~bash
sudo ip netns exec ns-a ip addr
sudo ip netns exec ns-a ip route
sudo ip netns exec ns-a ping -c 3 10.50.0.3
~~~

Pinging from ns-a to ns-b tests the path across the veth pairs and bridge. Then inspect neighbor tables and FDB:

~~~bash
sudo ip netns exec ns-a ip neigh
sudo bridge link
sudo bridge fdb show br br-lab
~~~

When the ping succeeds, the bridge has forwarded frames between the two ports and neighbor discovery has resolved the necessary MAC addresses.

### Step 7: Clean Up the Lab

~~~bash
sudo ip netns del ns-a
sudo ip netns del ns-b
sudo ip link set br-lab down
sudo ip link del br-lab
~~~

Deleting a namespace removes the interfaces inside it; deleting the bridge removes the bridge device and associated ports. Only run cleanup commands for the exact lab resources, and never substitute an active host network interface name.

## 13. How Is Attaching a Physical Interface to a Bridge Different?

A Linux bridge does not only connect veth pairs. It can also connect physical interfaces or tap devices. When a physical interface is enslaved to a bridge, the bridge can connect the container network to an external Layer 2 network under an appropriate architecture.

However, adding a physical NIC to a bridge can alter how the host uses its IP address and default route. In a traditional bridge configuration, the host's IP address is typically moved from the physical NIC onto the bridge device, while the physical NIC becomes a port on the bridge. Misconfiguring this can cause the host to lose network connectivity.

With the default Docker bridge, the bridge is typically an internal host network and does not automatically become a bridge directly into the physical LAN. Outbound traffic usually goes through routing and NAT. Other drivers or platforms may offer macvlan, ipvlan, or alternative bridge setups with their own characteristics.

## 14. Docker Bridge vs. Podman Bridge

Docker and Podman can both use Linux networking to connect containers, though implementation details and management tools depend on version, rootful/rootless mode, and network backend.

- Docker on Linux typically uses the bridge driver for Docker bridge networks, combining veth, Linux bridges, IPAM, and firewall rules.
- Rootful Podman may use the Netavark backend to manage bridge networks, interfaces, IPAM, and firewall rules.
- Rootless Podman typically uses user-space networking mechanisms such as pasta or slirp4netns depending on configuration; do not assume rootless containers always have a veth pair directly attached to a host bridge.
- Network configurations and interface names are not necessarily identical between the two runtimes.

The concepts of veth pairs and bridges remain foundational to Linux networking, but when investigating real containers, identify the runtime, network backend, and privilege mode in use.

## 15. Isolation Limits and Security of Bridge Networks

A bridge creates a shared Layer 2 domain for connected ports. If two containers are on the same network and policy allows, they can exchange frames directly. Therefore, having separate network namespaces per container should not be considered sufficient on its own to prevent all inter-container communication.

Key principles:

- Separate workloads into distinct user-defined networks when segmentation is needed.
- Attach a container only to the networks it actually requires.
- Do not publish ports to all host addresses if only internal access is needed.
- Use appropriate firewalls and policies to control inbound/outbound and inter-network traffic.
- Restrict host administrative privileges because access to network namespaces or network devices can weaken isolation.
- Monitor IP forwarding, bridge netfilter, and firewall rules.
- Do not grant privileged mode to a container solely to work around an undiagnosed networking issue.

A Linux bridge can interact with netfilter/iptables/nftables and Layer 2 filtering mechanisms. Exact behavior depends on kernel configuration, bridge netfilter settings, firewall backend, and runtime. When debugging, inspect both the packet path and active rules.

## 16. Common Errors When Containers on the Same Host Cannot Communicate

### Two Containers Are on Different Networks

Containers may run on the same host yet be attached to two independent bridges. Without routing or additional network attachment, they do not automatically communicate directly.

Check:

~~~bash
docker inspect app-a
docker inspect app-b
docker network ls
docker network inspect app-net
~~~

Ensure both endpoints are connected to the intended network.

### Interface or Bridge Is Not UP

A veth pair may have been created with one end still down, or the bridge itself may not be up. Check:

~~~bash
ip -br link
bridge link
~~~

Bring up the appropriate interface if it is a lab device or a configuration you manage.

### Incompatible IP or Subnet

Two containers need compatible addresses and subnets to communicate directly. If subnets overlap or IPs collide, routing and neighbor resolution can break.

Check:

~~~bash
docker network inspect app-net
docker exec app-a ip addr
docker exec app-a ip route
docker exec app-b ip addr
~~~

### Neighbor/ARP Cannot Resolve

If ARP requests do not reach the peer or replies do not return, a container may fail to create a neighbor entry. Check ip neigh inside the namespace and the bridge FDB on the host.

~~~bash
docker exec app-a ip neigh
bridge fdb show
~~~

### Application Listens Only on Loopback

Containers may be able to ping each other yet fail to reach a service. If an application binds only to 127.0.0.1 inside the container, it accepts only loopback connections within that namespace. For a service that needs to accept connections from other containers, the application typically must listen on an appropriate address such as 0.0.0.0 or the container interface address.

### Firewall or Policy Blocking Traffic

Check the host firewall, forwarding rules, runtime policies, and namespace rules. Do not disable the entire firewall as a default fix; identify the specific rule blocking packets.

### Container Lacks a Route to the Destination Network

For traffic outside the subnet, check the default route and gateway. If the host needs to route traffic onward, verify IP forwarding, routes, NAT, and firewall rules.

### Confusing Localhost Between Containers

127.0.0.1 inside a container is that container's own loopback. Container A cannot use localhost to reach a service in container B. Use the DNS name/container name on a user-defined network or the appropriate IP address.

## 17. Quick Inspection Command Reference

| Goal | Command |
|---|---|
| View host interfaces and addresses | ip -br addr |
| View host routes | ip route |
| View bridge devices | ip -d link show type bridge |
| View ports attached to bridges | bridge link |
| View MAC forwarding database | bridge fdb show |
| List Docker networks | docker network ls |
| Inspect network configuration | docker network inspect app-net |
| Inspect container networks | docker inspect app-a |
| View addresses inside container | docker exec app-a ip addr |
| View routes inside container | docker exec app-a ip route |
| View neighbors inside container | docker exec app-a ip neigh |
| Inspect namespace by PID | sudo nsenter -t PID -n ip addr |

A diagnostic workflow should proceed from the outside in: confirm both containers are on the same network, check IPs/subnets, verify interfaces and bridge ports, inspect neighbor/FDB tables, and then check routes, firewall rules, and the application. This approach separates Layer 2, Layer 3, and application-layer issues.

## Common Misconceptions

### A Veth Pair Is the Same as a Linux Bridge

A veth pair is a two-ended virtual Ethernet link. A Linux bridge is a Layer 2 switch that can connect many ports, where each port may be one end of a veth pair.

### A Bridge Must Have an IP to Forward Frames

A bridge can forward Layer 2 frames without needing an IP address. An IP on the bridge is typically used as the host/gateway address for the subnet.

### Two Containers on the Same Host Can Always Communicate

They may belong to different networks, have incompatible subnets, have an interface down, or be blocked by a firewall. Always verify network attachments and the actual path.

### Same-Bridge Communication Always Needs NAT

Two containers on the same subnet on a bridge exchange frames directly at Layer 2. NAT is typically involved in traffic to other networks or port publishing, depending on configuration.

### Veth Assigns IP Addresses Automatically

Veth only provides two virtual Ethernet ends. IPs are assigned by a network manager/IPAM or an administrator.

### A Container Can Use Another Container's Localhost

Each network namespace has its own loopback. To reach another container, use its address or DNS name on a shared network.

### Rootless Podman Always Uses a Linux Bridge and Veth

Rootless networking may use user-space networking such as pasta or slirp4netns. Identify the backend before reasoning about the packet path.

## Self-Check

1. Which network components of a container does a network namespace isolate?
2. What are the two ends of a veth pair, and how is a frame transferred from one end to the other?
3. Why does one end of a veth typically reside in the container namespace while its peer is attached to a Linux bridge on the host?
4. How does a Linux bridge learn MAC addresses, and what is the FDB used for?
5. Describe the ARP and unicast frame flow when container A sends a packet to container B on the same subnet.
6. Why can two containers on the same bridge communicate without host IP forwarding?
7. How do the roles of gateway, IP forwarding, and NAT differ when a container accesses external networks?
8. How does port publishing differ from a veth/bridge connection?
9. Why does a local image store or being on the same host not guarantee two containers can call each other using localhost?
10. Which commands help inspect bridge ports, FDB, IP addresses, routes, and neighbor tables?
11. Why is it necessary to identify the network backend before analyzing a rootless Podman container?
12. Build two network namespaces, connect them with two veth pairs to a bridge, and explain the path of a ping packet.

By understanding how network namespaces, veth pairs, and Linux bridges work together, learners can explain communication flows between containers on the same host and identify the exact point to inspect when network connectivity fails.
