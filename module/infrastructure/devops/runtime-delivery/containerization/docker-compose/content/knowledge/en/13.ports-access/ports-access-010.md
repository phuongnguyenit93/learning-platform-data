# Verifying Reachability from Host, Other Containers, and External Machines

In the **Ports and Access** chapter of the **DEVOPS_DOCKER_COMPOSE** module, the question “the service is already running, why can't I reach it?” can only be answered accurately when you know **who is calling the service from where**. A web server listening on port 80 inside a container may be reachable at `web:80` from another container, at `127.0.0.1:8088` from the machine running Docker, yet **not automatically** reachable from another laptop on the local network or from the Internet.

This lesson builds a verification workflow organized by **three caller vantage points**: (1) the host machine, (2) another container on the same Docker network, and (3) a machine outside the host. You will use Docker Compose to launch a multi-service stack with networks, volumes, environment variables, and healthchecks, then verify port mappings, DNS, bind addresses, firewalls, and common failure modes.

## 1. Three Callers, Three Different Connection Paths

Suppose Compose runs a `web` service with Nginx listening on port **80 inside the container**. When `ports` publishes it to port **8088 on the host**, there are two primary paths:

```mermaid
flowchart LR
    R["Another machine on LAN / external network"] -->|"HOST_IP:8088 if permitted"| H["Docker host: port 8088"]
    B["Browser / curl on Docker host"] -->|"127.0.0.1:8088"| H
    H -->|"port publishing / NAT / proxy"| W["web container: port 80"]
    C["probe container on same network"] -->|"DNS web:80"| W
    D["cache container: Redis 6379"] <-.->|"internal network"| C
```

**Two addresses that are not interchangeable:**

- `web:80`: service name and **container port**, for containers on a shared Compose network where DNS resolves `web`.
- `127.0.0.1:8088`: loopback address and **published host port**, for processes running **on the Docker host itself** (or Docker Desktop environments with matching forwarding).
- `HOST_IP:8088`: IP address **of the machine/endpoint publishing the port**, for other machines **when** that address is routable and binding/firewall rules allow it.

`localhost` is always tied to the **network context where the calling process runs**: `localhost` inside container `probe` is `probe` itself, not container `web` and not automatically the Docker host.

### Quick Reference Table

| Caller location | Target to use in example | Condition |
|---|---|---|
| From Docker host | `http://127.0.0.1:8088` | Service publishes `127.0.0.1:8088:80` or equivalent bind. |
| From container `probe` on same network | `http://web:80` | `probe` and `web` share a network; Nginx listens on port 80. |
| From container `probe` calling `localhost:80` | **Not Nginx `web`** | `localhost` points to container `probe`. |
| From another laptop on LAN | `http://<HOST_LAN_IP>:8088` | Host binds on LAN address/suitable scope; routing, firewall, and network layers permit. |
| From the Internet | Public address/DNS and port via configured network path | May require firewalls, NAT/port forwarding, load balancers, proxies; does not work automatically. |

**Security warning:** Publishing services to addresses reachable from external networks expands the attack surface. Only test widening bind scope in authorized labs, preferably with apps holding no sensitive data; real applications require authentication, TLS, and proper access controls.

## 2. Understanding Container Port, Host Port, and Bind Address

In Compose, string-form `ports` follows:

```text
[HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
```

Square brackets denote optional parts, not literal characters to type. Example:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
```

This asks Docker to publish **TCP** port 80 of container `web` to **127.0.0.1:8088** on the host. A browser on the host uses `http://127.0.0.1:8088`; another container on the same network still uses `http://web:80`.

