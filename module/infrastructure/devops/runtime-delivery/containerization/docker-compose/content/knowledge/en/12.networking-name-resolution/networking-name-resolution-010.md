# Checking DNS, Routes, and Connectivity When Services Cannot Communicate

A Docker Compose service can be in the `running` state and still fail to call another service. For example, an `api` application reports `getaddrinfo ENOTFOUND db`, `connection refused`, or `connection timed out` even though the `db` container exists. These three messages point to **different failure layers**: name resolution, connecting to the target port, or packet routing. Immediately changing `ports:` or switching container IPs without layering your diagnosis can complicate the configuration without fixing the real cause.

This lesson belongs to the **Networking and Name Resolution** chapter in the **DEVOPS_DOCKER_COMPOSE** module. We build an ordered diagnostic approach for multi-container development and integration testing stacks: verify the Compose project/networks, test DNS resolution **from the calling container**, inspect routes and TCP connectivity, and evaluate listening processes, healthchecks, and dependencies. Examples also highlight how networks, volumes, environment variables, secrets, and container recreation affect inter-service communication.

## 1. Layering Failures Properly

Suppose service `api` needs to reach `http://catalog:8000`. A successful flow looks like:

```text
api (calling container)
   │
   ├─ (1) Which IP does "catalog" resolve to?
   │           └─ Docker's internal DNS on the shared network
   │
   ├─ (2) Is there a route to the target IP?
   │           └─ Interface/network namespace, bridge, route table
   │
   ├─ (3) Can TCP connect to port 8000?
   │           └─ Process must listen on the right IP and port
   │
   └─ (4) Do the protocol and app respond properly?
               └─ HTTP status, TLS, readiness, access permissions
```

| Symptom | Layer to inspect first | What you **cannot conclude yet** |
| --- | --- | --- |
| `Name or service not known` / `no such host` / `ENOTFOUND` | DNS, service name, shared network, aliases | Whether the port or application works. |
| `Network is unreachable` or `No route to host` | Route, interface, network attachment, network policy | Do not conclude DNS is wrong; the name may already resolve. |
| `Connection refused` | IP is reachable, yet no listener on that port or rejected | Does not mean the DNS name is wrong. |
| `Connection timed out` | Connection receives no reply within timeout window | Could be routing, firewall, unresponsive target, or too-short timeout. |
| HTTP `404` / `401` / `500` | TCP and HTTP already responded; check path, auth, and app | Not a name-resolution error. |
| `running` yet `unhealthy` | Healthcheck failed; app may not be ready | A running container state does not guarantee readiness. |

Exact messages depend on language, HTTP library, OS, and proxy layers. When diagnosing, record the **exact URL/host/port**, the **caller**, the **target**, and **when** the failure occurs.

## 2. Compose DNS Depends on a Shared Network, Not Host Machine Names

In a standard Compose setup, a project has a default user-defined network. Two services joining that network can communicate using **service names**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
```

On the project's default network, `api` can locate `db` via Docker-provided internal DNS. However, the right name only yields an **IP address**; the database must still start up, listen on the right port, have valid credentials, and be ready for queries.

### Service Names, IP Addresses, and Ports

- **Service name (`db`)** is the identifier to use for communication on a Compose network. A container's individual IP can change on recreation; do not hardcode IPs in config variables.
- **Network aliases** are scoped per network a service joins. Sharing an alias across multiple containers can make name resolution non-deterministic; never treat duplicate aliases as guaranteed load balancing.
- **Internal hostname, `container_name`, and service name are distinct concepts.** Normally you do not need `container_name` for services to call each other. Fixed container names also increase collision risk when running two projects or scaling services.
- **Project name** scopes Compose-managed networks like `myproject_default`. Two different projects **do not automatically see each other's service names** unless intentionally attached to a shared network.
- **`127.0.0.1` / `localhost` inside a container** points only to that container's own network namespace. From `api`, `localhost:5432` is not `db`'s database port, except under special network-namespace-sharing setups.

On standard user-defined bridge networks, Docker provides embedded DNS, commonly visible as `nameserver 127.0.0.11` in the container's `/etc/resolv.conf`. That address is the DNS service **as seen from the container**, not an IP for your app to connect to a database. Never arbitrarily overwrite default DNS or hardcode container IPs without understanding how name resolution operates on your network.

### Container Ports Differ from Host-Published Ports

Consider:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
```

