# Buildx, Builders, and Selecting Platforms During Build

## Context and Objectives

A container image may be built on a development machine with an x86-64 CPU yet need to run on an ARM64 server, or vice versa. If an artifact is built for the wrong architecture, the container can fail to start with errors like exec format error. Trying to build images for multiple architectures in an unsuitable environment can result in slow builds, missing compilers, or images that only run on one group of machines.

Docker Buildx extends Docker's build command using BuildKit. Buildx lets you select builders, manage build nodes, declare target platforms, and export artifacts in multiple formats. A builder can run BuildKit locally, inside a dedicated container, on Kubernetes, or at a remote endpoint.

When working with Buildx, distinguish three concepts:

- **Buildx:** the CLI plugin that orchestrates builds and selects builders.
- **Builder:** the BuildKit environment that executes build steps, manages cache, and produces outputs.
- **Platform:** the operating system, CPU architecture, and optionally the architecture variant an image is built to run on, such as linux/amd64, linux/arm64, or linux/arm/v7.

The platform of the machine running the build command can differ from the target platform. BuildKit calls the build environment platform BUILDPLATFORM, while the platform the artifact targets is TARGETPLATFORM.

This lesson belongs to the **CPU Architecture and Operating System Compatibility** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, as well as distinguish containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles.

After this lesson, learners will be able to:

- Explain the roles of Buildx and BuildKit in the image build workflow.
- Distinguish builders, builder nodes, drivers, and target platforms.
- Create, select, inspect, and manage builders with Docker Buildx.
- Read the list of platforms supported by a builder.
- Select platforms matching the target operating system and architecture.
- Distinguish native builds, emulation via QEMU, and cross-compilation.
- Use automatic variables BUILDPLATFORM, TARGETPLATFORM, TARGETOS, and TARGETARCH in Dockerfiles.
- Build single-architecture and multi-platform images.
- Choose appropriate outputs such as --load, --push, or OCI archives.
- Verify manifests/indexes and image platforms after building.
- Diagnose wrong-architecture errors, missing QEMU, unsupported builder platforms, and cross-compiler errors.

## What Do Buildx and BuildKit Do?

### BuildKit Is the Build Execution Engine

BuildKit is the backend executing the build process according to a Dockerfile or build definition. It analyzes dependencies between steps, executes stages, manages caches, and produces the output image or artifact.

Key capabilities include:

- Building independent stages with dependency optimization.
- Reusing cache across builds.
- Supporting multi-platform builds.
- Supporting various output types.
- Supporting secrets and SSH forwarding during builds.
- Running across multiple drivers and builder environments.

BuildKit is the execution engine; Buildx is the CLI interface enabling users to pick builders and control these features.

### Buildx Is the Interface for Managing Builders and Builds

Common commands:

    docker buildx version
    docker buildx ls
    docker buildx inspect
    docker buildx build --help

Buildx provides operations:

- create: create a new builder or append nodes to a builder.
- use: select the default builder for Buildx commands in the current context.
- inspect: view builder details and bootstrap/initialize it when needed.
- ls: list builders and nodes.
- build: execute a build.
- stop: stop a builder.
- rm: remove a builder from Buildx configuration.

docker build on modern Docker versions typically uses BuildKit according to engine configuration, yet Buildx offers a clearer interface for managing builders and multi-platform workflows.

### What Does a Builder Consist Of?

A builder is a BuildKit endpoint configuration used by Buildx. A builder can contain one or more nodes. Each node connects to a BuildKit daemon or worker capable of executing builds on a specific set of platforms.

    Developer CLI
        |
        v
      Buildx
        |
        v
      Builder
        |
        +-------------------+
        |                   |
        v                   v
    Node amd64          Node arm64
    BuildKit            BuildKit
        |                   |
        +---------+---------+
                  |
                  v
             Build output

A multi-node builder can route stages or platforms to matching nodes. Actual distribution depends on BuildKit, node capabilities, caching, and build dependencies.

## What Is an Image Platform?

### Platform Structure

Platforms are typically represented as:

    os/architecture[/variant]

Examples:

| Platform | Meaning |
|---|---|
| linux/amd64 | Linux on x86-64 architecture |
| linux/arm64 | Linux on 64-bit ARM |
| linux/arm/v7 | Linux on 32-bit ARM, v7 variant |
| windows/amd64 | Windows on x86-64 |
| linux/ppc64le | Linux on 64-bit little-endian PowerPC |
| linux/s390x | Linux on IBM Z |

Platform is not solely a CPU name. Operating system, ABI, libc, kernel features, and native libraries also affect application compatibility.

A linux/amd64 image does not automatically run natively on a linux/arm64 host. The runtime can use emulation if the host is configured properly, but emulation has limitations and performance overhead.

### Host Platform vs. Target Platform

Suppose the development machine is Linux/amd64, while the application needs to deploy to Linux/arm64:

- Host/build platform: linux/amd64.
- Target platform: linux/arm64.

If the Dockerfile runs an ARM64 compiler directly inside an ARM64 stage on an amd64 host, the builder needs emulation capabilities or a native ARM64 node. If the compiler supports cross-compilation, you can run the native amd64 compiler while generating an ARM64 binary.

Do not use the output of uname -m on the build machine to infer the target platform. Explicitly identify the deployment platform and pass it via --platform.

### Checking Host and Image Platforms

On a Linux host:

    uname -s
    uname -m

Inspect image metadata:

    docker image inspect --format '{{.Os}}/{{.Architecture}}' IMAGE

Inspect manifests from a registry:

    docker buildx imagetools inspect nginx:alpine

imagetools output can display the image index and child manifests per platform. A multi-platform tag can point to an index containing multiple manifests.

## Buildx Builder Drivers

The driver determines how the BuildKit daemon is created and managed.

### Docker Driver

The docker driver uses the BuildKit instance built into Docker Engine. This is usually the simplest option for basic build workflows.

Characteristics:

- Tied to the current Docker daemon.
- Easy to use, minimal separate configuration.
- Output images are typically placed in Docker's image store by default.
- Some advanced BuildKit features and configurations may be limited compared to standalone drivers.

List builders:

    docker buildx ls

The default builder is usually named default and uses the docker driver. There is no need to create a new builder if current build needs are satisfied by this driver.

### Docker-Container Driver

docker-container runs the BuildKit daemon inside a separate container. This is a common choice when needing an isolated builder, custom BuildKit configuration, cache exports, or multi-platform workflows.

Create a builder:

    docker buildx create \
      --name container-builder \
      --driver docker-container \
      --use

Bootstrap and inspect details:

    docker buildx inspect --bootstrap

The BuildKit container is managed by Docker. Output images do not necessarily appear automatically in docker image ls; you must choose an output such as --load, --push, or --output.

If no appropriate output is specified, the build result may remain solely in the builder's cache without being loaded into the local image store or pushed to a registry.

### Kubernetes Driver

The Kubernetes driver runs BuildKit workers as Pods in a Kubernetes cluster. This approach is useful when organizations want to utilize cluster build resources or manage builders centrally.

Characteristics:

- Builders can run in a selected Kubernetes namespace.
- Replicas and resources can be configured for BuildKit Pods.
- Requires proper RBAC, networking, and storage.
- Output images still need to be exported to a registry or selected output backend.

Do not create builders on a production cluster purely for testing without evaluating resources, permissions, and network policies. Large build workloads can compete with applications for CPU, memory, and disk.

### Remote Driver

The remote driver connects to an existing BuildKit daemon at another endpoint. It fits scenarios where builders are managed separately by a platform team or CI service.

Requires managing:

- Endpoints and certificates.
- Authentication.
- Network reachability.
- Version compatibility between client and BuildKit.
- Cache and output policies.
- Source/build context access permissions.

A remote endpoint does not become trustworthy merely because a connection succeeds. The builder can read the build context and receive forwarded secrets; manage the builder as a component with access to source code and artifacts.

### Comparing Drivers

| Driver | Where BuildKit Runs | Best Use Case | Notes |
|---|---|---|---|
| docker | Inside Docker Engine | Simple builds, dev environments | Fewer standalone configuration options |
| docker-container | Dedicated BuildKit container | CI, advanced caching, multi-platform | Requires explicit output selection |
| kubernetes | Pods in Kubernetes | Builders sharing cluster resources | Needs RBAC, storage, and capacity |
| remote | Remote BuildKit endpoint | Platform-managed builders | Needs endpoint and context security |

