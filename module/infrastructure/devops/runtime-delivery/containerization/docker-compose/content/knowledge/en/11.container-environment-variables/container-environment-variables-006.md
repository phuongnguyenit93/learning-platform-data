# Distinguishing Build-Time Configuration from Container Runtime Configuration

## 1. One Application, Two Configuration Times

In Docker Compose, **building an image** and **running a container** are two distinct stages. Both stages can use variable names like `APP_ENV`, `VERSION`, or `API_URL`, yet changing a value at one stage **does not automatically** affect the other stage.

Imagine you are developing a web application and want to change two parameters:

- `BUILD_FLAVOR=blue`: determines the contents of a file **written into the image during build**.
- `APP_ENV=development`: determines the message read by the application **when the container starts**.

If you only change `APP_ENV` in `compose.yaml` and run `docker compose up -d`, Compose can **recreate the container** with the new variable **without rebuilding the image**. Conversely, if you change `BUILD_FLAVOR` used by a Dockerfile `RUN` instruction, you must **build a new image** first; merely restarting the old container will not alter files already baked into the image.

This is the subject of the lesson **"Distinguishing Build-Time Configuration from Container Runtime Configuration"** in the **Container Environment Variables** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Mastering this skill helps build reproducible development stacks, integration testing stacks, and single-host deployments while avoiding leaked secrets, misconfigured dependencies, or accidental impact on volume data.

After this lesson, you will be able to:

1. Distinguish `ARG` and `ENV` in a Dockerfile, and `build.args` versus `environment`/`env_file` in Compose.
2. Explain **which variables exist at build time**, which reside in **image metadata**, and which are passed into **container runtime**.
3. Predict when a configuration change requires `docker compose build`, `docker compose up`, or both; understand why `restart` is insufficient.
4. Verify values using `docker compose config`, `docker image inspect`, `docker compose exec`, and application output.
5. Choose safer ways to supply variables/secrets for dev, CI, and deployment environments.

> **Scope:** Examples use Docker Compose V2, a single Docker Engine, and a dedicated lab project. Do not run commands that delete volumes or replace images on stacks with real data without backup and rollback plans.

## 2. Map of Build and Run Stages

```mermaid
flowchart TD
    A["Source code + Dockerfile"] --> B["docker compose build"]
    C["Compose build.args<br/>and Dockerfile ARG"] --> B
    B --> D["Image: layers + metadata<br/>Default Dockerfile ENV"]
    D --> E["docker compose up"]
    F["Compose environment / env_file<br/>and runtime configuration"] --> E
    E --> G["Running container"]
    G --> H["Application reads runtime vars,<br/>accesses network and volumes"]
    I["Build secrets"] -.->|"Available only during authorized build"| B
    J["Runtime secrets"] -.->|"Mounted/supplied at runtime"| G
```

**Points that must not be conflated:**

- `build.args` configures **image building**; it does not automatically create environment variables inside the container.
- A service's `environment` and `env_file` mainly supply variables **when creating the container**; they do not automatically pass variables into Dockerfile `RUN` commands.
- `ENV` in a Dockerfile can affect both **subsequent build steps** and **the default environment of containers created from the image**.
- `docker compose config` displays the **interpolated Compose model**, which does not prove the image was built or which values the application used.
- Modifying `.env`/`--env-file` **does not automatically alter** running containers; you must reapply configuration with the appropriate command.

## 3. Comparison Table of Configuration Mechanisms

| Mechanism | Where Defined? | Primary Effect | Available in Container Runtime? |
| --- | --- | --- | --- |
| `ARG NAME=default` | Dockerfile | Declares a **build argument** used by the Dockerfile within its valid scope | **Not automatically** |
| `build.args` | `services.<name>.build.args` in Compose | Passes values to `ARG` at build time | **Not automatically** |
| `ENV NAME=value` | Dockerfile | Sets a variable for later build steps and **defaults** inside the image | **Yes**, unless overridden |
| `environment` | `services.<name>.environment` | Supplies or overrides variables when creating containers | **Yes** |
| `env_file` | `services.<name>.env_file` | Reads files to pass variables into the container | **Yes**, per file contents and override rules |
| `--env-file` | **Compose CLI** option | Supplies data to **interpolate Compose config** | **Not automatically**; must be wired into the service |
| `.env` loaded by Compose | Variable file for Compose CLI | Source for interpolating `${VAR}` expressions | **Not automatically** |
| `docker compose run -e` | When running a one-off container | Overrides/supplies variables for that execution | **Yes**, for the one-off container |
| Build secret | `build.secrets` + Dockerfile `RUN --mount=type=secret` | Provides sensitive data during the specified build step | **No**, unless accidentally written into a layer/artifact |
| Runtime secret | `services.<name>.secrets` | Supplies secrets to the application at runtime, typically via files | Readable from mounted file; **not an env variable by default** |

