# Packet Flow from Application Through Network Namespace to External Network

In the **Container Networking, DNS, and Service Publishing** chapter, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while also practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. To diagnose container connectivity, it is necessary to understand how a packet travels from the application's socket through the network namespace, virtual interfaces, bridge, and host routing before reaching the external network.

On Linux, a container using a bridge network typically has its own network namespace. This namespace has its own `lo` and `eth0` interfaces, IP addresses, routing table, neighbor table, and sockets. One end of the veth pair resides inside the container namespace; the other end connects to a bridge on the host. The host forwards packets and may apply NAT, firewall rules, connection tracking, or other network policies.

The outbound flow and the inbound flow through a published port follow different paths. Understanding each hop helps pinpoint whether an issue lies in the application, namespace, veth/bridge, routing, NAT, firewall, DNS, or external network.

## 1. Components in the Packet Path

A connection from an application inside a container to an Internet server can pass through the following components:

1. **Application socket:** The application calls `connect()`, `send()`, or the corresponding networking API. The kernel associates the socket with a source address, source port, destination address, and destination port.
2. **Container network namespace:** Provides the interfaces, IP addresses, routes, and network stack seen by processes inside the container.
3. **Container `eth0` interface:** Usually one end of a virtual Ethernet (veth) pair.
4. **Host-side veth end:** Connects the container namespace to the host-side network device.
5. **Linux bridge:** Forwards frames between bridge ports and provides the gateway for the container subnet in a typical bridge model.
6. **Host routing and firewall:** The kernel looks up the routing table, applies filtering rules, and decides the outgoing interface.
7. **NAT or direct routing:** The host may replace the source address with the host address (SNAT/MASQUERADE), or route the container subnet directly if the network is configured to do so.
8. **External network interface:** The frame is sent out through the host's NIC to the external router or gateway.

```mermaid
flowchart LR
    A[Application in container] --> B[Socket / TCP-IP stack]
    B --> C[Network namespace: eth0]
    C --> D[Host-side veth peer]
    D --> E[Linux bridge]
    E --> F[Host routing / firewall]
    F --> G[NAT or direct route]
    G --> H[Host NIC]
    H --> I[Router / external network]
```

This diagram is a conceptual model of bridge networking on Linux. Details such as NAT rule placement, firewall backend, userland proxy, and IPv6 handling depend on the engine version, network configuration, and platform.

## 2. What Does a Network Namespace Isolate?

A network namespace provides a separate network view for a group of processes. Components commonly isolated include:

- Network interfaces and interface states.
- IPv4/IPv6 addresses and routing tables.
- Neighbor tables (ARP or IPv6 neighbor discovery).
- Sockets and listening ports.
- Certain network stack, multicast, and firewall configurations associated with the namespace.

As a result, two containers in two separate network namespaces can both listen on port `8080` without conflict. Each container has its own `127.0.0.1`; the loopback address inside a container is not the loopback of the host or of another container.

For example, an application binding to `127.0.0.1:8080` inside a container only accepts connections over that namespace's loopback. Publishing `-p 8080:8080` does not automatically make the application bind to all interfaces. To accept connections forwarded to the container interface, the application usually needs to listen on `0.0.0.0:8080` or the appropriate container interface address.

### Observing a Network Namespace

Inside a container that has the `ip` tool:

```bash
ip address
ip route
ip link
ss -lntup
```

These commands show the interfaces, addresses, routes, and sockets inside the namespace where the command is running. Minimal images may not include `iproute2` or `ip`; in that case, you can use a diagnostic container or tools on the host.

On a Linux host, check the container's PID and run commands inside that network namespace:

```bash
docker inspect -f '{{.State.Pid}}' web
sudo nsenter -t <container-pid> -n ip address
sudo nsenter -t <container-pid> -n ip route
```

`nsenter -n` runs a command inside the network namespace of the specified process. Appropriate privileges on the host are required. The PID retrieved from Docker must still exist; if the container has stopped, the namespace may no longer be retained in the expected way.

