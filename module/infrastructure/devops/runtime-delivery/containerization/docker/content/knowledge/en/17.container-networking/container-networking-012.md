# Scope of Network Isolation and Additional Security Controls Required

An application runs two containers, `api` and `db`, on the same Docker network. Because the database has no `ports:` line in Compose, the team concludes the database is “secure.” That conclusion misses half the picture: **the database is not published directly on a host port**, yet containers able to reach that same network can still probe the database port. If one container is compromised, an attacker can exploit that legitimate internal network path.

Conversely, two containers on different bridge networks normally cannot communicate directly by default, yet that **does not mean** they are protected from every indirect path, a compromised host, published ports, Docker administrative access, or application misconfiguration.

This lesson belongs to the **Container Networking** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It connects Docker Engine, images, network namespaces, container ports, Dockerfiles, BuildKit, Compose, and container operations to attack-surface reduction, network diagnostics, supply-chain security, and safe deployment. The focus is on **determining what Docker isolates, what it does not isolate, and which extra controls are needed**.

## 1. Network Isolation Does Not Equal Network Security

In security, distinguish four separate concepts:

| Concept | Core question | Docker example |
| --- | --- | --- |
| **Network isolation** | Do two processes see the same interfaces, routes, and endpoints? | Separate network namespaces, distinct bridge networks |
| **Reachability** | Is there a DNS/IP/TCP/UDP path from source to destination? | Two containers on the same network can call internal ports |
| **Authorization** | Is that source permitted to call the API or access the data? | Tokens, mTLS identities, database roles |
| **Data protection (confidentiality/integrity)** | Are communications and data protected from eavesdropping, spoofing, or tampering? | TLS, authentication, validation, secrets management |

A Docker bridge can restrict direct connectivity between container groups, **yet it has no idea** whether user `alice` is allowed to read `bob`'s orders. Nor does network policy replace database passwords, API authorization, or audit trails.

### Assets, Principals, and Trust Boundaries

When designing Docker networking, explicitly map:

- **Assets:** database data, credentials, internal APIs, signing keys, host metadata, Docker socket.
- **Principals:** browsers, reverse proxies, frontends, APIs, workers, databases, operators, and CI runners.
- **Boundaries:** Internet → host published port; container → container on same network; container → Docker host; container → Internet; one Docker host → another host.
- **Authorized flows:** which service may call which port over which protocol.
- **Abuse paths:** SSRF, credential theft, lateral movement, unintended port exposure, unauthorized egress.

Isolation has value only against **a clear threat model**. A separate network reduces direct reachability for ordinary containers, yet cannot be treated as an absolute barrier against an attacker holding Docker daemon or host kernel privileges.

## 2. What Components Does a Network Namespace Isolate?

On Linux, standard Docker bridge networking uses **network namespaces** so processes in each container get an isolated view of:

1. Network interfaces and IP addresses.
2. Routing tables.
3. Loopback (`127.0.0.1`) and listening sockets.
4. Namespace-scoped network settings within kernel/runtime limits.

Example:

```text
Host:
  127.0.0.1:18080  -> published port on the host

Container api:
  127.0.0.1:8080   -> API inside the api container itself
  eth0: <api's IP on bridge>

Container db:
  127.0.0.1:5432   -> database inside the db container itself
  eth0: <db's IP on bridge>
```

`localhost` inside `api` **does not point to** `db`, and the host's `localhost` is not the API's `localhost`. For `api` to reach `db`, it needs a path to DB's endpoint, e.g., `db:5432` via DNS on a user-defined network.

```mermaid
flowchart TB
    H["Docker host / kernel"]
    subgraph N1["Container api namespace"]
      A["eth0 + loopback + routes"]
    end
    subgraph N2["Container db namespace"]
      B["eth0 + loopback + routes"]
    end
    H --> V1["veth A"]
    H --> V2["veth B"]
    V1 --> BR["Linux bridge"]
    V2 --> BR
    BR --> A
    BR --> B
```

This is a conceptual diagram. Interface names, bridge config, iptables/nftables mechanics, rootless networking, or Docker Desktop's VM can alter exact implementation details.

### What Network Namespaces Do **Not** Protect Against

A network namespace is not a fully isolated virtual machine:

- Containers still share the underlying Linux host kernel.
- Network namespaces do not stop an authorized process from sending malicious payloads to another service on the same network.
- Network namespaces do not enable TLS, verify identity, or enforce authorization.
- Overprivileged containers or Docker socket mounts can alter network topologies and affect other resources.
- Bind mounts/volumes and other IPC channels operate **outside network namespace isolation**.
- Kernel or runtime vulnerabilities can weaken boundaries; keep the Engine, kernel, and images patched per policy.

**Principle:** a network namespace is a foundational process-isolation layer, not a complete security architecture.

## 3. Isolation Between Docker Bridge Networks

Linux Docker Engine typically provides a default network named `bridge`. Docker also lets you create separate **user-defined bridge networks**:

```bash
docker network create front-net
docker network create data-net
```

These two networks maintain separate endpoints, DNS scopes, and forwarding behavior. Under normal Docker bridge configs, a container attached **only to `front-net`** cannot directly reach a container attached **only to `data-net`**.

