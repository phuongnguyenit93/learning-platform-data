# Single-Host Deployment

## Preparing the Host, Runtime, Registry, and Execution Permissions

A Docker Compose file can be valid yet fail to deploy on a server: Docker Engine is not running, the CLI selected the wrong Docker context, the image is missing from the registry, the deploy account lacks permissions, the host is out of disk space, the host port is already taken, or the application lacks secrets. Even when **docker compose up -d** reports success, containers can still be unhealthy, Redis/PostgreSQL connections can fail, or data may remain unbacked up.

This lesson belongs to the **Single-Host Deployment** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module teaches how to declare and operate multi-container stacks with services, networks, volumes, environment variables, healthchecks, dependencies, secrets, persistent data, and troubleshooting. This lesson focuses on **four pre-deployment layers**: **host**, **runtime**, **registry**, and **execution permissions**, then verifies them through a reproducible Compose stack.

> **Rule:** Properly verify **host → Engine/context → Compose model → registry image → execution permissions → health/smoke and data**. A single succeeding CLI command cannot replace all of that evidence.

### 1. Learning Objectives

After this lesson, you can:

1. Inventory OS, CPU architecture, CPU/RAM/disk, network, clock, and host resources before deployment.
2. Distinguish between Docker CLI, Docker Engine/daemon, Compose v2 plugin, and Docker context.
3. Diagnose errors where the CLI is present but the daemon is not running, socket access is denied, or context points to the wrong host.
4. Evaluate rootful/rootless privileges, docker group, sudo, Docker socket, and CI deploy identities.
5. Authenticate to a private registry, distinguish image tags from digests, and check pull permissions and platform architecture.
6. Separate build/test/push in CI from pull/up on the deploy host.
7. Prepare a Compose project with images from local builds or a registry without storing tokens in YAML.
8. Deploy a Python API + Redis + Nginx gateway lab with healthchecks, network DNS, and a named volume.
9. Inspect configuration, containers/images, logs, health, and smoke tests from the right host.
10. Create a go/no-go runbook covering backups, TLS, firewall, secrets, rollout, and rollback.

### 2. Single-Host Deployment Model

~~~mermaid
flowchart LR
    Source["Source + CI build/test"] --> Image["Image tag + digest"]
    Image --> Registry["Public/private registry"]
    Registry -->|"docker pull"| Engine["Docker Engine on host"]
    Operator["Authorized operator/CI"] --> CLI["Docker CLI + Compose v2"]
    CLI --> Engine
    Engine --> Network["Compose network"]
    Network --> Gateway["gateway: Nginx"]
    Network --> API["api: Python HTTP"]
    Network --> Cache["cache: Redis"]
    Cache --> Volume["Named volume cache_data"]
    Host["Host OS/disk/RAM/network"] --> Engine
~~~

A stack on **a single host** shares dependency on that machine. If the host or disk fails, all services and volumes on that host can be affected. Docker Compose does not inherently provide multi-host high availability.

| Layer | Key Question | Evidence |
|---|---|---|
| Host | Are OS/arch, disk capacity, network, and clock ready? | uname, df, free, firewall |
| Runtime | Is the daemon running and compatible with CLI/plugin? | docker version/info |
| Context | Which daemon is the CLI controlling? | docker context show/ls |
| Artifact | Which image is approved, with right digest/platform? | pull/inspect/manifest |
| Permissions | Who can SSH, invoke Docker, pull from registry, read secrets? | id, groups, policy |
| Compose | Which file set, services, ports, networks, and volumes are active? | docker compose config |
| Application | Are cache/API/gateway healthy and smoke-tested? | ps, logs, curl |
| Data | Do named volumes have a backup/restore plan? | volume inventory, backup ID |

### 3. Inventorying OS, Architecture, and Users

On an authorized Linux host:

~~~bash
uname -a
uname -m
cat /etc/os-release
date -u
id
~~~

Record:

- **Distro/release** supported by Docker Engine with appropriate security support.
- **CPU arch** such as amd64/x86_64 or arm64/aarch64; registry images must provide the matching platform.
- **Clock/NTP** accuracy for TLS certificates, log correlation, and token expiration.
- **Host identity**: whether it is a VM, bare metal, or Docker Desktop Linux VM.
- **User identity** performing the deploy and their Docker/SSH privilege mechanism.

If the host is Docker Desktop/WSL, the daemon may reside inside a Linux VM with its own RAM/disk allocations; desktop OS commands do not necessarily reflect the daemon's data-root.

### 4. CPU, RAM, Disk, and Storage

Inspection commands on Linux:

~~~bash
free -h
df -h
df -i
nproc
~~~

When Docker is running:

~~~bash
docker info --format '{{.DockerRootDir}}'
docker system df
docker volume ls
~~~

Do not assume data-root is **/var/lib/docker**: rootless Docker or custom configurations may use a different path.

~~~text
Host storage must account for:
- Current images and new images
- Previous images kept for rollback
- Container writable layers and logs
- Database/cache named volumes
- Build cache if the host also builds
- Backup staging and headroom buffer
~~~

For example, if a new image is 1 GiB, logs are 500 MiB, and the database is expected to grow quickly while only 300 MiB of disk remains, do not deploy yet. **Do not use docker system prune -a --volumes as an emergency fix**: it can delete data, artifacts, or rollback capability. Inventory and clean only specific resources.

CPU/RAM sizing must account for peak load across the gateway, API, Redis/database, and OS—not idle consumption as proof of production capacity.

### 5. Network, Host Ports, and Firewall

Before running, determine:

- **Inbound**: should the service stay on localhost/VPN or serve the Internet via HTTPS?
- **Outbound**: can the host reach DNS, registry, monitoring, backup storage, and NTP?
- **Service DNS**: does the API call Redis using **cache:6379** inside the Compose network?
- **Port conflicts**: are port 80/443 or the gateway port already bound by another process?
- **TLS**: who manages certificates, trust chains, and renewal?
- **Firewall**: are cloud security groups and host firewalls configured with the right rules?

~~~bash
ip address
ip route
ss -lnt
getent hosts registry-1.docker.io
~~~

Not all minimal Linux distributions include these tools; use equivalent distro tools where needed.

**Do not publish Redis 6379 or PostgreSQL 5432 to the Internet just so the app can connect.** Services on the same Compose network can call each other via DNS and internal ports without host **ports**.

### 6. Docker CLI, Engine, Compose v2, and Context