## Creating and Managing Builders

### Listing Builders

    docker buildx ls

Output typically shows:
- Builder name.
- Driver.
- Endpoint/node.
- Platforms advertised as supported by the node.
- Which builder is currently selected.

An asterisk * usually marks the current builder. The platform list may include native platforms and platforms supported via emulation.

### Creating a Dedicated Builder

    docker buildx create \
      --name dev-builder \
      --driver docker-container \
      --use

Initialize:

    docker buildx inspect --bootstrap

bootstrap tells Buildx to start the builder if necessary and retrieve worker/platform details. The first run may pull the BuildKit image or create a container, requiring network connectivity and appropriate permissions.

### Switching Builders

    docker buildx use dev-builder

Check the active builder:

    docker buildx ls

The selected builder affects subsequent docker buildx build commands. In CI, explicitly select the builder in the job to avoid depending on CLI state from previous runs.

You can specify the builder directly during a build:

    docker buildx build --builder dev-builder .

This keeps pipelines explicit and reduces errors from accidentally using the wrong default builder.

### Creating a Multi-Node Builder

A builder can combine different native nodes. For example, create a builder with an amd64 node:

    docker buildx create \
      --name multiarch \
      --node amd64 \
      --platform linux/amd64 \
      ssh://builder-amd64

Append an ARM64 node:

    docker buildx create \
      --append \
      --name multiarch \
      --node arm64 \
      --platform linux/arm64 \
      ssh://builder-arm64

Select and bootstrap:

    docker buildx use multiarch
    docker buildx inspect --bootstrap

The SSH endpoints in this example are hostnames with preconfigured access permissions. Remote nodes must run compatible BuildKit and have proper connectivity. Organizations may use other endpoints/container contexts depending on their actual infrastructure.

Multi-node builders allow BuildKit to pick the node matching each platform. This is often an effective approach when native builds/tests are needed across architectures, especially for workloads that do not cross-compile easily or are architecture-dependent.

### Stopping and Removing Builders

    docker buildx stop multiarch
    docker buildx rm multiarch

Removing a builder from configuration does not equate to deleting all remote caches or registry artifacts. Caches and node resources must be managed according to driver and infrastructure policies.

## Selecting Platforms When Building

### Building a Single Specific Platform

To build an image for Linux/ARM64:

    docker buildx build \
      --platform linux/arm64 \
      --tag registry.example.com/team/api:arm64-test \
      --push .

For Linux/AMD64:

    docker buildx build \
      --platform linux/amd64 \
      --tag registry.example.com/team/api:amd64-test \
      --push .

--platform sets the target platform for build outputs. If the Dockerfile has multiple stages, BuildKit applies the target platform to stages per FROM rules, unless the Dockerfile specifies a separate platform for a stage.

### Building Multiple Platforms Simultaneously

Example building an image supporting amd64 and arm64:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --tag registry.example.com/team/api:2.4.0 \
      --push .

Buildx produces multi-platform output, typically published as an image index/manifest list pointing to separate manifests for each platform.

When a client pulls the image:
1. The registry returns the image index.
2. The runtime selects the manifest matching the node's platform.
3. The runtime downloads the config and layers for that manifest.
4. The container runs binaries of the correct architecture.

A single tag can serve multiple architectures if the index contains corresponding manifests.

### Verifying Multi-Platform Results

After pushing:

    docker buildx imagetools inspect registry.example.com/team/api:2.4.0

Verify that the platform list includes all targets:

    linux/amd64
    linux/arm64

You can inspect the raw manifest if needed:

    docker buildx imagetools inspect --raw \
      registry.example.com/team/api:2.4.0

Raw output can be an OCI index or Docker manifest list depending on media type and registry. Verify digests and descriptors rather than relying solely on tag names.

### --load, --push, and --output

Buildx supports multiple output types:

- --load: shorthand for the Docker exporter, loading the image into the local Docker image store.
- --push: shorthand for the registry exporter, pushing the image to a registry.
- --output: choose a specific exporter and output configuration.

