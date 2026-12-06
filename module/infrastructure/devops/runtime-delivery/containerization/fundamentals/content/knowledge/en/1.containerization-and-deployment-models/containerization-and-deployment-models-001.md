# The Application Packaging Problem and Differences Between Environments

An application may run reliably on a developer's machine yet fail when moved to a testing machine or production server. The cause often does not lie in the source code alone. Each environment may use different runtime versions, system libraries, configuration variables, access permissions, CPU architectures, networking, and storage setups. If you only transfer the source code or an executable to the target machine, the deployment team still has to recreate the exact conditions the application requires.

Application packaging solves this problem by describing and bundling the required components into a distributable artifact. A container image is a common packaging format: the image contains the filesystem and configuration needed to launch the application, while a container is a running process created from that image. In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how images, layers, and the runtime work together with namespaces and cgroups to package and isolate applications, while practicing how to build, distribute, and run images, and manage networking, storage, resources, security, and the deployment lifecycle.

## 1. Why do applications run differently across environments?

Imagine a service that runs well on a development machine. When deployed to a server, the application fails to start because the server has an older Java version. After upgrading Java, the application starts but cannot connect to the database because the server address is different. Once the address is fixed, the application still cannot write files because the directory on the server has different access permissions.

This is a symptom of environment differences. An application execution environment consists of many factors:

| Factor | Example differences | Potential consequences |
|---|---|---|
| Operating system and system libraries | Linux distribution/version, native libraries, CA certificates | Missing libraries, file loading errors, or TLS errors |
| Runtime and language | Different Java, Node.js, Python, or .NET versions | Bytecode, API, or syntax incompatibility |
| Application dependencies | Different library versions | Changed behavior or runtime errors |
| Configuration | Service URLs, ports, profiles, locale, timezone | Connecting to the wrong service or incorrect data processing |
| Filesystem and permissions | Paths, case sensitivity, UID/GID | File not found or lack of read/write permissions |
| Networking and external services | DNS, firewall, proxy, database, APIs | Timeouts, connection refused, or authentication errors |
| Hardware and architecture | x86-64 vs. ARM64 CPU, RAM capacity | Incompatible image or insufficient resources for the application |
| Kernel and security policies | Kernel version, process limits, system permissions | Different runtime behavior or blocked operations |

Common environments serve different purposes:

- **Development (dev):** prioritizes fast feedback and debuggability. Developers may use mock data, enable verbose logging, and run supporting services locally.
- **Testing/QA:** verifies functionality and integration under conditions close to real deployment. This environment requires controlled test data and configuration.
- **Staging:** simulates production for final checks, such as network configuration, TLS, migrations, and release procedures.
- **Production (prod):** serves real users. Availability, security, observability, backup, and recovery are top priorities.

Not every environment needs identical configuration. Dev might use a dedicated database while prod uses a managed database cluster. What needs to be controlled is that the deployed software behaves predictably, while configuration differences are explicitly declared and intentionally managed.

## 2. What should application packaging include?

Source code is only the input used to produce an application. To launch it on another machine, you typically need to identify at least the following components:

1. **Application artifact:** JAR file, binary, web bundle, or compiled code.
2. **Runtime:** an appropriate execution environment, such as a JRE, Node.js runtime, or Python interpreter.
3. **Dependencies:** libraries used by the application, including OS-level dependencies if any.
4. **Structure and startup command:** working directory, file paths, ports, arguments, and the main process.
5. **Deployment configuration:** environment name, endpoints, feature flags, and values that vary by environment.
6. **Permissions and process identity:** OS user, read/write permissions, and resource access rights.
7. **Data and external services:** databases, object storage, message brokers, DNS, and APIs the application needs to call.

Not all of these components belong in the same package. Application code, runtime, and libraries are well suited to be packaged together. Passwords, API keys, user data, and environment-specific configuration should be injected at runtime from a configuration management or secret system. Databases and persistent data are typically operated outside the container lifecycle.

A good deployment package should have the following characteristics:

- **Reproducible:** the same inputs and build process produce an auditable and traceable artifact.
- **Versioned:** each release has a deterministic tag or digest, without relying on a mutable tag name that can be overwritten.
- **Distributable:** the artifact is stored in an appropriate repository and can be pulled by target machines.
- **Configurable at runtime:** the same artifact can operate across multiple environments with corresponding configuration.
- **Observable and recoverable:** you know which version is running, can read logs/health status, and have a way to roll back to a previous version.

## 3. Common deployment models

