# Builder Instances and Managing Them with docker buildx

When first learning Docker, you typically run `docker build -t api:dev .` and immediately see the image appear in `docker image ls`. Later, you create a dedicated builder using `docker buildx create --driver docker-container --use`, rebuild successfully, yet `docker run api:dev` reports that the new image cannot be found. Another time, the builder reports `CACHED` on your laptop while the CI runner builds from scratch.

These situations happen because the **Docker CLI, Buildx, BuildKit, builder instances, and the Docker Engine image store are not the same component**. A builder has its own execution environment and cache area; how build results are exported also depends on the **driver** and output options. Understanding builder instances is a foundational step toward optimizing builds, creating multi-platform images, transferring caches across environments, and operating CI/CD safely.

This lesson belongs to the **BuildKit and Buildx** chapter of the Docker module, focusing on how to **create, select, inspect, use, stop, and remove builders with `docker buildx`**, while clarifying the implications for images, caches, and operational configuration.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **BuildKit (build engine)**, **Buildx (CLI tool)**, **builder instance**, **builder node**, **driver**, **Docker context**, and **image store**.
2. Read `docker buildx ls` and `docker buildx inspect` to determine which builder is selected, which driver it uses, and which nodes/platforms it has.
3. Manage builders using `create`, `use`, `inspect --bootstrap`, `stop`, and `rm` without confusing them with creating or removing application containers.
4. Explain why `docker buildx build` with the `docker-container` driver can succeed without the image appearing in `docker image ls` if `--load`/`--push` or an appropriate output configuration is missing.
5. Choose builders for local builds, CI, remote builds, shared caching, and multi-architecture `linux/amd64`/`linux/arm64`.
6. Identify what to inspect when encountering missing cache, inactive builders, wrong endpoints, registry/TLS errors, or unloadable images.

## 1. What Are BuildKit, Buildx, and a Builder Instance?

**BuildKit** is the system that executes the image build process: it receives operation definitions from the Dockerfile frontend, constructs the work graph, reuses cached results, and produces the desired outputs. BuildKit can be embedded inside Docker Engine or operated as a standalone `buildkitd` service.

**Buildx** is a Docker CLI plugin that provides an advanced build experience on top of BuildKit. It adds the `docker buildx ...` command group to select builders, run multi-platform builds, manage caches, inspect builders, and distribute build outputs.

A **builder instance** is the configuration Buildx uses to specify **where and how** a build command executes. Each instance has a name, a driver, one or more nodes, and corresponding endpoints. It is not synonymous with the produced image or your application containers.

```mermaid
flowchart TD
    U["User / CI"] --> CLI["Docker CLI + Buildx plugin"]
    CLI --> SEL["Selected builder instance or --builder"]
    SEL --> DRIVER["Driver: docker / docker-container / kubernetes / remote"]
    DRIVER --> N1["BuildKit node A"]
    DRIVER --> N2["BuildKit node B (optional)"]
    N1 --> CACHE["Build cache"]
    N2 --> CACHE2["Node B cache"]
    N1 --> ART["Build result"]
    N2 --> ART
    ART --> OUT{"Target output"}
    OUT --> STORE["Docker image store (--load)"]
    OUT --> REG["Registry (--push)"]
    OUT --> FS["OCI/tar/local output or cache"]
```

This diagram is a conceptual model. Not every driver supports the same number of nodes, output types, or cache backends. **Each node can have its own cache**, so having multiple nodes does not mean they share a single cache directory.

### Distinguishing Frequently Confused Terms

| Term | Role | Example |
| --- | --- | --- |
| Docker CLI | Sends Docker management commands | `docker run`, `docker image ls` |
| Buildx plugin | Controls build execution and manages builders | `docker buildx build`, `docker buildx ls` |
| BuildKit / `buildkitd` | Executes build steps and manages cache | Solver, worker, frontend, exporter |
| Builder instance | Named object selected by Buildx | `dev-builder`, `ci-builder` |
| Builder node | Endpoint or BuildKit environment belonging to a builder | `dev-builder0` |
| Driver | Mechanism for creating/connecting to BuildKit | `docker`, `docker-container` |
| Docker context | Docker Engine endpoint configuration the CLI talks to | `default`, `desktop-linux`, SSH context |
| Image store | Image repository used by the corresponding Docker daemon during `docker run` | Images visible via `docker image ls` |

