# Container Exits Immediately Due to Startup Command, Config, or Missing Dependencies

You run `docker run -d ...` or `docker compose up -d`, Docker returns a container ID and briefly reports `Started`, yet seconds later the container sits in `Exited` state. Running `docker start` again just makes it exit right away. Did Docker Engine break, is the image bad, or did the app crash?

**You cannot conclude anything solely from the word "Exited."** A container executing a one-off task and finishing cleanly will also exit. A long-running HTTP server can exit because of missing config variables, wrong `CMD`/`ENTRYPOINT`, missing executable, missing runtime libraries, volume permission denial, connecting to a database too early, or being killed by the kernel out-of-memory killer. Each cause demands **different evidence and fixes**.

In the **Troubleshooting and Diagnostics** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, this lesson focuses on **diagnosing containers that exit immediately due to startup commands, configuration, or missing dependencies**, spanning Docker Engine, images, Dockerfiles, networking, volumes, BuildKit, and Compose. The goal is finding the **first exit trigger** via logs, exit codes, and effective config—never masking failures with restart loops, `sleep infinity`, or `--privileged`.

**Principle:** determine *whether the container is designed to be long-running* first, then verify *whether the main process actually started*, *whether the app parsed its config*, and *whether dependencies were ready at startup*.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a container **exiting normally (exit 0)** from **exiting abnormally**; understand that `Exited` is a lifecycle state, not automatically an error.
2. Gather proper evidence using `docker ps -a`, `docker logs`, `docker inspect`, `docker events`, and Docker Compose equivalents.
3. Analyze the effects of `ENTRYPOINT`, `CMD`, `command:`, `entrypoint:`, shell form, exec form, working directory, and PID 1's role.
4. Identify `executable file not found`, `permission denied`, `exec format error`, shebang/CRLF issues, and dynamic linker/shared library failures.
5. Diagnose environment/secret gaps, invalid configs, read/write permissions, and authentication errors from external dependencies.
6. Distinguish **dependency started** from **dependency ready**, and understand service DNS, healthchecks, `depends_on`, and startup retries.
7. Recognize signs of OOM kills, signal-driven exit codes, disk/volume permissions, and failures happening **before the process runs**.
8. Use restart policies intentionally without hiding crash loops or causing retry storms.
9. Complete a self-contained lab covering clean exits, missing configuration, and dependency readiness races.
10. Write a runbook covering symptoms, evidence, hypotheses, tests, fixes, and post-fix verification.

## 1. A Container Runs and Exits According to Its Main Process Lifecycle

Docker manages a container's lifecycle around its **main process**. When that process ends, the container transitions to exited; Docker does not keep it `running` merely because ports are `EXPOSE`d, a network is attached, or the image is valid.

~~~mermaid
flowchart TD
    A["docker run / compose up"] --> B["Engine creates and starts container"]
    B --> C{"Did the main process start?"}
    C -->|No| D["Process create / exec / mount / runtime error"]
    C -->|Yes| E{"Is the command designed to exit?"}
    E -->|Yes| F["Exit code 0 or one-off result"]
    E -->|No| G{"Did the app initialize cleanly?"}
    G -->|No| H["Config / dependency / permission / runtime error"]
    G -->|Yes| I["Running: serving or consuming jobs"]
    I --> J{"Received stop / crash / OOM?"}
    J -->|Yes| K["Exit / restarting / killed"]
~~~

### 1.1. `Exited (0)` Is Success in Many Cases

Example:

~~~bash
docker run --name exit-lab-once alpine:3.21 sh -c 'echo task-complete'
docker ps -a --filter name=exit-lab-once
docker logs exit-lab-once
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' exit-lab-once
~~~

Expected:

~~~text
task-complete
exited 0
~~~

The Alpine container executes `echo` and the shell exits; this is **correct behavior** for a one-off command. If you want an HTTP server running continuously, `CMD` must run the server in the foreground. If you want a migration job to finish and exit with code 0, there is **no need** to keep the container alive indefinitely.

After the lab:

~~~bash
docker rm exit-lab-once
~~~

**Note:** this example uses a fixed container name, so run it only if that name is unused. If a container with that name already exists, **do not delete existing containers** to test; pick a different lab name.

### 1.2. `Exited` vs. `Restarting`, `Created`, and `Unhealthy`

| Status/symptom | Meaning | Next thing to inspect |
| --- | --- | --- |
| `Exited (0)` | Main process exited with code 0 | Check if this is meant to be a batch/one-off job |
| `Exited (1)` or non-zero | Process likely reported an app error | Logs, config, tracebacks, `State.Error` |
| `Restarting` | Restart policy is restarting the process/container | Restart count, timestamped logs |
| `Created` | Container created yet never started cleanly | Engine/runtime error, mounts, exec |
| `Running` | Main process is alive | Does not prove the app is serving/ready |
| `Unhealthy` | Healthcheck failed repeatedly per policy | Health log, endpoint, dependencies |
| `OOMKilled=true` | Engine recorded container was OOM killed | Memory events/limits, workload, host |

A container staying `running` while the main app is stuck also requires diagnosis, though it differs from `Exited`. **A failing `HEALTHCHECK` does not automatically cause Docker Engine to restart a container**; restarting on unhealthy requires separate orchestration/monitoring logic.

### 1.3. Three Quick Triage Questions

1. **Should this process stay running continuously?** HTTP servers and queue consumers usually should; migrations/batch jobs/`echo` should not.
2. **Are there logs from the main process?** If not, suspect failures before the app started (executable/mount/entrypoint/runtime).
3. **What are the actual exit code, `OOMKilled`, and `State.Error`?** They narrow down categories, though none alone proves root cause.

## 2. Initial Diagnostic Commands: Read First, Fix Later

Do not delete the container immediately after it exits. Preserve metadata, logs, and timestamps to find the fault:

~~~bash
docker context show
docker ps -a
docker logs --timestamps --tail 200 CONTAINER_NAME
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' CONTAINER_NAME
docker inspect --format '{{.State.Error}}' CONTAINER_NAME
docker inspect --format '{{.State.StartedAt}} {{.State.FinishedAt}}' CONTAINER_NAME
~~~

Replace `CONTAINER_NAME` with a container **you own and verified**. On Docker Desktop or remote contexts, confirm the active Docker Engine first; `docker ps` only lists running containers, so finding exited ones requires `-a`.

### 2.1. Inspect the Exact Command the Container Received

~~~bash
docker inspect --format '{{json .Config.Entrypoint}}' CONTAINER_NAME
docker inspect --format '{{json .Config.Cmd}}' CONTAINER_NAME
docker inspect --format '{{.Config.WorkingDir}} {{.Config.User}}' CONTAINER_NAME
docker inspect --format '{{.Image}}' CONTAINER_NAME
~~~

These fields reveal whether the container tried to invoke a shell, binary, or script, plus its working dir and user. They reflect the **created container's** config, which may **differ** from the Dockerfile currently sitting in your repo if the image was rebuilt or Compose overrode commands.

To compare against the image:

~~~bash
docker image inspect --format '{{json .Config.Entrypoint}}' IMAGE_REF
docker image inspect --format '{{json .Config.Cmd}}' IMAGE_REF
~~~

When debugging, never look solely at the Dockerfile on your laptop; verify the **actual image ID/digest and config of the failing container**.

### 2.2. Logs Can Be Empty Even When Startup Fails

`docker logs` reads stdout/stderr captured by Docker's configured logging driver. If the failure occurs **before PID 1 is exec'd**—for instance, missing binary, non-executable entrypoint, broken mount, or runtime failure—the app **never prints any logs**.

In that case inspect:

- Stderr **printed immediately during `docker run`/`docker compose up`**.
- `docker inspect` → `.State.Error` and timestamps.
- `docker events` around reproduction, plus Docker daemon logs if authorized.
- Command/entrypoint config, mounts, and image/platform.

Empty `docker logs` does **not** mean the app ran cleanly or had no error.

### 2.3. Distinguish Docker CLI Exit Codes from Application Exit Codes

Per `docker run` documentation, the CLI uses distinct exit codes:

| Return code | In `docker run` CLI | What to distinguish |
| --- | --- | --- |
| `125` | Docker daemon/CLI error preventing container launch | No main process started, so no app logs |
| `126` | Contained command found yet cannot be invoked | Missing execute permission or bad executable format |
| `127` | Contained command cannot be found | Wrong path or absent in image |
| Other (e.g., 1, 2, 23) | Usually the executed process's exit code | Read app logs/contract |

**Note:** the return code of the **`docker run` CLI command in your terminal** does not always equal `.State.ExitCode` of an already-created/started container. OCI runtime errors before `exec` can be surfaced at the Engine/CLI layer; read both CLI output and container metadata if the container exists.

### 2.4. Common Exit Codes—Clues, Not Final Proof

| Exit code / signal | Common meaning | Do NOT jump to concluding |
| --- | --- | --- |
| `0` | Process completed normally per its logic | That it is healthy if the service **should stay running** |
| `1` | General application error | Whether env or DB caused it |
| `2` | Invalid arguments/usage in some programs | Same meaning across all apps |
| `126`/`127` | Cannot invoke / command not found | Without checking both Docker CLI and shell/binary |
| `137` | Often `SIGKILL` (128+9) | **Always** OOM; could be manual kill or stop timeout |
| `143` | Often `SIGTERM` (128+15) | Always a crash; could be normal `docker stop` |
| `139` | Often `SIGSEGV` (128+11) | Cause without crash report/native traces |

`128 + signal` is a common shell/tooling convention, **not a universal guarantee**. Verify `.State.OOMKilled`, stop/kill events, logs, and app exit behavior before stating a cause.

### 2.5. Docker Compose: Inspect the Interpolated Configuration Too

~~~bash
docker compose -p PROJECT config
docker compose -p PROJECT ps -a
docker compose -p PROJECT logs --timestamps --tail 200 SERVICE
~~~

`PROJECT` and `SERVICE` are placeholders. Run from the **right Compose directory** or pass explicit `-f`/`--project-directory`; `-p` **does not substitute** for picking the right Compose YAML.

On real projects, `docker compose config` can print **secrets/environment values**. Run it only in controlled terminals/artifacts, and redact passwords, tokens, and credentialed URLs before sharing.

In supporting Compose versions, you can run:

~~~bash
docker compose -p PROJECT config --quiet
~~~

to validate syntax without printing the full model. Still, valid YAML **does not** guarantee the binary exists in the image or the database is ready.

