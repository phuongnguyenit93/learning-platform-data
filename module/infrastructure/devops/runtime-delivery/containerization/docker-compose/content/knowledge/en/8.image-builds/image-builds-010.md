# Verifying Build Platforms and Reproducibility Between Developer Machines and CI

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Image Builds  
> **Lesson:** Verifying Build Platforms and Reproducibility Between Developer Machines and CI

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Docker Engine host architecture**, **builder platform**, **target image platform**, and **container runtime platform**.
2. Read and correctly use service-level `platform` and Compose `build.platforms`, along with `docker buildx` commands to verify `linux/amd64` and `linux/arm64` build capabilities.
3. Verify that an image actually contains the intended architecture variant and diagnose `exec format error`, unsupported image platforms, or builders lacking multi-platform capability.
4. Build a small dev/test stack with transparent platform configuration and inspect build outcomes from a personal workstation.
5. Identify inputs that must be pinned for reproducible CI builds: source, Dockerfile, base image, dependencies, build args, toolchain, and Compose config.
6. Design a local/CI verification workflow that proves **correct architecture, correct configuration, and working execution**, while understanding why those checks alone do not guarantee byte-identical images.

## 1. Why Does It Work on a Laptop Yet Fail in CI?

A Docker Compose team can run into scenarios like these:

- Developer laptops use **ARM64** CPUs; CI runners use **AMD64** CPUs.
- The API service builds from a Dockerfile and runs cleanly on a laptop, yet CI throws `exec format error`.
- A base image carries the same tag on both machines, yet Docker pulls **different architecture variants**.
- The laptop builder supports architecture emulation, whereas the CI runner's default builder does not.
- CI builds cleanly yet pulls newer dependencies because an image tag or package registry updated.
- `compose.yaml` is identical, yet environment variables, Docker context, or secrets cause different runtime behavior.

The problem has at least **two independent dimensions**:

1. **Platform compatibility:** can the image and its binaries execute on the target environment's CPU and OS?
2. **Reproducibility:** given the same source code and input config, do repeated builds yield identical behavior, dependencies, and, where required, identical image digests?

Docker Compose handles stack declaration, while Docker Engine, BuildKit/Buildx, image registries, and CI environments govern building and execution. Each layer must be checked.

## 2. Distinguishing Four Types of Platforms

When referring to "platform" in the Docker ecosystem, identify the exact entity:

| Entity | Example | Meaning |
|---|---|---|
| Host running Docker Engine | Linux on x86-64 CPU | Machine or VM running the Docker daemon / container runtime |
| Buildx builder | Builder supporting `linux/amd64,linux/arm64` | Tool executing builds, e.g., BuildKit container or another driver |
| Target image | `linux/arm64` | OS and CPU architecture for which the image is built |
| Running container | API service running the `linux/amd64` variant | Image variant selected for the container/runtime |

Docker platforms are typically written as `OS/ARCH` or `OS/ARCH/VARIANT`:

- `linux/amd64`: Linux, AMD64/x86-64 architecture.
- `linux/arm64`: Linux, 64-bit ARM architecture.
- `linux/arm/v7`: Linux, 32-bit ARM v7 variant; not ARM64.
- `windows/amd64`: Windows container, not equivalent to Linux containers on the same CPU.

**AMD64 does not mean AMD CPUs only:** Both Intel x86-64 and AMD x86-64 CPUs normally use `linux/amd64`. Apple Silicon CPUs use ARM64, though Docker Desktop can use virtualization and emulation layers to run some AMD64 images.

Do not confuse **image platform** with the values reported by programming languages:

| Docker image platform | Node.js `process.arch` | Go `GOARCH` |
|---|---|---|
| `linux/amd64` | `x64` | `amd64` |
| `linux/arm64` | `arm64` | `arm64` |

If Node.js prints `x64`, that corresponds to `amd64` in Docker platform naming; it is not an inconsistency.

### What Compose Cannot Do on Its Own

Compose can request a platform, yet it **cannot conjure emulators, drivers, or compatible binaries out of thin air**. To build or run images of a different architecture than the host, the builder/runtime must have an appropriate execution mechanism or cross-compilation setup. GPU workloads require corresponding drivers and runtime integration; `platform` does not provision GPUs.

## 3. Inspecting Developer Machines and CI Runners Before Building

Collect information from **both environments**, then compare.

### 3.1. Verify Docker Engine and Compose CLI

~~~bash
docker version
docker info
docker compose version
docker context show
~~~

- `docker version` displays CLI and Engine versions when connected.
- `docker info` shows details of the active Engine, including the daemon's OS and architecture.
- `docker compose version` confirms the Compose plugin is installed and shows its version.
- `docker context show` identifies the active context; the CLI may point to an Engine on another host.

For more structured output:

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Output resembles `linux/x86_64` or `linux/aarch64` depending on how the Engine reports architecture. **Do not rely solely on this string to deduce target images**, since builders can support multiple platforms and may run on another host.

