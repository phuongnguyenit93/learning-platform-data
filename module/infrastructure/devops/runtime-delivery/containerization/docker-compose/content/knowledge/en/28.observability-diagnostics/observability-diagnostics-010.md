# Distinguishing Compose Errors, Docker Engine Errors, Image Errors, and Application Errors

A Docker Compose stack can fail to start for many reasons. A malformed `compose.yaml`, a stopped Docker Engine, a missing image in the registry, a missing executable inside the container, an unhealthy PostgreSQL instance, or an uncaught exception in the API can all lead someone to report simply **"Docker Compose failed."** Yet each scenario occurs at a **different layer**, demanding distinct diagnostic commands and fixes.

For instance, `docker compose config --quiet` rejecting an invalid YAML key is a **Compose model** error; `docker info` failing to reach the daemon is a **Docker Engine / daemon connectivity** error; `docker compose pull` returning `manifest unknown` is an **image reference or distribution** error; and a running container returning 200 on `/health` while `/orders` returns 503 is an **application or business dependency** issue. Without layering, you risk changing the wrong ports, deleting volumes, restarting endlessly, or granting elevated privileges to "fix" an unrelated fault.

This lesson belongs to the **Observability and Diagnostics** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Its goal is building an **outside-in** diagnostic mindset: Compose model → Docker CLI/Engine → registry/image/build → container/process → application and dependent services. The hands-on lab uses a Python API, healthcheck, named volume, Alpine smoke-test service, and intentional fault-injection override files. Through it you will **pinpoint the failing layer with evidence**, fix the actual cause, and recover the stack without destroying data.

> **Lesson boundaries:** This is a diagnostics practice guide, not an instruction to stop the Docker daemon on a shared machine. Fault demos are isolated in a private local project with no secrets or real data. Message wording, container naming formats, and error strings vary by Docker/Compose version and OS.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Separate four primary failure domains: **Compose**, **Docker Engine**, **image/build/image runtime**, and **application**.
2. Order inspection commands to avoid investigating the wrong layer: `version`, `info`, `config`, `pull/build`, `ps`, `logs`, `inspect`, `exec`, and HTTP smoke tests.
3. Understand that a single `docker compose up` crosses multiple layers and can fail at any one of them.
4. Distinguish container states (`created/running/exited/restarting`) from health statuses (`starting/healthy/unhealthy`).
5. Know that **container running does not mean app ready**, **healthy does not guarantee all business logic works**, and **unhealthy does not trigger normal restart policies**.
6. Recognize image pull failures: missing tags, registry authorization errors, TLS/DNS errors, CPU/OS platform mismatches, and entrypoint errors.
7. Diagnose network errors, `localhost` mistakes, service hostnames, published ports, dependency healthchecks, and mount/volume problems.
8. Collect logs and Docker metadata **without leaking passwords, tokens, or private data**.
9. Reproducibly inject and inspect faults across Compose model, image, process, business endpoint, and healthcheck layers.
10. Build a runbook to recover a service, preserve named volumes, and file evidence-backed incident reports.

**Lab prerequisites:** Docker Engine or Docker Desktop and Docker Compose plugin v2, with ability to pull `docker.io/library/python:3.12-alpine` and `docker.io/library/alpine:3.20`. No Dockerfile or third-party packages beyond Python's standard library are needed. Some examples use host `curl`; PowerShell may need `curl.exe`. The lab binds host port `127.0.0.1:18080`, not a production service port.

## 2. Four-Layer Error Diagram and Where Failures Appear

One question speeds up triage: **"Up to which step does the system still work?"**

```mermaid
flowchart TD
    A["docker compose ..."] --> B{"Can Compose parse and merge a valid model?"}
    B -->|No| C["Compose YAML, interpolation, or profiles error"]
    B -->|Yes| D{"Can CLI connect to Docker Engine?"}
    D -->|No| E["Daemon, context, permission, or host resource error"]
    D -->|Yes| F{"Can image be pulled, built, and started?"}
    F -->|No| G["Registry, digest, build, platform, or entrypoint error"]
    F -->|Yes| H{"Are container/process and app working properly?"}
    H -->|No| I["Exit code, logs, health, network, DB, or API error"]
    H -->|Yes| J["Run business tests and continuous observation"]
```

This diagram is a **reasoning aid**, not a claim that every command runs all steps in one rigid order. For example, `docker compose config` does not start containers; `docker compose pull` talks to registries; `docker compose up` may build or pull images, create networks/volumes, and then create and start containers.

### 2.1. Error Layering Table

| Layer | Primarily Responsible Components | Example Symptoms | Priority Commands |
| --- | --- | --- | --- |
| **Compose model/CLI** | YAML parser, Compose Specification, merge/interpolation, profiles | `services.api Additional property ... is not allowed`, missing `:?` var, wrong service name | `docker compose config --quiet` |
| **Docker Engine/host** | Docker daemon, socket/context, network/storage drivers, host resources | `Cannot connect to the Docker daemon`, socket permission denied, network creation failed | `docker version`, `docker info`, `docker context show` |
| **Image/build/distribution** | Registry, manifest/digest, builder, CPU/OS platform, image filesystem | `manifest unknown`, `pull access denied`, build step failure, `exec format error` | `docker compose pull`, `docker compose build`, `docker image inspect` |
| **Container/process/application** | Entrypoint, app runtime, healthcheck, service DNS, DB/cache/queue | `Exited (1)`, `unhealthy`, HTTP 500/503, timeouts, 502 from proxy | `docker compose ps -a`, `logs`, `inspect`, `exec`, HTTP probes |

**Do not treat the table as mutually exclusive boxes.** A message like `failed to create task for container` can stem from Engine runtime, an invalid mount, or a missing image executable. Combine **when it occurred** with **which command reproduces it** to isolate the layer.

### 2.2. Asking the Right Question to Avoid Going in Circles

- **Compose failed to parse:** no reason to inspect API logs yet, as no container was created.
- **Daemon unreachable:** no reason to pull images or delete volumes; the CLI cannot control the host.
- **Image pull failed:** the app never started, so `docker compose logs` of the app will not reveal the registry root cause.
- **Container created yet exited:** check process, exit code, and entrypoint stdout/stderr.
- **Container running yet unhealthy:** inspect both the healthcheck and the app; do not rush to blame the daemon.
- **HTTP returns 5xx:** networking to the endpoint likely works, while backend logic, proxy, or dependencies failed.
- **Business tests fail while healthcheck passes:** the healthcheck simply does not cover that business flow.

## 3. Quick Outside-In Inspection Workflow

When told "Compose failed," gather evidence in a **consistent sequence**.

### 3.1. Check CLI and Engine

```bash
docker compose version
docker version
docker info
docker context show
```

Here:

- `docker compose version` proves the Compose plugin can be invoked.
- `docker version` shows client and server versions if connected.
- `docker info` confirms the daemon responds and displays Engine/driver details.
- `docker context show` reveals which context the CLI targets; a wrong context points you to the wrong host and project.

If the daemon is unresponsive, **stop at the Engine layer** to fix connectivity, permissions, or context. Never use `sudo` or loosen socket permissions globally without authorization: Docker daemon access grants elevated host privileges and must follow machine/CI runner security policy.

### 3.2. Validate the Compose Model Before Creating Resources

```bash
docker compose config --quiet
docker compose config --services
```

`config --quiet` validates the processed Compose configuration **without printing the whole model**. It catches invalid YAML, bad fields, missing required variables, wrong volume/network targets, or broken dependencies/profiles.

Yet **PASS here does not prove**:

- Docker Engine is running.
- Images exist in a registry or local store.
- Host ports are free.
- The API will start and answer requests.
- Secrets have the right permissions/values for the database.
- Healthchecks will pass.

### 3.3. Inspect Lifecycle and Logs

```bash
docker compose ps -a
docker compose logs --tail=100
```

Read `ps -a` by **project name, service, process state, health, and published ports**. Logs are meaningful only for containers that were created and produced output.

In multi-service stacks, filter by service first:

