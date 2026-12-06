# Distinguishing `expose` from `ports` and Internal Connectivity Mechanisms

## 1. Why Can a Container Port Be Reachable from One Place but Not Another?

When writing Docker Compose, you often encounter lines that look similar numerically yet mean completely different things:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"

  cache:
    image: redis:7-alpine
    expose:
      - "6379"
```

Here, Nginx listens on **port 80 inside the container**, while a user on the Docker host connects via **`127.0.0.1:8080`** thanks to `ports`. Redis listens on **port 6379 inside the container**; `expose` does not create a host port for connecting via `127.0.0.1:6379`. Another container on the same Docker network can still reach Redis using the service name `cache:6379`.

More importantly: **containers can communicate over the internal Compose network even when a service declares neither `expose` nor `ports`**, provided they share a network, the process is listening on an appropriate address, and network rules allow it. `expose` is not a required “port-opening switch” for containers to call one another.

This lesson belongs to the **Ports and Access** chapter in the **DEVOPS_DOCKER_COMPOSE** module. Lesson objectives:

1. Distinguish **container port**, **host port**, `ports`, `expose`, and Dockerfile `EXPOSE`.
2. Trace the path of an HTTP request from the host versus a request from another service on the same Compose network.
3. Use **service name + container port** to design internal connectivity between web, API, Redis, or databases.
4. Choose appropriate port publishing for development, CI, and single-host deployments, including binding to `127.0.0.1`.
5. Verify using `docker compose ps`, `docker compose port`, `exec`, `curl`, and diagnostic commands instead of guessing from YAML.
6. Identify host port conflicts, wrong bind addresses, misconfigured healthcheck endpoints, unshared networks, and risks of exposing databases/secrets.

> **Practice scope:** Docker Compose V2 on a single Docker Engine, using a dedicated lab project. Data cleanup commands apply only to test volumes; do not apply them directly to production stacks.

## 2. Three Foundational Concepts

### 2.1. The Container Port Is Where the Process Actually Listens

A process inside a container opens a socket—for example, Nginx listening on TCP port `80` or Redis listening on TCP port `6379`. These numbers belong to the **container's network namespace**; they are not automatically ports published by the Docker host.

For instance, an API service listens on `0.0.0.0:3000` inside its container. Other containers on the same network can call `http://api:3000`. A user on the host **cannot** automatically call `http://127.0.0.1:3000`, unless a port mapping or dedicated network path permits it.

**`0.0.0.0` here is the bind address *inside the container*.** If the application listens only on `127.0.0.1:3000` inside the container, another container connecting via the service's network IP normally **cannot connect**, even if you declare `expose: ["3000"]` or `ports: ["3000:3000"]`.

### 2.2. `ports` Publishes a Container Port to the Docker Host

Commonly seen short syntax:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Reading left to right:

```text
127.0.0.1 : 8080 : 80
    |        |     |
  host IP  host   container
           port    port
```

The left part is the bind IP on the **Docker host**, the middle is the **host port**, and the right is the **container port**. When accessing `http://127.0.0.1:8080` on that host, Docker forwards traffic to Nginx inside the container on port `80` (assuming the container and process are ready).

`ports` does not force an application to listen on the right port automatically; the application must be configured and started cleanly first. In addition, firewalls, network policies, the OS, and network routing can affect reachability.

### 2.3. `expose` Documents Internal Ports—It **Does Not Publish Host Ports**

```yaml
services:
  cache:
    image: redis:7-alpine
    expose:
      - "6379"
```

`expose` indicates ports intended for connections within the container network; it **does not** create a host port mapping. However, it also **does not act as a firewall/ACL for the Docker network**: another service on the same network can still reach other ports that a process is listening on even if those ports are not listed in `expose`.

On a standard Compose network, whether containers can reach each other depends mainly on:

- Sharing a network over which containers can communicate.
- Proper DNS or IP resolution of the service name.
- The application listening on the **container port** and an appropriate network address.
- No blocking policy at the network or application layer.

Thus, `expose` serves to **declare/document ports**, not as a mandatory step to “open a path” between two services.

## 3. Comparison of `ports`, `expose`, and Omitting Both

| Service declaration | Is a host port published? | Can services on the same network connect? | Example |
| --- | --- | --- | --- |
| `ports: ["127.0.0.1:8080:80"]` | **Yes**, on host loopback port 8080 | **Yes**, via `web:80` if the process is listening | Web service for development |
| `ports: ["8080:80"]` | **Yes**, on host addresses per Docker/platform settings, often broader than loopback | **Yes**, via `web:80` | API needing access from outside the host |
| `expose: ["6379"]` | **No** | **Yes**, via `cache:6379` if the service is listening | Internal Redis |
| Neither `ports` nor `expose` | **No** via Compose publishing | **Yes**, if sharing a network and the service is listening | Private worker or API |
| Dockerfile has `EXPOSE 80`, Compose has no `ports` | **No** automatically | **Yes**, if network and application allow | Unpublished Nginx image |

“Can connect” in the table describes **network-level reachability**, not a guarantee that the application will always return a successful response. For example, an unready database, invalid credentials, or a crashing service will still cause connections to fail.

**Do not confuse** `expose` with host port publishing: `expose: ["6379"]` is **not equivalent** to `ports: ["6379:6379"]`. Publishing Redis or PostgreSQL to the host can expand the attack surface and is usually unnecessary for communication among services in the same stack.

## 4. Two Different Network Paths

Suppose project `sample` has `web` running Nginx on port 80 and `client` running an HTTP task. `web` publishes host port 8080:

```mermaid
flowchart LR
    H["Browser / curl on Docker host<br/>127.0.0.1:8080"]
    P["Docker publish<br/>host 8080 → container 80"]
    subgraph N["Compose network: sample_default"]
      W["Service web<br/>Nginx :80"]
      C["Service client"]
    end
    H --> P --> W
    C -->|"http://web:80"| W
```

**Path 1 — from the Docker host:**

```text
host:127.0.0.1:8080  →  Docker port mapping  →  web-container:80
```

**Path 2 — from a container on the same network:**

```text
client-container  →  Service DNS "web"  →  web-container:80
```

Path 2 **does not pass through host port 8080**. When `client` sends a request to `http://web:80`, it uses Compose DNS and the internal network. Internal connectivity continues to work even if you completely remove `ports` from `web`.

### Why Is `localhost` a Common Mistake?

From **inside container `client`**, `localhost` or `127.0.0.1` points to **container `client` itself**, not container `web`. Therefore:

```text
From Docker host:      http://127.0.0.1:8080   (published host port)
From client container: http://web:80            (service name + container port)
From client container: http://localhost:8080    (usually WRONG target)
```

The same holds when an application has `api` and `db`: database connection strings are normally `db:5432` (PostgreSQL) or `cache:6379` (Redis) on the shared network, **not** `localhost:<host-port>`.

### Service DNS and Network Scope

Compose provides service-name DNS resolution on the containers' shared network. A service can belong to multiple networks and is only discoverable from containers attached to an appropriate network. Not every container on the same Engine automatically sees every service.

If alternate names are needed, use `networks.<network>.aliases`. To isolate stacks, use separate project names and separate networks. However, do not assume project names block all connections if projects intentionally attach to a shared `external` network.

## 5. Port Declaration Syntax in Compose

### 5.1. Short Form of `ports`

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "8080:80"                  # host 8080 -> container 80
      - "127.0.0.1:8081:80"        # host loopback 8081 -> container 80