### 3.2. Inspect Buildx and the Active Builder

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

- `buildx version` verifies Buildx is available.
- `buildx ls` lists builders and the platforms each builder advertises; `*` marks the currently selected builder.
- `buildx inspect --bootstrap` displays active builder details and bootstraps/checks it if needed; `Platforms` lists the advertised target platforms.

**Advertised capability does not guarantee every build succeeds.** Base images must offer matching variants, `RUN` commands must execute cleanly, toolchains must cross-compile properly, and runners need sufficient resources. On shared CI runners, a Docker container builder may lack permissions to initialize or lack emulation support.

Never automatically run `--privileged` scripts to install emulators on corporate machines or shared runners. For multi-architecture builds, use administrator-provisioned runners, native runners per architecture, or properly authorized Buildx environments.

### 3.3. Recording Comparison Findings

| Question | Developer Machine | CI |
|---|---|---|
| Which host is Docker Engine connected to? | Record Docker context and Engine | Record Docker context and Engine |
| What is the Engine's OS/ARCH? | `docker info` output | `docker info` output |
| Which Compose and Buildx versions? | CLI output | CLI output |
| Which platforms does the builder support? | `docker buildx inspect` | `docker buildx inspect` |
| Which target image is needed? | e.g., `linux/arm64` | e.g., `linux/amd64` |
| Does the base image have a matching variant? | Verify registry manifest | Verify registry manifest |

When two environments run different CPUs while the pipeline needs identical functionality, **two architecture-specific images can both be valid outputs**. Do not expect identical leaf image digests solely because both were built from the same commit.

## 4. Two Easily Confused Compose Fields: `platform` and `build.platforms`

### 4.1. Service-Level `platform`: Choosing the Runtime Platform

~~~yaml
services:
  api:
    image: node:22-alpine
    platform: linux/amd64
~~~

Service-level `platform` specifies the platform Compose requests when selecting images, building for the service, and creating containers. In this example, service `api` requests `linux/amd64`.

This is useful when:

- Running a specific tested variant on a host capable of multiple architectures.
- Reproducing an architecture-specific bug.
- Explicitly choosing among multiple variants published under a base image.

If an ARM64 host cannot run or emulate AMD64, this declaration **is not enough** for the container to work. Similarly, running an ARM64 image on an AMD64 host without execution support fails.

### 4.2. `build.platforms`: Selecting One or More Platforms **to Build**

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
      platforms:
        - linux/amd64
        - linux/arm64
    image: registry.example.com/team/api:demo
~~~

`build.platforms` instructs the builder to produce image variants for each listed platform, **provided the builder and base images support them**. Declaring it does not prove both variants built or pushed successfully.

When targeting multiple platforms:

- You need a multi-platform-capable builder via native runners, configured emulation, or cross-compilation.
- When output is a multi-platform manifest list / image index, a **registry** is normally the right place to store and distribute the result.
- Certain builder drivers or legacy local Docker image stores cannot load full multi-platform outputs directly; select an appropriate output/push mode.
- If a service also sets `platform`, it must be compatible with `build.platforms`; do not declare `platform: linux/arm64` while `build.platforms` builds only `linux/amd64`.

### 4.3. Local Single-Platform Build Example

~~~yaml
services:
  api:
    image: local-api:dev
    platform: "${TARGET_PLATFORM:?Set TARGET_PLATFORM}"
    build:
      context: ./api
      dockerfile: Dockerfile
~~~

With `.env`:

~~~dotenv
TARGET_PLATFORM=linux/amd64
~~~

Compose picks up the platform from the environment. On an ARM64 machine, you can switch it to `linux/arm64` to test the matching build. **Do not assume changing a variable overcomes builder or runtime limitations.**

To keep multi-architecture releases clean, separate **multi-platform build/publish config** from local single-platform dev config. The hands-on sections below cover both cases separately.

### Relationship Diagram

~~~mermaid
flowchart TD
    C["compose.yaml"] --> S["services.api.platform<br/>Platform when running service"]
    C --> B["services.api.build.platforms<br/>Target image platforms to build"]
    B --> X["Buildx / BuildKit"]
    X --> I["linux/amd64 image"]
    X --> J["linux/arm64 image"]
    I --> R["Registry image index / manifest list"]
    J --> R
    R --> H1["AMD64 Engine selects amd64"]
    R --> H2["ARM64 Engine selects arm64"]
    S -.-> H1
    S -.-> H2
~~~

This diagram illustrates a successful multi-platform image publish. It does not imply every `docker compose build` automatically pushes or creates an index unless an appropriate output is configured.

## 5. Inspecting Image Platforms: Local Images vs. Registry Indexes

An image tag can represent:

1. **A single-platform image**, such as `linux/amd64`.
2. **An image index / manifest list** referencing per-platform image manifests.

Registries store indexes so clients automatically pull the matching variant. Therefore, **the same tag** on AMD64 and ARM64 machines does not imply identical root filesystems or machine code.