| Port configuration | Typical meaning | Note |
|---|---|---|
| `"127.0.0.1:8088:80"` | Publishes port 8088 on host IPv4 loopback to container port 80. | Not intended to open on all interfaces; still verify Docker version, firewall, and environment. |
| `"0.0.0.0:8088:80"` | Publishes port 8088 on all host IPv4 addresses supported by Docker. | Can expose access to LAN and even Internet if the host has matching addresses/routing. |
| `"8088:80"` | Publishes host port 8088 without specifying a bind IP. | Default bind address depends on Docker/Compose settings; do not assume loopback-only. |
| `"80"` | Asks Docker to assign an available host port to container port 80. | Run `docker compose port web 80` to find the actual host port. |
| `expose: ["80"]` | Documents an internal port in config. | **Does not** publish to host and is **not** a firewall blocking other ports. |
| Neither `ports` nor `expose` declared | Service can still be reached on ports it listens on from containers sharing a network. | No automatic host→container path exists just because the service runs. |

**`EXPOSE` in a Dockerfile and `expose` in Compose do not replace `ports`.** Conversely, `ports` is unnecessary for two services on the same network to call each other via container ports. To limit attack surface, do not publish databases/queues meant solely for internal connections.

For UDP, specify the protocol (e.g., `/udp`) and use a matching protocol tool to test. The lab below uses HTTP/TCP for easy observation.

## 3. Build a Practice Stack with Web, Redis, and a Probe Container

We use three services:

- `web`: Nginx serving the default page on port 80 inside the container; published to host loopback by default.
- `cache`: Redis running on port 6379 **unpublished to the host**, with AOF persistence enabled on a named volume and a healthcheck.
- `probe`: Alpine running in the background with basic utilities to call `web` and test the Redis port **from another container**.

### 3.1. Create `compose.yaml`

Create directory `reachability-lab` containing `compose.yaml`:

```yaml
name: reachability-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "${BIND_IP:-127.0.0.1}:${WEB_PORT:-8088}:80"
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  probe:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    environment:
      WEB_URL: http://web:80
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - app_net

networks:
  app_net:

volumes:
  redis_data:
```

No manual `docker network create` is needed: Compose creates `app_net` for the project and attaches all three services. With project name `reachability-lab`, the Docker network name is normally `reachability-lab_app_net`. `redis_data` is a data volume and **has no effect on port publishing**.

`.env` is optional. To make initial values explicit, write:

```dotenv
BIND_IP=127.0.0.1
WEB_PORT=8088
```

`BIND_IP` and `WEB_PORT` are used for **Compose interpolation** before containers are created. If variables with the same names are already set in the shell, shell environment values may take precedence over `.env`. `WEB_URL`, `REDIS_HOST`, and `REDIS_PORT` under `environment:` are passed into the `probe` container.

**Regarding readiness:** `depends_on: condition: service_healthy` starts `probe` after Redis passes its initial healthcheck; it does not guarantee Redis or Nginx stays ready later. Real apps still need retry/backoff logic. This Redis example is solely for an untrusted-external internal lab network; real systems require authentication and proper secrets.

### 3.2. Validate and Launch

In the directory containing `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps --all
docker compose port web 80
```

When bind is `127.0.0.1` and port 8088 is free, `docker compose port web 80` normally prints `127.0.0.1:8088`. The `PORTS` column of `docker compose ps` also shows published ports.

If `probe` is not running, inspect `docker compose logs cache`: Redis's healthcheck may not have passed yet. If port 8088 is already in use by another process, Compose will report a bind error; switch to another host port via `WEB_PORT` and run `up -d` again.

## 4. Test from the Host Itself: Calling the Published Host Port

This is the path **host → Docker port publishing → web container**.

In a terminal **on the machine running the Docker host itself**, run:

```bash
curl -I http://127.0.0.1:8088
curl http://127.0.0.1:8088
```

In Windows PowerShell, use `curl.exe` to invoke the real curl binary and avoid older Windows PowerShell aliases:

```powershell
curl.exe -I http://127.0.0.1:8088
```

`-I` sends a HEAD request and normally returns `HTTP/1.1 200 OK` for Nginx's default page; the second command retrieves HTML content. If another app returns `404`, verify the endpoint; `404` does not mean the network is disconnected.

