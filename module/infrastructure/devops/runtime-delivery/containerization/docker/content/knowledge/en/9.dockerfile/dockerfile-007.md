# ARG at Build Time and ENV in Image Configuration

In a Dockerfile, both `ARG` and `ENV` appear to be ways of declaring variables. However, these two instructions serve **two different moments in time**. `ARG` primarily accepts parameters for **building the image**, while `ENV` sets environment variables **stored in the image configuration** that remain available when running a container, unless overridden.

Confusing them leads newcomers into situations like: building with `--build-arg APP_MODE=production` yet not seeing `APP_MODE` when the container runs; overriding an env variable during `docker run` only to discover packages were installed under a different build-time setting; or putting passwords into `ARG` assuming the value vanishes completely after the build.

This lesson belongs to the **Dockerfile** chapter of the Docker module. It focuses on the scope and lifecycle of `ARG`/`ENV`, and how they affect Dockerfiles, BuildKit, image layers, caching, Compose, and supply chain security.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **build-time** parameters from **image/runtime** configuration, picking `ARG` or `ENV` for the right purpose.
2. Pass values with `docker build --build-arg`, understand defaults, and understand how `ARG` scope changes before vs. after `FROM`.
3. Explain how `ENV` persists in image metadata, is available to subsequent build steps, and is inherited when running containers.
4. Understand the relationship between `ARG`, `ENV`, multiple stages, special BuildKit variables, and build caching.
5. Verify behavior using `docker image inspect`, `docker run -e`, `docker history`, and a hands-on Dockerfile.
6. Avoid putting secrets into `ARG` or `ENV`; use BuildKit secret mounts and appropriate runtime secret delivery mechanisms.

## 1. Two phases: building the image and running the container

A Dockerfile is a recipe for creating an image. During build, Docker/BuildKit processes `FROM`, `RUN`, `COPY`, and other instructions to produce filesystem layers and image config. Later, Docker Engine uses the image to create containers, applying additional runtime settings like ports, networks, volumes, environment variables, or resource limits.

```mermaid
flowchart LR
    A["Dockerfile"] --> B["docker build / BuildKit"]
    BA["--build-arg KEY=value"] --> B
    B --> I["Image: layers + image config"]
    I --> R["docker run / Compose"]
    RE["-e KEY=value / environment"] --> R
    R --> C["Running container"]
```

In the diagram above:

- `ARG` feeds data into the **build**. Its value does not automatically appear as an environment variable inside containers created from the image.
- `ENV` is a Dockerfile instruction saved into **image config**. Subsequent `RUN` steps can read that variable; when a container runs, the variable is normally supplied to container processes.
- Variables passed at runtime via `docker run -e` or Compose `environment` can override `ENV` defaults for a specific container; they do not modify the built image.

### Quick comparison table

| Criterion | `ARG` | `ENV` |
| --- | --- | --- |
| Primary purpose | Parameterize the build process | Set environment for later build steps and runtime defaults |
| Declaration | `ARG NAME[=default]` | `ENV NAME=value` |
| Passing value from build command | `docker build --build-arg NAME=value` | No direct `--env` flag for Dockerfile builds; can be set indirectly via `ARG` then `ENV` |
| Readable by subsequent `RUN` steps? | Yes, **within the stage scope** where `ARG` is active | Yes, from the `ENV` declaration onward |
| Persists in image config after build? | **Not automatically** in `Config.Env` | **Yes**, in `Config.Env` |
| Present as env var on `docker run`? | No, unless promoted to `ENV` or passed at runtime | Yes, unless overridden |
| Overridable with `docker run -e`? | Does not change parameters already used at build time | Overrides the container's ENV value |
| Impact on cache/layers? | Can change outputs and cache keys of dependent steps | Modifies metadata and can affect subsequent build steps |
| Safe for storing secrets? | **No** | **No** |

**Distinguish "absent from `Config.Env`" from "leaves no trace."** An `ARG` value can still appear in build history, provenance, logs, cache, or files written by a `RUN` command. Thus `ARG` is **not a secret-protection mechanism**.

## 2. `ARG`: variables for the image build process

Simple example:

```dockerfile
FROM alpine:3.21
ARG BUILD_CHANNEL=dev
RUN printf 'Building channel: %s\n' "$BUILD_CHANNEL"
```

If built without passing a value:

