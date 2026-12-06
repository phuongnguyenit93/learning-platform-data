# Communication Model Between Containers, the Host, and External Systems

A web API runs normally inside a Docker container, yet the browser on the host cannot reach `http://localhost:8080`. In another case, the API calls `localhost:5432` to connect to PostgreSQL and receives `connection refused`, even though PostgreSQL is also running in Docker. Conversely, a container that publishes no ports at all can still access the Internet. These behaviors are not contradictory: **each communication direction crosses different network boundaries and routing mechanisms**.

This lesson belongs to the **Container Networking** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Understanding the communication model connects Docker Engine, images/containers, Dockerfiles, Compose, and networking to the goals of deploying correctly, controlling resource/attack surfaces, and diagnosing DNS, port, routing, firewall, and operational issues. The focus is on answering: **who is calling whom, which address is resolved in which network namespace, where traffic travels, and when you must publish a port**.

## 1. Four Scopes to Distinguish Before Diagnosing

In a Docker application, at least four scopes are involved:

1. **Container:** its own processes, network namespace, and network addresses.
2. **Docker network:** the connectivity environment shared among containers attached to that network and, depending on the driver, with the host.
3. **Docker host / daemon:** the machine running Docker Engine and containers, with the host's own networking and firewall.
4. **External systems:** user machines, other servers, the Internet, or external database/proxy services elsewhere.

```mermaid
flowchart LR
    C1["API Container"] <-->|"Shared Docker network"| C2["DB Container"]
    C1 <-->|"Bridge, gateway, host routing"| H["Docker host / Engine"]
    H <-->|"LAN, firewall, router"| LAN["Client on LAN"]
    H <-->|"Router, NAT, policy"| EXT["Internet / external services"]
    CLI["Docker CLI on laptop"] -->|"Docker API, possibly remote"| H
```

**The Docker CLI does not necessarily run on the Docker host.** When `docker context` points to a remote daemon, published ports and host addresses belong to the **machine running the daemon**, and do not automatically appear on `127.0.0.1` on the laptop running the CLI. Docker Desktop has its own VM and network forwarding mechanism, but it does not erase the boundary of where the Engine actually runs containers.

### Thinking by Communication Direction

| Communication direction | Commonly used address | Is `-p` needed? |
| --- | --- | --- |
| Container A → Container B on the same user-defined network | Service/container/alias name and **the listening port inside container B** | **No** |
| Container → service on the Docker host | A host address reachable from the container, or `host.docker.internal` in supported environments | `-p` is not used to create this direction |
| Docker host → container via a host port | `HOST_IP:HOST_PORT` mapped to `CONTAINER_PORT` | **Yes**, in the common bridge model |
| External client → service in container via the host | A routable host address + published port, through firewall/proxy | **Yes**, or another ingress/routing solution |
| Container → Internet | DNS/IP of the external service and destination port | Usually **no** |
| Container → service on another host/machine | IP/DNS of that service from the container's perspective | Not required to publish on the source container |
| Containers on two separate Docker networks | Only communicate when there is a connection path/route/proxy by design | `-p` does not connect two isolated networks by default |
| External client → container's private IP | Depends on routing, network driver, and topology | Not a default or stable access method over the Internet |

This table describes Docker Engine running Linux containers with common bridge networks. Drivers such as `host`, `none`, `overlay`, `macvlan`, or rootless/Desktop environments behave differently; verify before applying the same reasoning.

## 2. Network Namespace: Why Can `localhost` Point to the Wrong Target?

On Linux, network namespaces isolate networking components such as interfaces, IP addresses, routes, and sockets. A container using a typical bridge network has its **own network namespace**, separate from the host and other containers.

For example:

```text
API Container:
  127.0.0.1:8080   -> the API container itself
  127.0.0.1:5432   -> the API container itself, not the DB container

DB Container:
  127.0.0.1:5432   -> the DB container itself

Docker host:
  127.0.0.1:8080   -> host loopback
```

Therefore, a configuration snippet inside the API container such as:

```text
DATABASE_URL=postgresql://user:password@localhost:5432/app
```

cannot automatically connect to PostgreSQL running in **another container**. If both are attached to the same user-defined Docker network, you should use the **DNS name of the DB service** and its port:

```text
DATABASE_HOST=db
DATABASE_PORT=5432
```

This only illustrates host/port naming; in real applications, secrets must not be hardcoded in Dockerfiles, repositories, or logs. Use an approved secrets/credential management mechanism.

### How Do `127.0.0.1`, `0.0.0.0`, and the Container IP Differ?

- `127.0.0.1` is the **loopback address within the process's network namespace**.
- `0.0.0.0`, when **binding a socket**, means listening on all suitable IPv4 addresses in that namespace; it is not a destination IP for clients on other machines to connect to.
- An IP such as `172.x.y.z` is an address Docker may assign to an endpoint on a bridge network, **not a stable identifier** across container recreations.
- IPv6 has corresponding semantics, though it also depends on Docker network configuration, host settings, and routing capability.