Packaging and deployment are two related but distinct decisions. Packaging defines the application together with what it needs to run. The deployment model defines where the application runs, how it is isolated, and how resources are allocated to it.

| Model | How it works | Advantages | Considerations |
|---|---|---|---|
| Physical machine (bare metal) | Application runs directly on the host operating system | Direct hardware access, minimal virtualization layers | Less flexible provisioning and isolation; applications may have conflicting dependencies |
| Virtual Machine (VM) | Hypervisor provides virtual computers with their own guest OS | Strong machine-level isolation, dedicated kernel, supports multiple OSes | Resource overhead per guest OS; startup and management are usually heavier |
| Container | Runtime launches isolated processes on the host kernel | Lightweight, fast startup, convenient packaging and scaling | Shares the host kernel; requires careful configuration of permissions and security boundaries |
| Container orchestration platform | Systems like Kubernetes manage multiple containers across a cluster | Automated deployment, self-healing, scaling, and load distribution | Requires operating additional control plane, networking, storage, and cluster policies |
| Managed serverless/container platform | Provider manages most of the runtime infrastructure; user supplies code or image | Reduces server management work, can auto-scale | Subject to platform limits, pricing models, and provider-specific integrations |

These models can be combined. A container often runs inside a VM on a cloud platform. The VM provides the virtual machine and kernel boundary; the container runtime inside the VM further isolates individual application processes. Therefore, choosing containers does not mean abandoning VMs.

## 4. How do container images solve the packaging problem?

A container image is an immutable package used as a template to create containers. An image typically contains:

- a base filesystem, such as a minimal base image;
- required runtimes and libraries;
- application code or binaries;
- metadata such as the default command, working directory, and expected ports.

Images are typically organized into multiple **layers**. A layer represents a filesystem change. Images can share base layers, reducing the amount of data that needs to be stored and transferred. When rebuilding, the system can reuse unchanged layers to speed up the build process.

For example, a Java application built into **app.jar** can be packaged with the following Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

In this example:

- **FROM** selects a base image with the appropriate Java Runtime Environment.
- **WORKDIR** sets the working directory inside the image.
- **COPY** places the application artifact into the image.
- **EXPOSE** declares the port the application is expected to listen on; this instruction does not automatically open the port on the host machine.
- **ENTRYPOINT** defines the main process executed when creating a container.

You can build and run the image with the following commands:

~~~bash
docker build -t orders-api:1.0.0 .
docker run --rm -p 8080:8080 orders-api:1.0.0
~~~

The **docker build** command creates an image tagged **orders-api:1.0.0**. The **docker run** command creates and starts a container from that image; **-p 8080:8080** maps port 8080 on the host machine to port 8080 inside the container. If the application needs a database URL or other configuration, appropriate values can be passed at runtime, for example via environment variables. Passwords or secret keys should not be placed into the Dockerfile or image.

A running container is an instance created from an image. Multiple containers can be created from the same image, each with its own process state and writable layer. When a container is removed, data existing only in its writable layer may be lost; data that needs to persist long-term should be placed on a volume or external storage service.

## 5. How do containers isolate applications?

A container is not a full virtual machine. On Linux, containers rely on kernel mechanisms to restrict what a process can see and use:

- **Namespaces** create isolated views for processes, networking, mounts, hostname, IPC, and users. For example, a process namespace gives processes in the container their own PID space; a network namespace provides an isolated network stack.
- **cgroups (control groups)** group processes and monitor or limit resource usage such as CPU, memory, and I/O.
- **Capabilities, seccomp, and access control mechanisms** can narrow the system operations a process is allowed to perform.
- **The container runtime** is responsible for creating and managing the container execution environment from the image, coordinating with the kernel and related system components.

Because containers share the kernel with the host, they do not carry a dedicated kernel like VMs. This makes containers lightweight and fast to start. In return, the host's kernel and security configuration become a critical part of the security boundary. Containers should run with least privilege, avoid mounting administrative sockets or sensitive directories without a clear reason, and keep both the runtime and host updated.

## 6. How do containers and virtual machines differ?

| Criterion | Container | Virtual Machine |
|---|---|---|
| Isolation unit | Processes and resources restricted by the kernel | A virtual computer with virtual hardware |
| Kernel | Shares the host kernel | Each VM has its own guest OS kernel |
| Packaged contents | Image containing filesystem, application, runtime, and metadata | VM image typically contains both guest OS and application |
| Startup | Typically fast process startup | Typically requires booting the guest OS |
| Deployment density | Typically runs more workloads on the same resources | Each VM requires resources for its guest OS |
| OS capability | Constrained by the host kernel and platform | Can run a different guest OS from the host if supported by the hypervisor |
| Security boundary | Relies on kernel isolation mechanisms and runtime configuration | Has hypervisor boundary and dedicated VM kernel |
| Suitable use cases | Services needing consistent packaging, fast deployment, flexible scaling | Workloads needing a dedicated kernel, separate OS, or VM boundary |

