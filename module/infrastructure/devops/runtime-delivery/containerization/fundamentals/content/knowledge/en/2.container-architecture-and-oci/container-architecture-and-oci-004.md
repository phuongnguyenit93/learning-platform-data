# Distinguishing Image Build Tools from Container Runtimes

## Context and Objectives

In the containerization workflow, **building an image** and **running a container** are two sequential tasks with different goals and tools. A build tool takes source code, a Dockerfile, or a build specification to produce a distributable image. A runtime takes an existing image, prepares the filesystem and isolated environment, and launches the application process.

This distinction is vital when designing CI/CD pipelines, selecting tools for developer workstations or Kubernetes nodes, and troubleshooting errors. An image that builds successfully is not guaranteed to run on every machine; a runtime can run an OCI-compatible image, but that does not mean it is responsible for compiling source code or creating images.

This lesson belongs to the chapter **Container Ecosystem Architecture and OCI Standards** of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while also practicing building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles.

After this lesson, learners can:

- Explain the inputs, outputs, and responsibilities of image build tools.
- Explain what a runtime must do to create and run a container from an image.
- Distinguish BuildKit, Buildah, and Docker Buildx from containerd, CRI-O, runc, and crun.
- Describe why some build tools may use an isolated environment or runtime underneath without being an application runtime.
- Trace the flow from source code to an image in a registry and then to a container process.
- Select the right tool layer when troubleshooting build failures, image distribution errors, or container startup issues.

## Two Stages with Two Different Outputs

We can start by looking at the output of each stage:

    Source code + Dockerfile + build context
                    |
                    v
            Image build tool
                    |
                    v
          Image with manifest, config,
              and filesystem layers
                    |
                    v
                 Registry
                    |
                    v
         Deployment host pulls image
                    |
                    v
        Engine / high-level runtime
                    |
                    v
           OCI runtime + kernel
                    |
                    v
       Running application process

**Building an image** produces a content-immutable artifact: an image comprising a manifest, configuration, and filesystem layers. This artifact can be tagged, identified by digest, stored in a registry, and moved between environments.

**Running a container** uses an image to create an execution environment on a specific machine. The runtime prepares the root filesystem, mounts, namespaces, cgroups, and security settings, then launches the configured process.

| Criterion | Build Image | Run Container |
|---|---|---|
| Goal | Package application into an image | Create an isolated environment and run a process |
| Main Inputs | Source code, build context, Dockerfile or build definition, build args | Image, container config, run command, and host resources |
| Output | Image manifest, configuration, and layers | Container/task and running or exited process |
| Typical Work | Install dependencies, compile, package files, create layers | Prepare rootfs, mounts, namespaces, cgroups, launch process |
| Representative Tools | BuildKit, Docker Buildx, Buildah, Buildpacks | containerd, CRI-O, runc, crun; often orchestrated via an engine |
| Primary Timing | During development or CI | During deployment or running the application |
| Common Failures | Wrong build context, missing dependencies, compile error, bad cache, wrong platform | Wrong entrypoint, missing env vars, missing permissions, mount error, insufficient resources |

The two stages are linked through the image. A runtime does not need source code or a Dockerfile to run a properly built image; a build tool does not need to keep the application process running after exporting the image.

## What Do Image Build Tools Do?

An image build tool transforms a set of inputs into an image in a distributable format. Depending on the tool, inputs may include:

- **Build context:** the set of files sent or provided to the builder, usually the project directory.
- **Dockerfile or build definition:** describes the steps to create the filesystem and image configuration.
- **Build arguments and build environment variables:** parameters adjusting the build process.
- **Base image:** the foundational image used as the starting point for a stage.
- **Platform information:** target OS and architecture, such as `linux/amd64` or `linux/arm64`.
- **Credentials and dependency sources:** access to registries or package repositories needed during the build.

The builder performs steps such as reading the build definition, analyzing dependencies between steps, fetching base images, executing build commands, creating filesystem snapshots, computing cache, and exporting the image. Outputs typically include a manifest, image configuration, and layer blobs in Docker-compatible or OCI-compatible format.

### Dockerfile and Build Steps

