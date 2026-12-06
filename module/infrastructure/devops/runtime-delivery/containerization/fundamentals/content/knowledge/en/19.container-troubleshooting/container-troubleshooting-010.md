# Host Port Conflicts and Network Address Allocation Errors

In the **Common Container Troubleshooting** chapter, this lesson guides you through identifying and resolving two common networking errors when running containers: host port already in use, and Docker failing to allocate IP addresses for endpoints/containers. Both can surface together yet belong to different layers: port publishing maps host ports to container ports, whereas IPAM manages subnets, gateways, and endpoint addresses on Docker networks.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and distinguish containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Accurately diagnosing port and IPAM issues restores services without unintentionally stopping other workloads or breaking host routing.

## 1. Distinguishing Two Addressing Layers in Docker Networking

When running a container on a bridge network, at least two layers come into play:

- **Address and port inside container/network:** the container receives an IP address on the Docker network, and the app listens on a port inside its network namespace.
- **Address and port on the host:** Docker can publish a host port and forward traffic to the container's IP/port.

Example:

```bash
docker run -d --name orders-api -p 8080:8080 example/orders-api:1.0
```

The application listens on port `8080` inside the container. Docker publishes host port `8080` and forwards traffic to container port `8080`. If host port `8080` is already held by another process or container, creating the port mapping fails even though internal container IPs remain available.

Conversely, Docker can fail to assign an IP to the container if the subnet has exhausted addresses or overlaps another network, even if the intended host port is completely free.

| Symptom | Failing Layer | Example Cause |
|---|---|---|
| `port is already allocated` | Host port publishing | Another container already published the same host IP/port/protocol |
| `bind: address already in use` | Host socket/listener | A host process is already listening on that port |
| `cannot assign requested address` | Host bind address | Specified IP does not exist on the host |
| `Pool overlaps with other one` | Docker IPAM/subnet | New subnet overlaps an existing Docker network subnet |
| `no available IPv4 addresses` | Docker IPAM allocation | Network pool has exhausted usable addresses |
| Invalid static IP | Endpoint/IPAM configuration | IP lies outside subnet, duplicates another address, or network lacks matching IPAM |

```mermaid
flowchart TD
    START["Container fails to start or connect"]
    PORT{"Port publishing error?"}
    IPAM{"Network/IP allocation error?"}
    HOST["Inspect host listeners and Docker port mappings"]
    SUBNET["Inspect Docker networks, subnets, gateways, and IPAM pools"]
    FIXPORT["Pick appropriate host port / bind address"]
    FIXIP["Pick non-overlapping subnet or free IPs"]
    VERIFY["Verify container, routes, and connectivity"]
    START --> PORT
    PORT -->|Yes| HOST --> FIXPORT --> VERIFY
    PORT -->|No| IPAM
    IPAM -->|Yes| SUBNET --> FIXIP --> VERIFY
    IPAM -->|No| VERIFY
```

## 2. Host Ports Are Identified by Address, Port, and Protocol

A host listener is normally identified by the tuple:

- Local IP address bound by the process.
- Port number.
- Transport protocol, typically TCP or UDP.
- OS IPv4/IPv6 socket behavior.

Two services conflict when they attempt to bind the same local address, port, and protocol. A listener bound to `0.0.0.0:8080` claims TCP `8080` across all IPv4 interfaces, generally preventing another service from binding the same port on a specific IPv4 address. TCP and UDP listeners on the same port number can coexist because their protocols differ. IPv4 vs. IPv6 interaction depends on OS and socket configuration.

Common situations:

- A host web server already uses TCP `8080`.
- Another container already published `0.0.0.0:8080`.
- One container published `127.0.0.1:8080`, and another tries to bind the same loopback/port/protocol.
- A process holds a wildcard bind, causing a specific-IP bind on the same port to be rejected.
- Docker Desktop holds or forwards the host port through its Linux VM layer.

Never assume two containers conflict merely because they use the same internal container port. Many containers can listen on `8080` inside their own isolated network namespaces; conflicts happen only when they contend for the same host binding or share host/namespace networking.

## 3. Identifying Port Publishing Errors

Common messages:

```text
Bind for 0.0.0.0:8080 failed: port is already allocated
```

Or:

```text
listen tcp4 0.0.0.0:8080: bind: address already in use
```

These messages indicate Docker could not claim the requested host binding. Find which process or container owns that binding before modifying configuration.

### 3.1. Checking Containers Publishing Ports

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

This lists running containers and their port mappings. Filter a specific container:

```bash
docker port orders-api
docker inspect orders-api --format '{{json .HostConfig.PortBindings}}'
```

`docker port` displays active published host bindings; `HostConfig.PortBindings` shows the mapping configuration Docker received. Distinguish container ports from host ports: `8080->80/tcp` means host port `8080` forwards to container port `80`.

### 3.2. Checking Listeners on Linux

```bash
sudo ss -ltnp
sudo ss -lunp
```

- `-l`: show listening sockets only.
- `-t`: TCP.
- `-u`: UDP.
- `-n`: show numeric ports/IPs instead of service names.
- `-p`: show owning process if permitted.

Check TCP `8080` specifically:

```bash
sudo ss -ltnp 'sport = :8080'
```

You can also use `lsof` if installed:

```bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
sudo lsof -nP -iUDP:8080
```

Not every listener displays process names without elevated privileges. If output is empty, still check Docker mappings, IPv6, and network modes.

### 3.3. Checking Listeners on Windows

In PowerShell:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080
Get-NetUDPEndpoint -LocalPort 8080
```

Retrieve PID and process name:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
  Select-Object LocalAddress,LocalPort,OwningProcess
Get-Process -Id <PID>
```

Or:

```powershell
netstat -ano | findstr :8080
tasklist /FI "PID eq <PID>"
```

On Docker Desktop with WSL2/Hyper-V, ports may be forwarded via Docker Desktop components or the Linux VM. If the listener is unclear on Windows, also inspect container mappings and Docker Desktop/WSL2 state.

### 3.4. Checking on macOS

```bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
sudo lsof -nP -iUDP:8080
```

Docker Desktop runs containers inside a Linux VM, forwarding published ports onto the macOS host. Check both Docker mappings and macOS host processes using the port.

## 4. Resolving Host Port Conflicts

After identifying the port owner, pick the minimal change fitting deployment requirements.

### 4.1. Using a Different Host Port

If the service simply needs another host port, change the host port side:

```bash
docker run -d \
  --name orders-api \
  -p 8081:8080 \
  example/orders-api:1.0
```

Clients connect to host port `8081`; the app inside the container still listens on `8080`. This is typically the fastest way to run multiple similar services on one host.

In Compose:

```yaml
services:
  api:
    image: example/orders-api:1.0
    ports:
      - "8081:8080"
```

### 4.2. Binding to Loopback for Local-Only Access

If the service only serves tools running on the host:

```yaml
services:
  admin:
    image: example/admin-ui:1.0
    ports:
      - "127.0.0.1:8081:8080"
```

Loopback binding restricts access to the host's local IPv4 address. If IPv6 loopback is needed, configure it explicitly and verify with OS socket tools.

### 4.3. Using an Ephemeral Host Port

When no fixed host port is required, let Docker assign an available port:

```bash
docker run -d --name api -p 8080 example/orders-api:1.0
docker port api 8080
```

Docker picks an available host port and maps it to container port `8080`. Use `docker port` to discover the assigned port. This works well for parallel tests and CI, provided callers look up the dynamic port rather than hardcoding one.

In Compose, listing only the container port also requests a dynamic host port:

```yaml
services:
  test-api:
    image: example/orders-api:1.0
    ports:
      - "8080"
```

### 4.4. Do Not Publish Ports If Only Peer Containers Connect

Services on the same user-defined network connect via service name and container port. For instance, an API calls `db:5432`; the database does not need `ports: - "5432:5432"` if no external clients outside the Docker host connect.

```yaml
services:
  api:
    image: example/orders-api:1.0
    networks: [backend]

  db:
    image: postgres:16
    networks: [backend]

networks:
  backend:
```

Omitting host port publishing avoids port conflicts and shrinks the exposed surface area. `expose` is not required for peer containers on the same network to communicate; it primarily documents internal ports in the Compose model and image metadata.