Example loading a single-platform image into the local store:

    docker buildx build \
      --platform linux/amd64 \
      --load \
      --tag local/api:test \
      .

Pushing to a registry:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --push \
      --tag registry.example.com/team/api:2.4.0 \
      .

Exporting an OCI archive:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --output type=oci,dest=api-image.tar \
      .

The ability to load multi-platform images into the local store depends on the Docker Engine and image store in use. For workflows needing broad compatibility, --push to a registry or OCI output cleanly preserves the multi-platform index. Do not assume --load always handles multi-platform identically across all versions.

## QEMU Emulation and binfmt_misc

### Why Is Emulation Needed?

Suppose the builder runs on amd64, but the Dockerfile needs to execute commands in an arm64 stage. An amd64 CPU cannot directly execute ARM64 binaries. QEMU user-mode emulation can translate instructions of another architecture to run inside a Linux environment.

Linux typically uses binfmt_misc to register handlers for cross-architecture executables. When BuildKit needs to run an ARM64 binary on an amd64 host, the kernel can hand off execution to the registered QEMU binary.

### Checking Platforms Supported by a Builder

    docker buildx inspect --bootstrap

The Platforms list may include platforms supported via QEMU. However, this list does not indicate that builds will be fast or that every program will work flawlessly.

### Advantages and Limitations of QEMU

Advantages:
- No physical machines/VMs needed per architecture.
- Easy to get started with multi-platform builds.
- Useful for basic builds and checks.

Limitations:
- Slower than native execution, especially for compilers or heavy workloads.
- Some syscalls or kernel behaviors may differ.
- Certain toolchains, package scripts, or tests may be incompatible.
- Builds can consume high CPU/memory and take longer.
- Does not replace testing on target hardware.

QEMU fits many typical workflows, yet it should not be treated as a guarantee of absolute compatibility.

### Setting Up QEMU

Docker Desktop environments usually provide emulation in suitable configurations. On Linux hosts, installing and registering binfmt handlers may be required per platform guidelines.

Some setup methods run a container with privileged access to register kernel handlers. Only use trusted images/tools and perform this on hosts you are authorized to administer. Never run privileged commands from unknown sources on production nodes.

After configuring, check again:

    docker buildx inspect --bootstrap

If the platform still does not appear or commands running target binaries report exec format error, check binfmt registration, QEMU version, host architecture, and builder nodes.

## Native Builds and Multi-Node Builders

### When Should Native Nodes Be Used?

A native node runs on a CPU whose architecture matches the target platform. For example:
- An amd64 node builds amd64 stages.
- An arm64 node builds arm64 stages.

Advantages:
- Near-native performance.
- Avoids emulation limitations.
- Suitable for cgo, native packages, and CPU-dependent tests.
- Allows testing binaries on real architecture.

In return, you must manage multiple machines or VMs, remote endpoints, caches, networking, and security.

### Combining Multiple Nodes in One Builder

A multi-node builder groups endpoints into a single logical builder. Buildx/BuildKit can select the node matching each platform.

    Builder: multiarch
       |
       +-- node-amd64 (native linux/amd64)
       |
       +-- node-arm64 (native linux/arm64)
       |
       +-- output: OCI index
              |
              +-- manifest amd64
              +-- manifest arm64

Multi-node configurations must ensure:
- Stable node endpoints.
- Compatible BuildKit versions.
- Accurate platform declarations.
- Registry/cache accessibility from all nodes.
- Secrets and source contexts transmitted per policy.
- Caches do not mix wrong-architecture artifacts.

### Choosing Native vs. Emulation

| Need | Suggested Choice |
|---|---|
| Small experimental builds, few stages | QEMU may suffice |
| Heavy compilation or package builds | Native nodes or cross-compilation |
| Testing specific CPU/kernel behavior | Native target hardware |
| Multiple platforms in large-scale CI | Multi-node builder or builder fleet |
| Pure Go apps supporting cross-compile | Build on BUILDPLATFORM and set GOOS/GOARCH to target |
| C/C++ apps with cgo | Native nodes or properly configured cross toolchain/sysroot |