```

**The example above only illustrates syntax; do not publish two unnecessary ports in a lab.** Double quotes keep YAML treating port mappings as strings, avoiding unintended type parsing.

If you omit the host IP as in `"8080:80"`, Docker usually binds the port on host addresses per Engine network settings. Depending on the environment, this can make the service **reachable from other devices** if firewalls and routing permit. Do not use default binding for internal databases without a clear need.

Specifying protocol:

```yaml
ports:
  - "8080:80/tcp"
  - "5353:53/udp"
```

TCP is the default when neither `/udp` nor `/tcp` is written. TCP and UDP are distinct protocols; publishing UDP alone does not open the corresponding TCP port.

### 5.2. Long Form of `ports`

Equivalent to `"127.0.0.1:8080:80"`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
```

- `target`: port **inside the container**.
- `published`: port **on the Docker host**.
- `host_ip`: host address to bind.
- `protocol`: `tcp` or `udp`.

Long syntax is especially clear with multiple port mappings or variable interpolation. Specific features may depend on Docker Engine and Compose versions.

### 5.3. Dynamic Host Ports

Configuration:

```yaml
ports:
  - "80"
```

instructs Docker to publish container port 80 to an **auto-assigned host port** rather than pinning 8080. After the service starts, look up the actual host port with:

```bash
docker compose -p my-project port web 80
```

This command is illustrative syntax when project `my-project` has a matching `web` service. Never guess which host port the Engine will pick. Dynamic ports are useful for parallel test jobs on one host, provided test tooling **reads back the actual address/port**.

### 5.4. Dockerfile `EXPOSE` and Compose `expose`

In a Dockerfile:

```dockerfile
FROM nginx:stable-alpine
EXPOSE 80
```

`EXPOSE 80` documents the port the application in the image is expected to use; by itself it **does not publish a port to the host**. Similarly, `expose: ["80"]` in Compose does not turn port 80 into a host port.

Do not mistake `EXPOSE` for a command that starts a listener: if Nginx is not running or not listening on port 80, connections still fail. Conversely, an application can listen on a port even if the Dockerfile has no `EXPOSE`; containers on the same network can still connect if the network allows it.

## 6. Four-Service Lab: Publish, `expose`, and Connecting Without Declaring Ports

The lab uses:

1. `web`: Nginx published on host loopback `127.0.0.1:8094`.
2. `private-web`: Nginx **with neither `ports` nor `expose` in Compose**, serving only the internal network.
3. `cache`: Redis with `expose: ["6379"]` but **no `ports`**.
4. `client`: BusyBox on the same network, testing calls to both web services and Redis.

All four sit on network `app_net`. Redis uses a named volume to retain test data, emphasizing that **port configuration is not a data persistence mechanism**.

### 6.1. Prerequisites and Configuration File

Requires a running Docker Engine, Compose V2 installed, and ability to pull `nginx:stable-alpine`, `redis:7-alpine`, and `busybox:1.36`. Create a dedicated directory such as `compose-ports-lab/` and save `compose.yaml`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8094:80"
    networks:
      - app_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  private-web:
    image: nginx:stable-alpine
    # Intentionally omit both ports and expose.
    networks:
      - app_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    expose:
      - "6379"
    volumes:
      - cache_data:/data
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  client:
    image: busybox:1.36
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    depends_on:
      web:
        condition: service_healthy
      private-web:
        condition: service_healthy
      cache:
        condition: service_healthy
    networks:
      - app_net

networks:
  app_net:

volumes:
  cache_data:
```

**Key points about this configuration:**

- `web` has both an access path via **host port 8094** and an internal path `web:80`.
- `private-web` publishes no port. The Nginx image may declare `EXPOSE 80` in its Dockerfile, yet that **does not** create a host mapping; `client` still reaches `private-web:80` on the network.
- `cache` with `expose: 6379` also has no host mapping; `client` can connect to `cache:6379` because they share a network.
- `client` needs neither `ports` nor `expose` because it actively **sends** requests to other services.
- `depends_on: service_healthy` coordinates startup. Healthchecks verify basic readiness; they do not replace retries/timeouts in real applications.
- `cache_data` is a named volume storing Redis AOF data; changing port mappings or recreating containers should not delete the volume.

### 6.2. Validate and Start

Run inside the directory containing `compose.yaml`:

```bash
docker compose -p ports-lab config --quiet
docker compose -p ports-lab up -d --wait
docker compose -p ports-lab ps
```

The `-p ports-lab` flag pins the Compose project name, avoiding interference with other stacks on the same Docker Engine. If your Compose V2 does not support `--wait`, run `up -d` and watch `ps` and `logs` until services become healthy.

In `ps` output, you will see `web` with a mapping like `127.0.0.1:8094->80/tcp`, whereas `private-web` and `cache` **have no host-published mapping like `HOST:PORT->CONTAINER:PORT`**. Some images with Dockerfile `EXPOSE` cause the `PORTS` column to still show `80/tcp` or `6379/tcp`; **this is not evidence of publishing to the host**.

### 6.3. Check the Actual Published Port

```bash
# Check web's mapping: where is container port 80 published?
docker compose -p ports-lab port web 80

# Check containers and ports for the project
docker compose -p ports-lab ps

# Access from the host itself via the loopback host port
curl -sS http://127.0.0.1:8094/
```

Expected results:

- `docker compose port web 80` returns the published host address and port, typically `127.0.0.1:8094`.
- `curl` returns Nginx's default welcome HTML.
- `web` shows `running/healthy`.

On Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; use `curl.exe` for standard curl CLI behavior. Docker Desktop and Docker Engine on Linux may differ in how traffic is forwarded between the host and container network, but the `host port → container port` logic in Compose remains what to verify.

### 6.4. `client` Calls `web` Using the **Container Port**, Not the Host Port

```bash
# Resolve the service name on the Compose network
docker compose -p ports-lab exec -T client nslookup web

# Access Nginx via service DNS and container port 80
docker compose -p ports-lab exec -T client wget -qO- http://web:80/
```

HTTP should return the Nginx page even though `web` is published on host port **8094**. The DNS name used is `web` and the port is **80**, not `8094`.

You do not need and should not send callers inside a container to `http://localhost:8094`, because `localhost` there is container `client` itself. When a program inside a container needs to call another service's API, use the service name on the shared network.

### 6.5. `private-web` Proves Neither `ports` Nor `expose` Is Needed

```bash
docker compose -p ports-lab exec -T client nslookup private-web
docker compose -p ports-lab exec -T client wget -qO- http://private-web:80/
```

Expected result: `client` still fetches the Nginx page. **`private-web` declares neither `ports` nor `expose` in Compose**, so this success directly proves that the internal network and the application's listener are the actual communication mechanism.

Cross-check with:

```bash
docker compose -p ports-lab ps
```

There is no **host port mapping** for `private-web`. That does not mean a Docker host on every platform is strictly unable to reach a container's private IP by any means; it simply states that **Compose did not publish this service's port to the host**.

### 6.6. `cache` Proves `expose` Does Not Mean Publish

`cache` declares `expose: ["6379"]` and no `ports`. From `client`, try sending a Redis PING command over TCP:

```bash
# BusyBox includes nc; send a Redis PING over the internal network
printf 'PING\r\n' | docker compose -p ports-lab exec -T client nc -w 3 cache 6379
```

Expected output is a Redis protocol reply such as:

```text
+PONG
```

If your BusyBox build lacks the `nc` options shown, check `nc --help` inside `client` or use a diagnostic container with the appropriate TCP utility. You can test Redis on its own with:

```bash
docker compose -p ports-lab exec -T cache redis-cli PING
```

However, running `redis-cli` **inside `cache` itself** only proves Redis answers locally; to verify **inter-container** connectivity, run the TCP test from `client` or another container on the same network.

Verify whether a host port is published:

```bash
docker compose -p ports-lab ps

# When unpublished, querying the host mapping reports no public port
docker compose -p ports-lab port cache 6379
```

