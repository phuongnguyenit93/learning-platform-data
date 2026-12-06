# Default Bridge vs. User-Defined Bridge Networks

When running two containers on the same Docker host, you often want them to communicate over HTTP or TCP without opening ports to the Internet. Docker provides **bridge networks** to address this need. However, two bridge types are frequently confused: the **default `bridge` network** pre-created by Docker Engine and a **user-defined bridge network** that you create explicitly with `docker network create` or that Docker Compose creates for a project.

Both types can connect containers on the **same Docker Engine**, yet the major differences lie in **container-name DNS, isolation scope, membership management, and operating services as application groups**. For instance, a container on a user-defined bridge can call `http://api:3000` by the name `api` on the same network; on the default bridge, container names do not automatically resolve that way.

This lesson belongs to the **Container Networking** chapter in the Docker module: mastering Docker Engine architecture, images/containers, networking, volumes, Dockerfiles, BuildKit, Compose, resource controls, security, and deployment troubleshooting. Proper networking enables frontend, API, and database components to connect without accidentally exposing internal services to the host or external networks.

After this lesson, you will be able to:

- Distinguish the default `bridge` network from a user-defined bridge created with `docker network create --driver bridge`.
- Explain network namespaces, container IP addresses, bridges, NAT, port publishing, and DNS service discovery practically.
- Run experiments demonstrating that containers on the default bridge normally **do not** automatically resolve container names, whereas user-defined bridges provide **embedded DNS**.
- Use `--network`, `docker network connect`/`disconnect`, and `docker network inspect` to manage connectivity.
- Understand the differences among the port an application listens on, the internal container-to-container port, and a port published to the host.
- Design default Compose networks and multi-network setups separating frontend and backend.
- Diagnose `connection refused`, `name not resolved`, `timeout`, changed IP, misdirected `localhost`, and host port conflict errors.

## 1. What Is a Docker Bridge Network?

On a standard Linux Docker Engine, Docker uses **network namespaces** to separate each container's network interfaces, IP addresses, routing tables, and sockets. With the bridge driver, containers can connect to a virtual bridge on the host via virtual Ethernet (`veth`) pairs, allowing containers on the same bridge to exchange packets.

~~~mermaid
flowchart TB
    subgraph H["Single Docker Engine / Linux host"]
        B["Virtual bridge"]
        C1["Container api\nPrivate network IP"]
        C2["Container database\nPrivate network IP"]
        C1 --- B
        C2 --- B
        B --> F["Host network stack\nrouting / firewall / NAT"]
    end
    F --> E["External network when permitted"]
~~~

In Docker Desktop on Windows/macOS, the Linux bridge typically lives inside the **Linux backend/VM**, and does not necessarily appear as a `docker0` interface on the host operating system. With rootless Docker or other network drivers, implementation details also vary. Learners should use the **Docker CLI** to observe networking rather than relying on interface names on a laptop.

Bridge is a **single-host** mechanism in typical usage. If two containers reside on two different Docker Engines, a user-defined bridge on host A **does not automatically connect** to a bridge on host B. Cross-host communication requires appropriate networking, routing, orchestration, or an overlay network.

### 1.1. Bridge, Host, and None Are Different Modes

| Driver/mode | Overview | Use case |
| --- | --- | --- |
| `bridge` | Private network for containers with a bridge on the Docker host/backend | Web, API, database on the same host |
| `host` | Container uses the host's network namespace in supported environments | Cases requiring controlled host networking |
| `none` | Not attached to a network driver for external communication; only basic elements like loopback remain | Network-isolated tasks |
| `overlay` | Network spanning multiple Docker hosts when infrastructure is properly configured | Some multi-host/orchestration models |

The remainder of this lesson focuses on the **`bridge` driver**. Do not confuse a “user-defined bridge” with `network_mode: host` or assume Docker Compose automatically builds an overlay.

### 1.2. What a Container Sees

A container has its own IP address within the subnet of the bridge it joins, along with routes and DNS configuration. Inside a container, `127.0.0.1` (`localhost`) refers only to **that container's own network namespace**, not the host machine or another container.

For example, if an API in container `api` listens on `0.0.0.0:3000`:

- A container on the same user-defined bridge typically calls `http://api:3000`.
- The host can call `http://127.0.0.1:8080` if the API has published host port `8080` accordingly.
- From container `frontend`, calling `http://127.0.0.1:3000` connects to **`frontend` itself**, not `api`.
- If the app inside `api` listens only on `127.0.0.1:3000` of that container, other containers normally **cannot** reach it via `api`'s bridge IP.

The address an app binds to and how its network is declared are two separate requirements.

## 2. How Do the Default Bridge and a User-Defined Bridge Differ?

Linux Docker Engine typically comes with a pre-created network named `bridge`. When you run a container **without passing `--network`**, the Engine usually attaches it to the default `bridge`.

You can also create a network using the same **bridge driver**, defined by the user:

~~~bash
docker network create --driver bridge lesson-bridge
~~~

Both networks use the same driver, yet they **do not provide the same service discovery experience**.

| Characteristic | Default `bridge` | User-defined bridge |
| --- | --- | --- |
| Creation | Pre-created by Docker Engine | Created by user/Compose |
| Selection in `docker run` | Typically the default when `--network` is omitted | Selected via `--network lesson-bridge` |
| Automatic **container-name** resolution | **No** in default usage | **Yes** via Docker DNS for containers on the same network |
| Name-based service discovery | Inconvenient; tends to force IP usage or legacy links | Typically uses service names/aliases |
| Isolation across app groups | Unspecified containers may all share the same bridge | Creates dedicated networks per group/scope |
| Connect/disconnect running containers | More limited in the default model; user-defined networks are preferred for reconfiguring | Supports `docker network connect`/`disconnect` |
| Subnet, gateway, driver options | Default configuration leans daemon-level | Can be configured per network at creation time |
| Container-to-container on same network | Often possible via **IP**, subject to firewall policy | Uses IP and DNS names when policy permits |
| Publishing ports to host | Uses `-p`/`--publish` | Also uses `-p`/`--publish` |
| Basic scope | Within one Engine | Within one Engine |

