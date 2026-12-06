# Service Unreachable Due to Ports, DNS, Bind Address, or Firewall

A Java application running in Docker Compose shows `Up`, its healthcheck reports `healthy`, and its logs print "Started application." Yet users cannot open `http://localhost:18088`. Meanwhile, a frontend container gets `Connection refused` calling the API, while another machine on the LAN gets `Connection timed out`. All three symptoms get lumped together as "Docker networking is broken," yet each can sit at **a completely different segment of the network path**.

A connection to a container must simultaneously satisfy all of these: **the target name resolves**, **a valid route and network policy exist**, Docker **publishes the right host port** if connecting from outside the container network, the process **listens on the right port and bind address**, and the protocol/application **responds properly**. A running container alone guarantees none of those.

This lesson belongs to the **Troubleshooting and Diagnostics** chapter in the Docker module covering Docker Engine, images, containers, networks, volumes, Dockerfiles, BuildKit, and Compose, tied to runtime security and production operations. The focus is diagnosing **service unreachability caused by ports, DNS, bind addresses, or firewalls**, testing systematically from inside the container outward rather than opening ports blindly, disabling firewalls, or granting broad privileges.

**After this lesson**, you will be able to distinguish container port from host port, `EXPOSE` from `ports`, container loopback from host loopback, and internal Compose DNS from client DNS; read refused/timeout/name-resolution symptoms; use Docker CLI and a Python/Compose lab to locate the **first failing hop**; and design a verified remediation runbook within security boundaries.

## 1. Every Connection Error Has a Specific Path

Do not start by editing firewalls. Record: **who is calling, which hostname, which port, from where, and targeting which Docker Engine?**

~~~mermaid
flowchart TD
    EXT["Browser on external machine / Internet"] --> ROUTE["Public DNS, route, VPN, LB, firewall"]
    HOST["Browser/curl on Docker host"] --> PUB["Host published IP:PORT"]
    ROUTE --> PUB
    PUB --> NAT["Docker port publishing<br/>NAT/proxy per Engine"]
    NAT --> CIP["Container IP:8080"]
    FRONT["Frontend container"] --> DNS["Docker DNS on shared network"]
    DNS --> CIP
    LOCAL["Process inside API container"] --> LOOP["127.0.0.1:8080<br/>container's own loopback"]
    LOOP --> LISTENER["Application listener"]
    CIP --> LISTENER
    LISTENER --> HTTP["HTTP / TLS / readiness"]
~~~

Going from a host browser through a published port vs. calling from another container by service name are **two different paths**. One working does not prove the other works.

| Request origin | Typically right target | Required conditions |
|---|---|---|
| Browser on the Docker host | `http://127.0.0.1:18088` | Docker publishes `127.0.0.1:18088:8080`, app listens properly |
| `frontend` container sharing network with `api` | `http://api:8080` | Docker DNS resolves `api`; app listens on container IP |
| Process inside `api` itself | `http://127.0.0.1:8080` | App listens on container loopback |
| Another machine on the LAN | `http://DOCKER_HOST_IP:HOST_PORT` | Host bound on suitable IP; firewall/route permits |
| Client from the Internet | Approved ingress/proxy URL | Public DNS, TLS, firewall, proxy/upstream |
| Laptop targeting remote Docker Engine | Remote ingress/SSH tunnel | Laptop `localhost` is not the remote host |

Never treat `http://0.0.0.0:8080` as a normal client test URL. `0.0.0.0` is a **socket-bind wildcard**, not a destination address clients should dial.

### 1.1. Ticket Details to Capture

- **Client:** host machine, which container, remote CI, LAN, or Internet?
- **Hostname:** `localhost`, `api`, literal IP, internal DNS, or public DNS?
- **Protocol/port:** HTTP/HTTPS, TCP/UDP, host port vs. container port?
- **Docker context:** right local, Desktop, or remote Engine?
- **Compose project and files:** right `-f`, `-p`, profiles, and environment?
- **Exact failure:** DNS fail, TCP refused, timeout, HTTP status, or TLS error?
- **Timestamp:** after rebuild/recreate, Compose edit, DNS/firewall/cert change?
- **Scope:** one client or all clients? IPv4 vs. IPv6? Both frontend and host failing?

Only once the path is defined do diagnostic commands make sense.

## 2. Four Commonly Confused Layers

~~~mermaid
flowchart TD
    Q["Request from identified client"] --> D{"Does DNS resolve right IP?"}
    D -->|"No"| DD["Check hostname, service name, shared network, DNS"]
    D -->|"Yes"| N{"Is IP routable past ACLs/firewalls?"}
    N -->|"No"| NN["Check subnet, host interface, publish, firewall"]
    N -->|"Yes"| L{"Is process listening on target IP:PORT?"}
    L -->|"No"| LL["Check app startup, bind address, container port"]
    L -->|"Yes"| A{"HTTP/TLS and app ready?"}
    A -->|"No"| AA["Check protocol, reverse proxy, path, dependencies"]
    A -->|"Yes"| OK["Path works"]
~~~

| Layer | Typical mistake | Stronger proof |
|---|---|---|
| **Name/DNS** | `frontend` calls `api` without sharing a network | `getaddrinfo("api",8080)` directly from `frontend`/probe |
| **Port/publishing** | Host dials 8080 while Compose publishes 18088 | `docker compose port api 8080` and `inspect` |
| **Bind address** | App listens only on `127.0.0.1:8080` inside container | Container loopback works while `api:8080` probe fails |
| **Route/firewall** | Host loopback works while LAN client times out | Compare host interface, Docker rules, upstream ACLs |
| **Protocol/app** | Client sends HTTPS to an HTTP port | TCP connects yet TLS/HTTP fails; proxy logs |

**Never jump from "can't reach it" to "disable firewall."** Find the earliest failing layer first.

## 3. Reading Ports Right: Host IP, Host Port, and Container Port

### 3.1. Common Syntax

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18088:8080"
~~~

Read as:

~~~text
HOST_IP      HOST_PORT     CONTAINER_PORT     PROTOCOL
127.0.0.1      18088            8080             tcp
~~~

`127.0.0.1` is loopback **on the host where Docker Engine publishes the port**. `18088` is the host port; `8080` is the container port the app must open. A peer container on the same Compose network calls `api:8080`, **not `api:18088`**.

From the host:

~~~bash
curl -v http://127.0.0.1:18088/
~~~

From a peer container on the same network:

~~~text
http://api:8080/
~~~

Never expect Docker to guess around a mismatch when the app listens on 3000 while Compose maps to 8080.

### 3.2. `EXPOSE` in a Dockerfile Does Not Publish Host Ports

~~~dockerfile
EXPOSE 8080
CMD ["java", "-jar", "/app/api.jar"]
~~~