For an application inside a container to accept bridge connections from other containers or via a host published port, it usually needs to bind to `0.0.0.0:PORT` or the appropriate container interface IP. If the service only listens on `127.0.0.1:PORT` **inside the container**, declaring `-p` normally will not make the service reachable from the host.

**Intentional exception:** with `--network host` on Linux, the container shares the host's network namespace; in that case `localhost` no longer behaves with the separation of a normal bridge. Host mode involves trade-offs in isolation and port allocation, and is not a default fix for connection errors.

## 3. How Does a Packet Travel Through a Bridge Network?

In a typical Linux bridge model, Docker creates a network endpoint for the container, using a virtual Ethernet (`veth`) pair to connect the container namespace to a bridge on the host. When a container sends a packet to a destination, the kernel forwards it based on routing and NAT/firewall rules.

```mermaid
flowchart LR
    subgraph NS_A["Container A Namespace"]
      A["eth0: IP A"]
    end
    subgraph NS_B["Container B Namespace"]
      B["eth0: IP B"]
    end
    subgraph HOST["Docker host"]
      VA["Host-side veth A"] --> BR["Linux bridge"]
      BR --> VB["Host-side veth B"]
      BR --> ROUTE["Routing / firewall / NAT"]
      ROUTE --> NIC["Host NIC"]
    end
    A --> VA
    VB --> B
    NIC --> OUT["LAN / Internet"]
```

This is a conceptual model. Interface names, bridges (`docker0`, `br-...`), iptables/nftables rules, and how the Engine organizes forwarding depend on the driver, version, network mode, and host configuration.

### Container A → Container B Flow on the Same Bridge

1. Container A resolves B's name via the appropriate DNS and receives B's IP on the shared network.
2. A opens a connection to **B's IP and the port B's service is listening on**.
3. Traffic moves across the virtual interfaces/bridge to B; **no published port is needed**.
4. A firewall/network policy or the application itself may still reject the connection, even when both containers share the same network.

### Container → Internet Flow

1. The container sends a request to an external destination address; when using a domain name, it needs DNS.
2. The default route directs traffic through the gateway/egress path managed by the network driver.
3. On many common IPv4 bridge networks, the host performs forwarding and **masquerade/NAT** so the container goes outbound using the host's connectivity.
4. Return packets come back through stateful routing/NAT; outbound connections **do not require `-p`**.

This is the common pattern, not a rule for every network: `--network none`, `--internal`, egress policies, mandatory proxies, IPv6 routing, or other network drivers can restrict or alter the path.

## 4. Default `bridge` and User-Defined Bridge Are Not the Same

A Linux Docker Engine typically has a default network named `bridge`. When `--network` is not passed, a container uses the default network (unless changed by daemon/config settings).

```bash
docker network ls
docker network inspect bridge
```

Docker also lets you create a **user-defined bridge**:

```bash
docker network create lesson-net
```

Key differences:

| Criterion | Default `bridge` | User-defined `bridge` |
| --- | --- | --- |
| Created by Engine | Usually pre-created | Created by user/Compose |
| Automatic container name resolution | Lacks the same common automatic name-based DNS model; legacy `--link` should not be used | Has embedded DNS supporting names/aliases of containers on the same network |
| Application grouping | Containers without a specified network may share it | Creates a dedicated network per service group |
| Address and connection configuration | Constrained by the default network | More flexible with network options/subnets/aliases |
| Container ↔ container connectivity | Possible via IP when allowed, though dynamic IPs should not be relied upon | Should use DNS names and internal ports |
| Absolute protection from all traffic | No | Also **no**; additional security policies are required |

**Recommendation:** in multi-container applications, create a user-defined network or use the default network created by Compose. Docker provides embedded DNS for endpoints in a user-defined network, typically exposed via the `127.0.0.11` resolver inside the container; that is the **internal DNS address**, not the IP of a service to call.

### Container Name and Service Name DNS

For example, a container named `orders-db` on network `orders-net` can be called by another container on the same network as `orders-db:5432` if the service listens on that port. DNS should be used to avoid hardcoding dynamically assigned IPs.

However:

- Not every name resolves in **every network**.
- Containers not attached to a shared network do not automatically discover each other's names.
- A container can be recreated with a different IP; clients should handle reconnects and DNS refreshes.
- Multiple endpoints/replicas may share a name or alias; DNS does not guarantee a single IP.
- Working DNS does not mean the TCP/UDP service is ready to accept requests.

## 5. Container → Container: Call the Internal Port, Not the Host Port

Suppose two containers are attached to network `app-net`:

```text
web  -> HTTP service listening on 0.0.0.0:80
api  -> HTTP service listening on 0.0.0.0:8080
```

