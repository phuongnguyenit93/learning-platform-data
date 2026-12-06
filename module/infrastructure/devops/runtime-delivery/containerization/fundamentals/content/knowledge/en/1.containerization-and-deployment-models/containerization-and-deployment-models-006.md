# Image Immutability and Container Replaceability

In containerization, an image is the unit used to package and distribute an application, while a container is a specific running instance of that image. An image should be treated as an immutable release artifact: when application content changes, you build and distribute a new image. Containers should be designed so they can be stopped, removed, and recreated at any time from a selected image and deployment configuration.

These two principles complement each other. Immutable images pinpoint the exact software being deployed; replaceable containers make updating, scaling, recovering, and operating applications consistent. They form the foundation of the container build, distribution, and execution workflow in the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module, where we explore how images, layers, and runtimes package and isolate applications while working together with networking, storage, resource limits, and security mechanisms.

## 1. Distinguishing image and container

An image is a read-only package containing the filesystem and metadata needed to launch a process. This package typically includes filesystem layers, default configuration, the startup command, default environment variables, and other details conforming to the OCI ecosystem's image specification.

A container is an execution environment created from an image. A runtime such as containerd or an OCI-compatible runtime prepares the filesystem, configures namespaces and cgroups, attaches networking, mounts volumes, applies security settings, and launches the process. The container uses the image's contents as its base and typically adds a separate writable layer on top.

| Aspect | Image | Container |
|---|---|---|
| Role | Packages the application and runtime environment | Executes an image version with specific configuration |
| Nature | Content managed as immutable | Has runtime state and is replaceable |
| Storage | Manifest, configuration, and layers | Image plus writable layer, mounts, and runtime metadata |
| Identifier | Tag or digest | Container ID and name assigned by runtime |
| Lifecycle | Build, tag, push, pull, and store in an image registry | Create, start, stop, restart, and remove |
| Data | Application code, libraries, packaged assets | Ephemeral state; persistent data should reside on volumes or external storage services |

One image can create multiple containers. Those containers share the image contents while having their own IDs, configurations, networking, resource limits, and process states. For example, the same web service image can run as multiple replicas to handle concurrent requests.

## 2. What does an immutable image mean?

An immutable image means that once an image has been created and released, you do not modify the contents of that release itself. If source code, libraries, packaged configuration, or security patches need to change, the workflow builds a new image and releases it under a new version or digest.

This is an operational and release management principle. Some tools allow creating an image from the state of a running container, yet a reliable deployment workflow should go back to the Dockerfile or a controlled build source to produce a new, traceable image.

### 2.1. Images are built from layers

An image is typically organized into multiple layers. Each appropriate Dockerfile instruction can create a layer; layers are combined to form the final filesystem. Multiple images can share layers, reducing download sizes and leveraging build cache.

Example:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/orders.jar app.jar
EXPOSE 8080
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The image built from this Dockerfile includes the Java runtime base, working directory, JAR file, and startup metadata. When building a new version of `orders.jar`, the layer containing the application can change while the base layers remain reused if their corresponding build inputs have not changed.

Layers are referenced by content digests. The image manifest links to the configuration and layers; therefore, any content change results in a different digest. This mechanism helps detect discrepancies and identify the exact distributed content. The digest of a manifest or image index is the appropriate content identifier when you need to pin a specific release.

### 2.2. Tags are convenient but mutable

Tags such as `orders:1.4.2`, `orders:stable`, or `orders:latest` are human-readable names for referencing images. Tags do not by themselves guarantee immutability: an image registry may allow re-attaching the same tag to a different image. Consequently, two pulls of the same tag at different times may retrieve different contents if the tag was updated.

A digest represents a content-based identifier, typically formatted as `sha256:...`. When a deployment needs to reproduce the exact image that was tested, you can reference the image by digest instead of relying solely on tags.

```bash
# Build a version with an explicit tag
docker build -t registry.example.com/orders:1.4.2 .

# Push the image to the registry
docker push registry.example.com/orders:1.4.2

# View the digest recorded by the registry after pushing
docker image inspect registry.example.com/orders:1.4.2 \
  --format '{{json .RepoDigests}}'

# Pull the exact content by digest (replace placeholder with actual digest)
docker pull registry.example.com/orders@sha256:0123456789abcdef...
```

Tags are useful for humans and release workflows; digests are useful when exact content must be pinned. Deployment systems should record both the human-readable version and the actual running digest.

### 2.3. Rebuild to change an image

When an application needs a patch or a new feature, the standard workflow is to update source code or build inputs, run checks, build a new image, assign a new version, scan and store verification results, and push to the registry. You should not log into a running container and edit application files directly to treat that as a release.