```bash
docker build -t arg-demo:dev .
```

The `RUN` step uses the default `dev`. If passing an argument:

```bash
docker build --build-arg BUILD_CHANNEL=staging -t arg-demo:staging .
```

The `RUN` step receives `staging`. Note that `--build-arg` is an **input to a single build invocation**; it does not set a permanent environment variable on the host or on future containers.

### Definitions with and without defaults

```dockerfile
ARG CHANNEL=dev
ARG BUILD_NUMBER
```

- `CHANNEL` defaults to `dev` if the build command omits a new value.
- `BUILD_NUMBER` has no default; if omitted, it is typically treated as unset/empty in shell contexts.
- Passing `--build-arg CHANNEL=release` overrides the `ARG` default for that build.
- Multiple arguments can be passed by repeating `--build-arg`.

```bash
docker build \
  --build-arg CHANNEL=release \
  --build-arg BUILD_NUMBER=42 \
  -t app:release .
```

Not every environment variable in your terminal is automatically sent into the Docker build. Distinguish host variables, `--build-arg` flags, and build-step environment variables. To avoid depending on shell state, pass values explicitly.

### `ARG` does not automatically become runtime ENV

Given this Dockerfile:

```dockerfile
FROM alpine:3.21
ARG BUILD_CHANNEL=dev
CMD ["sh", "-c", "echo BUILD_CHANNEL=${BUILD_CHANNEL:-unset}"]
```

When built with `--build-arg BUILD_CHANNEL=release` and run, `CMD` typically outputs `BUILD_CHANNEL=unset`. Reason: at container runtime, Docker does not carry `BUILD_CHANNEL` into the environment; `ARG` is scoped only to the build.

You can write file contents based on `ARG` inside `RUN`, and **that file content remains in the image if saved to a layer**. That still does not make the `ARG` variable itself a runtime environment variable.

## 3. `ENV`: defaults persisted inside the image

The `ENV` instruction stores a key–value pair in the image configuration:

```dockerfile
FROM alpine:3.21
ENV APP_MODE=development
ENV LOG_LEVEL=info
RUN echo "Building in mode=$APP_MODE"
CMD ["sh", "-c", "echo APP_MODE=$APP_MODE LOG_LEVEL=$LOG_LEVEL"]
```

During build, `RUN` sees `APP_MODE` because `ENV` precedes it. When the container runs, `APP_MODE` and `LOG_LEVEL` also appear in the default environment.

```bash
docker build -t env-demo:1.0 .
docker run --rm env-demo:1.0
docker run --rm -e APP_MODE=production env-demo:1.0
```

The first run uses the default `APP_MODE=development`. The second run overrides it to `APP_MODE=production` **for that container**, while the image config retains its original default.

`ENV` also supports multiple assignments:

```dockerfile
ENV APP_MODE=development LOG_LEVEL=info
```

Prefer the `ENV KEY=value` syntax over the legacy space-separated form, as it is clearer and avoids confusion when declaring multiple variables.

### Where does Docker store `ENV`?

Inspect the image directly:

```bash
docker image inspect env-demo:1.0 \
  --format '{{json .Config.Env}}'
```

If you run a container from the image and override a value at runtime, inspect the container configuration:

```bash
docker run -d --name env-check -e APP_MODE=production \
  env-demo:1.0 sleep 60

docker inspect env-check --format '{{json .Config.Env}}'
docker rm -f env-check
```

Note: because the example Dockerfile defines `CMD`, passing `sleep 60` after the image name in `docker run` **overrides `CMD`**, as the image has no separate `ENTRYPOINT`. This keeps the container alive long enough to inspect. Never run cleanup commands named `env-check` blindly on production resources.

### `ENV` is also present in subsequent build steps

```dockerfile
FROM alpine:3.21
ENV CACHE_DIR=/tmp/cache
RUN mkdir -p "$CACHE_DIR"
```

`CACHE_DIR` is passed to the shell in `RUN` because `ENV` appears earlier. `ENV` variables can be inherited by later stages if those stages build on top of the stage defining the ENV; independent stages do not automatically receive ENVs from other stages.

**Do not confuse `ENV` with runtime-only configuration.** `ENV` bakes a value **into the image**. Sensitive or environment-specific values like passwords, private keys, or tokens should not be baked here; inject them from the deployment environment through appropriate secret mechanisms.