### 4.5. Deliberately Stopping the Conflicting Service

If the existing listener is an obsolete service confirmed unnecessary, stop it via standard management procedures. For containers:

```bash
docker stop old-api
```

For OS services, use the appropriate service manager after verifying the process and impact. Never kill a PID based solely on port number; it might belong to a shared service or critical workload.

Stopped containers normally release their port mappings, yet confirm Docker released the binding and no other process remains listening.

## 5. Less Obvious Causes of Port Conflicts

### 5.1. Wildcard Binds vs. Specific Addresses

A process bound to `0.0.0.0:8080` claims TCP `8080` across all IPv4 interfaces. Another container trying to bind `192.168.1.10:8080` can still fail because the wildcard listener owns that port.

Conversely, if an existing service binds strictly to `127.0.0.1:8080`, another service may succeed in binding a distinct interface IP on certain OS/configurations. Do not rely on assumptions; inspect actual sockets and test carefully.

### 5.2. TCP vs. UDP

Port numbers are not unique across different transport protocols. A DNS server can use both UDP `53` and TCP `53` simultaneously. However, two containers contending for the exact same host IP/port/protocol still conflict.

### 5.3. IPv4 vs. IPv6

An IPv6 socket bound to `::` can accept both IPv6 and IPv4-mapped traffic if dual-stack is enabled (`IPV6_V6ONLY` off). Consequently, a wildcard IPv6 listener can block an IPv4 bind on the same port. Default behavior varies by OS and config.

### 5.4. Host Network Mode

Containers using `network_mode: host` share the host's network namespace on compatible Linux platforms. Apps bind host ports directly; two host-network containers cannot bind the identical socket tuple. In this mode, `-p` port publishing does not behave like bridge mode.

### 5.5. Docker Desktop and Port Forwarding

Docker Desktop runs Linux containers inside a VM/WSL2 while publishing ports onto the Windows/macOS host. Ports can be occupied on the host or fail in Desktop's forwarding layer. Check all of:

- Host listener processes.
- Containers publishing ports.
- Other running Compose projects.
- Docker Desktop/WSL2 VM and port forwarding state.
- VPN or security software affecting routes/forwarding.

## 6. How Docker IPAM Manages Container Addresses

IPAM (IP Address Management) manages subnets and allocates IP addresses for endpoints joining Docker networks. When creating a bridge network, Docker selects a subnet from configured pools; when a container attaches, IPAM assigns an unused address from that pool.

A Docker network can define:

- **Subnet:** the network's IP address block, e.g. `172.30.0.0/24`.
- **Gateway:** the network's gateway IP, typically the host bridge gateway.
- **IP range:** sub-range reserved for dynamic allocation if configured.
- **Auxiliary addresses:** reserved addresses excluded from normal endpoint assignment.
- **Endpoint addresses:** IPs assigned to attached containers/endpoints.

Network example:

```text
Network:   app-backend
Subnet:    172.30.0.0/24
Gateway:   172.30.0.1
IP range:  172.30.0.128/25
Container: 172.30.0.129, 172.30.0.130, ...
```

The IP range is the sub-pool used for dynamic allocation. The subnet defines the overall network range. The gateway and reserved auxiliary addresses are not handed out as normal endpoint IPs.

## 7. Subnet Overlap and Route Conflicts

Docker commonly reports errors like:

```text
Pool overlaps with other one on this address space
```

This appears when creating a Docker network whose subnet overlaps another Docker network's subnet in the same IPAM-managed address space.

Another problem arises when a Docker subnet overlaps a LAN, corporate VPN, or host route. Network creation may succeed depending on the environment, yet routing to that range becomes ambiguous: the host does not know whether to send packets via the Docker bridge or the VPN/LAN. Containers fail to reach external services, or traffic exits the wrong interface.

Example:

- Office LAN uses `10.20.0.0/16`.
- Corporate VPN also routes `10.20.0.0/16`.
- A Docker network is created with `10.20.5.0/24`.