Inside `web`, the URL to the API typically looks like:

```text
http://api:8080/
```

It is **not** `http://localhost:8080/`, because `localhost` points to the `web` container. It is also normally **not** `http://api:18080/` if `18080` is the host port used to publish `8080`.

```mermaid
flowchart LR
    CLIENT["Container web"] -->|"api:8080"| API["Container api"]
    API -. "port 8080 on app-net network" .- CLIENT
    HOST["Host"] -->|"127.0.0.1:18080"| PUB["Published port"]
    PUB -->|"api:8080"| API
```

In a multi-service system, pass the **service name and internal port** through environment/config instead of relying on static IP addresses. Do not put database passwords into example URLs committed to a repository; secrets require a separate channel.

### Two Containers on Two Separate Networks

If `web` is attached only to `public-net` and `db` is attached only to `data-net`, `web` does not automatically get a route/DNS entry for the `db` service just because Docker Engine runs on the same host. A gateway/API container can attach to **both networks** to act as an intermediary by design:

```text
web -- public-net -- api -- data-net -- db
```

This helps separate network planes, but it does not replace authentication, TLS, network policies, or firewall rules. If the app is compromised and is attached to both networks, it can become a pivot point for lateral movement.

## 6. Host → Container: Understanding `docker run -p`

With Docker bridge networking, the standard way for the host/browser to access a service inside a container is to **publish a port**:

```bash
docker run -d \
  --name demo-web \
  -p 127.0.0.1:18080:80 \
  nginx:alpine
```

Its parts:

```text
127.0.0.1 : 18080 : 80
   │          │      └── application port inside the container
   │          └───────── port receiving connections on the Docker host
   └──────────────────── host-side address receiving connections
```

Then on the **machine running the Engine** (or a Docker Desktop environment with appropriate forwarding):

```bash
curl --fail http://127.0.0.1:18080/
```

The command above is only an example; ensure the container has started and port `18080` is not already in use by another service.

### Three Publishing Forms Often Confused

| Configuration | Common meaning |
| --- | --- |
| `-p 18080:80` | Publishes host port 18080 to container port 80; typically binds all suitable host addresses unless configured otherwise |
| `-p 127.0.0.1:18080:80` | Binds the host IPv4 loopback, aiming for host-only access |
| `-p 18080:80/udp` | Publishes UDP; does not automatically publish TCP |
| `-P` or `--publish-all` | Automatically assigns host ports for ports marked with `EXPOSE` in image metadata |
| `--expose 80` | Declares a container port in metadata; not the same as publishing a host port |

A port mapping is a **pair of host port and container port**, which may differ. An app listening on 80 inside the container does not need to change to receive requests from host port 18080.

**Do not assume `-p 18080:80` is safe and localhost-only by default.** When the host IP is omitted, standard Docker configurations can bind across multiple interfaces, exposing the service to the LAN or Internet depending on routing/firewalls. In production, explicitly define the public surface, reverse proxy, firewall, and cloud security groups.

### `EXPOSE` in a Dockerfile Does Not Open a Host Port

```dockerfile
FROM nginx:alpine
EXPOSE 80
```

`EXPOSE 80` documents a port the application intends to use. It **does not create a host port mapping**, does not guarantee a process is listening on port 80, and does not grant access to external clients.

To publish at runtime:

```bash
docker run -d -p 127.0.0.1:18080:80 nginx:alpine
```

In Compose, `expose:` is likewise not equivalent to `ports:`. Services can communicate on a shared network without `expose:`; what matters is network connectivity, a listening service, and policy.

## 7. Container → Host: Why Does `localhost` Usually Not Work?

An app in a container wants to call an HTTP service running only on the Docker host on port 9000:

```text
Docker host:    service on port 9000
API container:  calls that service over the network
```

In a bridge container, `http://localhost:9000` normally goes to the **container**, not to the Docker host.

### Docker Desktop

In many Docker Desktop setups, the special DNS name:

```text
host.docker.internal
```

is used so containers can reach the host through Desktop's networking mechanism:

```bash
# Illustrative only when the host actually runs an HTTP service on port 9000:
docker run --rm alpine:3.21 \
  wget -qO- http://host.docker.internal:9000/
```

This only succeeds when the service exists on the host, allows access from containers, and Desktop/network policy supports it. Do not assume every service bound to `127.0.0.1` on the host behaves identically across all environments or versions.

### Linux Docker Engine

On a Linux Engine that supports `host-gateway`, you can add a host mapping:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 \
  cat /etc/hosts
```

The example above only verifies that the name is declared inside the container; it **does not require** an HTTP service on the host. When using the name to call a real service:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 \
  wget -qO- http://host.docker.internal:9000/
```

