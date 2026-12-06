# Roles of Container Engine, Runtime, Registry, and Command-Line Tools

## Context and Objectives

An application running inside a container typically passes through multiple components: a command-line tool receives requests from the user, a container engine orchestrates operations, a runtime prepares the isolated environment and launches the process, and a registry stores images so machines can distribute and use them. These components work together while holding distinct responsibilities.

In the container ecosystem, the Open Container Initiative (OCI) publishes shared specifications for images, execution environments, and distribution protocols. Thanks to these contracts, an image packaged by one tool can be stored in a registry and run by another compatible runtime, provided the platform and execution conditions match.

This lesson belongs to the chapter **Container Ecosystem Architecture and OCI Standards** of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while also practicing building, distributing, operating, and managing the container lifecycle.

After this lesson, learners can:

- Distinguish a container engine, runtime, registry, and CLI by each component's responsibilities.
- Explain the flow from a CLI command to a running container process.
- Distinguish high-level runtimes from low-level OCI runtimes.
- Describe the role of OCI specifications and how they support compatibility.
- Choose the appropriate tool for development workflows, host operations, or Kubernetes integration.

## Overview of the Container Ecosystem

A container run can be pictured through the following general flow:

    Developer or CI system
                |
                v
       CLI: docker / podman / nerdctl
                |
                v
       Container engine or manager
                |
                +-----------> Registry (pull image)
                |
                v
       High-level runtime: containerd / CRI-O
                |
                v
       Shim and OCI runtime: runc / crun
                |
                v
       Linux kernel
       - namespaces: isolate resource views
       - cgroups: limit and track resources
       - mounts: set up the container filesystem
                |
                v
       Application process inside the container

This is a generalized model. Not every product has the exact same processes or component boundaries. Docker Engine typically uses `dockerd` for orchestration and `containerd` to manage the container lifecycle. Podman has a daemonless architecture in local mode. Some Kubernetes environments call the runtime directly via the Container Runtime Interface (CRI) without going through Docker Engine.

In the flow above, the registry participates when an image needs to be pulled or pushed. Once the image is already on the host, the runtime can create containers without accessing the registry on every startup.

## Container Engine: The Orchestration Layer for Container Operations

**Container engine** is a general term for the layer of tooling that provides the interface and mechanisms to manage images, containers, and related resources. OCI does not define a separate standard for the engine concept. Therefore, the exact scope of features depends on the product.

An engine typically provides the following capabilities:

- Receive requests to create, run, stop, remove, and inspect containers.
- Manage local images, and pull and push images to registries.
- Configure networking, ports, volumes, environment variables, and startup policies.
- Integrate an image builder or delegate building to a component such as BuildKit.
- Provide an API or command-line interface for users and automation systems to control.
- Connect with a runtime to prepare and execute container processes.

The engine allows users to work at the level of desired operations. A user can request "run this image, expose port 8080, and attach a volume" instead of manually invoking individual system calls to create namespaces, mount filesystems, and configure cgroups.

### Docker Engine

Docker Engine is a widely used example of a container engine. In its common model, the architecture consists of:

- **Docker CLI**: the command-line program that users invoke with the `docker` command.
- **Docker daemon (dockerd)**: receives requests over the Docker API and orchestrates images, containers, networks, volumes, and engine features.
- **containerd**: the component managing the container lifecycle at the high-level runtime layer.
- **OCI runtime**, commonly `runc`: invoked to create the execution environment and launch the container process.

When a user runs `docker run`, the CLI sends a request to the Docker Engine API. `dockerd` processes the configuration, ensures the image is available, prepares the necessary resources, and coordinates with `containerd`. `containerd` then invokes the shim and appropriate OCI runtime to launch the process.

Docker Engine often integrates a BuildKit-based build workflow. That does not mean the builder, engine, and runtime are the same component; they are separate parts that can be integrated or replaced independently depending on the architecture.

### Podman

Podman is a tool for managing containers and images with a command-line interface similar to Docker. In local mode, Podman has a daemonless architecture: the `podman` command works directly with its management library and invokes an OCI runtime when needed. This organization lets users operate containers without needing a persistent central daemon like the traditional Docker Engine model.

Podman can still provide an API service for remote access or integration use cases. Therefore, "daemonless" describes its default operation in local mode, not that the Podman ecosystem never has a background service.

## Runtime: The Container Execution Layer

The word "runtime" is often used for multiple different layers. When reading documentation or system configurations, it is necessary to determine whether "runtime" refers to the lifecycle-managing component or the component that directly sets up the execution environment.