**Remember:** creating a new builder does not mean Docker has created an image; selecting another builder does not automatically move images between Docker daemons; deleting a builder does not delete application images previously loaded or pushed.

## 2. The Driver Determines Where the Builder Operates

Buildx supports multiple drivers. The driver is an important choice because it affects isolation, configurability, cache support, image export behavior, and where build data is stored.

| Driver | Where does BuildKit run? | Strengths | Things to note |
| --- | --- | --- | --- |
| `docker` | BuildKit integrated with the current Docker Engine | Easy to use for local builds; resulting images usually appear directly in the image store | BuildKit and exporter configuration depend on Engine/image store version; lacks the same customizability as standalone builders |
| `docker-container` | One or more BuildKit containers managed by Docker Engine | Separates cache and config from the default builder, convenient for Buildx/multi-platform | A successful build does not automatically load images into the image store; has its own builder container/cache lifecycle |
| `kubernetes` | BuildKit pods in a Kubernetes cluster | Uses cluster resources and enables scalable builders | Requires appropriate permissions, kubeconfig/namespace, and infrastructure setup |
| `remote` | Connects to a BuildKit service running at a remote endpoint | Leverages dedicated builders outside the local Docker host | Must self-operate and secure the BuildKit endpoint, cache, and registry credentials |

### Driver `docker`: The Default Builder

In a standard setup, Buildx has a `default` builder tied to the active Docker context. It uses the `docker` driver and the BuildKit built into Docker Engine. This is usually the experience users get right after installing Docker and running `docker build`.

The default builder is not a separate `buildkitd` container created by Buildx under the `docker-container` mechanism. You generally do not need to run `docker buildx create` just to build a simple Dockerfile.

### Driver `docker-container`: A Dedicated Builder

A builder using `docker-container` runs BuildKit inside a container managed by Buildx. It can have its own BuildKit version, resource settings, network, registry configuration, and cache separate from the default builder.

Example of creating a builder named `learning-builder`:

```bash
docker buildx create --name learning-builder --driver docker-container
```

This command creates the **builder configuration**. Pulling the BuildKit image, starting the backend, or checking readiness can happen during `--bootstrap` or on the first build. Without Internet access and if the BuildKit image is not cached yet, bootstrap may fail; that is a builder environment issue, not necessarily an application Dockerfile issue.

**Note:** `docker-container` is a **driver for the build process**, not directly tied to the container runtime used in production. An image exported by this builder can still run on any compatible Docker Engine.

## 3. Builder Instances, Nodes, and Docker Contexts

A **builder instance** can consist of one or more **nodes**. Each node represents a BuildKit endpoint executing work. When building for multiple architectures, you can use a single node capable of multi-platform builds or multiple nodes running on hosts with different architectures.

```text
Buildx builder: team-builder
  |
  +-- Node: team-builder0
  |     endpoint: Docker context/host A
  |     BuildKit worker: linux/amd64
  |
  +-- Node: team-builder1
        endpoint: Docker context/host B
        BuildKit worker: linux/arm64
```

A multi-node builder can dispatch platforms to suitable nodes. However, you must ensure endpoints, access permissions, drivers, and versions are compatible. **Do not assume nodes automatically share caches or have equal credentials to all registries.**

### Docker Context Is Not a Builder Instance

Inspect Docker contexts:

```bash
docker context ls
docker context show
```

Inspect builders:

```bash
docker buildx ls
```

The two lists can be related, but they are not identical:

- **Docker context** chooses the Docker Engine endpoint for general Docker commands.
- **Buildx builder** chooses the BuildKit backend for Buildx commands and may attach to one or more endpoints, including remote ones.
- `docker image ls` usually queries the **Docker daemon of the current context**, whereas a `docker-container` builder maintains its own build cache. That is why a build can succeed yet the image listing command does not show the new image.

