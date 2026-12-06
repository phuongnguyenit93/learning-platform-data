# Avoiding Exposing Debugging Tools or Admin Interfaces to External Networks

In the **Compose Application Security** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a stack may run multiple services, networks, volumes, healthchecks, and environment variables. Those components enable reproducible development and integration testing environments, yet also introduce the risk of **accidentally publishing a port for an operator-only tool**. A container running Adminer, a queue management UI, an internal dashboard, or a remote debugger might only be meant for a few minutes of diagnosis; if configured with `ports: ["8080:8080"]`, that interface may be exposed across the Docker host's network interfaces.

This lesson focuses on the principle of **not publishing debug/admin services by default**, restricting them to appropriate networks, enabling them only when needed via `profiles`, and—when an operator genuinely needs the UI—**binding to loopback**, using a protected access path, and stopping/removing the port once the session ends. We will distinguish `ports` from `expose`, `127.0.0.1` from `0.0.0.0`, the role of Docker networks, and the limits of each protection layer.

A complete lab uses **Nginx + PostgreSQL + Adminer + an Alpine toolbox** to observe safe configurations alongside a controlled override for local administrative access. The lab includes a PostgreSQL healthcheck, isolated networks, a persistent named volume, and a sample secret file. Critical warnings: **profiles are not firewalls**, **loopback is not an authentication mechanism**, and **a debug service with access to the Docker socket can be extremely dangerous even without any open ports**.

## 1. Classifying Services by Required Access Surface

In a multi-container application, not every service needs access from outside the Docker host.

| Role | Example | Typical Access Requirement | Recommended Default Policy |
|---|---|---|---|
| **Public entry point** | Reverse proxy, controlled HTTPS gateway | External clients need access | Publish only required ports; enforce TLS, auth, routing, and network controls. |
| **Internal application** | API behind reverse proxy, workers | Called by services on internal networks | Do not publish host ports unnecessarily. |
| **Databases / brokers** | PostgreSQL, Redis, RabbitMQ | API, workers, and internal jobs | Do not publish host ports by default; enforce separate auth and grants. |
| **Admin interfaces** | Adminer, broker dashboards, DB consoles | Authorized operators, infrequent use | Do not publish in default config; enable intentionally over protected paths. |
| **Debugging tools** | Toolbox, SQL CLI, profilers, remote debuggers | Developers/ops diagnosing an incident | Prefer `exec` or one-off containers; never publish debug ports. |
| **Metrics / log UIs** | Internal telemetry dashboards | Monitoring/ops | Review sensitive data exposure, auth, and network access before opening. |

**Design principle:** for every service, ask *who needs to connect to it, from where, by what mechanism, and for how long*. Never equate "the container runs" with "it must have `ports`." Containers sharing a Docker network reach each other using **service names and container ports** without publishing ports on the host.

### Example of an Intentional Access Path

```mermaid
flowchart LR
    U["Browser / host client"] -->|"127.0.0.1:8096"| W["public_web: Nginx"]
    W --- FN["frontend_net"]
    D["db: PostgreSQL 5432"] --- BN["backend_net, internal"]
    A["adminer: 8080, unpublished"] --- BN
    T["toolbox: diagnostics, unpublished"] --- BN
    OP["Developer / ops"] -->|"docker compose exec/run via Engine"| T
    OP -.->|"Only when local override enabled"| L["127.0.0.1:18080"]
    L -.-> A
```

The diagram depicts the lab: Nginx is an **illustrative web service** needing no DB connection; Adminer and `toolbox` join the backend network alongside PostgreSQL. In a real application, a backend API needs DB access, so attach only the API to that network—**never place admin tools onto the frontend network** out of habit.

## 2. `ports`, `expose`, and Omitting Ports: Three Distinct Cases

### 2.1. `ports` Publishes a Container Port to the Docker Host

A misleading configuration:

```yaml
services:
  adminer:
    image: adminer:latest
    ports:
      - "18080:8080"
```

With short syntax `"18080:8080"` **omitting a host IP**, Docker normally publishes port 18080 across host network addresses per Engine configuration—potentially including `0.0.0.0` and IPv6 behavior depending on platform. If the Docker host sits on a LAN/VPS or has permissive NAT/firewall rules, the interface may become reachable from unintended locations.

In `HOST_IP:HOST_PORT:CONTAINER_PORT` syntax:

```yaml
services:
  adminer:
    image: adminer:latest
    ports:
      - "127.0.0.1:18080:8080"
```

- **`127.0.0.1`**: bind address on the **Docker host** in this example.
- **`18080`**: port published on the host.
- **`8080`**: port Adminer listens on **inside the container**.

Specifying host loopback aims to allow only processes on the **Docker host itself** to connect directly, rather than binding external interfaces. This is far better than `"18080:8080"` for a temporary admin UI, yet **is not complete access control**: untrusted local processes, SSH tunnels, proxies, or special routing configurations can still create access paths.

**Practical compatibility note:** older Docker Engine versions—especially prior to **28.0.0**—had scenarios where hosts on the same L2 segment could reach localhost-published ports. Docker Desktop, remote Engines, IPv6, and firewall/NAT policies also differ. Therefore, loopback binding must be paired with **verified Engine versions, authentication, access controls, and testing from an external host** when risk demands it.