**Recommended default:** multi-container applications should use a **user-defined bridge** or a network created by Docker Compose. The default `bridge` remains useful for understanding fundamentals and quick single-container tests, but it is inconvenient for service naming, grouping applications, or long-term operations.

### 2.1. User-Defined Bridges Have Embedded DNS

Docker provides an **embedded DNS server** for containers on user-defined networks. Often you can observe the resolver address `127.0.0.11` in `/etc/resolv.conf` inside Linux containers on this type of network. DNS resolves container names and network aliases within the relevant network scope.

DNS names/aliases avoid hardcoding IP addresses, since container IPs can change after recreation. However:

- DNS only **finds the address**; the application must still listen on the right port and network interface.
- Containers must belong to **a shared network that can resolve the name**; names from another network do not appear automatically.
- DNS answers reflect current state; applications should reconnect and use retry/backoff when a service container is replaced.
- Do not treat internal DNS as absolute security proof: containers on the same network can still reach open ports if policy allows.

### 2.2. The Default Bridge Does Not Automatically Resolve Container Names

On the default `bridge`, a container normally cannot run `ping other-container` or `wget http://other-container/` to automatically discover another container's IP solely by Docker name. Legacy `--link` used to inject mappings/environment variables for some cases, but it **is deprecated**; new systems should not rely on it.

The default bridge can still let containers on the same network talk via **IP addresses** if network policy allows, so “no name resolution” does not mean “no network connectivity.”

## 3. Traffic Model: Container-to-Container and Container-to-Host

~~~mermaid
flowchart LR
    subgraph N["User-defined bridge: lesson-bridge"]
        W["web:80"]
        A["api:3000"]
        DB["database:5432"]
        W <-->|"http://api:3000"| A
        A <-->|"database:5432"| DB
    end
    H["Host browser"] -->|"127.0.0.1:8086 -> web:80\nwhen using -p"| W
    O["External client"] -.->|"Does not automatically reach database just via shared network"| DB
~~~

This diagram is architectural; for a service to be reachable, an application must actually listen on the port and pass matching connectivity/authentication rules.

### 3.1. Internal Ports Do Not Need `-p` for Same-Network Access

Suppose `web` calls the API at `api:3000` and `api` calls the database at `database:5432`. If the containers are on the same bridge and services listen on reachable interfaces, **publishing ports to the host is not required** for them to communicate.

In fact, exposing `-p 5432:5432` for the database just so the API can connect is **unnecessary and creates risk**. The API should use the internal DNS name and container port. Only services that need traffic from the host or external networks should publish ports appropriately.

### 3.2. `-p` Maps a Host Port to a Container Port

Example:

~~~bash
docker run -d --name bridge-lab-public --network lesson-bridge -p 127.0.0.1:8086:80 nginx:alpine
~~~

This example explains syntax; run it **only after** creating `lesson-bridge` in Section 5. Running it beforehand will fail because the network does not exist yet.

Meaning:

- `80`: port Nginx listens on **inside the container**.
- `8086`: port users access **on the host**.
- `127.0.0.1`: instructs Docker to publish on the host loopback, limiting direct access from other networks in standard setups.
- `lesson-bridge`: network the container joins to exchange traffic with other containers.

Once running, access `http://127.0.0.1:8086/` from the appropriate host machine. That is the **published-port path**, different from `http://bridge-lab-public:80` from a container on the same network.

If you write `-p 8086:80` without specifying a host IP, Docker normally publishes on **all host interfaces** per daemon/network driver settings, potentially making the service reachable from external networks. Do not publish databases, admin UIs, or sensitive endpoints broadly without firewall and authentication designs.

### 3.3. `EXPOSE` Is Only Metadata

A Dockerfile instruction:

~~~dockerfile
EXPOSE 3000
~~~

does not publish a port to the host. It documents the port the application expects to use. `docker run -p`, Compose `ports:`, or custom network settings determine how the host or other networks can connect.

Conversely, even if a Dockerfile has no `EXPOSE`, you can still publish a container port if the application actually listens on it.

## 4. Observing the Default Bridge Network

The hands-on sections use `alpine:3.21` as a client container and `nginx:alpine` as an HTTP service so no source code is needed. An active Docker Engine/CLI and ability to pull public images are required. Use only container names prefixed with `bridge-lab` to avoid colliding with real resources.

### 4.1. List and Inspect Pre-Existing Networks

~~~bash
docker network ls
docker network inspect bridge
docker network inspect --format '{{json .IPAM.Config}}' bridge
~~~

In a Docker Engine supporting the bridge driver, the list typically includes `bridge`, `host`, and `none`. The `inspect bridge` output describes the driver, subnet, gateway, options, and connected endpoints/containers, depending on the environment.

**Do not hardcode** a subnet like `172.17.0.0/16` into code to reach containers. That value is common on Linux, but it can vary based on daemon configuration, active networks, and backend OS.

### 4.2. Run a Web Container on the Default Bridge

~~~bash
docker run -d --name bridge-lab-default-web --network bridge nginx:alpine
docker ps --filter name=bridge-lab-default-web
docker inspect --format '{{json .NetworkSettings.Networks}}' bridge-lab-default-web
~~~

`--network bridge` is written explicitly for clarity; on standard Engines, omitting the network flag also attaches new containers to the default `bridge`. This command does not publish Nginx's port to the host because **`-p` is omitted**.

Retrieve the IP assigned by Docker:

~~~bash
docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' bridge-lab-default-web
~~~

You may see an internal IP such as `172.17.0.2`, which is **only an example**. Your IP may differ or change after recreation. Do not use this illustrative IP if `inspect` on your machine returns a different value.

