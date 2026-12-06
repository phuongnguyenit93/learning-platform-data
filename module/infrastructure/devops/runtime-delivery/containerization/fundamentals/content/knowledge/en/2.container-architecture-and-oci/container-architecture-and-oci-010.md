# Reading the End-to-End Diagram from Source Code to Image and Running Container

## 1. Objectives and Scope

To understand how containers work, it is necessary to trace an application's full journey: from source code and dependency files, through the build process to produce an image, distributing the image via a registry, and finally to the runtime creating and launching a container on a host. Each stage has its own inputs, outputs, and responsible components.

This lesson belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, which focuses on how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. The end-to-end diagram should help learners recognize that an image is a built and distributed artifact, whereas a container is a running instance created by a runtime from an image combined with a specific configuration.

When reading a diagram, always ask three questions: **which component is doing the work**, **what data does it receive and produce**, and **what boundary hands responsibility off to the next component**. This reading approach applies to Docker Engine, `containerd`, CRI-O, and orchestration platforms like Kubernetes.

## 2. Distinguishing Source Code, Image, and Container

These three concepts are directly connected yet cannot be used interchangeably.

| Component | Contents | Lifecycle |
|---|---|---|
| Source code | Application code, build files, dependency manifests, build config, and required assets | Developed, version-controlled, and changed in a repository |
| Image | Immutable package comprising metadata and filesystem layers containing the app and needed dependencies | Built, tagged or given a digest, stored, and distributed via a registry |
| Container | A running instance created from an image, accompanied by configs for process, network, mounts, user, and resources | Created, started, monitored, stopped, and removed by a runtime or orchestration platform |

Source code is not yet an image. The build process reads source code along with the build context and build instructions to produce an image. Nor is an image a running container: the runtime must obtain the image, prepare the filesystem, apply isolation settings, and launch the process.

Multiple containers can be created from the same image. They share the image's contents via the runtime's storage mechanism while having separate runtime state, configs, networking, and writable layers. A built image can be distributed without carrying along any running processes from the build machine.

## 3. End-to-End Diagram from Repository to Process

The diagram below depicts a common flow when using Docker to build an image and run a container on a Linux host. Other products may alter how internal components are organized, though the core steps remain similar.

~~~mermaid
flowchart TD
    A["Repository: source code, dependencies"] --> B["Build context + Dockerfile"]
    B --> C["Builder / BuildKit"]
    C --> D["Filesystem layers + image metadata"]
    D --> E["OCI image: config, manifest, layers"]
    E --> F["Registry: push / pull"]
    F --> G["Image store + snapshotter"]
    G --> H["OCI runtime bundle"]
    H --> I["OCI runtime: runc or compatible runtime"]
    I --> J["Container process"]
    J --- K["Linux kernel: namespaces, cgroups"]
~~~

The diagram can be read in four stages:

1. **Build:** source code and build context are processed by the builder per the Dockerfile to create filesystem layers and metadata.
2. **Packaging and distribution:** components are organized into an image in OCI or compatible format, then pushed to or pulled from a registry.
3. **Run preparation:** the runtime fetches the image, unpacks or mounts layers via the image store and snapshotter, and creates the container's filesystem and configuration.
4. **Launch:** the OCI runtime creates the execution environment and starts the process. The host kernel provides isolation and resource-limiting mechanisms.

Some workflows run an image already present on the host and thus do not need to access a registry. A registry is an image distribution point, not a component that must be called every time a container starts.

## 4. Stage 1: From Source Code to Build Context

### 4.1. What Does a Repository Contain?

An application repository typically contains source code, dependency manifests, build scripts, tests, static assets, and a Dockerfile. The Dockerfile describes how to construct the image: selecting a base image, setting a working directory, copying files, installing dependencies, and declaring ports or default commands.

For example, a Java project with a pre-built `app.jar` file might use a simple Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This Dockerfile creates an image from a JRE base image, copies the artifact into the image, selects a non-root user, and declares the default run command. In real build workflows, `app.jar` must be built beforehand or built in a separate build stage. Do not place secret keys, tokens, or private environment data inside a Dockerfile or build context.