## Cross-Compilation in Dockerfiles

### Distinguishing BUILDPLATFORM and TARGETPLATFORM

BuildKit provides several automatic platform ARGs:

- BUILDPLATFORM: platform of the node executing the build stage.
- BUILDOS: operating system of the build node.
- BUILDARCH: architecture of the build node.
- BUILDVARIANT: architecture variant of the build node.
- TARGETPLATFORM: target platform of the image.
- TARGETOS: target operating system.
- TARGETARCH: target architecture.
- TARGETVARIANT: target architecture variant.

These automatic ARGs are available in global scope for use in FROM. To use them inside a stage's RUN commands, declare ARG inside that stage.

### Go Cross-Compilation Example

    # syntax=docker/dockerfile:1

    FROM --platform=$BUILDPLATFORM golang:1.24 AS build
    ARG TARGETOS
    ARG TARGETARCH

    WORKDIR /src
    COPY go.mod go.sum ./
    RUN go mod download
    COPY . .

    RUN CGO_ENABLED=0 \
        GOOS=$TARGETOS \
        GOARCH=$TARGETARCH \
        go build -o /out/api ./cmd/api

    FROM scratch
    COPY --from=build /out/api /api
    ENTRYPOINT ["/api"]

The build stage runs on BUILDPLATFORM, so the Go compiler does not need emulation just to run. TARGETOS and TARGETARCH control the output binary. The final stage is built for the target platform chosen by the Buildx command.

Multi-platform build:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --push \
      -t registry.example.com/team/api:2.4.0 \
      .

With CGO_ENABLED=0 and target-compatible dependencies, Go usually cross-compiles easily. If cgo is enabled, you need a cross-target compiler, sysroot, native libraries, and suitable linker configuration.

### Examples with Other Compilers

The same principle applies to Rust, C/C++, or other toolchains, though specifying target triples and installing cross-compilers differs.

For C/C++:
- Requires a compiler with matching target support.
- Requires target sysroot and headers.
- Requires native libraries of the right architecture.
- Requires compatible linker and runtime ABI.
- Requires testing binaries on the target or equivalent environment.

Merely renaming a binary or setting TARGETARCH is not enough to turn an amd64 binary into arm64. The compiler must actually generate machine code for the target.

### When Should Cross-Compilation Not Be Forced?

Some build scripts run tests, generate code, or invoke the freshly compiled executable. If the executable was built for a target different from the build host, scripts cannot run it on the host without QEMU.

You can separate:
- Build-time tools running on BUILDPLATFORM.
- Runtime artifacts cross-compiled for TARGETPLATFORM.
- Integration tests running on native nodes or controlled emulation environments.

Separating these steps helps avoid exec format error failures during the build.

## Checking Dockerfiles and Stage Platforms

### Default FROM Follows Target Platform

When Buildx builds with --platform linux/arm64, FROM stages without an explicit platform are typically resolved for the target platform. If the Dockerfile uses RUN to execute ARM64 binaries on an amd64 builder, emulation is required or the build stage must be switched to BUILDPLATFORM with cross-compilation.

### Using FROM --platform

Example:

    FROM --platform=$BUILDPLATFORM golang:1.24 AS build
    ...
    FROM --platform=$TARGETPLATFORM alpine:3.21
    ...

Use BUILDPLATFORM for native compilers and TARGETPLATFORM for runtime base images when you want to express intent explicitly. For the final FROM, the target platform is already the default when buildx specifies --platform, though writing it explicitly helps readers understand the design.

Do not mechanically set FROM --platform=$BUILDPLATFORM on every stage. If the runtime stage needs target libraries or binaries, it must use the proper target platform.

### Checking Base Image Platform Support

Before building:

    docker buildx imagetools inspect alpine:3.21
    docker buildx imagetools inspect golang:1.24

If a base image publishes no manifest for the target platform, BuildKit cannot synthesize that manifest merely because --platform was passed. Choose another base image, build the base image for that platform, or use a separate process.

## Build Cache and Platforms

### Cache Can Depend on Platform

BuildKit cache entries derive from inputs, commands, build args, and stage state. Stages for different platforms can produce different outputs, so cache entries must reflect the platform and related inputs.

