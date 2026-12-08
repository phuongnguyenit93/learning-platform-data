# Container Networking, Bridges, Port Forwarding, and Name Resolution

## Networking Is Part of the Container Boundary

Containers package processes and the dependencies needed to run an application. On Linux, containers typically use namespaces to create separate views of processes, mounts, users, and networking; cgroups limit or measure resource usage. Consequently, two containers can run on the same kernel while having different network stacks, interfaces, routes, and socket tables.

Container networking must solve three problems:

1. **Connectivity:** how does a container communicate with other containers, the host, and external networks?
2. **Exposing services:** how is a port inside a container accessed from the host or another machine?
3. **Service discovery:** how does an application learn the address of a database, API, or other service by name?

In this lesson, Docker on Linux is used as a concrete example. The concepts of network namespaces, virtual Ethernet, bridges, routing, and NAT also apply to many other container platforms, though configuration commands, DNS, and firewall integration may differ across Docker Engine, Podman, containerd/CNI, Kubernetes, and Docker Desktop.

## Network Namespaces: Each Container Has Its Own Network View

A Linux network namespace can own its own network interfaces, IP addresses, routing tables, neighbor tables, firewall rules, and sockets. When creating a container with its own network namespace, processes inside the container see that namespace's network stack.

A container typically has a loopback interface `lo` and one or more virtual Ethernet interfaces. The address `127.0.0.1` inside a container points to that container's own network namespace. Therefore, `localhost` inside container A is not `localhost` of container B or of the host.

A network namespace is not a virtual machine with its own kernel. Containers still use the host kernel; the namespace creates an isolated scope of visibility and management for network resources. This keeps containers lightweight, though it also means a bug or misconfiguration at the host kernel/network layer can affect multiple containers.

### Virtual Ethernet (veth) Pairs

A `veth` pair works like a virtual Ethernet cable with two ends. Packets sent into one end appear at the other end. When Docker connects a container to a bridge, one end of the veth pair is placed in the container's network namespace, and the other end sits in the host network namespace and is attached to a Linux bridge.

Illustrative example:

- container `web` has interface `eth0` with address `172.20.0.2`;
- the host-side veth end is attached to bridge `br-app`;
- the bridge has gateway address `172.20.0.1`;
- the default route in the container points to `172.20.0.1`.

~~~mermaid
flowchart LR
    subgraph C["Network namespace: web"]
      A["eth0<br/>172.20.0.2"]
      L["lo<br/>127.0.0.1"]
    end
    V1["veth peer<br/>host side"] --- V2["Linux bridge port"]
    A --- V1
    V2 --- B["br-app<br/>172.20.0.1"]
    B --- R["Host routing / firewall"]
    R --- N["External network"]
~~~

Interface names and IP ranges in the diagram are only examples. Docker may name bridges after network IDs and give veth interfaces non-deterministic names; do not write automation depending on those generated names.

### Linux Bridges Operate Like Layer 2 Switches

A Linux bridge connects multiple interfaces at the Ethernet layer. It learns source MAC addresses, builds a forwarding database, and forwards frames to the appropriate port. If a destination MAC is unknown, the bridge can flood frames within the bridge domain according to Ethernet rules.

When multiple containers join the same user-defined bridge, each container has a veth endpoint attached to the bridge. Containers can exchange frames across that bridge network. If two containers share a subnet, they typically use ARP (IPv4) or Neighbor Discovery (IPv6) to resolve the destination MAC address, and then the bridge forwards the frames.

A bridge does not turn containers into separate machines with their own kernels. It simply provides virtual Ethernet connectivity; the IP stack, TCP/UDP sockets, and firewall policies are still processed by the host kernel across the respective network namespaces.

## Docker Bridge Networks

Bridge is the common network type for containers on a single Linux host. Docker creates a virtual bridge on the host and connects container endpoints to the bridge via veth pairs.

Two cases should be distinguished:

- The **default bridge** is typically pre-created by Docker with the name `bridge` and host interface usually `docker0`.
- A **user-defined bridge** is created by the operator, has its own subnet/gateway configuration, and provides built-in DNS so containers resolve names or aliases on the same network.

User-defined bridges are usually the better choice for multi-container applications on a single host because they provide DNS service discovery and allow separating workload groups into isolated networks.

