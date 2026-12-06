# Accessing Host Services Using the Mechanism Appropriate for Your Runtime Environment

## Lesson Objectives

After this lesson, you will be able to:

- Clearly distinguish **a container accessing a service running on the host** from **the host accessing a service running in a container**, and explain why the two directions do not use the same address.
- Explain what `localhost`/`127.0.0.1` means inside ordinary container networks and know when to use **service names**, `host.docker.internal`, a reachable host address, or `network_mode: host`.
- Choose the host-access approach suited for Docker Desktop on macOS/Windows, native Linux Docker Engine, WSL 2, CI, or a remote Docker daemon.
- Use `extra_hosts` with `host-gateway` when needed on Linux, understanding the difference between **name resolution**, **routing**, **listening addresses**, and **firewalls**.
- Verify both container → host and host → container paths via HTTP, `docker compose config`, `run`, `ps`, `port`, and network inspection commands.
- Identify security risks of binding host services to all interfaces, sharing network namespaces, or relying on hardcoded IPs.

This lesson belongs to the **Networking and Name Resolution** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module teaches how to use Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; build reproducible development or integration testing stacks; and manage dependencies, secrets, persistent data, and runtime failures. Connecting to a service **not running in Compose**—such as a local database, mock HTTP server, debug server, or proxy on the host—is a common need, yet the connection method depends on the platform and where the Docker daemon actually runs.

## 1. First Question: Who Is Connecting to Whom?

Identify the **connection source** and **connection destination** before choosing an address.

```text
                     HOST MACHINE / OPERATING SYSTEM
           +----------------------------------------+
           | Browser                      Mock API  |
           | curl http://localhost:8080   :8765     |
           |       |                        ^       |
           +-------|------------------------|-------+
                   |                        |
          A: host -> container      B: container -> host
                   |                        |
           +-------v------------------------|-------+
           |         Docker / Compose network       |
           |  [web :80]      [api] -------+         |
           |                  |                     |
           |                  +----> [db :5432]     |
           +----------------------------------------+
```

There are **three** distinct cases:

| Direction | Example | Preferred mechanism |
| --- | --- | --- |
| **A. Host → container** | Opening containerized Nginx from a browser on the machine running Docker Desktop/Engine | Declare `ports: ["127.0.0.1:8080:80"]`; on the host, access `http://127.0.0.1:8080`. |
| **B. Container → host** | Container calling a mock API running on the dev machine at port 8765 | Docker Desktop: `host.docker.internal:8765`; Linux Engine: name mapped via `extra_hosts` and `host-gateway`, or a reachable host address. |
| **C. Container → container** | API calling PostgreSQL on the same Compose network | Use the **service name** and internal port, e.g., `db:5432`, without detouring through host ports. |

**Choose direction C when both components run in Compose.** Choose direction B when the target service genuinely is a process **outside containers on the host**. Do not switch all connections to `host.docker.internal` merely because `localhost` did not work.

Sources: [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) and [Publishing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/).

## 2. `localhost` Means Different Things Across Network Namespaces

Inside a standard container attached to a Compose bridge network:

- `127.0.0.1` or `localhost` is **that container's own loopback**.
- `http://localhost:8765` from a container **does not automatically** call an HTTP server on the host machine.
- `api`'s `localhost` is also **not** the `db` container; when sharing a network, the app calls `db:5432`.
- Container IPs can change after recreation. Service names remain stable within the scope of networks the services join.

Example:

```yaml
services:
  api:
    image: example/api
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"

  db:
    image: postgres:16-alpine
```

This model illustrates only **DNS between two services**; `example/api` and the PostgreSQL config are not runnable as-is. Compose creates a default network for the project, and two containers on the same network can recognize each other by service name.

The right target **from inside API** is `db:5432`. You do not need `ports: ["5432:5432"]` for two containers to communicate on the same network. If the app uses `localhost:5432`, it looks for PostgreSQL inside **the API container itself**, not the `db` service.

### 2.1. `ports` Does Not Solve Every Connection Direction

`ports` publishes a **container port to the host side**:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
```

Breaking down `127.0.0.1:8080:80`:

- `127.0.0.1`: **host** address on which Docker binds the published port.
- `8080`: host port.
- `80`: port Nginx listens on inside the container.

With a local Docker daemon and port 8080 free, a browser on the host uses `http://127.0.0.1:8080`. Another container on the same network uses `http://web:80`. **Do not** use `web:8080` if `8080` is only the host port.

