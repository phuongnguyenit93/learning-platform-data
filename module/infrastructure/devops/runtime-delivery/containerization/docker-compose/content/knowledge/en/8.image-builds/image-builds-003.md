# Passing Build Args and Distinguishing Them from Runtime Environment Variables

In Docker Compose, the exact same string such as `APP_MODE=production` can appear in multiple places while carrying completely different meanings. Passed via `build.args`, the value serves the **image build process**. Declared via a service's `environment` or `env_file`, the value is supplied to the **running process inside the container**. Confusing the two stages can result in an image that builds fine yet runs with missing configuration, or sensitive data getting written into the image.

This lesson belongs to the **Image Builds** chapter of the **DEVOPS_DOCKER_COMPOSE** module. After this lesson, you will be able to pass and inspect build args intentionally; distinguish Dockerfile `ARG` and `ENV` from Compose `build.args`, `environment`, `env_file`, and `.env`; and decide which configuration belongs fixed at build time versus which must vary per environment when operating a multi-service stack.

## 1. Two Independent Stages: Building the Image and Running the Container

```text
Compose file + interpolation variables
          │
          ├── services.app.build.args ────────┐
          │                                   ▼
          │                           Dockerfile ARG
          │                                   │
          │                         docker compose build
          │                                   │
          │                                   ▼
          │                              Docker image
          │                            (RUN, COPY, ENV...)
          │                                   │
          └── services.app.environment ──┐    │
              services.app.env_file ──────┼────┘
                                         ▼
                              Container created / started
                                    (app process)
```

**Build time** is when the Dockerfile executes to create an image. Parameters such as library versions, asset bundling modes, or build labels can be passed using `ARG`. **Runtime** is when Docker Engine creates a container from an image; settings such as database hosts, internal listening ports, log levels, and environment names are typically supplied via runtime environment variables.

| Mechanism | Where Declared | Primary Effect | Automatically Present in Container Process Environment? |
| --- | --- | --- | --- |
| Dockerfile `ARG` | `ARG BUILD_LABEL=dev` | Defines a parameter available within the build stage scope | **No.** Only visible if the Dockerfile explicitly writes it into an artifact or `ENV`, or if runtime declares a variable with the same name. |
| Compose `build.args` | `build: { args: ... }` | Supplies values for `ARG` during image build | **No**, unless the Dockerfile persists the value into the image. |
| Dockerfile `ENV` | `ENV APP_HOME=/app` | Sets a variable effective for subsequent build instructions and as a runtime default in the image | **Yes**, unless overridden at runtime. |
| Compose `environment` | `environment: { LOG_LEVEL: info }` | Supplies or overrides container variables when creating the service | **Yes**; not automatically passed into Dockerfile `RUN`. |
| Compose service `env_file` | `env_file: ./runtime.env` | Loads variables from a file into the container | **Yes**; not equivalent to `build.args`. |
| `.env` / CLI `--env-file` | Variables for `${NAME}` string interpolation in Compose | Supplies values for Compose configuration evaluation | **Not automatically**; must be explicitly referenced in `environment`, `env_file`, or `build.args` as intended. |

A `docker compose up` call can start a container without rebuilding an existing image. Changing a runtime variable does not require a rebuild; conversely, changing a build arg without rebuilding will not turn an old image into a new one.

## 2. Understanding `ARG` and `ENV` in a Dockerfile

Consider this example:

```dockerfile
FROM alpine:3.20

ARG BUILD_LABEL=from-dockerfile
RUN printf '%s\n' "$BUILD_LABEL" > /opt/build-label

ENV RUNTIME_MODE=from-image

CMD ["sh", "-c", "echo BUILD_ARTIFACT=$(cat /opt/build-label); echo RUNTIME_MODE=$RUNTIME_MODE; echo ARG_AS_ENV=${BUILD_LABEL:-unset}"]
```

In this Dockerfile:

