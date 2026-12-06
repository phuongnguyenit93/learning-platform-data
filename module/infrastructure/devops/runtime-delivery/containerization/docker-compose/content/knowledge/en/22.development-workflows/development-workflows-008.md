# Using `exec`, `run`, and `cp` for Daily Development Workflows

When developing applications with Docker Compose, not every operation requires rebuilding an image or restarting the entire stack. You may need to run an inspection command inside an already running `api` container, spin up a temporary container to execute tests, or transfer a data file from your dev machine into a container to reproduce a bug. Three essential tools for this loop are **`docker compose exec`**, **`docker compose run`**, and **`docker compose cp`**.

A common pitfall is that all three "do something with a service," yet have distinct scopes: `exec` starts an **additional process inside an existing container**; `run` creates a **new one-off container** from the service definition; and `cp` **copies data between the machine running the Docker CLI and a container's filesystem**. Confusing them can cause running migrations twice, writing to the wrong database, inspecting the wrong environment variables, or thinking a manually copied file is baked into the image.

This lesson belongs to the **Development Workflows** chapter of module **DEVOPS_DOCKER_COMPOSE**. The goal is using all three commands purposefully in a multi-container stack with services, networks, volumes, environment variables, and healthchecks; understanding bind mounts, named volumes, profiles, and secrets during dev tasks or reproducible integration tests; and verifying results and cleaning up safely.

## 1. Mental Model: Choosing the Right Target

```text
  compose.yaml / image / environment / volumes
                         │
             docker compose up -d
                         │
                         ▼
                  app container A
                  PID 1 running
                         │
       ┌─────────────────┼───────────────────┐
       │                 │                   │
       ▼                 ▼                   ▼
   exec app          run tool             cp
   (new process)     (container B)        (file transfer)
       │                 │                   │
       ▼                 ▼                   ▼
  Same container A   One-off container    Host ↔ container A
  same filesystem    own filesystem       running or
  and mounts         but may share        stopped
                     named volumes
```

| Criterion | `docker compose exec` | `docker compose run` | `docker compose cp` |
| --- | --- | --- | --- |
| Target | **Running** service container | **New** container created from service config | Host path and a service's container |
| Creates a new container? | No | Yes | No |
| Runs a command/process? | Yes, an additional process | Yes, the one-off container's command | Does not execute app commands |
| Replaces running PID 1? | No | Does not replace existing service container's PID 1 | No |
| Environment/volumes/network | Uses existing container; can override env for the exec process | Uses effective service config at runtime; can override options for one-off | Copies via target filesystem; mounts can persist files outside container |
| Host port impact | Publishes no extra ports | By default **does not publish service ports**, unless requested | Publishes no ports |
| After completion | Exec process exits; service container keeps running | One-off container stops and can be removed with `--rm` | Destination file persists depending on storage location |
| Typical use cases | Debug shell, inspect files, short commands in running app | Tests, seeds, migrations, one-time tools | Injecting fixtures, extracting artifacts/logs/samples |

None of these three commands turns a manual change into **reproducible configuration**. If you have to `exec` or `cp` a step after every `up`, package that step into the Dockerfile, Compose file, initialization script, or a controlled CI workflow.

## 2. `exec`: Running Commands Inside a Running Container

General syntax:

```bash
docker compose exec [OPTIONS] SERVICE COMMAND [ARGS...]
```

Examples when `api` is running:

```bash
docker compose exec api sh
docker compose exec api ls -la /app
docker compose exec -T api printenv APP_ENV
```

The first opens an interactive shell if the image includes `sh`; the second lists files; the third reads **one specific non-sensitive variable** in the `printenv` process spawned by `exec`. `exec` does not create another container and does not re-run the service entrypoint.

### TTY, Stdin, and CI

In standard Compose V2 behavior, `docker compose exec` allocates a pseudo-TTY by default for interactive use. On a personal terminal, that is convenient for shells or colored outputs. In CI without a TTY, explicitly specify:

```bash
docker compose exec -T api sh -c 'test -f /app/config.yaml'
```

`-T` / `--no-TTY` disables pseudo-TTY allocation. This makes output and exit codes predictable in scripts; if the image lacks `/app/config.yaml`, `test` exits non-zero and CI catches it. **`-T` does not block all input**: pipeline stdin handling depends on the command and execution environment.