### 2.6. Watch Events When Containers Exit Too Quickly

To investigate fleeting failures, open one terminal to watch:

~~~bash
docker events --filter type=container
~~~

In another terminal, reproduce **only on a lab container**. Narrow with time ranges and `--filter container=...` to cut noise, or pass `--since`/`--until` to inspect recent history if the daemon still retains it. `docker events` is an Engine event stream, not a durable log archive or permanent audit trail.

**Never reproduce by repeatedly restarting a production service** when that risks duplicate side effects, migrations, or outages.

## 3. Startup Command Causes: `CMD`, `ENTRYPOINT`, and Compose

In a Dockerfile, `CMD` defines the default command/arguments while `ENTRYPOINT` defines the image's primary executable. Arguments to `docker run IMAGE ...` or Compose `command:`/`entrypoint:` can alter the effective command.

### 3.1. Understand Exec Form vs. Shell Form

| Dockerfile | Effective execution | Consequence |
| --- | --- | --- |
| `CMD ["python", "-u", "app.py"]` | Runs Python directly in foreground | Signals reach main process cleanly |
| `CMD python -u app.py` | Shell form, typically via `/bin/sh -c` on Linux | Watch PID 1, signals, shell variables |
| `ENTRYPOINT ["/app/server"]` | Sets primary executable | Exec-form `CMD` appends arguments |
| `ENTRYPOINT ["/app/entrypoint.sh"]` | Runs entrypoint script | Script must exist with right shebang/perms |
| `CMD ["sh", "-c", "python app.py &"]` | Starts app in background, then shell exits | Container exits immediately |
| `CMD ["sleep", "infinity"]` | Keeps `sleep` alive | **Does not** prove the actual app runs |

In exec form, Docker does not perform shell expansion like `$VAR`, wildcards, pipes, or redirection. If shell features are needed, invoke a shell explicitly and verify that shell exists in the image.

Example:

~~~dockerfile
# Works if app.py exists and Python is installed in the image.
FROM python:3.13-alpine
WORKDIR /app
COPY app.py /app/app.py
CMD ["python", "-u", "/app/app.py"]
~~~

**Do not** expect `CMD ["python", "-u", "$APP_FILE"]` to expand `APP_FILE`; if runtime selection via environment is genuinely required, use a validated entrypoint script instead of building commands from arbitrary user input.

### 3.2. `CMD` Exits Immediately: Correct Behavior, Wrong Goal for a Service

~~~dockerfile
FROM alpine:3.21
CMD ["sh", "-c", "echo 'startup done'"]
~~~

If used as an HTTP backend, this container exits immediately **with code 0** because the command merely prints one line. No server process runs; adding `EXPOSE 8080` or Compose `ports:` **will not keep the container alive**.

Fix by configuring the **right foreground server command**. For example, with Nginx:

~~~dockerfile
FROM nginx:alpine
CMD ["nginx", "-g", "daemon off;"]
~~~

`daemon off;` stops Nginx from daemonizing and exiting the foreground process. For Node/Python/Java apps, run the main process directly instead of calling a build/test script that exits.

### 3.3. Backgrounding with `&`: Container Exits When the Shell Exits

Faulty example:

~~~dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py .
CMD ["sh", "-c", "python /app/app.py &"]
~~~

The shell starts Python in the background, has **no foreground work left**, and exits. The container transitions to `Exited (0)` despite spawning a child process. Adding `sleep infinity` to hold the container open merely **hides** an unsupervised app whose signals, logs, and exit codes no longer reflect reality.

Fix:

~~~dockerfile
CMD ["python", "-u", "/app/app.py"]
~~~

If a shell wrapper is truly needed to prepare the environment:

~~~sh
#!/bin/sh
set -eu
# Validate required permissions and config here.
exec python -u /app/app.py
~~~

`exec` replaces the shell process with Python so stop signals go directly to the application instead of an intermediate shell wrapper.

### 3.4. Compose `command` Can Override Image `CMD`

Suppose the image defines:

~~~dockerfile
CMD ["python", "-u", "/app/app.py"]
~~~

Yet Compose specifies:

~~~yaml
services:
  api:
    image: example/api:1
    command: ["python", "-m", "compileall", "/app"]
~~~

The service runs the compile task and **exits when finished**, never starting the API server. This frequently happens after pasting a test/migration command into `command:`.

Inspect:

~~~bash
docker compose -p PROJECT config
docker inspect --format '{{json .Config.Cmd}}' CONTAINER_NAME
docker inspect --format '{{json .Config.Entrypoint}}' CONTAINER_NAME
~~~

In Compose, `command: null` restores the image's `CMD`; empty strings or empty lists can **clear `CMD`**. Always base conclusions on the effective Compose config, not just the Dockerfile.

### 3.5. Compose `command` Does Not Automatically Spawn a Shell

Configuration:

~~~yaml
services:
  api:
    image: example/api:1
    command: "echo hello && python /app/app.py"
~~~

**Never assume** Compose runs the whole string through `/bin/sh -c`. On an image with an executable `ENTRYPOINT`, everything after may be passed as **literal arguments** to the entrypoint rather than two chained shell commands.

When shell execution is genuinely intended:

~~~yaml
services:
  api:
    image: example/api:1
    command: ["/bin/sh", "-c", "echo hello && exec python /app/app.py"]
~~~

This is only a **pattern**; it does not guarantee `/bin/sh` or Python at that path exist in every image. `scratch`/distroless images often have no shell at all. Prefer invoking the executable directly and doing init checks inside the app or a purpose-built entrypoint.

### 3.6. How `ENTRYPOINT` and `CMD` Combine

Example:

~~~dockerfile
ENTRYPOINT ["/app/server"]
CMD ["--port", "8080"]
~~~

Docker normally combines them into:

~~~text
/app/server --port 8080
~~~

If you run:

~~~bash
docker run IMAGE_REF --help
~~~

with an exec-form `ENTRYPOINT`, `--help` becomes an **argument to `server`**, so the server may print usage and exit 0. That differs from an image with only `CMD`.

To override **`ENTRYPOINT`**, use `docker run --entrypoint` or Compose `entrypoint:`; when overriding for debugging, remember you may skip essential setup logic. Restore the original image/Compose command for production.

### 3.7. `WORKDIR` and Relative Paths

~~~dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py /app/app.py
CMD ["python", "app.py"]
~~~

`app.py` is a relative path depending on `WORKDIR` and any Compose `working_dir:` override. If the image built at `/app` yet runtime cwd shifts elsewhere, Python reports:

~~~text
python: can't open file '/wrong-dir/app.py': [Errno 2] No such file or directory
~~~

**Fix:** use absolute paths for critical executables/scripts, verify files in the final image, and check `.Config.WorkingDir`. Never "fix" a missing copied file by mounting the entire host source tree into production.

## 4. Executable Fails to Launch: Path, Permissions, Architecture, and Loader

Not all crashes produce an application traceback. Many fail **as the OCI runtime tries to `exec` the main process**. These groups look similar yet have distinct causes.

### 4.1. `executable file not found in $PATH`

Example error:

~~~text
exec: "server": executable file not found in $PATH
~~~

Check:

- Do `ENTRYPOINT`/`CMD`/Compose `command` spell the binary name accurately?
- Was the executable copied into the **final image stage**?
- Is the binary's directory in `PATH`?
- Does the filename match Linux case sensitivity?
- Does a bind mount/volume **mask** the executable path built into the image?

If the image includes a shell:

~~~bash
docker run --rm --entrypoint /bin/sh IMAGE_REF -c 'pwd; command -v server; ls -l /app'
~~~

This is a **conditional diagnostic command**, not applicable to every image. `scratch`/distroless images lack a shell, `command -v`, and `ls`. For those, inspect the Dockerfile/stages, metadata, build artifacts, or use approved debug tooling—**never copy a shell into a production image just for one-off debugging**.

### 4.2. `permission denied` on Exec

~~~text
exec /app/start.sh: permission denied
~~~

Hypotheses:

1. Script/binary lacks the executable bit.
2. Runtime user lacks access to the file or a parent directory.
3. Filesystem/mount has `noexec` or a security policy blocks execution.
4. Image/script was copied with unexpected owner/mode.

With a supporting BuildKit Dockerfile syntax, set modes explicitly:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
COPY --chmod=0755 start.sh /app/start.sh
ENTRYPOINT ["/app/start.sh"]
~~~

If the script need not be executed directly, invoke it via an interpreter:

~~~dockerfile
ENTRYPOINT ["/bin/sh", "/app/start.sh"]
~~~

**Apply only if the image actually has `/bin/sh`.** Running via an interpreter avoids requiring the execute bit on the script itself, yet **will not** bypass all permission/mount/security policies; still check shebang and line endings.

Never use `chmod -R 777` or `--privileged` as a default fix. Grant least-privilege access to the exact file/UID/GID.

### 4.3. `exec format error`: Architecture or Script Format Mismatch

~~~text
exec /app/server: exec format error
~~~

Investigate:

- Binary compiled for `linux/arm64` running on `linux/amd64`, or vice versa.
- Binary format incompatible with OS/ABI.
- Script executed directly without a valid shebang, or wrong file encoding.
- Multi-platform build picked the wrong `TARGETARCH`, copied from the wrong stage, or cross-compiled improperly.

Inspect platforms:

~~~bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' IMAGE_REF
docker info --format '{{.OSType}}/{{.Architecture}}'
docker buildx imagetools inspect REGISTRY_IMAGE_REF
~~~

`imagetools inspect` requires a valid registry image reference (`REGISTRY_IMAGE_REF` is a placeholder). A multi-platform manifest index does not guarantee the local image pulled the right binary inside. Check target platforms and actual build artifacts.

**Never treat emulation as a default production strategy.** While QEMU/binfmt can run foreign-architecture binaries on some hosts, performance, syscall coverage, and tooling differ. For production, build/cross-compile natively for the target platform and test the final image on target hardware.

### 4.4. File Exists Yet Reports "no such file or directory"

This is one of the most misleading errors. `/app/server` exists inside the container, yet exec reports:

~~~text
exec /app/server: no such file or directory
~~~

Often the binary is **dynamically linked** ELF requiring a **dynamic loader** absent from the final image—for instance, a glibc-built binary placed onto Alpine/musl or `scratch` lacking the loader/shared libraries.

Likewise, a script with shebang:

~~~sh
#!/usr/bin/env bash
~~~