1. `ARG BUILD_LABEL=from-dockerfile` declares a build-only default value, which Compose can override.
2. `RUN ... > /opt/build-label` **intentionally writes the build value into a file inside the image** for this hands-on lab. Because the file is a packaged artifact, its contents persist when the container runs; that is **not** proof that the `ARG` variable still exists in the runtime environment.
3. `ENV RUNTIME_MODE=from-image` becomes a default value stored in the image, available at runtime.
4. `CMD` runs after the container is created. It reads the build-time file, prints the `RUNTIME_MODE` environment variable, and attempts to read `BUILD_LABEL`. If nothing supplies `BUILD_LABEL` at runtime, the last line prints `ARG_AS_ENV=unset`.

### Scope of `ARG` and Multi-Stage Dockerfiles

`ARG` is scoped by its declaration position and build stage. If a value is used to select a base image in `FROM`, you can declare `ARG` before `FROM`:

```dockerfile
ARG ALPINE_TAG=3.20
FROM alpine:${ALPINE_TAG} AS build

# Re-declare to reference this ARG in instructions within the stage
ARG ALPINE_TAG
RUN echo "Building with Alpine ${ALPINE_TAG}"
```

A global `ARG` before `FROM` can be used in the `FROM` instruction, but it is not automatically available to `RUN` instructions inside a stage unless consumed/re-declared in that stage's scope. When using multiple independent stages, check carefully which stage declares or inherits each `ARG`; do not assume a value passed once appears in every stage and at runtime.

You can promote a build arg into an image environment variable via:

```dockerfile
ARG APP_VARIANT=standard
ENV APP_VARIANT=${APP_VARIANT}
```

This is **an intentional choice**: `APP_VARIANT` will appear in the container environment even when Compose omits `environment`. However, the value is baked into the image until overridden at runtime and can be inspected in image metadata. Only use this approach for non-sensitive, stable information that genuinely belongs as an image default.

## 3. `build.args` Syntax in Docker Compose

Compose passes build arguments under a service's `build.args` key; the Dockerfile must declare a matching `ARG` to use that value in build steps.

**Mapping syntax** is easy to review:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
      args:
        BUILD_LABEL: "commit-a1b2"
        ASSET_PROFILE: "production"
        ENABLE_DOCS: "false"
```

**List syntax** is also valid:

```yaml
services:
  api:
    build:
      context: .
      args:
        - BUILD_LABEL=commit-a1b2
        - ASSET_PROFILE=production
```

Values that look like booleans or numbers should be quoted in YAML mappings so the parser does not interpret them as other types. `ARG` names are case-sensitive; if the Dockerfile declares `ARG BUILD_LABEL`, pass `BUILD_LABEL`, not `build_label`.

When you write:

```dockerfile
ARG BUILD_LABEL=from-dockerfile
```

an explicit value passed via `build.args.BUILD_LABEL` overrides the `from-dockerfile` default. If no value is passed, the Dockerfile uses its declared default. Do not leave an `args` entry without a value expecting every CLI or CI system to resolve it identically; pass explicit values or define clear defaults in the Dockerfile.

On the command line, you can override a value for a single build invocation:

```bash
docker compose build --build-arg BUILD_LABEL=ci-run-42 api
```

`--build-arg` applies to **that specific build**. It is not equivalent to `docker compose run -e BUILD_LABEL=...`, which only sets a variable in the container's runtime environment.

## 4. Self-Contained Lab: Observing the Difference in Output

Create a dedicated practice directory, such as `compose-arg-env-lab`, containing the following **two files**. You need a running Docker Engine/Desktop and the Docker Compose V2 plugin. The `alpine:3.20` image may require registry access on the first build.

File `Dockerfile`:

```dockerfile
FROM alpine:3.20
ARG BUILD_LABEL=from-dockerfile
RUN printf '%s\n' "$BUILD_LABEL" > /opt/build-label
ENV RUNTIME_MODE=from-image
CMD ["sh", "-c", "echo BUILD_ARTIFACT=$(cat /opt/build-label); echo RUNTIME_MODE=$RUNTIME_MODE; echo ARG_AS_ENV=${BUILD_LABEL:-unset}"]
```

File `compose.yaml`:

```yaml
services:
  probe:
    build:
      context: .
      dockerfile: Dockerfile
      args:
        BUILD_LABEL: "build-A"
    environment:
      RUNTIME_MODE: "dev"