`EXPOSE` only records metadata documenting which port the image intends to use. It **neither forces the app to listen** nor **publishes the port** to the host. If the Dockerfile says `EXPOSE 8080` yet the framework listens on 9090, mapping to 8080 still fails.

`docker run -P` can publish exposed ports to Docker-chosen host ports, distinct from explicit `-p 18088:8080`. Always check the actual host port via Docker CLI rather than guessing.

### 3.3. `expose` in Compose Differs from `ports`

~~~yaml
services:
  api:
    expose:
      - "8080"
~~~

`expose` documents internal Compose ports without **publishing to the host**. On standard user-defined bridge networks, peer containers on the same network can reach whatever port the app listens on **even without `expose`**.

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18088:8080"
~~~

Only `ports` asks Docker to publish host ports. Adding `expose` alone will not fix `localhost:18088` failing on the host if `ports` is absent.

### 3.4. Why Omitting the Host IP Risks Exposure

~~~yaml
ports:
  - "18088:8080"
~~~

Without an explicit host IP, Docker uses its default publishing address, which may bind non-loopback interfaces depending on Engine/network/IPv4/IPv6 setup. That **can expose the service externally** unintentionally.

In labs, bind loopback:

~~~yaml
ports:
  - "127.0.0.1:18088:8080"
~~~

When production requires external traffic, use approved ingress/reverse proxies and firewall/ACLs instead of swapping `127.0.0.1` to `0.0.0.0` as a quick fix.

## 4. Application Bind Address Controls Whether the Container Accepts Connections

### 4.1. Remember These Distinct Addresses

| App bind inside container | Meaning | Peer container on Docker network |
|---|---|---|
| `127.0.0.1:8080` | **Container's** own loopback only | Cannot reach via container IP |
| `0.0.0.0:8080` | All IPv4 interfaces inside container | Can connect if route/policy permits |
| `<container_ip>:8080` | Single container interface only | Container IP changes on recreate |
| `[::]:8080` | IPv6 wildcard | IPv4 dual-stack depends on socket/kernel |

Declaring `ports` cannot turn an app listening only on `127.0.0.1` into one listening on the container IP. Host DNAT/proxy forwards packets to the container's bridge IP, not the process's loopback inside that network namespace.

### 4.2. Java Application Example

Config likely to isolate the container:

~~~properties
server.address=127.0.0.1
server.port=8080
~~~

For a Spring Boot HTTP service accepting connections from peer containers across a bridge network:

~~~properties
server.address=0.0.0.0
server.port=8080
~~~

Many frameworks already default appropriately; avoid unnecessary edits. What matters is **verifying the actual listening socket**. Bind options and defaults vary across Node.js, Flask, Uvicorn, Go, and other servers.

### 4.3. App Bind vs. Host Publish

~~~text
APP_BIND=0.0.0.0:8080         → process listens inside container
ports=127.0.0.1:18088:8080   → host publishes only on host loopback
~~~

Combining both **is safe for development**: peer containers on the network can reach the app, while the outside host exposes only loopback where supported.

## 5. `localhost` Always Refers to Wherever the Client Runs

A classic mistake:

~~~dotenv
API_URL=http://localhost:18088
DB_HOST=localhost
~~~

If passed into the **frontend/API container**, `localhost` does not mean the Docker host or another container. Each container gets its own network namespace (unless explicitly sharing network mode).

| Caller | `localhost` refers to | Typically right target |
|---|---|---|
| Browser on laptop | Laptop | Host published port (if Engine is local) |
| Frontend container | Frontend container | `http://api:8080` |
| API container | API container | `db:5432` for DB service on same network |
| LAN machine | That LAN machine | Approved Docker host hostname/IP |
| Laptop managing remote Docker Engine | Laptop | Remote host/ingress or SSH tunnel |

**Never hard-code container IPs** to work around `localhost`. Container IPs shift on recreate, scale, or network edits. Use service DNS names paired with proper retries/reconnects.

### 5.1. Services on One Compose Network Rarely Need Host-Published DB Ports

Illustrative topology (incomplete for production PostgreSQL):

~~~yaml
services:
  api:
    image: example/api:1.0
    networks:
      - backend
  db:
    image: postgres:17-alpine
    networks:
      - backend
networks:
  backend:
~~~

`api` reaches the DB as `db:5432` once PostgreSQL is listening/ready and policy allows, **without `db.ports`**. Leaving DB ports unpublished shrinks external attack surface. Real PostgreSQL setups still need password management, persistent volumes, backups, and init config.

### 5.2. Valid DNS Yet Service Still Unreachable

`db` resolving to a container IP proves only DNS; PostgreSQL might not be listening yet, still initializing, or on another port. Never tweak DNS when wait/retry is needed; check app logs and readiness.

## 6. Docker Compose Internal DNS Is Scoped Per Network

### 6.1. User-Defined Bridges and Service Names

Compose creates a default network per project. Services on the same user-defined network resolve each other by **service name or alias**. On many Docker bridge setups, embedded DNS runs at `127.0.0.11` **inside containers**; that is the DNS resolver, **not another container's IP**.

~~~mermaid
flowchart LR
    F["frontend on project network"] --> DNS["Docker embedded DNS"]
    DNS --> A["api service name → container IP"]
    F -->|"TCP to api:8080"| A
    A -->|"TCP to db:5432"| DB["db container on shared network"]
    F -.-> EXT["External DNS / Internet<br/>via resolver and route"]
~~~

Containers on a **different network** cannot resolve or reach service names across networks, even on the same Docker daemon. The legacy default `bridge` network also lacks user-defined bridge name resolution; prefer Compose networks.

### 6.2. Wrong Service Name or Wrong Project

Common errors:

- Frontend calls `api` while the Compose service is named `backend`.
- Compose ran with `-p another-project`, creating a separate network.
- `frontend` sets a different `network_mode` and skips joining `backend`.
- `api` recreated with a new IP while the app caches old connections/DNS.
- `extra_hosts` or a static hosts file pins a stale IP.
- An external DNS name collides with the intended service name, yet the app runs outside Docker.

To check, **resolve names from inside the actual calling container**. Laptop DNS results do not reflect DNS inside the frontend container.

### 6.3. Networks and Aliases

~~~yaml
services:
  api:
    networks:
      backend:
        aliases:
          - internal-api
  frontend:
    networks:
      - backend
networks:
  backend:
~~~

This lets `frontend` reach `api` as `api` or `internal-api` on network `backend` per Docker Compose support. Multiple containers can share an alias; DNS alone does not guarantee selecting a healthy instance when several endpoints exist.

### 6.4. `depends_on` Does Not Fix Network Faults

~~~yaml
services:
  api:
    depends_on:
      - db
~~~

Startup ordering never repairs bad DNS, bind addresses, or firewalls. Long-form `depends_on` with `condition: service_healthy` helps wait for initial readiness where supported, yet apps still need retry/backoff if dependencies restart, shift IPs, or drop temporarily.