## 3. Veth Pairs Connect the Namespace to the Host

Virtual Ethernet (veth) is typically created as a pair of interfaces directly connected to each other. A frame sent into one end appears at the other end. One end is moved into the container network namespace and is usually named `eth0`; the other end remains on the host and is attached to a bridge.

```text
Container network namespace              Host network namespace
-----------------------------           -----------------------
eth0 10.10.0.2/24  <==================>  vethXXXX
                                             |
                                             v
                                        br-app 10.10.0.1/24
```

Veth does not perform NAT or Internet routing on its own. It only creates a virtual Ethernet link between two namespaces. Whether the frame continues to be forwarded by a bridge or routed by the kernel depends on the interface layout, addresses, routes, and rules on the host.

Inspect interfaces and bridges on the host:

```bash
ip -br link
ip -br address
bridge link
bridge fdb show
```

`bridge link` shows which ports belong to which bridge. `bridge fdb show` displays the forwarding database, allowing you to observe MAC addresses learned on the bridge ports.

## 4. Bridge Networks and the Container Gateway

When creating a bridge network, Docker Engine on Linux typically creates a Linux bridge on the host and assigns a gateway address to the bridge. Containers connect to the bridge via veth and receive an IP address from the network's subnet.

Illustrative example:

```text
Linux Host
  br-app: 172.20.0.1/16
      |
      +---- vethA ===== eth0 (container A: 172.20.0.2/16)
      |
      +---- vethB ===== eth0 (container B: 172.20.0.3/16)
```

A container typically has a default route pointing to the bridge address:

```bash
ip route
```

Output may look like:

```text
default via 172.20.0.1 dev eth0
172.20.0.0/16 dev eth0 proto kernel scope link src 172.20.0.2
```

When the destination is outside the directly connected subnet, the container sends the frame to the gateway's MAC address. The host bridge receives the frame and the kernel processes the IP packet according to its routing table. The bridge primarily operates at Layer 2; routing between the container subnet and external networks is a Layer 3 function of the host kernel.

The bridge name and subnet depend on the created network. The default Docker bridge is usually named `docker0`; a user-defined bridge may create a separate bridge with a name like `br-...`. Do not hard-code names or subnets into diagnostic scripts without checking the actual configuration.

## 5. Outbound Packet Flow from Container to External Network

Suppose an application in container `172.20.0.2` connects to server `203.0.113.20:443`. The address `203.0.113.20` is only an illustrative documentation-range address, not a real Internet server.

```mermaid
sequenceDiagram
    participant A as Application
    participant N as Network namespace
    participant V as Veth / host bridge
    participant K as Host routing + NAT
    participant R as Router / external network
    A->>N: connect(203.0.113.20:443)
    N->>N: Select route via default gateway
    N->>V: Frame via eth0 and veth
    V->>K: Bridge forwards frame to host stack
    K->>K: Route, firewall, conntrack
    K->>K: MASQUERADE/SNAT if configured
    K->>R: Send via host NIC
    R-->>K: Response packet
    K->>K: Conntrack reverses NAT
    K->>V: Route back to bridge/veth
    V->>N: Packet arrives at container eth0
    N->>A: TCP/IP stack delivers data to socket
```

### Step 1: The Application Creates a Socket

The application requests a TCP connection to `203.0.113.20:443`. The kernel inside the network namespace selects a source address and ephemeral source port, such as `172.20.0.2:43120`.

### Step 2: Routing Table Lookup Inside the Container

The kernel checks routes to determine the path. Because the destination is not within the `172.20.0.0/16` subnet, the packet is sent to the default gateway `172.20.0.1` via `eth0`.

### Step 3: Sending the Frame Over Veth and Bridge

The container encapsulates the IP packet in an Ethernet frame using the gateway's MAC address as the destination MAC. The frame leaves through `eth0`, appears at the veth peer on the host, and is handled by the bridge.

### Step 4: Host Routing and Firewall Evaluation

