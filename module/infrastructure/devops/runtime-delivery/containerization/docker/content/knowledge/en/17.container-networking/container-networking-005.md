# Attaching or Detaching Containers from a Network

In a multi-container system, a web application may need access to a user-facing network and an internal network hosting a database. A diagnostic container may need to be attached temporarily to a backend network for troubleshooting, then detached once the investigation finishes. These operations do not require rebuilding a Docker image: Docker can **connect or disconnect a running container from a user-defined network**.

The two central commands are `docker network connect NETWORK CONTAINER` and `docker network disconnect NETWORK CONTAINER`. They modify a **container's network endpoints** without altering image contents, adding application authentication, or creating host port mappings.

This lesson belongs to the **Container Networking** chapter of the Docker module, tying into Docker Engine, the bridge driver, network namespaces, embedded DNS, Compose, network isolation, security, and operations. Learners will directly observe connectivity to a service **appear or disappear** as network membership changes, and verify actual state rather than relying on assumptions.

> **Environment:** Examples use Linux containers on Docker Engine/Docker Desktop and two user-defined bridge networks on the **same Docker daemon**. Commands run via the Docker CLI without requiring host firewall edits or external network admin rights. Create/remove only objects prefixed with `net-lab-`; never run detachment operations on live production workloads.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish a **network** from an **endpoint**, **per-network IPs**, **DNS aliases**, and **host port publishing**.
2. Use `docker network create`, `docker network connect`, and `docker network disconnect` in the proper order.
3. Observe a container attached to **multiple networks simultaneously**, each with its own IP and scoped name resolution.
4. Verify connectivity state using `docker network inspect`, `docker inspect`, DNS, and HTTP.
5. Know when `--alias`, `--ip`, or `--gw-priority` are needed, along with the risks of static configuration.
6. Declare stable topologies in Docker Compose instead of relying on temporary CLI changes that can be lost when services recreate.
7. Avoid accidentally detaching a container from the only network it depends on, which disrupts active connections.

## 2. What Is Network Membership Really?

Each Docker network has its own driver and configuration, such as subnet, gateway, DNS, or driver options. A container can hold **multiple network attachments**, much like a machine with multiple network interfaces. Whenever it attaches to a compatible network, Docker creates an endpoint on that network and assigns an IP via IPAM.

```mermaid
flowchart LR
    U["User or proxy"] --> FRONT["Network front<br/>user-defined bridge"]
    FRONT --> WEB["Container web<br/>front endpoint: IP A"]
    WEB -->|"back endpoint: IP B"| BACK["Network back<br/>user-defined bridge"]
    BACK --> DB["Container db<br/>back endpoint: IP C"]
    DEBUG["Container debug"] -. "docker network connect back debug" .-> BACK
    DEBUG -. "docker network disconnect back debug" .-> OUT["No longer has back endpoint"]
```

In this example:

- Container `web` sits on both networks and can call frontend and backend within applicable policies.
- Container `db` sits only on the backend network and **does not need its database port published to the host** for `web` to reach it.
- The debug container joins backend only when needed; disconnecting it removes direct reachability and backend DNS names over that network.
- Sharing a network gives containers packet transport where permitted, but **does not replace application-layer authentication, encryption, or access control**.

### 2.1. One Container, Multiple Endpoints

When attaching `web` to another network, Docker **does not create a second container** or rebuild the image. The existing container receives an additional network endpoint and corresponding route.

| Component | Example | Changes on connect/disconnect? |
| --- | --- | --- |
| Image | `busybox:1.36` | No |
| Container ID and process | `net-lab-client` running `sleep` | Container is not recreated; process normally keeps running |
| Network membership | `net-lab-front`, `net-lab-back` | **Yes** |
| Container IP per network | A separate IP on each bridge network | **Added/removed/may change** |
| DNS alias on the network | `diagnostic-client` | Appears or disappears with the endpoint |
| Docker volumes/bind mounts | `/data` | Unchanged by these two network commands |
| Host port mapping | `-p 127.0.0.1:8080:80` | Not created automatically by `network connect` |

