# Multiple Networks per Container and Traffic Flow Separation

A Docker system has three roles: a web frontend receiving user requests, an API handling business logic, and a database storing data. The fastest approach might seem to be putting all three containers on the same Docker network. However, doing so allows the frontend to attempt direct connections to the database, even when the architecture requires all data access to go through the API.

A better approach is placing the **frontend and API on a front-tier network**, and the **API and database on a back-tier network**. The API joins **both networks simultaneously**, while the frontend and database attach only to the network matching their role. In Docker, this uses **multiple network attachments per container** to organize traffic flows.

This lesson belongs to the **Container Networking** chapter in the Docker module. It covers user-defined bridge networks, per-network identification and DNS, `docker network connect/disconnect`, how Compose declares multiple networks, connectivity testing, and critical security limits of the multi-network container model.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a container can join multiple Docker networks and hold a different IP address on each network.
2. Design a **front network → multi-network API → back network** topology to separate traffic flows.
3. Create, attach, and detach networks for containers using `docker network create`, `docker network connect`, and `docker network disconnect`.
4. Distinguish container names, network-scoped DNS aliases, endpoint IPs, loopback addresses, and host-published ports.
5. Inspect network attachments using `docker inspect`, `docker network inspect`, and tests from **the actual source container**.
6. Write Docker Compose configurations using multiple networks, `networks`, and `internal: true` appropriately.
7. Understand the limits of network segmentation: a container on two networks can actively forward data at the **application layer**, and adding networks alone does not create a complete security policy.
8. Diagnose errors involving DNS, wrong networks, routes/default gateways, bind addresses, port publishing, or network isolation.

## 1. What Does Joining Multiple Networks Mean for a Container?

On Linux Docker Engine, a standard container has its own **network namespace**. This namespace holds the container's network interfaces, IP addresses, routing table, and socket state. When a container attaches to a bridge-style Docker network, Docker creates an endpoint and corresponding network interface.

A container can hold multiple endpoints, for example:

```text
Container: api
  lo                      127.0.0.1
  interface on front_net  172.x.x.x
  interface on back_net   172.y.y.y
```

These IP addresses are examples only; **Docker may assign different values** based on subnets, network creation order, and IPAM settings.

**Key points to remember:**

- The container remains **a single container**, a single application process, and usually **one network namespace**; attaching another network does not turn it into two containers.
- Each network attachment has its own endpoint, IP, DNS aliases, and configuration for **that specific network**.
- Two containers can communicate directly over a Docker network when they share that network, the target app listens on the right address/port, and network policy permits it.
- A container on **two networks** can directly reach services on **both networks**, without placing every other container onto one shared network.

```mermaid
flowchart LR
    W["Web frontend"] --- F["front_net"]
    F --- A["API: attached to two networks"]
    A --- B["back_net"]
    B --- D["Database"]
```

In the diagram, frontend and database share no network. The API is the contact point between both sides.

**Important:** the diagram illustrates *network connectivity*, not that the API acts as an IP router or gateway by default. An API app can **receive an HTTP request on the front side and open a TCP connection to the database on the back side**. That is **application-layer** request handling, distinct from configuring the kernel to forward IP packets between two networks.

## 2. User-Defined Bridges Are the Right Starting Point

Docker usually provides a default `bridge` network, yet when building a multi-service system on one Docker Engine, prefer **user-defined bridge networks** for clearer container grouping and DNS.

Create two separate networks:

```bash
docker network create --driver bridge demo_front
docker network create --driver bridge demo_back
```

These are two Docker-managed networks on the **current Docker daemon**. Inspect them:

```bash
docker network ls
docker network inspect demo_front
docker network inspect demo_back
```

### Default Bridge vs. User-Defined Bridge

| Aspect | Default `bridge` network | User-defined bridge |
| --- | --- | --- |
| Network creation | Usually pre-created by Docker | `docker network create` or Compose |
| Container-name DNS | Lacks convenient automatic name resolution like user-defined bridges; legacy mechanisms have limits | Has embedded DNS for containers on the same network |
| Grouping containers by app | Less clear if multiple projects share it | Easy separation by front/back, environment, or project |
| Attaching/detaching while running | Less flexible than user-defined model | Supports `docker network connect/disconnect` |
| Communication policy | Depends on driver/daemon | Isolated by network at normal Docker bridge level; still verify other paths |

