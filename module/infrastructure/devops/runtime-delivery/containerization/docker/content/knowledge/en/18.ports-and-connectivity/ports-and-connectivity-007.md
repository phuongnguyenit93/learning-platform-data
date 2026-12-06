# Connecting from a Container to Host Services and Platform Differences

You run PostgreSQL or an HTTP API directly on your laptop while the client application runs inside a Docker container. On the host machine, `curl http://localhost:8765` succeeds, yet inside the container calling that same address returns `Connection refused`. You try switching to `172.17.0.1` and it connects on a Linux machine; on Docker Desktop on Windows that address no longer works. A teammate uses `host.docker.internal`, yet on a Linux Docker Engine that name fails to resolve unless configured.

All of these scenarios revolve around one question: **which machine is "the host," and what network address for that machine does the container see?** Docker isolates a container's network namespace from the machine running Docker Engine, and Docker Desktop usually places the Engine inside a Linux VM. Consequently, how a container reaches a service on the host differs from how the host reaches a container's published port, and differs across Linux, macOS, Windows, WSL2, and remote daemons.

This lesson belongs to the **Ports and Connectivity** chapter of the Docker module. The focus is building a **container → host service** path that is predictable, testable, and secure, while distinguishing the Docker CLI, Docker daemon, server listening port, special hostnames, gateways, and firewall policies.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why `localhost` or `127.0.0.1` inside a container is **not** the host's loopback in standard bridge mode.
2. Use `host.docker.internal` on Docker Desktop when supported, and `--add-host host.docker.internal=host-gateway` on suitable Linux Docker Engines.
3. Distinguish host address, bridge gateway address, container IP, DNS address, and the difference between container → host and host → container paths.
4. Understand why a server listening only on `127.0.0.1` on a Linux host normally does not accept container requests over the bridge gateway, and how to limit exposure when adjusting the listener.
5. Write Docker Compose configurations with `extra_hosts`, choose appropriate endpoint addresses, and avoid misusing `ports`.
6. Understand the specifics of Docker Desktop, WSL2, native Linux Docker Engine, `--network host`, remote Docker daemons, and rootless networking.
7. Investigate DNS, TCP, TLS, proxy, and firewall errors using tests run **from the source container itself**.
8. Design local development and production connectivity with clear network boundaries, access controls, and verification evidence.

## 1. First Determine Which "Host" You Mean

In Docker documentation, the word **host** sometimes refers to the machine running the Docker Engine/daemon, sometimes to the user's host OS under Docker Desktop, while a user may think of the machine where they type Docker CLI commands. These three places **do not always coincide**.

| Component | Role | Necessarily the same machine? |
| --- | --- | --- |
| **Docker CLI** | Sends `docker run`, `docker ps`, or `docker compose` commands | No; the CLI can connect to a remote daemon |
| **Docker Engine/daemon** | Creates containers, networks, endpoints, and manages images | May run on a Linux host, a Linux VM, or a remote server |
| **Container** | Runs processes with its own network namespace | Typically runs inside the daemon's environment |
| **Service on the host** | API/database/server the container needs to call | May live on the Linux host, macOS/Windows host, inside WSL, or a completely different machine |

Example: a Windows laptop runs Docker Desktop with the WSL2 backend. You open PowerShell to invoke the Docker CLI; the Linux container actually runs via Docker Desktop's Engine, not as a process sharing PowerShell's network namespace. When the container calls `localhost`, the request loops back to the container itself—**not back to PowerShell**.

```mermaid
flowchart LR
    C["Docker CLI on dev machine"] --> E["Docker Engine / Docker Desktop backend"]
    E --> A["App container<br/>separate network namespace"]
    A -->|"TCP/HTTP to host address"| H["Host service:8765"]
    A -->|"127.0.0.1:8765"| L["Container loopback"]
```

Before troubleshooting, check where Docker is pointing:

```bash
docker context show
docker context ls
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}}'
```

If your shell sets `DOCKER_HOST` or uses a custom context, verify the corresponding configuration. Do not assume the `default` context is always a local Docker Engine on your laptop.

### Important Case: Remote Docker Daemon

If the CLI controls Docker Engine on another Linux server, `host-gateway` is a concept on **that daemon/server**, not a path back to the laptop running the CLI. A service running on your laptop must be exposed on an address the server can actually reach, or via a managed VPN/SSH tunnel/reverse proxy. Do not expect `host.docker.internal` to automatically tunnel from a remote server back to your CLI machine.

## 2. Why Does `localhost` Inside a Container Fail to Reach the Host?

In standard bridge mode, a container has its own network namespace with a loopback interface `lo`, an interface attached to the Docker network, and corresponding routes.

```text
Linux Host                             Container (bridge)
------------------------------         ------------------------------
lo: 127.0.0.1                         lo: 127.0.0.1
bridge gateway: 172.x.y.1             eth0: 172.x.y.z
host service: :8765                   application: TCP client
```

The illustrative IP range is not a fixed Docker address. When the container calls:

```text
http://127.0.0.1:8765
http://localhost:8765
```

the request goes to **loopback inside the container's namespace**. If no process inside that container listens on port 8765, the error is typically `Connection refused`, even while the server on the host is working normally.