Omitting the IP, such as `"8080:80"`, normally publishes the port on all host interfaces, potentially exposing the app to other machines depending on firewalls and environment. In local/learning setups, binding `127.0.0.1` is generally safer.

`expose: ["80"]` or `EXPOSE 80` in a Dockerfile **is not equivalent** to publishing ports to the host.

## 3. Choosing the Right Address by Platform

| Actual environment | Where is the container calling a service on? | Starting solution | What to verify |
| --- | --- | --- | --- |
| **Docker Desktop, Linux containers on macOS** | App running on macOS host | `host.docker.internal:<port>` | Is the host server listening and allowing connections from Docker Desktop? |
| **Docker Desktop, Linux containers on Windows** | App running on Windows host | `host.docker.internal:<port>` | Firewall, app permissions, WSL 2/Hyper-V backend, bind address. |
| **Bash in WSL 2 using Docker Desktop integration** | Service actually running on **Windows host** | Try `host.docker.internal:<port>` from container | Is Docker Desktop the target daemon? Does the Windows service allow the connection? |
| **Bash in WSL 2, service running in a WSL distro** | App inside a specific WSL distro | Do not assume Windows-host DNS reaches every distro | Inspect WSL topology/network mode; consider moving the service into Compose. |
| **Native Docker Engine on Linux** | Process running on the daemon's Linux host | Map `host.docker.internal=host-gateway` via `extra_hosts` | Which IP does host bind? Does firewall allow bridge traffic? |
| **Rootless Docker Engine or custom network** | Service on the daemon host | Environment-supported gateway/DNS mechanism, verified experimentally | Do not assume `172.17.0.1` or default `host-gateway` behavior. |
| **Remote Docker context / remote CI daemon** | Service on the machine **running the Docker daemon**, not the CLI laptop | DNS/IP of daemon host or service reachable from daemon network | Which machine does "host" mean? Are firewall, VPN, port, and route right? |
| **Windows containers** | Service on Windows host or corporate network | Networking mechanisms for Windows containers | Do not blindly copy Linux/host-network examples. |

**Decisive check:** `docker context show` may point to local Docker Desktop, a Linux Engine inside a VM, or a remote server. **The machine running Docker CLI is not always the machine running Docker daemon.** Therefore, "host" in network configs must match the actual topology, not just where your terminal is open.

Docker Desktop documentation recommends `host.docker.internal` for container → host connections on Desktop; Linux Docker Engine provides `host-gateway` with `extra_hosts`. These mechanisms **are not a universal DNS standard across all container runtimes**.