### 5.1. Inspecting an Image in the Local Docker Store

~~~bash
docker image inspect node:22-alpine --format '{{.Os}}/{{.Architecture}}'
~~~

This works when the image reference can be inspected in the local image store as supported by your Engine; if absent, pull first. With multi-platform images or modern image stores, local inspection behavior can vary by Docker version. Record actual outputs rather than inferring platform from tag names.

Once a container runs, checking from inside the service is even more reliable for verifying runtime behavior:

~~~bash
docker compose exec api node -p "process.platform + '/' + process.arch"
~~~

In Node.js, `linux/x64` corresponds to Docker `linux/amd64`, and `linux/arm64` corresponds to Docker `linux/arm64`.

### 5.2. Inspecting Platforms Published on a Registry

After pushing an image to an accessible registry:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:demo
~~~

This inspects the manifest/index **on the registry**; it does not build a multi-platform image itself. Replace the illustrative address with your actual image. Check the `Platform` entries to confirm both `linux/amd64` and `linux/arm64` exist as required.

Never conclude "both architectures built fine" solely from `docker image inspect` on one host or from one local container starting: that may show only **one variant**.

### 5.3. Image Digests vs. Index Digests

- A **tag** like `api:dev` is a mutable name that can be repointed to another image/manifest.
- A **single-platform manifest digest** identifies one specific variant.
- A **multi-platform index digest** identifies the index structure referencing multiple platform manifests.

For strict reproducibility, pin base images by verified digest, distinguishing whether that digest points to a **multi-platform index** or a **single-platform manifest**. Pinning an AMD64-only manifest will not allow ARM64 execution.

## 6. Hands-On Practice: Node.js + PostgreSQL Stack with Explicit Platform

This lab uses a Node.js API relying strictly on built-in Node modules, built from a Dockerfile, running alongside PostgreSQL with a healthcheck. The API outputs the process OS/ARCH so you can compare it against `TARGET_PLATFORM`. It tests **TCP reachability** to the database port, avoiding npm dependency installation so we can focus on architecture observation.

> TCP probing does not verify database credentials or SQL queries. PostgreSQL's `pg_isready` healthcheck orders startup; real integration tests still need SQL auth/queries to verify database functionality.

### 6.1. Prepare Directories

~~~text
platform-lab/
├── compose.yaml
├── .env
├── .env.example
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── server.js
└── secrets/
    └── db_password.txt
~~~

Start from the project directory. On Bash/Zsh:

~~~bash
mkdir -p platform-lab/api platform-lab/secrets
cd platform-lab
printf '%s' 'dev-only-password-change-me' > secrets/db_password.txt
~~~

On PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path platform-lab\api | Out-Null
New-Item -ItemType Directory -Force -Path platform-lab\secrets | Out-Null
Set-Location platform-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'dev-only-password-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

This password is for local demo use only. Contents of `.gitignore`:

~~~gitignore
.env
secrets/
~~~

Contents of `.env.example`:

~~~dotenv
# Choose exactly one platform supported by your builder and runtime.
TARGET_PLATFORM=linux/amd64
~~~

Copy `.env.example` to `.env` and adjust `TARGET_PLATFORM` for your test target:

~~~bash
cp .env.example .env
~~~

On PowerShell, run `Copy-Item .env.example .env`. On Apple Silicon/ARM64 machines with ARM64-capable Node images, you can set `TARGET_PLATFORM=linux/arm64` for native execution. If testing `linux/amd64` on ARM64, verify emulation support in your Docker environment first.

### 6.2. Contents of `compose.yaml`

~~~yaml
name: platform_lab

services:
  api:
    image: platform-lab-api:dev
    platform: "${TARGET_PLATFORM:?Set TARGET_PLATFORM in .env}"
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:3000"
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "require('node:http').get('http://127.0.0.1:3000/health', r => process.exit(r.statusCode === 200 ? 0 : 1)).on('error', () => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  backend: {}

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Key highlights:

- `api.platform` selects the platform for the API service via `.env`. This is the setting to check on both laptops and CI.
- `api.build.context`/`dockerfile` locate the source and build instructions; across differing OS/ARCH targets, the same source and Dockerfile still apply if the base image supports them.
- `api.image` sets the local name/tag for the built image; `dev` is not an immutable guarantee.
- `db` uses a pre-built PostgreSQL image. Without an explicit `platform`, the Engine normally pulls the variant matching the runtime host from the multi-arch image.
- `backend` connects the API to the database via hostname `db` and internal port 5432.
- `dbdata` preserves PostgreSQL data across container lifecycles.
- The secret supplies the DB password at `/run/secrets/db_password`; the source file is never copied into the image.
- `depends_on` waits for the DB healthcheck during API initialization, yet does not replace runtime disconnect handling.

In this example, an ARM64 API container can still communicate over TCP with an AMD64 database container (or vice versa) as long as **both containers can execute on the Engine**. Compose networking does not require identical CPU architectures across services.

