# Recognizing Bind Mounts Dependent on the Docker Daemon Host Filesystem

> **Chapter:** Multi-environment Management  
> **Module:** DEVOPS_DOCKER_COMPOSE — Use Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; practice building reproducible development or integration-testing stacks, and handling dependencies, secrets, persistent data, and runtime issues.

On a laptop, a Docker Compose application reads its config file thanks to `./config:/app/config:ro`. When moving that exact `compose.yaml` to a CI machine, a remote server, or Docker Desktop running through a different backend, the container suddenly reports `No such file or directory`, reads the wrong data, or receives an empty directory where a file was expected. Why do the exact same source code, image, and YAML produce different results?

The reason usually lies in the **bind mount**: it connects a path on **a filesystem accessible to the Docker daemon** to a path inside the container. Unlike source code packaged inside an image or a Docker-managed named volume, a bind mount **depends on the machine, path, file existence, permissions, and filesystem-sharing mechanism at runtime**. The Docker CLI/Compose client may execute on one machine while the Docker daemon runs on another; the two places do not inherently share the same filesystem.

Example:

```yaml
services:
  api:
    image: example/api:demo
    volumes:
      - ./config:/app/config:ro
```

This is only a syntax example, not a runnable image. `./config` does not mean Docker automatically uploads the folder on your laptop to every remote Docker host. Compose applies **relative path** resolution rules and checks deployment context; ultimately, the container sees only contents mounted from a source that **the daemon/runtime can actually access**.

This lesson guides you through tracing paths from a Compose file to host mounts, distinguishing local Docker Engine, Docker Desktop/WSL, remote contexts, and CI/Docker-in-Docker; explaining risks of short syntax auto-creating directories; building a reproducible read-only lab; and providing criteria for choosing bind mounts, named volumes, images, configs/secrets, or file syncing mechanisms. The goal is **never mistaking a stack that runs on a personal machine for a stack portable across environments**.

## 1. Objectives and Prerequisites

After this lesson, you can:

1. Explain how **the Docker daemon's filesystem** differs from the filesystem of the terminal running Docker CLI.
2. Distinguish **bind mounts** from **named volumes**, **image contents**, **tmpfs**, **configs/secrets**, and file sync.
3. Understand that relative paths in Compose normalize relative to **the base Compose file/project directory**, rather than always the terminal directory or override directory.
4. Recognize why relative bind paths are not a reliable default for **non-local deployments**.
5. Use **long syntax** with `type: bind`, `source`, `target`, `read_only`, and `bind.create_host_path: false` to control mount sources.
6. Inspect `docker context`, `docker compose config`, `docker inspect .Mounts`, file existence, and read permissions **without deleting data to experiment**.
7. Explain differences across Docker Desktop, Linux VMs, WSL2, Windows paths, remote SSH/TCP daemons, and Docker-in-Docker.
8. Practice with a lab using a read-only `fixtures` directory, observing the same image reading different data based on host source location.
9. Analyze risks of mounting the Docker socket, home directories, secrets, UID/GID permissions, SELinux, and files masked by mounts.
10. Choose appropriate designs for local development, CI integration tests, staging, and production, with a pre-deploy risk checklist.

**Prerequisites:** Running Docker Engine or Docker Desktop with Linux containers, Docker Compose V2, and a terminal:

```bash
docker compose version
docker version
docker context show
```

The lab uses `python:3.12-alpine`; registry connectivity is needed the first time to pull the image. Commands target Bash/WSL/macOS unless separate PowerShell examples are shown. Run the lab only on **an authorized local Docker daemon or Docker Desktop**, inside a mock data directory; remote daemons are used only for scenario analysis, **never test with unowned host paths**.

## 2. Correct Mental Model: CLI/Compose Client Differs From Docker Daemon

### 2.1. The two sides can reside on different machines

```text
MACHINE A: where you run terminal/Compose
  /home/alice/repo/compose.yaml
  /home/alice/repo/fixtures/marker.txt
             |
             | Docker API: create container + mount configuration
             | (Unix socket / SSH / TLS TCP depending on context)
             v
MACHINE B: Docker daemon / Linux runtime
  Filesystem accessible to the daemon
  /srv/ci/fixtures/marker.txt   (may NOT exist)
             |
             | bind mount host source -> container target
             v
CONTAINER on machine B
  /fixtures/marker.txt
```

`docker compose` runs client-side to read Compose files and normalize configuration. Docker Engine creates containers and mounts via the **daemon/runtime**. A source path meaningful on machine A is not automatically created, copied, or synced to machine B.

When machines A and B are the same Linux host, the difference is hard to spot: files in your workspace also sit on the daemon's filesystem. When switching to a remote context, Docker-in-Docker, or a Docker Desktop VM, the assumption "both places are identical" breaks down.

### 2.2. Three layers to inspect separately

| Layer | Question | Evidence |
|---|---|---|
| **Compose file** | What is written for `source`, and what are relative paths based on? | YAML file, `-f`, `--project-directory` |
| **Resolved Compose model** | How did Compose resolve source/target/type/flags? | `docker compose ... config`, `config --format json` in authorized environments |
| **Runtime mount** | Which source did the container actually mount, and is it read-only? | `docker inspect .Mounts`, data and permission checks |

A `docker compose config --quiet` exit code 0 means only that Compose accepted the model within its validation scope; **it does not guarantee the host source exists, has the right contents, is readable, or matches across machines**.

### 2.3. Docker Desktop is a special case with a filesystem bridge

On Docker Desktop, the Linux daemon usually runs **inside a Linux VM/backend**. Docker Desktop implements **file sharing from host/WSL into the daemon environment**, letting laptop workspace mounts work as if the daemon were on the same machine. This is a product-supported mechanism, **not a rule that every remote Docker daemon can read client files**.

If a path is unshared, the backend changes, the WSL distro/path is incompatible, permissions block access, or file sync lags, bind mounts can behave differently from a local Linux Docker Engine.

## 3. How Bind Mounts Differ From Other Storage Types

### 3.1. Comparison table by data ownership

| Mechanism | Primary data source | Portable across hosts? | Best-fit use cases |
|---|---|---|---|
| **Bind mount** | Specific path on host/daemon filesystem | **Not automatically**; other hosts must hold matching source | Dev source code, existing fixtures, managed host configs |
| **Named volume** | Data managed by Docker/volume driver | Compose model is more portable, **volume contents do not auto-move** | PostgreSQL/broker data, state surviving recreates |
| **Anonymous volume** | Docker-created volume without a stable Compose name | Harder to manage lifecycle | Temporary data required by images/runtimes |
| **Image content** | Files packaged into image at build time | **Distributable with image digest** | Code, static assets, fixed tested fixtures |
| **tmpfs** | Runtime temporary memory, not bound to host disk | Contents are non-persistent | Scratch / sensitive temporary data per policy |
| **Compose configs** | Files/configs provisioned to services | Backend-dependent; sources still need management | Non-sensitive configuration |
| **Compose secrets** | Secrets provisioned to services, usually as files | Source/runtime-dependent; **not a vault on its own** | Runtime passwords/tokens/certificates |
| **Compose Watch sync** | Client workspace synced into container while watcher runs | Watcher/daemon and runtime dependent | Dev hot-reload, not production artifacts |

