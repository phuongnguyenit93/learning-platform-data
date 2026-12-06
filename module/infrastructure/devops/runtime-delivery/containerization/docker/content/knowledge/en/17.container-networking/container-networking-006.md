# Embedded DNS and Name-Based Service Discovery on the Right Network

## 1. Why Should Containers Find Each Other by Name Instead of IP?

Suppose a system consists of `frontend`, `api`, and `database`. Containers can be removed and recreated on every deployment, causing their **internal IP addresses to change**. If an application hardcodes `api`'s old IP in source code or environment variables, requests can fail even when the new service starts cleanly.

Docker solves a key part of this problem with **embedded DNS on networks that support automatic name resolution**: a container can reach a service using a stable name within a shared network, such as:

```text
http://api:8080
postgresql://database:5432
http://web:80
```

Names in these examples are logical identifiers; the port is the **port the process listens on inside the target container**, not necessarily a port published to the host.

This lesson belongs to the **Container Networking** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Understanding DNS scope aids development and deployment with Docker Engine/Compose, choosing proper networks between services, avoiding reliance on ephemeral IPs, diagnosing connectivity issues, and establishing safe network segmentation. This connects directly with images, container lifecycle, runtime config, logging, and operational security assurance.

After this lesson, you will be able to:

1. Distinguish the default `bridge` network from a **user-defined bridge network** regarding automatic name resolution.
2. Describe the role of **Docker embedded DNS** on user-defined networks and its relationship with external DNS.
3. Use **container names**, **Compose service names**, and **network aliases** within their proper scopes.
4. Create networks, attach containers, test with `nslookup`/`wget`, and inspect networks via the Docker CLI.
5. Choose the right network when a service attaches to multiple networks, without confusing `localhost` or host-published ports with service addresses.
6. Understand why successful DNS resolution **does not mean** TCP connectivity or application readiness is guaranteed.
7. Identify errors caused by missing shared networks, wrong names/aliases, wrong ports, unstarted containers, loopback-bound apps, DNS caching, or authorization.
8. Apply Docker Compose with `networks`, `aliases`, testing, and security considerations.

> **Scope:** Examples use Linux containers, Docker Engine in standard bridge mode, and Docker Compose v2. Detailed behavior can differ with `network_mode: host`, `none`, network plugins, Swarm overlay, or other orchestrators. Run hands-on steps only in a lab environment; never delete or reconnect networks serving production.

## 2. Model: Name → DNS → Network-Scoped IP → Service Port

When a container accesses `http://web:80`, at least **two separate mechanisms** occur:

1. **Name resolution:** the client attempts to translate `web` into one or more IP addresses routable within the networks the container belongs to.
2. **Application connection:** the client opens a TCP connection to the returned address on **port 80**; the web process must listen on a suitable interface and accept the request.

```mermaid
flowchart LR
    Client["Container probe\napp_net network"] --> Resolver["Docker embedded DNS\nresolves name web"]
    Resolver --> Record["IP of web\non app_net"]
    Client --> TCP["TCP to IP:80"]
    Record --> TCP
    TCP --> Web["Container web\napp listening :80"]
```

If **DNS cannot find the name**, the request typically fails before attempting a connection. If **DNS finds an IP but the port is not listening**, the error is typically `connection refused` or a timeout depending on the scenario. If TCP connects yet HTTP still fails, examine the application, URL/path, permissions, TLS, or downstream dependencies.

Central diagnostic question for this lesson: **“Do the client and target truly share a Docker network that allows them to find each other by name?”**

### 2.1. DNS Is Not the Only Networking Mechanism

Containers can reach one another by IP when a path exists, but container IPs are **not stable identifiers** to hardcode. Beyond DNS, a connection depends on virtual networking, routes, firewalls/policies, ports, listening processes, and protocols.

Embedded DNS solves **name ↔ address** lookup; it does not open ports, alter an app's `listen` address, validate TLS, grant database login permissions, or guarantee load balancing or availability.

## 3. How Default Bridge Differs from User-Defined Bridge on DNS

Linux Docker Engine typically provides a network named `bridge` (the default bridge). However, if you want two containers to **resolve each other cleanly by name**, the recommended approach is creating a **user-defined bridge network**.

| Criterion | Default `bridge` | User-defined `bridge` |
| --- | --- | --- |
| Connection example | `docker run --network bridge ...` or omitted | `docker network create team-net` then `--network team-net` |
| Automatic container-name resolution via embedded DNS | **No automatic mechanism like user-defined** | **Yes**, for names/aliases within the network scope |
| Container communication by IP | Yes, if network policy allows | Yes |
| Adding/removing containers from network | More limited configuration model; prefer custom networks | Supports `docker network connect`/`disconnect` |
| Service segmentation scope | All containers on default bridge share one network | Multiple networks can separate groups |
| Recommendation for multi-service apps | Do not rely on automatic container-name DNS | **Prefer** user-defined networks / Compose networks |

**Historical note:** Legacy `--link` used to enable some name discovery on the default bridge, but it is not recommended for modern designs. Use **user-defined networks** and embedded DNS instead of `--link` or editing `/etc/hosts` manually.

### 3.1. Creating a Dedicated Network

```bash
docker network create --driver bridge dns-lesson-net
docker network inspect dns-lesson-net
```