Docker runs embedded DNS for containers on user-defined networks, typically reachable via resolver **`127.0.0.11` inside the container**. A container can look up names of endpoints belonging to the networks it joins.

Do not treat container names as global DNS names: **name resolution is scoped by network**. A container attached only to `demo_front` cannot automatically resolve a service attached only to `demo_back`.

### Network Membership Does Not Mean No Host Internet Access

A standard user-defined bridge usually allows containers outbound access through Docker's routing/NAT when the host permits it. Do not assume “splitting into two bridges” blocks Internet access for each service. `internal: true`, firewall rules, proxies, and egress policies must be evaluated separately.

## 3. Flow-Separation Design: Web, API, and Database

Consider three services:

| Service | Attached networks | Designed traffic flow |
| --- | --- | --- |
| `web` | `front_net` | Sends requests to `api` |
| `api` | `front_net` and `back_net` | Receives requests from `web`; accesses `db` |
| `db` | `back_net` | Accepts data connections only from valid peers |

Expected paths:

```text
web → api  : Path exists via front_net
api → db   : Path exists via back_net
web → db   : No direct path in default bridge topology
```

The final statement is **conditional**: frontend has no attachment on `back_net` and no alternate path opened via the host, port publishing, proxies, routing, or special policies. Network topology is **one layer of separation**, not an unconditional security guarantee across every Docker/host setup.

### Why Must the API Sit on Both Networks?

Suppose the API needs to reach PostgreSQL over TCP 5432. If the API is only on the front network while the database is only on the back network, the API normally cannot resolve or connect directly to the database using `db`.

When the API attaches to the back network, that endpoint receives DNS for `db` on the back network. The API app still must:

- Have the right database hostname, port, and credentials.
- Use the required protocol/TLS settings.
- Listen only on the HTTP ports needed by `web`.
- Avoid offering endpoints that expose the database or allow arbitrary outbound requests from untrusted callers.

### A Multi-Network API Is Not Automatically a Firewall

The API container can actively connect to multiple services. If the app is compromised, an attacker can leverage the API's network access to attempt connections to the backend. Combine network segmentation with **authentication, authorization, secrets handling, least privilege, and monitoring**.

On the other hand, merely putting the API on two networks does **not cause Docker to enable IP forwarding between those networks**. Having an app on the API act as a reverse proxy, HTTP gateway, or TCP proxy is application-layer behavior; active IP forwarding requires separate configuration outside defaults.

## 4. Commands to Create, Attach, Detach, and Inspect Networks

### Launch a Container on One Network

```bash
docker run -d --name demo_api \
  --network demo_front \
  nginx:stable-alpine
```

Container `demo_api` is created on `demo_front`. Docker does not restrict containers to a single network.

### Attach Another Network to an Existing Container

```bash
docker network connect demo_back demo_api
```

After this command, `demo_api` participates in both networks. Inspect its attachments:

```bash
docker inspect demo_api \
  --format '{{json .NetworkSettings.Networks}}'
```

The output may include network names, IP addresses, gateways, MACs, and aliases, proving which networks the container currently joins.

### Inspect a Network from Docker Engine's View

```bash
docker network inspect demo_front
docker network inspect demo_back
```

In the output, examine the list of containers/endpoints connected to each network. This command and `docker inspect` complement one another:

- `docker inspect CONTAINER`: view of **which networks a container has**.
- `docker network inspect NETWORK`: view of **which endpoints/containers a network has**.

### Disconnect a Network

```bash
docker network disconnect demo_back demo_api
```

Once disconnected, the API's endpoint in `demo_back` is gone, affecting any network connections using that endpoint. Disconnecting a network can sever in-flight requests or active TCP connections; never treat it as a zero-impact operation merely because the container keeps running.

Reconnect if needed:

```bash
docker network connect demo_back demo_api
```

**Operational note:** `network connect/disconnect` modifies the runtime configuration of an existing container. When a container is recreated by Compose or another management tool, the declarative config governs network attachments—manual CLI edits may not persist.

## 5. Self-Contained Lab: Three Containers Across Two Networks

This lab uses **two public images**: `alpine:3.21` as a test client and `nginx:stable-alpine` as two HTTP services. Nginx here acts as a **simulated API** and **simulated HTTP backend**, **not a real database**; the goal is simply testing TCP/HTTP paths across networks.