`port cache 6379` may find no mapping and exit with an error; **this is the expected result** because `expose` creates no host mapping. Do not treat `docker compose port`'s output as evidence that Redis is not listening on port 6379 inside the container.

### 6.7. Comparing the Three Services

| Service | Compose declaration | Called from host via published port | Called from `client` on `app_net` |
| --- | --- | --- | --- |
| `web` | `ports: ["127.0.0.1:8094:80"]` | `127.0.0.1:8094` | `web:80` |
| `private-web` | Neither `ports` nor `expose` | No port published by Compose | `private-web:80` |
| `cache` | `expose: ["6379"]` | No port published by Compose | `cache:6379` |

**Lab conclusion:** Every service in the table can serve internal connections despite three different declarations. Only `web` has a host port mapping. What decides internal connectivity is **a shared network, service DNS, a listener, and the application port**, not `expose`.

## 7. Updating Configuration and Re-running `up`

To observe the Compose lifecycle, modify **only `web`'s `ports` line** in `compose.yaml`:

```diff
   web:
     ports:
-      - "127.0.0.1:8094:80"
+      - "127.0.0.1:8095:80"
```

Ensure `127.0.0.1:8095` is unused. Keep container port **80** and the configs of `private-web`, `cache`, and `client` unchanged.

Run:

```bash
docker compose -p ports-lab config --quiet
docker compose -p ports-lab up -d --wait
docker compose -p ports-lab ps
docker compose -p ports-lab port web 80
curl -sS http://127.0.0.1:8095/
docker compose -p ports-lab exec -T client wget -qO- http://web:80/
```

Expected outcomes:

- `web` will usually be **recreated** to apply the new host port; you can verify by comparing container IDs before and after via `docker compose -p ports-lab ps -q web`.
- The host port is now published on **8095**.
- `client` **still calls `http://web:80/`**, because the container port and service name did not change.
- `cache` does not need to be recreated, and data in its volume is not deleted simply because `web`'s port changed.

**Do not confuse `restart` with `up`:** `docker compose restart web` only restarts the existing container and does not apply `ports` edits just made in YAML. For Docker to apply a new port mapping, you normally run `up` so Compose recreates container `web`.

If `http://127.0.0.1:8094/` still responds after the update, another service on the host may be holding that port. Check `docker compose port web 80` and `ps` rather than drawing conclusions solely from whether the old URL responds.

## 8. Configurations by Purpose: Dev, CI, Deployment

### 8.1. Laptop Development: Restrict Publishing to Loopback

For a web app opened in the browser of the development machine itself:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

If databases and caches are only used by an API in the same Compose project, **do not publish them**:

```yaml
services:
  api:
    image: example/api:1.0  # illustrative only, not a lab image
    environment:
      REDIS_HOST: cache
    networks:
      - backend

  cache:
    image: redis:7-alpine
    networks:
      - backend

networks:
  backend:
```

`api` can call `cache:6379` on `backend`, even though `cache` declares neither `expose` nor `ports`. In this example, the API image is a placeholder; real applications must configure Redis credentials appropriately and retry on transient network drops.

Binding a host port to `127.0.0.1` helps limit direct reachability from external network interfaces in standard Docker setups, **yet it is not a complete security measure**. You must consider Docker version, network mode, firewalls, and proxy layers; older versions/environments have had exceptions regarding reachability of published loopback addresses.

### 8.2. CI Integration Testing: Prefer Internal DNS

CI typically needs an API + database + cache + test runner stack within the same project. The test runner can call `api:3000`, `db:5432`, and `cache:6379` over the Compose network **without publishing these services to the host**.

Advantages:

- Reduces port conflicts between parallel jobs on the same Docker Engine.
- Reduces unintended exposure of databases/caches.
- Uses stable service names; no need to know container IPs or chosen host ports.
- Can combine `depends_on: condition: service_healthy` to coordinate startup, then let the test runner return an appropriate exit code.