From this table follows a practical rule: **if a value determines image contents, manage it in the build process; if a value depends on the runtime environment, pass it when creating the container**. Never put passwords/tokens into build args or images just for configuration convenience.

## 4. `ARG` in Dockerfile and `build.args` in Compose

### 4.1. What Does `ARG` Mean?

Simple Dockerfile:

```dockerfile
FROM alpine:3.20

ARG BUILD_FLAVOR=local
RUN printf 'flavor=%s\n' "$BUILD_FLAVOR" > /build-info.txt

CMD ["cat", "/build-info.txt"]
```

During the `RUN` step, the shell uses `BUILD_FLAVOR` to create `/build-info.txt`. The default value is `local`; the builder can override it:

```bash
docker build --build-arg BUILD_FLAVOR=ci -t arg-demo:ci .
```

When creating a container from that image, `/build-info.txt` contains `flavor=ci`. Yet `BUILD_FLAVOR` **does not automatically exist as a runtime variable** merely because the Dockerfile declared `ARG`.

`ARG` is a **build-process input**. Its effect can be written into files or influence layers, labels, artifact contents, and package selection. Thus, saying "`ARG` does not exist at runtime" **does not mean** "`ARG` values leave no trace inside the image."

### 4.2. Compose Passes `build.args` to the Dockerfile

```yaml
services:
  tool:
    build:
      context: .
      args:
        BUILD_FLAVOR: ci
    image: arg-demo:ci
```

Compose passes `BUILD_FLAVOR=ci` to the Dockerfile when building. If you change:

```diff
     args:
-      BUILD_FLAVOR: ci
+      BUILD_FLAVOR: release
```

then the **build source configuration has changed**, while the existing image does not change automatically. You must rebuild (e.g., `docker compose build tool` or `docker compose up -d --build tool` when appropriate), then use `up` to run a container from the new image.

### 4.3. Scope of `ARG` and Multi-Stage Builds

An `ARG` declared **before `FROM`** can be used to construct the `FROM` image reference. To use that value in a `RUN` command inside a stage, you usually must redeclare `ARG` inside that stage:

```dockerfile
ARG BASE_TAG=3.20
FROM alpine:$BASE_TAG

ARG BASE_TAG
RUN printf 'base=%s\n' "$BASE_TAG" > /base-tag.txt
```

Furthermore, `ARG` is scoped per stage; do not assume every independent stage in a multi-stage build automatically inherits all variables. When a value is needed across multiple stages, declare and consume it explicitly in each corresponding stage.

### 4.4. `ARG` Is Not a Place for Secrets

Build args can leave traces in image history, metadata, build provenance, cache, or build logs. **Do not** pass real database passwords, registry tokens, API keys, or private keys via `ARG` or `--build-arg`. Section 10 introduces more suitable BuildKit secrets.

## 5. `ENV` in Dockerfile: Defaults That Outlive `ARG`

Example:

```dockerfile
FROM alpine:3.20

ENV APP_ENV=from-image
RUN printf 'build-sees=%s\n' "$APP_ENV" > /build-default.txt

CMD ["sh", "-c", "printf 'runtime=%s\n' \"$APP_ENV\""]
```

At the `RUN` step, `APP_ENV` already exists, so `/build-default.txt` contains `build-sees=from-image`. When the container starts **without a runtime override**, the process also sees `APP_ENV=from-image`.

If Compose declares:

```yaml
services:
  app:
    image: app-with-default-env:local
    environment:
      APP_ENV: production
```

then the application inside the container receives `APP_ENV=production`. **The default stored inside the image does not disappear from the image**, but runtime overrides it.

### What If You Really Want to Turn an `ARG` into an `ENV`?

You must ask for it explicitly:

```dockerfile
FROM alpine:3.20

ARG BUILD_FLAVOR=local
ENV BAKED_BUILD_FLAVOR=$BUILD_FLAVOR
```

Now `BAKED_BUILD_FLAVOR` becomes environment metadata **in the image**, visible inside containers and via `docker image inspect`. This pattern can be useful for **non-sensitive metadata** like build labels or default settings, but is unsuitable for embedding secrets.

**Quick comparison:**

- `ARG`: supplies values strictly for the build phase within its scope; not automatically persisted in the image's environment.
- `ENV`: attached as a default to the image and persists at container runtime unless overridden at runtime.
- `ARG` used in `RUN` to create an artifact: the **artifact** remains inside the image even though the `ARG` variable is not passed to runtime.

## 6. `environment` and `env_file`: Configuration When Creating Containers

### 6.1. Service `environment`

```yaml
services:
  api:
    image: example/api:1.0  # Illustrative only; not the lab image
    environment:
      APP_ENV: development
      LOG_LEVEL: debug
      FEATURE_LABEL: ""
```