If a team uses Docker Desktop, native Linux Docker Engine, and remote CI machines, check **both the context and the builder** before concluding an image or cache is missing.

## 4. Inspecting Builders Before Making Changes

These status-reading commands are a safe starting point:

```bash
docker version
docker context show
docker buildx version
docker buildx ls
```

`docker buildx ls` typically includes columns for builder, node, driver/endpoint, status, BuildKit version, and detected platforms. An asterisk `*` marks the builder currently selected by Buildx. Display formatting may vary across versions.

**Illustrative** example output, not guaranteed values on every machine:

```text
NAME/NODE         DRIVER/ENDPOINT    STATUS     BUILDKIT      PLATFORMS
default *          docker
 \_ default         \_ default       running    v0.x.x        linux/amd64, ...
learning-builder   docker-container
 \_ learning-builder0 \_ default      inactive   v0.x.x        linux/amd64, ...
```

Do not assume the `PLATFORMS` list guarantees every Dockerfile will build successfully for those platforms. If an image includes native binaries, dependencies, or compilation steps for a specific architecture, building also depends on executing target binaries, cross-compilers, and image contents.

Inspect details of a specific builder:

```bash
docker buildx inspect default
```

For a dedicated builder you created:

```bash
docker buildx inspect learning-builder
```

`inspect` can show nodes, endpoints, status, version, and platforms. Adding `--bootstrap` actively starts the required nodes and waits for BuildKit to become ready:

```bash
docker buildx inspect learning-builder --bootstrap
```

**This is no longer a read-only operation:** bootstrapping can pull images, create/start BuildKit containers, or connect backend resources; only run it when you have permissions for that environment.

## 5. Creating, Selecting, and Using a Builder

### 5.1. Creating a Builder with an Explicit Name and Driver

In a practice environment, create a new builder:

```bash
docker buildx create \
  --name learning-builder \
  --driver docker-container \
  --use
```

Meaning:

- `--name learning-builder`: assigns an easily recognizable name.
- `--driver docker-container`: requests an isolated BuildKit running in a container.
- `--use`: sets the newly created builder as the active Buildx builder.

If the name already exists, **do not overwrite or delete an in-use builder** just to rerun a lab exercise. Check `docker buildx ls` and use a different name for the lab.

Initialize the backend and check status:

```bash
docker buildx inspect learning-builder --bootstrap
docker buildx ls
```

### 5.2. Switching Between Builders

```bash
docker buildx use default
docker buildx use learning-builder
docker buildx ls
```

When running `use`, you switch the **builder selected by Buildx**. This action does not switch the Docker context, does not load images from the old builder, and does not copy cache.

You can specify a builder **for a single command** without changing the default selection:

```bash
docker buildx build --builder learning-builder --progress=plain -t demo:dev .
```

If an environment has multiple builders with similar names across configurations, check the exact endpoint. A builder name is not a security guarantee about which machine executes the work.

### 5.3. Do `docker build` and `docker buildx build` Always Use the Same Builder?

Do not assume so.

- `docker buildx build` uses the builder selected via `docker buildx use` or specified with `--builder`.
- `docker build` in normal usage picks the **default builder of the Docker Engine/context**, even if Buildx has a custom builder selected, unless you explicitly pass a supported builder flag or configure it accordingly.
- The `BUILDX_BUILDER` environment variable can influence builder selection for Buildx operations; inspect both CI environment variables and CLI flags if results are unexpected.

To reduce ambiguity in a pipeline, prefer writing explicitly:

```bash
docker buildx build --builder learning-builder \
  --progress=plain --load -t demo:dev .
```

The command above only works when the current directory has a valid Dockerfile and build context. The next hands-on section provides a complete example.

## 6. Hands-On Practice: A Dedicated Builder with Image Output and Cache