```mermaid
flowchart LR
    USER["Client"] --> PROXY["Reverse proxy"]
    subgraph FRONT["front-net"]
       PROXY --> API["API"]
    end
    subgraph DATA["data-net"]
       API --> DB["Database"]
    end
    OTHER["Untrusted container only on front-net"] -. "Cannot directly attach to data-net" .-> DB
```

However, this separation **reduces reachability** rather than guaranteeing zero paths. Keep in mind:

- A container attached to **both networks** can talk to endpoints on both and can be abused as an intermediary.
- A service with a **host published port** can be reached through the host if routing and firewalls permit, even by containers on a different user-defined bridge.
- A host administrator can inspect or modify network topologies and firewalls.
- Direct routing setups, gateway modes, IP forwarding, or custom network drivers can open additional paths.
- Container-name DNS on user-defined networks is a convenience for service discovery, **not an authentication mechanism**.

### Default Bridge vs. User-Defined Bridge

| Characteristic | Default `bridge` | User-defined bridge |
| --- | --- | --- |
| Existence | Pre-created on Linux Engine | Created manually or via Compose |
| Workload zoning | Unspecified containers share it | Can separate apps or trust zones cleanly |
| Automatic container-name DNS | Lacks the user-defined name resolution model; legacy `--link` should not be used | Has embedded DNS resolving names/aliases per network |
| App isolation | Depends on sharing/splitting networks | Separating networks by role reduces reachability |
| Built-in network-level authentication | No | No |
| Built-in protection against Docker admin/host compromise | No | No |

Putting API, database, and maintenance tools onto **one** user-defined bridge simply helps them locate each other via DNS. It creates no rule saying “only API may call DB” unless paired with network segmentation or additional firewall/policy enforcement.

## 4. On the Same Network: Services Can Be Called Without Published Ports

One of the most common misconceptions is treating `ports:` as an on/off switch for all traffic reaching a container.

Suppose:

```yaml
services:
  api:
    image: example/api:1.0
    networks:
      - app-net
  db:
    image: example/db:1.0
    networks:
      - app-net

networks:
  app-net:
```

This is an **illustrative topology model**; the `example/...` images are not real guaranteed artifacts. If `db` listens on port 5432 and `api` shares the network, `api` can normally call `db:5432` even when `db` has neither `ports:` nor `expose:`.

| Component | Role |
| --- | --- |
| Port listener `0.0.0.0:5432` inside DB | DB process accepts connections on matching interfaces inside its network namespace |
| DNS name `db` | Endpoint name resolved by containers on the same network |
| `expose: ["5432"]` | Port metadata/documentation; **not** an ACL blocking other ports |
| `ports: ["15432:5432"]` | Publishes the DB port through a host IP/port, adding another entry path |
| No `ports:` | Does not publish via the host by this mechanism; **does not** block same-network containers |
| Authentication and role permissions | Controls who can log into the DB and what operations they can perform |

Thus any container attached to the same network with a route to DB can **attempt** a TCP connection. TCP reachability does not allow it to log in if DB enforces proper authentication.

**Specifically:** never treat `EXPOSE`, Compose `expose`, or omitting `ports` as a security policy. They never replace database credentials, TLS, RBAC, auditing, or secret rotation.

## 5. Port Publishing Creates Another Ingress Boundary to Control

In bridge networking, publishing ports is the standard way external callers reach a service via the Docker host:

```bash
docker run -d \
  --name web-demo \
  -p 127.0.0.1:18080:80 \
  nginx:alpine
```

Port `80` is the container port; `18080` is the host port; `127.0.0.1` is the host address Docker is asked to listen on in that configuration.

Compare:

```bash
-p 127.0.0.1:18080:80
-p 18080:80
-p 0.0.0.0:18080:80
```

Normally, omitting a host IP publishes across more interfaces than just loopback, depending on Engine/network config and IPv4/IPv6. That can open paths from the LAN or Internet if routers, host firewalls, and cloud security groups permit.

| Configuration | Expected scope | What must be verified |
| --- | --- | --- |
| Host bind `127.0.0.1` | Intended for local access on the Docker host | Engine version, Desktop/VM forwarding, routing, and actual external reachability |
| Bind `0.0.0.0` or omit host IP | May listen on multiple interfaces | Firewalls, cloud SGs, proxies, IPv6, and public exposure |
| `EXPOSE 80` only | Image metadata; publishes no host port | Must not be treated as exposing a port or as an ACL |
| Omit `ports:` | No host mapping created by that service | Same-network containers can still reach internal ports |

**Security note:** a configuration meant to be local-only should be tested from an external network vantage point against your actual Docker Engine version. Certain forwarding modes, direct routing, and historical Engine behaviors mean relying blindly on the string `127.0.0.1` is insufficient in every scenario.

### Port Publishing and Host Firewalls

Docker creates NAT/filtering rules via iptables, ip6tables, or nftables backends depending on version and config. On Linux, Docker manages dedicated chains for published-port traffic; manually managed host firewall rules can interact unexpectedly.

Never assume a simple `ufw` rule or OS port list covers every published port managed by Docker. **Test connectivity from an external machine**, check firewall documentation for your Engine version, and place rules into proper configuration management.

When enforcing host-level network policies, insert controls where Docker supports them—such as `DOCKER-USER` on compatible iptables backends or the equivalent in your active backend. Avoid editing Docker-managed chains directly without understanding the impact on NAT, routing, and container traffic.

