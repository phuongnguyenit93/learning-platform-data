# The Scope of `localhost` in Each Network Namespace

## Learning Objectives

After this lesson, you will be able to:

- Explain why `localhost`, `127.0.0.1`, and `::1` refer to the **loopback of the network environment executing the program**, not always the developer's machine.
- Distinguish the network namespaces of the Docker host, individual containers on a bridge network, and cases of **sharing a network namespace** or using `--network host`.
- Explain why a service listening only on `127.0.0.1` inside a container normally **cannot be reached from other containers or via port publishing**, whereas `0.0.0.0` listens on appropriate IPv4 addresses.
- Use Docker user-defined bridge networks and **container/service-name DNS** instead of calling `localhost` when two containers need to communicate.
- Distinguish `EXPOSE`, `--publish`/`-p`, container application ports, host ports, host bind addresses, and server bind addresses.
- Know when `host.docker.internal`, `host-gateway`, `network_mode: host`, or `network_mode: service:...` are needed, along with Docker Engine and Docker Desktop platform limits.
- Complete labs verifying connections from the host, from a client container, and from the server container itself; diagnose DNS, bind address, port publishing, firewall, and runtime issues.

## 1. The Foundational Question: “Whose `localhost`?”

A common error in containerized apps:

~~~text
DATABASE_URL=postgres://user:password@localhost:5432/app
~~~

On a developer machine, this works when Postgres runs as a process **on that same machine**. Yet when the API is packaged into a container and the database runs **in another container**, `localhost:5432` inside the API container points to **the API container itself**, not the Postgres container.

**Short rule:** Loopback addresses belong to the **network namespace of the process initiating the connection**. The exact same address string in different environments can resolve to completely different endpoints.

~~~mermaid
flowchart TD
    H["Docker host<br/>host network namespace<br/>127.0.0.1"]
    A["Container api<br/>namespace A<br/>127.0.0.1"]
    D["Container db<br/>namespace B<br/>127.0.0.1"]
    N["User-defined bridge<br/>docker network"]
    H -->|"publish port (if configured)"| A
    A <-->|"IP/DNS on bridge<br/>api:PORT ↔ db:PORT"| N
    D <-->|"IP/DNS on bridge"| N
    A -. "localhost inside api DOES NOT point to db" .-> D
~~~

The dashed arrow indicates a **mistake to avoid**, not a route created automatically by Docker.

## 2. What Is a Network Namespace?

On Linux, a **network namespace** isolates a slice of the network stack, including interfaces, IP addresses, routes, and socket/listening port tables. Docker normally creates a dedicated network namespace for each Linux container on a bridge network.

A container sees:

- A loopback interface `lo` holding `127.0.0.1`, and `::1` when IPv6 loopback is configured.
- An interface attached to the Docker bridge, typically `eth0` with an internal address.
- Routes and DNS settings provided by Docker/runtime.
- Sockets bound by processes inside **that same namespace**.

Containers `api` and `db` can both use **port 8080** in their separate network namespaces without conflict because each namespace maintains its own socket table.

### Network Namespaces vs. Other Namespace Types

| Scope | Typical mechanism | What is isolated |
| --- | --- | --- |
| Network | Network namespace | IPs/interfaces/routes/sockets and loopback. |
| Process | PID namespace | Process/PID visibility. |
| Filesystem/mount | Mount namespace | Mount points and filesystem view. |
| Hostname | UTS namespace | Hostname/domainname inside the environment. |
| User identity | User namespace | UID/GID mappings and privileges. |

Thus **same host, same image, or same Docker network does not mean same loopback**. Only under an explicit **shared network namespace** configuration do processes share loopback addresses and sockets.

## 3. `localhost`, `127.0.0.1`, `::1`, and `0.0.0.0`

These strings are frequently misunderstood as interchangeable:

| Value | Type | Primary meaning |
| --- | --- | --- |
| `localhost` | Hostname | Resolved per environment config, typically to `127.0.0.1` or `::1`. |
| `127.0.0.1` | IPv4 loopback | Refers to loopback inside the current network namespace. |
| `127.0.0.0/8` | IPv4 loopback block | Loopback address range; `127.0.0.1` is the standard address. |
| `::1` | IPv6 loopback | Refers to IPv6 loopback in the current namespace if IPv6 is enabled. |
| `0.0.0.0` | IPv4 wildcard bind | **When a server binds**, listens on all suitable local IPv4 addresses in that namespace. |
| `::` | IPv6 wildcard bind | When a server binds, listens on IPv6; accepting IPv4-mapped connections depends on socket options and OS. |

**Never use `0.0.0.0` as an “address for a client to call.”** It is meaningful on the **server side when listening**, not as the name of another service.

### An IPv6 Subtlety

When a client calls `http://localhost:8080`, the resolver may try `::1` before `127.0.0.1`. If the server listens only on IPv4, the client may fail one attempt or fall back depending on the library. When diagnosing, test explicit targets:

~~~bash
curl -4 -v http://localhost:8080/
curl -6 -v http://localhost:8080/
curl -v http://127.0.0.1:8080/
~~~

These examples only apply when **a server is running at the target address/port**. `-6` can fail if the namespace or machine lacks IPv6 support; that does not mean Docker networking is broken.