This lab uses Linux containers, a small image, and a Dockerfile requiring no external source code. You need the Docker CLI with the Buildx plugin, Docker Engine or Docker Desktop running, build permissions, and the ability to pull `alpine:3.21` if not already present. Shell examples use Bash/WSL syntax; in PowerShell you can run the same command on a single line.

**Only run this in a test environment.** `create`, `stop`, and `rm` affect the named builder; avoid using names that collide with CI/team builders.

### Step 1 – Create the Lab Directory and Dockerfile

Create a dedicated directory, e.g., `buildx-lab`, with a `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG GREETING=hello
RUN printf '%s\n' "$GREETING" > /greeting.txt

CMD ["cat", "/greeting.txt"]
```

The resulting image prints `/greeting.txt` when a container runs. No published ports, volumes, or application daemons are needed.

### Step 2 – Record the Current Builder Before Experimenting

```bash
docker context show
docker buildx ls
```

Note which builder currently has the `*`, especially if the machine has multiple Docker contexts. This helps restore the initial selection after the lab.

### Step 3 – Create a Dedicated Builder and Bootstrap

```bash
docker buildx create --name learning-builder \
  --driver docker-container --use

docker buildx inspect learning-builder --bootstrap
docker buildx ls
```

If `learning-builder` already exists from a previous attempt, use a different name or clean it up carefully after confirming it holds no cache you need to keep. Bootstrapping may pull the BuildKit image and create the backend container.

### Step 4 – Build and Explicitly Load the Image into Docker Engine

```bash
docker buildx build \
  --builder learning-builder \
  --progress=plain \
  --load \
  -t buildx-lab:loaded \
  .

docker image ls buildx-lab
docker run --rm buildx-lab:loaded
```

Expected output of `docker run`:

```text
hello
```

**Why use `--load`?** The `docker-container` driver does not guarantee loading images into the Docker Engine image store after every build. `--load` requests exporting the result in `docker` format into the appropriate image store so `docker run buildx-lab:loaded` can find the image.

### Step 5 – Build Without Declaring an Output

```bash
docker buildx build \
  --builder learning-builder \
  --progress=plain \
  -t buildx-lab:cache-only \
  .
```

Under a typical `docker-container` configuration, the build succeeds, yet the image result is only kept in the builder cache; you may see a notice that the result is not loaded into the image store. Verify:

```bash
docker image inspect buildx-lab:cache-only
```

`inspect` is expected **not to find the new tag** in the local image store. That is not an error if you intentionally only wanted the cached build result.

**Important exception:** some Buildx/driver configurations support auto-loading options, such as `default-load=true` in supported versions. When a builder is configured to auto-load or has another default output, behavior may differ from this example. Always inspect the actual driver options before drawing conclusions. For this lab, the key takeaway is that **output behavior is not identical by default across drivers**.

If you want to use the built image, rebuild with `--load` (which can reuse the cache):

```bash
docker buildx build --builder learning-builder \
  --load -t buildx-lab:cache-only .
```

### Step 6 – Observe the Cache

Re-run the same build:

```bash
docker buildx build --builder learning-builder \
  --progress=plain --load -t buildx-lab:loaded .
```

In BuildKit's output, eligible steps can appear as `CACHED`. You can also view the cache usage reported by the builder:

```bash
docker buildx du --builder learning-builder
```

`docker buildx du` only shows the cache view of the specified builder; it is not equivalent to `docker system df` for the entire Docker Engine. Cache entries can be evicted by garbage collection policies or differ when building on another builder.

Try changing the build argument to see dependent steps re-execute:

```bash
docker buildx build --builder learning-builder \
  --progress=plain --load \
  --build-arg GREETING=bonjour \
  -t buildx-lab:bonjour .

docker run --rm buildx-lab:bonjour
```

Expected output: `bonjour`. The `ARG` value changes the contents of `/greeting.txt` at build time; the runtime application only reads the output file and does not depend on the `ARG` variable existing at runtime.

### Step 7 – Restore the Builder and Clean Up the Lab

If you recorded the previous builder and want to switch back to `default`:

```bash
docker buildx use default
```

