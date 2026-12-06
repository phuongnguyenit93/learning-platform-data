# Platform Differences

## Standardizing Compose Versions Across a Team and Validating Shared Config Files

A team may commit the exact same **compose.yaml** to Git yet get different results: Linux machines run Docker Engine directly, macOS/Windows run Docker Desktop, and a CI runner has a different Compose plugin version installed. On Person A's machine, **docker compose config** passes; Person B's machine reports an unsupported field; and in CI, environment variables interpolate to different values, host ports collide, or bind mounts fail to locate files.

The problem is not simply "everyone has Docker installed." You must align a **compatibility contract** across:

1. **Docker Compose CLI/plugin v2** reading and normalizing the Compose model.
2. **Docker Engine/daemon** running containers, networks, volumes, and port publishing.
3. **Host platform** (native Linux, Docker Desktop, WSL2, CI runner), filesystem, and shell.
4. **Compose file set** (**-f** in exact order), interpolation variables, and active profiles.
5. **Image artifacts** and the Docker daemon's CPU platform.

The goal is for every team member and pipeline to validate **the exact same effective configuration**, isolate environment-driven differences, and avoid updating Compose files in ways that only work on one person's laptop.

This lesson belongs to the **Platform Differences** chapter, **DEVOPS_DOCKER_COMPOSE** module. The module teaches declaring and operating multi-container apps using services, networks, volumes, environment variables, healthchecks, dependencies, and secrets; dev and integration test stacks must be reproducible and straightforward to troubleshoot. The focus here is **aligning Compose tooling across the team and validating shared configurations**, never letting one personal workstation serve as the implicit standard for the whole project.

> **Principle:** Committing a Compose file to Git is a **necessary condition**, not a sufficient one. Record the verified Compose versions, run **docker compose config** with **the same file set + same env sources + right project**, and test running the stack/tests across every platform the team officially supports.

### 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **Compose v2 plugin**, **Docker Engine**, **Docker CLI**, **Buildx**, the Compose Specification, and legacy syntax.
2. Explain why **version: "3.8"** at the top of a file does not pin the active Compose version.
3. Establish a team **compatibility contract**: tested minimum version, platforms, update cadence, and upgrade ownership.
4. Use **docker compose version**, **docker version**, and **docker context** to identify the actual environment.
5. Validate files with **docker compose config --quiet**, **--services**, **--images**, **--profiles**, and rendered models.
6. Understand how Compose merges **compose.yaml** with overrides in exact **-f** order, avoiding unintended auto-loaded files.
7. Distinguish **.env**, **--env-file**, **env_file**, shell environment, and **APP_TAG** / **APP_ENV** variables.
8. Identify Linux/macOS/Windows differences in paths, bind mounts, file permissions, CRLF/LF, and case sensitivity.
9. Build a lab with **Python API + Redis + shared config file**, featuring overrides for local dev and CI.
10. Run configuration checks and integration smoke tests via Compose before merging pull requests.
11. Organize validation of Compose changes, image compatibility, and rollbacks when updating Docker Desktop or Compose plugins.
12. Diagnose "works on my machine" errors, from variable interpolation to networking/DNS, bind mounts, and missing features.

### 2. Diagram of Components Often Lumped Together as "Docker Version"

~~~mermaid
flowchart TB
    Git["Shared repository<br/>compose.yaml + overrides + env examples"] --> CLI["docker compose v2 plugin<br/>parse, merge, interpolate, validate"]
    Shell["Shell environment / --env-file"] --> CLI
    CLI --> Model["Effective Compose model"]
    Model --> Engine["Docker Engine / daemon"]
    Engine --> Containers["Services, containers, networks, volumes"]
    Desktop["Host platform<br/>Linux / macOS / Windows / CI"] --> CLI
    Desktop --> Engine
    Registry["Image registry<br/>amd64/arm64 manifests"] --> Engine
~~~

Distinguish two operations:

- **docker compose config** primarily processes configuration: reading files, interpolating variables, merging/normalizing, and validating the model. It does not prove the Docker daemon has permissions or disk space to run the app.
- **docker compose up** drives Engine to create containers, volumes, and networks; outcomes still depend on host, image/platform, disk, ports, and runtime permissions.

**A parseable Compose YAML is not proof of a successful deployment.** Conversely, a healthy service on a personal laptop does not prove CI/staging will work if the file set or env differs.

### 3. Compose v2 Plugin, Engine, and Buildx Have Separate Lifecycles

| Component | Inspection command | Role |
|---|---|---|
| **Docker CLI** | **docker --version** | Client binary communicating with Docker Engine |
| **Docker Engine** | **docker version** / **docker info** | Server creating and operating containers, networks, volumes |
| **Compose v2 plugin** | **docker compose version** | CLI reading the model and executing Compose workflows |
| **Buildx** | **docker buildx version** | Build backend/tooling, useful for multi-platform builds |
| **Docker context** | **docker context show** / **docker context ls** | Selects target daemon (local/Desktop/remote) |
| **Image manifest** | Registry image metadata | Determines whether an image matches the target CPU/OS |

Run the same command set on every machine supported by the team:

~~~bash
docker --version
docker version
docker compose version
docker buildx version
docker context show
docker context ls
~~~

If **docker --version** succeeds yet **docker info** fails to reach the daemon, that is an **Engine/context/permission** problem, not necessarily a Compose schema error.

**docker compose** (with a space) is the modern plugin interface. **docker-compose** (hyphenated) may be legacy Python v1 or another wrapper depending on host; never assume both commands share the same version just because both say Compose. Avoid mixing them in READMEs and pipelines.

On Docker Desktop, Engine usually runs inside the Linux VM; the Compose plugin updates alongside Desktop. On Linux servers, Engine and plugins may come from separate OS packages. Hence a newly updated laptop version **does not automatically equal** the CI or production host version.

### 4. The Compose Specification Is Not `version: "3.8"`

An older pattern often seen:

~~~yaml
version: "3.8"
services:
  api:
    image: example/api:dev
~~~

**version** previously distinguished historical formats, yet with Compose v2 following the modern Compose Specification, top-level **version** is a backward-compatibility/obsolete field that can emit warnings; it **does not force the CLI parser into "Compose 3.8 mode" or install a matching Compose version**.

New configurations should follow the Compose Specification:

~~~yaml
services:
  api:
    image: example/api:dev
~~~

**However, removing the `version` line does not make an overly old v2 CLI understand newer features.** Newer service keys or options may be rejected by older plugins, or accepted by the plugin yet ignored/misbehaved by Engine/runtime. Two check levels are needed:

1. **Model compatibility**: Did the CLI parse and normalize the configuration?
2. **Runtime compatibility**: Do the Docker Engine/image/host actually run the stack with the required behavior?

**Do not treat "the file has `version: 3.8`" as toolchain pinning.** Maintain explicit pins, test matrices, and automated checks at the tooling layer.

### 5. Version Contract a Team Should Publish

Create a team guide page (stored in the repo per organizational process) covering these items:

| Element | Rule to include | Illustrative example |
|---|---|---|
| **Minimum Compose CLI** | Lowest version tested with the team's config + integration tests | **v2.x** with CI-verified minimum |
| **Standard CI Compose CLI** | Specific reproducible version or controlled runner image | Record **docker compose version** output |
| **Supported Docker Engine** | Versions actually tested with Compose files | Record **docker version** output |
| **OS/arch** | Supported Linux/Windows/macOS and Linux container modes | Linux amd64; Desktop amd64/arm64 |
| **Build tool** | Buildx/buildkit, image platforms, and registry | Record buildx version + manifests |
| **Syntax contract** | Compose features the team is permitted to use | healthcheck, depends_on, long bind syntax |
| **Upgrade policy** | Who upgrades and tests, plus rollback procedure | Upgrade via PR, CI tests before rollout |
| **Fallback** | How to handle incompatible machines | Upgrade plugin from official source / pin dev environment |