## 7. Distinguish Three Common Network Error Messages

| Error | Initial interpretation | Do NOT conclude prematurely |
|---|---|---|
| `Could not resolve host` / `Name or service not known` | Hostname failed DNS resolution from client | "Docker Engine crashed" |
| `Connection refused` | IP reachable yet no listener or active reject rule | "Firewall is definitely off" |
| `Connection timed out` | No timely reply: packet drop/routing/host/overloaded backend | "Must be cloud firewall" |
| `Empty reply from server` | TCP connected yet peer closed before valid HTTP response | "DNS is broken" |
| HTTP `404` | Reached **an** HTTP server yet wrong path/virtual host | "Port is closed" |
| HTTP `502/503/504` | Proxy/upstream/health/backend timeout | "Client cannot reach proxy" |
| `SSL certificate problem` | TLS CA/SAN/expiry/trust check failed | "Port isn't published" |
| `Address already in use` | Port already bound within target namespace | "Needs privileged mode" |

**Refused can come from a `REJECT` firewall rule**, not only an unstarted listener. **Timeout can come from a stalled app**, not only a firewall. Verify from multiple hops instead of reading a single error string.

## 8. Read-Only Inspection Sequence Before Changing Configuration

### 8.1. Confirm the Right Engine and Compose Project

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose ps -a
~~~

With multiple Compose files, project names, or contexts, pass exact deploy flags:

~~~bash
docker --context TARGET_CONTEXT compose -p TARGET_PROJECT ps
~~~

`TARGET_CONTEXT` and `TARGET_PROJECT` are placeholders. Empty `docker compose ps` can simply mean **wrong project** rather than vanished containers.

### 8.2. Inspect Logs and Port Mappings

~~~bash
docker compose logs --tail 80 web
docker compose ps
docker compose port web 8080
docker compose config
~~~

`docker compose port web 8080` prints the published host IP and port for container port 8080, if any. `config` may print interpolated env vars/secrets; **never paste raw output into public tickets**.

If `docker ps` prints `8080/tcp` without `HOST_IP:HOST_PORT->8080/tcp`, that is only exposed metadata, not a host port mapping.

### 8.3. Inspect Runtime Port Bindings and Networks

On Bash/macOS/WSL for a single-replica service:

~~~bash
CID="$(docker compose ps -q web)"
docker inspect "$CID" --format 'ports={{json .NetworkSettings.Ports}}'
docker inspect "$CID" --format 'bindings={{json .HostConfig.PortBindings}}'
docker inspect "$CID" --format 'networks={{json .NetworkSettings.Networks}}'
~~~

For multi-replica services, `ps -q` returns multiple IDs; handle each ID individually. On PowerShell, run:

~~~powershell
docker compose ps -q web
docker inspect CONTAINER_ID --format '{{json .NetworkSettings.Ports}}'
~~~

Substitute the actual `CONTAINER_ID`; never run Bash variable syntax verbatim in PowerShell.

### 8.4. Test the Listener from Inside the Container

If Python exists in the image:

~~~bash
docker compose exec -T web python -c \
  'import socket; s=socket.create_connection(("127.0.0.1",8080),timeout=3); print("loopback TCP OK"); s.close()'
~~~

This tests **TCP inside `web`**, not reachability from peer containers. Where `ss` or `netstat` is present, verify the exact listen address and port; minimal/distroless images lack those tools—do not bloat production images just for debugging.

### 8.5. Test from the Target Client Machine

From the host holding the port mapping:

~~~bash
curl -v --connect-timeout 3 http://127.0.0.1:18088/
~~~

On PowerShell, invoke `curl.exe` to avoid PowerShell's `Invoke-WebRequest` alias. From LAN or external machines, dial the **approved host DNS/IP or ingress**, never `localhost`.

## 9. Lab A — HTTP Service Testable from Host and Inside Compose Network

This lab uses `python:3.12-alpine` and the Python standard library to create a clean baseline on Linux-container Docker Engine + Compose **without custom Dockerfiles, databases, firewall edits, or root app privileges**.

**Safety constraints:** use a dedicated folder `docker-network-troubleshooting-lab` on an authorized Engine; confirm port `18088` is free; bind only `127.0.0.1`, never wildcard interfaces; never use `--privileged` or Docker socket mounts. If offline, use an approved cached Python image. Never run labs on production or unauthorized remote contexts.

### 9.1. `compose.yaml`

~~~yaml
services:
  web:
    image: python:3.12-alpine
    user: "10001:10001"
    working_dir: /tmp
    command:
      - python
      - -u
      - -c
      - |
        import os
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        bind_addr = os.environ.get("BIND_ADDR", "0.0.0.0")
        print("bind=%s:8080" % bind_addr, flush=True)
        ThreadingHTTPServer(
            (bind_addr, 8080), SimpleHTTPRequestHandler
        ).serve_forever()
    environment:
      BIND_ADDR: "0.0.0.0"
    ports:
      - "127.0.0.1:18088:8080"
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/',timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  probe:
    image: python:3.12-alpine
    profiles:
      - diagnostics
    command: ["python", "-c", "print('probe ready')"]
~~~

**Design notes:**

- `web` listens on port 8080; `BIND_ADDR` configures the Python bind address.
- Runs non-root with a read-only rootfs; `/tmp` is writable `tmpfs` for the served directory.
- `127.0.0.1:18088:8080` publishes only on the **Docker host's** loopback.
- The healthcheck hits `127.0.0.1:8080` **inside `web`** intentionally: next we will prove a healthy container can still fail external calls.
- `probe` is a dedicated diagnostic service. Because of `profiles: [diagnostics]`, `up -d web` ignores it while `docker compose run probe ...` can still invoke it.
- Serves only an empty temp directory listing; keep private data out of the lab. Python `http.server` is not a production web server.

### 9.2. Start the Baseline

In the lab folder:

~~~bash
docker context show
docker compose config --quiet
docker compose up -d web
docker compose ps
docker compose logs --tail 30 web
~~~

If `docker compose up` hits a host port conflict, never stop unrelated containers—pick another free host port consistently across examples.

### 9.3. Test from the Host

~~~bash
docker compose port web 8080
curl -i --connect-timeout 3 http://127.0.0.1:18088/
~~~

Expect HTTP 200 once the app binds. Retry briefly if still starting. `/` returns `/tmp`'s directory listing; exact HTML contents don't matter.

On Windows PowerShell:

~~~powershell
curl.exe -i --connect-timeout 3 http://127.0.0.1:18088/
~~~

### 9.4. Test from Inside `web`

~~~bash
docker compose exec -T web python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/",timeout=3).status)'
~~~

Expect `200`. This exercises **loopback inside `web`**.

### 9.5. Test Docker DNS from `probe`

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; print(socket.getaddrinfo("web",8080,type=socket.SOCK_STREAM))'
~~~