### High-Level Runtime

A high-level runtime manages the container lifecycle and integrates with other system components. It may handle receiving images, managing content and filesystem snapshots, generating execution configurations, monitoring container state, and invoking an OCI runtime.

Two common examples:

- **containerd**: a high-level runtime that can be used standalone or as an underlying component of Docker Engine. It manages images, snapshots, containers, and tasks while coordinating with a shim and OCI runtime to execute workloads.
- **CRI-O**: a runtime designed to integrate with Kubernetes through CRI. CRI-O focuses on providing the functionality needed for Kubernetes to create and manage containers using OCI-compatible images.

`containerd` and CRI-O are not low-level OCI runtimes. They typically delegate container setup to `runc`, `crun`, or another compatible OCI runtime.

### Low-Level OCI Runtime

A low-level OCI runtime directly handles a **runtime bundle** following the OCI Runtime Specification. A bundle typically contains the container's root filesystem and a `config.json` configuration file describing how to run the process.

Common examples:

- **runc**: a widely used OCI runtime, especially in `containerd`-based systems.
- **crun**: another OCI runtime that can be used in place of `runc` in compatible environments.

When invoked, the OCI runtime reads the bundle configuration and asks the kernel to set up the environment for the process, including:

- Namespaces to isolate views of processes, networking, mounts, IPC, hostnames, and related resources.
- Cgroups to apply limits and track usage of CPU, memory, and supported resources.
- Mounts to set up the root filesystem, mount points, and required filesystems.
- User and group identities, capabilities, security policies, and configured execution attributes.

The OCI runtime does not create a separate kernel for each container. Containers still share the host's kernel; the runtime configures the isolation mechanisms provided by the kernel.

### Role of the Shim

In some architectures, especially `containerd`, there is a **shim** component sitting between the high-level runtime and the container process. The shim assists with managing the process after initial startup completes, forwarding signals, collecting exit status or exit codes, and maintaining a management boundary between the daemon and the container process.

Having a shim makes the container lifecycle less directly dependent on the lifecycle of the managing daemon process. Implementation details vary by version and runtime type, but you can remember the shim as the middle layer connecting and managing the process between `containerd` and the workload.

## Registry: Where Images Are Stored and Distributed

A **container registry** is a service for storing and distributing images. A registry allows a build machine to push images and allows deployment servers or other development machines to pull them.

A registry typically stores:

- Manifests describing the image and referencing its components.
- Image configurations containing metadata such as default runtime configuration.
- Layers stored as blobs.
- A manifest index when an image supports multiple platforms, such as Linux/amd64 and Linux/arm64.

Registries also commonly provide authentication, access control, TLS communication, repository management, and retention policies. Features such as vulnerability scanning, image signing, or supply chain controls may be provided by the registry, add-on platforms, or integrated tools; do not assume all registries support the exact same capabilities.

Some commonly used registries:

- Docker Hub.
- GitHub Container Registry (GHCR).
- Amazon Elastic Container Registry (ECR).
- Azure Container Registry (ACR).
- Google Artifact Registry.
- Self-hosted registries compliant with OCI Distribution.

### Repository, Tag, and Digest

An image is typically referenced in the form:

    registry.example.com/team/web:1.4.2

Where:

- `registry.example.com` is the registry address.
- `team/web` is the repository name.
- `1.4.2` is the tag.

A tag is a human-readable label and can be updated to point to a different image. Therefore, the same tag can yield different results at two points in time if the release process allows overwriting tags.

A digest is a content identifier, typically formatted as an algorithm and hash value, for example `sha256:...`. When referencing an image by digest, operators specify the exact hashed content rather than relying on a mutable tag. In deployments requiring reproducibility and auditability, digests help verify which image was actually used.

### A Registry Does Not Run Containers

A registry only stores and distributes image content. A registry does not create namespaces, apply cgroups, or start application processes. Those tasks belong to the engine and runtime on the host running the container.

When an engine requests an image pull, it communicates with the registry to download the manifest and required blobs. Afterward, the runtime uses the local image on the machine to construct the filesystem and run the container.

## Command-Line Tools: How Users Control the Ecosystem

A **Command-line interface (CLI)** is the interface for users or scripts to send requests to an engine, runtime, or registry. The CLI does not perform all container functionality itself. It parses arguments, validates input, and calls the corresponding API or component.

Tools have similar command names but different scopes:

| Tool | Primary Role | Use Case |
|---|---|---|
| docker | CLI controlling Docker Engine | Build, pull, push, run, inspect, and manage containers on machines using Docker Engine |
| podman | CLI managing containers and images | Operate containers in daemonless local mode or via an API service |
| nerdctl | User-friendly CLI for containerd | Perform Docker-like container operations in a containerd environment |
| ctr | Low-level CLI bundled with containerd | Inspect and debug containerd objects; not the preferred interface for general user workflows |
| crictl | CLI working over Container Runtime Interface | Inspect pods, containers, and images on Kubernetes nodes |
| buildah | Image building tool | Create images in workflows without depending on the Docker daemon |
| skopeo | Image inspection and copying tool | View metadata, copy, or synchronize images between registries |

It is important to distinguish the control tool from the service it controls. For example, `crictl` is a CLI that talks to a CRI endpoint; it is not a runtime. Similarly, `ctr` is a CLI for interacting with `containerd`; `ctr` itself does not replace the `containerd` daemon.

### Common Docker Commands

The following commands illustrate a common workflow. Registry and repository names are only examples and should be replaced with values from your actual environment.

    # Build an image from the Dockerfile in the current directory
    docker build -t ghcr.io/acme/web:1.4.2 .

    # Log in to the registry
    docker login ghcr.io

    # Push the image to the registry
    docker push ghcr.io/acme/web:1.4.2

    # Pull the image to the target host
    docker pull ghcr.io/acme/web:1.4.2

    # Create and run a container
    docker run -d \
      --name web \
      -p 8080:8080 \
      --memory=512m \
      --cpus=1 \
      ghcr.io/acme/web:1.4.2

    # Inspect containers and logs
    docker ps
    docker logs web

    # Stop the container
    docker stop web

In this example, the CLI forwards requests to Docker Engine. The engine handles fetching the image and configuring the container, then coordinates with the runtime to start the process. Port and resource flags are configuration passed through the engine to the appropriate execution layers.

## OCI Standards Enabling Compatibility

The Open Container Initiative maintains specifications that allow different tools to exchange images and coordinate during execution. The three key specifications to distinguish are Image, Runtime, and Distribution.

| Specification | What Does It Standardize? | Example Contents |
|---|---|---|
| OCI Image Specification | Image structure and format | Manifest, configuration, layers, image layout |
| OCI Runtime Specification | How to describe the container execution environment | Runtime bundle, config.json, process, mounts, namespaces, and platform config |
| OCI Distribution Specification | API for distributing image content and artifacts | Exchanging manifests and blobs between client and registry |

### OCI Image Specification

An image is represented by a manifest referencing a configuration and layers. The configuration contains information such as architecture, operating system, build history, and default container settings. Layers represent filesystem changes layer by layer.

The layered structure allows multiple images to share identical layers. When pulling an image, the engine or runtime may only need to fetch blobs not already in the local content store. For multi-platform images, an index can reference separate manifests for each architecture.

### OCI Runtime Specification

The Runtime Specification describes the configuration for a runtime to create and run a container. A runtime bundle is the input to an OCI runtime, in which `config.json` describes the process, root filesystem, mounts, namespaces, resource limits, and related settings.

This specification creates a shared contract between the component preparing the bundle and the component executing it. An engine or high-level runtime can generate the bundle and hand it off to `runc` or `crun` if both sides are compatible.

### OCI Distribution Specification

The Distribution Specification describes the API protocol for clients and registries to exchange manifests and blobs. Consequently, build tools, engines, and registries from different vendors can exchange images over a common interface.

OCI does not mandate a single container engine, nor does it require every CLI to share the same syntax. The specifications standardize core interfaces and formats; products can still differ in management APIs, interfaces, security policies, or extended features.

## End-to-End Flow: From Build to Running Container

Consider a development team packaging a web application and deploying it to a server.

**Step 1: Build the image.** A developer places a Dockerfile alongside the source code and runs a build command. The build tool creates the layered filesystem, metadata, and image manifest. The engine stores the image in the local content store.

**Step 2: Push the image to a registry.** The CLI instructs the engine to authenticate and push the image. The client sends the manifest and any missing blobs to the registry. The registry stores the content and returns image reference details.

**Step 3: The deployment host pulls the image.** On the target machine, the engine or high-level runtime pulls the image from the registry. The manifest indicates the required blobs; the content is downloaded and saved to the local store. If the image supports multiple architectures, the client selects the manifest matching the target platform.

**Step 4: Prepare the container.** The engine passes the run configuration to the high-level runtime. The high-level runtime prepares the filesystem snapshot and runtime bundle, then invokes the shim and OCI runtime according to the product's architecture.