### 2.2. Long `ports` Syntax

Can be written more explicitly:

```yaml
services:
  adminer:
    image: adminer:latest
    ports:
      - target: 8080
        published: "18080"
        host_ip: 127.0.0.1
        protocol: tcp
```

`target` is the container port; `published` is the host port; `host_ip` restricts the bind address; and `protocol` is TCP. If the backend does not support a given host IP, Compose may error; never drop `host_ip` just to make the command succeed if the goal is protecting the UI.

Pick one syntax consistently per project conventions and inspect output after deployment. **Avoid mixing both `ports` forms across overrides**, which can produce unwanted mappings after merging.

### 2.3. `expose` Is Not `ports`

```yaml
services:
  adminer:
    image: adminer:latest
    expose:
      - "8080"
```

`expose` documents container ports intended for inter-service/network communication; **it does not publish the port on the Docker host**. Services sharing a Docker network can normally reach container ports **even without `expose`**, provided the process is listening and network policy allows.

Therefore:

- `ports` creates a host ↔ container mapping: this must be audited before opening any admin interface.
- `expose` does not open a host port; however, **it is not a firewall** blocking containers on the same network.
- Omitting both `ports` and `expose` does not make a service completely unreachable: containers on the same network can still connect to listening container ports.

**Dockerfile `EXPOSE 8080` does not publish ports either.** It is image metadata describing intended ports, not equivalent to Compose `ports`.

### 2.4. Quick Decision Table

| Service Configuration | Host Port Published? | Who Can Connect Typically? |
|---|---|---|
| No `ports`, on backend network | **No** | Other services on the backend network with proper config/credentials. |
| `expose: ["8080"]` | **No** | Other services on matching networks; `expose` adds no auth. |
| `ports: ["18080:8080"]` | **Yes** | Host and potentially external machines depending on Engine, interfaces, and routing/firewall. |
| `ports: ["0.0.0.0:18080:8080"]` | **Yes** | All IPv4 interfaces on the Docker host; **unsuitable** for default admin UIs. |
| `ports: ["127.0.0.1:18080:8080"]` | **Yes, limited to host IPv4 loopback** | Primarily processes on the Docker host, subject to version, tunnels, proxies, and network caveats. |
| `network_mode: host` | Bypasses bridge port publishing | Process shares host network stack; listeners must be restricted at app/host level. |

**Never use `network_mode: host` to "work around" Adminer/debugger port errors.** It bypasses container network isolation, and if the process listens on `0.0.0.0`, exposure depends directly on host interfaces.

## 3. Docker Networks Narrow Reachability, Yet Do Not Replace Auth

In Compose, services on a **user-defined network** normally resolve each other by **service name**, e.g.:

```text
adminer → db:5432
toolbox → adminer:8080
```

Publishing `5432` or `8080` on the Docker host is unnecessary for these connections to work.

### Separating `frontend_net` and `backend_net`

Example:

```yaml
services:
  public_web:
    image: nginx:stable-alpine
    networks: [frontend_net]

  db:
    image: postgres:16-alpine
    networks: [backend_net]

  adminer:
    image: adminer:latest
    networks: [backend_net]

networks:
  frontend_net:
  backend_net:
    internal: true
```

`internal: true` instructs Docker to create a network **isolated from external networks** per backend support. This is a useful safeguard for services needing only internal communication, yet cannot replace other controls:

- Services **on the same backend network** can still connect to listening ports on sibling services.
- A container attached to **both backend and frontend** can become a logical bridge if misconfigured or compromised.
- A container attached to another network still has outbound paths through that other network.
- Docker daemon privileges, host settings, and backend drivers affect actual isolation strength.
- If `ports` are published or a reverse proxy forwards to Adminer, check **those open paths**; never assume `internal: true` guarantees external unreachability.

**Network isolation is not authentication or authorization.** If a database uses a weak password or Adminer lacks ingress protection, another container on the same network can still attack that UI or account. In real systems, enforce dedicated accounts, least privilege, secret stores, logging, and network policies.

## 4. Profiles Prevent Auto-Launch, Yet Are Not a Security Boundary

For an occasionally used utility:

```yaml
services:
  adminer:
    image: adminer:latest
    profiles: ["admin"]

  toolbox:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]
```

By default, `docker compose up -d` on a clean project skips `adminer` and `toolbox`. When needed:

```bash
docker compose --profile admin up -d
docker compose --profile debug up -d
```

However:

1. **Profiles only select services**; they apply no firewall rules or access control.
2. A profiled service still launches if **targeted directly**, e.g., `docker compose up adminer`.
3. Omitting `--profile admin` on a subsequent command **does not automatically remove an Adminer container still running** from earlier.
4. If an admin service declares `ports` on `0.0.0.0`, **enabling its profile opens that port** as soon as the container starts.
5. `COMPOSE_PROFILES=admin` in the CLI environment or `.env` activates tools silently without `--profile` flags. Never put `COMPOSE_PROFILES` inside container `environment:` thinking it enables a profile.

**Safe practice rule:** admin/debug services must have **no `ports` in the default Compose file**. When host port access is strictly required, move that mapping into a **dedicated override** that is easy to review and tear down right after diagnostics.

## 5. Lab: Nginx + PostgreSQL + Adminer + Toolbox

