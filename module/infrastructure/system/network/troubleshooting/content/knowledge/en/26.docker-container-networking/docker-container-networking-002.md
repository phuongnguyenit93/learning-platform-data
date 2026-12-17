# Checking the Application Bind Address and Published Ports

A web application runs inside a Docker container and logs `Listening on http://127.0.0.1:8080`. Meanwhile, `docker ps` displays `0.0.0.0:18080->8080/tcp`. An administrator runs `curl http://127.0.0.1:18080` on the Docker host and hits a connection error, whereas `docker exec ... curl http://127.0.0.1:8080` inside the container returns HTTP 200. Did Docker break NAT, is the port unopened, or is the application **binding only to loopback inside its network namespace**?

This lesson belongs to the **Docker and Containers** chapter of the **NETWORK_TROUBLESHOOTING** module: it trains a diagnostic method moving from symptoms, blast radius, IP/routing, TCP/TLS, and HTTP, using measurements, packet captures, socket tables, and logs to pinpoint the exact failing leg **before editing Docker Compose, firewalls, or server configs by guesswork**. The focus is on distinguishing two questions: **which address is the process listening on inside the container?** And **which address/port is Docker publishing on the host?**

> **Scope and safety:** All IPs (`192.0.2.10`, `198.51.100.20`, `2001:db8:100::10`), hostname `app.lab.test`, and sample logs are simulated. Inspect only authorized containers/networks; publishing ports, starting test containers, running packet captures, or changing firewall rules requires approval. Docker CLI can access a remote daemon with host administrative privileges; avoid `docker rm`, `docker network prune`, `docker compose down`, flushing iptables/nftables, or changing production rules for a “quick test.” Never expose unauthenticated application ports to the public Internet.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **application bind address**, **container port**, **published host port**, **host bind address**, and **the address/port the client connects to**.
2. Interpret `docker ps`, `docker port`, `docker inspect`, `docker compose ps`, and `-p HOST_IP:HOST_PORT:CONTAINER_PORT` mappings.
3. Explain why `127.0.0.1` inside a container **is not** `127.0.0.1` on the Docker host or inside another container, and identify the exact network namespace.
4. Compare an application binding `127.0.0.1`, `0.0.0.0`, a specific container IP, `::1`, and `::`, including `IPV6_V6ONLY` considerations.
5. Execute a test sequence **inside container → same Docker network → on host → from remote machine** to locate the unreachable leg.
6. Distinguish **missing listener**, **Docker not publishing/wrong port**, **host-only binding**, **host firewall**, **container network policy**, **DNS**, **TLS**, and **HTTP/application errors**.
7. Diagnose exceptions across **bridge/host/none networks**, Docker Compose, Docker Desktop, rootless Docker, reverse proxies, IPv6, and remote daemons.
8. Write an evidence-backed report, assess security impact, and perform regression tests after an approved change.

## 2. Mental Model: Four Legs of a Connection

Suppose an external client calls `http://192.0.2.10:18080`; Docker runs on host `192.0.2.10`, the container has IP `172.18.0.2`, and the application is expected to listen on TCP/8080:

```text
Client / browser
  198.51.100.20:53000
       |
       | TCP SYN to 192.0.2.10:18080
       v
[1] Docker host / OS network namespace
    host IP 192.0.2.10, published TCP/18080?
    firewall, route, Docker port-forwarding / NAT / proxy
       |
       | forwarded toward 172.18.0.2:8080
       v
[2] Container network namespace (bridge example)
    eth0 172.18.0.2, lo 127.0.0.1
       |
       | packet destination 172.18.0.2:8080
       v
[3] Application socket in container
    LISTEN on 172.18.0.2:8080 or 0.0.0.0:8080?
    LISTEN only on 127.0.0.1:8080 would not match eth0 destination
       |
       v
[4] TLS, HTTP handler, backend, application response
```

From this diagram follow **four independent types of evidence**:

| Leg | Must prove | Cannot be inferred from it |
|---|---|---|
| **Application** | Which local IP and family does TCP/8080 bind? | Whether Docker has published the port |
| **Docker/container** | Which network, IP, and port mapping does the container have? | That a process is actually accepting TCP |
| **Host/path** | Do packets reach host IP:host port? Do NAT/proxy/firewall forward properly? | That TLS and HTTP in the app will succeed |
| **Application** | After TCP handshake, what do TLS/SNI/HTTP route/backend return? | That all external machines can reach the same port |

`docker ps` showing `0.0.0.0:18080->8080/tcp` primarily indicates **Docker is configured to publish the port on the host**, not a health check or proof of an active TCP listener inside the container. Conversely, `LISTEN 0.0.0.0:8080` inside the container **does not prove host port 18080 has been published**.

## 3. Containers Have Separate Network Namespaces: Who Is “localhost”?

### 3.1. Loopback Lives Inside the Current Namespace

For a typical Linux container running in bridge mode, the network namespace has its own `lo` interface and a virtual interface connected to the bridge:

```text
Host namespace                  Container namespace
  lo: 127.0.0.1                   lo: 127.0.0.1
  eth0: 192.0.2.10                eth0: 172.18.0.2
  bridge: 172.18.0.1              default route via 172.18.0.1
            |                         |
            +---------- veth ---------+
```

**`127.0.0.1` inside a container points to that container itself**, not to the Docker host, another container, or a backend. Therefore:

- Inside the container, `curl http://127.0.0.1:8080` may return 200 when the app binds only loopback.
- From the host, `curl http://127.0.0.1:18080` goes through the host-published port and then to **container IP:8080**, not to loopback inside the container.
- From container B, `curl http://127.0.0.1:8080` looks for **B's own service**, not container A's service.
- `host.docker.internal` can act as a helper hostname to reach the host on certain platforms/configs; it does **not** change the meaning of `localhost`.

There is an important exception: a container using `--network host` **shares the host network namespace** on supported platforms; in that case, `127.0.0.1` inside the container process is the host network environment's loopback and `-p` does not apply in the usual way. Do not apply the bridge model to draw conclusions about `host`, `none`, or other network namespace modes.

### 3.2. Container IPs Can Change

`172.18.0.2` in the example is merely an IP assigned to the container on a user-defined bridge. After recreation or network changes, the IP can change; do not hardcode dynamic container IPs into production client URLs. On Docker networks where service discovery applies, containers use **service/container/alias names** to talk to each other, while external clients use DNS/VIP/host publish/reverse proxy as architected.

A single host can have multiple bridge networks, overlay networks, or network namespaces. `docker0` is not always the active bridge: Compose usually creates a **user-defined bridge** `br-...`; rootless/Desktop setups add their own network layers. Record the network mode of **the failing container** rather than assuming defaults.

## 4. Application Bind Address: Where Is the Port Listening?

### 4.1. A TCP Socket Does Not Listen Everywhere Automatically

| Local bind inside **container** | Family | Meaning | When host publishes → container eth0 IP |
|---|---|---|---|
| `127.0.0.1:8080` | IPv4 | Container loopback only | **Usually unreachable** because destination is container IP |
| `0.0.0.0:8080` | IPv4 | Wildcard for suitable local IPv4 addresses | Can accept TCP to container IPv4 if network/policy are right |
| `172.18.0.2:8080` | IPv4 | One specific IPv4 inside container | Accepts on this IP; fragile if container IP changes |
| `[::1]:8080` | IPv6 | Container IPv6 loopback | Not an external IPv6 listener |
| `[::]:8080` | IPv6 | IPv6 wildcard, may be dual-mode depending on socket/platform | Check `IPV6_V6ONLY` and test real IPv4 |
| `[2001:db8:...]:8080` | IPv6 | One specific IPv6 | Requires address present, route, and Docker IPv6 network |

When Docker forwards a host port to `172.18.0.2:8080`, an app bound only to `127.0.0.1:8080` typically **does not match the destination address**; do not modify Docker DNAT when the app only accepts loopback. `0.0.0.0` itself is a **bind wildcard address**, not an IP external users should connect to.

### 4.2. “Running on localhost” Logs Are Not Always Enough

A framework might print a display URL based on environment variables while the actual socket was created on another address. A reverse proxy might listen on `0.0.0.0:80` while the backend app listens on `127.0.0.1:8080` **inside the same container**—which can be completely valid if the internal proxy talks over loopback. Find the **PID/process and port of the process sitting behind host publish**, rather than relying on a single “Listening at” log line.

If an app supports flags like `--host 0.0.0.0`, changing it can let packets reach the container IP, yet **do so only when the design requires it** and auth/TLS/firewall controls have been reviewed. Switching from loopback to wildcard can expose the service to all peers on the Docker network, even without host port publishing.

### 4.3. IPv6 Wildcard Does Not Automatically Accept IPv4

An `AF_INET6` socket bound to `::` can accept IPv4-mapped connections if dual-mode is supported and `IPV6_V6ONLY=0`; if `IPV6_V6ONLY=1`, it accepts only IPv6 on that socket. `ss` showing `tcp6 LISTEN :::8080` **is not enough** to conclude whether the app is IPv6-only or dual-stack. An app may also open separate `AF_INET` and `AF_INET6` sockets; Docker IPv4 and IPv6 publishing can likewise differ.

## 5. Publishing Ports: A Mapping on the **Host**, Not Changing the App Socket

### 5.1. Read the Syntax Accurately

```text
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE ...

Examples:
-p 18080:8080/tcp
-p 127.0.0.1:18080:8080/tcp
-p 192.0.2.10:18080:8080/tcp
-p '[::1]:18080:8080/tcp'  # IPv6 availability depends on Docker setup
```

| Publish config | Host-side listening behavior | Security/operational meaning |
|---|---|---|
| `-p 18080:8080` | Typically binds on suitable host addresses, often displayed as `0.0.0.0:18080` and possibly `[::]:18080` | Can expose service to external networks, depending on IPv6/daemon/firewall |
| `-p 127.0.0.1:18080:8080` | Host IPv4 loopback only in typical configs | Suitable for local reverse proxy/tunnel; do not expect remote clients on host IP |
| `-p 192.0.2.10:18080:8080` | Selects a specific local host IPv4 | Clients must target that host address and have valid route/policy |
| `-p '[::1]:18080:8080/tcp'` | IPv6 loopback when supported by engine/network | Not equivalent to IPv4 loopback |
| No `-p`/`--publish` | No automatic publish mapping | Peers on the same network can still reach the container port if app listens |
| `-P` | Publishes **ports declared via EXPOSE** to random available host ports | Must read actual port via `docker port`; do not assume host port numbers |

