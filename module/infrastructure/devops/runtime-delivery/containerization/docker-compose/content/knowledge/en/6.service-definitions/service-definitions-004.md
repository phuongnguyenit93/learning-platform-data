# Configuring `working_dir`, `user`, and `init` Based on Process Needs

## 1. Three Attributes Controlling How a Service Runs

In **Docker Compose**, a service defines more than just its image, ports, networks, or volumes. Each service can also adjust the **execution context** of the process inside the container:

- `working_dir`: **which directory inside the container** the process starts in.
- `user`: **which user/group identity inside the container** the process runs under.
- `init`: whether Docker places a **tiny init process as PID 1** to forward signals and reap exited child processes.

These three attributes sit **directly under each service** in `compose.yaml`:

```yaml
services:
  worker:
    image: alpine:3.21
    working_dir: /tmp
    user: "10001:10001"
    init: true
    command: ["sleep", "3600"]
```

They serve distinct needs. `working_dir` handles relative paths, `user` handles process permissions, and `init` helps manage the lifecycle of the process tree. **They do not substitute for one another:** changing directories does not grant write permission; running non-root does not automatically fix volume ownership; enabling `init` does not give an application a healthcheck or retry logic.

In the **Service Definitions** chapter of the **DEVOPS_DOCKER_COMPOSE** module, this lesson helps you choose appropriate values for these three settings when building multi-container stacks with services, networks, volumes, environment variables, healthchecks, and secrets. These seemingly small choices directly affect dev/test reproducibility, persistent data, and clean application shutdown.

### Learning Objectives

After this lesson, you should be able to:

1. Explain the inheritance and override order across Dockerfile, image, and Compose for working directory and user.
2. Choose an appropriate `working_dir` for applications using relative paths.
3. Choose a least-privilege `user` while preparing permissions for bind mounts, named volumes, config files, and secrets.
4. Understand PID 1, stop signals, zombie processes, and when to enable `init: true`.
5. Verify actual behavior with `docker compose config`, `exec`, `logs`, and process-inspection tools.

## 2. Location in the Compose Specification and Differences from Dockerfile

A Dockerfile describes **how to build an image and the defaults packaged inside it**. Compose describes **how to run a service's container**; certain Compose fields override defaults coming from the image.

| Need | In Dockerfile | In Compose | Meaning |
|---|---|---|---|
| Working directory | `WORKDIR /app` | `working_dir: /workspace` | Compose overrides the default working directory when running the container. |
| Process identity | `USER app` | `user: "10001:10001"` | Compose overrides the image's default user/group. |
| Main run command | `CMD ["python", "app.py"]` | `command: ["python", "app.py"]` | Compose can override the default command. |
| Process entry point | `ENTRYPOINT [...]` | `entrypoint: [...]` | Changes how the main process is launched. |
| Tiny init as PID 1 | No direct Dockerfile directive equivalent | `init: true` | Instructs the runtime to attach an init process to the container's process tree. |

Example image with a Dockerfile:

```dockerfile
FROM python:3.12-slim
WORKDIR /opt/app
USER 10001:10001
CMD ["python", "-m", "http.server", "8000"]
```

If a service declares only:

```yaml
services:
  demo:
    build: .
```

the process inherits `WORKDIR /opt/app` and `USER 10001:10001` from the image by default. If Compose adds `working_dir: /tmp` and `user: "20000:20000"`, those values apply to the **service container** but **do not modify the image layers**.

Conversely, adding `working_dir` in Compose does not alter the build paths used by `RUN` or `COPY` in the Dockerfile. To configure the build stage, use the appropriate Dockerfile instructions.

A helpful mental model:

```mermaid
flowchart TD
    Dockerfile["Dockerfile<br/>WORKDIR, USER, CMD, ENTRYPOINT"]
    Image["Image holding default values"]
    Compose["services.worker<br/>working_dir, user, init"]
    Engine["Docker Engine creates container"]
    PID["PID 1: tiny init if init enabled"]
    App["Main process runs with<br/>chosen cwd and UID/GID"]
    Dockerfile --> Image
    Image --> Engine
    Compose --> Engine
    Engine --> PID
    PID --> App
```

If `init` is not enabled, the process started by the image/Compose can hold PID 1 directly in the container's PID namespace. The diagram above illustrates the `init: true` case.

## 3. `working_dir`: The Process's Current Working Directory