Prerequisites: Docker Engine or Docker Desktop running Linux containers, permission to pull both images if not cached, and no existing resources named `netlab_front`, `netlab_back`, `netlab_web`, `netlab_api`, `netlab_data`. If those names already belong to another project, **rename every lab resource**, and never delete resources you do not own.

This lab **publishes no host ports** and requires no `--privileged` flags, making it safe for practicing connectivity topologies before configuring production.

### Step 1 – Create Two Separate Networks

```bash
docker network create --driver bridge netlab_front
docker network create --driver bridge netlab_back
```

Verify:

```bash
docker network inspect netlab_front \
  --format 'name={{.Name}} driver={{.Driver}}'

docker network inspect netlab_back \
  --format 'name={{.Name}} driver={{.Driver}}'
```

### Step 2 – Create Three Containers

Web container on the front network only:

```bash
docker run -d --name netlab_web \
  --network netlab_front \
  alpine:3.21 sleep 600
```

API container initially on front only:

```bash
docker run -d --name netlab_api \
  --network netlab_front \
  nginx:stable-alpine
```

Simulated backend container on back only:

```bash
docker run -d --name netlab_data \
  --network netlab_back \
  nginx:stable-alpine
```

At this point, `netlab_api` and `netlab_data` share no network. You do not need to edit Nginx config; its default page serves as the HTTP test endpoint.

### Step 3 – Attach API to the Back Network

```bash
docker network connect netlab_back netlab_api
```

Check network attachments:

```bash
docker inspect netlab_web \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect netlab_api \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect netlab_data \
  --format '{{json .NetworkSettings.Networks}}'
```

Expected results:

| Container | `netlab_front` | `netlab_back` |
| --- | --- | --- |
| `netlab_web` | Yes | No |
| `netlab_api` | Yes | Yes |
| `netlab_data` | No | Yes |

### Step 4 – Web Calls API by Name Over the Front Network

Alpine includes BusyBox `wget` in standard Alpine builds. Run an HTTP test from inside `web`:

```bash
docker exec netlab_web sh -c \
  'wget -q -O /dev/null http://netlab_api/ && echo WEB_TO_API_OK'
```

Expected output:

```text
WEB_TO_API_OK
```

No container IP or `-p 8080:80` is needed because the request travels **between two containers on the same user-defined bridge network**.

If `wget` is absent in a customized image variant, use an appropriate HTTP client tool or an authorized test image. Base conclusions on actual tests rather than assuming a command works purely from documentation.

### Step 5 – API Calls Backend Over the Back Network

```bash
docker exec netlab_api sh -c \
  'wget -q -O /dev/null http://netlab_data/ && echo API_TO_DATA_OK'
```

Expected output:

```text
API_TO_DATA_OK
```

Container `netlab_api` has DNS/endpoint presence on `back`, so it can find and reach `netlab_data`. This is the **API → backend** flow intended by the architecture.

### Step 6 – Web Has No Direct Path to Backend

```bash
docker exec netlab_web sh -c \
  'if wget -q -T 2 -O /dev/null http://netlab_data/; then
     echo UNEXPECTED_WEB_TO_DATA
     exit 1
   else
     echo EXPECTED_NO_DIRECT_PATH
   fi'
```

In this demo topology, `web` is only on `front` and `data` is only on `back`, so the test normally **cannot reach** the backend directly. Failure can happen at DNS because `web` does not know `netlab_data`, or at connection level depending on setup.

**Do not over-interpret:** this test proves **the specific path from `web` to `netlab_data`** failed in the current environment. A full security review must still evaluate IP routing, host port publishing, proxies, other networks, and access controls.

### Step 7 – Test Disconnecting API from Back

```bash
docker network disconnect netlab_back netlab_api
```

Re-test:

```bash
docker exec netlab_api sh -c \
  'if wget -q -T 2 -O /dev/null http://netlab_data/; then
     echo UNEXPECTED_API_TO_DATA
     exit 1
   else
     echo EXPECTED_DISCONNECTED
   fi'
```

API remains on `front` so `web` can still reach `http://netlab_api/`, while API loses direct reachability to the simulated backend. Reconnect:

```bash
docker network connect netlab_back netlab_api
```

Applications with long-lived connection pools or DNS caching must handle controlled disconnections and reconnections; do not assume every TCP session recovers automatically.

### Step 8 – Clean Up Only Lab Resources