The IP packet is processed by the host kernel. The host checks the route to the destination address and evaluates firewall/forwarding rules. If `net.ipv4.ip_forward` is disabled or a FORWARD rule blocks the packet, the connection cannot proceed.

Check IPv4 forwarding status on the Linux host:

```bash
sysctl net.ipv4.ip_forward
```

A value of `1` indicates that IPv4 forwarding is enabled. For IPv6, check the corresponding forwarding configuration. The container engine usually configures the required settings for networks it manages; do not enable or disable it manually without understanding the impact across the entire host.

### Step 5: Source Address NAT When Using Masquerading

In common bridge networks, the host may use SNAT/MASQUERADE to translate the source address from the container's private IP to the host's IP address on the outgoing interface. For example:

```text
Before NAT: 172.20.0.2:43120 -> 203.0.113.20:443
After NAT:  198.51.100.10:53001 -> 203.0.113.20:443
```

`198.51.100.10` is also an illustrative address. External routers only see the NATed source address. Conntrack stores the mapping state so that return packets can be translated back to the original container address.

Not every container network requires NAT. If the container subnet is directly routable through the network infrastructure and routers know the route back to that subnet, direct routing without NAT can be used. IPv6 can also be deployed using direct routing rather than masquerading.

### Step 6: Sending Through the Host NIC

After routing and NAT are applied, the kernel sends the frame out through the appropriate physical or uplink interface. The host's router forwards the packet toward the destination network. From this point on, intermediate routers handle the packet as normal IP traffic.

## 6. Return Packet Flow Back to the Container

When the external server replies, the response packet arrives at the NATed host address. Conntrack recognizes the packet as belonging to an established connection and performs reverse NAT to restore the destination to the container's original IP/port.

For example:

```text
Response packet before reverse NAT:
203.0.113.20:443 -> 198.51.100.10:53001

After reverse NAT:
203.0.113.20:443 -> 172.20.0.2:43120
```

Once the destination address is restored, the host looks up the route back to the bridge subnet, sends the frame to the bridge, across the veth, and to `eth0` inside the network namespace. The container's TCP/IP stack delivers the data to the open socket.

If conntrack loses state, NAT rules do not match, or a firewall blocks the return packet, the connection may time out even though outbound packets reached the destination server. Therefore, when investigating, examine both directions rather than checking only the initial SYN or request packet.

## 7. NAT, Conntrack, and Firewall on the Host

These components play distinct roles:

- **Routing:** Decides which interface/gateway an IP packet should use.
- **SNAT/MASQUERADE:** Replaces the source address so external networks can send replies back to the host.
- **DNAT:** Replaces the destination address, commonly used to forward published host ports to a container's IP/port.
- **Connection tracking (conntrack):** Tracks flow state and stores the information needed to process packets belonging to the same connection, including reverse NAT.
- **Firewall:** Allows or blocks packets based on address, port, interface, connection state, and other policies.

Docker Engine on Linux can set up rules via an iptables or nftables backend depending on version and configuration. Some systems use an iptables frontend whose actual rules are implemented via an nftables compatibility layer. Do not assume every host shares the same chain names or rule ordering.

Inspect rules on the host:

```bash
sudo iptables -t nat -S
sudo iptables -S FORWARD
sudo nft list ruleset
```

These commands may require root privileges and the corresponding tools to be installed. Do not directly edit or delete rules managed by Docker without understanding dependencies; doing so can break connectivity for multiple containers.

## 8. Inbound Packet Flow Through Port Publishing

When running:

```bash
docker run -d \
  --name web \
  -p 8080:80 \
  nginx:alpine
```

Docker publishes host port `8080` to container port `80`. With a bridge network on Linux, this is typically implemented using DNAT rules, optionally combined with a userland proxy depending on configuration.

```mermaid
flowchart LR
    A[External client] --> B[Host NIC:8080]
    B --> C[Firewall / DNAT]
    C --> D[Host routing]
    D --> E[Bridge]
    E --> F[Veth peer]
    F --> G[Container eth0:80]
    G --> H[Nginx socket]
```

Basic flow:

1. The client sends packets to the host address and port `8080`.
2. The host receives the packet on a network interface.
3. The port-publishing rule or proxy forwards traffic to the container IP and port `80`.
4. The kernel routes the packet to the bridge, veth, and container `eth0` interface.
5. Nginx's socket accepts the connection if the process is listening on the appropriate address.
6. Response packets travel back through the host; conntrack performs reverse translation when needed.

If published only on loopback:

```bash
docker run -d -p 127.0.0.1:8080:80 nginx:alpine
```

then the port is bound only on the host loopback according to the corresponding Docker configuration. This is suitable for local labs and restricts access from other machines. Using `-p 8080:80` typically publishes the port on broader host addresses; review firewall and access scope accordingly.

### `EXPOSE` Does Not Replace Port Publishing

The `EXPOSE 80` instruction in a Dockerfile is metadata describing the port an application intends to use. It does not create DNAT rules and does not open a host port. To access from the host, `-p`/`--publish` or Compose `ports` is required. Containers on the same network can connect directly to the container port via IP or service DNS without publishing to the host.

## 9. DNS in the Connection Path

Before an application connects to a hostname such as `api.example.com`, it must resolve the name to an IP address. DNS is a supporting step before application packets reach the destination; it has its own socket and packet flow.

On a user-defined bridge network managed by Docker, containers typically use Docker's embedded DNS resolver at `127.0.0.11`. This resolver can resolve container/service names on the same network and forward external queries to configured DNS servers.

Check the resolver inside a container:

```bash
cat /etc/resolv.conf
getent hosts api.example.com
```

If `getent` or `nslookup` is not present in the image, use a diagnostic container on the same network. Note that `127.0.0.11` is Docker's internal resolver address in certain network modes; it is neither the bridge gateway nor an Internet DNS server address.

A connection can fail at the DNS step even when IP routing works. To distinguish them, try connecting to a known destination IP in a controlled environment and compare with connecting by hostname. Do not hardcode the IP of a dynamic service instead of using DNS service discovery.

## 10. Differences Between Bridge, Host, and Other Network Models

The packet path depends on the network driver:

| Network mode/driver | Packet path characteristics | Notes |
| --- | --- | --- |
| Bridge | Container namespace → veth → host bridge → routing/NAT | Common model on Linux for standalone containers |
| Host | Container shares the host's network namespace | No separate veth/bridge for the container; ports shared with host |
| None | No network interfaces configured beyond loopback | Application has no external network path unless configured separately |
| Overlay | Connects containers across a virtual network spanning multiple hosts | Involves encapsulation and a control plane depending on implementation |
| Rootless bridge/user-mode | May use user-space networking such as slirp4netns or pasta | Packet path and NAT differ from traditional rootful bridge |

With `--network host` on Linux, the container shares the host's network namespace, so there is no path through a separate veth and bridge. Application ports bind directly on the host and can conflict with other processes. On Docker Desktop, host networking has limitations and behavior depends on version; native Linux behavior should not be generalized to every platform.

On macOS and Windows, Docker Desktop typically runs Docker Engine inside a Linux VM. Packets may pass through an additional virtualization and NAT layer between the VM and the host. Thus, the Linux native diagram describes the path inside the VM, while the path out to the development machine's physical network includes an extra layer from the Desktop platform.

## 11. Observing Each Hop of the Packet Path

Effective diagnosis requires observing from inside the container outward, then checking the return path.

### Identify the Container's Networks and Addresses

```bash
docker network ls
docker network inspect app-net
docker inspect web --format '{{json .NetworkSettings.Networks}}'
```

These commands show which networks the container belongs to, assigned IPs, and gateways. With multiple networks, a container may have multiple interfaces and routes; identify the correct interface used for the destination being tested.

### Check Routes and Sockets Inside the Container

```bash
docker exec web ip address
docker exec web ip route
docker exec web ss -lntup
```

If the image lacks these tools, use `nsenter` from the host or a diagnostic container attached to the corresponding network.

### Check Bridges and Routes on the Host