### 3.1. Syntax and Effect

```yaml
services:
  api:
    image: python:3.12-slim
    working_dir: /app
    command: ["python", "main.py"]
```

`working_dir: /app` sets the **current working directory (cwd)** for the process inside the container. When Python opens `main.py` using a relative path, it looks inside `/app`, not the directory containing `compose.yaml` on the host.

Docker can create the working directory if it does not already exist when creating the container; however, **the directory existing does not guarantee the application user has write permission there**. On Linux, write permissions still depend on owner, group, mode, and mount configuration.

### 3.2. Distinguishing Four Commonly Confused Paths

Suppose the project layout is:

```text
inventory/
├── compose.yaml
└── api/
    ├── Dockerfile
    └── main.py
```

And a service declares:

```yaml
services:
  api:
    build:
      context: ./api
    working_dir: /app
    volumes:
      - ./api:/app
    command: ["python", "main.py"]
```

| Path | Scope | Meaning |
|---|---|---|
| `./api` in `build.context` | Build-side host/source directory | Build context used to read the Dockerfile and build resources. |
| `./api` on left side of `volumes` | Bind-mount source directory | Project directory mounted from host/runtime side; verify path constraints for remote Engines. |
| `/app` in `volumes` | Container filesystem | Mount point where the source appears inside the container. |
| `/app` in `working_dir` | Container filesystem | Where the process starts executing; does not automatically mount source code there. |
| `main.py` in `command` | Relative path inside container | Resolved relative to cwd `/app`. |

If you remove `volumes` and the image does not contain `/app/main.py` either, setting `working_dir: /app` **does not make `main.py` appear**. The image must contain the file via its Dockerfile, or you must mount it into the container.

### 3.3. When Should You Override the Image's `WORKDIR`?

- A general-purpose image runs multiple tasks in different directories, such as test commands in `/workspace/tests`.
- A service needs to run scripts using relative paths from a mounted directory.
- Multiple services share the same image but each operates in a separate directory.
- A containerized CLI tool must always run from the root of a workspace.

If an application image already declares a suitable `WORKDIR`, you can usually **let Compose inherit it**. Arbitrarily overriding the directory can break relative paths to scripts, configs, or entrypoints that the image expects.

### 3.4. Verifying the Actual Working Directory

```bash
docker compose config --quiet
docker compose up -d
docker compose exec api pwd
docker compose exec api sh -c 'pwd; ls -la'
```

The `exec` commands above assume `api` is running and the image includes `pwd`/`sh`. Minimal or distroless images may lack a shell; in those cases, use tools present in the image or inspect container metadata through Docker.

You can also pass `-w` for **one specific `exec` command** without altering service configuration:

```bash
docker compose exec -w /tmp api pwd
```

This shows the cwd of the **`exec` command**, not that the main process changed its cwd from `/app` to `/tmp`.

## 4. `user`: The Process's Execution Identity

### 4.1. Syntax and Inheritance

```yaml
services:
  api:
    image: python:3.12-slim
    user: "10001:10001"
```

`user` overrides the default identity defined by the image's `USER`. On Linux containers, common forms include:

```yaml
services:
  by_name:
    image: some-image-with-app-user
    user: app

  by_uid:
    image: alpine:3.21
    user: "10001"

  by_uid_gid:
    image: alpine:3.21
    user: "10001:10001"
```

This snippet shows **syntax examples**, not a three-service stack to run together. With `user: app`, a user named `app` must exist in the image/container user database. With numeric UID/GID, the kernel uses the numeric IDs directly; applications that require looking up the username, home directory, or login shell may hit issues if the image lacks a matching `/etc/passwd` entry.

An image might already configure a non-root user. If you omit `user` in Compose, inspect the image before deciding to override it.

### 4.2. Why Is Non-Root Usually Preferred?

Running an application under a non-zero UID reduces process privileges inside the container compared to running as root, especially if the application is exploited or accidentally modifies system files inside the container. Even so, **`user` is not a complete security boundary**: actual privileges still depend on the Docker daemon, host mounts, capabilities, namespace mapping, networking, and deployment policies.

Values to consider:

| Setting | Behavior | Considerations |
|---|---|---|
| Omitting `user` | Inherits `USER` from image; if unset in image, typically root | Inspect image config; do not assume every image runs as root. |
| `user: app` | Uses account named `app` in the image | User must exist and have directory permissions. |
| `user: "10001:10001"` | Runs under UID 10001, GID 10001 | Fits environments controlled by numeric IDs; check volume/secret permissions and whether app needs user lookup. |
| `user: "0:0"` | Runs as root inside container | Use only with valid justification; may create root-owned files on bind mounts. |

On Linux, container UID/GID are used for filesystem permission checks; however, in Docker Desktop, rootless Docker, or user namespace mapping, host mappings add a virtualization/translation layer. So do not infer host file permissions solely from the `id -u` number inside a container.

### 4.3. Interaction with Bind Mounts and Named Volumes

Consider:

```yaml
services:
  worker:
    image: alpine:3.21
    user: "10001:10001"
    working_dir: /work
    volumes:
      - ./project:/work
    command: ["sleep", "3600"]
```

If `./project` on the host does not allow that UID/GID to write, the process can read files but hits `Permission denied` when creating files. `working_dir: /work` only selects the cwd; **it does not run `chmod` or `chown`**.

With named volumes, you also need to verify owner/mode at the mount path. A brand-new volume, an existing volume, or a mount initialized from the image filesystem can yield different permissions; never assume `user: "10001:10001"` will automatically have write access.

Situation-specific approaches:

1. **Prepare ownership inside the image** if the path belongs to the image and you control the Dockerfile: create directories, assign required permissions, then switch to the non-root `USER`.
2. **Prepare host directory permissions** in a controlled way before bind-mounting; check UID/GID, group permissions, and host platform.
3. **Use a shared group** when multiple services need access to the same data; consider `group_add` and group ownership/permissions.
4. **Initialize the volume via a dedicated administrative step** when genuinely needed; avoid fixing permissions with `chmod -R 777` or always running as root.
5. **Shrink writable scope:** if the container only reads source/config, mount `:ro` and provide a separate writable directory for logs, cache, or app data.

Example image preparing permissions for UID 10001:

```dockerfile
FROM python:3.12-slim

RUN groupadd --gid 10001 appgroup \
    && useradd --uid 10001 --gid 10001 --create-home appuser \
    && mkdir -p /opt/app /var/lib/myapp \
    && chown -R 10001:10001 /opt/app /var/lib/myapp

WORKDIR /opt/app
COPY --chown=10001:10001 app.py ./app.py
USER 10001:10001
CMD ["python", "app.py"]
```

This illustrates a **Dockerfile pattern**, assuming `app.py` exists and holds application logic. `RUN` prepares directories during build; `USER` sets the runtime default. When mounting an external bind mount or volume onto `/opt/app` or `/var/lib/myapp`, permissions on the mounted content still need separate verification.

### 4.4. UID/GID in Development Environments

On some Linux machines, developers want files created by containers on bind mounts to match the host user's ownership. You can interpolate UID/GID from the environment:

```yaml
services:
  dev:
    image: alpine:3.21
    working_dir: /workspace
    user: "${APP_UID:-10001}:${APP_GID:-10001}"
    volumes:
      - ./workspace:/workspace
    command: ["sleep", "3600"]
```

In Bash, you can set them manually:

```bash
export APP_UID="$(id -u)"
export APP_GID="$(id -g)"
docker compose config --quiet
docker compose up -d
```

Or declare `APP_UID`/`APP_GID` in a local dev config file. These are **variables for Compose interpolation**, not necessarily environment variables inside the container. Do not assume this default works identically on Windows, macOS, rootless Docker, or a remote Docker Engine.

If the host directory does not exist yet, operators should create it and verify its permissions **before running**. Letting the runtime auto-create a mount directory can leave unwanted ownership.

### 4.5. Impact on Secrets, Configs, and Healthchecks

- **Secrets/configs:** a non-root service needs read permission on files mounted into the container, such as `/run/secrets/db_password`. Docker Compose provides file-permission options in the long syntax of secrets/configs, though support varies by source type and platform. With local file-mounted secrets, do not assume every UID/GID change option applies as expected; verify actual access permissions.
- **Healthcheck:** if a healthcheck reads files, runs tools, or connects to permission-restricted resources, changing the service's `user` can break the healthcheck. Check with `docker compose ps` and `docker inspect`, then adjust the specific permissions.
- **Network ports:** non-root applications may be restricted from binding low ports on certain Linux configurations; consider having the app listen on an unprivileged port like 8080 inside the container and publishing the desired host port with `ports`.
- **Data initialization:** database images have entrypoints that need privileges to initialize directories and adjust ownership before dropping privileges. Blindly overriding `user` can break startup. Read the image's documentation, especially for PostgreSQL, MySQL, and images with init steps.