If another builder was active originally, select that **original name** instead of blindly forcing `default`. Only delete the test builder when you are certain no other job is using it:

```bash
docker buildx stop learning-builder
docker buildx rm learning-builder
```

`stop` stops the backend managed by the builder without necessarily deleting builder config/cache; `rm` removes the builder instance and may clean up backend resources/cache depending on the driver and state-retention options. **Do not run `rm` on a builder serving CI or holding cache that the team needs.**

Loaded images such as `buildx-lab:loaded` remain resources in the Docker Engine image store and do not automatically disappear when the builder is deleted. You can clean them up separately when no longer needed:

```bash
docker image rm buildx-lab:loaded buildx-lab:cache-only buildx-lab:bonjour
```

If a tag was not loaded or has already been removed, omit it from the cleanup command. Do not remove images currently used by other containers.

## 7. Safe Builder Lifecycle Management

The primary management commands have distinct effects:

| Command | Effect | When to use |
| --- | --- | --- |
| `docker buildx ls` | Lists builders and nodes; reads status | Want to know which builders exist and which is selected |
| `docker buildx create` | Creates a builder/node configuration per driver | Need a dedicated builder for local, CI, or remote use |
| `docker buildx use NAME` | Selects the builder for Buildx commands | Switch the active build backend |
| `docker buildx inspect NAME` | Views configuration and status details | Diagnose driver, endpoint, platforms |
| `docker buildx inspect NAME --bootstrap` | Starts/checks the BuildKit backend | After creating a builder or when a node is not running |
| `docker buildx stop NAME` | Stops the builder's BuildKit nodes when supported by the driver | Want to stop using resources without deleting configuration |
| `docker buildx rm NAME` | Removes the builder instance, affecting backend resources depending on driver | Builder is no longer needed |
| `docker buildx du --builder NAME` | Views builder cache usage | Monitor cache disk usage |
| `docker buildx prune --builder NAME` | Cleans build cache of the target builder per options | Intentionally reclaim disk space |
| `docker buildx build --builder NAME ...` | Runs a build using the specified builder | Pipelines with multiple builders to avoid ambiguity |

Reading status is not the same as creating or deleting resources. In particular, `--bootstrap`, `stop`, `rm`, and `prune` can modify live resources.

### `prune` Is Different from `rm`

`docker buildx prune` cleans **cache records** managed by the builder according to policies/filters; it is not a command to delete the builder. Conversely, `docker buildx rm` deletes the builder definition and may remove backend resources.

Before pruning cache:

- Verify the right builder with `docker buildx ls` and `docker buildx inspect`.
- Confirm whether any jobs are currently building or relying on warm cache.
- Check disk usage with `docker buildx du --builder NAME`.
- Expect the next build to be slower because caches must be rebuilt.

Do not run broad prune commands just while diagnosing a Dockerfile error. If an image must be kept for rollback, ensure it has been **exported as a proper artifact** and stored in an official location; a builder's cache is not a release repository.

## 8. Builder Outputs: `--load`, `--push`, and Export Types

A build can succeed yet **not produce a runnable image in the local Docker daemon** if an appropriate output was not chosen. Separate two things:

1. The builder creates the build result.
2. The result is **exported** to the destination where it will be used.

```mermaid
flowchart TD
    B["docker buildx build"] --> K["BuildKit produces result"]
    K --> C["Result/cache inside builder"]
    C --> A{"Choose output"}
    A -->|"--load"| L["Docker Engine image store"]
    A -->|"--push"| R["Container registry"]
    A -->|"--output ..."| O["Tar / OCI / local filesystem"]
    A -->|"No output on standalone driver"| X["Result may remain only in cache"]
```

### `--load`

```bash
docker buildx build --builder learning-builder \
  --platform linux/amd64 --load -t app:local .
```

`--load` is equivalent to requesting export via the `docker` exporter to the Docker Engine image store. This is generally the right choice for **a single platform** when you need to run the image locally right away.

Loading multi-platform images depends on the driver and image store capabilities; classic image stores do not support loading a multi-platform manifest list via standard `--load`. Do not treat `--load` as a universal option for every platform combination.

