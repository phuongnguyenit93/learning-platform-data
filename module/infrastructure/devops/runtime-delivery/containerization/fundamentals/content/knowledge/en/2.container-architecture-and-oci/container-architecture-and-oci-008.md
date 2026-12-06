# Relationship Between Docker, Podman, and Components in the Ecosystem

Within the chapter **Container Ecosystem Architecture and OCI Standards**, this lesson places Docker and Podman in their proper positions across the entire container toolchain. Both tools help build, distribute, and run containers, yet they differ in architecture, process management, and component choices. Understanding the differences requires distinguishing the command-line interface, engine, container runtime, image builder, registry, OCI standards, and orchestration platforms.

This is part of the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module, where learners explore how containers package and isolate applications using images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles. Docker and Podman represent two common approaches for working with these components.

## Learning Objectives

After this lesson, learners can:

- Distinguish the Docker CLI, Docker Engine, `containerd`, `runc`, and image build components.
- Describe Podman's daemonless architecture and the roles of `libpod`, `conmon`, and the OCI runtime.
- Explain how OCI standardizes image formats, runtime contracts, and distribution protocols.
- Recognize complementary components such as registries, BuildKit, Buildah, Skopeo, `containerd`, CRI-O, and Kubernetes.
- Choose between Docker and Podman based on environment, security requirements, build workflows, and existing integrations.

## 1. Start by Distinguishing Layers in the Ecosystem

A command like `docker run nginx` looks simple, yet multiple components collaborate behind the scenes. The command-line interface accepts user commands, the engine manages the container lifecycle, the low-level runtime sets up the isolated environment and launches the process, and the registry stores images so hosts can download them.

The following concepts frequently appear together but are not synonymous:

| Component | Primary Responsibility | Examples |
|---|---|---|
| CLI | Accepts commands, displays results, and invokes APIs or management libraries | `docker`, `podman`, `nerdctl` |
| Engine or container management layer | Manages containers, images, networks, volumes, and lifecycle on the host | Docker Engine, Podman/libpod |
| High-level container runtime | Manages container lifecycle, snapshots, images, and coordinates low-level runtimes | `containerd`, CRI-O |
| Low-level OCI runtime | Creates and runs containers per OCI configuration and bundle | `runc`, `crun` |
| Image builder | Turns source code and Dockerfile/Containerfile into an image | BuildKit, Buildah |
| Registry | Stores and distributes images over the network | Docker Hub, Harbor, Amazon ECR, GitHub Container Registry |
| Image tooling | Inspects, copies, or moves images between registries | Skopeo |
| Orchestrator | Schedules and maintains workloads across multiple nodes | Kubernetes, Docker Swarm |

A single product may integrate multiple layers or offer a convenient interface to invoke other layers. Consequently, the command name typed by the user is not necessarily the name of the component that directly creates the container process.

## 2. Docker Consists of CLI, Engine, and Underlying Runtimes

Docker is an ecosystem of tools and products for building, distributing, and running containerized applications. In a Linux environment, Docker Engine's architecture typically comprises these main components:

- **Docker CLI (`docker`):** command-line tool accepting commands like `docker build`, `docker pull`, `docker run`, `docker logs` and sending requests to the Docker Engine API.
- **Docker daemon (`dockerd`):** background service exposing the Docker Engine API, managing Docker objects, and coordinating operations with `containerd`.
- **containerd:** component managing container lifecycles and related tasks such as images, snapshots, and tasks. Docker Engine uses `containerd` for much of the container-layer work.
- **containerd shim:** intermediary process attached to a container/task, allowing containers to remain running when an upper-level management process restarts or changes.
- **OCI runtime such as `runc`:** takes configuration and a bundle per the OCI Runtime Specification, sets up namespaces, cgroups, and filesystems, and launches the container process.
- **BuildKit:** build system used by Docker to construct images efficiently, supporting caching, multi-platform builds, and modern build features.

A simplified flow when running a container can be pictured as follows:

```mermaid
flowchart TD
    A[Docker CLI] -->|Docker Engine API| B[dockerd]
    B --> C[containerd]
    C --> D[containerd shim]
    D --> E[runc or OCI runtime]
    E --> F[Container process]
    B <--> G[Images, networks, volumes]
    H[Registry] <--> B
    I[BuildKit] --> B
```