Note also: passwords in `environment` are not protected by `user`. Manage secrets appropriately and avoid placing secrets in Dockerfiles, Git, or shared config-check outputs.

## 5. `init`: Managing PID 1, Signals, and Child Processes

### 5.1. What Is Special About PID 1 in a Container?

In a Linux container, the process with **PID 1** in the PID namespace acts as the root coordinator for certain signals and child processes. Unlike ordinary processes, default handling of some signals at PID 1 follows special rules; an application not programmed to handle signals may fail to stop as expected.

Another issue is **zombie processes**: child processes that have exited whose status info still waits for a parent process to call `wait()` to reap them. If the parent exits and the child is reparented to PID 1, PID 1 needs to reap it properly. Applications spawning many subprocesses can run into this if PID 1 does not reap them.

### 5.2. Enabling `init` for a Service

```yaml
services:
  worker:
    image: alpine:3.21
    init: true
    command: ["sleep", "3600"]
```

With `init: true`, the runtime puts a **tiny init** as PID 1 of the container. On standard Docker Engine, this uses `docker-init`/Tini. Init helps:

- Forward stop signals to the main child process.
- Reap exited and reparented child processes, preventing zombie accumulation.
- Improve process lifecycle handling when containers run CLI tools, workers, or apps spawning subprocesses.

Conceptual diagram:

```mermaid
flowchart TD
    Stop["docker compose stop<br/>Docker Engine sends SIGTERM"]
    Init["PID 1: docker-init / Tini"]
    App["PID 2: application process"]
    Child["Application child process"]
    Reap["Reaps exited child processes"]
    Stop --> Init
    Init -->|"Forward signal"| App
    App --> Child
    Child -->|"Exits; once reparented"| Reap
    Init --> Reap
```

The application's exact PID is not guaranteed to always be 2; the diagram simply illustrates PID 1's role and the process tree.

### 5.3. `init: true` Does Not Automatically Fix Every Shutdown Issue

Init does **not** replace:

- A `SIGTERM` handler and clean shutdown logic inside the application itself.
- Proper signal propagation across multi-layer entrypoint scripts.
- `healthcheck` and `depends_on` for readiness/dependency control.
- `restart` policies when a process exits.
- Running migrations, database bootstrapping, or dedicated init containers in orchestration systems.

In particular, if `command` uses a shell wrapper:

```yaml
services:
  bad_example:
    image: alpine:3.21
    init: true
    command: ["sh", "-c", "sleep 3600"]
```

init typically forwards signals **directly to the shell**, yet the shell does not always forward signals cleanly to the child `sleep` process. You can improve this using `exec` in the shell:

```yaml
services:
  better_example:
    image: alpine:3.21
    init: true
    command: ["sh", "-c", "exec sleep 3600"]
```

Or use **exec form** directly as a list if shell processing is unnecessary:

```yaml
services:
  best_for_simple_case:
    image: alpine:3.21
    init: true
    command: ["sleep", "3600"]
```

These are three **illustrative variants**, not advice to run three services together. When a real application uses an entrypoint script, use `exec "$@"` after setup so the app process replaces the shell wrapper when appropriate.

### 5.4. Stop Signals and Graceful Shutdown Duration

```yaml
services:
  api:
    image: your-api-image:stable
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 20s
```

This example assumes `your-api-image:stable` exists and the app inside has an appropriate stop handler.

When running `docker compose stop api` or `docker compose down`, the Engine requests the container to stop. Under standard settings, `SIGTERM` is sent first so the app has time to release resources; after the grace period, the runtime can force-terminate it if still running.

- `stop_signal` chooses the stop signal; default is typically SIGTERM unless the image sets another `STOPSIGNAL`.
- `stop_grace_period` controls how long to wait for the app to exit before forcing termination.
- `init: true` helps signals reach the main child process; the app still has to handle shutdown, close connections, and flush data as needed.
- On host power loss, runtime crash, or `SIGKILL`, there is no guarantee shutdown handlers will run.

Set a grace period long enough for in-flight work, but do not treat extending the timeout as a fix for a process that hangs indefinitely or ignores signals.