`network create` creates **a new Docker network object** on the connected daemon; it does not directly alter your laptop's network if the CLI points to a remote daemon. The network receives its own Docker-managed subnet/gateway.

If `dns-lesson-net` already exists, re-creating it fails; do not delete an existing network unless you are sure it belongs to your lab. On shared hosts, pick distinctive lab prefixes and run `docker network ls` first.

### 3.2. Why Use Separate Networks per Service Group?

Consider this architecture:

```mermaid
flowchart TD
    Browser["Browser/host"] --> Front["Frontend\nfront_net"]
    Front --> API["API\nfront_net + data_net"]
    API --> DB["Database\ndata_net"]
    Other["Container on another network"] -. "Does not automatically use DNS name db" .-> DB
```

If `frontend` joins only `front_net`, `database` joins only `data_net`, and `API` connects to **both**, then:

- Frontend can find `api` on `front_net`.
- API can find `db` on `data_net`.
- Frontend **does not automatically** resolve `db` or connect directly to the database over `data_net`, because they share no network.
- API is an application process authorized on both networks; Docker does not automatically turn API into a Layer 3 forwarding router between those two networks.

This segments networks by **communication need**, supporting least privilege. Still, sharing a network does not prove a service is authorized to access data; authentication, authorization, and TLS remain essential.

## 4. Where Does Docker Embedded DNS Operate?

On **user-defined Docker networks** supporting discovery, Docker provides an internal DNS resolver for containers. In standard Linux containers, the resolver address appears as `127.0.0.11` in `/etc/resolv.conf`:

```bash
# Run only in a lab environment.
docker run --rm --network dns-lesson-net \
  busybox:1.36 cat /etc/resolv.conf
```

You may see:

```text
nameserver 127.0.0.11
```

This is **illustrative output**, not a guarantee that every environment or version prints identical contents. `search`, `options`, and daemon/rootless/host network DNS configurations can differ.

### 4.1. `127.0.0.11` Is Not a Public DNS Server

`127.0.0.11` is a special loopback address used by Docker for embedded DNS **inside the container's network namespace**, not a public DNS server to configure on your laptop. Docker answers queries for container names/aliases on user-defined networks that the client container participates in.

For external names like `example.org`, embedded DNS typically **forwards** non-internal queries to upstream DNS servers configured for the daemon/container, if policy and networking allow. Embedded DNS does not guarantee the container has Internet access or reachable upstreams.

### 4.2. Upstream DNS Settings Differ from Internal Service Discovery

Flags such as `--dns` or Compose `dns:` affect DNS servers for external name queries per Docker/driver mechanics. They **do not create a shared network** between two containers and do not fix `db` failing to resolve when the client is not on `db`'s network.

Similarly, `--dns-search` or `--dns-opt` affect how the client resolver probes names; they grant no network connectivity. When debugging, distinguish **internal Docker service names** from **external FQDNs**.

### 4.3. `/etc/hosts` Differs from Dynamic Docker DNS

Docker also populates `/etc/hosts` inside containers for hostname/loopback entries and can add entries via `--add-host` or Compose `extra_hosts`. However, that file **is not a dynamically updated directory of all services** like Docker's DNS.

```bash
docker run --rm --network dns-lesson-net \
  busybox:1.36 cat /etc/hosts
```

A static entry from `--add-host myserver:192.0.2.10` creates only a local hostname/IP mapping in that container. It **does not** attach the container to `myserver`'s network, keep the IP accurate after redeploys, or open routes/ports.

## 5. Container Names, Service Names, and Network Aliases

Docker supports several kinds of names with distinct scopes and lifecycles.

| Name type | Example | How it is used |
| --- | --- | --- |
| Container name | `dns-lesson-web` | Resolvable from containers on the same user-defined network where Docker supports it |
| Compose service name | `web`, `api`, `db` | Recommended addressing between services on the **same Compose network** |
| Network alias | `backend`, `database-ro` | Alternate endpoint name **scoped to a specific network** |
| Container hostname | `hostname: worker-01` | Hostname inside the container; do not assume it auto-registers as a cross-network alias |
| Static hostname from `extra_hosts` | `legacy-db` | Static IP mapping in `/etc/hosts` of that configured container |
| Public DNS name | `api.example.com` | Resolved via external DNS, subject to upstream DNS/routing/firewalls |

### 5.1. Name Scope: A Shared Network Is Required

Suppose container `web` joins `frontend` and `db` joins `backend`. A `client` container attached only to `frontend` can resolve `web`, yet does not receive a DNS record for `db` from `backend`.

If `client` needs to find `db`, design an authorized **shared network** or expose an endpoint through a gateway/proxy/service. Do not “fix DNS errors” by injecting static IPs into `/etc/hosts` to bypass intended network boundaries.

### 5.2. Network Aliases Apply Only on the Attached Network

Suppose a container named `api-service` has alias `backend` on network `app_net`. Other containers on **`app_net`** can use `backend` to reach that endpoint. A container attached only to `isolated_net` will not automatically resolve `backend`.

Likewise, a container connected to two networks can hold **different aliases per network**. This is useful when one service presents different logical roles across networks, though aliases should be designed clearly to avoid confusion.

### 5.3. Do Not Rely on Duplicate Aliases to Pick a Specific Container