**Core point:** Named volumes avoid hardcoding laptop source paths in YAML, yet actual data still lives on **a Docker host/volume backend**. Regular `docker compose down` usually keeps named volumes; other projects or hosts do not automatically share that data. Moving data requires backups/restores, replication, or dedicated volume drivers.

### 3.2. Mounts can shadow files already inside the image

Suppose a Dockerfile creates `/app/config/default.yaml`, while Compose mounts a host folder at `/app/config`:

```yaml
services:
  api:
    image: example/api:demo
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
```

At runtime, host source contents appear at `/app/config`, **masking** the contents packaged inside the image at that mount target. If host `./config` is empty or missing files, the app can report "`default.yaml` not found" even though the built image contains it.

Do not keep rebuilding the image endlessly if a mount still shadows it. Inspect mounts/source paths, or remove the mount when the app should use image config.

### 3.3. A bind mount is not a "one-time copy"

A bind mount looks directly into the shared source filesystem; host edits can be seen by the container **without rebuilding the image**. However, timing and consistency of file events/hot-reload vary across local Linux, Docker Desktop, network filesystems, and toolchains.

**Host file changes** do not mean the app automatically reloads config: servers can cache data in RAM, need watchers/restarts, or require recreating the container if the mount path changed. With Docker Desktop and WSL, file sharing/filesystem events require practical verification.

## 4. `volumes` Structure: Look at `source` Rather Than Guessing by Name

### 4.1. Short syntax

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - ./fixtures:/fixtures:ro
```

In this example:

- `./fixtures` is the **bind source** formatted as a relative host path.
- `/fixtures` is the **target path** inside the container.
- `ro` requests a read-only mount.
- The `./` prefix tells Compose this is a host path. In short syntax, `fixtures:/fixtures` is usually interpreted as a **named volume** named `fixtures`, not the `./fixtures` folder.

Short syntax is concise yet carries a hazard: for compatibility, Compose may **auto-create a missing source directory** for short-syntax bind mounts. A typo like `./fixture` instead of `./fixtures` can create an empty directory on the host and trigger confusing app errors.

### 4.2. Long syntax controls host path creation

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

Meaning:

| Field | Role |
|---|---|
| `type: bind` | Explicitly declares a host filesystem source, not a named volume |
| `source: ./fixtures` | Source path normalized by Compose relative to base path |
| `target: /fixtures` | Path exposed inside the container |
| `read_only: true` | Container cannot write through the mount per runtime config |
| `bind.create_host_path: false` | **Refuses to auto-create** a missing host source path |

This is a strong choice for pre-existing fixtures/configs: if the source is missing, fail fast rather than "fixing" it by creating an empty directory. Verify exact behavior on your running Compose/Engine version; **do not glance at `config --quiet` and assume the source was checked**.

### 4.3. Difference between mounting a file and mounting a directory

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./config/settings.json
        target: /app/settings.json
        read_only: true
        bind:
          create_host_path: false
```

If the expected source is a **file** yet is missing, short syntax can create a **directory** at the host source; the container then fails with errors like "not a directory" or misreads it. Long syntax `create_host_path: false` makes missing-file errors explicit.

Check both **object type** (file/directory/symlink) and permissions, not merely `Path.exists()`. A directory named `settings.json` is not a valid JSON file.

### 4.4. `read_only` protects the mount, not the entire container

```yaml
services:
  web:
    image: python:3.12-alpine
    read_only: true
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

These two flags have different scopes:

- **Service-level** `read_only: true` restricts writes to the container root filesystem.
- **Volume-mount-level** `read_only: true` restricts writes to that specific bind mount target.

A container with a read-only root filesystem can still write to **another writable mount**; conversely, a read-only mount does not make the entire root filesystem read-only. Audit every mount.

## 5. What Are Relative Paths in Compose Resolved Against?

### 5.1. Not automatically where the user is standing

Example:

```text
repo/
  deploy/
    compose.yaml
    fixtures/
      marker.txt
  scripts/
    run.sh
```

If `deploy/compose.yaml` contains:

```yaml
services:
  verify:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
```

then in standard local Compose mechanics, `./fixtures` resolves from **the base Compose file/project directory**, not automatically from `repo/scripts` just because you invoked the command inside `scripts`.

Thus:

```bash
docker compose -f ../deploy/compose.yaml config
```

executed in `repo/scripts` resolves source under `repo/deploy/fixtures`. To know for sure, inspect the **resolved model** and verify the source on the daemon instead of guessing.

### 5.2. With multiple `-f` files, the base is usually the first file

Suppose:

```text
repo/
  compose.yaml
  fixtures/
  deploy/
    compose.ci.yaml
```

In `deploy/compose.ci.yaml`:

```yaml
services:
  tests:
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
```

When running:

```bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml config
```

Compose files merge in order; relative paths across multiple files resolve relative to **the base file/project directory** per Compose rules, usually the first file, **not automatically relative to the override file's directory**. Hence `./fixtures` in the override resolves to `repo/fixtures`, not `repo/deploy/fixtures`.

`--project-directory` can override the base directory, making it another input to record in pipelines. For `-f -` reading stdin and edge cases, check documentation for your Compose version.

### 5.3. `volumes` merge rules can also surprise you

With multiple files, an override can replace or merge mounts by **target path** under Compose's unique-resource rules. Do not assume adding:

```yaml
volumes:
  - ./other:/fixtures:ro
