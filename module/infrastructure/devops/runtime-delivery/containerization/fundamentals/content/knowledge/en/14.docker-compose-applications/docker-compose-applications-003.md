# Declaring Prebuilt Images or Building from a Dockerfile for Each Service

In the **Running Multi-Container Applications with Docker Compose** chapter, every service needs a container image to launch. An image may already be built and distributed from a registry, or created from the project's source code using a Dockerfile. Compose lets you declare either approach independently per service in the same configuration file, so an application can combine prebuilt database and reverse proxy images with locally built application services.

Within the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images and managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on the `image` and `build` fields in Compose, choosing prebuilt images versus Dockerfiles per service, tagging, specifying build contexts, and controlling build/pull operations.

After this lesson, learners will be able to:

- Distinguish services that use a prebuilt image from services built from source.
- Declare `image`, `build`, or both on a service.
- Choose the appropriate build context and Dockerfile for each service.
- Configure build arguments, target stages, platforms, and caching appropriately.
- Control image pulling and building using the Docker Compose CLI.
- Combine self-built application services with platform services retrieved from a registry.
- Protect secrets, SSH credentials, and build contexts during builds.
- Inspect the image used by Compose before creating containers.

## 1. Role of `image` and `build` in a Service

A Compose service describes how to create and run containers. To create a container, Compose needs to know which image to use.

Two key fields:

- **image** specifies the image name, tag, or digest used by the service.
- **build** describes how to build the image from a build context and Dockerfile.

You can declare either field or both:

| Declaration | Meaning |
|---|---|
| `image` only | Use an existing image or pull it from a registry per pull policy |
| `build` only | Build the image from source/context for the service |
| Both `image` and `build` | Build from context and use `image` as the output image name/tag; pull/build behavior is also affected by `pull_policy` |

Compose handles each service individually. For instance, a database can use a published PostgreSQL image while `api` and `worker` are built from Dockerfiles in the repository.

## 2. Using a Prebuilt Image with the `image` Field

When an image has already been built and pushed to a registry, the service only needs an image reference:

~~~yaml
services:
  database:
    image: postgres:16
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD: example-password
    volumes:
      - database-data:/var/lib/postgresql/data

volumes:
  database-data:
~~~

In this example:

- Compose uses the `postgres:16` image.
- There is no build context or Dockerfile for this service.
- If the image is not yet in the local image store, Compose can pull it according to the service's pull policy and Compose version.
- The volume retains database data across container lifecycles.

An image name can be:

- A public image such as `postgres:16`.
- A private image such as `registry.example.com/team/api:1.4.2`.
- An internal image loaded with `docker load`.
- An image referenced by digest to pin exact content.

Example digest reference:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Digests allow immutable references to image content matching the corresponding manifest. In practice, replace the example string with the actual digest provided by the registry.

### When to Choose a Prebuilt Image?

Suitable when:

- The service is infrastructure software released by a vendor, such as a database, message broker, or reverse proxy.
- The image has already gone through the organization's build, scan, and approval pipeline.
- Source code does not live in the deployment repository.
- You want to separate image-building responsibility from stack deployment.
- You need to run a tested image or pin by digest.

There is no need to declare `build` for a service that only consumes an existing image.

## 3. Building an Image from a Dockerfile with the `build` Field

When source code belongs to the project and the image must be built in the Compose workflow, declare `build`:

~~~yaml
services:
  api:
    build: ./api
    ports:
      - "8080:8080"
~~~

The shorthand above tells Compose to use the `./api` directory as the build context. By standard convention, the Dockerfile resides at `./api/Dockerfile`.

The full form explicitly specifies both context and Dockerfile:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    ports:
      - "8080:8080"
~~~

`context` defines the set of files the builder is allowed to reference during the build. `dockerfile` specifies the build instruction file, resolved relative to the build context in standard configurations.

When `image` is omitted, Compose generates a local image name based on the project and service. You can inspect the resulting images after building with:

~~~bash
docker compose images
~~~

If you want a stable image name for release steps or pushing to a registry, also declare `image`.

## 4. Combining `image` and `build` in the Same Service

A service can declare both `build` and `image`:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

In this configuration:

- Compose builds the image from `./api`.
- `image` serves as the name/tag for the output image.
- The image can be used locally and later pushed to a registry according to the release workflow.

When both `image` and `build` are present, Compose's default behavior may attempt to pull the image first and build only if missing, depending on `pull_policy` and the Compose version. To state your intent explicitly, declare `pull_policy`:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:dev
    pull_policy: build
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

`pull_policy: build` instructs Compose to build the image rather than preferring to pull the image reference. For production environments, choose a policy consistent with your release pipeline and do not rely on implicit defaults when both `image` and `build` are present.

If you want to deploy an already-released image, declare only `image` with an approved tag/digest. If you want to build source at the deployment environment, declare `build` with an explicit pull/build policy.

## 5. Combining Multiple Declaration Modes in One Compose File

An application often contains different kinds of services. Example:

~~~yaml
services:
  proxy:
    image: nginx:1.27
    ports:
      - "80:80"
    depends_on:
      - api

  api:
    image: local/catalog-api:dev
    build:
      context: ./services/catalog-api
      dockerfile: Dockerfile
    environment:
      APP_ENV: development
    depends_on:
      - database

  worker:
    build:
      context: ./services/worker
      dockerfile: docker/Worker.Dockerfile
    environment:
      QUEUE_HOST: broker
    depends_on:
      - broker

  database:
    image: postgres:16
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: catalog
      POSTGRES_PASSWORD: local-only-password
    volumes:
      - database-data:/var/lib/postgresql/data

  broker:
    image: redis:7.4

volumes:
  database-data:
~~~

In this example:

- `proxy`, `database`, and `broker` use prebuilt images.
- `api` declares both `image` and `build`, so the built image receives the tag `local/catalog-api:dev`.
- `worker` declares only `build`; Compose assigns a local image name based on project/service.
- Each service can choose its own image provisioning method.

Passwords in the example are strictly for demonstrating syntax. Never store production credentials directly in a Compose file; use secrets or an appropriate secure configuration mechanism.

## 6. Understanding Build Context and Dockerfile Paths

The build context is the directory or data source sent to the builder to process instructions such as `COPY` and `ADD`. It affects:

- Which files the Dockerfile can copy into the image.
- The volume of data transferred to the builder.
- Cache reuse efficiency.
- The risk of accidentally including secrets or unnecessary files in the build.

Example repository structure:

~~~text
project/
  compose.yaml
  services/
    api/
      Dockerfile
      .dockerignore
      pom.xml
      src/
    worker/
      docker/
        Worker.Dockerfile
      .dockerignore
      package.json
      src/
~~~

Compose:

~~~yaml
services:
  api:
    build:
      context: ./services/api
      dockerfile: Dockerfile

  worker:
    build:
      context: ./services/worker
      dockerfile: docker/Worker.Dockerfile
~~~

For the `worker` service, the Dockerfile is at `docker/Worker.Dockerfile`, while the build context is `services/worker`. Therefore, source paths in `COPY` are resolved relative to the context, not the directory containing the Dockerfile.

Example Dockerfile:

~~~dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
COPY src ./src
~~~

These source paths are looked up inside `services/worker`.

### Using `.dockerignore`

Each build context should have an appropriate `.dockerignore`:

~~~text
.git
node_modules
target
build
dist
.env
*.pem
*.key
~~~

Tailor the list to your tech stack and build requirements. `.dockerignore` reduces data sent to the builder, prevents unnecessary files from entering the context, and lowers the risk of accidentally packaging credentials.

Do not exclude a file merely because its name appears in an example; confirm that the Dockerfile does not need that file for the build.

## 7. Selecting a Separate Dockerfile per Service

A repository can contain multiple Dockerfiles:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: services/api/Dockerfile

  worker:
    build:
      context: .
      dockerfile: services/worker/Dockerfile

  scheduler:
    build:
      context: .
      dockerfile: services/scheduler/Dockerfile
~~~

In this example, services share the repository root as the context while selecting different Dockerfiles. This pattern works well when services share source code or libraries within the repository.

However, using the repository root as context sends more files. If services are independent, narrow the context:

~~~yaml
services:
  api:
    build:
      context: ./services/api
      dockerfile: Dockerfile
  worker:
    build:
      context: ./services/worker
      dockerfile: Dockerfile