If a runner outside the Docker network must reach the API from the Docker host, publish a distinct host port **per job**, or use a dynamic host port and retrieve it via `docker compose port api 3000`. Using different `-p` names per job is necessary, yet **does not prevent host port conflicts** if multiple jobs all publish `8080:3000`.

### 8.3. Single-Host Deployment: Intentional Publishing

A common architecture:

```text
Internet / permitted network
          |
          v
Reverse proxy / ingress on host or in container
          |
          v
API service (internal network)
          |
          +----> Database (no host port published)
          +----> Redis (no host port published)
```

Which ports are published depends on where the reverse proxy runs and the actual architecture:

- If the reverse proxy runs **outside Compose** on the host, it needs a supported path to the upstream (e.g., API port bound to loopback only).
- If the reverse proxy runs **inside Compose on a shared network** with the API, the proxy can call `api:<container-port>`, and only the proxy needs to publish a port to the host.
- Databases and Redis should restrict access under least privilege. Even without publishing, authentication, secrets, network isolation, permissions, and backups are still required.

**Do not treat `expose` as a firewall.** To separate access domains, consider creating dedicated networks, limiting which services join each network, controlling inbound/outbound traffic per environment, and using auth/TLS as needed. An `internal: true` flag on a network definition deals with isolating a network from external access, **completely different** from `expose:` on a service; test its impact on DNS, Internet egress, and services needing package updates before applying it.

## 9. Special Scenarios to Understand

### 9.1. Multiple Replicas and Fixed Host Ports

Suppose you want to run:

```bash
docker compose up -d --scale web=3
```

If all three replicas try to publish **the same host IP:port `127.0.0.1:8080`**, Docker cannot bind one host socket to three containers in the standard way. To scale, design an appropriate load balancer/reverse proxy or use dynamic host ports (if each replica genuinely requires its own mapping).

Do not try to solve scaling issues by assigning a fixed `container_name` to a service: `container_name` also **prevents Compose from scaling a service beyond one container**.

### 9.2. `docker compose run` and `ports`

`docker compose run web ...` creates a **one-off** container and **does not publish the service's ports** by default. If you genuinely want a one-off container to use the service's `ports`, use `--service-ports` or an explicit publish flag. Do not confuse `run` with `up` when testing HTTP reachability from the host.

### 9.3. `network_mode: host`

In host network mode (depending on platform and Docker support), the container shares the host's network namespace rather than using an isolated bridge network as in the lab. When using host network mode, `ports` does not perform bridge-style mappings and combining `ports` with `network_mode: host` is not a valid Compose configuration.

This mode is not a “fix for `expose` errors”; it changes assumptions around service DNS, isolation, and security. Use it only with a clear requirement, explicit platform support, and thorough connectivity testing.

### 9.4. Private Networks and External Networks

Two services on **two separate networks** cannot automatically discover each other by service name. If two Compose projects intentionally attach to a shared `external` network, services on it can interact over that network. Hence:

- `-p` determines **project** identity; it does not create an absolute barrier if you share resources across projects.
- `ports` determines **publishing to the host**; it does not determine network membership.
- `expose` does not grant or deny access across networks.

Security boundaries must rely on network topology, authentication, firewalls, and actual configuration—not merely three YAML keys.

### 9.5. Correct Port and Protocol Do Not Mean App Ready

Docker may publish `8080:80` as soon as the container is created, yet if Nginx is not ready or its healthcheck fails, requests will still fail. With applications using PostgreSQL/Redis:

- `depends_on: condition: service_started` only checks container start.
- `depends_on: condition: service_healthy` waits for a properly declared healthcheck.
- Applications should still implement retries with reasonable timeouts because dependencies can drop connections at runtime.

Never use “the port is open” as a substitute for application smoke tests and healthchecks.