This is a generalized diagram. Internal details may vary depending on Docker Engine version, operating system, and image store configuration. On macOS and Windows, Docker Desktop typically runs a Linux environment inside a virtual machine or dedicated Linux backend; Linux containers use that environment's Linux kernel. On Linux, Docker Engine can run directly on the host kernel.

The key point to remember is that **the Docker CLI is not Docker Engine**, and Docker Engine itself is not `runc`. The CLI is the interface; the daemon orchestrates; `containerd` manages lifecycle at a lower layer; and the OCI runtime performs environment creation and process launch.

## 3. Podman Manages Containers with a Daemonless Architecture

Podman (Pod Manager) is a tool for managing containers, images, volumes, and pods. Unlike the traditional Docker Engine model with a central `dockerd` daemon, Podman is designed so local commands work directly through its management library without needing a persistent daemon for the entire container lifecycle.

Common components in Podman's architecture include:

- **Podman CLI (`podman`):** command-line interface to build, pull, run, inspect, stop, and manage pods.
- **libpod:** container and pod management library coordinating configuration, lifecycle, storage, and networking.
- **conmon:** container monitoring process that tracks processes, saves logs, and preserves monitoring state independently of the initial Podman command process.
- **OCI runtime:** typically `crun` or `runc`, creating the container environment per the OCI Runtime Specification.
- **containers/storage:** layer storing container images and filesystems, typically using storage drivers like OverlayFS when supported by the environment.
- **containers/image:** library handling images and interacting with registries across common formats and transports.
- **Network backend:** modern Podman versions typically use Netavark for network configuration and Aardvark DNS for container name resolution on networks; specific setup depends on version and environment.

Generalized flow:

```mermaid
flowchart TD
    A[Podman CLI] --> B[libpod]
    B --> C[conmon]
    C --> D[crun or runc]
    D --> E[Container process]
    B <--> F[containers/storage]
    B <--> G[containers/image]
    G <--> H[Registry]
    B --> I[Netavark and Aardvark DNS]
```

Because it does not require a persistent central daemon for local operations, Podman is often convenient in environments that want fewer background services or want to run containers per user. However, "daemonless" does not mean there are zero supporting processes. When running containers, processes such as `conmon` and the OCI runtime still run; Podman can also expose a REST API service for external tools connecting remotely or via a socket.

### Rootless Containers

Podman strongly supports the rootless model, meaning regular users can run containers inside a user namespace without running the entire management stack as root. User namespaces map UIDs/GIDs inside the container to allocated ID ranges on the host. This reduces direct privileges of container processes on the host and lets multiple users operate workloads independently.

Rootless mode has some limitations depending on the kernel, filesystem, network backend, and host configuration. For instance, bind mounts may be constrained by file permissions; some privileged ports or network actions need extra configuration; storage/network performance can differ from rootful setups. Docker Engine also supports Rootless mode, so rootless is not exclusive to Podman.

### Pods in Podman

Podman has a pod concept to group multiple containers sharing certain namespaces, especially the network namespace as configured. This organization resembles the Kubernetes Pod concept and is useful when a group of processes needs a shared network address or coupled lifecycle.

Conceptual similarity does not mean Podman is a miniature Kubernetes. Podman pods run locally or on a managed host, whereas Kubernetes has a control plane, scheduler, API, controllers, and cluster management model. Tools like `podman generate kube` and `podman kube play` can help translate certain configs to/from Kubernetes format, though they do not guarantee every Kubernetes feature or resource maps identically.

## 4. Where Are Docker and Podman Similar and Different?

Both Docker and Podman can work with OCI-compliant images, run containers via OCI runtimes, manage networks/volumes, and support Dockerfile- or Containerfile-based development workflows. Many basic commands share nearly identical syntax, yet management architectures and compatibility levels are not completely identical.