## 6. What Does `--internal` Restrict, and What Does It Not Replace?

A user-defined network can be created in **internal** mode:

```bash
docker network create --internal isolated-data
```

On a standard internal bridge network, Docker aims to **restrict connectivity from that network to external networks**. Depending on driver/gateway mode, routes or firewall rules are adjusted to achieve that isolation.

```text
Container A ---- internal network ---- Container B
       |
       +--- no default Internet egress path from this network
```

However:

1. Containers **on the same internal network** can still communicate with one another.
2. `--internal` **does not turn on authentication** for APIs or DBs.
3. If a container also attaches to **another network with egress**, it can still reach the outside through that other network.
4. Processes with Docker/host admin rights can change network attachments.
5. Host connections, network gateway modes, and platform behaviors must be **tested live** rather than assumed to be a total air gap.

### Isolating One Component Does Not Mean the Whole App Lacks Egress

For example, an API attaches to both `edge-net` and `data-net`, where `data-net` is internal. The API can still go outbound through `edge-net` if `edge-net` has egress; a DB attached only to `data-net` is far more restricted.

That can be sound architecture, yet it must never be described as “the entire system blocks Internet access” simply because one network sets `internal: true`.

**To control egress by destination, port, protocol, or identity**, add firewalls/network policies, controlled proxies, egress gateways, or platform controls. An `internal` network is neither a domain allowlist nor a block against application-level SSRF when other outbound paths exist.

## 7. `bridge`, `host`, `none`, `overlay`, `macvlan`, and `ipvlan` Modes

Never apply a single threat model to every network driver.

| Network mode / driver | Scope and traits | Additional risks / controls |
| --- | --- | --- |
| **`bridge`** | Dedicated network namespace; same-bridge endpoints connect per routing and policy | Same-network reachability, published ports, gateway/NAT, firewalls |
| **`host`** | Shares the host's network namespace in supported environments | Loses network namespace isolation between host and container; port collisions; must harden host |
| **`none`** | Attaches no standard external network; keeps loopback | Does not replace filesystem, kernel, UID, or process isolation |
| **`overlay`** | Connects endpoints across Docker Swarm nodes | Control-plane trust, data-plane policy, encryption when needed, cluster topology |
| **`macvlan`** | Container endpoints appear almost like separate devices on the physical network | LAN/switch control, VLANs, host reachability, non-Docker policies |
| **`ipvlan`** | Connects using Layer 2 / Layer 3 ipvlan modes | Routing, IPAM, firewalls, and physical network rules |
| **Rootless / Docker Desktop variants** | May use user-mode networking or a Linux VM | Port publishing, bridges, and host interfaces must be verified live |

### Host Networking Is Not the Fix for Every Connectivity Bug

```bash
docker run --rm --network host alpine:3.21 \
  sh -c 'echo "host networking requested"'
```

This command only illustrates selecting the mode; on Linux host networking, containers can access host sockets and interfaces. In host mode, `-p` has no bridge-style mapping effect and is ignored with a warning.

Because it changes network boundaries, **never enable `--network host`** just because a connection to `localhost` failed. Diagnose DNS, ports, listeners, firewalls, or host addresses first.

### Does `--network none` Protect Everything?

```bash
docker run --rm --network none alpine:3.21 \
  sh -c 'echo "no external Docker network attached"'
```

`none` removes standard external Docker network interfaces, yet processes can still interact with data, mounts, syscalls, or runtime resources permitted to them. A malicious image can still cause harm outside the network namespace if granted excessive privileges.

### Overlay/Swarm and Encryption

Traffic between Swarm nodes must be protected via cluster config, join controls, TLS/control-plane hardening, and network security policies. An overlay network existing **does not mean every application packet is encrypted by default** to organizational standards. Verify that data-plane encryption is explicitly enabled and meets policy.

## 8. DNS Service Discovery Is Not an Identity System

On a user-defined Docker network, embedded DNS lets containers resolve names or aliases, e.g., `db` to the database endpoint's IP.

```text
api container
  |
  +-- DNS: db -> endpoint address on shared network
  |
  +-- TCP to db:5432
```

DNS answers **where to connect**, not **who is on the other end and whether they can be trusted**.

### Limits to Understand

- Aliases/names are **network-scoped** and depend on endpoint attachments.
- A DNS name does not guarantee a service is healthy or ready for TCP.
- Container recreation can change IPs; clients must reconnect and manage DNS caching cleanly.
- One network alias can resolve to multiple endpoints or be configured ambiguously.
- If a service is compromised, DNS can still faithfully point to the compromised service.
- Any peer endpoint on the same network can scan listening ports permitted by topology; DNS names do not hide ports.

**Additional controls:** TLS/mTLS where required, certificate identity/hostname verification, token/workload-identity authentication, service/database authorization, secret rotation, network allowlists, and logging/auditing.

### When Should mTLS Be Used?

mTLS lets both peers authenticate each other using certificates within a trust model. It helps protect sensitive service-to-service calls, though it requires certificate issuance/rotation, CA trust, identity-to-permission mapping, and expiration handling. Never treat “TLS enabled” as enough if clients skip certificate verification or every service shares one credential.

## 9. Lateral Movement: When a Legitimate Container Is Compromised

Example system:

```text
Browser --HTTPS--> reverse-proxy --HTTP/TLS--> api --DB protocol--> db
```