### 4.3. Test Name Resolution on the Default Bridge

~~~bash
docker run --rm --network bridge alpine:3.21 sh -c 'nslookup bridge-lab-default-web || echo "Default bridge has no container-name DNS"'
~~~

Normally, `nslookup bridge-lab-default-web` **receives no automatic internal Docker DNS record** on the default `bridge`. The output may be a resolution failure or a response from external DNS that does not recognize the name. The key takeaway is that the default bridge does not provide container-name discovery like a user-defined bridge.

Meanwhile, if containers are permitted to communicate on the same bridge, the inspected IP address still works for HTTP. Replace `IP_NGINX` below with the **actual IP** of `bridge-lab-default-web`:

~~~bash
docker run --rm --network bridge alpine:3.21 wget -qO- http://IP_NGINX/
~~~

This command contains a **placeholder** to substitute manually; do not run `IP_NGINX` literally. When working, Nginx returns its default HTML page. The lesson: the default limitation here is **name discovery**, not a lack of network connectivity.

If IP access fails, verify Nginx's status, subnet, firewall/ICC policy, and that both containers truly belong to `bridge`. Altered network policies can make results differ from defaults.

### 4.4. Clean Up the Default Bridge Lab Container

~~~bash
docker stop bridge-lab-default-web
docker rm bridge-lab-default-web
~~~

Do not delete the Engine's default `bridge` network. It is a Docker-managed network component; this lesson does not alter or remove the default bridge.

## 5. User-Defined Bridge Lab: Calling Containers by Name

Create a dedicated network for the lab:

~~~bash
docker network create --driver bridge lesson-bridge
docker network ls
docker network inspect lesson-bridge
~~~

The `lesson-bridge` network still uses the **bridge driver**, yet Docker configures dedicated DNS/service discovery and manages endpoints belonging to this network.

### 5.1. Attach Web and Client to the Same Network

~~~bash
docker run -d --name bridge-lab-web --network lesson-bridge nginx:alpine
docker run --rm --network lesson-bridge alpine:3.21 sh -c 'nslookup bridge-lab-web; wget -qO- http://bridge-lab-web/ | head -c 120'
~~~

Once Nginx has started, `nslookup bridge-lab-web` normally resolves to the IP of `bridge-lab-web`'s endpoint on `lesson-bridge`. `wget` returns the first bytes of the Nginx page. No `docker run -p` is needed for two containers on the **same network** to communicate.

If run too quickly after starting Nginx, the first request might return `connection refused`; inspect `docker logs bridge-lab-web` or retry once the service is ready. DNS resolution succeeding **does not mean** the HTTP server is already accepting requests.

### 5.2. Inspect DNS Inside the Container

~~~bash
docker run --rm --network lesson-bridge alpine:3.21 cat /etc/resolv.conf
~~~

In many environments, you will see `nameserver 127.0.0.11`, the address of the embedded DNS inside the network namespace. Docker manages this resolver to resolve names/aliases of reachable containers on user-defined networks and forward external DNS queries per configuration.

Do not configure applications to hardcode `127.0.0.11` as a universal DNS endpoint across environments (Kubernetes, host networking, or other runtimes). Use the DNS mechanism and service names provided by the orchestration platform.

### 5.3. Inspect Names, IPs, and Endpoints

~~~bash
docker network inspect --format '{{json .Containers}}' lesson-bridge
docker inspect --format '{{json .NetworkSettings.Networks}}' bridge-lab-web
docker inspect --format '{{.HostConfig.NetworkMode}}' bridge-lab-web
~~~

Between containers, use `bridge-lab-web:80` by name and **internal service port**, not a long-lived fixed IP. When a container is recreated, Docker may assign a new IP, whereas the name/alias is re-registered if the configuration is preserved.

### 5.4. Test Isolation Between Two Separate Networks

Create a second network:

~~~bash
docker network create --driver bridge lesson-isolated
docker run --rm --network lesson-isolated alpine:3.21 sh -c 'nslookup bridge-lab-web || echo "Name not found on separate network"'
~~~

A container belonging only to `lesson-isolated` does not automatically receive `bridge-lab-web` from `lesson-bridge` in its DNS. Isolation rules also normally prevent direct connectivity between separate bridge networks without additional routing or port publishing.

**Note:** do not use a DNS error alone to claim “no network path exists whatsoever” in every setup. Host routing, published ports, multi-network containers, firewall policies, and application proxies can create paths between networks that do not share DNS.

### 5.5. Network Alias: Multiple Names for One Endpoint

When creating a container, you can assign network-scoped aliases:

~~~bash
docker run -d --name bridge-lab-backend --network lesson-bridge --network-alias api alpine:3.21 sleep 1200
docker run --rm --network lesson-bridge alpine:3.21 nslookup api
~~~

On `lesson-bridge`, DNS can resolve the alias `api` to the `bridge-lab-backend` endpoint. Aliases are useful when container names vary or when implementing service-oriented architectures.

However, do not share the same alias across multiple containers if the application implicitly assumes a single fixed IP. If multiple endpoints share one alias, DNS may return multiple addresses, and the selected order/target does not guarantee sticky sessions. Design proper health checks, retries, load balancing, and session handling.

## 6. Attaching Another Network to a Running Container

A container can connect to multiple user-defined networks simultaneously. For example, suppose you have a diagnostic container on the default `bridge` that needs to inspect `web` on `lesson-bridge`:

~~~bash
docker run -d --name bridge-lab-client --network bridge alpine:3.21 sleep 1200
docker network connect lesson-bridge bridge-lab-client
docker inspect --format '{{json .NetworkSettings.Networks}}' bridge-lab-client
docker exec bridge-lab-client sh -c 'nslookup bridge-lab-web; wget -qO- http://bridge-lab-web/ | head -c 80'
~~~

Once connected to `lesson-bridge`, the client gains an endpoint on the new network and can resolve `bridge-lab-web` within that network's scope. This modifies a **running container** without rebuilding its image.

