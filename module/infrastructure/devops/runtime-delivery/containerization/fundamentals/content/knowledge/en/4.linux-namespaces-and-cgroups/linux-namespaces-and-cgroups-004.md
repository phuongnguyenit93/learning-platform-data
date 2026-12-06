# Network Namespaces with Separate Interfaces, Addresses, and Routing Tables

A container can use its own IP address, ports, and routing table even while running on the same kernel as the host machine. The mechanism that creates this network boundary is the Linux **network namespace**. Each network namespace has its own network stack, including network devices, addresses, routing tables, neighbor tables, and packet filtering rules. As a result, multiple applications can use the same address range or the same port numbers without directly conflicting with one another.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and practice managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on network namespaces: how to create a network space, move interfaces into a namespace, assign IP addresses, configure routes, and verify packet paths. This serves as the foundation for understanding how container runtimes connect containers to bridges, host networks, and external networks.

## 1. What Does a Network Namespace Isolate?

Linux namespaces create separate resource views for groups of processes. A network namespace isolates the components of the network stack, typically including:

- **Network devices:** the list of interfaces visible to processes inside the namespace, such as loopback, veth, or Ethernet devices moved into the namespace.
- **IP addresses and interface states:** IPv4/IPv6 addresses, UP/DOWN states, MTU, and various device attributes.
- **Routing tables:** local routes, routes to specific networks, and the default route.
- **Neighbor tables:** mappings from IP addresses to link-layer addresses such as MACs, typically managed via ARP for IPv4 and Neighbor Discovery for IPv6.
- **Network ports and sockets:** the TCP/UDP port space and sockets belonging to the namespace's network stack.
- **Firewall rules and certain network parameters:** packet filtering rules along with kernel parameters scoped to the network namespace.
- **System-exposed network information:** such as relevant contents in /proc/net and the list of interfaces in /sys/class/net.

Because each namespace has its own network stack, two namespaces can both use the address 10.0.0.2 or both listen on TCP port 8080 without direct conflict. Packets and sockets of one namespace do not automatically appear in another.

A network namespace does not create a new kernel. Namespaces still share the host machine's kernel; the namespace mechanism simply alters the view and network resources a process is allowed to use. Other namespaces such as PID, mount, user, and UTS serve distinct purposes and can be combined with network namespaces to isolate containers across multiple dimensions.

## 2. Interfaces and Loopback in a Namespace

An interface is an attachment point used by the network stack to send or receive packets. An interface can be a physical device, a virtual device, or a logical interface like a bridge. A new network namespace normally has a **lo** (loopback) interface, though this interface starts in the DOWN state.

Loopback allows processes in the same network namespace to communicate with that network stack itself, typically via 127.0.0.1 in IPv4 and ::1 in IPv6. Each namespace has its own loopback. Therefore, 127.0.0.1 inside a container refers to that container itself, not directly to the host machine.

Create a namespace named **app-net** and bring up loopback:

~~~bash
sudo ip netns add app-net
sudo ip -n app-net link set lo up
~~~

Inspect interfaces:

~~~bash
sudo ip -n app-net link show
sudo ip -n app-net addr show
~~~

The **ip netns add** command creates a named namespace, usually referenced via mount points in /var/run/netns or /run/netns. The **ip -n app-net** command executes iproute2 operations within that named namespace. If you only create a namespace without moving any other network interface into it, the namespace has loopback but no connectivity path to external networks.

A physical interface can be moved into a network namespace, but once moved, it disappears from the old namespace's interface list and can only be managed from the new namespace. On a running server, do not move an interface carrying management or production traffic without an alternative networking plan.

## 3. Veth Pairs: Connecting Two Network Namespaces

A **veth pair** is a pair of virtual Ethernet interfaces directly connected to each other like the two ends of a cable. A packet sent into one end appears at the other end. One end can reside in a container's namespace while the other resides in the host namespace or is attached to a Linux bridge.

Create a veth pair:

~~~bash
sudo ip link add veth-app type veth peer name veth-host
~~~

Immediately after creation, both ends sit in the current network namespace. Move one end into a namespace:

~~~bash
sudo ip link set veth-app netns app-net
~~~

From here, **veth-app** is visible inside **app-net**, while **veth-host** remains in the current namespace. You can confirm this with:

~~~bash
sudo ip -n app-net link show
ip link show
~~~

Moving a veth into a namespace does not automatically assign an IP address, bring the interface up, or create routes. The operator must configure each part. The states of the two veth ends are linked: if one end is deleted, the other disappears as well because they form a pair.

