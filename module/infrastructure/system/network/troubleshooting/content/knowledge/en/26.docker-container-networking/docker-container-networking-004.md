# Isolating Internal DNS and Service Name Resolution Between Containers

An API container reports `getaddrinfo ENOTFOUND catalog` or `Name or service not known` when calling `http://catalog:8080`. On the host, `curl http://localhost:18080` succeeds. An operator rushes to edit OS DNS settings, add a public DNS record for `catalog`, or open firewall ports. Yet the root cause may simply be that **the two containers do not share a Docker network**, the client uses the wrong service name, or the application tries `localhost` instead of the service name advertised on the container network.

Docker provides name discovery scoped to **the network namespace and Docker networks the container joins**. On many user-defined networks, containers use Docker's **embedded DNS resolver** (often visible as `127.0.0.11` inside `/etc/resolv.conf`) to resolve container/service names and aliases. This mechanism is not host DNS, does not appear automatically on every network type, and **does not prove TCP/TLS/HTTP work** merely because a name returns an IP.

This lesson belongs to the **Docker and Containers** chapter of the **NETWORK_TROUBLESHOOTING** module. We practice a workflow establishing symptoms and scope, then checking DNS, IP, routing, TCP, TLS, and HTTP using tools, logs, and packet captures to pinpoint the root cause rather than altering configurations by guesswork.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Docker embedded DNS**, host upstream DNS, public DNS, and per-network-namespace name resolution.
2. Explain differences among **user-defined bridge**, **default bridge**, **host**, **none**, Docker Compose networks, overlay, and other drivers.
3. Identify service hostname, Compose **service name**, network alias, container name, hostname, and the meaning/limits of each.
4. Read `/etc/resolv.conf`, `/etc/hosts`, `/etc/nsswitch.conf` (when present) and choose properly among `getent`, `nslookup`, and `dig` to verify.
5. Inspect membership/aliases of both **source and destination containers** via `docker inspect` and `docker network inspect` without exposing secrets.
6. Separate **name resolution failure** from **no route to IP**, **TCP connection refused/timeout**, **TLS SNI/certificate**, and **HTTP/gRPC status**.
7. Understand why `localhost` inside a container usually **is not another container or the Docker host**.
8. Diagnose multi-network setups, Docker Compose project prefixes, DNS caching, multiple A/AAAA records, startup races, IPv6, and Docker Desktop.
9. Run a bounded Docker Compose lab without publishing host ports and clean up within proper scope.
10. Write a container DNS incident report, propose narrow changes, verify before/after, and plan rollback.

Names such as `catalog`, `api`, `db`, `catalog-internal` and ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` in this lesson are illustrative. Examples invoking `docker compose up` or `docker run` are for **authorized labs only**—never run them blindly on shared production infrastructure.

## 2. Architecture: Within What Scope Does DNS Answer?

### 2.1. Network Namespace Determines Perspective

A typical container has its own network namespace with interfaces, IPs, routes, loopback, and socket namespace. When an app inside the container invokes the resolver, it does not automatically share the host shell's DNS cache, nor does it necessarily see hostnames registered by containers on other networks.

~~~mermaid
flowchart LR
    subgraph H["Docker host"]
      subgraph N["User-defined network app_net"]
        API["Container api\nown IP"]
        CAT["Container catalog\nown IP"]
      end
      DNS["Docker embedded DNS\noften 127.0.0.11 inside container"]
      UP["Upstream DNS\nexternal names"]
    end
    API -->|"Query catalog"| DNS
    DNS -->|"catalog's IP on app_net"| API
    API -->|"TCP to IP:8080"| CAT
    DNS -->|"Query external names if needed"| UP
~~~

This is a logical diagram. `127.0.0.11` is the resolver address **seen from the container namespace**, not a DNS server publicly exposed on the host or an arbitrary address usable from every network. Actual IPs and network IDs change across container/network creations.

**Two questions must stay separate:**

- **What address does the name return?** Determined by resolver, Docker network membership, aliases, and policy.
- **Does connecting to that IP/port succeed?** Determined by IP/route/firewall/listener/application, not DNS alone.

### 2.2. Internal Docker Names Are Not Public DNS Records

For example, `catalog` resolves inside container `api` on a Docker network. Do not add a `catalog` record to public DNS to fix an internal issue. The host shell, a container on another network, and Internet clients may not know that name. If an external resolver also returns `catalog`, determine which system answered rather than equating it with Docker service discovery.

### 2.3. DNS Source, Destination, and Network Scope

One name can resolve differently from three vantage points:

| Caller location | Resolver/network context | What can be seen |
| --- | --- | --- |
| Container `api` on `app_net` | Namespace + Docker embedded DNS | Services/aliases on the shared network, plus external names via forwarding |
| Container `worker` only on `jobs_net` | Namespace + embedded DNS on another network | Does not automatically see `catalog` which belongs only to `app_net` |
| Docker host | Host OS resolver | Does not resolve Compose service names by default |
| Browser outside Docker | User system resolver / DoH | Only names published via corresponding DNS |
| Container in `host` network | Host network namespace (platform-dependent) | Host-mode DNS behavior; do not assume separate embedded DNS |

Therefore the key question is not “is the Docker DNS server alive?” but **“which application, in which container, on which network, is querying which name, at what time?”**

## 3. Network Modes That Alter DNS Behavior

| Mode/driver | Typical characteristics | Implications for service-name DNS |
| --- | --- | --- |
| **User-defined bridge** | Containers have interfaces/IPs on the same logical bridge; Docker provides embedded DNS | Can resolve container names/aliases on the shared network |
| **Default bridge** (network named `bridge`) | Legacy default network for containers without an explicit network | Do not assume auto container-name resolution like user-defined bridge; legacy links are separate |
| **Docker Compose default network** | Compose typically creates a project-specific user-defined network | Service names are discovery names across containers on that network |
| **host** | Container uses the host network namespace where supported | Do not treat user-defined bridge `127.0.0.11` as the default resolver |
| **none** | No external network beyond loopback per this network mode | Do not expect resolution or flows to other containers over a Docker network |
| **overlay/Swarm** | Spans multiple Docker nodes per service/network scope | Service discovery uses VIP/DNSRR and overlay scope; semantics differ from Compose bridge |
| **macvlan/ipvlan** | Containers participate in network layers per driver/policy | Must verify driver, name resolution, routes, and security; do not force bridge rules |

### 3.1. User-Defined Bridge and `127.0.0.11`

For a container attached to a user-defined network, Docker Engine typically configures the embedded resolver so `/etc/resolv.conf` shows:

~~~text
nameserver 127.0.0.11
options ndots:0
~~~

This is a **common example**, not a fixed configuration file across every Engine/version/OS. Options like `search`, `ndots`, and upstream forwarding can vary with container options and runtime. Read the real file inside the target container rather than copying sample output.

Docker's embedded resolver can return addresses of endpoints/names/aliases registered on networks that the container **shares**, and forward external names to configured upstream DNS. Even if `nslookup catalog` returns an IP, you must verify that the IP belongs to the right container/service and that the app port is listening.

### 3.2. Default Bridge Differs from a Compose Network

`docker run --name catalog busybox:...` without specifying a network normally attaches to the default `bridge`. Simply naming a container `catalog` does not guarantee another container on the default bridge can resolve it via Docker DNS like a Compose user-defined network. Legacy mechanisms like `--link` should not be used in new designs.

Docker Compose normally creates a dedicated project network (e.g. `inventory_default`), where service name `catalog` works as a hostname from containers on that same network. Never say “Docker always resolves every container name by default” without identifying the **specific driver and network**.

### 3.3. Host or None Modes Have Different Meanings

With `--network host` (depending on platform and support), the container uses the host network stack; there is no normal bridge/port-publishing layer. With `--network none`, do not expect TCP between containers over a Docker network. Nor should you assume host DNS is configured identically across Docker Desktop, native Linux, and VM-hosted setups.

## 4. Compose Service Name, Container Name, Hostname, and Alias

### 4.1. Service Name Is the Starting Point for Calling Peers

In a simple Docker Compose project:

~~~yaml
services:
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
  catalog:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
~~~

Compose creates a user-defined default network and attaches both services to it unless a `networks` configuration specifies otherwise. Inside container `api`, `catalog` usually resolves to the `catalog` service's container endpoint on the shared network.

A project name might create network `project_default`, while generated container names look like `project-catalog-1` (exact formatting varies by Compose/version/project). **Prefer service name `catalog`** in application config over dynamically generated container names that vary by project, instance, or replica.

### 4.2. `hostname` Is Not Automatically a Global Service Record

Setting `hostname: catalog-node` sets the hostname **inside the container**. It does not guarantee every container across every Docker network can find `catalog-node` via DNS. To provide a discovery name on a specific network, use a **network alias** or service name as supported by the driver/Compose.

### 4.3. Aliases Are Bound to a Network, Not the Entire Docker Daemon

~~~yaml
services:
  catalog:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      backend:
        aliases:
          - catalog-internal
  api:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backend

networks:
  backend: {}
~~~

Here `catalog` and `catalog-internal` can reach the endpoint on network `backend` from `api`. The alias **is not automatically published** to the Docker host or containers attached only to another network. If multiple services share an alias, do not rely on a specific order/target being picked; design unique names whenever deterministic peer identity is required.

### 4.4. Multi-Network: Right Name, Wrong Scope

~~~mermaid
flowchart LR
    subgraph FE["frontend network"]
       WEB["web"]
       API1["api: frontend endpoint"]
    end
    subgraph BE["backend network"]
       API2["api: backend endpoint"]
       DB["catalog"]
    end
    WEB -->|"api"| API1
    API2 -->|"catalog"| DB
~~~

Container `api` can attach to both `frontend` and `backend`; `web` is only on `frontend`, so it does not automatically resolve `catalog` if `catalog` exists only on `backend`. A process inside `api` resolving `catalog` successfully **does not prove** a process inside `web` can resolve it too. The same name can also return different addresses depending on network scope and aliases.

## 5. DNS Success Does Not Mean TCP/HTTP Success

### 5.1. Four Layers to Separate

~~~mermaid
flowchart TD
    A["Does catalog resolve?"] -->|Returns IP| B["Is IP reachable via route/ACL from source container?"]
    A -->|NXDOMAIN / no answer / timeout| E["Investigate resolver, network, alias, cache"]
    B -->|TCP connects| C["Is service listening on right port?"]
    B -->|Timeout / unreachable| F["Check route, bridge, firewall, network policy"]
    C -->|TLS/HTTP response| D["HTTP/gRPC status and business logic"]
    C -->|RST / refused / TLS alert| G["Listener, TLS, proxy, health, backend"]
~~~

Resolving a name to an IP supplies input for a connection; it **does not** verify server listening ports, TLS, auth, or HTTP responses. Nor does Docker DNS open firewalls, publish host ports, or start services.

### 5.2. Common Errors and Suspect Layers

| Symptom inside source container | Priority layer | Next evidence |
| --- | --- | --- |
| `Name or service not known`, `getaddrinfo ENOTFOUND` | Name resolution or app resolver | DNS answer, aliases, network membership, cache |
| `NXDOMAIN` on short name | Name not advertised in queried scope | Check service/alias/network, search suffix |
| `SERVFAIL` or DNS timeout | Resolver/upstream/forwarding, not always a wrong name | `/etc/resolv.conf`, upstream, packet path, logs |
| DNS returns IP yet `Network is unreachable` | Route/namespace/interface | `ip route` inside container, gateway, driver |
| DNS returns IP, TCP timeout | Firewall/drop/return path/listener; inconclusive yet | SYN/SYN-ACK, policy, two-sided captures |
| DNS returns IP, TCP `Connection refused` | Closed port or REJECT/RST | Listener, app port, origin of RST |
| TCP connect passes, TLS certificate error | TLS SNI/identity/trust | URL hostname/SNI, cert SAN, edge logs |
| TCP/TLS pass, HTTP 404/503 | L7 Host/path/upstream/backend/health | Proxy/HTTP/app logs, request ID |

### 5.3. `localhost` Always Requires Namespace Identification

Inside container `api`, `127.0.0.1`/`localhost` normally points to **container `api`'s own loopback**, not the Docker host or container `catalog`. If the app configures `CATALOG_URL=http://localhost:8080` while `catalog` runs in another container, DNS is not even invoked to locate `catalog`.

