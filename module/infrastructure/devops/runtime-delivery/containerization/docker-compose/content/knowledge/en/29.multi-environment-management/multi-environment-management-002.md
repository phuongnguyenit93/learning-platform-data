# Combining Override Files, Input Variables, and Profiles by Role

In the **Multi-environment Management** chapter of the **DEVOPS_DOCKER_COMPOSE** module, the same multi-container application may need to run on a developer's machine, in CI, and in staging. Core services such as web, database/cache, networks, volumes, and healthchecks are quite similar, while host ports, images, environment variables, diagnostic tools, and data lifecycles differ. Copying an entire Compose file into three large independent versions easily leads to configuration drift, making it hard to notice when one version exposes an extra admin port or accidentally uses another environment's volume.

Docker Compose supports a clear separation:

- **Base and override files (`-f`)** describe *properties of the application model that vary by environment*: host ports, images, mounts, resources, commands, and additional services.
- **Input variables (`--env-file`, `.env`, shell environment)** provide *values* for Compose to interpolate configurations such as `${WEB_PORT}`, `${WEB_IMAGE}`, and `${APP_ENV}`.
- **Profiles (`profiles`, `--profile`, `COMPOSE_PROFILES`)** decide *which optional services are selected*: debug toolbox, smoke tests, admin UI, mock server.
- **Project name (`-p`)** determines *the Compose resource scope* on the Docker Engine, allowing two environments to run in parallel without sharing containers/networks/named volumes by default.

These four mechanisms **do not replace one another**. This lesson walks through building an Nginx + Redis stack with a debug tool and a one-off smoke test, running across **dev, CI, and simulated staging** configuration combinations. You will learn how to inspect `docker compose config` before running `up`, verify actual environments/ports/containers, avoid leaking secrets, and clean up the right project without accidentally deleting data.

> **Environment scope:** "Staging" in the lab is only **a simulation of another environment on the same Docker Engine**. The lab uses HTML bind mounts and convenient image tags, which is not yet a secure production deployment template. Real systems require released, digest-pinned images, TLS, secrets, access control, backups, monitoring, and update/rollback plans.

## 1. Choosing the Right Mechanism for Each Question

| Problem to solve | Proper mechanism | Example |
|---|---|---|
| Dev needs to expose HTTP on localhost while CI should not publish a port | **Override** | `overlays/dev.yaml` has `ports`; `overlays/ci.yaml` does not. |
| Two developers use different host ports | **Interpolation variable** | `WEB_PORT=8094` or `WEB_PORT=8104`. |
| A Redis client is needed only during diagnostics | **Profile** | `profiles: ["debug"]` on `inspector`. |
| CI runs smoke tests only when requested | **Profile + run** | `--profile test run --rm smoke`. |
| Dev and staging must not share Redis data | **Project name** | `-p demo-dev` is distinct from `-p demo-stage`. |
| Wait for Redis to be ready before running a tool | **Healthcheck + depends_on** | `condition: service_healthy`. |
| Pass runtime passwords | **Proper secret manager / Compose secrets** | Do not use profiles or project names to protect secrets. |
| Control access between services | **Network + auth + least privilege** | Redis is only on the backend network and publishes no host port. |

```mermaid
flowchart TD
    BASE["compose.yaml: shared topology"] --> MERGE["Merge model"]
    OV["overlays/dev.yaml / ci.yaml / stage.yaml"] --> MERGE
    ENV["Shell or --env-file: interpolation values"] --> INTERP["Interpolate each file before merge"]
    INTERP --> MERGE
    MERGE --> SELECT["Filter services by profile"]
    PROF["--profile debug / test"] --> SELECT
    SELECT --> SCOPE["-p: specific project"]
    SCOPE --> RUN["Docker Engine: containers, networks, volumes"]
    RUN --> VERIFY["config, ps, port, exec, logs"]
```

**Quick rule of thumb:** overrides answer "what differs in configuration?", input variables answer "which values?", profiles answer "which services need to run?", and `-p` answers "which environment does this resource set belong to?".

## 2. Merging `-f` Files: Configuration Is Not Full Replacement

Example:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config
```

Compose uses `compose.yaml` as the base, then applies additions/overrides from `overlays/dev.yaml` according to **Compose merge rules**.

- **Scalars** such as an `image` or `command` value can be replaced by the corresponding value in a later file.
- **Mappings** such as `environment` are merged by key: matching keys are replaced; non-matching keys are typically preserved.
- **Lists** such as `ports`, `volumes`, and certain special fields have their own merge/uniqueness rules. Do not assume a later file wipes out every item from an earlier file.
- **Services** with the same name are merged into one effective definition. A different service name generally adds an extra service.

A common mistake:

```yaml
# compose.yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "8080:80"
```

```yaml
# overlays/ci.yaml
services:
  web:
    environment:
      APP_ENV: ci