Dynamically allocated IPs **should not be hardcoded** in application config: when a container disconnects and reconnects, recreates, or gets a reassigned endpoint, its IP can change. Prefer service/container names or aliases on user-defined networks when appropriate.

## 3. Prerequisite: Choose the Right Network Type

Docker provides different network drivers and modes. For this lab and many applications on **a single Docker daemon**, a user-defined `bridge` is the simplest choice:

| Network / driver | Behavior regarding attach/detach |
| --- | --- |
| **User-defined bridge** | Docker manages endpoints, embedded DNS by name/alias, and supports attaching/detaching running containers |
| Default `bridge` | Default bridge when `--network` is omitted; lacks automatic container-name resolution like user-defined bridges (aside from legacy `--link`); detaching from default bridge behaves differently and often requires recreating with different settings |
| `overlay` | Used for multi-host setups where configured; attaching standalone containers requires an `attachable` network if applicable |
| `host` | Container shares the host's network namespace in supported environments; **not** a standard bridge with separate endpoints to add/detach like this lab |
| `none` | Provides no standard network connectivity; not used as a service-exchange bridge |
| `macvlan`, `ipvlan`, and plugins | Layer 2/3 structures, addressing, and rules of their own; require specific subnet/routing/driver designs |

**Do not use `--link` as a new service discovery mechanism.** On a user-defined bridge, Docker provides automatic DNS so containers on the same network resolve names/aliases. `docker network connect` is useful because user-defined bridges support adding or removing endpoints on a running container without deleting it.

### 3.1. `network connect` Differs from Port Publishing

`docker network connect net-lab-back net-lab-client` connects an **internal Docker network**; it is not equivalent to:

```bash
docker run -p 8080:80 image-name
```

`-p` instructs Docker to publish a container port to a **host** address/port. Another container on the same user-defined network normally calls the service via `http://service:CONTAINER_PORT` **without `-p`**. Conversely, having `EXPOSE 80` in a Dockerfile neither attaches a new network nor publishes a port to the host.

## 4. CLI Syntax for Attaching and Detaching

```bash
# Attach a container to an existing network.
docker network connect [OPTIONS] NETWORK CONTAINER

# Detach a running container from a network.
docker network disconnect [OPTIONS] NETWORK CONTAINER
```

In both commands, `NETWORK` can be a network name or ID and `CONTAINER` can be a container name or ID. **The order is NETWORK then CONTAINER**, not the reverse.

### 4.1. Key Options of `network connect`

| Option | Function | Notes |
| --- | --- | --- |
| `--alias NAME` | Adds an alternate DNS name **on this network** | Not a public hostname; multiple containers can share an alias |
| `--ip IPV4` | Chooses an IPv4 address on the target network | Requires matching subnet/IPAM and available IP; manage conflicts |
| `--ip6 IPV6` | Chooses an IPv6 address | Network must have IPv6 configured |
| `--gw-priority N` | Sets the endpoint's gateway priority; highest priority becomes default | Do not rely on `eth0` or attach order to infer the default route |
| `--driver-opt KEY=VALUE` | Sets driver-specific endpoint options | Use only when you understand driver and Engine version support |
| `--link` | Legacy linking mechanism | Not recommended for new designs |

`docker network disconnect` offers `-f`/`--force`. Consider it only when an endpoint cannot detach normally and you have inspected the container, network, and active connections. **Never use `--force` as a routine action on live systems.**

In the Docker CLI, **the container needs to be running to disconnect** from a network; if stopped, use the proper reconfiguration/recreation workflow rather than assuming live detach is always valid. When stopped and started again, Docker attaches the container to its configured networks and may reassign IPs based on current state.

### 4.2. Commands to Inspect Networks

```bash
docker network ls
docker network inspect net-lab-back
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client
docker network inspect --format '{{json .Containers}}' net-lab-back
```

These are **example** commands; run them only after creating the lab objects. `docker network inspect` shows subnets, gateways, and participating containers; `docker inspect` on a container shows endpoints, IPs, gateways, aliases, and per-network details. Distinguish **the network existing** from **the container actually being attached to it**.

## 5. Lab 1 — Create Two Isolated Networks and Observe Before Connecting