## 4. Full hands-on lab: build once, run with multiple configurations

The experiment below needs no source code outside the Dockerfile. It only needs Docker Engine or Docker Desktop running Linux containers, able to pull `alpine:3.21` if not already cached.

Create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

ARG ALPINE_VERSION=3.21
FROM alpine:${ALPINE_VERSION}

# Redeclare to use global ARG inside this stage's instructions.
ARG ALPINE_VERSION
ARG BUILD_CHANNEL=dev

# ENV becomes a runtime default of the image.
ENV APP_MODE=development

WORKDIR /app

# Intentionally persist build parameters into a file to illustrate the difference
# between ARG values and effects written by RUN into a layer.
RUN printf 'base=%s\nchannel=%s\n' \
    "$ALPINE_VERSION" "$BUILD_CHANNEL" > /app/build-info.txt

# Use shell to expand variables at container startup.
CMD ["sh", "-c", "echo \"APP_MODE=$APP_MODE BUILD_CHANNEL=${BUILD_CHANNEL:-unset}\"; cat /app/build-info.txt"]
```

Explanation:

- `ARG ALPINE_VERSION` before `FROM` allows selecting the base image tag.
- `ARG ALPINE_VERSION` is redeclared inside the stage so `RUN` can read it.
- `BUILD_CHANNEL` is a stage-local ARG; it controls file content written at build time.
- `ENV APP_MODE=development` is saved in image config and provided to containers.
- `CMD` invokes a shell so variables expand when the app runs. If using exec form like `CMD ["echo","$APP_MODE"]`, `$APP_MODE` is **not automatically expanded by Docker**, since no shell runs.

### Step 1. Build with default values

```bash
docker build -t arg-env-lab:dev .
docker run --rm arg-env-lab:dev
```

Output looks like:

```text
APP_MODE=development BUILD_CHANNEL=unset
base=3.21
channel=dev
```

`channel=dev` comes from the **file created during a `RUN` step**, not a runtime variable. Meanwhile, `BUILD_CHANNEL=unset` on the first line shows that the ARG value was not automatically carried into the container environment.

### Step 2. Pass an ARG at build time

```bash
docker build \
  --build-arg BUILD_CHANNEL=qa \
  -t arg-env-lab:qa .

docker run --rm arg-env-lab:qa
```

Output looks like:

```text
APP_MODE=development BUILD_CHANNEL=unset
base=3.21
channel=qa
```

Thus the ARG value altered **build behavior** and changed the file inside the new image, yet still did not become an automatic runtime environment variable.

### Step 3. Override ENV at runtime

```bash
docker run --rm -e APP_MODE=production arg-env-lab:qa
```

Output looks like:

```text
APP_MODE=production BUILD_CHANNEL=unset
base=3.21
channel=qa
```

`APP_MODE` changed for that run; `build-info.txt` still holds the value written at build time. Runtime overrides **do not re-run `RUN`** or rebuild the image.

### Step 4. Compare image metadata

```bash
docker image inspect arg-env-lab:qa \
  --format '{{json .Config.Env}}'

docker image inspect arg-env-lab:qa \
  --format '{{json .Config.Cmd}}'

docker image history arg-env-lab:qa
```

You see `APP_MODE=development` inside `Config.Env`, with no `BUILD_CHANNEL=qa` stored in `Config.Env`. In this lab, the ARG value was deliberately written into `/app/build-info.txt`; therefore a trace still exists in the image filesystem.

**Experimental conclusion:** `ARG` is input for producing **image contents**; `ENV` is part of **image configuration** and serves as runtime defaults. Both can influence a build, but their persistence after the build differs.

## 5. `ARG` before and after `FROM`: scoping differences

This is one of the most common Dockerfile pitfalls. An `ARG` declared **before the first `FROM`** has global scope for `FROM` lines; it does not automatically become readable inside each stage of the Dockerfile.

Example:

```dockerfile
ARG ALPINE_VERSION=3.21
FROM alpine:${ALPINE_VERSION}

# In this stage, ARG ALPINE_VERSION has not been redeclared yet.
RUN echo "value=${ALPINE_VERSION:-not-set}"
```

On the `FROM` line, the Dockerfile builder resolves `ALPINE_VERSION` to select the base image. Yet in `RUN`, a variable named `ALPINE_VERSION` not redeclared inside the stage will be empty/unset. Fix:

```dockerfile
ARG ALPINE_VERSION=3.21
FROM alpine:${ALPINE_VERSION}