### 5.5. When Is `init` Needed vs. Optional?

| Workload type | Consider `init: true` | Why |
|---|---|---|
| Workers using Python `subprocess`, Node.js `child_process`, build tools | Often helpful | Likely to create process trees and child processes needing reaping. |
| Dev containers running scripts/shells/tooling | Often helpful | Shells and tools spawn child processes; needs reliable stopping. |
| Server apps with signal handlers that spawn few/no subprocesses | Depends on design | Can run directly; tiny init is still a reasonable choice for standard PID 1 management. |
| Images with their own properly designed init/supervisor | Inspect first | Adding init can be redundant; understand the process tree and signal forwarding. |
| One-shot tasks that exit immediately | Depends on whether subprocesses are spawned | Init does not turn a short-lived task into a long-running service. |

Never enable `privileged: true` or run as root just to work around a PID 1 issue. Those topics are unrelated.

## 6. Minimal Lab: Verifying All Three Attributes

The lab below uses the prebuilt Alpine image, **requires no Dockerfile**, no database, and publishes no host ports. This lets you directly verify cwd, UID/GID, and PID 1 before applying them to a real API–DB stack.

### 6.1. Create `compose.yaml`

In an empty lab directory, create `compose.yaml`:

```yaml
name: process-lab

services:
  worker:
    image: alpine:3.21
    working_dir: /tmp
    user: "10001:10001"
    init: true
    command: ["sleep", "3600"]
```

Why these values were chosen:

- `/tmp` already exists in the Alpine image and is writable by regular users (assuming image permissions were not altered).
- `10001:10001` illustrates numeric UID/GID, requiring no pre-existing `app` account in the image.
- `sleep 3600` keeps the service alive long enough to inspect via `exec`.
- `init: true` lets you observe init acting as PID 1 instead of `sleep` directly holding PID 1.

### 6.2. Validate and Run

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps
```

`docker compose config --quiet` checks Compose configuration before creating containers; it does not verify filesystem permissions or actual process lifecycles. `docker compose up -d` is what tells Docker Engine to create and start the service.

### 6.3. Observe Actual `working_dir` and `user`

```bash
docker compose exec worker pwd
docker compose exec worker id
docker compose exec worker sh -c 'pwd; id; ls -ld /tmp'
```

Expected output includes:

```text
/tmp
uid=10001 gid=10001 ...
```

Group/user names may not be displayed because those UID/GID have no named entries in the image. That does not make numeric UID/GID invalid.

Test actual write permission in `/tmp`:

```bash
docker compose exec worker sh -c 'touch /tmp/compose-permission-test && rm /tmp/compose-permission-test && echo write-ok'
```

If it succeeds, you see `write-ok`. This proves **the running user has write permission in that specific directory**, not that it can write to every other volume or path.

### 6.4. Observe the Process Tree and `init`

```bash
docker compose exec worker ps
```

On a Linux container running on standard Docker Engine, the process list will show a tiny init process with PID 1 and the `sleep` process as its child. The init name or path can vary by platform/daemon; what to verify is **PID 1's role and the application process**, not exact string matching on the name.

Stop the service:

```bash
docker compose stop worker
docker compose ps -a
```

Then bring it back up and clean up:

```bash
docker compose up -d
docker compose down
```

Because the example declares no volumes, there is no database or named-volume data to protect. In real stacks, `down` removes containers and networks while preserving named volumes by default; `down -v` can delete data in named volumes.

### 6.5. Testing Individual Changes

Try modifying each attribute individually in `compose.yaml`, then run `docker compose up -d --force-recreate` to apply the new configuration:

| Change | What to observe |
|---|---|
| `working_dir: /` | `docker compose exec worker pwd` changes to `/`. |
| `user: "0:0"` | `id` shows UID/GID 0; do not keep root as a permanent setting outside the lab. |
| `init: false` | `ps` can show the app process holding PID 1 directly; signal forwarding/reaping behavior differs. |

After each test, restore the file to its original configuration and run `up -d --force-recreate` if you want to compare. `--force-recreate` is an intentional flag to force container recreation; avoid using it on stacks holding unpersisted state in the container filesystem.

## 7. Applying to a Real Stack with API, Volumes, and Secrets

A web application may have an API, a database, and a background worker. You do not have to apply the same `user`/`working_dir`/`init` settings to every service.

Example **design pattern** (you must supply suitable images, Dockerfiles, and secret sources):

```yaml
services:
  api:
    build: ./api
    working_dir: /app
    user: "10001:10001"
    init: true
    command: ["python", "app.py"]
    ports:
      - "127.0.0.1:8080:8000"
    volumes:
      - api_data:/var/lib/api
    secrets:
      - api_token
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  api_data: {}
  db_data: {}