## 10. Troubleshooting When Unreachable

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `curl http://127.0.0.1:8094` refused | `web` not running, not ready, publishing error, or different host port | `docker compose ps`, `port web 80`, `logs web` |
| Host cannot reach `cache:6379` | `cache` is a Docker internal DNS name, not a default host DNS name | Run `docker compose exec client ... cache 6379` on the network; publish only if needed |
| `expose: 6379` set yet host `localhost:6379` fails | `expose` does not publish a host port | Check `ps` and `docker compose port cache 6379` |
| `private-web` lacks `expose` yet `client` connects | Normal behavior on a Compose network | Confirm both services share a network and Nginx listens on port 80 |
| `client` calling `localhost:8094` fails | `localhost` is container `client`, not the host or `web` | Call `http://web:80` over the shared network |
| `client` calling `web:8094` fails | `8094` is the **host port**, not Nginx's port inside the container | Call `web:80` |
| `web` DNS fails to resolve from another container | Containers do not share a network or wrong service name | Check `networks`, `config`, `nslookup web` from client |
| DNS resolves yet connection refused | App listens only on `127.0.0.1` in container or wrong container port | Inspect socket/listen and app config; bind `0.0.0.0` where appropriate |
| `up` reports “port is already allocated” | Host IP:port already bound by another process/container | Change host port or free **the right** conflicting process/container |
| Service healthy yet business test fails | Healthcheck checks too narrow a condition | Inspect endpoints, auth/secrets, database, migrations, and business flow |
| Two CI jobs interfere | Shared host port, project name, or external network/volume | Use distinct projects, dynamic/distinct host ports, avoid unintended shared resources |
| Edited `ports` then `restart` keeps old mapping | Restart does not recreate containers | Run `config` then `up -d` to apply the new mapping |
| Reachable from host but not from another machine | Bound to loopback, firewall, NAT, or network denies traffic | Check host bind IP and access policy; do not widen exposure unintentionally |

### Safe Investigation Command Set

```bash
# Interpolated Compose model
docker compose -p ports-lab config

# Service status, image, and port mapping column
docker compose -p ports-lab ps

# Published host address of container port 80
docker compose -p ports-lab port web 80

# DNS and HTTP directly from client container on shared network
docker compose -p ports-lab exec -T client nslookup web
docker compose -p ports-lab exec -T client wget -qO- http://web:80/

# Logs and healthcheck via Compose status
docker compose -p ports-lab logs --tail=50 web
docker compose -p ports-lab logs --tail=50 cache
```

If using multiple `-f` files, `--env-file`, or a different Docker context, pass the **exact same options** to diagnostic commands as used during `up`. `config` can print interpolated sensitive values; never post outputs containing secrets to public spaces.

## 11. Self-Check Exercises

### Exercise 1. Read the Mapping

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:9010:3000"
```

The application inside the container listens on `0.0.0.0:3000`. Which URL is right when running `curl` **on the Docker host**, and which URL should be used from service `test` on the same network?

**Suggested answer:** From the host use `http://127.0.0.1:9010`; from `test` use `http://api:3000`. `9010` is the host port and `3000` is the container port. The API image is illustrative and will not run without a real image.

### Exercise 2. Does `expose` Open a Host Port?

```yaml
services:
  db:
    image: postgres:16
    expose:
      - "5432"
```

A developer tries `localhost:5432` from the host and cannot connect. Did `expose` fail to “open the port”?

**Suggested answer:** No. `expose` does not publish a host port. If the API is on the same network, call `db:5432`. If host tools truly need DB access, design publishing explicitly (preferring loopback and proper authentication), rather than substituting `expose` for `ports`.

### Exercise 3. Reachable Without Either Field

Service `worker` listens on TCP port `5000` on `0.0.0.0` with neither `ports` nor `expose`. Can service `api` on the same network call `worker:5000`?