**On the same user-defined network**, the right host part is typically `http://catalog:8080` (assuming the service actually listens on 8080 and expects HTTP). If client and server **share a network namespace** (such as `container:` or `host` network mode, platform-dependent), loopback means something else; always verify the actual mode before editing.


## 6. Investigation Order: Identify the Source Container First

### 6.1. Do Not Measure from the Host and Infer for the Container

Common mistake:

~~~text
Host shell:        nslookup catalog -> not found
Container api:     nslookup catalog -> returns internal IP
Wrong conclusion:  Docker DNS is broken because host cannot resolve catalog
~~~

The host does not participate in Docker embedded service discovery by default. Conversely, the host might resolve a public name while container `api` loses upstream DNS, so **host success does not prove container success**.

**Details required in a ticket:**

~~~text
Source container: api
Target container: catalog
Runtime: Docker Engine/Compose/Swarm (do not assume identical)
Project/Stack: inventory
Source network: inventory_backend
Target network: inventory_backend
Actual name queried by app: catalog
URL: http://catalog:8080/api/items
UTC: 2026-12-08T09:00:00Z (example)
Error: getaddrinfo ENOTFOUND catalog (or verbatim error)
Impact: one container, one replica, or all?
~~~

If API calls pass through a proxy/sidecar/service mesh, **the container/process actually issuing the DNS lookup** may differ from the business container. Distinguish where the error is logged from where the query is performed.

### 6.2. Check Running Containers in the Right Project

Read-only commands on the Docker host within your assigned project scope:

~~~bash
# With Docker Compose plugin and in the right directory/Compose project.
docker compose ps
docker compose config --services

# If you already know the exact container name.
docker ps --filter "name=api" --format "table {{.Names}}\t{{.Networks}}\t{{.Status}}"
~~~

`docker compose config --services` lists **service keys**, not proof that all replicas are healthy. `docker ps --filter name=api` can match multiple similarly named containers; before inspecting or restarting, confirm the **full container ID** and project labels. Never run destructive actions on a container matched solely by substring.

### 6.3. Check Network Mode and Membership with Selective Inspect

~~~bash
# Sample using a verified name/ID, reading only needed fields.
docker inspect --format '{{.Name}} mode={{.HostConfig.NetworkMode}}' api_container

docker inspect --format \
  '{{range $n, $v := .NetworkSettings.Networks}}{{printf "%s ip=%s aliases=%v\n" $n $v.IPAddress $v.Aliases}}{{end}}' \
  api_container

docker inspect --format \
  '{{range $n, $v := .NetworkSettings.Networks}}{{printf "%s ip=%s aliases=%v\n" $n $v.IPAddress $v.Aliases}}{{end}}' \
  catalog_container
~~~

In PowerShell, still use **single quotes** around Go templates so the shell does not expand `$n`, `$v`. Windows PowerShell has quoting quirks when passing arguments to native CLIs; if a template fails to parse, verify the actual command and output or use a supported Docker CLI format rather than inferring membership from a quoting error.

Read at least three facts for **both source and destination**:

1. `NetworkMode` of each container.
2. Whether the sets of network names **intersect**.
3. Whether the target service's name/aliases are registered on that shared network.

Without a shared network, Docker embedded DNS **does not automatically provide addresses of services on another network**. This is a frequent cause of `ENOTFOUND` or `NXDOMAIN` even when the service name is spelled properly.

### 6.4. Network Inspect and Data Boundaries

~~~bash
# Example network name; use the actual name verified on the host.
docker network inspect inventory_backend

# Inspect network structure, driver, scope, and attached endpoints.
docker network inspect inventory_backend --format \
  'name={{.Name}} driver={{.Driver}} scope={{.Scope}} internal={{.Internal}}'
~~~

`docker network inspect` can reveal internal IPs, endpoint/container names, and environment details. Keep only needed fields in tickets and redact sensitive data. Never paste full `docker inspect` output for containers into public channels: metadata/`Env`/`Mounts` can leak secrets.

### 6.5. Differences Across Runtime/Compose Projects

A Compose project named `inventory` typically creates `inventory_default` or `inventory_backend`, though the exact name can vary due to `name:`, external networks, and CLI flags. Two `docker compose up` invocations from two different projects can create **two separate networks both containing a service named `db`**, yet they cannot see each other.

Do not look at `service: db` in two separate YAML files and assume they share a network. Verify the actual network ID/name on the host.

## 7. Checking the Resolver Inside the Source Container

### 7.1. Read Name Resolution Config

When the container has a shell/appropriate tools:

~~~bash
# Run from Docker host targeting the specific source container.
docker exec api_container cat /etc/resolv.conf

docker exec api_container cat /etc/hosts

# This file may be absent in minimal images.
docker exec api_container cat /etc/nsswitch.conf
~~~

`/etc/resolv.conf` shows the nameserver/search/options that standard processes can read. On a user-defined network, nameserver may be `127.0.0.11`; **this loopback address sits in the container namespace**, not on a host public interface.

`/etc/hosts` may contain the container's own hostname plus entries added via `--add-host`, Compose `extra_hosts`, or other mechanisms. A lookup succeeding via `/etc/hosts` **does not prove embedded DNS is answering**. `/etc/nsswitch.conf`, when present, determines `files`/`dns` lookup order for libc; not every image includes this file.

### 7.2. Query the Name Across Tool Layers

~~~bash
# These commands work only if installed inside the image.
docker exec api_container getent hosts catalog

docker exec api_container nslookup catalog

# When dig is installed and /etc/resolv.conf shows 127.0.0.11.
docker exec api_container dig @127.0.0.11 catalog A
~~~

**Different meanings:**

- `getent hosts` normally goes through NSS/libc resolver, close to apps calling `getaddrinfo()`; it may return IPv4/IPv6 per image/OS policy.
- `nslookup` usually queries the DNS resolver directly, potentially bypassing `/etc/hosts` or NSS-specific behaviors.
- `dig @127.0.0.11 catalog A` directly queries Docker's embedded resolver for an A record when that resolver is active in the container. Do not paste `127.0.0.11` into a command on the host and treat it as the same service.
- `getent ahostsv4 catalog` (if present) tests IPv4-specific lookup; `dig AAAA` tests IPv6 records. Having a DNS record does not guarantee IPv6 connectivity works.

**Important:** “`sh: getent: not found`” or “`nslookup: not found`” proves only **a tool is missing from the image**, not that DNS is broken. Never apt-install debug tools into an unauthorized production container; rely on existing tools or an organization-approved debug image/sidecar.