`environment` creates/overrides variables received by the process inside the container. Here `FEATURE_LABEL` is **set to an empty string**; it differs from leaving the variable undeclared. Values like `"false"`, `"3"`, or `""` are **strings** in the container environment; the application must parse them into the appropriate data types.

### 6.2. Service `env_file`

`runtime.env` file:

```dotenv
APP_ENV=from-service-file
LOG_LEVEL=info
RUNTIME_LABEL=from-file
```

Compose:

```yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - runtime.env
    environment:
      APP_ENV: from-compose
```

The container receives `APP_ENV=from-compose` because **`environment` overrides `env_file`**, even when the value in `environment` is an empty string. `LOG_LEVEL=info` and `RUNTIME_LABEL=from-file` are still passed into the container from `runtime.env`.

### 6.3. Source Order in Typical Examples

When one variable name appears in multiple places:

1. A variable explicitly set for a one-off container via `docker compose run -e NAME=value` can override runtime config for that execution.
2. Service `environment` overrides service `env_file`.
3. Service `env_file` overrides default `ENV` baked into the image.
4. Dockerfile `ENV` is the default when no stronger runtime source exists.

**Note:** Values in `environment` or `env_file` can themselves be **interpolated earlier from the shell/`.env`/`--env-file`**. Therefore, to determine the final source, distinguish **interpolation rules** from **container variable-passing rules**; do not treat the list above as covering every case of inherited variables in one-off runs.

### 6.4. Runtime Environment Does Not Modify Built Layers

Suppose the Dockerfile ran:

```dockerfile
ARG PUBLIC_LABEL=blue
RUN printf '%s\n' "$PUBLIC_LABEL" > /srv/site/index.html
```

Adding `environment: {PUBLIC_LABEL: green}` in Compose **does not** automatically rewrite `/srv/site/index.html` inside the image. If the application reads `PUBLIC_LABEL` dynamically when handling requests, it **can** change runtime behavior; however, a file generated during `RUN` is a build artifact and retains its old contents until rebuilt.

Conversely, variables used at runtime do not have to exist in the Dockerfile. You can supply variables like `DATABASE_HOST=database`, `LOG_LEVEL=info`, or `HTTP_PORT=8080` strictly at runtime, provided the application supports them.

## 7. Compose Interpolation: `--env-file` Differs from `env_file`

Suppose you have a file `vars.dev.env`:

```dotenv
BUILD_FLAVOR=blue
APP_ENV=development
```

Compose can reference:

```yaml
services:
  web:
    build:
      context: .
      args:
        BUILD_FLAVOR: "${BUILD_FLAVOR:-local}"
    environment:
      APP_ENV: "${APP_ENV:-development}"
```

The command:

```bash
docker compose --env-file vars.dev.env config
```

gives Compose a data source to substitute `${BUILD_FLAVOR:-local}` and `${APP_ENV:-development}`. Which variable **is passed to build** and which **is passed to runtime** is still determined by **where it is referenced in YAML**:

- `build.args.BUILD_FLAVOR` → Dockerfile `ARG BUILD_FLAVOR` during build.
- `environment.APP_ENV` → container environment at creation time.
- If `APP_ENV` exists only in `vars.dev.env` and Compose **does not declare** it in `environment`/`env_file`, the container does not receive the variable by default.

**Interpolation sources and precedence:** variables in the shell invoking Compose can override values of the same name from `--env-file`; even a variable set to empty in the shell can shadow a value in the file. `${VAR:-default}` uses the default if the variable is **unset or empty**; `${VAR-default}` uses the default only when **unset**. This applies equally to expressions inside `build.args` and `environment`.

> **Caution:** `docker compose config` typically prints interpolated values of build args and runtime environment variables. Only run/log the full output when you are sure it contains no secrets or sensitive data.

## 8. Lab: Comparing Three Runs on the Same Service

This lab uses a Python image to serve an HTML file and print runtime info at startup. You will observe the difference between **an artifact written at build time** and **variables read when the container runs**.

### 8.1. Requirements

- Docker Engine running, Docker Compose V2 installed.
- Ability to pull `python:3.12-alpine` on the first build.
- Host port `127.0.0.1:8096` free; otherwise pick another port and update consistently.
- Create a dedicated lab directory, e.g., `build-vs-run-lab/`. Do not run these commands inside a project with real data.

All commands use project `build-run-lab` via `-p` so other stacks are unaffected. You will create **six files** in the lab directory: `Dockerfile`, `compose.yaml`, `runtime.env`, `vars.v1.env`, `vars.runtime.env`, and `vars.build.env`.

### 8.2. `Dockerfile` — File Created at Build Time, Variables Read at Run Time