Only after confirming these resources were created **by this lab** and are not used by another project:

```bash
docker rm -f netlab_web netlab_api netlab_data
docker network rm netlab_front netlab_back
```

`docker network rm` normally refuses to delete a network that still has attached endpoints. Do not run `docker system prune` or delete another project's networks to wrap up the lab.

**Expected outcome:** you can inspect one container belonging to two networks, verify two intended communication paths, and verify one path without a shared network attachment.

## 6. DNS Names and Aliases Are Network-Scoped

User-defined networks provide embedded DNS so containers communicate by name instead of fragile IP addresses.

In the lab:

- `netlab_web` resolves `netlab_api` over `netlab_front`.
- `netlab_api` resolves `netlab_data` over `netlab_back`.
- `netlab_web` gets no automatic DNS record for `netlab_data` if the two share no network.

### Difference Between IPs and Service Names

When containers recreate, IP addresses can change. Services should therefore configure:

```text
API_URL=http://api:8080
DATABASE_HOST=db
DATABASE_PORT=5432
```

rather than hardcoding `172.x.x.x`. These values are illustrative; DNS works only when services share the right network and the real app listens on the right port.

Docker/Compose can assign distinct **network aliases** per attachment. For example:

```bash
docker network connect --alias backend-api netlab_back netlab_api
```

Run this only when `netlab_api` is **not already** attached to `netlab_back`; if already attached, disconnect first or set it cleanly during setup rather than running `connect` twice blindly. The alias `backend-api` applies only on the network to which it was attached.

**Avoid duplicate aliases:** if multiple endpoints share one alias on a network, the name can resolve to multiple addresses/endpoints without guaranteeing a single fixed container. Do not assign ambiguous shared aliases to services with distinct roles.

### Loopback Addresses Are Not Other Containers' Addresses

`localhost` or `127.0.0.1` inside a container points to **that container's own network namespace**. If `web` calls `http://localhost:8080`, it does not call an API in another container.

On a Docker user-defined bridge, use the **service/container/alias name** and the port the target process actually listens on. An app bound only to `127.0.0.1` inside a container cannot accept connections from other containers via its bridge interface IP. To serve peers on an attached network, the app usually must listen on `0.0.0.0` or the matching interface address, paired with proper access controls.

## 7. Internal Ports, `EXPOSE`, and Port Publishing Are Not Network Membership

A common mistake is thinking “I added API to the back network and the database still can't be reached—I must need to publish port 5432.” In reality, two containers on the same network communicate directly over the **container port**, without opening a port on the host.

### Three Things to Distinguish

| Configuration | Effect | Needed for two containers on the same network to talk? |
| --- | --- | --- |
| App listening on a port | Process actually accepts connections | **Yes**, on the right address/port |
| Dockerfile `EXPOSE 8080` | Metadata documenting the expected app port | **Not required**; does not create a listener or publish |
| `docker run -p 8080:8080` / Compose `ports` | Publishes a container port through a host IP/port | **No** for standard container-to-container communication |
| Shared network attachment | Provides connectivity on the appropriate network | Usually **required** for direct name-based access in bridge topology |
| Firewalls, auth, TLS | Restrict and protect traffic flows | Must be assessed based on operational risk |

Example for host access to a container's Nginx:

```bash
docker run -d --name web-publish-demo \
  --network demo_front \
  -p 127.0.0.1:8080:80 \
  nginx:stable-alpine
```

`127.0.0.1:8080:80` requests publishing container port 80 onto the **Docker daemon host's loopback** as supported by the backend. That is a **host → container** path, distinct from `web` on the same network calling `http://web-publish-demo:80`.

**Security warning:** publishing on `0.0.0.0`/all interfaces can expose a service more broadly than intended depending on firewalls and environment. Even for loopback on Docker Desktop or certain Engine versions/paths, verify reachability from external machines in the actual environment. Never rely on a short port notation alone to assume the Internet cannot reach a service.

### Two Networks Do Not Close Published Ports

If backend `db` attaches only to `back` yet you publish its DB port to the host, clients outside the Docker networks **can still gain a path through the host** if host policy allows. That undermines the goal of “frontend cannot reach DB directly” through a side path.

Internal data services usually **need no `ports`**—only the back network attachment and application config. Use published ports only for controlled admin needs with source restrictions and authentication.

## 8. Docker Compose: Declare Front/Back in Desired-State Configuration