fails with "not found" if `env` or `bash` is absent from the image, even though the script file itself exists.

**How to investigate:** inspect the binary's interpreter/dependencies with `file`, `readelf -l`, or inspection tools **outside the final image** when permitted, comparing libc/ABI. Do not hack glibc onto Alpine untested; pick a compatible runtime base, build truly static binaries, or ship the needed runtime shared libraries.

### 4.5. CRLF Scripts on Linux

A script authored on Windows may start with:

~~~text
#!/bin/sh\r\n
~~~

On Linux, `\r` causes the kernel to look for `/bin/sh\r` as the interpreter and fail with file not found.

**Fix:** enforce **LF** line endings when building/committing entrypoint scripts, and verify valid shebang and executable mode. Never switch containers to privileged mode over a CRLF issue.

### 4.6. Multi-Stage Build Missing an Artifact

~~~dockerfile
FROM golang:1.25 AS build
WORKDIR /src
# Assumes Go project files were copied and compile cleanly.
RUN go build -o /out/server .

FROM alpine:3.21
COPY --from=build /out/server /app/server
ENTRYPOINT ["/app/server"]
~~~

This snippet is **structural only**; it lacks Go source and does not guarantee Alpine compatibility if `CGO_ENABLED`/libc mismatch. Exit causes include:

- Wrong `COPY` path (build itself fails).
- Binary copied yet requires a missing dynamic loader.
- Artifact copied with the right name yet wrong architecture.
- Startup script/config from builder stage **never copied to final stage**.

Separate **build failures** from **container start failures**, and verify on the **final image**, not solely the builder stage.

## 5. Missing Runtime Configuration: Environment, Secrets, Args, and Files

A "fail fast" application validates config immediately at startup; if a required variable is missing, it intentionally exits non-zero. That is usually **proper defensive behavior**, preventing the service from serving traffic under invalid or dangerous defaults.

### 5.1. Example of Intentional Environment Validation

With a POSIX shell inside the image:

~~~bash
docker run --name exit-lab-env alpine:3.21 \
  sh -c ': "${REQUIRED_MODE:?REQUIRED_MODE must be set}"; exec sleep 60'
~~~

When `REQUIRED_MODE` is unset, the shell prints an error and exits non-zero. Docker is not broken: the check **intentionally** aborted startup. When passed:

~~~bash
docker run -d --name exit-lab-env-ok --env REQUIRED_MODE=lab alpine:3.21 \
  sh -c ': "${REQUIRED_MODE:?REQUIRED_MODE must be set}"; exec sleep 600'
~~~

the container stays running with `sleep` for the bounded duration unless stopped earlier. Check with `docker ps`, then clean up:

~~~bash
docker stop exit-lab-env-ok
docker rm exit-lab-env-ok
docker rm exit-lab-env
~~~

**Never** treat `sleep 60` as a fix for a real HTTP server: this is purely a **diagnostic validation sample** without an app. If your Windows shell quotes differently, adapt to your shell's syntax; command examples assume a POSIX shell unless noted otherwise.

### 5.2. `.env` Does Not Automatically Enter the Container

With Compose, two layers are easily confused:

- `.env` (or CLI `--env-file`) supplies values **for Compose YAML interpolation**.
- A service's `environment:` or `env_file:` controls what environment variables enter the **container process**.

Example:

~~~dotenv
# .env used for Compose interpolation
APP_MODE=production
API_PORT=8080
~~~

~~~yaml
services:
  api:
    image: example/api:1
    environment:
      APP_MODE: "${APP_MODE:?APP_MODE is required}"
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8080"
~~~

If you omit `environment: APP_MODE: ...`, the app **does not** receive `APP_MODE` just because `.env` defines it. Image `ENV`, service `env_file`, and `environment` also follow specific precedence rules; verify **effective configuration**.

### 5.3. Compose `--env-file` vs. Service `env_file`

~~~bash
docker compose --env-file ./ci.env -p PROJECT config
~~~

`--env-file` before the subcommand supplies **Compose interpolation**. In contrast:

~~~yaml
services:
  api:
    env_file:
      - ./runtime.env
~~~

service-level `env_file` supplies **variables directly to the container**. When an app exits complaining of a missing variable, inspect the **right layer** rather than adding variables to a file the YAML never passes through.

**Security:** `docker compose config` and `docker inspect` can print secret values. Never paste full output into public tickets, shell history, or CI logs. Confirm presence and source using redacted checks.

### 5.4. Empty Variable vs. Unset Variable

Some apps treat an empty `"DATABASE_URL"` differently from an unset one. In Compose:

~~~yaml
environment:
  DATABASE_URL: ""
~~~

can **override** a value from `env_file` or Dockerfile `ENV` with an empty string. Seeing the key present does not guarantee a valid connection string.

Validate key names, types, and formats (URLs, ports, booleans, timeouts), fail fast when invalid, and log clear messages **without printing credentials**.

### 5.5. Misconfigured Secret or Config Mounts

An app may report:

~~~text
FileNotFoundError: /run/secrets/db_password
~~~

Baking `DB_PASSWORD` into the Dockerfile is the wrong answer. Check that the service declares `secrets:`, the secret source exists, the runtime UID can read the file, and the app reads the matching path. For bind-mounted configs, verify the **actual host path** and file-vs.-directory type.

A mispointed bind mount can mask config files or executables already inside the image. Mounting a fresh volume over an app folder can also hide image files depending on mount type and volume state. **Never echo secrets to stdout** to debug.

### 5.6. `USER` and Filesystem Permissions

If the final image sets:

~~~dockerfile
USER 10001:10001
~~~

yet the app writes to `/data` owned by root, startup may fail with:

~~~text
PermissionError: [Errno 13] Permission denied: '/data/cache'
~~~

Check runtime UID/GID, `docker inspect` mounts, filesystem permissions, read-only flags, SELinux/AppArmor policies, and rootless/user namespaces if relevant. Fix by **granting least-privilege access for that UID on the target path**—never switch the whole container to root or `--privileged`.

## 6. Missing or Unready Dependencies

A classic startup error:

~~~text
could not connect to database: connection refused
~~~

An app may **try connecting to the database once** at startup, error, and exit. Docker Engine has no idea your app expects PostgreSQL, Redis, Kafka, or an HTTP upstream unless you declare dependencies in Compose or implement resilience in the app.

### 6.1. Distinguish Connection Error Types

| App symptom | Hypothesis to check | Do NOT jump to concluding |
| --- | --- | --- |
| `Name or service not known` / DNS lookup failed | Wrong hostname, separate networks, transient DNS issue | Database is definitely down |
| `Connection refused` | IP reachable, yet no listener on port or app bound wrong interface | Firewall is always blocking |
| `Connection timed out` | Packet drops, wrong route/network policy, hung endpoint | Wrong password |
| `Authentication failed` | Bad credentials/DB role, empty/expired secret | Docker networking is broken |
| `TLS handshake failed` | Wrong CA/certificate/SNI/clock skew/protocol | Port is unreachable |
| `Database does not exist` | DB/schema uncreated or migrations incomplete | DB container never started |
| `Permission denied` | Volume/file/sandbox or resource permissions | Simply needs root |
| `HTTP 503` from dependency | Dependency accepts TCP yet is unready to serve | DNS is broken |

Read the **full error message** and walk the layers: hostname → DNS → TCP → TLS → authentication → protocol → schema/readiness. "Cannot connect to DB" is a **symptom**, not a root cause.

### 6.2. `localhost` Inside a Container Means That Container Itself

A Compose setup:

~~~yaml
services:
  api:
    image: example/api:1
    environment:
      DATABASE_HOST: localhost

  db:
    image: postgres:17
~~~

When `api` and `db` run in **two containers**, `localhost` inside `api` is **`api`'s own loopback**, not `db`. On a shared user-defined Compose network, use the **service name `db`**:

~~~yaml
services:
  api:
    image: example/api:1
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"

  db:
    image: postgres:17
    # Authentication/data/init variables provisioned separately per policy.
~~~

This is a **DNS-illustration sample**, not a complete production PostgreSQL Compose file. Real databases require proper credentials, volumes, initialization, and healthchecks.

**You do not need to publish `5432:5432` to the Docker host** for `api` to reach `db:5432` on the same Compose network. Publishing unnecessary ports increases attack surface without fixing startup.

### 6.3. Container Started ≠ Service Ready

Suppose a database process launches in 5 seconds yet takes 20 more seconds to replay WAL, initialize tables, or elect quorum. If the API connects at second 1 and exits, having Compose start the database before the API **is not enough**.

~~~mermaid
sequenceDiagram
    participant C as Compose
    participant DB as Database container
    participant API as API container
    C->>DB: Start
    DB-->>C: Process running
    C->>API: Start
    API->>DB: TCP connect
    DB-->>API: Refused / not ready
    API-->>C: Exit 1
    DB->>DB: Completes init / becomes ready later
~~~

Proper remedies include:

- Declaring dependency readiness via `healthcheck` and `depends_on: condition: service_healthy` in supporting Compose versions.
- Bounded retries with backoff in the application when a dependency is transiently unready.
- Failing **clearly** on permanent config errors (wrong hostname/credentials) instead of retrying forever.
- Separating **migration/init jobs** when schema must be ready before the API starts.

### 6.4. Startup Retries Must Be Bounded and Classify Errors

A sound pattern:

~~~text
validate configuration
for attempts = 1..N:
    try to connect to dependency
    if ready:
        continue startup
    if permanent error (invalid credential/schema):
        fail with explicit diagnostic
    sleep with capped exponential backoff and jitter
if deadline exceeded:
    exit nonzero, log sanitized reason
~~~

Avoid:

- Hardcoding `sleep 30` assuming the database is always ready by then (host speeds vary).
- Retrying infinitely on a bad password, leaving the container `running` yet unable to serve.
- Restarting an entire fleet every second during a dependency outage, causing a **thundering herd**.
- Letting every API replica run schema migrations concurrently at startup.

### 6.5. Test Dependencies from the **Right Network**

In a Compose project, inspect:

~~~bash
docker compose -p PROJECT ps -a
docker compose -p PROJECT logs --tail 100 db
docker compose -p PROJECT logs --tail 100 api
docker network ls
~~~

When a container **is running and contains suitable tools**, test DNS/TCP from **inside the Compose network**, e.g., if `getent` or `nslookup` is present:

~~~bash
docker compose -p PROJECT exec -T api getent hosts db
~~~

