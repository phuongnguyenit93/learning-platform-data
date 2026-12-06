# Container Networking, DNS, and Service Publishing

## IP Addresses, Routes, and NAT in Basic Bridge Networking

Bridge networking is a common network type for connecting containers on the same Docker host. Each container participating in a bridge network typically gets its own network interface and IP address within a subnet. The container's default gateway points to the bridge on the host; the host routes between networks and usually uses NAT to allow containers to reach external networks. When incoming connections from outside need to reach a service inside a container, Docker can create port-forwarding rules (port publishing), typically based on DNAT.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. Understanding IP addresses, routes, and NAT helps trace packet paths, troubleshoot connectivity between containers or to external endpoints, and publish services with the appropriate scope.

### 1. How Does a Bridge Network Create Connectivity?

On Linux, the Docker bridge driver creates a virtual Layer 2 network on the host. Each container connects to the bridge via a virtual Ethernet (veth) pair: one end resides inside the container's network namespace, and the other resides on the host and is attached to the bridge. Inside the container, the interface is usually named `eth0`; on the host, the veth end has a kernel/runtime-generated name.

Conceptual diagram:

```mermaid
flowchart TB
    subgraph C1[Container A network namespace]
      A[eth0: 172.20.0.2]
    end
    subgraph C2[Container B network namespace]
      B[eth0: 172.20.0.3]
    end
    VA[veth peer A] --- BR[Linux bridge br-app\nGateway 172.20.0.1]
    VB[veth peer B] --- BR
    A --- VA
    B --- VB
    BR --> RT[Host routing table]
    RT --> NAT[Firewall / NAT rules]
    NAT --> EXT[External network]
```

The bridge connects the veth peers on the same virtual network. Containers can communicate with other containers on the same bridge using internal IPs; outbound traffic passes through the gateway and the host's routing table. Whether one container can reach another container's service also depends on firewalls, network configuration, listening ports, and application policies.

Docker typically creates a default bridge named `bridge` with a host interface commonly named `docker0`. When creating a user-defined bridge, Docker creates a separate bridge, usually named `br-...`. Actual interface names can vary by configuration and version; inspect with `docker network inspect` and `ip link` rather than assuming names.

### 2. Container IP Addresses and Subnets

When a container joins a bridge network, Docker IPAM (IP Address Management) assigns it an IP address within the network's subnet. The subnet defines the address range; the netmask/prefix indicates the network and host portions. For example:

```text
Network subnet: 172.20.0.0/24
Gateway:        172.20.0.1
Container A:    172.20.0.2
Container B:    172.20.0.3
Broadcast:      172.20.0.255
```

This is an illustrative example. Docker does not guarantee that every bridge network uses `172.20.0.0/24`; the actual subnet is allocated according to daemon, network, or IPAM configuration. The default bridge usually has its own default range, though it can be changed.

Inspect a container's addresses:

```bash
docker inspect \
  --format '{{json .NetworkSettings.Networks}}' \
  app-a

docker exec app-a ip addr show
docker exec app-a ip route
```

`docker inspect` displays IPAM details, the gateway, and addresses attached to the container. `ip addr` shows interfaces and addresses inside the container's network namespace; `ip route` shows the routes the kernel uses to forward packets.

A container can connect to multiple networks and therefore have multiple interfaces, IP addresses, and routes. In that case, check specific routes and priorities rather than assuming there is only one `eth0` or one gateway.

### 3. Default Bridge vs. User-Defined Bridge

Docker provides a pre-created default bridge, but for multi-container applications a user-defined bridge should be preferred.

| Feature | Default bridge (`bridge`) | User-defined bridge |
|---|---|---|
| Network creation | Pre-created by Docker | Created by operator via `docker network create` |
| DNS by container name | No automatic container-name DNS like user-defined bridges; legacy `--link` or IPs may be needed | Embedded DNS for participating containers using names/aliases |
| Configuration | Less flexible configuration scope | Custom subnet, gateway, IP range, driver options, and attach/detach |
| Application isolation | Unrelated containers may share the default bridge | Networks can be separated by application or trust zone |
| Container connectivity | Containers on the same bridge can communicate per firewall config | Containers on the same user-defined bridge can communicate and resolve internal DNS |

Create a user-defined bridge:

