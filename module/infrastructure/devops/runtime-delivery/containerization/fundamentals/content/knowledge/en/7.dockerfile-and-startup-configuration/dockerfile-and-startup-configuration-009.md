# Writing Dockerfiles and Startup Configuration

## Distinguishing Build-time ARG from Default Runtime ENV

`ARG` and `ENV` both declare variables in a Dockerfile, yet they serve two different stages. `ARG` supplies values for the image build process: selecting a base image version, configuring compilation steps, or passing parameters to a build command. `ENV` declares environment variables stored in the image configuration that become defaults when a container runs. `ENV` values can be overridden via runtime configuration such as `docker run -e`, Compose, or an orchestrator.

Properly distinguishing these two instructions helps keep images reproducible and reusable across environments. Teams can use `ARG` to choose a toolchain or build mode, while using `ENV` for runtime defaults the application needs. Values that vary across development, staging, and production should normally be supplied at container startup. Secrets require dedicated management mechanisms and should never be hardcoded into `ARG` or `ENV` in a Dockerfile.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Understanding the lifecycle of `ARG` and `ENV` variables helps build fit-for-purpose images, avoid baking environment-specific config into images, and safeguard sensitive data across the build/deploy pipeline.

### 1. Two phases: building the image and running the container

The containerization flow can be divided into two main phases:

1. **Build:** Docker reads the Dockerfile, pulls the base image, executes instructions like `RUN`, `COPY`, and `ADD`, and creates the image configuration along with filesystem layers. Build argument values can influence base image selection, build commands, or artifact contents.
2. **Run:** the container engine creates a container from the image, sets up the filesystem, networking, namespaces, and resource limits, and launches the process. `ENV` variables saved in the image are provided as the default environment for the process; deployers can override them.

```mermaid
flowchart TD
    D[Dockerfile] --> A[ARG: build parameter]
    A --> B[Build steps: FROM, RUN, COPY...]
    B --> I[Image: layers and image configuration]
    I --> R[Docker run / Compose / orchestrator]
    R --> E[Default ENV from image]
    R --> O[Runtime overrides: -e, env_file, platform config]
    E --> P[Container process]
    O --> P
```

`ARG` exists within the scope of a build stage per Dockerfile rules. `ENV` is persisted in the image configuration and remains effective when containers are created, unless overridden. Hence, two variables sharing the same name can still hold different values across the two phases.

### 2. `ARG`: build-only variables

`ARG` declarations take the form:

```dockerfile
ARG NAME
ARG NAME=default-value
```

Values can be supplied at build time via `--build-arg`:

```bash
docker build \
  --build-arg NAME=release \
  -t example/app:1.0 .
```

If the Dockerfile declares a default value, the build uses that default when the corresponding argument is omitted. If `ARG NAME` is declared without a default and `--build-arg` is not passed, the variable evaluates to empty when used. Provide sensible defaults for parameters that have reasonable defaults, while avoiding defaults tied to specific deployment environments.

Example:

```dockerfile
FROM alpine:3.20
ARG BUILD_MODE=release
ARG APP_VERSION=1.0.0

RUN echo "Build mode: ${BUILD_MODE}" \
    && echo "App version: ${APP_VERSION}"
```

Build with defaults:

```bash
docker build -t demo-app:1.0 .
```

Build with overridden values:

```bash
docker build \
  --build-arg BUILD_MODE=debug \
  --build-arg APP_VERSION=1.1.0-rc1 \
  -t demo-app:1.1-rc1 .
```

In instructions supporting variable substitution, Docker uses the `ARG` value declared at the appropriate scope. Inside shell-form `RUN`, the variable can also be read by the shell as a build-step environment variable. `ARG` does not automatically become a default environment variable inside containers after the image is built.

### 3. Scope of `ARG` and declaration placement

Where `ARG` is declared determines its scope of availability.

#### 3.1. `ARG` before `FROM`

An `ARG` declared before a `FROM` instruction lies in the global scope of the Dockerfile section preceding the stages. It can be used for variable substitution in `FROM`, such as selecting a base image version. However, that global declaration is not automatically available inside `RUN`, `COPY`, or other instructions within a stage.

```dockerfile
ARG NODE_VERSION=22
FROM node:${NODE_VERSION}-alpine AS build

# Global NODE_VERSION is not yet brought into stage scope.
# Redeclare it if needed inside stage instructions.
ARG NODE_VERSION
RUN node --version
```

`ARG NODE_VERSION` after `FROM` brings the globally declared value into stage scope. You can pass a different value at build time:

```bash
docker build --build-arg NODE_VERSION=20 -t web-app:node20 .
```

#### 3.2. `ARG` inside a stage

When declared after `FROM`, an `ARG` is effective from the point of declaration onward within that stage. Preceding instructions cannot access it.