Multiple endpoints can register the same alias on the same network. Docker can return multiple addresses or select records accordingly, but **does not guarantee deterministic ordering or health-aware load balancing** across all network modes. If you need health-based routing, session affinity, retries, TLS, or complex policies, use an appropriate load balancer, service mesh, or proxy.

In particular, two Compose projects attaching to the same external network and both declaring alias `api` can create ambiguous **name collisions**. Namespace service names/aliases carefully and avoid treating service names as a global namespace.

## 6. Docker CLI Lab: Same Network Resolves Names; Different Network Does Not

This lab uses two self-created `bridge` networks, an `nginx` container as web server, and short-lived `busybox` containers as clients. No Dockerfile, bind mount, host port publishing, or real app data is needed.

### 6.1. Verify Docker Context and Create Networks

```bash
docker context ls
docker version
docker network ls

# Skip re-creating dns-lesson-net if already created in Section 3.
docker network create --driver bridge dns-lesson-net
docker network create --driver bridge dns-lesson-isolated
```

`network create` creates networks on the **connected Docker Engine**. If a name already exists, inspect it with `docker network inspect`; never delete someone else's network just because creation reported a conflict.

### 6.2. Run the Web Container on the Main Network

```bash
docker run -d --rm \
  --name dns-lesson-web \
  --network dns-lesson-net \
  nginx:alpine
```

`nginx:alpine` normally listens on **port 80 inside the container**. There is no `-p` because clients will connect **from the same Docker network**.

```bash
docker ps --filter name=dns-lesson-web
docker network inspect dns-lesson-net
```

If Nginx fails to start, inspect `docker logs dns-lesson-web` before testing DNS/HTTP. If the container name already exists, choose another lab name or verify ownership; do not force-remove an unrelated container.

### 6.3. Resolve the Name from a Client on the Same Network

```bash
docker run --rm \
  --network dns-lesson-net \
  busybox:1.36 nslookup dns-lesson-web
```

Output normally shows an IP address from the `dns-lesson-net` subnet. The IP can change if the web container is recreated, yet **`dns-lesson-web`** continues to resolve as long as the endpoint is on the network.

Test HTTP by name:

```bash
docker run --rm \
  --network dns-lesson-net \
  busybox:1.36 wget -qO- http://dns-lesson-web:80
```

Expected output is Nginx's default HTML page. Here:

- `dns-lesson-web` is the **hostname resolved by Docker DNS within the network**.
- `80` is the container port Nginx listens on.
- `docker run -p 8080:80` is not needed for two containers on the same network to communicate.

### 6.4. Intentionally Test from a Different Network

```bash
# Test expected not to find internal name from an isolated network.
docker run --rm \
  --network dns-lesson-isolated \
  busybox:1.36 nslookup dns-lesson-web
```

Normally the query gets no internal Docker DNS record for `dns-lesson-web` because the client is not on `dns-lesson-net`. `nslookup` may exit non-zero: this is the **expected result of the isolation test**.

**Caveat to understand:** If an external upstream DNS happens to resolve that same string, a tool might print an external IP. That **does not prove** the container joined the web network. Always check the returned IP address and network membership instead of relying on `nslookup` printing any address.

A client on the default `bridge` also does not automatically receive name discovery for `dns-lesson-net`:

```bash
docker run --rm \
  --network bridge \
  busybox:1.36 nslookup dns-lesson-web
```

Do not move every service onto the default bridge just to get “one shared network.” Explicitly declare the exact networks that must be shared.

### 6.5. Read Network Attachment Metadata

```bash
docker inspect --format \
  '{{json .NetworkSettings.Networks}}' dns-lesson-web

docker network inspect \
  --format '{{json .Containers}}' \
  dns-lesson-net
```

The container's `.NetworkSettings.Networks` lists attached network endpoints, IPs, and aliases. `docker network inspect` shows network settings and connected containers per driver/version.

When investigating, verify both sides: **which networks the client belongs to** and **which networks the server belongs to**. Similar names or subnets **do not mean** two containers share the same Docker network.

### 6.6. Try Adding a Network Alias on a New Network

With `dns-lesson-web` still running:

```bash
docker network create --driver bridge dns-lesson-extra

# Attach the running web container to a second network,
# with an alias meaningful only on dns-lesson-extra.
docker network connect \
  --alias private-web \
  dns-lesson-extra \
  dns-lesson-web

docker run --rm \
  --network dns-lesson-extra \
  busybox:1.36 nslookup private-web

docker run --rm \
  --network dns-lesson-extra \
  busybox:1.36 wget -qO- http://private-web:80
```

The alias `private-web` is registered **on `dns-lesson-extra`**. A client attached only to `dns-lesson-net` does not automatically receive that alias just because the web container sits on both networks:

```bash
# Expected: alias private-web is not in scope on this network.
docker run --rm \
  --network dns-lesson-net \
  busybox:1.36 nslookup private-web
```

The web container now has **two network endpoints**. Docker does not automatically turn it into a router or DNS server bridging all networks.

### 6.7. Clean Up Only the Lab Objects

When done, remove only the containers and networks **you created**:

```bash
docker stop dns-lesson-web
docker network rm dns-lesson-extra
docker network rm dns-lesson-isolated
docker network rm dns-lesson-net
```