- From **another container on the same network**, call `http://web:80`—**port 80 inside the container**, not `18080`.
- From **the host machine** in an environment supporting that publish rule, call `http://127.0.0.1:18080`.
- `ports:` publishes a port to the host and **is not a prerequisite** for two services on a shared network to communicate.
- `expose:` documents container ports used on the network; it **does not publish ports to the host** and is not a firewall itself. A process listening on an appropriate interface remains reachable by same-network services even without `expose`.

A very common mistake is setting `DATABASE_URL=postgres://db:15432/...` inside the API because `15432:5432` is used to publish the database to the host. Within the Compose network, the API must target **`db:5432`**; port `15432` is for host access when published.

## 3. Confirm the Actual Scope Before Investigating Network Errors

**Do not start by editing the Compose file.** First verify which project/daemon the CLI is talking to and what state the services are in. From the directory containing `compose.yaml`:

```bash
docker context show
docker compose version
docker compose -p netdiag-lab -f compose.yaml config --quiet
docker compose -p netdiag-lab -f compose.yaml config --services
docker compose -p netdiag-lab -f compose.yaml ps -a
```

`netdiag-lab` is simply the project name for **the lab later in this lesson**. In real projects, use the exact project name from `-p`, `COMPOSE_PROJECT_NAME`, `name:`, or directory naming rules. If a service belongs to another project or uses another Docker context, subsequent network/hostname checks may target the wrong resources.

When reading full `docker compose config` output, check:

| Configuration | Question to answer |
| --- | --- |
| `services.<name>.networks` | Do caller and target share **at least one common network**? |
| `services.<name>.network_mode` | Is a service using `host`, `none`, or sharing a network namespace instead of standard Compose networks? |
| `networks.<name>.external`, `name`, `internal` | Is the network private or shared; does it restrict external connections? |
| `services.<name>.ports`, `expose` | Which port belongs to the container, and which is for the host? |
| `services.<name>.environment`, `env_file` | Do target URLs use the right service name and internal port? |
| `services.<name>.dns`, `dns_search`, `extra_hosts` | Is anything overriding name resolution? |
| `services.<name>.healthcheck`, `depends_on` | Is the target service actually ready before the caller connects? |

`docker compose config --quiet` only checks that the parser accepts the configuration. To inspect the interpolated effective model, run `docker compose ... config` in an authorized environment, as output may contain passwords, tokens, or `env_file` values. Valid YAML does not prove two services can connect.

## 4. Lab: DNS on Shared Networks vs. Isolated Networks

To observe each layer clearly, this lab uses a Python HTTP server as the target and Alpine as the caller. We create two separate networks:

```text
Project: netdiag-lab

       Network "front"                    Network "isolation"
   ┌─────────────────────┐              ┌───────────────────┐
   │  web                │              │  outsider         │
   │  python HTTP :8000  │              │  Alpine client    │
   │           ▲         │              │                   │
   │           │         │              └───────────────────┘
   │  client  ─┘         │                 Not on front,
   │  Alpine             │                 so not given DNS
   └─────────────────────┘                 name web on this net
         DNS: web
```

Prepare a new lab directory and save the following into `compose.yaml`:

```yaml
services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    expose:
      - "8000"
    networks:
      - front
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 10

  client:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - front
    depends_on:
      web:
        condition: service_healthy

  outsider:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - isolation

networks:
  front: {}
  isolation: {}
```

With Compose V2 supporting `depends_on.condition: service_healthy`, `client` is initialized/started only after `web` is evaluated healthy. This stabilizes the lab, though it does not guarantee `web` stays healthy forever or replace connection retries.

### Step 1 — Validate and Start the Stack

```bash
docker context show
docker compose -p netdiag-lab -f compose.yaml config --quiet
docker compose -p netdiag-lab -f compose.yaml up -d
docker compose -p netdiag-lab -f compose.yaml ps
docker compose -p netdiag-lab -f compose.yaml logs --tail=30 web
```

Expected: all three services `web`, `client`, and `outsider` running; `web` reports healthy once the HTTP server is ready. Images will pull if uncached; if a container is not running, inspect `ps -a` and `logs` before testing DNS.

### Step 2 — Resolve Names from the Actual Calling Container

```bash
docker compose -p netdiag-lab -f compose.yaml exec -T client cat /etc/resolv.conf
docker compose -p netdiag-lab -f compose.yaml exec -T client nslookup web
```