Disconnect:

~~~bash
docker network disconnect lesson-bridge bridge-lab-client
docker inspect --format '{{json .NetworkSettings.Networks}}' bridge-lab-client
~~~

Once disconnected from `lesson-bridge`, the client no longer has an endpoint on that network. Active TCP connections over the detached endpoint may break; do not do this casually in production.

**Permissions and accountability note:** connecting an extra container to a backend network **opens a new access path**. Do not attach debug/CI containers to a production database network merely for convenience without verifying permissions and necessity.

### 6.1. A Multi-Network Container Is Not Automatically a Router

A container connected to `frontend` and `backend` can reach services on both networks, but Docker does not by default turn that container into a packet-forwarding router between the two networks. However, **the application running inside can proxy traffic**, so multi-homing remains a critical security decision.

If a proxy container sits on both a public network and a data network, control its service endpoints, authentication, and what content it is permitted to forward.

### 6.2. Temporary Cleanup of Lab Containers and Networks

The commands below target only the resources created in this lesson:

~~~bash
docker stop bridge-lab-client bridge-lab-web bridge-lab-backend
docker rm bridge-lab-client bridge-lab-web bridge-lab-backend
~~~

Run only for containers you actually created; if any name does not exist, Docker reports not found and you can skip that item.

If you ran the `bridge-lab-public` port-publishing example in Section 3, that container must also be stopped/removed **before removing the network**:

~~~bash
docker stop bridge-lab-public
docker rm bridge-lab-public
~~~

After cleaning up all lab endpoints:

~~~bash
docker network rm lesson-bridge lesson-isolated
~~~

Delete the lab networks only when no **other** containers use them. If `docker network rm` reports active endpoints, run `docker network inspect` to identify members; do not force-delete others' resources.

## 7. Docker Compose Creates a Default User-Defined Bridge

With Docker Compose running services on a single Docker Engine, if `networks:` is not explicitly declared, Compose normally creates a **dedicated default network for the project** and attaches the services to it. This is essentially a Compose-managed user-defined network, typically using the bridge driver on standard Engines.

Example self-contained `compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8086:80"

  client:
    image: alpine:3.21
    command: ["sleep", "3600"]
~~~

In the directory containing the file, run:

~~~bash
docker compose -p bridge-compose-lab config
docker compose -p bridge-compose-lab up -d
docker compose -p bridge-compose-lab ps
docker compose -p bridge-compose-lab exec client sh -c 'nslookup web; wget -qO- http://web/ | head -c 120'
~~~

In this project, `client` resolves the `web` service name on the default Compose network. Neither `links:` nor `ports:` on `web` is required just for `client` to call `http://web:80`. The `ports:` block in the example lets the **host** reach Nginx at `http://127.0.0.1:8086/`.

View the network name:

~~~bash
docker network ls
docker network inspect bridge-compose-lab_default
~~~

Compose normally names networks from the project name and network key, such as `bridge-compose-lab_default`. The actual name can vary based on `name:`, `networks.<name>.name`, or project naming settings; when unsure, verify with `docker network ls` and labels.

Clean up the project:

~~~bash
docker compose -p bridge-compose-lab down
~~~

Compose typically removes containers and networks **managed by the project**. It does not delete external networks belonging to other projects. If a project has persistent volumes, `docker compose down` differs from `docker compose down -v`; do not pass `-v` casually when you only intend to clean up networks and containers.

### 7.1. Do Not Call `localhost` to Reach Another Service

Suppose service `web` has an HTTP client that needs to call an `api` container. In Compose, use:

~~~text
http://api:3000
~~~

not:

~~~text
http://localhost:3000
~~~

because `localhost` inside `web` is `web` itself. Likewise, do not use host-published port `8086` for internal communication when you can call `web:80` directly. Using service names makes recreating and scaling services flexible; IPs can change, so apps must handle reconnects when endpoints are replaced.

### 7.2. Service Name, Container Name, and Alias

In Compose, the **service name** is the standard identifier for containers on the same network to find each other. Additional network aliases can be declared if needed, using stable names and avoiding duplicates on the same network.

You do not need to set `container_name:` on every service just to make DNS work. Hardcoding container names can also prevent scaling multiple replicas in some Compose workflows. Service identity is more suitable than individual container names.

## 8. Separating Frontend and Backend with Multiple User-Defined Bridges

For an application with a proxy, API, and database on the same Engine, you can split into two networks:

- `frontend`: where the proxy and API communicate.
- `backend`: where the API and database communicate.

Only the API joins **both networks** to talk to the proxy and database. The proxy has no direct endpoint on backend; the database does not belong to frontend.

~~~mermaid
flowchart LR
    subgraph F["frontend bridge"]
        W["web (proxy)"]
        AF["api (frontend endpoint)"]
        W --- AF
    end
    subgraph B["backend bridge"]
        AB["api (backend endpoint)"]
        D["db"]
        AB --- D
    end
    AF --- A["Same api container"] --- AB
    H["Host / browser"] -->|"Published web port"| W
~~~

Compose example **simulating the topology** with easily testable containers:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8087:80"
    networks:
      - frontend

  api:
    image: alpine:3.21
    command: ["sleep", "3600"]
    networks:
      - frontend
      - backend

  db:
    image: alpine:3.21
    command: ["sleep", "3600"]
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
~~~

Save this in a **separate Compose directory** rather than overwriting the Section 7 example. This example **does not run a real database**: `db` is simply an Alpine container sleeping to test DNS, and `api` is also just a test container. It teaches network segmentation, not a complete production stack.

Verify:

~~~bash
docker compose -p bridge-segment-lab up -d
docker compose -p bridge-segment-lab exec api nslookup db
docker compose -p bridge-segment-lab exec api nslookup web
~~~

To test from `frontend` without relying on utilities inside the Nginx image, run a **temporary Alpine client container** on the frontend network; confirm the actual network name via `docker network ls` if Compose customized naming.