Then test HTTP **over the Docker network**:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import urllib.request; print(urllib.request.urlopen("http://web:8080/",timeout=3).status)'
~~~

Expect `200`. `probe` and `web` share Compose's default network. Host port `18088` is unused here; `web:8080` traverses internal container networking.

### 9.6. Baseline Verification Table

| Test | Expected |
|---|---|
| `docker compose ps` | `web` running, progressing to `healthy` |
| Host `127.0.0.1:18088` | HTTP 200 |
| `web` `127.0.0.1:8080` | HTTP 200 |
| `probe` DNS `web` | Resolves to container IP |
| `probe` `web:8080` | HTTP 200 |
| `web:18088` | Not the container port `web` listens on |
| LAN `HOST_LAN_IP:18088` | Not reachable by default via loopback mapping |

## 10. Lab B — App Binds Loopback Only: Health Passes Yet External Traffic Fails

### 10.1. Edit One Line Only

Change:

~~~yaml
environment:
  BIND_ADDR: "0.0.0.0"
~~~

to:

~~~yaml
environment:
  BIND_ADDR: "127.0.0.1"
~~~

Keep `ports` and networks intact so only **the app listener** changes—not DNS, firewall, or host port publishing.

### 10.2. Apply via Compose

~~~bash
docker compose config --quiet
docker compose up -d --no-build web
docker compose ps
docker compose logs --tail 20 web
~~~

Because `environment` changed, Compose recreates `web`. `docker compose restart` **does not pick up new Compose model environment variables**; never rely on `restart` alone when changing `BIND_ADDR`.

### 10.3. Test 1 — Inside `web` Still Succeeds

~~~bash
docker compose exec -T web python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/",timeout=3).status)'
~~~

Expect `200`. The healthcheck also stays `healthy` because it probes **internal loopback**.

### 10.4. Test 2 — `probe` Resolves DNS Yet Cannot Connect

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; print(socket.getaddrinfo("web",8080,type=socket.SOCK_STREAM))'
~~~

`web` still resolves. Now attempt TCP:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; s=socket.create_connection(("web",8080),timeout=3); print("TCP OK"); s.close()'
~~~

Expect the command to **fail** with a socket exception, typically connection refused. Non-zero exit is the intended lab outcome, not a broken exercise.

### 10.5. Test 3 — Host Published Port Cannot Reach the App

~~~bash
curl -v --connect-timeout 3 http://127.0.0.1:18088/
~~~

Expect failure to return HTTP 200 because the published port forwards to **container IP:8080**, while the app listens solely on container loopback. Exact symptom (refused, reset, empty reply, or timeout) varies by NAT/proxy/backend—never rely on one phrasing alone.

### 10.6. Root Cause Summary

~~~text
web container: local 127.0.0.1:8080  → PASS
web healthcheck: local loopback      → PASS
probe: web container IP:8080          → FAIL
host: 127.0.0.1:18088 → container IP  → FAIL
~~~

Conclusion: **wrong application bind address**. Not DNS for `web`, not missing host port, and requires no extra Linux capabilities.

### 10.7. Restore the Baseline

Set `BIND_ADDR` back to `0.0.0.0`, then:

~~~bash
docker compose up -d --no-build web
docker compose ps
curl -i http://127.0.0.1:18088/
~~~

Once ready, host and probe work again per baseline.

## 11. Lab C — Wrong Container Port vs. Wrong DNS Are Separate Errors

### 11.1. Right Service Name, Wrong Port

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; s=socket.create_connection(("web",18088),timeout=3); print("TCP OK");s.close()'
~~~

Expect **failure**: `18088` is the **host port**, whereas Python listens on **container port 8080**. `web` still resolves cleanly. Fix by targeting `web:8080`:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; s=socket.create_connection(("web",8080),timeout=3); print("TCP OK");s.close()'
~~~

Expect `TCP OK` while baseline runs.

### 11.2. Wrong Hostname

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; print(socket.getaddrinfo("not-a-service-for-this-lab",8080,type=socket.SOCK_STREAM))'
~~~

Expect name resolution failure. Raising TCP timeouts or opening firewalls cannot fix a missing DNS record. Inspect service names, network attachments, project names, and aliases.

### 11.3. Result Classification

| Test | DNS | TCP | Conclusion |
|---|---|---|---|
| `web:8080` (baseline) | PASS | PASS | Clean container-to-container path |
| `web:18088` | PASS | FAIL | Wrong container port |
| `not-a-service-for-this-lab:8080` | FAIL | Untestable | Wrong hostname/DNS scope |
| `web:8080` with loopback `BIND_ADDR` | PASS | FAIL | App not listening on container IP |

This lab demonstrates why every incident report must **separate DNS from ports and listeners**.

## 12. Lab D — Host Loopback Published Port Is Not a LAN Port

With baseline restored, Compose still sets:

~~~yaml
ports:
  - "127.0.0.1:18088:8080"
~~~

On the host/Docker Desktop host, `curl http://127.0.0.1:18088` returns 200. From another LAN machine, `curl http://HOST_LAN_IP:18088` **does not succeed by default** because the host mapping binds only IPv4 loopback.

### 12.1. Distinguish the Two Wildcards

~~~text
App BIND_ADDR=0.0.0.0       → all IPv4 interfaces INSIDE container
Host publish=127.0.0.1      → ONLY IPv4 loopback ON host
~~~

Changing the app's `BIND_ADDR` does not make the host publish public. Conversely, changing the host published IP to wildcard creates exposure risk, not a harmless debug toggle.

### 12.2. Should You Temporarily Switch to `0.0.0.0:18088:8080`?

**Never do this on production or shared machines just to test.** Remote client access requires approved ingress/VPN/firewall/ACLs and network segmentation. For inspecting a remote lab over SSH, prefer **governed SSH port forwarding** (see below) over opening the service to the whole LAN or Internet.

### 12.3. Safe Lab Cleanup

Once finished and confirmed inside the right folder/project:

~~~bash
docker compose down
~~~

`down` removes lab containers/networks; omit `--volumes` and skip `docker system prune`. The Python image can stay cached.

## 13. Firewalls and Docker-Published Ports: Inspecting the Real Packet Path

### 13.1. External Packets May Cross Multiple Firewalls

~~~mermaid
flowchart LR
    CLIENT["LAN / Internet client"] --> ACL["Router, VPN, cloud ACL, load balancer"]
    ACL --> NIC["Docker host network interface"]
    NIC --> FILTER["Host firewall and Docker-managed rules"]
    FILTER --> PORT["Published port: DNAT/proxy per backend"]
    PORT --> VETH["Bridge / veth / container IP"]
    VETH --> APP["App listener"]
~~~

Exact paths vary: Docker Desktop routes through a Linux VM and host OS port forwarding; Linux Docker Engine uses `iptables` or `nftables` backends; host-network mode bypasses bridge NAT. The diagram isolates **off-host**, **host firewall**, **Docker networking**, and **app listener**.