```dockerfile
FROM python:3.12-alpine

# Build-time only
ARG BUILD_FLAVOR=from-dockerfile

WORKDIR /srv/site
RUN printf 'Artifact BUILD_FLAVOR=%s\n' "$BUILD_FLAVOR" > index.html

# Image default; runtime can override
ENV APP_ENV=from-image

EXPOSE 8000
CMD ["sh", "-c", "echo \"Startup APP_ENV=$APP_ENV RUNTIME_LABEL=$RUNTIME_LABEL\"; exec python -m http.server 8000 --bind 0.0.0.0"]
```

There are two independent pieces of evidence:

1. `/srv/site/index.html` is created by `RUN` **during build**, using `ARG BUILD_FLAVOR`. Once built, this file is part of the image.
2. `CMD` runs when the container starts. It prints `APP_ENV` and `RUNTIME_LABEL` from the **container environment**, then starts the HTTP server. `ENV APP_ENV=from-image` serves as the default unless Compose overrides it.

`EXPOSE 8000` is container port metadata and does not publish the port to the host. Compose uses `ports` to map the port in the lab.

### 8.3. `compose.yaml` — Two Separate Configuration Channels

```yaml
services:
  web:
    build:
      context: .
      args:
        BUILD_FLAVOR: "${BUILD_FLAVOR:-from-compose}"
    image: build-run-demo:web
    env_file:
      - runtime.env
    environment:
      APP_ENV: "${APP_ENV:-from-compose}"
    ports:
      - "127.0.0.1:8096:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
```

`image: build-run-demo:web` is a local tag produced by the build. There is no private registry in the lab and no push step. `build.context: .` tells Docker to use `Dockerfile` in the current directory. The healthcheck actually performs an internal HTTP call via Python, avoiding mistaking `running` status for web readiness.

### 8.4. Runtime File and Three Input Sets for Comparison

**`runtime.env`** (supplies variables to the `web` service container):

```dotenv
APP_ENV=from-service-env-file
RUNTIME_LABEL=from-runtime-file
```

**`vars.v1.env`** (initial run):

```dotenv
BUILD_FLAVOR=blue
APP_ENV=development
```

**`vars.runtime.env`** (changes runtime value only):

```dotenv
BUILD_FLAVOR=blue
APP_ENV=integration
```

**`vars.build.env`** (changes build value, keeps runtime value):

```dotenv
BUILD_FLAVOR=green
APP_ENV=integration
```

Here `runtime.env` is the **service's** `env_file:`, while the three `vars.*.env` files are inputs to the **CLI** `--env-file` option. Compose feeds `APP_ENV` from `vars.*.env` into `environment.APP_ENV`, so that value overrides `APP_ENV=from-service-env-file` when the container is created. Meanwhile, `RUNTIME_LABEL` exists only in `runtime.env`, so it retains `from-runtime-file`.

**Before starting:** If your shell already defines `BUILD_FLAVOR` or `APP_ENV`, those variables can take precedence over files passed via `--env-file`. Unset them in your **lab terminal** or use a clean terminal. In bash/zsh:

```bash
unset BUILD_FLAVOR APP_ENV
```

In PowerShell, run only in a dedicated terminal and restore old variables if still needed:

```powershell
Remove-Item Env:BUILD_FLAVOR -ErrorAction SilentlyContinue
Remove-Item Env:APP_ENV -ErrorAction SilentlyContinue
```

### 8.5. Run A — Build `blue` and Run `development`

Execute in the lab directory:

```bash
# Check effective configuration before creating resources
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml config --quiet

# Build image with ARG BUILD_FLAVOR=blue
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml build web

# Create/start container from built image, DO NOT rebuild during this up command
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml up -d --no-build --wait web

# Observe URL, logs, and container
curl -sS http://127.0.0.1:8096/
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml logs --tail=20 web
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml ps -q web
```

Expected results:

- HTTP returns `Artifact BUILD_FLAVOR=blue` — written by `RUN` in the Dockerfile.
- Startup logs include `Startup APP_ENV=development RUNTIME_LABEL=from-runtime-file`.
- The container has a specific ID; record it as **C1**.
- The healthcheck reports healthy once the HTTP server responds.

In Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; use `curl.exe` when standard curl output is desired. If your Compose version does not support `--wait`, run `up -d --no-build` and inspect `ps`/`logs` until the service is healthy.

Verify that an `ARG` variable **does not automatically appear at runtime**:

```bash
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml \
  exec -T web sh -c 'printf "BUILD_FLAVOR runtime=<%s>\n" "${BUILD_FLAVOR-unset}"'
```

This command runs in the shell **inside the container**. Because the Dockerfile uses only `ARG BUILD_FLAVOR` without `ENV BUILD_FLAVOR` and Compose has no `environment.BUILD_FLAVOR`, expected output is `BUILD_FLAVOR runtime=<unset>`. The `<unset>` marker is a sentinel string produced by container shell variable expansion; it is not a special Docker value.

