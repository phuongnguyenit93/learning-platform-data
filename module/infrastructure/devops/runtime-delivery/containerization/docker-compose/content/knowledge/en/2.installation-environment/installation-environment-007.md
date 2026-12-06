# Checking Ports, Memory, Disk Space, and Registry Connectivity

> **Chapter:** Installation and Environment  
> **Module:** DEVOPS_DOCKER_COMPOSE — Docker Compose for multi-container applications (services, networks, volumes, environment variables, healthchecks, and service dependencies).

Before running `docker compose up` for a development or integration-testing stack, you need to confirm the environment has sufficient resources and can fetch images. Four common problem areas are **occupied host ports**, **insufficient RAM**, **full disk or Docker storage**, and **inability to connect to or authenticate with a container registry**. These errors are easily mistaken for Compose syntax mistakes or application bugs, wasting time debugging in the wrong place.

This lesson builds a repeatable **preflight** check workflow for personal machines and CI runners. Examples use Docker Compose V2 with the space-separated `docker compose` syntax.

## 1. Objectives and Prerequisites

After completing this lesson, you will be able to:

1. Distinguish **container ports**, **host ports**, and ports used only on Compose internal networks; identify conflicting or unreachable host ports.
2. Estimate RAM requirements across multiple services and inspect memory actually available to Docker Engine.
3. Check disk space, image/layer/build-cache storage, and volumes holding persistent data.
4. Test DNS, HTTPS, access permissions, and `docker pull` from a registry; diagnose proxy, TLS, authentication, and image architecture issues.
5. Apply a pre-launch checklist and gather clear diagnostic signals.

**Prerequisites:** Docker Engine or Docker Desktop installed with Docker Compose V2 and a running daemon. Verify:

```bash
docker compose version
docker version
docker info
```

`docker version` must show both **Client** and **Server**. If the daemon is stopped or your account lacks permission to access the Docker socket, resolve that first; server-side checks below are invalid until the Client can connect to the Server.

## 2. Map of Bottlenecks Before Running Compose

```text
User machine / CI runner
  |
  +-- Host port: 127.0.0.1:18080 or 0.0.0.0:8080
  |       |
  |       +-- Docker port publishing --> web:80
  |
  +-- Physical RAM / RAM allocated to Docker VM
  |       +-- app + database + cache + overhead
  |
  +-- Host disk space and Docker storage area
  |       +-- image layers + container writable layers + build cache
  |       +-- named volume (e.g., PostgreSQL data)
  |
  +-- DNS / proxy / HTTPS / registry credentials
          +-- Docker daemon pulls images declared in compose.yaml
```

| Area | Typical error signs | First check |
|---|---|---|
| Ports | `address already in use`, `port is already allocated`, service unreachable from host | `docker ps` and host listening-port inspection tools |
| RAM | Container killed, repeated restarts, very slow responses | `docker stats`, `docker info`, OS available memory |
| Disk | `no space left on device`, build/pull failures, database write failures | `docker system df`, `df -h` or host storage tools |
| Registry | `unauthorized`, `manifest unknown`, `i/o timeout`, TLS/DNS errors | Host-side DNS/HTTPS and `docker pull` via daemon |

**Scope note:** A passing check only confirms conditions at the time of the check. For example, a free port can be claimed by another process right before `compose up`; free RAM and disk space also fluctuate with workload.

## 3. Checking Ports Before Publishing Services

### 3.1. Understanding port mapping in Compose

Example:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"

  database:
    image: postgres:16
    # No "ports": services on the same network still connect
    # to database:5432; 5432 is not published to the host.