```bash
docker network create \
  --driver bridge \
  --subnet 172.20.0.0/24 \
  --gateway 172.20.0.1 \
  app-net
```

Run two containers on the network:

```bash
docker run -d --name app-a --network app-net nginx:alpine
docker run -d --name app-b --network app-net alpine sleep 3600

docker network inspect app-net
docker exec app-b ping -c 2 app-a
```

On a user-defined bridge, Docker provides embedded DNS so `app-b` resolves the name `app-a` to its IP address on that network. `ping` only checks ICMP reachability; real applications also need verification of the correct TCP/UDP port and protocol.

### 4. Static IPs and IPAM Management

Normally, let Docker allocate IPs automatically from IPAM. If there is a specific requirement such as legacy integration or fixed-address firewall rules, you can assign a static IP on a user-defined network:

```bash
docker run -d \
  --name app-a \
  --network app-net \
  --ip 172.20.0.10 \
  nginx:alpine
```

The address is only valid if it belongs to the network's subnet, has not been allocated to another container, and is allowed by IPAM. If using `--ip-range` to restrict the dynamic allocation pool, choose static IPs consistent with pool management and avoid collisions.

Example creating a network with a dedicated dynamic IP range:

```bash
docker network create \
  --driver bridge \
  --subnet 172.21.0.0/24 \
  --ip-range 172.21.0.128/25 \
  --gateway 172.21.0.1 \
  app-net-2
```

Addresses in `172.21.0.128/25` are reserved for dynamic allocation per the IPAM configuration; the remainder can be used for planned administrative purposes. Check `docker network inspect app-net-2` to confirm the actual configuration.

Static IPs inside a bridge network are not public addresses and generally should not be hardcoded into application configuration. Using DNS/service names on a user-defined network lets containers stay connected when IPs are reallocated after recreation. If a system needs stable identification, prefer service discovery over relying on internal IP addresses.

### 5. Routes in the Container's Network Namespace

Routing determines which packets go directly to a network and which go through a gateway. A simple container on a bridge typically has:

- A route to the local subnet, such as `172.20.0.0/24 dev eth0`.
- A default route through the bridge gateway, such as `default via 172.20.0.1 dev eth0`.

Check:

```bash
docker exec app-a ip route
```

Illustrative sample output:

```text
default via 172.20.0.1 dev eth0
172.20.0.0/24 dev eth0 proto kernel scope link src 172.20.0.10
```

When the container sends a packet to an address within the local subnet, the kernel sends it directly via `eth0` and the bridge delivers the frame to the corresponding veth peer. When sending to an address outside the subnet, the kernel uses the default route to forward the packet to gateway `172.20.0.1`.

A container's routing table differs from the host's routing table. Because the container has its own network namespace, running `ip route` inside the container displays that namespace's routing table. The host has its own routing table for forwarding packets between the bridge and physical interfaces or other networks.

### 6. Packet Path from Container to the Internet

In a typical bridge configuration, containers use private IP addresses within the bridge subnet. These addresses are generally not directly routable by external routers. For containers to access the Internet, the Docker host must enable IP forwarding and apply NAT masquerading to outbound traffic.

General path:

1. The application inside the container creates an IP packet with the container's IP as the source, e.g., `172.20.0.10`.
2. The container kernel sees the destination is outside the local subnet and sends the packet to default gateway `172.20.0.1`.
3. The packet passes through the veth peer and bridge on the host.
4. Host routing determines the outgoing interface based on its routing table.
5. Firewall/NAT rules typically perform SNAT or MASQUERADE, replacing the source IP with the appropriate address of the host/outgoing interface.
6. The external router receives a packet with a routable source IP and forwards it to the Internet.
7. Return packets come back to the host; conntrack uses NAT state to map the destination back to the container's original IP/port.

```mermaid
flowchart LR
    C[Container\n172.20.0.10] --> V[veth]
    V --> B[Bridge\n172.20.0.1]
    B --> R[Host routing]
    R --> N[SNAT / MASQUERADE]
    N --> H[Host egress IP]
    H --> I[Router / Internet]
    I --> H
    H --> CT[Conntrack reverse NAT]
    CT --> C
```

NAT is not routing. Routing selects the path; NAT modifies addresses or ports in packet headers according to rules. The two functions commonly work together so containers can communicate with external networks.