### Creating and Inspecting a Bridge Network

Create a network:

~~~bash
docker network create app-net
~~~

List networks and inspect details:

~~~bash
docker network ls
docker network inspect app-net
~~~

Run two containers attached to the network:

~~~bash
docker run -d --name api --network app-net nginx:alpine
docker run --rm -it --name debug --network app-net alpine:3.20 sh
~~~

In the `debug` shell, you can check:

~~~sh
ip addr
ip route
getent hosts api
wget -qO- http://api
~~~

The `debug` container can look up `api` by name because both are on the user-defined bridge `app-net` and Docker provides internal DNS for that network. This example assumes the Alpine image includes the utilities used; if tools are missing, install them or use an appropriate debug image.

To connect a running container to a network:

~~~bash
docker network connect app-net existing-container
~~~

To disconnect:

~~~bash
docker network disconnect app-net existing-container
~~~

A container can have multiple network interfaces if connected to multiple networks. In that case, routes and metrics determine the traffic path; do not assume all requests go through the first interface created.

### Default Bridge vs. User-Defined Bridge

| Characteristic | Default bridge | User-defined bridge |
|---|---|---|
| Creation | Pre-created by Docker | Created by operator |
| Container name resolution | No automatic name-based DNS like user-defined bridges; legacy `--link` should not be used in new designs | Built-in DNS by container name and network alias |
| Application isolation | All containers on the default bridge share that connectivity domain | Multiple bridges can be created to separate service groups |
| Configuration | Fewer options attached directly to the default network | Can set subnet, gateway, IP range, MTU, and driver options |
| Recommendation | Compatibility and quick single tests | Better suited for multi-container applications |

Containers on the same bridge can reach ports another application is listening on even if those ports are not published to the host. Port publishing serves access through the host or external networks; it is not required for two containers on the same network to communicate.

### Subnet, Gateway, and Static IPs

When creating a bridge, Docker usually allocates a subnet and gateway automatically. You can specify them explicitly:

~~~bash
docker network create \
  --driver bridge \
  --subnet 172.30.0.0/24 \
  --gateway 172.30.0.1 \
  app-static-net
~~~

If an endpoint needs a fixed address:

~~~bash
docker run -d \
  --name api \
  --network app-static-net \
  --ip 172.30.0.10 \
  nginx:alpine
~~~

A static IP address is only meaningful within that network's subnet and must fall within the allocatable range without colliding with existing addresses. In most applications, prefer DNS names or aliases over hardcoding container IPs, because containers may be recreated and receive different addresses.

Do not pick a subnet that overlaps with LANs, VPNs, or existing routes on the host. If network ranges overlap, traffic may route out the wrong interface or containers may fail to reach destinations. On machines with multiple VPNs or corporate networks, inspect the routing table before creating subnets.

## Packet Paths in a Bridge Network

Understanding packet paths helps pinpoint whether an issue lies in the application, network namespace, bridge, routes, NAT, or firewall. There are three basic flows: container-to-container on the same bridge, container outbound traffic, and external access to a published port.

### Container to Container on the Same Bridge

Suppose `api` has IP `172.20.0.2` and `db` has IP `172.20.0.3` on the same subnet:

1. The application in `api` sends a packet to `172.20.0.3`.
2. The route in the network namespace indicates the destination is in the same subnet, so the container sends a frame to `db`'s MAC address.
3. ARP or Neighbor Discovery resolves the MAC if not cached.
4. The frame traverses `api`'s `eth0`, its veth pair, and the corresponding port on the Linux bridge.
5. The bridge forwards the frame to `db`'s veth; the packet arrives on `eth0` in `db`'s network namespace.
6. `db`'s TCP/UDP stack delivers the data to the listening socket.

This path does not require publishing ports on the host. If connectivity fails, verify both containers are actually on the same network, what IP DNS returns, whether the application listens on the expected interface/port, and whether a firewall blocks traffic.

### Container Outbound Traffic

When a container accesses an IP outside its subnet, it sends packets to the bridge gateway:

1. The container checks its routing table and selects the default gateway, e.g., `172.20.0.1`.
2. The frame traverses the veth pair to the bridge and reaches the gateway interface on the host.
3. The host performs routing and checks firewall/forwarding policies.
4. Docker typically configures source NAT (`SNAT`/`MASQUERADE`) to translate the container's private source IP to the host's IP on the egress interface.
5. The packet leaves over the physical network or VPN per host routes.
6. When replies return, connection tracking identifies the flow and reverses NAT to deliver packets back to the container.