### 4.2. What Is a Build Context?

When running a build command, the client sends the Dockerfile and build context to the builder. The build context is the set of files the build process is allowed to reference, usually the directory specified at the end of the command:

~~~bash
docker build -t orders-api:1.0 .
~~~

The trailing dot means the current directory is used as the build context. `COPY` and `ADD` instructions can pull files from the context according to builder rules. If the context is too large, transferring data and checking cache can become slow while increasing the risk of accidentally putting unwanted files into the image.

A `.dockerignore` file excludes paths that should not be sent in the context, for example:

~~~text
.git
.gradle
build/
target/
.env
*.log
~~~

Verify ignore rules to ensure required artifacts remain inside the context and secrets are excluded. `.dockerignore` helps shrink the context; it is not a secret management mechanism replacing a secret store.

### 4.3. Builder and BuildKit

The Docker CLI typically sends requests to Docker Engine. The Engine may use BuildKit as its build backend. BuildKit parses the Dockerfile, resolves dependencies between steps, executes necessary steps, and leverages cache when a step's inputs have not changed.

For instance, if a dependency manifest changes less often than source code, you can copy the manifest and download dependencies first before copying source code. When only source code changes, the builder gets a chance to reuse the cached dependency download step. Caching shortens build times; it does not alter the requirement that the final image contain the right contents and required dependencies.

Multi-stage Dockerfiles commonly use one stage for compiling and another for running the artifact. Thus, the runtime image can omit compilers, source trees, and build-only tools. However, ensure the final stage copies all artifacts, certificates, or runtime libraries the application genuinely requires.

## 5. Stage 2: From Build Output to OCI Image

### 5.1. How Is an Image Structured?

An OCI image is not simply a compressed archive of an entire computer. It is a set of objects linked by descriptors and digests. For a standard image manifest, key components include:

- **Image config:** describes default settings such as environment, user, working directory, entrypoint, command, and build history.
- **Filesystem layers:** filesystem changes packaged layer by layer, usually stored as blobs.
- **Image manifest:** references the config and layer list while declaring media types and digests of objects.
- **Image index (manifest list):** can reference multiple manifests for different platforms, such as `linux/amd64` and `linux/arm64`.

A digest is a content identifier computed from data. When a descriptor references a blob by digest, the system can verify that received content matches referenced content. A tag like `orders-api:1.0` is a human-readable name that can be updated to point to a different manifest; a digest identifies concrete content more strictly, suited for immutable deployments and traceability.

### 5.2. Layers and Filesystems

Build instructions can produce filesystem changes saved as layers. When an image is used, layers are stacked in order to form the filesystem visible to the container. Layering lets multiple images share identical layers and avoids retransmitting already present data during distribution.

A layer is treated as immutable content once created. If a later step modifies or deletes a file, the new layer records the corresponding delta; old content still exists in the earlier layer. Consequently, deleting a file in a later layer does not necessarily shrink the image size if a large file remains in an earlier layer. Instruction ordering affects cache efficiency, layer reuse, and image size.

When a container is created, the runtime typically adds a writable layer for changes made during the run session. Data in this writable layer belongs to the container's lifecycle and can be lost when the container is removed. Data needing long-term persistence should be stored via volumes or external storage systems per application design.

### 5.3. Which Part of the Workflow Does OCI Solve?

The Open Container Initiative (OCI) maintains open specifications so different tools can exchange images and create compatible execution environments. Three common specifications are:

| OCI Specification | Role | Question It Answers |
|---|---|---|
| Image Specification | Defines image structure, config, manifest, index, and layers | How is an image packaged and described? |
| Distribution Specification | Defines how image content is distributed between client and registry via API | How are images exchanged with a registry? |
| Runtime Specification | Defines container runtime environment config and lifecycle | What config does a runtime receive to create and run a container? |

OCI is not a single container engine. Docker Engine, `containerd`, CRI-O, and other tools can implement or integrate components in their own way, provided they adhere to the corresponding interfaces and specifications.

### 5.4. Build, Tag, Inspect, and Push an Image