```

The YAML snippet above **only illustrates port publishing**. To actually run PostgreSQL, you must also configure initialization/authentication and appropriate storage; the runnable hands-on exercise in section 7 uses Nginx alone.

In `127.0.0.1:18080:80`:

- `127.0.0.1` is the bind address **on the host**: primarily for local host access, avoiding unnecessary public exposure.
- `18080` is the **host port** that must be free for Docker to bind.
- `80` is the **container port** where Nginx listens.
- The `database` service does not need `ports` if only containers on the Compose network access it. Use the service DNS `database:5432` from other containers.

Two containers listening on port `80` **do not conflict** because they have separate network namespaces and do not publish to the same host port. Conflicts happen when two services try to bind the same **IP + protocol + host port** tuple (for example, both claiming `0.0.0.0:8080/tcp`).

If you write `"8080:80"` without specifying a host IP, Docker normally binds to all host addresses (`0.0.0.0` and possibly IPv6, depending on configuration). This can make the service reachable from external networks if firewalls permit. For dev services like Adminer, database UIs, or unprotected APIs, prefer binding to loopback `127.0.0.1`.

> **Common confusion:** Inside the `web` container, `localhost:80` is the `web` container itself. Inside the `api` container, `localhost:5432` is the `api` container, **not** PostgreSQL; use `database:5432` when the service name is `database`. A host port is needed only when applications outside the Compose network must reach the service.

### 3.2. Checking port 18080 on the host OS

**Windows — PowerShell**:

```powershell
Get-NetTCPConnection -LocalPort 18080 -State Listen -ErrorAction SilentlyContinue |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

If a PID is returned, look up the process:

```powershell
Get-Process -Id <PID>
```

Replace `<PID>` with the number from `OwningProcess`. Empty output means no TCP socket in the `Listen` state was seen on that port; this **does not absolutely guarantee** binding will succeed later.

**Linux — Bash**:

```bash
sudo ss -ltnp '( sport = :18080 )'
```

**macOS — Terminal**:

```bash
lsof -nP -iTCP:18080 -sTCP:LISTEN
```

Seeing no listening socket is only a baseline check. With Docker Desktop on Windows, check the Windows host; checking only inside WSL can miss Windows processes. Likewise, a process listening on one specific IP can still conflict with a request to bind all IPs; inspect `LocalAddress` too.

### 3.3. Checking ports already published by Docker containers

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker compose ps
```

`docker ps` lists running containers across **all projects**, while `docker compose ps` lists the project in the current directory. Once a project is running, you can inspect the exact mapping:

```bash
docker compose port web 80
```

Example output: `127.0.0.1:18080`. If there is a conflict, change the **host port** to an unused port (such as `18081:80`) or stop the **specific** process/container holding the port if you are authorized to do so. Do not arbitrarily kill unfamiliar services on shared machines.

### 3.4. Distinguishing port conflicts from reachability failures

`bind: address already in use` occurs when Docker cannot reserve the host port. However, if the container is running yet a browser still cannot connect, check in this order:

1. `docker compose ps`: is the service `running`, and does the port mapping appear?
2. `docker compose logs web`: is the application actually listening on the port **inside the container**?
3. `docker compose port web 80`: which address was the port published to?
4. `curl -I http://127.0.0.1:18080` on Linux/macOS; use `curl.exe -I http://127.0.0.1:18080` in PowerShell.
5. If connecting from another machine, check the host IP, firewall, VPN, and network policy; binding `127.0.0.1` is designed for local access.

## 4. Checking RAM and Docker Memory Limits

### 4.1. Host RAM vs. memory available to containers

On **Linux Docker Engine**, Docker generally uses the host OS memory, and containers can be bounded by cgroups. On **Docker Desktop for macOS/Windows**, the Engine runs inside a Linux/VM environment; total host RAM and the memory visible to that environment may differ. Limit configuration depends on the Desktop version and backend (such as WSL 2). In CI, runners or nested containers also have their own quotas.

Checks:

```bash
docker info --format '{{.MemTotal}}'
docker stats --no-stream
```

- `docker info --format '{{.MemTotal}}'` returns total RAM (in **bytes**) reported by the daemon, **not** free RAM.
- `docker stats --no-stream` shows live memory usage for running containers at one point in time; values can change rapidly.
- On Linux, run `free -h` to check `available` (the OS estimate of allocatable RAM), not just `free`. Inside a VM/WSL, this reflects the environment where the command runs.
- On macOS, open **Activity Monitor → Memory** to inspect host memory pressure; on Windows, open **Task Manager → Performance → Memory**. With Docker Desktop, also check backend resource settings if limits appear.