```

creates an independent mount: overlapping target `/fixtures` must be inspected in **the merged output**. Audit all `services.*.volumes` after `config`, especially when switching between dev/staging/prod.

### 5.4. Relative host paths and non-local deployments

The Compose Specification notes that **relative host paths are supported only for deploying to a local container runtime**; implementations should reject relative host paths on non-local deployments per the spec. Therefore never design remote Compose deployments assuming `./fixtures` on a laptop turns into a source on a remote host.

Even if a CLI/daemon version permits some path form, verify **the daemon's actual filesystem** and data reproducibility rather than relying on incidental behavior.

## 6. Docker Context Decides Which Daemon Receives Commands

### 6.1. Inspect context before diagnosing

```bash
docker context show
docker context ls
docker info --format 'Name={{.Name}} OSType={{.OSType}}'
```

These commands tell you which daemon the CLI talks to. Someone might:

- Run Compose on a laptop whose context points to a Docker Engine over SSH.
- Run Docker CLI inside a CI container while the daemon runs in a Docker-in-Docker service.
- Run Docker Desktop with a Linux VM backend and file sharing.
- Run Docker CLI inside a WSL distro using Docker Desktop integration.

**Never switch Docker contexts or run `up`/`down` on a production context just to test a bind mount.** For critical environments, use the right approved context and prefer read-only checks first.

### 6.2. Why is `docker context ls` insufficient?

Context indicates the **daemon endpoint**; it does not prove:

- That the host source path exists.
- That the path currently holds the same contents as the client workspace.
- That UID/GID and Linux security policies permit reading.
- That Docker Desktop shared that directory into the VM.
- That file events/hot reload traverse the file-sharing layer.
- Whether the source is a symlink pointing outside the project.

Combine context checks with `docker compose config`, `docker inspect .Mounts`, and controlled file-read tests.

### 6.3. Remote daemon over SSH example

Suppose a Docker context named `build-remote` points to Linux server B. Compose uses an absolute bind:

```yaml
services:
  tests:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: /srv/ci-fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

`/srv/ci-fixtures` must exist with the right data **on a filesystem accessible by daemon B**. It is not a `/srv/ci-fixtures` path that exists only on laptop A. If data must be synced, use a **managed preparation/upload/checkout step on host B**, package fixtures into an image, or use storage with clear ownership.

Do not swap in your laptop's `/home/alice/repo` expecting Docker SSH to copy all files automatically. The Docker mount API is not a workspace-transfer API.

## 7. Docker Desktop, Windows, and WSL2: Identical-Looking Paths May Differ in Source

### 7.1. Docker Desktop shares filesystems via a VM

Docker Desktop typically runs its Linux daemon inside a VM/backend. When binding a folder on Windows/macOS/WSL, Docker Desktop maps host paths through its file-sharing layer into the Linux environment.

This explains why `./src:/app/src` usually works on a laptop even though the daemon does not run directly on the Windows/macOS host filesystem. Keep in mind:

- An unshared directory may be denied.
- File access over shared mounts can be slower than native Linux filesystems, especially with thousands of small files.
- File watchers/`inotify` or case sensitivity may differ.
- Permissions, symlinks, executable bits, and ownership may map differently across the backend.
- Moving that same Compose file to a **remote Linux daemon without Desktop file sharing** can behave completely differently.

Never treat Docker Desktop file sharing as automatic portability for remote production.

### 7.2. Windows paths and Linux container paths

Example Windows host source:

```text
C:\Users\alice\repo\fixtures
```

Inside a Linux container, the target remains a Linux path:

```text
/fixtures
```

When passing Windows paths in Compose, pay attention to colons, backslashes, quoting, and how Docker Desktop/Compose parses paths. Long syntax is usually clearer than short syntax for complex host paths.

**Structure-only** illustrative example:

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: "C:\\Users\\alice\\repo\\fixtures"
        target: /fixtures
        read_only: true
```

Never copy example paths verbatim to another machine: usernames, drives, backends, and sharing permissions differ. When working directly inside WSL, prefer POSIX paths inside the distro filesystem if that is your real workspace and integration is properly configured.

### 7.3. WSL distro paths vs. `/mnt/c` paths

On WSL2, a project might live at:

```text
/home/alice/project
```

or on the Windows drive:

```text
/mnt/c/Users/alice/project
```

Same repository, different actual storage locations; performance, permissions, and file events can differ. For Linux container build/test workflows with heavy small-file I/O, keeping source inside the WSL distro filesystem is often faster than crossing into NTFS via `/mnt/c`, depending on workload and Docker Desktop version.

Do not inspect only `compose.yaml`; check the actual workspace, context, and post-normalization mount source.

### 7.4. Case sensitivity and line endings

A file `Settings.json` on a case-insensitive filesystem may "appear to work" when code looks up `settings.json`, yet fail on a case-sensitive Linux filesystem. Similarly, scripts with CRLF or missing executable bits behave differently.

These are **filesystem differences**, not Docker Compose automatically fixing filenames. Standardize naming/casing and line endings, and test on a runtime closely matching production.

## 8. CI/CD: A Runner Checkout Does Not Mean the Daemon Sees the Checkout

### 8.1. CI using a local Docker Engine

A Linux CI runner with Docker Engine running directly on the runner host typically checks out code at a path like:

```text
/home/runner/work/repo/repo
```

When Compose resolves `./tests/fixtures` from the checkout, the source sits on **the same filesystem as the daemon** and bind mounts work.

Still, avoid hardcoding `/home/runner/work/repo/repo` in YAML across CI providers. Use relative paths with **an explicit base Compose file**, verify sources, and keep customer data/secrets out of fixtures.

### 8.2. CI using Docker-in-Docker

```text
CI job container
  /builds/repo/fixtures
       |
       | Docker API to docker:dind service
       v
DinD daemon container
  separate filesystem, may NOT contain /builds/repo/fixtures
       |
       v
App/test container created by DinD
  /fixtures -> DinD daemon's source
```

When the Docker daemon runs inside another container/VM, the CI job workspace **is not automatically shared** with the daemon. Mounting a path that exists only inside the job container causes the daemon to fail to read it or create an empty path in its own filesystem (depending on syntax/config).

Solutions require explicit design:

- Configure a **shared workspace mount** between runner and daemon if architecture and security policy allow.
- Bake reviewed static fixtures into a **test image** at build time.
- Copy/seed data into a **named volume** via an init job on that daemon, controlling permissions and data.
- Use a shared storage/backend provisioned to both sides with clear paths and ownership.
- Consider runners using local Docker Engine / ephemeral VMs if simpler and safer.

**Never** set `privileged: true` or mount the production Docker socket just to bypass file-path errors without evaluating the blast radius.

### 8.3. CI using a remote Docker context

Compose may run on a client runner while the daemon runs on another host. In that case:

- Relative bind paths may be rejected by Compose as non-local deployments.
- Absolute paths are evaluated on the daemon/runtime host, not "absolute on the laptop" as the author intended.
- Runner checkouts are not automatically uploaded to the remote host.
- Separate project names do not solve missing files or permissions.

**Recommendation:** For remote deployments, design Compose services around **verified image digests**, policy-provisioned named volumes/configs/secrets, and keep local source/fixture bind mounts out of production models.

## 9. Risks When Source Paths Are Missing or Wrong Type

### 9.1. Auto-creating an empty directory masks bugs

Suppose an app expects `/app/settings.yaml` to be a file, yet the config reads:

```yaml
services:
  app:
    image: example/app:demo
    volumes:
      - ./conf/settings.yaml:/app/settings.yaml:ro