Common interactive and scripted flags:

| Goal | Syntax | Notes |
| --- | --- | --- |
| Open shell in running container | `docker compose exec api sh` | Image might lack `bash` or any shell at all. |
| Run non-interactive check | `docker compose exec -T api sh -c 'test -r /tmp/config'` | Ideal when scripts check exit codes. |
| Run as a specific user | `docker compose exec -u 1000 api id` | UID must match image, volume, and file permissions. |
| Set env **for exec process only** | `docker compose exec -e DEBUG_MODE=1 api printenv DEBUG_MODE` | Does not alter `Config.Env` or PID 1's environment. |
| Target a specific replica | `docker compose exec --index 2 api sh` | Only when service has multiple replicas and CLI supports index selection. |

With multiple replicas, a service name no longer maps to a single container; verify which replica you actually need to inspect. Never edit a file in one replica and assume all replicas see it unless they share a mount.

### What `exec` Does Not Do

`exec` **does not** reload Compose YAML, re-read `.env`, or run `docker compose up`. If you change `LOG_LEVEL` in `compose.yaml` without recreating the service container, `exec printenv LOG_LEVEL` still reports the existing container's value.

Likewise:

```bash
docker compose exec -T api sh -c 'TEMP_FLAG=enabled; export TEMP_FLAG; printenv TEMP_FLAG'
```

`TEMP_FLAG` exists only inside that `exec` shell and its child processes; it **does not** modify the environment of the app running at PID 1. For sensitive systems, avoid calling `printenv` without a variable name because output can reveal passwords or tokens.

## 3. `run`: A New Container for Temporary Tasks

General syntax:

```bash
docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]
```

Example:

```bash
docker compose run --rm -T api sh -c 'echo ONE_OFF_TASK'
```

Compose takes the `api` service definition (image/build, environment, networks, volumes, user, etc.) to **create a separate container** and execute the given command. Any existing `api` container started via `up -d` **is not replaced**. With `--rm`, the one-off container is removed when the command finishes, even if the service has a restart policy.

### Distinguishing Command and Entrypoint

With `run SERVICE COMMAND`, `COMMAND` **overrides the service's default command** in the one-off container. However, **the image/service `ENTRYPOINT` still applies**. If the entrypoint unconditionally starts a server and ignores arguments, `run app pytest` may not run tests as expected. When truly needed, Compose offers `--entrypoint` to override the entrypoint for the one-off container; check the image and security policy before using it.

Example:

```bash
docker compose run --rm -T --entrypoint sh api -c 'echo entrypoint-overridden'
```

This illustrates syntax on a service whose image includes `sh`. In real apps, verify final commands, working directory, user, and environment explicitly instead of assuming every image has a shell.

### `run` Can Start Dependencies

When launching a one-off service, Compose typically evaluates `depends_on` dependencies and starts them if necessary. When you know dependencies are already ready and want to skip touching them:

```bash
docker compose run --rm --no-deps -T api sh -c 'echo isolated-task'
```

`--no-deps` **does not** conjure a network or DB out of thin air. A task needing a database will fail if you skip dependencies when the DB isn't running; this flag is not a fix for broken `depends_on` or unready healthchecks.

### `run` Does Not Publish Service Ports by Default

Suppose a service defines:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:8080:8080"
```

This is an **illustrative snippet**, not the image used in the lab below. `docker compose up -d api` publishes the port mapping as configured. `docker compose run --rm api ...` **does not automatically publish** service ports by default so it won't collide with an already running `api` container.

If you truly want a one-off container to open ports, use `--service-ports` or explicit `-p` flags, only after confirming the host port is free, bound to the right scope, and won't expose test tools unintentionally. `docker compose run` is not ideal for long-lived HTTP servers; prefer `up` for daemon services.

### `run` Is Not Always a "Completely Clean Environment"

A one-off container gets its own writable layer, yet **can attach the same named volumes or bind mounts** as the running service. Thus `run --rm migrator ...` can modify database records, uploaded files, or persistent caches used by the live app. `--rm` removes only **the one-off container**—it does not roll back transactions or erase/restore volume data written by that command.

Keep this in mind when using `run` for migrations, seeds, or destructive tests: use test databases, isolated project names, backups, and idempotent migration designs.

## 4. `cp`: Transferring Files Between Host and Container Filesystems

Docker Compose syntax:

```bash
docker compose cp [OPTIONS] SOURCE_PATH DEST_PATH
```

At least one side must use `SERVICE:PATH` so Compose resolves the service's container:

```bash
# Host → app service container
docker compose cp ./sample.txt app:/tmp/sample.txt