You can also inspect image defaults:

```bash
docker image inspect --format '{{json .Config.Env}}' build-run-demo:web
```

Image metadata contains `APP_ENV=from-image`, even though the running container receives `APP_ENV=development` due to Compose's override. This inspect command does not prove the image contains `BUILD_FLAVOR` as a runtime variable; **the HTML artifact** is proof that the build arg was used.

### 8.6. Run B — Change Runtime Only, Do Not Rebuild the Image

This time use `vars.runtime.env`: `BUILD_FLAVOR` stays `blue`, while only `APP_ENV` changes from `development` to `integration`.

```bash
# Check new configuration
docker compose --env-file vars.runtime.env -p build-run-lab -f compose.yaml config --quiet

# Do not rebuild image; let up apply the new environment
docker compose --env-file vars.runtime.env -p build-run-lab -f compose.yaml up -d --no-build --wait web

curl -sS http://127.0.0.1:8096/
docker compose --env-file vars.runtime.env -p build-run-lab -f compose.yaml logs --tail=20 web
docker compose --env-file vars.runtime.env -p build-run-lab -f compose.yaml ps -q web
```

Results to compare:

| Indicator | Run A | Run B |
| --- | --- | --- |
| `build.args.BUILD_FLAVOR` | `blue` | `blue` |
| `environment.APP_ENV` | `development` | **`integration`** |
| HTTP from file inside image | `Artifact BUILD_FLAVOR=blue` | **Still `blue`** |
| Startup log | `APP_ENV=development` | **`APP_ENV=integration`** |
| Container ID | C1 | Typically **C2**, different from C1 |
| Image ID | I1 | **Still I1** if no build or other image replacement occurred |

Compose normally recreates the `web` container to apply runtime environment changes. `environment` settings do not automatically edit files created at build time. `up --no-build` here ensures the workflow **does not rebuild the image**. Do not try to judge solely by whether the container name changed; **container ID** is clearer evidence.

**Comparison with `restart`:** If you run only `docker compose restart web` after changing the input file, the old container restarts with **the environment assigned when it was created**. `restart` does not recreate the container to apply a new `environment`. You need `up` with the new effective configuration.

### 8.7. Run C — Change Build Input and Rebuild the Image

This time use `vars.build.env`: `APP_ENV` stays `integration`, while `BUILD_FLAVOR` changes from `blue` to `green`.

```bash
# Rebuild image with ARG BUILD_FLAVOR=green
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml build web

# Apply new image to the container
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml up -d --no-build --wait web

curl -sS http://127.0.0.1:8096/
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml logs --tail=20 web
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml ps -q web
```

Expected results:

- HTTP returns `Artifact BUILD_FLAVOR=green`, because the `RUN` layer uses the new build value.
- Logs still report `APP_ENV=integration` because runtime config did not change from Run B.
- Image ID can change from I1 to **I2** when the file content generated by `RUN` changes; a new container is recreated from the new image.
- The service config uses the same tag `build-run-demo:web`, yet **the tag now points to the newly built image**. A tag is not proof of immutable content.

A shorthand for building and applying in one command is:

```bash
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml up -d --build --wait web
```

In the lab, we separated `build` and `up` into two steps to see the boundary clearly. With a simple Dockerfile, BuildKit can reuse layers independent of the build arg; changing `BUILD_FLAVOR` forces the relevant `RUN` step to produce new output. If the new image still yields identical content and effective metadata, container recreation behavior may differ from expectations; **measure by image/container ID** rather than guessing from command counts.

### 8.8. Summary of the Three Runs

| Run | Build Input | Runtime Input | Image Rebuilt? | HTTP Result | Log Result |
| --- | --- | --- | --- | --- | --- |
| A | `blue` | `development` | Yes, initial build | `Artifact BUILD_FLAVOR=blue` | `APP_ENV=development` |
| B | `blue` | `integration` | **No** | `Artifact BUILD_FLAVOR=blue` | `APP_ENV=integration` |
| C | `green` | `integration` | **Yes, rebuilt** | `Artifact BUILD_FLAVOR=green` | `APP_ENV=integration` |

**Mental checklist:** *"Is the value used to construct the image?"* If yes, inspect the build. *"Is the value only read by the application when the container runs?"* If yes, inspect runtime environment and recreation.

### 8.9. Clean Up the Lab

After collecting enough evidence, stop the exact project:

```bash
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml down
```

The lab creates no named volumes, so `down --volumes` is unnecessary. Image `build-run-demo:web` may remain in the local image store after `down`; this behaves differently from removing containers/networks. If you extend the lab to a database with `volumes:`, persistent data should be preserved or deleted through an explicit decision with backups where appropriate.