Alpine normally includes BusyBox `nslookup`; other minimal images may not. You will see the Docker network's nameserver and `web` resolving to an endpoint IP on `front`. Never hardcode that IP into app configs because endpoints can change on recreation.

Test the application at the HTTP layer:

```bash
docker compose -p netdiag-lab -f compose.yaml exec -T client \
  wget -T 3 -S -O - http://web:8000/
```

Alpine's BusyBox `wget` handles simple HTTP requests. Expected: HTTP `200 OK` and directory listing output from the Python HTTP server. This verifies DNS **and** TCP **and** HTTP from `client`'s perspective.

### Step 3 — Check a Service Sharing No Network

```bash
docker compose -p netdiag-lab -f compose.yaml exec -T outsider nslookup web
```

`outsider` only joins `isolation`, whereas `web` is only on `front`. Consequently, Docker DNS on this network **does not provide `web`** to `outsider`. The command normally fails to resolve this Compose name; if external environment DNS happens to resolve a matching hostname, that result **does not prove** the two containers share a network. Always inspect actual network attachments.

These commands inspect both lab networks:

```bash
docker network inspect netdiag-lab_front
docker network inspect netdiag-lab_isolation
```

The names `netdiag-lab_front` and `netdiag-lab_isolation` follow standard Compose project network naming rules. If you change the project name or set `networks.<name>.name`, actual names may differ; run `docker network ls --filter label=com.docker.compose.project=netdiag-lab` to locate the exact names.

### Step 4 — Inspect Routes and Gateways

Command to inspect the routing table **inside the calling container** (if the image has `ip` or BusyBox `ip`):

```bash
docker compose -p netdiag-lab -f compose.yaml exec -T client \
  sh -c 'ip route || cat /proc/net/route'
```

Compare the subnet/gateway of `front` against `docker network inspect netdiag-lab_front`. `/proc/net/route` is the IPv4 routing table in machine-readable format, less readable than `ip route` output, yet still useful to confirm interfaces/routes exist on ultra-minimal images.

Do not assume a default route guarantees every destination is reachable: Docker bridges, host firewalls, NAT, routing policies, `internal: true` networks, VPNs, or proxies can all interfere. To conclude connectivity works, test the exact **target address and target port** from the calling service's network namespace.

If you need richer tools (such as `iproute2`, `dig`, `ss`, `tcpdump`), attach a dedicated diagnostic container containing those packages to **the exact same network** in the lab, or install temporarily in a test container when permitted. Never install extra packages into production containers just to debug; doing so alters filesystems, widens capabilities, or pollutes the environment. You also do not need `privileged` for the basic DNS/HTTP steps above.

### Step 5 — Clean Up the Lab

```bash
docker compose -p netdiag-lab -f compose.yaml down
```

This stops/removes project containers and networks. The lab uses no named volumes and requires no image deletion. In real projects with database or upload volumes, regular `down` preserves named volumes; **never run `down --volumes` just to fix a network error**.

## 5. Diagnose in Order: DNS → Route → TCP → Application

When `api` reports it cannot reach `db`, check these layers sequentially.

### A. Verify Target Name and DNS

Check the final URL that the calling service receives from `environment` or `env_file`. For example `DB_HOST=db` and `DB_PORT=5432`, not `localhost:5432` or a host-published port.

From **the calling container**:

```bash
# Replace api and db with your project's service names
docker compose exec -T api cat /etc/resolv.conf
docker compose exec -T api nslookup db
```

If the image lacks `nslookup`, try `getent hosts db` if `getent` is present, or run a debug container on the same network. **Do not run `nslookup db` on the host and conclude Compose DNS is broken**: the host is not part of the network's internal service DNS by default.

If the name is not found, verify the target service is running and shares a network with the caller. Also check aliases, actual service names, external network usage, and whether `dns`/`extra_hosts` interferes with lookups.

### B. Verify Network Attachment and Routes

```bash
docker compose ps -a
docker network ls
docker network inspect <actual-network-name>
```

`<actual-network-name>` is a placeholder to replace with the name from `docker network ls`. `docker network inspect` reveals endpoints, subnets, gateways, and project labels; this is the daemon's view. Inside the calling container, `ip addr` and `ip route` (when available) show the namespace's interfaces/routes. Compare both views.