secrets:
  api_token:
    file: ./secrets/api_token.txt
  db_password:
    file: ./secrets/db_password.txt
```

**Conditions for this pattern to run:**

1. The built `api` image must contain `/app/app.py`, Python, and required libraries; account 10001 needs read access to the code and write access to `/var/lib/api` if the app stores data there.
2. The API must know to read `/run/secrets/api_token`, because declaring `secrets` does not automatically push values into environment variables or app configuration.
3. Do not force the PostgreSQL image's `user` to an arbitrary UID: the image entrypoint runs data-directory preparation and normally manages users itself; overriding it can break database initialization.
4. `depends_on: condition: service_healthy` only improves startup waiting; API/worker still need to handle subsequent DB disconnections.
5. Named volumes protect data across normal container lifecycles, but `working_dir` and `user` do not automatically grant proper permissions on new or existing volumes.
6. Files in `./secrets` must be provisioned securely and never committed. File-based Compose secrets suit many labs, though they do not replace a dedicated secret manager in sensitive deployment environments.

**Do not treat this YAML snippet as a ready-to-run stack:** it highlights how to place runtime attributes for an API alongside a database, healthcheck, and secrets; you must provide source/images, paths, and file permissions matching your real app.

### Why Not Put `user` or `init` at the Root Level?

Wrong:

```yaml
services:
  api:
    image: alpine:3.21

user: "10001:10001"
init: true
working_dir: /tmp
```

These three keys are **container/service configuration attributes**, not top-level sections automatically applied to every service.

Right:

```yaml
services:
  api:
    image: alpine:3.21
    working_dir: /tmp
    user: "10001:10001"
    init: true
    command: ["sleep", "3600"]
```

If there are multiple services, configure each service individually to match the permissions and runtime process of its image.

## 8. Diagnosing Containers That Start but Misbehave

| Symptom | Possible cause | Check / remediation |
|---|---|---|
| `python: can't open file 'app.py'` | Wrong `working_dir`; code not COPIED/mounted into image/container | `docker compose exec api pwd`; inspect files in container; Dockerfile `WORKDIR` and `COPY`. |
| `Permission denied` creating logs/cache/data | UID/GID lacks permission at path; mismatched volume/bind-mount ownership | `docker compose exec api id`; check `ls -ld` on mount; fix permissions at source/image per root cause. |
| Account `app` does not exist | `user: app` set, but image lacks user `app` | Inspect image; create user in Dockerfile or use a valid UID/GID and prepare environment accordingly. |
| Bind mount creates files with unexpected owner on host | UID/GID and user namespace mapping differ from expectations | Check host/container UID/GID, Docker Desktop/rootless/remote mechanisms, and mount permissions. |
| App receives stop signal late / fails to exit | PID 1 ignores signals; shell wrapper fails to forward; app lacks shutdown handler | Use exec form, `exec` in scripts, `init: true`, and handle SIGTERM in the app. |
| Many zombie processes | Parent does not `wait()`; subprocess tree lacks a proper reaper | Inspect `ps`, review subprocesses, consider `init: true`. |
| Healthcheck reports unhealthy after changing `user` | Healthcheck script cannot read file or lacks execution permission | Check healthcheck, `id`, filesystem/secrets, network, and error logs. |
| Container gets killed after stop timeout | App did not exit within grace period | Check `SIGTERM`, child processes, `stop_grace_period`, and logs before stopping. |

A safe investigation command sequence on a running stack:

```bash
docker compose config --quiet
docker compose ps
docker compose logs --tail=100 api
docker compose exec api pwd
docker compose exec api id
docker compose exec api ps
```

`exec` commands require the container to still be running and include the relevant tools. For exited containers, use `docker compose ps -a`, `docker compose logs`, and `docker inspect` to inspect configuration, exit code, and probable causes.

To cross-check user, cwd, and init in **container metadata**, obtain the ID with:

```bash
docker compose ps -q api
```