```bash
docker compose logs --tail=100 api
docker compose logs --tail=100 db
```

Do not dump thousands of log lines from every service into an initial report. On real systems, logs can hold user data, connection strings, tokens, or payloads; share only scrubbed excerpts.

### 3.4. Test from Two Vantage Points

**From the host:** call the published host port, e.g., `http://127.0.0.1:18080/health`.

**From another container in Compose:** use the **service name and container port**, e.g., `http://api:8000/health`.

If host requests fail while internal container requests succeed, look at **port publishing, firewalls, host binding, or host-side proxies**. If internal probes also fail, inspect the process, service DNS, network, and application.

### 3.5. Concise Report Template

```text
Failing step: [config / engine / pull / create / start / healthy / request]
Project: [non-sensitive project name]
Service: [api / db / web ...]
Command run: [command without credentials]
Timestamp: [timestamp + timezone]
Symptom: [exit code / HTTP status / scrubbed logs]
config --quiet: [PASS/FAIL]
docker info: [PASS/FAIL or NOT_RUN]
ps -a: [running/exited/health]
Current hypothesis: [one specific cause]
Tried so far: [step and outcome]
```

This is a **diagnostic report**, not a place to paste passwords, API keys, real `.env` files, or unreviewed `docker inspect` dumps.

## 4. Compose Layer: YAML, Schema, Interpolation, and Multiple Files

Compose constructs the **application model** from `compose.yaml` and supplementary files. Errors here surface **before new containers are created**.

### 4.1. Bad YAML or Compose Specification Violation

Deliberately invalid example:

```yaml
services:
  api:
    image: python:3.12-alpine
    imaginary_option: true
```

`imaginary_option` is not a valid Compose service property. Running:

```bash
docker compose -f compose.invalid.yaml config --quiet
```

typically fails with a schema validation error. **Docker Engine needs no adjustment** to fix this: fix the Compose model per the Compose Specification.

Also recognize indentation bugs:

```yaml
# Wrong: image is placed outside the service.
services:
  api:
  image: python:3.12-alpine
```

A file can be **valid YAML syntax yet an invalid Compose model**. Reading spaces alone is insufficient; verify the required mapping/sequence types.

### 4.2. Environment Variable Interpolation

```yaml
services:
  api:
    image: "${API_IMAGE:?API_IMAGE is required}"
```

If `API_IMAGE` is missing from the interpolation sources Compose reads, `docker compose config --quiet` fails reporting a missing required variable. That is a **Compose interpolation** error, not a `docker pull` failure or an app exception.

Distinguish:

- Shell env/`.env`/`--env-file` supply **interpolation when Compose reads the files**.
- `services.api.environment` passes variables into the **container when created**.
- Compose `secrets` or secret managers are generally better suited for passwords/tokens.
- `docker compose config` prints the processed model and can expose sensitive values; **never print full config into public CI logs**.

### 4.3. Merging Multiple Compose Files

```bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config
```

During merging, **mappings** merge by key; scalars normally override; some sequences append, while `command`, `entrypoint`, and `healthcheck.test` follow special replacement rules. A faulty overlay can alter `command` or published `ports`, breaking a service whose base file is completely sound.

**The second `config` command** should be run only when no real secrets are present. In docs/CI with sensitive data, restrict output and inspect through controlled channels.

### 4.4. Profiles and Filtered Dependencies

Example:

```yaml
services:
  debugger:
    image: alpine:3.20
    profiles: [debug]

  integration:
    image: alpine:3.20
    profiles: [test]
    depends_on:
      - debugger
```

Enabling only `test` selects `integration` while filtering out `debugger` by profile. This is a **dependency/profile model** error, not broken Docker DNS—because `debugger` is never selected for creation.

Validate every combination you actually use:

```bash
docker compose config --quiet
docker compose --profile debug config --quiet
docker compose --profile test config --quiet
docker compose --profile debug --profile test config --quiet
```

**Never "fix" this with `--no-deps` when the dependency is genuinely needed.** That merely postpones the failure from config/startup to HTTP/SQL runtime.

## 5. Docker Engine Layer: Daemon, Permissions, Context, and Host Resources

The Docker CLI and Compose plugin are just clients; the Engine/daemon creates networks, volumes, containers, and runs workloads. If the Engine is unreachable, even a valid Compose file cannot launch the stack.

### 5.1. Docker Daemon Stopped or Wrong Context

Example symptom:

```text
Cannot connect to the Docker daemon
error during connect ...
```

Check:

```bash
docker version
docker info
docker context ls
docker context show
```

Possible causes: Docker Desktop is stopped, the daemon service is down, socket/pipe is inaccessible, `DOCKER_HOST` points to a dead endpoint, or the CLI uses an unintended context.

**Never stop the Docker daemon on a shared host just to reproduce this lesson.** That disrupts sibling projects, CI runners, and user data. Observe real errors only when they naturally occur and follow host/runner operating procedures.

### 5.2. Docker Socket Permission Errors

On Linux you may encounter:

```text
permission denied while trying to connect to the Docker daemon socket
```

`docker info` confirms this is a permissions/connection issue rather than an application bug.

Never resort blindly to hacks like `chmod 666 /var/run/docker.sock`. Docker daemon access carries high privilege on the host. Use proper OS group policy, rootless Docker, or organization-approved access controls.

### 5.3. Engine Works Yet Fails to Create Containers

Errors during `docker compose up` can involve:

- Host port already held by another process or container.
- Host network driver, iptables, firewall, or DNS issues.
- Storage driver, overlay filesystem, or mount source path/permission errors.
- Docker host out of disk space, inodes, memory, or resource limits.
- Docker daemon disconnecting mid-operation.
- OCI runtime failing to start the process inside the container.

**Port conflict example:**

```text
bind: address already in use
port is already allocated
```

If `ports` requests `"127.0.0.1:18080:8000"` while another service already binds that host IP/port/protocol, the new container fails to bind it. This is a **host endpoint creation error**, not an automatic Python code failure.

### 5.4. Do Not Mix Up Two Different Engines

With Docker Desktop, remote Docker contexts, CI runners, or Docker-in-Docker, two commands under different contexts/hosts see **two separate sets of containers and volumes**. If `docker compose ps` misses a newly created service, verify:

1. Are you connected to the **right Docker daemon/context**?
2. Are you in the **right Compose directory with the right `-f` list**?
3. Are you passing the **right project name (`-p`/`COMPOSE_PROJECT_NAME`)**?

Switching context or project name can make a database look like it "lost data" simply because you are viewing a different Engine or named volume, not because Compose deleted the old volume.

## 6. Image Layer: Pull, Build, Architecture, and Entrypoint Errors

Once the Engine works and the Compose model is valid, you may still lack a **usable image**.

### 6.1. Nonexistent Registry or Tag

Error messages include:

```text
manifest unknown
not found
repository does not exist
```

Common causes:

- Typo in registry, namespace, or repository name.
- Missing or deleted tag.
- Wrong pinned digest.
- Private registry denying access and masking it as `not found`.

Check the image reference in Compose first:

```bash
docker compose config --images
docker compose pull api
```

If `pull` fails, **do not look for app stack traces** in a container that was never created. Verify publisher docs, registry permissions, tag/digest, and network connectivity.

### 6.2. Registry Authentication or Network/TLS

Examples:

```text
pull access denied
unauthorized: authentication required
x509: certificate signed by unknown authority
i/o timeout
no such host
```

Do not lump all of these into "bad image":

| Message | Primary Check |
| --- | --- |
| `unauthorized` / `denied` | Registry permissions, expired token, repository access policy |
| `manifest unknown` | Tag/digest/repository spelling and available platforms |
| `x509 ... unknown authority` | CA trust store, TLS proxy, exact endpoint |
| `timeout` | DNS, routing, registry availability, firewall/proxy |
| `no such host` | DNS endpoint / registry hostname |
| `toomanyrequests` / rate limit | Registry pull quota, authenticated pulls, caching/pinning |

**Never post Docker login credentials, registry tokens, or password-bearing URLs into support logs.** For TLS certificate errors, never "fix" them by disabling TLS verification on production registries or daemons.