### 6.3. Contents of `api/Dockerfile`

~~~dockerfile
FROM node:22-alpine

WORKDIR /app
COPY server.js ./

USER node
EXPOSE 3000
CMD ["node", "server.js"]
~~~

`node:22-alpine` provides standard platform variants, though you should still inspect the tag's manifest when targeting multi-platform builds. Docker picks the base image matching the build platform; pure JavaScript files require no separate ARM64/AMD64 binary compilation here.

Still, `node:22-alpine` is a mutable tag. For strict reproducibility, pin an index digest and track Node and OS package versions.

### 6.4. Contents of `api/server.js`

~~~javascript
const http = require('node:http');
const net = require('node:net');

const dbHost = process.env.DB_HOST || 'db';
const dbPort = Number(process.env.DB_PORT || 5432);

function canReachDatabase() {
  return new Promise((resolve) => {
    const socket = net.connect({ host: dbHost, port: dbPort });

    socket.setTimeout(2000);
    socket.once('connect', () => {
      socket.destroy();
      resolve(true);
    });
    socket.once('timeout', () => {
      socket.destroy();
      resolve(false);
    });
    socket.once('error', () => {
      socket.destroy();
      resolve(false);
    });
  });
}

const server = http.createServer(async (req, res) => {
  if (req.url !== '/' && req.url !== '/health') {
    res.writeHead(404);
    res.end('Not found');
    return;
  }

  const dbTcpReachable = await canReachDatabase();
  res.writeHead(dbTcpReachable ? 200 : 503, {
    'Content-Type': 'application/json'
  });
  res.end(JSON.stringify({
    service: 'api',
    os: process.platform,
    arch: process.arch,
    dbTcpReachable
  }));
});

server.listen(3000, '0.0.0.0', () => {
  console.log('API listening on port 3000');
});

process.on('SIGTERM', () => {
  server.close(() => process.exit(0));
});
~~~

When the API reaches PostgreSQL's port, sample output looks like:

~~~json
{
  "service": "api",
  "os": "linux",
  "arch": "x64",
  "dbTcpReachable": true
}
~~~

`arch: x64` is Node.js's name for Docker `amd64`. When built/run as ARM64, expect `arch: arm64`. Do not infer the host machine's CPU architecture from this output: it reports the **running Node process architecture**, which could be emulated.

### 6.5. Contents of `api/.dockerignore`

~~~dockerignore
node_modules
.git
.env
secrets
*.log
coverage
~~~

These patterns exclude unneeded files from the **`./api` build context**. Database secrets live in `./secrets` outside this context, so the builder never receives them from the API folder. Never `COPY` passwords into images; inject secrets at runtime as shown in Compose.

### 6.6. Verify and Run Locally

~~~bash
docker compose config --quiet
docker compose config --services
docker compose build api
docker compose up -d
docker compose ps
~~~

- `config --quiet` checks config structure and interpolation; it does not verify images or CPUs.
- `build api` explicitly builds the API for the chosen `platform`.
- `up -d` creates containers; `db` starts and passes its healthcheck before `api` starts.
- `ps` displays healthy/running status.

Check the local image platform:

~~~bash
docker image inspect platform-lab-api:dev --format '{{.Os}}/{{.Architecture}}'
~~~

Then compare with the runtime architecture inside the API container:

~~~bash
docker compose exec api node -p "process.platform + '/' + process.arch"
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
~~~

Where Compose supports it, you can wait for healthchecks using `docker compose up -d --wait`. Otherwise, poll `docker compose ps` and test endpoints until ready; do not assume `up -d` returning means the app is ready to serve requests.

**What to record:**

| Data | How to Retrieve |
|---|---|
| Target setting | `TARGET_PLATFORM` in `.env` / `docker compose config` |
| Local image platform | `docker image inspect ... --format` |
| Running process platform in container | `node -p "process.platform + '/' + process.arch"` |
| Stack TCP connectivity | GET `/health` returns 200 and `dbTcpReachable: true` |
| Database status | `docker compose ps`, `docker compose logs db` |

If `TARGET_PLATFORM=linux/arm64` yet Node prints `linux/x64`, verify whether the container was recreated, which tag was used, whether any platform override exists, and whether the builder actually built the intended platform.

### 6.7. Switch Platforms to Observe Differences

Only switch `TARGET_PLATFORM` to a platform **supported by your builder and runtime**. Then explicitly rebuild and recreate the API:

~~~bash
docker compose config --quiet
docker compose build api
docker compose up -d --force-recreate api
docker compose exec api node -p "process.platform + '/' + process.arch"
~~~

When switching architectures while reusing the same local tag `platform-lab-api:dev`, the Docker image store and builder may overwrite or resolve variants differently. For controlled comparisons, use **architecture-specific tags** or push a multi-platform index to a registry; do not assume a single local tag holds both variants.