This lab opens no host ports. We create:

- `net-lab-front`: frontend network for a client container.
- `net-lab-back`: backend network hosting an HTTP service.
- `net-lab-db`: BusyBox container running an HTTP server on port 8080 **inside the backend network**.
- `net-lab-client`: client container initially **only on the frontend network**.

### 5.1. Create Two User-Defined Bridge Networks

```bash
docker network create --driver bridge net-lab-front
docker network create --driver bridge net-lab-back

docker network ls
docker network inspect --format '{{json .IPAM.Config}}' net-lab-front
docker network inspect --format '{{json .IPAM.Config}}' net-lab-back
```

Docker usually assigns suitable subnets for each network from configured pools. **Do not copy illustrative IPs and hardcode them**: read the actual IPAM and endpoints on your machine.

### 5.2. Run the Backend HTTP Server

```bash
docker run -d --name net-lab-db \
  --network net-lab-back \
  busybox:1.36 \
  sh -c 'mkdir -p /www && printf "backend-ok\n" > /www/index.html && exec httpd -f -p 8080 -h /www'

docker ps --filter name=net-lab-db
docker logs net-lab-db
docker port net-lab-db
```

`httpd` is BusyBox's HTTP server applet; it serves `/www/index.html` on port 8080. **No `-p`** is in the command, so `docker port net-lab-db` lists no host mappings. If your BusyBox build/variant omits `httpd`, choose a pre-verified HTTP server image or substitute another internal service rather than treating a missing applet as a Docker network bug.

### 5.3. Run the Client on the Frontend Network

```bash
docker run -d --name net-lab-client \
  --network net-lab-front \
  busybox:1.36 sleep 3600

docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-db
```

Before connecting, the two containers **do not share** a user-defined bridge network. Test DNS from the client with an error-handling command:

```bash
docker exec net-lab-client sh -c \
  'if nslookup net-lab-db >/dev/null 2>&1; then echo "unexpected-name-resolution"; else echo "backend-not-on-client-network"; fi'
```

Expected result in a lab without custom DNS is `backend-not-on-client-network`. Avoid using `ping` alone to verify application connectivity because ICMP may be blocked in some environments even when TCP works.

> **Core takeaway:** Without sharing a user-defined bridge, Docker DNS does not expose the backend container name to a client on the frontend. On a host with custom routing or published ports, other paths could exist; this lab uses two separate bridges with no published ports.

## 6. Lab 2 — Attach a Running Container to a Second Network

Keep `net-lab-client` running and execute:

```bash
docker network connect net-lab-back net-lab-client

# Confirm client now has endpoints on both front and back.
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client
docker network inspect --format '{{json .Containers}}' net-lab-back

# Test Docker DNS and the HTTP service on the back network.
docker exec net-lab-client nslookup net-lab-db
docker exec net-lab-client wget -qO- http://net-lab-db:8080/
```

Expected HTTP response:

```text
backend-ok
```

**Why does it work?**

1. `network connect` creates a new endpoint for `net-lab-client` on `net-lab-back`.
2. The client keeps its endpoint on `net-lab-front`; it is not moved from front to back.
3. User-defined bridge Docker DNS lets containers on the shared network resolve `net-lab-db`.
4. The HTTP server actually listens on port 8080 **inside the container**, so the client calls `http://net-lab-db:8080`.
5. There is no `docker run -p`; this port **does not need** to be published to the host.

```mermaid
flowchart TD
    F["net-lab-front"] --- C["net-lab-client"]
    C --- B["net-lab-back"]
    B --- D["net-lab-db<br/>HTTP :8080"]
    C -->|"wget http://net-lab-db:8080/"| D
    X["Docker host"] -.->|"No -p<br/>no host mapping in lab"| D
```

### 6.1. Reading Endpoint Information Correctly

In `docker inspect` output, `.NetworkSettings.Networks` is an object keyed by **network name**, such as `net-lab-front` and `net-lab-back`, each containing `IPAddress`, `Gateway`, `Aliases`, and related fields depending on Engine version.

A container **does not have a single IP shared across all networks**. When an app sends packets to the backend, routing uses the destination address and the container's connected networks. Process port `8080` remains the service's internal container port—connecting does not turn it into host port 8080.