| Component | Command | Proves |
|---|---|---|
| Docker CLI | docker --version | Client binary exists |
| Docker Engine | docker version; docker info | Can communicate with the Server |
| Compose plugin v2 | docker compose version | Compose-capable plugin exists |
| Docker context | docker context show/ls | Selected daemon endpoint |
| Buildx if needed | docker buildx version | Specialized build capability exists |
| Image store | docker image ls | Local images on current daemon |

~~~bash
docker --version
docker version
docker compose version
docker info
docker context show
docker context ls
~~~

**docker --version succeeding does not mean the Engine is running.** When encountering **Cannot connect to the Docker daemon**, check the service, endpoint, context, DOCKER_HOST, permissions, and remote daemon networking.

Examples in this lesson use the **docker compose** plugin (with a space) and do not assume the legacy **docker-compose** binary has the same version or features.

### 7. Installing the Runtime from Managed Sources

Standard procedure for a new host:

1. Verify distro/release/CPU and conflicting legacy packages.
2. Use the official Docker Engine repository or an approved internal package source with proper signing keys.
3. Install compatible Engine, CLI, and Compose v2 plugin versions.
4. Record versions and a security update plan.
5. Enable/verify the daemon via OS mechanisms and verify storage/networking.
6. Grant Docker access only to authorized deploy identities.
7. Run preflight checks / start a test workload before deploying business images.

On Linux with systemd and **packaged rootful Docker**:

~~~bash
sudo systemctl status docker
sudo systemctl enable --now docker
docker version
docker compose version
~~~

If using a **rootless daemon**, work with user-level services/sockets and specific networking rules. Do not switch a rootless machine to rootful simply because **sudo systemctl status docker** does not reflect the user daemon.

Do not upgrade Engine/Compose mid-application release without compatibility testing, a maintenance window, and a rollback plan.

### 8. Docker Context: Deploying to the Wrong Host Is More Dangerous Than a Syntax Error

A laptop may have local, staging, and production contexts. Check right before any runtime-changing command:

~~~bash
docker context ls
docker context show
docker info --format '{{.Name}}'
~~~

Example deployment record to verify against real data:

~~~text
Environment: staging
Expected host: staging-vm-01
Expected context: staging-remote
Project name: shop-staging
Compose files: compose.yaml + compose.staging.yaml
Release image digest: sha256:<actual-digest>
~~~

The names above are illustrative only. **A context name is not proof it points to the intended host**; verify the endpoint and host identity. With a remote Docker context, a **docker compose down** command can affect a daemon on another machine, so verify **host/context/project/file set** together.

### 9. SSH Access, OS Permissions, and Docker Permissions Are Three Separate Layers

Someone may be able to SSH onto a host without having Docker daemon privileges. Someone with Docker daemon privileges should also not automatically be allowed to pull every registry repository or access every application secret.

| Identity | Need | Should Not Be Granted by Default |
|---|---|---|
| Developer | Build/test on personal machine | Production daemon access |
| CI build identity | Build, test, scan, push images to approved repo | Production host runtime access |
| Deploy identity | SSH/TLS to host, pull images, operate approved project | Registry push tokens and unnecessary app secrets |
| App container | Call API, database, and cache per function | Docker socket, deploy SSH keys, registry admin tokens |
| Backup identity | Backup/restore per retention and policy | Full Docker daemon access if unnecessary |
| Auditor | Inspect release records/configs/logs | Unrelated infrastructure modification privileges |

**The project name -p does not create an authorization boundary on the Docker daemon.** Multiple Compose projects sharing a rootful daemon remain within the control scope of anyone with Docker API access.

### 10. docker Group and Docker Socket Privileges Are Highly Sensitive

On standard rootful Linux Docker, the Docker CLI talks to the Engine over a Unix socket, typically **/var/run/docker.sock**. A user in the **docker** group can be granted permission to send requests to the daemon. The daemon usually holds extensive privileges on the host, so membership in the docker group is widely treated as nearly equivalent to **host administrative access**.

Check on rootful Linux:

~~~bash
id
groups
ls -l /var/run/docker.sock
docker context show
~~~

**Do not apply the following permission workaround:**

~~~bash
# DANGEROUS: DO NOT RUN
sudo chmod 666 /var/run/docker.sock
~~~

This can expose the daemon to every local user. Adding a user to the docker group must also be approved as an infrastructure privilege decision, **not treated as a harmless trick to clear Permission denied**.

**Do not mount the Docker socket into an app container**, even with the **:ro** suffix. A read-only filesystem mount **does not turn the Docker Engine API into a read-only API**; if a process can connect to the endpoint, actual permissions depend on API/daemon authorization.

### 11. Comparing Rootful, Rootless, and Remote Daemons

**Rootful Engine** runs the daemon with elevated privileges on the host. Anyone authorized to send requests to the daemon can typically manipulate containers, images, networks, and volumes on that host.

**Rootless Engine** runs the daemon in a user context. It can reduce the scope of privileges over many host resources, though anyone controlling the rootless daemon can still manipulate workloads/volumes managed by that daemon. User systemd, sockets, storage, and networking/cgroups must be prepared per platform.

**Docker Desktop** typically runs inside a Linux VM. Effects on the desktop OS depend on filesystem sharing and VM permissions, and do not behave identically to a native Linux host by default.

**Remote Docker context** can use SSH/TLS endpoints. Not seeing a local Docker socket **does not prove the CLI is not controlling a privileged daemon** on another machine.

Do not reflexively run **sudo docker compose** when encountering errors: sudo can change **HOME, registry credentials, Docker context**, or the selected daemon. Resolve permissions via the authorized identity and actual endpoint.

### 12. Preparing SSH and Deploy Identities

A trustworthy deploy host needs:

1. A dedicated deploy account, strong authentication, and host key verification.
2. Documented OS/daemon permissions; separating system administrators from untrusted build jobs.
3. Least-privilege registry **pull** access scoped to the repository.
4. Application secrets delivered via a separate mechanism, not bundled with the deploy SSH key.
5. Logging/auditing of who deployed which release, to which host, and when.
6. Procedures to rotate/revoke keys/tokens if an identity is compromised.
7. Build verification and an approval gate before operators are permitted to change production.

Do not disable **StrictHostKeyChecking** just for SSH convenience. If CI runs external pull request code on a **self-hosted runner shared with the deploy host**, risk rises sharply when the runner has full Docker Engine access.

### 13. The Registry Supplies Images, Not Runtime Guarantees

Typical deployment pipeline:

~~~mermaid
flowchart LR
    S["Source code"] --> CI["CI: test/build/scan"]
    CI --> I["Image + tag/digest"]
    I --> R["Registry"]
    R -->|"deploy pull"| D["Docker Engine"]
    D --> C["Compose up -d --no-build"]
    C --> H["Health/smoke + release record"]
~~~

**CI build/test/push** is usually separated from **deploy host pull/run**. Production hosts do not need a source checkout, compilers, or registry push tokens just to run the application. Registry artifacts must still meet testing, code review, scanning, and SBOM/signature/provenance requirements per policy.

An image may exist in the registry yet **lack the host's CPU architecture**, crash at startup, or expect an unmigrated database schema. Thus **docker pull succeeding does not mean deploy succeeded**.

### 14. Tags, Digests, and Rollback Capability

Illustrative references:

~~~text
registry.example.org/team/api:1.4.2
registry.example.org/team/api:2026-11-30-abc123
registry.example.org/team/api@sha256:<actual-digest>
~~~

These are placeholders, **not real images**. In practice, record the registry repository, version, commit, published digest, and test results.

| Image Reference | Benefit | Risk |
|---|---|---|
| **latest** | Easy to type | Unidentifiable release, easily changed silently |
| **Version tag** | Easy to operate | Can be overwritten if registry does not lock tags |
| **Commit SHA tag** | Links artifact to source | Still needs tag immutability / digest evidence |
| **sha256 digest** | Bound to a specific image manifest | Requires managing manifests, multi-platform, and retention |

**Reliable rollback requires both the old image and compatible data/schema.** Reverting an image digest to a prior version does not automatically roll back committed database migrations.

### 15. Secure Private Registry Authentication

Public images like **python:3.12-slim**, **redis:7-alpine**, and **nginx:stable-alpine** can be pulled subject to registry permissions and rate limits. To pull private images, the deploy host needs appropriately scoped credentials.

Example POSIX shell syntax, **only when variables are supplied over a secure channel**:

~~~bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin
~~~

- **REGISTRY_HOST** is the actual registry hostname/endpoint.
- **REGISTRY_USER** is the deploy identity; **REGISTRY_TOKEN** should have pull-only access to the target repository.
- **--password-stdin** avoids putting the token in CLI password arguments; it does not eliminate all exposure from process environments/logs.
- Docker may store credentials via a credential helper or **~/.docker/config.json**. Without a helper, auth data may merely be encoded rather than securely encrypted like a secret vault.
- Logging in under **sudo** vs. the current user can use two different credential stores.
- Never commit tokens into YAML, .env, Dockerfiles, or shell scripts in Git; use a secret store with proper rotation and expiration.

If you encounter **unauthorized**, check identity/token/RBAC and repository path. If you encounter **x509**, check CA chain, registry hostname, and TLS trust. **Do not make a private repository public or disable TLS verification as a default fix.**

### 16. Verifying Pull Capability and Platform

Once you have a real image and registry credentials:

~~~bash
APP_IMAGE="registry.example.org/team/api:2026-11-30-abc123"

docker pull "$APP_IMAGE"
docker image inspect "$APP_IMAGE" \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}'
docker image inspect "$APP_IMAGE" \
  --format '{{json .RepoDigests}}'
~~~

The image reference above is an **example** and cannot be pulled if the registry/repository does not exist. For locally built images not yet pushed, **RepoDigests** may differ from images pulled from a registry.

Preflight checks must verify:

- DNS/TLS/network connectivity to the registry.
- Pull permissions of the deploy identity and token validity.
- Image tag/digest matches the approved release.
- Manifest supports **linux/amd64**, **linux/arm64**, or the host's platform.
- Disk space exists to download the new image and retain rollback images.
- Registry retention keeps older releases long enough.
- Artifact trust/scanning and image origin comply with policy.

Do not default to solving platform mismatches with **platform: linux/amd64** on every ARM host: emulation has limitations and does not replace building architecture-native images.

### 17. Interpolation Variables Are Not Secret Storage

A Compose service may use:

~~~yaml
services:
  api:
    image: "${APP_IMAGE:-single-host-demo-api:dev}"
    environment:
      APP_RELEASE: "${APP_RELEASE:-local}"
~~~

**APP_IMAGE** is the release artifact reference; **APP_RELEASE** is non-secret metadata. When unset, the lab falls back to the local image tagged **single-host-demo-api:dev**.

An **.env** file might contain:

~~~dotenv
APP_IMAGE=registry.example.org/team/api:1.4.2
APP_RELEASE=1.4.2
~~~

Do not place registry tokens, DB passwords, or SSH private keys here. **.env used for Compose interpolation** is distinct from **services.api.env_file** injecting variables into a container; neither is a secret vault. On a deploy host, require the release image to be specified explicitly to avoid accidentally falling back to the lab tag:

~~~bash
: "${APP_IMAGE:?Approved APP_IMAGE is required}"
docker compose -f compose.yaml config --images
~~~

This command uses POSIX shell syntax and must run with real release metadata. It blocks deployments missing APP_IMAGE, though it does not replace policies checking image origin registry and digest.

### 18. Lab: Single Host with Python API, Redis, and Nginx

The lab consists of three services:

| Service | Image and Role | Access | Data |
|---|---|---|---|
| **cache** | Redis 7 Alpine, responds to PING | Internal network only, **does not publish 6379** | Named volume **cache_data** |
| **api** | Python HTTP app; locally built or from registry | **api:8000** only on Compose network | No business data stored in container |
| **gateway** | Nginx, forwards HTTP to API | Host loopback **127.0.0.1:8087** | Mounts Nginx config read-only |

This lesson intentionally uses public images and a small Python app without authentication so you can test the runtime without needing a real private registry. **Do not expose this demo gateway to the Internet**; production services require TLS/auth and appropriate network policies.

Structure:

~~~text
single-host-delivery-lab/
├── compose.yaml
├── compose.build.yaml
├── api/
│   ├── app.py
│   ├── Dockerfile
│   └── .dockerignore
└── nginx/
    └── default.conf
~~~

Run all lab commands below from **single-host-delivery-lab**. Use project name **singlehost-lab** to reduce the risk of affecting other projects.

### 19. Create a Python API That Calls Real Redis

Create **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))
APP_RELEASE = os.environ.get("APP_RELEASE", "local")