**Suggested answer:** Yes, provided the process is running and no network/app policy blocks it. Internal Docker networks allow services to communicate over listening ports without requiring `expose`.

### Exercise 4. Binding Only to Loopback Inside the Container

An API has `ports: ["8080:3000"]`, yet the process inside the container only listens on `127.0.0.1:3000`. Why can requests from the host or other containers fail?

**Suggested answer:** `ports` forwards to the container's network IP address, while the process listens only on **container-internal** loopback. Update the app to bind `0.0.0.0:3000` as appropriate; adding `expose` will not fix the listener.

### Exercise 5. Two Parallel CI Jobs

Jobs A and B run on the same Engine, each with its own project name, yet both declare `ports: ["8080:80"]`. Are they guaranteed to run concurrently? What are the alternatives?

**Suggested answer:** No. Host port 8080 can collide despite separate project names. If the test runner shares the network, do not publish. If the runner is on the host, assign separate host ports or dynamic ports queried via `docker compose port`.

### Exercise 6. What Is Needed to Change a Port?

`web` is running with `8094:80`. You edit it to `8095:80` and run `docker compose restart web`. Why does the host still show the old mapping?

**Suggested answer:** `restart` does not recreate the container to apply the new mapping config. Run `docker compose up -d` with the right project/file; verify with `ps` and `port web 80`.

### Exercise 7. Designing a Production Stack

A stack has a reverse proxy, API, PostgreSQL, and Redis. Services sit on appropriate networks, the API connects to DB/Redis, and external users only need HTTPS on the reverse proxy. Which ports should be published?

**Suggested answer:** Only ports that must accept external traffic—typically HTTPS on the reverse proxy (and HTTP if redirecting), with proper firewalls/TLS/auth. The proxy calls the API over the internal network; the API calls `db:5432` and `cache:6379`; do not publish DB/Redis unless there is a specific requirement. Protect secrets and volume data independently of `expose`.

## 12. Lab Cleanup and Checklist

After finishing the lab, if you want to keep the test Redis data for later, run:

```bash
docker compose -p ports-lab down
```

`down` removes containers and networks belonging to the project while **preserving the named volume `cache_data` by default**. Only if you are sure the **lab-only** data may be erased, use:

```bash
# For lab project only; may delete volume data
docker compose -p ports-lab down --volumes
```

Never run `down --volumes` on a production stack just to “close a port”. To stop publishing a port, edit `ports` and apply via `up` with the updated configuration; deleting data is a completely separate decision.

Self-check:

- [ ] I can distinguish **host IP**, **host port**, and **container port** in `ports`.
- [ ] I understand `ports` publishes a host port, whereas `expose` and Dockerfile `EXPOSE` **do not** publish a host port.
- [ ] I know a container **without `expose`** can still serve other services on a shared network.
- [ ] I use service names and **container ports** for inter-container connections and do not confuse them with `localhost`.
- [ ] I verify that applications listen on the right network address, especially `0.0.0.0` when accepting connections from other containers.
- [ ] I use `docker compose port` and `ps` to confirm mappings rather than guessing from the `PORTS` column alone.
- [ ] I prefer loopback binding for dev tools used only on the host, and protect access with additional network/application controls.
- [ ] I avoid fixed host ports across parallel CI jobs, or explicitly assign separate ports.
- [ ] I know `restart` does not apply new `ports` mappings; `up` and verification are required.
- [ ] I do not treat `expose` as a firewall or a substitute for authentication/secrets.
- [ ] I understand port configuration does not manage volume data; proper retention/deletion/backup policies are in place.

**Key takeaway:** **`ports`** creates an access path from the Docker host to the container port; **`expose`** only documents internal ports and **does not publish to the host**. For services on the same Compose network, use **service DNS + container port** and ensure processes listen on an appropriate address—**`expose` is not required for connectivity to work**. Designing this boundary clearly makes multi-container apps easier to test, less prone to conflicts, and less likely to expose services unintentionally.