Example using BusyBox `nslookup`, run **before tearing down the Compose project**:

~~~bash
docker run --rm --network bridge-segment-lab_frontend alpine:3.21 sh -c 'nslookup db || echo "db is not in frontend DNS"'
docker compose -p bridge-segment-lab down
~~~

Since `db` belongs only to `backend`, `frontend` DNS does not advertise `db`. However, `api` has access to both networks and can forward traffic at the application layer if programmed to do so. This is **segmentation**, not an absolute security policy.

### 8.1. Do You Need to Publish the Database Port?

If the API and database share `backend`, the API uses:

~~~text
db:5432
~~~

assuming PostgreSQL is actually listening on that port. You do not need:

~~~yaml
ports:
  - "5432:5432"
~~~

on the database service just for the API to reach it. Publishing the database port to the host expands the attack surface; require clear justification, source address restrictions, authentication, and network policies if host admin tools need access.

### 8.2. What Does `internal: true` Mean?

In Compose, you can configure:

~~~yaml
networks:
  backend:
    internal: true
~~~

to request an **externally isolated network** per Docker's mechanism. Practical behavior depends on driver and version; in many setups, `internal` blocks standard egress from that network to external networks. However, if a container is also attached to **another network**, it can still reach outside through that other network. And `internal: true` does not replace firewalls, authentication, or least privilege among containers on the backend network.

Do not add `internal: true` mechanically to a database or API if the app needs DNS, an auth service, or external services. Check real paths and required valid connections.

## 9. IPAM, Subnets, Gateways, and Bridge Options

Docker can choose subnets automatically for user-defined bridges. In some environments, you must plan subnets to avoid overlapping VPNs, VPCs, office networks, or networks managed by another Docker Engine.

**Illustrative example only**:

~~~bash
docker network create --driver bridge --subnet 172.30.250.0/24 --gateway 172.30.250.1 lesson-custom-ipam
docker network inspect --format '{{json .IPAM.Config}}' lesson-custom-ipam
~~~

**Do not run this verbatim without verifying the subnet does not collide with real networks.** `172.30.250.0/24` is an example and might conflict with your organization's VPN or host routing. On overlap, containers may lose connectivity to host/VPN services or route packets unexpectedly.

If a container needs a static IP, the network must have matching IPAM/subnet settings and conflicts must be managed; however, for service-to-service communication, **DNS names** are usually preferable to hardcoded IPs.

### 9.1. Host Bridge Devices and Docker Networks Are Not Synonymous

On Linux, the default `bridge` usually uses the `docker0` device, while user-defined bridges can create separate bridge interfaces. Names, configuration, and host visibility depend on the system.

The Docker bridge driver offers advanced options, such as controlling inter-container connectivity, masquerading/NAT, or the bridge device name. Modify these options only with a clear goal, understanding firewall/routing effects, and testing in a production-like environment. Avoid manually editing Docker's iptables/nftables rules without understanding how the Engine manages them.

### 9.2. Published Ports and NAT

Docker Engine normally configures NAT/port forwarding so traffic arriving at a **host port** is forwarded to the container port. Specific mechanisms vary by environment, driver options, and firewall backend.

Operational consequences:

- If another process/container already uses the host port, Docker may report **port is already allocated** or a bind error.
- Binding `127.0.0.1` restricts access to loopback in standard setups, though Engine versions and network modes must be checked under strict security policies.
- Host `8086` and container `80` are two different ports; Nginx does not need to change its listening config to 8086.
- Port publishing neither adds container DNS records to the default `bridge` nor merges two user-defined networks into one.

### 9.3. IPv6, MTU, and Corporate Networks

Docker supports IPv6 on bridges depending on daemon/network settings, though subnet allocation, host routing, NAT, and policies must be designed explicitly; do **not** assume every user-defined bridge has working IPv6.

Hard-to-diagnose issues also stem from VPN/tunnel MTUs differing from the host network, proxies configured for the daemon but not containers, or OS firewalls. Before changing MTU or disabling firewalls, gather path evidence and coordinate with network administrators.

## 10. Docker Desktop, Rootless Docker, and Host Networking

Some Linux guides say “inspect `docker0` on the host,” “ping the container IP directly,” or “edit iptables on the host.” These steps **do not apply verbatim** to every Docker environment.

| Environment | Key takeaway | Preferred observation method |
| --- | --- | --- |
| Docker Engine on Linux | Bridge/veth, routes, and firewall normally live on the Linux host | `docker network inspect`, host tools with admin permissions |
| Docker Desktop on Windows/macOS | Linux containers run inside a backend/VM; host does not necessarily see `docker0` or route directly to bridge IPs | `docker network inspect`, `docker run -p` and testing from host via published port |
| Docker Engine via remote `docker context` | Containers/networks live on the **remote daemon's** host, not the laptop running CLI | `docker context ls`, `docker info`, inspect on target daemon |
| Rootless Docker | Networking and forwarding may use user-space mechanisms, differing from standard root daemon | Docker CLI and rootless docs for your Engine version |
| CI runners or separate Buildx builders | Network during `RUN` build steps is not necessarily the runtime container network | Check builder driver, Dockerfile build network, and CI config |

Checking context and daemon:

~~~bash
docker context ls
docker info --format '{{.Name}} {{.OSType}}/{{.Architecture}}'
docker network ls
~~~

### 10.1. Host to Container on Docker Desktop

Normally, the clearly supported way on Docker Desktop for the host to reach an app in a Linux container is **port publishing**:

~~~bash
docker run --rm -d --name bridge-lab-host-port -p 127.0.0.1:8090:80 nginx:alpine
~~~

Then access from the host:

~~~bash
curl http://127.0.0.1:8090/
~~~

Older Windows PowerShell may alias `curl`; use `curl.exe` when exact curl syntax is required. After testing:

~~~bash
docker stop bridge-lab-host-port
~~~