Example converting bytes to GiB (Linux/macOS with a shell supporting `awk`):

```bash
docker info --format '{{.MemTotal}}' |
  awk '{printf "Docker daemon sees: %.2f GiB\n", $1/1024/1024/1024}'
```

In PowerShell:

```powershell
$bytes = [double](docker info --format '{{.MemTotal}}')
"Docker daemon sees: {0:N2} GiB" -f ($bytes / 1GB)
```

Note that `docker stats` is only truly useful for observing **consumption** once containers are running; it cannot fully predict RAM needed for an image build or database migration.

### 4.2. Budgeting RAM for the entire stack

Example initial estimate for a development environment:

| Service | Estimated RAM under normal load | Notes |
|---|---:|---|
| API | 512 MiB | Runtime, heap memory, and concurrent requests |
| PostgreSQL | 1 GiB | Shared buffers, connections, and queries |
| Redis | 256 MiB | Cached data; grows with dataset size |
| Worker | 512 MiB | Background jobs, occasional spikes |
| **Total services** | **2.25 GiB** | Excludes OS, VM/Engine, page cache, builds, and traffic spikes |

This is a **planning example**, not a universal minimum for PostgreSQL/Redis. Measure under realistic load and leave headroom for the OS, Docker, builds, test runners, and spikes. If a machine only has ~1 GiB of available RAM left, this example stack carries high risk even if individual containers start initially.

In Compose, you can apply a memory limit to a service:

```yaml
services:
  api:
    image: nginx:alpine
    mem_limit: 256m
```

`mem_limit` is an upper cap on the container, **not** pre-allocated RAM. Setting it too low can trigger OOM. After starting, cross-check `docker stats` and application logs against the limit; do not use rough estimate tables to hardcode production limits.

If a container exits abnormally, check:

```bash
docker compose ps -a
docker compose logs --tail=100 api
```

For a specific container, `docker inspect --format '{{.State.OOMKilled}}' CONTAINER_NAME` indicates whether Docker recorded an OOM kill. A `false` value does not rule out all host memory exhaustion or application-level allocation errors.

## 5. Checking Disk Space and Persistent Data

### 5.1. Where does Docker consume disk space?

| Data type | Why does it grow? | What must be protected |
|---|---|---|
| **Images/layers** | Each image and shared layer consumes space; pulling/building uses compressed, extracted, and temp files. | Keep images needed by the project or offline environments. |
| **Container writable layer** | Files written directly to the container filesystem by the app. | Data not placed in a volume may be lost when replacing containers. |
| **Build cache** | Docker/BuildKit stores intermediate layers to speed up builds. | Clearing cache forces re-downloading/recomputing on the next build, costing network/time. |
| **Named volumes** | PostgreSQL, Redis, or services store persistent data across container recreations. | **Never delete volumes** without backing up and confirming data is disposable. |
| **Container logs** | Continuous logging can steadily consume disk space. | Monitor and configure appropriate log rotation. |

Run:

```bash
docker system df
docker system df -v
docker volume ls
docker info --format '{{.DockerRootDir}}'
```

`docker system df` shows usage **inside Docker** and what Docker estimates is reclaimable. It **does not replace** checking free space on host partitions, nor does it account for bind-mounted data outside Docker's storage root.

**Linux/macOS (check the filesystem for the current and home directories)**:

```bash
df -h .
df -h ~
```

**Linux (check inodes if errors persist despite available bytes)**:

```bash
df -i .
```

**Windows PowerShell**:

```powershell
Get-Volume |
  Select-Object DriveLetter, FileSystemLabel, SizeRemaining, Size
```

On Linux Engine, check the filesystem containing the actual `DockerRootDir` (typically `/var/lib/docker`, though configurable). On Docker Desktop, the Engine usually stores data inside a **disk image/VM**: free space on the host drive does not guarantee Docker's virtual disk still has room. Check **Docker Desktop → Settings → Resources** (where applicable) alongside host disk metrics.