ARG ALPINE_VERSION
RUN echo "Base tag: $ALPINE_VERSION"
```

Redeclaring `ARG ALPINE_VERSION` inside the stage **consumes the value** already determined in global scope, including any `--build-arg` override. You do not need to repeat the default if you want the global value. Assigning a different default inside the stage makes logic harder to read; prefer a single clear source of defaults.

### Scope in multi-stage builds

```dockerfile
ARG ALPINE_VERSION=3.21

FROM alpine:${ALPINE_VERSION} AS base
ARG ALPINE_VERSION
ARG BUILD_CHANNEL=dev
RUN echo "Base=$ALPINE_VERSION channel=$BUILD_CHANNEL"

# Stage inheriting from stage base.
FROM base AS child
RUN echo "Inherited build channel=$BUILD_CHANNEL"

# Independent stage: does not automatically inherit ARG from stage base.
FROM alpine:${ALPINE_VERSION} AS independent
ARG ALPINE_VERSION
ARG BUILD_CHANNEL
RUN echo "Independent base=$ALPINE_VERSION channel=${BUILD_CHANNEL:-unset}"
```

Rules:

1. An `ARG` takes effect from **its declaration point onward** within a stage.
2. A stage starting with `FROM base` inherits ARGs already declared/consumed in stage `base`.
3. A stage starting from another image **does not automatically inherit** ARGs declared in an earlier independent stage; redeclare them where needed.
4. Global ARGs before `FROM` work in `FROM` lines, but must be redeclared inside a stage to be used in `RUN`.

Pay close attention when copying multi-stage Dockerfiles: a variable present in a build stage will not appear in the final runtime stage. This is often **desirable**, especially to avoid carrying build values into the final image.

## 6. `ARG` and `ENV` with the same name: which wins?

Example:

```dockerfile
FROM alpine:3.21

ARG APP_MODE=dev
ENV APP_MODE=production

RUN echo "During build: $APP_MODE"
CMD ["sh", "-c", "echo Runtime: $APP_MODE"]
```

In the `RUN` step after `ENV`, the shell sees `production`. At runtime, containers also default to `production`. Even when building with `--build-arg APP_MODE=staging`, `ENV APP_MODE=production` sets the environment value used by subsequent steps.

If you want to **intentionally promote** an ARG into an image ENV:

```dockerfile
FROM alpine:3.21

ARG APP_MODE=development
ENV APP_MODE=$APP_MODE
CMD ["sh", "-c", "echo APP_MODE=$APP_MODE"]
```

When building:

```bash
docker build --build-arg APP_MODE=staging -t promoted-env:staging .
docker run --rm promoted-env:staging
```

The new image keeps `APP_MODE=staging` as its default ENV. This is a **deliberate promotion of a build-time value into runtime config**.

### When should and shouldn't you do this?

Suitable when setting **non-sensitive** defaults truly tied to the image, such as:

- Version of packaged data/assets.
- Default application mode that the organization wants shipped with the image.
- Application metadata needed by runtime processes (having reviewed sensitivity and overridability).

Unsuitable for build proxies, dependency access tokens, passwords, or keys. Those values must never become `ENV` in an image.

**Recommendation:** environment-specific settings like database hostnames, API URLs, and log levels should be supplied at **runtime** rather than forcing teams to rebuild an image per environment. That supports **build once, deploy the same tested image everywhere**.

## 7. Docker Compose: `build.args` vs. `environment`

Compose is often where confusion surfaces most clearly, because YAML holds both build-time variables and runtime variables.

Suppose we use the Dockerfile from the hands-on lab. File `compose.yaml`:

```yaml
services:
  lab:
    build:
      context: .
      args:
        ALPINE_VERSION: ${ALPINE_VERSION:-3.21}
        BUILD_CHANNEL: ${BUILD_CHANNEL:-dev}
    image: arg-env-compose:demo
    environment:
      APP_MODE: ${APP_MODE:-production}