### 6.3. Image Lacks a Matching Platform

An image may support only `linux/amd64` while the runner is `linux/arm64`, or vice versa. Errors surface during pull or container startup:

```text
no matching manifest for linux/arm64
exec format error
```

Inspect manifests/platforms when tools are available:

```bash
docker buildx imagetools inspect docker.io/library/python:3.12-alpine
```

Never slap on `platform: linux/amd64` to "get past the error" without checking Engine emulation support and performance/runtime scope. **A wrong-architecture binary** inside an image can also raise `exec format error` even when a matching manifest was pulled.

### 6.4. Application Image Build Failures

For a service with `build:`:

```yaml
services:
  api:
    build:
      context: ./backend
      dockerfile: Dockerfile
```

Failures occur at individual Dockerfile steps: wrong build context, missing `COPY` file, unreachable package registry, non-zero `RUN` exit code, Dockerfile syntax error, or insufficient builder permissions.

Run:

```bash
docker compose build api
```

and inspect the **build output** at the failing step. `docker compose logs api` may show **nothing** if the image never built and no container was ever created.

### 6.5. Image Exists Yet Process Fails to Start

Examples:

```text
exec: "python": executable file not found in $PATH
permission denied
exec format error
```

Possible causes: wrong `command`/`entrypoint`, binary missing from the image, script lacking execute permission or having CRLF/bad shebang, user lacking file read permissions, or incompatible image/platform.

**Classify carefully:** "binary not found" can come from Compose **overriding `command` wrongly**, from **image contents**, or from an **entrypoint script**. It occurs at the **container startup** boundary, often with no app logs because PID 1 never ran.

## 7. Container/Process Layer: Separating State, Health, and Restarts

All runtime diagnostics must separate **process state** from **application health**.

### 7.1. Which States Can a Container Have?

| State / Observation | General Meaning | Next Question |
| --- | --- | --- |
| `created` | Container created yet never started cleanly | What failed in Engine/runtime/start command? |
| `running` | Main process is active | Is the application actually serving its intended behavior? |
| `exited` | Main process terminated | What exit code? What logs preceded exit? |
| `restarting` | Restart policy is trying to bring the process back up | Why does the process keep dying? |
| `paused` | Container is paused | Who or what paused it? |
| Health `starting` | Probe has not reached a healthy/unhealthy verdict | Still in `start_period` or awaiting enough probe runs? |
| Health `healthy` | Recent healthcheck passed per config | Do real business endpoints and DB checks pass? |
| Health `unhealthy` | Probe failed the configured number of times | Is the probe wrong, or is the app/dependency genuinely broken? |

`docker compose ps -a` shows lifecycle/health yet never replaces business endpoint checks. **A `running` container returning HTTP 503** happens all the time.

### 7.2. Exit Codes Are Signals, Not Final Diagnoses

Common codes:

| Exit Code / Signal | Possible Hint | What Must Be Verified |
| --- | --- | --- |
| `0` | Process/job completed normally | Is this a one-off job or a background server that should stay up? |
| `1` | General app/command error | Stack trace, logs before exit |
| `126` | Command cannot execute in shell/runtime context | Permissions, executable bit, shebang |
| `127` | Command not found in shell context | `PATH`, image packages, entrypoint |
| `137` | Process killed by `SIGKILL`; **might** be OOM | Check `OOMKilled`, host memory, who killed it |
| `139` | Usually `SIGSEGV` in the process | Native runtime/binary/dependencies |

Codes `126/127/137/139` are **familiar hints**, not rigid universal rules for every image/entrypoint. In particular, **137 alone never proves OOM**: it can be a forced kill or other cause.

### 7.3. Inspecting Processes and Health

Get container ID via Compose:

```bash
docker compose ps -q api
```

Then use the real ID:

```bash
docker inspect <API_CONTAINER_ID> \
  --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}'
```

To inspect health state:

```bash
docker inspect <API_CONTAINER_ID> \
  --format '{{json .State.Health}}'
```

**Warning:** `.State.Health.Log` can hold **healthcheck stdout/stderr**, risking credential exposure if a probe was poorly written. When sharing reports, extract only needed details and scrub sensitive content.

### 7.4. Unhealthy Does Not Mean PID 1 Died

A healthcheck can intentionally exit 1 while the HTTP server keeps serving 200. In that case:

- The process stays `running`.
- Docker health flips to `unhealthy` after repeated probe failures.
- Orchestrators/commands may treat the service as unready.
- Standard `restart: on-failure` **does not auto-restart the container merely for turning `unhealthy`**, as long as PID 1 has not exited.

Automated health-based self-healing requires an external observer/orchestrator; never expect Docker Engine to do it merely because `healthcheck:` is present.

### 7.5. Restart vs. Recreate

- `docker compose restart api`: restarts the **already created container**, without reliably picking up new environment variables, ports, images, or healthchecks from Compose YAML.
- `docker compose up -d api`: compares against the Compose model and recreates if config/image changed.
- `docker compose up -d --force-recreate api`: intentionally recreates the container even if config did not change; handy in labs, disruptive to live traffic.

Never run `down -v` to "fix a healthcheck": `-v` can wipe named volumes holding database data.

## 8. Application Layer: HTTP, DNS, Network, Volumes, and Dependencies

Once the image runs and the process stays alive, faults can lie in application logic or service-to-service connections.

### 8.1. What HTTP Status Codes Do and Do Not Tell You

| HTTP Status / Symptom | Initial Interpretation | What to Check |
| --- | --- | --- |
| `200` on `/health` | Probe endpoint passed | May check only the process, not business logic |
| `400` | Invalid request | Input schema, headers, body, client |
| `401/403` | Authentication/authorization | Credentials or permissions; never log tokens |
| `404` | Route does not exist | Path, reverse proxy rewrite, URL |
| `500` | Internal application error | Safe stack trace, dependencies, code |
| `502` at Nginx proxy | Proxy got no valid response from upstream | API process, service DNS/network, upstream port |
| `503` | Service temporarily unavailable per app/proxy logic | DB/cache/queue health, overload, business gate |
| `504` at proxy | Upstream failed to respond before timeout | Timeouts, latency, network, DB queries |
| `connection refused` | Reached host yet no matching listener | Process listening on wrong interface/port or dead |
| `timeout` | No reply within timeout | Firewall, routing, hung server, slow dependency |
| `no such host` | Hostname failed to resolve | Docker DNS, network membership, service name |

**502 does not guarantee Nginx itself is broken**: Nginx may be working fine while the upstream API died. **503 does not necessarily mean Docker Engine failed**: the API may deliberately return 503 because the DB is unready.

### 8.2. `localhost` Inside a Container Is That Container Itself

Inside container `api`:

```text
127.0.0.1:8000  -> process listening on port 8000 inside api
db:5432         -> PostgreSQL service on the same Docker network
cache:6379      -> Redis service on the same Docker network
```

Inside container `frontend`, `localhost:8000` **does not route to `api`**. To call the API from another container, use hostname `api` and the right container port, e.g., `http://api:8000/health`.

From the **host**, if Compose publishes `127.0.0.1:18080:8000`, clients call `http://127.0.0.1:18080/health`. Host port 18080 is not what sibling containers use to dial `api`.

### 8.3. Do They Share a Common Network?

If `frontend` and `api` do not share a Docker network or lack a valid route, service DNS and connections fail even when both containers are individually healthy.

Inspect the model:

```bash
docker compose config --quiet
docker compose ps
```

To inspect network membership via `inspect`, query only the network field on the exact container rather than dumping environments/secrets:

```bash
docker inspect <API_CONTAINER_ID> \
  --format '{{json .NetworkSettings.Networks}}'
```

**Never hard-code container IPs**, as IPs change on recreate. Use service names or explicit aliases and ensure proper network topology.