```

The CI file **does not remove the `8080:80` mapping** from the base simply by omitting `ports`. CI may still publish the host port, causing collisions between jobs and exposing an unnecessary access surface.

**Risk-reduction pattern:** put networks, volumes, healthchecks, and core components in the base; **do not publish ports in the base if some environments do not need them**. Add host mappings intentionally only in dev/stage overrides.

### 2.1. The `-f` order matters

Reversing the command to:

```bash
docker compose -f overlays/dev.yaml -f compose.yaml config
```

is not equivalent to the original command: the later file can override many other values, and **the base for resolving relative paths** can change. Development/CI workflows should standardize on a **base-first, override-second** order across all `config`, `up`, `exec`, `logs`, and `down` commands.

### 2.2. Base for relative paths

With **multiple `-f` files**, source paths such as `./site`, `./config/app.env`, or `./secrets/file` in the merged model are typically resolved relative to **the directory of the first Compose file** (unless the project directory is set otherwise). A file `overlays/dev.yaml` containing:

```yaml
services:
  web:
    volumes:
      - "./site:/usr/share/nginx/html:ro"
```

does not mean the source is `multi-env-lab/overlays/site`. If the first file is `multi-env-lab/compose.yaml`, the relative source is `multi-env-lab/site`. Do not manually prepend `../site` just because the override lives in a subdirectory.

**Exceptions to distinguish:** `build.dockerfile` is relative to `build.context`; the `--env-file` CLI argument path is relative to the **working directory** when invoking the command; `include` has its own project directory rules and is not simply an extra `-f`.

## 3. Variable Interpolation Happens Before Merge, Not From Container Environment

In Compose, variables inside each file are interpolated **before the files are merged**. Therefore `${WEB_PORT}` in an override requires a variable source from the **Compose CLI**; it cannot wait for a service to be created and then read the environment from the container.

This is a **wrong** approach if you want to configure a host port:

```yaml
# In compose.yaml — illustrates flawed reasoning
services:
  web:
    image: nginx:stable-alpine
    environment:
      WEB_PORT: "8094"
```

```yaml
# In overlays/dev.yaml
services:
  web:
    ports:
      - "127.0.0.1:${WEB_PORT}:80"
```

`environment.WEB_PORT` here is a variable **passed to the process inside the container**, not an interpolation source for `${WEB_PORT}` in Compose YAML. The host port value must be passed via shell, `.env`, or the CLI `--env-file`.

### 3.1. Three environment sources that are often confused

| Source | Purpose | What to remember |
|---|---|---|
| **Shell** containing `export WEB_PORT=...` | Used by Compose CLI for interpolation at runtime. | Can take precedence over a same-named value in the CLI file. |
| **`.env` or `docker compose --env-file ./env/dev.interp.env`** | Input variable source for Compose CLI. | Does not automatically pass every variable into containers unless a service references it. |
| **`env_file: ./env/toolbox.container.env` under a service** | Loads environment **into that service's container**. | Not a global interpolation source and does not enable profiles. |
| **`environment:` under a service** | Sets/overrides container runtime variables. | Matching keys can override values from the service's `env_file`. |
| **`secrets:`** | Supplies sensitive data via an appropriate runtime mechanism. | Do not treat a regular interpolation file as a secret store. |

In this lesson, every command uses `--env-file` explicitly to avoid relying on how Compose automatically searches for `.env` across different working directories.

### 3.2. Default values, required values, and escaping `$`

```yaml
services:
  web:
    image: ${WEB_IMAGE:-nginx:stable-alpine}
    environment:
      APP_ENV: ${APP_ENV:-local}
    ports:
      - "127.0.0.1:${WEB_PORT:?WEB_PORT_is_required}:80"
```

- `${VAR:-default}` uses the default if the variable is unset or empty.
- `${VAR:?message}` requires a non-empty value; if missing, it fails early with an error.
- `$$` defers the `$` sign to the process **inside the container**.

Example:

```yaml
services:
  smoke:
    image: alpine:3.20
    environment:
      WEB_URL: http://web:80
    command: ["sh", "-c", "wget -q -O /dev/null $${WEB_URL}"]
```

When Compose processes `$${WEB_URL}`, the shell inside the container receives `${WEB_URL}` to interpolate the runtime variable. Writing a single `$` in YAML causes Compose to try interpolating `WEB_URL` from the **host** environment and produce an incorrect command.

### 3.3. Shell precedence over input files

If the shell has:

```bash
export WEB_PORT=9000
```

while `env/dev.interp.env` specifies `WEB_PORT=8094`, the `${WEB_PORT}` expression when running Compose can resolve to **9000** under interpolation source precedence rules. Specifying `--env-file` **does not guarantee overriding a higher-precedence shell variable**.

To diagnose the cause, inspect the effective configuration with `docker compose config`; on CLI versions that support it, `config --environment` can show the variable sources used for interpolation. **Do not print that output to public logs** if it contains passwords, tokens, or sensitive information.

### 3.4. `COMPOSE_PROFILES` is a CLI variable

Setting `COMPOSE_PROFILES=debug,test` in the shell environment or CLI input file can enable both profiles. Putting that same key under **`environment` of a container** does not enable profiles; by the time the container receives its environment, Compose has already selected the services.

Do not use `APP_ENV=production` as a substitute for `--profile`. An environment label is just a string variable; it does not isolate data, secrets, or networks on its own.

## 4. Profiles Select Services, Project Name Selects Scope

A project has default services and optional services:

```yaml
services:
  web:
    image: nginx:stable-alpine

  inspector:
    image: redis:7-alpine
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]

  smoke:
    image: alpine:3.20
    profiles: ["test"]
    command: ["sh", "-c", "echo SMOKE"]