## 7. Lab 3 — Network-Scoped DNS Aliases

`docker network connect --alias` adds a secondary DNS name on the newly attached network. To see this clearly, first disconnect the client from backend (it remains on frontend):

```bash
docker network disconnect net-lab-back net-lab-client
docker network connect --alias diagnostic-client net-lab-back net-lab-client
```

From the backend container, look up the client's alias:

```bash
docker exec net-lab-db nslookup diagnostic-client
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client
```

The alias `diagnostic-client` is registered **only on `net-lab-back`**. A container attached only to `net-lab-front` cannot use back's DNS to resolve this alias under default service discovery.

| Name | Scope and meaning |
| --- | --- |
| `net-lab-client` | Container name resolvable by containers sharing a compatible user-defined network |
| `diagnostic-client` | Alias assigned when attaching to `net-lab-back` |
| `localhost` | Loopback of the **currently executing container**, never pointing to a neighboring container |
| IP `172.x.x.x` | Address assigned on one network; can change and should not be used as a stable identifier |
| Host published port | Mechanism for access via host address/port, distinct from Docker internal DNS |

If two containers share the same network alias, DNS can return non-unique results or select an unexpected container. Do not treat `--alias` as a guaranteed load balancer or security boundary. For Compose services, the **service name** is generally more stable than specific container names.

## 8. Lab 4 — Detach a Container from the Backend Network

To detach the network while the client is running:

```bash
docker network disconnect net-lab-back net-lab-client

# Client still exists and remains attached to frontend.
docker ps --filter name=net-lab-client
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client

# Backend no longer appears in client's DNS on front.
docker exec net-lab-client sh -c \
  'if nslookup net-lab-db >/dev/null 2>&1; then echo "unexpected-name-resolution"; else echo "backend-detached"; fi'
```

Expected result is `backend-detached`. You can also check `docker network inspect net-lab-back` to confirm `net-lab-client` no longer has an endpoint there, while `net-lab-db` remains attached.

`disconnect` **does not stop or remove the container**; the client keeps running `sleep` and can still use the front network. However, active TCP connections over the detached back endpoint may drop immediately. Some applications cache DNS or hold connection pools and may continue failing until connections are re-established.

> **Do not detach networks carelessly in production:** If a container is actively talking to a database or message broker over the back network, disconnecting can fail in-flight requests. Assess traffic flows, drain connections or reroute first, and prepare a recovery plan.

### 8.1. How to Recover After an Accidental Detach

If the container is **still running** and the network still exists:

```bash
docker network connect net-lab-back net-lab-client
docker exec net-lab-client nslookup net-lab-db
docker exec net-lab-client wget -qO- http://net-lab-db:8080/
```

Reconnecting **may assign a different IP**, so apps using hardcoded IPs or stale connection pools must reconnect and re-resolve DNS. If `--alias` or `--ip` was used earlier, pass those desired properties again when creating the new endpoint; do not assume they are restored automatically.

## 9. Static IPs, IPv6, and Gateways with Multiple Networks

For workloads requiring address control, Docker supports `--ip` and `--ip6` with `docker network connect`. **Do not use static IPs just to avoid learning DNS**; changing containers or networks can cause IP conflicts or out-of-subnet errors.

### 9.1. Static IP Example (Optional)

Run this separate experiment only if `172.30.70.0/24` **does not conflict** with existing Docker networks, VPNs, or infrastructure:

```bash
# Create a test network with a subnet you verified is available.
docker network create --driver bridge \
  --subnet 172.30.70.0/24 net-lab-static

# Client can keep front/back attachments depending on lab step.
docker network connect --ip 172.30.70.20 net-lab-static net-lab-client

docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client

docker network disconnect net-lab-static net-lab-client
docker network rm net-lab-static
```

Conditions: the IP must belong to the network's subnet, be unused, and be supported by the driver. When a container stops and starts again, Docker attempts to restore the requested static IP; if that IP is no longer available, the container may fail to start as expected. You can configure `--ip-range` to separate the dynamic allocation pool from managed static addresses.