Conversely, when the host runs:

```bash
curl http://127.0.0.1:8765/
```

that command checks the loopback **of the host running curl**, and does not prove a container can reach the host address over a bridge.

### "Application Localhost" Has Several Contexts

- **Apps inside the same container:** calling `localhost` can work when server and client truly share a network namespace.
- **Two different containers on a user-defined bridge:** call each other by service/container name and **container port**, not the caller's `localhost`.
- **Container calling a server on the host:** must use an address/hostname reachable from the container to the host.
- **Container using host networking:** has different loopback behavior; see the `--network host` section below.

**Foundational rule:** always determine which namespace/machine the target process actually runs on before choosing a hostname.

## 3. Distinguishing Container → Host from Host → Container

These are two directions of connectivity that are frequently conflated:

```mermaid
flowchart TB
    HOST["Host OS: server :8765"] <-->|"Both directions need matching addresses and listeners"| CON["Container: client"]
    OUT["Container calls host"] --> HS["host.docker.internal:8765 or gateway IP:8765"]
    IN["Host calls container"] --> PUB["-p 127.0.0.1:8080:80 if published"]
```

| Flow | Example | Need `docker run -p` for that direction? |
| --- | --- | --- |
| **Container → host service** | Container calls a host API on port 8765 | **No**; needs reachable host address, listener, and permissive firewall |
| **Host → container app** | Host browser opens `127.0.0.1:8080` mapped to container port 80 | Usually **yes (`-p`)** when using bridge and accessing via host |
| **Container A → Container B** on same Docker network | `http://api:8080` | **No**; uses container port and internal DNS |
| **Container → Internet** | `https://example.org` | **No**; depends on outbound routing/DNS/firewalls |
| **Container → another LAN machine** | `http://192.0.2.50:8765` | No; needs routing, ACLs, and listener on that machine |

In a Dockerfile, `EXPOSE 8765` is metadata describing an expected image port; it **does not open a host port** and does not help a container connect to the host.

If you only need a containerized app to call PostgreSQL running directly on the host, adding `-p 5432:5432` to the container **is the wrong mechanism**. Publishing a port sets up a **host → container** path.

## 4. Docker Desktop: `host.docker.internal`

On Docker Desktop, Docker provides a special hostname:

```text
host.docker.internal
```

Desktop resolves this hostname to an internal address so containers can reach services on the **host OS backing Docker Desktop**, without hardcoding a Docker bridge IP like `172.17.0.1`.

Example when the host runs an HTTP server on port 8765:

```bash
docker run --rm alpine:3.21 \
  wget -qO- http://host.docker.internal:8765/
```

If the server listens on the right port, the host firewall allows it, and Desktop supports it, the command prints the server's HTTP response.

Docker Desktop also defines:

```text
gateway.docker.internal
```

According to Docker Desktop, `gateway.docker.internal` points to the **Docker VM gateway**, whereas `host.docker.internal` points to the host address path for container → host connections. They **do not always mean the same thing**; prefer `host.docker.internal` when targeting a service running on the host.

### Why Does This Matter on macOS and Windows?

Docker Desktop on macOS/Windows normally uses a Linux VM and a networking bridge layer between the VM, containers, and the host OS. The bridge address seen inside a container may belong only to the VM. Thus:

- `172.17.0.1` may be a gateway inside the **Linux VM**, not a direct address of the macOS/Windows host.
- Checking the "default gateway" from inside a container **does not always reveal the host OS IP**.
- `host.docker.internal` is the documented Docker Desktop choice for reaching host services.

**Conditions still to verify:** is the host process running and listening on the right port, are firewalls/VPNs/proxies blocking requests, and are you actually using Docker Desktop rather than a separate or remote Linux daemon?

## 5. Linux Docker Engine: `host-gateway` and `--add-host`

On native Linux Docker Engine, `host.docker.internal` **is not necessarily configured automatically** as on Docker Desktop. On Engine versions supporting this feature, Docker lets you use the special token `host-gateway` to map a hostname to the host-side gateway address determined by the daemon.

Example:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 sh -c \
  'cat /etc/hosts; wget -qO- http://host.docker.internal:8765/'
```

In a typical Linux Engine setup, `host-gateway` maps to the host-side address of the **default bridge network** or a daemon-configured host-gateway value. It **does not mean** "auto-discover any LAN IP of the CLI machine" and is not guaranteed to match the gateway of every user-defined bridge.

### Two Valid Ways to Use It

```bash
# Map hostname/host address via a daemon-determined mapping.
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 getent hosts host.docker.internal
```

Or if the image lacks `getent`, inspect `/etc/hosts`:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 cat /etc/hosts
```

If output shows an entry like `172.17.0.1 host.docker.internal`, treat that IP strictly as an **example**. The actual IP depends on the daemon, subnet, network config, and deployment setup.

You can choose any hostname without having to use `host.docker.internal` literally:

```bash
docker run --rm \
  --add-host=my-linux-host:host-gateway \
  alpine:3.21 cat /etc/hosts
```

The name on the left is a user-defined alias; the token on the right is the special value interpreted by the Engine.

### `--add-host` Does Not Unblock Blocked Connections