```

The Compose file uses literal values so the first run does not depend on `.env` or your host shell variables. `probe` publishes no ports, declares no volumes, and needs no healthcheck because the goal here is verifying configuration provenance rather than operating an application server.

### Step 1 — Validate the Model and Build the Image

Run from the directory containing the two files:

```bash
docker context show
docker compose version
docker compose -p arg-env-lab-003 -f compose.yaml config --quiet
docker compose -p arg-env-lab-003 -f compose.yaml config
docker compose -p arg-env-lab-003 -f compose.yaml build probe
```

In the `config` output, verify `services.probe.build.args.BUILD_LABEL=build-A` and `services.probe.environment.RUNTIME_MODE=dev`. `config` shows how the CLI resolves the configuration before building; it **does not** prove the image builds or the container runs properly.

### Step 2 — Run the Container and Compare the Three Lines

```bash
docker compose -p arg-env-lab-003 -f compose.yaml run --rm probe
```

Expected output:

```text
BUILD_ARTIFACT=build-A
RUNTIME_MODE=dev
ARG_AS_ENV=unset
```

`build-A` was passed via `build.args` at build time and appears as the **contents of `/opt/build-label`**. `dev` came from `services.probe.environment` when the container was created, overriding `ENV RUNTIME_MODE=from-image`. The `BUILD_LABEL` variable itself does not exist at runtime: `ARG_AS_ENV=unset`.

### Step 3 — Change Only the Runtime Environment Without Rebuilding

```bash
docker compose -p arg-env-lab-003 -f compose.yaml run --rm -e RUNTIME_MODE=qa probe
```

Output:

```text
BUILD_ARTIFACT=build-A
RUNTIME_MODE=qa
ARG_AS_ENV=unset
```

`run -e` overrides the runtime variable only for this **ephemeral** container. The build artifact file is unchanged because the image was not rebuilt. Similarly, updating `environment.RUNTIME_MODE` in Compose and creating a new container changes the runtime value without rebuilding the image.

### Step 4 — Change Only the Build Arg and Rebuild

```bash
docker compose -p arg-env-lab-003 -f compose.yaml build --build-arg BUILD_LABEL=build-B probe
docker compose -p arg-env-lab-003 -f compose.yaml run --rm probe
```

Expected output:

```text
BUILD_ARTIFACT=build-B
RUNTIME_MODE=dev
ARG_AS_ENV=unset
```

The `build-B` value affected the `RUN` step during the new build and updated the artifact contents. The runtime variable `RUNTIME_MODE` remains `dev` because the Compose file did not change. If you need to force a fresh build bypassing cache during genuine troubleshooting, you can use `docker compose build --no-cache`, though this flag is unnecessary for routine builds.

### Step 5 — Set a Runtime Variable with the Same Name as the `ARG`

```bash
docker compose -p arg-env-lab-003 -f compose.yaml run --rm -e BUILD_LABEL=runtime-only probe
```

Expected output:

```text
BUILD_ARTIFACT=build-B
RUNTIME_MODE=dev
ARG_AS_ENV=runtime-only
```

Here, `BUILD_LABEL` **is present at runtime because it was passed via `-e`**, not because Docker carried the Dockerfile `ARG` over to the container. Seeing the build file still read `build-B` demonstrates that identical variable names do not automatically synchronize the two stages.

### Step 6 — Clean Up the Lab

```bash
docker compose -p arg-env-lab-003 -f compose.yaml down
```

`run --rm` deletes one-off containers when they exit; `down` cleans up remaining networks/containers belonging to the project. The built image remains in Docker's cache for later practice. If you want to delete the image, verify which image it is and whether another stack uses it before cleaning up. This lab does not require `down --volumes`.

## 5. Compose Variable Interpolation: `.env` Does Not Automatically Become Runtime Environment

To vary values across environments, Compose commonly interpolates variables into the relevant keys:

```yaml
services:
  api:
    build:
      context: .
      args:
        BUILD_LABEL: "${BUILD_LABEL:-local-build}"
    environment:
      RUNTIME_MODE: "${RUNTIME_MODE:-development}"