~~~mermaid
flowchart LR
    C["Container<br/>172.20.0.2"] --> V["veth pair"]
    V --> B["Bridge<br/>172.20.0.1"]
    B --> F["Host routing<br/>firewall + conntrack"]
    F --> NAT["SNAT / MASQUERADE"]
    NAT --> E["Host uplink"]
    E --> X["External network"]
~~~

Source NAT lets multiple containers use private addresses while sharing the host's IP for outbound connections. External endpoints typically see connections originating from the host's address rather than directly seeing private container addresses.

### External Access via a Published Port

A container's bridge IP is usually routable only on the host or networks with explicit routes. To allow clients to reach the service via the host's address, Docker can configure port publishing.

For example, container `web` listens on TCP port 80 and publishes to host port 8080. Clients connect to `http://HOST:8080`; the host forwards connections to `web:80`.

~~~mermaid
flowchart LR
    C["Client<br/>HOST:8080"] --> H["Host interface"]
    H --> D["DNAT / port forwarding"]
    D --> F["Host firewall + routing"]
    F --> B["Docker bridge"]
    B --> V["veth"]
    V --> S["Container<br/>172.20.0.2:80"]
~~~

On a typical Linux path, packets arriving at the host port are forwarded by Docker rules or a proxy mechanism to the container's IP and port. With NAT, the destination address/port is rewritten (DNAT), and then the host forwards packets across the bridge. Connection tracking records state so return packets are translated back properly. Details vary by Docker version, firewall backend, userland proxy settings, and platform.

In rootless mode, the runtime may use user-space networking helpers such as `RootlessKit`, `slirp4netns`, or `pasta` depending on configuration. Packet paths and port publishing can then differ from rootful Docker Engine bridge NAT. When troubleshooting, identify whether the engine runs rootful or rootless and which network backend is active.

## Port Publishing

Port publishing maps a port on the host to a port inside a container. This is the common way to expose HTTP APIs, web servers, databases, or other services outside a bridge network.

### Docker Syntax

General syntax:

~~~text
-p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
~~~

Example:

~~~bash
docker run -d \
  --name web \
  --network app-net \
  -p 8080:80 \
  nginx:alpine
~~~

A client on the host can access `http://127.0.0.1:8080` or the appropriate host IP. Docker forwards traffic to port 80 on container `web`.

If `HOST_IP` is omitted, Docker typically publishes on all suitable host addresses (`0.0.0.0` for IPv4; IPv6 behavior may vary). This can make the service reachable from other machines on the LAN or the Internet if firewalls/routers permit it.

To allow access only via host loopback:

~~~bash
docker run -d \
  --name local-api \
  -p 127.0.0.1:9000:9000 \
  my-api:latest
~~~

Here, the host port binds to the IPv4 loopback address. Clients on other machines cannot reach it over the host's LAN IP via this mapping. If IPv6 loopback is needed, configure the corresponding IPv6 binding and verify platform behavior.

### One Container, Multiple Ports

Multiple ports can be published in the same command:

~~~bash
docker run -d \
  --name app \
  -p 8080:80/tcp \
  -p 8443:443/tcp \
  -p 5353:5353/udp \
  my-app:latest
~~~

The default protocol is usually TCP if unspecified. UDP requires `/udp`; TCP and UDP are separate port spaces. A service may need both published if its application protocol uses both.

You can ask Docker to choose a host port automatically:

~~~bash
docker run -d -p 80 nginx:alpine
docker port <container_name>
~~~

When specifying only the container port, Docker assigns an available host port according to the engine's mechanism. Do not guess the chosen port; inspect it with `docker port` or `docker inspect`.

### `EXPOSE` vs. `-p`

`EXPOSE 80` in a Dockerfile is metadata documenting which port the application inside the image intends to listen on. It does not create NAT rules or publish ports on the host.

`-p 8080:80` or the `ports` field in Compose is what requests port publishing. Some tools may read `EXPOSE` metadata to suggest configurations, but metadata does not replace port publishing. Likewise, `expose` in Compose does not publish ports to the host; containers on the same network can already connect directly to any port an application listens on without declaring `expose`.