This lab proves three behaviors:

1. `public_web` exposes HTTP **only on host loopback** for learner verification.
2. `db` holds persistent data and **does not publish port 5432**.
3. `adminer` and `toolbox` run **only when selected by profile**, and Adminer publishes no default host port even though it listens on port 8080 inside its container.

Afterward, a `compose.admin-local.yaml` file adds **only a `127.0.0.1` mapping** for Adminer when browser access on the Docker host is desired.

> **Lab scope:** Adminer lets users operate on databases via the web and create/delete data if logged in with sufficient privileges. Use **only test data**, a lab-specific password, and a Docker Engine you control. Never reuse production credentials. `adminer:latest` is convenient for illustration; real environments should pin security-reviewed versions/digests—or avoid deploying Adminer to production altogether.

### 5.1. Creating the Directory and Test Password

Structure:

```text
admin-boundary-lab/
├── compose.yaml
├── compose.admin-local.yaml
└── secrets/
    └── db_password.txt
```

Create `compose.yaml` and the secret file first; `compose.admin-local.yaml` is added in Section 7. On Bash/Linux/macOS:

```bash
mkdir -p secrets
printf '%s\n' 'only-local-demo-password-123' > secrets/db_password.txt
```

Or create `secrets/db_password.txt` in an editor. The file must contain **only the test password itself**, not `POSTGRES_PASSWORD=...`. Never use a real system password and never commit this file to Git. Add `secrets/` to `.gitignore`, remembering `.gitignore` does not untrack already-committed files or scrub history.

Regarding file permissions: protect the source file from unnecessary host accounts while ensuring the PostgreSQL container process **can actually read the secret mount** on your Docker Engine. File-backed Compose secrets behave differently across OSes/backends; do not assume `uid`/`gid`/`mode` always behave like Docker Swarm secrets. If overly strict permissions block the container user, fix ownership/mapping safely instead of opening permissions system-wide.

### 5.2. Complete `compose.yaml`

```yaml
name: admin-boundary-lab

services:
  public_web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8096}:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - frontend_net

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: demo_db
      POSTGRES_USER: demo_user
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    networks:
      - backend_net

  adminer:
    image: adminer:latest
    profiles: ["admin"]
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend_net
    # Intentionally OMITS ports in the default file.

  toolbox:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backend_net
    # No Docker socket mount, no privileged, no secrets.

networks:
  frontend_net:
  backend_net:
    internal: true

volumes:
  pg_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

In this lab:

- `public_web` publishes on `127.0.0.1:8096` by default **on the Docker host** with an Nginx healthcheck. This serves Nginx's default page independently of DB to represent **one intentionally allowed web port**.
- `db` omits `ports`, attaches only to `backend_net`, uses `pg_data` for PostgreSQL storage, and reads the secret via `POSTGRES_PASSWORD_FILE`.
- `adminer` carries profile `admin`, is omitted on clean default startup, and when enabled reaches DB via `db` on `backend_net`.
- `toolbox` carries profile `debug`, publishes no ports, receives no DB password, and **does not mount `/var/run/docker.sock`**.
- `backend_net.internal: true` restricts external network connectivity for backend services without replacing DB authentication.
- `ADMINER_DEFAULT_SERVER: db` merely pre-fills the DB hostname in the Adminer UI; **it does not auto-login** or grant DB privileges to anyone.

**Never mount `secrets/db_password.txt` into Adminer.** Operators logging in must enter `demo_user` and the lab password manually in the UI over a protected access path. The secret file is granted **only to DB** here.

### 5.3. Validate Configuration Before Running

In `admin-boundary-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --profiles
docker compose config
```

In `config` output, confirm:

1. `public_web` is the sole service mapping host port `8096:80`, with host IP `127.0.0.1`.
2. `db`, `adminer`, and `toolbox` **have no `ports` mappings** in the default file.
3. `adminer` has `profiles: [admin]` and `toolbox` has `profiles: [debug]`.
4. `backend_net` has `internal: true`.
5. `db` has its healthcheck, named volume `pg_data`, and secret `db_password`.

**`docker compose config --quiet` checks only the YAML model**; it does not prove host ports bind cleanly or that secret permissions let Postgres start. In real projects, `docker compose config` may show interpolated variables or internal paths; never paste raw output containing sensitive details into public logs.

### 5.4. Start Default Services

```bash
docker compose up -d
docker compose ps --all
docker compose logs --tail=50 db public_web
```

On a fresh project without `COMPOSE_PROFILES`, Compose starts **`public_web` and `db`**. `adminer` and `toolbox` do not start.

Check web from the **Docker host**:

```bash
curl -I http://127.0.0.1:8096/
```

You will see Nginx's HTTP response once healthy. Nothing answers at `127.0.0.1:18080` at this stage because Adminer's port is **not published**.

If `COMPOSE_PROFILES` remained set from an earlier exercise, unset it before testing defaults (Bash: `unset COMPOSE_PROFILES`; PowerShell: `Remove-Item Env:COMPOSE_PROFILES`). Also check `.env` for unexpected profile selections.

### 5.5. Enable Adminer Without Opening a Host Port

```bash
docker compose --profile admin up -d
docker compose --profile admin ps --all
```

`adminer` now runs and listens on **container port 8080**, yet because the default file omits `ports`, **no host port mapping exists** for the UI. `db` and `public_web` continue running in the same project.

Verify Adminer is reachable **from a container on the same backend network** using a one-off toolbox run:

```bash
docker compose --profile admin --profile debug \
  run --rm --no-deps toolbox \
  wget -q -O /dev/null http://adminer:8080/
