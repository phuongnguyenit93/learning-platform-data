# Binding the Host Address to Restrict Where Services Can Be Accessed

An API running in a Docker container might serve only a developer's machine, a reverse proxy on the same Docker host, or users from a LAN/Internet network. In all three cases, the application can **listen on the same port inside the container**, yet how Docker **publishes the port onto a host address** partly determines who can reach it.

For example, `-p 127.0.0.1:18080:8000` and `-p 0.0.0.0:18080:8000` both forward to port 8000 inside the container, but differ in **which host IPv4 address accepts connections**. Omitting the host address as in `-p 18080:8000` makes Docker use its default bind address, which can make the port reachable over more interfaces than the operator intended.

This lesson belongs to the **Ports and Connectivity** chapter of the Docker module, connecting knowledge of Docker Engine, Dockerfile/EXPOSE, bridge networking, Compose, and deployment security. The goal is to write accurate IP binding configurations, test connectivity **from both allowed and disallowed origins**, and understand the limits of host-IP binding as an access control mechanism.

> **Lab scope:** Linux containers on Docker Engine or Docker Desktop, Docker CLI, and a Bash/Linux/macOS/WSL terminal with `curl`. Examples use `python:3.13-alpine` and host ports 18080–18086 to avoid common ports. Create/delete only containers prefixed with `port-lab-`. On shared hosts, verify free ports and network opening policies before testing bindings on all interfaces.

## 1. Three Distinct Addresses/Ports to Tell Apart

When accessing a containerized app from outside the Docker host, the typical path includes:

```mermaid
flowchart LR
    C["Client<br/>127.0.0.1 or LAN machine"] -->|"TCP to HOST_IP:HOST_PORT"| H["Docker host<br/>published port"]
    H -->|"Port forwarding / NAT or proxy"| I["Container IP<br/>CONTAINER_PORT"]
    I --> L["Listening process<br/>container IP:CONTAINER_PORT"]
```

Do not mix up:

1. **The address the application listens on inside the container.** For instance, a server binding `0.0.0.0:8000` in the **container's network namespace** to accept packets arriving on the container's IPv4 interfaces.
2. **The published IP address and port on the Docker host.** For instance, `127.0.0.1:18080`, `192.0.2.10:18080`, or `0.0.0.0:18080`. This is where clients connect from the host network's perspective.
3. **The target port inside the container.** For instance, `8000/tcp`, regardless of whether the host port is 18080, 18081, or another number.

`127.0.0.1` **does not refer to the same machine in every context**: inside the container, it is the container's loopback; on the Docker host, it is the host's loopback; on another laptop on the LAN, it is that laptop's own loopback.

### 1.1. Full Syntax of `docker run -p`

For TCP, the common form is:

```text
docker run -p [HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL] IMAGE

Examples:
  -p 127.0.0.1:18080:8000/tcp
  -p 0.0.0.0:18081:8000/tcp
  -p 192.0.2.10:18082:8000/tcp
  -p 18083:8000/tcp
```

`HOST_IP` selects the host address assigned to the mapping; `HOST_PORT` is the port on the host; `CONTAINER_PORT` is the port the app uses in the container. If `/PROTOCOL` is omitted, TCP is the default. For UDP, specify `/udp` explicitly and test with an appropriate UDP tool.

**Note:** `192.0.2.10` is a documentation-reserved IPv4 address (TEST-NET-1); do not run it verbatim. To bind a specific address, replace it with an **address actually assigned/supported by the daemon on the Docker host**.

## 2. Choosing HOST_IP: The Most Important Difference