## 4. Viewed from Three Places: Host, Container A, Container B

Suppose a Linux Docker Engine has two containers on a user-defined bridge network:

~~~text
Host                     Container api                 Container db
localhost:18080           localhost:8080               localhost:5432
       |                        |                            |
       | -p 18080:8080          | API process                | PostgreSQL
       +----------------------> |                            |
                                +------ db:5432 -----------> |
~~~

| Connection origin | Where `localhost` points | How to call another database container |
| --- | --- | --- |
| Shell on Engine host | Host's loopback. | Through a published host port if configured, or another permitted route. |
| App inside container `api` | `api`'s own loopback. | `db:5432` on the shared network, when DNS and service are configured right. |
| Process inside container `db` | `db`'s own loopback. | Use `localhost` only when calling a **service inside `db`'s network namespace**. |
| A separate `curl` test container | The test container's own loopback. | Target container's DNS name or host gateway as appropriate. |
| User's web browser | The machine running the browser. | Public domain/URL/port of the app, or a port published locally on that machine. |

In particular, frontend JavaScript running in a browser might fetch `http://localhost:3000`, yet **`localhost` is the user's browser machine**, not the container that served the HTML file. That is a distinct bug class from a backend container calling a database in Docker.

## 5. Loopback-Bound Servers vs. All-Interface-Bound Servers

A service that must be reached **from other containers** normally must listen on an interface other containers can route to.

Compare two Python commands:

~~~bash
# Listen ONLY on loopback inside the container
python -m http.server 8080 --bind 127.0.0.1

# Listen on suitable local IPv4 interfaces inside the container
python -m http.server 8080 --bind 0.0.0.0
~~~

If the container holds hypothetical bridge IP `172.20.0.3`:

- Server binds `127.0.0.1:8080`: connections **from inside that namespace** via loopback succeed; connections to `172.20.0.3:8080` normally fail to reach that socket.
- Server binds `0.0.0.0:8080`: accepts connections to both `127.0.0.1:8080` and `172.20.0.3:8080` if networking/firewalls permit.

That is why a dev server works with `curl localhost` **inside the container**, yet fails from the host or other containers even when ports are configured.

### Check Framework Defaults

Never assume every web framework binds `0.0.0.0`. Many development servers default to loopback only; some require `--host 0.0.0.0`, `listen_address`, or `HOST=0.0.0.0`. Check the **actual application configuration**, not just `EXPOSE` in the Dockerfile.

**Security warning:** binding `0.0.0.0` allows receiving connections on suitable container interfaces; it **does not automatically publish the app to the Internet**. Use network segmentation, restricted port mappings, firewalls, and authentication to control who may connect.

## 6. `EXPOSE`, `--publish`, and Bind Address Are Three Separate Things

Dockerfile:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY . .
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
~~~

`EXPOSE 8080` is **metadata** documenting the expected port. It does not guarantee a process listens, does not publish ports, and does not open firewalls.

At runtime:

~~~bash
docker run -d --name web-demo -p 127.0.0.1:18080:8080 my-web:1.0
~~~

Each part has a distinct meaning:

| Part | Where it applies | Meaning |
| --- | --- | --- |
| `--bind 0.0.0.0` | Inside container | Process accepts connections on IPv4 interfaces inside container namespace. |
| Trailing `8080` in `-p` | Container port | Port Docker forwards to; must match the service's listening port. |
| `18080` | Host port | Port called by clients on the host. |
| Leading `127.0.0.1` in `-p` | Host-side bind address | Restricts host publishing to host loopback per Engine support/version. |
| `EXPOSE 8080` | Image metadata | Declares intent; does not create port forwarding. |

**A host loopback mapping cannot fix a server bound wrongly inside the container.** If the web server binds only `127.0.0.1` inside the container, traffic Docker forwards to the container's bridge interface still cannot reach the service.

### `-p 8080:80` Is Not Equivalent to `-p 127.0.0.1:8080:80`

~~~bash
# Normally publishes on host interfaces per Docker policy
docker run -p 8080:80 nginx:alpine

# Restricts host-side publishing to IPv4 loopback
docker run -p 127.0.0.1:8080:80 nginx:alpine
~~~

When host IP is omitted, Docker may publish across multiple host interfaces, risking exposure to external networks. In labs, use `127.0.0.1:HOSTPORT:CONTAINERPORT` when local-only access is intended.

**Version detail:** For Docker Engine **prior to 28.0.0**, Docker documentation notes edge cases where hosts on the same L2 network could still reach loopback-published ports. Never treat loopback binding as the sole protection for sensitive data; keep Engine updated and enforce proper firewalls.

## 7. Connecting Containers on a User-Defined Bridge

User-defined `bridge` networks provide **embedded DNS by container name and network alias** among containers on the same network. This is the standard way frontend, API, and database communicate in a multi-container Docker app.

~~~bash
docker network create app-net
docker run -d --name api --network app-net my-api:1.0
docker run -d --name db --network app-net postgres:18
~~~

These image names are **architectural examples**, not runnable verbatim: the API and Postgres require proper configuration and credentials. Inside container `api`, a typical connection string is:

~~~text
postgresql://appuser:<password-from-secret-store>@db:5432/appdb
~~~

This works because `db` resolves on the shared network, not because Docker turned `api`'s `localhost` into the database's loopback.