Containers launched with `--rm` are removed automatically upon stopping. If `network rm` reports `has active endpoints`, containers remain attached: **check `docker network inspect` and verify ownership** rather than force-deleting resources serving other workloads.

Do not run `docker network prune` or `docker system prune` to clean up a small lab on a shared machine.

## 7. In Docker Compose, Service Name Is the Preferred Internal Address

Docker Compose usually creates a **default user-defined network** for a project when services do not specify custom `networks`. Services on that network reach each other by **service name** without needing container IPs.

### 7.1. A Small Compose Project with Web and Client

Create `compose.yaml` in a separate lab directory:

```yaml
services:
  web:
    image: nginx:alpine

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
```

Start it:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Compose normally creates a network named roughly `<project>_default` (exact name depends on project name and config). Both `web` and `probe` join this network.

From `probe`:

```bash
docker compose exec probe nslookup web
docker compose exec probe wget -qO- http://web:80
```

**`web` is the Compose service name**, not a fixed IP and not dependent on a manual `container_name`. This is the standard recommended approach for internal container connectivity.

Clean up only this lab project afterward:

```bash
docker compose down
```

`docker compose down` normally removes containers and networks created by this project. Avoid adding `--volumes` unless you intend to delete project-managed volumes. If another app uses the same directory/project name, confirm scope before running `down`.

### 7.2. Setting `container_name` Is Usually Unnecessary

In Compose, the `web` service gets a Docker container name incorporating project/service/index. Container names can change on `up --force-recreate`, and multiple replicas may exist when scaling.

Other apps in Compose should use:

```text
http://web:80
```

instead of guessing names like `project-web-1` or copying an IP from `docker inspect`. Unnecessarily hardcoding `container_name` can also cause conflicts and block Compose scaling.

### 7.3. When a Service Changes IP After Recreation

If you update the web image and run `docker compose up -d`, Compose may create a new web container with a different IP, yet **service name `web` remains the logical discovery endpoint** on the network.

Clients should not cache IPs indefinitely; handling replaced service containers also depends on DNS TTL, language/runtime resolver caches, and connection pools. When an old connection closes, apps must retry and re-resolve properly rather than holding onto a socket to a vanished address.

## 8. Compose Custom Networks: Which Service May Find Which Service?

For multi-tier apps, declare `networks` to reflect the desired connectivity graph.

### 8.1. Example Isolating a Service Across Two Networks

If you ran the Section 7 lab, run `docker compose down` on that test project, then **replace** `compose.yaml` with the following rather than merging both examples into one file.

```yaml
services:
  web:
    image: nginx:alpine
    networks:
      frontend:
        aliases:
          - public-web

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - frontend

  isolated:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backend

networks:
  frontend:
  backend:
```

Diagram:

```mermaid
flowchart LR
    Probe["probe"] --> Front["frontend network"]
    Web["web\nalias public-web"] --> Front
    Iso["isolated"] --> Back["backend network"]
    Front -. "Does not auto-resolve names across networks" .-> Back
```

In a directory with only this lab Compose file, test:

```bash
docker compose config
docker compose up -d

docker compose exec probe nslookup web
docker compose exec probe nslookup public-web
docker compose exec probe wget -qO- http://public-web:80

# Expected to fail because isolated is not on frontend.
docker compose exec isolated nslookup web
```

Expected outcomes:

- `probe` resolves both `web` and alias `public-web`; HTTP succeeds.
- `isolated` **does not receive Docker DNS records for `web` from `frontend`**, because it is only on `backend`.
- In environments with unusual upstream DNS, querying a name that matches an external name might behave unexpectedly; verify network membership rather than inferring from one command alone.

After the lab, run `docker compose down` only on this test project.

### 8.2. A Container/Service Joining Two Networks

In a three-tier system, the API may need both frontend and backend simultaneously:

```yaml
services:
  web:
    image: nginx:alpine
    networks:
      - frontend

  api:
    image: example/api:1.0
    networks:
      - frontend
      - backend

  db:
    image: postgres:17-alpine
    networks:
      - backend

networks:
  frontend:
  backend:
```

**This is a structural diagram, not a runnable stack verbatim:** `example/api:1.0` is a hypothetical image, and PostgreSQL requires initialization credentials/secrets and persistent data volumes. Do not deploy this to production without credentials, persistence, and healthchecks.

From `web`, `api` on `frontend` resolves; from `api`, `db` on `backend` resolves. `web` does not need direct visibility to `db`. When a service joins multiple networks, Docker DNS answers with the names visible to that client across its attached networks.

### 8.3. Network Aliases in Compose Are Network-Scoped

```yaml
services:
  api:
    image: example/api:1.0
    networks:
      frontend:
        aliases:
          - public-api
      backend:
        aliases:
          - internal-api

networks:
  frontend:
  backend:
```

Here `public-api` exists for clients on `frontend`, and `internal-api` exists for clients on `backend`. A client attached to both sees both aliases, though Docker does not guarantee returning a single address if multiple endpoints/aliases share a name.

### 8.4. Compose Default Networks and Custom Networks Do Not Mix Automatically

If one service explicitly declares `networks: [frontend]` while another service **omits** `networks`, Compose attaches the second service to the project's **default network**, not to `frontend`.

Consequently, two services can sit in the **same Compose project yet share no network**. When facing `no such host`, do not stop at “both services are in the same Compose file”; check `docker compose config` and each container's actual network attachments.

