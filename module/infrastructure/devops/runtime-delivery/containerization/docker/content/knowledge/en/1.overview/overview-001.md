# What Is Containerization and What Problems Does Docker Solve?

When developing an application, getting the program to run on a developer's machine is only the first step. The application must also run reliably on testing machines, deployment servers, and production environments, where library versions, operating system configurations, network ports, and access permissions may differ. **Containerization** is a way of packaging an application together with the components required for execution in an environment that can be recreated relatively consistently. **Docker** provides the tools to build, distribute, run, and manage those environments.

This lesson lays the foundation for the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module: from why containerization is needed to the relationships among Docker Engine, images, containers, networks, volumes, Dockerfiles, BuildKit, and Compose. In-depth sections on build optimization, resource limits, supply chain security, and troubleshooting will build on these concepts.

## 1. The Problem Before Containerization

Suppose a team develops an order-processing API service. On a developer's machine, the API requires a specific runtime version, several system libraries, and environment variables. When moved to a testing machine, the application fails because that machine uses a different library version; when moved to a production server, the application runs into port conflicts or missing dependency packages.

Common issues include:

| Problem | Consequence in manual deployment | How containerization helps |
| --- | --- | --- |
| Environment differences | Works on one machine but fails on another | Packages runtime and dependencies into a distributable image |
| Installing dependencies directly on the host | Applications easily conflict over library versions or configurations | Each container has its own filesystem space and process environment |
| Hard-to-repeat deployments | Process relies on individual actions and notes | Describes builds with a Dockerfile and run configuration via CLI or Compose |
| Complex application distribution | Must copy source code, install runtime, and reconfigure | Delivers an image via a registry, then creates containers from that image |
| Difficult resource control | One process can consume too much CPU or memory | Sets CPU and memory limits for a container through OS mechanisms |
| Messy rollback and version changes | Easy to leave behind old dependencies or configurations on the host | Creates a new container from a different image version with clear lifecycle management |

Docker helps **reduce differences between environments**, but it does not automatically guarantee that all environments are identical. The kernel, CPU architecture, environment variables, permissions, network connectivity, data, and external services can still cause the same image to behave differently.

## 2. What Is a Container, Really?

A **container** is a set of one or more running processes with an isolated environment and configured resource limits. In the case of Linux containers, the processes **share the Linux kernel** of the host environment rather than booting a separate kernel for each container.

The underlying mechanisms commonly used are:

- **Namespaces:** create a separate view of resources such as processes (PID), networking, filesystem mount points (mount), and hostname (UTS). As a result, processes inside a container only see the resources provided within their corresponding namespaces.
- **Control groups (cgroups):** track and limit resource usage such as CPU and memory. This is the basis for setting quotas on a container at runtime.
- **Layered filesystems:** many images use combined read-only layers; each container can receive its own writable layer. The specific implementation depends on the storage driver or snapshotter.
- **Kernel permission and protection mechanisms:** capabilities, seccomp, and AppArmor/SELinux (depending on the system) help reduce privileges and narrow permitted behaviors.

Because containers are isolated processes, they typically start faster and use fewer resources than a virtual machine that must boot an entire guest operating system. However, **isolation does not equal absolute security**: kernel vulnerabilities, overly broad privilege configurations, or mounting the Docker socket into a container can weaken the protective boundary.

On Windows and macOS, when running **Linux containers** with Docker Desktop, a Linux virtual machine typically provides the required kernel. Saying "containers share the kernel" refers to the kernel of the environment running the containers, not necessarily the kernel of the physical computer's host operating system.

### How Do Images and Containers Differ?

An **image** is a template package, typically immutable by digest, consisting of filesystem layers and metadata such as the default startup command. A **container** is an instance created from an image, with running/stopped state, network configuration, data mounts, and its own writable layer.

One image can create multiple independent containers. Modifying files in the writable layer of the first container does not modify the image and does not automatically appear in the second container. If data needs to persist across container deletion, it should be stored in a **volume** or an appropriate external storage mechanism.