### 7. IP Forwarding on the Docker Host

For the host to forward packets from a bridge to another interface, IPv4 forwarding must be enabled. Docker usually configures forwarding when needed, though exact behavior depends on the daemon, firewall backend, and startup options.

Check on a Linux host:

```bash
sysctl net.ipv4.ip_forward
```

A value of `1` means IPv4 forwarding is enabled; `0` means disabled. You can enable it temporarily for testing:

```bash
sudo sysctl -w net.ipv4.ip_forward=1
```

For persistent configuration, manage the value via the operating system's sysctl files and server configuration processes. Do not arbitrarily change forwarding on a production host without assessing the impact on other networks.

IPv6 forwarding is a separate setting. If deploying IPv6 for a bridge network, configure IPv6 addresses, routes, forwarding, and firewalls accordingly; do not assume IPv6 works simply because IPv4 NAT works.

### 8. NAT Masquerading for Outbound Connections

MASQUERADE is a form of SNAT commonly used when the egress IP address can change. For bridge containers, Docker can create NAT rules to replace a container's private source IP with the host's IP when packets leave the host via an external interface.

Illustrative example of checking iptables rules:

```bash
iptables -t nat -S POSTROUTING
```

You may see rules related to the bridge subnet and the `MASQUERADE` target, but actual chain names, rules, and ordering depend on Docker version, firewall backend, and host configuration. Do not copy a sample rule and apply it directly in production without understanding the entire firewall policy.

MASQUERADE is typically needed when containers use private subnets and the host acts as an outbound gateway. If the underlying network already has static routes to the container subnet and preserving the original source IP is desired, an architecture can use routing instead of masquerading, provided routers, host forwarding, and firewalls are configured appropriately.

### 9. Port Publishing and DNAT for Inbound Connections

Containers on a bridge have private IPs. External machines usually cannot reach those IPs directly. `-p` or `--publish` creates a mapping from a host port to a container port; Docker configures packet forwarding to the corresponding container.

Example:

```bash
docker run -d \
  --name web \
  --network app-net \
  -p 8080:80 \
  nginx:alpine
```

Meaning:

- The host accepts connections on port `8080`.
- Docker forwards connections to port `80` of container `web`.
- The application inside the container must actually listen on port `80` and on an appropriate address (usually `0.0.0.0` inside the container).

General inbound flow:

```mermaid
flowchart LR
    X[External client\nHost-IP:8080] --> F[Host firewall / DNAT]
    F --> B[Bridge network]
    B --> C[Container-IP:80]
```

DNAT changes the destination IP/port from the host address to the container IP/port. When replies return, conntrack applies reverse translation so that from the client's perspective the connection appears to communicate with the called host endpoint.

Port publishing differs from `EXPOSE` in a Dockerfile. `EXPOSE` is metadata describing the port the application expects to use; it does not open a port on the host on its own. To publish a port on the host, configure `-p`, Compose `ports`, or an equivalent publishing mechanism.

### 10. Binding to a Specific Host Address When Publishing Ports

If a service should only be reachable from the local host, bind it to loopback:

```bash
docker run -d \
  --name admin-ui \
  -p 127.0.0.1:8081:80 \
  nginx:alpine
```

Here the host publishes port `8081` on `127.0.0.1`; other machines on the network cannot connect directly to the host's LAN address through this mapping. If you use:

```bash
docker run -d -p 8080:80 nginx:alpine
```

Docker typically publishes on all applicable host addresses, depending on configuration and version. This can make the service reachable from other network interfaces if the firewall permits it. Therefore, explicitly choose the bind address and firewall policy.

Check mappings:

```bash
docker port web
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

### 11. Communication Between Containers on the Same Bridge vs. Different Bridges

Containers on the same user-defined bridge can communicate directly via internal IPs or Docker DNS names/aliases. This connection normally does not require publishing ports to the host.

Example:

```bash
docker network create app-net
docker run -d --name api --network app-net my-api:1.0
docker run -d --name db --network app-net postgres:16
```

The application in `api` can connect to `db:5432` if the database listens on that port and credentials/configuration are valid. `-p 5432:5432` is not needed if only containers on the same network access the database.

Two containers on two different bridge networks are normally isolated at the network layer according to Docker's rules. If communication is needed, you can attach one container to both networks or design an intermediate gateway/service:

```bash
docker network create frontend-net
docker network create backend-net