You must verify that the service on the host listens on an address **reachable from the container**, that the host firewall permits the connection, and that the actual gateway matches. If the host service binds only to `127.0.0.1`, a container connecting via the gateway IP may be refused even though the name resolves.

**Do not hardcode `172.17.0.1` as an immutable host address.** Gateways vary across user-defined networks, Docker contexts, rootless Engine, or Docker Desktop; how `host-gateway` resolves also depends on daemon configuration.

### `--network host` Is Another Option, Not a Universal Patch

On Linux Engine, host network mode lets a container share the host's network namespace:

```bash
docker run --rm --network host alpine:3.21 \
  sh -c 'echo "This container shares host networking"'
```

In this mode, port publishing with `-p` does not apply as it does with bridge; ports listened on by container processes can collide with host ports. This mode reduces network isolation and changes the scope of `localhost`. Docker Desktop supports host networking in specific versions/configurations, but it should not be treated as completely identical to Linux native host mode.

## 8. Container → Internet: Outbound Differs from Inbound

A container on the default bridge network can send requests to the Internet even though **no ports have been published**:

```bash
docker run --rm alpine:3.21 \
  wget -qO- https://example.com/
```

This example requires DNS, Internet access, CA certificates, and a permissive egress policy. `example.com` is an illustrative domain; do not use the result of a single endpoint to conclude that the entire Internet is working.

Distinguish:

- **Outbound:** the container initiates a connection to an external service; the bridge/host routes it, typically with IPv4 NAT; `-p` is not required.
- **Inbound:** an external client initiates a connection to a service inside the container; on a typical bridge this requires a published host port or configured ingress/routing.
- **Outbound responses:** return packets follow the established connection; this does not mean services inside the container are publicly exposed.

### Why Outbound Fails

1. The container has no default route, or is on `--network none`/an internal network with no egress path.
2. DNS fails to resolve domain names, even though calling an IP directly might work.
3. The Docker host/VM lacks a suitable route, proxy, or NAT.
4. A firewall, security group, VPN, or egress policy blocks the traffic.
5. Minimal images lack a CA bundle, causing HTTPS to fail **after network connectivity already succeeded**.
6. The container runs under a user lacking permissions for special operations, or the app misconfigures proxy/TLS settings.

Do not fix every Internet issue by switching to `--network host`, disabling firewalls, or running `--privileged`: those changes carry major security impact and may not even solve the root cause.

## 9. Internet/LAN → Container: Controlled Service Publishing

For example, to let clients on the network access an HTTP service through the Docker host's IP:

```bash
docker run -d \
  --name public-demo \
  -p 18081:80 \
  nginx:alpine
```

This configuration typically makes the host accept connections on port 18081 on suitable addresses and forward them to container port 80. **This is an illustrative example only and should not be run on a production/public host** without designing firewall rules, authentication, TLS, and access scope.

```mermaid
sequenceDiagram
    participant U as Client from LAN/Internet
    participant R as Router / Firewall
    participant H as Docker host :18081
    participant C as Nginx container :80
    U->>R: TCP to HOST_IP:18081
    R->>H: Allow and forward when routed
    H->>C: Port publish/NAT or proxy
    C-->>H: HTTP response
    H-->>U: Response along the routed path
```

**Conditions for an external client to connect:**

- The client has a route to the right host IP, and the network/VPN/router permits it.
- The host firewall, cloud security group, and Docker network rules allow the corresponding TCP/UDP flow.
- The published port binds to a host address reachable from the client, not just `127.0.0.1`.
- The app is listening on the right port/interface **inside the container**.
- Any reverse proxy/load balancer in front is configured with the right endpoint, TLS, and health checks.

Published ports can be implemented by different NAT/proxy mechanisms depending on the Engine/platform. With Docker Desktop, VM/host forwarding creates a different path than native Linux Engine. In addition, connections may reach container IPs via **direct routing** in certain specialized setups, but that should not be assumed as default behavior across the Internet for Docker bridge.

### An API May Be Public; a Database Usually Should Not

A common pattern:

```text
Internet Client
    ↓ HTTPS :443
Reverse proxy (published port)
    ↓ internal Docker network
Application API (no published port)
    ↓ internal data network
Database (no published port)
```

Publish only the entry points that are required; internal APIs and DBs can communicate over Docker networks **without opening host ports**. However, network segmentation does not by itself replace authentication, internal TLS encryption when needed, or database access controls.

## 10. How Do Docker Network Drivers Change the Path?

Not every container uses the `veth → Linux bridge → NAT` model.