## 9. When Do You Need to Rebuild, Recreate, or Just Restart?

| Change | Rebuild Image? | Apply New Container? | Reason |
| --- | --- | --- | --- |
| `build.args.BUILD_FLAVOR` used in Dockerfile `RUN` | **Yes** | **Yes**, to use the new image | Artifact is generated at build time |
| Dockerfile `ENV APP_ENV=...` | **Yes** | Usually **yes** | Environment default resides inside the image |
| Compose `environment.APP_ENV` | **No** | Usually **yes**, via `up` | Changes configuration at container creation time |
| `env_file: runtime.env` value changed | **No** | Usually **yes**, via `up` | New runtime env must be passed into the container |
| `--env-file` changes a variable used only in `build.args` | **Yes**, to apply to build | **Yes**, after image changes | Interpolation source changed, but old image does not rebuild automatically |
| `--env-file` changes a variable used only in `environment` | **No** | Usually **yes** | Affects runtime only |
| `image:` points to another version | No if using a published image | **Yes**, after pulling/selecting image | Container must run from the new image |
| Only want to restart the process with current container environment | **No** | **No recreate needed**; `restart` suffices | Container configuration unchanged |
| Bind-mounted file changed on host | **Not necessarily** | **Not necessarily** | File updates through the mount; app may need to reload |
| Database named volume contents changed | **No** | Not necessarily | Runtime data is separate from the image |

Distinguish **configuration changed** from **configuration applied**. `docker compose config` verifies the former, whereas observing image IDs, container IDs, logs, HTTP/healthchecks, and volume data verifies the latter.

## 10. Secrets at Build Time and Runtime: Two Different Mechanisms

### 10.1. Do Not Pass Passwords via `ARG` or `ENV`

Example of **what not to do**:

```dockerfile
FROM alpine:3.20
ARG PRIVATE_TOKEN
ENV PRIVATE_TOKEN=$PRIVATE_TOKEN
```

Here, the token risks being persisted in image metadata, cache, history, provenance, or logs. Even removing it in a later command after building does not guarantee erasing content already written to earlier image layers.

For builds needing temporary access to a private registry or dependency repository, use a supported secret mechanism instead of `ARG`.

### 10.2. BuildKit Secret Mount