```mermaid
flowchart LR
    A["Source code + Dockerfile"] -->|docker build| B["Docker image"]
    B -->|docker push| R["Registry"]
    R -->|docker pull| B
    B -->|docker run| C1["Container A"]
    B -->|docker run| C2["Container B"]
    C1 --> V["Data volume (if mounted)"]
```

The diagram illustrates a common lifecycle: building an image, optionally pushing the image to a registry for distribution, and then creating one or more containers from the image. Data stored in a volume has a lifecycle independent of the container.

## 3. What Components Does Docker Provide?

Docker is a toolchain that implements a containerization workflow, not a generic name for all container technologies. Docker uses standards and components from the container ecosystem, including the **OCI (Open Container Initiative)** specifications for images and runtimes.

| Component | Responsibility | Example |
| --- | --- | --- |
| **Docker CLI** | Command-line interface that sends requests to manage images and containers | `docker build`, `docker run`, `docker ps` |
| **Docker Engine** | Platform for running and managing containers; the Docker daemon (`dockerd`) receives API requests and coordinates runtime components | Engine creates, starts, and stops containers |
| **Dockerfile** | Set of instructions for building an image | `FROM`, `COPY`, `RUN`, `CMD` |
| **BuildKit** | Build backend supporting caching, multi-stage builds, parallel builds, and build-time secret mounts | `docker build` with BuildKit/buildx |
| **Image** | Package of the application and its execution environment | `nginx:alpine`, `mini-web:1.0` |
| **Container** | Running or stopped instance created from an image | `mini-web` container |
| **Registry** | Service for storing and distributing images | Docker Hub or a private registry |
| **Network** | Connects containers to one another, to the host, and to external networks per configuration | Docker-managed bridge network |
| **Volume** | Stores data separately from a container's ephemeral writable layer | Volume holding database data |
| **Docker Compose** | Declares and operates multi-service/multi-container applications in a single configuration file | `docker compose up` |

When you run `docker run`, the Docker CLI forwards the request to the Engine. The Engine handles pulling the image if needed, preparing the filesystem, configuring networking and resources, and then starting the container's process. In modern Docker Engine installations, the daemon coordinates with `containerd` and a low-level runtime to perform these tasks.

**Distinguishing three operations:** `docker build` creates an image; `docker run` creates **and starts** a new container; `docker start` restarts an existing container. An image is not a process and does not run automatically merely by being downloaded.

## 4. Containers and Virtual Machines (VMs)

Both virtual machines and containers help separate application runtime environments, but they operate at different layers.

| Criterion | Linux Container | Traditional Virtual Machine |
| --- | --- | --- |
| Execution unit | Processes sharing the kernel of the host environment | Machine with its own guest kernel and guest OS |
| Packaged components | Application, libraries, runtime, and required configuration | Guest operating system along with the application |
| Resources and startup | Typically lightweight, fast startup | Typically consumes more resources and startup time |
| Isolation | Relies on kernel and container security configuration | Virtualization boundary via a hypervisor |
| Cross-OS capability | Depends on a compatible kernel; Linux containers require a Linux kernel | A VM can run a different guest OS than the host OS if supported by the platform |
| Common use cases | Packaging services, CI/CD, development and deployment environments | OS-level isolation, multi-tenant infrastructure, custom kernel requirements |

You do not have to choose one over the other: enterprises commonly run multiple containers **inside VMs** on servers or cloud platforms. VMs provide the infrastructure layer; Docker helps manage the application processes inside them.

## 5. Practice: Running an Existing Application with Docker

Prerequisites: Docker Engine or Docker Desktop is installed, the Docker daemon is running, and your account has permission to use Docker. The commands below run in a terminal; open the browser on the host machine. Check first:

```bash
docker version
docker info
```

`docker version` shows both client and server details when the CLI can connect to the Engine; `docker info` shows the current Docker environment.