**The number before the last colon is `HOST_PORT`**, and the last number is **`CONTAINER_PORT`**. If the app listens on TCP/8080 but config specifies `-p 18080:80`, Docker forwards packets to container port 80—completely different from listener 8080. A mapping can exist without any process serving the target port.

### 5.2. TCP and UDP Are Two Separate Mappings

`-p 18080:8080/tcp` does not publish UDP/8080. If an application uses QUIC/HTTP3 on UDP/443, UDP port bind/publish/policy must be checked separately. A successful `Test-NetConnection` or TCP `curl` does not prove UDP/QUIC is reachable. Do not send random UDP payloads and conclude a port is “closed” simply because the app does not reply; verify with valid protocol probes and logs.

### 5.3. `EXPOSE` and Compose `expose` Are Not `ports`

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
EXPOSE 8080/tcp
CMD ["python3", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

`EXPOSE 8080` in a Dockerfile is **metadata/documentation** about the intended port. It **does not** make Python listen, and **does not** publish the port on the Docker host. `docker run -P` can use `EXPOSE` metadata to publish ports automatically, whereas `docker run -p ...` defines an explicit mapping.

In Compose, `expose: ["8080"]` describes a service/container port; it **does not create a host-published port** like `ports:`. Containers on the same Docker network can reach ports that are not `EXPOSE`d if the app listens and policy permits; `EXPOSE` is not a firewall ACL.


## 6. First Docker Observation Commands: Mapping, Mode, Status

The first step must collect information from **the right Docker daemon and container**. With Docker CLI, “which machine is the host?” matters: `docker context` or `DOCKER_HOST` may point to a daemon **on another machine**, while `127.0.0.1` in the terminal running `curl` is the local machine running the terminal.

### 6.1. First, Pin Down the Right Daemon and Service

```bash
# Read-only; record the active context
docker context show
docker context ls

# List containers and mappings with status
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

# When authorized to inspect the target container/service
docker inspect --format '{{.State.Status}}' web-app
docker inspect --format '{{.HostConfig.NetworkMode}}' web-app
docker inspect --format '{{json .NetworkSettings.Ports}}' web-app
docker inspect --format '{{json .HostConfig.PortBindings}}' web-app
```

`web-app` is a placeholder name. Full `docker inspect` output can expose environment variables/secrets, mount paths, private addresses, and sensitive metadata; prefer **targeted fields** and share only redacted output. `docker context ls` can reveal endpoint names/usernames in logs; do not paste verbatim into public tickets.

Do not treat `State.Status=running` as proof the application is **ready**. A container can be running while the process on port 8080 has not bound yet, is starting slowly, is OOM/throttled, is crash-looping, or is failing health checks. Check `docker ps`/`docker inspect` alongside process logs and listeners.

### 6.2. Distinguish Container Port, Host Port, and Host IP

```bash
docker port web-app
docker port web-app 8080/tcp

# Port/protocol configured for Docker to publish
docker inspect --format '{{json .NetworkSettings.Ports}}' web-app
```

Simulated output:

```text
$ docker port web-app 8080/tcp
127.0.0.1:18080

$ docker ps --format 'table {{.Names}}\t{{.Ports}}'
NAMES     PORTS
web-app   127.0.0.1:18080->8080/tcp
```

This means **host IPv4 loopback 18080** is mapped to **container TCP/8080**. Another machine calling `192.0.2.10:18080` should not be expected to have access/reachability through a loopback mapping. If the app binds only `127.0.0.1:8080` **inside the container**, even host `127.0.0.1:18080` can fail.

### 6.3. Which `docker inspect` Field Answers Which Question?

| Property | Used to check | Limitation |
|---|---|---|
| `.HostConfig.NetworkMode` | Bridge/host/none/container sharing and network mode name | Does not replace observing the actual path |
| `.NetworkSettings.Networks` | Networks the container joins, IP/gateway per network | Container IP can change on recreate |
| `.NetworkSettings.Ports` | Port bindings seen from container runtime | Does not guarantee a process is listening |
| `.HostConfig.PortBindings` | Host IP/port bind intent from container config | Must be checked alongside runtime and host policy |
| `.Config.ExposedPorts` | Declared container port metadata | Does not mean host publish or active listener |
| `.State.Health.Status` | Health check result if configured | Health check may call only loopback, missing publish errors |
| `.State.ExitCode`/`.State.OOMKilled` | Process exit/OOM that may explain port unavailability | Needs logs and timeline to correlate with incident |

If a field is absent or `null`, do not assume failure; structure varies by network mode, engine, and runtime. Rootless Docker and Docker Desktop can also display mappings/paths differently from native Linux Docker Engine.

### 6.4. `docker logs` Is Supporting Evidence, Not a Socket Table

```bash
# Read only recent logs of an authorized container
docker logs --tail 80 --timestamps web-app

# If a health check exists
docker inspect --format '{{json .State.Health}}' web-app
```

A log line `Server started at 127.0.0.1:8080` suggests a loopback bind; `Listening on 0.0.0.0` suggests wildcard, yet you must confirm the **currently running socket** and current PID because the process may have restarted, old logs may belong to a prior deploy, or the logger may print the wrong address.

**Do not run `docker restart` immediately upon seeing 502/connection refused.** Restarting can wipe incident state, change the container IP, drop connections, and make the bug harder to reproduce.

## 7. Checking the Bind Address **Inside** the Container

### 7.1. Prioritize the Socket Table and Exact Port/Process

```bash
# Read-only; tool availability depends on the base image
docker exec web-app sh -c 'ss -lntp || netstat -lntp'

# If ss/netstat are missing, read kernel files in the network namespace
docker exec web-app sh -c 'cat /proc/net/tcp; cat /proc/net/tcp6'

# If the image has curl, test loopback and container IP from the same namespace
docker exec web-app sh -c 'curl -4 -v --connect-timeout 3 http://127.0.0.1:8080/health'
```

**Limitation:** distroless/scratch images often lack `sh`, `ss`, `netstat`, `curl`, `ip`, or `ping`. Do not install packages or copy binaries into production containers just to diagnose. You can inspect sockets using authorized host/namespace tools, app log telemetry, or a dedicated lab debug container under its own procedure; do not treat “`exec: sh not found`” as a network error.

`/proc/net/tcp`/`tcp6` contains raw data: hex-encoded addresses/ports, where state `0A` corresponds to LISTEN in the Linux kernel representation. An entry for `127.0.0.1:8080` may display the IPv4 address in little-endian byte order as `0100007F:1F90`; wildcard may appear as `00000000:1F90`. **Do not** claim you can read process/PID or health status from those numbers alone.

### 7.2. Testing Both Addresses in the Same Namespace

If you have confirmed the container IP is `172.18.0.2` and `curl` exists in the image:

```bash
docker exec web-app sh -c 'curl --noproxy "*" -4 -v --connect-timeout 3 http://127.0.0.1:8080/health'
docker exec web-app sh -c 'curl --noproxy "*" -4 -v --connect-timeout 3 http://172.18.0.2:8080/health'
```

| Container loopback | Container eth0 IP | Evidence-backed hypothesis |
|---|---|---|
| HTTP 200 | Connection refused | App may bind loopback-only; verify `ss` and host/container filter |
| HTTP 200 | HTTP 200 | App may bind wildcard or multiple local IPs/sockets |
| Refused | HTTP 200 | App may bind a specific address or hostname resolves differently |
| Both refused | Process not listening, wrong port, dead process, or active reject |
| Timeout | Timeout | Firewall/route/sidecar policy or wrong measurement point; check SYN |

These two tests **from the same container** distinguish local sockets but do not test host publishing. Nor do they prove the app serves real business logic over HTTP when `/health` is mocked or answered by a sidecar; correlate PID and logs.

### 7.3. Be Careful When a Process Listens on Multiple Addresses

An app might open `127.0.0.1:8080` for an admin API and `0.0.0.0:8000` for user traffic. Host mapping `18080:8080` could be pointing to the **admin port**. Verify the exact host port → container port → process name, rather than changing every listener to wildcard just because an HTTP health check passes.

If a reverse proxy/nginx inside the container listens on `0.0.0.0:80` and upstreams to loopback `127.0.0.1:8080`, a valid mapping normally points to **proxy port 80**, not backend 8080, unless the design intentionally bypasses the proxy (usually unsafe).

## 8. Checking Host-Published Ports and Access Sources

### 8.1. Near-to-Far Test Sequence

Suppose `docker port web-app 8080/tcp` returns `127.0.0.1:18080`:

```bash
# Run on the Docker host itself, not inside the container
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://127.0.0.1:18080/health

# If the mapping genuinely binds a routable host address 192.0.2.10
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://192.0.2.10:18080/health
```

From another machine on the same network, with permission:

```bash
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://192.0.2.10:18080/health
```

**Do not use another machine calling `127.0.0.1:18080` to test the Docker host**: loopback on the client machine is **the client machine**. If the Docker daemon runs remotely, `docker ps` on your laptop controls the remote host; `curl localhost` on your laptop tests your **laptop**, not the daemon host.

### 8.2. Reading TCP Results Separately from HTTP

| What the client receives | Layer likely reached | Differentiating step |
|---|---|---|
| `Connection refused` / RST | Active reject or no listener on an IP:port | Capture who sends RST, mapping, socket, firewall REJECT |
| `Connection timed out`, SYN retransmit | TCP incomplete; drop point not yet located | Client egress, host ingress, firewall/NAT egress, container ingress |
| HTTP `200` | Responder exists along tested path | Verify right app/backend and business behavior |
| HTTP `404`/`401`/`403` | TCP and HTTP responder exist | Path, Host, auth, proxy/WAF |
| HTTP `502`/`504` | Often proxy/upstream error after client reaches proxy | Proxy→backend network and application logs |
| TLS certificate error | TCP reached a TLS endpoint | SNI, cert chain/SAN, trust store, protocol |
| `Could not resolve host` | DNS before TCP | Resolver/hosts/proxy; do not blame Docker publish |

`curl` through an HTTP proxy may connect to the **proxy** instead of the intended target. `--noproxy '*'` is used in examples to force a direct path, yet organizational policy must be followed: **never bypass mandatory security proxies** in real environments; if policy mandates a proxy, record each TCP hop's target and measure additionally from an authorized direct host.

### 8.3. Viewing the Host Socket Table While Knowing Its Limits

```bash
# Linux Docker host: observe LISTEN sockets
sudo ss -lntp

# Read-only rules/config if authorized, do not modify
# Firewall/NAT may be managed by iptables/nftables or another backend
sudo nft list ruleset
```

**Not seeing `LISTEN :18080` in `ss` alone does not prove Docker failed to publish.** Some Linux Docker Engine setups forward using kernel NAT without requiring a **userland TCP listener** on the host. Conversely, seeing `docker-proxy LISTEN` does not prove the inner app is accepting connections. `docker port` and runtime config are evidence of the mapping; packet traces and real connections confirm forwarding.

When Docker uses a userland proxy, rootless forwarding, a Docker Desktop VM, or another daemon/network backend, how the mapping appears in `ss`/`iptables`/`nft` differs. Do not treat a single firewall command as the “source of truth” across all platforms.

## 9. Five-Point Diagnostic Matrix: Finding the First Failing Leg

| Test point | Source | Destination | If OK | If FAIL |
|---|---|---|---|---|
| A | Inside container | `127.0.0.1:8080` | App can accept loopback | Wrong port/process/loopback bind/host policy |
| B | Inside container or authorized peer | `172.18.0.2:8080` | App accepts on container-facing IP | Suspect loopback-only bind or container filter |
| C | Docker host | `127.0.0.1:18080` | Local host publication responds | Mapping/host address/forwarder/protocol |
| D | Docker host | `192.0.2.10:18080` | Publication on this host IP responds | Host IP binding/firewall/routing |
| E | Remote client | `192.0.2.10:18080` | End-to-end OK for that source | Edge firewall/route/security group/ACL |

**This table assumes** host publishing to an IPv4 container IP. With a host-only `127.0.0.1` mapping, results D/E **are not expected to succeed**. With `--network host` or Docker Desktop/rootless, paths differ; adapt the test points to the topology.

Do not repeat the same URL without changing the **source location**. Run appropriate tests at each boundary. When the app sits behind a reverse proxy, repeat the matrix for **front-end→backend** rather than conflating proxy port 80 with app port 8080.


## 10. Docker Compose: `ports`, `expose`, and the Running Config

### 10.1. Compose Example Publishing Only to the Docker Host

```yaml
services:
  web:
    image: example/web:1.0      # Simulated image, do not use directly
    ports:
      - "127.0.0.1:18080:8080"
    expose:
      - "8080"
    networks:
      - app-net

  worker:
    image: example/worker:1.0   # Simulated image
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
```

In this example:

- `web` must listen on **container port 8080** on the targeted address (usually `0.0.0.0:8080` on an IPv4 bridge).
- `127.0.0.1:18080:8080` restricts host publication to the host IPv4 loopback in a standard setup; it **does not** turn the app inside the container into a `127.0.0.1:8080` listener.
- `worker` on the same `app-net` can call `http://web:8080` via Docker DNS and the internal network; it does **not** need `localhost:18080`.
- `expose` declares a port at the service/container level, **does not create a host-published port**, and does not act as a firewall ACL.
- The image and network in the example are purely illustrative; do not deploy this Compose file to production without requirements, authorization, and security design.

### 10.2. Check Runtime Config Instead of Guessing from the Compose File

```bash
# Read-only inside an authorized project
docker compose ps
docker compose port web 8080
docker compose logs --tail 80 --timestamps web

# When you know the actual container corresponding to the service
docker port web-app
docker inspect --format '{{json .NetworkSettings.Ports}}' web-app
```

A recently edited Compose file is not necessarily deployed yet. Port/network changes usually require recreating containers; **do not run `docker compose down`, `up --force-recreate`, or restart** to test without an approved change. With multiple Compose projects, profiles, override files, or identically named services, record the exact project name and actual container ID.

`docker compose config` can print interpolated environment variables and sensitive details; if permitted to view it, avoid pasting the entire output into tickets. `docker compose run` creates a one-off container and **usually does not publish service ports automatically** the way `up` does; comparing the two run modes without noting this difference leads to false conclusions.

### 10.3. Quick Comparison Table

| Component | Which question does it answer? | What it does NOT guarantee |
|---|---|---|
| Dockerfile `EXPOSE 8080` | Image declares intended port | Host is publishing it |
| Compose `expose: ["8080"]` | Service documents container port | Host has a `:8080` listener |
| Compose `ports: ["18080:8080"]` | Host port maps to container port | App binds the right container IP |
| Compose `ports: ["127.0.0.1:18080:8080"]` | Host binds loopback in typical config | Remote LAN has access |
| `docker compose port web 8080` | Runtime published address/port | HTTP health check succeeds |
| `docker compose run web` | One-off test container | Exact replication of `up` port publishing |

## 11. Container-to-Container: Service Name, Container Port, and Shared Network

### 11.1. Path of an Internal Request

```text
worker container -- Docker DNS "web" -> 172.18.0.2:8080 --> web container
                                      (container port)
```

On a standard user-defined bridge, containers on the same network can resolve service/network aliases and connect directly using the **container port**. Calling `web:18080` from `worker` is wrong because 18080 in the example is the host port, not the port where the app is listening. Calling `localhost:18080` from `worker` looks for a listener inside **`worker`**, not `web`.

### 11.2. Probe from a Peer Container

```bash
# Only when worker already has curl and you are authorized to exec
docker exec worker sh -c 'curl --noproxy "*" -v --connect-timeout 3 http://web:8080/health'

# Read-only network metadata; inspect only assigned containers
docker inspect --format '{{json .NetworkSettings.Networks}}' worker
docker inspect --format '{{json .NetworkSettings.Networks}}' web-app
```

If `web` does not resolve, check Docker network membership/aliases and embedded DNS; **do not alter bind immediately**. If it resolves to the right IP yet TCP is refused, check the app port/listener and active REJECT. If it times out, check route/network isolation/firewall/packet trace. `ping` succeeding does not prove TCP/8080 works, nor does `ping` failing prove Docker DNS or TCP is broken.

### 11.3. Security Scope of Host-Only Publication

Publishing `127.0.0.1:18080` on the host **does not automatically prevent** other containers on the same Docker network from reaching `web:8080`. Docker networks provide their own segmentation, yet a port not listed in `EXPOSE` can still accept internal connections if the app listens and policy permits. For admin or sensitive endpoints, apply authentication, segmentation, ACLs, and logging—never rely solely on `EXPOSE`/`ports`.

## 12. Docker Network Modes: Do Not Apply the Bridge Model to Every Container

| Mode | Characteristics | Investigation direction |
|---|---|---|
| **bridge** | Dedicated namespace, container IP, host forwarding for published ports | Compare container bind, IP, host mapping |
| **user-defined bridge** | Dedicated namespace and Docker DNS/aliases within network | Peers call `service_name:container_port` |
| **host** | Shares host network namespace on supported platforms | App binds host IP/loopback directly; `-p` does not apply like bridge NAT |
| **none** | No normal external network, primarily loopback | Do not expect remote host/peer connections |
| **container:ID/NAME** | Two containers share a network namespace | Localhost and port namespace may be shared |
| **macvlan/ipvlan** | Specific L2/L3 addressing/routing | Check topology; do not assume Docker bridge NAT |
| **overlay/swarm** | Multi-host and potentially routing mesh/ingress publish | Distinguish service published port from task listener |

### 12.1. Host Networking and Shared Namespaces

On native Linux, a `--network host` container shares the host network namespace: `127.0.0.1` for the container process is host loopback, and there is no `172.x` container IP traversed via `-p` bridge mapping. Combining `network_mode: host` with Compose `ports` like bridge NAT can be rejected as invalid configuration or lack the expected effect depending on version; adjust your verification model before testing.

With `--network container:other`, two processes can reach each other over `127.0.0.1` **because they share a namespace**, unlike two independent bridge containers. `none` provides no external route like bridge. Never enable host networking just to work around a publish issue, as host mode changes security boundaries and can trigger port collisions.

### 12.2. Swarm, Overlay, and Special Networks

With Swarm ingress/routing mesh, requests to a published service port can be routed to a task on another node; the backend socket may not live on the host receiving the connection. With macvlan/ipvlan, containers have their own physical-network addressing and routing, and the host↔container path can have specific communication constraints. Identify the exact mode via `docker inspect` and environment docs; do not treat `docker0` as the default capture point in every situation.


## 13. Docker Desktop, Rootless, and Remote Daemon: Where Is the Host Address?

### 13.1. Docker Desktop on Windows/macOS

Docker Desktop typically runs Linux containers inside a Linux VM; the host OS provides an appropriate port-forwarding layer. As a result:

- `localhost:18080` on a Windows/macOS host can connect through the published port, yet Linux `docker0`/veth **does not necessarily appear as an interface on the host OS**.
- A container IP like `172.18.0.2` shown in `docker inspect` **is not guaranteed to be directly reachable** from the Windows/macOS host, especially from the LAN.
- Packet captures on the host OS versus inside the Linux VM/container can observe different addresses, NAT/proxies, and hops; record the exact capture point.
- Local host firewalls, Docker Desktop forwarding, and VPN policies can affect host-published ports separately from container Linux filters.

When `curl localhost:18080` works on Windows yet a LAN machine cannot reach `Windows_host_IP:18080`, check **host port bind and Windows firewall/network profile** first, not just the Docker Linux bridge. Distinguish `127.0.0.1` from `::1`, because an IPv6 localhost probe may differ from an IPv4-only mapping.

### 13.2. Rootless Docker

Rootless Docker can use user-space forwarding mechanisms and a network stack different from rootful Linux Docker Engine. `docker port` remains useful for viewing mappings, yet host `ss` and `iptables -t nat` may not show the same artifacts as rootful Docker. Do not conclude “no DNAT rule visible, so port isn't published” when the engine uses rootless forwarding/VM.

When a low (privileged) port fails to bind, the cause may be host permissions/policy or the forwarding backend; inspect startup errors/logs/runtime mappings. Do not elevate daemon-wide privileges or alter sysctl just to test without a security design.

### 13.3. `host.docker.internal` Is Container → Host Direction

On Docker Desktop, `host.docker.internal` typically helps a container reach the host; on native Linux, `host-gateway` or explicit configuration may be needed. It does **not** make `127.0.0.1` inside the container become host loopback. If an app inside a container calls a DB on the host, inspect the DB bind/route/firewall on the **host** rather than applying web service host-publish fixes to the reverse direction.

### 13.4. `docker context` Can Point to Another Machine

```text
Laptop:
  docker context show -> remote-prod
  docker ps -> container status on REMOTE SERVER
  curl http://127.0.0.1:18080 -> tests LAPTOP

Remote server:
  docker port web-app -> 127.0.0.1:18080
  127.0.0.1 on remote server is SERVER loopback, not laptop
```

When testing a remote host loopback port, use an **authorized administrative channel/tunnel** rather than changing the bind to `0.0.0.0` for laptop convenience. Record the daemon/context name in every multi-environment diagnostic report.

## 14. IPv4/IPv6 and Published Host Ports

### 14.1. Do Not Equate `0.0.0.0` with `::`

`docker ps` on some configurations may display:

```text
0.0.0.0:18080->8080/tcp, [::]:18080->8080/tcp
```

That reflects host publication over IPv4 and IPv6 **as reported by Docker configuration**, not proof that the backend app is listening natively on IPv6. Depending on platform, userland proxy, and bridge IPv6 settings, IPv6 clients may be proxied to an IPv4 backend, or the IPv6 path may not work as expected. Test end-to-end **for each address family separately** with the exact source and target.

```bash
# Run where authorized, with right host service and DNS view
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://192.0.2.10:18080/health

# If host truly has global IPv6 and IPv6 is published
curl --noproxy '*' -6 -g -v --connect-timeout 3 \
  'http://[2001:db8:100::10]:18080/health'
```

`2001:db8::/32` is a documentation prefix, not a real routable Internet IPv6 address. Do not treat `curl -4` succeeding as proof IPv6 is healthy. For HTTPS URLs, preserve the proper hostname/SNI/Host and trust store; never pass `-k` to ignore certificates.

### 14.2. An IPv6 Socket Can Be Dual-Mode or v6-Only

Inside a Linux container, `[::]:8080` is the `AF_INET6` wildcard; per-socket `IPV6_V6ONLY` determines whether it accepts IPv4-mapped connections if supported by the platform. If Docker bridge forwarding targets container IPv4 `172.x:8080`, a v6-only app can reject it even though `ss -6` shows LISTEN. Check socket options or **connect via IPv4 directly to the container IP** from an appropriate namespace/peer before changing configuration.

Having IPv6 on the Docker host differs from having an IPv6 address/route inside the container. Network IPv6 config, DNS AAAA, v6 routes, firewalls, and published host IPs must all be distinguished. Host publishing on `::1` does not automatically accept IPv4 `127.0.0.1`.

## 15. Multi-Point Packet Capture: Where Does SYN Disappear?

### 15.1. From TCP Timeout to Evidence-Backed Topology

Suppose client `198.51.100.20` calls Docker host `192.0.2.10:18080`, which Docker forwards to container `172.18.0.2:8080`. If the client repeatedly retransmits SYN, observe:

```text
Client           Host external NIC          Docker bridge/veth       Container
  | SYN :18080  ------>|                         |                    |
  |                    | DNAT/proxy to :8080     |                    |
  |                    |---------- SYN --------->|--- SYN :8080 ----->|
  |                    |                         |  app binds right?  |
  |                    |<--------- SYN-ACK/ RST? |<-------------------|
  |<---- SYN-ACK/RST? --|                         |                    |
```

**A single capture point cannot distinguish all branches.** If the host external NIC does not receive SYN, check client route/ACL/upstream firewall. If the host receives it yet bridge/veth does not see it, check host publish/NAT/firewall/routing. If the container receives SYN and replies RST, check socket/process or active reject. If the TCP handshake completes, move to TLS/HTTP instead of continuing to blame publish.

### 15.2. Scoped Capture Collection

On a Linux host with capture permissions, for example:

```bash
# External NIC of Docker host: client source -> host published port
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and port 18080 and host 198.51.100.20'

# Actual Docker bridge: packet forwarded to container port
# Replace br-xxxxxxxxxxxx with the verified network interface
sudo tcpdump -ni br-xxxxxxxxxxxx -tttt -c 100 \
  'tcp and port 8080'

# If both ICMP and TCP are needed, only within authorized scope
sudo tcpdump -ni eth0 -tttt -c 120 \
  '(tcp and port 18080) or icmp or icmp6'
```

**Do not guess network interfaces**: Compose usually creates `br-...`, Docker Desktop does not expose the bridge directly on the host OS like native Linux, and rootless uses a different forwarding path. `tcpdump -i any` can record **the same packet multiple times** as it traverses multiple interfaces on the same host; do not count duplicate captures as TCP retransmissions. A BPF filter on `host 198.51.100.20` on the container bridge may miss packets whose source address was altered by NAT/source-proxy; adapt filters to the **tuple at each leg** rather than reusing one filter everywhere.

When capturing on a sender host, TSO/GSO can show packets larger than MTU before NIC segmentation; checksum offload can cause Wireshark to flag bad checksums even when valid on the wire. Do not disable production offload just to make PCAPs look cleaner.

### 15.3. Common Packet Matrix

| Observation | Primary hypothesis | Next check |
|---|---|---|
| SYN never reaches Docker host external NIC | Upstream route/firewall/VPN/security group | Client egress and network path |
| SYN reaches host, not seen on container side | Publish/NAT/forwarding/firewall or wrong capture | `docker port`, rules/counters, exact interface |
| SYN reaches container eth0, host/container sends RST | App not listening on that IP:port or active reject | `ss` in namespace, who sent RST |
| SYN reaches container, no SYN-ACK/RST | Container ingress filter, app/network stack, missed capture | Container counters/firewall/stack |
| SYN-ACK leaves container, client never receives | Return path/NAT/stateful filter | Host ingress/egress NAT, reverse route |
| TCP OK, HTTP 502 from reverse proxy | Proxy→backend error, not frontend TCP publish | Proxy upstream logs, backend socket |
| Client reports timeout, host sees HTTP response | Different client path/proxy/capture, app retry | Matching 5-tuple, time, source network |

NAT translation can alter IPs/ports between host and container; **do not use Wireshark's `tcp.stream` index across two PCAPs as a global identifier**. Use original/translated tuples, TCP seq/ack, timestamps, and conntrack/forwarder logs where authorized.

## 16. Host Firewall, Docker NAT, and Port-Exposure Risks

### 16.1. A Published Port Is a Security Boundary

`-p 18080:8080` does more than “tag a container port”; it can allow the service to accept connections from the host's network interfaces. If the app lacks authentication, TLS, rate limiting, or proper firewall rules, opening a host port to LAN/WAN can expose an administrative service.

Distinguish **app bind address** from **host publish address**:

| App bind | Host publish | Expected access control |
|---|---|---|
| `0.0.0.0:8080` inside container | `127.0.0.1:18080` | Host-local publish, though peers on the Docker network may still reach the app |
| `0.0.0.0:8080` | `0.0.0.0:18080` | Potentially serves multiple host interfaces; requires firewall/ACL |
| `127.0.0.1:8080` | `0.0.0.0:18080` | Broad mapping, yet app is container-loopback-only so it usually fails |
| `0.0.0.0:8080` | Not published | Peers on the same network can reach it; external access via host port is not created |

Host-published loopback is a useful limiting layer, yet **does not replace authentication/authorization and network segmentation**. Historically, certain Docker networking versions/L2 conditions behaved differently from expectations; always test access from unauthorized sources when security is required.

### 16.2. Docker Can Process Traffic via FORWARD Instead of INPUT

On Linux Engine in bridge mode, Docker can set up its own NAT/forwarding rules; packets arriving at a host port after DNAT are processed via **FORWARD** rather than pure **INPUT** firewall rules. Thus, a firewall tool like UFW showing only INPUT allow/deny **is not sufficient proof** that a published Docker port is blocked or allowed. Inspect the **effective policy at the right hook, zone, pre/post-NAT tuple, and network backend**.

```bash
# Read-only when authorized; output may reveal topology/rules
sudo nft list ruleset

# On hosts using a suitable iptables backend, read-only
sudo iptables -t nat -S
sudo iptables -S
```

On engines using the iptables backend, the `DOCKER-USER` chain is often used in policy design for forwarded traffic; engines with an nftables backend or rootless/Desktop use different mechanisms. **Do not** manually insert rules into `DOCKER-USER`, change firewall default policies, disable Docker iptables management, or delete conntrack entries without owner/policy/rollback.

### 16.3. Security Groups, ACLs, and Private Endpoints

Even when host publish uses `0.0.0.0` and the app binds wildcard, external machines may fail to connect due to **cloud security groups, VPC ACLs, WAN router port forwarding, firewalls, split VPN routes, or blocked sources**. When remote E times out while host C/D succeed, check the E→host leg rather than changing a working app bind.

If a host has multiple public/private IPs, `-p HOST_IP:...` must bind an address **owned by the host and supported by the engine**; an address existing only on an upstream NAT/load balancer cannot necessarily be bound on the host. Never pass a CDN IP to `-p` trying to “make the app public.”

## 17. Once TCP Is Up: Distinguishing TLS, HTTP, and Reverse Proxy

### 17.1. Port Forwarding Only Delivers Requests to the TCP Endpoint

A simple `curl -v http://127.0.0.1:18080` succeeding can prove the port mapping and an HTTP responder for that test; it does not prove an HTTPS URL with a real hostname is valid. Common failures:

| Result once TCP succeeds | Likelihood | Next evidence |
|---|---|---|
| TLS `wrong version number` | Using HTTPS against an HTTP port or vice versa | Protocol port, proxy/TLS terminator config |
| TLS cert hostname mismatch | Wrong URL/IP/SNI/cert | SNI, SAN/chain, FQDN, TLS terminator |
| HTTP 404 | Right port, wrong route/Host | HTTP Host/path, app routing logs |
| HTTP 401/403 | Auth/WAF/ACL from app/proxy | User identity, source IP, policy logs |
| HTTP 502/504 | Proxy received request but upstream failed to respond properly | Proxy→backend DNS/TCP/TLS/timeout |
| HTTP 301/302 | Redirect to another hostname/port | Location, DNS/port of new URL |
| HTTP 200 only on `/health` | Health responder OK | Test real business endpoints |

### 17.2. Preserving FQDN/SNI When Pinning an IP

```bash
# Assuming authorized HTTPS host, Docker host IP 192.0.2.10
# --resolve keeps the hostname for SNI/verification/Host while forcing IP
curl --noproxy '*' -v --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:192.0.2.10 \
  https://app.lab.test/health
```

Do not use `curl -k`/`--insecure` to treat a certificate error as “Docker networking fixed.” If requests traverse a reverse proxy, the client connects only to the proxy frontend; the proxy opens a **second TCP connection to the backend**. A backend app bound only to loopback in a separate container can cause proxy→backend to be refused even when frontend TLS is OK.

### 17.3. Health Checks Inside the Container Do Not Prove Host Publication

Docker health checks are often configured to call `localhost:8080` inside the container. If the app binds only loopback, the health check reports **healthy**, yet host publishing still fails. Conversely, host publishing may work while the health check fails due to a wrong path/credentials, causing a load balancer to drop the backend. Read `.State.Health` alongside the actual check source address, TCP listener, and HTTP route.

## 18. Sequential Decision Procedure When a Container “Runs but Cannot Be Reached”

1. **Confirm topology/right daemon:** Docker context, Engine/Desktop/rootless, network mode, Compose project, container name/ID.
2. **Confirm client endpoint:** FQDN/IP, source, HTTP/HTTPS, IPv4/IPv6, port, proxy/VPN, TCP vs. HTTP error.
3. **Verify container state:** `docker ps`, health, logs, restart/OOM history; do not equate running with ready.
4. **Read runtime publish:** `docker port` and inspect: is `HOST_IP:HOST_PORT→CONTAINER_PORT/PROTO` present?
5. **Read process bind:** inside the **exact namespace**, does the app listen on `127.0.0.1`, `0.0.0.0`, `::`, or which container IP/port?
6. **A/B test inside container:** loopback and container-facing IP to verify the actual socket.
7. **Test peer on same network:** `service_name:container_port`; separate Docker DNS/network membership from host publication.
8. **Test on host:** exact host IP/host port, both localhost and routable IP **per intended mapping**.
9. **Test remote client:** TCP SYN/captures at host ingress, Docker forwarding, container ingress, and return path.
10. **If TCP is good:** check TLS, SNI, HTTP Host/path, proxy→backend, and the real application.
11. **Collect evidence/security review:** confirm failing leg; would changing bind/publication create unauthorized exposure?
12. **Apply only approved changes:** application listen address, Compose ports, reverse proxy, firewall/route per root cause, with rollback.
13. **Post-check:** re-test local/remote clients, container peers, IPv4/v6, previously working paths, unauthorized sources, and business flows.

**The diagnostic order** can be adapted per mode: host networking skips container IP/host DNAT; Desktop adds host OS→VM; Swarm adds routing mesh/tasks. Always keep the two questions independent: **where does the app bind** and **where does Docker publish**.


## 19. Diagnostic Flowchart: Port Published Yet Service Unreachable

```mermaid
flowchart TD
    A["Client cannot reach service container"] --> B["Confirm daemon, mode, FQDN/IP, source, protocol/port"]
    B --> C{"Bridge network mode or another mode?"}
    C -->|"Host/none/macvlan/overlay"| D["Use topology and publish path of that mode"]
    C -->|"Bridge"| E["docker port + inspect: HOST_IP:HOST_PORT to CONTAINER_PORT"]
    E --> F{"Mapping matches requirement?"}
    F -->|"No"| G["Missing/wrong publish or host IP:port/protocol"]
    F -->|"Yes"| H["Read listener inside container namespace"]
    H --> I{"App accepts container-facing IP:port?"}
    I -->|"No"| J["Wrong bind: loopback, IP/port, AF_INET6 v6only, app not ready"]
    I -->|"Yes"| K["Test host localhost and routable host IP per mapping"]
    K --> L{"Host test works?"}
    L -->|"No"| M["Capture host ingress -> Docker bridge, check NAT/proxy/firewall"]
    L -->|"Yes"| N{"Remote client works?"}
    N -->|"No"| O["Host loopback bind, external ACL/route/security group"]
    N -->|"Yes"| P{"TCP succeeds but app fails?"}
    P -->|"Yes"| Q["TLS/SNI/HTTP/redirect/proxy upstream/backend"]
    P -->|"No"| R["Record end-to-end test and verify access control"]
    D --> S["Report leg-by-leg conclusion with evidence"]
    G --> S
    J --> S
    M --> S
    O --> S
    Q --> S
    R --> S
    S --> T["Approved change -> post-check localhost, peers, remote, and security"]
```

**This diagram is a question sequence, not an automated remediation engine.** If network mode is `--network host`, skip `-p`/bridge DNAT steps; if Docker Desktop uses a VM, add the host OS→VM point; if clients connect via a reverse proxy, diagnose both proxy frontend and proxy→app backend. On failure, record **where the request was last observed**, rather than rushing to say “Docker NAT broken.”

## 20. Isolated Lab: Proving Loopback Bind Differs from Host Publish

This lab **requires no edits to real files**, though the illustrative `docker run` commands will create containers and pull an image if not cached. Run only in a dedicated Docker lab with an unused port 18080, proper authorization, and no connection to sensitive networks. Do not run on production just to verify concepts.

### 20.1. Test A: Application Listens Only on Internal Loopback

```bash
# Lab terminal: Python HTTP server binding ONLY loopback INSIDE the container
docker run --rm --name bind-loopback-lab \
  -p 127.0.0.1:18080:8000/tcp \
  python:3.12-alpine \
  python3 -m http.server 8000 --bind 127.0.0.1
```

In another terminal on the **same Docker host**, while the lab server is running:

```bash
# Test from host via published port: usually fails because app binds only container lo
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://127.0.0.1:18080/

# Container already has Python; use Python itself to test loopback
docker exec bind-loopback-lab python3 -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/").status)'

# Check publish config and runtime port
docker port bind-loopback-lab
```

**Expected behavior on typical Linux Docker bridge:** Python locally inside the container returns HTTP 200; Docker host port 18080 may be published yet **cannot reach the app** because DNAT/proxy forwards to container-facing IP:8000 while Python listens only on `127.0.0.1:8000`. Depending on Docker Desktop/proxy/OS, the host error may be refused, reset, or timeout; inspect the actual connection behavior rather than expecting one exact error string.

**Do not** switch production apps to wildcard solely because of lab results. This lab isolates the bind variable from port publishing.

### 20.2. Test B: Keep Publish, Change **Only** the App Bind

Stop lab container A with Ctrl+C in the terminal holding the process, then run:

```bash
docker run --rm --name bind-wildcard-lab \
  -p 127.0.0.1:18080:8000/tcp \
  python:3.12-alpine \
  python3 -m http.server 8000 --bind 0.0.0.0
```

Test from the Docker host:

```bash
curl --noproxy '*' -4 -v --connect-timeout 3 \
  http://127.0.0.1:18080/
```

If the lab system supports normal mapping, the result is now HTTP 200. **The only variable changed was app bind `127.0.0.1` → `0.0.0.0`**, while host publication stayed loopback. Both layers have distinct roles: app wildcard lets packets arrive at the container IP, while host loopback still restricts where Docker accepts connections on the host side.

### 20.3. Test C: Change Host Publication with Permission

If you need to demonstrate the difference from a peer machine on an **isolated lab network**, you can pick an internal lab host IP and publish to that exact host IP; the owner must confirm the port may be opened. Test from **another machine** to the host IP, not to `127.0.0.1`. Compared to Test B, app bind does not change. When finished, stop the lab process; because `--rm` is used, the lab container removes itself upon exit. Never use `-p 0.0.0.0:...` on a real host for “easy testing from a phone.”

### 20.4. Minimal Lab Result Summary

| Trial | App bind | Host publish | Container loopback | Host localhost | Remote per design |
|---|---|---|---|---|---|
| A | `127.0.0.1:8000` | `127.0.0.1:18080→8000` | 200 | Usually unreachable | Not expected |
| B | `0.0.0.0:8000` | `127.0.0.1:18080→8000` | 200 | 200 | Not expected |
| C (authorized) | `0.0.0.0:8000` | `HOST_IP:18080→8000` | 200 | Depends on host bind | Per ACL/route |

The table results are **model expectations**, not executed outputs. If they differ, record Docker Engine/Desktop/rootless, network mode, firewall, and actual capture; do not change multiple variables at once.

## 21. Case Study A — App Listens on Container Loopback, Docker Publishes Host Wildcard

**Simulated context:** A Node.js API sets `HOST=127.0.0.1`, `PORT=8080`. Compose deployment maps `18080:8080`. Inside the container the HTTP health check passes, yet host curl is refused.

### 21.1. Cross-Check

```text
docker port api 8080/tcp:
  0.0.0.0:18080

Container socket:
  LISTEN 127.0.0.1:8080, PID=node
  No LISTEN 0.0.0.0:8080 / 172.18.0.2:8080

Container curl 127.0.0.1:8080/health: HTTP 200
Container curl 172.18.0.2:8080/health: ECONNREFUSED
Host curl 127.0.0.1:18080/health: connection refused/reset
```

**Decisive evidence:** the application binds only container namespace loopback, failing to accept packets destined for the container IP after Docker forwarding. A valid `docker port` does not overcome a wrong bind address. This is a **socket bind layer** error, not merely “port not open on host.”

### 21.2. Remediation and Security

If the API is intended to serve peers over the Docker network, the owner updates the **app listen address** to IPv4 wildcard `0.0.0.0` or the designed address, updates health/readiness checks, and deploys via an approved change. However, host wildcard mapping `18080:8080` may be **exposing the API externally**. If only an internal reverse proxy needs access, prefer host-published loopback or service-name connectivity inside the Docker network, along with auth/TLS/policy.

**Post-check:** container IP:8080 works; host published port works on allowed IPs; unauthorized sources remain blocked; real API login/HTTP calls return expected results. Never widen Docker publish just to fix a misbound listener.

## 22. Case Study B — Dockerfile Has EXPOSE, Container Runs, Yet Host Does Not Publish

**Simulated context:** Dockerfile contains `EXPOSE 8080`, app listens on `0.0.0.0:8080`. A user expects `http://docker-host:8080` to work, yet `docker ps` shows only `8080/tcp` without `HOST_PORT->8080`.

```text
Inside web-app:
  ss: 0.0.0.0:8080 LISTEN
  curl 127.0.0.1:8080 -> HTTP 200

Docker runtime:
  EXPOSE metadata: 8080/tcp
  docker port web-app: no host binding for 8080
  docker ps Ports: 8080/tcp (no host mapping)

Peer on same app network:
  curl http://web-app:8080 -> HTTP 200
Host curl 127.0.0.1:8080 -> no Docker publication; may be refused
```

**Conclusion:** the app listens properly inside the container, yet **the host port has not been published by Docker**. `EXPOSE` creates no host mapping and acts as no ACL.

**Conditional remediation:** if host/remote access is required, the owner defines `ports` with an approved **host address/host port/protocol** and deploys; if only internal peers need it, **publishing may not be desirable at all**. Post-check host and network peers per architecture. Avoid opening `-p 8080:8080` freely in production for “convenience.”

## 23. Case Study C — Wrong Container Port Mapped

**Simulated context:** the app actually listens on TCP/8080; Compose maps `18080:80` copied from an earlier nginx image when switching to the new app.

| Check point | Simulated value |
|---|---|
| `docker port` | `0.0.0.0:18080->80/tcp` |
| Process socket | `0.0.0.0:8080 LISTEN`, no TCP/80 |
| Container curl `:8080` | HTTP 200 |
| Container curl `:80` | Connection refused |
| Host curl `:18080` | Refused/reset because Docker forwards to :80 |

**Conclusion:** not a missing publish, but **the host port is mapped to the wrong container port**. Verify the pair of numbers before/after the colon in `ports`/`-p` and document the intended endpoint with the owner.

If an nginx reverse proxy is supposed to listen on port 80 inside the same container, verify whether nginx is running rather than rushing to change the mapping to app port 8080 and **accidentally bypassing the TLS/auth proxy**. Re-verify security routing, health checks, and access sources after changes.

## 24. Case Study D — Host Published on Loopback Only, Remote Client Times Out

**Simulated context:** app listens on `0.0.0.0:8080` inside container, Docker `-p 127.0.0.1:18080:8080`. Host `curl localhost` is OK, yet a LAN machine calling host IP `192.0.2.10:18080` fails to connect.

```text
docker port:
  127.0.0.1:18080 -> 8080/tcp

Container IP:8080 -> HTTP 200
Docker host 127.0.0.1:18080 -> HTTP 200
LAN client 192.0.2.10:18080 -> fail
```

**This may be completely by design**: host bind is loopback-only. Do not claim remote failure proves Docker is broken when the config intentionally restricts local access. Before changing the host binding, confirm **which networks are authorized**, TLS/auth, and firewall rules; use an authorized reverse proxy/SSH tunnel where appropriate.

**Post-check must include negative controls:** after any approved change, verify authorized clients succeed and unauthorized clients remain blocked. Do not treat `curl localhost` as a complete security check.


## 25. Case Study E — Container B Calls `localhost` Instead of A's Service Name

**Simulated context:** Compose has two services `api` and `worker` on the same network. API listens on `0.0.0.0:8080` in container A, host publishes `127.0.0.1:18080`; browser on host reaches API, yet worker logs continuously show `ECONNREFUSED 127.0.0.1:8080`.

```text
Inside api:
  0.0.0.0:8080 LISTEN
Docker host:
  127.0.0.1:18080 -> api:8080
Inside worker:
  GET http://127.0.0.1:8080 -> connection refused
  GET http://api:8080       -> HTTP 200
```

**Root cause:** `worker` is calling **its own loopback**. It is neither the Docker host nor the `api` container. If the app config in `worker` points to `http://localhost:8080`, changing host publishing on API will not fix a request sent to the wrong place.

**Fix per design:** configure the internal client to call `http://api:8080` or a valid service alias on the same network; if HTTPS via proxy is required, call the corresponding **proxy service** instead of bypassing auth/TLS. Post-check Docker DNS, container network membership, hostname/port, API responses, and other user flows. Never attach all containers to one network just to “fix DNS” when segmentation is mandated.

## 26. Case Study F — Reverse Proxy Returns 502 Even Though Published Frontend Port Works

**Simulated context:** Nginx or a reverse proxy listens on `0.0.0.0:80` in container `gateway`, Docker host publishes `18080:80`. The backend API lives in **another container** and listens only on `127.0.0.1:8080`. Client hits the published port and receives **HTTP 502**.

### 26.1. Path and Facts

```text
Client -> host:18080 -> gateway-container:80
  TCP: established
  HTTP: 502 Bad Gateway (gateway generated)

Gateway upstream config:
  http://api:8080

api-container:
  LISTEN 127.0.0.1:8080 only
  curl http://127.0.0.1:8080 -> 200 inside api
  curl http://api:8080 -> refused from gateway
```

Gateway accepted TCP and generated HTTP 502: **frontend publication is working** in this test. The failing leg is **gateway→api**, where the loopback-only API rejects connections arriving at the container IP from another namespace.

### 26.2. Owner-Driven Action

If architecture permits the gateway peer to call API directly, the backend owner configures listening on the container-facing address on port 8080 while keeping access restrictions via Docker network/ACL and auth. If API is intentionally loopback-only, design a **same-namespace sidecar or appropriate internal proxy**, rather than blindly switching to wildcard for all sources. Post-check HTTP 200 via gateway, upstream health, TLS/SNI, backend auth, and service isolation.

**Do not do:** changing `-p 18080:8080` on gateway to bypass Nginx, as that can skip TLS, authentication, auditing, or rate limits.

## 27. Case Study G — Docker Desktop Host OK, LAN Cannot Reach Due to Host Firewall

**Simulated context:** A developer's Docker Desktop on Windows runs a web container listening on `0.0.0.0:8080`; `docker ps` reports host publication `0.0.0.0:18080->8080/tcp`. Windows terminal `curl.exe http://127.0.0.1:18080` receives 200; a lab machine on the same LAN calling `Windows_IP:18080` times out.

| Check point | Simulated result |
|---|---|
| Docker Desktop container status | Running, app healthy |
| Windows host localhost:18080 | HTTP 200 |
| Windows host routable IPv4 | Test per policy to confirm |
| LAN machine → Windows IP:18080 | SYN retransmissions, timeout |
| Windows Defender Firewall profile | Inbound rule blocks forwarding port/app on current network profile |
| Container bind | `0.0.0.0:8080`, no app error |

**Conditional conclusion:** if host ingress capture receives SYN and host firewall logs a drop on that exact flow, the fault lies in **host OS inbound policy**, not the Docker container listener or Dockerfile `EXPOSE`. On Desktop, the VM/forwarder layer can also have an effect; verify the exact network and collect logs/packets before blaming the firewall.

If LAN access is **not permitted**, the timeout is expected behavior. Do not turn off Windows Firewall or open all inbound ports just to pass a lab. Where policy permits, only the owner adjusts the rule for the specific source/port/profile with rollback.

## 28. Case Study H — App Is AF_INET6 v6-Only, Host Publishes IPv4

**Simulated context:** the application uses socket `[::]:8080` with `IPV6_V6ONLY=1`, while Docker bridge forwards only IPv4 TCP to `172.18.0.2:8080`. Docker host has `-p 127.0.0.1:18080:8080/tcp`.

```text
Container:
  ss -6: [::]:8080 LISTEN
  ss -4: no 0.0.0.0:8080
  socket IPV6_V6ONLY=1

Test in container:
  http://[::1]:8080       -> HTTP 200
  http://172.18.0.2:8080 -> connection refused

Docker publish:
  127.0.0.1:18080 -> container IPv4:8080
  Host curl IPv4 loopback:18080 -> fail
```

Conclusion: **having an IPv6 listener does not mean the IPv4 backend port is active**. Some runtimes support dual-mode `AF_INET6` if `IPV6_V6ONLY=0`, or the app can open a separate `AF_INET` socket; which option to choose depends on requirements, platform, and security. Test both address families at the exact boundary.

Do not assume native Docker IPv6 publication solely from `[::]` in output. Docker proxy may translate between host IPv6 and backend IPv4 depending on the environment, which still does not mean the app inside the container has a native IPv6 listener.

## 29. Case Study I — Laptop Docker CLI Controls a Remote Daemon

**Simulated context:** on a laptop, `docker context show` returns `remote-prod`, and `docker ps` shows `web-app` with `127.0.0.1:18080->8080/tcp`. The engineer runs `curl 127.0.0.1:18080` on the laptop, gets refused, and declares the remote app dead.

**What happened:** `docker ps` describes the **remote server**, while `curl` hits the **laptop**. The two commands target two different network namespaces/machines. To test remote host loopback, execute the probe on the remote host or through an authorized administrative tunnel. Do not change the Docker mapping to `0.0.0.0` just because you tested from the wrong machine.

**Post-check:** record Docker context/daemon hostname, management path, and execution location for every command in the ticket; distinguish laptop, Docker host, Desktop VM, container IP, and real client. Every report needs an **execution location** column.

## 30. Case Study J — Host Networking, Yet Runbook Still Looks for `-p`

**Simulated context:** a container uses `--network host` on native Linux. An engineer sees no binding in `docker port` and reports “port not published,” while the app is actually listening on `0.0.0.0:8080` in the host network namespace.

```text
docker inspect .HostConfig.NetworkMode -> host
docker port -> no bridge-style published port
host ss -lntp -> 0.0.0.0:8080 LISTEN
host curl localhost:8080 -> HTTP 200
remote curl HOST_IP:8080 -> depends on firewall/route
```

In host mode, **there is no bridge-style Docker `-p` mapping**. The app's bind address is directly in the host network namespace. If remote access fails, inspect host IP/firewall/routing and service exposure rather than adding `-p 18080:8080` as if Docker were performing DNAT.

Note that Docker Desktop host networking support/limits depend on version/settings; do not assume identical native Linux behavior on every Desktop setup.

## 31. Common False Conclusions to Avoid

1. **“`docker ps` shows `-p`, so the app is definitely listening.”** A mapping does not guarantee a process/socket or readiness.
2. **“App binds `127.0.0.1` inside container; publishing `0.0.0.0` on host is enough.”** Docker usually forwards to the container-facing IP, not container loopback.
3. **“`localhost` is always the Docker host.”** Localhost depends on the current machine and network namespace.
4. **“`EXPOSE` creates a host port.”** Metadata only; `-P` can use it to auto-publish.
5. **“Compose `expose` is the same as `ports`.”** It is not.
6. **“Container peers must connect via the host port.”** Same-network peers normally use service name and **container port**, not host port.
7. **“`docker port` showing a mapping means host `ss` must show LISTEN.”** Kernel NAT may not create a userland listener.
8. **“Not seeing `docker0` on Docker Desktop means containers have no network.”** A separate Linux VM/network layer is used.
9. **“`172.x` in `docker inspect` is definitely reachable from any LAN client.”** Docker bridge IPs are usually private/not remotely routable by default.
10. **“Publishing `127.0.0.1` blocks all container peers from reaching the app.”** Peers can still reach the container IP/port over the Docker network.
11. **“`0.0.0.0` inside container and host are the same address.”** They are wildcards in **two different namespaces**.
12. **“Blocking inbound host `INPUT` guarantees blocking Docker published ports.”** Forwarded traffic may traverse separate DNAT/`FORWARD` hooks.
13. **“A UFW rule saying deny means the Docker port is definitely blocked.”** Verify the effective policy in practice.
14. **“IPv6 `[::]` definitely accepts IPv4.”** Check `IPV6_V6ONLY`/dual-mode socket settings.
15. **“TCP/443 succeeding means QUIC/UDP443 is also open.”** Those are two separate protocol mappings/listeners.
16. **“HTTP 502 from proxy means host port isn't published.”** The HTTP responder received the request; inspect upstream.
17. **“Container `healthy` means external clients can reach it.”** Health checks often test localhost/internal paths.
18. **“`docker compose run` tests the same thing as `up`.”** One-off service ports may not be published.
19. **“A host-mode container has `-p` like bridge.”** Host networking does not use bridge-style Docker NAT publication.
20. **“Remote daemon shares localhost with the laptop.”** Docker context picks the daemon; `curl localhost` tests the machine running `curl`.
21. **“Opening `0.0.0.0` is always a good fix.”** It can expose admin endpoints and bypass proxy/WAF.
22. **“`curl -k` succeeding means Docker TLS is fixed.”** It skips certificate validation and proves no security.
23. **“No TCP SYN-ACK means the container app isn't listening.”** SYN may never have reached the container due to upstream firewall/routing.
24. **“Packet absent in `-i any` capture means dropped by firewall.”** Filters, mirroring, offload, or another namespace can explain absence.
25. **“Restarting all containers is the fastest way to diagnose.”** It destroys evidence and can cause multi-service outages.

**Common thread:** saying “the container is running but the port isn't open” often conflates **at least three distinct addresses**—container loopback, container-facing IP, and published host IP. Pinpointing the fault requires recording **source location, destination IP, and port at every leg**.


## 32. Twenty Practice Exercises with Answers

**Exercise 1.** Web container listens on `127.0.0.1:8080`, Docker publishes `0.0.0.0:18080->8080/tcp`. Container localhost returns HTTP 200 yet host port is refused. What should you check first?

*Answer:* Check the app socket/`ss` on the **container-facing IP**: Docker bridge normally forwards to container IP:8080, not container loopback. Loopback-only bind is likely the fault. Do not blame Docker NAT solely from the mapping.

**Exercise 2.** Explain the three numbers in `-p 192.0.2.10:18080:8080/tcp`.

*Answer:* `192.0.2.10` is the **host bind IP**; `18080` is the **host port**; `8080` is the **container port**; `tcp` is the protocol. The app must listen on the container port at a matching address; host IP and firewall must allow authorized sources.

**Exercise 3.** Dockerfile has `EXPOSE 8080`, app listens wildcard, yet `docker port` outputs nothing. Is the application definitely broken?

*Answer:* No. `EXPOSE` does not auto-publish to the host; the app may serve peers inside the Docker network. If host publication is required, add explicit `ports`/`-p` or `-P` per design.

**Exercise 4.** Service A on a user-defined bridge listens on `0.0.0.0:8080`. Service B on the same network calls `http://localhost:8080` and fails. What URL is likely right?

*Answer:* Use A's **service name/network alias**, e.g. `http://api:8080`, provided Docker DNS and policy are right. `localhost` inside B is B itself.

**Exercise 5.** `docker ps` shows `127.0.0.1:18080->8080/tcp`. Another laptop on the LAN calling `192.0.2.10:18080` times out; calling localhost directly on the Docker host is OK. Could this be intentional design?

*Answer:* Yes. Host-published IPv4 loopback is designed to restrict access to the host. Do not switch to `0.0.0.0` before confirming remote access authorization, TLS/auth, firewall, and product requirements.

**Exercise 6.** Why can't the `docker ps` Ports column serve as a health check?

*Answer:* It displays configured mappings, not whether the app is listening, ready, accepting TCP, or serving valid TLS/HTTP routes. You need the socket table and real connection probes from the right source.

**Exercise 7.** A Compose container binds `0.0.0.0:8080`, declares `expose: ["8080"]`, and has no `ports`. A worker on the same network reaches it, while the host cannot. Is this a bug?

*Answer:* Not necessarily. `expose` does not publish ports to the host. If an internal-only service is intended, this is proper behavior; do not open host ports unnecessarily.

**Exercise 8.** `ss -lntp` on the Docker host does not show TCP/18080 while `docker port` reports the mapping. Does that prove the mapping isn't working?

*Answer:* No. Linux Docker Engine can forward via kernel DNAT without a userland listener on the host. Test the connection and inspect the Docker NAT/forwarding path using capture/runtime mappings.

**Exercise 9.** App listens on `0.0.0.0:8080` inside the container, mapping is `18080:80`. What is the first leg to check?

*Answer:* Is anything listening on container port 80? `-p` forwards to **80**, not 8080. Check app config/process and the role of any reverse proxy before changing the mapping.

**Exercise 10.** Running Docker Desktop on Windows, `docker inspect` shows container IP `172.18.0.2`, yet the Windows host does not route directly to that IP. Can you conclude the container lacks networking?

*Answer:* No. The container IP lives inside the Linux VM/network layer; the **published host port** is the expected access interface. Check Desktop forwarding, Windows firewall, host bind, and container listener.

**Exercise 11.** With `--network host` on native Linux, why does `docker port` usually show no bindings?

*Answer:* The process shares the host network namespace; the app binds host addresses/ports directly without bridge `-p` NAT. Check host `ss`, route/firewall, and the actual app listener.

**Exercise 12.** An HTTP request returns `502 Bad Gateway` from a published nginx container. Is saying “Docker host port isn't open” accurate?

*Answer:* Inaccurate for a flow that returned HTTP 502: the frontend already accepted the request. Check **proxy→backend TCP/route/bind port**, upstream logs, and health, rather than bypassing the proxy.

**Exercise 13.** App listens only on `[::]:8080` with `IPV6_V6ONLY=1`. Docker IPv4 bridge forwards to `172.18.0.2:8080`. Is IPv4 TCP/8080 guaranteed to work?

*Answer:* No. A v6-only IPv6 socket does not accept IPv4-mapped connections; an `AF_INET` socket or supported dual-mode configuration is needed per design. Test per-family connections and publication separately.

**Exercise 14.** From container A, calling `127.0.0.1:3306` fails to reach a database running on the Docker host. Can this be fixed by publishing a port on A?

*Answer:* Not necessarily. This is **container→host**; `127.0.0.1` is A itself. Determine the DB host address, `host.docker.internal`/`host-gateway` if supported by the environment, and DB/firewall permissions rather than needlessly altering host publishing on A.

**Exercise 15.** `docker context show` returns remote; `curl localhost:18080` on the laptop fails. Have you tested the remote Docker host?

*Answer:* No. `docker` CLI controls the remote daemon, while `curl localhost` tests the laptop. You must run the probe on the actual remote host or via an authorized management tunnel.

**Exercise 16.** An external client hits SYN timeout; the Docker host external NIC **never receives SYN**. Should you check app bind first or network path?

*Answer:* Network path **client→host** first: source route, DNS/IP, cloud security group, WAN firewall, VPN, packet captures. There is no evidence the container was ever reached.

**Exercise 17.** Host ingress receives SYN to TCP/18080; bridge capture sees SYN to `172.18.0.2:8080`; container egress sends RST. Is the root cause definitely app bind?

*Answer:* Not necessarily; there may be no listener on that IP:port, or a host/container firewall REJECT, or the process isn't ready yet. Check the socket table/PID, **who generated the RST**, and logs to narrow it down.

**Exercise 18.** Why must TCP and UDP be specified separately in `-p`?

*Answer:* `18080:8080/tcp` maps TCP only. A QUIC UDP app needs a UDP port listener/publish and protocol-valid probe; TCP connect/HTTP2 success does not prove HTTP3/UDP works.

**Exercise 19.** An app passes local HTTP health checks, yet HTTPS via its public FQDN reports certificate hostname mismatch. Is that caused by Docker NAT?

*Answer:* TLS certificate/SNI/hostname verification is the primary investigation path because TCP already reached a TLS endpoint. Keep the FQDN with `curl --resolve` when pinning an IP, and never use `-k` to treat the issue as solved.

**Exercise 20.** Why shouldn't you use `-p 0.0.0.0:18080:8080` for every remote access error?

*Answer:* It can expose a service intended only for localhost or an internal Docker network to the LAN/WAN, bypass proxies/auth/WAF, or violate security zones. Only modify with authorization and clear requirements, then test both allowed and disallowed sources with rollback.

### 32.1. Synthesis Exercise: Deciding the Failing Leg

An `api` service runs in a bridge container, and `docker port` reports `127.0.0.1:18080->8080/tcp`. Simulated test results:

| Probe | Result |
|---|---|
| Container `127.0.0.1:8080` | HTTP 200 |
| Container `172.18.0.2:8080` | Connection refused |
| Host `127.0.0.1:18080` | Connection refused |
| Host `192.0.2.10:18080` | Not published on this address |
| LAN client `192.0.2.10:18080` | Timeout per policy |

**Choose the next measurement before making changes.**

*Answer:* Run `ss -4 -lntp` inside the container to confirm whether the app binds only `127.0.0.1:8080` or another host firewall/sidecar is blocking the container IP. If the socket is loopback-only, that explains why host-published loopback cannot forward properly to the container service. However, the LAN client timeout **does not automatically need fixing**, because Docker host bind `127.0.0.1` intentionally does not publish to the LAN. If the app must serve a local reverse proxy via the host-published port, the owner evaluates changing the app bind to **container-facing**, while keeping host publication loopback and running negative tests from the LAN.

### 32.2. Open Question on Container Apps Behind a Reverse Proxy

A `gateway` container publishes only TCP/443 and returns HTTP 504; an `api` container publishes no host port, yet `api` binds `0.0.0.0:8080` on the same user-defined bridge. Which measurements matter?

*Suggested answer:* Inspect `gateway` upstream target service DNS/port, `gateway→api:8080` reachability, app health/readiness, request traces, proxy timeouts, TLS termination, and inter-container policies. Do not publish API to the host just to fix proxy→API if the internal service network already suffices. A 504 can also stem from slow backend processing rather than TCP networking.


## 33. Incident Report Template: Wrong App Bind Address with Correct Port Publish

This template separates **observed facts**, **hypotheses**, and **proven causes** into three distinct groups. The following values are **simulated**, not logs collected from a real system.

| Field | Illustrative example |
|---|---|
| Incident/time | INC-DOCKER-NET-002, 2026-12-08T09:10:00+07:00 |
| Impact | Web API unreachable via host published port; internal health inside container passes |
| Environment | Linux Docker Engine, bridge mode, not Desktop/rootless |
| Docker context/daemon | Local Docker host `192.0.2.10`, verified context |
| Container/service | `api`; image/version and container ID recorded separately in ticket system |
| Container network | `app-net`, container IPv4 `172.18.0.2` at measurement time |
| Application/process | Verified HTTP service PID listening on TCP/8080 |
| App local bind | `127.0.0.1:8080`, no wildcard/container-IP listener |
| Host publish path | `0.0.0.0:18080->8080/tcp` confirmed by `docker port` |
| Dockerfile `EXPOSE` | `8080/tcp` present, metadata only |
| Probe source A | Container `127.0.0.1:8080` → HTTP 200 |
| Probe source B | Container `172.18.0.2:8080` → Connection refused |
| Probe source C | Docker host `127.0.0.1:18080` → Connection refused/reset |
| Probe source D | Remote client→host `192.0.2.10:18080` → FAIL in authorized probe |
| Packet capture if any | Host→container SYN to `172.18.0.2:8080`, TCP RST from target stack |
| Failure at TCP/TLS/HTTP | TCP connect incomplete at published port; TLS/HTTP not reached |
| Firewall/reverse proxy | Checked host/container REJECT rules and topology during test window |
| Supported hypothesis | App does not accept on container-facing IP because it binds loopback only |
| Open hypotheses | Other hosts/networks/IPv6/UDP untested |
| Verified cause | Socket bind does not match the destination address of Docker port forwarding in tested flow |
| Proposed change | Owner updates app listen address per policy, keeping host publication restricted if needed |
| Security conditions | No unauthorized public port exposure; verify peer/internal source ACL and auth |
| Change/rollback | Record change ID, owner, timestamp, before/after config versions |
| Post-check | Host endpoint/TLS/HTTP business flows OK, container peers OK, disallowed sources remain blocked |

**Reporting note:** If you only observed `docker port` and `curl localhost` failing without reading the socket inside the container, the “cause” field must state **insufficient evidence**. Likewise, an RST from the container IP is not guaranteed to mean the app isn't listening if a host firewall or container policy actively REJECTs. Always distinguish **observed statements** from **conditional explanations**.

### 33.1. Well-Evidenced Conclusion Statement

> During the 09:10–09:15 window, Docker Engine in bridge mode published host TCP/18080 to container `172.18.0.2:8080`. The socket table of that container showed the API process listening only on `127.0.0.1:8080`; probes inside the container succeeded on `127.0.0.1:8080` yet were refused on `172.18.0.2:8080`. Host/container captures showed SYN forwarded to container IP:8080 followed by RST consistent with the socket state; filter inspection showed no active REJECT rule matching the flow. **The cause on the measured endpoint is that the application bind address does not accept connections on the container-facing IP**, not a missing host port mapping. The application owner needs to evaluate updating the listen address alongside security controls, with approval and regression checks across access paths.

### 33.2. When Packet Capture Is Missing, State Limitations Honestly

> Host published port 18080 is unreachable, while container localhost health succeeds. `docker port` confirms the mapping; socket bind on the container IP has not yet been read and where RST/drop occurs is unknown. Leading hypotheses are loopback-only bind, wrong container port, or forwarding policy. Next steps: verify `ss`/`/proc/net/tcp`, test container IP:port, and collect authorized host and bridge captures during the failure window.

Never write “proved a Docker bridge bug” merely because `ss -lntp` on the Docker host does not display the host port.

### 33.3. Post-Change Verification Using Both Allowed and Disallowed Sources

| Test | Goal |
|---|---|
| Container loopback | App still starts and health endpoint works |
| Container eth0 IP | App accepts on the required interface, not just loopback |
| Peer on same Docker network | `service_name:container_port` works per ACL |
| Docker host mapped loopback | Local reverse proxy/host client uses the right mapping |
| Docker host routable IP | Open only if genuinely meant to be exposed |
| Authorized remote source | Business TCP/TLS/HTTP traffic works |
| Unauthorized remote source | Remains blocked per security policy |
| IPv4/IPv6 if supported | Each family has proper listener/route/publication |
| TCP/UDP per service | Do not treat one protocol as proof of another |
| Planned container restart/recreate | Mapping and bind stay correct upon config redeployment |

Do not send a single `curl /health` from localhost and close the ticket. If the application has login, uploads, webhooks, or database dependencies, verify **real business flows** and access logs behind the TLS/HTTP proxy. If the change can alter the container IP, do not use the old address as a test criterion.

## 34. Diagnostic Checklist and Summary

- [ ] Confirmed authorization to inspect the right **Docker daemon/context**, container, project, network mode, and Desktop/rootless/remote environment.
- [ ] Recorded source client, target FQDN/IP, host port, TCP/UDP protocol, proxy/VPN, timestamp, and exact symptoms.
- [ ] Distinguished **host IP**, **container IP**, **host loopback**, **container loopback**, and client localhost.
- [ ] Read `docker ps`, `docker port`, and `docker inspect` to obtain **HOST_IP:HOST_PORT→CONTAINER_PORT/PROTO**.
- [ ] Did not treat `EXPOSE`/Compose `expose` as host publish or a security ACL.
- [ ] Checked process/container state and logs; `running`/`healthy` alone does not prove external readiness.
- [ ] Read the app socket **in the exact network namespace**; distinguished `127.0.0.1`/`0.0.0.0`/`::`/container IP.
- [ ] If only `tcp6 LISTEN` appears, checked IPv4-mapped support, `IPV6_V6ONLY`, and real IPv4/IPv6 probes.
- [ ] Tested container loopback and container-facing IP **on the same container port**.
- [ ] Tested from a peer on the same Docker network via **service name and container port** when authorized.
- [ ] Tested Docker host loopback and routable host IP **strictly per mapping**, without assuming host-only publish must open to WAN.
- [ ] If Docker daemon is remote, ran `curl localhost` on **the actual target machine**, without confusing laptop and server.
- [ ] If Docker Desktop, accounted for VM port-forwarding, host OS firewall, and container IP not necessarily being directly routable.
- [ ] If host networking/none/macvlan/overlay, replaced the bridge-NAT model with the actual network mode.
- [ ] If client hits SYN timeout, identified the last point seeing SYN: client egress, host ingress, Docker bridge/container ingress.
- [ ] If TCP RST/refused, identified the sender and corresponding socket/filter; did not conclude from a single client error.
- [ ] If TCP succeeded yet TLS/HTTP failed, checked SNI/cert/Host/path, redirects, and reverse-proxy upstream.
- [ ] If `502`/`504`, analyzed **proxy→backend** instead of blindly changing frontend host publication.
- [ ] Checked host firewall/cloud security group/route/policy without looking solely at an `INPUT` rule when Docker uses DNAT/`FORWARD`.
- [ ] Checked peer access and unauthorized sources before changing host bind or app bind to wildcard.
- [ ] Did not disable firewalls, wipe Docker NAT/conntrack, restart all containers, or open ports across WAN by guesswork.
- [ ] All state-changing tests occurred only in a lab or under approval, with baseline and rollback.
- [ ] Report separates **observations, hypotheses, proven causes, and unmeasured aspects**.
- [ ] Post-change verification covered **container → host → remote**, business TCP/TLS/HTTP, IPv4/IPv6, and security impact.

### Key Takeaway

**Bind address and published port answer two different questions.** An app bound to `127.0.0.1:8080` inside a container listens only on **that container's loopback**; Docker publishing `HOST_IP:18080→CONTAINER_IP:8080` does not turn that loopback socket into a listener on the container IP. Conversely, an app bound to `0.0.0.0:8080` can serve containers on the network, yet the host will not expose port 18080 unless Docker publishes it. Beyond bridge mode lie exceptions for host networking, VM/Desktop, rootless, IPv6, and proxies.

To diagnose accurately, follow **process socket in namespace → container-facing IP:port → Docker port mapping on host → host firewall/NAT/route → client source → TLS/HTTP/backend**, using observations at each leg to locate where the connection fails. **Modify bind, publish, firewall, or proxy only after proving the failing leg and reviewing security scope**, then re-verify both authorized and unauthorized sources.