### 7.3. Distinguishing Answers from Timeouts

| Observed output | Preferred interpretation | Next step |
| --- | --- | --- |
| `catalog -> 172.x.x.x` | Name resolution returned an IP at test time | Verify endpoint/network and TCP on right port |
| `NXDOMAIN` | DNS states the name does not exist in its known scope | Check service name/alias/network/short name |
| `NOERROR` with no A | Name may exist without a matching A record | Try AAAA, check driver/IP family |
| `SERVFAIL` | Resolver returned no valid answer per backend/forwarding | Read DNS logs/upstream, repeat probe |
| DNS query timeout | No response within test timeout | Resolver context, local DNS plumbing, iptables/network |
| `getent` gets IP, `dig` does not | `/etc/hosts`/NSS may differ from raw DNS | Check hosts/NSS/app resolver |
| `dig` returns IP, app still gets ENOTFOUND | Cache, search domain, language resolver, or different namespace | Check actual process, TTL/cache, app logs |
| `A` returns IP, `AAAA` empty | Service may be IPv4-only | Test IPv4 transport; do not assume IPv6 is healthy |

A single `SERVFAIL`/timeout should not immediately be labeled a permanent network failure. Record timestamp, query name/type, resolver server, attempt count, source container, latency, and control results.

### 7.4. App Tests Should Mirror Real Application Semantics

Suppose a Node.js app uses `dns.lookup()` or Python uses `socket.getaddrinfo()`. `nslookup` output does not always mirror runtime NSS/app caching and search policies. In an authorized test environment, you can verify using **the same resolver library**:

~~~python
# Run inside an app environment that has Python; read-only DNS lookup.
import socket
for result in socket.getaddrinfo("catalog", 8080, type=socket.SOCK_STREAM):
    print(result[0], result[4])
~~~

When an image is distroless or a single binary, do not alter the production image to add Python. You can run the same probe in a staging build with matching network settings, then compare app results against Docker DNS logs and network metadata.

## 8. `search`, `ndots`, Hosts File, and Caching

### 8.1. Short Name vs. Fully Qualified Name

`catalog` is a convenient short name inside a Compose network. `catalog.internal.example` may go through search domains per `/etc/resolv.conf`, resolver policy, or external DNS. Names containing dots are not always handled identically when `ndots` and search suffixes differ.

Docker's embedded resolver often sets options like `ndots:0` in certain configurations; **do not treat that example as a guarantee that all containers share the same search strategy**. If logs report `lookup catalog.company.local` while app config specifies only `catalog`, check search suffixes/NSS/runtime before adding an A record to external DNS.

### 8.2. `/etc/hosts` Can Override DNS Config

Compose `extra_hosts` or Docker `--add-host` can insert static entries. When container IPs change or replicas scale, a hardcoded IP becomes stale while dynamic service-name DNS stays right. `getent hosts catalog` returning an IP from the hosts file can mislead an operator into thinking Docker DNS works.

When a hosts override is suspected, inspect the file inside the **source container**, compare `nslookup` and `getent`, and find why the static entry was added. Never delete a production hosts entry without evaluating dependencies and rollback.

### 8.3. Language-Level Caching and Connection Reuse

Some runtimes, frameworks, or client libraries cache positive/negative DNS answers per policy, or keep old TCP/gRPC/HTTP/2 sockets and connection pools open after a service replica is recreated. Thus:

- `nslookup catalog` returns the new IP while the app still hits the old IP due to caching or socket pooling;
- An `NXDOMAIN` occurring before the service came up may be negative-cached and keep failing after DNS is fixed;
- Not every request triggers a DNS lookup; fixing DNS does not immediately change the IP of an open connection;
- TTL, cache duration, and retry behavior **depend on the runtime/app**—Docker imposes no single fixed TTL across all clients.

Before restarting all containers or flushing caches broadly, prove which IP the app is still dialing via sockets/traces/logs. If a canary app instance is needed, update one replica per procedure, measure the exact request/endpoint, and prepare rollback.

## 9. Internal Port and Published Host Port Are Two Different Things

### 9.1. On the Same Docker Network, Use the Container Port

Suppose service `catalog` listens on `0.0.0.0:8080` inside its container, while Compose configures:

~~~yaml
services:
  catalog:
    image: your-approved-image
    ports:
      - "18080:8080"
  api:
    image: your-approved-client-image
~~~

On the same network, `api` normally calls **`http://catalog:8080`**, not `catalog:18080`. Port 18080 is the host-published port for the **host/external client → container:8080** leg per publish/bind policy. **You do not need to publish host ports for two containers on the same network to connect directly to the service port.**

### 9.2. Publishing a Port Does Not Make the Name Global DNS

`-p 18080:8080` can make the service reachable via a host address/port (depending on bind/firewall/Docker Desktop), yet does not advertise `catalog` in public DNS. Nor can a container on another network automatically resolve `catalog` just because the host published a port. If cross-network access is required, design an ingress/reverse proxy or a shared network with clear scope and security review, rather than relying on accidental hairpin/NAT.

### 9.3. Binding localhost Inside the Container Blocks Peers

If a service listens only on `127.0.0.1:8080` **inside the `catalog` container**, an `api` container on the same network can resolve `catalog` to the right bridge IP yet TCP to that IP is refused. The listener must bind an appropriate interface/container IP or `0.0.0.0` inside the container per security policy, with exposure restricted via network/firewall. Never change DNS to fix a loopback-only listener.

### 9.4. TCP/UDP and TLS/HTTP

If `nslookup catalog` succeeds while `wget http://catalog:8080` returns HTTP 503, the resolver returned an endpoint IP yet the application is unhealthy. If `catalog` actually speaks gRPC/TLS, a plain HTTP GET to that port can fail due to **protocol mismatch**, not DNS. Record the real destination port and protocol.

## 10. Docker Compose Lab: Service-Name Resolution Without Publishing Ports

### 10.1. Scope and Prerequisites

This lab uses **two BusyBox containers**: `catalog` serving HTTP tests on port 8080, and `client` running name lookups + HTTP GET. Run only on an **authorized** Docker Engine/Compose inside an isolated test project, ensuring no collision with production names/ports/projects. Images may be pulled from a registry, so network and supply-chain policies apply; if image/test commands differ across versions, adjust to your lab build.

Sample Compose file for learners to create **inside their lab environment**:

~~~yaml
services:
  catalog:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        mkdir -p /www
        printf 'ready\n' > /www/index.html
        exec httpd -f -p 8080 -h /www
    networks:
      backend:
        aliases:
          - catalog-internal

  client:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backend

networks:
  backend: {}
~~~

Use a dedicated lab project name such as `dns-lab004` to avoid colliding with running projects. **There is no `ports` section**: `client` connects internally directly to `catalog:8080` over network `backend`.

### 10.2. Bounded Execution Steps

~~~bash
# Inside the lab directory containing compose.yaml above.
docker compose -p dns-lab004 -f compose.yaml up -d

# Read-only service status.
docker compose -p dns-lab004 -f compose.yaml ps

# Read the client container's own resolver.
docker compose -p dns-lab004 -f compose.yaml exec -T client cat /etc/resolv.conf

# BusyBox usually includes nslookup; test both service name and alias.
docker compose -p dns-lab004 -f compose.yaml exec -T client nslookup catalog
docker compose -p dns-lab004 -f compose.yaml exec -T client nslookup catalog-internal

# Test HTTP to separate DNS success from TCP/app success.
docker compose -p dns-lab004 -f compose.yaml exec -T client wget -qO- http://catalog:8080/
~~~

**Expected result:** `catalog` and `catalog-internal` resolve to the endpoint on the shared network; `wget` prints `ready` once the HTTP service has started. Running `nslookup` before `wget` separates DNS from listener/app. If the HTTP container is not ready yet, `wget` can fail from startup timing rather than DNS.

### 10.3. Inspect Network and Clean Up Only the Lab

~~~bash
# Inspect only the network named after the project created.
docker network inspect dns-lab004_backend

# Stop and remove only resources belonging to this lab project.
docker compose -p dns-lab004 -f compose.yaml down
~~~

`down` removes containers/networks managed by **that project** per Compose semantics; never run it on a production project, and never add `-v` without checking volume/data scope. Never run `docker network prune` or restart the Docker daemon on a shared host to “clean up” a small lab.

### 10.4. Cross-Network Control Exercise

In an isolated lab, you can add a second client attached only to a different network, observe that it cannot resolve `catalog`, and then attach it to `backend` via a **controlled** Compose change to observe the difference. Keep it isolated from real systems; never run `docker network connect` on a production container solely to prove a hypothesis without approval.


## 11. Docker Desktop, Linux Host, and the Name `host.docker.internal`

### 11.1. Container → Host Differs from Container → Container

On **Docker Desktop** for supported platforms, the special name `host.docker.internal` is typically provided so a container can find an address reaching the host. It is **not** a Compose service name and does not replace `catalog` for communication between two services on the same network.

On **native Linux Docker Engine**, `host.docker.internal` availability depends on version and configuration; in some setups an administrator must map it to the host gateway using `--add-host host.docker.internal:host-gateway` or the equivalent Compose config. Do not assume this hostname is registered identically on every host.

Three questions to keep separate:

| Intent | Usually appropriate name/address | Must verify |
| --- | --- | --- |
| `api` container calls `catalog` container on same Compose network | `catalog:container_port` | Shared network, right service alias, and listener |
| Container calls service running directly on Docker host | Docker Desktop `host.docker.internal` or properly configured host gateway | Platform, version, host firewall, host listener |
| External machine calls container service | Host IP/DNS + published port or ingress/LB | Bind address, port publishing, firewall, TLS |