```

If `./conf/settings.yaml` does not exist, short syntax can auto-create a **directory** at the source. The app then fails with `Is a directory` or Docker fails to mount incompatible types. A host configuration bug looks like an app/image bug.

Switch to:

```yaml
services:
  app:
    image: example/app:demo
    volumes:
      - type: bind
        source: ./conf/settings.yaml
        target: /app/settings.yaml
        read_only: true
        bind:
          create_host_path: false
```

Now a missing source path becomes **a caught error**, instead of silently creating a folder.

### 9.2. Path exists, yet contains the wrong data

`./config` may exist on dev, staging, and CI, yet:

| Machine/daemon | Contents of `./config` | Effect |
|---|---|---|
| Dev laptop | Files with dev endpoints | App hits dev DB |
| CI runner | Empty or test fixtures | App fails / runs different mode |
| Staging | Stale files from prior deploy | App may use outdated credentials/config |
| Remote prod | Different folder with same name | Risk of reading wrong service/secret |

**Path existence does not prove matching content.** For critical configs, verify checksums/versions/provenance, schemas, and permissions; prefer packaging into images or managed configs/secrets rather than arbitrary host files.

### 9.3. Symlinks can alter the mounted data scope

A path appearing inside a repository may be a symlink pointing outside the workspace. How the daemon/runtime handles source symlinks depends on mount mechanisms, namespaces, and platforms. Reviewers must inspect **canonical/real paths and ownership** to prevent pointing at `/etc`, home directories, or unintended secrets.

Never use symlinks to bypass security policies when a host path is unshared; use properly governed valid paths.

## 10. UID/GID Permissions, Rootless, SELinux, and Mount Flags

### 10.1. Host file permissions still apply

On local Linux Docker Engine, container processes run with UID/GID per kernel/user-namespace models. Example:

```yaml
services:
  reader:
    image: python:3.12-alpine
    user: "65534:65534"
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

If the host directory grants read/execute only to UID 1000 while user 65534 lacks access, the app hits `Permission denied` even though the source path exists. Never "fix" this with `chmod -R 777` across the repository or switching the app to root without evaluation.

Controlled fixes: set proper ACL/permissions on fixtures, mount read-only, align image/app UID, use an init copy with managed permissions, or move data into images/config mechanisms. With Docker Desktop/rootless/`userns-remap`, UID/GID mappings can differ — verify at runtime.

### 10.2. `ro` does not protect the host from every risk

`read_only: true` blocks writes through the mount, yet:

- The app can still **read/exfiltrate** data inside the source that it has permission to read.
- A container with network egress can leak readable contents.
- The mount target can shadow image files and make the app read the wrong config.
- Other mounts may remain writable; rootfs may not be read-only.
- Anyone with Docker daemon access typically holds very high host privileges; a read-only mount on one service does not replace daemon security.

Therefore never bind mount `$HOME`, SSH directories, cloud credentials, or the Docker socket into ordinary apps, even `:ro`, without explicit justification and approved controls.

### 10.3. Docker socket is an especially dangerous case

```yaml
# ILLUSTRATIVE RISK EXAMPLE ONLY; DO NOT START.
services:
  debug:
    image: alpine:3.20
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Mounting the Docker socket lets the container talk to the Docker API if socket permissions allow. `:ro` restricts only filesystem writes on the mount; it **does not make API calls over the Unix socket read-only**. Control over the daemon can escalate to host control. Use controlled managed builder/agent solutions instead of casually mounting the socket.

### 10.4. SELinux `z`/`Z` is not a universal default

On SELinux-enabled Linux hosts, containers can be blocked from reading/writing bind paths even when Unix permissions look right. Docker supports relabeling options for bind mounts in suitable environments, such as `z`/`Z`, or managed SELinux policies.

**Warning:** Relabeling changes security labels on host files and can break other services; never blindly test it on `/home`, `/usr`, `/etc`, or system directories. Syntax/behavior depends on platform, Compose/Engine, and mount mode; follow your host operations team's guidance first.

### 10.5. Mount propagation and nested mounts

On Linux, a source directory can contain sub-mounts. Docker offers bind propagation options such as `rprivate`/`rshared`, yet support varies by host, mount, Docker Desktop, and kernel. **Never assume** containers automatically see nested mounts added after container startup.

For ordinary use cases (source/configs/fixtures), changing propagation is unnecessary. If nested mounts are needed, design and audit them specifically rather than granting broad privileges just to make a simple test pass.

## 11. Lab: Reading a Bind-Mounted Fixture From the Local Docker Daemon Host

This lab uses **two services sharing the same image**:

- `viewer`: static HTTP server reading a file from `./fixtures` bind mount, publishing HTTP only on `127.0.0.1:18088` of **the host running the daemon**.
- `verify`: one-shot test under the `test` profile reading `/fixtures/marker.txt` and exiting 0 when properly formatted.

Both use **long syntax** with `create_host_path: false` and read-only mounts. No databases, named volumes, Docker socket, secrets, privileged mode, or global cleanup are used.

**Safety conditions:** Practice on an authorized local Docker Engine or Docker Desktop in a new `compose-bind-host-lab` folder, never targeting a remote production daemon. If port `18088` is busy, choose another `HOST_PORT` and check the model before starting. Lab data is solely the string `origin=...`.

### 11.1. Directory structure

```text
compose-bind-host-lab/
  compose.yaml
  fixtures/
    marker.txt
```

In Bash:

```bash
mkdir -p compose-bind-host-lab/fixtures
cd compose-bind-host-lab
printf 'origin=host-a\n' > fixtures/marker.txt
```

In PowerShell:

```powershell
New-Item -ItemType Directory -Force compose-bind-host-lab/fixtures
Set-Location compose-bind-host-lab
Set-Content -Path fixtures/marker.txt -Value "origin=host-a" -Encoding ascii
```

`Set-Content` writes ASCII test data to avoid BOM differences. On Linux, directories/files inherit default user/umask permissions; ensure the non-root container user can **read** the file. Never alter permissions of real data.

### 11.2. Complete `compose.yaml` file

```yaml
services:
  viewer:
    image: python:3.12-alpine
    user: "65534:65534"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - "0.0.0.0"
      - --directory
      - /fixtures
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${HOST_PORT:-18088}:8000"
    restart: "no"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/marker.txt',timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 3s

  verify:
    image: python:3.12-alpine
    profiles:
      - test
    user: "65534:65534"
    read_only: true
    cap_drop:
      - ALL
    command:
      - python
      - -c
      - |
        from pathlib import Path

        p = Path("/fixtures/marker.txt")
        data = p.read_text(encoding="utf-8").strip()
        assert data.startswith("origin="), "invalid fixture content"
        print("FIXTURE_OK:", data, flush=True)
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
    restart: "no"