```bash
ip -br address
bridge link
ip route
ip route get 203.0.113.20
```

`ip route get` shows which route and interface the host kernel will choose for the illustrative destination. If the result goes through an unexpected interface, review routing policies, VPNs, specific routes, and metrics.

### Capture Packets with tcpdump

On the host, you can capture packets on the bridge, veth, or uplink:

```bash
sudo tcpdump -ni br-app host 203.0.113.20
sudo tcpdump -ni <veth-interface> host 203.0.113.20
sudo tcpdump -ni <uplink-interface> host 203.0.113.20
```

Replace the interface names with actual values obtained from `ip link` and `bridge link`. Observing the same connection at different points helps pinpoint where packets stop. On the uplink after SNAT, the source address may be the host IP; on the bridge/veth, the source address is usually still the container IP.

Inside a container or network namespace, if privileges and tools are available:

```bash
sudo nsenter -t <container-pid> -n tcpdump -ni eth0 host 203.0.113.20
```

Captures may contain IP addresses, hostnames, and sensitive data. Only capture packets within authorized scope, limit duration, and protect capture files.

### Inspect Conntrack

On a Linux host with the `conntrack` tool:

```bash
sudo conntrack -L
sudo conntrack -L -p tcp
```

You can filter by address or port depending on tool version. The conntrack table helps verify whether a connection is tracked by the kernel and inspect pre-/post-NAT tuples. Do not flush the entire conntrack table to attempt fixing a single connection on a host running live workloads.

## 12. Checkpoint-by-Checkpoint Diagnostic Workflow

When an application inside a container cannot reach external networks, check in order:

1. **Application:** Confirm the process is running, target hostname/port are correct, and sockets are not misconfigured.
2. **DNS:** Resolve hostname to IP; compare DNS queries against connecting to a known IP.
3. **Namespace:** Check `ip address`, `ip route`, `eth0` state, and the default gateway.
4. **Veth/bridge:** Confirm the veth pair exists, the host-side veth belongs to the right bridge, and the bridge is up.
5. **Host forwarding:** Check routes, `ip_forward`, and firewall FORWARD rules.
6. **NAT/conntrack:** Confirm masquerade/SNAT rules or direct routing; inspect connection state.
7. **Uplink/router:** Verify the host has an active route and external gateway, and upstream firewalls are not blocking.
8. **Return path:** Use tcpdump on the uplink and bridge to determine whether replies return to the host and are delivered to the container.

| Symptom | Possible point of failure | Next check |
| --- | --- | --- |
| Cannot resolve hostname, but IP is reachable | DNS resolver or upstream DNS | `/etc/resolv.conf`, DNS query, network DNS policy |
| Container has no default route | Network namespace configuration | `ip route`, network inspect |
| Packets appear on eth0 but not on bridge | Veth, link state, or bridge attachment | `ip link`, `bridge link`, tcpdump on both ends |
| Packets seen on bridge but do not leave uplink | Host route, forwarding, or firewall | `ip route get`, `ip_forward`, FORWARD rules |
| Packets leave uplink with container source IP but no return route | Missing NAT or external network lacks route to subnet | NAT rules, router routes, network policy |
| Request goes out but no response returns | Upstream firewall, asymmetric routing, or unresponsive target | Uplink capture, check gateway and remote endpoint |
| Response reaches uplink but not container | Conntrack/reverse NAT, firewall, or route back to bridge | Conntrack table, NAT rules, bridge capture |
| Published port unreachable | Bind address, DNAT/proxy, firewall, or app only binds loopback | `docker port`, container sockets, host firewall |

## 13. Practical Example: Observing Outbound and Inbound Traffic

Create a custom bridge network:

```bash
docker network create app-net
```

Run a web container with port 80 published on host loopback:

```bash
docker run -d \
  --name web \
  --network app-net \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
```

Run a client container on the same network:

```bash
docker run --rm -it \
  --network app-net \
  alpine:3.20 sh
```

Inside the client container, inspect interfaces and routes:

```sh
ip address
ip route
```

If the Alpine image does not have `curl` installed, you can install it in the lab container or use `wget`:

```sh
wget -qO- http://web:80
```

The name `web` is resolved via the user-defined bridge's internal DNS. This connection travels directly over the internal network between containers; no host port publishing is needed for the client container to reach the web service.

From the host, test port publishing:

```bash
curl -i http://127.0.0.1:8080/
docker port web
docker inspect web --format '{{json .NetworkSettings.Ports}}'
```

Observe the network on the host:

```bash
docker network inspect app-net
ip -br link
bridge link
```

To observe outbound traffic, run a command from the client container connecting to an authorized test endpoint while capturing packets on the bridge and uplink. Compare source addresses before and after NAT. Do not send test traffic to systems outside lab scope.

Clean up the environment:

```bash
docker rm -f web
docker network rm app-net
```

## 14. Factors That Can Alter the Packet Path

The basic bridge diagram is useful for learning, but real environments can add or alter multiple layers:

- **Host firewall:** nftables, iptables, firewalld, or security policies may add filtering, NAT, and forwarding rules.
- **VPN:** Routes or policy routing may send container traffic through a VPN interface instead of the default uplink.
- **Proxy:** Applications may connect to an HTTP/SOCKS proxy rather than opening a direct connection to the target server.
- **Rootless networking:** A user-space network stack or helpers like slirp4netns/pasta can change NAT placement and port publishing behavior.
- **Docker Desktop:** Packets pass through a Linux VM and the desktop platform's networking layer.
- **Overlay networks:** Packets may be encapsulated via VXLAN or an equivalent mechanism across hosts.
- **IPv6:** May use IPv6 routing, NAT66, or separate policies; IPv4 rules do not apply identically by default.
- **Service mesh/eBPF:** Sidecar proxies, policy engines, or eBPF datapaths may intercept flows before packets reach a physical interface.

When an actual topology differs from the basic model, identify the network driver, runtime, firewall backend, and additional network layers before drawing conclusions.

## 15. Common Misconceptions

**“A container has a private IP, so it automatically reaches the Internet.”** A private IP is only part of the configuration. Routes, host forwarding, firewalls, and appropriate NAT or return routing are also required.

**“Veth performs NAT for the container.”** Veth only connects two virtual Ethernet interfaces. NAT is performed by kernel/host rules or another network component.

**“A bridge automatically routes all packets to the Internet.”** A bridge forwards Layer 2 frames between ports. The host kernel must perform Layer 3 routing for packets to reach external networks.

**“`localhost` inside a container is the host's localhost.”** Each network namespace has its own loopback. A container only accesses `127.0.0.1` in its own namespace, except when sharing a network namespace.

**“`EXPOSE` opens ports on the host.”** `EXPOSE` is image metadata. Port publishing with `-p` or Compose `ports` is required to forward from the host.

**“Publishing a port guarantees the application will receive connections.”** The application must listen on the right port and address inside the container; firewalls, DNAT/proxy, and routes must also permit traffic.

**“If outbound packets leave the host, the connection is guaranteed to succeed.”** Return packets can be blocked or lack a return route. Both directions and conntrack state must be checked.

## Conclusion

In Linux bridge networking, packets from an application travel through the socket and container network namespace, out `eth0`, across the veth peer and bridge on the host, and are routed by the kernel to the external network. The host may apply firewall rules and SNAT/MASQUERADE; conntrack maintains state to reverse-translate return packets back to the container's IP/port. For published ports, inbound traffic is typically DNATed or proxied from the host port to the container IP/port.

To diagnose issues, trace each hop: socket and DNS, namespace addresses/routes, veth and bridge, host forwarding and firewall, NAT/conntrack, uplink, and the return path. Always identify the network driver and execution platform because host mode, rootless, overlay, Docker Desktop, or IPv6 can create different packet paths. Understanding these forwarding points lets operators isolate container network issues using evidence from routes, interfaces, rules, and packet captures rather than relying solely on application timeout messages.