Never change a URL to `host.docker.internal` just because `catalog` fails to resolve: that changes the **logical target and security boundary**. It may route traffic out through a host-published port/NAT, making a lab pass with the wrong architecture.

### 11.2. Docker Desktop Has VM/Network Abstraction

Docker Desktop typically runs the Engine inside a virtualized environment; container bridge IPs do not necessarily route directly from a Windows/macOS host like native Linux. Do not run `ping 172.x` from a Windows host and declare bridge DNS broken when Docker Desktop does not expose host routing like Linux. Test from the source container or a platform-supported endpoint, and record Desktop version, engine context, and VPN/proxy.

### 11.3. Verify the Right Docker Context Before Investigating

~~~bash
docker context show
docker version
docker compose version
~~~

These commands are read-only for context/versions. A CLI pointing to a remote Docker daemon may inspect **a different host** from the host you are pinging. When multiple contexts exist in an organization, verify the right context and permissions before running `docker compose` or `docker network inspect`; never switch contexts casually in shared environments.

## 12. Multi-Network, Duplicate Aliases, and Multiple Replicas

### 12.1. One Service Can Join Multiple Networks

For example, an application gateway joins `frontend` and `backend`, while the database is on `backend` only:

~~~yaml
services:
  gateway:
    image: your-approved-image
    networks:
      - frontend
      - backend
  catalog:
    image: your-approved-image
    networks:
      backend:
        aliases:
          - inventory-db
  website:
    image: your-approved-image
    networks:
      - frontend

networks:
  frontend: {}
  backend: {}
~~~

`gateway` can resolve `catalog`/`inventory-db` on the shared `backend` network. `website` on `frontend` does not automatically know `catalog` on `backend`. The right fix depends on architecture: route through `gateway` as an L7 bridge, or grant **approved** network membership per segmentation principles—never attach every container directly to the backend DB network just to “make DNS pass.”

### 12.2. Same Alias on the Same Network Causes Unstable Results

If two services register the same alias `api`, Docker may return one or multiple endpoints per driver/runtime semantics. Never assume it always returns one fixed IP or provides business-aware round-robin/health checking in every scenario. Use distinct aliases and clear service discovery; if one name serves multiple replicas, the app needs retries/failover and health checks matching real behavior.

### 12.3. Scaling Changes Endpoints

When scaling a Compose service, one service name can map to multiple endpoints; specific IPs change on container recreation. Docker DNS **does not guarantee requests reach a ready replica merely through name resolution**. A client caching an address too long can dial an old IP and fail even while fresh `nslookup` returns a valid IP.

**Do not** hardcode container IPs in application configs or external DNS as a long-term fix. Use stable service names/aliases on the right network, proper readiness protocols, and appropriate reconnect/re-resolve strategies.

### 12.4. Swarm Overlay Differs from Compose Bridge

In Docker Swarm/overlay, service discovery can use a **virtual IP (VIP)** or DNS round-robin (DNSRR) depending on endpoint mode/service definition. A name returning a VIP differs from returning individual task IPs, and `tasks.<service>` has specific semantics where supported. Do not use a Compose bridge trace to expect every Swarm service to resolve directly to container IPs.

When troubleshooting Swarm, verify the service, overlay network, task placement, endpoint mode, name scope, and service-level routing first. If clients on the same overlay still fail TCP, the issue may be dataplane/VXLAN, host firewall, routing mesh/ingress, or service health, not necessarily embedded DNS.

## 13. Startup Order, Readiness, and DNS: Three Distinct States

### 13.1. Container Running Does Not Guarantee Service Ready

Suppose `api` starts immediately and calls `catalog`:

~~~text
T0: Compose creates network, catalog container is STARTING
T1: catalog acquires network endpoint/name
T2: api looks up "catalog" -> returns IP
T3: api TCP connects catalog:8080 -> connection refused
T4: catalog HTTP listener starts listening
T5: api retries -> HTTP 200
~~~

This is a timing model; names can appear at specific points per Engine/endpoint lifecycle. **Successful DNS resolution does not prove the service is ready for requests.** A single TCP refused at startup is not sufficient reason to modify DNS.

### 13.2. Compose depends_on and Healthchecks

`depends_on` in its simple form normally controls **start order**, not whether the database/API is actually ready to serve business traffic. Where architecture and Compose version allow, a service with an appropriate healthcheck and a dependency using `condition: service_healthy` coordinates startup better.

Conceptual lab configuration example:

~~~yaml
services:
  catalog:
    image: your-approved-http-image
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/health"]
      interval: 5s
      timeout: 2s
      retries: 5
  api:
    image: your-approved-api-image
    depends_on:
      catalog:
        condition: service_healthy
~~~

**Conditions:** the `catalog` image must include `wget` (or substitute an available tool), the health endpoint must be accurate, and the Compose version must support the syntax. A healthcheck can report healthy while another business operation still fails; applications still need bounded retry/backoff and idempotency.

### 13.3. Negative DNS Cache and Early Startup Failures

If `api` queries a name before the target container registers its endpoint, it may receive a name resolution error. Once `catalog` starts, DNS inside a test container returns the IP, yet **the app still holds a negative DNS cache** or does not retry. Compare runtime/cache/app logs before changing Docker daemon DNS. A canary restart can rule out cached state, provided there is an owner, rollback, and no production-wide restart.

## 14. Minimal Container Images and Safe Debugging Strategies

### 14.1. Missing Tools Are Not DNS Failures

`scratch`/distroless images may lack `sh`, `cat`, `nslookup`, `curl`, `ping`, or `getent`. Errors like:

~~~text
OCI runtime exec failed: exec: "sh": executable file not found
nslookup: not found
getent: not found
~~~

indicate only missing executables; **they say nothing about resolver health**.

### 14.2. Three Options Ranked by Measurement Fidelity

1. **Prioritize telemetry inside the failing process**: app logs of hostname, DNS error code, resolver address, selected IP, timestamp, retries, and target port. This is closest to real behavior.
2. **Exec existing tools inside the exact container**: `getent`, `nslookup`, `cat /etc/resolv.conf` if available; never modify production images/entrypoints.
3. **Approved debug container image**: attach to the same user-defined network and run queries/HTTP tests. Note it **does not necessarily share `/etc/resolv.conf`, `/etc/hosts`, runtime DNS cache, mounts, and identity** with the source container. Thus it is a **same-network control**, not a replacement for evidence from the real process.

If sharing the source container's exact network namespace via an organization-supported mechanism is required, check permissions, network mode, DNS file/mount namespaces, and security identity differences; never assume a debug container matches the source in every parameter just because it shares the bridge.

### 14.3. Actions to Avoid

Do not run containers with `--privileged`, add `NET_ADMIN`, mount the Docker socket, disable firewalls, or alter host iptables just to test DNS without approval. Never restart the Docker daemon or run `docker network prune` to “reset DNS” on a shared host—that can disrupt networks/connections for many unrelated services.

## 15. Upstream DNS: External Names Differ from Internal Names

### 15.1. Two Lookup Flows Can Be Independent

Inside a user-defined network container:

~~~text
nslookup catalog                 -> succeeds (Docker internal name)
nslookup api.partner.example     -> timeout (upstream DNS/proxy path)
~~~

This suggests the embedded resolver can answer internal names while external forwarding/resolution is broken, or external DNS policy is blocked. Conversely:

~~~text
nslookup example.com             -> succeeds (external DNS)
nslookup catalog                 -> NXDOMAIN (not on shared network/missing alias)
~~~

Working external DNS **does not prove** Docker internal service names are configured right.

### 15.2. Checking Settings That Alter the Upstream Resolver

Configuration sources can include Docker daemon DNS, container `--dns`, Compose `dns`/`dns_search`/`dns_opt`, host DNS, VPN/split DNS, DNS forwarding, and resolver caches. On user-defined networks, Docker may still display the embedded resolver in `/etc/resolv.conf` and forward to configured upstreams; do not assume adding `dns: 8.8.8.8` fixes internal service names.

**Warning:** public DNS knows nothing about private corporate internal zones, and using public resolvers can cause DNS leaks or bypass split-horizon DNS. Only alter upstream DNS when external forwarding is proven broken and per security policy; never change the whole Docker daemon just to work around a wrong alias.

### 15.3. Internal Networks and External Reachability

A Docker network in `internal` mode or under firewall policy can restrict external egress while permitting internal names and connections within the network. If `catalog` resolves and internal HTTP passes while `example.com` is unreachable, that **may be intentional network isolation**. Check the network's `Internal` flag, routes, policies, and architecture requirements; do not open egress just to make external DNS/HTTP probes pass.

## 16. IPv4/IPv6, A/AAAA, and Source Addresses in Docker

### 16.1. Do Not Assume IPv6 Is Enabled on Every Docker Bridge

A user-defined bridge may be IPv4-only or dual-stack depending on Engine/network options. `dig catalog AAAA` returning no record does not mean DNS is broken if the design is IPv4-only. Conversely, an AAAA record may exist while the source container lacks a usable IPv6 route or the service listens only on IPv4.

~~~bash
# Inside a container with ip tool, read-only interfaces/routes.
ip addr
ip -4 route
ip -6 route

# Inside a container with dig when comparing A/AAAA.
dig catalog A
dig catalog AAAA
~~~