| Driver / network mode | Primary model | Use cases and caveats |
| --- | --- | --- |
| `bridge` | Containers on the same Linux host connect via a bridge, usually with gateway/NAT | Common for single-host Docker Engine |
| `host` | Shares the host's network namespace in supported environments | Lacks bridge-style network namespace isolation; risk of port collisions |
| `none` | Attaches no network other than loopback in standard configurations | Suitable for tasks that do not need networking |
| `overlay` | Connects nodes across a Docker Swarm | Suitable for multi-host Swarm; requires control plane and matching network infrastructure |
| `macvlan` | Provisions endpoints like separate devices on a Layer 2 network | Requires switch/LAN design; host–container connectivity may be restricted by default |
| `ipvlan` | Shares network-layer characteristics per ipvlan configuration | Requires understanding L2/L3 routing and infrastructure policy |
| Driver plugins / rootless | Implementation depends on the plugin, user-mode networking, or VM | Check environment capabilities and limitations |

**Do not infer `-p`, DNS, or routing behavior merely from the label “Docker container” while ignoring the driver.** For instance, in host networking on Linux, `-p` does not perform bridge-style mapping; with overlay/Swarm, publishing and routing mesh work differently from single-host `docker run`.

### A Container Can Join Multiple Networks

A container can attach to multiple user-defined networks:

```bash
docker network connect SECOND_NETWORK CONTAINER_NAME
```

`SECOND_NETWORK` and `CONTAINER_NAME` are placeholders; run this only when the network/container exist and you are authorized to modify them. Multi-network containers have multiple endpoints/IPs, and default gateway selection must be considered; DNS aliases are scoped per network.

Do not put every service on one giant network just to “call each other by name.” Segmenting networks by trust boundaries and actual communication needs reduces the attack surface.

## 11. Docker Compose: Service Discovery and Distinguishing `ports`/`expose`

Compose normally creates a dedicated default user-defined network for the project. Services in the project on the same network can call each other using their **service name** and internal port.

Example `compose.yaml`:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18083:80"

  probe:
    image: alpine:3.21
    command: ["sleep", "3600"]
```

After Compose creates the project, the `probe` container can call:

```text
http://web:80/
```

Meanwhile, the Docker Engine host accesses web via:

```text
http://127.0.0.1:18083/
```

Because Compose attaches services to a shared network, `probe` does not need to know the host-published port `18083`.

### `ports` and `expose` Have Different Scopes

| Compose field | Meaning | What it does not do |
| --- | --- | --- |
| `ports: ["127.0.0.1:18083:80"]` | Publishes container port 80 via host loopback port 18083 | Does not restrict web to being called only by a specific service on the network |
| `ports: ["18083:80"]` | Publishes host port 18083 on the applicable default bind address | Does not guarantee only internal clients can reach it |
| `expose: ["80"]` | Declares/documents container port 80 for related services | Does not publish the port to the host |
| Neither `ports` nor `expose` | The service can still be called from the same network if it listens and policy allows | Is not a mechanism to disable internal networking |

With multiple replicas, a service's DNS name can correspond to multiple endpoints. Do not hardcode container IPs: when Compose recreates containers, addresses may change while the service name remains the logical endpoint.

### Docker Compose Does Not Automatically Solve Every Issue

- Basic `depends_on` only coordinates creation/startup order; it does not guarantee the database is ready to accept connections. Use healthchecks and appropriate conditions, and ensure the application handles retries.
- `docker compose restart` does not recreate containers for all changes to network/port configuration. When changing Compose configuration, use the proper recreate workflow.
- Two different Compose projects normally sit on separate default networks; service names do not necessarily resolve across projects.
- When Docker Engine is remote, `127.0.0.1:18083` is the **daemon host's** loopback in a bridge deployment, not automatically the laptop running the CLI.

## 12. Lab A: Containers Communicating Over a User-Defined Network

**Prerequisites:** Docker Engine/Docker Desktop running Linux containers, Docker CLI targeting the right Engine, permission to pull `nginx:alpine` and `alpine:3.21`, and permission to create networks/containers. The names below are for the lab only; if the host already has resources with those names, choose different names. Do not run labs on unauthorized production environments.

### Step 1 — Create the Network

```bash
docker network create net-lab-net
docker network inspect net-lab-net
```

By default on a typical Linux Engine, this creates a network with the bridge driver. Check the `Driver` field rather than assuming the daemon configuration has not been altered.

### Step 2 — Create a Web Container Without Publishing Ports

```bash
docker run -d \
  --name net-lab-web \
  --network net-lab-net \
  nginx:alpine
```

Nginx listens on port 80 **inside the container**. Omitting `-p` means this step **creates no host published port**.

### Step 3 — Call via DNS Name from Another Container on the Same Network

```bash
docker run --rm \
  --network net-lab-net \
  alpine:3.21 \
  wget -qO- http://net-lab-web:80/
```

Expected output: the default Nginx HTML page. This proves:

1. The test container can resolve the name `net-lab-web` via network DNS.
2. It can connect to the service on **port 80 inside the target container**.
3. `docker run -p` is not needed for communication on the same Docker network.

If it fails, check that the Nginx container is running, verify network attachment, and check which port the app actually listens on. Do not treat every `wget` error as a DNS failure.

### Step 4 — Inspect Network Attachment

```bash
docker container inspect --format \
  '{{json .NetworkSettings.Networks}}' \
  net-lab-web