### 13.2. Why You Cannot Assume "UFW Denies, So Docker Ports Are Blocked"

On standard Linux Engine setups, Docker manages its own NAT/filter chains for container traffic. Traffic hitting a **published port** can traverse different chains from ordinary host services, so a UFW rule may not filter published Docker ports as an operator expects.

Specifically:

- Docker configures custom NAT/forwarding and filter chains.
- On some `iptables` backends, `DOCKER-USER` is where operators insert forwarding filters; packet order and post-DNAT destination addresses matter.
- On `nftables` backends or newer Engine versions, chain names and interactions differ—consult **your exact Engine version's documentation**.
- Docker Desktop adds host OS firewalls and VM networking, so native Linux firewall recipes do not translate directly.
- Cloud security groups and load balancers can block traffic before it ever reaches the host.

**Never flush `iptables`/`nftables`, disable UFW/`firewalld`, or add allow-all rules in labs.** Reckless edits can expose the entire Docker host, including unrelated databases and containers.

### 13.3. Inside-Out Firewall Investigation

| Step | If it passes | If it fails |
|---|---|---|
| App container loopback `127.0.0.1:8080` | App has local listener | App/config/port wrong |
| Same-network probe `web:8080` | Docker DNS/bridge and listener work | Bind address, network membership, or policy |
| Docker host `127.0.0.1:18088` | Local published-port path works | Mapping, host bind, NAT/proxy, or host firewall |
| LAN client `HOST_LAN_IP:HOST_PORT` | Host interface/LAN ACL works | Loopback-only mapping or host/upstream firewall |
| External client via ingress | End-to-end path works | Public DNS, LB, cloud ACL, TLS/proxy/upstream |

If **even the in-network probe cannot reach `web:8080`**, do not start by opening cloud security groups. If **host loopback works yet LAN fails**, check host bind IP and external ACLs. Testing hop-by-hop avoids loosening the wrong layer.

### 13.4. Refused and Timeout Do Not Replace Packet Evidence

A firewall **`DROP`** causes timeouts; a **`REJECT`** causes refused/reset/ICMP replies depending on policy. Yet an unstarted app also returns refused, and an overloaded backend or broken route also causes timeouts.

Never deduce exact firewall rules from `Connection refused`/`Connection timed out` text alone. Combine hop-by-hop TCP probes, logs, and authorized firewall inspections.

## 14. Docker Desktop and Remote Engines: Same Commands, Different Hosts

### 14.1. Docker Desktop Is Not a Native Linux Host

On Windows/macOS, Docker Desktop runs Linux containers inside a VM/WSL backend and forwards ports between host OS and Engine:

- `http://localhost:18088` typically works on the host when published properly and Desktop networking supports it.
- Bridge container IPs are not generally reachable directly from Windows/macOS browsers.
- Windows/macOS firewalls, VM backends, IPv4/IPv6, and VPNs can interfere.
- Docker CLI may point to a **remote Engine** even while Docker Desktop is open.
- Never alter Desktop VM networking first; verify Docker context and standard published-port paths.

### 14.2. Remote Engine: Laptop `localhost` Is Not the Remote Host

Suppose your laptop uses an SSH Docker context to manage a Linux host running:

~~~yaml
services:
  web:
    image: approved-web-image:version
    ports:
      - "127.0.0.1:18088:8080"
~~~

The published port lives on the **remote Docker Engine host**. Running on your laptop:

~~~bash
curl http://127.0.0.1:18088/
~~~

hits **your laptop's loopback**, not the remote server. Never widen publishing to all interfaces just so your laptop can reach it directly.

### 14.3. Where Appropriate, Use Approved SSH Port Forwarding

~~~bash
# TEMPLATE for lab hosts and authorized SSH users only.
ssh -N -L 18089:127.0.0.1:18088 user@remote-docker-host
~~~

In another terminal on your laptop:

~~~bash
curl -v http://127.0.0.1:18089/
~~~

When the SSH server is the Docker host itself, the tunnel maps laptop port 18089 to remote loopback port 18088. If connecting through a bastion separate from the Docker host, follow real topology and policy—do not assume the bastion can reach the Docker host's loopback.

Tunnels require identity, scope, and audit controls. They **do not replace application authentication** and must never bypass organizational network blocks.

### 14.4. Confirm the Active Engine Before Acting

~~~bash
docker context ls
docker context show
docker info --format 'engine={{.Name}}'
docker compose ps
~~~

In production runbooks, pass explicit `docker --context CONTEXT compose ...` or verified endpoints, checking `docker info` before acting. Never run "recreate everything" just because `docker compose ps` looks empty in the wrong context.

## 15. Calling Host Services from Containers: `host.docker.internal` Is Not a Service DNS Name

### 15.1. When an App Needs a Process on the Host

Dev setups sometimes run a database or mock API **on the host OS** while the frontend runs in a container. Calling `localhost:3000` inside the container hits port 3000 **inside that container**.

On Docker Desktop, `host.docker.internal` is commonly provided for reaching eligible host endpoints:

~~~text
http://host.docker.internal:3000
~~~

The host service must still listen on a reachable interface/address and be permitted by the host firewall. The alias does not automatically open ports or bypass auth.

### 15.2. Do Not Assume the Alias Exists Automatically on Linux Engine

On Linux Docker Engines supporting `host-gateway`, you can declare:

~~~yaml
services:
  worker:
    image: approved-worker:version
    extra_hosts:
      - "host.docker.internal:host-gateway"
~~~

This illustrates **gateway hostname mapping**, not a guaranteed cross-platform DNS standard. Behavior depends on daemon/network and whether the host service accepts connections; firewalls still apply.

**If both processes run in Compose containers on the same network, use service names like `db:5432` or `api:8080`.** Never hairpin traffic out through `host.docker.internal` to work around Compose network config.

### 15.3. Keep Client and Server Addresses Clear

| Caller | `localhost` targets | When to use another name |
|---|---|---|
| Host browser | The host itself | Published port to a container |
| Container | The container itself | Compose service name to reach peer containers |
| Container calling host | Cannot rely on `localhost` | Desktop alias or managed gateway |
| Laptop on remote Engine | The laptop itself | Remote address/ingress/tunnel |

## 16. IPv4/IPv6 and "Works on One Machine, Fails on Another"

### 16.1. One Hostname Can Carry Both A and AAAA Records

`localhost` on many OSes resolves to both:

~~~text
127.0.0.1
::1
~~~

An app listening only on IPv4 `0.0.0.0`, or Docker publishing host `127.0.0.1`, does not guarantee IPv6 `::1` succeeds. Conversely, binding `[::]` does not always imply IPv4 dual-stack depending on `IPV6_V6ONLY` and platform.

Compare from **the same client**:

~~~bash
curl -4 -v --connect-timeout 3 http://localhost:18088/
curl -6 -v --connect-timeout 3 http://localhost:18088/
curl -v --connect-timeout 3 http://127.0.0.1:18088/
~~~

In our lab publishing only IPv4 loopback, IPv6 is not expected to pass. `curl -6` failing **does not mean the IPv4 server is broken**.

### 16.2. Docker Bridge IPv6 Requires Infrastructure Setup

When real IPv6 is needed, verify:

- Does the Docker daemon/network enable and allocate IPv6 for containers?
- Does the app listen on a matching IPv6 address?
- Does the published port/host listener support IPv6?
- Are IPv6 routes and host/cloud firewalls open within scope?
- Does DNS `AAAA` point to a serving endpoint?
- Do reverse proxies and certificates match the hostname?

Never enable IPv6 on a production daemon or edit host sysctls just for a quick test; that is an infrastructure change requiring approval.

### 16.3. Host DNS Results Do Not Prove Container DNS

Host tools inspect public DNS, whereas Compose names like `web` exist only inside the Docker network scope. In the lab, `socket.getaddrinfo("web",8080)` inside the **`probe` container** is the direct check—not running lookup on your laptop.

If a Java app caches DNS aggressively or holds pools to stale IPs after recreate, check TTL, retry/re-resolution, and static hosts entries. Never hard-code container IPs as a default fix.

## 17. Reverse Proxies, TLS, and HTTP Errors That Are Not Port Errors

### 17.1. TCP Connectivity Is Only the First Step

Running:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; s=socket.create_connection(("web",8080),timeout=3); print("TCP OK");s.close()'
~~~

proves only TCP reachability. It does not validate HTTP routing, TLS certificates, proxy `Host` headers, authentication, or database logic.

HTTP `404` usually means you reached **an HTTP server**, yet path or virtual host mismatched. HTTP `401/403` calls for checking auth/authorization—never disabling firewalls or adding `privileged`.

### 17.2. Sending HTTPS to a Plain HTTP Port

Example:

~~~text
Client: https://docker-host:18088
App:    http://container-ip:8080
~~~

If the host port forwards directly to a plain HTTP server, the TLS handshake fails (e.g., `wrong version number`). Fix by configuring TLS termination/ingress or using the matching scheme and port—**never disable certificate validation**.

### 17.3. What Does `502 Bad Gateway` Mean in Compose?

A browser getting `502` from Nginx/Traefik/ingress usually connected **successfully to the proxy**, while the proxy failed talking to its upstream.

Check:

1. Do proxy and API share a valid network/route?
2. Does upstream point to `api:8080` or mistakenly to proxy's own `localhost:8080`?
3. Is API listening on the container IP/port and started?
4. Is there an HTTP/TLS scheme mismatch between proxy and upstream?
5. Does proxy DNS/cache hold an old IP after recreate?
6. Is a dependency/DB failure causing API errors or dropped connections?
7. Are proxy health/readiness checks and timeouts configured reasonably?
8. Do proxy logs say `connection refused`, `upstream timed out`, or `no live upstreams`?

`503` usually indicates backend unavailability or intentional app readiness refusal; `504` indicates gateway timeout. These codes **guide which layer to inspect**; none alone proves a firewall issue.

### 17.4. Do Not Treat `0.0.0.0` as an HTTP Status Fix

App `404` from routing, `401` from auth, or `502` from upstream mismatches are not fixed by changing bind wildcards. Adjust bind addresses only after proving requests **cannot reach the listener over the network**.

## 18. Actual Docker Compose State May Differ from the File You Read

### 18.1. Multiple `-f` Files and Environment Interpolation

~~~bash
docker compose -f compose.yaml -f compose.override.yaml config
~~~

Override files can replace `ports`, `networks`, `command`, `environment`, or `network_mode`. If deployment uses `compose.prod.yaml` while you inspect `compose.yaml`, you are reading the wrong port mappings.

Always match the **exact Compose files, project name, profiles, env sources, and Docker context** used at deploy time. `docker compose config` renders the final model, though it cannot prove host listeners or firewalls are live.

### 18.2. `restart` Does Not Apply New Container Configurations

When changing:

~~~yaml
environment:
  BIND_ADDR: "127.0.0.1"
~~~

to:

~~~yaml
environment:
  BIND_ADDR: "0.0.0.0"
~~~

running `docker compose restart web` merely restarts the container using the environment frozen when it was created; it **does not reload the Compose model and recreate**.

After changing env, published ports, mounts, or networks, run `docker compose up -d web` so Compose recreates when needed. Never run `docker compose down --volumes` to "reset networking"—that risks wiping project volume data.

### 18.3. `network_mode: host` Is a Different Topology

~~~yaml
services:
  api:
    image: approved-api:version
    network_mode: host
~~~

On Linux Engine, host networking shares the host's network namespace per platform mechanics. It skips standard bridge port publishing; mixing `ports` with `network_mode: host` may be invalid or ineffective depending on Compose/runtime.

Never switch to host networking just to make `localhost` work without assessing isolation, port conflicts, firewalls, and privilege impact. Docker Desktop host networking support varies by version/settings with its own caveats—never assume native Linux equivalence.

### 18.4. Two Separate Compose Projects Do Not Auto-Discover Each Other

Compose creates networks per project. Naming a service `api` in both Project A and Project B does not let Project A's frontend resolve Project B's API. If cross-project communication is genuinely needed, declare a shared external network deliberately while reviewing network segmentation.

### 18.5. `docker compose run` Does Not Prove the `up` Service Changed

`docker compose run --rm probe ...` creates a one-off diagnostic container. Running `docker compose run web` creates a separate one-off container rather than replacing the `up`-managed `web` container holding the published port. To test the live endpoint, inspect `docker compose ps`, container ID, port mapping, and query from the target client.

## 19. Tools to Inspect Sockets, DNS, and Ports Without Escalating Privileges

### 19.1. `ss`/`netstat` Must Run in the Right Namespace

On a host or container with networking tools installed:

~~~bash
ss -lnt
ss -lntp
~~~

`ss` on the **host** inspects sockets in the host network namespace (including Docker proxy listeners where applicable). It does not automatically list **processes listening inside each container's bridge network namespace**.

Typical bind addresses:

~~~text
127.0.0.1:8080     → IPv4 loopback only
0.0.0.0:8080       → IPv4 wildcard
[::]:8080          → IPv6 wildcard per socket settings
~~~

If minimal images lack `ss`, use Python socket checks, app logs, or an approved diagnostic container on the right network.

### 19.2. Separate TCP Checks from HTTP Checks

~~~bash
# In the lab, test TCP across the Compose network:
docker compose run --rm --no-deps probe python -c \
  'import socket; s=socket.create_connection(("web",8080),timeout=3); print("TCP OK");s.close()'
~~~