```

Suppose the `.env` file used for interpolation contains:

```dotenv
BUILD_LABEL=commit-123
RUNTIME_MODE=staging
```

Unless overridden by a higher-precedence source, the effective values are:

- `build.args.BUILD_LABEL = commit-123`: passed to the image build step when actually building.
- `environment.RUNTIME_MODE = staging`: supplied to the container when created.

Both variables originate from `.env`, yet they flow to **two different targets** because they are referenced in two distinct YAML sections. If you delete the entire `environment` section and keep only `.env`, you cannot assume `RUNTIME_MODE` will be passed into the container.

Interpolation sources follow precedence rules: shell environment variables typically override `.env` values; `--env-file` on the CLI selects the interpolation file explicitly. When you need to verify the exact sources and values Compose resolved, inspect the effective configuration:

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config
```

On Compose versions that support it, `docker compose config --environment` shows the variables used for interpolation. **Do not post full output to public logs when it contains tokens, passwords, or internal endpoints.**

### Three Similarly Named Concepts

| Form | Where Used | Meaning |
| --- | --- | --- |
| `.env` file in project directory | Read by Compose CLI per CLI config rules | Source of values for `${VAR}` interpolation in YAML. |
| `docker compose --env-file ./ci.env ...` | Compose CLI option | Selects the environment file for interpolation instead of relying on the default context file. |
| `services.api.env_file: ./runtime.env` | Service declaration | Loads variables into the **running container**; does not become Dockerfile `ARG`. |

Example:

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: "debug"
```

If `runtime.env` sets `LOG_LEVEL=info`, the `LOG_LEVEL` value declared in `environment` takes precedence over the same-named entry from `env_file`. Meanwhile, `ENV LOG_LEVEL=warn` in the Dockerfile (if the image was built from one) has lower precedence than runtime values supplied by Compose.

With `docker compose run -e LOG_LEVEL=trace api`, that invocation receives `trace`, overriding the `environment` setting in the example. Do not confuse **runtime variable precedence** with **YAML interpolation source precedence**; they are two separate processes.

## 6. Which Values Belong in Build Args?

A practical rule of thumb: **build args fit values that genuinely alter the build artifact; runtime env fits values that alter how the same image behaves across environments.**

| Requirement | Mechanism to Choose | Reason |
| --- | --- | --- |
| Choosing base image version in `FROM` | `ARG` before `FROM`, passed via `build.args` | Must be known at build time. |
| Enabling/disabling compile-time features or asset profiles | `build.args` and `ARG` | Changes the artifact; changing the value requires a rebuild. |
| Recording a public commit label in asset/metadata | `build.args` if an `ARG` consumes the value | Non-sensitive build info useful for image traceability. |
| Selecting dev/test database host | `environment` or `env_file` at runtime | The same image should run across multiple environments. |
| Changing `LOG_LEVEL` during testing | `environment` or `docker compose run -e` | You should not rebuild just to adjust log verbosity. |
| Choosing API URL for a pre-bundled JavaScript app | Depends on architecture: build args if baked into the bundle; runtime config if loaded at startup | If embedded into assets at build time, changing runtime env later will not update the bundle. |
| Passwords, API tokens, private registry credentials used during build | BuildKit build secrets or appropriate registry auth mechanism | Never put secrets in build args or Dockerfile `ENV`. |
| Secrets needed by the app when running | Environment-appropriate runtime secrets (or secret store) | Do not package sensitive data into the image. |

If you want the same image to run in dev, staging, and production, move deployment-dependent settings like database URLs, API keys, and log levels to runtime configuration. Conversely, items like target platforms, dependency sets, compile-time flags, and baked-in assets must be handled at build time.

### Build Reproducibility and Caching

Changing an `ARG` only affects the image after **an actual build**. Docker/BuildKit can reuse cache for unaffected steps; steps referencing the build arg are re-evaluated when its value changes. However, if the Dockerfile never uses that arg, changing it does not force a different artifact. When only `environment` changes, the build cache and image do not need to change.

When running the stack:

```bash
# Rebuild the image before starting/recreating the service
docker compose build api
docker compose up -d --force-recreate api