### The Application Must Listen on the Right Interface

Port publishing only forwards packets into the container's network namespace. The application must still open a socket on the right port and bind address.

- If the application binds `0.0.0.0:8080` inside the container, it listens on all IPv4 interfaces in the namespace.
- If the application binds only `127.0.0.1:8080` inside the container, connections arriving via the container's `eth0` may not reach the socket. Publishing a host port does not change the application's bind address.
- If the application listens only on IPv6, IPv4 reachability depends on socket options and system configuration.

This is a frequent cause when port mappings look right yet clients get `connection refused` or timeouts. Check application logs and socket listeners inside the container.

### Inspecting Port Publishing

~~~bash
docker ps
docker port web
docker inspect web
~~~

From the host, test the endpoint:

~~~bash
curl -v http://127.0.0.1:8080/
~~~

To separate application issues from network issues, inspect listeners inside the container using an available tool like `ss -lntup`, check container logs, and test connecting from a debug container on the same network.

### Port Publishing and Container-to-Container Access

Containers on the same user-defined bridge can call each other using service name and container port. For example, `api` calls `http://web:80` if `web` is on `app-net`. There is no need to publish port `80` to the host just so `api` can reach `web`.

Port publishing makes sense when traffic must enter through a host address, such as from a browser on the host, another host on the LAN, or an external load balancer. Unnecessarily publishing a database port broadly on the host increases the attack surface.

### Host Port Collisions

A single host IP/port/protocol tuple can normally be bound by only one mapping at a time. If host port 8080 is already bound by another process or container, publishing fails with a port allocation/bind error.

You can pick another host port, bind to a different specific host IP, or stop the service holding the port if operationally appropriate. Dynamic port allocation avoids conflicts during tests, though callers still need to discover the assigned port.

## Name Resolution and Service Discovery

Container IPs can change when containers are deleted, recreated, or connected to different networks. Applications should locate services by stable names rather than storing ephemeral IPs in config.

On user-defined bridges, Docker provides internal DNS. Containers can resolve container names or network aliases of endpoints on the same network. Docker's embedded DNS resolver usually appears in `/etc/resolv.conf` at `127.0.0.11`. This resolver handles internal names and forwards external DNS queries according to engine settings.

### Container Names and Network Aliases

Example with `api-demo` and `db-demo` on `dns-demo-net`:

~~~bash
docker network create dns-demo-net
docker run -d --name db-demo --network dns-demo-net postgres:16
docker run -d --name api-demo --network dns-demo-net my-api:latest
~~~

Inside `api-demo`, the application can connect to hostname `db-demo` on PostgreSQL's default port 5432:

~~~text
postgresql://user:password@db-demo:5432/app
~~~

The name `db-demo` is resolved by internal DNS to `db-demo`'s endpoint address on the shared network. If the database container is recreated and gets a new IP, the name stays the same; the resolver returns the updated endpoint IP on subsequent queries.

You can assign per-network aliases:

~~~bash
docker network connect --alias database dns-demo-net existing-db
~~~

Containers on that network can then use the alias `database`. Aliases are scoped to the network on which they are assigned; one container can have different aliases on different networks.

Do not assume a container's hostname on one network is resolvable from every network. That is part of network segmentation: a service is discoverable only from networks it joins, unless external DNS or routing is configured.

### Default Bridge Differs from User-Defined Bridges

The default bridge does not provide automatic container-name DNS resolution like user-defined bridges. The `--link` mechanism was historically used to share connection info, but is legacy and discouraged for new designs. When container-to-container discovery is needed, create a user-defined bridge and attach the containers to it.

### Checking DNS Inside a Container

These commands help inspect the resolver and resolution results:

~~~bash
cat /etc/resolv.conf
getent hosts db
nslookup db
~~~

Not every image ships `getent` or `nslookup`; you can run a debug container with DNS tools. `getent hosts` is especially useful because it uses the system's name service switch (NSS), which may include `/etc/hosts` and DNS per NSS configuration.

Check which IP DNS returns and whether the container has a route to that IP. Successful name resolution only confirms discovery; it does not prove the service is listening, the port is open, or authentication will succeed.

### External DNS and Resolver Configuration