`--ip6` applies only when IPv6 is enabled and properly configured on the network. Across Docker Desktop, Linux hosts, and corporate networks, outbound IPv6 routing differs; test actual reachability rather than assuming it from an internal IPv6 address.

### 9.2. The Default Gateway Can Change

A container attached to multiple networks has multiple interfaces and multiple routes. The **default gateway** for destinations outside directly connected subnets can change when attaching or detaching networks. Docker supports specifying **gateway priority**:

```bash
# Syntax example when attaching a new endpoint on a supported Docker version.
docker network connect --gw-priority 1 net-lab-back net-lab-client
```

**Do not run the command above if client is already on `net-lab-back`**: Docker will report it is already connected. This illustrates syntax for a **new attachment**, not a command to modify an existing endpoint's priority. The default `--gw-priority` is typically 0; the network with the highest gateway priority is chosen as default. When a stable default gateway is needed, design it explicitly at container creation or attachment time.

Do not assume `eth0` is always the default network or that the first connected network always holds the default route. Inspect the actual routing table inside the container if the image includes `ip route`, or use an authorized debug image.

### 9.3. Multi-Network Does Not Mean Docker Acts as a Cross-Network Router

A container on both `front` and `back` can talk to both networks, but that **does not turn every container on `front` into a member of `back`**. For frontend traffic to reach backend typically requires **an intermediary application** acting as a proxy/gateway or calling backend services appropriately.

Multi-network containers remain security-sensitive points: a compromised service can use any network paths granted to it. Grant network access on a least-privilege basis, verify service authentication, and do not make attaching extra networks a casual debugging habit.

## 10. Compose: Declare Networks Instead of Manual Operations

`docker network connect` is handy for quick checks or adjusting network membership on manually managed containers. With **Docker Compose**, describe networks in `compose.yaml` so the topology recreates consistently.

Example with two networks (`front` and `back`) and a `web` service connected to both:

```yaml
services:
  frontend:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - front

  web:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - front
      - back

  db:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      back:
        aliases:
          - internal-db

networks:
  front:
    driver: bridge
  back:
    driver: bridge
    internal: true
```

Run in a **dedicated project directory** containing `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose exec web nslookup internal-db

# Frontend is not on back, so it does not resolve internal-db via default DNS.
docker compose exec frontend sh -c \
  'if nslookup internal-db >/dev/null 2>&1; then echo "unexpected-resolution"; else echo "not-on-back-network"; fi'

# Clean up the Compose project; do not use -v here.
docker compose down
```

This is a DNS topology example; `db` only runs `sleep` and **does not run a real database**. `internal: true` on `back` restricts external access from that network; since `web` also attaches to `front`, `web` may still have external paths through `front` per configuration.

**In Compose, `networks` is the desired state.** If you manually run `docker network connect` on a Compose-managed container, that change **is not written back to `compose.yaml`**. When Compose recreates the container or redeploys the project, out-of-band endpoints disappear. Edit the service's `networks` declaration and let Compose update/recreate containers for lasting changes.

### 10.1. Project Networks and External Networks

Docker Compose normally names networks with a project prefix. To let multiple projects share an externally managed network, use:

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - shared

networks:
  shared:
    external: true
    name: approved-shared-network
```

`approved-shared-network` **must already exist**; Compose does not automatically create missing external networks. Administrators can pre-create it with approved drivers and policies. Do not carelessly connect two sensitive apps through the same external network just for convenient name resolution.

### 10.2. Port Mapping and Service Discovery in Compose

Two services on the same network call each other by **service name and container port** (e.g., `http://db:8080` if `db` serves HTTP on 8080). Compose `ports` handles **publishing through the Docker host**, not enabling communication among services on the same network. Joining the same network puts services on the network, yet the program must still listen on the right IP and port.