### 5.2. Estimating disk space for pulls, builds, and volumes

For a web + API + database stack, budget for:

```text
Required free space
  = new images and extracted image layers
  + build cache / container writable layers
  + database data, indexes, WAL, and logs
  + test datasets, dumps, and artifacts
  + headroom for growth or the next update
```

For example, downloading an image of only a few hundred MB does not mean extraction or builds only require a few hundred MB. A data migration or test suite can grow PostgreSQL disk usage far faster than the web app. Use actual image and dataset sizes to set monitoring thresholds rather than applying one universal minimum across all stacks.

When using volumes:

```yaml
services:
  database:
    image: postgres:16
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

This is a **volume illustration snippet**, not a complete runnable PostgreSQL configuration (authentication and database initialization are omitted).

Named volume `db_data` survives container replacement and a default `docker compose down`. **`docker compose down --volumes` or `docker volume rm` can delete data**, so do not treat them as a “quick cleanup” step on stacks whose database must be kept.

Only clean up resources confirmed to be unused. Before running any `prune` command, carefully verify its scope and any resources shared across projects; in particular, never run `docker volume prune` casually on shared machines. Single-job CI runners may have their own cleanup policies after a job completes.

## 6. Checking Connectivity to the Container Registry

### 6.1. Where does the registry fit in the Compose flow?

```text
compose.yaml (services: image: ...)
       |
       v
docker compose up / docker compose pull
       |
       v
Docker daemon ---> DNS / proxy / TLS / registry HTTPS
                        |
                        +-- Authentication / repository read permissions
                        +-- Manifest matching tag and CPU architecture
                        +-- Download image layers