**Do not invent "latest" as a standard version.** Use versions verified by CI and target machines, noting verification dates and upgrade schedules. "v2.x" in the table is a **version family**, not a concrete contract: in a real project, fill in the **exact minimum and CI versions** backed by test results.

**Pinning Docker Engine versions differs from pinning the Compose plugin.** Never upgrade production Engine immediately just because one laptop upgraded Docker Desktop. Runtime upgrades require checking networking, storage, security, and backups per infrastructure policy.

### 6. Updating the Plugin When One Member Hits an Unsupported Field

When **docker compose config** on Machine A fails on a field accepted by CI:

1. Compare **docker compose version** between Machine A and CI.
2. Verify both use **docker compose** rather than accidentally invoking legacy **docker-compose**.
3. Check Machine A uses the exact repo revision, exact **-f** flags, and env inputs.
4. Check whether that key/feature belongs to the Compose Specification supported by the target toolchain.
5. If the CLI is too old, upgrade via **official installation sources or organization-approved package managers** for the right OS/arch; never download unverified binaries.
6. If the feature does not run on the target runtime/host, pick an alternative or adjust the support matrix.
7. Re-run **config** and smoke tests; never stop just because CLI errors disappear.

**Do not "fix" it by re-inserting `version: "3.8"`**: that line neither downgrades a new plugin to an old parser nor upgrades an old plugin.

**Do not force every machine to upgrade the same day to an untested version** if doing so risks project disruption or production stability. Upgrade paths need backward compatibility, release notes, test coverage, and tool rollback options.

### 7. What Inputs Make Up a Compose Model?

Suppose the team runs:

~~~bash
docker compose \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

The effective configuration depends on:

- Contents of **compose.yaml** at the checked-out commit.
- Contents of **compose.dev.yaml** and **the order of `-f` files**.
- Interpolated values from the **shell environment**, **--env-file**, or defaults per Compose rules.
- Project directory, relative paths, and resolved file sources.
- Services/profiles/targets selected by command or CLI flags.
- The Compose plugin version processing those syntaxes/options.

**Identical `compose.yaml` contents with a different `--env-file` or override can produce a completely different stack.** Standardize the **full config/up command**, rather than merely writing "run docker compose up."

### 8. When `-f` Is Omitted, Which Files Are Selected?

In default workflows, Compose looks for main files by supported names such as **compose.yaml**, and may load a default override file **compose.override.yaml** if present. Legacy names **docker-compose.yml**/**docker-compose.override.yml** also have compatibility handling.

Pitfalls to avoid:

- Member A creates a personal **compose.override.yaml** to publish ports without committing it, giving A a different config from the rest of the team.
- Member B runs without **-f** from another working directory, picking up a different project/file.
- CI passes **-f compose.yaml** explicitly and skips default overrides, yielding results different from local.
- Someone assumes **compose.dev.yaml** loads automatically, when in fact it must be specified with **-f**.

**Simple policy for multi-environment projects:** Pick an explicit file list:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

and repeat **in the exact same order** across **up**, **ps**, **logs**, and **down**. Do not rely on unmanaged override files or implicit project paths.

### 9. Merge Order and Scope of Resulting Config

Base example:

~~~yaml
services:
  api:
    image: team/api:dev
    environment:
      LOG_LEVEL: info
      APP_ENV: common
~~~

Dev override:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
    ports:
      - "127.0.0.1:18081:8000"
~~~

With:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

The effective model has **LOG_LEVEL=debug**, preserves **APP_ENV=common**, and includes the dev host port. When merging Compose files, **mappings** typically merge by keys, **scalar values** can be overridden, and **lists** follow Compose-specific merge semantics (some append or deduplicate by uniqueness). Do not assume every list field simply "replaces the whole list."

**Always inspect the merged model for `ports`, `volumes`, and `environment`.** An override may unexpectedly **append** a published port rather than removing one from base; security and CI isolation may differ from your expectations.

**Lab rule:** Base **does not publish the API port**; the dev file adds the port. The CI file adds only the test runner. That avoids needing to strip ports across environments.

### 10. Relative Paths When Merging Multiple Compose Files

With:

~~~bash
docker compose \
  -f compose.yaml \
  -f overrides/compose.dev.yaml \
  config
~~~

relative paths across the merged Compose files usually resolve against **the base/project directory associated with the first Compose file**, not relative to each override file. Therefore:

~~~yaml
volumes:
  - ./config/message.txt:/app/config/message.txt:ro
~~~

must be checked against the chosen root directory.

Common mistakes:

- Working from a different directory with an absolute **-f** path yet a relative **--env-file** path from somewhere else.
- Moving an override file into a new folder assuming **./** follows the override's folder.
- Windows Docker Desktop translating host paths per platform rules, leaving a final path nonexistent on the Docker daemon host.
- Bind-mounting a **missing file** via short syntax, creating an empty directory or erroring depending on syntax/engine so the app sees a directory instead of the expected file.

**Mandatory preflight:** Read **docker compose config** and verify **actual source paths**. For critical file mounts, use long syntax with **bind.create_host_path: false** when supported by your Compose version; missing paths fail clearly instead of auto-creating directories.

### 11. `.env`, `--env-file`, and `env_file` Are Not the Same

| Mechanism | Role | Example |
|---|---|---|
| **Shell environment** | Provides interpolation values when CLI runs; can override env files | **APP_TAG=dev** |
| Default **.env** | Provides interpolation values per project/CLI rules | **APP_ENV=development** |
| **--env-file env/dev.env** | Selects file for Compose CLI interpolation | Local dev command |
| **services.api.env_file** | Injects environment variables into the **container** on creation | **DATABASE_HOST=db** |
| **services.api.environment** | Sets container runtime variables; may use CLI interpolation | **APP_ENV: "${APP_ENV}"** |
| **Compose secrets** | Supplies secret resources to specific services | Secret files / secret providers |

**An exported shell variable can override values you expected from `--env-file`.** Thus even when `env/dev.env` is committed, two developers may render different **APP_TAG/APP_ENV** values if their terminals hold identically named variables.

**.env is not a secret vault.** Never commit DB passwords, registry tokens, or cloud credentials to public env files. **docker compose config** normally prints interpolated values; avoid dumping full output to public logs when sensitive values are present.

### 12. Shell Differences on Linux, macOS, and Windows

Using explicit **--env-file** in Compose commands reduces reliance on per-shell variable syntax.

| Goal | Bash/Zsh | PowerShell |
|---|---|---|
| Check Compose version | **docker compose version** | Same |
| Set temporary variable | **export APP_TAG=dev** | **$env:APP_TAG = "dev"** |
| Unset shell variable | **unset APP_TAG** | **Remove-Item Env:APP_TAG** |
| Call local HTTP | **curl -fsS URL** | **Invoke-RestMethod -Uri URL** |
| Set project name | **-p team-dev** | Same |
| Select env file | **--env-file env/dev.env** | Same |

**PowerShell may alias `curl` to `Invoke-WebRequest`** on some systems, so examples relying on **`curl -fsS`** flags may not behave identically. The lab provides **`Invoke-RestMethod`** commands when testing in PowerShell.

On Windows CMD, variable assignment syntax differs again (**set APP_TAG=dev**). In team docs, state exactly which shells are supported or avoid asking users to export multiple variables by using **--env-file**.

### 13. Filesystem and Permission Differences

| Topic | Native Linux Engine | Docker Desktop macOS/Windows | Impact on Compose |
|---|---|---|---|
| **Bind mounts** | Host files shared directly by Engine-visible path | Usually crosses VM/file-sharing layer | Performance, permissions, and path translation can differ |
| **Case sensitivity** | Usually case-sensitive | Host filesystem may be case-insensitive by default | **Message.txt** differs from **message.txt** inside Linux containers |
| **UID/GID** | Tied to user namespaces and host permissions | Passes through virtualized file-sharing layer | Non-root containers may encounter differing Permission denied errors |
| **Line endings** | LF common | Git checkout may produce CRLF | Shell scripts with Linux shebangs may fail if CRLF |
| **Symlinks** | Follows host filesystem/daemon paths | Goes through Desktop/WSL sharing mechanism | May point outside intended path |
| **Performance** | Local bind mounts typically fast | Large bind mounts can slow across VM boundary | Dev hot reload and node_modules may need adjustments |
| **Named volumes** | Managed by Docker inside daemon data-root | Usually reside inside Docker's Linux VM | Do not look for named volumes as normal host folders |
| **host.docker.internal** | Not always present by default on native Linux | Typically provided by Desktop | Never use in place of **service DNS** between containers |

**Prefer service names** like **api**, **cache**, and **db** instead of hardcoding container IPs or **host.docker.internal** for container-to-container traffic. Use named volumes for DB data and intentional bind mounts for source/configs.

**Never use `chmod 777` or `privileged` to "make it cross-platform."** Identify UID/GID, mount source permissions, and Docker Desktop/WSL file sharing, then fix within scope.

### 14. Windows CRLF, Linux Containers, and Case-Sensitive Paths

Example repository:

~~~text
scripts/start.sh
config/message.txt
~~~

If a Windows Git checkout produces **CRLF** for a shell script with a shebang:

~~~bash
#!/bin/sh
echo "start"
~~~

a Linux container can report **/bin/sh^M** or **exec format/permission** errors depending on invocation, even though the script looks clean in an editor.