| Aspect | Docker Engine | Podman |
|---|---|---|
| Local architecture | Typically has a centralized `dockerd` daemon | Daemonless for local operations; uses `libpod` and helper processes |
| Interface | Docker CLI and Engine API | Podman CLI; optional REST API service |
| Runtime components | Typically uses `containerd` and an OCI runtime like `runc` | Uses an OCI runtime like `crun` or `runc` via Podman's management layer |
| Rootless execution | Has Docker Rootless mode | Supports rootless as a standard operating mode |
| Pods | No equivalent local pod model in core Docker Engine; can use Compose or Swarm as needed | Has pod objects to group containers |
| Image building | Docker Build/BuildKit and Buildx | `podman build`, commonly integrating Buildah or appropriate build components |
| API compatibility | Provides the Docker Engine API | Can enable an API service partially compatible with the Docker API |
| Multi-container tooling | Docker Compose | Can use `podman compose` via an installed Compose provider; behavior depends on provider and version |
| Non-Linux machines | Docker Desktop provides a Linux container runtime environment | Podman Machine creates a Linux VM to run containers on macOS/Windows |
| Best-fit environments | Broad Docker ecosystem, workflows standardized around Docker | Environments needing rootless, local pods, or daemon-independent container management |

### Similar Commands Do Not Guarantee Identical Behavior

Basic commands are often alike:

```bash
# Docker
docker pull nginx:1.27
docker run -d --name web -p 8080:80 nginx:1.27
docker ps
docker logs web

# Podman
podman pull nginx:1.27
podman run -d --name web -p 8080:80 nginx:1.27
podman ps
podman logs web
```

These commands illustrate similarities in common operations. Advanced options, network handling, volumes, cgroups, security options, restart policies, and system integrations can differ. Operational or CI scripts should be tested on the actual target engine rather than assuming every Docker command is a drop-in replacement on Podman.

### Podman's Docker API Compatibility

Some developer tools only know how to speak to the Docker Engine API. Podman can expose an API service via a Unix socket or TCP endpoint so those tools can send requests. On Linux, users can enable the socket/service per documentation and set the `DOCKER_HOST` variable for connecting clients.

API compatibility enables reusing certain tools, but is not a promise of 100% compatibility. Docker-specific endpoints, extensions, or behaviors may not be supported in Podman or may behave differently. When migrating, test critical flows such as build, compose, inspect, logs, exec, networking, and volumes.

## 5. OCI Forms the Compatibility Foundation Between Tools

The Open Container Initiative (OCI) is an open standards project under the Linux Foundation that creates specifications so container tools can exchange images and coordinate container execution under a shared contract. OCI is not an engine, runtime, or product competing directly with Docker and Podman. OCI defines how components should represent and exchange data.

Three foundational specifications are commonly referenced:

### OCI Image Specification

The image specification describes image structure, consisting of manifests, image configurations, and filesystem layers. Manifests link configurations and layers by digest; configurations contain information such as architecture, operating system, environment, entrypoint, and build history. Because of this standardized structure, an image built by one tool can be stored by a registry and pulled by another runtime, as long as the tools support the format and target platform.

### OCI Runtime Specification

The runtime specification describes the bundle and configuration needed to create, run, and terminate a container. A bundle typically contains a root filesystem and a `config.json` configuration file. An OCI runtime such as `runc` or `crun` reads that configuration, sets up Linux isolation mechanisms, and starts the requested process.

### OCI Distribution Specification

The distribution specification defines the API for distributing OCI content, including how to check, pull, and push manifests and blobs between clients and registries. In practice, many registries and clients support OCI Distribution alongside the Docker Registry HTTP API V2 and related image formats.

The three specifications establish clear boundaries:

| Specification | What Does It Standardize? | Consuming Components |
|---|---|---|
| OCI Image | Image structure and contents | Builders, registries, clients, and runtimes |
| OCI Runtime | Container execution bundle and config | High-level runtimes and low-level runtimes |
| OCI Distribution | Image exchange protocol | Registries and push/pull/copy tools |

OCI increases interoperability, yet does not make every engine behave identically. Compose configs, management commands, APIs, network drivers, volume drivers, security policies, and OS integration can still vary. An OCI-compatible image can run in many environments, while the deployment workflow surrounding the image still needs adaptation.

## 6. Other Tools in the Container Ecosystem

Docker and Podman are not the only tools. Each component handles a piece of the work and can be combined depending on the environment.

### BuildKit and Buildah: Building Images

**BuildKit** is a modern build backend commonly used via Docker Buildx. It supports content-based caching, multi-platform builds, secret/SSH mounts during build steps, and exporting images or artifacts in various formats.