### Do You Need to Publish the Database Port?

**Not required** when only containers on the shared network need database access. Port publishing is for **host or external clients** coming inbound; container-to-container traffic on the same bridge calls the container port directly, e.g., `db:5432`.

| Connection | Typical endpoint | Need `-p` on database? |
| --- | --- | --- |
| `api` → `db` on same user-defined bridge | `db:5432` | No. |
| Host client → `db` | `127.0.0.1:15432`, if publishing `15432→5432` | Yes, if connecting directly from host this way. |
| External host client → database | Authorized endpoint per network policy | Architecture-dependent; avoid exposing databases publicly. |

### Default Bridge vs. User-Defined Bridge

Docker includes a default `bridge` network, yet **automatic container-name DNS** is recommended on **user-defined bridges**. Do not rely on legacy `--link` or hardcoded IPs for service discovery.

## 8. Docker Compose: Use Service Names Instead of `localhost`

Compose creates a dedicated project network by default and registers service names in embedded DNS. Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    ports:
      - "127.0.0.1:18080:8080"

  db:
    image: postgres:18
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      # Illustrative example: use a secret manager in real deployments.
      POSTGRES_PASSWORD: local-lab-only
    volumes:
      - db_data:/var/lib/postgresql

volumes:
  db_data:
~~~

**This is an illustrative configuration**, not a complete production setup. `example/api:1.0` is a placeholder, and databases require secrets policies, healthchecks, backups, and verifying data path conventions for the image variant. This Compose snippet demonstrates:

- Container `api` uses `db:5432` to connect to the database service.
- The host uses `127.0.0.1:18080` to access the published HTTP API.
- `ports` on `api` does not create internal DNS; service-name DNS comes from Compose's network.
- `db` needs no `ports` when only `api` uses it.

### Host Port vs. Container Port in Compose

Example:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18081:80"
~~~

A browser on the host opens `http://127.0.0.1:18081`. Another container on the **same Compose network** calls `http://web:80`. Calling `http://web:18081` fails because **18081 is the host port**, not Nginx's default listening port on the internal network.

### When a Service Recreates

A container may get a new IP, while Compose preserves the **service name**. Therefore configure URLs with service hostnames rather than hardcoding `172.x.x.x`. Applications must handle DNS re-resolution, timeouts, and reconnects when old connections drop after recreation.

## 9. Host Calling Container: Port Publishing Is the Standard Path

Request flow from host:

~~~mermaid
flowchart LR
    H["Host<br/>curl 127.0.0.1:18080"] --> P["Docker port publishing<br/>host 18080 → container 8080"]
    P --> C["Container web<br/>listen 0.0.0.0:8080"]
~~~

Standalone example:

~~~bash
docker run -d --name sample-web \
  --publish 127.0.0.1:18080:8080 \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0
~~~

On a **local Docker Engine**:

~~~bash
docker port sample-web
curl -i http://127.0.0.1:18080/
docker logs --tail 20 sample-web
docker stop sample-web
docker rm sample-web
~~~

This example returns a directory listing, not a real app. If the host port is occupied or the Engine is remote, adjust the port/address and verify before concluding networking is broken.

**Important note:** When Docker context points to a remote server, `-p 127.0.0.1:18080:8080` publishes on the **daemon host's** loopback—it does not automatically tunnel back to the laptop running Docker CLI.

## 10. Container Calling the Host: `host.docker.internal`

Another case is a **real server running on the host**, while the client runs inside a container. Calling `127.0.0.1` from the container targets the container itself and therefore fails.

On **Docker Desktop** running Linux containers, the special hostname:

~~~text
host.docker.internal
~~~

is provided by Docker Desktop so containers can find an internal endpoint reaching the host. For instance, if an HTTP server on the host listens on a reachable host address:

~~~bash
docker run --rm alpine:3.21 \
  wget -qO- http://host.docker.internal:8000/
~~~

**Requires a real server on port 8000 and host firewall permission.** Key caveats:

- `host.docker.internal` targets the host from the container's viewpoint, **not another service container**.
- It is not present by default on every Linux Docker Engine or non-Desktop container runtime.
- A host server bound only to `127.0.0.1` may **refuse** connections arriving via the internal host gateway address depending on Desktop/OS mechanics. Check the listen address and firewall before changing to `0.0.0.0`.
- `gateway.docker.internal` on Docker Desktop refers specifically to the VM gateway and cannot arbitrarily replace any URL.

### Linux Engine: `host-gateway` Is an Alternative

On Linux Docker Engine versions supporting it, you can declare an explicit host mapping with `--add-host`:

~~~bash
docker run --rm \
  --add-host host.docker.internal:host-gateway \
  alpine:3.21 \
  wget -qO- http://host.docker.internal:8000/
~~~

`host-gateway` resolves to a gateway address determined by Docker/daemon config; it **does not mean `127.0.0.1`**. The host service must listen on an address reachable from the container, and firewall policy must permit it.

In Compose:

~~~yaml
services:
  client:
    image: alpine:3.21
    command: ["sh", "-c", "wget -qO- http://host.docker.internal:8000/"]
    extra_hosts:
      - "host.docker.internal:host-gateway"
~~~