A repository-management suggestion is proper **Git attributes**:

~~~gitattributes
*.sh text eol=lf
*.yml text eol=lf
*.yaml text eol=lf
Dockerfile text eol=lf
~~~

This is a **policy template** that should be applied via PR after checking repository toolchain compatibility; do not rewrite line endings across an entire repo unexamined.

Inside a Linux container, **/app/config/message.txt** and **/app/config/Message.txt** are two distinct paths. If a Windows/macOS host filesystem is case-insensitive, a casing bug can stay hidden until Linux CI. Running CI validation/builds on Linux catches this effectively, yet **does not eliminate testing workloads on other supported platforms**.

### 15. Networks and `localhost` Are Not Identical Everywhere

With host publishing:

~~~yaml
ports:
  - "127.0.0.1:18081:8000"
~~~

on the **Docker host itself**, an HTTP client can call **127.0.0.1:18081**. Inside the API container, **127.0.0.1:8000** is the **container's** loopback, not the host's.

Between two containers on the same Compose network, call **api:8000** or **cache:6379** via Docker service DNS. Never hardcode a container IP assigned during a previous run.

On Docker Desktop, host listeners can be forwarded through the VM; local host access typically works yet requires checking firewalls/port conflicts. A remote Docker context means **host loopback belongs to the daemon host**, not the CLI laptop; never assume a `localhost` URL hits the same destination everywhere.

### 16. Pre-Lab Verification Framework

~~~text
1. docker compose version
2. docker version / docker context show
3. Confirm project directory + Git revision
4. Confirm exact -f order and --env-file path
5. docker compose config --quiet
6. docker compose config --services / --images
7. Review full effective config (ports, paths, env, volumes)
8. Run build/up only with approved project and environment
9. Observe ps/logs/health and integration smoke
10. Cleanup correct project, no destructive volume removal on shared systems
~~~

**Do not test only "whether one file parses."** A single repo can have many Compose combinations: default, dev, CI, staging, production, or profiles. Each combination the team actually uses must be validated with its own file set and env.

The next section builds a project reusable for both local dev and CI to turn this checklist into concrete verification.

### 17. Lab: One Shared Compose Base for Local Dev and CI

We will create a **team-compose-portability** project containing:

| Component | Role | Where it runs |
|---|---|---|
| **cache** | Redis with healthcheck, storing data in a named volume | Base: dev and CI |
| **api** | Python HTTP API checking Redis and a bind-mounted config file | Base: dev and CI |
| **smoke** | One-shot test on the Docker network, returning non-zero exit code on failure | CI override only |
| **compose.dev.yaml** | Publishes API on host loopback via configurable port | Local dev only |
| **compose.ci.yaml** | Adds smoke test runner, no published API host port | CI only |
| **env/dev.env, env/ci.env** | Non-secret metadata for interpolation | One env file per workflow |
| **config/message.txt** | Shared file with fixed case/path | Both dev and CI |

The lab does not mount the Docker socket, does not publish Redis to the host, and contains no real secrets. All Compose files can be committed to Git so every machine uses identical configurations.

Structure:

~~~text
team-compose-portability/
├── compose.yaml
├── compose.dev.yaml
├── compose.ci.yaml
├── .env.example
├── env/
│   ├── dev.env
│   └── ci.env
├── config/
│   └── message.txt
└── app/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

**Run commands from the `team-compose-portability` directory.** If using a remote Docker context, bind mounts must exist on the **filesystem actually accessible by the daemon**, not automatically on the CLI machine. The lab works best with a local Engine or Docker Desktop with file sharing enabled.

### 18. Lab Prerequisites and Repository Checkout

You need a running Docker Engine, a modern Compose v2 plugin supporting **long bind syntax** and **bind.create_host_path**, enough CPU/memory for Python + Redis, and initial Internet access to pull images. No private registry or real database credentials are used.

Before creating files:

~~~bash
docker --version
docker version
docker compose version
docker context show
docker info
~~~

**If CLI works yet daemon is unreachable**, fix runtime/context/permissions first; never run **`sudo chmod 666 /var/run/docker.sock`** or start privileged containers to bypass errors.

Real projects should commit **compose.yaml**, both overrides, both non-secret env files, `config/message.txt`, `Dockerfile`, and `app.py`. **Never commit real volume data, `.env` files holding secrets, or registry tokens**.

### 19. Create a Python API Checking Redis DNS and the Shared File

Create **app/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


APP_ENV = os.environ.get("APP_ENV", "local")
CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))
MESSAGE_FILE = Path("/app/config/message.txt")


def cache_healthy():
    try:
        with socket.create_connection(
            (CACHE_HOST, CACHE_PORT), timeout=2
        ) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            return conn.recv(64).startswith(b"+PONG\r\n")
    except OSError:
        return False