```

`run --rm` creates a temporary toolbox container, requests Adminer via DNS `adminer` on container port 8080 across `backend_net`, and deletes the toolbox container afterward. `--no-deps` skips starting dependencies automatically, so **Adminer must already be running**. For one-off checks, `run --rm` avoids leaving debug containers running permanently.

To check Postgres directly inside the DB container:

```bash
docker compose exec db pg_isready -h 127.0.0.1 -U demo_user -d demo_db
```

This runs *inside the DB container* without opening `5432` to the host. `pg_isready` checks connection acceptance only, **not full application/query verification**.

**If Adminer is unreachable from the host at this point, that is the desired outcome.** Never "fix" it with `ports: ["8080:8080"]`; when host UI access is genuinely needed, use the loopback-restricted override next.

## 6. Why Avoid Mounting the Docker Socket Into `toolbox`?

A common debugging shortcut is:

```yaml
services:
  toolbox:
    image: alpine:3.20
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

This is an **anti-pattern that must not be deployed** in the lab. The Docker socket normally allows invoking the Docker API with extensive privileges—spawning containers, mounting host files, reading secrets, or impacting sibling workloads. Mounting it `:ro` **does not turn the Docker API into read-only authorization**: filesystem read-only mode on a socket file does not restrict API commands sent over the connection.

Also avoid adding unnecessary privileges such as:

```yaml
services:
  toolbox:
    privileged: true
    network_mode: host
```

This too is an **anti-pattern**. `privileged: true` massively expands container capabilities; `network_mode: host` shares the host network stack instead of isolated bridge networks. Combining these with debuggers or admin GUIs creates a severe attack surface.

**Alternatives:** use `docker compose logs`, `docker compose exec`, `docker compose run --rm`, `docker inspect`, or **least-privilege** monitoring tools invoked by authorized operators. If an agent truly must read the Docker API, use an intentionally designed auth/proxy/socket-access architecture rather than passing the full daemon socket into utility containers.

## 7. Override Strictly for Localhost Access to Adminer

When an operator needs Adminer in a browser to work with test DB data, create **`compose.admin-local.yaml`** alongside `compose.yaml`:

```yaml
services:
  adminer:
    ports:
      - "127.0.0.1:${ADMIN_PORT:-18080}:8080"
```

This override adds **only a host loopback mapping** for Adminer. The primary config **still omits publishing Adminer**; enabling the mapped version requires **intentionally specifying both the override file and the `admin` profile**.

### 7.1. Validate Merged Model and Start

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin config --quiet

docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin config

docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin up -d

docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin ps --all
```

In `config`, verify **`adminer`**'s mapping is **`127.0.0.1:18080:8080`**, not `0.0.0.0:18080:8080` or `"18080:8080"`. Nginx stays published on `127.0.0.1:8096`, and PostgreSQL still **has no host port**.

Check Adminer's binding:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin port adminer 8080

curl -I http://127.0.0.1:18080/
```

`docker compose port adminer 8080` prints the host mapping assigned to container port 8080, expected as `127.0.0.1:18080` in a matching environment. `curl -I` confirms HTTP responsiveness from the **Docker host itself**; it **does not prove authentication, firewalls, or absence of other access paths**.

On Docker Desktop, host ports are forwarded from the Docker Desktop VM to the user's machine; verify your Desktop version's exact behavior. With a remote Docker context, `127.0.0.1` belongs to the **Docker host/Engine**, not automatically your laptop running the Compose CLI.

### 7.2. Accessing the Web UI for Test Data

On the machine holding the published port, open:

```text
http://127.0.0.1:18080/
```

Use server `db`, username `demo_user`, database `demo_db`, and the password stored in the **lab secret file**. PostgreSQL port 5432 never needs publishing on the host just because Adminer is accessed in a browser: **Adminer → db:5432** still travels over the Docker backend network.

**Adminer's UI has no separate UI-level password gate of its own:** it presents a database login form relying on DB authentication and permissions. If exposed publicly, attackers can brute-force credentials, exploit vulnerable Adminer builds, or target operators. Use only with demo data, never expose to the Internet, never save production passwords in browsers, and close the UI when done.

### 7.3. Stop the Tool Immediately When Finished

To keep `public_web` and `db` running while stopping Adminer:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin stop adminer
```

Verify:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin ps --all
```

Once `adminer` is **stopped**, its container no longer listens. To remove the stopped Adminer container completely, run targeted `rm` after verifying project/service:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin rm -f adminer
```

**Never assume simply dropping the override file from commands or unsetting `COMPOSE_PROFILES` closes an active port immediately.** If the older container is still running, explicitly stop/remove it and check runtime state. To tear down the **entire lab project**, use `down` as shown in cleanup.

## 8. Remote Docker Host: Administrative Access via SSH Tunnel

For a Docker Engine on a remote server, the mapping:

```yaml
ports:
  - "127.0.0.1:18080:8080"