### 8.4. Dependencies and Healthchecks Do Not Replace Reconnects

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
```

This is a **startup** condition, not a guarantee the DB stays up forever after `api` boots. The API needs timeouts, bounded retries/reconnects, and error handling if DB drops mid-request.

Similarly, `db` reporting healthy does not verify right schema, app passwords, or finished migrations. Verify against the **business contract**: DB login, needed SQL, and API responses.

### 8.5. Volumes and Write Permissions

A service can be running and healthy yet fail to write data because:

- A named volume is mounted at the wrong target.
- A bind mount source path is missing or has the wrong file/directory type.
- UID/GID or permissions deny writes.
- The filesystem ran out of space/inodes or went read-only.
- A different project name attached a **different named volume**.
- Mount source changed yet only `restart` was run instead of recreate.

Distinguish **runtime mount** errors from **application logic** errors:

- Mount fails at container creation → Engine/runtime errors before the process runs.
- Mount succeeds yet app lacks write permissions → process may log `PermissionError` while staying running.
- Mount works yet data "disappears" after changing project name → likely looking at a different volume.

**Never use `down -v` to investigate.** It deletes non-external project named volumes and can destroy real data and forensic evidence.

## 9. Observability Tool Map: Which Tool Answers Which Question?

| Tool / Command | Question It Helps Answer | Main Limitation |
| --- | --- | --- |
| `docker compose version` | Is the Compose plugin available? | Does not verify daemon/images |
| `docker version` | Can the client talk to the Engine? | Does not verify Compose model |
| `docker info` | Are daemon/context/drivers and host responsive? | Does not prove apps are ready |
| `docker context show` | Which Engine am I controlling? | Does not show every influencing CI variable |
| `docker compose config --quiet` | Is the model valid? | Does not pull images or run apps |
| `docker compose config --services` | Which services are in the model? | Does not prove containers are running |
| `docker compose pull api` | Can the image be pulled from the registry? | Does not build or start the app |
| `docker compose build api` | Do Dockerfile/build context/deps build? | Does not prove the app is healthy |
| `docker image inspect IMAGE` | What metadata/platform does the local image have? | Does not prove a running container uses it |
| `docker compose ps -a` | What are current container/process/health states? | Does not explain deep root causes |
| `docker compose logs --tail=100 api` | What did PID 1/app print? | Excludes most pull/build/daemon errors |
| `docker inspect CID` | Exit code, `OOMKilled`, mounts, health? | Can leak env/secret metadata if dumped raw |
| `docker compose exec api CMD` | What is inside the running container? | Cannot run on exited containers |
| `docker compose run --rm probe` | Does an internal E2E network check pass? | One-off container differs from main app container |
| `docker compose events` | Are new lifecycle/health events occurring? | Cannot reconstruct events before streaming started |
| `docker stats --no-stream` | What are current container CPU/RAM/IO? | Instantaneous snapshot, not history |
| HTTP cURL / wget | Does the endpoint answer from a given vantage point? | Does not pinpoint the root layer on failure |

### 9.1. Event Streams Reveal Event Order

In an observation terminal:

```bash
docker compose events
```

Then run lab operations in another terminal. Events report container `create/start/die` and health updates per Engine/Compose version and settings. **An event stream shows new events, not a complete historical log store.** Interrupt the command in the terminal to stop watching.

Docker daemon also offers `docker events`, which is **Engine-wide**. On shared hosts, filter by label/project when needed and avoid exposing sensitive metadata of other projects.

### 9.2. Compose Logs and Healthcheck Logs Come from Different Sources

`docker compose logs api` collects container process stdout/stderr. Healthcheck output is stored by Docker in **health history** and may **not appear alongside app stdout**.

If a healthcheck fails, alongside app logs, inspect cautiously:

```bash
docker inspect <API_CONTAINER_ID> \
  --format '{{json .State.Health}}'
```

Never write a healthcheck like:

```yaml
# Example NEVER TO USE:
healthcheck:
  test: ["CMD-SHELL", "echo $DB_PASSWORD; exit 0"]
```

It neither tests real health nor protects secrets—leaking passwords through config, output, and health history.

## 10. Lab: Separating Five Fault Types in One Compose Project

The lab uses two services:

- `api`: Python HTTP server with a healthcheck, named volume, and read-only source bind mount.
- `probe`: Alpine one-off service under profile `test`, calling `api` via service DNS on the Compose network.

We will build **one working baseline**, then apply override files one by one to observe:

1. **Compose error** — invalid field rejected by `config --quiet`.
2. **Image error** — fake image reference causing `pull` to fail before startup.
3. **Application process error** — Python exits immediately with an exception; container `exited`.
4. **Application functional error** — process/healthcheck healthy while the business endpoint returns 503.
5. **Healthcheck error** — live API still returns HTTP 200 while the misconfigured probe turns the container `unhealthy`.

**Do not stop the Docker daemon to simulate Engine faults.** Use the Engine diagnostic commands in Sections 5 and 13 if a real Engine incident occurs.

### 10.1. Directory Tree

Create `compose-diagnostics-lab`:

```text
compose-diagnostics-lab/
├── app.py
├── compose.yaml
├── compose.invalid.yaml
├── compose.bad-image.yaml
├── compose.crash.yaml
├── compose.business-503.yaml
└── compose.bad-health.yaml
```

Override files apply only when **passed explicitly via `-f`**. Never name any of them `compose.override.yaml`, because Compose auto-loads that filename in standard invocations.

Run every command from the **directory containing `compose.yaml`**. On shared CI/Docker hosts, change the project name to a unique ID via `-p` and keep the same ID across all commands so you do not touch others' environments.

### 10.2. File `app.py` — HTTP Server with Separate Health and Business Endpoints

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA = Path("/data")
FAIL_BUSINESS = os.environ.get("FAIL_BUSINESS", "0") == "1"


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, message):
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        # Log status code only; do not log Authorization or request body.
        print(f"http-status={status}", flush=True)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, "healthy\n")
            return

        if self.path == "/":
            if FAIL_BUSINESS:
                self.respond(503, "business-unavailable\n")
            else:
                self.respond(200, "hello-compose\n")
            return

        if self.path == "/data":
            try:
                DATA.mkdir(parents=True, exist_ok=True)
                proof = DATA / "proof.txt"
                if not proof.exists():
                    proof.write_text("persisted\n", encoding="utf-8")
                self.respond(200, proof.read_text(encoding="utf-8"))
            except OSError as error:
                print("data-error=" + type(error).__name__, flush=True)
                self.respond(500, "data-write-failed\n")
            return

        self.respond(404, "not-found\n")

    def log_message(self, fmt, *args):
        # Do not print paths with query tokens or HTTP headers.
        pass


print("api-started", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Intentional design details:**

- `/health` always returns HTTP 200 if the server responds. This is a **simplified liveness/smoke check**, not proof that business logic `/` succeeds.
- `/` returns 503 when `FAIL_BUSINESS=1`, reproducing **a failing business feature while healthcheck remains healthy**.
- `/data` reads/writes a file demonstrating named volume persistence across recreates. This is demo data only, without transaction or concurrency requirements.
- API listens on `0.0.0.0:8000` inside the container. Never hardcode the host port inside the Python app.
- Logs omit request headers, bodies, and tokens; real systems should add request IDs, structured logging, and scrubbing.
- Standard-library HTTP server is **for the lab only**, not a hardened production server.

### 10.3. File `compose.yaml` — Valid Baseline

```yaml
name: compose-diagnostics-lab

services:
  api:
    image: docker.io/library/python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "/app/app.py"]
    environment:
      FAIL_BUSINESS: "0"
    volumes:
      - type: bind
        source: ./app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: lab-data
        target: /data
    ports:
      - "127.0.0.1:${HOST_PORT:-18080}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 4s
      timeout: 3s
      retries: 5
      start_period: 4s
    restart: "no"

  probe:
    image: docker.io/library/alpine:3.20
    profiles: ["test"]
    depends_on:
      api:
        condition: service_healthy
    command:
      - sh
      - -ec
      - "wget -q -O - http://api:8000/ | grep -Fx 'hello-compose'"

volumes:
  lab-data:
```

Why are these fields here?

| Field | Diagnostic Purpose |
| --- | --- |
| `image: python:3.12-alpine` | Exercises image pull, version, and Python runtime |
| `command` | Can be overridden to raise a process exception |
| `FAIL_BUSINESS` | Can trigger HTTP 503 while keeping the process alive |
| Read-only `./app.py` bind | Distinguishes source/mount errors from Python code errors |
| `lab-data:/data` | Proves data survives container recreates |
| Host port `127.0.0.1:18080` | Distinguishes host published port from container port 8000 |
| `healthcheck.test` | Evaluates readiness/liveness via real probe |
| `restart: "no"` | Crashed container stays `Exited (1)` instead of looping |
| `probe` (`test` profile) | Internal smoke test using service DNS `api:8000` |

`alpine:3.20` ships BusyBox `wget` and `grep`, allowing smoke tests without extra tools. In real environments, pick verified, security-updated images; an example tag in a lesson is not a CVE-free claim.

### 10.4. Start the Baseline and Create the Persistence Proof

```bash
docker compose version
docker version
docker compose config --quiet
docker compose up -d --wait api
docker compose ps -a
```

Expect `api` to be `running (healthy)` once its healthcheck passes.

Test from the host:

```bash
curl -fsS http://127.0.0.1:18080/health
curl -fsS http://127.0.0.1:18080/
curl -fsS http://127.0.0.1:18080/data
```

Expected results respectively:

```text
healthy
hello-compose
persisted
```

On Windows PowerShell, use `curl.exe` if `curl` is an alias. If port `18080` is occupied, set `HOST_PORT` in your shell or local `.env` (e.g., `HOST_PORT=18081`) and adjust the host URL accordingly; the container still listens on 8000.

Test from the **smoke container** via service DNS:

```bash
docker compose run --rm probe
```

Expected:

```text
hello-compose
```

`run --rm probe` targets a `test`-profile service without turning on every optional service. `depends_on` waits for `api` to become healthy; the smoke test still fails if business responses are wrong.

### 10.5. Inspect Baseline Logs and Status

```bash
docker compose logs --tail=50 api
docker compose ps -a
docker compose ps -q api
```

Logs normally contain `api-started` and `http-status=200` lines. **Logs do not show full health history**; inspect `docker inspect .State.Health` carefully if needed.

Once `/data/proof.txt` exists, **recreate `api`** and confirm the file persists:

```bash
docker compose up -d --force-recreate --wait api
curl -fsS http://127.0.0.1:18080/data
```

Expect `persisted` again. Data lives inside named volume `lab-data`, independent of the API container's filesystem layer.

## 11. Hands-On Fault A — Invalid Compose Model

Create `compose.invalid.yaml`:

```yaml
services:
  api:
    unsupported_diagnostic_flag: true
```

This file is **intentionally invalid**. Merge with base:

```bash
docker compose -f compose.yaml -f compose.invalid.yaml config --quiet
```

**Expected result:** command exits non-zero, reporting that property `unsupported_diagnostic_flag` is not allowed on the service. Exact wording varies by Compose version.

**Layer conclusion:** **Compose schema/model** error, because Compose rejects the config **before creating any new container**. No need to inspect image pulls, databases, or Python tracebacks to fix this.

**Do not run `up` with this overlay.** After the negative test, return to the base file:

```bash
docker compose config --quiet
docker compose ps -a
```

The baseline model stays valid. Already running containers **are not deleted** just because you ran `config` against a broken override.

### 11.1. Related Compose-Layer Errors

Same layer includes:

- Bad YAML indentation or wrong mapping/sequence types.
- Referencing a nonexistent service in `depends_on`.
- Profiles filtering out a required dependency.
- Missing variable in `${VAR:?message}` interpolation.
- Wrong `-f` ordering unexpectedly overriding `command` or `ports`.
- Invalid bind/secret/config paths or declarations.

**Key boundary:** certain bad mount paths/sources only surface when the **Engine creates containers**, even after `config --quiet` passed. Never equate "config passed" with "all runtime files are guaranteed usable."

## 12. Hands-On Fault B — Nonexistent Image in Registry

Create `compose.bad-image.yaml`:

```yaml
services:
  api:
    image: docker.io/library/definitely-not-a-real-diagnostic-image-9f41e:0.0.0
```

This image name is **intentionally fake** to demonstrate the failure. Never use this overlay in deployments.

Check the model:

```bash
docker compose -f compose.yaml -f compose.bad-image.yaml config --quiet
```

This can still be a **valid Compose model**. Next try pulling the service:

```bash
docker compose -f compose.yaml -f compose.bad-image.yaml pull api
```

**Expected if the registry is reachable:** pull fails reporting nonexistent image/repository/tag or `manifest unknown`, exiting non-zero. If networking or registry auth is broken, the error may instead be DNS/TLS/timeout rather than "not found." Always **classify pull failures from the exact message** instead of guessing one cause.

**Layer conclusion:** Compose parsed the file, Engine/CLI tried fetching the image, and the reference failed to resolve. This is the **image distribution / registry layer**, not a running Python logic bug.

Because you only ran `pull` with a different model, this **does not recreate the running baseline API**. Return to the base reference:

```bash
docker compose config --quiet
docker compose ps -a
```

**Never run `docker compose up` with `bad-image`** to "see what happens" on a stack holding live data; it can make Compose attempt to replace a working service with an unstartable config.

## 13. Hands-On Fault C — Image Runs Yet Application Crashes

Create `compose.crash.yaml`:

```yaml
services:
  api:
    command:
      - python
      - -c
      - "raise RuntimeError('intentional-app-crash')"
```

We keep the exact same **valid Python image**, replacing only `command` with code that **intentionally throws an exception and exits non-zero**.

### 13.1. Apply the Crash Overlay in the Lab

```bash
docker compose -f compose.yaml -f compose.crash.yaml config --quiet
docker compose -f compose.yaml -f compose.crash.yaml up -d --force-recreate api
docker compose -f compose.yaml -f compose.crash.yaml ps -a
docker compose -f compose.yaml -f compose.crash.yaml logs --tail=80 api
```

Because the app exits quickly, right after `up -d` there may be a brief moment before state settles; re-check `ps -a`/logs once the process terminates.

**Expected result:**

- Compose model stays valid.
- Engine creates and starts the container from the Python image.
- Container transitions to **exited with code 1**.
- Logs show a Python traceback and `RuntimeError: intentional-app-crash`.

**Layer conclusion:** **process/application** failure, not a missing registry image or unreachable Docker Engine.

### 13.2. Distinguishing a Crash from a Missing Executable in the Image

In the crash demo, Python **did execute** and the app itself raised an exception. If `command` were `nonexistent-binary`, the container would fail to start or exit 127 with **no Python traceback**. These are distinct failures even though users report both as "the container isn't running."

### 13.3. Recover to Baseline Without Deleting Volumes

```bash
docker compose config --quiet
docker compose up -d --force-recreate --wait api
docker compose ps -a
curl -fsS http://127.0.0.1:18080/data
```

Returning to the base file recreates the API with the working command, restores healthy status, and `/data/proof.txt` remains intact. **No `down -v` needed.**

## 14. Hands-On Fault D — Healthcheck Healthy While Business Endpoint Returns 503

Create `compose.business-503.yaml`:

```yaml
services:
  api:
    environment:
      FAIL_BUSINESS: "1"