**What does this test confirm?** The host can connect to the published port and Nginx responds over HTTP. It **does not confirm** that devices outside the host can reach the same port.

### Does Host Port Have to Equal Container Port?

No. With `127.0.0.1:8088:80`:

- `8088` is the host port.
- `80` is Nginx's port **inside the container**.
- Host browser calls `127.0.0.1:8088`.
- Another container calls `web:80`.

If you change `WEB_PORT=8090` in `.env` and run `docker compose up -d`, Compose may recreate container `web` to apply the new port mapping. `docker compose restart web` alone does not update published ports attached at container creation.

### What If the Docker Engine Runs on Another Machine?

`docker compose` can talk to a **remote Docker Engine** via a Docker context or `DOCKER_HOST`. In that setup, `127.0.0.1` in the CLI machine's terminal **is not necessarily** the host holding the containers. Check:

```bash
docker context show
docker compose ps
docker compose port web 80
```

`docker compose port` output describes publishing on the **target Docker host/Engine**; to test from a CLI machine separate from the host, use an endpoint routable to the target machine. Similarly, on Docker Desktop, containers may run inside a virtualized environment where Docker Desktop provides its own forwarding; do not infer VM network addresses from an arbitrary IP inside `docker inspect`.

## 5. Test from Another Container: Using Service Name and Container Port

This is the path **probe container → app_net → web container**, bypassing host port 8088.

### Check DNS

```bash
docker compose exec probe nslookup web
docker compose exec probe nslookup cache
```

On Compose-managed networks, Docker provides service-name resolution. `nslookup` from `probe` normally returns the current endpoint IPs of `web` and `cache`. These are Docker routing IPs inside that network—**never hardcode them** into applications.

### Check Live HTTP and TCP

```bash
docker compose exec probe wget -qO- http://web:80
docker compose exec probe nc -z -w 3 cache 6379
```

- `wget` sends an HTTP request to Nginx via **service name `web`, container port 80**. Successful output contains the default HTML page.
- `nc -z -w 3` tests a **TCP** connection to Redis port 6379 from `probe`. On compatible Alpine/BusyBox builds, exit code 0 means TCP connected; this is **not yet** an authenticated Redis session performing real commands. If an image lacks a suitable `nc`, use a toolbox image with the right utility or a Redis client to test the real protocol.

Inspect the environment variables passed into `probe`:

```bash
docker compose exec probe printenv WEB_URL
docker compose exec probe printenv REDIS_HOST
docker compose exec probe printenv REDIS_PORT
```

Expected values are `http://web:80`, `cache`, and `6379`. In real systems, applications read these exact variables to locate target services without knowing container IPs.

### Why Can `localhost` Inside `probe` Not Reach `web`?

Try inside the lab:

```bash
docker compose exec probe wget -qO- http://127.0.0.1:80
```

This command **is expected to fail** because container `probe` is not running a web server on port 80. `127.0.0.1` here is `probe`'s loopback, not `web`'s loopback. Switching the target to `web:80` works because both services share a network.

Likewise, `http://web:8088` is normally **wrong**: Nginx listens on container port 80, while 8088 is only the published host port. Containers on the same network do not loop out through the host port.

### What If Containers Share No Network?

Service names do not resolve arbitrarily across every container on a Docker Engine. If `probe` sits on a completely separate network from `web`, it will not discover `web` via its current network's DNS. Configure network membership properly instead of adding `ports` or hardcoding IPs; publishing a port does not create a shared network.

## 6. Test from an External Machine: Opening the Right Bind Address and Network Path

With `BIND_IP=127.0.0.1`, the host port is published on **IPv4 loopback**. Another laptop on the LAN **cannot use `localhost:8088`** to reach the Docker host's Nginx: `localhost` on that laptop refers to the laptop itself.

If you are authorized to test within an **approved LAN/VPN**, you can widen `web`'s IPv4 bind by editing `.env`:

```dotenv
BIND_IP=0.0.0.0
WEB_PORT=8088
```

Then apply the configuration:

```bash
docker compose config --quiet
docker compose up -d
docker compose port web 80
docker compose ps --all
```

`0.0.0.0` here is the **address for Docker to listen on across the host's IPv4 interfaces**, **not a target IP another laptop types into a browser**. From another laptop, use a **LAN address routable to the Docker host**, such as:

```text
http://<HOST_LAN_IP>:8088
```

Replace `<HOST_LAN_IP>` with the host machine's real LAN/VPN IP. Angle brackets indicate a placeholder, not valid address syntax. From another machine with curl:

```bash
curl -I http://<HOST_LAN_IP>:8088
```

That command is also a **template**: substitute a real IP, such as one assigned to the machine by network administration. Never use `0.0.0.0` as the target and never substitute a container's internal `172.x.x.x` IP from `docker inspect`.

### Conditions for External Machines to Connect Successfully

| Layer | What to confirm | What usually happens if wrong? |
|---|---|---|
| Compose config | `ports` publishes the right container port; bind IP allows the desired host interface. | Connection refused or reachable only from host itself. |
| Process inside container | Nginx is running and listening on `0.0.0.0:80` inside the container. | Published port exists yet the app does not reply. |
| Target address | Laptop uses the **Docker host's IP/DNS**, not laptop `localhost` or container IP. | Connects to the wrong machine or invalid endpoint. |
| Network path | Laptop and host have routing; not blocked by client isolation/VLAN/VPN policy. | Timeout or host unreachable. |
| Host firewall | Permits TCP 8088 from the intended network/source; Docker Desktop/daemon may have separate network rules. | Host reaches it itself while external machine times out or gets refused. |
| NAT, cloud, or proxy | Cross-network access needs proper forwarding, security groups, or load balancers. | LAN works yet traffic outside the LAN never arrives. |
| Application security | TLS, authentication, and source access restrictions if the service holds sensitive data. | Network connects yet actions are unsafe or rejected by app. |

**Never expose test Nginx or Redis ports directly to the Internet just to prove a command works.** When access from outside the LAN is needed, prefer a reverse proxy with TLS, a VPN, or a managed testing channel with policy-compliant source limits. Never bypass organizational firewalls.

### When `0.0.0.0` Is Still Not Enough

`0.0.0.0:8088:80` only asks Docker to publish on applicable IPv4 interfaces; **it does not open a path through** router NAT, host/cloud firewalls, security groups, reverse proxies, or Docker Desktop virtual networking. In particular, Internet access normally requires a properly configured and secured public endpoint. Never treat host reachability as proof for every caller source.

Nor should IPv4 testing be equated with IPv6: bind addresses, mappings, and IPv6 behavior depend on Docker/host configuration. This lesson intentionally uses IPv4 for clarity.

## 7. Decision Flowchart When Unreachable

```mermaid
flowchart TD
    A["Cannot reach service"] --> B{"Where are you calling from?"}
    B -->|"Container on same network"| C["Use service name + container port"]
    C --> D{"Does DNS resolve?"}
    D -->|No| E["Check networks, service name, project"]
    D -->|Yes| F["Check listener, logs, healthcheck, TCP/protocol"]
    B -->|"Docker host"| G["Check docker compose port and ports"]
    G --> H["Use 127.0.0.1:HOST_PORT if bind fits"]
    B -->|"External machine"| I["Use Docker host IP/DNS"]
    I --> J["Check bind, route, firewall, NAT/VPN"]
    H --> K["Test HTTP / inspect logs"]
    J --> K
```

An effective diagnostic pattern is **testing from near to far**:

1. Check that container `web` is running and the service listens on port 80.
2. Call `web:80` from `probe`. If that fails, focus on Docker network, DNS, process, and container port.
3. Call `127.0.0.1:8088` from the Docker host. If step 2 succeeds yet step 3 fails, inspect `ports`, bind IP, and host port.
4. Only after the host connects cleanly, test from another machine via host LAN IP. If this fails, focus on bind interface, network routing, and firewalls rather than editing Docker network DNS.
5. If only Internet access fails, inspect NAT/cloud/edge proxy and security policies separately; never blindly open more ports.

## 8. Layer-by-Layer Diagnostic Command Set

### 8.1. Verify Services and Compose Configuration

```bash
docker compose config --quiet
docker compose config --services
docker compose ps --all
docker compose port web 80
docker compose logs --tail=100 web
```

No output from `config --quiet` on success means Compose parsed the configuration; **it does not prove** the service is healthy or firewalls are open. If `port web 80` does not return the expected mapping, inspect `ports`, `.env`, and shell environment variables overriding `.env`.

### 8.2. Verify Networks and Container Endpoints

```bash
docker network ls --filter "label=com.docker.compose.project=reachability-lab"
docker network inspect reachability-lab_app_net
docker compose exec probe nslookup web
docker compose exec probe wget -qO- http://web:80
```

Endpoint IPs in network inspection output can change when containers are recreated. Configure applications to use **service names**; avoid copying these IPs into `.env`, source code, or host firewalls as if they were stable public addresses.

### 8.3. Distinguish Error Types

| Symptom | Initial interpretation | Action |
|---|---|---|
| `Connection refused` | Target is reachable yet no matching listener exists or connection was rejected. | Check port, bind, container state, internal process, and network policy. |
| `Connection timed out` | Packets/network path receive no timely reply. | Check routing, firewalls, NAT, VPN, security groups, and host address. |
| `Could not resolve host: web` from container | DNS/service name not found on current network. | Check service name and network membership. |
| HTTP `404` | Reached an HTTP server, yet requested URL resource was not found. | Check paths, virtual hosts, proxy, and app config. |
| HTTP `401/403` | HTTP server responded yet denied authentication/authorization. | Check credentials, headers, ACLs; do not treat as port publishing error. |
| TLS/certificate error | Network connection may be established yet certificate validation or protocol failed. | Check hostname, SANs, CA, reverse proxy, and HTTPS; never disable TLS verification to “fix” it. |
| `bind: address already in use` | Host port or bind address is already taken. | Choose another host port or address the process holding the port safely. |

**A service with a passing healthcheck can still be unreachable from external machines** because healthchecks usually execute inside the container and test only an internal condition. Conversely, HTTP reachability can succeed while business features needing databases or secrets still fail.

## 9. Cross-Project Networks, `network_mode`, and Exceptions

### Two Different Compose Projects

A service name `web` in project `qa-a` normally only resolves for containers on `qa-a`'s network. A container in `qa-b` does not automatically resolve `web` from `qa-a`. For internal cross-project communication, configure an intentional shared network or an appropriately published/secured endpoint.

At the same time, **two different projects still share host ports on one Docker Engine**. If both `qa-a` and `qa-b` publish `127.0.0.1:8088:80`, one may fail due to an occupied host port. Assign distinct `WEB_PORT` values per project when running concurrently.

### Setups Not Using Standard Bridge Networking

If a service uses `network_mode: host` (where supported), assumptions around bridge port mappings and isolated container network namespaces no longer apply; `ports` is not used in the manner illustrated here. With `network_mode: none`, no standard network path exists to reach other services. When troubleshooting, read the actual network configuration before applying default bridge network rules.

A service explicitly declaring `networks:` joins only the listed networks; Compose does not automatically attach the default network. `expose` creates no bridge between otherwise separate networks.

### Reverse Proxies and Ingress

When an app has multiple web services, rather than publishing every container to the Internet, place a reverse proxy at the network boundary, publish one or a few managed ports, and forward to backends via service DNS on an internal network. This does not replace authentication, TLS, source restrictions, authorization, or log monitoring, yet it cleanly separates **external entry points** from internal endpoints.