```

| Scenario | Default service `web` | `inspector` | `smoke` |
|---|---|---|---|
| No profile enabled | Selected | Not selected | Not selected |
| `--profile debug` | Selected | Selected | Not selected |
| `--profile test` | Selected | Not selected | Selected |
| Both `debug` and `test` enabled | Selected | Selected | Selected |

Multiple profiles can be enabled:

```bash
docker compose --profile debug --profile test up -d
```

Or in Bash:

```bash
export COMPOSE_PROFILES=debug,test
docker compose up -d
unset COMPOSE_PROFILES
```

If a service specifies `profiles: ["debug","test"]`, only **one of the two** profiles needs to be active for it to be selected. That is an **OR** relationship, not a requirement for both simultaneously.

**Targeting a profiled service directly** with `docker compose run --rm inspector ...` can cause Compose to run that service even when the entire debug group is not enabled. Targeting a single service **does not automatically enable all other services in the same profile**.

### 4.1. Profiles are not a security mechanism

- A debug service that has started and exposed a host port can still leak that port even if enabled for only 10 minutes.
- Omitting `COMPOSE_PROFILES` or the `--profile` flag in the next command **does not guarantee removing containers still running from the previous run**.
- If a debug container is attached to a network with a database, it can connect to the database according to network access, regardless of profile.
- Do not mount the Docker socket, secrets, or enable `privileged` for a debug tool unless strictly needed and tightly controlled.

### 4.2. Project name separates resources

Two commands:

```bash
docker compose -p demo-dev up -d
docker compose -p demo-stage up -d
```

create two distinct Compose projects on the same Docker Engine. For project-managed networks/volumes without a fixed `name:` on the resource, container, network, and named volume names are typically namespaced by project.

However, `-p` **does not isolate host ports or CPU/RAM/disk**; two projects both publishing `127.0.0.1:8094` will still collide. Also check `container_name`, `external: true`, and fixed `name:` set by the author, as they can unintentionally create shared resources.

## 5. Lab Design: Dev, CI, and Simulated Staging From One Base

Full structure:

```text
multi-env-lab/
├── compose.yaml
├── overlays/
│   ├── dev.yaml
│   ├── ci.yaml
│   └── stage.yaml
├── env/
│   ├── dev.interp.env
│   ├── ci.interp.env
│   ├── stage.interp.env
│   └── toolbox.container.env
└── site/
    └── index.html
```

Three modes:

1. **Dev:** Nginx publishes HTTP on host loopback, with an optional one-off debug inspector.
2. **CI:** does not publish HTTP ports; smoke test runs **inside the Docker network**, returning an exit code to the pipeline.
3. **Simulated staging:** uses a different loopback port and a different project to observe independent Redis data.

`compose.yaml` keeps shared services/networks/volumes/healthchecks. Overrides contain only the required differences. The `*.interp.env` files hold only **non-sensitive** parameters for Compose CLI; `toolbox.container.env` is dedicated to inspector's container environment.

### 5.1. HTML page

Contents of `site/index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Compose multi environment</title>
</head>
<body>
  <h1>MULTI_ENV_OK</h1>
  <p>Mot source, nhieu cau hinh Compose.</p>
</body>
</html>
```

The HTML page uses a read-only bind mount in the lab for simplicity. In production, static assets should be packaged into a versioned image rather than relying on a source directory on the Docker host.

### 5.2. Interpolation input files

`env/dev.interp.env`:

```dotenv
APP_ENV=development
WEB_PORT=8094
WEB_IMAGE=nginx:stable-alpine
```

`env/ci.interp.env`:

```dotenv
APP_ENV=ci
WEB_IMAGE=nginx:stable-alpine
```

`env/stage.interp.env`:

```dotenv
APP_ENV=staging
WEB_PORT=8095
WEB_IMAGE=nginx:stable-alpine
```

The CI file omits `WEB_PORT` because the CI override does not require a host port. These files contain only environment labels, image, and port for the lab; do not put database passwords, SSH private keys, API tokens, or registry credentials here.

`env/toolbox.container.env`:

```dotenv
TOOLBOX_LABEL=from-service-env-file
APP_ENV=from-service-env-file
```

We intentionally have two `APP_ENV` sources for `inspector` to observe that **service `environment` overrides `env_file` on duplicate keys**, rather than Compose picking a file arbitrarily.

## 6. `compose.yaml` — Shared Topology

Place the following file **directly at the `multi-env-lab` root directory**:

```yaml
name: multi-env-lab

services:
  web:
    image: ${WEB_IMAGE:-nginx:stable-alpine}
    environment:
      APP_ENV: ${APP_ENV:-local}
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - frontend_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend_net

  inspector:
    image: redis:7-alpine
    profiles: ["debug"]
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    env_file:
      - ./env/toolbox.container.env
    environment:
      APP_ENV: ${APP_ENV:-local}
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - backend_net

  smoke:
    image: alpine:3.20
    profiles: ["test"]
    environment:
      WEB_URL: http://web:80
      TARGET_ENV: ${APP_ENV:-local}
    depends_on:
      web:
        condition: service_healthy
    command:
      - /bin/sh
      - -ec
      - |
        wget -q -O /dev/null "$${WEB_URL}"
        echo "SMOKE_PASS target_env=$${TARGET_ENV}"
    networks:
      - frontend_net