If `api` already exited, `exec` will fail because it requires a running container. Use a **one-off debug container** on that network if policy allows, or an approved image override—never bloat production runtime images just to ship `curl`/`nslookup`.

**Note:** `getent`, `curl`, and `nc` are absent in many images (especially distroless/`scratch`); "command not found" for a debug tool **does not prove** networking failed.

## 7. Compose `depends_on` and Healthchecks: Right Expectations, Right Limits

### 7.1. Short Syntax Only Orders Startup

~~~yaml
services:
  api:
    image: example/api:1
    depends_on:
      - db

  db:
    image: postgres:17
~~~

Per Compose semantics, the dependency starts before the dependent service, yet this **does not wait for the DB to actually accept connections**. The API can still exit if it connects immediately without retrying.

### 7.2. Long Syntax with `service_healthy`

~~~yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_PASSWORD: "demo-only-not-production"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  api:
    image: example/api:1
    depends_on:
      db:
        condition: service_healthy
~~~

This is an **illustrative structure**; `example/api:1` is not a real published image, and the password value is **fake—never use it in production**. Real databases require secure secrets and healthchecks tuned to actual DB/user/data state.

Compose waits for `db`'s healthcheck to report healthy **before creating/starting the dependent service**, depending on Compose version and mode. However:

- A healthcheck is only valid if its **test meaningfully matches** what the app needs.
- `pg_isready` checks that the server accepts connections; it **does not** prove app schemas are migrated or app user credentials are valid.
- Docker Engine does not normally restart a container solely because it transitions to `unhealthy`.
- A DB can start healthy and drop **after the API starts**; `depends_on` does not replace runtime reconnect logic.

### 7.3. `service_completed_successfully` for Init/Migration Jobs

For a safely designed one-off init job:

~~~yaml
services:
  migrate:
    image: example/app:1
    command: ["/app", "migrate"]
    restart: "no"

  api:
    image: example/app:1
    command: ["/app", "serve"]
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

In supporting Compose versions, `api` waits for `migrate` to finish with exit code 0. That **does not guarantee migration idempotency** on repeated runs, provide locks/transactions/rollbacks, or ensure backward compatibility with older app versions.

### 7.4. A Faulty Healthcheck Can Cause "Fails to Start"

Example:

~~~yaml
healthcheck:
  test: ["CMD", "curl", "-f", "http://127.0.0.1:8080/healthz"]
~~~

If a minimal image **lacks `curl`**, the healthcheck fails continuously even while the HTTP server works. If the app binds only `127.0.0.1` inside the container, the internal probe passes while **other containers** still cannot connect.

**Fix:** use a healthcheck tool already in the image or provide a dedicated lightweight probe, and verify ports/bind addresses—never disable all healthchecks just to hide startup errors.

### 7.5. Health/Readiness and Host Ports Are Two Different Layers

A container may start cleanly yet fail host port mapping because `0.0.0.0:8080` is already bound. Docker reports that during network/container setup, often leaving nothing in `docker logs`.

Before editing the app, inspect:

~~~bash
docker compose -p PROJECT ps -a
docker compose -p PROJECT config
docker ps --format '{{.Names}} {{.Ports}}'
~~~

Check host bindings, yet **never kill unrelated processes** or widen `ports` from `127.0.0.1` to wildcard just to clear an error; that could expose internal services to the LAN or Internet.

## 8. Resource Exhaustion, OOM, Filesystem, and Stale Images

### 8.1. Kernel OOM Kill vs. Out-of-Memory Exception

If a process exceeds its cgroup/container memory limit or the host hits memory pressure, the kernel may kill it. Signals:

~~~bash
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' CONTAINER_NAME
docker stats --no-stream
~~~

Exit `137` is commonly tied to `SIGKILL`, yet **insufficient alone** to prove OOM. `.State.OOMKilled=true` is strong evidence; corroborate with host kernel logs/memory events and timeline. `docker stats` only captures **the instant you measure**, missing spikes right before death.

Runtimes like JVM or Node can **exit themselves with an out-of-memory exception** before the kernel kills them; in that case `OOMKilled` may be `false`. Read application logs and runtime heap settings.

### 8.2. Docker Memory Limit Is Not Equal to Java/Python Heap

A container with:

~~~yaml
services:
  api:
    image: example/api:1
    mem_limit: 256m
~~~

can exhaust memory across runtime heap, native allocations, thread stacks, filesystem buffers, or shared libraries. Setting JVM heap equal to the entire cgroup limit leaves no headroom for native memory, triggering OOM. Never increase `mem_limit` endlessly without measuring; set appropriate budgets and concurrency, fix leaks, or stream large data.

### 8.3. Disk Full / Inode Exhaustion / Read-Only Filesystem

Errors like:

~~~text
OSError: [Errno 28] No space left on device
OSError: [Errno 30] Read-only file system
~~~

occur when an app creates cache/temp/log/lock or SQLite files at startup. Inspect:

- Docker Engine disk/data-root and quotas.
- Container writable layer, named volumes, or actual bind mounts used.
- `read_only: true`/`--read-only` rootfs and whether the app needs a writable `/tmp`.
- UID/GID/mount permissions (lack of permission differs from lack of space).
- Linux inode exhaustion even when free bytes remain.

**Never run `docker system prune -a --volumes` reflexively**: it can destroy unbacked-up data and rarely addresses the underlying growth (e.g., a full DB volume).

### 8.4. Stale Image Tag/Digest or Cache Means You Are Debugging Old Code

A developer edits the Dockerfile and runs:

~~~bash
docker compose up -d
~~~

yet the service still uses the old image because it wasn't rebuilt/pulled/recreated properly. You end up debugging a bug you already fixed in source, **not yet baked into the runtime image**.

In an authorized environment:

~~~bash
docker compose -p PROJECT images
docker compose -p PROJECT ps -a
docker inspect --format '{{.Image}}' CONTAINER_NAME
docker image inspect --format '{{.Id}}' IMAGE_REF
~~~

Compare the container's image ID against the intended artifact. To rebuild/redeploy when needed:

~~~bash
docker compose -p PROJECT up -d --build SERVICE
~~~

**Never run this directly on production without a plan**: building/recreating can interrupt traffic, change images/configs, and trigger startup side effects. In CI/registries, verify exact artifacts by digest, commit, and build provenance.

### 8.5. Image/Registry Pull Failures Happen Before Any Process Starts

When an image cannot be pulled due to registry auth, missing tag, rate limits, or missing platform manifest, the container **may never even be created or started**. Do not treat this as an application `Exited` case.

Classify:

- `manifest unknown` / image not found: wrong tag/digest.
- `unauthorized`: missing registry credentials/permissions.
- `no matching manifest for ...`: image lacks the requested platform.
- `failed to solve`/build error: Dockerfile/build context/BuildKit failure, not runtime crash.

Read output from `docker compose up`, `docker pull`, or build logs at the right stage. Never swap in `latest` without confirming compatibility and approval.

## 9. Restart Policies: Aid Recovery, Never Replace Root Cause Fixes

When a service exits right away, people often add:

~~~yaml
services:
  api:
    image: example/api:1
    restart: always
~~~

and watch Compose report `Restarting` endlessly. That **does not fix** missing env vars, wrong binaries, bad DB credentials, or migration conflicts; it only creates crash loops, noisy logs, and downstream load.

### 9.1. Comparing Common Policies

| Policy | General behavior | When appropriate |
| --- | --- | --- |
| `no` | Does not auto-restart | One-off/migration jobs or diagnostic labs |
| `on-failure` | Restarts on non-zero exit code per policy | Workers/servers designed to retry after transient crashes |
| `always` | Restarts per policy, with specific rules around manual stops/daemon restarts | Long-running services needing recovery |
| `unless-stopped` | Similar to `always`, respecting explicit user stops per semantics | Long-running services on Engine |

Policies have nuances around initial startup and manual stops; check official docs for your Engine version. **Never set `restart: always` on a batch job meant to run once and exit cleanly**, as it may re-execute work intended to happen once.

### 9.2. Restart Loops Destroy Diagnostic Clarity

If an app initializes DB connections on each boot, a restart loop can:

- Lock out accounts via repeated failed logins.
- Open floods of connections/requests simultaneously.
- Re-run migrations/cron/emails with side effects.
- Fill disk with logs.
- Bury the original first exit code/stacktrace under hundreds of retry logs.

In labs/incidents, you can temporarily disable restart policies **in a safe environment** to capture a single clean failure and keep the container exited. In production, plan maintenance/traffic failover before modifying policies.

### 9.3. Never "Fix" with `sleep infinity` or `tty: true`

Adding:

~~~yaml
command: ["sleep", "infinity"]
tty: true
~~~

makes a container look "running" on dashboards while **the real API/worker never runs**. `tty: true` and `stdin_open: true` are interactive terminal flags; they do not fix wrong executables, configs, permissions, or dependencies.

Listening servers must **run in the foreground**; one-off jobs must emit proper exit codes; workers must loop receiving/ACKing jobs and handle graceful shutdown.

### 9.4. Use Exit Code and Runtime Duration to Narrow Causes

When a service loops restarts, capture:

~~~bash
docker inspect --format '{{.RestartCount}} {{.State.ExitCode}} {{.State.StartedAt}} {{.State.FinishedAt}}' CONTAINER_NAME
docker logs --timestamps --tail 200 CONTAINER_NAME
~~~

Config validation errors appearing within milliseconds suggest bad config; DB errors after a connect timeout point to dependencies/networking; kills while memory climbs call for OOM analysis. Still, **timing is only a clue**, not proof of root cause by itself.

## 10. Self-Contained Lab: API, Simulated Dependency, and Reproducible Startup Failures

This lab uses the **Python standard library**, a Dockerfile, and Compose v2—no real database, no real secrets, and no published host ports by default. A `dependency` service opens TCP port 9000 after a configurable delay; an `api` service requires a valid `APP_MODE` env var and a successful TCP connection to `dependency` **before** starting its HTTP server.

**Why simulate the dependency?** To learn *process started vs. service ready* cleanly without volume init, DB passwords, or SQL migrations getting in the way. The lifecycle principles transfer directly, though real PostgreSQL/Redis/Kafka probes have their own semantics.

**Requirements:** Docker Engine + Compose v2 ready, able to pull `python:3.13-alpine`. Create files only inside a **dedicated lab directory** (not this content workspace); no Docker socket mount, `--privileged`, credentials, or host ports needed.