## 10. Checking Persistent Data and Secrets During Operations

Networks/ports and volumes have separate lifecycles. For example, `cache` uses volume `redis_data` and does not publish Redis:

```bash
docker compose exec cache redis-cli SET lesson:port retained
docker compose exec cache redis-cli GET lesson:port
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson:port
```

Redis preserves data via AOF on the named volume across `down` and `up -d`. Changing `BIND_IP` or `WEB_PORT` affects only the host→Nginx path and does not require deleting the Redis volume. **Never run `down --volumes` to troubleshoot web reachability errors**, as it can wipe database/cache data in the stack.

When an app needs tokens, passwords, or certificates, manage them with proper secret mechanisms and control logs. **TCP connectivity does not equal access permission**; never open Redis/PostgreSQL ports to the host or Internet just to test inter-service communication.

## 11. Self-Check Practice Exercises

**Exercise 1 — Three Caller Positions.** With `ports: "127.0.0.1:8088:80"`, state the address used from (a) the host, (b) container `probe` on the same network, and (c) another laptop on the LAN. Why can (c) not connect directly while still bound to loopback?

**Exercise 2 — Host Port vs. Container Port.** Run `docker compose port web 80` and then `docker compose exec probe wget -qO- http://web:80`. Why does `probe` not need to know host port 8088? If you change the host port to 8090, does the address `probe` uses change?

**Exercise 3 — DNS, TCP, and HTTP Checks.** Run `nslookup web`, `nc -z -w 3 cache 6379`, and `wget -qO- http://web:80` from `probe`. Which layer does each command verify? Why does a successful TCP connect not prove Redis has completed an authenticated operation?

**Exercise 4 — Where Is `localhost`?** From `probe`, run `wget` to `127.0.0.1:80` and then to `web:80`. Explain the two different results without hardcoding container IPs.

**Exercise 5 — Test from an Authorized LAN Machine.** Set `BIND_IP=0.0.0.0` and run `docker compose up -d`. From another laptop, call `http://<HOST_LAN_IP>:8088`. If the host succeeds yet the laptop times out, list what to check before editing Compose.

**Exercise 6 — Distinguish Errors.** If `curl` returns 404, 403, or an HTTPS certificate error, explain why this is not necessarily a port publishing failure; name where to look in the app, reverse proxy, and authentication layer.

**Exercise 7 — Preserve Data During Cleanup.** After saving a Redis key, run `docker compose down` and then `up -d`. Why does the volume data remain? Why is `down --volumes` not a fix for HTTP connection failures?

**Exercise 8 — Extend to CI.** Two jobs on the same Engine use separate projects yet share host port 8088. Propose two design approaches to avoid conflicts (e.g., distinct host ports per job, or omitting publishing when tests run from containers on the same network). Which fits better if the integration test suite only calls services internally?

### Clean Up the Test Stack

When done, if you switched to `BIND_IP=0.0.0.0`, revert to loopback or stop the stack:

```bash
docker compose down
```

`down` preserves named volumes by default. Delete volumes only after explicitly deciding the data is no longer needed and confirming the deletion scope. Never leave test ports bound on all interfaces after finishing the lab.

## 12. Key Takeaways

- **Another container on the same network:** use `service_name:CONTAINER_PORT`, such as `web:80`; no host port publishing needed.
- **From the Docker host:** use the published address and **host port**, such as `127.0.0.1:8088`; verify with `docker compose port` and `curl`.
- **From an external machine:** use the **Docker host's IP/DNS** with proper binding and allowed network/firewall/NAT paths. `0.0.0.0` is a **bind** address, not a client target address.
- **`localhost` depends on where you call from**. Inside container `probe`, it does not point to container `web`.
- **An open port is not enough to prove an app is healthy or secure**. Verify DNS, TCP, HTTP, readiness, authentication, TLS, and persistent data at the appropriate layers.