volumes:
  redis_data:

networks:
  frontend_net:
  backend_net:
    internal: true
```

Explanation:

| Component | Role in the lesson |
|---|---|
| `web` | Default service, Nginx serving HTML from bind mount; **no `ports` in base**. |
| `cache` | Redis using AOF and a named volume; has a healthcheck, does not publish port 6379. |
| `inspector` | Optional `redis-cli` client via profile `debug`, attached only to the backend network. |
| `smoke` | Optional one-off Alpine test via profile `test`, calling `web:80`. |
| `APP_ENV: ${APP_ENV:-local}` | Value interpolated by Compose CLI and passed to web/inspector. |
| `env_file: ./env/toolbox.container.env` | Only provides runtime variables to inspector; does not control host ports or profiles. |
| `frontend_net` | Allows web and smoke to communicate by service name. |
| `backend_net.internal: true` | Restricts outbound external network access for the backend group per the Docker network driver; **does not replace authentication**. |
| `redis_data:/data` | Redis data persisted across normal recreate/down, scoped by project. |

**No database password in the lab:** Redis does not publish a port and is used in an isolated practice environment. In a real system, authentication, authorization, appropriate TLS/networking, secrets, and backups are required. Do not treat `internal: true` as absolute protection.

**Note about Nginx:** It does not automatically read `APP_ENV` to alter HTML. Checking `printenv APP_ENV` proves Compose passes variables properly; it does not prove an application automatically understands or acts on the environment name.

## 7. Small Overrides, Each With a Clear Responsibility

### 7.1. `overlays/dev.yaml`

```yaml
services:
  web:
    ports:
      - "127.0.0.1:${WEB_PORT:?WEB_PORT_is_required}:80"
    environment:
      RELEASE_CHANNEL: dev

  inspector:
    environment:
      TOOLBOX_MODE: interactive
```

The dev override only adds:

- Host port on the Docker host's **loopback**.
- `RELEASE_CHANNEL=dev` variable for web.
- `TOOLBOX_MODE=interactive` variable for inspector (takes effect only when inspector is run).

It **does not** automatically enable the debug profile. `inspector` remains behind `profiles: ["debug"]` from the base.

### 7.2. `overlays/ci.yaml`

```yaml
services:
  web:
    environment:
      RELEASE_CHANNEL: ci

  smoke:
    environment:
      SMOKE_KIND: integration
```

There is no `ports` here, so web does not publish a host port. Smoke makes HTTP calls to `http://web:80` on `frontend_net`; CI does not need to access web from outside the Docker host just to run tests.

### 7.3. `overlays/stage.yaml`

```yaml
services:
  web:
    ports:
      - "127.0.0.1:${WEB_PORT:?WEB_PORT_is_required}:80"
    environment:
      RELEASE_CHANNEL: stage
```

This file serves **simulated** staging on the same Engine, host port `8095`, and a separate project. It is **not** a complete production configuration: it still uses a host source bind mount and a mutable Nginx tag.

### 7.4. Expected output table

| Factor | Dev | CI | Simulated stage |
|---|---|---|---|
| Override file | `overlays/dev.yaml` | `overlays/ci.yaml` | `overlays/stage.yaml` |
| CLI input file | `env/dev.interp.env` | `env/ci.interp.env` | `env/stage.interp.env` |
| Project name | `demo-dev` | `demo-ci` or unique job ID | `demo-stage` |
| `APP_ENV` in web | `development` | `ci` | `staging` |
| `RELEASE_CHANNEL` | `dev` | `ci` | `stage` |
| Web host port | `127.0.0.1:8094` | **Not published** | `127.0.0.1:8095` |
| Core services | `web`, `cache` | `web`, `cache` | `web`, `cache` |
| Optional tools | `debug` when needed | `test` for one-off smoke | As needed, not enabled by default |
| Redis named volume | Belongs to `demo-dev` project | Belongs to CI project | Belongs to `demo-stage` project |

The environment columns represent expected results only **when the shell has no higher-precedence variables of the same name**. Final proof comes from `docker compose config` and the runtime containers.

## 8. Dev Workflow: Merging Files, Interpolating, Running, and Verifying

Commands from here assume the terminal is in **`multi-env-lab`**. If the shell still has `APP_ENV`, `WEB_PORT`, `WEB_IMAGE`, or `COMPOSE_PROFILES` from another lesson, clear or adjust them intentionally; a shell variable can make results differ from the `--env-file`.

### 8.1. Inspect effective configuration before starting

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  config --quiet

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  config
```

Points to check:

1. `web.ports` has host IP `127.0.0.1` and port 8094 mapping.
2. `web.environment.APP_ENV` is `development`, `RELEASE_CHANNEL` is `dev`.
3. `web.volumes` has source corresponding to `multi-env-lab/site`, **not** `overlays/site`.
4. `cache` has no `ports` and has healthcheck/volume.
5. `inspector` has profile `debug`, `smoke` has profile `test`.
6. `inspector.env_file` is resolved relative to the base Compose root.

`config --quiet` only checks that the configuration can be parsed/interpolated; it **does not** prove the image is pulled, the source mount has permissions, the container is healthy, or a browser can reach it. In real projects, `config` can expose interpolated environment variables, so do not casually post its output to CI logs.

### 8.2. Start dev and check ports

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  up -d

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  ps --all

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  port web 80
```