```

normally binds only the **remote Docker server's loopback**, not your laptop's loopback. If both host and account already have **secure SSH**, you can use **SSH local port forwarding** to reach Adminer without publishing it on external interfaces.

Illustrative command run **on your laptop**:

```bash
ssh -L 18080:127.0.0.1:18080 operator@docker-host.example
```

Once the SSH tunnel connects to the Docker host where Adminer binds loopback, open in your laptop's browser:

```text
http://127.0.0.1:18080/
```

Explanation:

1. The first `18080` opens **on your laptop** for the SSH local forward.
2. The trailing `127.0.0.1:18080` is resolved **from the SSH server**. It must be the host where Adminer published loopback (or have a valid route to it).
3. SSH provides access control and encrypted tunneling when host keys, credentials, and policies are properly configured.
4. Adminer and the DB still require valid credentials; **an SSH tunnel does not fix DB authorization flaws or Adminer vulnerabilities**.
5. Stopping the SSH tunnel or Adminer closes the access path.

This is illustrative only; never enable SSH servers, firewall openings, or new privileges on production hosts just to practice. In environments using bastions/VPNs/SSO, follow organizational access flows.

### When an SSH Tunnel Is Still Insufficient

If an admin UI can alter production data, requirements may include MFA/SSO, read-only DB roles, time-bounded privilege elevation, audit trails, and session limits. Never assume a tunnel automatically makes an unpatched admin tool safe.

## 9. Debugging Ports Are Even More Dangerous Than Typical Admin UIs

Some debugging interfaces can **inspect memory, alter process state, or execute arbitrary code**. They are not designed as strongly authenticated public APIs.

| Example Tool | Typical Port (Config-Dependent) | Risk If Exposed Uncontrolled |
|---|---|---|
| Node.js Inspector | `9229` | Inspect process/env vars; often enables code execution under process privileges. |
| Python `debugpy` | `5678` | Remote debugging can grant deep process control. |
| Java JDWP | `5005` commonly chosen | JVM debugging, inspecting data, executing operations as the process. |
| Database admin GUI | `8080`/`8081` or image default | Admin UI access, credential guessing, DB manipulation. |
| Metrics/diagnostics endpoint | `9090`/`6060` or app-defined | Reveals topology, internal state, metrics; sometimes exposes control endpoints. |

Ports listed are **examples**, not guarantees that every framework uses those exact ports.

### Anti-Pattern: Public Remote Debugger

Never configure a debugger to listen on all interfaces and publish its port to the host/LAN:

```yaml
services:
  api:
    image: node:22-alpine
    command: ["node", "--inspect=0.0.0.0:9229", "server.js"]
    ports:
      - "9229:9229"
```

This is an **anti-pattern**, not a runnable stack (`server.js` does not exist, and this pattern must never be shipped). `--inspect=0.0.0.0` can open remote code execution/debugging per inspector semantics, and publishing on the host widens external exposure.

Safer approaches when debugging is legitimately needed:

- Prefer `docker compose logs`, controlled traces/metrics, tests, and CLI debugging.
- Enable debug mode **only in isolated dev environments**, strictly time-bounded.
- If an IDE must attach, route over **localhost/tunnel/VPN only**, and check which address the debug agent binds **inside the container**.
- Never assume publishing host `127.0.0.1` is enough if the debug agent listens on `0.0.0.0` inside a Docker network reachable by sibling services.
- Never grant production secrets or the Docker socket to debug containers.

**Note the two bind layers:** a debugger listening on `127.0.0.1` **inside a container** may reject connections arriving at the container's bridge IP even when a host port mapping exists. Conversely, if it listens on `0.0.0.0` **inside the container**, sibling containers on the same network can connect directly even when host publishing is loopback-only. Check both process listeners, Docker networks, and host port bindings.

## 10. How to Verify Which Ports Are Actually Published

**Inspecting a single Compose file is not enough**, especially when projects use multiple `-f` flags, `.env`, `COMPOSE_PROFILES`, or leftover containers from prior runs.

### 10.1. Verify the Effective Configuration

```bash
docker compose config --quiet
docker compose --profile admin --profile debug config
```

For the `admin-local` session:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin config
```

Read every `services.<name>.ports` and `network_mode`. If any admin/debug service has a host mapping outside your approved allowlist, investigate immediately.

### 10.2. Inspect Actual Running Containers

```bash
docker compose --profile admin --profile debug ps --all
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin port adminer 8080
```

In a clean setup, `ps` summarizes published ports. Yet `ps` is a summary; inspect exact bindings by container ID:

```bash
CID="$(docker compose -f compose.yaml -f compose.admin-local.yaml ps -q adminer)"

docker inspect --format '{{json .NetworkSettings.Ports}}' "$CID"
docker inspect --format '{{json .HostConfig.PortBindings}}' "$CID"
```

The Bash snippet assumes Adminer is running under the **exact Compose project/context**. `NetworkSettings.Ports` shows runtime mappings; `HostConfig.PortBindings` shows requested host bindings. In PowerShell:

```powershell
$cid = docker compose -f compose.yaml -f compose.admin-local.yaml ps -q adminer
docker inspect --format '{{json .NetworkSettings.Ports}}' $cid
```