## 9. DNS Name, Container Port, Host Port, and `localhost` Are Distinct

A very common mistake is a containerized service trying `http://localhost:8080` because the user accesses the app on port 8080 from the host. Inside the container's network namespace, `localhost` / `127.0.0.1` refers to **the calling container itself**, neither the web container nor the Docker host.

### 9.1. Port Publishing Example

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
```

In this configuration:

| Request origin | Appropriate URL | Why? |
| --- | --- | --- |
| From **container `probe`** on the same Compose network | `http://web:80` | Docker DNS resolves `web`, port 80 is the **container port** |
| From the **Docker host** supporting this mapping | `http://127.0.0.1:8080` | Host port 8080 is published to container port 80 |
| From **container `probe`** calling `http://localhost:8080` | **Wrong** for reaching `web` | `localhost` is `probe`'s own network namespace |
| From a service on a different network knowing only `web` | Usually fails resolution | No shared Docker network for discovery |

`127.0.0.1:8080:80` limits port publishing to the host loopback (where supported by Engine version/conditions). That is a **safer** pattern for local host testing, yet Docker Desktop details, host routing, network gateways, and policies can affect reachability; always review firewall and runtime settings.

### 9.2. Internal Communication Needs No Published Ports

Two containers on the same user-defined network can connect to each other's **internal listening container port** without declaring `ports`. `EXPOSE` in a Dockerfile or `expose` in Compose provides documentation/metadata; it **is not a firewall rule** and does not substitute for the app actually listening.

Conversely, declaring `ports` does not create DNS records for a container that shares no network with the client. Host publishing and service discovery are two separate mechanisms.

### 9.3. The Application Must Listen on the Appropriate Interface

If the app inside the web container binds only `127.0.0.1:8080` **inside that web container**, clients in other containers cannot connect to `web`'s network IP on port 8080 even when DNS resolves `web` properly.

Inside containers, apps normally need to listen on `0.0.0.0:8080` (or the appropriate network interface) when accepting connections from other containers. Do not confuse `0.0.0.0` inside the container with publishing to the Internet: host exposure still depends on `ports`, network attachments, and policies.

### 9.4. The Docker Host's Hostname Is Not a Compose Service Name

`host.docker.internal` is typically used to reach services **on the host** in Docker Desktop or when explicitly configured. It does not replace `web`/`api` on a Compose network. On plain Linux Engine, availability and setup for this hostname differ; do not assume it exists universally.

For one container to talk to another service in Compose, prefer `http://service-name:container-port` when both share an appropriate network, rather than looping out through a host-published port via `host.docker.internal`.

## 10. DNS Discovery Does Not Mean the Service Is Ready

A service name can resolve before the application has opened its port or finished initializing. For example, a database container may be running while still performing crash recovery, initializing schemas, or reading config files; clients resolve `db`, yet initial connections still fail.

### 10.1. Distinguish Four States

| State | What it confirms | What it does not confirm |
| --- | --- | --- |
| Has an endpoint in Docker network | Container is attached to a network | Service is listening on the right port |
| `nslookup db` succeeds | Name resolves from the tested client | Target TCP/UDP port is open or app is ready |
| TCP connect succeeds | A process/software accepts connections | Protocol handshake, auth, or business queries succeed |
| App healthcheck succeeds | A designed check reports healthy status | 100% of dependencies/business edge cases work |

**Classic failure:** backend starts and calls `http://api:8080`; DNS returns an IP, yet API is not listening yet. Getting “connection refused” is a readiness/port issue—do not try to solve it by hardcoding container IPs.

### 10.2. `depends_on` Is an Ordering Mechanism, Not a DNS Router

In Compose:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: example/database:1.0
```

coordinates **creation/startup order** per supported semantics; it **does not guarantee the database is ready to accept queries**. Both images above are structural placeholders, not runnable verbatim.

To wait on readiness during startup, Compose supports `healthcheck` conditions on compatible versions. Pattern example:

```yaml
services:
  web:
    image: nginx:alpine
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 2s
      retries: 5

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      web:
        condition: service_healthy