Do not manually copy cache directories between different architectures or builders without understanding cache formats and keys. Use BuildKit-supported cache exporters/importers.

Registry cache example:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
      --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
      --push \
      -t registry.example.com/team/api:2.4.0 \
      .

A registry cache is a reusable build artifact, not a runtime image for deployment. Protect write access to caches since cache contents can influence future builds.

### Different Builders Have Different Caches

docker-container, kubernetes, or remote builders can store caches in separate locations. When switching builders, previous local caches may not automatically appear. Configure cache import/export if sharing cache across CI jobs or builder nodes.

A cache hit does not prove artifact compatibility. Output platform checks, tests, and scans are still required.

## Practical Multi-Platform Build Workflow

### Step 1: Define Targets

List where the image will run:
- Linux/amd64.
- Linux/arm64.
- Linux/arm/v7 if required by devices.
- Windows platforms if the workload uses Windows containers.

Verify target runtimes, kernels, ABIs, and dependencies. Do not add platforms simply because the builder can build them.

### Step 2: Check Base Images and Dependencies

Use imagetools inspect to confirm base images support each target. Check native packages, vendored binaries, and libraries for all platform variants.

### Step 3: Select a Builder

- Simple single-architecture build: docker driver may suffice.
- Dedicated BuildKit and multi-platform: docker-container.
- Cluster resources needed: kubernetes driver.
- Existing builder fleet: remote driver.
- Multi-architecture native builds/tests: multi-node builder.

### Step 4: Choose an Execution Strategy

- Use QEMU when workload suits it and overhead is acceptable.
- Use cross-compilation when the toolchain supports the target.
- Use native nodes for native packages, cgo, or specialized tests.

Strategies can be combined within the same Dockerfile: compiler runs natively, runtime stage uses target base, and certain verification steps run on native target nodes.

### Step 5: Build and Choose Output

Example:

    docker buildx build \
      --builder multiarch \
      --platform linux/amd64,linux/arm64 \
      --tag registry.example.com/team/api:2.4.0 \
      --push \
      .

Push output to the registry to preserve the image index and per-platform manifests.

### Step 6: Verify Manifests

    docker buildx imagetools inspect registry.example.com/team/api:2.4.0

Verify the platform list, digests, and media types. Record the index digest in release records if deployments pin multi-platform images.

### Step 7: Test on Targets

Pull and run the image on native amd64 and arm64 machines or equivalent environments. Verify:
- Binary starts up.
- Native libraries load.
- Healthcheck succeeds.
- Networking and storage function.
- Performance and resource usage are reasonable.
- Critical business operations succeed.

Emulation during build does not replace testing on target devices.

## Troubleshooting Buildx and Platform Errors

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| exec format error in RUN | Target binary executed on host without emulation | Check BUILDPLATFORM/TARGETPLATFORM, QEMU, and Dockerfile stages |
| no match for platform in manifest | Base image lacks a manifest for the target | imagetools inspect base image |
| Builder does not list needed platform | Node lacks QEMU/native support or wasn't bootstrapped | buildx inspect --bootstrap, binfmt, and node config |
| ARM64 build very slow on AMD64 | Stage running under QEMU | Cross-compile or use native ARM64 node |
| Build succeeds but missing in docker image ls | Output remains only in builder cache | Use --load, --push, or --output |
| Multi-platform build fails to load locally | Docker exporter/image store doesn't support that config | Push to registry or use OCI output; check image store/version |
| Binary has right architecture yet fails | Incompatible ABI/libc or native libraries | Check ldd, base image, dynamic loader, and target OS |
| ARM64 node pulls image then app crashes | Manifest matches but binary/dependency is broken | Test on native ARM64 and inspect logs |
| Cache not reused after changing builder | Cache lives on another builder | Configure cache import/export |
| TARGETARCH empty inside RUN | ARG not declared in stage | Declare ARG TARGETARCH inside stage |
| C/C++ cross-compile linking fails | Missing cross-compiler or sysroot | Check target triple, linker, and target libraries |

### Distinguishing exec format error from Other Runtime Errors