This tests runtime execution on an available Docker Engine. If an architecture foreign to the host CPU cannot execute, you may see `exec format error` or an unsupported-platform error from the builder. Treat that as diagnostic feedback rather than a cue to enable `privileged` mode on the service.

Clean up after the lab:

~~~bash
docker compose down
~~~

`down` keeps the named volume `dbdata` by default. Only pass `down -v` when you intend to delete test data; never run it on databases holding data you need to keep.

## 7. Multi-Platform Builds to Publish One Tag for AMD64 and ARM64

Section 6 selects **one platform for local execution**. To publish **a single image tag supporting both platforms**, configure a separate build/publish step.

### 7.1. Release Override File Example

Keeping `compose.yaml` from the lab, add `compose.publish.yaml` in a real project:

~~~yaml
services:
  api:
    image: "registry.example.com/team/platform-lab-api:${IMAGE_TAG:?Set IMAGE_TAG}"
    build:
      context: ./api
      dockerfile: Dockerfile
      platforms:
        - linux/amd64
        - linux/arm64
~~~

`registry.example.com/team/platform-lab-api` is **illustrative only**; replace it with a registry and repository your project is authorized to push to. `IMAGE_TAG` should come from a consistent version identifier or CI commit.

Set variables before running (e.g., via `.env` or pipeline environment):

~~~dotenv
TARGET_PLATFORM=linux/amd64
IMAGE_TAG=dev-test-001
~~~

Keep `TARGET_PLATFORM` set to one of the platforms listed in `build.platforms` because the base Compose file retains `api.platform`. To run the published image on an ARM64 host later, set `TARGET_PLATFORM=linux/arm64` during deployment.

### 7.2. Verify, Build, and Push

On a runner or release host with a builder supporting both platforms and proper registry login:

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
docker compose -f compose.yaml -f compose.publish.yaml config --quiet
docker compose -f compose.yaml -f compose.publish.yaml build --push api
~~~

**Requirements for success:**

- Docker Compose/Buildx version supports `build.platforms` and multi-platform outputs.
- Builder supports both `linux/amd64` and `linux/arm64` via native nodes, configured emulation, or cross-compilation.
- Base images and dependencies exist for all requested platforms.
- Registry and credentials allow pushing results.
- The build has no hidden dependency on files or secrets existing only on a developer laptop.

Once pushed, verify the registry tag:

~~~bash
docker buildx imagetools inspect registry.example.com/team/platform-lab-api:dev-test-001
~~~

Confirm both `linux/amd64` and `linux/arm64` appear under manifests/platforms. If one is missing, review build config, builder capabilities, and pushed output rather than checking only one local container.

**Never force-install QEMU/binfmt with privileged flags on shared runners** to bypass errors without verifying environment policy. Production pipelines typically use administrator-prepared builders/runners or split per-architecture build jobs followed by manifest assembly.

### 7.3. Emulated Builds vs. Native Builds

| Strategy | Advantages | Limitations |
|---|---|---|
| Native AMD64 and native ARM64 | `RUN` steps execute on real CPU hardware; fast and reliable | Requires build nodes/runners for each architecture |
| Emulation (e.g., QEMU) | Builds foreign variants on a single host when configured properly | Usually slower; certain software or syscalls may hit incompatibilities |
| Cross-compilation | Compiles target binaries using a host toolchain | Needs cross-compiler support; native/CGO dependencies add complexity |
| Multi-node builder | Routes each platform build to a matching node | Operational complexity for setup, caching, and coordination |

In the pure Node.js example, JavaScript source is architecture-independent while the base image and Node runtime vary by platform. For services with native add-ons or compiled binaries, check every dependency per platform instead of assuming all packages support ARM64.

## 8. Dockerfiles and Build Args: `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETARCH`

BuildKit injects automatic build args telling the Dockerfile the builder platform and target image platform, including `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH`, and `TARGETVARIANT`.

### 8.1. Printing Platform Info in a Dockerfile

Illustrative debug snippet:

~~~dockerfile
FROM alpine:3.21

ARG TARGETPLATFORM
ARG BUILDPLATFORM
ARG TARGETOS
ARG TARGETARCH

RUN echo "build=${BUILDPLATFORM} target=${TARGETPLATFORM} os=${TARGETOS} arch=${TARGETARCH}"
~~~

To use these automatic args inside a stage's `RUN` commands, declare each `ARG` **inside that stage** as shown. These variables reflect **builder intent** and do not replace inspecting the final image or running the binary.

### 8.2. Platform-Aware Cross-Compilation Pattern

For a Go project with a proper module and source layout:

~~~dockerfile
FROM --platform=$BUILDPLATFORM golang:1.23-alpine AS build
WORKDIR /src
COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/app ./cmd/app

FROM alpine:3.21
COPY --from=build /out/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
~~~