# app service container → host directory
docker compose cp app:/tmp/sample.txt ./out/sample.txt
```

Do not confuse this with `docker cp`, which takes a **container ID/name**, whereas `docker compose cp` takes a **service name** in the Compose project. The Compose CLI looks up the matching container; if the service hasn't been created or you're in the wrong project, the command fails.

### Where Do Copied Files Live?

The path **inside the container** determines whether copied data survives recreation:

| Copy Target in Container | Storage Mechanism | After Container Recreation |
| --- | --- | --- |
| `/tmp/sample.txt` (not on a mount) | Container's writable layer | Typically **lost** with the old container. |
| `/workspace/sample.txt` (on bind mount `./src:/workspace`) | Actual host file at `./src/sample.txt` | Remains on host unless deleted separately. |
| `/data/sample.txt` (on named volume `app_data:/data`) | Docker-managed volume | Typically persists when new container reattaches same volume. |
| `/run/volatile/sample.txt` (on tmpfs) | Ephemeral container memory/tmpfs | Never use for files needed across stops/recreates. |

`cp` does not modify the Dockerfile, bake files into the image, or distribute contents to peer containers/replicas unless they share the same volume or bind mount. To ensure every container created from an image includes a file, use Dockerfile `COPY` or an explicitly declared mount.

### Permissions, Symlinks, and Target Directories

- When copying into a container, resulting file ownership/permissions may not match the application's user; check `ls -l` or `stat` inside the container if the app cannot read or write it.
- Copying into a `read_only: true` mount or unwritable directory fails; never use `chmod 777` or `privileged` as default fixes.
- Receiving directories must exist and fit the target; create `./out` on the host before copying artifacts out. Copying a directory can create a different nested structure than copying files inside it; check the result with `ls`.
- Flags such as `-a` (archive/preserve ownership per tool behavior) and `-L` (follow symlinks) can help; check `docker compose cp --help` on your installed CLI before relying on them in CI.
- Avoid copying symlinks pointing to sensitive data outside intended bounds; audit source/destination paths, especially when containers or hosts hold secrets.

On Docker Desktop, Docker Engine's filesystem lives inside a VM. `docker compose cp` transfers via the Docker API without needing direct access to the daemon's internal storage directories. Even so, host paths like `./out` refer to the machine **running the CLI**, whereas Compose bind mount sources depend on Docker context and platform—never assume both filesystem views match when working with a remote daemon.

## 5. Complete Lab: `exec`, `run`, and `cp` on One Stack

This lab uses `alpine:3.20`, two services (`app` and `tool`), a bind mount for observing host files, and a named volume for sharing persistent data. `tool` belongs to profile `tools` and runs only when targeted directly; you do not need to enable the whole profile just to invoke `run`.

**Requirements:** Docker Engine/Desktop running, compatible Docker Compose V2, ability to pull the Alpine image if uncached. Use a Docker context containing no production data. No port publishing or secrets are needed.

### Step 1 — Prepare Host Directory and Input Files

Create a separate directory:

```text
compose-dev-actions/
├── compose.yaml
├── sample.txt
├── src/
│   └── input.txt
└── out/
```

In Bash/Zsh/WSL2 from `compose-dev-actions`:

```bash
mkdir -p src out
printf 'revision=1\n' > src/input.txt
printf 'copied-from-host\n' > sample.txt
```

In Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\src', '.\out' | Out-Null
Set-Content -Path '.\src\input.txt' -Value 'revision=1'
Set-Content -Path '.\sample.txt' -Value 'copied-from-host'
```

Do not place the lab inside a directory holding real databases or important files; steps below intentionally write into the lab project's bind mount and named volume.