For example, when a vulnerable library is discovered, the development team updates the library version in dependency configuration, builds image `orders:1.4.3`, tests the new image, and deploys it. The `orders:1.4.2` image can still be retained for investigation or rollback within the window allowed by retention policies.

For more reproducible builds, manage the Dockerfile, source code, dependency lockfiles, and build tool versions. For tighter control, pin base images by digest, and store build metadata, SBOMs, and scan results. Image immutability does not automatically make the build process reproducible: changing inputs, unlocked dependencies, or time-dependent builds can yield different outputs.

## 3. What does a replaceable container mean?

A replaceable container is designed so it can be stopped and removed, and then a new container can be created from a released image with the desired configuration. Replacing a container does not require modifying an old image or manually restoring changes in the container's ephemeral filesystem.

Replaceability aligns with how containers are isolated. The runtime creates process and resource boundaries using OS mechanisms such as:

- **Namespaces** restrict a process's view of resources such as PIDs, networking, mounts, IPC, UTS, and user namespaces.
- **Cgroups** track and limit resource usage such as CPU, memory, and I/O according to runtime configuration.
- **Filesystem layers** provide the image contents along with a private writable layer for the container.
- **Networking and mounts** connect the container to networks, volumes, or external resources according to deployment configuration.

These mechanisms create an independent runtime environment at the OS level. They do not turn a container into a virtual machine with its own kernel; containers on the same host typically share the host's kernel. Hence, containers can be created quickly and replaced flexibly, while still requiring appropriate resource limits and security settings.

### 3.1. A container's writable layer is ephemeral

A container's filesystem typically uses a copy-on-write model. The underlying image layers remain unchanged; writes by the process go into the container's writable layer. When the container is removed, this writable layer is typically deleted along with the container.

This leads to an important rule: do not store unique business data in a container's ephemeral writable filesystem. If the application writes uploaded files, transaction data, indexes, or state that must survive replacement, store them in volumes, properly managed bind mounts, databases, or external storage services.

```bash
# Run the application and attach a named volume to the data directory
docker volume create orders-data

docker run -d \
  --name orders \
  -p 8080:8080 \
  -v orders-data:/var/lib/orders \
  registry.example.com/orders:1.4.2
```

In this example, the container can be deleted and recreated while the `orders-data` volume continues to exist. A volume has its own managed lifecycle; it is not automatically deleted just because the container referencing it is removed. Operators must still maintain appropriate backup, restore, permission, and volume cleanup policies.

### 3.2. Distinguishing configuration, state, and image content

To replace containers without losing data or essential configuration, clearly categorize each type of information:

| Category | Examples | Where it should be managed |
|---|---|---|
| Application content | JAR, compiled code, libraries | Released image |
| Environment configuration | Service URLs, ports, log levels, feature flags | Environment variables or mounted runtime config |
| Secrets | Passwords, tokens, access keys | Secret manager or platform secret mechanism |
| Persistent data | Profiles, transactions, user files | Database, object storage, or persistent volumes |
| Ephemeral state | Local cache, temporary files, PIDs | Memory or recreatable scratch area |

Do not pass passwords, tokens, or private keys through Dockerfiles, build arguments, or image layers, as values can be stored in metadata/cache or exposed via build logs and processes. Images are typically distributed via registries and may be pulled by many environments; secrets must be supplied at runtime through an appropriate managed channel.

The less an application depends on local state, the easier it is to replace. For web applications, this usually means storing login sessions in a shared store or using independently verified tokens, placing user files in object storage, and keeping transaction data in a database. Caches can live inside a container if the application tolerates cache loss and can rebuild them.

## 4. Container release and replacement workflow

A common deployment workflow can be expressed as follows:

```mermaid
flowchart TD
    A[Source code or dependency changes] --> B[Build new image]
    B --> C[Test and scan image]
    C --> D[Push image to registry]
    D --> E[Select tag and digest to deploy]
    E --> F[Create new container with environment config]
    F --> G[Check health and readiness]
    G --> H[Shift traffic to new container]
    H --> I[Stop and remove old container]
```

Orchestration platforms such as Kubernetes automate many steps, yet the principle remains the same: declare the desired image and configuration, create new running instances, verify serviceability, and retire old instances. On a single host, an operator or a tool such as Docker Compose can perform the corresponding steps.

Example of replacing a container with the Docker CLI:

```bash
# Create a new container from the released image
docker run -d \
  --name orders-v2 \
  -p 8081:8080 \
  -v orders-data:/var/lib/orders \
  registry.example.com/orders:1.4.3

# Check status and logs before shifting traffic
docker ps
docker logs --tail 100 orders-v2

# After shifting traffic to the new version, stop and remove the old version
docker stop orders-v1
docker rm orders-v1
```