This config is appropriate only when the Engine supports `host-gateway` and the host actually runs the matching server. On Docker Desktop, the hostname may already work automatically without adding the mapping.

**When two containers share a network, prefer service-name DNS** instead of routing through a host-published port via `host.docker.internal`. Looping through the host adds unnecessary complexity around firewalls, ports, and deployment config.

## 11. Exception: `--network host`

On **native Linux Docker Engine**, a container started with:

~~~bash
docker run --rm --network host alpine:3.21 \
  sh -c 'echo "host network mode"'
~~~

shares the **host's network namespace** instead of having an isolated bridge namespace. In that case, `127.0.0.1` inside the container means the host loopback. Important consequences:

- Ports can collide directly with other processes on the host.
- `-p`/`--publish` has no bridge-style effect and is normally ignored with a warning.
- Network isolation is weaker than bridge; some workloads require specific visibility/permissions.
- The container can still remain isolated in mount/PID/user namespaces; `--network host` does not disable all namespaces.

**Docker Desktop:** Host networking is supported as an **opt-in feature** on compatible Desktop versions (Docker Docs notes from 4.34 onward). It operates at the **TCP/UDP (Layer 4)** level with limitations: it is not equivalent to giving the container direct access to every physical interface or low-level networking capability of a macOS/Windows host as on native Linux.

**Never state an absolute rule** that “`--network host` on macOS/Windows behaves identically to native Linux.” Check Desktop version, settings, Linux containers mode, and exact protocol needs. Unless host networking is strictly required, a user-defined bridge plus port publishing is cleaner and better isolated.

## 12. Another Exception: Two Containers Sharing One Network Namespace

Docker supports `--network container:<container-id-or-name>` in compatible configurations. The second container shares the **first container's network namespace**.

~~~text
Container api (network namespace X)
        ↑
        └── Container debug created with --network container:api
            -> localhost of debug and api share namespace X
~~~

For example, if `api` listens on `127.0.0.1:8080`:

~~~bash
docker run --rm \
  --network container:api \
  alpine:3.21 wget -qO- http://127.0.0.1:8080/
~~~

Here `api` is a placeholder for an actual running container; runtime constraints apply.

When sharing a network namespace:

- Both containers share loopback and bound sockets within that shared network namespace.
- They cannot bind the same IP/TCP port already held by another process in that namespace.
- Many networking flags (such as publishing separate ports on the joining container) do not apply as with independent namespaces.
- Joining containers are often diagnostic tools or sidecars, and require tight privilege and trusted-image controls.

In Docker Compose, `network_mode: "service:api"` is the corresponding option to reuse another service's network namespace within the project. This is an **intentional exception**; it never happens automatically simply because two services share a Compose network.

## 13. `--network none`: `localhost` Still Exists in an Isolated Namespace

`none` is the network driver used when you do not want standard network interfaces attached to a container:

~~~bash
docker run --rm --network none alpine:3.21 \
  sh -c 'cat /etc/hosts; echo "no external interface"'
~~~

The container still keeps a loopback interface per network namespace semantics, but receives no external Docker bridge interface. Therefore:

- Processes **inside the same container** can still talk over local sockets/loopback.
- Do not assume access to the host, Internet, or other containers.
- Do not use `--network none` for an API needing to call another database container unless another explicit IPC channel is designed.

`localhost` in `none` mode does not point to the host. It remains scoped to the container's own network namespace, merely lacking external routes.

## 14. Main Lab: Demonstrating Three Address Scopes with Two Containers

This lab runs on Docker Engine **Linux containers**, using `python:3.12-alpine` for HTTP servers and `alpine:3.21` as the client. No Dockerfile or workspace file edits are required.