| Host IP in `-p` | Primary meaning | Who can normally connect? | Security note |
| --- | --- | --- | --- |
| `127.0.0.1` | Host IPv4 loopback address only | Processes on the Docker host (and Docker Desktop's dedicated host forwarding path) | Do not use instead of auth; note older Docker caveats and direct routing |
| `0.0.0.0` | Wildcard for all suitable **IPv4** addresses on the host | Can include loopback, LAN/WAN depending on routes/firewall | Easy to accidentally expose services on public interfaces |
| Specific LAN IP | Attaches mapping to the specified IPv4 address | Clients with a route to that IP permitted by firewall | Selecting one IP does not inherently block paths over other interfaces when special routing exists |
| Omitting HOST_IP | Uses Docker/network publish default | Often wider than expected: default may publish on all addresses | Never assume localhost-only; check `docker port` |
| `::1` | **IPv6** loopback | IPv6 clients on the host | Requires IPv6 support and bracket notation |
| `::` | **IPv6** wildcard | Clients reaching suitable IPv6 addresses if platform/network/firewall allow | Not synonymous with IPv4 literal `0.0.0.0`, though Docker has dual-stack mechanisms depending on config |

Two fundamental choices:

```bash
# Publish only to IPv4 loopback on the Docker host:
docker run --rm -p 127.0.0.1:18080:8000 IMAGE

# Publish to all host IPv4 addresses (unless blocked by other policies):
docker run --rm -p 0.0.0.0:18081:8000 IMAGE
```

These commands only illustrate syntax; replace `IMAGE` with an image actually running an app on port 8000. The lab below uses a Python HTTP server for verification.

**Distinguish "bind" from "firewall":** `127.0.0.1` limits the host address on which Docker publishes the mapping in standard setups. It is **not** an identity control system, does not restrict containers on the same Docker network, does not replace a firewall or reverse proxy, and does not guarantee no other path reaches the container IP.

## 3. Prerequisite One: The Container Process Must Listen on the Right Interface

Host-IP binding only works if Docker can forward packets to the actual process inside the container. A common mistake:

```text
App inside container: 127.0.0.1:8000
Docker publishes on host: 127.0.0.1:18080 -> container:8000

Result: mapping exists, yet access from host typically fails.
```

Why? Docker usually forwards to the **container's network interface** address, not to `127.0.0.1` **inside** the container. If the app binds only internal loopback, it rejects packets arriving at that interface IP. For other containers or host port mappings to reach it, a test HTTP app usually needs to listen on `0.0.0.0:8000` inside the container.

| Server inside container | Mapping on host | Common expectation |
| --- | --- | --- |
| Bind `0.0.0.0:8000` | `127.0.0.1:18080:8000` | Host calls `127.0.0.1:18080` successfully |
| Bind `0.0.0.0:8000` | `0.0.0.0:18081:8000` | Host and clients with route/firewall access to host port can call |
| Bind `127.0.0.1:8000` in container | `127.0.0.1:18082:8000` | Host mapping usually cannot reach the listener |
| No process listening on 8000 | Any `-p ...:8000` | Mapping may exist, yet connections are refused/time out |

This also applies when using frameworks: Flask, Django dev server, Node/Express, Go, and Java all have listen host/interface settings. Options such as `--host 0.0.0.0`, `--bind 0.0.0.0`, or `ListenAndServe(":8000", ...)` are **application-level settings**; do not confuse them with Docker's `-p HOST_IP:...`.

## 4. Full Lab — Exposing Only on Localhost

We use the Python standard library to spin up an HTTP server without a Dockerfile:

```bash
docker run -d --name port-lab-local \
  -p 127.0.0.1:18080:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0
```

Here:

- `python -m http.server 8000` listens on **port 8000 inside the container**; `--bind 0.0.0.0` accepts TCP over the container's IPv4 interfaces.
- `-p 127.0.0.1:18080:8000` publishes **only on the host's IPv4 loopback** for container port 8000.
- `http.server` is for lab use only, **not a production web server** or place to expose sensitive files.

### 4.1. Inspect the Mapping and Call from the Host

```bash
docker ps --filter name=port-lab-local
docker port port-lab-local
docker inspect --format '{{json .NetworkSettings.Ports}}' port-lab-local
docker logs port-lab-local

# Once the server is ready, run on the Docker host itself:
curl -v --fail http://127.0.0.1:18080/
```

Expected output: HTTP 200, default directory listing page of the image, and `docker port` showing something like `8000/tcp -> 127.0.0.1:18080`. If `curl` runs too soon after `docker run -d`, inspect logs and retry once the server reports it is listening.

### 4.2. Test from a Second Machine on the LAN

On a **second machine**, calling its own `127.0.0.1:18080` targets that **second machine**, not the Docker host. You must test against the Docker host's actual LAN IP:

```bash
# Run on ANOTHER machine on the LAN; replace this IP with the real host IP.
curl -v --connect-timeout 3 http://192.0.2.10:18080/
```

In a localhost-only lab, connecting via the LAN IP is **expected not to succeed** under standard publishing behavior. However, real-world tests are also influenced by Docker Engine version, Docker Desktop/VM, routing/firewalls, and indirect access paths. Therefore:

- **Do not treat "curl timed out" as sole proof** that a service is secure. Timeouts can also stem from network faults or firewalls.
- **Do not declare localhost an absolute security boundary:** Docker Engine **older than 28.0.0** has a documented caveat where hosts on the same L2 segment could reach ports published to localhost; certain direct-routing/proxy setups must also be evaluated separately.
- When working on corporate hosts, verify against network requirements and active policies rather than casually opening ports broadly just for a test.

### 4.3. Clean Up the Localhost Container

```bash
docker rm -f port-lab-local
```

This removes the container without **deleting the Python image** used by subsequent exercises.

## 5. Second Lab — Wildcard IPv4 Binding

Test only on a learning Docker host and an authorized network. The command below publishes on **all IPv4 addresses of the host**, rather than only loopback:

```bash
docker run -d --name port-lab-all \
  -p 0.0.0.0:18081:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0

docker port port-lab-all
curl --fail http://127.0.0.1:18081/
```

On another machine permitted to reach the Docker host:

```bash
# Replace 192.0.2.10 with the Docker host's real LAN IP.
curl --connect-timeout 3 --fail http://192.0.2.10:18081/
```

If network routes and firewalls allow, connecting via the LAN IP **can succeed**. If it does not, that does not necessarily mean Docker is misconfigured: firewalls, remote daemon location, Docker Desktop forwarding, host network interfaces, VPNs, or cloud policies may still block it.

**Risk:** When a Docker host has a public IP, `-p 0.0.0.0:18081:8000` can make the service reachable from unintended networks. Before publishing, consider authentication, TLS, firewalls, reverse proxies, and host exposure. A test `python -m http.server` service should never be left open to untrusted networks.

Clean up after testing:

```bash
docker rm -f port-lab-all
```

## 6. Binding Only to One Host Network Address

A machine with multiple network interfaces may have loopback, LAN IP, VPN IP, public IP, or multiple VLAN addresses. When you want to publish via **one specific address**, put it at the start of the mapping:

```bash
# Syntax example: 192.0.2.10 is a documentation-reserved address.
docker run --rm -p 192.0.2.10:18083:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0
```

**Replace `192.0.2.10` with a real IP of the Docker host** before running. Depending on Docker Engine, network mode, and port publishing settings, binding an IP that does not belong to the host can fail with messages like "cannot assign requested address" or "bind: address not available."

### 6.1. Examples for Inspecting Host IPs

On Linux:

```bash
ip -4 addr show
ip route
```

On macOS/Windows using Docker Desktop, distinguish **the host addresses visible to the user** from the **internal Linux VM/daemon addresses**; Docker Desktop adds a port forwarding layer and its own inbound configuration. Therefore, do not apply conclusions about native Linux Engine network namespaces verbatim to every Docker Desktop installation.

### 6.2. Is Binding to a Specific IP a Firewall?

Not entirely. It restricts **the host address on which the mapping is published**, yet **does not prove only traffic entering via one physical interface** can reach the service in all setups. On Linux with IP forwarding and direct routing enabled, a published port bound to a host address may still be reachable via routes/interfaces not obvious from the interface name alone.

To restrict **client sources** (e.g., allowing only an administrative CIDR), you need firewalls/network ACLs, an ingress controller/reverse proxy with access control, and application authentication—not just `HOST_IP`. Docker can manage NAT/filter rules with iptables/nftables, so understand host firewall interactions before deploying.

## 7. IPv4, IPv6, and Bracket Notation

`127.0.0.1` is **IPv4** loopback, while `::1` is **IPv6** loopback. When writing an IPv6 host address in a publish specification, use **square brackets** so IPv6 colons are not confused with port separators:

```bash
# Reference example; requires Docker/platform support for IPv6 publishing.
docker run --rm -p '[::1]:18084:8000/tcp' \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0
```

Test on a host with IPv6 loopback:

```bash
curl -6 --fail 'http://[::1]:18084/'
```

Depending on the daemon, bridge IPv6, and `userland-proxy`, mapping a host IPv6 address to an IPv4 container **may or may not be supported by Docker**. Do not equate `-p 127.0.0.1:...` with `-p '[::1]:...'`: they bind **two different address families**.

Some Docker setups create mappings on **both IPv4 and IPv6** when `HOST_IP` is omitted, displaying `0.0.0.0:PORT` and `[::]:PORT` in `docker ps`. Do not assume "omitting `host_ip` means IPv4 only"; check actual output from your Docker Engine.

**Recommendation:** For local-dev-only apps, specify `127.0.0.1` (and `::1` if IPv6 localhost is genuinely required) and test both address families as needed. For public services, design ingress, firewalls, TLS, and authentication for both IPv4 and IPv6.

## 8. When HOST_IP Is Omitted or `-P` Is Used

```bash
# HOST_IP omitted: HOST_PORT is still 18085.
docker run --rm -p 18085:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0
```

Docker's default is typically to publish on **all suitable host addresses**, not localhost only. However, default binding can be configured at the Docker daemon/network level, so to be certain inspect `docker port`, `docker ps`, and test directly.

`-P` (uppercase P) differs from `-p`: it publishes **ports declared via `EXPOSE`** on the image to **automatically selected host ports**, using the environment's default host binding. It does not mean "publish privately" or "pick localhost." Example:

```dockerfile
FROM python:3.13-alpine
WORKDIR /srv
EXPOSE 8000/tcp
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

Suppose you saved the Dockerfile in a lab directory and built `port-lab-server:1`:

```bash
docker build -t port-lab-server:1 .
docker run -d --name port-lab-auto -P port-lab-server:1
docker port port-lab-auto 8000/tcp
docker rm -f port-lab-auto
```

Only then does `docker port` reveal which host port Docker chose and which IP it published on. `EXPOSE 8000` **is only image metadata**; without `-P` or `-p` (or another mechanism), it does not expose a port on the host.

### 8.1. Bridge Network Default Binding Option

In a **user-defined bridge network** on Linux Docker Engine, the driver option `com.docker.network.bridge.host_binding_ipv4` changes the default host address used when publishing ports without specifying `HOST_IP`. Illustrative example:

```bash
docker network create --driver bridge \
  --opt com.docker.network.bridge.host_binding_ipv4=127.0.0.1 \
  port-lab-private

docker run -d --name port-lab-default \
  --network port-lab-private \
  -p 18086:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 0.0.0.0

docker port port-lab-default
docker rm -f port-lab-default
docker network rm port-lab-private
```

Where this network option is supported, the mapping typically binds `127.0.0.1:18086` instead of all IPv4 addresses. Do not use this option as a substitute for **explicitly declaring `HOST_IP` in service configs**, IPv6 control, firewalls, and authentication. It is a **network/driver default** and does not alter existing published mappings on older containers.

## 9. Setting Host IP in Docker Compose

Compose can publish ports using **short syntax** or **long syntax**:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      # Publish only on Docker host IPv4 localhost.
      - "127.0.0.1:18080:8000"
```

Equivalent long syntax:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - target: 8000
        published: "18080"
        host_ip: "127.0.0.1"
        protocol: tcp
```

When `host_ip` is unsupported by the target Docker Engine/network backend, Compose may reject the configuration. Do not remove `host_ip` just to make `up` succeed without evaluating port-exposure risk.

### 9.1. Testing Compose in Practice

In a separate lab folder, save **either** example as `compose.yaml`, then run:

```bash
docker compose config
docker compose up -d
docker compose ps

curl --fail http://127.0.0.1:18080/
docker compose down
```

`docker compose config` catches many syntax errors, yet **does not replace checking runtime port bindings**. `docker compose ps` shows host port mappings on running services. For an existing Compose service, changing `ports` in the file requires recreating the container via `docker compose up -d`; **`docker compose restart` does not apply port publishing changes**.

### 9.2. `ports` vs. `expose` and Internal Connectivity

| Compose attribute | Role | Publishes to host? |
| --- | --- | --- |
| `ports` | Publishes mapping from host IP/port to container port | **Yes** |
| `expose` | Declares container ports for the service without creating a host mapping | **No** |
| `networks` | Places services on networks for internal communication | Does not publish by itself |

Internal-backend-only example:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    expose:
      - "8000"
    networks:
      - backend

  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - backend

networks:
  backend:
    driver: bridge
```

After `docker compose up -d`, the client can run `docker compose exec client wget -qO- http://api:8000/` once the server is ready. **No host port exists** even though the server listens on `0.0.0.0:8000` inside the container. In practice, containers on the same user-defined network can reach listening ports even without `expose`; `expose` is not a firewall rule.

## 10. Notes on `--network host` and Direct Container IP Access

`--network host` differs from bridge networking. In host network mode on supported environments, the container shares the host's network namespace; `-p`/`--publish` does not apply as a bridge mapping and Docker may warn that it is ignored.

```bash
# Syntax example; assess ports already used on the host first.
docker run --rm --network host \
  python:3.13-alpine \
  python -m http.server 8000 --bind 127.0.0.1
```

In host mode, binding `127.0.0.1:8000` binds **the host's** loopback (on platforms with true host networking), no longer an isolated bridge namespace. Therefore, do not equate host mode and bridge mode when comparing `--bind` choices.

**Another important security point:** `-p 127.0.0.1:...` controls the **host-published address**. It does not protect a container from clients **permitted to reach the container IP directly** on a Docker network or via direct routing if host/bridge settings allow it. When a service is meant for only a subset of callers, combine **network segmentation, firewalls, application authentication, and TLS**.

## 11. Control Lab: Application Bound Only to Localhost Inside Container

Test the wrong-interface listener scenario:

```bash
docker run -d --name port-lab-wrong-listener \
  -p 127.0.0.1:18082:8000 \
  python:3.13-alpine \
  python -m http.server 8000 --bind 127.0.0.1

docker port port-lab-wrong-listener

# Runs INSIDE the container's own network namespace, so it succeeds:
docker exec port-lab-wrong-listener python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/").status)'

# From the Docker host, normally cannot reach the listener:
curl -v --connect-timeout 3 http://127.0.0.1:18082/

docker rm -f port-lab-wrong-listener
```

If `docker exec` returns 200 while `curl` on the host fails, do not widen the publish scope to `0.0.0.0` to "fix" it. The issue is that **the listener inside the container binds only loopback**. The right fix is to have the app bind `0.0.0.0:8000` inside the container while **keeping the host binding at `127.0.0.1`** per security requirements.

The same issue occurs when API frameworks default to `localhost`: `docker ps` still shows the port mapping, yet clients outside the container cannot reach the application.

## 12. Diagnosing Port Publishing Layer by Layer

When connections fail, inspect **in the right order**:

```mermaid
flowchart TD
    A["Client cannot connect"] --> B{"Container still running?"}
    B -->|"No"| C["docker ps -a / docker logs"]
    B -->|"Yes"| D{"Process listening on right container IP:port?"}
    D -->|"No"| E["Fix app to bind 0.0.0.0 or right interface"]
    D -->|"Yes"| F{"Docker publishing right HOST_IP:HOST_PORT?"}
    F -->|"No"| G["docker port / inspect / recreate with right -p"]
    F -->|"Yes"| H{"Client using right host IP and protocol?"}
    H -->|"No"| I["Fix URL, IPv4/IPv6, TCP/UDP"]
    H -->|"Yes"| J{"Network/firewall/NAT/proxy allowing traffic?"}
    J -->|"No"| K["Check routing, Docker Desktop, host/cloud firewall"]
    J -->|"Yes"| L["Check HTTP, TLS, auth, and application logs"]
```

### 12.1. Common Errors Table

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| `curl 127.0.0.1:18080` works, LAN machine fails | Host port binds loopback only | Correct if local-only; if LAN is truly needed, choose appropriate host IP + firewall/auth |
| LAN machine reaches it unexpectedly | Omitted `HOST_IP` or used `0.0.0.0` | Bind `127.0.0.1` or approved IP; audit IPv6, firewalls, and version |
| `docker port` shows mapping, `curl` fails | App binds container loopback only, wrong port, or crashed | Check app logs/listener, bind `0.0.0.0` inside container |
| `bind: address already in use` / port is already allocated | Host IP/port taken by another process or mapping | Pick a free host port; inspect Docker containers and host listeners |
| `cannot assign requested address` | `HOST_IP` absent/unsupported on daemon host | Use a real IP; check host interfaces/Engine/Desktop setup |
| Local IPv4 works, IPv6 fails | Bound IPv4 only or IPv6 publish/routing unconfigured | Check `docker port`, `curl -4/-6`, bridge, and daemon |
| `-p 18080:8000` exposes port on many interfaces | Omitted `HOST_IP`, Docker uses default wildcard | Write `127.0.0.1:18080:8000` explicitly for local-only |
| UDP client receives no reply | Published TCP while app uses UDP | Specify `/udp` and test with an appropriate UDP client |
| `EXPOSE 8000`, yet host cannot connect | `EXPOSE` creates no port mapping | Use `-p` or Compose `ports` when actually needed |
| Edited Compose `ports`, container keeps old mapping | Ran `restart` instead of recreate | `docker compose up -d` applies the new config |
| `-p` ignored with `--network host` | Host networking does not use bridge port publishing | Bind listener directly on host and verify host mode fits |
| Host firewall has block rule, yet port still reachable | Docker port forwarding/NAT can interact with iptables/nftables/ufw unexpectedly | Inspect actual rules and Docker firewall integration; do not infer from ufw config alone |
| Host bound LAN IP only, yet client on another interface reaches it | Forwarding/direct routing or specific host network setup | Inspect routes, kernel forwarding, source/interface firewall rules, bridge policy |

### 12.2. Quick Inspection Commands

```bash
docker ps
docker port port-lab-local
docker inspect --format '{{json .HostConfig.PortBindings}}' port-lab-local
docker inspect --format '{{json .NetworkSettings.Ports}}' port-lab-local
docker logs --tail 40 port-lab-local

# Test the right address and protocol from the Docker host:
curl -4 -v --connect-timeout 3 http://127.0.0.1:18080/
```

These commands reference `port-lab-local` and are only valid **while that container exists** (Section 4). `PortBindings` records the publish request, while `NetworkSettings.Ports` describes the current mapping; neither replaces an actual connectivity test.

On Linux, `ss -lntp` helps view processes listening on the host, yet it is **not sole proof** of Docker publishing: NAT/filter-based implementations may not appear as an ordinary user-space listener. Combine `inspect`, network tests, firewall inspection, and application logs.

## 13. Safety Boundaries: Localhost, Reverse Proxies, and Internal Networks

### 13.1. When Should You Bind `127.0.0.1`?

- Dev APIs used on your laptop/host that should not be exposed to others on the LAN.
- Admin/test endpoints meant solely for a reverse proxy **on the same host** over host loopback, if that topology applies.
- Testing or metrics tools for host-local monitoring with proper authentication and authorization policies.

For example, a reverse proxy running **in another container** on a Docker bridge normally **cannot** reach a service on host loopback `127.0.0.1` by calling the proxy container's own loopback; you must design a shared network, host gateway, or valid proxy config. Never assume all containers share the host loopback.

### 13.2. When Should You Publish on a LAN IP or `0.0.0.0`?

- The service is approved for internal network users or a defined ingress.
- TLS, authentication, firewalls/ACLs, logging, and monitoring are in place; you know which interfaces the Docker host/VM exposes.
- Tested from **both authorized and unauthorized clients**, across IPv4/IPv6, with a plan to revoke exposure if leaks are found.

**Never open `0.0.0.0` merely because `curl localhost` failed.** Diagnose the process listener, container port, host IP/port, routing, and firewall first.

### 13.3. Unpublished Ports Still Work on a Docker Network

If two containers share a user-defined network, apps can communicate via IP/service name and **container port** without publishing to the host. This is generally the better option for databases, brokers, or backend services consumed only by other containers in the stack.

If external clients need entry to the system, publish only the **reverse proxy/ingress** port rather than every backend. However, service discovery and isolation still require sensible access rights, network policies, and application authentication.

### 13.4. Do Not Rely on a Single Layer of Defense

Although `-p 127.0.0.1:...` generally narrows host access scope, it does not replace:

- Updating Docker Engine and reviewing localhost-publishing security advisories for older versions.
- Firewalls by interface, source IP/network, and cloud security groups where applicable.
- Application authentication and authorization; using proper TLS across untrusted networks.
- Segmenting Docker networks to prevent untrusted containers from directly reaching sensitive services.
- Testing from an off-host machine across both IPv4/IPv6 and permitted routes.

## 14. Practice Exercises and Review Questions

### 14.1. Exercises

1. Run `port-lab-local` with `-p 127.0.0.1:18080:8000`. Use `docker port`, `docker inspect`, and `curl` to verify bind IP/port.
2. From another authorized machine on the LAN, call `HOST_LAN_IP:18080`. Explain why you must not use the second machine's `127.0.0.1` to call the Docker host.
3. Compare with `port-lab-all` using `-p 0.0.0.0:18081:8000`. Record differences in `docker port` and results from an external machine.
4. Run `port-lab-wrong-listener`. Explain why Python can reach loopback **inside the container** while the host mapping fails.
5. Create a Compose service with `host_ip: 127.0.0.1`, then compare long syntax with short syntax `127.0.0.1:18080:8000`.
6. Build an image with `EXPOSE 8000`, run with `-P`, and observe what actual host port/IP Docker allocates.
7. (Optional) Run the `::1` lab on an IPv6-capable machine and note the difference between `curl -4` and `curl -6`.
8. Design a topology with a proxy, API, and database: publish only the proxy port appropriately, keeping API/database communication internal over user-defined Docker networks. Identify where TLS, firewalls, and authentication are needed.

### 14.2. Reasoning Questions

1. In `-p 127.0.0.1:18080:8000`, which network namespace does each address/port belong to?
2. Why does `0.0.0.0` on a host publish differ in meaning from `0.0.0.0` on a listener inside a container?
3. Does `-p 18080:8000` guarantee localhost-only? What settings can alter the default?
4. When is a specific Docker host IP preferable to `0.0.0.0`? Why are firewalls and source-based access policies still required?
5. How do `EXPOSE`, `-P`, `-p`, Compose `expose`, and Compose `ports` differ?
6. Why cannot opening a wildcard host IP fix an app bound only to `127.0.0.1` inside the container?
7. Why should you test both `127.0.0.1` and `::1` when dual-stack localhost is required?
8. What does `docker port` tell you, and why is it insufficient to prove a LAN client can actually connect?
9. Can a reverse proxy container connect by default to an API on host loopback `127.0.0.1`? Explain in terms of network namespaces.
10. Why should you not use `docker compose restart` to apply newly updated `ports`?
11. Why might older Docker Engine versions, direct routing, or host firewalls make actual reachability differ from a naive reading of `HOST_IP`?
12. To restrict an API to a client CIDR range, is `-p HOST_IP:...` alone enough? What other control layers are required?

### 14.3. Clean Up Lab Resources

Remove only the containers, networks, and images **created specifically for the exercises you ran**:

```bash
docker rm -f port-lab-local port-lab-all port-lab-wrong-listener \
  port-lab-auto port-lab-default
docker network rm port-lab-private
docker image rm port-lab-server:1
```

If you skipped part of the lab or already cleaned up earlier, Docker may report "No such container/network/image"; do not delete anything else to clear that message. Run `docker compose down` only inside the **exact Compose lab directory** after confirming which services it affects. Never use `docker system prune` on a host shared with other projects.

## References

- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): meaning of `-p`, `0.0.0.0`, host IP, and public exposure risks.
- [Docker CLI — docker container run / publish](https://docs.docker.com/reference/cli/docker/container/run/#publish-or-expose-port--p---expose): host IP/port syntax, TCP/UDP, and runtime configuration.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): published ports, direct routing, default bind address, and `com.docker.network.bridge.host_binding_ipv4`.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): IPv4/IPv6, loopback limitations, security advisories for older Docker versions, and publishing methods.
- [Docker Compose — Services reference / ports](https://docs.docker.com/reference/compose-file/services/#ports): `ports` short syntax, long syntax with `host_ip` and `protocol`.
- [Docker Compose — Services reference / expose](https://docs.docker.com/reference/compose-file/services/#expose): `expose` describes internal ports only.
- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): network namespaces, host networking, and container networking.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/firewall-iptables/): how Docker interacts with firewalls, NAT, and chains for admin-managed rules.