On a fresh project, only `web` and `cache` are started. `docker compose port web 80` should show the mapping on the host loopback. If the Engine is remote via a Docker context, `127.0.0.1` in the mapping is the **Docker host**, not necessarily the laptop running the CLI.

Verify web from the Docker host:

```bash
curl http://127.0.0.1:8094/
```

Response contains:

```text
MULTI_ENV_OK
```

Confirm the environment passed to the container:

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  exec web printenv APP_ENV

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  exec web printenv RELEASE_CHANNEL
```

Expected results respectively: `development` and `dev`. These are non-sensitive variables; **do not use `printenv` to dump all container secrets**.

### 8.3. Debug tool needed only for a one-off run

Run a command from a temporary inspector container:

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  --profile debug run --rm inspector redis-cli -h cache PING
```

Expected result: `PONG`. Redis does not need to publish port 6379 on the host because `inspector` is on the same `backend_net`.

Check the difference between `env_file` and `environment`:

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  --profile debug run --rm inspector printenv TOOLBOX_LABEL

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  --profile debug run --rm inspector printenv APP_ENV
```

Expected output:

- `TOOLBOX_LABEL` is `from-service-env-file`: loaded from inspector's `env/toolbox.container.env` file.
- `APP_ENV` is `development`: `environment` in the base uses the CLI-interpolated value and overrides the duplicate key from the service `env_file`.

`run --rm` does not leave the debug container running after the command finishes. If you choose `--profile debug up -d`, the tool can keep running; **omitting the profile in a later command does not automatically stop existing containers**.

## 9. CI Workflow: Test Inside the Network, Without Opening Host Ports

Use a separate override and variable file:

```bash
docker compose --env-file ./env/ci.interp.env \
  -p demo-ci -f compose.yaml -f overlays/ci.yaml \
  config --quiet

docker compose --env-file ./env/ci.interp.env \
  -p demo-ci -f compose.yaml -f overlays/ci.yaml \
  up -d

docker compose --env-file ./env/ci.interp.env \
  -p demo-ci -f compose.yaml -f overlays/ci.yaml \
  ps --all
```

`demo-ci` has its own network/volume/containers; it does not automatically share `demo-dev`'s Redis data. No web host port is published by this CI model.

### 9.1. Run the one-shot smoke test

```bash
docker compose --env-file ./env/ci.interp.env \
  -p demo-ci -f compose.yaml -f overlays/ci.yaml \
  --profile test run --rm smoke
```

Smoke runs `wget` from a container on `frontend_net` to `web:80`. If web is ready and the HTTP page returns successfully, the command prints:

```text
SMOKE_PASS target_env=ci
```

and exits with code 0. If `wget` fails, shell `-e` makes the test exit non-zero. **CI must check the exit code**, not just see that `up -d` finished or that the container is `running`.

The smoke container with `--rm` is removed after one execution, while `web` and `cache` stay running. A real system should have deeper integration tests covering APIs, databases, migrations, authorization, and bounded timeouts; checking an Nginx page is just a short test illustrating the principle.

### 9.2. Why not use localhost inside smoke?

`localhost` inside the smoke container is **the smoke container itself**. It is not Nginx, and not the Docker host. Using `http://web:80` is right because both containers share `frontend_net` and Docker DNS resolves the `web` service. Host port 8094 is only for access from the Docker host in dev mode, not for service-to-service communication.

### 9.3. Do not equate targeting one service with enabling the entire profile

`docker compose run --rm smoke` can run a service belonging to the `test` profile when **the service is targeted directly**, even without enabling the profile for the whole project. However, for readable and consistent pipelines, use `--profile test run --rm smoke`.

Do not use `--profile test up -d` as a way to judge pass/fail for a test job: a one-shot service might exit with 0, whereas the exit code of `up -d` is not the business assertion you want from the job.

## 10. Simulated Staging: Different Project, Different Port, Different Data

Start up:

```bash
docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  config --quiet

docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  up -d

docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  ps --all
```

Check on the Docker host:

```bash
curl http://127.0.0.1:8095/
```

Inspect stage web's environment:

```bash
docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  exec web printenv APP_ENV

docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  exec web printenv RELEASE_CHANNEL
```

Expected values are `staging` and `stage` if no shell variables override them. Both web instances can run in parallel on `127.0.0.1:8094` and `127.0.0.1:8095` on the same Engine when the ports are free.

### 10.1. Verify volume isolation with harmless data