**Do not rely on theoretical doc outputs to claim external access is blocked.** Check on the live Engine; if authorized in a valid test environment, probe from another machine on the LAN/outside the host to verify policies. Never deliberately open a hole in production just to test.

### 10.3. Distinguishing Listener, Publish, and Firewall

An endpoint might be unreachable externally for several reasons:

1. The application is not listening on the container port.
2. The container is not on the expected network.
3. No `ports` mapping exists, or it binds loopback.
4. Host firewall/routing drops the connection.
5. Reverse proxies, SSH tunnels, or overlays do (or do not) forward to it.
6. Authentication or app policy rejects the request.

To conclude **"Adminer is isolated by design,"** prove **no unintended external access path exists** and keep that configuration enforced over time. "Curl failed just now" proves nothing if the app merely happened to be stopped.

## 11. With a Reverse Proxy: Route Only Intended Entry Points

Production stacks typically place a TLS reverse proxy in front of APIs/web apps. Separate clearly:

- **Public API/web:** exposed on explicit routes with TLS, auth, and rate limiting.
- **Admin UI:** **no public route by default**, even if the container shares a network with the proxy.
- **Debug endpoints:** never routed through public proxies; restricted to dev or private operational channels.

Conceptual illustration (not a runnable proxy config):

```text
Internet → HTTPS reverse proxy → public API
                  |
                  +-- (NO /admin route to Adminer)
                  +-- (NO route to debugger ports)
```

If a remote admin portal is genuinely mandatory, engineer it as a hardened product: access gateway, SSO/MFA, IP allowlist/VPN, TLS, auditing, session timeouts, and minimal DB roles. **Never rely on "renaming `/admin` to `/secret-panel`" as security**; obscurity does not replace authentication.

When updating proxy configs, Compose files, and DNS together, audit the **entire traffic path**. Having no `ports` on the Adminer container does not make it private if a reverse proxy on the same Docker network actively forwards requests to `adminer:8080`.

## 12. Secrets, Persistent Data, and Access Incidents

### 12.1. Never Use DB Admin Credentials Across Every Component

The lab uses `demo_user` with needed rights for simplicity. In production, separate:

- **Application role:** read/write only on tables the app uses.
- **Migration/admin role:** DDL or admin privileges granted **per task and time window**, never used continuously by the API.
- **Read-only role:** sufficient for most diagnostics, reducing damage from mistakes or compromises.

Even an unpublished Adminer can cause major damage **if operators log in as superuser** and run a wrong statement. Network isolation is one layer; DB roles and change procedures limit actual blast radius.

### 12.2. Secret Files Are Not Magic Encryption

In the lab:

```yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
```

`db_password.txt` remains on the host and must be protected via file permissions, Git ignore rules, backup policies, and proper secret management. Local Compose file-backed secrets **do not convert the source file into an encrypted vault**.

- Avoid `environment: POSTGRES_PASSWORD: ...` when file secrets and security policies apply.
- Never embed credentials in Dockerfiles, image layers, Compose logs, or test reports.
- Never mount secrets into `toolbox`/debuggers merely because they are "in the same project."
- Never print `docker compose config` verbatim if it contains interpolated secret values.
- If a real secret was ever pushed to Git, **revoke/rotate** the credential and follow exposure procedures rather than merely adding `.gitignore`.

**PostgreSQL note:** editing `POSTGRES_PASSWORD_FILE` in Compose **does not automatically change the SQL role password of a cluster already initialized in `pg_data`**. For real data, rotation requires a controlled password update inside PostgreSQL and the secret store; never delete named volumes just to re-run init.

### 12.3. Never Delete Volumes Just to Close an Admin UI

`docker compose stop adminer` stops Adminer without touching PostgreSQL. Regular `docker compose down` preserves `pg_data`. `down --volumes` can erase PGDATA and destroy data.

**Never run `down --volumes`, `docker system prune -a`, or `docker volume prune` just to "close an admin port."** Stopping/removing the admin service or fixing port mappings achieves exposure reduction; deleting data is a separate, potentially destructive operation.

## 13. CI/CD: Keep Debug/Admin Tools Out of the Wrong Environments

Integration testing pipelines may need PostgreSQL and the API, **without needing Adminer**. Principles:

1. **Keep admin/debug services behind profiles**; default files publish no admin ports.
2. **Never set `COMPOSE_PROFILES=admin,debug` globally** in shared CI environments when pipelines do not need those tools.
3. When CI must inspect DB state, prefer a **one-shot CLI test container** with test credentials instead of launching a web admin GUI.
4. **Use dedicated project names** per job consistently across `up`, `ps`, `logs`, and `down`.
5. **Keep test secrets separate**; never hand untrusted PR code production passwords or the Docker socket.
6. **Never share a Docker Engine** across untrusted jobs without privilege isolation.
7. **Ensure cleanup runs** even on test failures (e.g., `finally`/`after_script`/traps).
8. **Verify published ports at runtime**, not solely from static YAML, before concluding a release exposes no admin/debug endpoints.

Sample lab CI commands with a dedicated project name:

```bash
docker compose -p ci-admin-boundary config --quiet
docker compose -p ci-admin-boundary up -d
docker compose -p ci-admin-boundary ps --all

# Run the project's timed integration tests here.
# Do not enable admin/debug profiles unless tests truly require them.

docker compose -p ci-admin-boundary down
```