With multiple target addresses, app resolver/source address selection and Happy Eyeballs/fallback can produce behavior different from `nslookup`. Test each IP/family on the right network, keeping the service name for TLS SNI. Do not toggle IPv6 across the entire Docker host just because an app picks the wrong address family before finding root cause.

### 16.2. Loopback and IPv6 Link-Local Are Not Arbitrary Peer Addresses

`::1` is equivalent to `127.0.0.1` as loopback within the current namespace, not another container. IPv6 link-local `fe80::/10` has zone/interface scope; never put an unscoped link-local address into a cross-container URL expecting resolver/routing to sort it out.

### 16.3. Same Name, Multiple Network Endpoints

A service can have an IPv4 on the backend network and IPv4/IPv6 on the frontend network. DNS answers from a source container depend on the endpoint scope visible to it. If logs show a target IP in an unexpected subnet, check aliases and network membership rather than editing public DNS.

## 17. Separating DNS, Route, TCP, TLS, and HTTP via Incremental Probes

### 17.1. A Probe Sequence Matched to the Endpoint

Inside the **real source container** if the image has tools:

~~~bash
# 1. Check active resolver.
cat /etc/resolv.conf

# 2. Test name (if nslookup exists).
nslookup catalog

# 3. Check route to returned IP (if ip exists).
ip route get 172.20.0.5

# 4. HTTP app probe when the real service is indeed HTTP/8080.
wget -qO- http://catalog:8080/health
~~~

`172.20.0.5` is a common internal example; **do not treat it as a universal Docker IP**. Read the real IP from step 2 output and `docker inspect`.

### 17.2. Transport-Layer Clues

- `Temporary failure in name resolution`: name resolution did not complete; check resolver/name/scope.
- `Network is unreachable`: route/IP-family issue in the namespace, not DNS if a destination IP already exists.
- `Connection refused`: peer/middlebox actively declined TCP; check port/listener/RST.
- `Connection timed out`: connection did not finish before deadline; need captures/flow logs to distinguish forward/return drops or unresponsive peer.
- HTTP `404/503`: an HTTP responder returned a status; check Host/path/backend/health, not NXDOMAIN.
- TLS certificate mismatch: TCP connect may have passed; the error is in TLS identity/selected target.

One layer passing **does not guarantee the next layer**. If DNS returns the right IP yet TLS fails, do not edit the embedded resolver before checking SNI/cert/URL. If the container speaks HTTP through an L7 proxy, the proxy may perform origin DNS; inspect the actual `client→proxy→origin` path.

### 17.3. Do Not Use ping as Service Proof

A container may lack `ping`, or ICMP Echo may be blocked by firewall. Even a successful ping does not prove a TCP listener. If `catalog` resolves to an IP and `ping catalog` fails, test the **actual application port/protocol** with an appropriate tool rather than opening ICMP across the whole bridge just for Echo Replies.

## 18. Packet Capture and Logs: Where Do DNS Queries Originate?

### 18.1. Observe the Resolver Loopback on the Right Interface

When `/etc/resolv.conf` inside a container specifies `nameserver 127.0.0.11`, DNS queries to the embedded resolver traverse **loopback inside the network namespace** and Docker may use internal NAT/forwarding mechanisms. Capturing only on container `eth0` may **miss queries to `127.0.0.11`** even while the resolver works.

In an authorized lab with tools and capture capabilities:

~~~bash
# Example only in a container namespace with tcpdump and sufficient privileges.
tcpdump -ni lo 'udp port 53 or tcp port 53'

# For an upstream DNS query, capture may require another vantage point.
tcpdump -ni eth0 'udp port 53 or tcp port 53'
~~~

Do not assume all external DNS packets appear on container `eth0`, since Docker embedded DNS forwarding can use its own namespace/path. Pick your vantage point by **query type and leg**: `source process → 127.0.0.11`, `Docker embedded resolver → upstream`, `client TCP → destination IP`.

### 18.2. DNS Queries and TCP Connections Have Different Tuples

~~~text
DNS: client -> resolver UDP/53 or TCP/53, query "catalog" A/AAAA
Response: A=target IP (if present)
TCP: client source_port -> catalog_IP:8080, SYN/SYN-ACK/ACK
HTTP: GET /health Host: catalog:8080 (if plain HTTP)
~~~

If a DNS packet has an IP response yet no TCP SYN follows, the app may not dial immediately, may reuse a cached connection, may be blocked by policy, or capture missed it; do not guess app intent from one packet. If SYN leaves the client yet fails to reach the server, investigate routing/firewall/network driver; DNS already completed for that flow.

### 18.3. Correlate Logs Across Consistent Timestamps

| Source | Needed data | Limitation |
| --- | --- | --- |
| App client logs | Verbatim hostname, resolver error, retry, selected IP, URL/port, UTC | May cache or mask exceptions |
| Docker metadata | Network mode, attached networks, aliases, container ID | Not a live packet path |
| Resolver output | `/etc/resolv.conf`, DNS RCODE, A/AAAA, duration | Does not guarantee app uses the same resolver |
| Host firewall/conntrack | Post-NAT src/dst IP:port, verdict, timestamps | Not the HTTP layer |
| Server listener | Bind address/port, startup/readiness | Does not guarantee client TCP reachability |
| HTTP/TLS/proxy logs | SNI, Host, status, upstream target, trace ID | Some metadata encrypted or privacy-restricted |
| PCAP | DNS query/response, TCP SYN/RST/ACK, timing | Can miss packets due to vantage/offload |

Record UTC timestamps; if capturing across two hosts, verify clock offset before computing one-way delay. Never post full `docker inspect`/`docker logs` onto public tickets: environment variables, labels, commands, and application traces can expose credentials.

## 19. Nine-Step Docker DNS Isolation Workflow

1. **Pin down symptoms:** verbatim error, app hostname/URL/port, source container ID, Compose project, UTC, scope (one replica or whole service).
2. **Identify network mode:** user-defined bridge, default bridge, host, none, overlay, or another driver; do not apply Compose logic to all modes.
3. **Read network membership:** inspect **both client and server**; network names, aliases, and whether a shared network exists.
4. **Read resolver at source:** `/etc/resolv.conf`, `/etc/hosts`, NSS/runtime-specific resolver/cache; confirm which resolver is queried.
5. **Compare lookups:** `getent`/`nslookup`/`dig` (if present) from the exact container; distinguish NXDOMAIN/NODATA/SERVFAIL/timeout and A/AAAA results.
6. **Verify IP/route:** match returned IP against the real endpoint, IP family, route/interface, internal/egress policy, and NAT if any.
7. **Check TCP/TLS/HTTP:** service listener/bind, container port, connect timeout/refused, TLS SNI, and HTTP/gRPC status. Do not confuse published host port with service port.
8. **Check changes/readiness/cache:** container recreation, startup ordering, alias collisions, negative DNS caching, Docker Desktop/VPN/Swarm semantics, actual proxy resolver.
9. **Fix narrowly and validate:** fix the exact service URL/alias/network membership/health/retry/policy; canary, rollback, test per-source/per-service, and confirm network access did not widen beyond requirements.

Every step must have output or logs **from the same incident**, rather than stitching outputs from unrelated hosts/containers and assuming a shared network.

## 20. Quick Symptom and Investigation Matrix

| Symptom | Priority likelihood | Control check |
| --- | --- | --- |
| Host resolves `example.com`, container fails external names | Upstream/forwarding, Docker DNS config, VPN/split DNS | Container `resolv.conf`, DNS RCODE/upstream, egress policy |
| Container resolves external names, fails `catalog` | Wrong service/alias or no shared network | Inspect both containers, user-defined network, Compose service key |
| `nslookup catalog` fails on default bridge | Lacks user-defined service discovery as expected | Driver/network mode; user-defined bridge lab |
| `nslookup catalog` passes, `getent hosts` returns old IP | `/etc/hosts`/NSS/runtime/cache | Hosts file, actual app DNS calls |
| `getent catalog` passes, app still gets ENOTFOUND | Different app resolver/cache/namespace | App logs, container PID/context, canary restart |
| DNS passes, `catalog:8080` refused | Listener not started, loopback-only bind, or wrong port | Server listener/health, port mapping |
| DNS passes, TCP timeout | Route/firewall/driver path/return route | Two-sided SYN capture, flow logs |
| `localhost:8080` fails, `catalog:8080` passes | Loopback namespace confusion | App URL config and network mode |
| Service on backend network, caller only on frontend | No shared name/service scope | Network memberships, gateway design |
| Multiple replicas, one old IP keeps failing | Cache/stale connection/unhealthy replica | App selected IP, endpoint list, retry/cache |
| DNS resolves right after `up`, HTTP refused | Startup/readiness race | Healthcheck, app startup logs, retry |
| Docker Desktop host cannot ping bridge IP | Desktop VM abstraction | Probe from container, supported published/host address |
| IPv4 passes, IPv6 fails | Different IP family, route/listener/ACL | A/AAAA, IPv4/IPv6 source, TCP per family |
| Internal DNS passes, external DNS fails | Upstream egress or internal network policy | Network `Internal`, DNS forwarding, firewall |
| `catalog` passes on admin laptop? | Laptop may use different DNS | Always test from the failing app container |
| HTTP 502/503 after DNS passes | Proxy/upstream/service health | Trace ID, backend logs, exact TCP leg |


## 21. Controlled Changes and Validation Along Network Boundaries