`--add-host` inserts a name → IP entry into the container; it **does not**:

- Start a server on the host.
- Open a TCP port in the firewall.
- Change a host process bound only to `127.0.0.1`.
- Create a route from a remote Docker daemon back to your CLI machine.
- Grant permissions to a database that denies clients from container subnets.
- Alter TLS, tokens, or application-level access rights.

If the name resolves yet TCP cannot connect, stop tweaking DNS. Inspect the listener, firewall, network namespace, and destination IP.

### Never Hardcode `172.17.0.1` in Applications

`172.17.0.1` is often cited as the default Linux bridge gateway, yet it varies when subnets change, across different builders/daemons, in rootless mode, or on Desktop. Hardcoding this IP makes apps fragile and prone to calling the wrong target.

Prefer a **configurable stable hostname**, such as `host.docker.internal` when supported or explicitly mapped; in production, use a service endpoint provisioned by infrastructure.

## 6. Which Address Is the Host Server Listening On?

This is a very common cause when the name resolves properly yet the container still fails to connect.

A TCP server binds a **local address** and a port. If a server on a Linux host binds only:

```text
127.0.0.1:8765
```

it accepts connections from **the Linux host's** loopback. Requests arriving from a bridge container via the gateway IP such as `172.x.y.1:8765` are normally **not accepted by that process** simply because the port number 8765 matches.

If the server binds:

```text
0.0.0.0:8765
```

then on IPv4 it listens across suitable host IPv4 addresses, including the bridge/gateway IP if present. However, that setup **can expose the service on other interfaces**, depending on the machine's firewall and network. Never switch from loopback to `0.0.0.0` on a shared/production machine without assessing access exposure.

### Three Listener Examples

| Listener on Linux host | Host calls `127.0.0.1:8765` | Container calls gateway IP `:8765` |
| --- | --- | --- |
| `127.0.0.1:8765` | Usually works | **Usually fails** over bridge |
| `0.0.0.0:8765` | Usually works | Can work if route/firewall permit |
| `<bridge-gateway-ip>:8765` | Not necessarily via loopback | Can work if gateway matches and host firewall permits |

This describes the standard Linux IPv4 model. Docker Desktop uses additional host/VM communication layers, so a service bound only to host loopback **may** still be reachable via `host.docker.internal`, depending on environment and config. Test empirically rather than applying Linux bridge rules verbatim to Desktop.

### Inspecting Listening Ports on a Linux Host

```bash
ss -lntp
ss -lntp | grep ':8765'
```

Output addresses may look like `127.0.0.1:8765`, `0.0.0.0:8765`, `[::]:8765`, or a specific interface IP. Viewing process names/PIDs may be restricted unless you own the process or have privileges.

On a Windows host, use PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 8765 -State Listen
```

On macOS, use an appropriate system tool such as `lsof -nP -iTCP:8765 -sTCP:LISTEN`. Do not assume every Linux container includes `ss` or `netstat`.

### IPv4 and IPv6 Must Also Match

If a service binds only `::1` (IPv6 loopback), IPv4 connections from a container to the gateway IP may fail. When DNS returns both IPv4 and IPv6, clients may try them in different orders. Record both the resolved IP and the address the server actually listens on, especially when a failure occurs only on one OS.

## 7. Lab: Calling a Host HTTP Server from a Container

This exercise uses Python's standard HTTP server on the **host** and BusyBox `wget` inside `alpine:3.21` to test HTTP. No Python installation is required in the app image. Run inside an **empty lab directory containing no sensitive files**, as `python3 -m http.server` serves the current working directory.

**Prerequisites:** working Docker Engine/Desktop, Python 3 on the OS running the HTTP server, port 8765 free, and permission to run test services. If your Docker daemon is remote, adapt the lab so the HTTP server runs on a host reachable by that daemon; never assume laptop and daemon are on the same host.

### 7.1. On Docker Desktop (macOS/Windows): Server on Host OS

On macOS, open a terminal in the lab directory:

```bash
python3 -m http.server 8765 --bind 127.0.0.1
```

On Windows PowerShell, inside the corresponding lab directory:

```powershell
py -m http.server 8765 --bind 127.0.0.1
```

Keep that server window open. In another terminal on the **same host**, test:

```bash
curl http://127.0.0.1:8765/
```

Then test from a Linux container on Docker Desktop:

```bash
docker run --rm alpine:3.21 \
  wget -qO- http://host.docker.internal:8765/
```

The goal is to receive an HTTP response from the Python server. If it fails, inspect Desktop-to-host networking, firewalls, VPNs, and listeners before changing bind addresses. Do not switch to `0.0.0.0` on Windows/macOS just for the lab without understanding the broader network exposure.

**Specifically on Windows:** running the Python server in Windows host PowerShell differs from running it **inside a WSL distribution**. Note clearly where the server runs; if it runs inside WSL, connectivity also depends on WSL networking and Docker Desktop integration.

### 7.2. On Native Linux Docker Engine: Bind to the Bridge Gateway

To avoid opening a test service on all interfaces with `0.0.0.0`, on a standard Linux Engine with a default `bridge`, find the gateway IP:

```bash
docker network inspect bridge \
  --format '{{(index .IPAM.Config 0).Gateway}}'