Example Dockerfile for a Java application:

    # Build stage: compile the application
    FROM maven:3.9-eclipse-temurin-21 AS build
    WORKDIR /workspace

    COPY pom.xml .
    RUN mvn -q -DskipTests dependency:go-offline

    COPY src ./src
    RUN mvn -q -DskipTests package

    # Runtime stage: package only the artifact needed to run
    FROM eclipse-temurin:21-jre
    WORKDIR /app

    COPY --from=build /workspace/target/app.jar app.jar
    USER 10001
    EXPOSE 8080
    ENTRYPOINT ["java", "-jar", "/app/app.jar"]

The Dockerfile describes how to build the image across two stages. The build stage has Maven and the JDK to compile the application. The final stage uses the JRE and copies only the required JAR file. The builder produces the final image from the runtime stage; compilers and temporary files from the build stage do not need to appear in the final filesystem.

The build command can be invoked as:

    docker build -t registry.example.com/team/app:1.0.0 .

The trailing dot specifies the current directory as the build context. The Docker CLI accepts the command and passes the request to the configured builder, commonly BuildKit via Docker Buildx in modern environments. The result is an image tagged `registry.example.com/team/app:1.0.0`.

### Layers and Cache

Builders typically organize filesystem changes into layers. Build steps can be cached when their relevant inputs do not change. For instance, copying the dependency manifest before copying all source code lets the builder reuse the dependency download layer when only source code changes.

Cache can be stored locally or exported/imported across builds depending on tools and configuration. Cache reduces build times, but should not be treated as the source of truth for correctness. When a build is non-reproducible or shows signs of stale data, check cache keys, build arguments, unpinned dependencies, and external data sources.

### Multi-Stage and Multi-Platform Builds

Multi-stage builds separate the compilation environment from the final runtime environment. This approach usually yields smaller images and reduces unnecessary tools inside the release image.

For multi-platform images, a builder can produce a manifest index referencing images for multiple architectures. Example:

    docker buildx build \
      --platform linux/amd64,linux/arm64 \
      -t registry.example.com/team/app:1.0.0 \
      --push .

The builder needs suitable workers or emulation mechanisms to run build steps for target platforms. Being able to build an image for one architecture does not automatically guarantee the app runs on another; native dependencies, binaries, base images, and configurations must be compatible.

## Common Image Build Tools

### BuildKit and Docker Buildx

**BuildKit** is an image build backend architected to support caching, parallel execution, build graphs, secret mounts, SSH mounts, and exporting images in multiple formats. It understands Dockerfiles through a corresponding frontend and can integrate into many workflows.

**Docker Buildx** is a CLI plugin providing an interface to BuildKit's build capabilities. Commands such as `docker buildx build` allow selecting builders, platforms, caches, outputs, and push destinations.

Example:

    # View configured builders
    docker buildx ls

    # Create and use a builder
    docker buildx create --name ci-builder --use

    # Build and load the image into Docker's local image store
    docker buildx build --load -t demo-web:dev .

    # Build and push the image directly to a registry
    docker buildx build --push \
      -t registry.example.com/team/demo-web:1.0 \
      .

One point to understand is that BuildKit can run build steps inside workers or isolated execution environments. Some worker types rely on an OCI runtime or `containerd` to run `RUN` instructions. That serves the image creation process: processes in a build sandbox are temporary processes of the build step. They are not the final application container deployed to serve users.

### Buildah

**Buildah** is a tool for building and manipulating container images, supporting Dockerfile-based builds or step-by-step manipulation of image filesystems and configurations. Buildah can operate without a Docker daemon.

Example:

    # Build an image from a Containerfile or Dockerfile
    buildah bud -t localhost/demo-web:dev .

    # View local images
    buildah images

    # Push the image to a registry
    buildah push localhost/demo-web:dev \
      docker://registry.example.com/team/demo-web:dev

Buildah focuses on creating and manipulating images. The fact that a build workflow uses namespaces, mounts, or a temporary execution environment does not turn Buildah into an application runtime.

Podman provides the `podman build` command with a workflow similar to Docker. In the Podman ecosystem, build functionality relies on Buildah components. Users can use Podman to build images and also to create, run, and stop containers; the two commands belong to two different stages even though they live in the same CLI.

### Buildpacks

**Cloud Native Buildpacks** provide a way to turn source code into an image via builders and buildpacks. Buildpacks detect the language, install dependencies, compile or prepare the application, and then produce an image following platform conventions.

Example with Pack CLI:

    pack build registry.example.com/team/web:1.0 \
      --builder paketobuildpacks/builder-jammy-base

Buildpacks are useful when you want to reduce manual Dockerfile authoring and standardize build workflows by language or framework. The output is still an image; to run the application from that image, the deployment system still needs an appropriate engine/runtime.