In multi-service applications, Compose lets you declare network membership instead of running manual `docker network connect` commands after startup.

Self-contained three-service example similar to the lab:

```yaml
services:
  web:
    image: alpine:3.21
    command: ["sleep", "3600"]
    networks:
      - front

  api:
    image: nginx:stable-alpine
    networks:
      front:
        aliases:
          - public-api
      back:
        aliases:
          - internal-api

  data:
    image: nginx:stable-alpine
    networks:
      - back

networks:
  front:
    driver: bridge
  back:
    driver: bridge
```

Run in the directory containing `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Test from `web`:

```bash
docker compose exec web sh -c \
  'wget -q -O /dev/null http://api/ && echo WEB_TO_API_OK'
```

Test from `api`:

```bash
docker compose exec api sh -c \
  'wget -q -O /dev/null http://data/ && echo API_TO_DATA_OK'
```

By default, Compose prefixes network names with the **project name**, e.g., `myproject_front` and `myproject_back`. Do not assume a Docker network named literally `front` will exist unless `name` is explicitly set. Always run `docker compose config` and `docker network ls` to inspect real names.

### Different Aliases per Network

In the example, `api` has alias `public-api` on `front` and `internal-api` on `back`. Aliases are **network-scoped**:

- `web` on `front` finds `api` or `public-api`.
- `data` on `back` finds `api` or `internal-api`.
- `web` **does not automatically find** `internal-api` just because that alias is configured on the `back` attachment.

Default service names suffice for most Compose stacks; use aliases when internal domain compatibility or distinct role names are needed.

### Clean Up Compose Without Deleting Unrelated Data

```bash
docker compose down
```

This removes containers and project-created networks per Compose behavior, without necessarily removing external networks or named volumes. Never pass `docker compose down -v` if the project holds data to keep. In production, avoid running stop/remove commands merely to inspect networking.

## 9. `internal: true`: Restricting External Access for a Network

Compose supports the `internal` attribute on network declarations:

```yaml
networks:
  front:
    driver: bridge
  back:
    driver: bridge
    internal: true
```

An internal network aims to **isolate that network from external connectivity via the Docker network driver**, rather than creating a bridge with typical outbound access.

This is a helpful design tool for data tiers, though its limits must be clear:

- Services attached only to an internal `back` network typically lack normal outbound routes through that network.
- A **multi-network** service like `api` still holds an attachment on `front`; it may still have external paths through `front` if `front` allows them.
- `api` can accept a request on `front` and open a connection to `data` on `back`. `internal: true` does not block application-layer logic.
- Do not treat `internal: true` as database authentication, a complete egress policy, or a guarantee against access via the host, daemon, or published ports.
- Network isolation can be affected by Docker Engine configuration, firewalls, and network backends. Test in the target deployment environment.

**Do not set `internal: true` if backend services must reach the Internet for updates, external APIs, telemetry, or external DNS without an alternate design.** Provision explicit egress paths rather than opening everything up for one small feature.

## 10. To What Extent Can a Dual-Network Container “Bridge” Two Networks?

Here you must distinguish **reachability** from **forwarding**.

### Reachability: The API Itself Talks to Both Networks

A process running inside `api` can open sockets to `web` on `front` or to `database` on `back`. Receiving an HTTP request from `web` and executing a SQL query against `db` is legitimate application traffic.

```mermaid
flowchart LR
    C["Web client"] -->|"HTTP request"| A["API application"]
    A -->|"SQL query"| D["Database"]
    D -->|"SQL result"| A
    A -->|"HTTP response"| C