An `api` container exploited via an application-level flaw (such as command injection) can:

1. Send requests over connections `api` itself is authorized to make.
2. Probe other services **on the same Docker networks** reachable from `api`.
3. Abuse `api`'s credentials if exposed in the filesystem, env vars, logs, or runtime.
4. Exfiltrate data outbound if the container has uncontrolled egress.
5. Abuse host mounts, the Docker socket, or excessive runtime capabilities.

Thus putting the database on an internal network only reduces reachability from unrelated containers. Because `api` must talk to `db`, **the path from API to DB remains open**; the database still requires authentication, least-privilege roles, parameterized queries, and auditing.

### Defense-in-Depth Model

```mermaid
flowchart TD
    EXT["Internet / users"] --> ING["Firewall / reverse proxy / TLS"]
    ING --> APP["API - least privilege"]
    APP -->|"Permitted path to DB"| DB["DB - auth + roles + audit"]
    APP --> EGRESS["Egress policy / proxy"]
    EGRESS --> OUT["Approved external services"]
    APP -. "Do not mount Docker socket" .-> HOST["Docker Engine / Host"]
```

No single layer in this diagram makes a system unconditionally secure. A reverse proxy controls ingress; network segmentation shrinks reachability; authorization limits data access; egress policies restrict exfiltration; and runtime hardening limits privilege escalation.

## 10. Docker Daemon Boundaries and Container Privileges

Network isolation is often overestimated when containers receive privileges exceeding application scope.

### The Docker Socket Is a Critical Boundary

A dangerous mount example:

```text
/var/run/docker.sock:/var/run/docker.sock
```

A container with high-privilege Docker API access can instruct the Engine to spawn privileged containers, mount host directories, or alter networks outside the app's scope. **Never mount the Docker socket into an untrusted container just to run a network diagnostic command.**

If automation needs to manage Docker, use controlled intermediary APIs/permissions, isolated runners, and audit logging for sensitive actions.

### Capabilities and Network Privileges

Certain Linux capabilities affect networking:

- `CAP_NET_ADMIN`: can permit modifying network configurations (interfaces, routes, firewalls, etc.) within allowed scope if kernel/runtime permits.
- `CAP_NET_RAW`: relates to raw/packet sockets and low-level network interaction.
- `--privileged`: dramatically expands privileges and host access; never a routine DNS/port troubleshooting step.

Never grant `NET_ADMIN`, `NET_RAW`, or `--privileged` to “fix networking” when an app only needs an HTTP client. Linux Docker drops most capabilities by default, though exact defaults vary by runtime, Engine, and policy.

If an app needs no raw sockets, consider dropping unnecessary capabilities. Dropping `NET_RAW` can affect diagnostic tools like `ping`; test functional impacts before applying.

### Rootless, User Namespaces, and Seccomp

Rootless Docker, user namespace remapping, seccomp/AppArmor/SELinux, and running as non-root reduce blast radius if a workload is compromised. They **do not** block network connections on their own and do not replace network segmentation.

At the same time, rootless setups can alter port publishing, host binding, and forwarding behavior. Verify on the target environment rather than copying standard Linux bridge diagrams everywhere.

## 11. Compose Design Separating Ingress, API, and Data

A useful multi-service topology:

```text
Client
  |
  v
gateway ---- edge-net ---- api
                           |
                           | data-net (internal)
                           v
                       private-service
```

Illustrative Compose file:

```yaml
services:
  gateway:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18086:80"
    networks:
      - edge

  api:
    image: nginx:alpine
    networks:
      - edge
      - data

  private-service:
    image: nginx:alpine
    networks:
      - data

networks:
  edge: {}
  data:
    internal: true
```

**This is a lab topology with Nginx containers**, not a working reverse proxy: `gateway` serves Nginx's default page and **is not configured to `proxy_pass` to `api`**. Using `nginx:alpine` lets you observe DNS/TCP reachability without needing a real database or credentials.

How this configuration works:

- `gateway` joins only `edge` and publishes a host loopback port.
- `api` joins both `edge` **and** `data`, so it can connect to listening services on both networks.
- `private-service` joins only `data`, with no Compose-published host port.
- `data.internal: true` restricts external connectivity for endpoints attached only to `data`.
- `private-service` **still needs authentication/authorization** if replaced by a real DB or sensitive API; containers on `data` can attempt to reach it.

### Why Does `api` Still Need Egress Controls?

`api` also joins `edge`. Thus `data.internal: true` does not block outbound traffic from `api`. To restrict `api` to calling only specific external services, apply dedicated egress enforcement depending on your infrastructure.

### What Else Does Production Require?

- Reverse proxy configuration, HTTPS termination or end-to-end TLS per policy.
- Healthchecks, readiness gates, retries, timeouts, and connection pooling.
- Least-privilege authentication and credentials between API and DB.
- Secrets management and role-based permissions.
- Network logging/flow visibility and intrusion detection where appropriate.
- CPU/RAM cgroup limits, non-root execution, capability drops, and read-only rootfs where feasible.
- Backups/restores for named volumes and databases; never confuse network isolation with data durability.
- Image digest pinning, vulnerability scanning, SBOMs, and provenance per policy.

## 12. Lab A: Verify Two Separate Networks Cannot See Each Other Automatically