### Distinguishing Build Tools from Image Distribution Tools

Some tools work with images without being either a builder or a runtime. For example, **Skopeo** can inspect, copy, or synchronize images between registries without starting an application container.

Common operations:

- Build: create an image from source code and a build definition.
- Push: send a created image to a registry.
- Pull: download an image from a registry to a host.
- Copy: copy an image between supported stores or formats.
- Run: create and start a container from an image.

Do not call every tool that interacts with images a build tool. Look at the tool's inputs, outputs, and primary responsibility.

## What Do Container Runtimes Do?

A container runtime uses an existing image to set up an execution environment. Depending on the architecture, work is divided among the container engine, high-level runtime, and low-level OCI runtime.

### Container Engine Orchestration

A container engine provides the management interface and orchestrates operations. For example, Docker Engine receives requests from the Docker CLI via the Docker API, manages images, networks, and volumes, and coordinates with `containerd`. Podman provides a CLI to manage images and containers and can operate locally in a daemonless architecture.

The engine typically handles operator-declared configurations such as container name, ports, environment variables, volumes, restart policies, and resource limits. It passes the appropriate requests to the runtime and system components.

### High-Level Runtime Lifecycle Management

**containerd** and **CRI-O** are common examples of high-level runtimes:

- **containerd** manages images, filesystem snapshots, containers, and tasks. It coordinates with the shim and OCI runtime to launch processes.
- **CRI-O** is designed to integrate with Kubernetes via the Container Runtime Interface (CRI), managing container creation and operation for workloads controlled by `kubelet`.

A high-level runtime is not synonymous with a build tool. It can pull images from a registry and prepare image contents to run, but pulling an image only retrieves an existing artifact; it is not building an image from source code.

### Low-Level OCI Runtime Environment Creation

**runc** and **crun** are common examples of low-level OCI runtimes. They receive a runtime bundle conforming to the OCI Runtime Specification, typically consisting of a root filesystem and a `config.json` file, and instruct the kernel to set up the process environment.

Settings can include:

- Namespaces to isolate views of processes, networking, mounts, IPC, hostnames, and related resources.
- Cgroups to limit and track CPU, memory, and supported resources.
- Mounts to set up the root filesystem, virtual filesystems, and attached volumes.
- User, group, capabilities, seccomp, Linux Security Modules, and other security attributes per configuration.
- Process command, arguments, environment variables, and working directory.

A runtime does not create a separate kernel for a container. Container processes use the host's kernel and are isolated using kernel-provided mechanisms.

### Runtime Bundles and Images Are Not the Same Thing

An image is a packaged, distributable artifact. A runtime bundle is the input structure an OCI runtime uses to create a specific container. The engine or high-level runtime prepares the root filesystem from the image, combines runtime configuration, mounts, and requested settings, and generates the bundle.

Therefore, do not think an OCI runtime takes a raw Dockerfile and runs it. The Dockerfile belongs to the build stage. The OCI runtime works with execution configuration and an already prepared root filesystem.

## Why Do Build Tools Sometimes Use a Runtime?

This is an easy point of confusion. During a build, commands like `RUN apt-get install`, `RUN mvn package`, or `RUN npm ci` must be executed. The builder must provide an environment with a filesystem, process execution, and necessary permissions for those commands to run.

Depending on the architecture, a builder may:

- Use a dedicated worker with a filesystem snapshot mechanism.
- Create a sandbox or isolated environment for each build step.
- Use `containerd`, an OCI runtime, or kernel mechanisms to execute commands during the build.
- Run build steps inside a virtual machine or remote worker.

These processes serve to **produce an artifact**. When a build step finishes, the builder records filesystem changes into a snapshot/layer and proceeds to the next step. Ultimately, the builder exports an image. Build sandboxes have their own lifecycle and are not the final application container.

Conversely, a deployment runtime uses the built image, prepares the execution environment, and keeps the application process running according to the container lifecycle. The runtime can create containers from the same image multiple times with different configurations, networks, volumes, and resource limits.

| Question | Builder | Runtime |
|---|---|---|
| Can it execute shell commands? | Yes, to execute build steps such as RUN | Yes, to run the configured application command |
| Can it use namespaces or cgroups? | Yes, to isolate the build sandbox | Yes, to isolate and manage the application container |
| Can it invoke an OCI runtime? | Some architectures may use one as a build worker backend | Yes, typically to create the container process |
| What is the primary output? | A new image or build artifact | A container/task and application process |
| What is the purpose of the process? | Create the filesystem and artifact | Deliver application functionality when deployed |