**Buildah** provides tools and libraries to build and modify OCI-compliant images. It can use a Dockerfile/Containerfile or lower-level build commands. Podman commonly integrates build capabilities through Buildah or the configured build component in its distribution.

Dockerfile and Containerfile typically share the same syntax. The name `Containerfile` is common in the Podman ecosystem, while `Dockerfile` remains supported. Shared syntax allows sharing build processes, though builder-specific extensions may not be fully cross-compatible.

### Skopeo: Inspecting and Moving Images

Skopeo works directly with images in registries and other storage locations without necessarily running containers or loading full images into a local daemon. Common tasks include inspecting metadata, copying images between two registries, syncing tags, and checking manifests.

Example copying an image between two registries:

```bash
skopeo copy \
  docker://registry.example.com/team/api:1.4 \
  docker://harbor.example.com/team/api:1.4
```

Real commands may require credentials or appropriate TLS flags. Skopeo decouples image distribution from running containers.

### Registry: Image Storage and Distribution

A registry stores image manifests and layers, supporting authentication, authorization, tags, digests, and retention policies. You can use public registries or self-host ones like Harbor. In production environments, registries should be configured with TLS, least-privilege access, vulnerability scanning, image signing/verification, and tag/digest lifecycle governance.

### containerd and CRI-O: Runtimes for Orchestration Platforms

**containerd** is a high-level runtime managing container lifecycles and images. It can be used directly by tools like `nerdctl` or integrated by Docker Engine and Kubernetes. **CRI-O** is a runtime engineered to integrate with Kubernetes via the Container Runtime Interface (CRI).

Kubernetes communicates with node runtimes via CRI. A high-level runtime like `containerd` or CRI-O then uses a low-level OCI runtime such as `runc` or `crun` to create containers. This is why a Kubernetes cluster can run images built by Docker or Podman without running Docker Engine on every node.

As of Kubernetes 1.24, the built-in `dockershim` was removed. That did not make Docker-built images unable to run on Kubernetes; what changed is that Kubernetes no longer includes `dockershim` as a default integration layer to talk to Docker Engine. Image runnability depends on the image format and configured runtime.

## 7. The Big Picture: From Source Code to Running Workloads

A container workflow typically combines multiple groups of components:

```mermaid
flowchart LR
    A[Source code] --> B[BuildKit or Buildah]
    B --> C[OCI image]
    C --> D[Registry]
    D --> E[Docker Engine or Podman]
    E --> F[containerd or corresponding management layer]
    F --> G[runc or crun]
    G --> H[Container process]
    I[Kubernetes or Swarm] -. orchestrates .-> E
```

This diagram is a logical view; not every product has the exact same process chain. For instance, Podman uses `libpod` and can invoke the OCI runtime without going through `containerd` in its normal local flow. With Kubernetes, `kubelet` talks to the runtime via CRI; the runtime then calls the OCI runtime according to its architecture.

The workflow can be divided into four stages:

1. **Build:** BuildKit or Buildah reads source code and a Dockerfile/Containerfile to create an image.
2. **Distribute:** the image is pushed to a registry; Skopeo can copy images between registries.
3. **Run:** Docker Engine or Podman pulls the image and asks the runtime layer to create a container on the host.
4. **Orchestrate:** when managing multiple nodes, Kubernetes or Docker Swarm orchestrates workloads, while the runtime on each node handles running containers.

Networking, storage, secrets, security policies, and monitoring are capabilities spanning all these stages. They may be provided by engines, plugins, the OS, registries, orchestrators, or external tools.

## 8. Choosing Docker, Podman, or Another Tool?

No single choice fits every team. Start from the target environment, how the team develops, privilege requirements, and existing integrations.

| Need | Suitable Choice Direction |
|---|---|
| Team already standardized workflows around Docker Engine, Compose, and Docker Desktop | Continue using Docker if it meets operational and security requirements |
| Want to run local containers without a persistent management daemon | Consider Podman |
| Need rootless execution and grouping containers into local pods on a host | Podman is a strong candidate; also evaluate Docker Rootless mode if appropriate |
| Need multi-platform builds, caching, and advanced build workflows | Evaluate BuildKit/Buildx and pipeline integration capabilities |
| Need image builds integrated with Podman or Linux scripts | Evaluate Buildah |
| Need to copy images between registries or inspect manifests | Use Skopeo |
| Need a runtime for Kubernetes | Evaluate `containerd` or CRI-O based on platform requirements |
| Need to deploy and maintain workloads across multiple nodes | Choose an orchestration platform like Kubernetes or Docker Swarm; standalone Docker/Podman does not replace this layer |