### `--push`

```bash
docker buildx build --builder learning-builder \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/app:1.0.0 \
  --push .
```

This is a syntax example with a fictional hostname. To run it for real, you need registry permissions and a builder capable of building both platforms. The multi-platform result is pushed to the registry, from which hosts can pull the variant matching their platform.

`--push` **does not mean the image is automatically loaded into the local Docker Engine**. Inspect the pushed manifest with Buildx when authorized:

```bash
docker buildx imagetools inspect registry.example.com/team/app:1.0.0
```

### `--output`

Buildx also has exporters such as `local`, `tar`, `oci`, or `image` depending on driver/config. For example, exporting the final stage's filesystem contents to a local directory:

```bash
docker buildx build --builder learning-builder \
  --output type=local,dest=./out .
```

This command can write artifacts into `./out` on the host running the CLI according to the exporter mechanism, **without creating a running container**. Use it only after ensuring the output path is writable and contains no files you need to preserve, as results can conflict with existing contents.

## 9. Builders and Multi-Platform Builds

When specifying:

```bash
docker buildx build --platform linux/amd64,linux/arm64 ...
```

the builder must be able to produce valid results for each platform. Common strategies:

1. **QEMU/binfmt emulation:** one host executes certain binaries for another architecture via emulation; can be slow and incompatible with some workloads.
2. **Multiple native nodes:** a builder orchestrates AMD64 and ARM64 nodes, with each node building natively for its supported architecture.
3. **Cross-compilation:** the Dockerfile/toolchain builds target binaries from another platform; platform args and targets must be configured properly.

BuildKit provides automatic args such as `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, and `TARGETARCH`. To use them in a stage's `RUN` commands, they typically must be declared with `ARG` inside that stage.

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY . .
RUN GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/app ./cmd/app
```

This example illustrates the principle and only builds when a suitable Go project is present. It shows how the **builder selects platforms** while the Dockerfile uses **target args to compile**. With specific native dependencies, cross-building may require additional libraries and tools.

### Attaching Additional Nodes to a Builder

Buildx can create multi-node builders via `create --append` and appropriately configured endpoints. In practice, workflows can attach Docker contexts/endpoints of different architectures into a single shared builder.

Do not blindly copy multi-node commands to production servers without understanding TLS/SSH, Docker API permissions, inter-node connectivity, and registry addresses. For each node, verify:

- Is the platform actually supported by the worker?
- Can the node reach the required source, registry, and cache backends?
- Are CA certificates, proxies, DNS, and authentication credentials provided in the right place?
- Are CPU/RAM/disk resources and current load appropriate?

The `PLATFORMS` list in `docker buildx ls` is only a starting point, not a substitute for an actual build/test on the target platform.

## 10. Which Builder Owns the Cache and How Can It Be Shared?

A `docker-container` builder usually has a cache separate from the default builder. When the builder is deleted or the BuildKit container is cleaned up, cache can be lost. A fresh CI runner may start with a **cold cache** even if the same Dockerfile built quickly on another machine.

Buildx allows declaring cache exporters/importers. Example of CI using a registry cache:

```bash
docker buildx build \
  --builder learning-builder \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
  --platform linux/amd64 \
  -t registry.example.com/team/app:1.0.0 \
  --push .
```

This is a template for an existing registry and a builder supporting that cache backend. It requires push/pull permissions, retention management, and trust configuration. `mode=max` can provide additional cache for intermediate stages but consumes more storage.

**Key distinction:**

| Data | What is it used for? | Should it be treated as a release artifact? |
| --- | --- | --- |
| Builder's internal build cache | Avoid re-running unchanged operations | **No** |
| Remote cache (registry/local...) | Share cache between runners/builders | **No** |
| Image exported via `--load` | Run locally on the loaded Docker Engine | Usable locally, but tags/digests must be managed |
| Image exported via `--push` | Distribute via registry | **Yes**, once it passes testing, signing/verification, and access controls |
| Output `local`/`tar`/`oci` | Export files or image artifacts in a dedicated format | Depends on purpose and verification process |