```dockerfile
FROM alpine:3.20

RUN echo "This command runs before BUILD_FLAVOR is declared"

ARG BUILD_FLAVOR=standard
RUN echo "Building flavor: ${BUILD_FLAVOR}"
```

When there are multiple independent stages, an `ARG` declared in one stage does not automatically appear in another stage. Redeclare the same name in each stage that needs it. A stage created from an earlier stage via `FROM previous-stage` can inherit `ARG` values declared in the parent stage according to Dockerfile stage inheritance rules.

#### 3.3. Multiple stages and redeclaration

Multi-stage Dockerfile example:

```dockerfile
ARG GO_VERSION=1.23

FROM golang:${GO_VERSION}-alpine AS build
ARG GO_VERSION
ARG BUILD_TAG=release
WORKDIR /src
COPY . .
RUN echo "Go version: ${GO_VERSION}; tag: ${BUILD_TAG}" \
    && go build -o /out/service ./cmd/service

FROM alpine:3.20 AS runtime
ARG APP_RELEASE
WORKDIR /app
COPY --from=build /out/service /app/service
LABEL org.opencontainers.image.version=${APP_RELEASE}
ENTRYPOINT ["/app/service"]
```

Global `GO_VERSION` is used in `FROM`, then redeclared inside the `build` stage for use in `RUN`. `BUILD_TAG` belongs only to the build stage. `APP_RELEASE` is declared in the runtime stage because the label in that stage needs its value. If the same `ARG` is needed across multiple independent stages, redeclare it in each stage.

### 4. `ENV`: default environment variables in images and containers

`ENV` declarations take the form:

```dockerfile
ENV NAME=value
```

Multiple pairs can be declared in one instruction:

```dockerfile
ENV APP_ENV=production \
    APP_PORT=8080 \
    LOG_LEVEL=info
```

`ENV` values are stored in the image configuration. When creating a container from the image, Docker injects them into the process environment unless overridden by the deployer. `ENV` can also be used for variable substitution in subsequent Dockerfile instructions.

Example:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . /app

ENV APP_ENV=production \
    APP_PORT=8080 \
    PYTHONUNBUFFERED=1

CMD ["python", "app.py"]
```

Run container with defaults:

```bash
docker run --rm my-python-app:1.0
```

Override variables at runtime:

```bash
docker run --rm \
  -e APP_ENV=staging \
  -e APP_PORT=9090 \
  my-python-app:1.0
```

The process inside the container receives `APP_ENV=staging` and `APP_PORT=9090`; other variables like `PYTHONUNBUFFERED` continue using the image default unless overridden elsewhere.

### 5. Overriding `ENV` at runtime

Docker supports several ways to supply environment variables when creating a container:

| Method | Example | Purpose |
|---|---|---|
| `-e KEY=value` | `docker run -e APP_ENV=staging image` | Override a specific value |
| `-e KEY` | `docker run -e APP_ENV image` | Inherit value from the client's environment if set |
| `--env-file` | `docker run --env-file app.env image` | Load multiple variables from a file |
| Compose `environment` | `environment: APP_ENV: staging` | Declare environment per service |
| Compose `env_file` | `env_file: app.env` | Load environment file for a service |
| Orchestrator | Kubernetes `env`, ConfigMap, or Secret | Supply configuration per workload and deployment environment |

Example `app.env` file:

```dotenv
APP_ENV=staging
APP_PORT=9090
LOG_LEVEL=debug
```

Run:

```bash
docker run --rm \
  --env-file app.env \
  my-python-app:1.0
```

Values passed at runtime override image `ENV` defaults for matching variable names. Standardize configuration sources so the same variable is not set inconsistently across multiple places. During troubleshooting, `docker inspect` can reveal container environment config, though its output must be protected as it may contain sensitive data.

### 6. Direct comparison of `ARG` and `ENV`

| Criterion | `ARG` | `ENV` |
|---|---|---|
| Primary phase | Image build | Build and runtime |
| Declaration | `ARG NAME=default` | `ENV NAME=value` |
| Supplied via CLI | `docker build --build-arg NAME=value` | Do not use `--build-arg` to directly override runtime ENV |
| Present in default container env? | Not automatically | Yes |
| Saved in image configuration as env var? | No | Yes |
| Scope | Global before `FROM` or per build stage | Effective from declaration point and saved in final stage image |
| Runtime override | Not a runtime configuration mechanism | Yes, via `docker run -e`, env file, or orchestrator |
| Best suited for | Toolchain versions, build modes, compiler flags | Default ports, default app modes, non-secret configuration |

A practical way to remember: `ARG` answers "which options should build the image?", whereas `ENV` answers "what default environment values will the container receive when running?".

### 7. Using the same name for `ARG` and `ENV`

You can use `ARG` to supply the default value for an `ENV`, understanding that from the `ENV` declaration onward, the environment variable value is persisted into the image. Example:

```dockerfile
FROM alpine:3.20