# Or request a build during up
docker compose up -d --build api
```

These commands illustrate a real `api` service with a valid Dockerfile and configuration, not a continuation of the `probe` lab above. If a service is already running and you only run `docker compose build`, **the existing container does not switch to the new image** until it is recreated. With multiple services, consider `depends_on`, healthchecks, and update strategies to avoid data disruption.

## 7. Build Args Are Not a Secret Channel

Do not pass passwords or tokens via:

```yaml
# UNSAFE example — do not use in projects
services:
  api:
    build:
      context: .
      args:
        PRIVATE_TOKEN: "do-not-hardcode-tokens"
```

Build args can be exposed through build processes, history, caches, logs, or metadata/provenance depending on the builder and Dockerfile operations. Promoting `ARG PRIVATE_TOKEN` to `ENV PRIVATE_TOKEN=...` also persists the token in the image configuration. Deleting a secret file in a later Dockerfile step does not reliably remove the secret from earlier layers.

When a secret is genuinely required during the build stage, use **BuildKit secrets** and never write its value to a layer. Illustrative mechanism example (not part of a mandatory lab):

```yaml
services:
  package-check:
    build:
      context: .
      secrets:
        - build_token

secrets:
  build_token:
    file: ./local-secrets/build_token
```

Corresponding Dockerfile snippet (using a Dockerfile frontend that supports secret mounts):

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
```

During the build, BuildKit temporarily provides the secret file to that `RUN` instruction; the secret mount does not become part of the final image under normal operation. Even so, a `RUN` command could still leak secrets if a developer explicitly copies or prints them. `./local-secrets/build_token` must exist, be protected, and not be committed to Git; this example **does not require creating or storing a real token**.

Secrets for **runtime** are declared at the service level instead:

```yaml
services:
  api:
    image: alpine:3.20
    secrets:
      - runtime_token

secrets:
  runtime_token:
    file: ./local-secrets/runtime_token
```

With Compose implementations supporting file-based secrets, the container receives the secret at a path such as `/run/secrets/runtime_token`. **`build.secrets` and `services.<name>.secrets` are two separate mechanisms**; declaring one does not grant access to the other. In real projects, account for read permissions, key rotation lifecycles, and how applications safely load secrets.

## 8. Common Mistakes Combining Compose and Dockerfiles

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| `ARG` has a value at build time, but `printenv` inside the container does not show it | `ARG` is not automatically exported to runtime env | This is expected behavior; if runtime needs the value, pass it via `environment` or intentionally set `ENV` for non-sensitive data. |
| Changed `build.args`, yet the container still prints the old artifact | Image was not rebuilt or container is still running from the old image | Run `docker compose build`/`up --build` and recreate the container; verify project, image, and service names. |
| Changed `environment`, yet build logs are unchanged | `environment` only supplies variables when containers run | Do not expect `RUN` in a Dockerfile to read runtime env; move the value to `build.args` if truly needed during the build. |
| Variable placed in `.env` is missing inside the container | `.env` serves interpolation; it was not referenced as a runtime variable | Declare `environment: KEY: "${KEY}"` or use the service's `env_file` per policy. |
| Default `ARG` value in Dockerfile is ignored | Compose passed `build.args` with the same name, overriding the default | Inspect `docker compose config` and `--build-arg` build flags. |
| `ARG` used in `RUN` after `FROM` is empty | `ARG` was declared in another scope or not re-declared inside the stage | Check `ARG` placement before/after `FROM` and across Dockerfile stages. |
| Build works locally, but CI uses a different value | CI has different interpolation sources, Compose files, plugin versions, or build flags | Log variable names (never secrets), CLI version, `-f`/`--env-file`, and public build arg values. |
| Build passes a token successfully, yet a scanner flags the token in the image | Misuse of `ARG`/`ENV`/`RUN` for secrets | Migrate to BuildKit secrets or an appropriate credential mechanism, rotate the exposed token, and inspect image/layers. |
| `docker compose config --quiet` passes, yet runtime fails | Compose only validates config syntax, not build execution or app startup | Check build logs, Docker daemon, images, mounts, networks, healthchecks, and app logs. |