```

Suppose the result is `172.17.0.1`. On the Linux **host running the Docker daemon**, open a terminal in an empty lab directory:

```bash
HOST_GW=$(docker network inspect bridge \
  --format '{{(index .IPAM.Config 0).Gateway}}')

python3 -m http.server 8765 --bind "$HOST_GW"
```

In another terminal on the same Linux host, fetch the gateway value again because shell variables are not shared across windows, then test:

```bash
HOST_GW=$(docker network inspect bridge \
  --format '{{(index .IPAM.Config 0).Gateway}}')
curl "http://$HOST_GW:8765/"
```

Then from a container:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 wget -qO- \
  http://host.docker.internal:8765/
```

The goal is for the container to reach the HTTP server without `docker run -p`.

**Conditions for the Linux branch:** the default bridge must have an IPv4 gateway, that IP must be assigned on the Linux host, the daemon must resolve `host-gateway` correspondingly, and the firewall must permit container traffic. With custom daemons, rootless mode, containers on other networks, or overridden `host-gateway` values, verify the actual IP. If the bridge gateway is absent or differs from `host-gateway`, adjust the exercise to an allowed network rather than typing `172.17.0.1` blindly.

### 7.3. Proving `localhost` Inside a Container Is Not the Host

While the Python server on the host is running, execute:

```bash
docker run --rm alpine:3.21 sh -c \
  'if wget -q -T 2 -O /dev/null http://127.0.0.1:8765/; then
     echo UNEXPECTED_LOCAL_SERVICE
   else
     echo EXPECTED_CONTAINER_LOOPBACK
   fi'
```

When no server on the same port runs **inside the container**, this check normally fails and prints `EXPECTED_CONTAINER_LOOPBACK`. That does not contradict the earlier request to `host.docker.internal:8765` succeeding.

### 7.4. Separating DNS, TCP, and HTTP Errors

On Linux with the mapping added:

```bash
docker run --rm \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 sh -c \
  'grep host.docker.internal /etc/hosts; wget -S -O /dev/null -T 3 http://host.docker.internal:8765/'
```

On Desktop, omit `--add-host` when unnecessary and use the same hostname. Observe whether the name resolves, whether TCP connects, and which HTTP status the server returns. An HTTP `404` still proves TCP/HTTP reached the right server; it only indicates the endpoint content does not match.

### 7.5. Wrapping Up the Lab

Stop the Python server with `Ctrl+C` in the terminal where you started it. Never run the sample HTTP server in a folder with confidential files or on public interfaces, and do not leave lab services running indefinitely.

**Lab takeaway:** host address, listener, and firewall must all align. Adding a hostname alone fails if the server is not listening on the address the container actually calls.

## 8. Docker Compose: Connecting to the Host with `extra_hosts`

In Docker Compose, you can declare hostname mappings explicitly so configurations stay consistent on Linux Engine. Example:

```yaml
services:
  client:
    image: alpine:3.21
    command:
      - sh
      - -c
      - wget -qO- http://host.docker.internal:8765/
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

Run in the directory containing `compose.yaml`:

```bash
docker compose config
docker compose run --rm client
```

`extra_hosts` writes the name mapping into the container's hosts file; `host-gateway` is resolved by Docker Engine on the daemon side when creating the container. On modern Docker Desktop, `host.docker.internal` is usually provided automatically so this entry **may be redundant**. On Linux Engine, declaring it avoids depending on pre-configured defaults.

For an app configured with an endpoint variable:

```yaml
services:
  app:
    image: my-app:dev
    environment:
      HOST_API_URL: "http://host.docker.internal:8765"
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

This example assumes `my-app:dev` exists and reads `HOST_API_URL`. Compose only injects the variable; it **does not rewrite application code to call that URL**.

### Do Not Use `ports` to Solve Container → Host Connections

When only a client inside the container calls a host server, you **do not need**:

```yaml
ports:
  - "8765:8765"
```

`ports` publishes a **container's port to the host**, not to let a container call an existing host service. Adding it for the wrong purpose can also cause port collisions or accidentally expose a listener inside the container.

### Configuring Per Environment Without Hardcoding IPs

Let the app read the URL from an environment variable:

```yaml
services:
  app:
    image: my-app:dev
    environment:
      HOST_API_URL: "${HOST_API_URL:-http://host.docker.internal:8765}"
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

`${HOST_API_URL:-...}` uses Compose interpolation syntax. In CI or production, the value can be set to the service's official DNS name, such as `https://api.internal.example.org`. URLs must be governed, authenticated, and protected properly; never assume a host service is safe just because it lives on the same machine.

## 9. `--network host`: An Important Exception to the Bridge Model

On **native Linux Docker Engine**, running:

```bash
docker run --rm --network host alpine:3.21 sh -c \
  'wget -qO- http://127.0.0.1:8765/'
```

where supported, shares the Linux host's network namespace with the container. Thus `127.0.0.1` inside the container acts as the host's loopback for networking, unlike `bridge`.

However, **this is not the recommended default fix** for connectivity issues:

- The container loses the network namespace isolation of standard bridge mode.
- Container apps can bind directly onto host ports and collide with host processes.
- `-p`/`--publish` loses its bridge meaning in host networking and is typically ignored with a warning.
- Do not use it merely to skip configuring DNS or listeners properly.
- Permissions, firewalls, network policies, and app compatibility must be evaluated.

### Docker Desktop Also Has Host Networking, With Conditions

Docker Desktop supports host networking in suitable versions (starting from the **4.34** series) as an **opt-in** feature enabled in Settings. It operates at **TCP/UDP (layer 4)**, not identically to sharing the full native Linux network stack across every protocol layer. It applies only to supported modes/containers; Windows containers and certain heightened isolation modes have limitations.

Therefore, never claim "`--network host` can never work on Docker Desktop" or "all native Linux behavior applies identically to Desktop." In practice, check your Desktop version docs and host networking settings before adopting this mode.

### Is Host Network Always "Safer" Because It Skips NAT?

No. Removing NAT overhead may benefit specific workloads, yet it **widens the connectivity surface** to the host. In learning environments and typical apps, prefer bridge mode with explicitly configured hostnames, switching to host networking only for genuine technical requirements.

## 10. Differences Across Linux, macOS, Windows, WSL2, and Remote Daemons

| Environment | How containers normally reach host services | Points to remember |
| --- | --- | --- |
| **Native Linux Docker Engine** | `--add-host host.docker.internal:host-gateway` or verified host/gateway IP | Host server usually must bind a reachable IP; host `127.0.0.1` is not automatically reachable from bridge |
| **Docker Desktop on macOS** | `host.docker.internal` | Docker daemon and Linux containers run inside a VM/backend; never hardcode bridge IPs |
| **Docker Desktop on Windows (Linux containers)** | `host.docker.internal` | Windows host, WSL2, Docker backend, and containers can be distinct environments |
| **Docker Engine installed natively inside a WSL2 distribution** | Native Linux daemon approach inside WSL + actual WSL network setup | Do not assume Docker Desktop behavior if not using the Desktop daemon |
| **Docker Desktop on Linux** | Often provides Desktop's special hostname; inspect backend and context | Desktop runs via a VM so it differs from native Linux Engine in several respects |
| **Remote Docker daemon** | Reachable IP of **the daemon host** or official service endpoint | `host-gateway` does not point back to the CLI laptop |
| **Windows containers** | Follows Windows container networking/HNS and specific support | Do not copy Linux bridge commands, `--network host`, or Linux files onto Windows containers |

### WSL2: Determine Where the Server Runs

On Windows there are at least three distinct cases:

1. Python/SQL Server runs **directly on the Windows host**, while Linux containers run via Docker Desktop.
2. The server runs **inside a WSL2 distribution**, while containers run via Docker Desktop.
3. Both Docker Engine and the server run **inside WSL2** in a native/custom Linux setup.

Even though everything lives on "the same laptop," these can be separate network namespaces/VMs. For case 1, `host.docker.internal` is a reasonable starting point. For cases 2 or 3, identify the server's runtime environment and exact network path rather than assuming Desktop hostnames resolve every service inside WSL.

### VPNs, Proxies, and Firewalls

Docker Desktop may route traffic through a backend with proxy/VPN integration; native Linux Docker Engine is directly governed by host routing and firewalls. A host firewall or VPN policy can block container requests even while `curl localhost` on the host succeeds.

If processes inside the container set `HTTP_PROXY`/`HTTPS_PROXY`, requests to `host.docker.internal` may accidentally traverse the proxy instead of connecting locally. Verify `NO_PROXY` is configured properly if organizational policy allows bypassing the proxy for internal endpoints.

## 11. Why the Default Gateway Is Not Always the "Host OS"

In standard Linux Docker Engine, a Docker bridge has a host-side gateway IP. Yet multiple networks exist:

- Default `bridge`.
- One or more user-defined bridges created by Docker/Compose.
- `internal`, overlay, macvlan/ipvlan, or specialized driver networks.
- VM networks under Docker Desktop.

A container sees a default route via a gateway, yet that gateway **is not necessarily the address for reaching apps on a macOS/Windows host**. Especially on Desktop, the bridge exists inside the Linux VM layer.

Inspect inside a Linux container **that has `ip` tools**:

```bash
ip route
ip address
```

From a Linux Docker Engine host:

```bash
docker network inspect bridge \
  --format '{{json .IPAM.Config}}'
```

**Do not use one container's route output to assume every container on every network shares the same host IP.** On a user-defined bridge, the gateway may differ from the default bridge. The `host-gateway` value provided by the daemon may also be configured independently.

### `internal` Networks and Egress

A Docker network with `internal: true` or an egress-restricted driver configuration may lack normal bridge access to the host or Internet. If a hostname is mapped in `/etc/hosts` yet requests still time out, check routes, network type, and connectivity policies.

## 12. Separating DNS, TCP, HTTP, and TLS Errors

A useful check identifies **which layer failed**.