```

**Explanation:**

| Configuration | Effect |
|---|---|
| `source: ./fixtures` | Depends on an existing directory at base Compose path, accessed by daemon/runtime |
| `target: /fixtures` | Path used inside Linux container |
| `create_host_path: false` | Refuses to silently create an empty source directory |
| `read_only: true` on mount | Permits reading directory only via mount |
| `read_only: true` on service | Restricts writes to container root filesystem |
| `user: "65534:65534"` | Non-root process; host must grant appropriate read access |
| `profiles: [test]` | `verify` runs only when intentionally selected in the lab |
| `ports: 127.0.0.1...` | Publishes `viewer` solely to Docker host loopback |
| `restart: "no"` | Does not mask failures in a restart loop |

The image is pulled from the registry if absent. It **does not contain `marker.txt`**: that data lives in `fixtures` on the host filesystem, visible via the bind mount.

### 11.3. Verify paths and data before starting

In Bash, inside the lab directory:

```bash
pwd
test -d fixtures
test -f fixtures/marker.txt
cat fixtures/marker.txt
docker context show
docker compose -p bindproof-a -f compose.yaml config --quiet
```

In PowerShell:

```powershell
Get-Location
Test-Path -Path fixtures -PathType Container
Test-Path -Path fixtures/marker.txt -PathType Leaf
Get-Content fixtures/marker.txt
docker context show
docker compose -p bindproof-a -f compose.yaml config --quiet
```

Do not check only `config --quiet`; confirm the file is the right type and holds the prepared mock contents. If the Docker context points to an unapproved remote daemon, **stop before `up`**.

### 11.4. Inspect the resolved bind source from Compose

Only in a lab **without secrets**, print the model:

```bash
docker compose -p bindproof-a -f compose.yaml config
```

Check `services.viewer.volumes`. Compose displays `source` expanded to **an absolute path on the local system** based on the base Compose directory. That is the path Compose intends to pass to the runtime; **it is not proof** it exists on a remote Docker daemon.

In real projects, `docker compose config` can display passwords, connection URLs, or sensitive host paths. Never upload raw output to public CI logs/tickets; prefer inspecting **only mounts** in an authorized environment.

### 11.5. Run `viewer` from the existing image

```bash
docker compose -p bindproof-a -f compose.yaml up -d viewer
docker compose -p bindproof-a -f compose.yaml ps -a
docker compose -p bindproof-a -f compose.yaml logs --no-color --tail=30 viewer
```

Expect `viewer` to listen on host port 18088 and serve the demo file over HTTP. From **the exact host publishing the port**:

```bash
curl -fsS http://127.0.0.1:18088/marker.txt
```

Expected output:

```text
origin=host-a
```

In PowerShell:

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:18088/marker.txt"
```

**Remote context note:** `127.0.0.1:18088` on the client machine **does not** automatically forward to a remote Docker daemon's loopback. The lab assumes a local/Desktop daemon with forwarding configured. With a remote daemon, design proper endpoint access using firewalls/TLS/SSH tunnels; never open public ports just to "test quickly."

### 11.6. Inspect runtime mounts via `docker inspect`

Fetch the `viewer` container ID:

```bash
viewer_id="$(docker compose -p bindproof-a -f compose.yaml ps -q viewer)"
test -n "$viewer_id"
docker inspect --format '{{json .Mounts}}' "$viewer_id"
```

In the output, note:

```text
Type:        bind
Source:      <host source path used by the daemon>
Destination: /fixtures
RW:          false
```

This is a **summary of field meanings**, not a verbatim JSON blob. Actual output includes `Propagation` and additional fields. `RW=false` indicates the container mount is configured read-only; `Source` is the actual path Docker reports for the mount.

Inspect user and read-only rootfs without dumping full environments:

```bash
docker inspect --format \
  'user={{.Config.User}} readonly_rootfs={{.HostConfig.ReadonlyRootfs}}' \
  "$viewer_id"
```

Expect `user=65534:65534` and `readonly_rootfs=true`. Still, those values do not guarantee the app can read every file if Unix permissions/SELinux block access.

### 11.7. Modify the host file without rebuilding the image

From **the lab directory** on the host:

```bash
printf 'origin=host-a-updated\n' > fixtures/marker.txt
curl -fsS http://127.0.0.1:18088/marker.txt
```

Expected:

```text
origin=host-a-updated
```

The lab's HTTP server reads the file on each request, so the update appears immediately without rebuilding or recreating the container. Another app that caches data, keeps an open file descriptor, or uses its own reload mechanism **might not** see similar changes; in that case, diagnose the app and file sharing rather than assuming bind mounts are broken.

In PowerShell:

```powershell
Set-Content -Path fixtures/marker.txt -Value "origin=host-a-updated" -Encoding ascii
Invoke-WebRequest -Uri "http://127.0.0.1:18088/marker.txt"
```

### 11.8. Run one-off `verify` in a separate container

```bash
docker compose -p bindproof-a -f compose.yaml --profile test run --rm verify
```

Expected:

```text
FIXTURE_OK: origin=host-a-updated
```

The `verify` check reads **the same daemon source path** as `viewer`; this separates "HTTP routing broke" from "the file is actually unreadable inside containers."

`run --rm` deletes the one-off container on completion while `viewer` keeps running; use `down` at the end of the lab to clean up the whole project.

## 12. Testing Missing Source: Fail Explicitly Instead of Creating an Empty Folder

This step is **optional**, done strictly with the **lab's** `fixtures` folder after stopping `viewer`. Never delete or rename source paths on a stack serving real data.

### 12.1. Stop the lab project first

```bash
docker compose -p bindproof-a -f compose.yaml down
```

### 12.2. Temporarily move the lab's fixture directory

In Bash:

```bash
mv fixtures fixtures.parked
```

In Windows PowerShell use `Rename-Item -Path fixtures -NewName fixtures.parked`. Rename only the test folder just created; never touch directories outside the project.

### 12.3. Try running with the missing source

```bash
docker compose -p bindproof-a -f compose.yaml --profile test run --rm verify
```

**The command is expected to fail** because `./fixtures` does not exist and `create_host_path: false`. Exact error messages vary by Compose/Engine version, yet the source must not silently turn into an empty directory. This error is **the expected test outcome**, not a learner mistake.

Check the host:

```bash
test ! -e fixtures
test -d fixtures.parked
```

If the Docker runtime unexpectedly created `fixtures`, stop the experiment, inspect **the resolved model / `create_host_path` support** and ownership before acting; do not delete a directory unless sure it was created by the lab.

### 12.4. Restore the fixture

In Bash:

```bash
mv fixtures.parked fixtures
docker compose -p bindproof-a -f compose.yaml --profile test run --rm verify
```

Expect the final check to pass. In PowerShell, use `Rename-Item -Path fixtures.parked -NewName fixtures`. If the file is still missing or permissions fail, check `fixtures/marker.txt` rather than switching to short syntax to "create it for you."