### Step 2 — Declare `compose.yaml`

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "echo APP_STARTED; exec sleep 3600"]
    environment:
      APP_ENV: development
    volumes:
      - type: bind
        source: ./src
        target: /workspace
        bind:
          create_host_path: false
      - type: volume
        source: app_data
        target: /data
    networks:
      - dev_net
    healthcheck:
      test: ["CMD-SHELL", "test -r /workspace/input.txt"]
      interval: 5s
      timeout: 3s
      retries: 8

  tool:
    image: alpine:3.20
    profiles: ["tools"]
    command: ["sh", "-c", "echo TOOL_DEFAULT; exec sleep 3600"]
    environment:
      TOOL_MODE: development
    depends_on:
      app:
        condition: service_healthy
    volumes:
      - type: bind
        source: ./src
        target: /workspace
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: app_data
        target: /data
    networks:
      - dev_net

networks:
  dev_net: {}

volumes:
  app_data:
```

Explanation:

1. `app` is a default service; `tool` belongs to profile `tools`, so normal `up -d` **does not create a `tool` container**.
2. Both services see named volume `app_data` at `/data`. A one-off `run tool` can write there, and `exec app` can immediately read the result inside the running `app` container.
3. `app` has a writable `./src:/workspace` bind mount per filesystem permissions; `tool` mounts the same source **read-only**. Thus `tool` cannot modify code/fixtures through the mount using normal write access.
4. `healthcheck` only checks whether `input.txt` is readable; that is a simple filesystem probe, **not proof a real HTTP app is ready**. `tool` declares `service_healthy` to demonstrate how `run` handles dependencies.
5. No `ports` are declared; we interact via the Docker CLI. Both services share a network allowing service-name DNS if needed, though the lab requires no network ports.

### Step 3 — Validate the Model and Start `app`

```bash
docker context show
docker compose version
docker compose -p dev-actions-lab -f compose.yaml config --quiet
docker compose -p dev-actions-lab -f compose.yaml config --services
docker compose -p dev-actions-lab -f compose.yaml up -d
docker compose -p dev-actions-lab -f compose.yaml ps -a
```

Expect `app` running and becoming `healthy` after a few healthcheck cycles. `tool` is not created because profile `tools` is inactive, even though the service is defined in YAML. If Docker Compose reports `create_host_path` unsupported, use a compatible CLI or check your version; do not remove this option and let Docker silently create mistyped source directories in real projects.

### Step 4 — Use `exec` to Inspect Environment and Write a File

```bash
docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  printenv APP_ENV

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  cat /workspace/input.txt

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  sh -c 'printf "from-app\n" > /data/from-app.txt'
```

Expect `development` and `revision=1`. `/data/from-app.txt` is written into the **named volume**, not the container's ephemeral writable layer. `exec` runs a temporary process to write the file while `APP_STARTED` from PID 1 remains in `app`'s logs.

In multi-process environments, `exec` runs under the container's configured user and working directory (or overridden flags), **not inside PID 1's shell**. In-memory variables set by PID 1 after startup do not automatically appear in a new `exec` process.

### Step 5 — Use `run` to Execute a Profiled Tool

Without enabling `--profile tools`, target `tool` directly:

```bash
docker compose -p dev-actions-lab -f compose.yaml run --rm -T tool \
  sh -c 'cat /workspace/input.txt; cat /data/from-app.txt; printf "from-tool\n" > /data/from-tool.txt; echo TOOL_FINISHED'
```

Expected output:

```text
revision=1
from-app
TOOL_FINISHED
```

`run` creates a **one-off container** for `tool`; `--rm` removes that container when the command finishes. The task reads source from the read-only bind mount, reads `from-app.txt` in the named volume, and writes `from-tool.txt` into the same volume. Even though the one-off container was deleted, `/data/from-tool.txt` persists because it belongs to the volume.

Verify from the running `app` container:

```bash
docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  cat /data/from-tool.txt

docker compose -p dev-actions-lab -f compose.yaml ps -a
```

Expect `from-tool`; the `app` service was not replaced. Do not expect `tool` to appear as a **long-lived service container** in `ps -a` after `run --rm`; it was a one-off container and was cleaned up.

An environment override affecting only the one-off container:

```bash
docker compose -p dev-actions-lab -f compose.yaml run --rm -T \
  -e TASK_MODE=preview tool printenv TASK_MODE