```

This override flips only one environment variable without altering the healthcheck. Because demo `/health` only checks HTTP process liveness, it keeps returning 200 while `/` returns 503.

### 14.1. Apply and Check Both Endpoints

```bash
docker compose -f compose.yaml -f compose.business-503.yaml config --quiet
docker compose -f compose.yaml -f compose.business-503.yaml up -d --force-recreate --wait api
docker compose -f compose.yaml -f compose.business-503.yaml ps
```

Check from host:

```bash
curl -i http://127.0.0.1:18080/health
curl -i http://127.0.0.1:18080/
```

Expected:

```text
GET /health -> HTTP 200, healthy
GET /       -> HTTP 503, business-unavailable
```

`docker compose ... ps` still reports API **running (healthy)** because the healthcheck never tests business route `/`.

Run the smoke test:

```bash
docker compose -f compose.yaml -f compose.business-503.yaml run --rm probe
```

**Expected:** the smoke test exits **non-zero**, because `wget` fails to get `hello-compose` from an API returning 503.

**Layer conclusion:** the application has a **business/service-logic error** despite passing process and health checks. Swapping Docker Engine or re-pulling the Python image will not fix `FAIL_BUSINESS`.

### 14.2. Connection to Production

A production API can return 200 on `/health` while:

- Checkout endpoint returns 503 due to a slow payment provider.
- Read endpoint returns 500 due to a broken DB migration.
- Write endpoint returns 403 due to wrong token/permissions.
- API generally works while one route returns 404 due to a bad Nginx rewrite.

This explains why **multiple signals** are essential: liveness, readiness, request success/error rates, latency, and business integration tests. Never declare an entire system healthy from one shallow probe.

### 14.3. Recover

```bash
docker compose up -d --force-recreate --wait api
docker compose run --rm probe
```

Smoke passes again under the baseline model without touching the named volume.

## 15. Hands-On Fault E — Misconfigured Healthcheck While App Still Runs

Create `compose.bad-health.yaml`:

```yaml
services:
  api:
    healthcheck:
      test: ["CMD", "python", "-c", "import sys; sys.exit(1)"]
      interval: 2s
      timeout: 2s
      retries: 2
      start_period: 0s
```

This overlay **forces the healthcheck to always exit 1** without touching the API's main command. Notably, `healthcheck.test` is a **special replacement field** rather than appending to the earlier test command during Compose merge.

### 15.1. Apply in the Lab

```bash
docker compose -f compose.yaml -f compose.bad-health.yaml config --quiet
docker compose -f compose.yaml -f compose.bad-health.yaml up -d --force-recreate api
docker compose -f compose.yaml -f compose.bad-health.yaml ps -a
docker compose -f compose.yaml -f compose.bad-health.yaml logs --tail=50 api
```

Wait for Docker to run enough probes per `interval`/`retries`, then re-check `ps -a`. **Expected:** `api` process stays running while health turns `unhealthy`.

From host, test:

```bash
curl -fsS http://127.0.0.1:18080/
curl -fsS http://127.0.0.1:18080/health
```

Both endpoints **still return 200**. This is a **healthcheck false negative**: the probe does not accurately measure app status.

### 15.2. Inspect Healthcheck Output

Fetch the live ID:

```bash
docker compose -f compose.yaml -f compose.bad-health.yaml ps -q api
```

Then:

```bash
docker inspect <API_CONTAINER_ID> \
  --format '{{json .State.Health}}'
```

Health records log the probe's exit code and output (if any). The lab runs `sys.exit(1)`, printing no secrets. In real projects, never share unreviewed health output.

### 15.3. Why Doesn't the Container Auto-Restart?

Because in the lab, **PID 1 stays running**. `restart: "no"` never restarts; yet even under other restart policies, **turning `unhealthy` does not terminate PID 1** and does not automatically trigger Engine container restarts merely on probe failures.

Health-driven self-healing requires dedicated observability/orchestration tooling rather than misusing restart policies as a substitute.

### 15.4. Restore the Real Healthcheck

```bash
docker compose up -d --force-recreate --wait api
docker compose ps -a
docker compose run --rm probe
```

Expected: API healthy, smoke PASS. After editing a Compose healthcheck, **plain `restart` does not reliably apply the new config**; use `up` so Compose recreates when needed.

## 16. Summary Decision Matrix for the Five Lab Faults

| Case | `config --quiet` | Engine | Image | Container / Process | HTTP / Smoke | Layer to Fix |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | PASS | Reachable | Pulls/starts cleanly | Running, healthy | 200, PASS | No fault |
| `invalid` overlay | **FAIL** | Uninvolved | Not pulled | Old container unchanged | Baseline may keep running | Compose model |
| `bad-image` overlay, `pull` only | PASS | Reachable | **Pull FAIL** | Baseline not recreated | Baseline may keep running | Registry / image reference |
| `crash` overlay | PASS | Creates container | Valid Python image | **Exited (1)** | Serves no new HTTP | Process / app |
| `business-503` overlay | PASS | Operational | Valid image | Running, healthy | **/health=200, /=503, smoke FAIL** | Business logic / app |
| `bad-health` overlay | PASS | Operational | Valid image | Running, **unhealthy** | **/=200**; Compose probe broken | Healthcheck config |

**Important:** the table shows expected lab results when following the steps above. If the Docker host hits an independent fault (disconnected daemon, port occupied, unreachable registry), an error may surface at **another layer** before reaching the table outcome. Always follow the **layered workflow** rather than forcing outputs to match the table.

### 16.1. Which Signals Identify Docker Engine Errors?

The lab never stops the daemon, so Engine errors are **identified from real failure signs**:

- `docker info` and `docker version` fail to talk to the server.
- Wrong Docker context or `DOCKER_HOST`.
- Socket/pipe `permission denied`.
- `up` fails creating networks, mounts, or host port bindings.
- Engine reports exhausted resources or OCI runtime fails to create the task.

`config --quiet` can still PASS when the daemon is down because it needs no running containers. That is a **useful layer separator**, not a contradiction.

## 17. Safe Recovery and Cleanup After Controlled Fault Injection

After finishing all experiments, return to **only the base file** and verify the environment:

```bash
docker compose config --quiet
docker compose up -d --force-recreate --wait api
docker compose ps -a
docker compose run --rm probe
curl -fsS http://127.0.0.1:18080/data
```

Expected:

```text
hello-compose
persisted
```

`probe` prints `hello-compose`; `/data` returns `persisted`. The API container can be recreated repeatedly while named volume `lab-data` retains the file.

### 17.1. Stopping vs. Removing vs. Deleting Data

| Command | Primary Effect | Deletes Named Volumes? |
| --- | --- | --- |
| `docker compose stop` | Stops containers, keeps them to `start` later | No |
| `docker compose start` | Starts existing containers | No |
| `docker compose restart api` | Restarts existing container, retains creation config | No |
| `docker compose up -d api` | Reconciles model, recreates if needed | No by default |
| `docker compose down` | Removes project containers and networks | **Does not** delete named volumes by default |
| `docker compose down -v` | Removes containers, networks, and scoped volumes | **Deletes** named/anonymous volumes; dangerous for data |

Clean up containers/networks when finished:

```bash
docker compose down
```

Named volume `lab-data` persists. **Never use `down -v` as a troubleshooting command.** Only when you own the lab data and intentionally want a reset:

```bash
# Use only for a completely disposable lab; verify project first.
docker compose down -v
```

On real PostgreSQL/Redis/RabbitMQ stacks, wiping volumes destroys persistent data and diagnostic evidence. Before any destructive action, confirm project name, actual volumes, backups, and blast radius.

### 17.2. If You Changed the Project Name

If the lab used `compose-diagnostics-lab` and you switched to `-p other-test`, Compose creates a **new stack and named volume**. Running `down` without `-p` then targets a **different project** than the one holding failing containers.

In CI, standardize:

```bash
docker compose -p ci-run-123 config --quiet
docker compose -p ci-run-123 up -d --wait api
docker compose -p ci-run-123 run --rm probe
docker compose -p ci-run-123 down
```

Project IDs must be **unique per concurrent CI job** yet **consistent across every step of that job**. Project names do not eliminate fixed host port conflicts; CI should generally avoid publishing ports when test runners call internal service DNS directly.

## 18. Multi-Service Stack Diagnostic Runbook

Real applications typically include `frontend`, `api`, `db`, `cache`, `queue`, and `worker`. Apply the same principles while tracing the **request path**.

```mermaid
flowchart LR
    H["Host/browser"] -->|"published port"| F["frontend"]
    F -->|"api:8000"| A["api"]
    A -->|"db:5432"| D[("PostgreSQL")]
    A -->|"cache:6379"| C[("Redis")]
    A -->|"queue:5672"| Q[["RabbitMQ"]]
    Q --> W["worker"]
    W --> D