## 11. Troubleshooting When Connect/Disconnect Behaves Unexpectedly

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `network ... not found` | Wrong name/ID, network not created, or Docker context points to another daemon | `docker network ls`, `docker context show`, verify target |
| `No such container` | Wrong name/ID or container does not exist on the current daemon | `docker ps -a`, confirm container |
| `endpoint ... already exists` | Container is already connected to that network | Check `.NetworkSettings.Networks`; no need to reconnect |
| Disconnect reports container must be running | Container is stopped; live detach like the lab does not apply | Check `docker ps -a`; plan appropriate start/recreate |
| Multi-network container cannot resolve backend name | Not actually sharing a user-defined network; wrong alias; client DNS cache; custom DNS | `docker network inspect`, `docker exec ... nslookup`, check name/alias |
| DNS resolves properly but `wget` is refused | App not running, not listening on right IP/port, or blocked by policy | Check backend logs/listener and container port 8080 |
| Ping succeeds but HTTP fails | ICMP and TCP are separate checks | Test the actual TCP/HTTP protocol and check app logs |
| Cannot connect from host despite sharing a Docker network | Port not published or routing/firewall blocks it | Consider `-p` or proxy by design; `connect` does not publish |
| Connect with `--ip` reports IP unavailable | IP outside subnet, endpoint collision, or incompatible IPAM | Check `docker network inspect`; choose valid subnet/IP |
| After connecting, services outside the network lose access | Default route/gateway changed or network policy shifted | Check gateways, `--gw-priority`, and actual routing |
| Network cannot be removed because it `has active endpoints` | Containers still use the network | `docker network inspect`; detach/remove right endpoints before removing |
| Compose service loses manual network attach after redeploy | CLI change missing from Compose config | Update `services.<name>.networks` and recreate cleanly |
| Container drops connections on `disconnect` | Endpoint removed from path carrying active traffic | Reconnect if needed; handle retries and connection pools |

### 11.1. Layered Troubleshooting Workflow

```mermaid
flowchart TD
    A["Cannot reach target container"] --> B{"Is container still running?"}
    B -->|"No"| C["docker ps -a, docker logs, check process"]
    B -->|"Yes"| D{"Do both containers share a network?"}
    D -->|"No"| E["docker network inspect, connect right network"]
    D -->|"Yes"| F{"Does name/alias resolve?"}
    F -->|"No"| G["User-defined DNS, alias, network membership"]
    F -->|"Yes"| H{"TCP/HTTP on right port?"}
    H -->|"No"| I["App bind, firewall/policy, logs"]
    H -->|"Yes"| J["Check application auth and protocol"]
```

Useful diagnostic commands:

```bash
docker network ls
docker network inspect net-lab-back
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-client
docker inspect --format '{{json .NetworkSettings.Networks}}' net-lab-db
docker logs --tail 30 net-lab-db
docker exec net-lab-client nslookup net-lab-db
docker exec net-lab-client wget -qO- http://net-lab-db:8080/
```

The DNS/HTTP commands on the last two lines are expected to succeed **only while client is attached to the back network and backend is serving HTTP**. Do not treat intentional lab failures before/after disconnect as environment bugs to “fix with root privileges.”

## 12. Security and Operational Considerations

**A shared network does not mean the application is authorized.** Any container permitted to join a shared network can probe listening ports on that network, subject to driver and system policies. Network isolation is therefore only one **layer of defense**; add authentication, TLS, application authorization, secrets management, and logging.

- **Least privilege:** attach a service only to networks it requires. Debug containers should connect only temporarily, use trusted images, and detach once finished.
- **Do not expose databases to the host unnecessarily:** containers on the same user-defined bridge call each other directly via service name/port. Publishing a host port widens exposure and requires matching firewalls and auth.
- **Avoid overly broad intermediary networks:** if `web` attaches to both frontend and backend, a compromised app can reach resources on both. Do not treat isolating another client as an absolute security guarantee.
- **Verify before live detach:** disconnecting can sever active connections; schedule changes, watch application retries, inspect logs, and keep a rollback plan ready.
- **Manage network changes as code:** with Compose, treat `compose.yaml` as the source of truth for topology. Hot CLI changes help during incidents, but must be reflected back into manifests if kept long term.
- **The Docker socket is sensitive:** anyone authorized to talk to Docker Engine can change memberships and control containers; never mount the Docker socket into a container just so it can attach itself to other networks.
- **Drivers, platforms, and versions vary:** overlay, macvlan, rootless, or multi-host environments have different constraints from local bridges. Do not apply local bridge lab assumptions blindly to every network architecture.
- **Do not use `--force` mindlessly:** when a disconnect fails, check endpoint and container state first; `--force` does not ensure application consistency.