An illustrative command flow:

~~~bash
# Build an image from the Dockerfile and current build context
docker build -t registry.example.com/team/orders-api:1.0 .

# Inspect image metadata
docker image inspect registry.example.com/team/orders-api:1.0

# Authenticate to registry using an appropriate mechanism
docker login registry.example.com

# Push the image to the registry
docker push registry.example.com/team/orders-api:1.0
~~~

In production environments, save the image digest after pushing and deploy by digest when you want to guarantee every host runs the exact same content. Registry access control, authentication, retention policies, vulnerability scanning, and image provenance are all part of the software supply chain.

## 6. Stage 3: Registry Distributes the Image to the Host

A registry is a service that stores and distributes images. A repository in a registry can contain multiple tags or manifests. When a client or runtime requests an image, it looks up the manifest, identifies the required config and layers, and downloads blobs missing from the local store.

~~~mermaid
sequenceDiagram
    participant B as Builder
    participant R as Registry
    participant H as Host image store
    participant C as Container runtime
    B->>R: Push manifest and blobs
    C->>R: Pull manifest by tag or digest
    R-->>C: Return manifest and descriptors
    C->>R: Fetch missing layers
    R-->>C: Return config and layer blobs
    C->>H: Store, verify, and prepare image
~~~

An image may contain several layers that already exist on the host. The runtime or image service can download only the missing blobs based on digests and locally stored content. Therefore, network transfer volume can be smaller than the image's total logical size.

For multi-platform images, a tag may point to an image index. The client selects the manifest matching the target host platform, such as Linux OS and ARM64 CPU architecture. If no matching manifest exists, pulling or running the image can fail unless emulation or another compatibility mechanism is configured.

A registry does not run applications. It only distributes artifacts. Once the image is downloaded and prepared on the host, the runtime creates a container from that image.

## 7. Stage 4: From Image to Running Container

### 7.1. Image Store and Snapshotter

Upon receiving a request to run an image, the container manager ensures the image is on the machine. Layers can be stored as blobs and unpacked or mounted through a snapshotter. The snapshotter manages filesystem snapshots and helps build a writable filesystem for the container atop read-only image layers.

Depending on the runtime and snapshotter, storage implementation can vary: unpacking layers into directories, using snapshot-capable filesystems, or applying lazy-pull mechanisms. What they have in common is that the container needs a proper root filesystem so the process sees application files and libraries.

### 7.2. OCI Runtime Bundle

Before calling the OCI runtime, the container management component prepares a bundle per the OCI Runtime Specification. The bundle typically includes:

- **`config.json`:** describes the process to run, root filesystem, mounts, namespaces, resource limits, devices, and related settings.
- **Root filesystem directory:** the filesystem assembled from image layers along with appropriate writable settings.

The OCI runtime takes the bundle to create and run the container. A common example is `runc`, a low-level runtime implementing the OCI Runtime Specification. The low-level runtime performs OS-level operations such as creating namespaces, configuring cgroups, mounting filesystems, and starting the process.

### 7.3. The Runtime Is Not the Entire Container Engine

Distinguish the runtime layers:

- **Container engine or container manager:** provides user/API interfaces and orchestrates container, image, network, and volume lifecycles.
- **containerd or CRI-O:** manages higher-level container tasks such as images, snapshots, and container lifecycle; can integrate a low-level runtime.
- **OCI runtime such as `runc`:** creates the execution environment and launches processes per OCI configuration.
- **Host kernel:** provides processes, filesystems, networking, namespaces, cgroups, and security features.

In the common Docker Engine architecture, the Docker CLI sends requests via API to the Docker daemon (`dockerd`). The daemon coordinates with BuildKit for builds and with `containerd` for container lifecycle management; `containerd` can use `runc` to create containers. Auxiliary components like `containerd-shim` help manage container processes after the low-level runtime completes initialization.

Generalized diagram:

~~~mermaid
flowchart TD
    U["docker CLI / API client"] --> D["Docker daemon (dockerd)"]
    D --> B["BuildKit: build image"]
    D --> C["containerd: image and container lifecycle"]
    C --> S["Snapshotter: root filesystem"]
    C --> H["containerd shim"]
    H --> R["runc: OCI runtime"]
    R --> P["Container process"]
    P --> K["Host Linux kernel"]
    K --> N["namespaces and cgroups"]
~~~

This diagram depicts a common Docker integration on Linux. Versions, platforms, and configurations can alter implementation details; do not assume every Docker command invokes the exact same internal process chain on every operating system.

### 7.4. How Does the Kernel Create the Isolated Environment?

Standard containers do not boot their own kernel. Container processes run on the host kernel and use kernel mechanisms to receive separate resource views and limits.

- **Namespaces** isolate a process's view of resources such as process IDs, networking, mounts, hostname, IPC, and user IDs. A namespace does not create a new kernel.
- **Cgroups** group processes to track and limit resources such as CPU and memory; depending on config, they can also apply to I/O and other resources.
- **Capabilities** divide root administrative powers into discrete privileges, allowing only needed permissions to be granted to processes.
- **Seccomp** can filter which system calls a process is permitted to make.
- **Linux Security Modules**, such as SELinux or AppArmor, can enforce additional access control policies.

These mechanisms combine to form a constrained execution environment. Protection effectiveness depends on host config, runtime, granted privileges, kernel, and security policy. Running containers in privileged mode, mounting sensitive host paths, or granting excessive capabilities can substantially weaken isolation boundaries.

## 8. Reading Run and Monitoring Commands for Containers

Once an image is available locally, a container can be created:

~~~bash
docker run -d --name orders-api --publish 8080:8080 --memory 512m --cpus 1.0 registry.example.com/team/orders-api:1.0
~~~

The options mean:

- **`-d`** runs the container in the background.
- **`--name`** gives the container an identifiable name.
- **`--publish 8080:8080`** maps a host port to a container port per engine network configuration.
- **`--memory 512m`** sets a memory limit.
- **`--cpus 1.0`** caps CPU usage as supported by Docker on the host.
- The final argument is the image used to create the container.

This command instructs Docker to create a container from the image. If the image is missing locally, Docker may pull it from the registry first. After the runtime sets up the environment and launches the image's default process, the container is considered running as long as its main process stays active.

Common commands to observe the lifecycle:

~~~bash
# List running containers
docker ps

# View container logs
docker logs orders-api

# Inspect detailed configuration and state
docker inspect orders-api

# Open a shell or run a command inside the container (if the image has a shell)
docker exec -it orders-api sh

# Request stopping the container
docker stop orders-api

# Remove a stopped container
docker rm orders-api
~~~

A container's lifecycle is tied to the configuration that created it. When you need to change environment variables, resource limits, port mappings, or mount configurations, you typically need to create a new container with the desired configuration. The image can be retained and used to create many other containers.

## 9. A Complete Deployment Flow and Checkpoints

The table below connects steps in the diagram to data and common failures:

| Step | Primary Component | Input | Output or Result | What to Check |
|---|---|---|---|---|
| 1. Code management | Repository, version control system | Source code and dependency manifests | Traceable source code version | Commits, dependency locks, build artifacts |
| 2. Build prep | Dockerfile, build context, `.dockerignore` | Source code, Dockerfile, permitted files | Context sent to builder | Context not oversized, contains no secrets |
| 3. Build | BuildKit or compatible builder | Context, build instructions, base image | Filesystem layers and image metadata | Caching, build stages, dependency errors, reproducibility |
| 4. Packaging | OCI image tooling | Config and layer blobs | Manifest or image index with descriptors | Media types, digests, CPU architecture, tags |
| 5. Distribution | Registry | Manifests and blobs | Stored, pullable image | Authentication, permissions, TLS, digests, retention |
| 6. Host prep | Image service, snapshotter | Manifest, config, layers | Local image and root filesystem | Disk space, blob integrity, platform compatibility |
| 7. Container creation | Container manager, OCI runtime | Image, run config, OCI bundle | Container created and process launched | User, namespaces, cgroups, mounts, network, capabilities |
| 8. Operations | Runtime, kernel, observability systems | Process and application requests | Running or exited container | Logs, health, resources, stop signals, cleanup |