This is an **illustrative template**; running it requires a Go project with `go.mod` and `./cmd/app`. Using `--platform=$BUILDPLATFORM` on the compile stage runs the compiler natively on the builder's architecture while `GOOS`/`GOARCH` output the target binary. The final stage pulls the base image matching the target platform by default. Binaries needing CGO, native libraries, or libc require more careful cross-compilation design.

**Never hardcode `FROM --platform=linux/amd64` on every stage** and expect an ARM64 image simply by setting `build.platforms`. Every stage's platform and the compiled binary must agree.

### 8.3. Never Put Secrets in Build Args

`ARG APP_VERSION` and `ARG TARGETARCH` are suitable for non-sensitive build parameters. `ARG TOKEN=...` and `--build-arg PASSWORD=...` are unsafe for secrets because values can persist in build traces. Use BuildKit secret/SSH mounts for build authentication and Compose `secrets` for runtime-only credentials.

## 9. What Does "Reproducible" Mean?

Distinguish at least three levels:

| Level | Criteria | Verification Example |
|---|---|---|
| **Functional equivalence** | App runs, healthchecks pass, and main requests return expected results | `docker compose up`, `curl`, integration tests |
| **Identical dependencies and config** | Source, base image versions, packages, build args, and platform are controlled | Commit SHA, lockfile, pinned digest, `config` |
| **Byte / digest identity** | Image/layers/metadata yield identical checksums under deterministic builds | Comparing digests for identical platform/output; controlling timestamps/provenance |

Sharing the same `compose.yaml` **is not enough** to achieve these three levels. For example, `FROM node:22-alpine` changes when upstream updates that tag. `RUN apk add ...` or `npm install` without lockfiles can pick different packages over time.

An ARM64 build and an AMD64 build can execute identical application logic while having different machine code, base layers, and image digests. That is **normal**.

### 9.1. Inputs to Track

| Input | Risk If Uncontrolled | Management Practice |
|---|---|---|
| Source code | Two machines build different commits | Record commit SHA and check working tree cleanliness |
| Dockerfile and context | Different paths/ignores or source files | Commit Dockerfile and `.dockerignore`; use consistent context |
| Base image | Mutable tags can shift to newer images | Pin digests where appropriate; review update policies |
| Dependencies | Newer packages or mismatched lockfiles | Commit lockfiles and use locked/ci install modes |
| Builder / toolchain | Differing Docker/Buildx/SDK versions | Record versions and standardize runners/toolchains |
| Platform | ARM64 laptop vs. AMD64 CI | Declare `platform`/`build.platforms` explicitly |
| Build args | Differing build-time inputs | Pass values deliberately; log non-sensitive fingerprints |
| Network / registry | Builds depend on changing remote content | Pin sources; use managed mirrors/registries when needed |
| Timestamps / metadata | Artifacts embed build timestamps or build paths | Normalize timestamps, metadata, and packaging for byte-level reproducibility |
| Secrets | Differing credentials or secrets baked into images | Manage per environment; keep out of source/images |
| Runtime data | Dev DB volume retains old data | Seed and reset CI test data explicitly |

### 9.2. Practices That Improve Reproducibility

- **Pin images:** readable tags are convenient; digests lock down exact content. For multi-platform images, understand the difference between index digests and per-platform manifest digests.
- **Lock dependencies:** use `package-lock.json` and `npm ci` in Node.js; use corresponding lock/pinning tools in Python, Java, or Go. Avoid uncontrolled "latest" installs.
- **Control the build context:** use `.dockerignore` to exclude logs, build artifacts, caches, and environment-specific files between laptops and CI.
- **Standardize builders:** record Buildx/BuildKit and compiler versions; toolchain changes can alter outputs from identical source.
- **Isolate test data:** give each CI job a distinct Compose project name; ensure named volumes never carry stale data from previous jobs.
- **Separate secrets:** use CI secrets injected at build/runtime via the proper mechanism rather than storing them in images.
- **Verify outputs:** confirm image platform, run healthchecks and integration tests, and check digests if byte-level reproducibility is required.

### 9.3. Cache Hits Are Not Proof of Reproducibility

Build cache speeds things up. Yet a "cache hit" can hide the fact that re-running a dependency install step would pull different packages. Conversely, `--no-cache` does not guarantee byte-identical outputs; it merely forces re-running cacheable steps.

To investigate source changes, you can run:

~~~bash
docker compose build --no-cache api
~~~

To update base images matching the current tag:

~~~bash
docker compose build --pull api
~~~

Both options serve different purposes. When strict reproducibility matters, **pinning sources and dependencies** matters far more than repeatedly clearing cache.

## 10. Integrating Checks into a CI Pipeline

An integration testing pipeline should cleanly separate **environment inspection**, **building**, **stack startup**, **behavioral testing**, and **cleanup**.

### 10.1. Recommended Workflow