**Step 5: The kernel sets up the isolated environment.** The OCI runtime configures namespaces, cgroups, mounts, and security attributes according to the bundle. Then, the runtime launches the process declared in the image config or overridden by the run command.

**Step 6: Monitor the lifecycle.** The engine and runtime record status and support viewing logs, sending signals, stopping, or removing the container. When a container is removed, data in the container's writable layer can be lost; persistent data should be placed in a volume or external storage system.

This flow shows that each component has a clear boundary of responsibility. The registry distributes content; the CLI forwards requests; the engine orchestrates; the runtime prepares and executes; and the kernel provides isolation and resource management mechanisms.

## Runtimes in Kubernetes

In Kubernetes, `kubelet` needs a unified interface to ask the runtime to create and manage workloads. That interface is the **Container Runtime Interface (CRI)**.

Generalized flow:

    kubelet
       |
       | CRI (gRPC)
       v
    containerd or CRI-O
       |
       v
    shim / OCI runtime (e.g. runc)
       |
       v
    Linux kernel

CRI is the communication contract between `kubelet` and the runtime. `containerd` can provide a CRI plugin; CRI-O is built specifically to implement this interface. The runtime then uses an OCI runtime to execute containers.

Docker Engine is a popular container engine, but `kubelet` does not use the Docker CLI to manage individual containers. Modern Kubernetes versions typically connect to a CRI-compatible runtime like `containerd` or CRI-O. If an environment needs to use Docker Engine as the backend for `kubelet`, it requires a CRI-compatible adapter layer, such as `cri-dockerd`.

Do not confuse CRI with OCI:

- CRI defines how `kubelet` requests a runtime to perform operations for Kubernetes.
- The OCI Runtime Specification defines the configuration and behavior of an OCI runtime when creating containers.
- The OCI Image Specification defines the format of images distributed and consumed.

These standards complement one another at different boundaries.

## Choosing Tools Based on Need

- **Local personal development:** Docker Engine and the Docker CLI offer a familiar workflow, extensive documentation, and are well suited for learning build, run, networking, and volumes.
- **Podman-first environments:** Podman offers a familiar CLI and daemonless local mode, suitable when managing containers without relying on a persistent central daemon.
- **Kubernetes nodes:** `containerd` or CRI-O typically handles CRI communication and workload management. Use `crictl` to inspect state via CRI; use `ctr` or `nerdctl` when interacting directly with `containerd`.
- **Image build and distribution pipelines:** Buildah supports building images; Skopeo supports inspecting and copying images between registries. They can be combined with CI/CD systems.
- **Operating a registry:** Choose a service matching your requirements for authentication, authorization, storage, deployment region, auditability, and image lifecycle policies.

Whichever toolset you choose, clearly identify who is responsible for building, who manages images, who orchestrates the container lifecycle, and which OCI runtime actually launches the process.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Engine and runtime are the same | The engine orchestrates the management experience; the runtime performs management steps and launches the container. One product may integrate multiple layers. |
| containerd is a low-level OCI runtime | containerd is a high-level runtime; it typically calls runc or crun to execute containers. |
| The registry runs the application | The registry only stores and distributes images; containers run on a machine with an engine/runtime. |
| The CLI isolates the process itself | The CLI sends requests to an engine, runtime, or API; the kernel and runtime set up the execution environment. |
| OCI standardizes all of Docker or Podman | OCI standardizes image formats, runtime environments, and distribution protocols; it does not standardize every CLI command or management API of each engine. |
| The same image always runs identically everywhere | Compatibility also depends on CPU architecture, OS, kernel, permissions, runtime configuration, and available resources. |

When an image runs on a development machine but fails on a deployment machine, check at least the CPU architecture and OS of the image, the actual digest pulled, runtime configuration, permissions, mounts, and resource limits. Following OCI reduces format and interface differences, but does not eliminate all differences between environments.

## Key Takeaways

A container engine provides the orchestration layer for users to manage images and containers. High-level runtimes such as `containerd` or CRI-O manage the lifecycle and integrate with orchestration systems; OCI runtimes such as `runc` or `crun` set up the execution environment based on OCI configuration and kernel mechanisms. Registries store and distribute images; CLIs are the interfaces for users or pipelines to send requests to those components.

Remember the three OCI specifications by their exact roles: **Image** defines image structure, **Runtime** defines execution configuration and environment, and **Distribution** defines the protocol for exchanging images with a registry. By distinguishing these boundaries, learners can read deployment diagrams, select tools, and troubleshoot container issues systematically.