Do not use "the builder already built this image" as proof that it has been released. A build without `--push` will not create an image in the registry, and exporting cache is not equivalent to exporting an image.

## 11. Builder Resources, Networking, and Configuration

When using the `docker-container` driver, BuildKit may need separate CPU, RAM, disk, cache, and network paths. Common issues:

- **Builder bootstrap failure:** unable to pull the BuildKit image, daemon not running, lacking container creation permissions, or out of resources.
- **`FROM` times out:** the BuildKit worker cannot reach the registry/DNS/proxy/CA, even if another container or terminal on the host can.
- **`RUN npm ci` fails:** the build step has its own network environment and proxy/CA settings compared to pulling base images.
- **Build hits OOM or disk full:** the BuildKit worker has resource limits; caches and outputs can consume large amounts of space.
- **Remote/Kubernetes builder cannot see files or credentials:** the endpoint sits outside the laptop, so context transfer and authentication must be designed explicitly.

For a `docker-container` builder, certain settings can be passed during `docker buildx create`, such as `--driver-opt` or `--buildkitd-config`, depending on Buildx version support. Instead of editing random files inside the BuildKit container, manage configuration through supported driver mechanisms and document changes in operational docs.

### Securing Endpoints and Cache

Control over a Docker daemon or BuildKit builder carries high privilege; do not expose an unauthenticated Docker socket or BuildKit endpoint over public networks. For remote builders, use encrypted and authenticated channels according to your infrastructure standards.

Do not pass real passwords/tokens via `ARG` or `ENV` just because the builder runs remotely. BuildKit supports `RUN --mount=type=secret` and `docker buildx build --secret` for build-time secrets. Secret contents can still leak if the build command itself prints them to logs or writes them into the image; design build steps not to do so.

Cache is also data that must be protected: it may contain intermediate results, binaries, or files generated in stages excluded from the runtime image. Only import cache from trusted sources; control cache write permissions in CI/CD.

## 12. Diagnosing Builder Issues

```mermaid
flowchart TD
    A["Buildx build fails or output is missing"] --> B["docker context show + docker buildx ls"]
    B --> C{"Is builder/node running?"}
    C -->|"No"| D["docker buildx inspect NAME --bootstrap"]
    C -->|"Yes"| E{"Did build complete?"}
    D --> E
    E -->|"No"| F["--progress=plain: which step failed?"]
    F --> G["Check Dockerfile, registry, permissions, DNS, CA, proxy, resources"]
    E -->|"Yes"| H{"Is image in docker image ls?"}
    H -->|"No"| I["Check --load / --push / --output and driver"]
    H -->|"Yes"| J["docker run or docker image inspect"]
    I --> K["Re-export result to the right destination"]
```

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `docker buildx` command not recognized | Missing plugin, broken plugin, or Docker CLI too old | `docker buildx version` and OS installation method |
| `docker buildx build` runs but differs from `docker build` | The two commands select different builders | `docker buildx ls`, `docker context show`, `--builder` flag |
| New builder shows `inactive` status | Not bootstrapped yet or backend stopped | `docker buildx inspect NAME --bootstrap` |
| Build succeeds but image does not appear locally | Custom driver does not auto-load; another output used or cache-only | Check `--load`, `--push`, `--output`, and driver |
| `--load` errors on multi-platform output | Image store/exporter does not support chosen load mode | Use `--push` for multi-platform or select a single suitable platform |
| Builds fast on laptop but CI always hits cold cache | Different runner/builder/cache | `docker buildx ls`, `docker buildx du`, cache-to/cache-from |
| Dockerfile is fine but registry pull times out | BuildKit node network/proxy/DNS/CA | Builder endpoint, network, trust store, logs |
| Platform is listed yet binary fails to execute | Emulation/cross-compile or dependency incompatibility | Build and actually test on target platform |
| `docker buildx rm` makes the next build slow | Builder cache was removed with the backend | Use cache exporter/importer, manage builder lifecycle |
| `docker run` uses old image | Local tag was not reloaded or different context | `docker image inspect`, `--load`, `docker context show` |

