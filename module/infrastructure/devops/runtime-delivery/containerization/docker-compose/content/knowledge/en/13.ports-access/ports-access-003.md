# Restricting Host Bind Addresses According to Required Access Scope

In the **Ports and Access** chapter, when Docker Compose exposes an application outside its container, the critical question is not only **“which port should be opened?”** but also **“through which host address should access to that port be allowed?”**. A line like `ports: ["8080:80"]` can cause the application to be published on multiple network interfaces of the host, even when the author only intended to use it on a development laptop.

Knowing how to **restrict the host bind address** reduces unintended exposure: admin interfaces and databases meant only for a personal machine should not automatically appear on the LAN or public networks; services that genuinely need to serve remote users require properly designed bind addresses, firewalls, TLS, and authentication. This lesson explains the meaning of `127.0.0.1`, `0.0.0.0`, LAN addresses, and IPv6 in Compose `ports`, accompanied by a multi-container lab with **PostgreSQL, Adminer, and a connectivity probe container**.

## 1. Three Distinct Places: Host, Container, and Calling Machine

An application inside a container typically has an **internal port**; when external access from outside the container is needed, Docker can **publish** that port to an address/port on the machine running Docker Engine.

Example:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
~~~

Meaning:

- `80` at the end is the **target port inside container `web`**.
- `8080` in the middle is the **published port on the host**.
- `127.0.0.1` at the start is the **bind address on the host**, not the bind address of the Nginx process inside the container.
- The host machine can access `http://127.0.0.1:8080` provided Docker port forwarding is functioning.
- Another container on the same Docker network normally connects directly via `web:80`, **not** via the host's `127.0.0.1:8080`.

~~~mermaid
flowchart LR
    PC["Browser on host"]
    L["Host 127.0.0.1:8080<br/>Published port"]
    R["Another machine on LAN"]
    subgraph N["Project Docker network"]
        W["Container web<br/>port 80"]
        C["Container client<br/>calls web:80"]
    end
    PC -->|"HTTP 127.0.0.1:8080"| L
    L -->|"Forwards to port 80"| W
    C -->|"Service DNS web:80"| W
    R -.->|"Does not go through loopback bind in standard config"| L
~~~

**Core point:** the bind address governs the **published entry point on the host**; it does not alter service names in Docker DNS and does not automatically create an absolute security boundary for all network configurations.

### Two Questions to Answer Before Adding `ports`

1. **Who needs to use the service?** Only other apps/containers, only users on the host, a group of LAN machines, or external users through a reverse proxy?
2. **Which port do they need to reach?** Container-to-container communication uses the **internal port and service name**; host or external communication normally goes through a **published port** or an intentional gateway/proxy.

If a service is only for containers on the same network, **`ports` is usually unnecessary**.

## 2. Reading Short `ports` Syntax

Compose commonly uses:

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

General notation for TCP in simple examples:

~~~text
[HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
~~~

The string above is syntax notation, not a literal value to paste into YAML. Common configurations:

| `ports` syntax | Host address/port | Container port | Intended scope |
| --- | --- | --- | --- |
| `"127.0.0.1:8080:80"` | IPv4 loopback `127.0.0.1:8080` | `80/tcp` | Used directly on the host; not intentionally exposed over LAN. |
| `"8080:80"` | Host IP omitted, uses Docker/bridge default bind addresses | `80/tcp` | Can accept connections across multiple host interfaces; network must be controlled. |
| `"0.0.0.0:8080:80"` | All **IPv4** addresses on the host | `80/tcp` | Reachable across IPv4 interfaces if routes/firewalls allow. |
| `"192.168.1.10:8080:80"` | Specific host IPv4 address, if the host actually has that IP | `80/tcp` | Binds to the chosen IP; **does not restrict by client allowlist**. |
| `"127.0.0.1:5433:5432"` | Host loopback `5433` | `5432/tcp` | Example DB needing local access only for debugging. |
| `"127.0.0.1:5353:53/udp"` | Loopback `5353/udp` | `53/udp` | Example distinguishing UDP from TCP. |

**Quote port strings.** YAML has `:` syntax and numeric types, so write `"8080:80"` rather than relying on parser type inference. Port configuration is a **property of a specific service** in `compose.yaml`, not a default across all services.

### What Does Omitting `HOST_IP` Mean?

Under common Docker Engine setups, `"8080:80"` causes the port to be published on **all applicable host addresses**, typically all IPv4 interfaces and possibly IPv6 depending on daemon/network settings. This is **not** equivalent to `"127.0.0.1:8080:80"`.

When access from other machines is not needed, **explicitly specifying `127.0.0.1`** is generally safer than leaving the host IP blank. Conversely, when serving other machines, you cannot just switch to `0.0.0.0` and treat security as solved; you must evaluate authentication, firewalls, TLS, network perimeter, and application policy.

## 3. How Do `127.0.0.1`, `0.0.0.0`, and a LAN IP Differ?

### Bind to `127.0.0.1`: Local Needs Only

~~~yaml
ports:
  - "127.0.0.1:8080:8080"
~~~

This is a sensible configuration for an admin page used on a personal machine. An app on **the host itself** calls `http://127.0.0.1:8080`; another machine normally cannot connect directly via the host's LAN address to that port.

However, note:

- Any process/user able to reach loopback **on the same host**, depending on OS and permissions, can still access the service. Loopback binding **does not replace authentication**.
- Docker Desktop has a port forwarding layer between the host and the VM; verification may differ from native Linux Docker Engine.
- In older Docker Engine versions (prior to **28.0.0**), there were cases where ports published to localhost could still be reached by other machines on the same Layer 2 network segment. Keep the Engine updated and verify in practice when isolation is an important security requirement.
- Routing policies, proxies, SSH tunnels, or other apps on the host can open additional paths; when high assurance is needed, evaluate the **entire path**, not just a single port string.

### Bind to `0.0.0.0`: Allow Across Applicable IPv4 Interfaces

~~~yaml
ports:
  - "0.0.0.0:8080:8080"
~~~

`0.0.0.0` in the host bind position represents **all IPv4 addresses of the host** under the active network configuration. It is not an address for other users to type into a browser: remote users must connect to the **real IP or DNS of the host**, such as `http://192.168.1.10:8080` if that IP belongs to the host and the network path permits it.

Security notes:

- Actual reachability also depends on host firewalls, network firewalls, routing, VPNs, Docker policies, and the actual container/service.
- On a VM/cloud instance, addresses may be NATed via a public IP or load balancer: binding all addresses can expose the service beyond the intended scope.
- Only widen bind addresses when genuinely necessary; prefer a reverse proxy with authentication/TLS for public web interfaces.

### Bind to a Specific LAN IP

~~~yaml
ports:
  - "192.168.1.10:8080:8080"
~~~

This is an **example IP**, not an address present on every machine. You must use an IP that exists on the host, and Docker may refuse to create the mapping if it cannot bind that address/port.

A misconception to avoid: binding to one **IP address** does not necessarily restrict incoming traffic to **one physical interface** or **one group of clients**. Under some Docker Engine IP forwarding/routing setups, a request arriving on another interface can still reach the bound host address. To restrict **who** can connect, use firewalls/ACLs/segmentation and proper authentication, not just the host IP.

### IPv4 and IPv6 Require Separate Decisions

- `127.0.0.1` is **IPv4** loopback.
- `::1` is **IPv6** loopback.
- `0.0.0.0` is the **IPv4** wildcard; `::` is the **IPv6** wildcard.

Short syntax with an IPv6 host requires brackets around the address, such as `"[::1]:8080:8080"` on systems supporting IPv6 binding. IPv6 publishing behavior depends on the Docker daemon, network, OS, and version. **Do not infer that IPv6 is automatically locked down just because you tested IPv4**, especially when using syntax without an explicit host IP.

If you need IPv4-only loopback access, declare `127.0.0.1` explicitly and also check `localhost`/`::1` if your client environment uses IPv6. For public systems, establish explicit policies for both IPv4 and IPv6.

## 4. Long `ports` Syntax: Clarifying `host_ip`, `target`, and `published`

Compose allows declaring a port as a mapping in the list:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: "127.0.0.1"
        protocol: tcp
~~~

Each field has a distinct role:

| Field | Role |
| --- | --- |
| `target` | Target port **inside the container**, e.g., integer `80`. |
| `published` | Port **on the host**, usually expressed as string `"8080"`. |
| `host_ip` | Address **on the host** to bind the published port. |
| `protocol` | Protocol `tcp` or `udp` as needed; default is typically TCP. |
| `mode` | Publishing mode relevant in certain deployment environments (e.g., ingress/host in Swarm); not a security flag replacing host IP. |

The long form above and the short form `"127.0.0.1:8080:80"` express the same intent of publishing a TCP port via host loopback.

**Do not confuse `host_ip` with the address the web server binds inside the container.** A web server listening only on `127.0.0.1:80` inside the **container** may not receive traffic forwarded from the Docker interface even when `host_ip` is right. The server inside the container usually needs to listen on `0.0.0.0:80` or the appropriate container address to be reachable over the Docker network.

### When to Use Long Syntax?

Short syntax is convenient for labs. Long syntax suits security reviews, multiple ports, multiple protocols, or clearly separating `host_ip`, `target`, and `published`. When a service has both an admin port and an application port, seeing each field explicitly helps prevent accidentally exposing the admin port.

~~~yaml
services:
  app:
    image: example/app:1.0
    ports:
      - target: 8080
        published: "8080"
        host_ip: "0.0.0.0"
        protocol: tcp
      - target: 9090
        published: "9090"
        host_ip: "127.0.0.1"
        protocol: tcp
~~~

This is a **syntax example**, assuming a real image has processes listening on both ports. Application port `8080` serves externally, while admin/metrics port `9090` is published only via loopback. In real systems, do not rely on port separation alone and skip auth/TLS where required.

## 5. Not Every Service Should Have `ports`

In a multi-container stack, you can classify services by **actual access need**:

| Service type | Who needs access? | Usually appropriate configuration |
| --- | --- | --- |
| PostgreSQL database | API, workers on the Compose network | **Do not publish** `5432` to the host if unnecessary. |
| Redis/cache | Backend services only | Omit `ports`; use service hostname and internal port. |
| Adminer, pgAdmin, dev admin UIs | Developer on the host | `"127.0.0.1:8080:8080"` or SSH tunnel. |
| API serving a frontend on the same Docker network | Internal frontend | Does not necessarily need `ports`; frontend uses `api:8000`. |
| API needing browser/curl testing from the host | Developer on the host | Publish via `127.0.0.1`. |
| Reverse proxy/web genuinely serving another network | Authorized users | Publish on intended address; control firewall/TLS/auth. |
| Metrics/diagnostic endpoints | Authorized monitoring agents | Prefer internal network or loopback/tunnel; avoid broad publishing. |

### `expose` Is Not Publishing

~~~yaml
services:
  api:
    expose:
      - "8000"
~~~

`expose` documents ports intended for internal communication; it **does not** open a port to the host. Containers sharing a user-defined network can normally still connect to listening ports **even without `expose`**. Likewise, `EXPOSE 8000` in a Dockerfile is metadata only; it does not automatically become a host port.

**Priority rule:** if container A needs to call container B, use **service name B and its internal port**; do not publish B just because A fails to connect via `localhost`. Fix the hostname, network, or application listen address first.

## 6. Hands-on Lab: Adminer on Loopback Only, PostgreSQL Unpublished

We build a three-service stack:

- `db`: PostgreSQL on an internal network, password read from a secret file, using a named volume for persistence; a healthcheck verifies DB readiness.
- `adminer`: web DB management UI, publishing its port **only on host loopback**; connects to PostgreSQL via hostname `db` on the Docker network.
- `probe`: curl container run **on demand**, proving that a container on the same network reaches Adminer via `adminer:8080` **without going through the host port**.

This lab is meant for an individual development machine. Do not use this configuration as a production system or expose Adminer to external networks without proper protective layers.

### 6.1. Directory Structure

~~~text
bind-scope-lab/
├── compose.yaml
├── .env
└── secrets/
    └── db_password.txt
~~~

Docker Engine/Docker Desktop and Docker Compose CLI v2 are required. Create `secrets/db_password.txt` containing **a strong password on a single line**. Do not commit this file to Git; add `secrets/` to `.gitignore`, manage file permissions, and never print the password in logs.

`.env`:

~~~dotenv
ADMINER_PORT=8080
~~~

This is the source for **Compose interpolation**; it does not automatically inject `ADMINER_PORT` into containers. If port `8080` is already in use on the host, change it to `8081` and reapply the configuration.

### 6.2. Complete `compose.yaml`

~~~yaml
name: bind-scope-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "demo"
      POSTGRES_DB: "demo_db"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:4
    depends_on:
      db:
        condition: service_healthy
    environment:
      ADMINER_DEFAULT_SERVER: "db"
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - backend

  probe:
    image: curlimages/curl:8.11.1
    profiles:
      - tools
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Explanation of each access-related choice:**

| Configuration | Expected outcome |
| --- | --- |
| `db` has no `ports` | No `5432` host port mapping created for DB; Adminer still uses `db:5432` on `backend`. |
| `adminer.ports: "127.0.0.1:8080:8080"` after interpolation | Browser on host accesses Adminer via loopback `8080`. |
| `adminer.networks: [backend]` | Adminer resolves `db` via Docker DNS. |
| `ADMINER_DEFAULT_SERVER: "db"` | Default server name in the Adminer UI; not a host URL. |
| `depends_on.db.condition: service_healthy` | Compose waits for DB to be healthy before starting Adminer per the dependency model. |
| `probe.profiles: [tools]` | No need to keep `probe` running continuously; invoke `docker compose run --rm probe ...` on demand. |
| `db_data` | Stores PostgreSQL data outside the container's writable layer. |
| `POSTGRES_PASSWORD_FILE` + `db_password` secret | DB reads its password from a file mounted into the container instead of putting the password in YAML. |

`$$POSTGRES_USER` and `$$POSTGRES_DB` in the healthcheck escape `$` so the shell **inside the DB container** expands the variables at runtime. That is an interpolation detail, not a bind address setting.

### 6.3. Inspect the Configuration Before Running

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

In the `config` output, locate `services.adminer.ports`. Compose may normalize the short syntax into long form, with meaning equivalent to:

~~~yaml
ports:
  - target: 8080
    published: "8080"
    host_ip: 127.0.0.1
    protocol: tcp
~~~

Also confirm that **`db` has no `ports`**. `docker compose config` only parses and interpolates the model; it has not opened ports or created containers yet. Do not treat it as proof that firewalls or networks allow or deny live traffic.

### 6.4. Start the Two Core Services

~~~bash
docker compose up -d --wait db adminer
docker compose ps -a
docker compose port adminer 8080
~~~

`up -d --wait` creates/starts the services and waits for running/healthy status according to healthchecks. If your Compose CLI does not support `--wait`, run `docker compose up -d db adminer` and monitor `ps` and `logs`. If images are not cached locally, the Engine may pull them from the registry.

`docker compose port adminer 8080` prints the actual host endpoint, e.g., `127.0.0.1:8080`. The final `8080` in the command is the **container port**, not the published port. If `ADMINER_PORT=8081`, the command still passes `adminer 8080` while the published output becomes `127.0.0.1:8081`.

### 6.5. Test from the Host: Loopback Works

On the machine running Docker Engine/Docker Desktop with appropriate port forwarding:

~~~bash
curl -I http://127.0.0.1:8080/
docker compose ps
docker compose logs --tail=40 adminer
~~~

If `ADMINER_PORT` is not `8080`, use the port returned by `docker compose port adminer 8080`. With Adminer, HTTP HEAD may return 200 or a valid redirect code; what matters is receiving an **HTTP response from the application**, not a connection timeout or refusal.

Open **http://127.0.0.1:8080** in a browser. In Adminer, select PostgreSQL, server `db`, user `demo`, database `demo_db`, and the password from the secret file. Do not share passwords or screenshots containing sensitive information.

**Why use `127.0.0.1` instead of `0.0.0.0` in the browser?** `0.0.0.0` is a **wildcard address for binding**, not a client endpoint. Use a real reachable address from wherever the browser runs.

### 6.6. Test from a Container: Use Service Name, Not Host Port

The `probe` service runs only when invoked explicitly:

~~~bash
docker compose run --rm probe -I http://adminer:8080/
~~~

This command creates a temporary `probe` container on the `backend` network and uses curl from the image to call **`adminer:8080`**. Output typically shows HTTP headers from Adminer. This is **container-to-container traffic**: it does not pass through the host's `127.0.0.1:8080`.

Compare with an intentionally wrong test:

~~~bash
docker compose run --rm probe --max-time 3 -v http://127.0.0.1:8080/
~~~

This command is expected to fail because `127.0.0.1` inside the **probe container** is neither the host loopback nor Adminer. Failure is the intended lesson outcome.

**If curl tests are affected by environment proxies**, add `--noproxy '*'` before the URL. Do not conclude “binding is insecure” from a curl result routed through a proxy.

### 6.7. PostgreSQL Needs No Published Port for Adminer to Use It

Check:

~~~bash
docker compose exec db pg_isready -U demo -d demo_db
docker compose ps -a
docker compose logs --tail=50 db
~~~

`pg_isready` runs inside the DB container; lacking `ports: ["5432:5432"]` **does not affect** connections from Adminer on the same `backend` network. Adminer uses hostname `db` and PostgreSQL's internal port `5432`.

To verify the DB does not publish a port, read the `PORTS` column in `docker compose ps` and `docker compose config`. You may see internal port information exposed by the image or network metadata, yet **no host port mapping** exists for the DB. Do not confuse “the container has internal port 5432” with “the host has opened 5432”.

## 7. Temporarily Widen the Bind to Observe the Difference — Then Revert

This experiment is **optional** and should only be performed in a trusted lab/resource environment. On a corporate machine or public network, do not publish an admin UI to the LAN without authorization and access controls.

Initially:

~~~yaml
ports:
  - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
~~~

If changed to:

~~~yaml
ports:
  - "0.0.0.0:${ADMINER_PORT:-8080}:8080"
~~~

and followed by `docker compose up -d adminer`, Compose applies the new mapping, typically by recreating the Adminer container. Another machine on an **authorized network with a route to the host** *may* be able to connect using the host's real IP, e.g., `http://192.168.1.10:8080`. This is a **conditional possibility**, not a guarantee that LAN access will work: it still depends on host firewalls, Docker/network mode, VM/desktop forwarding, and network policy.

Before testing, determine the host's real IP address in a manner appropriate for your OS. Do not use `192.168.1.10` if it does not belong to your machine. Never run this experiment on services holding real data or unprotected admin endpoints.

After observing, **revert immediately**:

~~~yaml
ports:
  - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
~~~

Reapply:

~~~bash
docker compose up -d adminer
docker compose port adminer 8080
~~~

**Important:** `docker compose restart adminer` only restarts the old container; changing `ports`/`host_ip` alters container creation settings, so `up` is needed so Compose can **recreate the container**. `docker compose config` shows desired state, while `ps`/`port`/`inspect` let you observe runtime state.

## 8. Distinguishing Host Bind from Container Listen Address

Suppose a server inside a container can bind in two ways:

~~~bash
python -m http.server 8000 --bind 127.0.0.1
~~~

or:

~~~bash
python -m http.server 8000 --bind 0.0.0.0
~~~

The first listens only on the **container's** loopback. The second listens on all IPv4 interfaces of the container. With the same Compose mapping:

~~~yaml
ports:
  - "127.0.0.1:8080:8000"
~~~

the host can reach the app through the published port when the process listens on the container interface where Docker delivers traffic, typically `0.0.0.0:8000`. If the server binds only `127.0.0.1:8000` **inside the container**, connections to the container's Docker network IP may be refused even though `docker compose ps` shows the host port mapping exists.

| Where bind is set | What does `127.0.0.1` mean? | Example |
| --- | --- | --- |
| Compose `ports` → `host_ip` | Loopback **of the host** | Publish Adminer only on host `127.0.0.1:8080`. |
| Server command in container | Loopback **of the container** | Python accepts connections only from inside the same container when bound to `127.0.0.1:8000`. |
| Client on host | Loopback of the **client host** | `curl http://127.0.0.1:8080`. |
| Client in another container | Loopback **of the client container** | Do not use `localhost` to call Adminer; use `adminer:8080`. |

**In practice both settings must be right:** the server in the container listens on an appropriate address; Compose publishes the right host IP/port; networks and firewalls permit the designed flows. Changing only one layer will not fix every connection failure.

## 9. Verifying Exact Host IP, Host Port, and Network

When operating multiple Compose projects, never just glance at YAML lines and assume Docker Engine applied the change. A sound verification workflow:

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose port adminer 8080
docker compose logs --tail=50 adminer
docker network ls --filter "label=com.docker.compose.project=bind-scope-lab"
~~~

`docker compose port adminer 8080` is a concise way to inspect the actual host endpoint of a published port. In `docker compose ps`, read the `PORTS` column to tell container ports apart from host ports.

If Docker Engine-level inspection is needed, first retrieve the container ID:

~~~bash
docker compose ps -q adminer
~~~

Then pass the real printed ID:

~~~bash
docker container inspect <CONTAINER_ID>
~~~

In the inspect JSON, look for:

- `HostConfig.PortBindings`: the `HostIp` and `HostPort` mappings requested for the container.
- `NetworkSettings.Ports`: port mapping information according to container state.
- `Config.ExposedPorts`: ports declared for the container—**does not imply** all of them are published.
- `NetworkSettings.Networks`: networks to which the container is attached.
- `Config.Labels`: identifies the Compose project/service when isolating the exact object.

`<CONTAINER_ID>` is a placeholder, not a complete shell command: replace it with the real ID returned by `docker compose ps -q adminer`. Do not guess container names if `container_name` or the project name has been overridden.

### Test from the Real Access Vantage Point

An endpoint may work from the host yet fail from another laptop or phone. That may be **working as intended** when bound only to `127.0.0.1`.

When genuine LAN access is needed and authorized, test from a **client on the target network** using the host's real IP/DNS while also checking firewalls. Never conclude something is secure merely because one test machine failed to connect; IPv6 settings, alternative routing, or an ingress proxy could provide another path.

## 10. Security Principles When Choosing Bind Scope

**Restricting the bind IP is only one layer in access design.** For APIs or admin interfaces, combine:

1. **Narrow where you publish:** if host-only, choose `127.0.0.1`; if container-to-container only, **do not publish**.
2. **Segment networks:** keep databases/caches on a separate backend network, not attached by default to every service.
3. **Use authentication and authorization:** Adminer, internal APIs, and admin tools must not rely solely on being “hard to reach from outside”.
4. **Use TLS/reverse proxy for off-host traffic:** do not send credentials over public HTTP.
5. **Check firewalls and Docker policies:** Docker Engine may create NAT/forwarding rules, and some host firewall configurations do not block Docker-published ports the way operators expect. Use firewall mechanisms supported by Docker/your platform and test from real clients.
6. **Watch IPv6, VMs, and remote Engines:** a port bind that looks local on one machine can behave differently when the daemon runs elsewhere or behind forwarding layers.
7. **Keep secrets and data separate from ports:** secret files, environment variables, and named volumes all need their own protection; loopback binding does not automatically secure them.
8. **Verify after changes:** run `config`, `ps`, `port`, `inspect`, and appropriate connectivity tests before announcing an endpoint.

### Accessing Adminer Remotely Without Widening `ports`?

In environments requiring database inspection on a remote server, one option is **SSH port forwarding** to the loopback of the host running Adminer, instead of publishing Adminer on all interfaces.

Conceptual example, when you have SSH access to the server and Adminer binds only `127.0.0.1:8080` on the server:

~~~bash
ssh -L 18080:127.0.0.1:8080 user@server.example.com
~~~

Once the tunnel is established, open `http://127.0.0.1:18080` on the client machine. `server.example.com` and `user` are illustrative values and must be replaced with an authorized address and account. Proper SSH policies are required; a tunnel does not replace Adminer authentication or DB permissions. With a remote Docker Engine, distinguish the SSH tunnel target from whichever daemon your Docker context controls.

## 11. Common Errors and How to Handle Them

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Host reaches `127.0.0.1:8080` but LAN machine cannot | Bound to loopback — may be **intended** | Confirm required access scope before changing config. |
| Service exposed to LAN despite local dev intent | Used `"8080:8080"` or `"0.0.0.0:8080:8080"` | Specify `127.0.0.1` explicitly; verify IPv4/IPv6. |
| `docker compose up` reports port already allocated | Host port already occupied by another process/container on that address/protocol | Change `ADMINER_PORT`; check processes/containers using the port and actual mapping. |
| Edited `ports` yet `ps` still shows old host IP/port | Only ran `restart` or container was not recreated | Run `docker compose up -d adminer`, then check `port`/`inspect`. |
| Opening `0.0.0.0:8080` in browser fails or confuses | Wildcard address used as client endpoint | Use `127.0.0.1` on the host or real host IP/DNS from another machine. |
| Container on same network cannot call `localhost:8080` | `localhost` refers to the calling container | Use `adminer:8080` instead of the host published address. |
| Host port published yet requests refused/time out | Server in container only binds loopback, not running, or wrong container port | Inspect logs, listen address, and `docker compose ps`. |
| `db:5432` works from Adminer while host cannot open `5432` | DB not published to host — proper internal design | Do not add `ports` unless host access is actually required. |
| Binding specific LAN IP fails | That IP does not belong to the host or cannot be bound | Verify actual host IPs, interfaces, and Docker daemon config. |
| Restricted `host_ip` yet clients still arrive via another route | Routing/forwarding permits reaching the bound IP | Use real firewalls/ACLs; do not treat bind IP as a client allowlist. |
| IPv4 restricted yet endpoint visible over IPv6 | IPv6 publishing/daemon/gateway differs from expectation | Check both address families and network config. |
| Works on Docker Desktop differently than Linux server | Differences in VM forwarding, rootless/daemon/network settings | Test on the real deployment platform; do not extrapolate from one host. |
| DB healthy yet login fails | Wrong credentials or database, not port binding | Check service DNS, secrets, logs, and data in named volume. |

**Layered debugging flow:** inspect interpolated config → verify actual container/host ports → verify internal process listener → check container DNS/network → test from the right client → check firewall/TLS/auth. Do not mechanically widen to `0.0.0.0` to “fix” every connection error.

## 12. Practice Exercises

**Exercise 1 — Predict scope.** For the four configurations `"127.0.0.1:8080:80"`, `"8080:80"`, `"0.0.0.0:8080:80"`, and `"192.168.1.10:8080:80"`, identify the host IP, host port, container port, and reachability from host/LAN. Explain why a LAN IP is not a client allowlist.

**Exercise 2 — Convert syntax.** Rewrite `"127.0.0.1:8080:8080"` in long syntax including `target`, `published`, `host_ip`, and `protocol`. Explain the YAML type of each value and why port mapping strings should be quoted.

**Exercise 3 — Restrict Adminer.** Set up the lab from Section 6, run `docker compose config`, `up -d --wait db adminer`, `docker compose port adminer 8080`, and `curl -I http://127.0.0.1:8080/`. Compare expected host IP/port with actual values.

**Exercise 4 — Keep PostgreSQL unpublished.** Verify service `db` has no `5432` host port mapping yet you can log in from Adminer via `db:5432`. Explain why declaring `ports` on the DB is unnecessary.

**Exercise 5 — Container to container.** Run `docker compose run --rm probe -I http://adminer:8080/` and then try `http://127.0.0.1:8080/` from `probe`. Why does only the first URL work? Sketch the request path.

**Exercise 6 — Change host port.** Set `ADMINER_PORT=8081` in `.env`. Run `docker compose config`, then try `docker compose restart adminer`. Next run `up -d adminer`. Which command applies the new mapping, and does the container port change?

**Exercise 7 — Evaluate a LAN request.** A teammate asks to switch Adminer to `0.0.0.0:8080:8080` for access from another machine. List the assessment questions: is it truly needed, does the endpoint have auth/TLS, what do network and firewall look like, and could an SSH tunnel be used instead? Explain why you should not accept such a request by default.

**Exercise 8 — Distinguish two binds.** A web server inside a container only listens on `127.0.0.1:8000`; Compose publishes `127.0.0.1:8080:8000`. Why can connections from the host still be refused? Where inside the container's web process must a change be made?

**Exercise 9 — LAN IP and IPv6.** Explain why `192.168.1.10` is only an example and cannot be used if the host does not own that IP. If you only tested IPv4, what else must you verify regarding IPv6, Docker Desktop/remote Engine, and routing?

**Exercise 10 — Data retention and security.** Run `docker compose down` and then `up` again. Why does the PostgreSQL named volume remain? What risk does `down --volumes` carry? Are secret files automatically deleted by `docker compose push` or `down`?

**Completion criteria:** you can choose host bind addresses based on real user scope, write short/long `ports` accurately, distinguish host ports from container ports and application listen addresses, keep databases/caches internal and unpublished by default, verify via `config`/`ps`/`port`/`inspect`, and never treat loopback binding as the sole layer of protection.

## Key Takeaways

**`ports` determines not only which port is used, but also which host address publishes the service.** When access is needed only from the host, explicitly bind `127.0.0.1`; when access is needed only between containers, **usually do not publish a port**; when a service must serve other networks, choose the appropriate bind address and add firewalls, TLS, authentication, and monitoring. `0.0.0.0` and omitting the host IP can widen exposure beyond what you intended. Always separate **host bind** from **in-container listen address**, **host port** from **internal port**, and confirm with Docker Compose commands as well as tests from the real access point.