```

Expect `preview`. This command neither injects `TASK_MODE` into the running `app` container nor modifies `tool`'s service definition in the Compose file.

### Step 6 — Use `cp` to Push Files In and Pull Files Out

Copy a file from host into **`app` container's writable layer**:

```bash
docker compose -p dev-actions-lab -f compose.yaml cp \
  ./sample.txt app:/tmp/sample.txt

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  cat /tmp/sample.txt
```

Expect `copied-from-host`. This file was added to the current container, **not** the image or named volume. If the container is recreated, this file is normally lost.

Next, copy `tool`'s artifact out of the volume from the container to the host:

```bash
docker compose -p dev-actions-lab -f compose.yaml cp \
  app:/data/from-tool.txt ./out/from-tool.txt
```

Inspect `out/from-tool.txt` on the dev machine; it contains `from-tool`. Pulling through `app` works because `app` mounts the same named volume `tool` just wrote to. `cp` did not "read from the deleted `tool` container"—it read from the **existing `app` container** where the volume data persisted.

Try adding a file via the **bind mount** without `cp`:

```bash
docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  sh -c 'printf "written-into-bind\n" > /workspace/generated.txt'
```

`src/generated.txt` appears immediately on the host because `/workspace` is bind-mounted. This shows that for frequently shared source/fixtures, bind mounts eliminate repetitive copying, while `cp` suits single ad-hoc files or short-lived artifacts.

### Step 7 — Recreate to See Which Files Survive

```bash
docker compose -p dev-actions-lab -f compose.yaml \
  up -d --force-recreate app

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  sh -c 'if test -e /tmp/sample.txt; then echo "unexpected tmp copy"; else echo "temporary copy gone"; fi'

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  cat /data/from-tool.txt

docker compose -p dev-actions-lab -f compose.yaml exec -T app \
  cat /workspace/generated.txt