```mermaid
flowchart TD
    A["Container needs to call host:8765"] --> B["Check host.docker.internal or target IP"]
    B --> C{"Name resolves?"}
    C -->|"No"| D["Docker Desktop DNS / Linux --add-host / Compose extra_hosts"]
    C -->|"Yes"| E["Check host listener and route/firewall"]
    E --> F{"TCP connects?"}
    F -->|"No"| G["Bind address, port, firewall, gateway, namespace"]
    F -->|"Yes"| H["Check HTTP status or TLS handshake"]
    H --> I{"Protocol/app valid?"}
    I -->|"No"| J["URL, path, auth, certificate, proxy"]
    I -->|"Yes"| K["Connectivity verified; record evidence"]
```

| Symptom | Likely cause | Next check |
| --- | --- | --- |
| `bad address 'host.docker.internal'` / `Could not resolve host` | Hostname unconfigured on Linux, or bad DNS/proxy | `/etc/hosts`, Docker Desktop backend, `--add-host` or `extra_hosts` |
| Immediate `Connection refused` | Path reaches IP, but no matching listener or firewall rejects | `ss -lntp` on host, port, and bind address |
| `Connection timed out` | Routing, firewall, VPN, `internal` network, or silent endpoint | Network attachments, host firewall, proxy, gateway |
| `HTTP 404` | TCP and HTTP reached the server, but path does not exist | Verify URL, path, virtual host |
| `HTTP 401/403` | Application authentication/authorization rejected call | Credentials, roles, origin policy, logs |
| TLS certificate verify failed | Hostname mismatch in cert, untrusted CA, or TLS proxy | Trust store, SANs, CA, TLS config |
| Host calls `localhost` successfully, container gateway call fails | Host service binds loopback only, firewall, or Desktop/VM routing | Check listener + exact destination IP |
| Works on Desktop, fails on Linux CI | Linux daemon lacks hostname mapping or server on another host | `--add-host`, context, server bind/route |
| Container A connects, Container B fails | Different network, route, firewall policy, or proxy env | `docker inspect` both containers, test from each source |
| Windows host server works, WSL server fails | Different WSL/backend environment; listener not where expected | Identify server process, IP/namespace, WSL mode |
| API reachable by IP, fails by name | Bad DNS alias / hosts entry | Compare IP and hostname, `/etc/hosts`, resolver |
| `-p` does not solve it | Confusing traffic direction | Clarify container → host vs. host → container |
| Host server running, container `localhost` fails | Container's isolated loopback | Use reachable host address instead of `localhost` |

### Commands for Gathering Evidence

First establish context:

```bash
docker context show
docker network ls
docker inspect CONTAINER --format '{{json .NetworkSettings.Networks}}'
docker inspect CONTAINER --format '{{json .HostConfig.ExtraHosts}}'
```

When the container has the required tools:

```bash
docker exec CONTAINER sh -c 'cat /etc/hosts'
docker exec CONTAINER sh -c 'cat /etc/resolv.conf'
docker exec CONTAINER sh -c 'wget -S -O /dev/null -T 3 http://host.docker.internal:8765/'
```

On a Linux host:

```bash
ss -lntp | grep ':8765'
docker network inspect bridge
```

`docker exec` commands require the container to be running with a shell/`wget`. A distroless or scratch image may lack these tools; use a debug container on the same network (in authorized environments) instead of installing tools into production images.

## 13. Testing with a Debug Container: Right Network Matters More Than Extra Tools

When the real app container has no shell or `curl`, you can run a temporary Alpine container to probe with equivalent topology:

```bash
docker run --rm \
  --network NETWORK_NAME \
  --add-host=host.docker.internal:host-gateway \
  alpine:3.21 wget -S -O /dev/null -T 3 \
  http://host.docker.internal:8765/
```

Replace `NETWORK_NAME` with the real network. This helps on Linux Docker Engine, though it **does not guarantee identical behavior to the app container** if the app container has different proxy env vars, networks, DNS configs, policies, or permissions. When needed, test inside the app container's exact namespace/endpoint or reproduce all conditions.

On Docker Desktop, you can omit `--add-host` because the hostname is usually provided automatically.

### Testing TCP vs. Testing the Application Are Different Tasks

A successful HTTP request to `/` does not confirm a database service on another TCP port will succeed. For PostgreSQL, MySQL, Redis, or TLS services, use the matching client/protocol tool to verify handshake, authentication, and authorization.

For instance, `curl http://host.docker.internal:5432` is not a valid PostgreSQL test. It can fail because it speaks HTTP to a non-HTTP server, even when TCP to the host is completely reachable.

### When Connections Fail After DNS Succeeds

Break down at least three steps:

1. **Name → address:** does the hostname map to the right IP and IPv4/IPv6 family?
2. **Address:port → listener:** is the host server listening on a reachable interface, and does the firewall allow it?
3. **Application protocol:** does the client use the proper HTTP/TLS/database protocol, path, SNI, credentials, and permissions?

Each failure requires fixing the **matching layer**, not changing all of Docker networking when the fault is a TLS certificate.

## 14. Security: Connecting to the Host Is a Trust Boundary

Just because a container can call a host service does not mean all host services should be exposed to containers. Hosts often run databases, caches, monitoring agents, admin daemons, and sensitive endpoints.

Principles:

- **Never have admin services listen on `0.0.0.0` just so "Docker can reach them."** Prefer binding a specific bridge interface IP on Linux or using restricted access channels.
- **Never expose an unauthenticated Docker API/daemon TCP socket** to containers. Control over the Docker daemon can be equivalent to root-level control over the host.
- **Never mount `/var/run/docker.sock`** into applications just to "access the host"; the Docker socket is an administrative API, not a TCP path to ordinary HTTP services.
- **Use authentication and TLS** for databases/APIs with sensitive data; special DNS names provide no authentication.
- **Enforce firewalls and source allowlists:** open ports only to required subnets/containers, not by default to the entire LAN or Internet.
- **Consider egress:** a compromised service can reach whatever host endpoints its network privileges allow. Network separation, DNS policies, and application authorization reinforce one another.
- **Never store credentials in images or Dockerfile `ENV`**; use appropriate runtime secret managers and protect logs and environment variables.
- **Watch out for SSRF:** if a containerized app acts as an HTTP proxy or fetches arbitrary user-supplied URLs, an attacker may direct it to `host.docker.internal` or the gateway IP to hit host services.
- **Separate dev and prod configs:** convenience hostnames for Docker Desktop are not production endpoints. Never ship defaults pointing to a developer's host.
- **Limit debug output:** `docker inspect` dumps, proxy env vars, or request traces can leak paths, internal URLs, headers, and credentials; never paste sensitive logs into public issues.

### When Should a Host Service Move into the Compose Project?

If both the API and PostgreSQL are part of your dev environment, running them as **two services on a user-defined Compose network** and calling `db:5432` is cleaner than routing through the Docker host. This keeps environments consistent and reproducible.

However, not every host service belongs in containers: a shared enterprise database, specialized hardware, host metrics, or an agent managed outside Compose may still require container → host flows. Decide based on deployment model, permissions, and risk—not merely which DNS name feels convenient.

## 15. Comparing Connectivity Approaches

| Approach | When appropriate | Conditions and limitations |
| --- | --- | --- |
| **`host.docker.internal` on Desktop** | Linux dev containers calling API/database on macOS/Windows host | Provided by Docker Desktop special DNS; must check listener, firewall, WSL/backend |
| **`--add-host ...:host-gateway` on Linux** | Bridge containers calling the Linux daemon host | Engine must support token, host service reachable on mapped IP, firewall allows |
| **Specific interface/gateway address** | Fixed environments with managed subnets | Not portable; requires managing addresses, bindings, routes |
| **`--network host`** | Specialized need for host network / bypassing NAT | Native Linux or Desktop opt-in; weakens network isolation, `-p` does not apply |
| **Service/container name on same Docker network** | Both services containerized on same Engine/network | Needs user-defined network and app listening on container port; avoids host OS |
| **Official service DNS endpoint** | Production, CI, remote daemon, or multi-host setups | Needs proper routing, TLS, auth, service discovery, and network policies |
| **Managed SSH tunnel / VPN / proxy** | Service only reachable across another secure network | Needs clear auth, routing, and endpoint/tunnel operations |

**Design recommendation:** use environment-configurable hostnames/URLs rather than hardcoded gateway IPs; apply each approach only where it can be properly tested and secured.

## 16. Common Misconceptions

| Statement | True or false? | Explanation |
| --- | --- | --- |
| "`localhost` inside a bridge container is always the host machine." | **False** | Loopback belongs to the container's network namespace |
| "Setting `-p 8765:8765` lets the container call a server on the host." | **False** | Publishing is for host → container |
| "`EXPOSE 8765` automatically opens a port on the host." | **False** | Image metadata only |
| "`host.docker.internal` always works automatically on Linux Docker Engine." | **False** | May require adding the `host-gateway` mapping |
| "`host-gateway` always equals `172.17.0.1`." | **False** | Depends on daemon/config/network |
| "The bridge gateway in Docker Desktop is always the macOS/Windows host IP." | **False** | The gateway may belong to the Linux VM |
| "A server bound only to `127.0.0.1` on a Linux host always accepts requests to the bridge IP." | **False** | The listener normally does not bind that IP |
| "`0.0.0.0` is safe because only the local machine sees it." | **False** | Can listen on multiple interfaces; needs a firewall |
| "A host-network container still needs `-p` publishing." | **False** | `-p` has no effect in host networking |
| "Host networking never exists on Docker Desktop." | **False** | Supported Desktop versions have an opt-in feature with limits |
| "With Docker CLI on a laptop using a remote daemon, `host-gateway` points to the laptop." | **False** | Mapping lives on the daemon/server |
| "Resolving the name means the API will return HTTP success." | **False** | TCP listener, TLS, and auth still matter |
| "A container resolving `db` means the DB is protected." | **False** | DNS is not an authorization mechanism |
| "Using `host.docker.internal` makes every host service secure." | **False** | Access controls, firewalls, and transport security are still required |

## 17. Self-Check Exercises and Questions

**Exercise 1 – Loopback.** A Linux host runs an HTTP server on `127.0.0.1:8765`. A bridge container calling `http://localhost:8765` gets `Connection refused`. Explain why. Is adding `--add-host host.docker.internal:host-gateway` enough?