Containers often need to resolve Internet names like `registry.example.com` or `api.example.net`. Docker's internal DNS can forward external queries to resolvers configured on the host/engine. Depending on the environment, `/etc/resolv.conf` inside the container may be generated, bind-mounted, or managed by the runtime.

You can specify DNS servers when running a container:

~~~bash
docker run --dns 1.1.1.1 --dns 8.8.8.8 alpine:3.20
~~~

Only use DNS resolvers permitted by your network policy. Public DNS servers cannot resolve internal corporate names; if the application needs split-horizon DNS, VPN resolvers, or private zones, use resolvers authorized for those zones.

`--dns-search` and `--dns-option` adjust search domains and resolver options. Search domains cause short names to be tried with multiple suffixes; convenient in some setups, yet misconfigured search domains can create unwanted queries or slow resolution.

### `/etc/hosts` and `extra_hosts`

You can add static entries to `/etc/hosts` inside a container with `--add-host`:

~~~bash
docker run --add-host=legacy-db:192.0.2.25 my-app:latest
~~~

In Docker Compose, use `extra_hosts`. This suits fixed endpoints or test setups. Do not hardcode dynamic container IPs as static hosts entries, because `/etc/hosts` does not update automatically when an endpoint changes address.

### Hostname for the Host and `host.docker.internal`

`localhost` inside a container always refers to the container itself. For a container to call a service running on the host, it needs an address routable to the host from the container.

Docker Desktop provides `host.docker.internal` in many configurations. On Linux Docker Engine, you may need to add a `host-gateway` mapping:

~~~bash
docker run --add-host=host.docker.internal:host-gateway my-app:latest
~~~

Behavior depends on platform and Docker version. The service on the host must also listen on an interface reachable from the container, and the host firewall must permit the connection. If the host service binds only to host `127.0.0.1`, containers generally cannot reach it via the bridge interface.

## Multi-Service Example with Docker Compose

Docker Compose creates a network for a project and connects services to it. By default, services in the same project can reach one another by service name, allowing application config to use stable hostnames like `db` or `api`.

Example of a web service calling an API, and the API calling a database:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    depends_on:
      - api
    networks:
      - frontend

  api:
    image: example/api:1.0
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"
    depends_on:
      - db
    networks:
      - frontend
      - backend

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: app
      POSTGRES_USER: app
      POSTGRES_PASSWORD: change-me
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      - backend

networks:
  frontend:
  backend:
    internal: true

volumes:
  db-data:
~~~

In this example:

- `web` and `api` are both on `frontend`, so `web` can call hostname `api`.
- `api` and `db` are both on `backend`, so `api` can connect to `db:5432`.
- `web` is not attached to `backend`, so it has no direct bridge path to `db`.
- Only `web` publishes port 8080 to host loopback. `api` and `db` publish no ports.
- `db-data` stores persistent data across container lifecycles.

`internal: true` creates a network without normal outbound connectivity through that network's external gateway. It aids backend segmentation, though it does not replace host firewalls, volume permissions, or database access controls. If the backend needs to access an external service, an appropriate network path must be designed.

Compose creates a default network automatically if no custom networks are declared. Service names act as DNS names within the corresponding Compose network. When scaling a service to multiple replicas, DNS can return multiple endpoints; applications need retry, timeout, and connection-handling strategies when a replica is replaced.

### `depends_on` Does Not Mean the Service Is Ready

`depends_on` controls startup order or certain dependency conditions depending on Compose settings. It does not automatically guarantee the database is ready to accept queries the moment the container starts running. Applications still need backoff retries, timeouts, and proper health/readiness checks; databases also need time for recovery or running migrations.

A container can have a DNS record before the application inside begins listening. Therefore, resolving `db` successfully is not proof that the database is ready.

## Other Network Drivers and Modes

Bridge is not the only option. Docker offers multiple network drivers for different connectivity scopes and infrastructure integration.