## 9. Recommended Workflow for Development and CI

1. **Classify variables:** separate artifact-producing variables, runtime variables, Compose-interpolation-only variables, and secrets.
2. **Set sensible defaults:** non-sensitive `ARG` defaults in the Dockerfile; safe development values for runtime `environment`; never define defaults containing real tokens.
3. **Declare build inputs explicitly:** use `build.args` for required variables; pin base image tags/digests to match reproducibility requirements. Avoid build args unused by the Dockerfile.
4. **Validate the effective model:** run `docker compose ... config --quiet`, then review build and runtime inputs as needed; protect output that has interpolated secrets.
5. **Build and test under control:** run `docker compose ... build`, create fresh containers, inspect container env and image artifacts; verify healthchecks, networks, and volume permissions for multi-service stacks.
6. **Preserve data:** changing build args or images is no reason to delete named volumes. Before running `down --volumes` or migrating database schemas, back up and test restoring critical data.
7. **Align the pipeline:** record Compose/Engine versions, supply public build args from job metadata, and inject runtime env/secrets from a configuration management system; run integration tests against the chosen image.

Example commands in a CI shell (for a project with service `api` and `ARG BUILD_LABEL`):

```bash
docker compose version
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml build --build-arg BUILD_LABEL="$GIT_COMMIT_SHA" api
docker compose -f compose.yaml run --rm -e RUNTIME_MODE=integration api
```

`GIT_COMMIT_SHA` in this example is public metadata set by the pipeline; variable names and reference syntax depend on your CI/shell. This is an organizational example, **not a command to copy verbatim into every repository**. For release images, add tagging/digest policies, vulnerability scanning, and project-specific tests.

## 10. Checklist and Self-Check Questions

- [ ] Know that `build.args` only sends parameters into the build process and the Dockerfile must declare a matching `ARG` to use them.
- [ ] Distinguish Dockerfile `ARG` (build time), Dockerfile `ENV` (persisted default in the image), and Compose `environment`/`env_file` (runtime).
- [ ] Explain why changing `environment` does not alter built artifacts, whereas changing build args may require rebuilding the image.
- [ ] Know that `docker compose run -e` overrides runtime variables for that run and does not alter `ARG` inside an already built image.
- [ ] Know that `.env` and `--env-file` serve interpolation and do not automatically pass all variables into containers.
- [ ] Know how to check `docker compose config` and avoid sharing output containing sensitive environment values.
- [ ] Know the scoping of `ARG` around `FROM` and within multi-stage Dockerfiles.
- [ ] Never use `ARG`/`ENV` to pass secrets; use BuildKit secrets for builds and runtime secrets for applications when needed.
- [ ] Know when to run `docker compose build`, `up --build`, recreate containers, and preserve volume data.

**Question 1:** A Dockerfile has `ARG BUILD_LABEL=old` and `RUN echo "$BUILD_LABEL" > /opt/build-label`. Compose passes `BUILD_LABEL=new` via `build.args` and rebuilds. The container is not given a `BUILD_LABEL` runtime variable. How do reading `/opt/build-label` and running `printenv BUILD_LABEL` differ? **The file contains `new`, while the runtime variable does not exist.**

**Question 2:** The same image is used in dev and staging; only `DATABASE_HOST` differs. Should you build two images using `ARG DATABASE_HOST`? **Usually no**: supply `DATABASE_HOST` at runtime so the same image can be reused without baking environment-specific config into the artifact.

**Question 3:** A pipeline needs a token to download private dependencies during the build step. Is `build.args.TOKEN` safe? **Not an appropriate choice.** Use a supported BuildKit secret/credential mechanism and ensure the token is never written to layers, logs, or artifacts.

When designing Compose configurations, decide **when a value is needed** before choosing the syntax. `build.args` builds the right image; `environment` and `env_file` run the right container; interpolation sources keep configuration reusable across environments. Keeping these three responsibilities separate produces stacks that build consistently, run flexibly, and avoid leaking sensitive data.