docker network inspect net-lab-net
docker logs net-lab-web
```

Network inspect shows endpoints, names, and IP addresses managed by the Engine. These addresses are useful for diagnostics, not as fixed dependencies across deployments.

### Step 5 — Try the Container Name from Another Network

On the default network, for example:

```bash
docker run --rm \
  alpine:3.21 \
  wget -qO- http://net-lab-web:80/
```

In the default setup, this container **does not belong to `net-lab-net`**, and `net-lab-web` is not automatically resolved by that network's DNS; the command is expected to fail name resolution/connection. This observation can be affected by custom Engine DNS/network settings; when diagnosing, inspect the actual networks instead of relying solely on one error message.

Do not use legacy `--link` to “fix” this. Attach the proper network or design an intentional gateway/proxy service.

## 13. Lab B: Publish a Port So the Host Can Call the Container

Continuing from the previous lab, create another web container on the same network, publishing the host port **on loopback only**:

```bash
docker run -d \
  --name net-lab-published \
  --network net-lab-net \
  -p 127.0.0.1:18080:80 \
  nginx:alpine
```

### Step 1 — View the Port Mapping

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port net-lab-published
```

Expected output for this container shows a mapping equivalent to `127.0.0.1:18080 -> 80/tcp`. Exact labels/formatting depend on the CLI.

### Step 2 — Call from the Docker Host

On the **machine running the Engine**, run:

```bash
curl --fail --show-error http://127.0.0.1:18080/
```

If the Engine is local, the command works from the host terminal. If the Docker context points to a remote Engine, `127.0.0.1` on your laptop is **not automatically** the remote host's published port. Use tooling on the daemon host, an approved SSH tunnel, or a proper routing approach; do not casually switch the bind address to `0.0.0.0` just to test.

### Step 3 — Call from a Container on the Same Network Using the Internal Port

```bash
docker run --rm \
  --network net-lab-net \
  alpine:3.21 \
  wget -qO- http://net-lab-published:80/
```

This does not need host port 18080. If you replace `:80` with `:18080`, the request normally fails to reach the service because Nginx **does not listen on port 18080 inside the container**.

### Step 4 — Clean Up Only the Lab Resources

```bash
docker stop net-lab-published net-lab-web
docker rm net-lab-published net-lab-web
docker network rm net-lab-net
```

Remove only the **objects created by this lab**. If containers remain connected to the network, the Engine may refuse to remove it; check with `docker network inspect` instead of running system-wide prune commands.

## 14. Lab C: Verify Service Networking with Compose

Create a separate directory containing only `compose.yaml`:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18083:80"

  client:
    image: alpine:3.21
    command: ["sleep", "3600"]
```

### Step 1 — Start and Inspect Services

```bash
docker compose config
docker compose up -d
docker compose ps
```

Compose usually creates a network named `<project>_default`; the exact name depends on the project name. If port 18083 is already in use, pick another host port in the file and re-check the configuration.

### Step 2 — Test the Service Name Inside the Network

```bash
docker compose exec client \
  wget -qO- http://web:80/
```

If HTML is returned, the `client` container reached `web` on **internal port 80**. There is no need to call `web:18083` from the `client` container.

On the Engine host (or with appropriate Docker Desktop forwarding):

```bash
curl --fail http://127.0.0.1:18083/
```

This is **host → published port** communication, distinct from **container → service name** in the previous command.

### Step 3 — Inspect and Clean Up

```bash
docker compose ps
docker compose down
```

`down` removes the containers and network belonging to the lab project; it is not a command to run blindly on a project serving live users. Do not add `-v` mechanically, because on other projects with important named volumes that option can delete data.

## 15. Diagnose Connection Errors by Layer Instead of Random Trial and Error

For “cannot reach service” errors, separate **DNS**, **IP path**, **TCP/UDP port**, **listening process**, **firewall**, and **application logic**.

### 15.1. Useful Observation Commands

```bash
docker context show
docker ps -a
docker network ls
docker network inspect NETWORK_NAME
docker container inspect --format \
  '{{json .NetworkSettings.Networks}}' CONTAINER_NAME
docker container inspect --format \
  '{{json .NetworkSettings.Ports}}' CONTAINER_NAME
docker port CONTAINER_NAME
docker logs CONTAINER_NAME
```

`NETWORK_NAME` and `CONTAINER_NAME` are placeholders to replace. Read `.NetworkSettings.Networks` to see which networks the container is attached to, and `.NetworkSettings.Ports` to see actual published mappings; do **not** assume a port listed in the Dockerfile is published.

From a **debug container on the same network**, use a command suited to the image:

```bash
docker run --rm --network NETWORK_NAME \
  alpine:3.21 \
  wget -qO- http://SERVICE_NAME:PORT/