~~~

Choosing a smaller context speeds up builds, limits the set of files accessible to instructions, and reduces the chance of sending unintended data.

## 8. Passing Build Arguments and Selecting Target Stages

`build.args` passes build arguments into the Dockerfile. Example:

~~~yaml
services:
  api:
    build:
      context: ./api
      args:
        APP_VERSION: "1.4.2"
        BUILD_MODE: "production"
~~~

Dockerfile:

~~~dockerfile
ARG APP_VERSION
ARG BUILD_MODE

FROM node:22-alpine
ARG APP_VERSION
ARG BUILD_MODE

LABEL org.opencontainers.image.version=$APP_VERSION
ENV APP_MODE=$BUILD_MODE
~~~

Build arguments are appropriate for non-sensitive build parameters such as version numbers, compiler flags, or environment labels. Do not use `ARG` or `ENV` to pass passwords, tokens, or private keys; they can appear in metadata or image layers depending on how they are used.

### Selecting a Multi-Stage Target

A Dockerfile can have multiple stages:

~~~dockerfile
FROM golang:1.23 AS builder
WORKDIR /src
COPY . .
RUN go build -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12 AS runtime
COPY --from=builder /out/api /api
ENTRYPOINT ["/api"]
~~~

Compose can select a stage with `build.target`:

~~~yaml
services:
  api:
    build:
      context: ./api
      target: runtime
~~~

If you want to build a separate debug target, you can declare a dedicated service or override pointing to that target. You do not need to modify the Dockerfile just to switch stages when stages are cleanly structured.

## 9. Selecting Platforms for Services and Builds

When deploying on machines with a different CPU architecture than the build machine, pay attention to platform selection.

A service can request a platform:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    platform: linux/arm64
~~~

For built services, you can declare output platforms in the build configuration when supported by the builder:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    build:
      context: ./api
      platforms:
        - linux/amd64
        - linux/arm64
~~~

Multi-platform build capability depends on BuildKit, the builder, and environment configuration. Some platforms require emulation or builders running on the matching architecture. Never assume an image built on `amd64` will run natively on `arm64`.

Check an image's platform:

~~~bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' local/catalog-api:dev
~~~

## 10. Controlling Pull and Build with the Docker Compose CLI

Common CLI commands:

| Command | Purpose |
|---|---|
| `docker compose pull` | Pull images for services that have an image reference |
| `docker compose build` | Build services that have a build configuration |
| `docker compose build api worker` | Build only the specified services |
| `docker compose build --no-cache api` | Build a service without using standard build cache |
| `docker compose build --pull api` | Attempt to pull a newer base image when building |
| `docker compose up -d` | Create/update and run services |
| `docker compose up -d --build` | Build buildable services before starting them |
| `docker compose up -d --no-build` | Do not build images during that `up` invocation |

### Pulling Only Prebuilt Images

~~~bash
docker compose pull proxy database broker
docker compose up -d --no-build
~~~

These services require image references. If a service declares only `build` without a suitable image reference, `pull` cannot substitute for the build step.

### Building Only Application Services

~~~bash
docker compose build api worker
docker compose up -d --no-build
~~~

This workflow separates building from running. It is useful in pipelines that want to inspect or scan built images before creating containers.

### Build and Run in One Command

~~~bash
docker compose up -d --build
~~~

This command is convenient in development environments. In production, you can build and verify images in a separate pipeline, push them to a registry, and deploy using approved image tags or digests.

## 11. Understanding `pull_policy` When Both `image` and `build` Are Present

`pull_policy` controls how Compose handles retrieving images from a registry. Common values:

- `always`: always pull the image by reference before running.
- `missing`: pull only if the image is not present locally; this is a common default, with certain exceptions such as the `latest` tag.
- `never`: do not pull; require the image to exist locally.
- `build`: build the image from source per the build configuration.

Development example:

~~~yaml
services:
  api:
    image: local/api:dev
    pull_policy: build
    build:
      context: ./api
~~~

Released-image deployment example:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    pull_policy: always
~~~

The actual policy must match the Compose version in use. In offline environments, `pull_policy: never` can be appropriate once images are loaded or built on the target machine. If the image does not exist locally, Compose cannot fetch it from a registry.