Overlap in certain system mechanisms does not change a tool's responsibility. A builder may use a runtime to execute build commands, yet the output the builder is responsible for producing remains an image.

## End-to-End Flow from Source Code to Running Application

Suppose a development team needs to release a web application.

**Step 1: Prepare source.** Source code, Dockerfile, build config files, and dependencies are placed in a repository. The pipeline defines the build context and required parameters.

**Step 2: Build image.** CI invokes BuildKit via Docker Buildx or uses Buildah. The builder reads the Dockerfile, fetches the base image, runs build steps, creates snapshots and cache, and exports the image.

**Step 3: Identify and distribute.** The pipeline attaches a release tag, optionally captures the image digest, and pushes the manifest and blobs to a registry. The registry stores the artifact for other environments to pull.

**Step 4: Select image on target machine.** The deployment host pulls the image by tag or digest. For multi-platform images, the client selects the manifest matching the target host architecture.

**Step 5: Create container.** An operator or orchestrator sends a run request. The engine/high-level runtime prepares the root filesystem and run configuration, then calls the OCI runtime to set up namespaces, cgroups, mounts, and launch the process.

**Step 6: Monitor and manage.** The runtime and engine track process status, enabling log viewing, signaling, stopping, restarting, or removing containers per system policy.

An example with Docker:

    # Build stage: create the image
    docker buildx build \
      -t registry.example.com/team/web:1.0.0 \
      --push .

    # Deployment stage: create and run a container from the image
    docker run -d \
      --name web \
      -p 8080:8080 \
      --memory=512m \
      --cpus=1 \
      registry.example.com/team/web:1.0.0

`docker buildx build` calls the builder to create and push the image. `docker run` asks Docker Engine to create a container from that image. Both commands may appear in the same pipeline, yet they fulfill two distinct responsibilities.

With Podman, the equivalent workflow might be:

    # Build image
    podman build -t localhost/web:1.0.0 .

    # Run container
    podman run -d \
      --name web \
      -p 8080:8080 \
      localhost/web:1.0.0

The fact that the same CLI provides both `build` and `run` does not mean builder and runtime are the same component. The CLI is an interface; each command invokes the appropriate underlying capability.

## Relationship to OCI Standards

OCI standards help separate artifact formats from execution contracts:

| Standard | Associated Stage | Role |
|---|---|---|
| OCI Image Specification | Build output and distribution/run input | Defines image structure including manifest, configuration, and layers |
| OCI Distribution Specification | Image distribution | Defines the protocol for clients exchanging manifests and blobs with registries |
| OCI Runtime Specification | Container creation and execution | Defines the runtime bundle and execution config processed by an OCI runtime |

Builders can export images in OCI format or compatible Docker format. Registries distribute manifests and blobs over supported protocols. High-level runtimes prepare the environment and invoke an OCI runtime with the corresponding bundle.

OCI does not require builders, engines, or runtimes to come from the same vendor. As long as formats and protocols are compatible, an image can be created by one tool, stored in another registry, and run on a different runtime. Actual compatibility still depends on CPU architecture, OS, kernel, security settings, and features supported by the environment.

## Runtimes in Kubernetes

In Kubernetes, `kubelet` communicates with the runtime through the **Container Runtime Interface (CRI)**. A CRI-supporting runtime such as `containerd` or CRI-O receives requests to create pod sandboxes, create containers, stop, and delete containers according to the workload lifecycle.

Generalized flow:

    Developer / CI
         |
         v
    BuildKit or Buildah
         |
         v
    OCI-compatible image
         |
         v
    Registry
         |
         v
    kubelet -- CRI --> containerd or CRI-O
                            |
                            v
                       shim / runc
                            |
                            v
                       Linux kernel
                            |
                            v
                    Container process

Kubernetes does not ask `kubelet` to build images. Images must be built and pushed to a registry before workloads reference them. `kubelet` asks the runtime to pull images if needed and create containers from those images.

Distinguish clearly:

- BuildKit or Buildah creates images.
- A registry stores and distributes images.
- CRI is the interface between `kubelet` and the runtime.
- `containerd` or CRI-O manages container lifecycles and implements CRI.
- `runc` or `crun` executes container configuration per the OCI Runtime Specification.