Before changing a Docker network or DNS, state clearly **which layer failed**, the evidence, approver, scope, negative controls, and rollback.

| Evidence | Potentially appropriate action | Risks to control |
| --- | --- | --- |
| App dials wrong service name in URL | Fix hostname to match service key/alias on right network | Do not redirect to unauthorized services |
| Client and server lack a shared network | Design shared network or L7 gateway per security policy | Do not break network segmentation across teams |
| Duplicate alias or cross-project name mismatch | Use unique alias and configure right project/network | Renaming may affect legacy consumers |
| Default bridge lacks expected discovery | Migrate workload controllably to user-defined network | Routing, firewall, IPAM, rollback |
| App dials `localhost` or wrong host port | Use service name and container port | Do not expose host services publicly beyond requirements |
| DNS returns IP, service binds localhost | Update listener bind to right interface per design | Maintain proper firewall/service exposure |
| Startup race | Healthcheck/ready gate and bounded retry/backoff | Avoid retry storms and duplicate side effects |
| `/etc/hosts` holds stale IP | Fix hosts override with approval | Cache/restart impact and other dependencies |
| Internal names OK, external names fail | Fix upstream DNS/egress per split-DNS policy | Do not forward internal queries to public resolvers |
| App still dials old IP despite new DNS | Adjust app re-resolution/reconnect policy | Do not restart all of production needlessly |

Never run `docker network prune`, `docker system prune`, restart the Docker daemon, disable iptables/firewall, attach all containers to the backend network, or apply `dns: 8.8.8.8` system-wide before confirming root cause.

**Validation:** from the exact source container, the service name returns the in-scope IP; business TCP/TLS/HTTP or gRPC succeeds; external/internal DNS continues operating per policy; **unauthorized containers** remain unable to reach sensitive networks after the change. Test across startup/recreate, with canary and rollback.

## 22. Scenario A — Two Docker Compose Projects Without a Shared Network

**Simulated context:** service `api` sits in project `frontend`, service `catalog` sits in project `backend` on the same Docker host. Container `api` reports `getaddrinfo ENOTFOUND catalog`.

~~~text
Inspect api:
  Networks: frontend_default
  Resolver: 127.0.0.11

Inspect catalog:
  Networks: backend_default
  Resolver: 127.0.0.11

Inside api:
  nslookup catalog -> NXDOMAIN / no such name
  nslookup example.com -> succeeds (if upstream egress allowed)
~~~

**Analysis:** both showing DNS `127.0.0.11` does not mean names are published across all Docker networks. The resolver resolves internal names per networks visible to the source; `frontend_default` and `backend_default` share no membership.

**Verification:** `docker inspect` both containers, network names/IDs/aliases, actual URL called by the app, and compare with a client on the backend network. **Narrow fix:** design an approved L7 gateway or shared network respecting access segmentation; never publish bridge IPs to public DNS.

**Validation:** authorized caller resolves and connects on the right port; unauthorized callers remain blocked by network isolation.

## 23. Scenario B — Default Bridge Differs from Compose Service Discovery

**Simulated context:** a learner launches two containers on the default `bridge` Docker network:

~~~bash
# Only in an authorized personal lab.
docker run -d --name catalog busybox:1.36 sh -c 'sleep 3600'
docker run -d --name client busybox:1.36 sh -c 'sleep 3600'
~~~

Then `docker exec client nslookup catalog` fails to resolve the name. The learner assumes Docker DNS is broken because the same name previously worked in Compose.

**Analysis:** on the **default bridge**, do not assume automatic container-name resolution works like a user-defined bridge. Compose creates a project user-defined network with service-name discovery. Inspect network mode/driver and `/etc/resolv.conf` before comparing two runs.

**Proper lab fix:** use a user-defined bridge or project-managed Compose network, connecting only services that need to communicate under least privilege. Do not revive legacy `--link` for new architectures.

**Validation:** name resolves properly on the shared network, TCP/HTTP reaches the real service, and no ports are opened to the Internet just to make DNS work.

## 24. Scenario C — `localhost` and Published Host Port Confused

**Simulated context:** `catalog` listens on `0.0.0.0:8080` inside its container, mapped `18080:8080` to the host. Inside container `api`, the app is configured with:

~~~text
CATALOG_URL=http://localhost:18080
~~~

**Analysis:** `api`'s `localhost` is container `api` itself, and 18080 is the host-published port, not `catalog`'s container port. `nslookup catalog` may still return the backend IP accurately.

~~~text
From container api:
  nslookup catalog               -> backend IP
  GET http://localhost:18080/    -> refused (in example)
  GET http://catalog:8080/       -> HTTP 200

From host (if publish/bind valid):
  GET http://localhost:18080/    -> HTTP 200
~~~

**Fix:** configure the client to use `http://catalog:8080` if both services share a network and HTTP/8080 matches the contract. **Validation:** container→container traffic runs directly per network policy without accidentally exposing host ports publicly.

## 25. Scenario D — DNS Returned an IP, Yet Target App Is Not Ready

**Simulated context:** `catalog` takes 30 seconds to load data on startup, while `api` dials immediately once the network endpoint exists.

~~~text
t=0s:  Docker creates network and catalog container
t=3s:  api nslookup catalog -> A record has IP
t=4s:  api TCP connect catalog:8080 -> connection refused
t=35s: catalog log: listening on 0.0.0.0:8080
t=36s: api retry -> HTTP 200
~~~

**Analysis:** name resolution already succeeded; **readiness/listener** is the failing layer. Docker DNS does not wait for the application's HTTP server to be ready. Simply declaring plain `depends_on` does not guarantee the backend can handle requests either.

**Controlled fix:** app-appropriate healthcheck, `condition: service_healthy` when supported by the Compose version, and bounded retry/backoff with deadlines. If requests have side effects, ensure idempotency. **Validation:** repeated cold-starts/recreates no longer fail on unready dependencies and cause no retry storms.


## 26. Scenario E — IP Changed, Yet Application Caches the Old Address

**Simulated context:** `catalog` is recreated, changing its endpoint IP from `172.20.0.5` to `172.20.0.9`. `nslookup catalog` inside `api` returns the new IP, yet application logs repeatedly report timeouts connecting to the old IP.

~~~text
Before recreate:
  catalog IP = 172.20.0.5
After recreate:
  catalog IP = 172.20.0.9

Inside api at t+60s:
  nslookup catalog -> 172.20.0.9

Application log:
  dial 172.20.0.5:8080: connection timed out
~~~

**Analysis:** Docker DNS returns the new endpoint in probes; the app still holds a **DNS cache, stale connection pool, or hardcoded IP**. Do not conclude the embedded resolver is broken just because the app hasn't switched IPs. Identify the real runtime/resolver, DNS caching policy, connection reuse, negative caching, and app retries.

**Change:** adjust app re-resolution/reconnect policy or roll out a canary to re-measure rather than immediately restarting all production containers. **Validation:** upon recreating replicas, the app recovers connections to the new endpoint without creating duplicate requests or reconnect storms.

## 27. Scenario F — `extra_hosts` Shadows Embedded DNS

**Simulated context:** in Compose, `api` has a static entry:

~~~yaml
services:
  api:
    image: your-approved-app-image
    extra_hosts:
      - "catalog:172.20.0.5"
~~~

Meanwhile, after a deploy Docker DNS returns the new IP `172.20.0.9`:

~~~text
/etc/hosts:
  172.20.0.5 catalog

getent hosts catalog -> 172.20.0.5
nslookup catalog     -> 172.20.0.9
App dial             -> 172.20.0.5
~~~

**Analysis:** `getent` normally uses NSS and may prefer `/etc/hosts`, whereas `nslookup` queries DNS, so they reflect **two different data sources**. Docker DNS may be working fine. If duplicate aliases exist on the network, also check which real name is being resolved.

**Change:** only after review, remove/update obsolete `extra_hosts`, rely on in-scope service/alias names, and check app caching. **Validation:** NSS and the application pick the valid endpoint without breaking any hosts overrides needed for security or infrastructure.

## 28. Scenario G — Internal DNS Healthy, External Names Fail Due to Upstream

**Simulated context:** container `api` on a user-defined bridge calls `catalog` normally, while lookups for `partner.internal.example` time out after a VPN split-DNS policy change.

~~~text
Container api /etc/resolv.conf:
  nameserver 127.0.0.11

nslookup catalog -> internal IP
GET http://catalog:8080/ -> 200
nslookup partner.internal.example -> timeout

Upstream:
  Corporate resolver for private zone changed after VPN update
~~~

**Analysis:** Docker embedded DNS serves internal names, yet upstream forwarding or DNS egress is failing. A public DNS resolver cannot resolve private zones, so setting `dns: 8.8.8.8` as a “quick fix” leaks private queries and worsens split DNS.

**Investigation:** real upstream resolver, Docker daemon/container DNS options, VPN routes, UDP/TCP 53 firewall or real transport, query name/type, timeout/retries. **Validation:** both external/private-zone names and internal service names follow policy without leaking queries to external resolvers.

## 29. Scenario H — Docker Desktop Container Mistakenly Targets Host Instead of Service

**Simulated context:** on a Docker Desktop machine, an HTTP mock runs **directly on the host** on port 9000, while an app inside the container calls `http://127.0.0.1:9000` and fails. The operator switches to testing `http://catalog:9000`, though no `catalog` container exists.

**Analysis:** `127.0.0.1` inside a container normally points to the container itself. In supported Docker Desktop environments, `host.docker.internal` reaches the host gateway, whereas `catalog` applies only to a service/container registered on a shared network.