```

This requires `web`'s healthcheck to pass before Compose starts the dependent service under that condition. `wget` must exist in the web image used; image/tag changes can require updating the healthcheck command. Real checks must match application semantics rather than assuming `/` reflects every dependency.

**Important:** Even with startup readiness gates, a service can become unhealthy later. Client applications should implement **timeouts, bounded retries, backoff**, and reconnect logic rather than assuming DNS or `depends_on` guarantees permanent connectivity.

### 10.3. IPs Change on Recreation: Do Not Cache Forever

When a container is replaced, its endpoint address can change. The logical service-name DNS updates to the new endpoint, yet:

- The application may cache the IP in its resolver too long.
- HTTP clients or database connection pools may hold stale TCP sockets.
- A process may resolve DNS only once at startup.
- Multiple service replicas can produce multiple records; returned order is not a stable routing guarantee.

Therefore, **use the service name**, configure resolver caching sensibly for your language/framework, close/discard broken connections, and re-resolve. Never edit `/etc/hosts` with an IP copied from one `docker inspect` run to “stabilize” connections.

### 10.4. When Scaling a Service, DNS Is Not a Full Load Balancer

Compose can create multiple replicas of a service where supported by config/driver, for example:

```bash
# Example for a project with service web and no hardcoded container_name.
docker compose up -d --scale web=2
```

The `web` DNS name can return multiple addresses depending on network mechanics and Docker version. However, DNS resolution **does not guarantee** picking only healthy endpoints, fair request balancing, session affinity, retries, or draining old connections. For production needing explicit availability/load balancing, use a reverse proxy, load balancer, or full orchestrator.

If a service publishes a fixed host port, scaling multiple replicas triggers **host port conflicts**; redesign exposure through a proxy/ingress instead of expecting Compose to bind two containers to the same `host:port`.

## 11. Diagnosing Embedded DNS Errors Step by Step

A “cannot call service” error should be separated into three buckets: **missing DNS record**, **missing network path/port**, and **application not serving**.

### 11.1. Layered Troubleshooting Steps

**Step 1 — Check Docker daemon, services, and networks.** Do not assume the Docker CLI and services live on the same daemon just because you are in one terminal.

```bash
docker context ls
docker version
docker network ls
docker ps
```

If using Compose:

```bash
docker compose config
docker compose ps
```

**Step 2 — Verify client and target share a network.** For specific containers:

```bash
docker inspect \
  --format '{{json .NetworkSettings.Networks}}' \
  dns-lesson-web

docker network inspect dns-lesson-net
```

In Compose, find actual container names with `docker compose ps` and inspect their network attachments. If the two sides share no network, fix the **network configuration** rather than blindly adding external DNS servers.

**Step 3 — Check the resolver and name from inside the client.**

```bash
# For a Compose project with services probe and web:
docker compose exec probe cat /etc/resolv.conf
docker compose exec probe nslookup web
```

`nslookup` checks DNS directly. Some apps use different resolvers or `/etc/hosts` lookup rules, so `nslookup` and an app library's behavior can diverge when static hosts entries or caches exist.

**Step 4 — Test connecting to the container port.**

```bash
docker compose exec probe wget -qO- http://web:80
```

If DNS returns an IP yet HTTP gets refused or times out, investigate where the web process listens, whether the container port is right, whether firewalls/networks allow traffic, and whether the app is ready.

**Step 5 — Inspect the application and logs.**

```bash
docker compose logs --tail=100 web
docker compose ps
```

For standalone containers, run `docker logs dns-lesson-web`. Application logs distinguish startup errors, missing config, crash loops, TLS issues, and dependency failures.

**Step 6 — Check caching, recreation timing, and aliases.** If you just replaced a container or changed networks, run a fresh query, inspect IP records, check for alias collisions, and review how the app manages connection pools.

### 11.2. Symptom → Cause Table

| Symptom | Primary suspect | Check/fix |
| --- | --- | --- |
| `lookup web on 127.0.0.11:53: no such host` | Service name absent on client's network, missing endpoint, or typo | `docker compose config`, `network inspect`, service/aliases |
| `nslookup db` fails from frontend | Frontend and `db` share no network | Review topology; connect only services that truly must talk |
| Two services in same Compose file cannot resolve each other | One uses default network while the other uses a custom network | Inspect `services.*.networks` and default network |
| Same network yet `nslookup` misses alias | Alias declared on a different network or container not recreated | `docker inspect` endpoints, per-network aliases |
| `nslookup web` succeeds, `wget` refused | App not listening yet or bound to `127.0.0.1` inside container | Check listening address/port, healthcheck, logs |
| DNS succeeds but request times out | Firewall/route, hung connection, overloaded backend, or wrong port | Check TCP path, resources, logs, and timeouts |
| Host reaches `localhost:8080`, container fails | `localhost` inside client container is client itself | Use `http://web:80` on the shared network |
| Calling `web:8080` fails when publishing `8080:80` | Using **host port** instead of **container port** | Use `web:80`; host uses `127.0.0.1:8080` |
| `127.0.0.11` appears but Internet DNS fails | No upstream/egress, DNS policy, or proxy restriction | Check daemon DNS/upstreams and network/firewall; do not blame internal discovery |
| Name resolves to unexpected IP | Duplicate alias, different network, external DNS, or stale cache | Inspect records and network attachments; avoid overly generic names |
| Connection breaks after recreate | Client holds stale IP/socket | Implement retry/re-resolve, timeouts, and lifecycle handling |
| `docker compose exec probe` fails to run | `probe` service is not running or exited | `docker compose ps`, start service, check logs |
| Service started via `depends_on` still fails DB connection | Startup order is not readiness | Healthcheck condition and retry/backoff |
| Embedded DNS fails on default `bridge` | Does not resolve container names automatically like user-defined bridges | Switch to a user-defined bridge |
| Container with `network_mode: host` cannot resolve `web` | Does not join Compose user-defined network DNS scope | Choose proper network mode/topology; host mode uses host DNS |
| DNS record exists yet HTTP returns 401/403/500 | Auth/application error, not name resolution | Check service logs, credentials, and protocol |

### 11.3. Do Not Fix Every Error by Overriding DNS

Workarounds that accrue technical debt:

- Adding current container IPs into `extra_hosts` or `/etc/hosts` to “stabilize” service discovery.
- Adding `--dns=8.8.8.8` when the bug is actually two containers **not sharing a network**.
- Publishing a database across all host interfaces just so `frontend` can reach `db`.
- Disabling firewalls or passing `--privileged` when the app simply isn't listening.
- Deleting all Docker networks/containers on a host because one Compose project misconfigured `networks`.