```

This is **data exchange mediated by application logic**. There is no requirement for `web` to reach the backend IP.

### Forwarding/Proxy: The App Can Unintentionally Open a Path

If the API runs an HTTP proxy without restricting destinations, a client on `front` can send requests causing the API to reach backend resources. Similarly, an app vulnerable to SSRF can become a pivot to scan or hit internal services.

In those scenarios, **network separation is not enough**: enforce URL allowlists, request authentication, database permissions, secrets hygiene, and hardening of multi-network services.

### IP Routing Is Not Automatically Configured Between the Two Networks

Do not infer that “API has two network interfaces” means Docker immediately routes raw IP packets from `front` to `back`. Making a container act as an IP-layer router requires IP forwarding, routing, firewall/NAT rules, and appropriate kernel/network privileges. Docker does not turn every multi-network container into an open IP router for all peers by default.

Conversely, never treat the lack of default IP forwarding as a security guarantee: **other paths** such as published ports, host routing, reverse proxies, or multi-network applications can still bridge traffic.

## 11. Default Gateways and Multiple Outbound Paths

When a container attaches to multiple networks, it can have:

- Multiple IP addresses across different subnets.
- Direct routes to the subnets its interfaces belong to.
- One selected **default gateway** for destinations outside directly connected routes, depending on Docker network/endpoint settings.

In some environments, attaching or detaching a network can **change the selected default gateway**. If the application relies on a specific egress path (proxy, registry, monitoring), that shift can break connectivity even when DNS still works.

### Practical Observation

On an image containing the `ip` tool:

```bash
ip address
ip route
```

Inside the corresponding container:

```bash
docker exec CONTAINER sh -c 'ip route'
```

If the image lacks `ip` or is distroless, use an authorized test container or read endpoint details with `docker inspect`; do not install an entire networking toolchain into a production image just for one debug session.

Compatible Docker Engine/Compose versions support gateway priority per network attachment, such as **`gw-priority`** in CLI and **`gw_priority`** in Compose. Verify support and syntax in your running version before using it. Do not confuse Compose `priority` with `gw_priority`: startup/connection ordering does not automatically determine the default gateway.

### The Default Route Does Not Govern Traffic to Every Service

If `api` has an endpoint in `back_net`, it normally has a direct route to the `back` subnet. Packets to a database IP in that subnet exit via the `back` interface even if the default gateway points via `front`. When diagnosing egress, distinguish:

- Traffic to a network's **direct subnet**.
- Traffic to the **Internet or external networks** via the default route.
- Custom routes added by your organization or network driver.

## 12. Network Lifecycle and Runtime Configuration Changes

A container can attach or detach networks without rebuilding its image:

```bash
docker network connect demo_back demo_api
docker network disconnect demo_back demo_api
```

There are three operational consequences:

1. **Active connections:** sockets, database pools, or streams relying on a detached endpoint can drop. Apps need proper retries and healthchecks.
2. **IP/DNS:** when endpoints change, IP addresses, routes, and DNS/alias records can change. Never hardcode IPs in application configuration.
3. **Declarative drift:** if Compose defines `api` only on `front` and an operator runs `connect back` via CLI, the next recreate restores the topology from `compose.yaml` and discards the manual attachment.

Changing network membership is an architectural/operational change, not merely a temporary fix command. To persist changes, update Compose or your managed orchestrator config.

### When Do Multiple Environments Need Separate Networks?

Networks `staging_front` and `production_front` are two separate Docker networks if created independently. Yet sharing a single Docker Engine still shares management/host planes, so this is not isolation equivalent to two separate machines or infrastructure accounts. For sensitive workloads, consider host/cluster-level boundaries and organizational policy.

## 13. Not Every Network Driver Shares the Same Model

This lesson focuses on **user-defined bridge networks** on Linux Docker Engine. Docker has other modes/drivers:

| Mode / driver | Context | Multi-network container notes |
| --- | --- | --- |
| `bridge` | Connectivity among containers on one Docker Engine | Best suited for front/back labs and local Compose |
| `overlay` | Communication across multiple Docker hosts in Swarm or compatible overlay infrastructure | Requires matching infrastructure/control plane; cannot be replaced by a local bridge |
| `host` | Container shares the host's network namespace (on supported environments) | Lacks per-bridge interface model as in the lab; port publishing behaves differently |
| `none` | Container has no standard Docker network connectivity beyond loopback | Not a model for containers needing multiple attachments |
| `macvlan` / `ipvlan` | Connects containers to external L2/L3 networks per network design | Requires physical/switch/router, host reachability, and policy setup |
| Other network plugins | Networks managed by platforms/CNIs/plugins | DNS, routing, and policies depend on the driver |

Do not assume user-defined bridge commands or DNS behavior apply identically to every driver. In particular, **two bridges on two separate Docker hosts do not automatically form one shared network**. Multi-host deployments require overlays or suitable connectivity, discovery, and routing solutions.

## 14. Security and Least-Privilege Network Design

Separating networks limits how many containers have direct reachability, yet production architectures require defense in depth:

- **Attach services only to networks they genuinely need.** Web does not need `back` if all data access flows through the API.
- **Limit port publishing.** Do not publish databases on all host interfaces just so the API can reach the DB.
- **Do not place blind trust in a multi-network API.** Because the API can reach `back`, restrict its database permissions, secrets, and outbound connections.
- **Encrypt and authenticate communication appropriately.** Docker bridge does not replace TLS/mTLS or application authentication.
- **Minimize container privileges:** avoid `--privileged`, `NET_ADMIN`, or the Docker socket unless strictly required; constrain syscalls/capabilities and filesystems by policy.
- **Control egress:** if a container needs no Internet, consider `internal`, firewalls, and egress policies; verify from the actual service.
- **Monitor flows and audit changes:** record topologies, endpoints, failed connection logs, Docker network/Compose changes, and deployed versions.
- **Do not treat DNS as an access control mechanism.** Failing to resolve `db` does not guarantee every IP, host, or proxy path is blocked.
- **Separate data and runtime permissions:** network separation does not replace file, volume, IAM, or database authorization.
- **Avoid ambiguous configurations:** use clear network/alias names, intentional default gateways, and no conflicting names across projects.

A good design has **small, explainable, verifiable communication paths**—not the diagram with the highest number of networks.

## 15. Diagnosing When a Container Connects to the Wrong Service

When errors occur, identify the **source container, target container, target port, and exact network**. Do not test solely with `curl localhost` from the host, as that follows a different path than container-to-container requests.

```mermaid
flowchart TD
    A["Cannot reach service"] --> B["Record source, target, hostname, port"]
    B --> C["docker inspect / network inspect"]
    C --> D{"Shared network?"}
    D -->|"No"| E["Fix network membership/Compose"]
    D -->|"Yes"| F["Test DNS resolution from source container"]
    F --> G{"Hostname resolves properly?"}
    G -->|"No"| H["Check alias, scope, Compose names"]
    G -->|"Yes"| I["Test TCP/HTTP to target port"]
    I --> J{"Connects?"}
    J -->|"No"| K["Check listener bind, port, firewall, route, policy"]
    J -->|"Yes"| L["Check app: auth, TLS, protocol, timeout"]