```

Run:

```bash
docker compose config
docker compose up --build
```

Explanation:

- `build.args` passes values **to the image build process**; equivalent in purpose to `docker build --build-arg`.
- `environment` sets environment variables **for created containers**, overriding image `ENV` defaults if names match.
- `${NAME:-default}` is **Docker Compose variable interpolation** from the invoking shell environment and/or Compose env files, not a Dockerfile `ARG` instruction.
- `env_file` on a Compose service provides **runtime** variables to the container; it does not populate `build.args`.
- Changing Compose `environment` may require only recreating the container, whereas changing `build.args` requires rebuilding the image for the build result to change.

In real projects, distinguish three places: the `.env` file Compose uses for YAML interpolation, `build.args` sent to the builder, and `environment`/`env_file` supplied to container runtime. Do not treat them as one unified variable store.

**Security:** `docker compose config` prints interpolated variable values, including misconfigured sensitive data. Never paste its raw output into public issues or public pipeline logs.

### Reusing one image across environments

A common deployment pattern:

- CI builds a tested image and pushes it to a registry with clear tags/digests.
- Staging and production pull the **exact same image digest**.
- Each environment provides `APP_MODE`, service URLs, resources, mounts, and secrets at runtime.
- Never use `ARG` for values that must change once a container is created.

This supports release traceability and prevents "staging and production both say version 1.0 yet are actually two different images with different hardcoded configs."

## 8. BuildKit caching and changing variable values

Dockerfiles and BuildKit use caching to avoid re-running steps whose inputs haven't changed. `ARG` and `ENV` can affect caching, though not by a simplistic rule like "every ARG change rebuilds every layer."

Consider:

```dockerfile
FROM alpine:3.21

ARG BUILD_CHANNEL=dev
RUN echo "Packaging channel=$BUILD_CHANNEL" > /channel.txt

COPY app.sh /app.sh
CMD ["/bin/sh", "/app.sh"]
```

If `BUILD_CHANNEL` changes from `dev` to `qa`, the `RUN` step consumes that value so its output and related cache change. Subsequent steps depending on prior results may also need to rebuild. Steps independent of the changed input may still hit cache, depending on build graph structure and builder analysis.

`ENV` is also image metadata; if an ENV used in later steps changes, subsequent `RUN` commands can see different values and produce different filesystems.

### Organizing instructions to leverage caching

For Node.js apps, a common pattern is:

```dockerfile
FROM node:22-alpine

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY . .
CMD ["node", "server.js"]
```

The dependency install step sits before copying full app code so it stays cached when only source code changes and the lockfile stays the same.

If an `ARG` is only needed in final packaging steps, declare and use it near where it's needed rather than placing volatile values before slow package-install steps unnecessarily.

**Distinguish caching from runtime ENV:** overriding `APP_MODE` via `docker run -e` does not trigger a Docker rebuild or cache invalidation; it changes configuration for a **run**, not a build.

## 9. Special ARGs for multi-platform builds

BuildKit provides several predefined build arguments, commonly:

| Name | Meaning |
| --- | --- |
| `BUILDPLATFORM` | Platform where the builder is executing the build |
| `BUILDOS` / `BUILDARCH` / `BUILDVARIANT` | OS, CPU, and variant components of the build platform |
| `TARGETPLATFORM` | Target platform of the image being built |
| `TARGETOS` / `TARGETARCH` / `TARGETVARIANT` | Components of the target platform |

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM alpine:3.21 AS tools

ARG TARGETPLATFORM
ARG TARGETARCH

RUN echo "Target: $TARGETPLATFORM (arch=$TARGETARCH)"
```

These automatic build arguments exist in Dockerfile global scope under BuildKit; to read them in `RUN` commands inside a stage, declare them via `ARG` in that stage.

Select the target platform from the command line:

```bash
docker buildx build --platform linux/amd64 -t demo-platform:amd64 .
```

This command illustrates the platform flag; actual ability to build and run a given platform depends on the builder, host machine, emulation, and Buildx driver. Do not treat `ARG TARGETARCH` as magic that converts AMD64 native code into ARM64: compiled code and dependencies must genuinely support the chosen target platform.

## 10. Why never store passwords in `ARG` or `ENV`?

Neither `ARG` nor `ENV` is a secure credential channel.

### Risk of using `ENV`

```dockerfile
# DO NOT DO IN PRODUCTION
ENV DATABASE_PASSWORD=super-secret-value
```

The value persists in image configuration and can be read with `docker image inspect` or inspected in the container environment. Anyone permitted to pull the image or read container config can see it.

### Risk of using `ARG`