Instead, **pinpoint the exact failing layer** and make the smallest verifiable change.

## 12. Limits, Security, and Network Access Controls

### 12.1. A DNS Name Is Not Access Authorization

If a client resolves `db` and connects to port 5432, that proves only that the network path permits it; it **does not mean** the client is authorized to read database records. Systems still require:

- User/service authentication and least privilege on databases and APIs.
- Appropriate connection encryption/TLS, verifying certificates/hostnames when needed.
- Secrets management; never bake passwords into images, public Compose files, or logs.
- Connection limits, timeouts, rate limiting, and audit logs.
- Functional network segmentation and lifecycle management of aliases.

**Never treat a DNS service name as a security identity in place of certificates or tokens.** DNS names can collide, shift endpoints, or be misconfigured; authentication must be enforced by dedicated policies.

### 12.2. Minimal Network Membership by Function

A sound layout for a three-tier app:

| Service | Networks it should join | Services it typically needs to find |
| --- | --- | --- |
| Frontend / reverse proxy | `frontend` | `api` |
| API | `frontend` and `backend` | `db`, cache, or backend services |
| Database | `backend` | Does not need to join `frontend` |
| Backend job worker | `backend` | `db`, queues as needed |
| Monitoring tool | Dedicated network or specific scrape endpoint | Only authorized telemetry targets |

Do not put every container on the `default` network just for easy DNS if doing so needlessly widens access. Conversely, do not over-segment without mapping real application communication paths, or services will fail to reach dependencies.

### 12.3. `internal: true` Is Not a Total Isolation Control

Compose supports:

```yaml
networks:
  backend:
    internal: true
```

Depending on driver, an internal network reduces/restricts external connectivity out of that network. **It does not mean** a service has zero external connectivity when that container also joins another network with egress, nor does it replace system-wide firewall/security policies. Nor does it create DNS records for services **not attached to `backend`**.

### 12.4. Do Not Publish a Database Just to Support DNS

With an app and database on the same user-defined network, the app uses `db:5432` when the database listens on the right interface/port. You do not have to declare:

```yaml
ports:
  - "5432:5432"
```

for an internal-only database. Publishing a port can expose the service via the host or other interfaces depending on bind address/firewall, creating an unnecessary attack surface. Publish only when there is a real external consumer outside the Docker network and explicit protective controls are in place.

### 12.5. Duplicate DNS Aliases Can Cause Routing Errors or Data Mix-ups

When multiple containers share the `db` alias on the same network, clients may hit unexpected endpoints. Especially on external networks shared by multiple Compose projects, avoid overly generic aliases like `prod`, `api`, or `db` without namespace governance.

A safe analysis checks who owns the network, which endpoints are attached, and which aliases Docker tracks; never assume names inside a Compose file are unique across a host or organization.

## 13. Other Network Modes and Docker DNS Scope Limits

### 13.1. `--network none`

A container with `--network none` has no standard Docker network connectivity beyond loopback; thus it cannot use user-defined network service discovery to reach another container.

```bash
# Short lab: read interfaces/hosts only; makes no connections.
docker run --rm --network none busybox:1.36 cat /etc/hosts
```

If internal service discovery is needed, pick a network mode that actually connects containers to a shared network.

### 13.2. `--network host`

In host network mode on supported platforms, the container uses the host's network stack instead of a separate bridge network namespace. This changes `localhost` semantics, port binding, and the DNS resolver; it **does not join** the Compose bridge network to resolve service name `web`.

Never use host mode merely to avoid understanding Docker DNS. It reduces network isolation and carries platform limitations/dependencies, especially on Docker Desktop. Weigh security, port collisions, and operational goals carefully before using it.

### 13.3. User-Defined Bridges Are Scoped to One Docker Engine, Not a Cluster

Two Docker Engines on two different hosts can both have a network named `app_net`, yet that **does not automatically** create a shared L2/L3 network or shared DNS namespace. Embedded DNS on a local bridge does not become cross-host service discovery merely through matching network names.

Connecting multiple nodes requires multi-host solutions: properly architected registries and endpoint networking, orchestrators like Swarm/Kubernetes, corresponding overlay networks, or external service discovery/load balancers. Do not apply Docker bridge container-name rules directly to Kubernetes Service DNS.

### 13.4. Swarm Overlays Have Their Own Discovery Mechanism

In Docker Swarm, service discovery can use a **virtual IP (VIP)** or **DNS round-robin** depending on endpoint mode. In that case, **Swarm service** names and how clients receive IPs differ from container names on a user-defined bridge.

This lesson focuses on embedded DNS of Docker Engine and Docker Compose on compatible networks; when deploying Swarm, read endpoint modes, overlay networks, and environment policies rather than extrapolating from `docker network create --driver bridge`.

## 14. Scenario Exercises and Network Design

### 14.1. Scenario A — Frontend Finds API but Cannot See Database

Compose has three services: `frontend` on `public`, `database` on `private`, and `api` on **both**. `frontend` calls `http://api:8080` successfully, while `nslookup db` fails.