This is a **command skeleton**, not a full pipeline definition: ensuring cleanup on command errors requires your CI system's teardown hooks. If jobs run concurrently on **the same Docker Engine**, distinct project names do not prevent port collisions on `127.0.0.1:8096`; assign distinct host ports or avoid publishing web ports and run tests from a container on the same network.

### Advanced: Controlling Override Files per Environment

You might structure:

```text
compose.yaml                 # Never publishes admin/debug
compose.admin-local.yaml     # Publishes Adminer only on 127.0.0.1
compose.ci.yaml              # Adds only needed CI service/test overrides
```

Never load `compose.admin-local.yaml` automatically in production deployments. Audit `-f` ordering, environment variables, and `docker compose config` output. Merged overrides can **inject `ports` even when the base file has none**, so scanning only `compose.yaml` is insufficient.

## 14. Troubleshooting Unexpected External Exposure

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Adminer reachable via public IP | `ports: "18080:8080"` or `0.0.0.0` from override, proxy route, or host networking. | Check merged `config`, `ps`, inspect port bindings and proxy/firewall; stop admin service before deeper investigation. |
| `docker compose up -d` starts Adminer automatically | `COMPOSE_PROFILES=admin` in shell/`.env`, or leftover container from prior run. | Check CLI env vars, `ps --all`, and startup history. |
| Adminer unreachable from host when profile enabled | Omitted `ports`—which **may be the intended secure behavior**. | Use internal CLI debugging or an approved localhost override; never publish on all interfaces. |
| `curl localhost` works from laptop yet Engine is remote | Desktop/SSH port forwarding or unexpected Docker context. | Confirm exact Engine, host bindings, tunnels/proxies, and network path. |
| Service on same Docker network reaches admin despite no host port | Container-to-container traffic needs no `ports`; `expose` is not a firewall. | Segment networks, enforce DB grants, and control network membership. |
| Debug endpoint leaks data despite localhost-only host port | Process/debugger listens on container network, or proxy/tunnel forwards it. | Inspect in-container listeners, network topology, and host port bindings. |
| Unauthorized DB access despite no published DB port | Sibling container on same network holds credentials, Adminer compromised, or weak auth. | Segment networks, apply least-privilege roles, rotate credentials, audit. |
| `backend_net.internal` fails to block container egress | Container also joins another network, or backend/runtime specifics. | Inspect all networks attached to the container, not just one declaration. |
| Cannot read secret file | Source file, UID/GID, or file-sharing backend mismatch. | Fix permissions needed by DB process without broad permissions or logging passwords. |
| Adminer stopped yet host port still occupied | Another container or Adminer instance from another project/override still runs. | Run `docker compose ps --all`, check Docker context, inspect port bindings by ID. |
| Enabling debug tool compromises host | Mounted Docker socket, `privileged`, or host network. | Stop tool, trigger incident response/access review, strip unneeded privileges. |
| Database data remains after `down` | Default `down` retains named volumes. | Usually intentional; never pass `--volumes` if data is needed. |

### Response Sequence When Misconfigured Port Exposure Is Discovered

1. **Contain immediately:** which service, project, and Docker context is publishing the port? If high-risk, stop the service or restrict ingress per runbook.
2. **Verify runtime bindings:** `docker compose ps --all`, `port`, `docker inspect`, and reverse proxy configs if any.
3. **Identify what produced the config:** override files, `COMPOSE_PROFILES`, `--profile`, `-p`, and variable sources.
4. **Assess privileges and logs:** DB accounts, credentials, access logs, data tampering; treat signs of unauthorized access as a security incident.
5. **Apply minimal config fix:** remove unintended mappings, keep only loopback/protected access if truly required; never add `privileged`/socket to debug.
6. **Recreate/stop the target service and re-verify:** editing YAML alone does not secure an older container still holding live bindings.
7. **Add CI checks:** inspect merged configs and runtime bindings to prevent regressions.

## 15. Pre-Launch Compose Checklist

| Review Question | Expected Standard |
|---|---|
| Which services genuinely need external ports? | Only controlled entry points; never publish DB/admin/debug by default. |
| Do `ports` mappings specify explicit host IP? | Bind loopback for host-only access; verify IPv4/IPv6 and Engine version. |
| Does any service use `network_mode: host`? | If yes, require documented approval and understand host listeners. |
| Are frontend/backend networks separated? | Assign minimal networks per service; keep admin off public networks unless required. |
| Is `internal: true` properly understood? | One network isolation layer, not auth or an absolute guarantee. |
| Are admin/debug tools behind `profiles`? | Excluded from default stack; also omit `ports` from the base file. |
| Does any debugger listen on `0.0.0.0` inside a container? | Never allow process-control endpoints to be reachable over networks/proxies. |
| Do tools mount the Docker socket or use `privileged`? | **No** by default; any exception needs privilege review and monitoring. |
| How are credentials and secrets scoped? | Only to services needing them, outside Git/images/logs, least-privilege roles. |
| Do reverse proxies route to admin UIs? | No public route by default; if mandatory, enforce auth gateway and auditing. |
| Were merged config and running containers checked? | Verify `docker compose config`, `ps`, `port`, and `docker inspect` on exact context/project. |
| Is cleanup properly scoped? | Stop Adminer/debug after use; never delete volumes just to close ports. |