The Docker subnet overlaps the LAN/VPN routes. Containers may route `10.20.5.10` locally into the Docker bridge instead of over the VPN, or vice versa depending on route priority and host behavior.

Before selecting a subnet, check:

- Existing Docker networks.
- Host routing tables.
- LAN, VPN, cloud VPC/VNet, and peered network ranges.
- RFC1918 blocks already allocated by your organization.
- Other Docker hosts if using overlay or cross-host routing.

Never pick a subnet merely because it looks unused on one machine; avoid overlaps across the entire reachable network footprint.

## 8. Inspecting Existing Subnets and Routes

### 8.1. Listing Docker Networks

```bash
docker network ls
```

Inspect a network's configuration:

```bash
docker network inspect bridge
docker network inspect app-backend
```

Check `IPAM.Config` for subnets, gateways, and auxiliary addresses. Check `Containers` to see which endpoints are attached and which IPs were allocated.

Print a concise slice:

```bash
docker network inspect app-backend --format '{{json .IPAM.Config}}'
```

### 8.2. Checking Routes on Linux

```bash
ip addr
ip route
ip route get 10.20.5.10
```

`ip route get` reveals which route and interface the kernel selects for a specific destination. Replace the example IP with the failing destination.

Check IPv6 routes when relevant:

```bash
ip -6 addr
ip -6 route
```

### 8.3. Checking on Windows

```powershell
Get-NetRoute -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv4
route print -4
```

With Docker Desktop/WSL2, routes inside the Linux VM can differ from Windows host routes. When suspecting VPN collisions, inspect routes on both the host and the Linux environment running Docker Engine.

### 8.4. Checking on macOS

```bash
ifconfig
netstat -rn -f inet
netstat -rn -f inet6
```

VPN clients often inject dynamic routes after connecting. Compare routes before and after enabling the VPN to pinpoint overlapping blocks.

## 9. Pool Exhaustion and Invalid IP Allocations

### 9.1. No Available Addresses

If a subnet is small or holds many endpoints, Docker can run out of free addresses. For example, a `/29` has only 8 IPv4 addresses total; after subtracting network, broadcast, gateway, and reserved addresses, far fewer endpoints fit.

Common causes:

- Chosen subnet is too small for the number of containers/endpoints.
- Many containers attach to multiple networks, consuming one IP per network.
- Stale endpoints or other workloads remain attached.
- Dynamic `ip_range` is too narrow.
- Addresses reserved by gateway or `aux_addresses`.

Error messages indicate no available IPv4 addresses or endpoint allocation failure. Run `docker network inspect` to view attached containers and used IPs before changing subnets.

### 9.2. Static IP Outside Subnet

Compose can declare `ipv4_address`:

```yaml
services:
  api:
    image: example/orders-api:1.0
    networks:
      backend:
        ipv4_address: 172.30.0.10

networks:
  backend:
    ipam:
      config:
        - subnet: 172.30.0.0/24
          gateway: 172.30.0.1
```

A static IP must fall within the configured subnet, cannot be the network/broadcast/gateway address, and cannot collide with another endpoint. If the network lacks an explicit matching subnet config, Docker cannot validate and assign the requested static IP.

### 9.3. Two Endpoints Assigned the Same IP

If multiple services declare the same static IP on the same network, the second endpoint fails to receive that address. An IP can belong to only one endpoint per network at a time.

Avoid assigning static IPs to every service merely to skip DNS. Docker user-defined networks support DNS by service name; IPs change when containers are recreated, whereas service names and aliases remain stable.

### 9.4. Gateway Outside Subnet

The gateway must lie inside the declared subnet and not collide with other addresses. If the gateway sits outside the subnet or matches an endpoint/reserved IP, IPAM rejects the configuration or networking breaks.

### 9.5. IP Range and Auxiliary Addresses

When setting `ip_range`, ensure it fits inside `subnet`. `aux_addresses` reserves specific IPs; if too many are reserved or they overlap the gateway/range, the dynamic pool can shrink or fail.

Example:

```yaml
networks:
  backend:
    driver: bridge
    ipam:
      config:
        - subnet: 172.30.0.0/24
          ip_range: 172.30.0.128/25
          gateway: 172.30.0.1
          aux_addresses:
            reserved-monitor: 172.30.0.10
```