## 13. Testing Two Different Project Paths on the Same Docker Engine

A relative Compose file can **travel with a project directory** when moving a repository, yet the data read still depends on the host directory it points to. Test this on the same local daemon, **never on a remote host**.

### 13.1. Create a second project copy with a different fixture

From `compose-bind-host-lab`, in Bash:

```bash
mkdir -p ../compose-bind-host-lab-b/fixtures
cp compose.yaml ../compose-bind-host-lab-b/compose.yaml
printf 'origin=host-b\n' > ../compose-bind-host-lab-b/fixtures/marker.txt
```

This **creates a fresh test folder alongside the lab folder**, without copying databases or real data. In PowerShell, create the folder, copy `compose.yaml`, and write `fixtures/marker.txt` with `Set-Content -Encoding ascii`.

### 13.2. Run from the new folder with a different project/host port

In Bash:

```bash
(
  cd ../compose-bind-host-lab-b
  HOST_PORT=18089 docker compose -p bindproof-b -f compose.yaml up -d viewer
  docker compose -p bindproof-b -f compose.yaml ps -a
  curl -fsS http://127.0.0.1:18089/marker.txt
)
```

Expected:

```text
origin=host-b
```

Both projects use the same `python:3.12-alpine` and the same base Compose model, yet bind-mount sources are **two different host directories**. That is the essence of host-dependent configuration.

To observe A and B concurrently, restart A on port 18088, then compare both `Source` values in `docker inspect .Mounts`. Do not compare only image IDs: identical images **do not** guarantee identical host mount contents.

### 13.3. Clean up both projects and lab data in a controlled manner

```bash
docker compose -p bindproof-a -f compose.yaml down
(
  cd ../compose-bind-host-lab-b
  HOST_PORT=18089 docker compose -p bindproof-b -f compose.yaml down
)
```

`down` stops/removes containers and networks for the exact project, yet **does not delete** host `fixtures` folders or the `python:3.12-alpine` image. If removing lab folders later, verify the exact directories you created and delete only verified **mock data**; `docker system prune` is unnecessary.

## 14. Why a Source Path Valid on Machine A Still Fails on Machine B

### 14.1. Environment variation matrix

| Scenario | Intended `./fixtures` source | Real risk |
|---|---|---|
| Linux local Engine | Workspace shares daemon filesystem | Usually works, yet permissions/SELinux still matter |
| Docker Desktop macOS | Host path shared into Linux VM | Missing share permissions, I/O/file-event latency, path mapping |
| Docker Desktop Windows | NTFS/WSL path via backend | Case sensitivity, drive/path syntax, permission mapping |
| WSL2 Docker integration | Distro workspace or `/mnt/c` shared | Distro path vs. NTFS performance and file events differ |
| Docker SSH remote | Client source on laptop, daemon on server | Relative paths may be rejected; absolute source must exist on server |
| Docker-in-Docker CI | Checkout in job container, daemon in sibling service | Daemon does not automatically see checkout |
| CI runner local Engine | Runner checkout shares host with daemon | Relatively easy, yet checkout paths vary by job |
| Production image-only | Files baked in image, no host source bind | Independent of workspace, yet image/config must be managed |

### 14.2. Counterexample table for "same YAML"

Suppose two hosts both have:

```yaml
volumes:
  - ./fixtures:/fixtures:ro
```

What is guaranteed identical? **Only the intended mapping syntax** (if both Compose implementations accept it). What is **not proven**: source bytes, host permissions, SELinux labels, data update timing, path canonicalization, and source existence.

Hence "reusable Compose model" **differs from** "fully reproducible application state and filesystem dependencies."

## 15. When Should Bind Mounts Be Replaced With Another Option?

### 15.1. Dev source code: bind mount or Compose Watch

**Bind mounts** work well when:

- Local/Desktop Docker Engine can access the source.
- Developers edit code and want immediate feedback.
- No sensitive data or host paths outside the workspace are exposed.
- File-sharing performance and permissions are acceptable.

**Compose Watch** helps when you do not want to mount the whole workspace or need sync/rebuild rules under `develop.watch`. Still, watchers are a **development workflow**, require matching Compose/CLI versions, and do not turn a local workspace into a trusted production artifact.

Conceptual Watch example:

```yaml
services:
  app:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
        - action: rebuild
          path: ./Dockerfile
```

This is a **conceptual** fragment requiring a Dockerfile/source and reload-capable app, not standalone runnable. With remote daemons/Desktop, verify versions and sync support; never assume Watch solves every data-volume requirement.

### 15.2. Immutable fixtures for integration tests: bake into test image

Instead of mounting fixtures from a runner:

```dockerfile
FROM python:3.12-alpine
WORKDIR /tests
COPY fixtures/ /tests/fixtures/
COPY test_runner.py /tests/test_runner.py
CMD ["python", "/tests/test_runner.py"]
```

Structural example, not runnable since `test_runner.py` is omitted. After building/pushing **the test image by digest**, CI across hosts can pull the exact bytes of fixtures/test code without mounting client workspaces. Avoid baking secrets/personal test data into images; an image digest does not replace security controls.

### 15.3. PostgreSQL/broker and persistent data: named volumes

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

**Illustrative** fragment; PostgreSQL initially needs valid bootstrap/credential configuration. Named volumes let Compose manage data locations by project/driver instead of requiring `/home/alice/data`. However:

- Volumes hold **state specific** to one daemon/volume driver.
- Other hosts do not automatically hold equivalent volumes/data.
- Regular `docker compose down` usually preserves named volumes.
- `docker compose down --volumes` can delete data; never run indiscriminately.
- Backups/restores, permissions, and retention still need separate procedures.

### 15.4. Runtime configs and secrets

For non-sensitive config files:

```yaml
services:
  api:
    image: example/api:demo
    configs:
      - source: api_config
        target: /app/config.yaml

configs:
  api_config:
    file: ./config/api.yaml
```

This is a **structural example**; local Compose with `file:` still requires source files present at deploy time and may use internal mounts depending on implementation. It expresses **config intent and per-service grants**, without magically distributing client files across all daemons absent a management mechanism.

For secrets, use `secrets` and proper secret store/runtime injection. Local Compose secrets backed by host files also need source protection and do not automatically provide centralized encryption/rotation/auditing. In production, never bind mount an entire host credentials folder into an app to avoid proper secret provisioning.

### 15.5. Data shared across multiple hosts: requires a real storage layer

If two hosts need the same data, evaluate object storage, database services, shared filesystems/volume drivers, replication, or init/backup-restore per use case. Do not treat:

```yaml
volumes:
  - /srv/shared:/data
```

as "we have shared storage." `/srv/shared` can be **two completely separate local filesystems** on two hosts. Only when underlying storage is mounted/configured and permissions/locking/consistency are engineered is data genuinely shared.