~~~text
Inside container (mode with its own namespace):
  127.0.0.1:9000             -> container itself
  host.docker.internal:9000  -> host per Docker Desktop/gateway setup
  catalog:8080               -> service catalog on shared Docker network

Three distinct targets; cannot be swapped arbitrarily.
~~~

**Investigation:** whether the process actually runs on the host or in a container, host bind address, host firewall, Docker Desktop/Engine version, VPN/proxy, and DNS scope. Native Linux may need `host.docker.internal:host-gateway` configured explicitly; never assume the special name is always present.

**Fix:** pick the right endpoint per architecture, restrict access, and never use `--network host` or broad `0.0.0.0` port publishing to paper over an addressing error. **Validation:** the right source container reaches the right host or service peer, TLS/HTTP succeed, and no out-of-scope public exposure is introduced.


## 30. Self-Check Exercises and Answers

### Exercise 1 — Where Is the Resolver?

Container `api` sits on a user-defined bridge, and `/etc/resolv.conf` has `nameserver 127.0.0.11`. Is this a public DNS server on the host queryable by any Internet machine?

**Answer:** No. `127.0.0.11` is Docker's embedded DNS address viewed from the container's network namespace in that configuration. Do not treat this loopback address from the host or another container as a public DNS endpoint.

### Exercise 2 — Service Name Is Not Automatically Public

A container resolves `catalog` to an internal IP; running `nslookup catalog` on the host laptop finds nothing. Is this enough to conclude Docker DNS is broken?

**Answer:** No. Service names are normally scoped to a Docker network; the host does not participate in embedded service discovery by default. Always measure from the application's source container.

### Exercise 3 — Compose Service Name vs. Generated Container Name

Why should app config use `http://catalog:8080` rather than a generated name like `inventory-catalog-1`?

**Answer:** `catalog` is the service name Compose uses for discovery on the shared network; generated container names can change across projects, versions, and replicas. Service name is logically more stable, though a shared network and right listener are still required.

### Exercise 4 — Default Bridge Network

Two containers launched via `docker run` without a network flag share the default `bridge` and cannot resolve each other by name. What should you check?

**Answer:** Network mode/driver and the difference between default bridge and user-defined bridge. Do not expect automatic container-name DNS on default bridge like Compose; use an approved user-defined network when design calls for service-name resolution.

### Exercise 5 — Two Compose Projects

Project A has container `api` on `a_default`, and project B has `catalog` on `b_default`. Being on the same host means the client automatically resolves `catalog`, right?

**Answer:** No. The two networks have separate scopes; you need an approved shared network or gateway design rather than relying on sharing a Docker daemon/host.

### Exercise 6 — Is an Alias Global?

Service `catalog` has alias `catalog-internal` only on `backend`. Can a container on `frontend` that is not on `backend` use that alias?

**Answer:** Not by default. Aliases are scoped to an endpoint/network, not published globally in DNS. Check membership and security boundaries.

### Exercise 7 — Is `hostname` Automatically a DNS Record?

Container `catalog` sets `hostname: catalog-node`. Will a container on any network resolve `catalog-node`?

**Answer:** No. A container's internal hostname is not automatically a global service discovery entry. Use service names/network aliases per driver and verify the exact network.

### Exercise 8 — Why Doesn't `localhost` Find Another Container?

An app inside `api` calls `http://127.0.0.1:8080`, while the service runs in `catalog`. Why does it fail?

**Answer:** Loopback normally targets `api`'s own network namespace, not `catalog`. On a shared user-defined network, use `catalog:8080` if that is the right port/service. Exceptions are namespace-sharing modes, so inspect `NetworkMode`.

### Exercise 9 — Host Port vs. Container Port

Compose publishes `18080:8080` for `catalog`. From container `api` on the same network, should it call `catalog:18080` or `catalog:8080`?

**Answer:** `catalog:8080`, because 8080 is the service port inside the container. 18080 is the published host port for the host/external→container path; internal peers need no host publish to talk.

### Exercise 10 — Ping Works, Yet HTTP Is Refused

`nslookup catalog` returns an IP and `ping catalog` succeeds, yet `wget http://catalog:8080/` gets connection refused. Should you edit DNS?

**Answer:** No. Name resolution and ICMP may be healthy, while TCP refused points to a unstarted listener, localhost-only bind, wrong port, or firewall REJECT. Check the server listener and TCP/RST evidence.

### Exercise 11 — Docker DNS Returns IP, Yet HTTP 503

If `wget http://catalog:8080/health` returns HTTP 503, is service-name DNS definitely broken?

**Answer:** No. An HTTP responder returned a status. Inspect app/health/upstream/proxy logs rather than altering DNS if the resolver already pointed to the expected endpoint.

### Exercise 12 — NXDOMAIN

Inside `api`, `nslookup catalog` returns `NXDOMAIN`. List three plausible causes.

**Answer:** Wrong service/alias name, no shared network, querying a different resolver/namespace, or endpoint not yet registered; also check search suffixes/negative caching. Do not assume the Docker daemon is broken.

### Exercise 13 — DNS Timeout vs. NXDOMAIN

Why shouldn't a query timeout be logged as `NXDOMAIN` in a ticket?

**Answer:** `NXDOMAIN` is a negative DNS answer confirming the name does not exist in the queried scope; a timeout means no answer arrived before the deadline. They point to different hypotheses and checks (scope/name vs. resolver/network path).

### Exercise 14 — `getent` Succeeds, `nslookup` Fails

`getent hosts catalog` returns an IP while `nslookup catalog` does not. What should you inspect?

**Answer:** `/etc/hosts`, `/etc/nsswitch.conf`/NSS, and app resolver policy. `getent` can read the hosts file, while `nslookup` usually queries DNS directly; the two tools are not identical.

### Exercise 15 — App Sees Old IP After Recreate

`nslookup catalog` returns `172.20.0.9`, while the app still dials `172.20.0.5`. What should you check first?

**Answer:** Check app DNS cache, connection pooling, hosts overrides, and the actual selected IP; never hardcode the new IP or restart the Docker daemon just because the app hasn't refreshed.

### Exercise 16 — Image Lacks `nslookup`

`docker exec api nslookup catalog` reports executable not found. Can you conclude DNS failed?

**Answer:** No. The error shows only a missing binary; use app telemetry, existing tools, or an approved debug image while accounting for resolver/config differences.

### Exercise 17 — Is a Debug Container Completely Equivalent to the Source?

You attach a debug container to the same Docker bridge as `api` and resolution succeeds. Does this prove the real `api` process uses the exact same `/etc/hosts`, DNS cache, and environment?

**Answer:** Not yet. A debug container has its own namespace/hosts/`resolv.conf`/runtime cache; it is a same-network control, not a substitute for probing the real process/container.

### Exercise 18 — Startup Race

`catalog` DNS returns an IP at t=2s, yet the HTTP listener starts only at t=30s. At t=3s TCP is refused. Priority root cause?

**Answer:** Readiness/startup ordering and retry behavior, not DNS. Use healthchecks/ready gates and bounded retry/backoff where appropriate.

### Exercise 19 — Is `depends_on` Enough?

If Compose declares only `depends_on: [catalog]`, does that guarantee the `catalog` API can already process requests?

**Answer:** No. That usually controls only start order; you need healthcheck/`service_healthy` where supported plus proper app readiness/retries per contract.

### Exercise 20 — Internal DNS OK, Yet External DNS Fails

`nslookup catalog` passes, while `nslookup partner.internal.example` times out. Should you switch the whole system's nameserver to public DNS?

**Answer:** No. Check Docker embedded DNS upstream forwarding, VPN split DNS/private zones, egress firewalls, and policy. Public resolvers do not know private zones and leak internal queries.

### Exercise 21 — External DNS OK, Internal Name Fails

`nslookup example.com` passes, while `nslookup catalog` returns `NXDOMAIN` inside API. Does this prove the internal name and network are right?

**Answer:** No. External DNS success does not guarantee right service aliases/network membership. Inspect both source/destination networks and aliases.

### Exercise 22 — IPv6 and AAAA

`dig catalog AAAA` returns no answer while `dig catalog A` returns an IPv4 address. Is DNS necessarily broken?

**Answer:** No. The network/service may be IPv4-only. Check network IPv6 design and app requirements; do not enable IPv6 host-wide without justification.

### Exercise 23 — Docker Desktop Host Service

From a Docker Desktop container, you want to call a service running directly on the host. Can you substitute `127.0.0.1` or another container's service name?

**Answer:** Not by default. On supported Docker Desktop setups, `host.docker.internal` is the dedicated name for the host gateway; check host listener/firewall. Container-to-container still uses service name/shared network.

### Exercise 24 — Linux Host and `host.docker.internal`

A container on Linux Engine fails to resolve `host.docker.internal`. Is Docker embedded DNS broken?

**Answer:** Not by default. That special host gateway name may require explicit `--add-host ...:host-gateway` or Compose config depending on version; it is not a service name. Verify the platform and access target.

### Exercise 25 — One Network Alias Used by Two Services

Two services register the same alias `api` on a network. Can you rely on requests always reaching one specific service?

**Answer:** No. Design unambiguous aliases and verified balancing/health/routing mechanisms; never depend on unguaranteed DNS answer ordering.

### Exercise 26 — One Service with Multiple Replicas

`nslookup catalog` returns multiple IPs. Does this prove all replicas are healthy and every HTTP request will pass?