Because the container ran with `--rm`, it is removed upon stopping. Do not rely on virtual bridge IPs to reach containers directly from Windows/macOS; backend addresses may not be routable from the host OS.

### 10.2. Container to a Service on the Host

From a container, `127.0.0.1` is the container's loopback. Docker Desktop typically provides `host.docker.internal` to reach the host from containers when configuration permits. On Linux Docker Engine, some versions/setups support `--add-host host.docker.internal:host-gateway` to map a path to the host.

However, this is a **different scenario** from two containers communicating on a bridge; do not replace `http://api:3000` with `host.docker.internal` if `api` is already a service on the same network. Reaching the host from a container also depends on the host service listening on the right interface, firewall rules, and network policies.

### 10.3. BuildKit Networking Differs from Runtime Bridge

A Dockerfile instruction:

~~~dockerfile
RUN curl -fsSL https://example.com/
~~~

executes in the **build context** managed by BuildKit. It is not simply a container attached to `lesson-bridge`. When a build step cannot reach a package registry, check proxies, DNS, builder driver, build network mode, and CI policies; do not assume `docker network connect lesson-bridge` fixes BuildKit networking.

Never place passwords/tokens in a Dockerfile or print them to logs to “debug networking”; if build steps need repository credentials, use BuildKit secret/SSH mounts and trusted policies.

## 11. Network Segmentation Is Part of Security, Not All of It

Bridge networks help organize connectivity paths and prevent unrelated containers from crowding onto the default `bridge`. However, **being on a user-defined bridge does not protect a container from other containers on the same network**.

### 11.1. Internal Connections Still Require Authentication

When two containers can communicate on the same bridge, ports listening on internal interfaces are directly reachable **without `-p`**. Never assume “the database doesn't publish a port, so it needs no password.” A compromised container on the same network can attempt to connect to internal services.

Principles:

1. Attach containers only to the networks they genuinely need.
2. Do not publish databases, caches, message brokers, or admin APIs to the host unnecessarily.
3. At the application layer, enforce authentication/authorization, TLS where appropriate, and least privilege.
4. Do not grant the Docker socket or Engine control permissions to untrusted containers.
5. Manage secrets via secure injection, avoiding baking them into images or placing them in URLs/logs.
6. Verify egress and required network policies; internal DNS is not an egress-blocking mechanism.

### 11.2. Containers on the Same Bridge Can Usually Reach Any Listening Port

Suppose container `api` has both HTTP port `3000` and debug port `9229` listening on `0.0.0.0`. If two containers on the same bridge can talk freely, the other container can reach **the debug port as well**, even if the Dockerfile only had `EXPOSE 3000`. `EXPOSE` is not a firewall.

Configure applications to listen only on authorized interfaces/ports, disable debug endpoints in production, and apply stronger network controls when strict isolation is required.

### 11.3. Do Not Use Container IP as a Security Identity

IPs can change upon recreation; different services can share DNS names/aliases across networks; networks can gain new members. Do not treat a bridge IP address as sole proof that a request came from an authorized service. Prefer service identity, application credentials, or verifiable authentication.

### 11.4. Published Ports Are Affected by Firewalls and Daemon Configuration

Docker configures forwarding/NAT/firewall rules per driver and environment. A simple host firewall does not necessarily govern traffic to **published container ports** along the same path. When external blocking policies are required, understand how Docker Engine integrates with iptables/nftables, the `DOCKER-USER` chain, or your firewall backend, and test from an independent network source.

Do not run `curl localhost` alone and conclude a service is unreachable from the LAN. In real systems, test from the actual source/destination and coordinate with network/security teams before exposing ports.

# 12. Container Connectivity Diagnostic Workflow

Diagnostics should progress from **which network** to **which name**, and only then to **TCP port** and **application**. A `connection refused` error is completely different from `no such host`.

~~~mermaid
flowchart TD
    A["Container A cannot call Container B"] --> B["Verify A/B are running"]
    B --> C["Inspect Networks, Name, Aliases"]
    C --> D{"Same user-defined network?"}
    D -->|No| E["Attach proper network / fix Compose"]
    D -->|Yes| F["Try resolving B's name"]
    F --> G{"DNS returns right IP?"}
    G -->|No| H["Check service name, alias, DNS, endpoint status"]
    G -->|Yes| I["Try TCP to B:container-port"]
    I --> J{"TCP connection opens?"}
    J -->|No| K["Check listener, bind address, port, firewall"]
    J -->|Yes| L["Check HTTP/protocol, auth, TLS, readiness"]
~~~

### 12.1. Gather State and Connected Networks

~~~bash
docker ps -a
docker network ls
docker inspect --format '{{json .NetworkSettings.Networks}}' bridge-lab-web
docker network inspect lesson-bridge
docker logs --tail 100 bridge-lab-web
~~~

Commands referencing `bridge-lab-web` and `lesson-bridge` work only while those lab resources still exist. Once the lab has been cleaned up, substitute real container/network names and do not recreate resources just to “make diagnostic logs look clean.”

In `docker inspect .NetworkSettings.Networks`, check:

- The **network names** the container is actually attached to.
- The **IPAddress/Gateway** of each endpoint.
- The **Aliases** configured by Docker or Compose.
- For containers attached to **multiple networks**, each network has its own IP and aliases.

### 12.2. Test DNS Inside a Container

With an Alpine container attached to a user-defined bridge:

~~~bash
docker exec bridge-lab-client cat /etc/resolv.conf
docker exec bridge-lab-client nslookup bridge-lab-web
~~~

The container must be running and include `nslookup`. Minimal images like `scratch` or distroless may lack `sh`/`nslookup`. If policy permits, run a **temporary debug container** on the same network:

~~~bash
docker run --rm --network lesson-bridge alpine:3.21 nslookup bridge-lab-web
~~~

Do not mistake a missing `nslookup` binary for a DNS error. And if the name resolves, still test HTTP/TCP.