If a service is attached to the wrong network, fix `services.*.networks` and redeploy with `docker compose up -d` so Compose applies the config change. **`docker compose restart` does not apply network attachment changes in Compose YAML**; the container may need recreation.

With `network_mode: none`, the container has no normal network connectivity. With `network_mode: host`, network namespaces/DNS/ports behave differently from bridge mode and cannot be inferred directly from the bridge lab above; availability also depends on the platform. With `internal: true` on a Compose-managed network, outbound access is restricted by design; check this whenever a service calls external registries or APIs.

### C. Test Target Port Connectivity Without Confusing Host Ports

Once the name resolves, connect to the target IP/name using the **container port**. In the lab, the check is:

```bash
docker compose -p netdiag-lab -f compose.yaml exec -T client \
  wget -T 3 -S -O - http://web:8000/
```

In other environments, depending on available tools, try `curl -v --connect-timeout 3 http://web:8000/` or `nc -vz -w 3 web 8000` from the calling container. Only use tools present in your debug image; a missing tool is not proof of a broken network. `ping` can fail due to ICMP/network policies even while TCP works, so never rely on `ping` alone.

Interpret results accurately:

- **Resolution fails:** focus on names and network membership.
- **Resolution succeeds, `connection refused`:** check whether the receiving process listens on the right port and binds the right interface.
- **Resolution succeeds, timeout:** inspect routing/firewalls, addresses, target health, and timeout durations.
- **HTTP returns errors:** inspect the application, auth, paths, backends, TLS, secrets, or dependencies.

### D. Confirm the Receiving Process Is Listening

An HTTP server binding only `127.0.0.1:8000` **inside the receiving container** can answer `curl localhost:8000` locally inside that container while rejecting connections from external containers. To serve other clients on the Compose network, the server normally must bind `0.0.0.0:8000` or the appropriate container interface IP.

In the lab, Python starts with `--bind 0.0.0.0` to demonstrate the right pattern. When debugging real services:

1. Read startup logs of the target service: which host/port is it listening on?
2. From **inside the target service**, test `127.0.0.1:<port>` to see if the app responds locally.
3. From **the calling service**, test `<service-name>:<container-port>`.
4. If the two results differ, focus on bind address, routing, network attachment, or packet-filtering policies.

Tools like `ss -lntp` and `netstat -lnt` only work if installed in the image. `docker compose logs <service>` and `docker compose ps` are usually safer starting points on minimal images.

### E. Check Readiness, Dependencies, and Application Protocol

Short-form `depends_on` helps Compose order startup, **not guarantee application readiness**. When a service must wait for a database or API, declare an appropriate healthcheck and use `depends_on.condition: service_healthy` where supported by Compose:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 12
```

This is a **standalone dependency snippet**, not a full API app and not meant for production databases. The plaintext password is for lab learning only; real projects need proper secrets management. Even with healthchecks, applications must implement retry/reconnect because databases can still restart or drop connections after the API starts.

When DNS and TCP both work yet HTTP/TLS still fails, check HTTP method, path, certificates, TLS/SNI domain names, reverse proxies, credentials, and app schemas. Never alter networks to mask a `401 Unauthorized` or HTTP `500`.

## 6. Debugging Inconsistent or Incorrect Service Name Resolution

### Multiple Networks and Multiple Aliases

A service can participate in multiple networks:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    networks:
      backend:
        aliases:
          - catalog-api
      monitoring: {}

networks:
  backend: {}
  monitoring: {}
```

Alias `catalog-api` is active on `backend`. A client sitting only on `monitoring` cannot expect `backend`'s `catalog-api` alias to resolve for it. If two services share the same alias on the same network, resolution may return either endpoint with no guaranteed order; when deterministic routing is required, assign unique aliases.

External networks shared across Compose projects can intentionally allow cross-project communication, while narrowing isolation. When duplicate-name errors occur, inspect actual networks and endpoints via `docker network inspect` before adding new aliases.

### `extra_hosts`, `dns`, Proxies, and Resolution Caching

- `extra_hosts` can insert static mappings into the container's `/etc/hosts`. Those mappings can override dynamic DNS intent; if a service IP changes on recreation, static entries go stale.
- `dns` and `dns_search` alter resolver settings. Only add custom DNS servers when you understand their impact on internal service lookup and external domains.
- `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY` can send client requests through a proxy instead of calling the service name directly. Inspect proxy settings on the caller when DNS resolves yet the app still reports connection errors.
- Some runtimes/libraries cache DNS results or keep long-lived TCP connections. After a target container is recreated, its IP can change; apps must respect TTLs and retry/reconnect. Generally use **service names**, never pinned container IPs.