## 4. Assigning IP Addresses and Bringing Up Interfaces

IP addresses are assigned to interfaces within their respective network namespaces. For instance, assign an IPv4 address to the veth end inside the namespace:

~~~bash
sudo ip -n app-net addr add 10.10.0.2/24 dev veth-app
sudo ip -n app-net link set veth-app up
sudo ip -n app-net addr show dev veth-app
~~~

The address **10.10.0.2/24** indicates that the interface uses a 24-bit prefix, corresponding to the 10.10.0.0/24 network. The address and prefix define the directly connected network for which the kernel can create a corresponding route when the address is added to the interface.

Multiple addresses can be assigned to an interface if the network design requires it. IPv6 is also configured separately:

~~~bash
sudo ip -n app-net -6 addr add 2001:db8:10::2/64 dev veth-app
sudo ip -n app-net -6 addr show dev veth-app
~~~

The 2001:db8::/32 range is reserved for documentation and examples, not for real public Internet addresses.

States to distinguish:

- **DOWN:** the interface has not been enabled.
- **UP:** the interface is administratively enabled; this does not guarantee the link or routing works.
- **LOWER_UP:** the link layer reports carrier signal or that the corresponding peer connection is ready, depending on the interface type.
- **NO-CARRIER:** the device does not yet have a valid link signal.

An interface in the UP state without an IP address cannot yet use an address for IP-layer communication. Conversely, successfully assigning an IP address does not prove there is a route to a destination.

## 5. Dedicated Routing Tables and Default Routes

Each network namespace has its own routing table. The kernel consults this table to decide which interface a packet exits through and which next hop to use. Common routes include:

- **Connected route:** a route to a directly connected network via an interface carrying an address in that network.
- **Host route:** a route to a specific address, typically with a /32 prefix for IPv4 or /128 for IPv6.
- **Default route:** the path selected when no more-specific matching route exists.

View the IPv4 routing table:

~~~bash
sudo ip -n app-net route show
~~~

Add a default route via gateway 10.10.0.1:

~~~bash
sudo ip -n app-net route add default via 10.10.0.1 dev veth-app
~~~

Check the routing decision for a destination address:

~~~bash
sudo ip -n app-net route get 1.1.1.1
~~~

The **ip route get** command shows which route and interface the kernel expects to use for the queried destination. It does not send packets and does not prove the gateway can forward packets to the destination. To verify actual connectivity, use ping, traceroute, curl, or an appropriate tool for the protocol being tested.

For IPv6, use **ip -6 route** to inspect routes and **ip -6 route add default via ...** to add an IPv6 default route. An IPv6 gateway must usually be resolvable on the corresponding link and may need the interface explicitly specified depending on configuration.

A namespace can have multiple routes and multiple gateways. The final decision depends on prefix length, metrics, policy routing, and rules if the system uses multiple routing tables. Do not draw conclusions solely from the default route line while overlooking more specific routes.

## 6. Connecting a Namespace to the Host with a Linux Bridge

A Linux bridge operates like a Layer 2 switch in the kernel. It can join multiple virtual Ethernet interfaces into the same broadcast domain. A common container networking pattern is:

1. Create a bridge in the host's network namespace.
2. Create a veth pair for each container.
3. Place one end of the veth into the container's network namespace.
4. Attach the other end to the host's bridge.
5. Assign an IP address and routes inside the container namespace.

Conceptual diagram:

~~~text
Host network namespace

        Gateway address 10.200.0.1/24
                    |
              +-----------+
              | br-lab    |  Linux bridge
              +-----------+
                    |
               veth-host
                    ||
                 veth pair
                    ||
               veth-app
                    |
Network namespace app-net
        Address 10.200.0.2/24
        Default route via 10.200.0.1
~~~

The bridge forwards frames between ports based on MAC addresses. Assigning a gateway IP address to the bridge allows the host to communicate at the IP layer with namespaces connected to the bridge. For namespaces to reach other networks or the Internet, the host must also enable IP forwarding and configure appropriate firewall/NAT rules or routes.

## 7. Practice: Creating a Namespace with Its Own IP and Route

The following exercise creates a bridge on the host, connects a namespace via a veth pair, and then verifies addresses and routes. The commands use **iproute2** on Linux and require administrative privileges. Choose a private IP range that does not overlap with networks already in use on your machine.

### Step 1: Create a Bridge on the Host

~~~bash
sudo ip link add br-lab type bridge
sudo ip addr add 10.200.0.1/24 dev br-lab
sudo ip link set br-lab up
~~~