```

Expected:

```text
temporary copy gone
from-tool
written-into-bind
```

The file copied with `cp` into `/tmp` **lived only in the old container's writable layer**, so it disappeared on recreation. Files in the named volume and bind mount survived because they have independent lifecycles. Do not confuse `--force-recreate` with `--build`: recreating a container never automatically bakes manual files into the image.

### Step 8 — Clean Up Stack While Keeping Data if Needed

```bash
docker compose -p dev-actions-lab -f compose.yaml down
docker volume inspect dev-actions-lab_app_data
```

After a normal `down`, named volume `dev-actions-lab_app_data` remains intact and `src/generated.txt` stays on the host. `out/from-tool.txt` was created on the host by `cp` and is not touched by `down`. **Never run `down --volumes` when data must be kept**; delete volumes only after confirming the exact project, exact volume, and that data loss is acceptable.

## 6. Daily Workflow: Which Tool to Choose?

| Real-World Situation | Start With | Why |
| --- | --- | --- |
| Check actual config file inside running API | `docker compose exec -T api ...` | Views the running container's exact filesystem/mounts. |
| Open a debug shell and run multiple manual commands | `docker compose exec api sh` | Convenient interactively; creates no new container. |
| Run one-time test suite using project image/dependencies | `docker compose run --rm -T tester ...` | Creates one-off container, clean exit code capture and cleanup. |
| Run data migration | `docker compose run --rm migrator ...` | Dedicated job, **requires backups, permissions, and idempotency checks**. |
| Copy a small fixture from laptop into container | `docker compose cp ./fixture.json api:/tmp/fixture.json` | Avoids editing Dockerfile for a one-off experiment. |
| Extract test artifact from container to host | `docker compose cp tester:/results/report.xml ./out/report.xml` | Works while `tester` container still exists; saves artifact on host. |
| Edit source continuously with hot reload | Bind mount code, then `exec` when needed | Eliminates repetitive copying; needs file permissions and watcher. |
| Change environment or mounts of running service | Edit Compose, run `up -d` to recreate as needed | `exec`/`run`/`cp` do not update running service container config. |
| Make a dependency or file present in every container | Dockerfile `COPY`/`RUN`, then rebuild image | Manual `cp` steps are not reproducible after recreate. |

Across a team, prefer operations that **can be scripted** for shared workflows: `run --rm` for controlled tests/migrations; `exec -T` for lightweight checks on running services; and `cp` for transferring artifacts/fixtures. Interactive shells are great for investigation, but never let manual in-container tweaks become "tribal knowledge."

## 7. Filesystem, Environment, and Network Differences Across Commands

### Filesystem and User

`exec` shares **the existing container's exact filesystem and mounts**, seeing the same files as that service. `run` gets a fresh writable layer, yet may attach **the same named volumes/bind mounts** defined on the service. `cp` writes to the target path, so its durability depends on whichever mount covers that path.

The running user can vary depending on service `user:`, image `USER`, or `-u`. When `cp` writes files with mismatched ownership, non-root app users may fail to read them. Before reaching for `chmod` or running as root, inspect `id`, `ls -l`, `read_only` mounts, and host/volume permission rules.

### Environment and Effective Configuration

`docker compose run -e NAME=value` sets variables in the **one-off container**; `docker compose exec -e NAME=value` sets variables for the **exec process**; neither alters the Compose file or the stored environment of existing service containers. `docker compose config` reflects the **latest Compose model from current files/env**, whereas a running container may have been created from an older config.

For sensitive variables, avoid dumping full `env`, `inspect Config.Env`, or `config` outputs into unprotected CI logs. Manage secrets with a secret store or Compose `secrets:` scoped per service; a one-off container may also inherit secrets/volumes declared on its service.

### Network and Ports

A `run` one-off container typically joins the service's networks, allowing it to reach dependencies by service name and **container port**. However, `run` leaves service ports unpublished on the host by default. `exec` does not alter a container's network namespace; it simply starts a new process inside the container's existing network.

Never use `localhost` inside a container to call another service; `localhost` refers to that container itself. When debugging network errors, check source callers, DNS, container ports, and healthchecks rather than publishing extra host ports unnecessarily.

## 8. Profiles, Dependencies, and Container State

These three commands interact with services differently:

- `exec` requires an **already running service container**. If `tool` is behind an inactive profile with no container, `exec tool sh` will not create it.
- `run` can **directly target a service whose profile is not enabled**, like `run --rm tool` in the lab. This does not start all other services in that profile.
- `cp` needs a Compose-resolved container for that service name. If the service is only defined and never created, or if a one-off container was already deleted by `--rm`, you cannot `cp` from it.

`depends_on` also behaves differently: `run` can start dependencies before creating the one-off container; `exec` operates strictly inside a running container and **never starts dependencies**. Only pass `--no-deps` to `run` when you intentionally want to skip creating/starting dependencies.

When a service scales to multiple replicas, `exec`/`cp` must target the right replica or container as supported by the CLI; copying a file into replica 1 does not update other replicas. For uniform configuration across replicas, build an image or mount centrally managed data instead of manual copying.

## 9. Common Errors and Diagnosis

| Symptom | Common Cause | Check or Fix |
| --- | --- | --- |
| `docker compose exec api sh` says service is not running | Not started with `up`, container exited, or wrong project/profile | `docker compose ps -a`, logs; start service properly before `exec`. |
| `exec: "bash": executable file not found` | Minimal image only includes `sh` or no shell | Use binaries present in the image; don't assume Bash/curl exist. |
| CI errors with "input device is not a TTY" | `exec` allocates a TTY by default while runner has none | Pass `docker compose exec -T`, handle stdin/exit codes cleanly. |
| `run --rm test` finishes and container is gone | One-off container was deleted by `--rm` | Capture output/exit codes/artifacts before exit or write artifacts to a volume. |
| `run` doesn't open host ports like `up` | `run` omits service ports by default | Pass `--service-ports`/`-p` only when needed and without port conflicts. |
| `run app command` still runs old entrypoint | Overriding command does not override entrypoint | Check Dockerfile/entrypoint; consider explicit `--entrypoint`. |
| `run --no-deps` cannot reach DB | Dependency wasn't started/ready | Start dependency or omit `--no-deps`; inspect healthcheck. |
| `exec -e FOO=bar` leaves app using old value | Env applies only to the `exec` process | Update runtime config and run `up` to recreate if needed. |
| `cp` reports no container found | Service not created yet, wrong project/replica, one-off already `--rm`'d | Run `ps -a` and verify project and service name. |
| `cp ./file app:/tmp/file` works, lost after recreate | File lived in old container's writable layer | Use Dockerfile `COPY` or volume/bind mount for persistence. |
| `cp` into `/workspace` fails as read-only | Target belongs to a read-only bind mount | Copy to a writable path or adjust mount design intentionally. |
| File copied from container to host has different permissions/owner | UID/GID mismatch, `cp` behavior, or host filesystem | Inspect real permissions; manage user/mode intentionally. |
| Two CI jobs overwrite the same file in a volume | `run` shares a named volume or bind mount | Isolate projects/jobs, volume names, and paths; handle locking. |
| `cp` pulled from the wrong container unnoticed | Two projects share service names on a different daemon/context | Check `docker context show`, `-p`, and `-f` before acting. |
| Debug env/file dump leaks tokens | Running `printenv`/`cat` on sensitive sources | Scope variables/files inspected, redact logs, revoke leaked credentials. |

A short investigation sequence:

```bash
docker context show
docker compose -p dev-actions-lab -f compose.yaml config --quiet
docker compose -p dev-actions-lab -f compose.yaml ps -a
docker compose -p dev-actions-lab -f compose.yaml logs --tail=50 app
docker compose -p dev-actions-lab -f compose.yaml exec -T app id
```

If the issue lies in app/runtime behavior, inspect the **actual running container**. If the issue lies in a one-off task, check `run`'s command/entrypoint/env/dependencies. If copying fails, verify host paths, target mounts, permissions, and container existence.

## 10. Data Safety, Secrets, and Operational Habits

A few principles let you use all three commands without harming the stack:

1. **Identify Docker context and project:** verify `docker context show`, `-p`, and `-f` before `exec`ing write/delete commands or `cp`ing into containers.
2. **Distinguish read-only from writes:** `exec cat` is very different from `exec rm -rf`. Never run destructive commands on production-data services out of muscle memory.
3. **Never treat `run --rm` as "leaves no trace":** tasks can modify databases, external services, named volumes, bind mounts, or queue messages.
4. **Never use `cp` as software delivery:** files manually copied into writable layers vanish on recreate, breaking reproducibility.
5. **Keep secrets out of debug output:** env vars, `/run/secrets` mounts, and logs can hold credentials. Never paste raw outputs into tickets/CI.
6. **Isolate CI:** use a dedicated project name, volume, and workspace per job, pull artifacts out before cleanup, and clean up containers after saving needed logs.
7. **Use healthchecks properly:** `ps running` doesn't prove backends are ready; one-off tasks calling a DB still need readiness conditions and retries.
8. **Scope cleanup tightly:** run `docker compose down` on the right project; never run `down --volumes` or daemon-wide prune when persistent data exists.

For migrations, track schema versions, backups, rollback plans, and authorized operators. For integration tests, use `run --rm -T tester ...` to capture exit codes, while saving artifacts to a bind mount/named volume or copying them out with `cp` **before the one-off container is removed**.

## 11. CI Task Pattern and Exit Code Checking

A simple CI job can follow this sequence:

```bash
docker compose -p ci-job-123 -f compose.yaml config --quiet
docker compose -p ci-job-123 -f compose.yaml up -d app
docker compose -p ci-job-123 -f compose.yaml ps