ARG APP_MODE=production
ENV APP_MODE=${APP_MODE}

CMD ["sh", "-c", "echo APP_MODE=$APP_MODE"]
```

Build with default:

```bash
docker build -t mode-demo:default .
docker run --rm mode-demo:default
```

Build with another value:

```bash
docker build --build-arg APP_MODE=staging -t mode-demo:staging .
docker run --rm mode-demo:staging
```

The second image stores `APP_MODE=staging` as the default ENV. It can be overridden again at runtime:

```bash
docker run --rm -e APP_MODE=development mode-demo:staging
```

Once a variable with the same name is declared via `ENV`, the `ENV` value takes precedence for subsequent instructions and the runtime environment; passing `--build-arg APP_MODE=...` does not automatically override an already-declared `ENV`. If a build arg should seed a default ENV, place `ARG` before `ENV` and perform the assignment explicitly as shown.

Avoid using this pattern for every setting. If `APP_MODE` must differ between staging and production while the image itself should stay identical, give `ENV` a neutral default or omit the default, and inject the value via `docker run -e` or the deployment platform. If a build arg changes an `ENV` value, environments can accidentally receive different images even from identical source code.

### 8. Impact on caching and build reproducibility

Build arguments can affect caching for build steps that consume them. When an `ARG` value changes, steps depending on that value may need to re-run. Place `ARG` declarations close to the step that uses them when possible, so changing a parameter does not invalidate cache for unrelated earlier steps.

Example:

```dockerfile
FROM alpine:3.20
WORKDIR /app
COPY package-list.txt .
RUN apk add --no-cache $(cat package-list.txt)

ARG BUILD_LABEL=local
COPY src/ ./src/
RUN echo "Build label: ${BUILD_LABEL}" > /app/build-info.txt
```

Changing `BUILD_LABEL` does not necessarily rerun the earlier package installation step if that step does not depend on the variable. However, exact caching behavior depends on the Dockerfile, builder, and inputs to each instruction.

Principles for reproducible builds:

- Set explicit defaults for environment-independent build parameters.
- Record important build arg values in metadata/artifacts to trace build versions.
- Pin base image and dependency versions per project policy.
- Avoid constantly changing values like current timestamps unless truly required, as they break caching and reduce reproducibility.
- Separate runtime configuration from build parameters if intending to promote the same image across multiple environments.

`ARG` values may appear in build metadata, image history, cache, or provenance depending on the builder and usage. Never treat `ARG` as a secret channel simply because it does not become a default container ENV.

### 9. Do not use `ARG` or `ENV` to pass secrets

Never pass passwords, access tokens, private keys, or credentials via `ARG` or `ENV` in a Dockerfile. Values can be stored in metadata, build history, image configuration, logs, or cache, or read by anyone with permission to inspect the image/container. Unsetting or deleting a variable in a later layer does not guarantee removing data written to an earlier layer.

With BuildKit, use a secret mount for data needed only during a build step:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
RUN npm run build
```

Pass the secret at build time:

```bash
docker build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t web-app:1.0 .
```

A secret mount supplies the content only to the instruction that needs it and does not store the secret as part of a normal layer. You must still ensure the build command does not copy the secret into output directories or print it into logs.

At runtime, use a secret manager, Docker secrets in an appropriate mode, or the orchestrator's secret mechanism. With standalone Docker, you can mount a secret file from the host with restricted permissions, while managing lifecycle, file permissions, and backups of the secret source.

### 10. Practical example: running the same image in staging and production

A web application may need a fixed Node.js version at build time, while API endpoints and log levels differ across environments. Dockerfile:

```dockerfile
ARG NODE_VERSION=22
FROM node:${NODE_VERSION}-alpine AS build

WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:${NODE_VERSION}-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    PORT=8080 \
    LOG_LEVEL=info
COPY --from=build /app/dist ./dist
COPY --from=build /app/node_modules ./node_modules
USER node
EXPOSE 8080
CMD ["node", "dist/server.js"]
```

Build the image:

```bash
docker build \
  --build-arg NODE_VERSION=22 \
  -t company/web-app:1.0.0 .
```

Run in staging:

```bash
docker run -d \
  --name web-staging \
  -e API_BASE_URL=https://api.staging.example.net \
  -e LOG_LEVEL=debug \
  -p 8081:8080 \
  company/web-app:1.0.0
```

Run in production:

```bash
docker run -d \
  --name web-production \
  -e API_BASE_URL=https://api.example.net \
  -e LOG_LEVEL=info \
  -p 8080:8080 \
  company/web-app:1.0.0
```