docker network connect frontend-net api
docker network connect backend-net api
```

Container `api` has two interfaces/addresses, one on each network. Inspect routes, DNS, and firewall policies when a container joins multiple networks; attaching to multiple networks also expands the container's reachability scope.

### 12. Subnet Overlap and Route Conflicts

Bridge subnets must avoid overlapping with LANs, VPNs, cloud VPCs, or other Docker network subnets. If two networks have overlapping CIDRs, the host or container may choose an unintended route, causing traffic meant for a VPN/LAN address to be routed into the bridge instead.

Before creating a static subnet, inspect existing routes on the host:

```bash
ip route
ip route get 10.20.30.40
docker network ls
docker network inspect bridge
```

Choose private IP ranges according to your organization's addressing plan. Do not blindly adopt a common subnet without checking VPN or cloud networks. In multi-host Docker environments, manage CIDRs centrally to avoid overlap across site-to-site connections or overlay networks.

If a network's subnet needs to be changed, you generally must create a new network and reconnect containers; IPAM changes should not be made by directly editing the Docker daemon's internal state.

### 13. Inspecting Packet Paths When Troubleshooting

A layered inspection workflow helps isolate the point of failure:

1. **Inside the container:** Check interfaces, IPs, routes, and DNS.
2. **On the bridge:** Check that the bridge exists, veth is UP, and the container is attached to the right network.
3. **On the host:** Check routes, IP forwarding, and firewall policy.
4. **NAT:** Check SNAT/MASQUERADE rules for outbound traffic or DNAT for published ports.
5. **Application:** Confirm the process is listening on the right port and bound to the right address.
6. **Return path:** Check whether routes/conntrack and firewalls permit return packets.

Inspection commands:

```bash
# Docker network and IPAM
docker network inspect app-net

# Interfaces and routes inside container
docker exec app-a ip addr
docker exec app-a ip route

# Interfaces and routes on host
ip link
ip addr
ip route

# Forwarding status
sysctl net.ipv4.ip_forward

# NAT rules (if host uses iptables compatibility)
iptables -t nat -S

# Port mappings
docker port web
```

If the image lacks `ip`, `ping`, `curl`, or `ss`, you can use a diagnostic utility container attached to the same network or use tools on the host. Avoid installing debugging tools into production images for one-off troubleshooting.

### 14. Firewalls and NAT Rule Management

Docker can automatically manage firewall rules to isolate bridge networks, enable forwarding, and configure NAT/port publishing. Depending on the OS and configuration, Docker may interact with an iptables or nftables backend. Generated rules have specific ordering and chains; manual rules placed in the wrong position can be bypassed or break connectivity.

Operational principles:

- Do not flush all firewall rules while Docker is managing networks.
- Do not directly edit Docker's internal chains without understanding the impact and persistence behavior.
- Use supported daemon/firewall configurations to control bridge, forwarding, and masquerading behavior.
- Place host policy filtering rules in the proper hook/chain and test both inbound and outbound directions.
- Be aware of differences between the iptables compatibility command and the actual nftables backend.
- Never disable the firewall just to make container connectivity work.

Docker provides options such as `--iptables` or `--ip-masq` in certain daemon/bridge configurations; changing them can stop port publishing or outbound NAT from working as expected by default. Consult documentation for your exact engine version and check the firewall backend before making changes.

### 15. IPv6 in Bridge Networks

IPv6 can be enabled for Docker networks if the daemon and host are configured accordingly. A bridge with IPv6 needs an IPv6 prefix, gateway, forwarding, and corresponding IPv6 firewall rules. NAT handling differs as well: IPv6 environments generally prefer end-to-end routing, and NAT66 is not always recommended.

Example creating a bridge with IPv6 (requires daemon/host IPv6 support):

```bash
docker network create \
  --driver bridge \
  --ipv6 \
  --subnet fd00:20::/64 \
  app-ipv6