# Run check command in existing container
docker compose -p ci-job-123 -f compose.yaml exec -T app \
  sh -c 'test -r /workspace/input.txt'

# Run one-off container; CI inspects command exit code
docker compose -p ci-job-123 -f compose.yaml run --rm -T tool \
  sh -c 'test -r /workspace/input.txt; cat /workspace/input.txt'

# Collect artifact from app service if corresponding file/volume was created
docker compose -p ci-job-123 -f compose.yaml cp \
  app:/data/from-app.txt ./out/from-app.txt

docker compose -p ci-job-123 -f compose.yaml down
```

This example assumes `./src/input.txt`, `./out`, and `/data/from-app.txt` **already exist** as created in the lab. If the artifact is missing, `cp` fails; in real pipelines collect artifacts at the exact right step. CI runners have their own timeout and cleanup hooks; ensure failing commands fail the job (e.g., shell `set -e` where appropriate) instead of continuing to a false green pass.

Never hardcode a static project name like `ci-job-123` for parallel jobs on the same daemon: they will collide on containers/volumes/networks unintentionally. The name is illustrative; pipelines should generate unique IDs per job and protect secrets in environment variables.

### A Note on Host Shell Redirection

This command:

```bash
docker compose exec -T app sh -c 'echo data > /tmp/file'
```

redirects **inside the container** because the whole expression sits inside `sh -c`. By contrast:

```bash
docker compose exec -T app cat /tmp/file > ./out/file
```

the `>` is handled by the **host shell**; stdout streams from the container and is written into a host file. Both forms are useful, though you must mind permissions, encoding, newlines, and paths. For binary files or directory trees, `docker compose cp` is usually safer and clearer than text stream redirection.

## 12. Checklist and Self-Check Questions

- [ ] Distinguish `exec` (new process in running container), `run` (new one-off container), and `cp` (transfer files).
- [ ] Know `exec` does not re-run the entrypoint, alter PID 1's environment, or update Compose config.
- [ ] Pass `exec -T` and `run -T` for non-interactive/CI runs without a TTY.
- [ ] Know `run --rm` deletes the one-off container, not data written to volumes, bind mounts, or databases.
- [ ] Understand `run` can start dependencies, and `--no-deps` should only be passed intentionally.
- [ ] Know `run` does not publish service ports by default; `--service-ports` requires checking port conflicts and security.
- [ ] Never confuse overriding `COMMAND` in `run` with overriding `ENTRYPOINT`.
- [ ] Use `docker compose cp ./file app:/path` and `docker compose cp app:/path ./file` in the proper direction.
- [ ] Distinguish writable layers, bind mounts, and named volumes when predicting whether files survive `recreate`/`down`.
- [ ] Know `exec`/`cp` target the exact container/service/project and can differ across replicas.
- [ ] Verify users/permissions, profiles, networks, healthchecks, and secrets before running data-modifying commands.
- [ ] Save CI artifacts before cleanup, tear down the exact project, and avoid deleting named volumes that must persist.

**Question 1:** Service `api` is running. You want to inspect the actual config file inside the API container without creating a new container. What should you run? **`docker compose exec -T api cat /path/to/config`**, given a valid path and permissions.

**Question 2:** You want to run a one-time test suite using service `tester`'s image/volumes/network and auto-clean the container afterward. What should you run? **`docker compose run --rm -T tester <test-command>`**. Remember the task can still leave data on shared volumes.

**Question 3:** You run `docker compose cp ./settings.json api:/tmp/settings.json` and then recreate API. Does the file remain? **Usually no**, if `/tmp` is not a persistent mount; the copied file resided in the old container's writable layer.

**Question 4:** Does `docker compose run --rm -e DEBUG=1 tester ...` change environment variables inside the already running `api` container? **No.** It sets the variable only inside that one-off container.

**Question 5:** `tester` and `api` mount the same named volume `shared_data`; the one-off `tester` writes a file and exits with `--rm`. Can `api` still see the file? **Yes, typically**, if both mount the same volume with compatible read/write permissions. `--rm` does not delete volume data.

**Question 6:** Why doesn't `docker compose run api ...` let host clients reach ports declared in `services.api.ports`? **Because `run` does not publish service ports by default.** Only open ports when clearly needed and without host port conflicts.

**Question 7:** A CI job needs `/results/report.xml` from a one-off container, yet runs `run --rm` before running `cp`. What happens? **The container is already gone**, leaving no target to `cp` from. Write the artifact to a shared volume/bind mount or keep the container until after copying.

**Conclusion:** Choose `exec` to act inside an **active container**, `run` to launch a **one-off container** from a service definition, and `cp` to **transfer files** between host and container. For reproducible development workflows, understand environment variables, networking, mounts, and container lifecycles; never assume one-off tasks leave persistent data untouched; and turn repeated manual steps into configuration or CI-tested scripts.