Write a key to dev Redis:

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  exec cache redis-cli SET lesson:env dev-only
```

Read from stage Redis:

```bash
docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  exec cache redis-cli GET lesson:env
```

In two fresh, independent projects, stage returns `(nil)` because the key exists only in dev's volume. If stage was used previously and already holds an old key, inspect the actual project and volume rather than deleting data to "force" a result.

**Project name does not change service names in internal communication:** both dev and stage still use service DNS `cache` and `web` inside each project's network, but those networks are distinct.

## 11. Verifying Config and Runtime With the Same Parameter Set

A very common cause of "works in dev, fails in CI" is **inspecting config with flag set A while running up/down with flag set B**.

Parameter set to keep consistent:

```text
--env-file <interpolation env file>
-p <project name>
-f <base file> -f <environment-specific override>
--profile <name>  # only when optional services are needed
<operation>       # config, up, run, logs, ps, exec, down ...
```

### 11.1. Config audit

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  config --quiet

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  config

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  config --profiles
```

- `config --quiet` checks whether YAML/merge/interpolation is valid.
- `config` shows images, host ports, environments, volume sources, and the service model after merge. **Print in full only if there are no secrets.**
- `config --profiles` displays **defined profile names**, not whether profiled containers are currently running.

### 11.2. Audit actual containers/ports

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  ps --all

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  port web 80
```

`ps --all` reflects runtime state, helping detect if `inspector` from a previous run is still present. `port web 80` reflects the current host mapping. If the Docker Engine is remote, check `docker context show` and which host is publishing the port — connecting to the laptop's localhost is not always right.

### 11.3. Changing YAML/env requires recreate when needed

If you change `WEB_PORT` from 8094 to 8104 or edit a service's environment, `docker compose restart web` **does not guarantee updating ports or environment in an already-created container**. Run `docker compose up -d` with the same files/variables/project so Compose reconciles changes and recreates containers when needed, then verify with `port`, `ps`, and `exec printenv`.

If you want to observe differences without experimenting on a system with real data, use two separate lab projects such as `demo-dev` and `demo-stage`.

## 12. CI Pipeline Pattern With Unique Project and Teardown

In CI, try to create a wrapper that preserves the parameter set. The **illustrative Bash script** below assumes CI provides `CI_JOB_ID` already normalized to lowercase letters, digits, and hyphens:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI_JOB_ID_is_required}"
PROJECT="ci-${CI_JOB_ID}"

compose() {
  docker compose \
    --env-file ./env/ci.interp.env \
    -p "$PROJECT" \
    -f compose.yaml -f overlays/ci.yaml \
    "$@"
}

cleanup() {
  result=$?
  compose --profile test ps --all || true
  compose --profile test logs --no-color --tail=100 web cache smoke || true
  compose --profile test down || true
  exit "$result"
}
trap cleanup EXIT

compose config --quiet
compose up -d
compose --profile test run --rm smoke

echo "Integration smoke passed for project: $PROJECT"
```

Key points:

1. `compose()` pins the interpolation file, Compose files, and project, preventing `down` from cleaning up a different project than `up`.
2. A per-CI-job `PROJECT` reduces container/network/volume collisions. The job ID must be normalized according to Compose project name rules, not arbitrary unchecked input.
3. `smoke` runs with a clear exit code; when the test fails, `set -e` stops the script from continuing as if it passed.
4. `trap cleanup EXIT` captures state/logs and performs teardown even when a step fails; `result=$?` preserves the job result. If the runner is forcibly killed, the trap may not execute — additional runner/infrastructure lifecycle cleanup is needed.
5. `down` by default **keeps the Redis named volume**. Pure CI tests can intentionally delete volumes belonging to **that exact job** once sure no data needs to be kept, but do not use `down --volumes` indiscriminately in shared environments.

If multiple CI jobs share a Docker Engine, they can still compete for CPU/RAM/disk and external resources despite separate project names. The CI override avoids publishing the web host port to reduce collisions, but that does not replace runner resource limits or isolation/security policies.

## 13. Secrets, Images, Networks, and Storage: Differences Beyond `APP_ENV`

### 13.1. Secrets are not regular variable files

`--env-file` is for Compose CLI interpolation and can show values in `docker compose config` or metadata. Service-level `env_file` supplies environment variables to the container, but **also does not encrypt passwords** and can leak via introspection/logs if uncontrolled.

For real environments:

- Use a CI secret store or appropriate secret manager with per-environment access control.
- Grant secrets only to the services that need them; do not put passwords into `Dockerfile`, image layers, Git, or public `config` output.
- Do not use production passwords in dev/CI just because the Compose source is the same.
- When using file-backed `secrets:`, protect the host source file, path, and read permissions; local Compose does not turn arbitrary files into an encrypted vault.
- Once a secret has been leaked into Git/logs, revoke/rotate it and run incident response, rather than merely adding `.gitignore`.

### 13.2. Images and builds accurate per environment

The lab uses `nginx:stable-alpine` for convenience. For real staging/production:

- Build the application image in a trusted pipeline, run tests, then publish by commit/digest.
- Choose the tested artifact to deploy; avoid `latest` or mutable tags as the sole guarantee.
- Distinguish `docker compose build`, `pull`, `up --no-build`, and `push`. If a service defines both `build` and `image`, verify the pull/build policy of your Compose CLI version.
- During rollout, maintain schema/job payload compatibility between old and new versions.

**Different `WEB_IMAGE` values alone do not prove two environments are running the right artifact**; inspect the image ID/digest, config, logs, and test the exact image.

### 13.3. Networks and publishing ports