```

### Inspection Command Set

```bash
docker context show
docker network ls
docker network inspect NETWORK
docker inspect CONTAINER --format '{{json .NetworkSettings.Networks}}'

# If the container includes suitable tools:
docker exec CONTAINER sh -c 'cat /etc/resolv.conf'
docker exec CONTAINER sh -c 'nslookup SERVICE'
docker exec CONTAINER sh -c 'wget -q -O /dev/null http://SERVICE:PORT/ && echo OK'
```

Replace `NETWORK`, `CONTAINER`, `SERVICE`, and `PORT` with real values. Do not assume production containers include a shell, `nslookup`, or `wget`. Use an authorized diagnostic container on the same network, or observe via application logs and healthchecks.

### Common Symptoms Table

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| `Could not resolve host: db` | Source container not on `db`'s network, wrong alias, or service not attached | `docker inspect` both containers, `docker network inspect`, DNS from source |
| `Connection refused` | Reached destination host, but no listener on port or bound to loopback only | Check app `listen`, container port, logs |
| Connection timeout | Network path, firewall, egress policy, route, or unresponsive service | Test DNS and TCP separately; check routing/policy |
| Host reaches `localhost:8080`, another container fails on `localhost:8080` | Loopback belongs to each container's namespace | Call via service name on shared network |
| Containers share a network yet fail to connect by IP | Listener, firewall, policy, or network driver—not just DNS | Check app and actual endpoint IP |
| Adding a network breaks app egress | Default gateway/route shifted | Inspect routes and gateway priority |
| Docker Compose service shows unexpected network name | Compose prepends project prefix | `docker compose config`, `docker network ls` |
| Using `-p` yet data service still cannot communicate | Publish is host → container; root issue may be listener/network/auth | Test direct container-to-container path |
| `internal: true` yet API still reaches Internet | API joins another network with egress | Inspect all attachments and routes |
| Service DNS returns multiple different IPs | Multiple replicas or duplicate aliases | Check endpoints, aliases, and load-balancing expectations |
| Updated image yet container stays on old network | Container not recreated or config drift | Inspect container ID and active Compose config |
| Connection drops after `docker network disconnect` | Endpoint/route removed while connections were open | Log changes, reconnect/retry, inspect pools |
| No traffic between two separate hosts | User-defined bridge spans only one Docker daemon | Design overlay/VPN/routing/service discovery |
| Web still reaches DB even though it is only on front network | DB published to host or another proxy/route exists | Inspect all networks, ports, host policy, DNS/IPs |

### Layer-by-Layer Error Separation

**Name does not resolve:** start with membership/DNS/aliases. **Name resolves yet TCP handshake fails:** check listener, port, and network path. **TCP connects yet HTTP/SQL fails:** check authentication, TLS, schema, app logic, and timeouts. Separating layers prevents deleting or rewriting Docker networks when the real bug is a database password or application route.

## 16. Self-Check Exercises

**Exercise 1 – Two-network diagram.** Given `web` on `front` only, `api` on `front` and `back`, and `db` on `back` only: which services share attachments? Why can `api` connect to `db` while `web` should not connect directly?

**Exercise 2 – DNS inside containers.** Web runs in container A with `API_URL=http://localhost:8080`, while API runs in container B on the same user-defined bridge. Why can't web reach the API? How should the hostname be fixed?