| Driver / mode | Scope and how it works | Use cases |
|---|---|---|
| `bridge` | Layer-2 virtual network on a single Docker host; containers attach via veth | Multi-container applications on the same host |
| `host` | Container uses the host's network namespace, with no separate bridge IP | Workloads needing direct host network stack integration or lower NAT overhead |
| `none` | Not attached to external networks; usually loopback only | Isolated processing, tasks not needing network access |
| `overlay` | Overlay network spanning multiple Docker hosts; typically uses VXLAN and Swarm control plane | Distributed services across multiple nodes in Docker Swarm |
| `macvlan` | Each endpoint gets its own MAC and appears as a device on the LAN | Integrating with physical networks or devices requiring separate Layer-2 addresses |
| `ipvlan` | Endpoints have distinct IPs while sharing a MAC depending on mode | Networks with MAC limits or needing L2/L3 control |

### Host Network

With `--network host`, the container shares the host's network namespace on supported platforms. The container has no separate bridge IP, and the application binds ports directly on the host. Port publishing with `-p` has no bridge-style effect since no host-to-container mapping is needed.

Example:

~~~bash
docker run --network host my-metrics-agent:latest
~~~

The application inside can listen on `0.0.0.0:9100`; that port is directly the host's port. Avoid conflicts with other services and review network privileges because isolation is reduced. Docker Desktop implements host networking depending on version and configuration; do not assume native Linux behavior applies identically to Desktop.

### None Network

`--network none` creates a container not attached to any external network. The container usually has only loopback. This is useful for offline tasks or when setting up custom network interfaces separately.

~~~bash
docker run --rm --network none alpine:3.20 ip addr
~~~

### Overlay Network

Overlay creates a logical network spanning multiple Docker hosts. In Docker Swarm, the overlay driver uses control-plane state to distribute endpoints and typically encapsulates traffic in VXLAN across nodes. Nodes must permit the ports and protocols required by Swarm; firewall or routing errors prevent endpoints on different nodes from communicating.

~~~bash
docker swarm init
docker network create --driver overlay --attachable app-overlay
~~~

Containers or services connected to an overlay can communicate across multiple nodes per network policies. Overlay is not just a bigger bridge; it requires encapsulation, state distribution, and MTU handling. VXLAN headers reduce effective MTU if the underlying path is not configured accordingly.

### Macvlan and Ipvlan

`macvlan` creates a virtual interface with a dedicated MAC address per endpoint. Containers can appear on the same broadcast domain as physical devices and receive LAN IPs if configured properly. This helps when integrating with legacy systems or infrastructure requiring distinct Layer-2 MAC addresses per endpoint.

A common limitation is that the host and `macvlan` endpoints on the same host cannot automatically communicate directly over the default path. An extra `macvlan` interface on the host or an alternate network path may be required. Physical switches must also accept multiple MAC addresses behind one port.

`ipvlan` lets multiple endpoints share a MAC address while holding distinct IPs. L2 mode participates in the broadcast domain; L3 mode routes between subnets. Choosing `macvlan` vs. `ipvlan` depends on switch capabilities, IP design, and integration requirements.

## Network Segmentation and Security Principles

A user-defined bridge network creates a connectivity domain for attached endpoints. If all containers of an application sit on the same bridge, they can typically reach each other's listening ports. Thus, network segmentation reduces unnecessary communication paths.

For example, a three-tier architecture might use:

- `frontend`: reverse proxy and web service;
- `backend`: API and database;
- `monitoring`: metrics collector and agents permitted to observe required services.

Connect each service only to the networks it needs. An API may join both `frontend` and `backend`; the database joins only `backend`. This reduces the chance a frontend component can reach the database directly.

### Port Publishing Opens an Entry Path

Publishing `0.0.0.0:8080:80` exposes the service on applicable host interfaces. Router firewalls, cloud security groups, and host policies decide whether remote traffic reaches the host; publishing alone does not guarantee the Internet can reach it.

Conversely, not publishing does not make a service completely private. Containers on the same network, privileged containers on the host, or host processes with routes to the bridge can still reach the endpoint. Combine network segmentation, firewalls, authentication, TLS, and least privilege.

### Best Practices

- Publish only ports required by external clients.
- When only local access is needed, bind host ports to `127.0.0.1` or a specific interface IP.
- Do not expose databases or control planes on all interfaces unnecessarily.
- Separate frontend, backend, and data tiers across appropriate networks.
- Use DNS service names instead of hardcoded container IPs.
- Restrict administrative access to the Docker socket; control over Docker Engine can equate to high host privileges.
- Use host firewalls and cloud security groups to restrict source access.
- Do not treat `internal: true`, private bridges, or container network namespaces as substitutes for application authentication and authorization.
- Manage secrets outside images and avoid committing real passwords in Compose files.
- Monitor logs, connections, DNS queries, and network configuration changes.