### 10.1. Lab Directory Structure

~~~text
startup-troubleshooting-lab/
├── Dockerfile
├── .dockerignore
├── app.py
├── dependency.py
└── compose.yaml
~~~

Never modify a real project's Compose file to reproduce this; use a dedicated project name `startup-lab` after confirming no active project already uses it.

### 10.2. Write `app.py`: Fail Fast by Phase

~~~python
import os
import signal
import socket
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


def require_config():
    mode = os.getenv("APP_MODE", "")
    if mode not in {"lab", "test"}:
        print(
            "CONFIG_ERROR: APP_MODE must be lab or test",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(2)
    host = os.getenv("DEP_HOST", "dependency")
    port_text = os.getenv("DEP_PORT", "9000")
    try:
        port = int(port_text)
    except ValueError:
        print("CONFIG_ERROR: DEP_PORT must be an integer", file=sys.stderr)
        raise SystemExit(2)
    if not 1 <= port <= 65535:
        print("CONFIG_ERROR: invalid DEP_PORT range", file=sys.stderr)
        raise SystemExit(2)
    return host, port


def check_dependency(host, port):
    print(f"checking dependency at {host}:{port}", flush=True)
    try:
        with socket.create_connection((host, port), timeout=2):
            pass
    except OSError as exc:
        print(
            f"DEPENDENCY_ERROR: cannot connect to {host}:{port}: {exc}",
            file=sys.stderr,
            flush=True,
        )
        raise SystemExit(3)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status, body = 200, b"ok\n"
        else:
            status, body = 404, b"not found\n"
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    host, port = require_config()
    check_dependency(host, port)
    server = HTTPServer(("0.0.0.0", 8080), Handler)

    def on_term(signum, frame):
        print("received SIGTERM; exiting", flush=True)
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, on_term)
    print("API_READY: listening on 0.0.0.0:8080", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
~~~

The code intentionally **does not retry** the dependency so startup failure shows immediately. In production, apps normally use bounded retry/backoff in `check_dependency` and reconnect if the dependency drops later. This lab isolates initial startup and `service_healthy`.

**Application-defined exit codes:** missing/invalid config → `2`; dependency connection failure → `3`; successful startup keeps HTTP server alive; `SIGTERM` here → `0`. These belong to **this lab app's contract**, not universal Docker rules.

### 10.3. Write `dependency.py`: Simulate Readiness Delay

~~~python
import os
import signal
import socket
import sys
import time


def main():
    delay = float(os.getenv("START_DELAY", "6"))
    print(f"dependency process started; ready after {delay}s", flush=True)
    time.sleep(delay)

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("0.0.0.0", 9000))
    listener.listen(16)
    print("DEPENDENCY_READY: listening on 9000", flush=True)

    def on_term(signum, frame):
        print("dependency got SIGTERM", flush=True)
        listener.close()
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, on_term)
    try:
        while True:
            conn, addr = listener.accept()
            conn.close()
    finally:
        listener.close()


if __name__ == "__main__":
    main()
~~~

During the first seconds, the `dependency` process is running yet **not listening on TCP port 9000**. Only after `START_DELAY` does it bind and pass the TCP healthcheck. This simulates a DB initializing—not a real DB; a TCP check proves the port listens, not SQL/schema/transaction readiness.

### 10.4. Dockerfile: Foreground, Non-Root

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY --chown=10001:10001 app.py dependency.py /app/
USER 10001:10001
CMD ["python", "-u", "/app/app.py"]
~~~

The image uses Python stdlib with no `pip install`, no secrets in layers, and no Dockerfile port exposure. Both services share the **same image**, with `dependency` overriding `command` to run `dependency.py`.