```

A **registry** stores images, such as Docker Hub or an organization's private registry. When a service specifies `image: nginx:alpine`, Docker either uses a cached image or pulls it from the registry depending on the command and pull policy. `docker compose config` only normalizes/validates configuration; it **does not guarantee** Docker Hub is reachable.

Separate three checks:

1. **DNS**: does the registry hostname resolve?
2. **HTTPS/TLS**: can a connection be established to the endpoint?
3. **Docker pull**: can the daemon itself download a valid image with current credentials, tag, and architecture?

### 6.2. Testing DNS and HTTPS from the host

For Docker Hub, test endpoint `registry-1.docker.io`:

**Windows — PowerShell**:

```powershell
Resolve-DnsName registry-1.docker.io
Test-NetConnection registry-1.docker.io -Port 443
curl.exe -I https://registry-1.docker.io/v2/
```

**Linux — Bash**:

```bash
getent ahosts registry-1.docker.io
curl -I https://registry-1.docker.io/v2/
```

**macOS — Terminal**:

```bash
dig +short registry-1.docker.io
curl -I https://registry-1.docker.io/v2/
```

Docker Hub's `/v2/` endpoint typically returns **HTTP 401 Unauthorized** with a `WWW-Authenticate` header when no token is supplied. This is a **valid HTTP response** proving that the DNS/TCP/TLS path to the endpoint works from where `curl` runs; 401 is **not** evidence of a blocked network. Conversely, DNS timeouts, certificate errors, or TCP connection failures indicate a network/certificate/proxy issue to investigate.

**Test limitation:** The **Docker daemon's** network path may use a different proxy, DNS, or certificate trust store than the host shell—especially in Docker Desktop, CI, or remote daemons. Pulling from Docker Hub may also contact token-issuing services and layer distribution endpoints beyond `registry-1.docker.io`. Thus, a passing `curl` **does not guarantee** `docker pull` will succeed.

### 6.3. Testing an actual image pull via the Docker daemon

```bash
docker pull hello-world:latest
docker image inspect hello-world:latest
```

If `docker pull` succeeds, you have tested real registry connectivity and image pulling at this point in time. `docker image inspect` only confirms an image is present in the daemon and **does not** replace an online check if the image was already cached.

In a real project, check all stack images:

```bash
docker compose config --images
docker compose pull
```

`docker compose config --images` lists configured images; `docker compose pull` attempts to pull images for pullable services. Services using `build:` are a special case: building may require pulling base images from a registry, and `docker compose pull` does not replace testing `docker compose build`. Ensure private images have read access and match the runner's CPU platform.

### 6.4. Logging into private registries and protecting credentials

For a private registry, you may need:

```bash
docker login registry.example.internal
docker pull registry.example.internal/team/api:1.0.0
```

These are **illustrative domain and image names**; replace them only with authorized registry details. For tokens in automation, prefer secure login mechanisms such as `docker login --password-stdin` fed from a CI secret store and credential helpers. Never put passwords/tokens in `compose.yaml`, commit them to `.env`, embed them in URLs, or print them to logs.

Do not confuse **Compose secrets** (used to supply sensitive data to *running containers*) with **registry login credentials** (needed by the *daemon/client before pulling images*). These are two distinct stages and mechanisms.

### 6.5. Classifying registry errors

| Common error message | Cause category | Resolution |
|---|---|---|
| `lookup ... no such host` or DNS timeout | Bad DNS, offline, VPN not resolving internal domain | Check host/daemon DNS, VPN, registry endpoint |
| `i/o timeout`, `connection refused` | Cannot reach TCP endpoint, firewall, proxy, registry down | Check port 443, daemon proxy, egress rules |
| `x509: certificate signed by unknown authority` | Daemon does not trust the proxy/registry CA | Install the valid CA per Docker Engine/Desktop docs and org policy; **do not casually disable TLS verification** |
| `unauthorized: authentication required` | Not logged in or expired token | Log in to registry and confirm repository read permissions |
| `denied: requested access to the resource is denied` | Missing permissions or wrong repository path | Check pull permissions and repository/tag spelling |
| `manifest unknown` or `not found` | Image/tag/digest does not exist | Verify exact name, namespace, tag, and digest |
| `no matching manifest for linux/arm64/...` | Image lacks a variant for the CPU architecture | Use a multi-platform image or matching architecture build; consider `platform` where supported |
| `toomanyrequests` or rate limit | Registry rate limiting, especially on CI pipelines pulling repeatedly | Use authentication, managed cache/mirror, and reduce redundant pulls |
| `no space left on device` during pull | Docker disk or filesystem is full | Revisit disk space checks; this is not necessarily a registry issue |

## 7. Hands-On Preflight and Single-Service Test

Create a dedicated directory `compose-preflight-demo` and `compose.yaml`:

```yaml
name: compose-preflight-demo

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    mem_limit: 256m
```

This single-service test verifies **host port**, **image pulling**, **memory limit**, **container creation**, and **HTTP serving**. It creates no long-lived data volumes.

**Step 1 — Quick pre-launch checks:**

```bash
docker version
docker compose config --quiet
docker info --format '{{.MemTotal}}'
docker system df
docker compose config --images
```

Also verify port `18080` using the OS-specific tool in section 3 and host/Docker disk space in section 5.

**Step 2 — Test image pull and startup:**

```bash
docker compose pull
docker compose up -d
docker compose ps
docker compose port web 80
```

If the daemon refuses to bind `18080`, change the host mapping to `"127.0.0.1:18081:80"` in the file and re-run. If the pull fails, resolve the error per section 6 **before** touching application configuration.

**Step 3 — Verify HTTP:**

```bash
curl -I http://127.0.0.1:18080
```

On PowerShell use:

```powershell
curl.exe -I http://127.0.0.1:18080
```

Expected: `HTTP/1.1 200 OK` or an appropriate HTTP success response from Nginx. If you switched to `18081`, update the test URL accordingly. While running, observe:

```bash
docker stats --no-stream
docker compose logs --tail=50 web
```

**Step 4 — Properly clean up test resources:**

```bash
docker compose down
```

This stops and removes the test project's container and network; the image may remain cached. Never add `--volumes` out of habit when applying this workflow to stacks with PostgreSQL/Redis data you must keep.

## 8. Prioritized Troubleshooting Flow

```mermaid
flowchart TD
    A["Compose fails to start properly?"] --> B{"Docker daemon reachable?"}
    B -- "No" --> B1["Fix Docker Engine/Desktop, context, or permissions"]
    B -- "Yes" --> C{"Image pull succeeds?"}
    C -- "No" --> C1["Check DNS, proxy, TLS, auth, tag, disk"]
    C -- "Yes" --> D{"Host port bind succeeds?"}
    D -- "No" --> D1["Check processes, port mapping, and host IP"]
    D -- "Yes" --> E{"Services stay running/healthy?"}
    E -- "No" --> E1["Inspect logs, RAM, OOM, disk, and dependencies"]
    E -- "Yes" --> F["Verify connectivity and service integration"]