1. Check out the exact commit and verify Docker Engine, Compose, and Buildx on the runner.
2. Select the job's target platform—e.g., `linux/amd64` on AMD64 runners and `linux/arm64` on ARM64 runners.
3. Log non-sensitive metadata: commit, Docker/Compose/Buildx versions, Docker context, and builder platforms.
4. Supply `.env` and demo/CI secrets via pipeline secret mechanisms.
5. Run `docker compose config --quiet` to catch interpolation or schema errors.
6. Build the API, inspect image OS/ARCH, and start the stack.
7. Wait for healthchecks, call live endpoints, and assert reported platform/architecture.
8. Collect logs on failure, then clean up the isolated project.

### 10.2. Sample Command Sequence for a Linux CI Job

This is an **illustrative command skeleton** assuming CI has checked out the repo, supplied `TARGET_PLATFORM`/`CI_JOB_ID`, prepared secret files, configured Docker, and set the working directory to the project root:

~~~bash
docker compose version
docker buildx version
docker buildx ls
docker info --format '{{.OSType}}/{{.Architecture}}'

docker compose -p "platform_ci_${CI_JOB_ID}" config --quiet
docker compose -p "platform_ci_${CI_JOB_ID}" build api
docker compose -p "platform_ci_${CI_JOB_ID}" up -d --wait
docker compose -p "platform_ci_${CI_JOB_ID}" ps

curl -fsS http://127.0.0.1:8080/health
~~~

`docker compose up --wait` requires a supporting Compose version; if absent on the runner, implement bounded health polling in CI. Because this demo API publishes fixed host port 8080, it is **unsuitable for multiple concurrent jobs on the same Engine** without reconfiguring ports. To run CI jobs concurrently, avoid publishing host ports and query the API from a test container on the same network, or allocate unique host ports per job.

Passing `-p` namespaces containers, networks, and named volumes per project. However, **image tag `platform-lab-api:dev` remains shared across the Engine**, not namespaced by project when `image` is hardcoded. On shared runners, tag per commit/job or isolate builders/caches so jobs never overwrite each other's image tags.

### 10.3. Two Native Per-Architecture Jobs Pattern

| CI Job | Runner | `TARGET_PLATFORM` | Assertions to Verify |
|---|---|---|---|
| `test-amd64` | Linux AMD64 | `linux/amd64` | Image reports `linux/amd64`, Node API reports `linux/x64` |
| `test-arm64` | Linux ARM64 | `linux/arm64` | Image reports `linux/arm64`, Node API reports `linux/arm64` |

Each job can run the same test suite. To publish one multi-platform tag, use a multi-node builder or merge manifests after each architecture builds, depending on your CI system.

### 10.4. Controlled Cleanup

In **isolated test environments with strictly disposable data**, pipelines can include a dedicated cleanup step deleting the test project, networks, and test volumes after gathering diagnostics. Always verify the project name and Docker context before deleting; never run volume-deletion commands against environments holding data you want to retain.

For dev or long-lived databases, regular `docker compose down` preserves named volumes. Never run `down -v` to troubleshoot build issues, as that operates on runtime data without fixing Dockerfiles, platforms, or caches.

## 11. Common Errors and Root Cause Diagnosis

| Symptom | Causes to Check | Resolution |
|---|---|---|
| `exec format error` | Binary or image incompatible with executing CPU/OS | Inspect image platform, builder target, and `platform` config; build for the right architecture or use a compatible runtime |
| `no match for platform in manifest` | Registry image lacks the requested variant | Inspect manifest with `docker buildx imagetools inspect`; choose an image supporting the platform or adjust strategy |
| Builder reports only `linux/amd64` | Builder lacks ARM64 capability | Check `docker buildx ls`, native runners, configured emulation, and driver |
| Multi-platform build fails to load into local store | Local image store/driver cannot ingest multi-platform output | Use an appropriate builder/output and push the index to a registry when publishing |
| Image is `linux/arm64`, yet API reports `x64` | Running an older container/image or misreading platform | Check `docker compose ps`, recreate container, and inspect the exact image/container |
| Builds on laptop, yet CI misses files | Build context, `.dockerignore`, or uncommitted files | Compare commits, sources, context, and `COPY` paths |
| Dependencies differ between dev and CI | Missing lockfile, shifted image tags, updated registry packages | Pin images/digests and dependencies; standardize install modes |
| `COPY ... not found` | File outside build context or ignored | Check `build.context` and `.dockerignore`; do not try `../` to escape context |
| Cross-arch `RUN` step fails | Builder cannot run target binaries or toolchain cannot cross-compile | Use native runners, valid emulation, or proper cross-compile stages |
| Image builds for right architecture, yet container fails DB | Runtime error in network, secret, DB readiness, or data | Check `docker compose logs`, `ps`, healthcheck, and `db` hostname |
| Different CI jobs collide on ports | Binding the same host port despite different project names | Assign separate host ports or test strictly over internal networks |
| CI runs stale code | Shared image tag overwritten or container not recreated | Tag by commit/job, inspect IDs/digests, and recreate the service |
| Local and CI yield different digests from same source | Differing platforms, base images, timestamps, build metadata, or toolchains | Compare inputs under identical platform and reproducible-build settings before assuming a bug |