This lab creates **two separate user-defined networks**, two Nginx containers, and an Alpine client. The goal is observing DNS/reachability before and after attaching the client to a second network, illustrating that **network membership acts as a connectivity grant**.

**Prerequisites:** Docker Engine/Docker Desktop running Linux containers, CLI permissions to create networks/containers, and ability to pull `nginx:alpine` and `alpine:3.21`. Run only on a test host. If the names below already exist, pick new names; never touch another workload's resources.

### Step 1 — Create Two Networks

```bash
docker network create sec-study-front
docker network create sec-study-data

docker network inspect sec-study-front
docker network inspect sec-study-data
```

On a standard Linux Engine, networks default to the bridge driver. Inspect `Driver`, subnets, and options instead of assuming.

### Step 2 — Start Two Services on Separate Networks

```bash
docker run -d \
  --name sec-study-web \
  --network sec-study-front \
  nginx:alpine

docker run -d \
  --name sec-study-private \
  --network sec-study-data \
  nginx:alpine
```

Both listen on HTTP port 80 yet **publish nothing to the host**. Nginx acts as a sample service for network inspection; in production, `private` might be a DB or internal API.

### Step 3 — Verify Valid Connectivity Within Each Network

From a temporary container on `sec-study-front`:

```bash
docker run --rm \
  --network sec-study-front \
  alpine:3.21 \
  wget -qO- http://sec-study-web:80/
```

Once the network and Nginx are ready, this prints Nginx's default HTML without needing `-p`.

Similarly, from `sec-study-data`:

```bash
docker run --rm \
  --network sec-study-data \
  alpine:3.21 \
  wget -qO- http://sec-study-private:80/
```

Expected to succeed. **A separate network does not block its own members.**

### Step 4 — Test from the Other Network

```bash
docker run --rm \
  --network sec-study-front \
  alpine:3.21 \
  wget -T 5 -qO- http://sec-study-private:80/
```

In this lab's default setup, `sec-study-private` **does not resolve in `sec-study-front`** because its endpoint exists only on `sec-study-data`. The command is expected to fail; exact error messages depend on `wget` and DNS.

**Scope the conclusion:** failing because DNS omits the name on that network does not by itself prove every IP/host or direct-routing path is blocked. To evaluate isolation fully, inspect firewalls/routing, published ports, and network drivers.

### Step 5 — Start a Persistent Client and Grant Another Network Membership

```bash
docker run -d \
  --name sec-study-client \
  --network sec-study-front \
  alpine:3.21 \
  sleep 3600
```

Before attaching the extra network:

```bash
docker exec sec-study-client \
  wget -T 5 -qO- http://sec-study-private:80/
```

Expected to fail under default isolation. Next:

```bash
docker network connect sec-study-data sec-study-client

docker container inspect --format \
  '{{json .NetworkSettings.Networks}}' \
  sec-study-client
```

The client now participates in both networks. Retry:

```bash
docker exec sec-study-client \
  wget -T 5 -qO- http://sec-study-private:80/
```

Expected to print Nginx's HTML. No host port was published and Nginx was untouched; only **network membership** changed.

### Security Interpretation

This experiment proves two points:

1. Network segmentation limits direct connectivity and DNS scope for normal containers.
2. If a container is permitted to attach to a network hosting a sensitive service, **reachability to that service opens up**; network isolation does not authenticate users or requests.

Therefore, a multi-network API needs least privilege, authentication, and lateral-movement controls. Never grant an untrusted app Docker socket access where it can attach itself to new networks.

### Step 6 — Clean Up Only Lab Resources

```bash
docker stop sec-study-client sec-study-web sec-study-private
docker rm sec-study-client sec-study-web sec-study-private
docker network rm sec-study-front sec-study-data
```

Remove only objects created by the lab. If `network rm` reports active endpoints remain, inspect to find connected containers; never run `docker network prune` carelessly on a shared host.

## 13. Lab B: Comparing Internal Access vs. Host Published Ports

This lab uses simple Nginx containers and a host loopback port to show why **not publishing a port** differs from **not being reachable internally**.

### Step 1 — Create a Test Network

```bash
docker network create sec-port-net
```

### Step 2 — Run an Internal Service Without Publishing a Port

```bash
docker run -d \
  --name sec-port-internal \
  --network sec-port-net \
  nginx:alpine
```

Call from a container on the same network:

```bash
docker run --rm \
  --network sec-port-net \
  alpine:3.21 \
  wget -qO- http://sec-port-internal:80/
```

Expected to succeed despite having no published port. If it fails, inspect DNS, network attachment, listener port, and logs instead of rushing to add `-p`.

### Step 3 — Run a Service with a Loopback Published Port

```bash
docker run -d \
  --name sec-port-exposed \
  --network sec-port-net \
  -p 127.0.0.1:18087:80 \
  nginx:alpine
```

Inspect:

```bash
docker port sec-port-exposed
docker container inspect --format \
  '{{json .NetworkSettings.Ports}}' \
  sec-port-exposed
```

In standard configurations, the host bind address is `127.0.0.1`, host port `18087`, and container port `80/tcp`.

From the **actual Docker Engine host** (or supported Docker Desktop forwarding):

```bash
curl --fail --show-error http://127.0.0.1:18087/
```

If Docker CLI targets a remote daemon, your laptop's loopback is not the daemon host's loopback; test from the daemon host or through an approved secure access path.