```

### 18.1. Example: Frontend 502 While API Container Is Running

Which layer?

- **Insufficient evidence** to blame frontend or API yet.
- Does `frontend` proxy to the right `api:8000`?
- Is API listening on `0.0.0.0:8000` or only `127.0.0.1` inside the container?
- Do frontend and API share a Docker network?
- Did API just recreate while the reverse proxy cached the old upstream IP?
- Is API `unhealthy` or repeatedly crashing?

Reference commands:

```bash
docker compose ps -a
docker compose logs --tail=100 frontend api
docker compose config --quiet
```

If proxy returns 502 because upstream API died, fix the API root cause before deciding whether proxy needs a reload. Never delete DB volumes to fix 502.

### 18.2. Example: API 503 After PostgreSQL Restarts

Likely an **application/dependency issue**:

- Is PostgreSQL `running/healthy`?
- Does API use `db:5432` or mistakenly `localhost:5432`?
- Are DB credentials and roles right?
- Does the API's connection pool reconnect after DB restarts?
- Are migrations/schema compatible?

`depends_on: service_healthy` assists **startup orchestration only**. If DB dies afterward, Compose does not heal the app's connection pool. Bounded retries/backoff and error handling belong in the application.

### 18.3. Example: Worker `Exited (0)`

Not every `exited` state is an error. If the worker is a **short-lived job** like a migration or test runner, `Exited (0)` normally means **completed successfully**. If the worker is meant to be an infinite background consumer, an unexpected exit 0 grows queue backlogs; inspect process design and restart policy.

### 18.4. Example: Data "Lost" After `up`

Before declaring the database wiped:

1. Did the Compose project name change?
2. Are you targeting the right Docker context/daemon?
3. Do container mounts keep the same `Source`/`Destination`?
4. Was `down -v` or external cleanup run?
5. Did PostgreSQL init scripts run on a **fresh empty volume**?

A different named volume makes a database look newly initialized while the old volume still sits on the Engine. Check ownership and backups before deleting any volume.

## 19. Troubleshooting Summary by "First Signal"

| First Signal | Initial Suspect Layer | Do Not Rush To | Next Verification Step |
| --- | --- | --- | --- |
| `compose: command not found` | Missing CLI/plugin or `PATH` | Touch DB volumes | `docker compose version`, install plugin per procedure |
| `additional property not allowed` | Compose schema | Restart daemon | `config --quiet`, fix field/indent |
| `variable is required` | Compose interpolation | Pull all images | Verify shell/`.env`/`--env-file` |
| `service depends on undefined service` | Compose model/profile | Pass `--no-deps` blindly | Check service names/profiles |
| `Cannot connect to Docker daemon` | Engine/context | Delete containers/volumes | `docker info`, context, daemon |
| `permission denied ... docker.sock` | Engine access | `chmod 666` Docker socket | Permissions per machine policy |
| `manifest unknown` | Image reference/registry | Debug Python app | Check repository, tag, digest |
| `unauthorized: authentication required` | Registry auth | Print tokens to logs | Safely check registry permissions |
| `x509 certificate error` | Registry TLS trust | Disable TLS verification | Verify CA/proxy and endpoint |
| `no matching manifest` | Image platform | Edit HTTP code | Inspect multi-platform manifest |
| Dockerfile `COPY failed` | Build context/path | Run `down -v` | Dockerfile, `build.context`, file existence |
| `exec: ... not found` | Image/entrypoint/command | Use `privileged` | `PATH`/binary/entrypoint |
| Container `Exited (1)` | App command/runtime | Delete named volume | `logs`, inspect exit code |
| Container `Exited (137)` | `SIGKILL`, possibly OOM | Assume OOM immediately | Inspect `OOMKilled`, memory/host events |
| Container `running (unhealthy)` | Healthcheck/app/dependency | Think Engine died | Inspect health history, run probe |
| `bind: address already in use` | Host port binding | Change DB password | Check `ports`, occupying process/container |
| Internal `no such host` | Network/service DNS | Change image tag | Shared networks, exact service name |
| Host cURL fails, internal probe passes | Published port/host route | Restart DB | Host bind/firewall/port/proxy |
| HTTP 404 | App route/proxy rewrite | Swap Docker Engine | Check URL/router |
| HTTP 502 | Proxy/upstream | Delete volumes | Proxy logs, upstream DNS/port |
| HTTP 503 | App/dependency/overload | Pull images blindly | App logs, DB/cache/queue readiness |
| Data `permission denied` | Mount/UID/GID or app | Run `privileged` | Inspect mounts/permissions, process user |
| DB empty after changing `-p` | Project/volume identity | `down -v` | Project name and volume sources |
| Smoke fails while health is healthy | Health misses business coverage | Disable smoke test | Inspect business endpoint/assertions |

**Always verify hypotheses.** One symptom can surface across multiple layers; this table only shows where to **look first**.

## 20. Structured Observability and Information Security

Effective diagnostics never rely on opening a terminal to read unbounded logs forever.

### 20.1. Minimum Fields for Application Logs

- Timestamp with timezone.
- Non-sensitive service/instance identity.
- Event code or request ID not derived from credentials.
- HTTP status/latency or error type.
- Involved dependency at the service-name level, without passwords.
- Exit reason or correlation ID for asynchronous jobs.

With structured logs (JSON), these fields let you filter by request, service, and time. Still, structured logs can leak sensitive data if apps dump raw payloads or headers verbatim.

### 20.2. Distinguishing Logs, Metrics, and Traces

| Signal | Example | Purpose |
| --- | --- | --- |
| **Logs** | `http-status=503`, exception class | Investigate a specific failure instance |
| **Metrics** | Error rate, request latency, container RSS, queue depth | Spot trends and saturation |
| **Traces** | Browser → proxy → API → DB | Pinpoint slow/failing hops across services |
| **Healthcheck** | `healthy/unhealthy` | Designed readiness/liveness signal |
| **Events** | Container create/start/die/health transitions | Correlate lifecycle changes with failure times |

Never use `docker compose logs` instead of metrics dashboards to spot rising CPU or P95 latency. Never take a low error-rate metric as proof every request succeeds.

### 20.3. Keep Healthchecks Lightweight and Secret-Free

For Compose healthchecks:

- Use **internal container ports** and tools present in the image.
- Tune `interval`, `timeout`, `retries`, and `start_period` to startup times.
- Never run migrations, delete data, or submit business transactions on every probe.
- Never print secrets or full connection strings to health output.
- Separate readiness probes from deeper smoke/integration tests.
- Acknowledge limits: a passing healthcheck does not replace API/DB SLAs.

### 20.4. When Asking Others for Help, Share Only What Is Needed

**Safe to share after review:** commands stripped of credentials, statuses, exit codes, service names, tool versions, error types, and scrubbed log lines.

**Never send verbatim:** `.env`, full `docker compose config` with interpolated secrets, full `docker inspect` with environments, HTTP Authorization headers, DB connection URLs with passwords, private keys, or user data dumps.

If a real credential was accidentally pasted into an uncontrolled channel, **assess exposure and revoke/rotate at the authority**, not just delete the displayed message.

## 21. Self-Check Questions and Answers

**Question 1.** `docker compose config --quiet` reports an unknown property `mystery_flag`. Which layer is failing?

**Answer:** Compose model/schema. Fix YAML per the Compose Specification; there is no evidence Engine or app code is broken.

**Question 2.** `docker compose config --quiet` PASSES yet `docker info` reports it cannot connect to the daemon. Is that a contradiction?

**Answer:** No. Compose validates the model without creating containers; an unreachable Engine is a separate layer error.

**Question 3.** `docker compose pull api` fails with `manifest unknown`. Why shouldn't `docker compose logs api` be your first check?

**Answer:** Pull failed before any new container was created or run; there may be no new container generating app logs. Check registry/repository/tag/digest and permissions.

**Question 4.** Why does `pull access denied` not necessarily mean the tag is absent?

**Answer:** It can indicate registry permissions, private repo settings, or authentication. Read the exact message and verify source/permissions safely.

**Question 5.** API container is `running` yet returns HTTP 503. Must Docker Engine be broken?

**Answer:** No. PID 1 is alive; the app or a business dependency is returning 503.

**Question 6.** Does an `unhealthy` container guarantee its process exited?

**Answer:** No. The process can stay running while the healthcheck repeatedly returns non-zero.

**Question 7.** Does `restart: on-failure` automatically restart a running container whose healthcheck turns unhealthy?

**Answer:** Not under standard restart policies: they react to process exits per policy conditions rather than treating healthcheck failures as process exits.

**Question 8.** Why is exit code 137 insufficient to conclude OOM?

**Answer:** It usually hints at `SIGKILL`, which can come from OOM or forced kills for other reasons. Inspect `OOMKilled`, logs, and host events.

**Question 9.** Inside container `frontend`, is calling `http://localhost:8000/health` the right way to reach `api`?