## 16. Per-Environment Bind Mount Policy

### 16.1. Recommended matrix

| Environment | When to use bind mounts | What to avoid | Usually better option |
|---|---|---|---|
| **Local development** | Source code, mock configs, test fixtures | Home/SSH/cloud keys, Docker socket, overly broad RW mounts | Read-only binds, Watch sync, named volumes |
| **CI local daemon** | Verified checkout fixtures present on daemon host | Hardcoded runner workspace paths, cross-job data | Built test images, project-scoped volumes |
| **CI Docker-in-Docker** | Only sources explicitly shared with daemon | Assuming job filesystem = dind filesystem | Bake fixtures into images, seed volumes, controlled shared workspace |
| **Staging** | Host configs with clear ownership and provisioning/verification | Arbitrary source code binds outside releases | Image digests + configs/secrets |
| **Production** | Minimal approved host integrations with explicit permissions | Laptop workspaces, writable host roots, ad-hoc data paths | Images + managed storage/configs/secrets |
| **Remote Docker Engine** | Strictly managed daemon-host absolute paths | Relative client paths and illusions of auto-copy | Remote provisioning, artifact registries, named volumes |

These are **operational recommendations**, not a blanket rule that "bind mounts are always wrong in production." Some workloads require host paths (log collectors, devices, or special configs), yet need security reviews, ownership, permissions, and clear boundaries.

### 16.2. Never push full source code into production containers

A tested image can be masked by:

```yaml
services:
  api:
    image: registry.example.com/team/api:release
    volumes:
      - ./src:/app/src
```

If `./src` in staging/prod differs from build-time source, running code differs from the approved image. Then the image digest **is no longer sufficient proof of the executed code**. Keep source bind mounts out of non-dev workflows.

### 16.3. Audit paths after merging files and interpolation

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  --env-file env/prod.env \
  config --quiet
```

This is a **command template for projects containing those files**, not part of the lab. Also inspect the resolved model (only required mount fields, protected output). An override can introduce an unexpected bind mount, change sources, alter targets, or turn a mount writable; `config --quiet` is not a security policy gate.

## 17. Security: Treat Bind Mounts as Host Filesystem Access Grants

### 17.1. Mandatory questions before approving a bind mount

- **Why** does the service need to see this host directory/file?
- Is the source accessible to the daemon, and **on which host**?
- What does the path resolve/canonicalize to; are there symlinks or escapes outside the workspace?
- Is read-only sufficient, or is write access genuinely required?
- Which UID/GID does the container run as, and what permissions does it have on the source?
- Are there secret files, SSH keys, tokens, personal data logs, or backup volumes inside the source?
- Can the source be modified by other CI jobs or users?
- Does the mount target shadow important files inside the image?
- Are approved SELinux/AppArmor/userns/rootless adjustments needed?
- During rollback/recreate, do the source and contents remain right?

None of these can be answered just by reading a single line `./data:/data`.

### 17.2. Least privilege for the host filesystem

Prioritize in order:

1. Avoid mounting if the app can use image/config/secret abstractions.
2. Mount **only the smallest file or directory** necessary.
3. Prefer `read_only: true` whenever possible.
4. Set `create_host_path: false` to fail when sources are absent.
5. Use non-root UID/GID and explicit host ACLs/permissions.
6. Avoid mounting system paths, Docker sockets, devices, or secret directories.
7. Separate projects/volumes/runners when data has different trust levels.
8. Audit permissions and verify runtime mounts via `docker inspect`.

### 17.3. Never leak mount sources holding secrets into artifacts

`docker compose config` and `docker inspect .Mounts` can reveal **host paths**, even without printing file contents. Host paths can disclose account names, internal directory structures, or credential locations. Never post raw output to issues/public CI logs; filter fields and redact paths when needed.

Similarly, never mount sensitive log directories and `cat` them just to "verify." In this lab, only `origin=host-a`/`origin=host-b` are used so printing them is safe for learning.

## 18. Diagnostic Workflow When Mounts Read Wrong Data or Miss Files

### 18.1. Recommended investigation order

```text
App cannot find /fixtures/marker.txt?
    |
    +-- (1) Which daemon does the active Docker context target?
    |        docker context show / docker info
    |
    +-- (2) How did Compose resolve the source?
    |        -f order, project directory, config --format json
    |
    +-- (3) Does the path exist ON THE DAEMON HOST?
    |        right file/dir, read permissions, symlinks?
    |
    +-- (4) Was the container created successfully?
    |        docker compose ps -a / logs
    |
    +-- (5) What is the actual runtime mount?
    |        docker inspect .Mounts: Type/Source/Destination/RW
    |
    +-- (6) Can the container process read it?
    |        UID/GID, SELinux, path, case, file type
    |
    +-- (7) Does the mount shadow image contents?
    |        check target and Dockerfile COPY
    |
    +-- (8) Does the app have its own cache/reload logic?
             read directly via an authorized client