### Step 4 — Compare with Same-Network Container Access

```bash
docker run --rm \
  --network sec-port-net \
  alpine:3.21 \
  wget -qO- http://sec-port-exposed:80/
```

The container on the same network uses **container port 80**, not host port 18087. It reaches the service without needing access to the host loopback.

**Conclusion:** `-p` adds an access path from the host, rather than “letting containers on the same network talk in the first place.” To protect internal services, omitting `ports` alone is insufficient; govern network membership and application credentials as well.

### Step 5 — Clean Up

```bash
docker stop sec-port-internal sec-port-exposed
docker rm sec-port-internal sec-port-exposed
docker network rm sec-port-net
```

Do not use port 18087 if occupied by another workload. Never open ports on all interfaces just to “test quickly” on a public host.

## 14. Lab C: Testing an `internal` Network and the Limits of the Test

You can create an internal network to observe egress isolation in the lab:

```bash
docker network create --internal sec-egress-lab

docker run -d \
  --name sec-egress-client \
  --network sec-egress-lab \
  alpine:3.21 \
  sleep 3600
```

Inspect the network and endpoint:

```bash
docker network inspect sec-egress-lab

docker container inspect --format \
  '{{json .NetworkSettings.Networks}}' \
  sec-egress-client
```

Test outbound to an external endpoint if environment policy allows:

```bash
docker exec sec-egress-client \
  wget -T 5 -qO- https://example.com/
```

On a standard internal bridge network, this request **is expected to have no Internet egress path**. However, a single `wget` failing **does not prove by itself** that policy works: failure could come from DNS, proxies, missing CA certificates, external server issues, or an offline lab environment.

### Better Verification Steps

1. Inspect Engine/container network options and routing.
2. Run a control test: a container on a standard network calling the same endpoint at the same time under the same host policy.
3. Record whether failures occur at DNS, route, TCP, or TLS layers.
4. Check bypass paths: does the container join another network, use host networking, use a proxy, or publish ports?
5. If egress must be enforced by policy, verify from an external network observer rather than relying solely on app logs.

Attaching `sec-egress-client` to a second network with outbound access allows it to reach the Internet through that new network; at that point, **`--internal` on the first network is not a container-wide egress policy**.

Clean up only the lab objects:

```bash
docker stop sec-egress-client
docker rm sec-egress-client
docker network rm sec-egress-lab
```

## 15. Additional Controls Needed Alongside Network Isolation

| Control | Risk addressed | What to verify |
| --- | --- | --- |
| **Network segmentation** | Lateral movement between unrelated services | Containers attach only to networks they strictly need |
| **Ingress allowlist/firewall** | Ports unintentionally exposed to LAN/Internet | Bind addresses, host/cloud firewalls, proxies, IPv6 |
| **Egress restrictions** | SSRF, data exfiltration, calls to unauthorized targets | Firewalls/proxies/policies per destination and workload |
| **Service authentication** | Same-network container impersonating an allowed client | Workload identity, valid tokens/certificates |
| **Authorization** | Valid client reading/modifying unauthorized records | DB roles, API scopes, object-level checks |
| **TLS/mTLS and certificate validation** | Eavesdropping, spoofing, or tampering in transit | CA trust, hostname validation, certificate rotation |
| **Secrets management** | Credentials leaked via image, env/logs/mounts | Access permissions, rotation, avoiding hardcoding |
| **Least-privilege runtime** | Privilege escalation after container compromise | Non-root, capability drops, seccomp/LSM, read-only rootfs |
| **Docker API protection** | Modifying networks/mounts/containers on host | Never mount socket carelessly; restrict daemon access |
| **Image and host patching** | Exploiting OS, runtime, or native library CVEs | Digests, scanning, SBOMs, provenance, patch cadence |
| **Telemetry, audit, alerts** | Undetected unauthorized access or network drift | App/proxy logs, network events, audit trails |
| **Availability controls** | DoS via connections/bandwidth/resources | Rate limits, timeouts, connection pools, cgroup limits |
| **Data protection** | Data leaks via volumes/bind mounts despite separate networks | ACLs, encryption, backups, mount scopes |
| **Regression tests** | Network configuration drifting across redeploys | End-to-end reachability and negative deny tests |

### Example of the “Only Intended Services Permitted” Principle

Target policy:

```text
Internet -> gateway:443
gateway  -> api:8080
api      -> db:5432
db       -> No unnecessary outbound access
```

Docker Compose networks **shape** these connectivity paths. However, strictly enforcing “`gateway` may only reach `api:8080`, never another port on `api`” requires port- and source-aware firewalls/network policies or service-level controls. Putting `gateway` and `api` on the same network does not create a service-to-service ACL automatically.

Likewise, not all Internet traffic enters through a service's own published port. Load balancers, proxies, direct routing, and host-level forwarding must all be included in your threat model.

## 16. Protecting Ingress: Publish Only Required Entry Points

A common deployment puts a reverse proxy on a published port while keeping APIs and databases internal:

```text
External client
    |
    | HTTPS / authentication / rate limit
    v
Reverse proxy (published :443)
    |
    v
API (private endpoint)
    |
    v
Database (separate data network)
```

Controls to evaluate:

1. Host bind addresses and published ports match intent.
2. Host firewalls and cloud security groups permit only expected sources/ports.
3. TLS termination and certificates are properly managed; if end-to-end TLS is required, protect internal hops too.
4. Authentication/authorization enforced at the API, not only at the proxy.
5. Timeouts, max request size, connection limits, and rate limiting to prevent abuse.
6. Admin/debug endpoints, databases, and the Docker daemon API are never exposed publicly.
7. Verified for both IPv4 **and IPv6** if the environment supports both.
8. Tested from **sources outside the host**, not just `curl localhost`, to verify the actual exposed surface.

**Avoid** running `-p 0.0.0.0:5432:5432` just so a developer can connect to the DB when an SSH tunnel, VPN, access proxy, or governed admin workflow works far more safely.

## 17. Protecting Egress: Distinct from Hiding Inbound Ports

A container with zero published ports can still initiate outbound requests over allowed network paths. This introduces risks when apps have SSRF flaws, dependencies send unwanted telemetry, or malware attempts data exfiltration.

### Why `--internal` Alone Is Not Enough

- An API calling an external payment provider may hold a second network with Internet access.
- Egress can traverse HTTP proxies, NAT, gateways, or the host.
- DNS resolution and IP connections are two separate steps; DNS filtering alone does not stop direct-IP connections.
- Multi-homed workloads can use another network not marked internal.
- Rootless, VM, and network drivers handle routing and firewalls differently.

### Enforcement Options

- **Host/cluster firewall policies** restricting egress by source, destination, protocol, and port.
- **Controlled egress proxies/gateways** for services needing Internet access, with authentication and logging.
- **DNS policies paired with network enforcement** for domain allowlists; DNS alone cannot stop direct IP access.
- **Application allowlists** for allowed URLs/hosts, handling redirects and safe DNS re-resolution to mitigate SSRF.
- **Network separation** so services needing no Internet have no outbound path.
- **Secrets least privilege** to limit blast radius if data leaves the container.

When rolling out, never block all egress before checking needs for DNS, NTP, certificate validation, dependency fetches, or cloud API endpoints. Build a real traffic matrix, test both allow and deny cases, and monitor exceptions.

## 18. Diagnosing When Something Thought “Isolated” Still Connects

### Basic Observation Commands

```bash
docker context show
docker version
docker ps -a
docker network ls
docker network inspect NETWORK_NAME

docker container inspect --format \
  '{{.HostConfig.NetworkMode}}' CONTAINER_NAME

docker container inspect --format \
  '{{json .NetworkSettings.Networks}}' CONTAINER_NAME

docker container inspect --format \
  '{{json .NetworkSettings.Ports}}' CONTAINER_NAME

docker port CONTAINER_NAME
docker logs CONTAINER_NAME
```

Replace `NETWORK_NAME` and `CONTAINER_NAME` with real objects; these read-only commands verify network mode, membership, and published ports. Remember Docker context can target a remote daemon; firewalls and host ports belong to the Engine host.

### Questions to Answer in Order

1. **Who is the caller?** A container, the Docker host, a LAN client, or a reverse proxy?
2. **Which networks do source and destination belong to?** Are any containers attached to multiple networks?
3. **Which destination path is used?** DNS name, container IP, host published port, or external IP?
4. **Which port/interface is the service listening on?** `127.0.0.1`, `0.0.0.0`, IPv4/IPv6, TCP or UDP?
5. **Which routing, NAT, proxy, and firewall rules apply?** Avoid relying on a single tool.
6. **Does the application enforce authentication/authorization?** TCP reachability does not imply user authorization.
7. **Are there privileged containers, host mode, or Docker socket mounts?** Those can bypass expected isolation.
8. **What changed during deployment?** Compose project, network aliases, image/config, Engine version, or host policy?

### Scenario Table

| Symptom | Possible cause | Next action |
| --- | --- | --- |
| DB publishes no port yet API container connects | Both services share a Docker network | Normal internal connectivity; enable DB auth and least privilege |
| Container from another project reaches service via host | Service has a published port or matching route/proxy | Check host bind, firewalls, and caller source |
| Two separate bridge networks still exchange traffic | Multi-homed container, host published port, or custom routing | Inspect network attachments, port bindings, and host routes |
| `internal` network yet API still reaches Internet | API joins another network with egress or uses a proxy/route | Inspect all interfaces and default routes |
| Calling `db` fails | Endpoints on different networks, wrong alias, or DNS scope | Inspect networks and service DNS |
| DNS succeeds yet TCP is refused | Service not listening, wrong port, or firewall | Check process, logs, and listener |
| Host reaches service while external clients fail | Bound to loopback, firewall, router, or cloud SG | Check host IP/published port and ingress path |
| External clients reach service thought internal-only | Broad bind address, IPv6, or direct routing/forwarding | Audit real exposure from external network |
| `--network host` container sees host services | Shares host network namespace | Re-evaluate mode necessity and risks |
| `--network none` container still reads sensitive data | Sensitive data mounted into container | Control filesystems, permissions, and secrets |
| Service “protected by DNS” still accessed without permission | DNS does not perform authentication | Add authn/authz and auditing |
| Docker Desktop behaves differently from native Linux | VM/user-mode networking, forwarding, or firewall differs | Verify Engine/platform and test live |
| CI runs tests on an unexpected daemon | Docker context/`DOCKER_HOST`/CLI override | Log active endpoint before acting |
| Dropping `NET_RAW` breaks `ping` | Diagnostic tool needs raw sockets | Test with TCP/HTTP/DNS tools before loosening privileges |
| App hits rate limits/OOM from internal traffic | Missing connection/resource controls | Add timeouts, limits, and observability |
| Recreating container changes its IP | Endpoint addresses are ephemeral | Use DNS service names and reconnect |
| Firewall rules reset after restarting Docker | Engine-managed rules and host firewall out of sync | Manage policies consistently; test after restarts/redeploys |