When comparing options, test a representative workload covering build, pull, run, inspect, logs, exec, networking, volumes, restart, and shutdown. Test rootless execution, CI integration, private registries, security policies, and monitoring as well. A small proof of concept often uncovers differences that feature comparison tables miss.

## 9. Hands-On Example: Running the Same Image on Docker and Podman

Suppose a team has the image `registry.example.com/team/catalog:2.1`. If the image follows an OCI-compatible format or a Docker image format supported by the runtime, the team can use either Docker or Podman to pull and run it.

```bash
# Pull the image with Docker
docker pull registry.example.com/team/catalog:2.1

# Run the image with Docker
docker run -d --name catalog -p 8080:8080 \
  registry.example.com/team/catalog:2.1

# Pull and run the same image with Podman
podman pull registry.example.com/team/catalog:2.1
podman run -d --name catalog -p 8080:8080 \
  registry.example.com/team/catalog:2.1
```

Identical images do not mean identical host configurations. If the application requires volumes, file permissions, privileged ports, special networks, devices, or security options, verify configuration in both environments. Image digests help pinpoint the exact content being run when reproducibility is needed.

To inspect the image and digest, commands like these can be used:

```bash
docker image inspect registry.example.com/team/catalog:2.1
podman image inspect registry.example.com/team/catalog:2.1
skopeo inspect docker://registry.example.com/team/catalog:2.1
```

In production deployments, reference images by digest when your workflow demands content immutability. Tags such as `latest` or `2.1` can be updated to point to different content depending on registry policies.

## 10. Common Misconceptions

### Docker Is Just a Runtime

Docker is an ecosystem comprising a CLI, Engine, API, daemon, `containerd` integration, build tools, and other utilities. `runc` is the example of a low-level OCI runtime used in many setups.

### Podman Has No Daemons or Background Processes at All

Podman does not require a persistent central daemon for local operations, yet containers still have monitoring processes like `conmon` and an executing runtime. When the API service is enabled, Podman also runs a process serving client requests.

### OCI Is Another Name for Docker

OCI is an open standards organization and specification suite. Docker and Podman are tool ecosystems that can conform to OCI specifications to increase interoperability.

### An Image Built with Docker Only Runs on Docker

Images conforming to OCI or compatible Docker image formats can run on many runtimes. Differences usually lie in supported formats, CPU/OS architecture, host config, networking, storage, or management tool behavior.

### Podman Is Docker-API-Compatible so Every Docker App Works

Podman provides an API compatibility layer for many use cases, yet does not guarantee every Docker endpoint and behavior is implemented identically. Test specific integrated applications.

### containerd, CRI-O, and runc Are Peer-Level Tools

`containerd` and CRI-O are high-level runtimes integrating with management layers or Kubernetes. `runc` and `crun` are low-level OCI runtimes executing container creation from bundles and configs. They can cooperate inside the same execution chain.

## Self-Check

1. When running `docker run`, how do the roles of the Docker CLI, `dockerd`, `containerd`, and `runc` differ?
2. Why is Podman called daemonless even though `conmon` and an OCI runtime process may still be active?
3. What parts do the OCI Image Specification, OCI Runtime Specification, and OCI Distribution Specification standardize?
4. If a Docker-built image is OCI-compatible, what still needs checking before running it with Podman?
5. In Kubernetes, why can `containerd` or CRI-O be used instead of Docker Engine and still run images built with Docker?
6. When a tool only supports the Docker Engine API, how does the Podman API service help and what compatibility limits should be kept in mind?

By distinguishing the interface layer, engine, high-level runtime, OCI runtime, builder, registry, and orchestrator, learners can see Docker and Podman as two ways of assembling components within the same broader container ecosystem. This provides the foundation to select tools and diagnose issues at the right layer when deploying applications.