```

Replace `NETWORK_NAME`, `SERVICE_NAME`, and `PORT` with real targets. Tools like `wget`, `curl`, `nslookup`, `ip`, and `ss` are **not always present** in production images, especially distroless/scratch images. Use an approved debug image instead of casually installing packages into or elevating privileges on production containers.

### 15.2. Common Errors Table

| Symptom | Common cause | Appropriate check |
| --- | --- | --- |
| `Connection refused` calling `localhost:5432` from API container | `localhost` points to the API container itself | Use the DB service name on a shared Docker network |
| `bad address`/DNS failure on service name | Containers are on different networks, wrong alias/name, or different DNS config | `docker network inspect`, Compose service name |
| DNS resolves but TCP connection is refused | Target app is not listening or wrong port is used | `docker logs`, check listener and internal port |
| Host cannot reach `127.0.0.1:8080` | Not published, wrong host port, or daemon on another host | `docker port`, `docker context show` |
| Container has `EXPOSE 8080` but unreachable from host | `EXPOSE` is metadata only | Use `-p`/`ports` when needed |
| `-p` is set but host still cannot connect | App only binds `127.0.0.1` inside the container, or process error | Check listen address/logs and target port |
| Calling published port from another container fails | Confusing host port with container port | Call `http://service:CONTAINER_PORT` |
| Container cannot call host via `localhost` | Different network namespace | `host.docker.internal`/host gateway or suitable host address |
| `host.docker.internal` does not resolve on Linux | Engine lacks default mapping | Check `host-gateway` support, configure `--add-host` |
| Host name resolves but host service refuses connection | Host service binds loopback only, firewall, or wrong port | Check host listener and route path |
| Container reaches Internet by IP but not domain | DNS resolver/search/proxy error | Check container/daemon DNS and DNS connectivity |
| HTTP works but HTTPS fails | CA/TLS, proxy, clock, or SNI—not necessarily routing | TLS error, trust store, and host time |
| Published port unreachable from LAN | Published on loopback only, or firewall/cloud SG/router blocks it | Inspect publish host IP and inbound policy |
| Service unexpectedly public | `-p HOSTPORT:PORT` binds broadly | Bind `127.0.0.1` only or design controlled ingress |
| `docker compose restart` does not apply new ports | Old container was not recreated from updated config | `docker compose config`, controlled up/recreate |
| Hardcoded container IP stops working | Container recreation assigns a new endpoint | Use DNS service name |
| Two services use the same host port | Host port already occupied/conflict | Pick another host port; avoid publishing internal services |
| Multi-network container routes via wrong path | Multiple routes/gateways, network selection, or DNS aliases | Inspect endpoints, routes, policies |
| `--network none` has no Internet | Intentionally has no network beyond loopback | Choose a mode matching requirements; do not disable protections carelessly |
| Issue occurs only on Docker Desktop/remote Engine | VM forwarding, context, and host filesystem/network differ from native Linux | Verify daemon endpoint and Desktop/VM mechanics |

### 15.3. Five-Question Diagnostic Workflow

1. **Who is the source?** Host, container, external machine, or browser on a laptop?
2. **Who is the destination?** A container on the same network, the Docker host, or an Internet service?
3. **Where does the name/IP resolve?** Which namespace's `localhost`; is the service name on the network?
4. **Which port is being used?** **Internal container** port or **host published port**; TCP or UDP?
5. **Where is the path blocked?** Process not listening, DNS, route/NAT, firewall/security group, TLS, or authentication?

Only after answering these five questions should you decide whether to fix the Dockerfile, `ports` configuration, network attachment, host listener, or application. Do not use `--privileged`, `--network host`, or disabling firewalls as a “fix all network issues” trick.

## 16. Security When Opening Container Networks

Network constructs mainly establish **reachability**. They do not by themselves prove a service is secure.

### Principles for Reducing Attack Surface

- **Publish only necessary ingress.** Databases, caches, and admin APIs usually do not need public host ports.
- **Prefer binding host loopback** for services meant only for tooling on the host; also verify firewall policies, Engine version, and topology.
- **Use user-defined networks aligned with trust boundaries.** Do not attach every container to every network.
- **Encrypt and authenticate at the application layer** when required, including service-to-service traffic; do not rely solely on DNS names or network aliases.
- **Restrict egress** using firewalls, network policies, proxies, or appropriate network architecture. A container without published ports can still initiate outbound connections.
- **Do not hardcode secrets** in URLs, Dockerfile `ENV`/`ARG`, or logs; use secrets management.
- **Avoid Docker socket privileges or host mode** for untrusted workloads; access to the Docker daemon can yield broad privileges on the host.
- **Monitor logs and flow telemetry**; distinguish network errors from app/TLS errors for proper incident response.
- **Explicitly record Docker context and host IP** in runbooks/CI to avoid publishing or acting on the wrong daemon.
- **Check firewall and cloud security group rules** alongside Docker Engine configuration: Docker may manage its own forwarding rules; do not assume a simple host firewall rule blocks all published ports.