`.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.key
*.pem
__pycache__/
*.pyc
*.log
reports/
~~~

`USER 10001:10001` enforces minimal runtime privileges. The lab writes no files and requires no mount ownership changes. In real apps writing to volumes, provision ownership properly instead of adding `--privileged`.

### 10.5. `compose.yaml`: Wait for Dependency Healthy

~~~yaml
services:
  dependency:
    build: .
    image: startup-lab:1
    command: ["python", "-u", "/app/dependency.py"]
    restart: "no"
    environment:
      START_DELAY: "6"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import socket; s = socket.create_connection(('127.0.0.1', 9000), timeout=1); s.close()"
      interval: 2s
      timeout: 2s
      retries: 10
      start_period: 10s

  api:
    image: startup-lab:1
    build: .
    command: ["python", "-u", "/app/app.py"]
    restart: "no"
    depends_on:
      dependency:
        condition: service_healthy
    environment:
      APP_MODE: "lab"
      DEP_HOST: "dependency"
      DEP_PORT: "9000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=1).close()"
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 5s
~~~

**No `ports:` are declared.** API and dependency communicate over the default Compose project network without exposing anything to the host. Because both share `startup-lab:1`, you can build once or let Compose manage building with `up --build` per Compose version.

**Notes while reading:**

- `dependency` starts first and its healthcheck waits for the listener.
- `api` starts **after** `dependency` becomes healthy per the condition.
- Once `api` is running, `depends_on` does not automatically pause/restart it if `dependency` later goes unhealthy.
- `restart: "no"` keeps lab failures visible instead of looping restarts.
- The TCP probe uses Python already inside the image instead of requiring `curl`/`nc`.

### 10.6. Run the Healthy Baseline and Inspect Evidence

In the lab folder:

~~~bash
docker context show
docker compose -p startup-lab config
docker compose -p startup-lab up --build -d
docker compose -p startup-lab ps -a
docker compose -p startup-lab logs --timestamps --tail 100
~~~

Typical expected logs:

~~~text
dependency process started; ready after 6.0s
DEPENDENCY_READY: listening on 9000
checking dependency at dependency:9000
API_READY: listening on 0.0.0.0:8080
~~~

Exact output order depends on runtime scheduling; never claim you observed those exact lines unless you ran the lab. `api` goes `running` then `healthy` after its probe passes. If build or pull fails, resolve that **pre-app** layer first.

Test the endpoint from inside the `api` container using Python stdlib:

~~~bash
docker compose -p startup-lab exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/healthz').read().decode())"
~~~

Expected output: `ok`. If host/browser access were desired, you would configure explicit safe host port publishing; this lab intentionally keeps traffic internal.

### 10.7. Reproduce Missing/Invalid `APP_MODE` Config

Do not edit any production Compose file. Use a **one-off container** for the lab service overriding one variable:

~~~bash
docker compose -p startup-lab run \
  --name startup-lab-badconfig \
  --no-deps \
  -e APP_MODE=invalid \
  api
~~~

The new container runs `app.py`, catches invalid `APP_MODE`, prints `CONFIG_ERROR`, and exits `2`. **Omit `--rm` here** so we can inspect the exited container.

~~~bash
docker logs startup-lab-badconfig
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' startup-lab-badconfig
docker inspect --format '{{json .Config.Cmd}}' startup-lab-badconfig
docker rm startup-lab-badconfig
~~~

Expected: `exited 2`. If creation fails because the name already exists, choose a different lab name—never delete non-lab containers. Do not use `docker compose exec api` to simulate *a fresh startup*, since `exec` runs inside an already-running container.

### 10.8. Reproduce Wrong Dependency Hostname

~~~bash
docker compose -p startup-lab run \
  --name startup-lab-baddep \
  --no-deps \
  -e DEP_HOST=does-not-exist \
  api
~~~

`APP_MODE=lab` passes; `check_dependency` fails to resolve the nonexistent host and logs an error. App exit code is `3`:

~~~bash
docker logs startup-lab-baddep
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' startup-lab-baddep
docker rm startup-lab-baddep
~~~

Real environments may have DNS search domains; if a hostname accidentally resolves, the error may shift from DNS to `connection refused`/timeout—still a **dependency connection failure**.

### 10.9. Reproduce Unready Dependency Using Short `depends_on`

**Only in the lab** and **after stopping the project**, edit `compose.yaml`:

~~~yaml
services:
  # Keep the dependency block as before, changing START_DELAY to "20".
  # ...
  api:
    # Keep image/build/command/environment/healthcheck as before.
    depends_on:
      - dependency
~~~

This is an **illustrative diff**, not a standalone Compose file. Keep all other fields intact and change:

1. `START_DELAY: "6"` to `START_DELAY: "20"`.
2. `depends_on: dependency: condition: service_healthy` to `depends_on: [dependency]`.

Then run:

~~~bash
docker compose -p startup-lab down
docker compose -p startup-lab up -d --build
docker compose -p startup-lab ps -a
docker compose -p startup-lab logs --timestamps --tail 100
~~~

Because `dependency` starts yet **does not listen on port 9000** for 20 seconds, `api` runs `check_dependency` early and **exits 3**. This is an intentional race; exact reproducibility depends on scheduling/startup timing. If `api` happens to succeed, increase the lab delay and retry safely—**never** apply that pattern to production.

**Restore:** change `START_DELAY` back to `6` and restore long-form `depends_on: dependency: condition: service_healthy`, then run `docker compose -p startup-lab up -d --build`. Ensure `api` recreates on config changes to verify fresh startup.

**Production solutions go beyond `depends_on`:** even after `api` starts, dependencies can crash or suffer network partitions. Applications need bounded retries/reconnects, timeouts, and circuit breakers/backpressure.

### 10.10. Clean Up Only the Lab Project

~~~bash
docker compose -p startup-lab ps -a
docker compose -p startup-lab down
~~~

There are no named volumes in this lab. Never add `docker system prune`, delete images from other projects, or stop production containers. `startup-lab:1` remains locally after `down`; that is normal.

If you want to remove just the **lab image tag** once sure no container uses it, do so explicitly:

~~~bash
docker image rm startup-lab:1
~~~

**Never prune the whole Engine** just because a test finished. And never habitually append `down -v` on real applications with DB volumes.

## 11. Diagnostic Flowchart: From Symptom to Hypothesis

Instead of tweaking multiple things blindly, walk verifiable questions:

~~~mermaid
flowchart TD
    A["Container exits immediately or fails to start"] --> B["ps -a, logs, inspect, run/up output"]
    B --> C{"Was the container created and exec'd?"}
    C -->|No| D["Pull/build/runtime/mount/port/exec errors"]
    C -->|Yes| E{"Exit code 0?"}
    E -->|Yes| F{"Is it a one-off job?"}
    F -->|Yes| G["Normal: verify job output"]
    F -->|No| H["CMD/ENTRYPOINT finished early or backgrounded process"]
    E -->|No| I{"Logs show CONFIG_ERROR?"}
    I -->|Yes| J["env_file/environment/secrets/files/working_dir"]
    I -->|No| K{"Executable/path/permission error?"}
    K -->|Yes| L["COPY, chmod, shebang, CRLF, platform/loader"]
    K -->|No| M{"Dependency/network error?"}
    M -->|Yes| N["DNS, port, readiness, auth, TLS, retry"]
    M -->|No| O["OOM/disk/signal/ABI/app crash"]
    D --> P["Fix cause at exact layer without guessing"]
    H --> P
    J --> P
    L --> P
    N --> P
    O --> P
    P --> Q["Rebuild/recreate right artifact and verify"]
~~~

### 11.1. Never Rely on a Single Signal

Suppose a container exits with `137`. Many assume OOM and immediately bump memory limits. Yet `docker kill` or `docker stop` exceeding its grace period also triggers `SIGKILL` and code 137. Check `.State.OOMKilled`, events, and memory timelines first.

Or suppose `docker logs` is empty while `docker compose up` reported `exec format error`. The fault lies in runtime exec, not "missing app logging." Inspect image platform and binary format.

### 11.2. Mapping Error Messages to First Verification Checks

| Message/symptom | First investigation direction | Verification check |
| --- | --- | --- |
| `exited 0` after one second | `CMD`/`ENTRYPOINT` finished cleanly | Inspect command, logs, and intended service role |
| `command not found` in shell | Wrong executable/script path | Check `PATH`, shell, and file location |
| `executable file not found in $PATH` | Entrypoint binary missing from final image | Inspect image config, files, and build stage |
| `permission denied` on exec | Mode, UID, `noexec` mount | File permissions, user, mount flags |
| `exec format error` | Wrong architecture/format/shebang | Image platform and binary build target |
| `no such file or directory` even though binary exists | Missing ELF loader/interpreter | `readelf`/`ldd` **in an appropriate debug environment** |
| `/bin/sh^M: bad interpreter` | CRLF script endings | Check line endings and shebang |
| `ModuleNotFoundError` | Python module missing in runtime image | Requirements, virtualenv, multi-stage copy |
| `Cannot find module` | Node module missing or wrong working dir | `npm install` stage, lockfile, cwd |
| `ClassNotFoundException` | Wrong JAR/classpath/main class | Java launch command, artifact path |
| `APP_MODE is required` | Missing/empty environment variable | Compose model, service env sources |
| `FileNotFoundError: /run/secrets/...` | Secret file unmounted or wrong path | Secrets config and runtime UID |
| `connection refused` | Listener unready, wrong port/bind | DNS/TCP from right network, health logs |
| `host not found` | Wrong DNS/service name/network | Network membership, service names |
| `authentication failed` | Wrong credential/role | Secret source, DB logs; never print secrets |
| `TLS certificate verify failed` | CA/SNI/clock/hostname mismatch | Trust chain and target hostname |
| `bind: address already in use` | Host/container port collision | Host mapping, app listener, `docker ps` |
| `OOMKilled=true` | Kernel OOM kill recorded | Memory limit, host pressure, cgroup events |
| `no space left on device` | Storage/quota/inodes full | Docker volume/disk/host metrics |
| `Read-only file system` | App writing to read-only mount/rootfs | Temp path, volume/tmpfs |
| `service is unhealthy` | Faulty probe or unready dependency | Health log, probe binary, app readiness |
| `Restarting (1)` continuously | Crash loop, not a distinct error | Read **first failure** and restart policy |

Table strings are **representative patterns**, not standardized across every Engine/OS and programming language. Same-named errors can originate at different layers; confirm via timestamps and logs.

### 11.3. Where to Look When Errors Happen Before the App Runs

~~~bash
docker ps -a --filter name=CONTAINER_NAME
docker inspect --format '{{json .State}}' CONTAINER_NAME
docker inspect --format '{{json .HostConfig.Binds}}' CONTAINER_NAME
docker inspect --format '{{json .HostConfig.PortBindings}}' CONTAINER_NAME
~~~

If the container was never even created, `docker inspect` returns not found; inspect stderr from `docker compose up`, `docker run`, `docker build`, or `docker pull`. On Linux hosts, check Docker daemon logs via `journalctl -u docker` **when authorized**, whereas Docker Desktop/remote Engines store logs differently. Never demand root access solely because `docker logs` is empty if safer diagnostic paths exist.

## 12. Layered Remediation Without Destroying Evidence

### 12.1. Group 1 — Wrong Command, Process Exits Immediately

**Symptom:** `Exited (0)`, logs show a single "done" line, no server running.

**Evidence:** `docker inspect` reveals `Cmd` is `echo`, `npm run build`, `python -m compileall`, or a shell running `&` in background.

**Fix:**

1. Confirm container role: long-running server/worker vs. one-off job.
2. If long-running: change `CMD`/Compose `command` to run the main server process in the foreground.
3. If one-off: preserve exit behavior and check exit codes, outputs, and persisted DB/volume state.
4. If using a shell entrypoint script: end with `exec` to forward signals cleanly.
5. Rebuild/recreate the right image and verify graceful shutdown via `docker stop`.

Never convert a batch task into an infinite sleep loop just to keep dashboards green.

### 12.2. Group 2 — Image, Executable, or Runtime ABI Faults

**Symptom:** `OCI runtime create failed`, `not found`, `exec format error`, missing shared library.

**Evidence:** `ENTRYPOINT` path, final image filesystem, shebang, permissions, target platform, libc/loader.

**Fix:** inspect final Dockerfile stage and artifacts, ship required executables/configs into the final stage, use a compatible runtime base or clean static compilation, fix execute bits/LF endings, select the matching platform, and test the final image **in the target deployment environment**.

Never test `go build`/`npm build` only in the builder stage and assume the runtime stage launches cleanly.

### 12.3. Group 3 — Invalid Config or Secrets

**Symptom:** app prints `missing required environment`, `invalid URL`, or `permission denied` opening config/secret files.

**Evidence:** list of **required variable names** (no sensitive values), Compose env precedence, secret mounts, UID/GID, config validation.

**Fix:** wire the right config source, keep fail-fast validation with password-free errors, mount secrets to the target service, fix permissions/paths, and recreate the container so it picks up new config.

Never bake production passwords into images or pass secrets via CLI `--password=...` just to clear startup validation.

### 12.4. Group 4 — Unready or Unreachable Dependency

**Symptom:** `connection refused`/timeout/host lookup failure immediately at startup.

**Evidence:** network membership, service DNS, address/port, dependency process/health state, auth, and log timestamps.

**Fix:** target the right service name and container port, define meaningful healthchecks, use `depends_on: condition: service_healthy` for startup ordering, and implement **bounded retry/reconnect in the app** for mid-run outages.

Never publish database ports to the host or enable `network_mode: host` just because an app container cannot connect to `localhost`.

### 12.5. Group 5 — Resource, Filesystem, or App Crash

**Symptom:** `OOMKilled`, memory tracebacks, `permission denied`, `read-only filesystem`, native crash, host port bind failure.

**Evidence:** memory metrics/events, resource limits, volume/mount permissions, stacktrace, OS/kernel diagnostics, port mappings.

**Fix:** tune budgets and code to fix leaks, grant least-privilege permissions and writable mounts, fix port/entrypoint bindings, and verify health probes. Before raising limits, verify host headroom and downstream saturation.

**Never** use `--privileged`, `chmod -R 777`, or blindly raise memory limits in production by trial and error.

### 12.6. One Change, One Test, One Result

If you edit the Dockerfile, Compose env, ports, restart policy, and DB setup **all at once**, once the container stays up you **will not know which edit fixed the root cause**.

Sound workflow:

1. Record initial config, image, exit code, and timestamps.
2. State a **testable hypothesis**.
3. Change one layer or build a minimal lab reproduction.
4. Rebuild/recreate when needed (do not merely restart an old container after image/config edits).
5. Re-run under identical conditions.
6. Compare logs, exit code, readiness, and app behavior.

## 13. Observing and Capturing Evidence When Containers Exit Too Fast

### 13.1. Do Not Try to "`docker exec` Before It Dies"

`docker exec` requires a **running** container. A container exiting in 100 ms leaves no practical window to run `exec`. Never insert `sleep 10000` into a production entrypoint just to buy debug time if it alters correctness.

Proper techniques:

- Inspect logs and exit state of the **stopped container**.
- Read the Dockerfile/OCI config and Compose effective command.
- Run a one-off **diagnostic command** on the image in lab/staging with available tools.
- Inspect binary artifacts outside the image, or use an approved debug environment.
- Reproduce startup with extra non-secret logging.

### 13.2. Overriding Entrypoint to Inspect—Use Caution

For images containing a shell:

~~~bash
docker run --rm --entrypoint /bin/sh IMAGE_REF -c 'pwd; id; ls -la /app'
~~~

This **bypasses the original entrypoint**. It helps when the image has `/bin/sh`, `id`, and `ls`, yet does not prove the real startup path works. On `scratch`/distroless images, no shell exists. For production images carrying sensitive permissions/networks/secrets, run only in authorized environments.

If the app relies on its entrypoint for setup, review the script step by step, then re-test with the **original entrypoint**.

### 13.3. Observe Exit Codes with `docker wait` in Labs

To block until an already-created container exits:

~~~bash
docker container wait CONTAINER_NAME
~~~

This returns the **container's exit code** when it stops. Against a long-running container it blocks indefinitely, so do not use it as a non-blocking check; in CI, wrap with a runner/shell timeout if needed.

### 13.4. Structured Logging Speeds Root Cause Analysis

Instead of:

~~~text
something went wrong
~~~

applications can emit:

~~~text
event=startup phase=config status=ok
event=startup phase=dependency name=database host=db port=5432 status=retry
event=startup phase=dependency name=database status=failed reason=connection_refused
event=process_exit code=3
~~~

**Never log passwords or connection URLs containing credentials.** Include container/service, image version, correlation ID (if applicable), startup phase, and timestamps so replicas can be compared. During outages, rate-limit logs to avoid printing identical errors every millisecond.

### 13.5. You Cannot Always Recover Logs After Removing a Container

`docker rm`/`docker compose down` can discard container-attached logs depending on logging driver and retention. For postmortems, collect logs/metadata cleanly **before removing containers**, or stream stdout/stderr to governed centralized logging.

**Never run `docker system prune` during an active investigation**, as it removes stopped containers holding critical evidence.

## 14. Classic Incident Cases and Reasoning

### Case 1 — Compose Reports "Started" Yet API Is `Exited (0)`

**Scenario:**

~~~yaml
services:
  api:
    build: .
    command: ["npm", "run", "build"]
    restart: "no"
~~~

**Observation:** Compose reports container started; seconds later `ps -a` shows `Exited (0)`. Logs show only bundle build output.

**Cause:** `command:` runs a **one-off build task**, not the server. Neither dependencies nor Docker Engine are at fault.

**Fix:** separate build from runtime, set `CMD`/`command` to run the app server in foreground (e.g., `node dist/server.js` if that artifact exists), and verify listening port and health endpoint.

### Case 2 — Node App Missing Package After Multi-Stage Build

**Scenario:** `npm run build` succeeds in the builder stage. The final stage copies only `dist/`, yet runtime still needs production `node_modules`.

~~~text
Error: Cannot find module 'example-runtime-lib'
~~~

**Cause:** final runtime image lacks runtime dependencies. Distinct from wrong source `COPY` in build stage; compilation can pass in builder while runtime still needs packages.

**Fix:** identify production dependencies, copy/install them cleanly into the runtime stage using lockfile workflows like `npm ci --omit=dev` where appropriate, or bundle if supported. Never copy dev dependencies or secrets unreviewed just to fill gaps.

### Case 3 — Entrypoint Script Exists Yet Fails with `permission denied`

**Scenario:**

~~~dockerfile
FROM alpine:3.21
COPY start.sh /start.sh
ENTRYPOINT ["/start.sh"]
~~~

Container reports permission denied before printing any application log.

**Possible causes:** missing executable bit, parent directory permissions, or mount policy. Never assume `COPY` alone makes it executable.

**Fix:** check mode/shebang/line endings; use `COPY --chmod=0755` where appropriate and ensure user access. If the script requires Bash, ensure the image has a compatible interpreter; Alpine ships BusyBox `/bin/sh` by default.

### Case 4 — Starts on ARM Laptop, Fails on x86 Server

**Scenario:** Dockerfile builds/downloads a `linux/arm64` binary and copies it into a final image expected to run on `linux/amd64`.

~~~text
exec /app/server: exec format error
~~~

**Possible cause:** binary architecture or format mismatch—not a file execute permission bug.

**Fix:** verify `docker image inspect`, Buildx `--platform`, `TARGETARCH`/`TARGETOS`, and runtime artifacts; rebuild and test on the target platform. For OCI multi-platform images, ensure the manifest index covers the required variants.

### Case 5 — API Dies Before Database; `restart` Appears to "Fix" It

**Scenario:** API tries connecting to DB once at boot; DB is still initializing, so API exits 1. Enabling `restart: always` lets the API eventually connect on a later retry.

**Analysis:** a restart loop is crudely filling in for application retry logic. During a 5-minute DB outage, it causes thousands of failed connections and log spam; and a wrong password will **never heal itself** across retries.

**Fix:** add a meaningful DB healthcheck, `depends_on: condition: service_healthy` in Compose startup, bounded retries/backoff in the API, and distinguish permanent auth failures from transient ones. Also handle reconnects after startup.

### Case 6 — `DATABASE_HOST=localhost` in Compose

**Scenario:** API and DB are two Compose services; API logs `connection refused to 127.0.0.1:5432`.

**Analysis:** `localhost` refers to the API container itself, not the DB container. Publishing DB ports to the host is **unnecessary** for container-to-container traffic.

**Fix:** use service DNS `db` and container port `5432` on a shared network; check DB listen address, readiness, TLS, credentials, and network membership. Never expose the database host port to the whole network just to test.

### Case 7 — Container Killed with Exit 137

**Scenario:** `docker inspect` shows `ExitCode=137`; logs stop abruptly mid-processing of a large file.

**Analysis:** exit code usually relates to `SIGKILL`, which could be a cgroup OOM kill, manual kill, or stop timeout. **Check `.State.OOMKilled`, events, and host metrics** instead of concluding solely from `137`.

**Fix:** if OOM is confirmed, review memory limit/peak, batch sizes, concurrency, runtime heap, and leaks. If caused by stop timeout, improve graceful shutdown and bound in-flight work.

### Case 8 — Container Healthy Locally Yet Ingress Returns 502

**Scenario:** app listens on `127.0.0.1:8080` inside the container; its own healthcheck hits loopback and returns 200; an Nginx proxy container calls `http://api:8080` and gets connection refused.