Standalone example (do not modify the lab's Dockerfile):

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20

RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
```

Compose declares:

```yaml
services:
  tool:
    build:
      context: .
      secrets:
        - build_token

secrets:
  build_token:
    file: ./build-token.txt
```

The secret is supplied **to the build step that mounts it**; it does not automatically become a runtime variable, should not be written into artifacts, and the source file must have appropriate access permissions. This is an illustrative example, not a recommendation to put real tokens in a repository. In CI systems, use a secret manager or the platform's secure credential-injection mechanism.

### 10.3. Secrets for Container Runtime

If the program needs a password while running, you can use a runtime secret:

```yaml
services:
  api:
    image: example/api:1.0  # Illustrative image
    secrets:
      - db_password

secrets:
  db_password:
    file: ./db-password.txt
```

The application must read from the mounted secret path (typically `/run/secrets/db_password`), or have a suitable conversion mechanism. Declaring runtime `secrets:` **does not automatically allow** Dockerfile `RUN` instructions to read that secret; build secrets must be configured separately via `build.secrets`.

Docker Compose on a single host does not automatically encrypt plaintext source files. Manage file permissions, keep secrets out of Git/logs, and plan for rotation/reloading. `healthcheck` must also never print secret contents.

## 11. Applying Across Local Development, CI, and Deployment

### 11.1. Local Development

In dev, images can be built from source with a few **non-sensitive** build parameters such as frontend artifact build mode. Configuration that changes daily like `DATABASE_HOST`, `LOG_LEVEL`, or running ports should live at runtime when supported by the application.

For example, if you need to switch database hostname from `db` to `db-test`, rebuilding the entire image wastes time unnecessarily. Use:

```yaml
services:
  api:
    build: ./api
    environment:
      DATABASE_HOST: db
      LOG_LEVEL: debug
```

With a shared Compose network, `DATABASE_HOST=db` resolves by service name `db`. If the DB is not ready yet, add a healthcheck and `depends_on: condition: service_healthy` where appropriate; the application still needs retries if connectivity drops later. Correct runtime variables do not replace checking DNS, permissions, passwords, or database schemas.

### 11.2. Integration Testing and CI

In CI, ensure the image is built from **the exact commit**, and then test that exact image rather than a `latest` tag that could be overwritten. Values shaping build artifacts should be recorded with build/test metadata; values such as service URLs, test tenants, log levels, and temporary credentials should be supplied at runtime and managed separately.

A typical workflow:

1. Pick a unique Compose project name, e.g., `-p ci-4821`, avoiding shared containers/networks/volumes.
2. Build the image from the selected commit, passing required **non-sensitive** build args to the builder.
3. Bring up the database/cache with healthchecks; wait for dependencies to become ready.
4. Run test containers with the corresponding runtime environment and capture the test **exit code**.
5. Save artifacts/logs for analysis and clean up that exact project; delete **temporary test** volumes only when data is disposable.

Never let two parallel jobs build and overwrite the same fixed local tag on **the same Docker Engine** and then treat that tag as immutable. Use tags tied to commits/jobs or image digests per CI workflow.

### 11.3. Single-Host Deployment

For production, distribute **already built and tested images** through a registry, then inject only runtime environment configuration when running containers if supported by the app. Example:

```yaml
services:
  api:
    image: "${APP_IMAGE:?Must_provide_APP_IMAGE}"
    environment:
      APP_ENV: production
      DATABASE_HOST: db
    restart: unless-stopped
```

Here `APP_IMAGE` is an interpolation variable selecting a **released image**, not an `ARG` to rebuild the application on the deployment host. The workflow must control versions/digests, registry pull credentials, healthchecks, rollback plans, and database backups.

**Do not bake production-specific information into an image if runtime can safely supply it.** That keeps images reusable between staging and production. However, some frontend bundles or static compilers read variables at build time and embed values into assets; those values **do not change** just because a container receives new runtime variables. Design a separate runtime config mechanism or build per-environment artifacts with strict version control.

## 12. Diagnosing When Changing Variables Does Not Change the Application

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| Changed `build.args` but HTTP still serves previous content | Image was not rebuilt, or container was not recreated | `docker compose build` then `up -d`; compare image ID and artifact |
| Changed `environment` but `restart` still prints old value | Restart does not create a container with the new environment | `docker compose config`, `up -d`, compare container ID and logs |
| Dockerfile `ARG BUILD_FLAVOR` has a value yet `printenv BUILD_FLAVOR` finds nothing | `ARG` does not automatically become a runtime variable | Use `ENV` if an image default is truly needed, or `environment` for runtime |
| Dockerfile has `ENV APP_ENV=from-image` yet app sees `production` | Runtime `environment`/`env_file` overrides the default | Check Compose model and actual container variables |
| Changed `runtime.env` yet `APP_ENV` stays unchanged | `environment.APP_ENV` takes precedence over `env_file` | Inspect `environment`, remove override if needed |
| `--env-file vars.v1.env` failed to change `BUILD_FLAVOR` | Shell has a higher-precedence variable of the same name | Check shell; use a clean terminal and `config` |
| Container runs an unexpected image version | Tag points to another image; forgot to pull/build; wrong Engine | `docker image inspect`, `docker context show`, check container and image IDs |
| Variable exists in container yet web UI does not change | Value was compiled/baked into assets at build time | Check Dockerfile/asset pipeline; rebuild or design runtime injection |
| `up --wait` reports service unhealthy | App not ready, wrong healthcheck, or wrong port | Check `ps`, `logs`, inspect endpoint/port and dependencies |
| Logs/`config` leak password | Secret placed directly in `ARG`/`ENV` or printed to output | Move secrets to the proper stage mechanism, reduce logging, rotate leaked credentials |
| Deploying new image breaks DB compatibility | Persistent schema/volume does not match migrations | Back up first, manage migrations separately, verify rollback |

### Layered Verification Command Set

```bash
# Final config model; be careful as it may print sensitive values
docker compose -p build-run-lab -f compose.yaml config

# Service images and containers
docker compose -p build-run-lab -f compose.yaml images
docker compose -p build-run-lab -f compose.yaml ps -a
docker compose -p build-run-lab -f compose.yaml ps -q web

# Actual variable inside the running container
docker compose -p build-run-lab -f compose.yaml exec -T web printenv APP_ENV

# ENV defaults saved in image metadata
docker image inspect --format '{{json .Config.Env}}' build-run-demo:web

# Runtime process logs
docker compose -p build-run-lab -f compose.yaml logs --tail=50 web
```

The `config` command in the block above omits `--env-file` and serves only as a syntax reminder. **In the real lab, add `--env-file vars.build.env` or the corresponding input file** to observe the exact configuration used during `up`; also keep the same Docker context and project. Reading `.Config.Env` can expose sensitive variables if an image was built improperly.

## 13. Self-Check Exercises

### Exercise 1. Classify Variables

Given Dockerfile:

```dockerfile
FROM alpine:3.20
ARG BUILD_MODE=dev
ENV LOG_LEVEL=info
RUN printf '%s\n' "$BUILD_MODE" > /mode.txt
CMD ["sh", "-c", "echo \"$LOG_LEVEL\"; cat /mode.txt"]
```

Compose:

```yaml
services:
  app:
    build:
      context: .
      args:
        BUILD_MODE: optimized
    environment:
      LOG_LEVEL: debug
```

**Question:** What does the container print once the image is built from this configuration? Does `BUILD_MODE` automatically become a runtime variable?

**Suggested Answer:** Prints `debug` and `optimized` from `/mode.txt`. `BUILD_MODE` does not automatically become a runtime environment variable; the `ARG` data was **written to a file at build time**.

### Exercise 2. Running Only `restart`

You run a container with `APP_ENV=development`, edit Compose to `APP_ENV=staging`, and then run `docker compose restart app`. Why does the application still read `development`?

**Suggested Answer:** The environment is assigned **when the container is created**. `restart` only restarts the existing container; run `docker compose up -d` with the matching project and files so Compose recreates the container when config changes.

### Exercise 3. Which Value Takes Precedence?

The Dockerfile has `ENV FEATURE_MODE=from-image`, service `env_file: runtime.env` contains `FEATURE_MODE=from-file`, and `environment.FEATURE_MODE=from-compose`. Which value does the container receive?

**Suggested Answer:** `from-compose`. Service `environment` overrides `env_file`, and both can override defaults from Dockerfile `ENV`.

### Exercise 4. Do Variables in an Env File Flow Automatically into the Dockerfile?

`--env-file vars.ci.env` has `BUILD_MODE=ci`. Compose declares only:

```yaml
services:
  app:
    build: .
    environment:
      BUILD_MODE: "${BUILD_MODE}"
```

The Dockerfile has `ARG BUILD_MODE=local` and uses it in `RUN`. Does `RUN` automatically receive `ci`?

**Suggested Answer:** **No.** `--env-file` is only an interpolation source; `environment` supplies runtime, not build. You must declare `build.args.BUILD_MODE: "${BUILD_MODE}"` or use `docker build --build-arg`, and then rebuild.

### Exercise 5. Protecting Secrets

A team passes `NPM_TOKEN` via `build.args` to download private packages and then uses `ENV NPM_TOKEN=$NPM_TOKEN` in the image. What are the risks and the fix?

**Suggested Answer:** The token can leak through image metadata, history, cache, provenance/logs, or containers. Use a BuildKit secret mount for the build step needing access without writing the token into artifacts; runtime secrets should use a dedicated mechanism with file permissions, rotation, and log protection.

### Exercise 6. Choose the Update Action

Choose between **rebuild + up**, **up only**, and **restart**:

1. `BUILD_FLAVOR` controls HTML generated by Dockerfile `RUN` and has changed.
2. `DATABASE_HOST` is read by the application from `environment` at startup and has changed.
3. You want to restart a failing process **without** changing the image or container config.

**Suggested Answer:** (1) rebuild + up; (2) `up` to recreate with the new configuration; (3) `restart` when you genuinely want to preserve the existing container configuration.

### Exercise 7. Same Image for Staging and Production?

A frontend embedded the API URL into its bundle using `ARG API_URL` during the build step. Can you use that exact image and change only `environment.API_URL` so the URL inside the HTML/JavaScript bundle changes?

**Suggested Answer:** Typically **no** if the URL was baked into assets. Either build separate controlled artifacts per environment, or design an independent runtime configuration mechanism so the frontend reads the value at runtime.

## 14. Checklist Before Changing Compose Configuration

- [ ] I know whether a value is used inside **Dockerfile `RUN`** or inside **the runtime process**.
- [ ] I use `ARG`/`build.args` for non-sensitive build inputs and never use `ARG` to store passwords/tokens.
- [ ] I understand `ENV` in a Dockerfile is **a default persisted inside the image**.
- [ ] I know service `environment` and `env_file` override or add runtime variables.
- [ ] I distinguish `--env-file` for interpolation from `env_file` for containers.
- [ ] I do not assume changing shell variables or `.env` alone updates existing images/containers.
- [ ] I know **changing build inputs** may require rebuilding the image; **changing runtime env** requires applying a new container via `up`.
- [ ] I know `restart` does not apply new YAML to an existing container.
- [ ] I measure by image ID, container ID, runtime env, HTTP/logs, and healthchecks rather than looking only at tag names.
- [ ] I manage credentials/BuildKit secrets/runtime secrets at the right stage without printing secrets in logs or `config` output.
- [ ] I protect named volumes and maintain migration/backup workflows when updating images attached to real data.
- [ ] I use consistent project names and Compose file sets across `build`, `up`, `ps`, `logs`, and `down`.

**Remember:** `ARG` and `build.args` serve **image build time**; Dockerfile `ENV` sets **defaults stored in the image**; `environment` and `env_file` serve **container creation time**. To change built artifacts, rebuild the image and apply it; to change runtime variables, recreate containers with the new config; `restart` alone is usually not enough. Distinguishing these three layers is foundational for operating Docker Compose safely, reproducibly, and diagnosably.