When verifying, gather results from **the exact calling container**. Running `docker exec` into a different service or testing DNS from the host uses different namespaces, DNS configs, and proxies, leading to wrong conclusions.

## 7. Connecting Host, Containers, and External Services

| Source → Target | Common proper address | Notes |
| --- | --- | --- |
| Container `api` → container `db` on same Compose network | `db:5432` | Use service name and **container port**. |
| Host → container `web` publishing `127.0.0.1:18080:80` | `127.0.0.1:18080` | Host uses published port; never call Compose DNS name `web` directly from host. |
| Container → service on host (Docker Desktop) | `host.docker.internal:<port>` when platform supports | Environment-specific special hostname, **not** a Compose service name. |
| Container → host on Linux Engine | Can configure `extra_hosts: ["host.docker.internal:host-gateway"]` if Engine supports | Verify routes/firewall and actual IP; don't assume every host/daemon behaves like Desktop. |
| Container → Internet/registry | External hostname, suitable egress route/DNS | Check proxies, firewalls, upstream DNS, `internal` networks, and policies. |
| Container in Project A → service in Project B | Configured shared network and valid name/alias | Project networks are separate by default; sharing is an architectural choice with security impact. |

Example host-mapping definition for compatible Linux Engine environments:

```yaml
services:
  client:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Use this only when targeting a **host service**, not when connecting two Compose services. The host process still must listen on an address reachable by `host-gateway`; if the host process binds an interface unreachable from Docker networks, the special hostname alone will not solve it. This config differs from the main lab.

## 8. Symptom-Based Triage Guide

| Symptom | Common possibilities | Priority verification steps |
| --- | --- | --- |
| `api` calls `localhost:5432` and fails | `localhost` points back to `api` container | Change URL to `db:5432` if both share a network. |
| `nslookup db` fails to find name | No shared network, wrong name/alias, service has no endpoint, or custom DNS | Check `config`, `ps`, `network inspect`, and `/etc/resolv.conf` from caller. |
| DNS returns IP yet `connection refused` | Server bound `127.0.0.1` or wrong port, process not running | Check target logs/listeners; test actual container port. |
| DNS works yet connect times out | Routing/firewall, `internal` network, packet filtering, or unresponsive target | Check caller routes, network attachment, gateway, and timeout. |
| `api` calls `web:18080`, while host reaches that port | Confused host published port with container port | From containers, use `web:80` if publishing `18080:80`. |
| A service is `unhealthy`; callers fail | App unready, wrong healthcheck command, failed dependency | `docker compose ps`, `logs`, HTTP/TCP test from caller. |
| IP changed after `up --force-recreate` and client fails | Static IP or stale DNS cache/connection | Use service name, retry/reconnect, check aliases. |
| Two projects cannot call each other | Project-managed networks are distinct | If cross-project access is needed, design an external/shared network with proper permissions and ownership. |
| Host succeeds yet another container fails | Host uses published port; container uses wrong network or listener binds loopback only | Compare caller source, address, IP/port, and shared network. |
| Internal communication works yet no Internet | Upstream DNS, default route, proxy, or firewall; `internal` network | Inspect routes, external DNS, proxy env vars, and egress policy. |
| DNS resolves yet app returns `401` or `500` | Connection reached the application layer | Check auth/secrets, API paths, logs, and dependencies. |
| `ping` or `ss` unavailable in image | Minimal image omits tools or ICMP is blocked | Use built-in tools (`nslookup`/`wget`) or a diagnostic container on the same network. |

**Do not open public ports, disable firewalls, or grant `privileged` as a first reflex.** Those actions widen attack surface and mask network design mistakes. Layer-accurate diagnosis yields minimal, sufficient fixes.

## 9. Diagnostic Workflow for Projects and CI

1. **Record caller, target, and error:** service name, hostname, scheme, container port, timestamp, exact error code; avoid vague descriptions like "won't connect."
2. **Confirm daemon/project:** `docker context show`, `docker compose version`, project name, effective Compose files, and profiles; avoid inspecting the wrong environment.
3. **Check service lifecycle:** `docker compose ps -a`, healthchecks, and logs for both caller and target. A `running` container does not imply readiness.
4. **Check network attachments:** caller and target must share a network to use service names; inspect external/internal networks, aliases, and `network_mode`.
5. **Check DNS from caller:** `nslookup <service>` or equivalent, verifying against actual network endpoints; never judge from host DNS.
6. **Check routes and ports:** `ip route` or available tools, testing TCP/HTTP to service name **and container port**, without confusing host ports.
7. **Check listeners and readiness:** target listens on the right interface and protocol, healthcheck is valid, caller timeouts/retries are sufficient.
8. **Check changeable configs:** `environment`, `env_file`, secrets, proxies, TLS, `extra_hosts`, or DNS caches. When modifying container networks/ports/env, run `docker compose up -d` to apply; plain `restart` does not recreate.
9. **Verify end-to-end:** execute a real query over the network, review logs/tracing, and test recreating the target service; never rely on a single `ping`.
10. **Clean up lab and preserve data:** `docker compose down` on the right project; never delete volumes/databases to fix communication bugs.

In CI, run healthchecks/connectivity tests from a **test service on the same network** rather than calling Compose hostnames from the runner host expecting them to resolve. If a job tests via HTTP, wait for backend healthchecks and use bounded timeouts/retries; a started container does not prove an API returns valid responses.

### Concise Lab Commands

```bash
# 1. Inspect config and state
docker compose -p netdiag-lab -f compose.yaml config --quiet
docker compose -p netdiag-lab -f compose.yaml ps -a