```

Prefix `fd00:20::/64` is an example ULA for internal networks, not an Internet-routable IPv6 address. For containers to reach the Internet over IPv6, the host needs IPv6 routing, an appropriate prefix, and permitting firewall rules. Do not assume IPv4 NAT automatically provides IPv6 connectivity.

### 16. Practical Example: Bridge, Routes, and Port Publishing

The following experiment creates a custom user-defined bridge, runs a web container, and runs a client container to verify communication:

```bash
# Create a custom bridge network
docker network create \
  --driver bridge \
  --subnet 172.22.0.0/24 \
  --gateway 172.22.0.1 \
  lab-net

# Run web, publishing host port 8088 to container port 80
docker run -d \
  --name lab-web \
  --network lab-net \
  -p 127.0.0.1:8088:80 \
  nginx:alpine

# Run client on the same bridge network
docker run --rm \
  --network lab-net \
  curlimages/curl:latest \
  -I http://lab-web:80

# Verify mapping from the host
curl -I http://127.0.0.1:8088

# View IPAM, gateway, and container endpoints
docker network inspect lab-net

# Clean up experiment resources
docker rm -f lab-web
docker network rm lab-net
```

Expected results:

- `lab-web` receives an IP in subnet `172.22.0.0/24` and a default route via gateway `172.22.0.1`.
- The curl container resolves `lab-web` via the user-defined bridge's internal DNS and connects to port 80.
- The host reaches the web server via loopback port `8088`; this mapping does not bind directly to all host interfaces.
- The client container does not need a published port to connect to the web container on the same network.

To inspect routes inside the container, use a diagnostic image with `iproute2` or install tools in a temporary container. Cleanup commands should only be run after confirming the network and container belong to the experiment.

### 17. Common Errors

| Symptom | Possible cause | What to check |
|---|---|---|
| Container cannot reach the Internet | Wrong default route, forwarding disabled, missing MASQUERADE, or firewall blocking | Check `ip route`, `ip_forward`, NAT rules, and egress firewall |
| Two containers on the same bridge cannot connect | Different networks, app not listening, firewall, or wrong port | Check `docker network inspect`, DNS, sockets, and app ports |
| Container cannot resolve another container's name | Using default bridge or containers not on the same user-defined network | Create a user-defined bridge and attach both containers |
| Host can reach service, other machines cannot | Port bound only to loopback or host firewall blocking | Check `docker port`, bind address, and firewall |
| Port published, but connection refused | App not listening or listening on `127.0.0.1` inside container | Verify process binds `0.0.0.0`/proper interface and target port |
| Route to VPN/LAN goes to wrong place | Docker subnet overlaps external routes | Run `ip route get`, change CIDR, and recreate the network |
| Container IP changes after recreate | IP allocated dynamically by IPAM | Use DNS/service name or deliberate IPAM configuration |
| NAT stops working after firewall edits | Docker rules deleted, misordered, or different backend | Check firewall backend and restore supported configuration |
| IPv4 works, IPv6 does not | Daemon/network/forwarding/firewall not configured for IPv6 | Check IPv6 prefixes, routes, and policies separately |

### 18. Bridge Network Design Principles

- Use a user-defined bridge for groups of containers belonging to the same application to get internal DNS and clear network boundaries.
- Choose subnets that do not overlap with LANs, VPNs, VPCs, or other Docker networks.
- Let IPAM assign dynamic IPs if applications can use DNS/service names; assign static IPs only when explicitly required.
- Understand that a container's default route points to the bridge gateway and host routes determine the outbound path.
- Distinguish routing from NAT: routing chooses the path, SNAT/MASQUERADE changes the source, and DNAT changes the destination.
- Only publish ports that need access from the host or external networks; bind to loopback if the service is solely for the local host.
- Do not use `EXPOSE` as a substitute for port publishing.
- Check IP forwarding, firewalls, and NAT alongside application state.
- Manage IPv6 as a separate configuration; do not assume IPv4 NAT covers IPv6.
- Avoid directly modifying Docker's internal rules or disabling the firewall to fix network errors.

In a bridge network, each container has its own IP address and routes inside its network namespace; the bridge connects containers on the same subnet, while the host acts as the gateway to route traffic outward. NAT masquerading commonly allows containers with private addresses to reach external networks, while DNAT/port publishing forwards connections from a host port to a container service. By understanding every hop across interfaces, veths, bridges, routes, firewalls, and NAT, operators can pinpoint faults accurately and publish services with the intended access scope.