### IPv4, IPv6, and MTU

Many default Docker bridge examples use IPv4. If IPv6 is enabled, configure IPv6 subnets, gateways, forwarding, and matching firewall policies. Do not assume an IPv4 port mapping automatically reflects IPv6 behavior; verify bind addresses and routes on both stacks.

MTU is the maximum frame payload size on a link. Overlays, VPNs, or encapsulation reduce effective MTU. If large packets drop or connections stall at certain payload sizes, check interface MTU, Path MTU Discovery, and required ICMP messages.

## Layer-by-Layer Container Network Diagnostics

When an application fails to connect, inspect from lower layers upward. This avoids changing multiple configurations randomly at once.

### 1. Check Network and Endpoint Status

~~~bash
docker network ls
docker network inspect app-net
docker inspect api
docker inspect db
~~~

Confirm both containers are running, have endpoints on the expected network, and have expected IPs and aliases. If a container was recreated, its IP may have changed.

### 2. Check Interfaces and Routes Inside the Container

~~~bash
docker exec api ip addr
docker exec api ip route
docker exec api cat /etc/resolv.conf
~~~

If the image lacks `ip`, `ss`, or debug tools, launch a diagnostic container on the same network. Verify the interface is UP, the address falls within the subnet, and the default route has a valid gateway.

### 3. Check Name Resolution

~~~bash
docker exec api getent hosts db
~~~

If the name fails to resolve:

- verify `api` and `db` share a user-defined network;
- verify aliases and service names;
- check `/etc/resolv.conf`;
- inspect internal DNS settings and DNS options;
- verify the application is not caching stale DNS entries too long.

If DNS returns an IP yet connections still fail, proceed to check routes, port listeners, and firewalls. DNS does not verify service health.

### 4. Check Listeners and Protocols

~~~bash
docker exec db ss -lntup
docker logs db
~~~

Verify the application listens on the expected port and interface. Check TCP vs. UDP, bind address, readiness, and error logs. For databases, also check config restricting local-only connections or requiring TLS/authentication.

### 5. Test Connectivity from the Same Network

You can run a debug container attached to the network:

~~~bash
docker run --rm -it --network app-net nicolaka/netshoot
~~~

Inside the debug container, use `getent`, `dig`, `nc`, `curl`, `ip route`, or `tcpdump` if available. Testing from a peer endpoint on the same network separates container-to-container issues from host port publishing issues.

### 6. Check Host Ports and Firewalls

~~~bash
docker port web
docker ps
~~~

On a Linux host, check sockets and firewalls with tools such as `ss`, `nft`, `iptables`, or `ip route`. Docker may insert NAT/filter rules automatically; editing rules directly without understanding the chains can break container connectivity. `iptables`/`nftables` backends and Docker integration vary by version and config.

If local host access works while other machines cannot connect, check host bindings, firewalls, cloud security groups, routers/NAT, and client routing. If even the host cannot connect, inspect port mappings, container listeners, and forwarding rules first.

### 7. Inspect Packets

`tcpdump` helps pinpoint where packets disappear. You can capture on bridge, veth, or uplink interfaces depending on permissions and tools:

~~~bash
sudo tcpdump -ni any host 172.20.0.2
~~~

Remember that veth interfaces may be dynamically named. When capturing packets, examine both requests and responses, source/destination addresses and ports, TCP `SYN`/`SYN-ACK`/`RST`, and ICMP errors. Do not conclude a packet never reached the host merely because it is absent on one interface; NAT, offloading, and capture location affect what is observed.

## Common Errors and Troubleshooting Reasoning