**Answer:** Not by default. `localhost` inside `frontend` is `frontend` itself; use `http://api:8000/health` when both services share an appropriate Docker network.

**Question 10.** Host port `18080` is published to container port `8000`. Which port does another container use to call the API?

**Answer:** Use `api:8000` over the Docker network, bypassing host port 18080.

**Question 11.** `docker compose logs api` shows no errors yet Docker healthcheck fails. Where else should you look?

**Answer:** Health history in `docker inspect .State.Health`, verify the test command, and run the probe inside the container; healthcheck stdout does not automatically appear in app logs.

**Question 12.** After `docker compose restart api`, are new environment variables in YAML guaranteed to apply?

**Answer:** No. Restarting an existing container does not update its container definition. Run `docker compose up -d api` to reconcile/recreate when needed.

**Question 13.** `docker compose config --quiet` PASSES and image pull PASSES; does that guarantee bind-mounting `./app.py` will succeed?

**Answer:** No. Source file existence, permissions, and mount-type errors can surface only when Engine creates the container; observe `up` and runtime status.

**Question 14.** When Nginx returns 502 for `/api`, can you tweak Nginx alone and skip checking the API?

**Answer:** No. 502 can stem from a dead upstream API, wrong service DNS, network, port, or Nginx proxy config. Trace the full request path.

**Question 15.** A migration job finishes with `Exited (0)`. Is that necessarily an incident?

**Answer:** No. One-off jobs normally finish cleanly with exit code 0. Cross-check the service's purpose.

**Question 16.** API was recreated yet database tables appear empty; what should you check before running `down -v`?

**Answer:** Project name, Docker context/Engine, volume source/mounts, and DB initialization; you may be attached to a fresh named volume rather than having lost old data.

**Question 17.** Why can the `business-503` lab show healthy while the smoke test fails?

**Answer:** Healthcheck probes only `/health` (always 200), whereas business route `/` intentionally returns 503. The smoke test verifies the real business response.

**Question 18.** Why can the `bad-health` lab turn unhealthy while cURL to `/` still returns 200?

**Answer:** The healthcheck was overridden to always exit 1 while the HTTP process kept serving normally. That is a false-negative healthcheck.

**Question 19.** Does `docker compose events` give you full incident history from yesterday?

**Answer:** No. It monitors events from when you attach (per tool capabilities), not a long-term log/event archive.

**Question 20.** Why should you avoid sending full `docker inspect` output for support?

**Answer:** It can expose environment variables, mount paths, metadata, and sensitive health output. Extract only needed fields after scrubbing.

**Question 21.** Why might swapping the Docker image fail to fix an API 403?

**Answer:** 403 usually stems from authorization/application/proxy policy; verify credentials and permissions first rather than assuming every HTTP failure is an image bug.

**Question 22.** How should you recover the lab after crash or healthcheck faults instead of running `down -v`?

**Answer:** Return to the base config and run `docker compose up -d --force-recreate --wait api` and `docker compose run --rm probe`; named volumes stay intact.

## 22. Pre-Root-Cause Checklist

### Configuration and Runtime Layer Checks

- [ ] Verified exact Compose directory, `-f` list, project name, and active profiles.
- [ ] `docker compose version` and `docker version` succeeded as needed.
- [ ] `docker info` confirmed the daemon or clearly identified why connection failed.
- [ ] `docker context show` matches the expected Engine/runner.
- [ ] `docker compose config --quiet` ran against **the actual merged model**.
- [ ] With overlays, safely verified final values of `command`, `environment`, `ports`, `volumes`, and `healthcheck`.
- [ ] Distinguished Compose model errors from mount/path errors surfacing at Engine container creation.

### Image and Container Checks

- [ ] Verified registry/namespace/tag/digest from a trusted source.
- [ ] On `pull/build` failures, read that step's output rather than relying on `docker compose logs`.
- [ ] On architecture errors, inspected manifests/platforms instead of guessing.
- [ ] On exited containers, checked exit code and logs near termination.
- [ ] On exit 137, checked `OOMKilled` and other kill signals.
- [ ] On unhealthy containers, read health history/command and verified probe tools exist in the image.
- [ ] Did not confuse `restart` with applying new images/configs; used `up` to recreate when needed.

### Application, Data, and Security Checks

- [ ] Host tests hit the published port; internal checks use service DNS and container ports.
- [ ] Services that must communicate share a network.
- [ ] Separated proxy HTTP 502 from app/dependency 503/500.
- [ ] Never treated a passing healthcheck as a replacement for integration tests.
- [ ] Checked post-startup dependency drops via logs/timeouts/retries rather than relying solely on `depends_on`.
- [ ] Verified project name and named volumes before suspecting data loss.
- [ ] Never ran `down -v`, `docker system prune`, or `volume prune` just to "try fixing" an error.
- [ ] Never pasted secrets, full environments, `docker inspect`, or sensitive payloads into tickets.
- [ ] Recorded hypothesis, counter-evidence, and a single layer-matched fix.
- [ ] After fixing, re-ran `config`, startup, health, and smoke/integration tests.

## 23. Summary

- **Compose errors** live in the model: YAML, schema, interpolation, file merging, services/profiles/dependencies. Start with `docker compose config --quiet`.
- **Docker Engine errors** involve the daemon, context, socket/permissions, network/storage drivers, and host resources. Start with `docker version`, `docker info`, `docker context show`.
- **Image errors** involve registries, tags/digests, auth/TLS, build context, CPU/OS platforms, and executables/entrypoints. Start with `pull/build` and exact error output.
- **Application/process errors** involve commands, exit codes, healthchecks, DNS/networks, DB/cache/queue, and HTTP logic. Start with `ps -a`, `logs`, selective `inspect`, and endpoint probes.
- **Running ≠ healthy ≠ working business logic**; conversely, `unhealthy` can be a probe bug while the HTTP server stays alive.
- **Exit codes are signals only:** 137 may be OOM yet requires checking `OOMKilled`; 0 on a one-off job can mean success.
- **Host ports differ from container ports**, and `localhost` inside another container is never the API's address. Use proper service names and networks.
- **Healthchecks differ from integration tests** and do not trigger restarts while containers stay running. `depends_on: service_healthy` coordinates startup only, not runtime retry/reconnect.
- **Logs, metrics, traces, health, and events** complement one another. Share only scrubbed diagnostics to avoid leaking secrets.
- **Recover at the right layer, protect data:** use Compose `up`/recreate on the target service when needed; never use `down -v` to treat image, Engine, or application errors.

### Official Documentation for Further Reading

- [Docker Docs — Docker Compose CLI](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — docker compose events](https://docs.docker.com/reference/cli/docker/compose/events/)
- [Docker Docs — docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/)
- [Docker Docs — Compose services and healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Persisting data with volumes](https://docs.docker.com/engine/storage/volumes/)

The most important diagnostic skill in Docker Compose is **not changing everything at once**. Pinpoint **the first failing step**, collect evidence at that layer, test one verifiable hypothesis, and re-run checks from config through business behavior. Doing so resolves multi-container incidents faster, protects valuable data, and builds a repeatable runbook for both developer laptops and CI.