### Step 1: Pull an image and create a web container

```bash
docker pull nginx:alpine
docker image ls
docker run -d --name demo-web -p 127.0.0.1:8080:80 nginx:alpine
docker ps
docker logs demo-web
```

Visit `http://localhost:8080` to view the default Nginx page. Parameter meanings:

- `nginx:alpine` is the image name and tag requested for pull/run; tags can change over time.
- `-d` runs the container in background (detached) mode, and `--name` assigns an easily recognizable name.
- `-p 127.0.0.1:8080:80` maps port `8080` on the **host loopback interface** to port `80` inside the container; in typical configurations, this restricts access to the host itself.
- `docker ps` lists running containers, while `docker logs` reads logs written by the process to stdout/stderr.

Inspect additional process and metadata details when needed:

```bash
docker exec demo-web ps
docker inspect demo-web
docker stats --no-stream demo-web
```

`docker exec` runs an additional process inside a running container; `inspect` returns configuration and state metadata; `stats` views resource utilization. Stop and remove the test container:

```bash
docker stop demo-web
docker rm demo-web
```

**Key observation:** removing a container does not automatically delete the downloaded `nginx:alpine` image. The image remains available for creating other containers.

## 6. Practice: Packaging Your Own Web Page

Create a project directory and place the following two files in the same folder.

`index.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>First Docker</title>
  </head>
  <body>
    <h1>Hello from a container!</h1>
    <p>This content is packaged inside a Docker image.</p>
  </body>
</html>
```

`Dockerfile` (no file extension):

```dockerfile
FROM nginx:alpine
COPY index.html /usr/share/nginx/html/index.html
EXPOSE 80
```

Here, `FROM` selects the base image, `COPY` places the HTML page into the image's filesystem, and `EXPOSE 80` **documents** the port the application is expected to listen on. `EXPOSE` does not automatically publish the port to the host; you must specify `-p` when running or use an equivalent configuration.

In the terminal, navigate to the directory containing both files and run:

```bash
docker build -t mini-web:1.0 .
docker run -d --name mini-web -p 127.0.0.1:8080:80 mini-web:1.0
docker ps
```

Open `http://localhost:8080`: the browser receives the HTML page from Nginx inside the container. If you edit `index.html`, the running container **does not automatically update** with the modified source; build a new image and recreate the container:

```bash
docker rm -f mini-web
docker build -t mini-web:1.1 .
docker run -d --name mini-web -p 127.0.0.1:8080:80 mini-web:1.1
```

Finally, clean up the container:

```bash
docker rm -f mini-web
```

This is the minimal release cycle with Docker: **source code → Dockerfile → image → container**. In real-world workflows, CI can build an image once, test it, and push it to a registry; deployment environments pull the exact approved version or digest to run.

For larger projects, add a `.dockerignore` file to exclude unnecessary files from the build context, such as `.git`, logs, and local dependency directories. This reduces the data sent to the build and lowers the risk of accidentally including sensitive files in the build process. Avoid copying the entire project directory into the image when only specific files are needed.

## 7. Why Must Data, Networking, and Configuration Be Separated from the Image?

Containers are convenient because they can be deleted and recreated. That exact property requires separating **data that needs long-term persistence** from the container's writable layer.

Example experiment with a Docker volume, run sequentially:

```bash
docker volume create demo-data
docker run --rm --mount type=volume,src=demo-data,dst=/data alpine sh -c "echo hello > /data/message.txt"
docker run --rm --mount type=volume,src=demo-data,dst=/data alpine cat /data/message.txt
docker volume rm demo-data
```

Both `alpine` containers are created and automatically removed by `--rm`. The second container still reads `hello` because the `demo-data` volume exists independently. Delete a volume only when you no longer need the data inside it.

Beyond data, applications typically need to connect to databases, caches, or other APIs:

- **Network:** on a user-created or Compose-managed Docker network, containers can communicate using appropriate service/container names. Publishing ports to the host is only necessary when the host or external systems need access.
- **Configuration:** pass configuration via environment variables, configuration files, or an appropriate configuration management mechanism. Do not put passwords or API tokens in a Dockerfile or commit them into an image.
- **Compose:** you can declare images/builds, ports, networks, volumes, and services in a single YAML file and run `docker compose up` to spin up a multi-component application environment. Compose is a tool for declaring and managing containerized applications; it does not replace a cluster orchestrator like Kubernetes.

Example `compose.yaml` for the web page just built:

```yaml
services:
  web:
    build: .
    ports:
      - "127.0.0.1:8080:80"
```

Inside the project directory, `docker compose up --build -d` builds the image and starts the service, while `docker compose down` stops and removes the resources Compose created for the application (it does not delete named volumes by default). This example assumes port `8080` is free and the `mini-web` container from the previous section has been removed.

## 8. How Far Does Docker Go, and What Does It Not Solve?

Docker provides a repeatable and manageable unit of application delivery, but its limits must be clearly understood:

| What Docker handles well | What still requires additional design/operations |
| --- | --- |
| Packaging the application and user-space dependencies | Kernel compatibility, CPU architecture, and external services |
| Recreating the runtime environment from a specified image | Managing different configurations across dev, test, and production |
| Separating container processes and filesystem spaces | Data backup, recovery, and durable storage design |
| Distributing images via registries | Controlling image provenance, vulnerabilities, signatures, and registry access |
| Setting basic resource limits | Actual capacity planning, observability, and handling quota overruns |
| Running one or more containers on Docker Engine | Multi-host orchestration, desired-state self-healing, and cluster-level load management |

In particular, **a runnable image is not automatically a secure image**. In production environments, prioritize images from trusted sources, apply patches, use explicit tags/digests when deploying, scan for vulnerabilities, generate SBOMs when needed, restrict process privileges, and avoid running containers with `--privileged`. Do not mount `/var/run/docker.sock` into a container without an explicit permission and risk design. Use dedicated secret mechanisms during build or deployment rather than baking sensitive data into image layers.

Docker also does not guarantee that a service is healthy simply because the container status is `running`: a process may remain alive while the application stops responding to requests. Therefore, production systems need health checks, logs, metrics, resource limits, and mechanisms to restart or replace containers on failure.

## 9. Choosing Docker in a Real-World Problem

Docker is particularly useful when an application has many dependencies, must be deployed across multiple environments, uses CI/CD, needs service separation, or must ship the same application package to multiple hosts. It also helps establish a consistent hands-on environment for development teams.

For a one-off script with no complex dependencies and no distribution needs, containers may introduce unnecessary operational overhead. For workloads requiring a custom kernel, strong isolation boundaries, or specialized device access, evaluate VMs, bare metal, and additional isolation layers as well.

Before choosing a deployment approach, answer: **which process runs the application, which image does it use, where does its data live, which ports must be exposed, what permissions does it require, and can the container be safely deleted and recreated?** These are also key questions when troubleshooting container issues in operations.

## 10. Knowledge Self-Check

1. Why does packaging an application into a Docker image reduce "works on my machine" issues without completely eliminating environment differences?
2. One image spawns three containers. If the first container writes a file to its writable layer, can the other two containers read that file by default? Why or why not?
3. How do `docker build`, `docker run`, and `docker start` differ?
4. Why is `EXPOSE 80` in a Dockerfile not enough to open the web page via `localhost:8080`?
5. If a database container is deleted and recreated, how must data be designed so records are not lost?
6. How do Linux containers and VMs differ in terms of kernel and isolation boundaries?
7. What measures need to be added before promoting an image from a developer machine to production?

**Key takeaway:** Docker standardizes how application processes are packaged and operated using images and containers. Reliable deployment requires combining build mechanisms, networking, storage, configuration, resource limits, testing, and security tailored to the target environment.