| Symptom | Possible cause | First check |
|---|---|---|
| `Could not resolve host` | Different networks, wrong service name/alias, broken DNS resolver | `docker network inspect`, `/etc/resolv.conf`, `getent hosts` |
| `Connection refused` | No listener, wrong port, app bound only to loopback in container | `ss -lntup`, app logs, configured port |
| Connection timeout | Firewall drop, wrong route, containers not on same network, unresponsive dependency | `ip route`, firewall, test from debug container |
| Container calls `localhost` and misses other service | `localhost` points to the container itself | Use service name or routable hostname/IP |
| Host succeeds but other machines fail | Published only to loopback, firewall or router blocks | `docker port`, host IP binding, firewall |
| Port mapping looks right but still fails | Wrong container port, app listens only on `127.0.0.1`, wrong protocol | Listener, TCP/UDP, and logs |
| Service name resolves to stale IP | Client caches DNS or long-lived connection; endpoint was replaced | Re-query DNS, reconnect, inspect endpoints |
| Container has no Internet access | DNS, default route, IP forwarding, NAT, or host firewall | `ip route`, resolver, forwarding, and NAT |
| Only large packets fail | MTU or Path MTU Discovery | Interface MTU, ICMP, and packet capture |
| Services starting together fail to connect | Dependency not ready despite DNS existing | Health check, readiness, retry/backoff |

### Investigation Example: API Cannot Connect to Database

Suppose the API uses `DATABASE_HOST=db`, `DATABASE_PORT=5432`, and logs report timeouts.

A reasonable sequence of checks:

1. Run `docker network inspect backend` to confirm `api` and `db` are both attached to `backend`.
2. From `api`, run `getent hosts db` to confirm name resolution succeeds.
3. Run `ip route` to check subnets and routes.
4. In `db`, run `ss -lntup` to confirm PostgreSQL listens on port 5432 and is not bound solely to loopback.
5. Use a debug container on `backend` to test TCP connectivity to `db:5432`.
6. Inspect database logs, host firewall, and network policies.
7. If the database just started, check readiness and add client retries with backoff.

If `getent` cannot find `db`, the issue lies in discovery or network membership. If the name resolves yet TCP is refused, focus on the listener and port. If the TCP handshake succeeds yet login fails, networking works; inspect credentials, database name, TLS, and permissions.

## Common Misconceptions

- **"Any container can call any other by IP."** Only when a network path and policy allow it; IPs can also change when containers are recreated.
- **"Every bridge has container-name DNS."** Internal name-based DNS is a feature of user-defined bridges; the default bridge behaves differently.
- **"Ports must be published for other containers to access them."** Containers on the same network usually call container ports directly without host publishing.
- **"`EXPOSE` opens ports on the host."** `EXPOSE` is metadata; `-p` or Compose `ports` is what publishes.
- **"Port mapping fixes the application's bind address."** Mapping does not alter the listening socket; the application must listen on an interface capable of receiving traffic.
- **"`localhost` in a container means the host."** It points to the container's own loopback.
- **"Not publishing means unreachable."** Containers on the same network and hosts with routes can still access the service.
- **"A service name always maps to the same IP."** DNS names are more stable than IPs; endpoint IPs can change after recreation.
- **"`depends_on` guarantees the database is ready."** Startup ordering does not replace readiness checks and retries.
- **"Host network is just a faster bridge."** Host mode shares the host's network namespace and reduces network isolation.
- **"Network namespaces are a complete security boundary."** Namespaces aid isolation, yet must be paired with capabilities, seccomp, firewalls, cgroups, and host permissions.
- **"NAT and firewalls are always configured identically."** Details depend on runtime, version, firewall backend, and platform.

## Key Takeaways

Container networking on Linux relies on network namespaces for separate network stacks, `veth` pairs to connect endpoints, and Linux bridges to switch frames between containers on the same host. Containers on the same user-defined bridge can communicate by IP or name; Docker's embedded DNS enables stable service names even when endpoint IPs change.

Bridges typically use routing and `SNAT`/`MASQUERADE` for outbound container traffic. Port publishing maps a host port to a container port, typically via DNAT/forwarding or a proxy depending on configuration. `EXPOSE` is only metadata; `-p` and Compose `ports` request publishing. Applications must listen on the right address and port inside the container.

DNS service discovery, network aliases, and Compose service names let components find each other without hardcoding IPs. Separating frontend and backend into distinct networks reduces unnecessary communication paths. Host, none, overlay, macvlan, and ipvlan address different requirements for isolation, reachability, and infrastructure integration.

When diagnosing, proceed in order: network membership and endpoints, interfaces/routes, DNS, listeners, same-network connectivity, port publishing, firewall/NAT, and packet capture. Combine network segmentation, minimal publishing, firewalls, authentication, TLS, and least privilege to operate container networking safely.