### Practical Investigation Workflow

~~~text
docker context show + docker info
                  │
                  ▼
docker buildx ls / inspect
                  │
                  ▼
docker compose config --quiet
                  │
                  ▼
Check platform / build.platforms / FROM / COPY
                  │
                  ▼
docker compose build api
                  │
                  ▼
docker image inspect + registry manifest (if pushed)
                  │
                  ▼
docker compose up + ps + logs + integration test
~~~

Do not troubleshoot registry manifest mismatches by changing Compose networks, nor fix `DB_HOST`/secret errors by toggling emulation. Each symptom lives at a different layer.

## 12. Reproducibility Checklist

Before concluding a Docker Compose stack is reproducible between laptops and CI, verify:

| Question | Evidence to Retain |
|---|---|
| Are source code and Dockerfile at the right commit? | Commit SHA, repository state, and build files |
| Does the context hold the exact right files? | `build.context`, `.dockerignore`, `COPY` source list |
| Is the base image immutable? | Verified digest/index digest or strict tag policy |
| Are dependencies version-locked? | Lockfiles and deterministic install commands |
| Are builder/toolchain versions recorded? | Docker/Compose/Buildx and compiler versions |
| Is the target platform declared? | `platform` and `build.platforms` if used |
| Does the registry manifest contain the right platforms? | `docker buildx imagetools inspect` after push |
| Does the running container match the intended architecture? | `docker image inspect` and runtime check inside container |
| Are runtime configs and secrets properly supplied? | `docker compose config` and live health/tests; never print secret values |
| Is test data isolated from prior runs? | Project name, volume lifecycle, seed/reset plan |
| Do you require byte/digest identity or functional equivalence? | Agreed acceptance criteria before comparing |

This checklist anchors specific conclusions: **correct image platform**, **stack runs in CI**, or **strictly reproducible outputs**. Each claim demands different evidence.

## 13. Self-Check Questions and Exercises

**Exercise 1 — Reading Platform Correctly.** An ARM64 machine runs Docker Desktop, yet a Node container reports `process.arch === "x64"`. What does this prove about the running process? Can you conclude the host CPU is AMD64? List separate commands to inspect the Engine, builder, and container.

**Exercise 2 — Distinguishing Two Keys.** Given:

~~~yaml
services:
  api:
    platform: linux/amd64
    build:
      context: ./api
      platforms:
        - linux/amd64
        - linux/arm64
~~~

Explain the roles of `platform` and `build.platforms`. Can this configuration build a multi-platform image index? Which builder and output conditions must be checked?

**Exercise 3 — Manifest Mismatch.** A registry image provides only `linux/amd64`, while the service requests `linux/arm64`. Predict the error type, state how to inspect the manifest, and give two sound remediation options.

**Exercise 4 — Tracing Local vs. CI.** Build the stack from Section 6 on an AMD64 host and on an ARM64 runner. Collect `docker info`, `docker buildx inspect`, `docker image inspect`, and `/` responses. Tabulate target platforms against `process.arch`. When can two images have different digests and still both be valid?

**Exercise 5 — Same Source, Different Dependencies.** A Dockerfile uses `FROM node:22-alpine` and `RUN npm install` without a lockfile. Give at least three reasons an image rebuilt a month later can differ from the earlier image; propose changes to improve reproducibility.

**Exercise 6 — CI Strategy.** Design two test jobs for `linux/amd64` and `linux/arm64`. Specify how to set `TARGET_PLATFORM`, verify platforms, run healthchecks, and prevent project/port collisions on a shared Engine.

**Exercise 7 — Cross-Compilation.** In the Go template from Section 8, explain why the compile stage uses `FROM --platform=$BUILDPLATFORM` while the compiler reads `GOOS`/`GOARCH` from target variables. What can go wrong if the Dockerfile hardcodes `FROM --platform=linux/amd64` in every stage?

**Exercise 8 — Multi-Platform Publishing.** Write an override file declaring `build.platforms` for both AMD64 and ARM64 with a CI-tagged `image`. List pre-push checks and the command to confirm the registry hosts both variants.

**Completion criteria:** You can distinguish host/builder/image/container platforms; inspect Buildx and image platforms; build and run the stack on available environments; identify inputs to lock so CI reproduces identical behavior; and recognize why "behaves identically" differs from "produces identical image digests."

## Conclusion

Docker Compose lets you declare **service platforms** and **build platforms**, yet accurate results also rely on Docker Engine, BuildKit/Buildx, base images, runtimes, and CI setup. A trustworthy build answers: *what source built it, on which builder, for which architecture, with which dependencies, and how was it verified?* By locking key inputs, verifying actual manifests and architectures, and running healthchecks and integration tests, teams can operate multi-container stacks across laptops and CI in a way that is explainable, repeatable, and systematically debuggable.