`cache` sits only on `backend_net` and does not publish host port 6379. `inspector` on the same backend can reach `cache:6379`. `web` and `smoke` share `frontend_net`, so `smoke` calls `web:80`.

`backend_net.internal: true` is a network isolation layer, **not a firewall replacing authentication**, and does not prevent containers on the same network from calling one another. Debug/Admin UIs should not publish ports by default, mount the Docker socket, or enable `privileged` just to make diagnostics easier.

If real staging uses a reverse proxy/TLS, design ingress explicitly instead of exposing debug tools or databases directly to the LAN/Internet because an override file accidentally added `ports`.

### 13.4. Persistent data and lifecycle predictability

`redis_data` for dev and stage are two project-scoped volumes by default. Changing override files or environment variables **does not automatically migrate data** from one environment to another.

`docker compose down` by default stops/removes containers/networks but **keeps named volumes**. `down --volumes` can delete data, so do not use it to "reset env" when source/config is wrong.

If a real application uses a PostgreSQL database, changing initialization variables or password files does not automatically migrate an existing cluster/schema; separate migration and rotation procedures are needed.

## 14. When Overrides Become Too Complex

Overrides work well when environments share a stable topology. But if the production file has to remove numerous bind mounts, host ports, or debug tools added by the base, the chosen common baseline may be wrong.

Warning signs:

- The base carries many dev-only configurations, forcing production to make complex edits/removals.
- Multiple `-f` files are layered in a hard-to-explain order or collide on `ports`/`volumes`.
- Core services depend on tools placed behind an optional profile; disabling the profile makes the model invalid.
- Interpolation variables switch too many logic branches, making pre-launch checks difficult.
- CI needs to build/test artifacts while production needs rolling deployments/HA/multi-node capabilities that local Compose does not provide as a full orchestrator.

How to handle it:

1. Put **only truly shared** fields in the base that are safe to run by default.
2. Use small, purpose-named overrides (dev, CI, stage) and review `config` output.
3. Use profiles for **optional tools/jobs**, without turning the entire dev/prod setup into a profile maze.
4. If sub-models need to be reused via `include`/`extends`, verify path rules and CLI support; **`include` is not simply equivalent to adding another `-f`**.
5. If two stacks have completely different lifecycles/data scopes, split them into separate projects or deployment pipelines rather than forcing everything into one file at all costs.

## 15. Troubleshooting Table

| Symptom | Possible cause | How to verify/fix |
|---|---|---|
| Dev opens port 9000 instead of 8094 | Shell variable `WEB_PORT` overrides the env file. | Check CLI sources and `config`/`port` output. |
| CI reports missing `WEB_PORT` | Accidentally loaded `overlays/dev.yaml` or `stage.yaml` instead of `ci.yaml`. | Check full `-f` order, invoked command, and `config`. |
| CI unexpectedly publishes HTTP | Base contains `ports` or an override appends mappings. | Audit the merged model, not just the CI file alone. |
| `./site` mistakenly resolved relative to `overlays` | Misunderstanding path base with multiple `-f`. | Check the first file and host paths in `config`. |
| `--env-file` not found | Invoked CLI from another working directory. | Run from the project root or pass the proper CLI path argument. |
| Inspector has `APP_ENV` different from service `env_file` | `environment.APP_ENV` overrides the key from `env_file`. | Check both sources and `exec printenv APP_ENV`. |
| Inspector starts automatically on `up -d` | `COMPOSE_PROFILES=debug` is set or it was started in a previous run. | Check shell/`.env`, `ps --all`, and executed commands. |
| Removing profile leaves inspector running | Profiles do not act as a command to remove old containers. | Intentionally stop/remove the service or `down` the right project. |
| Smoke calls localhost and cannot reach web | `localhost` inside smoke is not the Docker host/web. | Use `web:80` on the network. |
| Smoke runs without printing `SMOKE_PASS` | Web is not healthy, network/URL is wrong, or test command failed. | Check `logs smoke web`, healthcheck, and exit code. |
| Dev and stage share Redis keys | Shared `-p` or a volume with a fixed `name`/`external`. | Inspect actual project/volume; avoid deleting data immediately. |
| Dev and stage port collision | `-p` does not namespace host ports. | Use different ports or test only inside the Docker network. |
| Changing env leaves container with old values | Not recreated; `restart` does not update HostConfig/env. | Run `up -d` with the proper flag set, then `exec printenv`. |
| Local and CI use unexpected images | Shell/CI sets a different `WEB_IMAGE` or uses a mutable tag. | Check `config`, image ID/digest, and pin release artifacts. |
| Password printed in logs | Using interpolation variables for secrets or dumping `config` publicly. | Use a secret store, rotate leaked credentials, and restrict logs. |
| Cleanup targets wrong project | Forgot `-p`/`--env-file`/`-f` or wrong Docker context. | Use a wrapper keeping consistent flags; run `ps --all` before cleanup. |

### Ordered debugging workflow