Several failure scenarios help pinpoint the exact stage to investigate:

- **Build cannot find files:** check build context, `.dockerignore`, paths, and ordering of `COPY` instructions.
- **Image builds successfully but cannot be pulled:** check repository name, tag or digest, registry credentials, TLS, and permissions.
- **Image pulls successfully but container fails to start:** check image architecture, entrypoint, command, file permissions, environment variables, and startup error logs.
- **Container starts then exits:** check the main process, exit code, and logs. Containers usually exit when their main process exits.
- **Application is running but unreachable externally:** check whether the app binds the right interface/port inside the container, port mapping, network policies, firewalls, and routing.
- **Container killed for out of memory:** check cgroup limits, memory usage, and OOM signs; determine whether the app needs heap tuning or adjusted limits.
- **Data lost after recreating container:** check whether data lived in the writable layer instead of an attached volume or persistent storage system.

## 10. When Kubernetes Enters the Diagram

On a host using Docker Engine directly, an operator can call the Docker API to create containers. In Kubernetes, users typically declare Pods and desired workloads; `kubelet` on each node coordinates with the container runtime via the Container Runtime Interface (CRI).

Generalized flow on a Kubernetes node:

~~~mermaid
flowchart TD
    A["Pod spec from API server"] --> B["kubelet"]
    B --> C["CRI: runtime service"]
    C --> D["containerd or CRI-O"]
    D --> E["Image service: pull image"]
    D --> F["Pod sandbox and container lifecycle"]
    F --> G["OCI runtime such as runc"]
    G --> H["Container processes"]
    H --> I["Host kernel"]
~~~

`kubelet` manages the desired state of Pods and calls CRI to ask the runtime to create sandboxes, pull images, and launch containers. `containerd` or CRI-O handles node-level runtime integration; the low-level OCI runtime creates container processes. Kubernetes does not require the Docker daemon as the default node runtime in modern releases, yet Docker-built images can still be used if they conform to compatible formats.

Distinguish the two interfaces: CRI is the interface between `kubelet` and the container runtime; the OCI Runtime Specification is the configuration spec used by the low-level runtime to create containers. They sit at different layers of the architecture.

## 11. Checklist for Reading Any Container Diagram

When encountering a diagram for a new platform or product, identify each layer in turn:

1. **Source inputs:** where do source code, Dockerfile, build context, and dependencies come from?
2. **Builder:** which tool parses build instructions, executes build steps, and manages cache?
3. **Artifact format:** what do the image's manifest, config, layers, and digest look like? Are multi-platform images supported?
4. **Distribution channel:** which registry stores the image, and how are authentication and pulls handled?
5. **Host storage:** which component stores image layers and assembles them into a root filesystem?
6. **Process creation:** how do the container manager, high-level runtime, and low-level OCI runtime coordinate?
7. **Kernel mechanisms:** where are namespaces, cgroups, capabilities, and security policies applied?
8. **Observability and lifecycle:** which components manage logs, status, health checks, restarts, stops, and cleanup?

If a diagram does not name Docker, `containerd`, or `runc`, you can still read it by roles: builder, registry, image store, container manager, OCI runtime, and kernel. Product names may change, yet the flow of responsibilities remains recognizable.

## 12. Conclusion

The path from source code to a running container comprises two major processes. The build process transforms source code and a build context into an OCI image with metadata, a manifest, and filesystem layers. The runtime process distributes or pulls the image to a host, prepares the root filesystem and OCI configuration, and uses the runtime along with the kernel to create and start the container process.

When you clearly understand the boundaries between stages, you can pinpoint errors at the right layer: build errors belong to the builder or context; distribution errors belong to the registry and image; process creation errors belong to the container manager, OCI runtime, or kernel; application errors belong to the process and runtime configuration. This forms the foundation for reading Docker, `containerd`, CRI-O, and Kubernetes diagrams systematically, while explaining why images are portable across compatible environments whereas containers are execution instances bound to a specific host and configuration.