**Scope:** Run only on an authorized local/lab Engine. If your Docker context points to remote/production, switch to a test Engine first. Multi-line commands use POSIX shell `\` line continuations (Linux/macOS); PowerShell users can write them on one line.

### Step 1 — Check Resources Before Creating

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker network ls --filter name=localhost010-net
docker ps -a --filter name=localhost010-
~~~

If those network/container names already exist and do not belong to your lab, **pick a new prefix for every name**; never delete others' work. Host ports `18080` and `18081` must be free for the publishing parts.

### Step 2 — Create a User-Defined Bridge Network

~~~bash
docker network create localhost010-net
docker network inspect localhost010-net
~~~

Docker Engine creates the bridge network and assigns addresses as containers attach. No manual subnet/IP is needed to study `localhost`.

### Step 3 — Start a Server Container Listening on All IPv4 Interfaces

~~~bash
docker run -d --name localhost010-api \
  --network localhost010-net \
  python:3.12-alpine sh -c \
  'printf "hello-from-api\n" > /tmp/index.html; exec python -m http.server 8080 --bind 0.0.0.0 --directory /tmp'
~~~

Verify:

~~~bash
docker ps --filter name=localhost010-api
docker logs --tail 20 localhost010-api
docker inspect --format '{{json .NetworkSettings.Networks}}' localhost010-api
~~~

The server listens on `0.0.0.0:8080` **inside `localhost010-api`'s namespace**, ready for containers on `localhost010-net` to call by name.

If `docker run -d` returns an ID yet the process exits immediately, check `docker ps -a` and logs before running the client. Newly started servers may take a brief moment to become ready.

### Step 4 — Call the Right Server Name from a Client Container

~~~bash
docker run --rm --network localhost010-net \
  alpine:3.21 wget -qO- http://localhost010-api:8080/
~~~

Expected output:

~~~text
hello-from-api
~~~

Because both containers share the user-defined bridge, embedded DNS resolves `localhost010-api` to the server's address. They talk over **container port 8080**, needing no `-p` on the server.

### Step 5 — Intentionally Call the Wrong `localhost` from the Client

~~~bash
docker run --rm --network localhost010-net \
  alpine:3.21 sh -c \
  'if wget -T 3 -qO- http://127.0.0.1:8080/; then echo "UNEXPECTED: client loopback has a server"; else echo "EXPECTED: localhost belongs to client"; fi'
~~~

Expected output:

~~~text
EXPECTED: localhost belongs to client
~~~

You may also see `connection refused` from `wget`. **This failure is intentional in the lab**, proving the client container has no server at its own `127.0.0.1:8080` even though another server shares the network.

### Step 6 — Observe the Server Calling Its Own `localhost`

~~~bash
docker exec localhost010-api python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/").read().decode().strip())'
~~~

Expected output:

~~~text
hello-from-api
~~~

Compare Step 5 and Step 6: the string `127.0.0.1:8080` is identical, yet **the callers execute in two different network namespaces**.

## 15. Extended Lab: Server Bound to `127.0.0.1` Inside the Container

### Step 1 — Create a Second Server Listening on Loopback Only

~~~bash
docker run -d --name localhost010-loopback \
  --network localhost010-net \
  --publish 127.0.0.1:18081:8081 \
  python:3.12-alpine sh -c \
  'printf "loopback-only\n" > /tmp/index.html; exec python -m http.server 8081 --bind 127.0.0.1 --directory /tmp'
~~~

This server has published port `18081→8081`, yet **binds only `127.0.0.1:8081` inside the container**.

### Step 2 — Call from Within the Server's Own Namespace

~~~bash
docker exec localhost010-loopback python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8081/").read().decode().strip())'
~~~

Output:

~~~text
loopback-only
~~~

### Step 3 — Test from Another Container via DNS

~~~bash
docker run --rm --network localhost010-net \
  alpine:3.21 sh -c \
  'if wget -T 3 -qO- http://localhost010-loopback:8081/; then echo UNEXPECTED; else echo EXPECTED-UNREACHABLE; fi'
~~~

Expected output is `EXPECTED-UNREACHABLE`. The server is not listening on its bridge interface address.

### Step 4 — Test from Host via Published Port

On a **local** Docker Engine:

~~~bash
curl -i --max-time 3 http://127.0.0.1:18081/
~~~

The connection normally fails even though `docker port localhost010-loopback` shows a mapping. The cause is **the server socket bound the wrong interface inside the container namespace**, not Docker forgetting the host port mapping.

**Lesson learned:** `-p` cannot fix an app listening only on loopback inside a container. To allow callers outside that namespace, configure the server to listen on the right container interface, typically `0.0.0.0` for IPv4, and enforce access control via network/port policies.

## 16. Proper Publishing Lab: Comparing Host and Internal Network Paths

### Step 1 — Create Another Server with a Host Port Mapping

~~~bash
docker run -d --name localhost010-pub \
  --network localhost010-net \
  --publish 127.0.0.1:18080:8080 \
  python:3.12-alpine sh -c \
  'printf "published-server\n" > /tmp/index.html; exec python -m http.server 8080 --bind 0.0.0.0 --directory /tmp'
~~~

### Step 2 — From Host

~~~bash
docker port localhost010-pub
curl -i http://127.0.0.1:18080/
~~~

Expected response body is `published-server`.

### Step 3 — From a Client Container

~~~bash
docker run --rm --network localhost010-net \
  alpine:3.21 wget -qO- http://localhost010-pub:8080/
~~~

The client container does not need to know host port 18080: it calls **service name + container port 8080** directly. This avoids depending on differing port mappings across laptops, CI, and staging.

### Step 4 — Verify Two Independent Paths

| Request origin | URL | Mechanism |
| --- | --- | --- |
| Local host | `http://127.0.0.1:18080/` | Host loopback → Docker port forwarding → container port 8080. |
| Container on same network | `http://localhost010-pub:8080/` | Embedded DNS → container bridge IP → port 8080. |
| Client container calling localhost | `http://127.0.0.1:8080/` | Still client's own loopback; does not reach server. |

If Docker Engine runs on a remote host, the first row must be tested **from that remote host**, not from the laptop running the Docker CLI.

## 17. Advanced Lab: Share a Network Namespace So `localhost` Works

Run only while `localhost010-api` from the main lab is still running:

~~~bash
docker run --rm \
  --network container:localhost010-api \
  alpine:3.21 wget -qO- http://127.0.0.1:8080/
~~~

Expected output:

~~~text
hello-from-api
~~~

This is an **intentionally constructed exception**: the Alpine container now shares `localhost010-api`'s network namespace, so `127.0.0.1:8080` actually targets the server in that shared namespace.

Comparison:

| How client container runs | Shares Docker network? | Shares network namespace? | Client's `localhost` reaches API? |
| --- | --- | --- | --- |
| `--network localhost010-net` | Yes. | **No.** | No. |
| `--network container:localhost010-api` | Uses API's network stack. | **Yes.** | Yes, if API listens on loopback/matching port. |