1. Check `docker context show`, working directory, and project name.
2. Note the exact **base file, override, and `-f` order** being used.
3. Check **variable sources** from shell, `--env-file`, `.env`; distinguish service `env_file`.
4. Check **active profiles** from CLI/`COMPOSE_PROFILES` and directly targeted services.
5. Run `config --quiet`, and inspect `config` if safe.
6. Run `ps --all`, `port`, `logs`, and check healthchecks and actual mount files.
7. Once the issue is identified, fix **one configuration group at a time**; run `up -d` to apply and verify again.
8. Clean up the right project while protecting named volumes and credentials.

## 16. Exercises and Self-Check Questions

**Exercise 1 — Four mechanisms.** Distinguish `-f`, `--env-file`, `--profile`, and `-p`. Why does `APP_ENV=stage` not automatically create an independent staging project?

**Exercise 2 — Base and override.** Why does the lab base omit `ports` on web? If the base publishes 8080 and the CI override does not mention `ports`, does that port automatically disappear?

**Exercise 3 — Interpolation before merge.** Can `environment.WEB_PORT` inside a service serve as the interpolation source for `${WEB_PORT}` to choose a host port? If not, where should the value be placed?

**Exercise 4 — CLI vs. service variables.** How does `--env-file ./env/dev.interp.env` differ from `env_file: ./env/toolbox.container.env`? What happens if `COMPOSE_PROFILES=debug` is placed in a service `env_file`?

**Exercise 5 — Shell environment.** The shell has `WEB_PORT=9000` while `dev.interp.env` has 8094. Which port may be used, and how do you verify instead of guessing?

**Exercise 6 — Paths.** In `-f compose.yaml -f overlays/dev.yaml`, where does `./site` point? If the file order is reversed, what else besides paths can change?

**Exercise 7 — Profiles.** In the lab, which services run by default and which run only when `debug`/`test` is active? If you target `inspector` directly, do all other services sharing the `debug` profile start automatically?

**Exercise 8 — Inspector.** Run `run --rm inspector redis-cli -h cache PING`. Why is there no need to publish Redis port 6379? How does `run --rm` handle the tool's lifecycle?

**Exercise 9 — Service `env_file` precedence.** Why does inspector receive `APP_ENV=development` instead of `from-service-env-file`? Which source does `TOOLBOX_LABEL` come from?

**Exercise 10 — CI smoke.** Why does CI not publish the web port while smoke can still call `http://web:80`? Why not use `localhost:8094` from the smoke container?

**Exercise 11 — Test exit code.** Compare `--profile test up -d` with `--profile test run --rm smoke`. Which approach is better suited for CI to decide pass/fail of a finite job?

**Exercise 12 — Dev and stage in parallel.** Run `-p demo-dev` and `-p demo-stage`. Which resources are namespaced by project? Are host ports and CPU/RAM automatically isolated?

**Exercise 13 — Redis data.** Write `lesson:env=dev-only` in dev and read it from stage. What is the expected result? When can two projects still share a volume?

**Exercise 14 — Restart is not enough.** You change `WEB_PORT` and only run `docker compose restart web`. Why might the container port/env not change? What actions and verifications are needed?

**Exercise 15 — Secrets.** A team stores a production password in `env/stage.interp.env` and uploads `docker compose config` output as a CI artifact. Identify the risks and propose a safer way to provision credentials.

**Exercise 16 — Debug tools.** Why is the `debug` profile not a firewall? If a tool has a Docker socket mount or publishes a remote debugger port to the host, what risks arise?

**Exercise 17 — Parallel CI.** Two jobs use different `-p` values on the same Engine. Why do they still need CPU/RAM limits, distinct host ports, and reliable cleanup?

**Exercise 18 — Production design.** When dev uses bind mounts and staging/prod require immutable images, TLS, secrets, database migrations, and HA, why is merely changing `APP_ENV` and a small override insufficient?

### Clean up the lab

In the `multi-env-lab` directory, use **the exact project name, input file, and `-f` set** for each environment:

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  --profile debug down

docker compose --env-file ./env/ci.interp.env \
  -p demo-ci -f compose.yaml -f overlays/ci.yaml \
  --profile test down

docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  down
```

`down` by default stops/removes project containers and networks while **preserving the `redis_data` named volume**. Do not use `--volumes` merely to switch override files, stop inspector, or reset environment variables. If you genuinely need to delete test data, identify the right project and ensure the data is no longer needed before acting.

## 17. Key Takeaways

- **Overrides change the model; CLI variables provide interpolation values; profiles select services; `-p` separates project scope.** Do not force one mechanism to do another's job.
- **Keep `-f` order consistent and understand relative paths:** most source paths resolve from the first file as base, and variables are interpolated **per file before merge**.
- **CLI `--env-file` differs from service `env_file`:** the shell can override variables in CLI files, while service `environment` can override keys in service `env_file`.
- **Profiles are neither a firewall nor independent environments.** Debug/test tools are enabled intentionally, must not publish sensitive ports, and must be stopped/removed when finished.
- **CI should run tests inside the Docker network when possible**, use a per-job project, capture the smoke test exit code, and clean up even on failure.
- **Inspect both the post-merge model and live containers** using `docker compose config`, `ps`, `port`, `logs`, healthchecks, and functional checks.
- **Secrets, images, and data need separate lifecycles:** do not put credentials into unprotected interpolation files, do not use mutable tags to prove a release, and do not delete named volumes to fix configuration.