TCP success does not validate HTTP routing or dependencies. Follow TCP checks with real endpoint tests:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import urllib.request; r=urllib.request.urlopen("http://web:8080/",timeout=3); print(r.status);r.close()'
~~~

### 19.3. Test DNS from the Exact Client

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; print(socket.getaddrinfo("web",8080,type=socket.SOCK_STREAM))'
~~~

`getaddrinfo` succeeding proves name resolution from that client, not route or port reachability.

### 19.4. `docker inspect` Shows Config, Not Packet Captures

~~~bash
docker compose port web 8080
docker compose ps
docker compose logs --tail 30 web
~~~

These read-only commands are far safer than editing firewalls or daemons. Packet captures, routing/firewall edits, or entering host namespaces require admin authorization and traffic-confidentiality controls. **Never grant `--privileged` just to diagnose ports.**

### 19.5. Proxy Environment Variables Can Mislead `curl`

`HTTP_PROXY`, `HTTPS_PROXY`, or `NO_PROXY` can send `curl` through a proxy instead of directly. When `curl -v` shows proxy usage, a DNS/TCP error may sit between client and proxy, or proxy and backend. In production, check proxy policy before altering env—never disable security proxies recklessly.

## 20. Symptom → Layer → Appropriate Fix Reference Table

| Symptom | Suspected layer | How to verify | Remediation direction |
|---|---|---|---|
| Container `Up`, browser refused | Listener or host publish | Logs, `compose port`, container loopback | Fix bind/port or app startup |
| `web` healthy, probe `web:8080` fails | App binds loopback only | `web` 127 OK, probe TCP fails | Listen on container IP/wildcard |
| `EXPOSE 8080`, no host port | Missing `ports` | `compose port web 8080` | Publish only if actually needed |
| `docker ps` shows `8080/tcp`, no `HOST->8080` | Expose metadata only | Inspect `PortBindings` | Do not confuse with publishing |
| Container A calls `localhost:8080` and fails | A's own loopback | Test `web:8080` from A/probe | Use service name |
| `web` resolves, `web:18088` fails | Confused host vs. container port | `web:8080` passes | Use container port |
| `web` fails to resolve | DNS/network | `getaddrinfo` and `network inspect` | Align service name/shared network |
| App still hits old IP after recreate | DNS/connection cache | Compare current IP vs. cached resolution | Re-resolve, retry, drop static IPs |
| Host 127 OK, LAN fails | Host bind or firewall | Compose `ports`/host NIC/ACL | Approved ingress design |
| LAN OK, Internet fails | Public DNS/cloud ACL/proxy | Test from authorized hop | Fix ingress/routing per policy |
| `Address already in use` | Port conflict | Host listeners and Docker mappings | Pick free port; don't kill unknown services |
| Windows browser fails, Linux container healthy | Docker Desktop/host firewall/context | Context, published port, host test | Use right Engine/forwarding |
| Remote `compose ps` active, laptop localhost fails | Remote loopback | Test on daemon host or via tunnel | Use remote URL/authorized tunnel |
| IPv4 OK, IPv6 fails | AAAA/listener/IPv6 publish | `curl -4`/`curl -6` | Configure IPv6 properly if required |
| HTTP 502 from proxy | Proxy upstream | Proxy logs, DNS/port/health from proxy | Fix upstream/protocol/readiness |
| HTTP 404 or 401 | App route/auth | HTTP response/headers | Fix app or auth, not firewall |
| TLS certificate error | TLS chain/SAN/scheme | `curl -v`, cert/ingress | Align TLS endpoint and trust |
| Edited env/ports, `restart` still old | Compose lifecycle | `config` vs. `inspect` | Use `up` to recreate when needed |
| Timeout after cloud firewall edit | ACL/route | Test host first, then external | Review allowed upstream rules |
| API OOM/restarting continuously | App/resources | Logs, `docker stats`, health | Fix app/limits, not ports |
| App cannot resolve Internet DNS | Upstream DNS/egress | Container resolver, DNS query | Fix DNS/egress policy |
| Docker-published port reachable despite UFW deny | Firewall chain/backend | Review Docker-managed NAT/filter | Enforce filtering on actual packet path |

A symptom table is only an **investigative guide**, never a substitute for evidence from the actual calling hop.

## 21. 10-Step On-Call Runbook

### Step 1 — Document the Exact Path

Record client, URL, DNS, protocol, port, Engine context, Compose project, timestamp, and **verbatim** error message. Keep tokens/passwords/PII out of tickets and logs.

### Step 2 — Confirm the Right Docker Engine

~~~bash
docker context show
docker compose ps -a
docker compose config --quiet
~~~

If the project appears empty, verify project name/`-f`/context before creating containers.

### Step 3 — Confirm the App Runs Properly

~~~bash
docker compose logs --tail 60 web
docker compose ps
~~~

If the app exited due to missing config/secrets, fix startup—not firewalls.

### Step 4 — Test the App Listener Inside the Container

Test loopback and inspect sockets/bindings with available tools. If loopback fails, fix app config/port first; if loopback passes, move outward.

### Step 5 — Test from a Peer Container on the Same Network

Resolve the service name and open TCP to the **container port**. If DNS fails, check shared networks and aliases; if DNS passes yet TCP fails, check bind address, port, and network policy.

### Step 6 — Check Host Published Ports

~~~bash
docker compose port web 8080
docker compose ps
~~~

If no mapping exists, ask whether host access is **truly needed**. If so, publish only to authorized interfaces.

### Step 7 — Test from the Right Docker Host

`curl` `127.0.0.1:HOST_PORT` or the published host IP with the right HTTP/HTTPS scheme. Against a remote Engine, never test laptop `localhost`.

### Step 8 — Test from External Clients Hop by Hop

If host passes yet external clients fail, isolate public DNS, LAN/cloud ACLs, host interfaces, ingress, reverse proxies, and firewalls within authorized scope.

### Step 9 — Apply One Small Fix at the Right Layer

For example: change app `BIND_ADDR` to `0.0.0.0` **inside the container** and apply via Compose `up`; or fix the frontend URL from `localhost:HOST_PORT` to `api:CONTAINER_PORT`. Never edit DNS, firewalls, Docker network modes, privileged flags, and the daemon simultaneously.

### Step 10 — Re-Measure End-to-End and Security

Verify requests from the **real client**, app health/readiness, logs/metrics/error rates, firewall exposure, and rollback readiness. Close only when business paths work **without unapproved network or privilege expansion**.

## 22. "Quick Fixes" to Avoid

### 22.1. Disabling the Firewall

Turning off UFW/`firewalld`/cloud ACLs can expose unrelated Docker ports and invite attacks. Instead, test hop by hop, inspect packet paths/rules with review, and apply narrow allowlist edits with rollback.

### 22.2. Running `--privileged`

Normal DNS/bind/port errors never require broad kernel privileges. `--privileged` strips vital isolation layers and amplifies RCE impact without fixing `localhost` confusion or wrong host ports.