exec format error typically indicates the executable lacks a format/architecture compatible with the kernel or has no emulation handler. However, startup failures can also happen when a shebang interpreter does not exist or the file is malformed.

Check:
- file /path/to/binary from an environment with tools.
- Image platform metadata.
- ELF machine type.
- Shebang and interpreter.
- QEMU/binfmt registration.
- Platforms supported by the runtime node.

Never draw conclusions solely from the image tag name.

## Lab Exercise: Creating a Builder and Building for Two Platforms

The goal is to create a dedicated BuildKit builder, build an image for amd64 and arm64, and then verify the index.

### Step 1: Check Existing Builders

    docker buildx ls
    docker buildx version

Record the current builder, driver, and platform list.

### Step 2: Create a Dedicated Builder

    docker buildx create \
      --name lab-multiarch \
      --driver docker-container \
      --use

    docker buildx inspect --bootstrap

Confirm the builder initialized and inspect supported platforms. If a target is missing, check emulation or select a suitable node.

### Step 3: Prepare a Cross-Compile Dockerfile

Use the Go example above or an existing demo application from source. Confirm the compiler and dependencies support both architectures.

### Step 4: Build Multi-Platform and Push

    docker buildx build \
      --builder lab-multiarch \
      --platform linux/amd64,linux/arm64 \
      --tag registry.example.com/lab/api:multiarch-test \
      --push \
      .

Use an authorized lab registry and authenticate beforehand. Never push test images to production repositories.

### Step 5: Inspect Manifests

    docker buildx imagetools inspect registry.example.com/lab/api:multiarch-test

Confirm both linux/amd64 and linux/arm64 manifests are present. Save the index digest and child manifest digests for comparison if needed.

### Step 6: Verify on Native Environments

Pull the image on amd64 and arm64 machines. Confirm the runtime selects the right manifest and the application starts. If two physical machines are unavailable, use VMs or managed native CI environments; explicitly note when testing relies on emulation.

### Step 7: Clean Up the Lab Builder

    docker buildx stop lab-multiarch
    docker buildx rm lab-multiarch

Delete test tags per registry policy if no longer needed. Do not remove caches or shared builders belonging to other teams.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Buildx itself is the builder | Buildx is the orchestrating CLI; the builder is the executing BuildKit environment |
| --platform only selects the build machine's architecture | It selects the output's target platform |
| Builder supporting a platform means it is native | The platform may come from QEMU emulation |
| QEMU is equivalent to a native CPU | QEMU has overhead and compatibility limits |
| Simply changing TARGETARCH enables cross-compilation | Toolchain and dependencies must support the target |
| Every stage should run on BUILDPLATFORM | Runtime stages normally must match TARGETPLATFORM |
| A tag always contains one manifest | A multi-platform tag can point to an image index containing multiple manifests |
| Successful build means the image was pushed | You must specify --push, --load, or --output |
| --load always supports multi-platform | Behavior depends on exporter, Engine version, and image store |
| Builder cache is automatically shared across all nodes | Cache import/export and a suitable backend must be configured |
| Host uname -m determines the target | Host architecture can differ from target platform |
| Building under QEMU is enough to prove compatibility | Testing on native targets or equivalent environments is needed |

## Key Takeaways

Buildx is the CLI for selecting and controlling BuildKit builders. Builders can use docker, docker-container, kubernetes, or remote drivers; a builder can contain multiple nodes with different platforms. Use docker buildx ls, create, use, and inspect --bootstrap to manage and verify builders before building.

Platforms typically take the form os/architecture/variant. --platform defines target outputs, either as a single platform or a list of multiple platforms. Multi-platform builds usually output an image index containing individual manifests per architecture; use --push or OCI output to store multi-platform outputs cleanly and verify with imagetools inspect.

When host and target architectures differ, choose among QEMU emulation, cross-compilation, or native builder nodes. QEMU is convenient but incurs overhead; cross-compilation is fast when toolchains support it; native nodes fit architecture-dependent packages and tests. Use BUILDPLATFORM for stages where compilers run natively and TARGETOS/TARGETARCH to produce target binaries; runtime stages must contain artifacts for the right target. Finally, inspect manifests and test on matching native environments before release.