`172.30.0.10` is reserved and excluded from normal endpoint assignment. Maintain an inventory of reserved addresses to avoid collisions and pool exhaustion.

## 10. Planning Subnets and Explicit IPAM Configuration

When running multiple projects, VPNs, or Docker hosts, plan address allocations instead of letting every project pick arbitrary subnets.

### 10.1. Choosing Non-Overlapping Ranges

Pick an unused RFC1918 block within your network scope, such as `172.30.0.0/16` or an unallocated slice of `10.0.0.0/8`. These are examples only; cross-check against LAN, VPN, VPC/VNet, and existing Docker networks.

Partition the supernet by project or function:

```text
172.30.10.0/24  -> project orders
172.30.11.0/24  -> project billing
172.30.12.0/24  -> project observability
```

You do not need to use these exact ranges; what matters is having a documented allocation convention so projects never collide.

### 10.2. Creating a Network with Subnet and Gateway

```bash
docker network create \
  --driver bridge \
  --subnet 172.30.10.0/24 \
  --ip-range 172.30.10.128/25 \
  --gateway 172.30.10.1 \
  orders-backend
```

This creates the `orders-backend` bridge network with a `/24` subnet, `.1` gateway, and `/25` dynamic allocation range in the upper half. Run this only after verifying zero overlap with existing routes or Docker networks.

### 10.3. Configuring `default-address-pools`

The Docker daemon can configure default pools used to carve subnets for newly created networks. On Linux, `/etc/docker/daemon.json` may look like:

```json
{
  "default-address-pools": [
    {"base": "172.30.0.0/16", "size": 24},
    {"base": "172.31.0.0/16", "size": 24}
  ]
}
```

`base` is the larger block and `size` is the prefix length carved from it—for instance, `/16` sliced into `/24` subnets. This setting applies to newly created networks; it does not retroactively change existing networks' subnets.

Before editing daemon config:

- Merge with existing JSON keys rather than overwriting blindly.
- Verify `base` blocks do not overlap LAN/VPN/cloud networks.
- Plan network recreation if migrating existing projects.
- Restart the Docker daemon per host procedures and check affected workloads.

On Docker Desktop, daemon config is usually managed through Desktop's UI/settings rather than the native Linux host file. Follow platform-specific guidance.

## 11. Compose IPAM and Static Addresses

Compose example with explicit subnet:

```yaml
services:
  api:
    image: example/orders-api:1.0
    networks:
      backend:
        ipv4_address: 172.30.10.10

  db:
    image: postgres:16
    networks:
      backend:
        ipv4_address: 172.30.10.20

networks:
  backend:
    driver: bridge
    ipam:
      config:
        - subnet: 172.30.10.0/24
          gateway: 172.30.10.1
```

Both static IPs sit inside the subnet without colliding. For most Compose stacks, static IPs are unnecessary; service discovery by service name is more resilient and reduces address conflicts.

If external integration requires static IPs, document reserved addresses in your IPAM plan and avoid overlapping assignments. Consider using `ip_range` to separate the dynamic pool from static ranges, and verify behavior against your Docker Engine and Compose versions.

## 12. DNS and Service Discovery After IP Changes

Containers may receive new IPs after recreation or network reconnection. Applications should avoid hardcoding container IPs when service-name DNS on user-defined networks is available.

For example, the API connects to the database via hostname `db`:

```text
DB_HOST=db
DB_PORT=5432
```

When the database container is replaced, Docker DNS on the user-defined network resolves the service/container name to the current endpoint. Applications still need DNS refresh, reconnect logic, and pool handling when endpoints change.

If a service fails to resolve a name:

1. Check whether both containers share a network.
2. Check aliases/service names via `network inspect`.
3. Check the DNS resolver inside the container.
4. Check whether the app caches DNS lookups too aggressively.
5. Check whether the network was recreated or the endpoint is unattached.

DNS failures do not mean IPAM ran out of addresses; service discovery is a separate layer to diagnose.

## 13. Host Port Conflict Diagnostic Workflow

Follow this order so you never stop the wrong workload:

1. Record host IP, host port, container port, and protocol from `ports` config.
2. Read the exact error from `docker compose up` or `docker run`.
3. List running containers and port mappings using `docker ps`/`docker port`.
4. Check host listener processes using `ss`, `lsof`, or PowerShell networking cmdlets.
5. Identify which process/service owns the port and its purpose.
6. Choose another host port, narrow the bind address, or omit port publishing if only container-to-container traffic is needed.
7. If an obsolete service must be stopped, follow approved administrative procedures.
8. Start the target service and verify mappings with `docker port`.
9. Test connectivity from the intended source: localhost, LAN, or container network.

Never check only `docker ps`, because non-Docker host processes can hold ports too. And never kill a PID before identifying the service and its impact.

## 14. IPAM/Address Allocation Diagnostic Workflow

1. Read the error to classify it: subnet overlap, pool exhaustion, invalid static IP, or gateway issue.
2. List Docker networks with `docker network ls`.
3. Inspect relevant networks and record subnets, gateways, IP ranges, and endpoint IPs.
4. Inspect host routes and interfaces, including VPN/LAN/cloud routes.
5. Cross-check static IPs, gateways, auxiliary addresses, and IP ranges in Compose.
6. Identify stale endpoints or active workloads attached to the network.
7. For subnet overlaps, select a new subnet clear of all relevant routes.
8. For exhausted pools, re-evaluate subnet size, IP range, and endpoint counts; remove networks only after confirming zero dependent workloads.
9. Recreate networks/projects when required, then verify IPs and service DNS names.

Never run `docker network prune` as a reflex. It deletes all networks lacking attached containers at that instant, potentially removing external or staged networks that happen to have zero active endpoints. Inspect and confirm ownership before deleting.

## 15. Examples and Remediation

### 15.1. Two Compose Projects Publishing the Same Host Port

Project A:

```yaml
services:
  api:
    image: example/api-a:1.0
    ports:
      - "8080:8080"
```

Project B:

```yaml
services:
  api:
    image: example/api-b:1.0
    ports:
      - "8080:8080"
```

If both bind the same host IP/protocol, the second project fails reporting the port is already allocated. Update Project B to:

```yaml
ports:
  - "8081:8080"
```

Container port stays `8080`, while host port changes to `8081`.

### 15.2. Two Docker Networks with Overlapping Subnets

Existing network:

```bash
docker network create --subnet 172.30.0.0/24 legacy-net
```

Attempted new network:

```bash
docker network create --subnet 172.30.0.128/25 new-net
```

`172.30.0.128/25` falls inside `172.30.0.0/24`, so IPAM rejects it as overlapping. Choose a distinct block such as `172.30.1.0/24` after verifying host routes and other Docker networks.

### 15.3. Static IP Outside Subnet

If a network has subnet `172.30.10.0/24` yet a service declares `172.31.10.10`, the IP lies outside the subnet and endpoint creation fails. Pick an IP inside the configured subnet, or adjust the IPAM subnet per network plans.

### 15.4. Small Pool Exhausted

A `/29` lab network holds very few usable addresses. As containers or endpoints attach, Docker runs out of IPs. Enlarge the subnet after checking for overlaps, or remove unneeded attachments. Never delete running containers solely to free IPs without knowing which services depend on them.

## 16. Common Errors and Remedies