### 12.3. Check Which Port the Service Listens On

If authorized and the image contains the tool:

~~~bash
docker exec bridge-lab-web sh -c 'netstat -lnt 2>/dev/null || echo "netstat not in image"'
~~~

Many production-minimized images lack `netstat` or `ss`. Rely on application logs, service configuration, and testing from a client container. With the Nginx lab, the web server listens on port `80` by default once ready.

Symptoms:

- **DNS lookup fails:** check network, service name, alias, resolver.
- **Connection refused:** usually reached the target IP, but no listener is on that port or it was actively rejected; verify the running app and bind interface.
- **Timeout:** may be routing, firewall, policy, unresponsive service, or a dropped network path; inspect hop by hop.
- **HTTP 401/403:** TCP/HTTP works; inspect authentication/authorization.
- **TLS error:** TCP likely reached the service, but certificate/hostname/CA chain is wrong; fix trust/config rather than disabling TLS verification.

### 12.4. Check Port Mappings from the Host

~~~bash
docker port bridge-lab-public
docker inspect --format '{{json .NetworkSettings.Ports}}' bridge-lab-public
~~~

Distinguish **container port** from **host binding**. If no mapping appears, verify whether `-p` or Compose `ports:` was used at container creation; `EXPOSE` alone creates no mapping.

To keep a service reachable only from the local host, use an address binding such as `127.0.0.1:8086:80` where platform and policy allow, then test from both loopback and another machine to verify exposure.

### 12.5. Do Not Put Wrong Names or Addresses in Configuration

Common misconfigurations:

| Caller location | Common wrong address | Usually right address | Reason |
| --- | --- | --- | --- |
| Container `web` calling `api` on the same Compose network | `localhost:3000` | `api:3000` | `localhost` belongs to `web` |
| Container `api` calling database `db` on the same backend | `127.0.0.1:5432` | `db:5432` | Database is a separate container |
| Host browser calling Nginx with `-p 8086:80` | `nginx:80` | `127.0.0.1:8086` | Host does not automatically use Docker embedded DNS |
| Container on same bridge calling Nginx | `127.0.0.1:8086` | `nginx:80` | Use service DNS and internal port |
| App in container binds `127.0.0.1:3000` | Another container calling `api:3000` gets refused | App binds `0.0.0.0:3000` when bridge access is needed | Loopback is container-internal |
| CI/remote host accessing a published host port | `localhost:8086` on CI machine | Daemon host's hostname/IP and permitted port | CI's localhost is not the daemon |

Not every “usually right” address works in every setup. The common rule is to identify **which network namespace the requesting process runs in** and how the target service is published or routed.

## 13. Typical Operational Cases

### Case 1 — API Cannot Find the Database by Name

**Scenario:** two containers were started with `docker run` without specifying a network. The API is configured with hostname `database`, yet logs report `getaddrinfo ENOTFOUND database` or `Name does not resolve`.

**Analysis:** both may have attached to the default `bridge`, where container names do not resolve automatically. Before changing database credentials, check:

~~~bash
docker inspect --format '{{.HostConfig.NetworkMode}}' API_CONTAINER
docker inspect --format '{{.HostConfig.NetworkMode}}' DATABASE_CONTAINER
~~~

Replace `API_CONTAINER` and `DATABASE_CONTAINER` with actual names. Durable fix: create a user-defined bridge, attach both containers to the same network, use the proper database name or alias, and re-test DNS/port. With Compose, place both services on the same network and call by service name.

**Do not** fix this by copying the database's IP into a config file and ignoring DNS: container addresses can change on recreation.

### Case 2 — API Calls the Database Fine, Yet the Host Cannot Reach Web

**Scenario:** `api` and `db` share a network, but the browser on the host cannot open `http://127.0.0.1:3000`.

**Analysis:** a working internal bridge does not mean the application has a **published host port**. Verify whether the web/API container specifies `-p` or Compose `ports:`, and whether the app actually listens on the internal port and appropriate interface.

For local development, a typical host-local setup is:

~~~bash
docker run -d --name bridge-lab-webhost --network lesson-bridge -p 127.0.0.1:8086:80 nginx:alpine
~~~

Run only if `lesson-bridge` exists and host port `8086` is free. To reach the container from the host, use `http://127.0.0.1:8086/`; to reach it from a container on the same bridge, use `http://bridge-lab-webhost:80/`. Do not publish the database to the host just to fix a browser-to-web issue.

### Case 3 — Service Worked Yesterday, Fails Today After `docker compose up`

**Scenario:** an app stored `api`'s fixed IP, then Compose recreated `api` after an image update. The name `api` still exists, but its IP changed.

**Analysis:** Docker/Compose preserves service-name DNS on the network, not the endpoint IP of replaced containers. If the old TCP connection closed, the client must open a new one; if the app caches IPs improperly, it may keep calling the old address.

**Fix:** use the service name instead of a hardcoded IP, configure proper connection pooling/reconnects, implement retry with backoff, and verify readiness. DNS can return the new IP, but it cannot automatically repair broken existing connections.

### Case 4 — Only VPN Users Cannot Reach External Networks

**Scenario:** a Docker network was created with a subnet overlapping the corporate network, e.g., both paths route to `172.20.0.0/16`.

**Analysis:** routes in the network namespace or host may send traffic into the bridge instead of the VPN, or vice versa. This is not simply a Docker DNS bug.

**Fix:** inspect network subnets/IPAM with `docker network inspect`, check host/VPN routes and CIDR allocation plans. Move the network to a **non-conflicting range** per plan; avoid deleting/recreating networks used by live services without scheduling downtime.

### Case 5 — Placed on the Same Bridge, Database Accessed Unintentionally

**Scenario:** a database container shares a bridge with unrelated apps that do not need it, or was published with `-p 0.0.0.0:5432:5432`.