The **br-lab** bridge resides in the current network namespace, typically the host namespace. The address 10.200.0.1/24 will act as the gateway for the lab network.

### Step 2: Create the Namespace and Veth Pair

~~~bash
sudo ip netns add app-net
sudo ip link add veth-app type veth peer name veth-host
sudo ip link set veth-app netns app-net
sudo ip link set veth-host master br-lab
sudo ip link set veth-host up
~~~

The **veth-app** end is moved into the **app-net** namespace. The **veth-host** end is attached to the bridge. Interface names only need to be unique within the namespace containing them; the same name can be used in another namespace.

### Step 3: Configure Interface, Address, and Route Inside the Namespace

~~~bash
sudo ip -n app-net link set lo up
sudo ip -n app-net addr add 10.200.0.2/24 dev veth-app
sudo ip -n app-net link set veth-app up
sudo ip -n app-net route add default via 10.200.0.1
~~~

The **app-net** namespace now has loopback and a veth interface with the address 10.200.0.2/24. The default route specifies gateway 10.200.0.1 on the host's bridge.

### Step 4: Verify Configuration and Connectivity

Inspect interfaces and addresses inside the namespace:

~~~bash
sudo ip -n app-net -br link
sudo ip -n app-net -br addr
sudo ip -n app-net route show
~~~

Test the path to the gateway:

~~~bash
sudo ip -n app-net route get 10.200.0.1
sudo ip netns exec app-net ping -c 3 10.200.0.1
~~~

If ping succeeds, the namespace can exchange packets with the host's gateway address via the veth pair and bridge. You can test the reverse direction from the host:

~~~bash
ping -c 3 10.200.0.2
~~~

If `ping` is unavailable, install the appropriate tool in the lab environment or use another ICMP testing tool. A firewall may drop ICMP even when addresses and routes are configured correctly; in that case, check firewall counters and policies before concluding the veth is faulty.

### Step 5: Clean Up Lab Resources

After finishing, delete the namespace and bridge:

~~~bash
sudo ip netns del app-net
sudo ip link del br-lab
~~~

When the namespace is deleted, interfaces inside it are removed; the peer veth end is also released. Delete the bridge after the lab ports have been detached. Run cleanup commands only on the exact resources created by the exercise.

## 8. When Do You Need IP Forwarding and NAT?

In the lab above, the namespace can ping gateway 10.200.0.1 because the gateway is the bridge's address on the host. That does not mean the namespace can reach the Internet. To forward packets from a namespace to another network, you need:

1. **IP forwarding** enabled on the host for the corresponding protocol family.
2. Proper **routes and gateways** in both outbound and return directions.
3. **Firewall policy** permitting the necessary forwarded packets.
4. **NAT or return routes** if external networks lack a route back to the namespace's private IP range.
5. An appropriate **DNS resolver** if applications need to connect by domain name.

Check IPv4 forwarding status:

~~~bash
sysctl net.ipv4.ip_forward
~~~

A value of 1 indicates IPv4 forwarding is enabled; 0 indicates the kernel does not forward IPv4 packets under the current configuration. Enabling forwarding and modifying firewall rules are host-level changes that must follow the environment's networking policies. Do not add ad-hoc NAT rules on a live production machine, as this can disrupt traffic for other workloads.

If a namespace has a default route yet cannot reach the Internet, check the gateway, forwarding, firewall, NAT or return routes, and then DNS in order. A default route only describes the next hop the kernel will attempt to use; it does not create connectivity on its own.

## 9. Inspecting and Diagnosing Network Namespaces

The iproute2 commands help examine each component of the network stack:

| Command | Inspection Scope |
|---|---|
| **ip netns list** | Lists registered named namespaces |
| **ip -n app-net link show** | Interfaces and link states in the namespace |
| **ip -n app-net addr show** | IPv4/IPv6 addresses on interfaces |
| **ip -n app-net route show** | Routing table of the namespace |
| **ip -n app-net neigh show** | Neighbor table, such as IP-to-MAC mappings |
| **ip netns exec app-net ss -lntup** | Listening sockets inside the namespace |
| **ip netns exec app-net ping -c 3 10.200.0.1** | Verifies ICMP send/receive to the gateway |
| **ip netns exec app-net curl -v https://example.com** | Tests application connectivity over DNS, TCP, and TLS |

Common diagnostic scenarios:

- **Interface not visible:** check whether the interface was moved into the right namespace; verify the namespace name and which namespace the command is running in.
- **Interface in DOWN state:** bring the interface up using **ip link set ... up** inside the owning namespace.
- **Address present, but gateway unreachable:** check the prefix, state of both veth ends, bridge membership, VLANs if any, neighbor table, and firewall.
- **Gateway reachable, but external networks unreachable:** check the default route, IP forwarding, firewall, NAT, or return routes.
- **Ping by IP works, but domain names do not resolve:** check resolver configuration such as /etc/resolv.conf inside the process environment and DNS reachability.
- **Route exists, but TCP connections fail:** check listeners, firewall, MTU, asymmetric paths, and the target service.

Do not rely on a single ping command to conclude that the entire network works. Ping tests ICMP; applications may use TCP or UDP and are affected by DNS, TLS, proxies, policies, or service ports. Choose diagnostic tools suited to the actual protocol.

## 10. Observing Network Namespaces of Processes and Containers

Namespaces can be created and managed by name via **ip netns**, or created directly for a process. The **unshare** tool can launch a process in a new network namespace:

~~~bash
sudo unshare --net sh
~~~

Inside the new shell, you can inspect:

~~~bash
ip link show
ip addr show
ip route show
~~~

The new network namespace has its own loopback, normally DOWN, and no automatic external network connectivity. When the shell exits, no processes hold a reference to the namespace and it can be reclaimed.

To run a command in the network namespace of a process with a given PID:

~~~bash
sudo nsenter -t <PID> -n ip addr show
sudo nsenter -t <PID> -n ip route show
~~~

Depending on the runtime, a container's namespace may not appear under a human-readable name in **ip netns list**. You can obtain the container process's PID from the container management tool and use **nsenter -t <PID> -n** to inspect the corresponding network stack. Ensure you pick an active PID with appropriate privileges.

Container runtimes typically create a separate network namespace for a container, configure loopback, attach one end of a veth pair into that namespace, and connect the other end to a bridge or another networking mechanism. The runtime then assigns addresses, routes, DNS, and applies firewall or NAT rules according to network settings. Exact implementation details depend on the engine and network driver.

Several networking modes alter how namespaces are used:

- **Bridge:** the container has its own network namespace and connects to a bridge via a virtual interface.
- **Host:** the container shares the host's network namespace, thus sharing the host's interfaces, addresses, and port space.
- **None:** the container has its own network namespace without being connected to external networks; loopback may still be enabled for internal communication.
- **Overlay:** container endpoints can communicate over a multi-host overlay network; underneath, namespace, virtual interface, routing, and packet encapsulation mechanisms are still required.

## 11. Permission and Security Considerations

Creating network namespaces, moving interfaces, assigning addresses, and configuring routes typically require administrative privileges or capabilities such as **CAP_NET_ADMIN** within the relevant network namespace. Granting this capability to a container allows processes to modify network configurations within that namespace's scope; do not grant it more broadly than required.

Network namespaces provide a useful network boundary, but do not replace all security measures. Combine them with:

- firewalls and network policies to restrict ingress/egress traffic;
- least-privilege permissions and appropriate capabilities;
- filtering administrative connections and avoiding unintended network namespace sharing;
- monitoring sockets, routes, interfaces, and traffic;
- managing DNS, proxies, and trusted certificates;
- updating the kernel and container runtime.

When a container shares a network namespace with another container, processes in the group see the same interfaces, addresses, and port space. This is useful for sidecars that need to share localhost, yet it changes the trust boundary and must be accounted for during design.

## 12. Checklist When Designing Container Networking

Before deploying a container to an environment, verify:

- The network namespace is properly created and container processes use the intended namespace.
- Loopback is enabled if the application needs to communicate over localhost.
- Required interfaces exist, are UP, and have an appropriate MTU.
- IP addresses, prefixes, and IPv6 addresses are assigned correctly.
- The routing table contains routes to target networks and a default route if needed.
- The veth peer or connecting interface is attached to the right bridge or network device.
- The host has forwarding, firewall, and NAT or return routes when the workload needs to traverse the host.
- The DNS resolver and path to name resolution services work.
- Network policies allow only required traffic flows.
- Inspection commands and cleanup procedures exist for lab or temporary resources.

## Conclusion

Network namespaces provide a dedicated network stack for a group of processes, including interfaces, addresses, routes, neighbor tables, sockets, and network rules. Veth pairs link two namespaces; Linux bridges connect multiple interfaces at Layer 2; IP addresses and routing tables determine how packets reach destinations. For a container to reach external networks, appropriate gateways, IP forwarding, firewalls, NAT or return routes, and DNS are also required. Understanding these components helps operators trace packet paths, design container networking, and pinpoint faults at the right layer.