**Analysis:** the listener only binds the **API container's loopback**. Other containers on the Docker network cannot reach `127.0.0.1` inside `api`.

**Fix:** bind `0.0.0.0` (or the appropriate container interface) **inside the container** while still restricting host exposure via `ports`/proxy/network policies. Do not confuse binding `0.0.0.0` inside a container with exposing a host port to the Internet.

### Case 9 — Config File Vanishes After Mounting a Volume

**Scenario:** image contains `/app/config.yaml`. Compose bind-mounts an empty host directory at `/app`; runtime sees no `config.yaml`.

**Analysis:** mounts can **obscure** pre-existing image contents at the mountpoint. Dockerfile `COPY` cannot guarantee files remain visible underneath runtime mounts.

**Fix:** inspect `.Mounts`, check host paths, and mount only specific shared data paths instead of overlaying directories containing binaries/configs unless intended. For database volumes, never delete a volume just because a file appears missing.

### Case 10 — Read-Only Filesystem Blocks Temp File Creation

**Scenario:**

~~~yaml
services:
  api:
    image: example/api:1
    read_only: true
~~~

App tries writing `/tmp/cachefile` at startup and fails with read-only filesystem.

**Fix:** if temp files are legitimately needed, provide a least-privilege `tmpfs`/volume:

~~~yaml
services:
  api:
    image: example/api:1
    read_only: true
    tmpfs:
      - /tmp
~~~

**This is an architectural example** that may need mode/UID/quota tuning for the container user; `tmpfs` data does not persist across restarts. Never strip all container hardening just to clear a temp-file startup error.

## 15. Safe Investigation Runbook for Real Environments

### 15.1. Phase 1 — Preserve Evidence Before Acting

1. Confirm **Docker context**, host/cluster, and service owner.
2. Record **incident timestamp**, deployed commit/image digest, and most recent change.
3. Collect exact container IDs (including exited containers).
4. Capture bounded logs/traces with sensitive values redacted.
5. Capture `State.Status`, `ExitCode`, `OOMKilled`, `State.Error`, `RestartCount`, image ID, command, and mounts.
6. If production traffic is affected, consider rollback or traffic shifting per runbook to limit impact.

Never delete containers with `docker rm` or run `prune` before capturing evidence. Never expand Docker socket/API privileges for unauthorized debugging accounts.

### 15.2. Phase 2 — Separate Failures Before vs. After Process Launch

| Stage | Indicators | Evidence source |
| --- | --- | --- |
| Pull/build | Manifest/auth/build errors | Registry/build output |
| OCI/container create | Invalid mount, port bind, executable errors | `docker compose up`/`docker run` stderr, `State.Error` |
| Application config | Fatal validation, missing secret | Startup logs, effective env sources |
| Dependency init | DNS/TCP/TLS/auth/schema errors | App logs + dependency logs/health |
| Runtime | OOM, crash, SIGTERM, disk | Exit state, events, memory/filesystem metrics |
| Readiness | Process running yet unready | Health/readiness probes, requests from right network |

Route the fault to the **owner of that layer**: build engineer, app developer, database owner, network/platform team, or security. Evidence-based routing keeps "container exited" issues from being dumped onto one ops team blindly.

### 15.3. Phase 3 — Controlled Experiments

In staging/lab, run the smallest test:

- For `Exited (0)`: check exact command to confirm whether it is one-off.
- For `127`: check executable and `PATH` inside the **final image**.
- For config errors: pass a **safe dummy value** for that exact key and verify log classification changes.
- For DB race: measure health timeline and test `service_healthy`/bounded retries.
- For OOM: compare memory metrics and workload size; never rely solely on `docker stats` after death.

Never enter real credentials on the CLI for quick tests. CLI args, shell history, Compose logs, or container metadata can expose them.

### 15.4. Phase 4 — Fix and Release the Right Artifact

Once root cause is confirmed:

1. Fix source/Dockerfile/Compose/secret store via the appropriate owner.
2. Build the new image; verify final runtime stage and target platform.
3. Run unit/integration/startup tests, healthchecks, and shutdown tests.
4. Roll out under downtime/rolling/rollback controls.
5. Confirm **new containers run the exact right image ID/digest and config**.
6. Observe at least one health/readiness cycle and real traffic/worker jobs.
7. Close the incident with **root cause evidence and re-test results**, never just "restarted."

### 15.5. Incident Report Template

~~~text
Incident ID:
Service / project / environment:
Docker context / host:
Container ID / image digest / platform:
Observed state and timestamps:
ExitCode / OOMKilled / State.Error:
Entrypoint + Cmd + WorkingDir + runtime UID:
Relevant sanitized log excerpt:
Dependency / network / mount status:
Hypothesis and evidence:
Minimal reproduction:
Confirmed root cause:
Change made:
Verification: process running, health, request/job test, restart/stop:
Rollback and follow-up owner:
~~~

`Entrypoint`/`Cmd` fields can contain sensitive data if an app improperly passes secrets via arguments. **Redact before sharing reports.**

## 16. Consolidation Exercises and Evaluation Criteria

### Exercise A — Distinguish Valid Exit from Failure

Consider these cases:

| Container | Command | State after a few seconds |
| --- | --- | --- |
| A | `echo report-done` | Exited (0) |
| B | `python app.py`, crashes due to missing config | Exited (2) |
| C | `npm run build`, in a service meant to run an API | Exited (0) |
| D | `java -jar service.jar`, runs steadily | Running |
| E | `python worker.py` with `restart: always`, constantly crashing | Restarting |

Answer:

1. Which cases are **actual failures** given the service's role?
2. Why is C a deployment error despite exit code 0?
3. Why does E not mean the bug is resolved?
4. In each case, should you inspect `Cmd`/`Entrypoint`, logs, or business job output?
5. If A is a one-off job, should you force the container to stay running afterward?

### Exercise B — Read Exit Codes and State Properly

Illustrative output:

~~~text
State.Status=exited
State.ExitCode=137
State.OOMKilled=false
State.StartedAt=...
State.FinishedAt=...
~~~

Answer:

- Is there enough evidence to declare the container hit OOM?
- Which signals can produce code 137?
- What else should you read in `docker events`, Docker daemon/host logs, and deploy history?
- Why might merely raising `mem_limit` be the wrong action?
- If `.State.OOMKilled=true`, how does your memory-leak/workload/quota plan change?

### Exercise C — Fix `CMD`/`ENTRYPOINT` and Backgrounding

Dockerfile:

~~~dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py .
CMD ["sh", "-c", "python app.py &"]
~~~

Explain:

1. Which process is PID 1?
2. Why does the shell exit immediately and Docker mark the container Exited?
3. What exec-form fix runs Python in the foreground?
4. If an entrypoint script must validate env before starting the app, why use `exec`?
5. If `app.py` is actually a one-off batch job, how does handling differ?

### Exercise D — Diagnose "File Exists Yet Fails to Run"

A container has `/app/server`, yet startup reports `no such file or directory`. Formulate at least four hypotheses:

- File masked by a mount.
- Executable relies on an ELF interpreter absent from the image.
- Script shebang points to a missing interpreter.
- Binary is an artifact for the wrong platform/ABI.
- Wrong working directory/entrypoint path.

Distinguish those from `permission denied` and `exec format error`. List appropriate inspection tools and explain why a `scratch` image will not let you launch `/bin/sh` to debug.

### Exercise E — Find the Environment Variable Mistake

`.env` contains:

~~~dotenv
APP_MODE=production
~~~

Compose file:

~~~yaml
services:
  api:
    image: example/api:1
    environment:
      LOG_LEVEL: "info"
~~~

The app reports `APP_MODE is required`. Explain why `.env` did not automatically inject the variable into the container, and fix Compose in two ways:

1. Interpolating `APP_MODE` from `.env` into `environment:`.
2. Using a service-level `env_file:` where appropriate.

For an API key, why shouldn't you print full `docker compose config` values into CI logs? How do secret managers/Compose secrets keep credentials out of Dockerfiles?

### Exercise F — Distinguish Wrong DNS from Unready Dependency

Given services `api` and `db` in one Compose project:

1. If `api` connects to `localhost`, where is it connecting?
2. If it uses `db` yet gets `connection refused`, what do you check next?
3. Why doesn't `depends_on: [db]` guarantee the database accepts connections yet?
4. What does `depends_on: condition: service_healthy` solve at startup?
5. What happens if the database drops connections **after** `api` is already ready?
6. Why doesn't DB TCP readiness guarantee schemas and user auth are ready?
7. Design bounded retry/backoff distinguishing non-retryable errors.

### Exercise G — Complete the Three-Outcome Lab

Following Section 10:

1. Build and run Compose cleanly; verify `api` starts only after `dependency` is healthy.
2. Use one-off `run --no-deps -e APP_MODE=invalid` to induce `CONFIG_ERROR` and exit 2.
3. Use `DEP_HOST=does-not-exist` to induce `DEPENDENCY_ERROR` and exit 3.
4. Switch `depends_on` to short syntax, raise the delay, and time logs when `api` tries connecting early.
5. Restore `service_healthy` and verify `api` reaches ready state in the lab.
6. Record each run: command, container ID, logs, exit code, hypothesis, change, and result.
7. Tear down the lab project without pruning the entire Docker Engine.

**Criteria:** never write just "container ran"—distinguish **Docker process**, **application readiness**, and **connectivity**.

### Exercise H — Resource and Filesystem Errors

A Python service needs to write temp files at startup under:

~~~yaml
services:
  api:
    image: example/api:1
    user: "10001:10001"
    read_only: true
~~~

Propose:

- How to tell `read_only`, volume ownership, and disk full apart.
- How `tmpfs` helps if only temporary files are needed.
- How to choose volumes/storage if persistence is required.
- Why `--privileged` or `chmod 777` is an improper fix.
- Keeping the non-root user, how you will prove startup succeeds cleanly.

### Exercise I — Write a Production Runbook

During a fresh deploy, all three API replicas enter `Restarting (1)`. The image digest just changed, and container logs show only:

~~~text
CONFIG_ERROR: DATABASE_URL missing
~~~

Write an incident note covering:

1. Docker context, project, service, digest/platform, deployment timestamp.
2. Exit code, restart count, app logs, and per-replica labels.
3. Which config source failed to supply `DATABASE_URL` to the container.
4. How to verify without leaking passwords in logs/tickets.
5. Rollback plan while the API is degraded.
6. Controlled fix/recreation of replicas and readiness checks.
7. CI test to add so the regression does not recur.

**Never put real passwords into questions or answers.**

## 17. Post-Fix Diagnostic and Verification Checklist

| Item | Question to answer | Evidence |
| --- | --- | --- |
| Context | Which Engine is Docker CLI targeting? | `docker context show` |
| Project | Using right Compose YAML and project name? | `docker compose config`, `-f`/`-p` |
| Role | Should this container be long-running? | Service contract, Dockerfile `CMD` |
| State | `Exited`, `Created`, `Restarting`, or `Unhealthy`? | `docker ps -a`/`compose ps -a` |
| Exit code | What do 0, 1, 2, 126, 127, 137... mean in context? | `docker inspect`, CLI stderr |
| OOM | Are `.State.OOMKilled` and memory metrics present? | Inspect, host metrics |
| Timestamps | Did process exit before or after dependency startup? | `StartedAt`/`FinishedAt` and logs |
| Entrypoint/CMD | Did main process run the right executable? | `Config.Entrypoint`/`Config.Cmd` |
| Shell/PID1 | Is a shell backgrounding or swallowing signals? | Dockerfile/entrypoint script |
| Working directory | Is script/artifact at the right path? | `WORKDIR`/`working_dir`, final image |
| Permissions | Does UID have exec/read/write where needed? | `Config.User`, mounts/mode |
| Platform | Do binary and image match architecture/ABI? | Buildx/image inspect |
| Runtime libs | Are ELF loader/shared libraries present? | Package/binary inspection |
| Config | Were env/secrets/files passed to the **container**? | Compose model, secret mounts |
| DNS/network | Does app use right service hostname/container port? | DNS/TCP from right network |
| Readiness | Is dependency ready, not just process running? | Healthcheck and dependency logs |
| Retry | Does app separate transient vs. permanent errors? | Retry logs, timeout/backoff settings |
| Storage | Disk full, quota, readonly mount, volume ownership? | Host/container metrics |
| Restart policy | Is it hiding a crash loop? | Restart count, policy, first failure |
| Artifact | Do new containers run the fixed image? | Image ID/digest and deploy record |
| Exposure | Did fix accidentally publish ports or grant privileged? | `ports`/`HostConfig`, security review |
| Recovery | Rollback ready without pruning data? | Backup/change plan |
| Application test | Do HTTP endpoints/worker jobs actually work? | Smoke/integration test |
| Graceful stop | Does container handle stop signals cleanly? | Stop test, signal logs |
| Closure | Are root cause and post-fix evidence saved? | Incident ticket/runbook |

## 18. Summary of Common Misconceptions

| Statement | True or false? | Why |
| --- | --- | --- |
| `Exited (0)` always means an error | **False** | One-off commands complete normally with 0 |
| Docker returning a container ID means the API is ready | **False** | ID/start reflects only container lifecycle |
| `EXPOSE 8080` keeps a server alive | **False** | It is only port metadata |
| Backgrounding a server with `&` works well in Docker | **False** | Shell PID 1 exits and signal handling breaks |
| Compose `command` can override Dockerfile `CMD` | **True** | Always inspect effective container config |
| Empty logs prove no error occurred | **False** | Exec/runtime can fail before process launch |
| Exit 137 is always OOM | **False** | Can be `SIGKILL` from other causes |
| `no such file` always means the binary is absent | **False** | Interpreter/ELF loader may be missing |
| `localhost` inside API container is the DB container | **False** | Loopback belongs to the API container |
| Short `depends_on` waits for DB readiness | **False** | Only orders container startup |
| `service_healthy` removes the need for app retries | **False** | Dependencies can fail after startup |
| Unhealthy `HEALTHCHECK` auto-restarts containers by default | **False** | Health and restart policies are separate |
| `restart: always` fixes bad credentials | **False** | It only repeats the failure |
| `docker exec` works on exited containers to read files | **False** | `exec` requires a running container |
| Editing a Dockerfile updates old containers automatically | **False** | Must build/recreate/deploy the new artifact |
| Deleting containers/pruning is good before keeping evidence | **False** | Loses logs/metadata/writable layer |

**Conclusion:** an immediately exiting container is only a **symptom**. Accurate diagnosis starts with the **command's intended role**, followed by **`ENTRYPOINT`/`CMD`/PID 1**, **environment and file configuration**, **dependency readiness**, and then **resources and runtime events**. Inspect `ps -a`, `logs`, `inspect`, Compose config, dependency health, and **exit state**; reproduce in a lab, fix the true cause, deploy the right image, and verify **readiness and functionality**. Never mask incidents with restart loops, infinite sleep containers, elevated privileges, or deleting diagnostic data.

### Official References

- [Docker CLI: docker container ls (docker ps)](https://docs.docker.com/reference/cli/docker/container/ls/)
- [Docker CLI: docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/)
- [Docker CLI: docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)
- [Docker CLI: docker container run and exit codes](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker CLI: docker container wait](https://docs.docker.com/reference/cli/docker/container/wait/)
- [Docker CLI: docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker CLI: docker events](https://docs.docker.com/reference/cli/docker/system/events/)
- [Docker CLI: docker stats](https://docs.docker.com/reference/cli/docker/container/stats/)
- [Dockerfile reference: CMD, ENTRYPOINT, WORKDIR, COPY, STOPSIGNAL](https://docs.docker.com/reference/dockerfile/)
- [Docker Engine: Start containers automatically / restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Compose: Startup order and service_healthy](https://docs.docker.com/compose/how-tos/startup-order/)
- [Compose Specification: services, command, entrypoint, healthcheck, depends_on](https://docs.docker.com/reference/compose-file/services/)
- [Docker CLI: docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker CLI: docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker CLI: docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker CLI: docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose: Networking and service discovery](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose: Environment variables in containers](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Docker Engine: Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker Engine: Volumes and persistence](https://docs.docker.com/engine/storage/volumes/)