**Analysis:** being on a user-defined bridge does not block connections from other members of the same network; published ports can expose the database on host interfaces. Neither `EXPOSE` nor network names act as access-control lists.

**Fix:** separate a backend network, remove unnecessary port publishing, attach only apps that require backend access, and combine authentication, TLS, data permissions, and verified firewall policies. If data or credential exposure is suspected, follow incident-response procedures rather than merely renaming networks.

## 14. Comprehensive Hands-On Exercises

### Exercise A — Default Bridge and Container Names

1. Use `docker network ls`/`docker network inspect bridge` to inspect the default bridge and its Engine-assigned subnet.
2. Start `bridge-lab-default-web` on `bridge` with no published host port.
3. From an Alpine container also on the default `bridge`, run `nslookup bridge-lab-default-web` and note the result.
4. Use `docker inspect` to obtain Nginx's IP and make an HTTP request to that **actual IP** from a container on the same bridge.
5. Explain why **testing by IP can succeed while testing by name fails**.
6. Stop/remove the test containers without touching the default `bridge` network.

### Exercise B — Create a User-Defined Bridge and Call via DNS

1. Create `lesson-bridge` with `docker network create --driver bridge`.
2. Run `bridge-lab-web` on `lesson-bridge`; test `nslookup bridge-lab-web` and `wget http://bridge-lab-web/` from a temporary Alpine container.
3. Inspect `/etc/resolv.conf` and explain the role of embedded DNS.
4. Create `lesson-isolated` and demonstrate that a container attached **only** to it does not get Nginx's name registered from the other network.
5. Attach a container to `lesson-bridge` with `docker network connect`, observe network/IP changes, then `disconnect`.
6. Explain network aliases and how service names differ from IPs.

### Exercise C — Distinguish Internal Paths and Port Publishing

1. Start Nginx on `lesson-bridge` with `-p 127.0.0.1:8086:80` while the host port is free.
2. From the **host**, call `http://127.0.0.1:8086/`; from a container on the same network, call `http://bridge-lab-public:80/`.
3. Explain why other containers should not call `127.0.0.1:8086` to reach Nginx.
4. If you remove `-p`, predict whether the host can still connect on 8086 and whether containers on the same bridge can still reach port 80.
5. If `-p 8086:80` is used without restricting the host IP, evaluate firewall/LAN risks and why access must be tested from another machine.

### Exercise D — Docker Compose and Network Segmentation

1. Run the `web`/`client` Compose example and verify both sit on the project's default network.
2. From `client`, call `web` by service name without declaring `links:`.
3. Run the example with `frontend`, `backend`, and `web`, `api`, `db` services in a separate directory/project.
4. Verify `api` sees DNS names for both `web` and `db`, whereas a container on `frontend` only does not automatically resolve `db`.
5. Explain why network segmentation does not eliminate the need for authentication/TLS on APIs and databases.
6. Describe the impact of setting `internal: true` on `backend` if `api` still needs to call an external service.

### Exercise E — Symptom-Based Diagnostics

For each message, state the **first check** and a reasonable fix:

| Symptom | Question the learner must answer |
| --- | --- |
| `getaddrinfo ENOTFOUND api` | Do both containers share a user-defined network and use the right service name? |
| `connect: connection refused` | Did the request reach the right IP/port, and is the app listening on the right interface? |
| `connection timed out` | Is there a routing, firewall, network segmentation, readiness, or egress issue? |
| `port is already allocated` | Which host port is taken; should you change the host port or stop an authorized process? |
| `curl localhost` fails inside a container | Which container does `localhost` belong to, and is the call targeting the wrong service? |
| Web works but database is exposed on LAN | Was a database host port published or attached to an overly broad network? |
| Docker Desktop does not show `docker0` | Does the bridge live inside the Linux VM backend, requiring CLI inspection? |

### Clean Up Lab Resources

Check first:

~~~bash
docker ps -a --filter name=bridge-lab
docker network ls
docker compose -p bridge-compose-lab ps -a
docker compose -p bridge-segment-lab ps -a
~~~

If you created those corresponding lab resources, stop and remove by exact name:

~~~bash
docker stop bridge-lab-default-web bridge-lab-web bridge-lab-backend bridge-lab-client bridge-lab-public bridge-lab-webhost
docker rm bridge-lab-default-web bridge-lab-web bridge-lab-backend bridge-lab-client bridge-lab-public bridge-lab-webhost
docker network rm lesson-bridge lesson-isolated lesson-custom-ipam
docker compose -p bridge-compose-lab down
docker compose -p bridge-segment-lab down
~~~

**Do not run the entire block verbatim** if you completed only part of the lab. Some containers/networks may **not exist** and Docker will report errors; select only the commands for resources you created, and check `docker network inspect` if a network still has active endpoints. Never use `docker network prune` or `docker system prune` on a shared Docker Engine for lab cleanup, and never remove the default `bridge` network.

**Completion criteria:** you can explain how default `bridge` and user-defined bridges differ in DNS and management scope; demonstrate internal access by service name on a user-defined bridge; distinguish container ports from published host ports; use `docker network inspect`/`connect`/`disconnect`; read Compose network configurations; and isolate DNS, TCP, firewall, listener, or application issues with evidence rather than guesswork.

### References

- [Docker: Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)
- [Docker: Networking overview](https://docs.docker.com/engine/network/)
- [Docker CLI: docker network create](https://docs.docker.com/reference/cli/docker/network/create/)
- [Docker CLI: docker network connect](https://docs.docker.com/reference/cli/docker/network/connect/)
- [Docker CLI: docker network disconnect](https://docs.docker.com/reference/cli/docker/network/disconnect/)
- [Docker CLI: docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker Compose: Networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose: Networks reference](https://docs.docker.com/reference/compose-file/networks/)
- [Docker: Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
- [Docker Desktop: Networking](https://docs.docker.com/desktop/features/networking/)
- [Docker Engine: Rootless mode](https://docs.docker.com/engine/security/rootless/)