def read_message():
    try:
        return MESSAGE_FILE.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        message = read_message()
        redis_ok = cache_healthy()
        ready = message == "SHARED_CONFIG_OK" and redis_ok

        payload = {
            "status": "ok" if ready else "degraded",
            "environment": APP_ENV,
            "message": message,
            "redis_ok": redis_ok,
        }
        if self.path == "/health":
            payload = {"status": payload["status"]}

        data = json.dumps(payload).encode("utf-8")
        self.send_response(200 if ready else 503)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    print(
        f"API environment={APP_ENV} listening on 0.0.0.0:8000",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The app checks **three inputs that can drift across machines**:

1. **APP_ENV** interpolated by Compose from the workflow's env file.
2. **CACHE_HOST=cache** resolved by Docker DNS on the Compose network.
3. **/app/config/message.txt** bind-mounted from a host file with exact filename and casing.

If the file is missing, its contents are wrong, or Redis does not reply PONG, API **/health** returns HTTP 503. Thus CI cannot see a running container and falsely assume the config is right.

**APP_ENV is not a secret.** The demo exposes no tokens/passwords in responses. In production, do not create endpoints leaking sensitive configs or interpolate database credentials from committed env files.

### 20. Python Dockerfile: No Dependencies Outside the Standard Library

Create **app/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid 10001 \
       --create-home --shell /usr/sbin/nologin appuser

WORKDIR /app

RUN mkdir -p /app/config
COPY --chown=10001:10001 app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

**USER 10001:10001** lowers API process privileges. **/app/config** is created beforehand so the bind-mounted file has an existing target path. **EXPOSE 8000** is container port metadata only, not host port publishing.

Create **app/.dockerignore**:

~~~text
.git/
.env
.env.*
secrets/
__pycache__/
*.pyc
.venv/
*.log
~~~

The build context is **./app**, so this `.dockerignore` applies only to files within that context. If you change the build context to the repository root, update the ignore file so unwanted secrets/caches do not enter image layers.

For strictly reproducible production releases, pin image digests and manage image rebuilds and security scanning. Tag **python:3.12-slim** is used here for ease of practice and does not guarantee immutable image bytes over time.

### 21. Shared Config File: Name and Encoding Are Input Data

Create **config/message.txt** containing exactly one line:

~~~text
SHARED_CONFIG_OK
~~~

**The filename must be exactly `message.txt`**, not **Message.txt**. On default Windows/macOS filesystems, capitalization mistakes may stay hidden; Linux containers/CI use case-sensitive paths and may report file not found.

Save as UTF-8, with LF recommended. Python's **str.strip()** trims trailing newlines so the file still parses despite CRLF/LF differences, yet not every config parser/script is that forgiving. **Never rely on an arbitrarily cased config file just because a personal workstation finds it**.

### 22. Shared `compose.yaml`: Services, DNS, Health, and Bind Mount

Create **compose.yaml**:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 4s
      timeout: 3s
      retries: 10
      start_period: 4s

  api:
    build:
      context: ./app
      dockerfile: Dockerfile
    image: "team-compose-api:${APP_TAG:-dev}"
    environment:
      APP_ENV: "${APP_ENV:-local}"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    volumes:
      - type: bind
        source: ./config/message.txt
        target: /app/config/message.txt
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      cache:
        condition: service_healthy
    expose:
      - "8000"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 4s
      timeout: 3s
      retries: 10
      start_period: 5s

volumes:
  cache_data:
~~~

This configuration **defines no host `ports` for API or Redis**. Both services communicate inside the project's default network using **cache**, needing no host IP. It is ready to pair with either a **local dev override** or a **CI smoke runner**.

**Notes when comparing platforms:**

| Detail | Meaning |
|---|---|
| **source: ./config/message.txt** | Relative path depends on Compose base/project directory |
| **read_only: true** on bind | Prevents API from altering host file via the mount |
| **bind.create_host_path: false** | Refuses to auto-create source path when missing, on supporting plugins |
| **non-root user** | Requires host file to be readable by process UID 10001 |
| **cache_data** | Daemon-managed named volume; not a directory inside the repo |
| **depends_on service_healthy** | Waits for Redis healthy when creating API |
| **api.healthcheck** | Catches interpolation, mount file, or Redis connectivity errors |
| **expose 8000** | Documents internal port only; does not publish a host port |
| **No top-level version** | Follows Compose Specification; does not pin CLI to an old format number |

**bind.create_host_path: false** is also a good example for testing the version contract: if an older plugin lacks support for this field, **config** may error. Upgrade the plugin per policy rather than dropping path safety checks just to let an outdated machine pass.

**Important:** The Redis named volume can persist between **down** runs. In ephemeral CI, you may remove test volumes **only when using a dedicated project name and disposable data**. On real dev/shared projects, never run **down --volumes** casually.

### 23. `compose.dev.yaml`: Host Port Strictly for Developers

Create **compose.dev.yaml**:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:${APP_HOST_PORT:-18081}:8000"
~~~

This file adds only the API host port for local runs. Without this override, **base does not publish API**, so CI never has to strip or rewrite dev ports.

Use **127.0.0.1** to restrict access to the local host; the demo app has no authentication/TLS. In Docker Desktop, port forwarding across the VM is normally supported; if the client runs on a different machine from the daemon, client localhost and daemon localhost are two different addresses.

**Do not run two Compose projects publishing 127.0.0.1:18081 on the same host.** Different project names do not isolate host port bindings.

### 24. `compose.ci.yaml`: Smoke Runner Without Published Host Ports

Create **compose.ci.yaml**:

~~~yaml
services:
  smoke:
    image: python:3.12-slim
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        import urllib.request

        with urllib.request.urlopen(
            "http://api:8000/", timeout=5
        ) as response:
            payload = json.load(response)

        assert payload["status"] == "ok", payload
        assert payload["environment"] == "ci", payload
        assert payload["message"] == "SHARED_CONFIG_OK", payload
        assert payload["redis_ok"] is True, payload
        print("SMOKE_PASS", payload["environment"], flush=True)
~~~

CI smoke is a **one-shot** container: it calls **http://api:8000/** over the internal network, checks the response, and **exits 0** if all assertions pass. On failure, it exits non-zero so the CI job fails.

**No host port needs publishing in CI.** This reduces port conflicts across concurrent CI jobs and avoids exposing test backends on the host network.

**Testing limits:** One-shot smoke verifies one basic path; it does not replace unit tests, security tests, DB migration tests, or load tests. This section uses smoke to prove the Compose model and shared config files match.

### 25. Version-Controlled Env Files Without Secrets

Create **env/dev.env**:

~~~dotenv
APP_TAG=dev
APP_ENV=development
APP_HOST_PORT=18081
~~~

Create **env/ci.env**:

~~~dotenv
APP_TAG=ci
APP_ENV=ci
~~~

Create **.env.example**:

~~~dotenv
# Contains no secrets. Copy and replace non-sensitive values if needed.
APP_TAG=dev
APP_ENV=development
APP_HOST_PORT=18081
~~~

Commit only files **containing no credentials**. Even if the repository ignores **.env** via `.gitignore`, commit **.env.example**, **env/dev.env**, and **env/ci.env** because they are lab metadata containing no secrets.

**Use explicit `--env-file`** instead of relying on personal `.env` files. Even then, **the shell environment can still take higher precedence**; inspect **config** if one developer sees a different tag/port/environment than everyone else.

### 26. Local Dev Config Preflight

Run from the project directory:

~~~bash
docker compose \
  -p team-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet
~~~

**Expected:** No output when the model is valid; process exit code **0**. If the CLI reports an unsupported attribute or interpolation failure, resolve before running `up`. **config --quiet does not guarantee the bind source file exists or the daemon can access that path**; inspect the file on the Docker host and verify upon starting the stack.

Inspect services and image references:

~~~bash
docker compose \
  -p team-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --services

docker compose \
  -p team-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --images
~~~

Expected services are **api** and **cache** (order may vary); API image is **team-compose-api:dev** and Redis is **redis:7-alpine**.

Inspect the effective model:

~~~bash
docker compose \
  -p team-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

Check these items:

~~~text
api.image          → team-compose-api:dev
api.environment    → APP_ENV=development, CACHE_HOST=cache
api.ports          → 127.0.0.1:18081/TCP → container:8000/TCP
api bind source    → resolved absolute path of config/message.txt
cache host ports   → none
cache_data         → project-scoped named volume
smoke              → absent
~~~

These are **logical expectations**, not exact YAML output across every Compose version. The CLI may normalize `ports` into **target/published/host_ip/protocol** form and show absolute build paths.

**If APP_ENV becomes `ci` or port is not `18081`**, suspect an exported shell variable overriding `env/dev.env`, the wrong file set, or another `.env` being read. Do not run `up` until the discrepancy is explained.

### 27. CI Config Preflight: Adds Only Smoke, No Host Ports

Run another check with the **ci** env file and CI overlay:

~~~bash
docker compose \
  -p team-ci \
  --env-file env/ci.env \
  -f compose.yaml \
  -f compose.ci.yaml \
  config --quiet

docker compose \
  -p team-ci \
  --env-file env/ci.env \
  -f compose.yaml \
  -f compose.ci.yaml \
  config --services

docker compose \
  -p team-ci \
  --env-file env/ci.env \
  -f compose.yaml \
  -f compose.ci.yaml \
  config --images
~~~

Expected:

~~~text
services: api, cache, smoke (order may vary)
api image: team-compose-api:ci
api APP_ENV: ci
api host published ports: none
smoke: uses python:3.12-slim
cache: redis:7-alpine
~~~

Inspect the full model to be sure:

~~~bash
docker compose \
  -p team-ci \
  --env-file env/ci.env \
  -f compose.yaml \
  -f compose.ci.yaml \
  config
~~~

**Passing `config --quiet` alone is insufficient.** If CI accidentally merges **compose.dev.yaml**, the model still passes validation yet publishes port 18081 on the runner, altering the network surface and raising job collision risks.

### 28. Properly Comparing Rendered Output Across Two Platforms

On Compose v2 supporting the JSON option, you can render:

~~~bash
docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --format json
~~~

Use the rendered output to inspect **configuration semantics** such as services, images, environment metadata, ports, volumes, dependencies, and healthchecks.

**Do not demand an identical raw hash of `config` output between Windows and Linux.** Compose may output **host-specific absolute bind source paths**, different project names, or intentional env values while still remaining valid. Distinguish:

- **Expected differences:** Windows drive/path vs POSIX path, intentional dev/CI project names or env vars.
- **Unexpected differences:** Image tag violating release contract, missing service, extra public host port, bind pointing to wrong folder, mismatched secret path, or drifted environment.

If using machine-readable comparisons in CI, normalize only policy-significant fields, exclude intentional host-specific paths, and never print secrets to logs.

**Do not run `config --format json` on an unsupported CLI and conclude the Compose YAML is invalid.** In that case, check the plugin version and upgrade/pin per support policy; **config --quiet** and YAML output are the broader baseline.

### 29. Start Local Dev and Verify HTTP

Once the local model is verified:

~~~bash
docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build

docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  ps -a

docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  logs --tail=60 api cache
~~~

Compose creates named volume **cache_data**, the project network, and starts Redis. Once Redis is healthy, API is created, and API's GET **/health** check verifies both the mounted file and Redis PING.

On Linux/macOS shells with curl:

~~~bash
curl -i http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18081/
~~~

On Windows PowerShell:

~~~powershell
Invoke-RestMethod -Uri http://127.0.0.1:18081/health
Invoke-RestMethod -Uri http://127.0.0.1:18081/
~~~

Example JSON from **/**:

~~~json
{
  "status": "ok",
  "environment": "development",
  "message": "SHARED_CONFIG_OK",
  "redis_ok": true
}
~~~

Criteria to observe:

1. **HTTP 200** at `/health`.
2. **environment=development** proving `env/dev.env` was interpolated properly.
3. **message=SHARED_CONFIG_OK** proving the host config file bound properly and is readable by the non-root process.
4. **redis_ok=true** proving Docker DNS/cache connectivity.
5. **ps -a** showing api/cache with healthy status.

**If the host port is already taken by another service**, do not fix it by blindly publishing on `0.0.0.0`. Inspect host listening ports, deliberately pick another port via `env/dev.env`, and re-check `config`. With multiple developers sharing a Docker host, distinct project names **do not isolate host ports**.

### 30. Run CI Smoke with an Effective Model Distinct from Dev

Before running, make sure **team-ci** is not currently the name of another project holding data to keep. For demonstration, run the CI stack locally using project name **team-ci**:

~~~bash
docker compose \
  -p team-ci --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  up --build --exit-code-from smoke
~~~

**--exit-code-from smoke** makes Compose return the exit code of **smoke**; in this workflow, Compose stops the other containers once smoke finishes. Because **smoke** is one-shot, API/cache stopping after test completion **does not mean failure**. What matters is the process exit code and output:

~~~text
SMOKE_PASS ci
~~~

When the smoke test fails, it exits non-zero due to an `AssertionError` or unreachable API. The pipeline must mark the job failed; never mask errors with **|| true** on the `up` command.

Inspect post-test status (containers may already be stopped):

~~~bash
docker compose \
  -p team-ci --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  ps -a

docker compose \
  -p team-ci --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  logs --tail=80
~~~

**Expected:** **smoke** exits 0 if `APP_ENV=ci`, message file matches, and Redis returns PONG. **api** and **cache** have no host ports; smoke makes no requests to `localhost:18081`; logs contain no secrets.

Clean up the local test CI project:

~~~bash
docker compose \
  -p team-ci --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  down
~~~

This command **keeps the test named volume**. If you re-run under the same project name, Redis AOF may still exist; the lab's smoke check does not rely on persisted Redis data. A real CI pipeline should use a **unique project name per run** so jobs never share containers or volumes.

### 31. Clean Up the Dev Project Properly

When done with the dev environment:

~~~bash
docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

**down** preserves named volume **cache_data** by default; project Redis data can remain. This is intentional so you do not build a habit of wiping data when simply stopping containers.

Do not use this command on projects holding data:

~~~bash
# WARNING: for analysis only; do not run on projects with data.
docker compose down --volumes
~~~

**Use `--volumes` strictly on isolated, disposable test environments authorized for data removal**, never on dev/shared/prod without backups and approval.

### 32. Illustrative GitHub Actions Workflow: Validating Both Dev and CI Models

An example workflow can live in the repository if the team uses GitHub Actions. This lesson provides sample content only; **do not write pipeline files outside the assigned Markdown**.

~~~yaml
name: compose-shared-config-check

on:
  pull_request:
  push:

jobs:
  validate-compose:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Show and verify tool versions
        run: |
          docker --version
          docker version
          docker compose version
          docker context show

      - name: Validate dev model
        run: |
          docker compose \
            -p team-ci-validate-dev \
            --env-file env/dev.env \
            -f compose.yaml -f compose.dev.yaml \
            config --quiet

      - name: Validate CI model
        run: |
          docker compose \
            -p team-ci-validate \
            --env-file env/ci.env \
            -f compose.yaml -f compose.ci.yaml \
            config --quiet

      - name: Check intended service sets
        run: |
          docker compose \
            -p team-ci-validate \
            --env-file env/ci.env \
            -f compose.yaml -f compose.ci.yaml \
            config --services

      - name: Integration smoke, isolated project
        shell: bash
        run: |
          set -euo pipefail

          project="team-ci-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"

          cleanup() {
            exit_status=$?
            docker compose -p "$project" \
              --env-file env/ci.env \
              -f compose.yaml -f compose.ci.yaml \
              logs --tail=100 || true
            docker compose -p "$project" \
              --env-file env/ci.env \
              -f compose.yaml -f compose.ci.yaml \
              down --volumes --remove-orphans || true
            exit "$exit_status"
          }
          trap cleanup EXIT

          docker compose -p "$project" \
            --env-file env/ci.env \
            -f compose.yaml -f compose.ci.yaml \
            up --build --exit-code-from smoke
~~~

**Limitations of this illustrative workflow:**

- **ubuntu-latest** can change tool versions over time. Production pipelines need a **controlled runner image/toolchain**, or a step installing an approved/pinned plugin version; merely logging the version is not pinning.
- **actions/checkout@v4** is an example dependency, not guaranteed latest or immutable. Internal policy may require pinning actions by commit SHA.
- For external pull requests, check GitHub token permissions, secret exposure, and runner isolation; never run untrusted PR code on a shared self-hosted Docker daemon holding production data.
- **down --volumes** in the workflow is safe only because the project name is unique per run and CI volumes are strictly **disposable**. Never copy that cleanup snippet for a production DB.
- **trap cleanup EXIT** saves the `up` exit code, collects logs best-effort, tears down the project, and exits with the original status. Smoke failures still fail the job.
- Do not print full **docker compose config** to CI logs if secrets are interpolated. Use **config --quiet** to reduce exposure.

**Additional steps for real deployments:** Pin/control the runner's Compose CLI version, verify the plugin before testing, and detect drift. The workflow illustrates Compose validation checks rather than supplying a fixed plugin/runner installer.

### 33. Process for Pinning and Verifying the Compose CLI for a Team

Two sensible support models exist:

**Model A — Pin the CI toolchain, define a supported version range on dev machines.**

- CI uses a runner image/toolchain or installs a specific plugin version from an approved source.
- Developers run Compose v2 within the tested range.
- Every Compose file change is tested on both the **minimum supported version** and the **CI version**.
- Upgrades happen via PR with changelog, config diff, smoke tests, and a tool rollback path.

**Model B — Provide an organization-managed standard dev toolchain.**

- VMs/devcontainers/managed workstations or package provisioning fix the plugin within project scope.
- Still verify Docker Engine, volumes/ports, and filesystem sharing across supported platforms.
- Do not treat plugin pinning as automatically pinning Engine, base images, or CPU architecture.

In a POSIX shell, once the team fills in **a real verified version**, you can check:

~~~bash
expected="2.X.Y"
actual="$(docker compose version --short)"
actual="${actual#v}"
if [ "$actual" != "$expected" ]; then
  echo "Compose mismatch: expected=$expected actual=$actual" >&2
  exit 1
fi
~~~

**2.X.Y is a placeholder, not a verified version or a verbatim runnable command.** Replace it with a team-tested version. When policy allows a version range, use proper semver comparison or a feature/test matrix rather than simple string equality.

**Never download binaries from unknown sources, skip checksum/signature verification, or upgrade a production Docker Engine just because a new file fails to parse.** Version governance needs owners, changelogs, test matrices, upgrade schedules, and rollbacks.

### 34. Config Checks to Put in Pull Requests

| Check | Purpose | Expected outcome |
|---|---|---|
| **docker compose version** | Record parser version | Within support contract |
| **docker compose config --quiet** | Validate parse/merge/interpolation | Exit code 0 |
| **docker compose config --services** | Inspect effective service set | No extra/missing services |
| **docker compose config --images** | Inspect artifact references | Right images/release tags |
| **docker compose config --profiles** | Inspect profiles if used | No unintended admin/debug services enabled |
| **docker compose config** | Review effective model | Right ports, paths, env, volumes, deps |
| **docker compose config --format json** | Machine-readable on supporting CLIs | Policy checks across fields |
| **Compose up + one-shot smoke** | Test actual runtime/network/health | Exit 0 and expected JSON |
| **Compose down on exact project** | Cleanup without touching other environments | Isolated project, data safe |

**For production:** Also verify image registries/digests, secrets, host mounts, Docker socket, TLS/firewalls, backup/migration, and infrastructure-authorized reviewers. **Passing `config --quiet` is not security approval**: a valid config can still publish a database to public networks or mount the full Docker socket.

### 35. Review Policy for Compose Changes

A pull request touching Compose should flag critical changes:

| Change | Risk | What to verify |
|---|---|---|
| Adding **ports** to cache/database | Exposes internal service | Host bind IP, firewall, reason for publishing |
| Adding mount of **/** or Docker socket | Privileges crossing container boundary | Security review and safer alternative |
| Adding **privileged**, **cap_add**, host networking | Expands privileges and attack surface | Owner, policy, least privilege |
| Changing **APP_TAG** to **latest** | Loses exact release identity | Pin digest/tag per policy |
| Removing healthcheck or altering `depends_on` | Changes readiness/startup behavior | Integration smoke and failure tests |
| Changing **volumes** or DB mount | Switches to another volume, data risk | Backup, migration, rollback |
| Adding **env_file** containing credentials | Leaks secrets via Git/logs | Secret provider and scoping |
| Changing build context to **.** | Sends unneeded files to build | `.dockerignore`, check for secrets |
| Adding a new Compose key | Older plugins may reject it | Test on minimum supported version |
| Forcing image **platform** | May trigger unwanted emulation | amd64/arm64 runtime tests |
| Changing **-f** order | Alters port/env/volume merging | Render effective model |
| Changing **project name** | Different network/volume names; host ports still shared | Inventory existing resources |

A trustworthy **config diff** must be generated from **the exact same file set, env sources, project policy, and standardized plugin version**. Do not diff only raw base YAML text; filter out intentional host-specific resolved paths while never overlooking changes to host ports, volume sources, or image tags.

### 36. Process for Upgrading the Compose Plugin via PR

~~~mermaid
flowchart TD
    A["Propose new plugin version"] --> B["Read release notes and Engine compatibility"]
    B --> C["Test on CI/test toolchain"]
    C --> D["Render config across all file sets"]
    D --> E{"Effective model changed unexpectedly?"}
    E -->|"Yes"| F["Adjust files/tests or postpone upgrade"]
    E -->|"No"| G["Run smoke across supported platforms"]
    F --> D
    G --> H{"Runtime, paths, ports, permissions all pass?"}
    H -->|"No"| F
    H -->|"Yes"| I["Update support matrix and README"]
    I --> J["Controlled rollout and prepare tool downgrade"]
~~~

Questions to answer:

1. Does the new plugin alter path merging/defaults, profiles, or environment handling?
2. Can the lowest supported CLI still parse new file features properly?
3. Are Docker Engine and API server versions in production compatible?
4. Does a Docker Desktop update affect VM networking, bind permissions, or file sharing?
5. Are both amd64/arm64 container/image architectures tested?
6. If a CI runner auto-updates its version, will the system detect it and fail early?
7. Can you revert to the previous plugin version while preserving volumes/container state if needed?

**Never upgrade Docker Engine/Compose in production just to make one dev config test pass** without scheduling, backups, and compatibility verification. Tooling upgrades and application releases should have distinct ownership.

### 37. If Developers Cannot Upgrade the Plugin Immediately

A project can temporarily support multiple Compose v2 versions if:

- Shared files avoid features beyond the lowest approved version's capabilities.
- CI validates with both the minimum-supported CLI and the CI deployment CLI.
- Variables/overrides/paths are tested across OSes/CPUs in the support matrix.
- Upgrade guides using official install sources and troubleshooting help are provided.
- Any change likely to break a platform has an alternative or an intentional minimum-version bump.

**Never downgrade security syntax** just to satisfy an older CLI. For example, if an older plugin rejects **bind.create_host_path: false**, do not simply delete it and let short bind mounts auto-create paths in critical deployments. Either add the supporting minimum version to the contract or use an equivalent reviewed host-path check.

**Upgrading the plugin does not fix every difference.** If an error comes from Windows path casing, filesystem sharing, Docker context, or registry tokens, the fix belongs in that layer rather than the parser.

### 38. Ways Files and Projects Get Selected Accidentally

Beyond **-f**, Compose reads settings from environment variables like **COMPOSE_FILE**, **COMPOSE_PROJECT_NAME**, and **COMPOSE_PROFILES**. If team scripts do not pass files/projects explicitly, the shell environment can alter the model or target containers.

In particular, **COMPOSE_FILE** can list files with OS-specific separators (typically colon on POSIX and semicolon on Windows; configurable). Thus copying a `COMPOSE_FILE` string verbatim from a Linux terminal into PowerShell can break.

To minimize drift, use a full explicit command:

~~~bash
docker compose \
  -p team-dev \
  --env-file env/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet
~~~

and pass **those exact flags** across `up`/`ps`/`logs`/`down`.

**When `-f` is omitted and unexpected files load**, inspect **COMPOSE_FILE**, working directory, and default override files. **When the project name differs unexpectedly**, check **-p**, top-level **name**, **COMPOSE_PROJECT_NAME**, project directory, and CLI precedence.

**Profiles control only service selection, not security authorization.** When using profiles for debug/admin services, still audit their privileges and the file sets used in CI.

### 39. When Configs Differ on the Same Commit: Check the Shell Environment

Differences can stem from **shell variables** lingering from another project. In a POSIX shell, inspect the **non-secret variables** used by the lab:

~~~bash
printf 'APP_TAG=%s\n' "${APP_TAG-UNSET}"
printf 'APP_ENV=%s\n' "${APP_ENV-UNSET}"
printf 'APP_HOST_PORT=%s\n' "${APP_HOST_PORT-UNSET}"

docker compose \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --images
~~~

If an unintended export is found, unset it in the lab terminal:

~~~bash
unset APP_TAG APP_ENV APP_HOST_PORT
~~~

Then re-run **config** to verify the expected images/environment/ports. In PowerShell:

~~~powershell
Get-ChildItem Env:APP_TAG,Env:APP_ENV,Env:APP_HOST_PORT -ErrorAction SilentlyContinue

docker compose --env-file env/dev.env -f compose.yaml -f compose.dev.yaml config --images
~~~

To remove a non-sensitive variable in a PowerShell session, e.g.:

~~~powershell
Remove-Item Env:APP_TAG -ErrorAction SilentlyContinue
~~~

**PowerShell uses its own line-continuation syntax, not trailing backslashes like Bash.** For commands shared across a team, a single-line command is easiest to copy between shells.

**Never print secrets to debug Compose.** Inspect only approved metadata variables; registry tokens, DB passwords, and cloud keys belong in secret managers with dedicated auditing.

### 40. Troubleshooting: Find the Exact Layer Causing the Difference

| Symptom | Common cause | Check and remediation |
|---|---|---|
| **docker compose** unrecognized | Missing v2 plugin or different PATH/install | `docker compose version`, install source |
| **docker-compose** exists yet v2 plugin missing | Legacy binary/wrapper | Standardize on space-separated CLI |
| Warning **version is obsolete** | Legacy top-level `version` present | Remove `version`, manage CLI version separately |
| Unsupported **bind.create_host_path** | v2 plugin too old or mismatched syntax | Check plugin version, upgrade per contract |
| **Cannot connect to Docker daemon** | Daemon stopped or wrong context | `docker version`/`info`, system service/context |
| Docker socket **permission denied** | Identity lacks Engine access | Security review; never `chmod 666` |
| **config --quiet** PASSES yet app fails bind | Host path/permissions/file sharing wrong | Config source path, file existence, and UID |
| Windows has file yet Linux CI misses it | Case sensitivity, capitalized filename | Fix filename and Git index properly |
| Linux script fails **/bin/sh^M** | Git checkout CRLF | `.gitattributes` LF for shell scripts |
| `APP_ENV` differs from `env/dev.env` | Shell environment override | Inspect `config` and shell variables |
| `APP_TAG` differs | Different `.env`/`--env-file`/shell source | `config --images` |
| `compose.dev.yaml` not applied | Missing `-f dev` | Use explicit file set |
| CI publishes API port unintentionally | CI accidentally merged dev override | Inspect `ports` in effective model |
| **api:8000** unreachable | API bound localhost, wrong network, or unhealthy | Bind `0.0.0.0` in container; logs/DNS |
| Host cannot reach **api** DNS | Service DNS exists only on Compose network | From host use published port/gateway |
| **port is already allocated** | Another process holds host port | Check host listeners and other projects |
| Bind mount very slow | Docker Desktop VM filesystem sharing | Narrow mount scope, choose suitable filesystem |
| Image lacks manifest | Daemon CPU/OS unsupported by image | Registry manifest/platform |
| Private registry pull fails | Auth/TLS/rate limit/network | Token scope, CA, registry logs |
| Named volume holds old data | Reused Docker daemon/project name | Intentional test seeding/cleanup |
| **--env-file** missing file | Wrong working directory | Run from repo root or explicit path |
| CI smoke exits non-zero | Wrong Redis/file/DNS/env | `api`/`cache`/`smoke` logs and effective config |
| CI runner auto-updated plugin | Mutable runner | Pin and verify versions per policy |
| Local passes yet staging fails | Different Engine/secrets/volumes/TLS/firewalls | Staging smoke on target architecture |

Low-risk sequence:

1. Compare **docker compose version**, **docker context show**, OS/arch, Engine version.
2. Compare Git commit, **-f** file set, env files, and non-secret shell variables.
3. Render **config --quiet**, **--services**, **--images**, then inspect the effective model.
4. Check host paths, bind permissions, ports, networks, and image platform.
5. Run controlled **up**, inspect **ps -a**, **logs**, health, and smoke.
6. Fix **only the exact failing layer**; never start with `sudo`, `chmod 777`, `prune`, or `down -v`.

### 41. Flowchart for Debugging "Works on My Machine"

~~~mermaid
flowchart TD
    A["Works on Machine A, fails on Machine B"] --> B{"config --quiet PASS?"}
    B -->|"No"| C["Compare plugin version, -f, env, syntax"]
    B -->|"Yes"| D{"Effective model right?"}
    D -->|"No"| E["Compare images, ports, paths, profiles, env"]
    D -->|"Yes"| F{"Engine/context right?"}
    F -->|"No"| G["Daemon, permissions, Docker context"]
    F -->|"Yes"| H{"Pull/build/up succeeded?"}
    H -->|"No"| I["Image platform, registry, disk, ports, mounts"]
    H -->|"Yes"| J["Health/logs/DNS/smoke and volumes"]
    C --> K["Fix true root cause and re-verify"]
    E --> K
    G --> K
    I --> K
    J --> K
~~~

**A passing `config --quiet` does not mean the host has disk space, credentials, or runtime permissions.** Conversely, an unhealthy app does not necessarily mean a Compose version mismatch; check dependency errors and the environment.

### 42. Real-World Scenarios: Dev, CI, and Production

| Factor | Local dev | Integration CI | Single-host production |
|---|---|---|---|
| Compose plugin | Within supported range | Pinned/controlled tested version | Version under change management |
| Engine | Docker Desktop or dev Linux | Isolated runner Engine/daemon | Managed and monitored Engine |
| Compose files | Base + dev override | Base + CI override | Base + approved production override |
| Environment | Non-secret `env/dev.env` | `env/ci.env` + CI secret store | Release metadata + secret manager |
| Ports | May publish API on loopback | Usually no backend port publishing | Only designed ingress/TLS |
| Bind mounts | Source/config for dev | Committed test fixtures | Restricted bind mounts; no unneeded host paths |
| Named volumes | May persist state across dev runs | Disposable, isolated per CI run | Data requiring backup/restore |
| Images | Fast build / local tag | Real built/tested image | Pull approved release digest |
| Verification | `config` + HTTP smoke | `config` + one-shot test exit code | `config` + readiness + metrics + rollback plan |
| Cleanup | `down` keeps data | `down --volumes` when disposable and isolated | Never auto-delete volumes |

**Never push a dev override file to production just because it is convenient.** Dev files commonly publish local ports, mount source trees, and alter log levels; CI needs unique project names and deterministic test fixtures. Each environment needs an independently reviewed effective model.

### 43. Practice Exercises

**Exercise 1 — Compose and Engine.** On one machine, `docker --version` works yet `docker compose version` fails; on another, `docker compose version` works yet `docker info` fails. Diagnose both layers.

**Exercise 2 — `version: "3.8"`.** Why can't adding this `version` line ensure every developer runs the same Compose v2 version? Describe proper version management.

**Exercise 3 — File selection.** A developer runs `docker compose up` without `-f`, while CI runs `-f compose.yaml`. A private `compose.override.yaml` sits on the developer's machine. Explain the resulting divergence.

**Exercise 4 — Merge order.** Base sets `LOG_LEVEL=info`; dev override sets `LOG_LEVEL=debug`. After `-f base -f dev`, which value takes effect? How do you verify?

**Exercise 5 — Ports.** Base already has `ports: 8080:8000`, and an override tries to "change" it to `18081:8000`. Why can multiple mappings appear instead of just the new one? What is a cleaner base design?

**Exercise 6 — `.env` and `--env-file`.** `env/dev.env` sets `APP_TAG=dev`, yet the shell exported `APP_TAG=ci`. Which value is used? Which command verifies the post-interpolation image reference?

**Exercise 7 — `env_file`.** Why does `services.api.env_file` differ from CLI `--env-file`? Through which mechanism does a service receive `DATABASE_HOST` inside its container?

**Exercise 8 — Paths.** An override sits at `overrides/compose.dev.yaml` yet contains `source: ./config/message.txt`. Against which directory should the path be checked under Compose's file-merge rules?

**Exercise 9 — Windows/Linux casing.** A file named `Message.txt` reads fine on a laptop yet Linux CI fails to find `message.txt`. What is the cause? Where should it be fixed?

**Exercise 10 — CRLF.** A shell script with a `/bin/sh` shebang is checked out with CRLF on Windows. Name a likely error inside a Linux container and a way to manage line endings via Git.

**Exercise 11 — Docker Desktop filesystems.** Why do named volumes and bind mounts differ in storage location, performance, and permission models? When should named volumes be used for databases?

**Exercise 12 — Loopback.** Why can't the API container use `127.0.0.1` to reach the Redis container? What is the right name/port on the Docker Compose network?

**Exercise 13 — Version contract.** Build a table listing minimum Compose version, pinned CI version, Docker Engine, OS/arch, and upgrade owner. Why avoid writing "install latest" as the sole policy?

**Exercise 14 — Config-only vs runtime.** `config --quiet` PASSES while Docker Engine is stopped. What evidence must be separated to claim the file is valid vs the runtime is ready?

**Exercise 15 — Dev/CI overlays.** Why did the lab put the published API port in `compose.dev.yaml` instead of `compose.yaml`? How does this help CI?

**Exercise 16 — CI exit status.** One-shot smoke exits 1, yet the cleanup `down` command succeeds. How do you preserve the failing exit code and avoid false-green jobs?

**Exercise 17 — Security review.** A PR adds `/var/run/docker.sock:/var/run/docker.sock:ro` to a test runner service. Why is this not just a harmless path change, and why does `:ro` fail to make the Docker API read-only?

**Exercise 18 — Image platform.** A Compose file parses on both amd64 and arm64 machines, yet the registry image only has `linux/amd64`. Why is `config --quiet` insufficient to prove runtime validity?

**Exercise 19 — GitHub Actions runner.** A workflow uses `ubuntu-latest` and merely prints the version to logs. Is the Compose plugin pinned yet? Explain how to control the runner/toolchain.

**Exercise 20 — Redis data.** Dev and CI use separate project names, yet a developer runs `down --volumes` on the dev project. Why is dev data lost even though CI remains unaffected? What is the right cleanup?

### 44. Answer Guidelines and Grading Criteria

| Exercise | Core points required |
|---|---|
| **1** | Missing Compose plugin differs from unreachable daemon/context |
| **2** | `version` is historical format; govern plugin versions via contract/toolchain and CI |
| **3** | Local default override may be loaded; explicit CI `-f` ignores it |
| **4** | `debug`; run `config` to inspect merged mapping |
| **5** | Ports merge by uniqueness rules; keep base unpublished |
| **6** | Shell env can outrank `--env-file`; check with `config --images` |
| **7** | CLI `--env-file` feeds interpolation; service `env_file` injects container runtime env |
| **8** | Against first/base Compose file and project directory in standard merge workflows |
| **9** | Case sensitivity differs; fix exact filename/path, commit via Git and Linux CI |
| **10** | CRLF can become `/bin/sh^M`; use gitattributes `eol=lf` for shell scripts |
| **11** | Bind uses host paths/file sharing; named volumes managed by daemon; DBs usually use volumes |
| **12** | `127.0.0.1` is container loopback; call `cache:6379` via Docker DNS |
| **13** | Tested versions, no drifting `latest`; clear owner, upgrade, and rollback |
| **14** | `config` validates model; `docker info`/`up`/health verify daemon/runtime |
| **15** | CI avoids published host ports or having to strip extra mappings |
| **16** | Capture `up` exit code, run best-effort cleanup, exit with original code |
| **17** | Socket is the control plane; RO mount does not filter Docker API methods |
| **18** | Parser neither pulls nor executes images; needs manifest/arch/runtime tests |
| **19** | Not pinned; use controlled runner/toolchain versions and automated checks |
| **20** | Named volumes are project resources; `down --volumes` can wipe dev data |

These answers serve as discussion criteria, not universal scripts. For security, data, and production impact, evaluate against host privileges, backups, and specific organizational policies.

### 45. Checklist Before Merging Compose Changes

- [ ] Team has recorded a real **minimum-supported Compose v2** and CI-tested version.
- [ ] I distinguish Compose CLI from Docker Engine and Docker context.
- [ ] I do not use top-level **version: "3.8"** to pretend the plugin is pinned.
- [ ] I verified version/toolchain against the project's support matrix.
- [ ] I know which Linux/macOS/Windows setups the team officially supports.
- [ ] I verified images carry platforms matching amd64/arm64 daemons.
- [ ] I pass explicit **-f** in a consistent order.
- [ ] I do not rely on uncommitted personal `compose.override.yaml` files.
- [ ] I check **COMPOSE_FILE** and **COMPOSE_PROJECT_NAME** if unexpected configs are picked up.
- [ ] I pass **--env-file** explicitly and check for overriding shell variables.
- [ ] I distinguish CLI **--env-file** from service **env_file**.
- [ ] I never put secrets into committed `.env` files or public config output.
- [ ] I run **config --quiet** for both dev and CI file sets.
- [ ] I check **config --services** and **config --images**.
- [ ] I review the effective model: ports, environment, volumes, dependencies, healthchecks.
- [ ] I inspect bind source paths after Compose resolves them.
- [ ] I check exact filename casing, encoding, and LF for Linux scripts.
- [ ] I understand UID/GID and file sharing can differ across Docker Desktop/WSL/Linux.
- [ ] I never hardcode container IPs or `host.docker.internal` in place of service DNS.
- [ ] I do not publish Redis/cache in CI just for smoke tests.
- [ ] I use a CI one-shot test with a real exit code and health dependency.
- [ ] I never let cleanup mask a failing exit code.
- [ ] I never run untrusted PR code on a shared production Docker daemon.
- [ ] I never mount the Docker socket into test services arbitrarily.
- [ ] I use **down --volumes** only on isolated, disposable CI projects.
- [ ] I know a valid config does not prove daemon/registry/runtime/backup safety.
- [ ] I have a test/upgrade/rollback plan before changing the Compose plugin or Engine.

### 46. Finishing the Lab and Preserving Volumes

Stop local dev if still running:

~~~bash
docker compose \
  -p team-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

Stop local CI if containers remain:

~~~bash
docker compose \
  -p team-ci --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  down
~~~

Both commands **preserve named volumes** by default. If real CI runs with unique project names and disposable data, pipeline cleanup may use **down --volumes** per verified permissions; **never repeat that data-deleting command on dev/staging/production projects**.

**Never run host-wide prunes to fix tool version errors or config drift.** Fix the exact parser, file set, environment, or host path while protecting existing data.

### 47. Summary

Standardizing Docker Compose across a team is more than asking everyone to install the same app. It means aligning a **Compose plugin/Engine support contract**, **the same Git revision**, **file merge order**, **interpolation inputs**, **project identity**, and **semantically equivalent attributes** across Linux/macOS/Windows/CI.

The lab used a shared **compose.yaml** for a Python API and Redis, a read-only bind-mounted config file, **compose.dev.yaml** publishing the API only on loopback, **compose.ci.yaml** adding an internal smoke test, and two non-secret env files. You can now validate **config before up**, catch wrong images/ports/paths, run dev smoke tests, and return accurate CI exit codes.

**Expected outcome:** You can explain why "works on my machine" is not team reproducibility, establish a tested Compose version contract, and use **docker compose config + integration smoke** to verify shared configurations across supported platforms/runners — without trading off data safety, Docker privileges, or host security just to make a config pass.