## 12. Build Secrets and SSH for Services with Private Dependencies

Some Dockerfiles must access private package registries or Git repositories. Never place tokens or private keys in `build.args`, `ENV`, or `COPY`.

Compose supports declaring build secrets and SSH mounts when supported by the builder.

Example secret configuration:

~~~yaml
services:
  api:
    build:
      context: ./api
      secrets:
        - npmrc

secrets:
  npmrc:
    file: ./secrets/npmrc
~~~

Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
~~~

The secret is mounted only for the `RUN` step that requires it. Do not print secret contents to logs or copy them into the image filesystem.

With an SSH agent:

~~~yaml
services:
  api:
    build:
      context: ./api
      ssh:
        - default
~~~

The Dockerfile can use:

~~~dockerfile
RUN --mount=type=ssh git clone git@example.com:team/private-library.git
~~~

Credentials must be supplied via an agent or secret store in the build environment. Limit key permissions and grant access only to trusted jobs/builds.

## 13. Build Cache and Reproducible Results

BuildKit can reuse cache across builds. Build configuration can specify cache sources and destinations:

~~~yaml
services:
  api:
    build:
      context: ./api
      cache_from:
        - type=registry,ref=registry.example.com/cache/api:build
      cache_to:
        - type=registry,ref=registry.example.com/cache/api:build,mode=max
~~~

Caching capabilities depend on the builder and backend type. In pipelines, caching shortens build times but does not replace pinning dependencies and verifying artifacts.

To achieve reproducible results:

- Pin base images with managed tags or digests when high stability is required.
- Lock dependency versions using lockfiles.
- Avoid downloading unpinned dependencies from moving branches.
- Keep build contexts slim with clear `.dockerignore` files.
- Record the image digest after building/pushing.
- Separate non-sensitive build arguments from secrets.

## 14. Checking Compose Configuration Before Building

Before running, inspect the service list:

~~~bash
docker compose config --services
~~~

View the merged Compose configuration:

~~~bash
docker compose config
~~~

This command is useful for catching YAML errors, unresolved environment variables, or unexpected configuration paths. Exercise caution when outputting resolved configurations if the file contains sensitive values.

Verify build configuration and services:

~~~bash
docker compose config --quiet
docker compose build --progress=plain api
docker compose images
~~~

`--progress=plain` lets you read build logs step by step. Logs may contain whatever build scripts print; ensure the Dockerfile never outputs credentials.

After building, inspect the image:

~~~bash
docker image ls
docker image inspect local/api:dev
~~~

If the image does not have the expected name, check the service's `image` field, the project name, and the output of `docker compose images`.

## 15. Common Configuration Mistakes

**Incorrect context path.** Compose cannot find the Dockerfile or `COPY` fails to find files because the context differs from expectations. Verify `context` and directory layout.

**Wrong Dockerfile selected.** Multiple services share a repository, yet each needs a different Dockerfile. Declare `build.dockerfile` explicitly.

**Including too many files in the context.** Using the repository root as context can send build outputs, `.git`, secrets, or local dependencies. Narrow the context and add `.dockerignore`.

**Declaring `image` while expecting Compose to build source automatically.** The `image` field alone only references an image. Declare `build` if the service must be built from a Dockerfile.

**Declaring `build` without tagging the release image.** If you need to push or reference the image by a stable name, declare `image` explicitly.

**Colliding image tags between services.** Two services may accidentally overwrite or reference the same tag. Choose distinct names/tags per service and version.

**Confusing build args with secrets.** Build args are not a channel for credentials. Use secret mounts or SSH mounts.

**Using `pull_policy: never` when the image is missing.** Compose will not pull the image and the service cannot start if the image has not been loaded or built.

**Building for the wrong platform.** An image may be built for an architecture incompatible with the target host. Check platform settings and image metadata.

## 16. Hands-On: Combining Prebuilt Images and Self-Built Services in Compose

Suppose a repository has the following layout:

~~~text
catalog-platform/
  compose.yaml
  api/
    Dockerfile
    .dockerignore
    src/
  worker/
    Dockerfile
    .dockerignore
    src/
~~~

Create `compose.yaml`:

~~~yaml
services:
  proxy:
    image: nginx:1.27
    ports:
      - "8080:80"
    depends_on:
      - api

  api:
    image: local/catalog-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
      target: runtime
    environment:
      APP_ENV: development

  worker:
    image: local/catalog-worker:dev
    build:
      context: ./worker
      dockerfile: Dockerfile
      args:
        WORKER_MODE: async

  database:
    image: postgres:16
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: catalog
      POSTGRES_PASSWORD: local-only-password
    volumes:
      - catalog-data:/var/lib/postgresql/data

volumes:
  catalog-data:
~~~

In this configuration:

- `proxy` and `database` use prebuilt images.
- `api` builds from `./api` and is tagged `local/catalog-api:dev`.
- `worker` builds from `./worker` and is tagged `local/catalog-worker:dev`.
- `database` persists data in the named volume `catalog-data`.

Build the two application services:

~~~bash
docker compose build api worker
~~~

Inspect the images:

~~~bash
docker compose images
docker image inspect local/catalog-api:dev
docker image inspect local/catalog-worker:dev
~~~

Pull the infrastructure images:

~~~bash
docker compose pull proxy database
~~~

Start the stack without rebuilding:

~~~bash
docker compose up -d --no-build
~~~

Check status and logs:

~~~bash
docker compose ps
docker compose logs --tail=100 api worker
~~~

When you want to rebuild application services in development:

~~~bash
docker compose up -d --build api worker
~~~

## 17. Deciding Between `image` and `build` by Environment

The same service can follow different strategies depending on the stage.

| Environment | Typical Approach | Reason |
|---|---|---|
| Local development | `build` or `image` combined with `build` | Edit source and rebuild quickly |
| CI | Build from Dockerfile, scan, and tag by commit/release | Produce traceable artifacts |
| Integration testing | Use the freshly built image or reference by digest | Test the exact artifact to be released |
| Production | Typically declare `image` only by approved tag/digest | Separate building from deployment; control image provenance |
| Air-gapped network | Use images loaded from archives or an internal registry | Avoid dependency on public Internet registries |

No single declaration fits every service. Databases and reverse proxies generally use independently maintained images; application services are typically built from Dockerfiles in a pipeline. What matters is knowing clearly which artifacts are built, which are pulled, and which images actually run.

## 18. Check Your Understanding

Explain or work through the following scenarios:

1. A service declares only `image: postgres:16`. Where does Compose obtain the image, and what configuration is needed if the machine is offline?
2. A service declares `build: ./api` with no `image` field. Which context does Compose use, and how is the output image named?
3. Why should both `image` and `build` be declared for a service whose built image needs a stable tag?
4. Two services in the same repository use two different Dockerfiles. Write an appropriate `build.context` and `build.dockerfile` configuration.
5. Why are `COPY` paths in a Dockerfile resolved relative to the build context rather than the Dockerfile's directory?
6. A service needs a token to download private packages. Why should the token not be passed via `build.args`, and which mechanism should be used instead?
7. When should you use `docker compose pull`, `docker compose build`, `docker compose up --build`, and `docker compose up --no-build`?
8. Two services accidentally share the same image tag while having different Dockerfiles. What is the risk, and how should tags be structured?
9. Why does production typically deploy images by digest or release tag rather than rebuilding source code on production machines?
10. An image is built for `linux/amd64`, while the host is `linux/arm64`. What needs to be checked and handled?

## 19. Key Takeaways

- `image` specifies the image used by a service; `build` describes how to create an image from a context and Dockerfile.
- Each service can use a prebuilt image, build only, or declare both `image` and `build`.
- `build.context` defines the file set the builder may reference; `build.dockerfile` selects the Dockerfile used for the build.
- Paths in `COPY` are evaluated from the build context, not from the Dockerfile directory.
- Use `image` to assign a stable output image name/tag when releasing or pushing to a registry.
- Use `pull_policy` to clarify whether Compose should pull or build when both `image` and `build` are present.
- Build arguments are for non-sensitive parameters; use build secrets or SSH mounts for credentials.
- Validate configuration with `docker compose config`, build the intended services, and verify images before deploying.
- Development may build locally; production typically uses images built, verified, and approved in a pipeline.