Do not use namespace sharing as a “quick fix for all localhost problems” in production: it alters isolation boundaries and port/process management between containers. For normal services, service-name DNS on a dedicated network is cleaner to operate.

## 18. Clean Up Only the Lab Resources

Background containers from the lab:

~~~bash
docker ps -a --filter name=localhost010-
docker network inspect localhost010-net
~~~

If you created all three servers and confirmed **they belong to this lab**, stop/remove them:

~~~bash
docker stop localhost010-api localhost010-loopback localhost010-pub
docker rm localhost010-api localhost010-loopback localhost010-pub
docker network rm localhost010-net
~~~

If you completed only part of the lab, delete only resources you **actually created**. Docker refuses removing a network while containers remain connected; check endpoints/containers rather than forcing cleanup on shared networks.

**No need for `docker system prune`.** Nor do you need to remove the `alpine`/`python` images, as other labs or workloads may share them.

## 19. Layer-by-Layer Diagnostics via Docker CLI

An effective diagnostic process starts **inside the requesting container** rather than testing solely from the host.

### 19.1. Confirm Docker Engine/Context

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
~~~

On a remote context, both published ports and networks belong to the remote daemon. Never assume your laptop's `localhost` is the Engine's `localhost`.

### 19.2. Confirm Service Is Still Running

~~~bash
docker ps -a
docker logs --tail 40 CONTAINER_NAME
docker container inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' CONTAINER_NAME
~~~

Replace `CONTAINER_NAME` with a valid name. `docker run -d` returning an ID does not prove the server is ready; inspect logs and test with real requests.

### 19.3. Confirm Listen Address, Port, and Network

~~~bash
docker container inspect --format 'Ports={{json .NetworkSettings.Ports}}' CONTAINER_NAME
docker container inspect --format 'Networks={{json .NetworkSettings.Networks}}' CONTAINER_NAME
docker network inspect NETWORK_NAME
docker port CONTAINER_NAME
~~~

`docker port` shows only the **host mapping**, not whether a process listens on that port inside the container. Depending on the base image, `ss`/`netstat` may be absent; use logs, a temporary debug container, or an appropriate HTTP client.

### 19.4. Check DNS and Connectivity from the Right Location

On a user-defined bridge with server `api` on port 8080:

~~~bash
docker run --rm --network NETWORK_NAME \
  alpine:3.21 sh -c 'cat /etc/resolv.conf; wget -T 3 -S -O - http://api:8080/'
~~~

This is a **template**: substitute your network/service names. If DNS does not resolve, check whether both containers share the network and use the right name/alias. If DNS resolves yet connections are refused, focus on **server listen address/port and process state**.

### 19.5. Verify Host Publishing When Needed

~~~bash
docker port CONTAINER_NAME
curl -v http://127.0.0.1:HOST_PORT/
~~~

`HOST_PORT` is a placeholder, not a literal string to execute. Test only from a host holding the mapping or an authorized network client. With Docker Desktop, proxies/VPNs/firewalls/backends add factors; with a remote Engine, laptop loopback does not correspond to mappings on the remote host.

## 20. Interpreting Errors by Symptom

| Symptom | Common cause | How to verify and fix |
| --- | --- | --- |
| API logs `connection refused 127.0.0.1:5432` while DB container is running | API is calling its own loopback. | Use `db:5432` on Compose/user-defined network; check shared network and DB config. |
| `curl localhost` inside server container works; another container fails | Server binds only `127.0.0.1` inside container. | Check listen address; bind suitable container interface. |
| `docker port` shows mapping yet host `curl` fails | Process not listening, wrong container port, or container not ready. | `docker logs`, test inside container and via internal DNS first. |
| Host reaches `localhost:18080`; another container calling `localhost:18080` fails | `localhost` inside container is not the host. | Use service name/container port, or host gateway if actually targeting the host. |
| `Could not resolve host: db` | Not on same user-defined network, wrong service name/alias, or DNS issue. | `docker network inspect`, Compose config, verify names and namespaces. |
| Calling `db:15432` fails even though host uses 15432 | 15432 is the **host port**; DB listens on 5432 inside container. | Container-to-container uses `db:5432`. |
| `host.docker.internal` does not resolve on Linux Engine | Not an environment with built-in Desktop hostname. | Add `--add-host host.docker.internal:host-gateway` if Engine supports it. |
| `host.docker.internal` resolves yet connection is refused | Host server binds loopback incompatible with gateway path, or firewall blocks it. | Check host listen interface and firewall/routes; do not expose all interfaces recklessly. |
| `docker run --network host -p ...` creates no mapping | Host mode does not use `-p` like bridge mode. | Use the port the app listens on; check port collisions and platform support. |
| `--network host` on Docker Desktop behaves differently from native Linux | Feature disabled/unsupported or L4 limits. | Check Desktop version/settings and workload needs; prefer bridge. |
| Two containers share a network yet `localhost` stays separate | “Same network” is not “same network namespace.” | Use service DNS; use namespace sharing only when architecture requires it. |
| User's browser calls `localhost` yet misses production API | `localhost` in browser is the user's machine. | Use a proper domain/API URL, reverse proxy, and CORS/TLS settings. |
| `localhost` fails intermittently while `127.0.0.1` works | DNS picks IPv6 `::1` while server binds IPv4 only, or vice versa. | Test `curl -4`/`curl -6`, listen sockets, and IPv6 config. |
| Port published to LAN unintentionally | Used `-p 8080:80` without specifying host IP and firewall allowed it. | Bind host loopback for local-only use; audit network exposure. |
| `--network none` cannot reach DNS/Internet | Container has no external bridge route/interface. | Use an appropriate network if connectivity is required. |
| `curl localhost` on laptop misses remote container | Docker context points to remote daemon; port published on remote host. | Use the permitted remote endpoint or an approved tunnel. |