```

If a step confirms missing data or the wrong source, **stop there and fix the source**; never escalate privileges, expose the Docker socket, or delete volumes to hide the error.

### 18.2. Symptom table

| Symptom | Possible cause | How to verify |
|---|---|---|
| `invalid mount config for type "bind"` | Invalid/missing source / runtime rule | Check resolved source, file vs. directory, `create_host_path` |
| `bind source path does not exist` | Host/daemon lacks required source | Identify daemon/context, provision exact source |
| `not a directory` or `is a directory` | File source confused with directory; short syntax auto-created | Check source and target types; switch to long syntax |
| Container sees empty directory | Mount shadowed image contents; host path wrong/empty | `inspect .Mounts`, compare source bytes/type |
| Works in dev, fails in CI | Different checkout/daemon filesystem or DinD | Compare job workspace and daemon host |
| Works on local Docker Desktop, fails on remote Linux | Desktop file sharing does not exist on remote daemon | Provision source on remote or switch to image/configs |
| `Permission denied` | UID/GID, ACL, SELinux/AppArmor, host sharing | Check container user/process and permissions/labels |
| Host file edited yet app sees old content | App cache, file watcher, VM sharing, different mount source | Read directly inside container and inspect runtime |
| Relative mount points to wrong directory with override | Base Compose file/project directory differs from expected | `-f` order, `--project-directory`, resolved source |
| Source file disappears after `up`/recreate | Host file changed/deleted outside image | Check host source and ownership |
| RW bind write corrupts host source | Overbroad mount permissions, process running root | Narrow mount scope, use RO, fix UID/GID, restore backup |
| `read_only: true` yet app writes somewhere | Another mount is writable or rootfs is not read-only | Inspect all mounts/`HostConfig` |
| `localhost` HTTP on laptop misses remote viewer | Port published on remote Docker host | Check host/SSH tunnel; never open public ports carelessly |
| Cache/DB data vanishes on another host | Named volume/host path is local state | Design explicit backups/replication/storage |
| Windows path has wrong drive/colon | Short-syntax path parsing, unshared backend | Long syntax, Compose resolved model, Desktop file sharing |
| Linux case-sensitivity loses file | Path casing differs | Match exact casing on daemon filesystem |
| App has file in image yet vanishes after mount | Bind shadows image target | Check target and remove/move mount |

### 18.3. Read-only diagnostic commands before taking action

```bash
docker context show
docker compose version
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --no-color --tail=100
```

If `compose.yaml` is not in the current directory, specify `-f` and the proper project directory. For production Compose projects, **never** use `down -v`, `system prune`, or `chmod -R 777` as diagnostic steps.

### 18.4. Verifying model and runtime are two distinct checks

Example with `viewer`:

```bash
docker compose -p bindproof-a -f compose.yaml config --quiet
docker compose -p bindproof-a -f compose.yaml ps -a
docker compose -p bindproof-a -f compose.yaml ps -q viewer
```

`config` shows whether the model is valid. Container ID and `docker inspect` reveal runtime mounts. If the project runs under a different `-p`, use **the exact project name** so you never inspect the wrong container.

## 19. Checklist for Designing Bind Mounts Across Environments

- [ ] I know **the Docker context/daemon host** and whether the Compose terminal shares its filesystem.
- [ ] I do not assume a remote Docker daemon automatically reads/copies files on my laptop.
- [ ] I understand Docker Desktop uses a special file-sharing/VM backend, not a rule for all remote daemons.
- [ ] I determined paths based on the base Compose file, `-f` order, and `--project-directory` when using multiple files.
- [ ] I distinguish `./fixtures:/fixtures` as a bind mount from `fixtures:/fixtures` usually being a named volume.
- [ ] I use explicit `type: bind`/`source`/`target` for critical configs/fixtures.
- [ ] I set `bind.create_host_path: false` when sources must pre-exist rather than creating empty directories.
- [ ] I verify **file vs. directory**, symlinks/canonical paths, casing, and source contents.
- [ ] I verify sources live on a filesystem accessible to **the daemon**, not only the client.
- [ ] I know Docker-in-Docker/remote CI has a different workspace than the Docker daemon.
- [ ] I never use host source code bind mounts to override tested images in staging/prod.
- [ ] I mount only minimal scope, preferring `read_only: true` when writes are unnecessary.
- [ ] I distinguish read-only container rootfs from read-only per-mount settings.
- [ ] I check UID/GID, file permissions, SELinux/ACLs, and Desktop file sharing.
- [ ] I never pass the Docker socket, home directory, or secrets folders into workloads just to debug.
- [ ] I understand named volumes do not auto-replicate across hosts; backups/restores/replication are separate.
- [ ] I consider images, configs, secrets, named volumes, or Compose Watch instead of bind mounts per goal.
- [ ] I run `docker compose config` with exact env/profiles/overrides and avoid leaking secrets in output.
- [ ] I inspect `docker inspect .Mounts` (`source`/`target`/`type`/`RW`) on real containers.
- [ ] I distinguish file-sharing issues from applications not auto-reloading modified configs.
- [ ] I never use `down --volumes` or global Docker prune to fix path errors.
- [ ] I test on representative environments before moving to production/CI.
- [ ] I isolated lab projects/host ports/data and cleaned up the exact lab project afterward.

**Self-Check Questions**

1. Why does running Docker CLI on a laptop not mean a remote Docker daemon can read `./fixtures` from that laptop?
2. What mechanism did Docker Desktop add so local bind mounts work even though the Linux daemon runs inside a VM?
3. Which factors determine how `source: ./config` resolves in Compose?
4. In multi-file `-f compose.yaml -f deploy/compose.ci.yaml`, where are relative paths in the override usually resolved from?
5. Why can short syntax `./settings.yaml:/app/settings.yaml` cause an "is a directory" error when the source does not yet exist?
6. What mistakes does long syntax `bind.create_host_path: false` help catch?
7. Are `fixtures:/fixtures` and `./fixtures:/fixtures` the same volume type?
8. How does `read_only: true` at the service level differ from `read_only: true` on a bind mount?
9. Why might Docker-in-Docker fail to see the checkout folder inside a CI job container?
10. Why are named volumes more portable across Compose models than bind paths, yet **do not automatically** guarantee multi-host data?
11. When mounting `./config` at `/app/config`, why can files `COPY`'d into the image disappear from the app's view?
12. In the lab, why does changing `marker.txt` on the host change the HTTP response even though the image didn't change?
13. Why did projects A and B use the exact same Python image yet read two different `origin=...` strings?
14. Why does a passing `docker compose config --quiet` not prove the source path exists on the daemon host?
15. When `docker inspect .Mounts` shows `RW=false`, can you conclude the entire container cannot write data anywhere?
16. What must be considered before using `:z`/`:Z` with host SELinux?
17. Why does mounting the Docker socket `:ro` still not make Docker API calls read-only?
18. For multi-environment production, when should images/configs/secrets replace source bind mounts?

## 20. Official References

- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Engine — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Engine — tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/)
- [Docker Engine — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/)
- [Docker Compose — Networking and service discovery](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose — Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [Docker Compose — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Compose Specification — Services: volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Compose Specification — Services: bind mounts](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Compose Specification — Volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Compose Specification — Configs](https://docs.docker.com/reference/compose-file/configs/)
- [Compose Specification — Secrets](https://docs.docker.com/reference/compose-file/secrets/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Compose — Watch / sync](https://docs.docker.com/compose/how-tos/file-watch/)
- [Docker Compose CLI — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Engine CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker Desktop — File sharing](https://docs.docker.com/desktop/settings-and-maintenance/settings/#file-sharing)
- [Docker Desktop — WSL 2 backend on Windows](https://docs.docker.com/desktop/features/wsl/)
- [Docker Engine — Rootless mode](https://docs.docker.com/engine/security/rootless/)
- [Docker Engine — User namespace isolation](https://docs.docker.com/engine/security/userns-remap/)

**Key Takeaway:** **A bind mount is a dependency on a filesystem accessible to the Docker daemon/runtime**, not an automatic copy from the machine running Docker CLI. Compose resolves relative paths and merges files at configuration time, yet runtime can mount only sources that actually exist, match in type, and carry permissions on the corresponding host/backend. For local development, bind mounts are often convenient; for CI, remote daemons, and production, verify context, file sharing, absolute/resolved sources, and ownership — or switch to **verified images, named volumes, configs/secrets, or managed sync mechanisms**. Use `create_host_path: false` to avoid silent empty folders, inspect `docker inspect .Mounts`, and never fix path errors by escalating privileges or deleting data.