```dockerfile
# DO NOT DO IN PRODUCTION
ARG API_TOKEN
RUN curl -H "Authorization: Bearer $API_TOKEN" https://example.invalid/api
```

Assuming `ARG` disappears after the build and is therefore safe is false. The value can leak through image history, build metadata/provenance, cache, CI logs, scripts, or files written during build steps. With remote builders or CI systems, even more systems handle that metadata.

### Use BuildKit secret mounts when builds need secrets

Example Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=package_token \
    test -s /run/secrets/package_token && \
    echo "Build step can access the supplied secret"
```

Build command:

```bash
docker build --secret id=package_token,env=PACKAGE_TOKEN -t secret-demo:lab .
```

With this syntax, the builder reads the secret from the `PACKAGE_TOKEN` env var **of the shell running the build command**, and mounts it temporarily at `/run/secrets/package_token` **only for that `RUN` step**. The secret does not become a filesystem layer in the output image.

For this example to succeed, export `PACKAGE_TOKEN` in your shell before building with a harmless test value or authorized secret source. If empty/unset, `test -s` fails. In the example, the secret is only checked for non-empty presence and **never printed**.

Even so, a secret can still leak if the `RUN` command itself copies it into an image file, prints it to logs, sends it to an untrusted endpoint, or embeds it in an artifact. Secret mounts prevent accidental default persistence; safe handling still depends on your build scripts.

### Runtime secrets

Runtime secrets should be delivered via a secret manager, secret mounts, access-controlled files, or platform-native mechanisms. Runtime env vars may be required by some apps, though they carry risks of leaking into logs, inspect outputs, or support dumps. Never hardcode secrets in Dockerfiles, publicly committed Compose YAML, or shell history.

## 11. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "`ARG` and `ENV` only differ in syntax." | False | They have different purposes and lifecycles |
| "`ARG` passed via `--build-arg` automatically exists in the container." | False | Must be explicitly promoted to `ENV` or supplied at runtime |
| "`ENV` only takes effect when the container runs." | False | It is also active in subsequent build steps |
| "`ARG` before `FROM` works in every `RUN` command." | False | Must redeclare ARG inside each stage that consumes it |
| "Using `ENV NAME=$NAME` after `ARG NAME` makes the build value a runtime default." | True | That intentionally promotes the value into image config |
| "Using `-e NAME=value` modifies the built image." | False | It applies only to the created container configuration |
| "Passing tokens via `ARG` is always safe because Docker omits ARGs from `Config.Env`." | False | Can leak via history, provenance, cache, logs, or files |
| "Changing `ARG` can affect build caching." | True | Depending on steps consuming the value and dependency relationships |
| "A new stage starting from an independent base image inherits all ARGs from earlier stages." | False | ARG scope must be redeclared or inherited from a parent stage |
| "Every interpolated value in `compose.yaml` is an ARG." | False | `build.args` are build inputs; `environment` is runtime |

## 12. Diagnosing ARG/ENV issues in practice

### Issue A: variable exists during build but is empty at runtime

**Symptom:** `RUN echo "$BUILD_CHANNEL"` works, yet `docker run IMAGE env` shows no `BUILD_CHANNEL`.

**Cause:** The value existed only in build-time `ARG` scope.

**Fix:** If the app needs a non-sensitive runtime default, intentionally promote it via `ENV BUILD_CHANNEL=$BUILD_CHANNEL`. If the value varies per environment, pass it via `docker run -e` or Compose `environment` instead of baking it into the image.

### Issue B: variable works in `FROM` yet is empty in `RUN`

**Symptom:** `FROM alpine:${ALPINE_VERSION}` succeeds, yet `RUN echo "$ALPINE_VERSION"` prints empty.

**Cause:** Global-scope ARG defined before `FROM` was not redeclared inside the stage.

**Fix:** Add `ARG ALPINE_VERSION` right after `FROM` in the stage that reads it.

### Issue C: runtime value changed yet built file stays stale

**Symptom:** Running `-e APP_MODE=production` still leaves `/app/build-info.txt` containing `dev`.

**Cause:** The file was created during `RUN` at build time; changing runtime ENV does not re-execute the Dockerfile.

**Fix:** If data must vary per environment, generate it at container startup or supply it via config/volumes; do not mix build-time artifacts with runtime settings.

### Issue D: ARG shadowed by an ENV of the same name

**Symptom:** Build uses `--build-arg APP_MODE=qa`, yet after `ENV APP_MODE=production`, `RUN` sees `production`.

**Cause:** The same-named ENV takes effect in the environment of subsequent build steps.

**Fix:** Use distinct names for build inputs and runtime settings if they mean different things, or assign `ENV APP_MODE=$BUILD_DEFAULT_MODE` explicitly to avoid ambiguity.

### Issue E: edited `compose.yaml` yet image wasn't rebuilt

**Symptom:** Edited `build.args` and started an old container without seeing changes take effect.

**Cause:** `build.args` only apply during builds. Existing images or containers do not automatically change when YAML is edited.

**Fix:** Run `docker compose up --build` or your team's build/recreate workflow; verify the image tag/digest and newly created container.

### Short verification workflow

```bash
# Identify active daemon/context.
docker context show