## 16. Practice Exercises and Self-Check Questions

**Exercise 1 — Default host port.** Compare `"18080:8080"` with `"127.0.0.1:18080:8080"`. Which risks opening external interfaces? Why doesn't loopback replace authentication?

**Exercise 2 — `ports` vs. `expose`.** After removing `ports` from Adminer, why can `toolbox` on the same backend network still reach `adminer:8080`? Does adding `expose: ["8080"]` publish a host port?

**Exercise 3 — Default project startup.** Start the lab without enabling profiles. Which services start? Why does `curl http://127.0.0.1:8096` succeed while `curl http://127.0.0.1:18080` has no Adminer to reach?

**Exercise 4 — Profiles are not firewalls.** Enable `--profile admin` without the override file. What changes regarding running containers, and what **does not change** regarding host ports?

**Exercise 5 — One-off internal debugging.** Run `docker compose --profile admin --profile debug run --rm --no-deps toolbox wget ...`. Why isn't publishing Adminer's port or mounting the Docker socket necessary?

**Exercise 6 — Local override.** Combine `compose.admin-local.yaml` and inspect `docker compose config` plus `docker compose port adminer 8080`. Why verify `host_ip=127.0.0.1` instead of checking only port 18080?

**Exercise 7 — Remote Engine.** Compose CLI runs on your laptop while Docker Engine runs on a remote server. Which machine owns `127.0.0.1` in the host port binding? What does an SSH tunnel require to work properly?

**Exercise 8 — Internal network.** Explain how `backend_net: internal: true` shrinks exposure, and why it does not block another container on the same network from calling DB or Adminer.

**Exercise 9 — Docker socket.** Someone proposes mounting `/var/run/docker.sock:/var/run/docker.sock:ro` into `toolbox` for easier log viewing. Why doesn't `:ro` restrict the Docker API to read-only operations?

**Exercise 10 — Remote debugger.** If Node Inspector listens on `0.0.0.0:9229` inside a container and port 9229 is published on all host interfaces, what is the risk? If published only on host loopback, can sibling containers on the same network still connect directly?

**Exercise 11 — Secret scope.** Why is the DB secret granted only to `db` in the lab? If an admin tool genuinely needs database access, what role should it use and how should access duration be managed?

**Exercise 12 — Closing the UI after use.** After enabling Adminer with the localhost override, you want to keep PostgreSQL and web running. Which command should you run? Why avoid `down --volumes`?

**Exercise 13 — Concurrent CI.** Two CI jobs use distinct project names yet share host port 8096. What still collides? How do you design containerized tests on a shared network or dynamic ports instead?

**Exercise 14 — Reverse proxy and exposure.** Adminer has no `ports`, yet a proxy on the same network exposes a public `/db-admin` route to `adminer:8080`. Can Adminer be considered isolated? Which layers must be checked?

**Exercise 15 — Incident response.** An admin UI was discovered published on `0.0.0.0:18080` in production for several days. Order the steps for containment, stopping exposure, auditing logs/roles, rotating credentials, and verifying configuration post-fix.

**Exercise 16 — Release policy.** Write a multi-file Compose review checklist covering published ports, bind addresses, profiles, networks, Docker socket, `privileged`, secrets, reverse proxies, DB privileges, runtime checks, and project-scoped cleanup.

### Cleaning Up the Lab

If running with the `admin-local` override and the `admin`/`debug` profiles, from `admin-boundary-lab`:

```bash
docker compose -f compose.yaml -f compose.admin-local.yaml \
  --profile admin --profile debug down
```

`down` stops and removes containers and networks belonging to the project scope while **preserving named volume `pg_data` by default**. If you want to close only Adminer while keeping PostgreSQL and Web running, use `stop adminer` or remove only the stopped container as shown in Section 7.3 instead of tearing down the whole project.

`secrets/db_password.txt` remains on the host after `down`: manage or remove the test password file per workspace policy. **Never use `down --volumes` just to close an admin UI**; that can delete project PGDATA.

## 17. Key Takeaways

- **Do not publish admin/debug services by default.** Services on the same Docker network connect by service name and container port without `ports`.
- **`ports` opens host mappings; `expose` publishes no host port.** `"18080:8080"` risks binding all interfaces; `"127.0.0.1:18080:8080"` restricts to host loopback yet does not replace authentication and environment checks.
- **`profiles` launch tools on demand, not as a firewall.** Active profiles, direct service targeting, and leftover containers can still run tools; check `ps`/`port` and stop after use.
- **Separate frontend/backend networks, consider `internal: true`, and avoid mounting the Docker socket or enabling `privileged` arbitrarily.** Network isolation does not replace DB auth, least-privilege roles, reverse proxy access policies, and secret management.
- **Admin interfaces should use protected paths** (local loopback, SSH tunnels/VPNs/SSO as required) and never have default public routes. Remote debugging tools capable of controlling processes require even stricter protection.
- **Inspect both merged configs and live runtime state** with `docker compose config`, `ps`, `port`, and `docker inspect` under the exact Docker context/project; exposure checks belong in both CI and incident response.
- **Stop/remove only the intended service and protect persistent data.** Regular `down` preserves named volumes, whereas `down --volumes` can erase PostgreSQL data; never delete data to fix an exposed port.