The example above uses a different host port to illustrate that two containers can coexist during cutover. In production environments, a proxy or load balancer usually manages adding the new container to the backend pool and draining the old container from the pool. If both containers must bind the same host port, port coordination or the platform's internal network must be used instead of launching concurrently with the exact illustrative commands above.

### 4.1. Readiness and graceful shutdown

A running container does not equate to an application ready to receive traffic. The application may need time to initialize database connections, load configuration, or warm up caches. Appropriate health checks and readiness checks must be used so traffic is routed only when the application can actually serve requests.

When replacing a container, the platform should give the old process time to finish in-flight requests and release resources. The application must handle termination signals such as `SIGTERM`, close connections, and finish work within the allotted grace period. If a process is killed abruptly, running tasks may fail; therefore, background jobs need retry mechanisms, state persistence, and idempotent handling where appropriate.

### 4.2. Common deployment strategies

- **Rolling update:** replaces containers in batches. The service continues operating as new instances are brought in sequentially. Requires sufficient capacity and version compatibility control.
- **Blue-green:** maintains two environment groups. The new group is tested first, then traffic is switched to the new group. This provides fast cutover but requires resources for both groups during the parallel phase.
- **Canary:** shifts a portion of traffic to the new version, monitors errors and latency, and then gradually increases the ratio. This helps detect issues with a smaller blast radius.

All of these strategies rely on the ability to spin up new instances from an identified image and retire old instances. They must coordinate with data migrations, API compatibility, monitoring, and rollback procedures.

## 5. Rollback and traceability

When a new release introduces errors, a rollback can redeploy the previous image if it remains available in the registry and is compatible with the current data state. This is a major benefit of keeping images immutable: the operations team knows the exact contents of the prior release.

Rolling back an image does not automatically undo changes in databases or external services. For example, the new version may have modified the database schema. Thus, migrations should be designed to stay backward-compatible during transitions; for irreversible changes, a separate data recovery plan is required.

To trace a deployment, record at least:

- Service name, environment, and deployment timestamp.
- Release tag and actual running image digest.
- Corresponding source code version or commit.
- Applied deployment configuration, with secrets masked or securely referenced.
- Test results, vulnerability scan results, and build provenance if available.

This allows the team, when investigating, to link a running container directly back to the image, source code, and build pipeline that produced it.

## 6. Common misconceptions

**"The `latest` tag is always the newest and fixed version."** A tag is just a reference name that can be reassigned. Use explicit release tags and digests when exact content identification is required.

**"When a container is deleted, all data is lost."** The container's ephemeral writable layer is usually lost, but volumes and external storage services have their own lifecycles. Whether data persists or is lost depends on where the application writes data and what delete actions are executed.

**"Immutable images mean updates are impossible."** Released images should not be modified in place. To update, build and release a new image.

**"You can edit a container directly for hotfixes."** Manual changes inside a container are hard to reproduce, hard to test, and usually vanish when the container is recreated. Put changes into the build source or deployment configuration and create a new container.

**"Replacing containers alone guarantees zero-downtime deployment."** That also depends on readiness, graceful shutdown handling, capacity, load balancers, data compatibility, and how the application manages state.

**"Containers have no state."** Containers have process state and a writable layer at runtime. The goal of replaceable design is to externalize critical state so replacing a container does not lose business data.

## 7. Hands-on workflow and operational criteria

For any service, the following practical workflow can be applied:

1. Write a Dockerfile to package the built artifact; choose a suitable base image, pin dependency versions, and run the application as an unprivileged user.
2. Build the image with a clear release tag, inspect metadata, and record the digest after pushing to the registry.
3. Run the container with externalized environment config, resource limits, networking settings, and mounted volumes for data that must persist.
4. Verify logs, health, readiness, and connectivity to dependent services.
5. Build the next version's image, create a new container, verify behavior, and shift traffic.
6. Stop and remove the old container; confirm persistent data remains intact and accessible by the new application.
7. Test redeploying the previous version's digest in a test environment to validate rollback capability.

A well-organized deployment typically meets the following criteria:

- Images are clearly versioned, digests are recorded, and images are not altered after release.
- The exact same image is used across environments; environment differences are passed via runtime configuration.
- Containers do not store unique business data in the ephemeral writable layer.
- Persistent data has clear backup, recovery, and access policies.
- Processes run with least privilege; filesystems are set read-only if supported by the application; CPU and memory have appropriate limits.
- Health checks, readiness probes, logs, and monitoring are in place to evaluate the new release before retiring the old one.
- Running images can be identified and a previous version can be redeployed when needed.

Image immutability produces a clear, traceable release unit. Container replaceability enables that release unit to be deployed flexibly on a runtime with appropriate configuration, networking, storage, and resource limits. Combining these two principles with persistent data management and application health checks makes updating and recovering services more consistent, predictable, and easy to automate.