### Do Not Turn Debugging into an Attack Path

If a production image lacks a shell or network tools, run a **separate debug container on an authorized network** or inspect via `docker inspect`/logs. Never mount the Docker socket, pass `--privileged`, or attach debug containers to every production network unnecessarily.

## 19. Pre-Production Design and Testing Checklist

| Question | Required evidence |
| --- | --- |
| Are trust zones defined? | Diagram of Internet, gateway, API, DB, admin, and CI |
| Do containers attach only to needed networks? | Compose config, `docker network inspect` |
| Are any resources accidentally on the shared default bridge? | Inventory of networks and container attachments |
| Do internal services have published ports? | `docker port`, `HostConfig.PortBindings`, and firewalls |
| Were both IPv4/IPv6 and all host interfaces tested? | Reachability tests from appropriate external networks |
| Do DNS names, IPs, and routes survive recreation? | Restart/recreate and service discovery tests |
| Do internal networks restrict egress as intended? | Route + deny tests; check multi-homed services |
| Do same-network services enforce authentication? | Tests with/without credentials, DB roles |
| Does authorization block privilege escalation? | Negative tests, API scopes, and data access checks |
| Does TLS/mTLS match policy? | Certificate validation, rotation, and trust policy |
| Do services hold unnecessary egress? | Flow inventory and firewall/proxy rules |
| Do containers run with least privilege? | Non-root, capability drops, seccomp/LSM |
| Do any containers mount the Docker socket? | Inspect mounts, security review |
| Are network modes/drivers verified on target hosts? | Engine version, `NetworkMode`, driver, Desktop/rootless notes |
| Are rate/connection/timeout controls enforced? | Load tests, resource limits, monitoring |
| Is data protected if network boundaries fail? | Encryption, access policies, volumes, and backups |
| Are artifacts and hosts patched? | Image scanning, digests/provenance, patch policy |
| Is there a connectivity troubleshooting runbook? | Inspect commands, DNS/TCP/TLS checks, logs/audits |
| Are both allow and deny cases tested? | CI/network validation after every deployment change |

**Evaluation criterion:** do not verify only that “the service works.” Verify that **unauthorized services cannot connect or gain access**, and confirm that behavior holds after recreations, rollouts, or host/network driver changes.

## 20. Self-Check Questions

1. Which networking components does a network namespace isolate between containers?
2. Why does a network namespace not stop a container from sending unauthorized requests to a service on the same network?
3. How do default `bridge` and user-defined bridges differ in workload organization and DNS?
4. Is it impossible for two containers on two separate bridge networks to communicate via any path? Why or why not?
5. What benefits and risks arise when a container attaches to both `front-net` and `data-net`?
6. Why can an API reach a database on the same network even when the database declares no `ports:`?
7. Does Compose `expose:` replace network ACLs or database authentication?
8. How do `-p 127.0.0.1:18080:80` and `-p 18080:80` differ in ingress scope?
9. Why check Docker Engine version, IPv6, and host firewalls when evaluating published ports?
10. Why might enabling a simple host firewall rule fail to cover Docker published-port traffic?
11. Does `--internal` automatically block Internet access for a container attached to two networks?
12. If `api` and `db` share an internal network, who is responsible for authenticating requests to the DB?
13. What does `--network host` trade off regarding network namespaces and host ports?
14. Does `--network none` stop an application from reading bind-mounted secrets?
15. What security differences exist among `bridge`, `overlay`, `macvlan`, and `ipvlan`?
16. What does Docker DNS service-name resolution guarantee, and what does it not guarantee?
17. What does mTLS provide beyond reachability, and why is authorization still required?
18. If the API is compromised, does network segmentation still help contain lateral movement? Where are its limits?
19. Why does mounting the Docker socket into a container undermine network isolation assumptions?
20. How do `NET_ADMIN`, `NET_RAW`, and `--privileged` relate to networking risk?
21. What controls are needed to let an API call only a few approved external services?
22. In the two-bridge lab, why did attaching the client to the data network change connectivity?
23. Is one failed `wget` to the Internet enough to prove an egress policy works?
24. Why can `docker network inspect` alone never prove a service is not exposed to the Internet?
25. What negative tests should CI run to catch exposed ports or privilege escalation?
26. Why must network security, image security, host security, and data security be designed together?

**Takeaway:** Docker network namespaces and bridge networks primarily create **interface and reachability boundaries**, not **authentication, authorization, encryption, or absolute defense against host/daemon compromise**. Containers **on the same network** can normally probe one another on internal ports; `ports:` adds an ingress path; `internal: true` restricts certain egress paths without disabling other network attachments. Pair these with **network segmentation, ingress/egress firewall policies, TLS or mTLS, authentication/authorization, secrets management, least-privilege runtimes, Docker API protection, and observability/auditing**—then test both **allowed** and **denied** paths on the actual target infrastructure.