Sources: [Docker Desktop networking](https://docs.docker.com/desktop/features/networking/), [Docker Desktop FAQ](https://docs.docker.com/desktop/troubleshoot-and-support/faqs/general/), and [Compose networking](https://docs.docker.com/compose/how-tos/networking/).

## 4. Docker Desktop: Using `host.docker.internal`

On Docker Desktop for Linux containers, the special DNS name **`host.docker.internal`** is provided so containers can look up the host's appropriate internal address instead of hardcoding an IP that changes across Wi-Fi, VPN, or Docker Desktop restarts.

Example of an API app in a container calling a mock server on host port 8765:

```yaml
services:
  api:
    image: example/api
    environment:
      MOCK_BASE_URL: "http://host.docker.internal:8765"
```

`example/api` is illustrative: the process inside the image must **actually read** `MOCK_BASE_URL` and send HTTP requests per its implementation. Setting an environment variable alone neither generates requests nor opens networks.

### 4.1. Why Not Use the Docker Bridge IP on Desktop?

Docker Desktop runs Linux containers inside a Desktop-managed VM/network layer. The bridge gateway IP inside that VM **is not necessarily the macOS/Windows host address** you want to reach. Hardcoding `172.17.0.1` or private IPs observed inside containers lacks portability, especially across versions, VPNs, WSL 2, networks, or contexts.

`host.docker.internal` is built for this development scenario; it differs from `gateway.docker.internal` (a special name related to the VM's gateway on Docker Desktop). The two names should not be used interchangeably when targeting a real service on the host.

### 4.2. Is `extra_hosts` Needed on Desktop?

For Linux containers on a normally configured Docker Desktop, **`extra_hosts` is not needed** to create `host.docker.internal`: Docker Desktop already provides it. Do not add a static IP mapping to "fix" DNS because it can override the dynamic mechanism.

Docker Compose documentation also describes `host-gateway`, which can be mapped if you want closer configuration parity across environments, though **do not assume it is required** on Desktop. Test from inside a container before adding extra config.

### 4.3. The Host Service Still Must Actually Accept Connections

A resolving DNS name **does not mean** an HTTP server has an open reachable port. Check:

1. Is the host service running on the right port?
2. Is it bound to an address accepting connections from Docker Desktop?
3. Are host firewalls, VPNs, endpoint security tools, or proxies blocking it?
4. Does it require TLS, virtual hostnames, authentication, or special proxy settings?

A service bound only to `127.0.0.1` on the host may work through forwarding in certain Docker Desktop setups, yet **you should not infer the same behavior on native Linux Engine**. On failure, verify bind addresses, ports, and real HTTP/TCP connectivity, not DNS alone.

## 5. Linux Docker Engine: `extra_hosts` with `host-gateway`

On native Linux Docker Engine, `host.docker.internal` is not always provided automatically as on Docker Desktop. Compose lets you add host entries to container configuration:

```yaml
services:
  api:
    image: example/api
    extra_hosts:
      - "host.docker.internal=host-gateway"
    environment:
      MOCK_BASE_URL: "http://host.docker.internal:8765"
```

Here:

- `extra_hosts` creates a name → IP mapping in the container's hosts file, typically `/etc/hosts` on Linux.
- `host-gateway` is a **special value handled by Docker Engine**, not an ordinary hostname string. In default Linux setups, it points to the host IP on the default bridge (or the daemon-configured gateway IP).
- `host.docker.internal` is the label you pick for the app; `extra_hosts` tells the container which destination IP corresponds to that label.
- `host.docker.internal=host-gateway` is the shorthand syntax supported by Compose; older examples often use a colon: `host.docker.internal:host-gateway`.

**Fundamental rule:** mapping a name to an IP **only solves address lookup**. It **does not** open ports, start HTTP servers, alter firewalls, or guarantee the host service is listening on an interface reachable by containers.

### 5.1. Why Does a Host Service Bound to `127.0.0.1` Usually Fail on Linux Bridge?

Suppose an HTTP server on a Linux host listens only on:

```text
127.0.0.1:8765
```

A container on a bridge network calls `host.docker.internal:8765`, which resolves to the host's gateway IP—**which is not `127.0.0.1`**. Packets arrive at that gateway IP, yet the server **listens only on loopback**, returning `connection refused` even though DNS/mapping is completely valid.

To actually receive connections on Linux Engine, you can:

- Configure the server to **bind the specific host address reachable by containers**, such as the corresponding bridge gateway IP, combined with firewall rules restricting sources to the container network.
- In a **short, isolated lab**, if selecting the gateway interface is not feasible, temporarily bind `0.0.0.0`—while understanding this listens on **all IPv4 interfaces** and can expose it to machines outside Docker; restrict via host firewall, never serve sensitive data, and stop immediately after testing.
- If you only need a host service to talk to a single tool container on Linux and accept the security trade-offs, consider `network_mode: host` (Section 7).

Never switch a host server to `0.0.0.0` in production just "so containers can reach it" without evaluating exposure, TLS, authentication, firewalls, and network segmentation.

### 5.2. Why Not Hardcode `172.17.0.1`?

Some guides hardcode `172.17.0.1`—the common IP of `docker0` when Linux Docker Engine uses the default bridge. However:

- Gateway subnets may be reconfigured; user-defined networks normally have different gateways.
- Rootless Docker, Desktop, VMs, and remote daemons have different topologies.
- A Docker context might point to a different daemon than the host you have in mind.
- A network with `internal: true` may have no route to the host via a gateway like normal networks.

`host-gateway` avoids hardcoding IPs, though **actual connectivity must still be tested**. Whenever a service can be placed inside Compose, using a service name like `db` is far more reproducible than reaching out via a host gateway.

Sources: [Compose networking — Custom DNS with extra_hosts](https://docs.docker.com/compose/how-tos/networking/) and [extra_hosts in Compose Specification](https://docs.docker.com/reference/compose-file/services/#extra_hosts).

## 6. WSL 2, CI, and Remote Contexts: Identifying the Right "Host"

### 6.1. WSL 2 with Docker Desktop

On Windows, developers may open Bash in WSL 2 while using **Docker Desktop's** Docker daemon through WSL integration. In that setup:

- Linux containers typically use Docker Desktop's special DNS to locate the **Windows host**.
- An HTTP server **running inside another WSL distro** does not automatically become a "Windows host service" reachable at the same address and port.
- WSL 2 networking depends on NAT vs. mirrored networking mode, Windows Firewall, WSL version, and machine policies.
- If you intentionally run Docker Engine **directly inside a WSL distro** without Docker Desktop, it behaves as the **Linux Engine** case in Section 5.

Therefore, do not start by manually editing IPs in `/etc/hosts`. First check your Docker context/daemon and whether the service lives on Windows or WSL, then test from **inside a container**. Whenever possible, put mock services into the same Compose network and use service names to eliminate host dependencies.

### 6.2. Remote Docker Context

Suppose you run `docker compose` on a laptop while `docker context show` points to an Engine on server `ci-runner-02`.

In that situation:

- `network_mode: host` (if supported) shares the network of **the server running the daemon**, not the laptop.
- `host-gateway` maps to the host/gateway of **the remote daemon**.
- `127.0.0.1` inside a bridge container is still **that container**, not the laptop.
- A service at `http://localhost:8765` running on your laptop will **not automatically** be exposed to remote containers.

For remote containers to reach a service on your laptop, you need a routable network path to the laptop, an approved VPN/SSH tunnel/proxy, or to run the test service directly on the runner/Compose project. Never assume a laptop has a public IP or open firewall ports to serve CI.

### 6.3. CI and Integration Tests

For CI:

1. If a mock API/Redis/PostgreSQL can run as a **Compose service**, declare it in YAML and call it by **service name**. This is the most reproducible approach.
2. If you must use a service pre-running on the runner host, identify the **actual daemon's** host and configure access properly; never reuse IPs or mappings copied from a developer's laptop.
3. Parameterize endpoint values per environment with non-secret variables such as `HOST_API_URL` and validate endpoints during tests.
4. Use application-level healthchecks/retries if a host service takes time to start. Compose `depends_on` cannot manage external non-project processes the same way it manages Compose services.
5. Never leave mock host servers listening on unnecessary ports on shared runners.

Example service receiving an endpoint via variable:

```yaml
services:
  worker:
    image: example/worker
    environment:
      HOST_API_URL: "${HOST_API_URL:-http://host.docker.internal:8765}"
```

`example/worker` is illustrative and cannot run if it does not exist. Supplying `HOST_API_URL` also only works if the application reads and uses it.

## 7. `network_mode: host` Is an Exception, Not the Default Solution

One option on **Linux Docker Engine** is letting a container use the host's networking:

```yaml
services:
  probe:
    image: alpine:3.20
    network_mode: host
    command: ["wget", "-T", "5", "-qO-", "http://127.0.0.1:8765/health.txt"]
```

In Linux Engine host network mode:

- The container has no separate network namespace; `127.0.0.1` can reference **the Docker daemon host's** loopback.
- **Do not** use `ports` mappings; port publishing is ignored because the container uses host networking directly.
- Standard Compose network service-name DNS **does not work like bridge mode** for a service using host mode.
- The container gains broader access to host network resources; this significantly alters the security boundary.
- Do not combine `network_mode: host` with `networks:` on the same service, as the two conflict.

**Docker Desktop** supports host networking starting from **4.34**, when enabled in Settings; Desktop support is limited to TCP/UDP layers and Linux containers, and does not replicate every low-level native Linux Engine network behavior. Do not use host networking for Windows containers per this guide.

**When to consider it:** system network diagnostic tools, special port requirements, or self-contained labs. For ordinary multi-service development apps, bridge networks + service DNS + explicit host endpoints are much easier to isolate and manage.

Source: [Host network driver](https://docs.docker.com/engine/network/drivers/host/).

## 8. Hands-On Lab: Verifying Container → Host and Host → Container

This lab uses a **tiny HTTP server on the host** and an Alpine container to test connectivity. It avoids passwords, needs no database, and can run on Docker Desktop or Linux Engine using two network configurations.

### 8.1. Prerequisites and Security Notes

Ensure Docker CLI with Compose plugin and Docker Engine/Desktop are active, and that you can pull `alpine:3.20` and `nginx:alpine`. On the host, Python 3 or an equivalent HTTP server is required.

Use a dedicated directory containing only demo data. **Never** run the HTTP server from your home directory, a project directory with `.env`/secrets, or areas holding internal files: Python's HTTP server serves files from the chosen directory.

When the lab asks the server to bind `0.0.0.0`, that is an illustrative setting to support Linux bridges—**not a safe default on every machine**. On corporate networks or public LANs, prefer binding **the exact host gateway IP** reachable from containers, allow only test traffic via firewall, or if exposure cannot be controlled, skip running the host HTTP server and perform only static checks.

### 8.2. Create the Lab File Structure

```text
host-access-lab/
├── compose.yaml
├── compose.linux.yaml
└── host-contents/
    └── health.txt
```

`host-contents/health.txt` has a single line:

```text
host-service-ok
```

`compose.yaml`:

```yaml
name: host-access-lab

services:
  probe:
    image: alpine:3.20
    command:
      - wget
      - -T
      - "5"
      - -qO-
      - http://host.docker.internal:8765/health.txt
    networks:
      - lab_net

  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8089:80"
    networks:
      - lab_net

networks:
  lab_net:
```

`compose.linux.yaml` for native Linux Engine:

```yaml
services:
  probe:
    extra_hosts:
      - "host.docker.internal=host-gateway"
```

Even though one network is declared for both `probe` and `web`, the two access paths remain distinct:

- `probe` calls **the HTTP service on the host** via `host.docker.internal:8765`.
- A browser/HTTP client **on the host** calls `web` via `127.0.0.1:8089`.
- If `probe` calls `web`, it should use `http://web:80` over `lab_net`.

### 8.3. Start the HTTP Server on the Host

Open a first terminal inside **`host-contents`**, where only `health.txt` lives:

```bash
# Linux/macOS/WSL when Python 3 is available:
python3 -m http.server 8765 --bind 0.0.0.0
```

In Windows PowerShell, if Python is installed via the Python Launcher:

```powershell
py -3 -m http.server 8765 --bind 0.0.0.0
```

**Warning:** `0.0.0.0` listens on every IPv4 interface on the host. Use only on protected lab networks; ensure no sensitive files exist in this directory, restrict via firewall, and stop with Ctrl+C after testing. On **Linux Engine**, you can replace `0.0.0.0` with **the specific host gateway IP** once the interface is verified; that is safer when restricting listening interfaces.

In a second terminal, verify the HTTP server from the host itself:

```bash
curl http://127.0.0.1:8765/health.txt
```

In PowerShell, use `curl.exe` to ensure you invoke the real HTTP client executable instead of the alias:

```powershell
curl.exe http://127.0.0.1:8765/health.txt
```

Expected:

```text
host-service-ok
```

If it is not even reachable from the host, resolve the HTTP server/port/firewall first before changing Compose configuration.

### 8.4. Static Verification with `docker compose config`

Run from `host-access-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Expected services: `probe` and `web`.

On native Linux Engine:

```bash
docker compose -f compose.yaml -f compose.linux.yaml config --quiet
docker compose -f compose.yaml -f compose.linux.yaml config
```

In the merged model for `probe`, look for `extra_hosts` mapping `host.docker.internal` to `host-gateway`. `config` verifies only that **the configuration is understood**, not that containers can actually reach the host; runtime testing comes next.

### 8.5. Docker Desktop: Test from Container to Host

With Docker Desktop running Linux containers:

```bash
docker compose run --rm probe
```

Expected stdout:

```text
host-service-ok
```

`compose.linux.yaml` is not needed because Docker Desktop typically provides DNS for `host.docker.internal` out of the box.

If it errors, keep the original files intact and inspect in order: HTTP server, port 8765, DNS, firewall/proxy, and Docker context. Do not add random `172.17.0.1` IPs into YAML just to test.

### 8.6. Linux Docker Engine: Test with `host-gateway`

On native Linux Engine:

```bash
docker compose \
  -f compose.yaml \
  -f compose.linux.yaml \
  run --rm probe
```

Expected output is also `host-service-ok`. If the name mapped properly yet HTTP still fails, common causes are the server binding only `127.0.0.1`, firewall blocking container network traffic, or the daemon running in a different topology. Do not conclude DNS is broken when seeing `connection refused`.

You can inspect the mapping inside the Linux container via:

```bash
docker compose \
  -f compose.yaml \
  -f compose.linux.yaml \
  run --rm probe cat /etc/hosts
```

Look for the line containing `host.docker.internal`. **Note:** `extra_hosts` entries are written to `/etc/hosts`, not necessarily as traditional DNS records. Therefore, running `nslookup` alone may not reflect this hosts-file mapping.

### 8.7. Reverse Direction: Host Accessing Nginx Container

From `host-access-lab`, run:

```bash
docker compose up -d web
docker compose ps
docker compose port web 80
```

In the host terminal:

```bash
curl http://127.0.0.1:8089/
```

Expected: default Nginx HTML page if the image runs normally. This proves **host → container via `ports`**, which is completely distinct from `probe → host`.

Also test **container → container** while `web` is running:

```bash
docker compose run --rm probe wget -qO- http://web:80
```

Expected: Nginx HTML via service name `web` on `lab_net`. Here neither host port 8089 nor `host.docker.internal` is needed. If running on Linux Engine with `compose.linux.yaml`, you can pass `-f compose.yaml -f compose.linux.yaml`, though it is unnecessary for `probe → web`.

### 8.8. Clean Up Resources

In the lab directory:

```bash
docker compose down
```

If you previously used `docker compose -f compose.yaml -f compose.linux.yaml` for a long-running stack, pass **the exact same file set and project name** when stopping/cleaning up; here `probe` ran with `run --rm`, so its test container removed itself. Stop the Python HTTP server on the host with **Ctrl+C** in the first terminal.

This lab creates no persistent named volumes. When working with real apps holding PostgreSQL/Redis volumes, never run `down -v` just to troubleshoot network errors.

## 9. Layer-by-Layer Error Analysis: DNS, Route, Port, and Application

There is no single "host connection error." Checking the right layer avoids wrong configuration edits.

| Symptom | Possible cause | How to check and resolve |
| --- | --- | --- |
| `bad address`, `Name or service not known` for `host.docker.internal` | Name not provided on Linux Engine; wrong Docker daemon; or name overridden. | Check `docker context show`, `extra_hosts` in `config`, and `/etc/hosts` inside Linux container. |
| `nslookup` does not find host while `/etc/hosts` has mapping | `extra_hosts` does not necessarily create a DNS record; `nslookup` queries DNS directly. | Test actual TCP/HTTP connectivity; use a hosts-reading tool or resolver supported by the image. |
| DNS succeeds yet `connection refused` | No process listening at IP:port, server bound only to loopback, or wrong port. | Verify host server is running, its bind address/port, and test from the host first. |
| `connection timed out` | Firewall, route, VPN, bridge isolation, or remote daemon lacks a path. | Inspect routes/topology, firewall on daemon host, proxies, and container networks. |
| Host reaches `localhost:8765` fine, yet container fails | Host loopback differs from container loopback; Linux host server may bind only `127.0.0.1`. | Use proper host alias/gateway and bind a reachable interface, restricted by firewall. |
| Docker Desktop using `172.17.0.1` fails to reach host | Address belongs to VM/bridge, not the target host. | Use `host.docker.internal` and verify HTTP from container. |
| Container calling `localhost:8089` fails to reach Nginx | `8089` is the host port; `localhost` is container loopback. | If on the same Compose network, use `web:80`. |
| Host calling `web:80` fails to resolve | Service-name DNS exists only inside container Compose networks. | Use the published host port: `127.0.0.1:8089` on the local host. |
| `docker compose port web 80` prints unexpected address/port | Different project, files, host port, or runtime mapping than expected. | Check `docker compose ps`, `config`, `-p`, `-f`, and Docker context. |
| Container cannot reach outside when network is `internal: true` | Network is configured isolated from external connectivity. | Check actual `networks`; open only required paths per policy without discarding isolation carelessly. |
| WSL 2 reaches Windows server yet fails for a service in another WSL distro | Those targets reside in different namespaces/topologies. | Identify whether the service runs on Windows or WSL; test specific path or containerize the dependency. |
| CI using remote Engine cannot reach mock API on laptop | Docker daemon's "host" is the runner server, not the author's laptop. | Move mock into Compose, runner host, or an approved network endpoint. |
| `network_mode: host` connects, yet `ports` does nothing | Host networking ignores port mappings. | Do not combine `ports` with host mode; re-evaluate security and network design. |
| HTTP returns 401/403/404 despite TCP succeeding | Request reached the service, yet authentication, path, or Host header failed. | Check application, URL, HTTPS, tokens, and routing; no DNS fix needed once TCP/HTTP arrived. |

### 9.1. Recommended Diagnostic Sequence

1. **Identify the target**: which host is the service running on, which port, and HTTP/TCP/UDP?
2. **Identify the source**: which container, which Compose network, and which Docker context/daemon?
3. **Check the host service**: process running, bound to right IP and port, tested from the host itself.
4. **Check name resolution**: Desktop `host.docker.internal` or Linux `extra_hosts`/`host-gateway`.
5. **Check end-to-end connectivity** from the container via HTTP/TCP, not just `ping` or `nslookup`.
6. **Check firewall/routes/VPN/proxy/TLS**, especially on WSL, Desktop, or remote daemons.
7. **Check application logs**: separate network errors from authentication, healthchecks, data, or business logic.

Minimal containers may lack `curl`, `ping`, `getent`, or `ip`. Never conclude networking is broken simply because a diagnostic command **is missing**. You can run a temporary debug container on the same network with appropriate tools, or use built-in applets like `wget`/`cat` as in the lab.

## 10. Designing for Real-World DevOps Applications

Consider a project with an API, PostgreSQL, and a test webhook receiver service:

```yaml
services:
  api:
    image: example/api
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      WEBHOOK_TARGET: "${WEBHOOK_TARGET:-http://host.docker.internal:8765}"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      retries: 10
    networks:
      - backend

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

This example is an **illustrative model**, not runnable as-is because `example/api` is hypothetical and the secret file must be supplied. It separates two needs:

- `DB_HOST=db`: `api` connects to the **PostgreSQL service inside Compose** using name `db`, without going through the host.
- `WEBHOOK_TARGET`: `api` can call **a host service outside the project** in development. On Linux Engine, `extra_hosts` may be needed; in CI/production, set an explicit network endpoint or containerize the mock service.

Also remember:

- Databases need persistent data in volumes, independent of host-published ports.
- DB passwords are **runtime secrets**; never put them in webhook URLs or connection logs.
- `depends_on.condition: service_healthy` waits for the database at startup, yet **cannot monitor a webhook service running outside Compose** and does not replace retry logic.
- You do not have to publish PostgreSQL's port to the host if only the API on the same network uses it.
- Do not set `internal: true` on `api`'s only network if `api` must connect out to the host without an alternative path designed; isolation must match egress requirements.

### 10.1. Comparing Strategies

| Strategy | Advantages | Limitations | Recommendation |
| --- | --- | --- | --- |
| Run dependency inside Compose too | Stable service discovery, high CI reproducibility, no internal host ports needed. | Requires packaging/orchestrating an extra service. | **Preferred** for multi-service dev and integration testing. |
| `host.docker.internal` on Docker Desktop | Easy for host mocks/IDEs/debug servers. | Depends on Desktop and host service readiness. | Good for local dev on Desktop. |
| `extra_hosts: host-gateway` on Linux | Avoids hardcoding gateway IP; transparent in Compose. | Requires verifying bind/firewall and daemon/network mode. | Good for Linux dev/test when dependency runs on daemon host. |
| Externally managed DNS/IP endpoint | Works across multiple Docker daemons and environments. | Needs routing/TLS/auth and DNS management. | Suitable for genuinely external non-Compose services. |
| `network_mode: host` | Direct access to host network stack where supported. | Reduces isolation, disables normal Compose `ports`/bridge DNS, less portable. | Exception requiring technical and security review. |

## 11. Self-Check Exercises

### Scenario 1 — API Container Calling a Server on a macOS Host

A developer uses Docker Desktop on macOS. A mock server runs on port 9000 of the machine. The API in Compose calls `http://localhost:9000` and receives `connection refused`.

**Question:** How should the endpoint be fixed? Is `ports` needed on the `api` service?

**Answer:** In the API, use `http://host.docker.internal:9000`, verify the mock server is listening, and ensure firewalls allow it. `ports` is not needed for the API **to go out** to the host; `ports` is for host traffic **going into** containers.

### Scenario 2 — Linux Has Mapping Yet Still Fails

Linux Engine already has:

```yaml
extra_hosts:
  - "host.docker.internal=host-gateway"
```

The container's `/etc/hosts` contains the right mapping, yet calling `http://host.docker.internal:9000` is refused. The host server binds only `127.0.0.1:9000`.

**Question:** Is this a DNS error or a listening error? What is the safe solution?

**Answer:** Name mapping already works; the server listens only on loopback, not on the gateway IP the container connects to. Prefer binding the server to **the specific host interface reachable by containers** and restricting with firewall/authentication. Only in an isolated lab may `0.0.0.0` be used temporarily; never make it a default production config.

### Scenario 3 — Wrong Connection Direction

`web` is Nginx on container port 80, published on host `127.0.0.1:8089:80`. From container `worker` on the same network, a learner calls `http://localhost:8089`.

**Question:** What is the correct address?

**Answer:** From `worker`, call `http://web:80` via Compose service DNS. A browser on the local host calls `http://127.0.0.1:8089`.

### Scenario 4 — CI Using a Remote Daemon

A laptop runs Docker CLI connected to a remote Linux Engine. A mock server is running on the laptop at port 8765. The CI container has `host-gateway` mapped yet cannot reach the mock.

**Question:** Why?

**Answer:** `host-gateway` describes the host/gateway of **the remote Docker daemon**, not turning the laptop into the container's host. Run the mock on the remote runner, declare it as a Compose service, or use an approved, tested network route/tunnel.

### Scenario 5 — Should Host Network Be Used?

A service needs to talk to PostgreSQL in Compose, and the team considers switching to `network_mode: host` to "avoid configuring DNS."

**Answer:** Do not do that. This is container → container communication; using service name `db` on a bridge network is the appropriate choice. Host networking alters network isolation, drops traditional `ports` mappings, and disables standard Compose bridge service discovery for the host-mode service.

### Completion Checklist

- I know how to identify **the exact access direction** before picking `localhost`, `ports`, service names, or `host.docker.internal`.
- I use service names for container → container connections on the same network.
- I understand Desktop provides `host.docker.internal`, while Linux Engine may require `extra_hosts` with `host-gateway`.
- I check **bind addresses, ports, firewalls, routes, and Docker context**, not just the existence of DNS records.
- I know WSL 2, remote daemons, and Windows containers cannot blindly follow every Linux bridge guide.
- I distinguish host networking from bridge networking and understand when `ports` no longer applies.
- I can verify with `docker compose config` and real HTTP/TCP probes, then tear down only the right project without touching real data volumes.

## References

- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — default networks, service DNS, custom networks, `extra_hosts`, and `host-gateway`.
- [Docker Docs — Docker Desktop networking](https://docs.docker.com/desktop/features/networking/) — network architecture, special names, and host caveats.
- [Docker Docs — Docker Desktop FAQ: Connect from container to host](https://docs.docker.com/desktop/troubleshoot-and-support/faqs/general/) — recommending `host.docker.internal`.
- [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/) — host namespace, port mappings, and Desktop/Windows container limits.
- [Docker Docs — Publishing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/) — `HOST_IP:HOST_PORT:CONTAINER_PORT` and exposure scope.
- [Docker Docs — extra_hosts](https://docs.docker.com/reference/compose-file/services/#extra_hosts) — hostname mappings for containers.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/) — bridge isolation, default gateways, and user-defined network DNS.
- [Docker Docs — docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/) and [config](https://docs.docker.com/reference/cli/docker/compose/config/) — verifying mappings and configuration pre-runtime.