### Short Investigation Command Set

```bash
docker context show
docker buildx version
docker buildx ls
docker buildx inspect learning-builder
docker buildx du --builder learning-builder
docker image ls
```

Replace `learning-builder` with the actual builder name. Only add `--bootstrap` when you intend to start the backend and are authorized to do so. In CI, capturing `--progress=plain` output helps pinpoint issues in base image pulls, `RUN` steps, image export, or registry pushes.

## 13. Self-Check Questions and Exercises

**Exercise 1 – Builder and Docker context.** A laptop has contexts `default` and `desktop-linux`, plus a builder `ci-builder` using the `docker-container` driver. If you run `docker buildx use ci-builder`, do application containers in `docker ps` automatically switch to the builder's daemon? Why or why not?

**Exercise 2 – Missing image after build.** `docker buildx build -t app:dev .` on a `docker-container` builder finishes successfully, yet `docker image ls app` is empty. Identify two ways to distribute output suited for local execution and for a registry.

**Exercise 3 – Cache on another runner.** A build is fast on a personal machine but very slow on a fresh CI runner. What details should be compared between the two builders? How can a registry cache help, and what are the operational risks?

**Exercise 4 – Multi-platform builder.** A development team needs images for `linux/amd64` and `linux/arm64`. Name three strategies for a builder to perform multi-platform builds and explain why just looking at the `PLATFORMS` column is insufficient.

**Exercise 5 – Builder lifecycle.** Distinguish `docker buildx stop`, `docker buildx rm`, and `docker buildx prune` by affected target. When can a removal action slow down the next pipeline run?

**Exercise 6 – Builder fails to pull base image.** `docker pull alpine:3.21` works on the default Docker daemon, but `docker buildx build --builder ci-builder ...` fails with x509 or DNS errors at `FROM`. Which environment should be inspected?

**Exercise 7 – `docker build` vs. `docker buildx build`.** After `docker buildx use learning-builder`, you run two similar build commands and observe different cache/output behavior. State the likely cause and how to specify the builder explicitly for a pipeline.

### Answer Guidelines

1. No. `buildx use` selects the BuildKit builder for Buildx operations; the Docker context/daemon used by `docker ps` is a separate setting.
2. Local builds can use `--load`; distributing images to a registry can use `--push`. Check the actual driver and output mode.
3. Compare driver, endpoint/node, BuildKit version, existing cache, platforms, and registry permissions. Remote cache helps reuse results, but cache sources, credentials, network cost, and retention must be protected.
4. Emulation, multiple native nodes, or cross-compilation. Real capability depends on the Dockerfile, toolchain, runner/architecture, and testing on the target platform.
5. `stop` stops the backend; `rm` removes the builder instance/related resources; `prune` cleans cache. Losing warm cache can force many steps to re-run on the next build.
6. Inspect the BuildKit node of `ci-builder` (network, proxy, DNS, CA, credentials); do not assume the default daemon's network/trust settings apply.
7. `docker build` typically uses the Engine/context default builder, while `docker buildx build` uses the Buildx-selected builder; specify `--builder learning-builder` or configure the builder explicitly.

## Conclusion

**A builder instance is the build execution target managed by Buildx, not an image or application container.** It has its own driver, nodes, endpoints, cache, and output policy. With the default `docker` builder, the build experience is tightly coupled to Docker Engine; with an isolated builder such as `docker-container`, you must also account for the `buildkitd` lifecycle and how results are exported using `--load`, `--push`, or `--output`.

To manage builders safely, start with `docker buildx ls` and `docker buildx inspect`, choose builders explicitly for pipelines, start backends with `--bootstrap` when needed, and only run `stop`/`rm`/`prune` on the intended target after verifying impact. Combining that management discipline with BuildKit caching, multi-platform builds, resource controls, and supply-chain security makes Docker builds predictable, diagnosable, and consistent in operation.