# 2. Test DNS and connectivity from the caller itself
docker compose -p netdiag-lab -f compose.yaml exec -T client nslookup web
docker compose -p netdiag-lab -f compose.yaml exec -T client wget -T 3 -S -O - http://web:8000/

# 3. Inspect network and target logs
docker network inspect netdiag-lab_front
docker compose -p netdiag-lab -f compose.yaml logs --tail=50 web

# 4. Clean up the lab stack cleanly
docker compose -p netdiag-lab -f compose.yaml down
```

## 10. Checklist and Self-Check Questions

- [ ] Always identify **the calling container** when running `nslookup`, checking routes, or testing TCP.
- [ ] Know that Compose DNS resolves service names on shared networks, not on the host by default.
- [ ] Distinguish service name, container IP, network alias, hostname, and `container_name`.
- [ ] Know that containers use **container ports**, while the host uses **published host ports**.
- [ ] Know that `localhost` inside a container is not another service's address.
- [ ] Know how to inspect `docker compose ps`, logs, `/etc/resolv.conf`, `docker network inspect`, and route tables.
- [ ] Separate `ENOTFOUND`, `connection refused`, timeouts, and HTTP errors to pick the right diagnostic step.
- [ ] Verify the target process listens on an appropriate interface and its healthcheck reflects readiness.
- [ ] Understand that `depends_on` does not replace application retry/reconnect.
- [ ] Never hardcode IPs that can change after recreation, open public ports carelessly, or delete volumes to fix DNS errors.

**Question 1:** `web` publishes `18080:80`. `client` shares a Compose network with `web` and needs to call HTTP. Choose `http://web:18080` or `http://web:80`? **`http://web:80`**, because two containers communicate via the receiving container's internal port; `18080` is the host port.

**Question 2:** `client` runs `nslookup web` successfully, yet `wget http://web:8000` returns `connection refused`. Is DNS broken? **There is no evidence DNS is broken.** Check whether the target process is listening on port `8000` on the right interface, whether the service is ready, and whether network policies reject the connection.

**Question 3:** `outsider` in the lab cannot find `web`, while `client` can. Should you edit `outsider`'s `/etc/hosts` to point to `web`'s current IP? **No.** First confirm the isolation intent; if communication is genuinely needed, design both services to join a shared network with proper permissions instead of hardcoding an IP that changes on recreation.

**Question 4:** The database was healthy at startup, then the container was recreated and got a new IP. `api` still uses the old IP and loses connection. What should you do? **Switch to service name `db`, handle retry/reconnect, and respect DNS TTL/caching**, instead of trying to pin the container IP.

**Conclusion:** Debugging Docker Compose inter-service communication is most effective when following a verifiable chain: **correct project and network → DNS from caller → routes → port/listener → application protocol and readiness**. Service names solve identification on the network, without replacing routing, access permissions, or readiness. Only after pinpointing the failing layer should you edit the Compose file, recreate containers, or adjust application configs.