and run `docker inspect <container-id>` to view the relevant attributes. Do not assume Compose generates identical container names across every version.

## 9. Checklist for Choosing the Right Configuration

Before deciding to add or modify these three fields on a service, ask yourself:

1. **Working directory:** Does the app need relative paths? Is the Dockerfile `WORKDIR` sufficient? Do the code/configs actually exist at that path inside the container?
2. **Identity:** What `USER` does the image already set? Can it run non-root without breaking startup/entrypoint? Does it require username/home-directory lookup?
3. **Data permissions:** Which paths need write access? Do bind mounts, named volumes, caches, logs, tmpfs, and secret files already have suitable owner/mode?
4. **Lifecycle:** Does the main process spawn subprocesses, handle SIGTERM, and wait on child processes properly? Does enabling `init: true` address reaping/forwarding needs?
5. **Clean shutdown:** Is `stop_grace_period` long enough to finish in-flight work and close connections?
6. **Dependencies:** Does the service need `depends_on` and `healthcheck`? Does it need retries if the database/network fails after startup?
7. **Verification:** Have you run `docker compose config --quiet` and verified behavior via `exec`, `logs`, or `inspect` against **the exact Docker Engine/context**?

## 10. Self-Check Exercises

### Question 1 — Distinguishing Build vs. Runtime

A Dockerfile has `WORKDIR /opt/app`. Compose specifies `working_dir: /workspace`. When running `docker compose exec api pwd` on the started service, what is the expected default cwd? Do `RUN` commands in the Dockerfile automatically switch to `/workspace`?

**Answer:** Expected default runtime cwd is `/workspace`. `RUN` commands during the build stage still use the Dockerfile context and are not changed by Compose's `working_dir`.

### Question 2 — Volume Write Permissions

A container runs with `user: "10001:10001"` and mounts a host directory to `/data`. The application reports `Permission denied` when creating `/data/out.log`. Will adding `working_dir: /data` fix it?

**Answer:** No. `working_dir` only sets the cwd. You need to inspect ownership/mode or mount behavior on host/container, ensure the process UID/GID is allowed to write, or adjust the storage design properly.

### Question 3 — Role of `init`

A service has `init: true` and `command: ["sh", "-c", "sleep 3600"]`. Why might stopping still behave unexpectedly? What is a better way to write this if a shell is not needed?

**Answer:** Init forwards signals to the shell, but the shell may not forward signals to the child `sleep` process. You can use `command: ["sleep", "3600"]` directly, or add `exec` if a shell wrapper is required. Real applications must still handle SIGTERM properly.

### Question 4 — Difference Between Numeric UID and Username

Why can `user: "10001:10001"` run in Alpine even though `id` displays no username, whereas `user: app` can fail?

**Answer:** UID/GID are numeric identities used by the Linux kernel for permission checks; the name `app` must resolve to an existing user in the image/container. Some apps still require user/home metadata even when a numeric UID runs.

### Question 5 — Choosing Attributes for a Scenario

A worker processes files in `/workspace`, spawns multiple subprocesses, and is only allowed to write to the `/data` volume. Propose the three fields and one important preparation step.

**Suggested Answer:**

```yaml
services:
  worker:
    image: your-worker-image:stable
    working_dir: /workspace
    user: "10001:10001"
    init: true
    volumes:
      - worker_data:/data

volumes:
  worker_data: {}
```

You must prepare the image/environment so that the corresponding UID/GID **can read `/workspace` and write to `/data`**. `init` assists with reaping/signal forwarding, while the worker must still handle shutdown and dependencies as designed.

---

## References

- [Docker Docs — Compose container specification: `working_dir`, `user`, `init`](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — Dockerfile reference: `WORKDIR`, `USER`, `ENTRYPOINT`, `CMD`](https://docs.docker.com/reference/dockerfile/)
- [Docker Docs — Running containers: users and working directory](https://docs.docker.com/engine/containers/run/)
- [Docker Docs — `docker container run`: `--init` and signal handling](https://docs.docker.com/reference/cli/docker/container/run/)

**Key takeaway:** `working_dir` decides **where it runs**, `user` decides **under which permissions it runs**, and `init` helps container processes **receive signals and be reaped properly**. Choose these three attributes according to each service's requirements; verify them alongside the Dockerfile, volumes, secrets, healthchecks, and real runtime behavior before putting a Docker Compose stack into development or integration-test environments.