**Question:** Is this a bug? If `frontend` has no need to contact the database directly, not seeing `db` is the **desired result of network segmentation**. Draw the diagram and indicate which client connects to which network. Why is there no need to publish the database to the host?

### 14.2. Scenario B — HTTP via Host Works, Container-to-Container Fails

On the host, `curl http://127.0.0.1:8080` succeeds with mapping `127.0.0.1:8080:80`. Inside container `probe`, `http://localhost:8080` is refused.

**Question:** Where does `localhost` inside `probe` point? If `probe` and `web` share a Compose network, which URL uses the right **service name and container port**? Why is `EXPOSE 80` in a Dockerfile neither sufficient nor required for service discovery?

### 14.3. Scenario C — Recreating a Container Keeps the Service Name Stable

CI recreates `api`, changing its IP from the old address to a new one. A Java client holds a long DNS cache and its connection pool fails to reconnect, causing timeouts.

**Question:** Why is storing IPs unsuitable for the container lifecycle? How would you design timeouts/retries and cache/re-resolution? When should you inspect TTLs, HTTP clients, or database drivers?

### 14.4. Scenario D — Two Compose Projects Share an External Network

Projects A and B both define alias `api` on a shared external network. After a deployment, clients occasionally connect to the wrong environment.

**Question:** Why can aliases collide? Should you rely on the order of DNS-returned IPs to pick the right project? Propose namespaced alias conventions and separate networks per environment.

### 14.5. Scenario E — DNS Returns the Right IP, App Does Not Open Port

`nslookup api` succeeds yet `wget http://api:8080` returns `connection refused`. API logs show the app bound only `127.0.0.1:8080` inside the container.

**Question:** Why does calling the container IP fail to reach a loopback-only listener? What listen address is appropriate when a service must accept connections from other containers? Does a port need to be published to the host?

### 14.6. Scenario F — Internal DNS Works, Internet DNS Fails

A container on a user-defined bridge resolves `web` cleanly, yet `nslookup example.org` fails.

**Question:** What is the difference between internal embedded DNS and upstream DNS? At which layers should you check egress, internal networks, upstream DNS, firewalls, or proxies? Why does adding Docker services to `/etc/hosts` not solve public domain resolution?

## 15. Review Questions and Pre-Deployment Checklist

### 15.1. Self-Check Questions

1. Why should container IPs not be hardcoded in inter-service configuration?
2. How does a user-defined bridge differ from the default `bridge` in container name resolution?
3. At what address is Docker embedded DNS typically seen inside a Linux container on a user-defined network?
4. Is `127.0.0.11` a public DNS server or Docker's internal resolver?
5. When querying public domain names, how can Docker use upstream DNS?
6. How do container names, Compose service names, and network aliases differ?
7. Can an alias declared on `frontend` automatically be used by a container attached only to `backend`?
8. Can two services in the same Compose file on different networks automatically resolve each other's names?
9. Why shouldn't a containerized client call `localhost:8080` to reach service `web`?
10. With mapping `8080:80`, which port should a client on the same Compose network use?
11. Do `EXPOSE` and `ports` automatically enable DNS service discovery?
12. Can an app bound only to `127.0.0.1` inside a container accept connections from another container via its container IP?
13. Why does a successful `nslookup` not prove an API or database is ready?
14. What distinct purposes do `depends_on` and `healthcheck` serve?
15. Why must retry/re-resolve logic be designed for container recreations?
16. When scaling a service, does DNS guarantee health-aware load balancing and session affinity?
17. What do `docker inspect .NetworkSettings.Networks` and `docker network inspect` verify?
18. Why does `--dns` not fix two containers lacking a shared network?
19. Can a user-defined bridge with the same name on two Docker Engines automatically discover services across hosts?
20. Why does a DNS service name not replace authentication/TLS or network security policies?

### 15.2. Checklist for Discovering Services by Name on the Right Network

- [ ] Verified the Docker context and daemon hosting the containers to connect.
- [ ] Services share **at least one common user-defined network** matching the intended topology.
- [ ] Not relying on default `bridge` automatic name resolution or legacy `--link`.
- [ ] Names used by clients are valid container names, service names, or network aliases on the client's attached network.
- [ ] No duplicate aliases creating ambiguity on external networks or across Compose projects.
- [ ] `docker compose config` and `docker network inspect` accurately reflect network attachments.
- [ ] `nslookup service-name` runs **from the client container**, not just from the host.
- [ ] URLs use **container ports**, without mixing up host-published ports and `localhost`.
- [ ] Target apps listen on an interface reachable from the network.
- [ ] Readiness/healthchecks and retry/reconnect behavior handle slow startups or recreations.
- [ ] Internal ports are not published to the host without clear justification.
- [ ] Networks are segmented by least privilege; secrets and TLS are managed separately.
- [ ] Verified DNS caching, scaling, and alias collision behavior in real runtime environments.
- [ ] Not extrapolating cross-host discovery from a local bridge network.

**Takeaway:** Docker lets containers **on the same user-defined network** locate each other by **container name, Compose service name, or network alias** within that network's scope. On these networks, Docker embedded DNS typically appears to containers at `127.0.0.11`. To call a service, use **`service-name:container-port`**, avoid hardcoding IPs, and do not confuse `localhost` or host ports. DNS only resolves names; a successful connection still depends on networking, listeners, readiness, authorization, and resilience to container changes.