**Exercise 2 – Desktop/Linux differences.** A dev app succeeds calling `http://host.docker.internal:8765` on Windows Docker Desktop, yet fails to resolve the name on a Linux CI Docker Engine. Write the appropriate `docker run` flag or Compose setting and note remaining requirements.

**Exercise 3 – Reversed host and container.** You need a client inside a container to call a server running on the host. Why is `docker run -p 8765:8765 CLIENT_IMAGE` usually wrong? Which flow is `-p` for?

**Exercise 4 – Listener.** On a Linux host, `ss -lntp` shows `127.0.0.1:5432`. A container using `host-gateway` resolves it to `172.x.y.1` yet fails to reach the DB. Name three controlled evaluation/remediation options without simply exposing the DB on all interfaces.

**Exercise 5 – Desktop VM.** Why might `172.17.0.1` not point to the Windows/macOS host when running containers on Docker Desktop? Which hostname does Docker Desktop documentation recommend for host services?

**Exercise 6 – WSL2.** A service runs inside a WSL2 distribution while containers use Docker Desktop. Why must you know whether the service runs in WSL or on the Windows host before choosing an endpoint?

**Exercise 7 – Host networking.** Compare `docker run --network host` on native Linux vs. the bridge model regarding loopback, port mapping, and isolation. Note limitations of Docker Desktop host networking.

**Exercise 8 – HTTP vs. TCP.** A container establishes TCP to a database, yet `curl http://host.docker.internal:5432` reports an HTTP error. Is that enough to conclude there is no network path? Which layer should the next test target?

**Exercise 9 – Proxy.** A container sets `HTTPS_PROXY` to a corporate proxy and `NO_PROXY` omits `host.docker.internal`. Why might internal requests take the wrong path? What should you configure/check?

**Exercise 10 – Security.** An API lets users fetch arbitrary URLs. If the API can call `host.docker.internal`, what is the risk to host management services? Name at least three mitigations.

### Answer Guide

1. Container `localhost` is not the host. Name mapping only supplies an IP; a server bound only to host loopback may still reject requests arriving over the bridge gateway on native Linux.
2. Add `--add-host=host.docker.internal:host-gateway` or Compose `extra_hosts`. Then check bind address, firewalls, gateway mapping, Docker context, and routing.
3. `-p` publishes a container port for host access; container → host needs a reachable host endpoint without necessarily publishing container ports.
4. Bind the DB to the specific bridge interface with firewall/ACLs; use a managed network/tunnel; or place the DB on an authenticated Compose network. Do not blindly switch to public `0.0.0.0`.
5. That IP may be the bridge gateway inside the Linux VM. Use `host.docker.internal`.
6. WSL has its own environment/network; verify the server process, listener, and Docker Desktop's WSL integration rather than guessing from the physical machine name.
7. Linux host mode shares the host's network namespace, neither needs nor supports bridge `-p` publishing, and reduces isolation. Desktop offers an opt-in feature on supported versions, mainly at TCP/UDP layer 4 with limits.
8. No. HTTP speaks the wrong protocol to a database. Use a proper TCP/database client to check handshake, auth, and TLS separately.
9. The client may route requests to the proxy despite targeting a host service; verify proxy policies, add internal names/IPs to `NO_PROXY`, and review sanitized logs.
10. SSRF can reach host-only services with the container's network privileges. Restrict allowed URLs/destinations, enforce auth and firewalls, avoid exposing the Docker API, and control egress and secrets.

## References

- [Docker Docs – Networking how-tos on Docker Desktop](https://docs.docker.com/desktop/features/networking/networking-how-tos/): `host.docker.internal`, `gateway.docker.internal`, and examples of connecting to host services.
- [Docker Docs – Host network driver](https://docs.docker.com/engine/network/drivers/host/): host networking behavior, port publishing, and conditional support on Docker Desktop.
- [Docker Docs – Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service hostnames, DNS, and `extra_hosts: host-gateway`.
- [Docker Docs – Docker Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): using `--add-host` with `host-gateway` during builds (distinct from `docker run` runtime).
- [Docker Docs – Networking on Docker Desktop](https://docs.docker.com/desktop/features/networking/): VM backend model, host firewalls, proxies, and networking differences.

## Conclusion

**For a container to call a service on the host, you must pick the right host endpoint from the container's perspective.** In bridge mode, `localhost` is the container, not the host. On Docker Desktop, `host.docker.internal` is the standard choice; on Linux Docker Engine, you may need `--add-host host.docker.internal:host-gateway` or a managed endpoint. Both still depend on the host service having a reachable listener, routing, permissive firewall, and matching protocol.

When troubleshooting, ask in order: *Where is the Docker daemon running? Where is the server actually running? What address does the hostname resolve to? Is a listener on that address/port? Do TCP, TLS, and the app work?* Separate container → host flows from host → container port publishing, and never treat host networking as a "shortcut" to bypass network controls.

A convenient dev connection should never become a production vulnerability. Use environment-configurable URLs, restrict access permissions, keep host management services unexposed, and verify from the right network namespace. Doing so keeps Docker deployments consistent across Linux, Docker Desktop, and CI/remote daemons, easier to debug, and protected by clear security boundaries.