def redis_ping():
    try:
        with socket.create_connection(
            (CACHE_HOST, CACHE_PORT), timeout=2
        ) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            return conn.recv(64).startswith(b"+PONG\r\n")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        ready = redis_ping()

        if self.path == "/health":
            payload = {"status": "ok" if ready else "not_ready"}
        else:
            payload = {
                "service": "single-host-api",
                "release": APP_RELEASE,
                "cache_host": CACHE_HOST,
                "redis_ok": ready,
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200 if ready else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Analysis:**

- The API listens on **0.0.0.0:8000 inside the container**; if it bound only to 127.0.0.1, the gateway in another container could not call it.
- The API accesses Redis at **cache:6379**, the internal service DNS provided by Docker Compose.
- **/health** returns HTTP 200 on PONG and 503 if Redis fails; this is a useful readiness probe, though it does not test all business logic.
- **/** returns non-secret release metadata so operators know which configuration the app is using.
- Redis PING uses a small Python socket client. Production systems should use a Redis library supporting authentication/TLS, pooling, retries, and reconnects as appropriate.

### 20. Dockerfile: Running the Application as Non-Root

Create **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 \
       --create-home --shell /usr/sbin/nologin appuser

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

**USER 10001:10001** reduces process privileges inside the API container. **EXPOSE 8000** documents the container port and **does not publish 8000 to the host**. Running as non-root does not make an image inherently completely secure: runtime isolation, packages, dependencies, networks, and secrets still need management.

Create **api/.dockerignore**:

~~~text
.git/
.env
.env.*
secrets/
backups/
__pycache__/
*.pyc
.venv/
*.log
~~~

Because the API build context is **./api**, **api/.dockerignore** prevents matching files in that context from entering the build. If you later change the context to the repository root, adjust the ignore file at the new context root. **Do not assume .gitignore protects the build context from secrets.**

### 21. Configure the Nginx Gateway Using Docker DNS

Create **nginx/default.conf**:

~~~nginx
server {
    listen 80;
    server_name _;

    resolver 127.0.0.11 valid=5s ipv6=off;

    location / {
        set $api_upstream api;
        proxy_pass http://$api_upstream:8000;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;
    }
}
~~~

Nginx listens on **port 80 inside the gateway container** and proxies to **api:8000** on the Docker network. Docker DNS in Compose-created networks typically runs at **127.0.0.11**. The **$api_upstream** variable forces Nginx to resolve the name via the resolver at runtime, avoiding holding onto a stale backend IP after recreation.

This is only a loopback HTTP demo, **without TLS, authentication, rate limiting, or production health-aware load balancing**. A single gateway is also a single point of failure.

### 22. Create the Three-Service compose.yaml

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    restart: unless-stopped

  api:
    image: "${APP_IMAGE:-single-host-demo-api:dev}"
    environment:
      APP_RELEASE: "${APP_RELEASE:-local}"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    restart: unless-stopped

  gateway:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8087:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      api:
        condition: service_healthy
    restart: unless-stopped

volumes:
  cache_data:
~~~

**Configuration explanation:**

| Property | Meaning |
|---|---|
| **cache.image** | Redis pulled from public registry |
| **cache_data** | Named volume preserves Redis data across recreates |
| **api.image** | Local image for the lab; real registry image when APP_IMAGE is set |
| **depends_on service_healthy** | Waits for cache readiness before API, API readiness before gateway at startup |
| **api.read_only, tmpfs, cap_drop** | Reduces write permissions and capabilities; app does not need root |
| **gateway.ports** | Only the gateway exposes a port on host loopback |
| **Redis/API not published** | Backends communicate only over the Compose network |
| **No docker.sock mount** | Workloads are not granted Docker API access |
| **restart: unless-stopped** | Docker manages some process/daemon restarts, does not auto-restart solely for unhealthy |

**Note:** Healthchecks measure each container individually; **restart policies do not treat an unhealthy check as a mandatory restart trigger**. **Named volume persistence is also not a backup**: a separate data protection plan is required.

### 23. compose.build.yaml Used Only for Local Builds

Create **compose.build.yaml**:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

This file **only adds build config** when explicitly specified. The lab workflow has two phases: **build image** using base + build override, then **run image** using base alone.

In production, CI typically builds, tests, scans, and pushes the image. The deploy host only **pulls the approved image** and runs the base file. Do not build images on a production host from changing source code at deployment time.

### 24. Preflight Compose, Context, and Image References

Run from the lab directory:

~~~bash
id
docker context show
docker version
docker compose version

docker compose -p singlehost-lab \
  -f compose.yaml -f compose.build.yaml config --quiet

docker compose -p singlehost-lab \
  -f compose.yaml config --services

docker compose -p singlehost-lab \
  -f compose.yaml config --images
~~~

**Expected:** base has three services **cache**, **api**, **gateway**; the API image defaults to **single-host-demo-api:dev** if APP_IMAGE is unset. **config --quiet** only validates the model; it does not confirm the daemon has pull/build rights or that the app will become healthy.

If your shell or a **.env** file in the workspace already defines APP_IMAGE, it can alter the image used. Always **inspect config --images** before building/starting to avoid accidentally referencing a production registry image in the lab.

### 25. Build the Local Image and Inspect Metadata

Use the build override file:

~~~bash
docker compose -p singlehost-lab \
  -f compose.yaml -f compose.build.yaml build api
~~~

Expect the local image **single-host-demo-api:dev** to be created. Inspect:

~~~bash
docker image inspect single-host-demo-api:dev \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}'

docker image inspect single-host-demo-api:dev \
  --format '{{.Config.User}}'
~~~

The **Config.User** field should be **10001:10001**. This is image metadata and does not replace checking runtime mounts, data permissions, or OS policies.

If the build fails, distinguish between Docker daemon permissions, low storage, registry pull issues, platform mismatches, and Dockerfile errors. Do not default to running sudo or relaxing socket permissions to bypass errors.

### 26. Run Base Image Without Rebuilding at Runtime

Once the local API image exists:

~~~bash
docker compose -p singlehost-lab \
  -f compose.yaml up -d --no-build

docker compose -p singlehost-lab \
  -f compose.yaml ps -a

docker compose -p singlehost-lab \
  -f compose.yaml logs --tail=80 cache api gateway
~~~

Public Redis/Nginx images may be pulled on the first run. Expected sequence:

1. Compose creates the network and **cache_data** volume.
2. Redis starts and passes the **redis-cli ping** healthcheck.
3. Once cache is healthy, Compose creates the API.
4. API pings Redis and responds to /health with HTTP 200.
5. Once API is healthy, Compose creates the Nginx gateway.
6. Gateway listens on host loopback **127.0.0.1:8087**.

**Wait for probes to complete rather than merely checking running status.** If cache or API fails to become healthy, read logs, healthchecks, and actual dependencies. On lab hosts without internet access to pull public images, pre-stage images in an approved cache/registry mirror.

### 27. Smoke Test host → gateway → API → Redis

On the **same host running the Docker daemon for the stack**:

~~~bash
curl -i http://127.0.0.1:8087/health
curl -i http://127.0.0.1:8087/
~~~

Example response:

~~~json
{
  "service": "single-host-api",
  "release": "local",
  "cache_host": "cache",
  "redis_ok": true
}
~~~

Expected HTTP status is **200** when API/Redis are operational. The smoke test confirms the **gateway → API → Redis PING** path, though it does not test business operations that write data or backups.

Check Redis inside its container:

~~~bash
docker compose -p singlehost-lab -f compose.yaml \
  exec cache redis-cli ping
~~~

Expect **PONG**. Check health from within the API container itself:

~~~bash
docker compose -p singlehost-lab -f compose.yaml \
  exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status)"
~~~

Expect **200**.

**127.0.0.1 inside the API container is the container's loopback**, distinct from **the host's 127.0.0.1**. The name **cache** inside the API is a Docker DNS service name, which will not necessarily resolve from the host terminal.

### 28. Why Is Host Loopback Not Directly Reachable from Another Laptop?

The mapping:

~~~yaml
ports:
  - "127.0.0.1:8087:80"
~~~

opens the port only on the **Docker host's** loopback. If the stack runs on a remote VM, **http://127.0.0.1:8087** on your laptop points to your laptop, not the VM.

If policy permits, use SSH local port forwarding to inspect:

~~~bash
ssh -L 8087:127.0.0.1:8087 deployer@your-host.example
~~~

Replace the account and hostname, verify the SSH host key, and ensure local port 8087 is free. While the SSH session is active, your laptop can reach **http://127.0.0.1:8087/** through the tunnel.

**Do not change gateway to 0.0.0.0:8087 just to debug** when the demo service lacks HTTPS/auth. When serving public traffic, configure TLS ingress, firewall, application auth, and proxy hardening per real architecture.

### 29. From Local Lab to Registry Deployment

The official workflow on a deploy host should be:

~~~text
CI checkout source
  → test/build/scan image
  → push image and record digest
  → release approval
  → deploy identity verifies host/context
  → docker login/pull approved image
  → docker compose up -d --no-build
  → health/smoke, logs, and release record
~~~

Illustrative CI commands **that will not run without a real registry**:

~~~bash
APP_IMAGE="registry.example.org/team/single-host-api:1.0.0-abc123"

docker build -t "$APP_IMAGE" ./api
docker push "$APP_IMAGE"

docker image inspect "$APP_IMAGE" --format '{{json .RepoDigests}}'
~~~

Production CI needs testing and scanning before pushing, credentials restricted to pushing to the target repository, and signing/provenance workflows if required by the organization.

**Do not treat docker push succeeding as proof the image runs properly or that database rollback is possible.** Artifacts must be tested and retention-managed.

### 30. Pull/Up Commands on the Deploy Host

Once a real registry image is published, APP_IMAGE is verified, and the operator is logged into the right registry, the deploy pattern is:

~~~bash
: "${APP_IMAGE:?Approved APP_IMAGE is required}"

docker compose -p shop-staging -f compose.yaml config --quiet
docker compose -p shop-staging -f compose.yaml config --images

docker compose -p shop-staging -f compose.yaml pull

docker compose -p shop-staging -f compose.yaml up -d --no-build

docker compose -p shop-staging -f compose.yaml ps -a
docker compose -p shop-staging -f compose.yaml logs --tail=80 api gateway
~~~

**shop-staging** is merely an example project name. For production, prepare separate environment configurations for TLS, ports, volumes, secrets, and backups; **do not use the loopback HTTP gateway as-is for public ingress**.

**docker compose pull** attempts to fetch image references specified in the model. If the API image uses the local-only tag **single-host-demo-api:dev**, pulling from a registry will fail; that is why deployment requires setting APP_IMAGE to a real registry image.

**up -d --no-build** applies the model and can recreate containers when image/config changes. The command does not automatically prove the application version changed: verify the image ID, release metadata, and health/smoke tests afterward.

### 31. Verify Which Image the Container Actually Uses

Get the API container ID:

~~~bash
docker compose -p singlehost-lab -f compose.yaml ps -q api
~~~

Replace **CONTAINER_ID** with the actual value:

~~~bash
docker inspect --format '{{.Image}}' CONTAINER_ID
docker inspect --format '{{.Config.Image}}' CONTAINER_ID
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
~~~

- **.Config.Image** is the image reference specified when the container was created.
- **.Image** is the specific image ID used by the container.
- **RepoDigests** of registry images and release records help trace artifacts when tags are mutable.
- **Health.Status** indicates whether the probe passed, not that every business function works correctly.

Do not rely solely on a tag string as proof of running bytes if the registry permits overwriting tags. For strict audits, record the digest, source commit, image labels, and deployment timestamp.

### 32. Restarting After Reboot and Restart Policy Limits

A single-host deployment needs to know what happens if the host/daemon restarts.

On a Linux host using systemd and rootful Docker, inspect:

~~~bash
sudo systemctl is-enabled docker
sudo systemctl is-active docker
~~~

The Docker service must be managed according to host policy. In the lab, **restart: unless-stopped** allows the Engine to restart containers in some process/daemon scenarios, though **containers stopped manually may not restart automatically** as an operator might expect.

**Healthchecks differ from restart policies:** The API container can remain running yet unhealthy if Redis PING fails. A failing healthcheck **does not automatically make Docker restart the container** while PID 1 stays alive. Logging, alerts, timeouts/retries, and dependency-handling strategies beyond Compose's initial startup are required.

In rootless environments, the daemon and autostart may depend on user-level systemd/linger; check the service and login policies of the daemon's account. **Do not reboot a production host to test restart policies** without a maintenance plan and backups.

### 33. Does a Registry Outage Stop Running Applications?

**Not necessarily.** Containers already started from images in the Docker image store can keep running if the registry becomes unreachable, provided the host and dependencies keep functioning.

| Scenario | Typical Impact |
|---|---|
| Registry down, containers already running | Can continue serving |
| Pulling a new release | Fails if artifact cannot be reached |
| Recreating with an image still in local cache | Can succeed depending on pull/config policy |
| Recreating with an image not yet on the host | Cannot proceed without pulling |
| Rolling back to an older digest | Requires old image in local store or registry |
| Host loses disk/data-root | Local images may be lost; requires external recovery |

Do not set **pull_policy: always** across every stack without understanding registry availability, release immutability, and deployment timing. Reliable deployments verify **which images are available before shifting traffic**, maintain retention, and keep a rollback path.

### 34. A Single Host Does Not Automatically Provide High Availability

The gateway, API, cache, and Docker volumes in the lab all reside in a single Docker environment. If the host loses power, suffers disk corruption, or hits an OS or VM network failure, **every replica/container on that host can fail together**.

**restart: unless-stopped** does not help when the host dies completely. **docker compose up --scale api=3** increases container count but does not create failover across hosts. A single Nginx gateway can also become a single point of failure.

For systems requiring strict RTO/RPO or high availability:

- Rehearsed backups/restores and off-host backup storage are needed.
- Database replication, failover, or an appropriate multi-host orchestration platform may be needed.
- Ingress and DNS failover, TLS, health checking, and connection draining are needed.
- Canonical data sources, access control, and shared-state consistency must be defined.
- Actual recovery times must be measured, not inferred from merely having Docker images.

**Compose on a single host remains appropriate** for many small systems or dev/test environments if the risk profile is accepted and proper operations/backups are in place.

### 35. Port Configuration When Moving from Lab to Serving Users

The lab publishes:

~~~yaml
ports:
  - "127.0.0.1:8087:80"
~~~

This restricts the listener to the **Docker host's** IPv4 loopback rather than opening port 8087 on all network interfaces.

When a real system needs to serve the Internet:

1. Configure hostname/domain and DNS.
2. Use an ingress/reverse proxy with TLS HTTPS and certificate rotation.
3. Open only required ports (typically 443) in firewalls and security groups.
4. Never publish Redis/PostgreSQL or internal APIs directly to the Internet.
5. Enforce authentication, authorization, and trusted proxy header policies.
6. Configure request limits, timeouts, access logs, monitoring, and alerts.
7. Consider TLS termination and WAF/rate limiting per threat model.
8. Run smoke tests from real user entry points after deployment.

**Do not change loopback to 0.0.0.0 just for a quick test from your laptop** if the demo endpoint lacks TLS/auth. For remote host debugging, prefer approved paths like SSH tunnels or VPNs.

### 36. Project Names, File Sets, and Release Paths

One host may run multiple Compose projects, such as staging and prod. Use stable directories and release metadata:

~~~text
/opt/apps/shop-staging/
  compose.yaml
  release.env

/opt/apps/shop-prod/
  compose.yaml
  release.env
~~~

**release.env should only contain versions/image references and non-secret metadata.** App secrets belong in a secret manager or separate secured files. The project name and file set must be documented in runbooks and used consistently:

~~~bash
docker compose -p shop-staging -f compose.yaml config --quiet
docker compose -p shop-staging -f compose.yaml config --services
~~~

Two differently named projects **can still collide on host ports** or share fixed-name external volumes/bind mounts. Avoid hard-coding **container_name** and unnecessary external resources; do not treat **-p** as network security isolation or an authorization boundary.

### 37. Permissions for Config Files, Credentials, and Volumes

| Asset | Who Needs Access? | Notes |
|---|---|---|
| Compose YAML and release metadata | Approved deploy operator/CI | Do not put registry tokens/DB passwords inside |
| Nginx config | Gateway needs read access | Read-only bind mount if writing is unnecessary |
| Registry credentials | Docker deploy identity | Protect credential helper / config file |
| Application secrets | Only granted services | Rotate and avoid printing in logs |
| Database/cache named volumes | Runtime process per required UID/GID | Do not chmod 777 or delete to fix errors |
| Backup repository | Backup/restore identity, separate rights | Encryption, retention, and restore drills |
| Docker socket/daemon | Truly authorized operators | Never mount into applications |
| SSH keys | Appropriate deploy identity/CI | Never COPY into images or app containers |

A **read-only bind mount** restricts writes through the mount, but **does not protect confidentiality if the process can still read the file**. A non-root user limits permissions inside the container, which does not mean host-level Docker Engine permissions are restricted.

When a volume mount fails writes due to UID/GID, inspect ownership and the container user, fixing the target properly. **Never run chmod -R 777 on valuable data** just to bypass Permission denied.

### 38. Registry Tokens Differ from Application Secrets

**Registry credentials** are used by the Docker CLI/daemon when pulling images. **Application secrets** are used by processes inside containers to connect to databases, cloud APIs, or other services. These two types have different lifecycles, scopes, and storage locations.

Illustrative Compose secrets example:

~~~yaml
secrets:
  app_password:
    file: ./secrets/app_password.txt

services:
  app:
    image: example/app:reviewed
    secrets:
      - app_password
~~~

**This is an illustrative config**, not a pullable image to run the lab. File-backed secrets in local Compose still store the source file on the host; Compose does not encrypt that file itself. Grant secrets only to services that need them, keeping in mind a compromised image/process can still read secrets granted to it.

**Do not mount ~/.docker/config.json, deploy SSH keys, or the Docker socket into the API** just because the host needs to pull images. Applications do not need infrastructure administrative privileges to serve HTTP requests.

### 39. Backups and Persistent Data Before Making Changes

In the lab, Redis uses:

~~~yaml
volumes:
  cache_data:
~~~

When running **docker compose down** or recreating containers without deleting volumes, Redis data can persist. However, **volume persistence is not a backup**; bad updates, API data deletions, corruption, disk/host failure, or accidental volume deletion still cause data loss.

Before migrations or database upgrades:

1. Record schema/app versions and the state of data requiring protection.
2. Create a **pre-change recovery point** using appropriate DB tools.
3. Store backups in storage outside the host's failure domain for critical data.
4. Verify checksums, access controls, encryption, and retention.
5. **Test a restore** into an isolated environment/volume and verify schema/data.
6. Determine RPO/RTO, write-pause windows, and impact on post-backup transactions.
7. Only then execute approved migrations and monitor results.

**Do not run docker compose down -v** to fix an unhealthy API, port conflict, or permission error. That command can delete the project's named volumes. Rolling back an image also **does not automatically roll back schema/data** if migrations have committed.

### 40. Staged Go/No-Go Runbook

~~~text
A. Verify target
   - Host identity, Docker context, operator, Compose project

B. Verify capacity
   - OS/arch, CPU/RAM/disk, ports, DNS, time, firewall

C. Verify runtime
   - Docker daemon, Compose v2, storage/network drivers, permissions

D. Verify artifact
   - Registry source, image tag/digest, credentials, platform, trust

E. Verify configuration
   - File set, env interpolation, secrets, network, ports, volumes

F. Protect data
   - Backup ID, restore drill, schema compatibility, rollback target

G. Deploy
   - docker compose pull; docker compose up -d --no-build

H. Validate
   - ps/health/logs, API smoke, image identity, monitoring

I. Observe and record
   - Time UTC, operator, image digest, result, rollback window
~~~

**No-go** if the host lacks disk space, Docker context is unverified, image platform mismatches, registry credentials are missing, schema migration lacks a recovery point, or public endpoint security is unready.

Not every decision needs to be automated into a single shell script. Data/production changes often require approval and coordination across application, SRE, security, and database owners.

### 41. Changing Images or Updating Configurations

A reliable API update requires:

1. Selecting an approved image digest with known app version/commit.
2. Ensuring the registry still retains the old image for rollback.
3. Evaluating migration/backup/schema compatibility.
4. Checking APP_IMAGE in shell/release metadata files and **config --images**.
5. Pulling the image and running `up -d --no-build` with the exact project/context.
6. Verifying the new container runs the expected image ID and release metadata.
7. Checking health/smoke tests and observing errors/latency for a meaningful interval.
8. Recording the release record, rollback decision, and any incidents.

**docker compose restart** only restarts existing containers; it **is not a reliable way to apply image/environment/port/mount changes in the Compose model**. When images or configs change, **docker compose up -d** is generally needed so Compose recreates the right services.

**Rolling back an app image does not roll back the DB.** If the new schema is incompatible with the old image, reverting the image can make errors worse. For migrations, use expand/contract strategies or verified data recovery.

### 42. Layer-by-Layer Troubleshooting

| Symptom | Possibility | Verification/Action |
|---|---|---|
| docker --version runs, docker info fails | Daemon stopped, wrong context/socket/endpoint | systemd/user service, context, permissions |
| **permission denied** on Docker socket | Identity lacks Docker privileges | Verify policy; do not chmod 666 |
| **docker compose: command not found** | Compose v2 plugin missing/misinstalled | Install correct plugin for distro and version |
| Wrong Docker host | Wrong context or DOCKER_HOST | Check context show/ls and daemon host identity |
| **no space left on device** | Data-root or filesystem full | df -h/df -i/docker system df, controlled cleanup |
| **unauthorized/denied** on pull | Wrong credentials/RBAC/registry repo | Check deploy identity, token scope, path |
| **manifest unknown** | Tag/digest does not exist or was deleted | Release record, registry retention |
| **no matching manifest for platform** | Image built for wrong host architecture | OS/arch and multi-platform manifest |
| TLS **x509** error | Mismatched CA/hostname/TLS proxy | Check trust chain; do not disable TLS |
| Registry timeout | DNS/firewall/network/proxy | Check connectivity layer by layer |
| Compose config invalid | File set/version/schema error | config --quiet and plugin version |
| APP_IMAGE points to local image by mistake | Wrong env variable / .env interpolation | config --images and release env |
| Port 8087 occupied | Another host service/project holds binding | ss -lnt, ps -a, intentionally change mapping |
| Redis healthy, API unhealthy | App/network/Redis DNS/timeout | logs api/cache, healthcheck, exec |
| Gateway returns 502/504 | API not ready, resolver or proxy timeout | logs gateway/api, nginx config, DNS |
| Data persists across down/up | Named volume preserved | Expected behavior, not a failed deploy |
| Down -v caused data loss | Project volumes deleted | Needs backup/restore; do not use for routine cleanup |
| Non-root user volume write error | UID/GID/mount ownership mismatch | Fix permissions on exact volume, no broad chmod |
| Health unhealthy while container running | Health does not auto-trigger restart | Diagnose dependency/process and monitoring |
| Reverted image, app still errors | Incompatible schema/data | Recovery point and app/data migration strategy |

**Diagnostic flow:** Select right context → check permissions/daemon → check config/images → check pull output → check ps/health/logs → test network connectivity → verify data and release ID. Avoid jumping straight to sudo, prune, or down -v.

### 43. When a Deployment Fails Mid-Way

Compose may have created some containers before another service errored. For example, cache starts successfully, but pulling the private API image fails authorization. **Do not assume everything rolled back**; check **docker compose ps -a** and existing images/volumes.

Recommended actions:

1. Preserve error messages, UTC timestamp, image reference, and Docker context.
2. Identify which containers were created and which services are not ready.
3. Check data/backups before recreating or removing resources.
4. If registry auth failed, fix credentials/permissions rather than making the registry public.
5. If image/config is incompatible, select an approved, schema-compatible prior image.
6. Re-run **pull/up** after resolving the issue, then check health/smoke.
7. Document the incident so it does not repeat in future releases.

**Do not resolve errors by deleting source_data/database volumes** without knowing exact consequences. Docker host or registry failures are never reasons to destroy business data.

### 44. Logs, Metrics, and Observability

Use the exact lab project:

~~~bash
docker compose -p singlehost-lab -f compose.yaml ps -a
docker compose -p singlehost-lab -f compose.yaml logs --tail=100
docker compose -p singlehost-lab -f compose.yaml logs --tail=100 api
docker compose -p singlehost-lab -f compose.yaml top
docker stats --no-stream
~~~

To inspect detailed health, get the ID:

~~~bash
docker compose -p singlehost-lab -f compose.yaml ps -q api
~~~

Then substitute the real ID for **CONTAINER_ID**:

~~~bash
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
docker inspect --format '{{json .State.Health.Log}}' CONTAINER_ID
~~~

**Do not share raw production logs, inspect outputs, or configs on public channels** if they contain credentials, network details, or sensitive data. Implement log rotation, disk/CPU/RAM monitoring, health/latency/error alerts, restart counts, backup success tracking, and event trails.

### 45. Applied Exercises

**Exercise 1 — Docker CLI and daemon.** Docker CLI is present, but docker info fails to reach the Server. List at least four causes along with a check sequence that avoids unnecessary privilege escalation.

**Exercise 2 — Wrong host.** An operator has local, staging, and production contexts. Why is running compose down without checking context dangerous? List three mandatory items to verify.

**Exercise 3 — Capacity.** A host has 400 MiB of disk left, the new image is 800 MiB, and the Redis volume is growing rapidly. Should you deploy? How do you inspect data-root, logs, rollback images, and backups?

**Exercise 4 — Platform.** The host is ARM64, while the image only has linux/amd64. Explain how to inspect the manifest and propose CI publishing the right platform instead of indiscriminately enabling emulation.

**Exercise 5 — Docker group.** Why is granting docker group access on a rootful host not a "run apps only" permission? Why is chmod 666 docker.sock the wrong fix?

**Exercise 6 — Private registry.** The build identity needs push rights and the deploy identity only needs pull rights. Design token scopes and list places where tokens must never be stored.

**Exercise 7 — Tag vs. digest.** Distinguish latest, semantic versions, commit SHA tags, and SHA-256 digests. Why can a tag change bytes and affect rollback?

**Exercise 8 — Local lab.** Why do we use compose.build.yaml for the build step, yet run containers with only compose.yaml and --no-build?

**Exercise 9 — Healthcheck.** Redis is running, but redis-cli ping fails. API has depends_on service_healthy. When does Compose create the API? Why is a healthcheck not a continuous restart controller?

**Exercise 10 — Networking.** Gateway calls api:8000, API calls cache:6379, and the host calls 127.0.0.1:8087. Analyze these three distinct DNS/loopback contexts.

**Exercise 11 — SSH tunnel.** Docker runs on a remote VM and gateway binds only 127.0.0.1. Why can't your laptop access it directly via localhost? Explain a controlled tunnel.

**Exercise 12 — Volumes.** A Redis named volume preserves data across recreations. Why does it not guarantee backups or RPO/RTO? Outline a restore test procedure.

**Exercise 13 — Secrets.** The Docker host needs registry credentials to pull, while the API does not need the registry. Why should docker.sock or ~/.docker/config.json never be mounted into the API container?

**Exercise 14 — Restart/recreate.** An operator updates APP_IMAGE/APP_RELEASE, then only runs docker compose restart. Why might the app still run the old version?

**Exercise 15 — Registry outage.** The registry goes offline while the app is running. What continues working, what might fail, and why do retention/image caches matter?

**Exercise 16 — CI security.** A self-hosted runner executing untrusted pull requests is granted production Docker daemon access. Describe the blast radius and how to separate runner and deploy identities.

**Exercise 17 — Project isolation.** Staging and prod use different -p flags yet both publish host port 8087. Does a conflict occur? Why?

**Exercise 18 — Rollback.** Image v1 remains in the registry, but the DB already ran a v2 migration. Why is pulling v1 insufficient to restore the service?

**Exercise 19 — Go/no-go.** The daemon is healthy, but disk is nearly full, backups have never been restore-tested, and the image tag lacks a known digest. Write a go/no-go decision and required actions.

**Exercise 20 — Volume write permissions.** The app runs as UID 10001, the volume is owned by UID 0, and writes fail. Propose a properly scoped permission fix without opening chmod 777 across the system.

### 46. Pre-Deployment Checklist

- [ ] I verified the target host/VM, Docker context, and deploy identity.
- [ ] I know the OS/arch and confirmed the image supports the host platform.
- [ ] I checked disk/data-root, inodes, CPU/RAM, clock, and port conflicts.
- [ ] I checked DNS, registry TLS, and inbound/outbound firewalls.
- [ ] I distinguish Docker CLI, Engine/daemon, and Compose v2 plugin.
- [ ] I do not confuse CLI version output with proof the daemon is running.
- [ ] I checked context show/ls before running production commands.
- [ ] I understand the docker group and socket represent broad infrastructure privileges.
- [ ] I never chmod 666 docker.sock and never mount the socket into applications.
- [ ] I know rootful/rootless/remote daemons have different privileges and socket paths.
- [ ] I separate SSH, Docker, registry pull, registry push, and app secret permissions.
- [ ] I never run untrusted PR code with production Docker privileges.
- [ ] I verified image tag/digest, manifest platform, and artifact retention.
- [ ] I do not rely on latest as sole release proof.
- [ ] I keep registry tokens in a credential store/secret manager, never in YAML.
- [ ] I select the exact Compose file set and project name, and check config --quiet.
- [ ] I separate CI build/test/push from deploy host pull/up.
- [ ] I do not publish database/cache ports on public hosts unnecessarily.
- [ ] I have proper ingress/TLS/auth/firewall before opening Internet access.
- [ ] I verify healthchecks, depends_on, and smoke endpoints.
- [ ] I know container running does not mean application ready.
- [ ] I know named volume persistence does not replace backup/restore.
- [ ] I have a recovery point, compatible data/schema, and rollback plan.
- [ ] I do not use down -v or prune arbitrarily to fix disk/permission errors.
- [ ] I distinguish container restart from recreate when image/config changes.
- [ ] I have logs/metrics, release records, and on-call/escalation.
- [ ] I understand single-host Compose does not automatically provide multi-host HA.

### 47. Non-Destructive Lab Cleanup

Stop and remove **only the lab project**:

~~~bash
docker compose -p singlehost-lab -f compose.yaml down
~~~

By default, **down** removes project containers and networks while **preserving the named volume cache_data**. If started again, Redis can reuse the previous data. Do not add **--volumes/-v** just to clear containers; deleting volumes requires confirming data classification and backups.

If you want to clean up the local **single-host-demo-api:dev** image after the lab, first check whether any containers still use it and whether it is needed for rollback/rebuilds. **Do not use global prune** as a default cleanup command.

### 48. Summary

A host is ready to run Docker Compose when **OS/CPU/RAM/disk/network are sound**, the Docker daemon and Compose plugin work, **context points to the right host**, the operator holds **approved Docker permissions**, the registry supplies **the right image and digest**, configurations are validated, and data/secrets/backups are prepared.

The lab demonstrated a reproducible deployment path: **build the Python API image separately → run base Compose with Nginx + Redis + API → verify health/smoke → inspect image ID and logs → tear down the right project without deleting volumes**. In production, build/test/push usually belong in CI while the deploy host pulls and runs approved images; proper TLS, monitoring, access controls, backups, and recovery plans must be added.

**Expected outcome:** You know how to prepare the host, runtime, registry, and execution permissions as **mandatory pre-checks before docker compose up -d**, rather than treating valid YAML or a running container as proof of a secure, accurate, and recoverable deployment.