# Inspect image ENV metadata.
docker image inspect IMAGE --format '{{json .Config.Env}}'

# Inspect ENV config on a specific container.
docker inspect CONTAINER --format '{{json .Config.Env}}'

# Check history to investigate build steps (watch out for sensitive data).
docker image history IMAGE
```

Replace `IMAGE` and `CONTAINER` with real references. Never paste output containing secrets into public channels; in restricted environments collect evidence without exposing sensitive values.

## 13. Self-check exercises

**Exercise 1.** A Dockerfile has `ARG APP_PORT=8080`, then `CMD ["sh","-c","echo $APP_PORT"]`. Built with `--build-arg APP_PORT=9090`. Why won't `9090` necessarily appear when the container runs? How do you fix it if it's a non-sensitive runtime default?

**Exercise 2.** A Dockerfile declares `ARG BASE=alpine:3.21` before `FROM ${BASE}`. Inside `RUN`, `$BASE` is empty. State the fix and explain variable scoping.

**Exercise 3.** An image has `ENV LOG_LEVEL=info`. Staging wants `debug`, production wants `warn`. Do you need to build two images? Write two `docker run` commands using the same image with different log levels.

**Exercise 4.** A build pipeline uses `--build-arg NPM_TOKEN=...` to install private packages. Why is this unsafe even if `docker image inspect` does not show `NPM_TOKEN` in `Config.Env`? State the BuildKit solution.

**Exercise 5.** In Compose, a team updates `APP_MODE` under `environment` without changing `build.args`. Which parts of the image/container change when recreating the service?

**Exercise 6.** A Dockerfile has `ARG CHANNEL=dev`, `ENV CHANNEL=prod`, then `RUN echo "$CHANNEL"`. Predict the output if built with `--build-arg CHANNEL=qa`. How do you keep build and runtime variables from colliding?

### Reference answers

1. `ARG` does not automatically persist at runtime. Use `ARG APP_PORT=8080` then `ENV APP_PORT=$APP_PORT` if the value belongs with the image; or pass `-e APP_PORT=9090` at runtime.
2. Redeclare `ARG BASE` after `FROM` to use it inside the stage.
3. No need for two images. Use `docker run --rm -e LOG_LEVEL=debug IMAGE` and `docker run --rm -e LOG_LEVEL=warn IMAGE` (adjusting commands to the real app).
4. ARG can leak via metadata, history/provenance, logs, or build outputs; use BuildKit `RUN --mount=type=secret` and supply the secret with `docker build --secret`.
5. `environment` affects container configuration at creation time; the image does not need rebuilding if only runtime env changed. Recreate the container / apply Compose config appropriately.
6. `RUN` sees `prod` due to the same-named `ENV`. Use distinct names such as `ARG BUILD_CHANNEL` and `ENV APP_CHANNEL=...`, promoting intentionally only when needed.

## Conclusion

**`ARG` answers "what parameters are needed to build the image?"; `ENV` answers "which default environment variables does the image define for later build steps and running containers?"** The two instructions are related, yet not interchangeable.

When writing Dockerfiles, identify when a variable is needed, its stage scope, runtime overridability, and risks of persisting in layers/metadata/cache. Use `ARG` for non-sensitive build options, `ENV` for application defaults permitted inside the image, supply environment-specific config at runtime, and use dedicated secret mechanisms for credentials. This separation keeps Dockerfiles clear, leverages BuildKit caching better, and lets you deploy the exact same image across environments with stronger control and traceability.