| Message / Symptom | Possible Cause | Remediation |
|---|---|---|
| `port is already allocated` | Another container published the same host binding | Check `docker ps`, `docker port`; change host port or deliberately stop old service |
| `bind: address already in use` | Host process or another listener holds the socket | Use `ss`/`lsof`/PowerShell to identify PID and owner |
| `cannot assign requested address` | Requested host IP does not exist on host | Check `ip addr`/`Get-NetIPAddress`; pick valid interface IP or loopback |
| Port published, yet remote clients cannot connect | Bound to loopback, firewall, or route block | Check host binding, firewall, and client network path |
| `Pool overlaps with other one on this address space` | New subnet overlaps existing Docker network | Inspect networks, pick a non-overlapping subnet |
| Could not find non-overlapping IPv4 pool | Default address pools exhausted or overlapping existing networks | Audit pools, configure planned `default-address-pools` |
| No available IPv4 addresses | Subnet/IP range too small or exhausted by endpoints | Inspect endpoints, expand subnet/pool, or remove unused attachments |
| Invalid static IP | IP outside subnet, duplicate IP, or missing IPAM config | Compare `ipv4_address` with subnet, gateway, and assigned IPs |
| Container cannot reach LAN/VPN | Docker subnet overlaps LAN/VPN routes or route priority mismatch | Compare host `ip route`/route table with Docker IPAM; pick another subnet |
| Container has IP yet fails service-name DNS | Not on shared network, wrong alias, or DNS cache | Inspect network, check aliases and resolver |
| Failure occurs only on Docker Desktop | Port forwarding/VM/WSL2 or VPN routes differ from native host | Inspect host listeners, Docker Desktop, WSL2, and Linux VM routes |

## 17. Hands-On Lab: Handling Port Conflicts and IPAM Overlaps

Run inside a lab environment using dedicated test address ranges without altering production networks.

### 17.1. Create a Container Claiming a Host Port

```bash
docker run -d --name port-owner -p 127.0.0.1:18080:80 nginx:alpine
docker port port-owner
```

Note the published host IP, port, and protocol.

### 17.2. Attempt to Publish the Same Port

```bash
docker run -d --name port-conflict -p 127.0.0.1:18080:80 nginx:alpine
```

The second command fails as expected because the host binding belongs to the first container. Read the error and confirm with:

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

### 17.3. Resolve Using a Different Host Port

```bash
docker run -d --name port-alternative -p 127.0.0.1:18081:80 nginx:alpine
docker port port-alternative
```

Both containers listen on container port `80` internally while using distinct host ports.

### 17.4. Create an IPAM Network

```bash
docker network create \
  --driver bridge \
  --subnet 172.30.250.0/24 \
  --gateway 172.30.250.1 \
  ipam-lab
```

Use the example range only after confirming it does not overlap your LAN, VPN, or existing Docker networks. Inspect:

```bash
docker network inspect ipam-lab
```

### 17.5. Test Subnet Overlap

```bash
docker network create --driver bridge --subnet 172.30.250.128/25 ipam-overlap-lab
```

IPAM rejects this because the subnet sits inside `172.30.250.0/24`. Record the error message and confirm the first network remains intact.

### 17.6. Clean Up Only Lab Resources

```bash
docker rm -f port-owner port-alternative
docker network rm ipam-lab
```

`port-conflict` was likely never created since the command failed; check container names before deleting if unsure. Remove the lab network only after zero endpoints remain attached.

## 18. Pre-Deployment Checklist

- Specify host IP, host port, container port, and protocol for each port mapping.
- Do not publish ports when only peer containers require access.
- Use distinct host ports or dynamic ports for multiple instances on the same host.
- Bind loopback when a service is meant solely for local host access.
- Inspect host listeners and container mappings before stopping any process.
- Verify subnets, gateways, IP ranges, and auxiliary addresses before creating networks.
- Cross-check Docker subnets against LAN, VPN, cloud VPC/VNet, and relevant routes.
- Minimize static IPs; prefer service DNS names on user-defined networks.
- When static IPs are needed, document and reserve them to avoid collisions.
- Size subnets adequately for expected endpoints and growth.
- Inspect networks before removing or pruning; never delete active networks.
- Verify port mappings, IPs, routes, and DNS after startup.
- On Docker Desktop, also verify host forwarding, Linux VM/WSL2, and VPN routes.

## 19. Conclusion

Host port conflicts occur when Docker cannot claim the requested host IP, port, and protocol combination. Identify the listener or container holding the binding, then switch to another host port, narrow the bind address, or drop port publishing when only internal traffic is needed.

IPAM errors occur when subnets overlap, pools run out of addresses, gateways/static IPs are invalid, or an address is already assigned. Inspect Docker networks, examine host routes, and cross-check LAN/VPN blocks before altering subnets or deleting networks. Separating port publishing from IP allocation, paired with service DNS names and clear IP planning, keeps troubleshooting controlled and protects unrelated workloads.