**Exercise 3 – Runtime attachment.** A container is running on `front`. Write the commands to attach `back`, verify the result, and detach `back`. What can happen to active TCP connections using `back`?

**Exercise 4 – Port publishing.** DB is on `back` yet has `ports: ["5432:5432"]`. Analyze why network isolation is no longer sufficient to claim only the API can reach the DB.

**Exercise 5 – Compose aliases.** API has alias `public-api` on `front` and `internal-api` on `back`. Web is on `front` only. Which alias can web rely on? Why are aliases not global DNS names?

**Exercise 6 – Internal network.** API joins both `front` (with external egress) and `back` (`internal: true`); DB joins `back` only. Does making `back` internal guarantee the API cannot access the Internet? Why or why not?

**Exercise 7 – Routing.** After attaching another network, the API still resolves the DB's name, yet a request to an external service times out. Which gateway/routes and networks will you inspect first?

**Exercise 8 – Security.** Web cannot resolve the DB's name, yet the API exposes `/proxy?url=...` allowing arbitrary outbound requests. What risk exists despite separated network topology?

**Exercise 9 – Two Docker hosts.** Host A has a user-defined bridge named `front`, and Host B also has a bridge named `front`. Are containers on both hosts automatically on the same network? When is overlay or another connectivity layer required?

### Answer Key Outline

1. Web–API share `front`, API–DB share `back`; web and DB share no network. API talks to both sides at the application layer.
2. `localhost` inside `web` is `web` itself. Use the API's service/container name or alias on the shared network and the API's listening port.
3. `docker network connect back CONTAINER`, inspect with `docker inspect`, then `docker network disconnect back CONTAINER`. Active TCP sessions may drop.
4. `ports` opens a host-level path outside `back` membership depending on firewalls and bind address; avoid publishing DB unnecessarily and enforce auth/TLS.
5. Web uses `api` or `public-api` in `front` scope; `internal-api` belongs to the `back` attachment.
6. No. API can route outbound via `front`; `internal` restricts external paths on `back` itself without preventing a multi-network API from having egress.
7. Inspect `docker inspect` for all networks, API's routes/default gateway, egress policies, and gateway priority on your Engine/Compose version.
8. SSRF/open proxy can let `web` or an attacker abuse the API to reach the DB or internal services; require auth, allowlists, least privilege, and egress controls.
9. No. Two local bridges belong to two separate daemons; an overlay network or suitable routing/discovery system is needed.

## Key Takeaways

**A container can join multiple Docker networks, with each attachment maintaining its own address and DNS scope.** Using two user-defined bridges to separate `web → API` and `API → database` is a practical architectural pattern. `docker network connect/disconnect` adjusts attachments at runtime, while Compose declares and reproduces topologies consistently.

However, **network separation does not automatically build an absolute firewall**: published ports, host routing, proxies, multi-network applications, and Docker daemon privileges can create additional paths. Verify with `docker inspect`, `docker network inspect`, DNS, and live connection tests **from the actual source container**, and pair segmentation with authentication, TLS, egress controls, and least privilege.

When an architecture is clearly defined in Dockerfiles/Compose, tested in the target environment, and paired with plans for route/DNS changes during membership updates, you gain tighter control over component communication, reduce exposure of data services, and troubleshoot Docker deployment issues far more effectively.