Both containers use the exact same image digest while receiving different endpoints and log levels. `NODE_VERSION` only influences the build phase and base image selection; `NODE_ENV` and `PORT` are runtime defaults from the image; `API_BASE_URL` is supplied at run time because it is environment-dependent.

### 11. Configuration in Docker Compose

Compose supports variables for interpolating the Compose file as well as declaring container environments. Distinguish variables used to interpolate Compose configuration from variables passed into the container process.

Example:

```yaml
services:
  web:
    build:
      context: .
      args:
        NODE_VERSION: "22"
    image: company/web-app:1.0.0
    environment:
      APP_ENV: staging
      API_BASE_URL: https://api.staging.example.net
    env_file:
      - app.env
```

`build.args` passes build arguments to the Dockerfile. `environment` and `env_file` supply environment variables when the container runs. A `.env` file alongside the Compose file is normally used for interpolating values within the Compose file; it does not automatically inject every variable in that file into the container. To pass variables into the container, declare `environment` or `env_file` under the service.

You can inspect the interpolated configuration with:

```bash
docker compose config
```

The interpolated output may include sensitive configuration values if placed in those files; avoid sending this output to public logs or inappropriate storage.

### 12. Verifying build and runtime values

To verify the difference between `ARG` and `ENV`, run the following checks:

```bash
# View image configuration, including default Env
docker image inspect \
  --format '{{json .Config.Env}}' \
  company/web-app:1.0.0

# Create a container with runtime overrides
docker run -d --name env-check \
  -e LOG_LEVEL=debug \
  company/web-app:1.0.0

# View container environment configuration
docker inspect \
  --format '{{json .Config.Env}}' \
  env-check

# Check actual process environment (if image has suitable tools)
docker exec env-check printenv LOG_LEVEL
```

`docker image inspect` shows `ENV` values stored in the image. `docker inspect` on a container shows the environment configuration applied to that container; `docker exec printenv` inspects the environment of an executed process. If an application modifies its internal environment or an entrypoint spawns child processes with altered environments, inspect the exact process and startup path.

`ARG` is not listed as a default runtime environment variable inside `.Config.Env`. To trace build parameters, use build metadata, provenance, or appropriate artifact labels rather than relying on `printenv` inside a container to check build args.

### 13. Common errors and misconceptions

| Symptom or misconception | Cause | Resolution |
|---|---|---|
| `RUN` does not see `ARG` value | `ARG` was declared after the instruction using it | Declare before the point of use in the same stage |
| `ARG` before `FROM` is unavailable in `RUN` | Global ARG has not been brought into stage scope | Redeclare after `FROM` |
| Second stage cannot see `ARG` | Independent stages do not inherit prior stage ARGs | Redeclare in each stage that needs it or inherit properly from parent stage |
| Passed `--build-arg` but container lacks variable | ARG is not automatically saved as runtime ENV | Use `ENV` for runtime defaults or pass variable at runtime |
| `--build-arg` does not change ENV | ENV with the same name was already declared and takes precedence | Explicitly assign `ENV NAME=${NAME}` after `ARG` if genuinely intending to bake the value into the image |
| Staging and production must build two separate images just for endpoints | Runtime config was baked into build args/ENV inside the image | Supply endpoints via runtime environment or config mounts |
| Secret appears in image history or metadata | Secret was passed via ARG/ENV or written into layers/logs | Use BuildKit secret mounts or a runtime secret manager |
| Compose `.env` does not appear inside container | Confusing Compose interpolation variables with service environment variables | Declare `environment` or `env_file` |
| Image has right ENV but container gets another value | Runtime override overwrote the default ENV | Check `docker run -e`, Compose, platform config, and inspect the container |

### 14. Principles for choosing `ARG` vs. `ENV`

- Use `ARG` for values needed to produce the artifact: base image version, toolchain version, build mode, or compiler flags.
- Use `ENV` for non-secret defaults the application needs at runtime that reasonably belong in the image.
- Use runtime environment/configuration for values varying by deployment environment, such as endpoints, log levels, or feature flags.
- Declare `ARG` before `FROM` when interpolating base images; redeclare after `FROM` if needed inside the stage.
- Declare variables before the first instruction that uses them and pay attention to scope across multiple build stages.
- Keep secrets out of `ARG`, `ENV`, Dockerfiles, image layers, and build logs; use secret mounts and secret managers.
- Promote the same tested image across multiple environments whenever possible; change runtime configuration without rebuilding the artifact.
- Inspect both image configuration and container configuration to confirm the actual applied values.

`ARG` and `ENV` differ in timing and scope. `ARG` controls the build process, while `ENV` stores default values in the image for container processes to receive at runtime. Separating artifact-building parameters from environment configuration enables teams to build reproducible images, promote a single artifact across stages, and manage configuration and secrets safely.