### Matching Causes to Error Types

- **DNS error** (`name not resolved`): inspect service name/network/alias first.
- **Connection refused**: traffic reached the target, yet no socket accepts at that IP/port or policy rejects it; inspect bind address and port.
- **Timeout**: can be routing, firewall, network policy, unresponsive service, or proxy; compare from each vantage point.
- **HTTP 404/500**: TCP already connected to a web server, yet app/path/dependency erred; not inherently a `localhost` problem.
- **TLS/certificate error**: verify hostname, CA, and target endpoint; never disable checks with HTTP/insecure mode in production.

## 21. Case Study: API and PostgreSQL in Compose Fail to Connect

A Compose project has `api` and `db`. The developer reuses a host connection string:

~~~text
postgresql://app:***@localhost:5432/appdb
~~~

After moving the API into a container, logs show:

~~~text
connect ECONNREFUSED 127.0.0.1:5432
~~~

**Analysis:**

1. `localhost` is resolved by the PostgreSQL client inside the **API container** to the API's loopback.
2. PostgreSQL runs **in a separate `db` container**, with no Postgres process on API's loopback.
3. Because both services share Compose's default network, `db` is registered in embedded DNS.
4. Therefore, the database host the API must call is `db`, on **container port 5432**, not a host port.

**Configuration fix** (example):

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
  db:
    image: postgres:18
    environment:
      POSTGRES_PASSWORD: use-a-secret-in-real-deployments
~~~

This is a hypothetical example explaining networking, **not a production system**. Beyond hostname, the API must handle secure credentials, database readiness, migrations, retry/backoff, and volumes/backups for critical data.

**Evidence to gather:** `docker compose config`, service/network list, DB logs, DNS lookup from API, TCP test to `db:5432`, and user/password checks. Fixing `localhost` alone will not fix an unready database or wrong credentials.

## 22. Case Study: Containerized Web Frontend Where Browser Cannot Reach API

Suppose a frontend is built and served via an Nginx container. In client-side JavaScript running in the browser:

~~~javascript
fetch("http://localhost:8080/api/items")
  .then((response) => response.json())
  .then((items) => console.log(items));
~~~

The app works when opening the browser directly on the developer laptop running an API on port 8080. Yet when users visit from other machines, `localhost:8080` goes to the **user's machine**, not the host running Nginx or the API container.

**Common design fixes:**

- Configure the API URL as a domain/endpoint reachable by **the user's browser**.
- Or proxy the API through the same origin/reverse proxy and use a relative path like `/api/items`.
- Configure HTTPS/TLS, authentication, and CORS matching your architecture.
- Clearly separate **frontend code executing in the browser** from **backend processes executing inside containers**.

A reverse proxy can forward `/api` to `api:8080` **inside the Compose network**, while the browser simply calls `https://app.example.org/api/...`. The name `api` belongs to Docker's internal DNS and is not resolved directly by users' browsers.

## 23. Network Safety: `localhost` Does Not Replace Segmentation and Auth

Key operational principles:

- **Bind host ports to loopback** when only local lab access is needed; for remote users, design reverse proxies/TLS and firewalls.
- **Do not publish databases unnecessarily**; service-to-service communication on private networks uses container ports.
- **Do not treat a bridge network as an absolute security boundary**: control network membership, service credentials, firewalls, and access policies.
- **Do not use `--network host` just to avoid fixing a URL**: host networking reduces isolation, risks port collisions, and introduces platform differences.
- **Do not use `host.docker.internal` as a default container-to-container hostname**: it depends on host environment and creates unnecessary loops through port publishing.
- **Never commit real secrets in Compose/URL examples in repositories**: use a secret store, Docker secrets, or appropriate runtime injection.
- **Never disable firewalls, TLS, SELinux, or host protections to fix “connection refused”** before checking listening processes and target addresses.
- **Do not trust `EXPOSE` or `Up` status alone**: test from the right network vantage point, inspect logs, and verify endpoint identity.

**Note on older Docker Engines:** Versions prior to 28.0.0 exhibited behavior where hosts on the same L2 network could reach loopback-published ports. For sensitive data, keep Engine updated and enforce defense in depth rather than relying solely on `127.0.0.1` in `-p`.

## 24. Self-Assessment Exercises

**Q1.** Two containers A and B share network `app-net`. Inside A, does `curl 127.0.0.1:8080` reach the web server in B?

*Hint:* No. A's `localhost` is A's own loopback. Use B's hostname/container port on the network.