Containers should not be viewed as small VMs. Containers primarily package and isolate processes; VMs virtualize a computer. In real-world systems, the two technologies often complement each other: VMs isolate workload groups at the machine level, while containers standardize how individual applications are packaged and run.

## 7. Maintaining consistency across dev, staging, and production

A reliable container deployment pipeline often applies the **build once, deploy across environments** principle:

1. Check out source code from a specific revision and run tests.
2. Build the image in the pipeline with explicitly versioned dependencies and base image.
3. Scan the image for vulnerabilities, generate provenance or an SBOM if required by the workflow, and push the image to a registry.
4. Deploy the image to dev or testing and verify integration behavior.
5. Promote the exact tested image to staging and then production. Use a digest to identify the exact image content, avoiding silent tag updates between deployments.
6. Inject environment-specific configuration and secrets when the container starts.
7. Monitor health checks, logs, metrics, and alerts; if a release has issues, redeploy the previous image version.

For this workflow to be effective, remaining differences must be explicitly managed:

- **Configuration:** separate endpoints, environment names, feature flags, and operational parameters from the image. Use configuration mechanisms appropriate to the deployment platform.
- **Secrets:** retrieve passwords, tokens, and certificates from a secret manager or the platform's secret mechanism. Do not commit them to the repository, do not bake them into the image, and avoid printing them to logs.
- **Dependencies:** pin library and base image versions; update intentionally and test before releasing.
- **Architecture:** determine whether the image supports **amd64**, **arm64**, or multiple platforms. Test the image and application on the target architecture.
- **Data:** store persistent data outside the container lifecycle; manage backups, restores, and migrations independently from container replacement.
- **Resources:** set appropriate CPU/memory requests and limits so one container cannot exhaust host resources.
- **Permissions:** prefer running as a non-root user, grant least privilege, and expose only necessary ports.
- **Networking:** clearly define listening ports, published ports, DNS, network policies, and inter-service access permissions.

Using the same image reduces differences caused by the application installation process, but it does not automatically make every environment identical. The kernel, CPU architecture, network configuration, platform permissions, data, and external services can still differ. Therefore, you must test in an environment representative of production and observe the application after deployment.

## 8. Choosing the right model for the problem

When choosing a deployment approach, start from operational requirements:

- If direct hardware control or specialized workloads are required, physical machines may be appropriate.
- If a dedicated kernel, a different guest OS, or a clear virtual machine boundary is needed, consider VMs.
- If consistent application packaging, fast startup, and service-level scaling are needed, containers are usually the right choice.
- If there are many containers requiring scheduling, self-healing, load balancing, and controlled rollouts, consider an orchestration platform.
- If you want to reduce cluster management overhead and the workload fits service limits, a managed container or serverless platform can be used.

The decision also depends on operational capability, cost, compliance requirements, workload sensitivity, and the existing ecosystem. There is no single optimal model for every application. A system might use VMs for components needing a dedicated kernel, containers for application services, and managed services for databases.

## 9. Pre-release checklist

Before putting a containerized application into a live environment, verify:

- The image has a clear version tag and can be referenced deterministically by digest.
- Runtime, dependencies, and base image have controlled versions.
- Startup command, working directory, ports, and health checks are appropriate.
- Environment-specific configuration is provided at runtime; the image contains no secrets.
- The container runs with least privilege and appropriate resource limits.
- Long-lived data resides on volumes or persistent storage services.
- Network rules allow only necessary connections.
- The image has been scanned for vulnerabilities according to team policy.
- Logs, metrics, alerts, and runbooks for process failures are in place.
- You can roll back to a previously released image and have a corresponding data recovery procedure.

## Conclusion

The packaging problem arises because source code does not fully describe the environment an application needs to run. Models such as physical machines, VMs, containers, and managed platforms offer different levels of abstraction, isolation, and operational responsibility. Container images standardize the filesystem, runtime, dependencies, and startup command into a distributable artifact; container runtimes use kernel mechanisms such as namespaces and cgroups to run processes within defined limits. Combining immutable images with external configuration, secret management, persistent storage, testing, and traceable release processes enables development teams to reduce environment-drift bugs and deploy applications more reliably.