### Recognizing Risk Differences Across Environments

On a native Linux host, container bridges and the host firewall usually interact directly with kernel networking. On Docker Desktop, the Engine runs in a VM and Desktop handles port forwarding and file sharing separately. In rootless Docker, user-mode networking and port publishing rules can differ. On Swarm overlay, ingress/routing mesh has its own mechanics.

Therefore, do not copy `-p` settings or network drivers from dev to production without **verifying the actual packet path and access permissions**.

## 17. Production Communication Model Design Checklist

| Question | Required criterion |
| --- | --- |
| Which service must call which service? | Diagram of ingress/egress flows and internal ports |
| Which network driver do containers use? | Verified `bridge`, `host`, `overlay`, or other driver |
| Are there user-defined networks for service groups? | Stable names/aliases/service discovery |
| Does the container bind its listener on the right interface? | `0.0.0.0` or appropriate container IP, not accidentally loopback-only |
| Which ports must be published on the Docker host? | Intentional `hostIP:hostPort:containerPort` mappings |
| Which services are internal-only? | No unnecessary host published ports |
| Where does Docker Engine run? | Context/daemon endpoint and host firewall clearly documented |
| Do containers need to call the host? | Host gateway/Desktop mechanism, listening service, and matching policy |
| Is outbound Internet required? | DNS, proxy, NAT/routing, egress policy, CA trust |
| How do LAN/Internet clients enter? | Router, firewall, LB/reverse proxy, TLS, and authentication |
| Are container recreations/IP changes handled? | DNS names, reconnect/retry, readiness/health checks |
| Are cross-network connections designed? | Controlled gateway/proxy or multi-network attachments |
| Has it been tested on the target environment? | Linux/Windows, ARM/AMD64, Desktop/remote Engine, and security settings |
| Is there telemetry/diagnostics? | Logs, network inspect, DNS/TCP/TLS checks, tracing |
| What about resource limits and data policies? | CPU/RAM, volumes, host access, secrets, and backups as needed |

## 18. Self-Check Questions

1. Why does `localhost:5432` from an API container not automatically point to another PostgreSQL container?
2. How does `0.0.0.0` when an app listens differ from the destination IP a client must use?
3. For a bridge container, how do `veth`, the Linux bridge, and host routing participate in the packet path?
4. How can container A call container B on the same user-defined network if B has not published any ports?
5. Why is the default `bridge` less convenient for container-name DNS than a user-defined bridge?
6. Where should internal port `8080` and host published port `18080` each be used?
7. Does Dockerfile `EXPOSE 80` automatically let the host connect to port 80?
8. How does `docker run -p 127.0.0.1:18080:80` differ from `-p 18080:80` in bind scope?
9. Why should you not publish a database port on all network interfaces?
10. If Docker CLI uses a remote context, which host does `127.0.0.1:18080` refer to?
11. What conditions are required for a container to call a host service via `host.docker.internal` on Desktop and Linux?
12. Why might a host service listening only on `127.0.0.1` refuse connections from a bridge container via the gateway?
13. A container can reach the Internet, yet external clients cannot connect inbound: is that abnormal?
14. DNS resolves, but TCP gets `connection refused`: what should you diagnose?
15. How do Docker `bridge`, `host`, `none`, and `overlay` differ in their connectivity models?
16. Why can attaching an API to both `public-net` and `data-net` be useful yet still introduce risk?
17. In Compose, how do `ports` and `expose` differ in role?
18. When Compose recreates a service, why should you not depend on the service's static IP?
19. In the Nginx example, why do containers on the same network call `http://net-lab-published:80` instead of `:18080`?
20. What are three categories of causes that make HTTPS fail aside from routing/NAT?
21. Why can Docker Desktop, a remote Engine, and rootless Docker produce different networking results?
22. What verification steps are needed before exposing a service port to a LAN/Internet?

**Takeaway:** Start from **communication direction** and **network namespace**. **Container → container on the same user-defined network** normally uses **DNS names and internal ports**, without publishing. **Host or external client → container** on a bridge normally goes through a **host published port**, with scope determined by host IP, firewall, and routing. **Container → host** does not use the container's `localhost` as the host address; **container → Internet** typically passes through routing/NAT and does not need `-p`. Compose, Docker Desktop, remote Engines, network drivers, and security policies can change the actual path. To troubleshoot accurately, inspect **source, destination, DNS, port, route, and listening process** instead of blindly adding `-p` or turning off the firewall.