```

Symptom-based diagnostic examples:

- **`compose up` reports port 5432 is occupied:** PostgreSQL may be running on the host or another Compose project already published `5432:5432`. If the database only serves apps inside the stack, **remove `ports`** from the database; services still use `database:5432`.
- **Web runs fine, but PostgreSQL restarts continuously:** Check `docker compose logs database`, RAM, volume permissions, and free disk space. Ports are not necessarily the culprit.
- **`docker compose config` passes, yet `compose up` fails on `pull`:** YAML is valid, but the image could not be fetched; check image name, registry permissions, network/proxy/TLS, and Docker disk space.
- **Host has many GB free, yet Docker reports out of space:** Check Docker Desktop's VM disk image, `DockerRootDir`, or inodes; `docker system df` and `df -h` answer two different questions.
- **`curl` on the host reaches the registry, yet `docker pull` times out:** The daemon's network path, certificates, or proxy may differ from the host, or the daemon is targeting a remote endpoint/context.

## 9. Checklist Before Running a Multi-Container Stack

- [ ] `docker version` shows Client/Server; `docker compose version` works.
- [ ] Identified which **host ports** must be published; do not publish databases/caches when only internal connections are needed.
- [ ] Checked for processes/containers occupying ports; bind `127.0.0.1` for dev services not needing external access.
- [ ] Docker daemon sees enough RAM for total workload plus headroom; know where to check `docker stats` and OOM indicators.
- [ ] Host filesystem and Docker storage have sufficient space for images, build cache, logs, and data growth.
- [ ] Identified which volumes need protection/backups; avoid volume deletion flags in routine cleanup.
- [ ] DNS/HTTPS to registries works; `docker pull` or `docker compose pull` succeeds for actual stack images.
- [ ] Registry permissions, tags, and CPU architecture match; credentials are not stored in Git or logs.
- [ ] `docker compose config --quiet` succeeds and you know where to read `compose ps`/`compose logs` on startup errors.

**Self-Check Questions**

1. Can two services both listen on port `80` inside their containers? When does a conflict occur on the host?
2. Why does `docker info` reporting large total RAM not guarantee a Compose stack will have enough memory?
3. How does `docker system df` differ from `df -h` on a Linux machine running Docker Engine?
4. Why can `curl -I https://registry-1.docker.io/v2/` returning HTTP `401` be a good sign?
5. Should you run `docker compose down --volumes` to fix a low-disk error on an environment with a database you need to keep?

## References

- [Compose file reference — Services, ports, mem_limit](https://docs.docker.com/reference/compose-file/services/)
- [Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Compose CLI — pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Engine — Container networking](https://docs.docker.com/engine/network/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Engine — Prune unused objects](https://docs.docker.com/engine/manage-resources/pruning/)
- [Docker Engine — Registry authentication](https://docs.docker.com/reference/cli/docker/login/)
- [Docker Hub — Usage and limits](https://docs.docker.com/docker-hub/usage/)

**Remember:** The four preflight checks follow **ports → RAM → disk space → registry**, though in practice prioritize whichever diagnostic branch matches the observed symptom. Being ready on resources and images is the prerequisite for focusing next on healthchecks, service dependencies, environment variables, secrets, and persistent data in a Compose stack.