## 13. Summary of Lab Commands and Cleanup

After the main lab steps, `client` may still be on the back network if you completed the Section 8 recovery step. Before deleting networks, remove **only the lab containers**:

```bash
# Run only when certain these are the lab's containers.
docker rm -f net-lab-client net-lab-db

# Lab networks will no longer hold endpoints from those containers.
docker network rm net-lab-front net-lab-back
```

If you skipped creating an object or removed it earlier, Docker may report it does not exist; do not clean up containers/networks outside the lab scope. If you ran the Section 9 static IP exercise, remove `net-lab-static` separately **after confirming no other endpoints remain**.

Never run `docker network prune` for quick cleanup on a shared host: it can delete unused networks you do not own.

## 14. Self-Assessment Questions and Extended Exercises

### 14.1. Questions

1. Does `docker network connect BACK CONTAINER` create a second container or modify the Docker image? What does it add?
2. How does `docker run --network NAME` differ from `docker network connect NAME CONTAINER` in when each applies?
3. Why could a container on the front network not resolve the backend's name on the back network in the lab?
4. When connecting `client` to `back`, why did `wget http://net-lab-db:8080/` work even though backend did not use `-p`?
5. How many IPs can a container hold when connected to multiple networks? Why should you not store another container's IP permanently?
6. Does a DNS alias set via `--alias` apply across every Docker network or on the Internet?
7. Why can `disconnect` cause application errors even while the container process keeps running?
8. What state does the current Docker CLI require a container to be in for `docker network disconnect`?
9. When can `--ip` make restarting a container fail? How do you reduce IP collision risk?
10. When a container connects to two networks, why shouldn't you rely on `eth0` to infer the default gateway? What is `--gw-priority`'s role?
11. Why is `services.web.networks` in Compose more reliable than manual `docker network connect` for environments that get recreated?
12. What security risks arise from attaching a debug container to a backend network, and what controls should be applied?

### 14.2. Extended Hands-On Exercises

1. Create `net-lab-front` and `net-lab-back`, run client and backend on different networks, and prove DNS does not resolve yet.
2. Use `docker network connect` to attach client to back; verify with `docker inspect` and call HTTP via `net-lab-db`.
3. Detach client from back, reconnect with `--alias diagnostic-client`, and explain the DNS alias scope.
4. Run `docker network disconnect`, verify the backend name no longer resolves from client while the container stays running.
5. Restore membership, note that the IP may have changed, and describe how applications should reconnect.
6. Only in a suitable lab environment, create a non-overlapping static subnet and test `--ip`. Compare with automatic IP assignment.
7. Create a Compose project with services on front/back and a bridge service on both; edit `compose.yaml` to alter the topology and apply via `docker compose up -d`.
8. Write a network change checklist for a hypothetical production service: dependency checks, maintenance window, execution steps, post-change verification, and rollback.

## References

- [Docker CLI — docker network connect](https://docs.docker.com/reference/cli/docker/network/connect/): syntax, `--alias`, `--ip`, `--ip6`, `--gw-priority`, and network membership.
- [Docker CLI — docker network disconnect](https://docs.docker.com/reference/cli/docker/network/disconnect/): running-container requirement, `--force`, and disconnect examples.
- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): multiple networks, routes/gateways, network modes, and connectivity.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge, default bridge, automatic DNS, and hot connect/disconnect.
- [Docker CLI — docker network create](https://docs.docker.com/reference/cli/docker/network/create/): creating bridges, subnets, IPAM, and options.
- [Docker CLI — docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/): verifying endpoints and network config.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): how Compose manages networks and service discovery.
- [Docker Compose — Networks reference](https://docs.docker.com/reference/compose-file/networks/): top-level networks, internal and external networks.
- [Docker Compose — Services reference](https://docs.docker.com/reference/compose-file/services/): `services.<name>.networks`, aliases, and gateway priority.