**Answer:** No. DNS discovery does not replace application readiness/healthchecks. Probe exact endpoints/routes and implement appropriate retries/circuit breaking.

### Exercise 27 — Swarm DNS Differs from Compose

In Swarm, a service name resolves to a VIP instead of task IPs. Is this necessarily a DNS bug?

**Answer:** No. Depending on endpoint mode and service/network config, VIP or DNSRR is valid behavior. Inspect service mode/overlay rather than applying Compose bridge expectations to Swarm.

### Exercise 28 — Capturing to `127.0.0.11`

Container `/etc/resolv.conf` uses `127.0.0.11`. `tcpdump -ni eth0 port 53` sees no queries. Does that prove no DNS requests happened?

**Answer:** No. Queries to the loopback resolver can traverse `lo` inside the namespace; captures on `eth0` will not necessarily see them. Check vantage/driver/NAT and app query timing.

### Exercise 29 — Docker Host DNS Differs from Container DNS

Host `dig catalog` returns `NXDOMAIN`; container `api` returns an IP. Should you fix public DNS?

**Answer:** No. Container service names are scoped to the internal Docker network. Never expose an internal service-to-service name in public DNS.

### Exercise 30 — Minimal-Change Policy

A wrong alias on one service has been verified. Should you restart the Docker daemon, prune all networks, and update every container?

**Answer:** No. Fix only the affected service/alias/Compose project with owner/canary/rollback, preserve network segmentation, test both positive and negative controls, and confirm app connectivity succeeds.


## 31. Investigation Report Template for Name Resolution Between Docker Containers

Use this template to record **evidence per layer and per namespace**, rather than logging just a single `ping` or `nslookup` from the host.

~~~text
INCIDENT:
Ticket / owner / UTC start and reproduction window:
Application symptom (verbatim error, retries, rate):
Hostname/URL/port/protocol used by app:
Docker Engine/Compose/Swarm/Desktop, OS, version/context:
Source service + container ID + image/runtime:
Destination service + container ID/replica/target:
Project/stack and environment (dev/staging/prod):
Is there a proxy/sidecar/service mesh or mTLS?

DNS FROM SOURCE:
Source network namespace and network mode:
Container /etc/resolv.conf (nameservers/search/ndots):
Container /etc/hosts / nsswitch.conf if present:
App DNS API/runtime, cache TTL/negative cache:
Verbatim queried hostname, A vs. AAAA type:
getent/nslookup/dig output + UTC + RCODE + latency:
Which DNS server was actually queried?
Host DNS result (control reference only, does not replace source):
Are there multiple answers, stale IPs, or resolver mismatches?

DOCKER NETWORK TOPOLOGY:
Source .NetworkSettings.Networks / network aliases:
Destination .NetworkSettings.Networks / network aliases:
Common network? Driver/Scope/Internal flag:
Default bridge vs. user-defined/Compose/overlay?
Compose project name and actual network name:
Service name/hostname/container_name/alias:
Duplicate aliases or multiple replicas?
Approved cross-project network or L7 gateway?
NAT/bridge/veth, actual source and destination IPs:
IPv4/IPv6 address family and routing if relevant:

TRANSPORT / APPLICATION:
Actual IP selected by app and target TCP port:
Source socket 5-tuple or SNAT mapping:
Container port vs. host-published port:
Listener bind (127.0.0.1, 0.0.0.0, ::, or specific IP):
DNS passed? Route? TCP refused/timeout/connected?
PCAP DNS query/response, TCP SYN/SYN-ACK/RST:
TLS SNI/certificate/ALPN if needed:
HTTP Host/path/status or gRPC status/trailers:
Service readiness/healthcheck/startup timeline:
Proxy/edge/selected backend logs and request ID:
Did missing image tools skew test semantics?

HYPOTHESIS:
First failing layer with evidence:
Unproven aspects and missing vantage points:
How DNS vs. route vs. TCP vs. app were separated:
Affects one service/replica/IP/region or whole network?
Recent changes: deploy/recreate/scale/alias/DNS/VPN:
How do host results compare with in-container results?

CHANGE / VALIDATION:
Approved narrow change and owner:
Impact on network segmentation/firewall/security:
Canary, rollback, expected traffic behavior:
Positive test from exact source container/endpoint:
Negative controls outside authorized source/network:
No regression on internal DNS or external/split DNS:
Business TCP/TLS/HTTP or gRPC succeeded:
Startup/recreate, stale-cache/retry, and multi-replica tests:
Error rate/latency and post-change monitoring duration:
Final conclusion and remaining limitations:
~~~

### 31.1. Example of an Evidence-Backed Conclusion

“At 09:00 UTC, container `api` in Compose project `frontend` called `catalog:8080` and received `getaddrinfo ENOTFOUND catalog`. Container `api` has embedded resolver `127.0.0.11` and belongs only to `frontend_default`; container `catalog` belongs only to `backend_default`. Internal checks from `api` returned `NXDOMAIN` for `catalog`, while external name lookups succeeded. The two containers share no network, so Docker service discovery does not expose `catalog` in `frontend_default` scope. There is no basis to blame upstream DNS or port 8080. Owner/security must approve cross-project communication via an L7 gateway or restricted shared network, followed by DNS, TCP, HTTP, and negative control tests.”

### 31.2. Example Conclusion Where DNS Passes Yet Service Fails

“At 09:10 UTC, container `api` resolved `catalog` to a valid endpoint IP on `inventory_backend`. TCP connect to `catalog:8080` returned `Connection refused` during the first 25 seconds after deploy. Container `catalog` logs show it began listening on `0.0.0.0:8080` only at t+30s; from t+32s HTTP connections succeeded. Data supports a readiness/startup race, **not a DNS error**. Plan: healthcheck and bounded backoff retries, canary cold-start/recreate, then verify p95/error rate.”

## 32. Acceptance Checklist

- [ ] Title, **Docker and Containers** chapter scope, and `NETWORK_TROUBLESHOOTING` goals are reflected.
- [ ] Recorded **exact source container** performing lookups, not just host/Docker Desktop shell.
- [ ] Identified source container/process, project, namespace, hostname/port, and UTC time of error.
- [ ] Identified actual network mode: user-defined bridge, default bridge, host, none, overlay, or another driver.
- [ ] Checked membership and aliases of **both source and destination containers**, looking for intersecting networks.
- [ ] Did not use dynamically generated Compose container names in place of stable service names/aliases.
- [ ] Distinguished service name, container hostname, network alias, and public DNS records.
- [ ] Read `/etc/resolv.conf` inside the source container and understood `127.0.0.11` is the resolver inside that namespace.
- [ ] Distinguished `/etc/hosts`/NSS from raw DNS when `getent` differs from `nslookup`.
- [ ] Did not treat `nslookup: not found` in minimal images as a DNS failure.
- [ ] Recorded query name, A/AAAA type, RCODE, DNS server, latency, and outcome at matching times.
- [ ] Distinguished NXDOMAIN, NODATA, SERVFAIL, and timeout; did not lump them into “DNS down.”
- [ ] Tested internal service DNS and external/upstream DNS **separately** where relevant.
- [ ] Checked source route, egress/`Internal` flag, NAT/bridge/firewall when DNS returns an IP yet TCP fails.
- [ ] Did not confuse container `localhost` with Docker host or peer containers.
- [ ] Compared container port vs. host-published port; inter-container traffic does not require host port publishing.
- [ ] Checked listener/bind address and service readiness/healthcheck when DNS passes yet TCP is refused.
- [ ] Separated DNS pass, TCP connect, TLS handshake, and HTTP/gRPC status layer by layer.
- [ ] If containers have multiple networks/replicas/aliases, verified all returned addresses and selected endpoints.
- [ ] Checked app caching/connection pooling/re-resolution when endpoints are new yet apps dial old IPs.
- [ ] Did not equate Docker Desktop host gateway with service-to-service DNS or native Linux behavior.
- [ ] For Swarm, checked VIP/DNSRR/overlay endpoint scope instead of assuming Compose bridge defaults.
- [ ] Accounted for minimal image tools, debug containers differing in resolvers/hosts/caches, and capture permissions.
- [ ] If using packet captures, picked the right namespace/interface; loopback DNS `127.0.0.11` may not show on `eth0`.
- [ ] Protected `docker inspect`/logs/PCAPs from exposing internal IPs, environment secrets, and sensitive data.
- [ ] Did not restart the entire Docker daemon, prune networks, disable firewalls, or change public DNS broadly to test a single service alias error.
- [ ] Changes have owner, approval, minimal scope, canary, rollback, and post-check.
- [ ] Positive tests in the right container pass, and negative controls preserve designed network isolation.
- [ ] Verified startup/cold-start, recreate, stale cache, and multi-replica scenarios where applicable.
- [ ] Report records evidence, unproven hypotheses, and business HTTP/gRPC results rather than stopping at a DNS answer.

**Core principle:** **Internal Docker DNS is bound to network scope and the calling container's perspective, not a global naming system.** To learn why `api` cannot find `catalog`, trace **exact source container → resolver and hosts/NSS → network membership and aliases → IP/route → TCP listener → TLS/HTTP**. When a name resolves yet connection fails, move on to dataplane/readiness/application rather than changing DNS by guesswork. When a name fails to resolve, check **right network, right service name, and right resolver** before touching the daemon, firewall, or upstream DNS. Every conclusion must match the timestamp, observed container/network, and endpoint, include application post-checks, and preserve security boundaries.