**Q2.** Why can a server binding `127.0.0.1:8080` inside a container succeed with `docker exec CONTAINER curl localhost:8080` while host `curl localhost:18080` fails despite `-p 18080:8080`?

*Hint:* Docker port publishing forwards to the container's bridge interface/IP; it does not turn a loopback-only socket inside the container into a socket on the bridge interface.

**Q3.** Does `EXPOSE 5432` automatically make the database accessible from a laptop?

*Hint:* No. It is image metadata; you still need a listening service and permitted network path.

**Q4.** In Compose, service `api` wants to call `db` listening on 5432 while host published `15432:5432`. Which port should `api` use?

*Hint:* `db:5432`, because communication happens directly on the Compose network, not via host port 15432.

**Q5.** When should `host.docker.internal` be used?

*Hint:* When a container must call a **service actually running on the host**, not another container; availability depends on Desktop or `host-gateway`.

**Q6.** Is `host.docker.internal` added via `host-gateway` on Linux Engine equivalent to the host's `127.0.0.1`?

*Hint:* No. It normally maps to the Engine-configured gateway IP; the host service must listen on an accessible address.

**Q7.** With `--network host` on Linux Docker Engine, does `localhost` point to the host's namespace? And is `-p` still needed?

*Hint:* Yes, they share the network namespace; `-p` is unnecessary/ignored compared to bridge mode.

**Q8.** Why can't every feature of native Linux host networking be assumed on Docker Desktop?

*Hint:* Docker Desktop integrates with host OS/VM networking as an opt-in feature with Layer 4 TCP/UDP limits.

**Q9.** Can two containers on the same user-defined network both listen on port 8080?

*Hint:* Yes, if they have separate network namespaces; only colliding **host published ports** or sharing a single namespace causes socket conflicts.

**Q10.** A user on machine B opens a web page from server A, and JavaScript calls `http://localhost:8080`. Which machine does that address belong to?

*Hint:* Machine B (the browser), not server A or the API container on A.

**Q11.** `curl http://localhost:8080` fails while `curl http://127.0.0.1:8080` succeeds. What should you inspect?

*Hint:* `localhost` may prefer `::1` while the server listens only on IPv4; inspect resolver/IPv6 settings.

**Q12.** A service configured with `DB_HOST=localhost` still works when packaged inside a Pod/sidecar sharing a network namespace with the database. Does that contradict Docker's rule?

*Hint:* No. The rule depends on **network namespace**, not container count. If two processes intentionally share a namespace, `localhost` connects them.

## 25. Quick Diagnostic Checklist Before Editing Application Code

- [ ] Know whether the request originates **on the host, inside a specific container, or in a user's browser**.
- [ ] Confirmed Docker context/Engine and whether Docker Desktop or native Linux is running.
- [ ] Identified the target process location: **same namespace**, **another container**, or **the host**.
- [ ] Distinguished hostname `localhost` from bridge IPs and internal service names.
- [ ] Verified whether the target service is listening, on **which IP and which port**.
- [ ] For container-to-container, verified both **share a user-defined network** and use the right DNS name/alias.
- [ ] For host-to-container, verified `-p` has the right **host IP:host port:container port** on the right Engine machine.
- [ ] For container-to-host, verified `host.docker.internal`/`host-gateway`, host listener address, and firewall permissions.
- [ ] If using `--network host` or namespace sharing, confirmed this **exception** and its platform limitations.
- [ ] Tested `127.0.0.1` vs. `::1` explicitly when `localhost` fails inconsistently.
- [ ] Checked logs and ran test requests from **the client's actual namespace**.
- [ ] Assessed port/credential exposure risks before widening bind addresses or network privileges.

## 26. Summary

**The scope of `localhost` depends not on container names or machine names, but on the network namespace of the process creating the connection.** In standard Docker bridge networking, every container has its own loopback; containers on the same network communicate via internal IPs/DNS rather than each other's `localhost`. Hosts reaching containers typically use port publishing; containers reaching host services may use `host.docker.internal` or platform-appropriate host gateways.

Exceptions like **host networking** and **network namespace sharing** must be configured explicitly—they never happen simply because services share a Compose project. Always ask in order: **who calls → calling whom → in which network namespace → how does the name/IP resolve → where does the service bind → how is the port routed**. Answering those questions sequentially resolves most Docker networking issues without resorting to `--privileged`, exposing ports recklessly, or bypassing security controls.

## Official References

- [Docker Docs — Container networking](https://docs.docker.com/engine/network/): overview of network namespaces, drivers, and container connectivity.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridges and container-name DNS.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host binds, publishing, and loopback warnings on older Engines.
- [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/): Linux host networking and Docker Desktop limitations.
- [Docker Docs — None network driver](https://docs.docker.com/engine/network/drivers/none/): containers without external networking.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service DNS, container ports, and host ports.
- [Docker Docs — Docker Desktop networking how-tos](https://docs.docker.com/desktop/features/networking/networking-how-tos/): `host.docker.internal`, gateways, and host access.
- [Docker Docs — Docker Desktop networking](https://docs.docker.com/desktop/features/networking/): port forwarding and networking in Desktop.
- [Docker Docs — docker run](https://docs.docker.com/reference/cli/docker/container/run/): `--network`, `--publish`, and network modes.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `network_mode`, `ports`, and service config.