### 22.3. Using `network_mode: host` Indiscriminately

Host networking alters network namespaces, port publishing semantics, and isolation boundaries. It cannot fix public DNS, TLS, or app readiness, and can trigger port collisions. Evaluate topology and policy separately.

### 22.4. Hard-Coding Container IPs

IPs change on recreate/scale and break configs later. Service DNS and retries/connection pools are far cleaner for Compose service-to-service traffic on user-defined networks.

### 22.5. Publishing Host `0.0.0.0` "Just to Be Safe"

App listener `0.0.0.0` inside a container accepts traffic across container interfaces; **host-published `0.0.0.0`** is a separate external exposure decision. Never substitute one for the other. Internal APIs usually belong on loopback or behind private ingress.

### 22.6. Deleting Volumes/Networks or Running `prune`

`docker compose down --volumes` and `docker system prune -a --volumes` can destroy data and rollback artifacts; neither tests DNS or ports. Fix the Compose model and scope actions strictly to the target project.

## 23. Comprehensive Exercise: Healthy API Yet Unusable

**Scenario:** A Compose stack has `frontend`, `api`, and `db`. The Java API runs with `server.port=8080` and `server.address=127.0.0.1`. Compose publishes `127.0.0.1:18088:8080` for `api`. `frontend` has `API_URL=http://localhost:18088`. `api` targets DB `localhost:5432`. A host browser sees HTTP 502 from the reverse proxy while the API healthcheck stays `healthy`. On Windows Docker Desktop, an operator switches to a staging remote context, runs `curl localhost:18088`, and reports failure. Someone suggests disabling the firewall, adding `privileged: true`, and putting everything on `host` networking.

### 23.1. Step-by-Step Analysis Tasks

| Step | Evidence to produce | Question |
|---|---|---|
| 1 | Diagram browser → proxy → API and frontend → API | Are the two paths identical? |
| 2 | Identify loopback of frontend, API, host, and laptop | Why doesn't `localhost` mean one shared machine? |
| 3 | Contrast `18088` and `8080` | Which port is host vs. container? |
| 4 | Inspect app bind address | Why is API `healthy` yet frontend fails? |
| 5 | Propose right `server.address` | When must an app listen on container IP? |
| 6 | Fix frontend `API_URL` | Why use `http://api:8080` on a shared network? |
| 7 | Fix DB host | Why use `db:5432` instead of `localhost:5432`? |
| 8 | Check `docker compose config` and networks | Do services truly share a network? |
| 9 | Check `docker compose port api 8080` | What are the host bind IP and host port? |
| 10 | Probe from API, probe container, host, remote client | Where is the first broken hop? |
| 11 | Analyze Docker Desktop/remote Engine | Why isn't laptop `localhost` the remote host? |
| 12 | Inspect proxy HTTP 502 logs | Does upstream use right DNS/port/protocol? |
| 13 | Refute `privileged`/host networking/disabling firewall | What new risks would those introduce? |
| 14 | Write minimal-fix/rollback runbook | How to verify end-to-end and exposure afterward? |

### 23.2. Quick Self-Check

- **Does container `Up` prove HTTP works from the host?** No.
- **Does `EXPOSE` publish ports to the host?** No, it is mainly metadata.
- **What does `ports: ["127.0.0.1:18088:8080"]` mean?** Host loopback port 18088 mapped to container port 8080.
- **Does `frontend` calling `localhost:18088` reach another container?** No; it calls `frontend`'s own loopback.
- **Should container service-to-service traffic go through host published ports?** No; normally use service name and container port.
- **Can an app listening on `127.0.0.1:8080` inside a container receive peer container calls?** No.
- **Does app bind `0.0.0.0` automatically expose to the Internet?** No; host publishing and firewalls govern exposure.
- **Does host publish `127.0.0.1` allow LAN access by default?** No for loopback-only intent; still verify platform/version behavior.
- **Is Compose `expose` required for bridge service discovery?** No.
- **Does successful DNS resolution prove TCP connects?** No.
- **Does DNS failure mean the app crashed?** No; could be wrong hostname or unshared network.
- **Is `Connection refused` always a firewall?** No; could be no listener or an explicit reject rule.
- **Is timeout always a firewall?** No; could be routing, packet loss, or slow backend.
- **Does a loopback `healthy` check prove `frontend` → `api` works?** No.
- **Is Docker embedded DNS `127.0.0.11` the API's IP?** No; it is the resolver inside container networks.
- **On a remote Docker context, do host ports live on your laptop?** No; they live on the daemon host.
- **Can a host browser on Docker Desktop always reach container IPs directly?** No; use supported published ports/topologies.
- **Does `host.docker.internal` replace service name `api` in Compose?** No; it serves container-to-host calls.
- **What do `curl -4` and `curl -6` distinguish?** IPv4 vs. IPv6 paths.
- **Does HTTP 502 mean the proxy never received the browser request?** No; usually the proxy received it yet failed talking upstream.
- **Does `docker compose restart` reload updated published ports/env?** No in the way recreate does; apply model changes with `up` when needed.
- **Are disabling firewalls or adding `--privileged` standard fixes?** No; they weaken security and often miss the root cause.
- **Where should post-fix end-to-end checks originate?** From the real business client/ingress, alongside internal checks.
- **What is the best guiding rule?** Find the first failing hop and apply the smallest fix at that exact layer.

**Conclusion:** **Docker service unreachability is a fault along a specific network path, not a generic container defect.** Start with client location, hostname, port, and context; verify **app loopback → same-network probe → host published port → external client**. When DNS fails, check service names and shared networks; when DNS passes yet TCP fails, check listener, bind address, and ports; when host works yet external clients fail, check host binding, firewalls, and ingress; when proxy receives requests yet returns 502, check upstream and readiness. Never disable firewalls, enable `--privileged`, or open broad host ports just to paper over network namespace confusion.

## Official References

- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): distinguishing port metadata, host ports, and container ports.
- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): Docker network drivers and concepts.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridges and name resolution.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): Docker-managed firewall rules, iptables/nftables, and published ports.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host IP binding and reachability scope.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service DNS names, Compose networks, and container ports.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `ports`, `expose`, `networks`, `depends_on`, `network_mode`, and `healthcheck`.
- [Docker Docs — docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/): querying published host ports.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): distinguishing local vs. remote Engines.
- [Docker Docs — Docker Desktop networking](https://docs.docker.com/desktop/features/networking/): host port forwarding, host connectivity, and Desktop differences.

Exact behavior of host publishing, IPv4/IPv6, firewalls, Docker Desktop, network modes, and DNS depends on your Docker Engine/Compose versions, kernel, and organizational policies. In real incidents, **verify against the exact Docker Engine, Compose project, client location, and running version**, never guessing from a single `healthy` line or one `Connection refused` message.