A Kubernetes node can use `containerd` or CRI-O to run workloads without needing Docker Engine. Build tools in a CI pipeline can be BuildKit, Buildah, or another build service; the builder does not need to be installed on application worker nodes.

## Choosing the Right Tool for the Job

| Need | Common Choice | Reason |
|---|---|---|
| Build Dockerfile in a Docker-based project | Docker Buildx / BuildKit | Familiar workflow, caching, and multi-platform builds |
| Build images in an environment without a Docker daemon | Buildah | Can build images independently of the Docker daemon |
| Standardize builds by language/framework | Cloud Native Buildpacks | Uses builders/buildpacks to turn source code into images |
| Copy or inspect images between registries | Skopeo | Operates on image artifacts without running the application |
| Manage container lifecycles on a host | Docker Engine, Podman, or containerd depending on architecture | Provides interfaces and mechanisms to create, run, and stop containers |
| Runtime for Kubernetes nodes | containerd or CRI-O | Integrates with kubelet via CRI |
| Execute OCI runtime bundles | runc or crun | Creates execution environments based on the OCI Runtime Specification |

When choosing tools, first identify the task you need to solve. If you need to compile, install dependencies, and produce an image, look for a builder. If you need to create processes from an image, look for an engine/runtime. If you need to move images between environments, use a registry and distribution tools.

## Troubleshooting at the Right Stage

### Errors During the Build Process

Example: `docker buildx build` fails at step `RUN mvn package`.

Check:

- Does the build context contain the right source and required files?
- Are `COPY` paths correct and not excluded by `.dockerignore`?
- Does the base image exist and support the target platform?
- Can dependencies be downloaded, and are credentials passed securely?
- Are build arguments, environment variables, and compiler versions correct?
- Is the cache holding stale or unsuitable results?

This error belongs to the builder or build environment. Changing application runtime settings usually will not fix compilation failures.

### Errors When Pulling an Image

Example: the deployment host cannot pull the image from the registry.

Check registry address, repository, tag or digest, permissions, TLS certificates, network connectivity, and whether the manifest supports the target machine's architecture. This is an image distribution or registry authentication issue.

### Errors When Starting a Container

Example: the image pulled successfully, but the container exits right after starting.

Check:

- Are the entrypoint and command correct?
- Does the application receive all required environment variables and secrets?
- Does the user inside the image have permission to read files or write to required directories?
- Do volumes and mounts have the right paths, ownership, and access modes?
- Does the application port match the port publishing configuration?
- Are CPU, memory limits, or security policies causing the process to fail?
- What do the process logs and exit code indicate as the cause?

This error belongs to run configuration, the application, or the runtime. If the image was built incorrectly, you may need to go back to the builder; however, do not assume every runtime error is caused by the build.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| docker build and docker run do the same thing | build creates an image; run asks the engine/runtime to create a container from an image |
| BuildKit is an application runtime | BuildKit is a builder; its workers may use a sandbox or runtime as a backend to execute build steps |
| containerd is an image build tool | containerd manages images and container lifecycles; it can pull images but does not replace a dedicated builder |
| runc compiles applications | runc is a low-level OCI runtime that executes a runtime bundle to launch a process |
| Buildah is a runtime because it can run commands in an isolated environment | Buildah focuses on building and manipulating images; isolated environments serve build steps |
| Once an image builds, the application is guaranteed to run | A successful build only confirms the builder produced an artifact; the app still depends on config, architecture, permissions, and runtime environment |
| A registry is where containers run | A registry stores and distributes images; containers run on hosts with an engine/runtime |
| One CLI having both build and run means there is only one component | A CLI can orchestrate multiple different backends and functions |

## Key Takeaways

Image build tools take source code, a build context, and a build definition to produce a manifest, configuration, and layers. BuildKit, Docker Buildx, Buildah, and Buildpacks belong to this group. Container runtimes use an existing image to prepare the root filesystem, configure namespaces, cgroups, and mounts, and launch the process. `containerd` and CRI-O manage lifecycles at the high-level runtime layer; `runc` and `crun` execute configuration according to the OCI Runtime Specification.

A builder may use sandboxes, namespaces, cgroups, or an OCI runtime to run commands during build steps. That is a mechanism for creating the image. At deployment time, the runtime uses the built image to run the application according to the target environment's configuration. Distinguish tools by their inputs, outputs, and primary responsibilities to design clear pipelines and troubleshoot at the right stage.
