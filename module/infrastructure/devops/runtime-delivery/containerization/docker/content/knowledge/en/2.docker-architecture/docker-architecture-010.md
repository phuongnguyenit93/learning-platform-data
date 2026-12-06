# Docker Objects: Image, Container, Network, Volume, and Build Cache

## 1. Objectives and Context

When using Docker, learners typically begin with commands such as `docker build`, `docker run`, and `docker compose up`. Behind these commands sit objects with distinct lifecycles. One object describes **the software to run** (image), one represents **an actual execution instance** (container), others manage **connectivity** (network) or **persistent data** (volume), and intermediate data helps **accelerate image builds** (build cache).

In module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, distinguishing these five object types is the foundation for understanding Docker Engine, Dockerfiles, BuildKit, and Compose; it also supports build optimization, resource control, supply chain security, and deployment troubleshooting.

After this lesson, you will be able to:

- Describe the roles, relationships, and lifecycles of **images, containers, networks, volumes, and build cache**.
- Explain the differences among **image layers**, the **container writable layer**, **volumes**, and **build cache**.
- Use Docker commands to create, list, inspect, and clean up each object type within the right scope.
- Predict which data remains after stopping or removing a container, removing an image, or pruning build cache.
- Identify connectivity, data, and disk-space issues caused by confusing these objects.

## 2. Overall Relationship Model

```mermaid
flowchart LR
    DF["Dockerfile + source code"] --> B["Builder / BuildKit"]
    B -->|"build output"| I[("Image")]
    B <--> BC[("Build cache")]
    REG[("Container registry")] <-->|"pull / push"| I
    I -->|"create / run"| C["Container"]
    C -->|"ephemeral writable layer"| RW[("Writable layer")]
    C -->|"endpoint connection"| N[("Network")]
    C -->|"mount"| V[("Volume")]
    C -->|"executes process"| PROC["Application process"]
```

The diagram depicts logical relationships; storage and builder implementations may vary across Docker versions or configurations.

1. **Dockerfile, source code, and build context** serve as inputs to the builder. BuildKit can reuse prior work stored in the **build cache**.
2. An **Image** is the output used as a template to create **containers**. Images can also be pulled from or pushed to a **registry**.
3. A **Container** is a Docker Engine entity created from an image, with its own configuration and state. When running, it contains one or more processes.
4. A container can attach to one or more **networks**, and mount one or more **volumes** for data storage.
5. **Build cache** serves the build process. It is not a place to store business data of running applications.

Objects exist within the scope of the **target Docker Engine** the CLI connects to. The exact same `docker image ls` command can produce different output if an operator switches the Docker context to another daemon. Cache also depends on the selected builder, particularly when using Buildx with multiple builders.

### Quick Comparison Table

| Object | What Is It For? | Lifecycle Characteristics | Inspection Commands |
| --- | --- | --- | --- |
| **Image** | Packages filesystem, metadata, and startup config of an application | Can instantiate many containers; content is identified by digest while tags can be reassigned | `docker image ls`, `docker image inspect` |
| **Container** | Manages a specific run of an image and its state | Can be created, running, or exited; deleting a container removes its private writable layer | `docker ps -a`, `docker inspect`, `docker logs` |
| **Network** | Connects containers to each other or external networks per driver/config | Exists independently at Engine level; containers can connect/disconnect | `docker network ls`, `docker network inspect` |
| **Volume** | Stores data outside the container writable layer | Named volumes normally persist after container removal | `docker volume ls`, `docker volume inspect` |
| **Build cache** | Reuses image build work to speed up future builds | Can be garbage-collected, pruned, or invalidated when inputs/build config change | `docker system df`, `docker buildx du` (if Buildx is available) |

## 3. Image: Application Packaging Template

An **Image** is a collection of content and metadata used to create containers. An image is typically represented as filesystem layers plus configuration such as default startup command, environment variables, working directory, and other metadata. An image is not a running process.

Example:

```bash
docker image pull nginx:alpine
docker image ls
docker image inspect nginx:alpine
```

`docker image pull` fetches the image into the currently selected Engine's store; `docker image ls` lists images known to that Engine; `docker image inspect` displays detailed metadata. When using a remote Engine, images are stored on the **target daemon**, not automatically on the terminal's local machine.

### 3.1 Tags and Digests Differ

- **Name and tag**, such as `nginx:alpine`, provide a human-readable reference. A tag can be updated to point to different image content over time.
- **Digest**, typically formatted as `sha256:...`, identifies content by cryptographic hash. Referencing `repository@sha256:...` pins exact content, supporting reproducible deployments and supply chain control.
- Multi-architecture images can use a **manifest list/image index**; from one index tag or digest, Docker selects the platform-matching variant. Thus, when comparing digests, note whether you are referring to the index or a platform-specific manifest.

Do not treat the `latest` tag as proof that an image is chronologically newest or tested. In production, manage explicit versions and consider pinning digests after verifying image provenance.

### 3.2 Image Layers Are Not Container Write Data

An image's content layers are **immutable by digest**. When multiple containers launch from the same image, the Engine can reuse shared image data; each container gets its own state and writable layer. Modifying a file inside a running container does not mutate the base image.

For instance, two containers sharing `nginx:alpine` still have separate processes, state, and writable layers. Deleting one container leaves the image intact to launch further containers.

### 3.3 How Are Images Built and Distributed?

```text
Source code + Dockerfile
       |
       v
Docker build / BuildKit ----> image in configured builder or image store
                                      |
                              push to registry
                                      |
                              pull to another Engine
                                      |
                              create new container
```

In deployment workflows, **building an image** differs from **running a container from an image**. The image must be delivered to where it runs appropriately, such as pushing to a registry and pulling onto the deployment Engine. Do not assume output from a separate builder automatically appears in the target Engine's local image store.

## 4. Container: Stateful Instance of an Image

A **Container** is an object instantiated from an image, combining runtime configuration, a filesystem with a writable layer, and execution state metadata. When running, the application inside executes as processes isolated and resource-managed by OS and runtime mechanisms.

```bash
docker run -d --name web-demo nginx:alpine
docker ps
docker ps -a
docker inspect web-demo
docker logs web-demo
```

- `docker run` is a convenient operation combining **create** and **start**.
- `docker ps` by default shows only running containers; `docker ps -a` includes stopped containers as well.
- `docker inspect` provides state, mount config, network settings, and the referenced image.
- `docker logs` queries output collected by Docker per the logging driver/config; not every app logs completely to stdout/stderr.

Lifecycle operations:

```bash
docker stop web-demo
docker start web-demo
docker rm -f web-demo
```

`stop` requests a graceful process shutdown and forces termination if a timeout expires; `start` relaunches the existing container using its remaining config and writable layer; `rm -f` force-stops and **deletes the container object**. After `rm`, the container's writable layer is gone; images and named volumes are not deleted merely because a container was deleted.

### 4.1 Difference Between the Container Writable Layer and a Volume

Suppose an app writes `/tmp/result.txt` inside a container with no volume mounted. That data lives in the container's writable layer. When **stopping** and **starting the same container again**, the file normally persists. When removing the container and creating a new one from the image, that file does not automatically transfer to the new container.

Conversely, if the app writes to a path backed by a **named volume**, data lives outside the container's writable layer and can be attached to another container. Therefore, choosing the right data storage location matters more than simply configuring restart policies.

> **A container is not synonymous with a virtual machine.** Containers share the Linux host environment's kernel; they rely on images, namespaces, cgroups, and filesystem/network mechanisms to organize processes. Docker Desktop can run Docker Linux containers inside a Desktop-managed Linux environment.

## 5. Network: Connecting Containers and Services

A **Docker network** is an object representing a network connectivity domain containers can join. When a container attaches to a network, the Engine configures corresponding endpoints and network rules according to the driver.

Common types:

| Network Type | Key Characteristics | Example Use Case |
| --- | --- | --- |
| **User-defined bridge** | User-created bridge network on one Engine; containers on the same network can usually resolve container names via embedded DNS | Multiple services on one host, e.g., web and API |
| **Default bridge** | Default bridge when no network is specified on supported setups | Simple experiments; less convenient than user-defined bridge for service discovery by name |
| **Host** | Container uses the host's network namespace on supported setups; skips bridge-style port publishing | Apps needing host networking with evaluated isolation trade-offs |
| **None** | Configures no external network connectivity for the container | Running tasks requiring restricted network access |
| **Overlay** | Creates cross-host connectivity in appropriately orchestrated/configured setups, e.g., Docker Swarm | Services distributed across multiple nodes |

Creating a network and attaching containers:

```bash
docker network create app-net
docker network ls
docker network inspect app-net
```

When running containers with `--network app-net`, containers on the same user-defined bridge can communicate by name subject to network and policy settings. For instance, an app container can call `http://api:8080` if a container named or aliased `api` serves port 8080 on that network.

### 5.1 Container Port vs. Published Port

These are two different perspectives:

- **Container internal port** is where the application process listens inside the container.
- **Published port** maps an address/port on the **Engine host** to the container, such as `-p 127.0.0.1:8080:80`.

A service can be called directly by another container on the same network over its internal port without publishing to the host. When the CLI controls a remote Engine, published ports belong to the Engine's host, not automatically to `localhost` on the laptop running the CLI.

Creating a network **does not** mean containers can communicate unconditionally: account for which interface the app binds to, firewalls, network driver config, and security policies.

## 6. Volume: Data Living Outside the Container Writable Layer

A **Docker volume** is a Docker-managed storage object used to keep data separate from the container's writable layer. Volumes are especially suited for data that must survive container recreation, such as uploaded files or long-lived application data. For databases, volumes only solve where data resides; you still need backup/restore and consistency strategies.

Creating a **named volume** explicitly:

```bash
docker volume create app-data
docker volume ls
docker volume inspect app-data
```

Mounting a volume into a container with `--mount`:

```bash
docker run --rm \
  --mount type=volume,source=app-data,target=/data \
  alpine:3.21 sh -c 'echo persisted > /data/example.txt'
```

The example uses Unix shell backslash line continuations; in PowerShell, write the command on **one line** (or use PowerShell's line continuation syntax). The `--rm` container is deleted upon exit, yet named volume `app-data` remains.

Reading the data from a new container:

```bash
docker run --rm --mount type=volume,source=app-data,target=/data,readonly alpine:3.21 cat /data/example.txt
```

Expected output: `persisted`.

### 6.1 Volume, Bind Mount, tmpfs, and Container Writable Layer

| Mechanism | Where Data Lives | Survives Container Deletion? | Common Use Case |
| --- | --- | --- | --- |
| **Container writable layer** | Inside container's writable layer managed by storage driver | **No** | Ephemeral data tied to that exact container |
| **Named volume** | Location managed by Docker volume driver/Engine | **Normally yes**, until explicitly deleted or cleaned by lifecycle policy | Application data, container replacement |
| **Anonymous volume** | Created by Docker with an auto-generated name/ID | Can survive `docker rm`; with `docker run --rm`, attached anonymous volumes are normally auto-removed | Separating mounts from writable layer without explicit naming |
| **Bind mount** | Real path on the **host running the Engine** | Host files can persist | Development, config files, host directory integration |
| **tmpfs mount** | Memory of the supporting host environment | Does not retain data across mount/container lifecycle | Temporary data, avoiding writes to disk |

**Three pitfalls that easily cause data loss:**

1. `docker volume rm` deletes a volume when no longer used by containers; once deleted, data inside that volume is gone. Never treat a volume as a backup.
2. Mounting at a container path masks existing image contents at that path while active. With a **new, empty volume**, Docker typically copies pre-existing content from the image's target directory into the volume on first mount unless configured not to. Do not mistake that initial population for ongoing two-way sync.
3. **Bind mounts** depend on paths and permissions on the **host running the daemon**. With a remote daemon, a path on your laptop does not automatically map to the target server.

### 6.2 Volumes Do Not Replace Backups

Allowing containers to be replaced while keeping data in a volume helps operations, yet does not protect against accidental deletion, application bugs, ransomware, or disk failure. Critical data requires backup schedules, access control policies, restore drills, and storage architecture matching requirements.

## 7. Build Cache: Reusing Image Build Work

**Build cache** is data enabling a builder to skip or speed up build steps whose prior outputs remain valid. With BuildKit, cache can attach to many types of operations and inputs, not merely the final image's layer list.

Distinguish three concepts:

- **Image layer**: content referenced by a built image, used to assemble a container's filesystem.
- **Build cache**: data and metadata retained by a builder to reuse build steps; may include intermediate results not present in the final image.
- **BuildKit cache mount**: a cache area for build tools, such as package manager download directories; shared/reused per BuildKit configuration and should be treated as disposable at any time.

Illustrative Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim
WORKDIR /app

# Changing app source does not necessarily invalidate dependency installation.
COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

COPY . .
CMD ["python", "app.py"]
```

This is a structural Dockerfile example; building requires matching `requirements.txt` and `app.py` files. When only `app.py` changes, `COPY requirements.txt` and library installation **can** be reused if inputs, environment, and relevant cache keys remain unchanged. A cached step does not prove dependencies were recently checked for security updates.

### 7.1 Cache Hit, Cache Miss, and Cache Invalidation

BuildKit decides cache reuse based on the operation and relevant inputs. A change in the Dockerfile, `COPY`ed files, build arguments, or cache state can force that step and dependent steps to re-run. Do not assume Docker simply checks file timestamps the way traditional build tools do.

Example:

```text
COPY requirements.txt  ---> changing requirements.txt ---> may invalidate dependency install cache
RUN pip install ...     ---> cache miss here             ---> rebuilds dependent steps
COPY . .                ---> only editing app.py        ---> usually only affects subsequent steps
```

Ordering a Dockerfile with **least-frequently changing steps first and frequently changing steps last** reduces build times. Combine with `.dockerignore` to exclude unnecessary files from the build context.

### 7.2 Which Builder Owns the Cache?

Buildx can manage multiple builders running under `docker`, `docker-container`, or other drivers. Cache can reside within the selected builder or be exported/imported from external backends. Therefore:

- `docker image ls` is not a complete inventory of build cache.
- `docker system df` gives a high-level view of Engine disk consumption, which can include build cache.
- `docker buildx ls` lists builders; `docker buildx du` (when supported by Buildx and the builder) shows cache disk usage for the active builder.
- `docker builder prune` or `docker buildx prune` cleans cache per command/builder scope; clearing cache can slow down the next build, and must not be confused with deleting images or volumes.

Cache speeds up builds and is not a required runtime data store for applications. Because cache can be garbage-collected, **never store secrets, business state, or irreproducible data in the build cache**. In BuildKit, build-time secrets should be supplied via proper secret/SSH mounts rather than Dockerfile `ARG` or `ENV`.

## 8. Inspecting, Managing, and Cleaning Up the Right Objects

These commands are primarily read-only inspection tools:

```bash
docker image ls
docker ps -a
docker network ls
docker volume ls
docker system df -v
docker buildx ls
```

If Buildx is installed with a supporting builder, view cache using `docker buildx du`. Output and disk scopes depend on the environment; not all host disk usage appears as Docker objects.

| Action | Important Consequence |
| --- | --- |
| `docker container rm <name>` | Deletes a stopped container and its writable layer; does not auto-delete named volumes or used images |
| `docker image rm <image>` | Removes tag/image reference if eligible; may only untag if content is still referenced elsewhere |
| `docker network rm <network>` | Deletes a user-created network if no endpoints/containers remain attached |
| `docker volume rm <volume>` | Deletes an unused volume and **all data inside that volume** |
| `docker builder prune` | Clears unneeded build cache per builder/command criteria; subsequent builds may take longer |
| `docker system prune` | Cleans multiple unused resource types per Docker rules; carefully review the list and flags before confirming |

Note that `docker image rm` does not necessarily free underlying bytes immediately if other objects still reference that content. Likewise, do not equate `docker system df` with a full host filesystem disk analyzer.

**Cleanup principle:** verify the right Engine/context → list objects → check references → run the delete command for the **exact object type and name**. Avoid broad prune commands merely to fix a single container issue. Especially with volumes, verify whether data is still needed or backed up before deleting.

## 9. Hands-On Exercise: Tracing All Five Object Types

The goal is to observe a web app using an image, container, network, and named volume; then inspect build cache separately. The experiment prefixes object names with `arch010-` to minimize confusion. Run on a test Docker Engine with registry access and port 8080 free.

### Step 1 — Check Engine and Create Network and Volume

```bash
docker context show
docker version
docker network create arch010-net
docker volume create arch010-data
```

If either object already exists, Docker may report a name collision; check with `docker network ls` and `docker volume ls` before re-running. Both objects are managed on the target Engine.

### Step 2 — Write Data to the Volume Using a Short-Lived Container

```bash
docker run --rm --mount type=volume,src=arch010-data,dst=/site alpine:3.21 sh -c 'echo Docker objects demo > /site/index.html'
```

Docker pulls `alpine:3.21` if needed, creates a temporary container, writes `index.html` into the named volume, and deletes the container due to `--rm`. The volume contents persist.

### Step 3 — Run Nginx and Mount the Volume Read-Only

```bash
docker run -d --name arch010-web --network arch010-net --mount type=volume,src=arch010-data,dst=/usr/share/nginx/html,readonly -p 127.0.0.1:8080:80 nginx:alpine
```

This creates container `arch010-web` from the Nginx image, attaches it to `arch010-net`, mounts `arch010-data` at the document root as **readonly**, and maps the host port to Nginx. The mounted path masks the image's pre-existing content there while mounted.

### Step 4 — Inspect Relationships with Inspect Commands

```bash
docker ps
docker image ls
docker network inspect arch010-net
docker volume inspect arch010-data
docker inspect arch010-web
docker system df
```

In `docker inspect arch010-web`, look for `Image`, `Mounts`, and `NetworkSettings`. `Image` identifies the image used; `Mounts` shows the volume and target path; `NetworkSettings` displays network endpoints. `docker system df` summarizes data categories, including build cache when the Engine holds relevant data.

Verify Nginx by container name from another container on the same network:

```bash
docker run --rm --network arch010-net alpine:3.21 wget -qO- http://arch010-web
```

If successful, the response includes `Docker objects demo`. This demonstrates accessing a service by **container name on a user-defined bridge** without publishing ports between the two containers. With a local Engine supporting port mapping, opening `http://localhost:8080` from the host also works. With a remote Engine, `localhost` on the CLI machine is not automatically the container's host.

### Step 5 — Remove Container, Verify Volume Still Holds Data

```bash
docker rm -f arch010-web
docker run --rm --mount type=volume,src=arch010-data,dst=/site,readonly alpine:3.21 cat /site/index.html
```

Expected output remains `Docker objects demo`. The Nginx container has been deleted, yet data in the **named volume** remains readable via a new container. The image may remain in `docker image ls`; the network persists until removed separately.

### Step 6 — Distinguish Build Cache and Clean Up Lab Resources

```bash
docker buildx ls
docker buildx du
```

These two commands require Buildx; `docker buildx du` is useful only when the builder supports it and holds cache. Because this experiment only **pulled and ran** images without `docker build`, new build cache tied to these containers need not appear. To see build cache clearly, test a minimal Dockerfile in a separate folder, build twice, and compare results before changing an instruction or input file.

If you are only doing this lab and have confirmed the data is no longer needed, clean up the two objects created by the experiment:

```bash
docker network rm arch010-net
docker volume rm arch010-data
```

**Note:** `docker volume rm arch010-data` permanently deletes `index.html` inside the volume. Do not run it if you used this volume for data you want to keep. Pulled images are not removed by these two commands.

## 10. Operational Scenarios and Common Mistakes

| Symptom | Possible Confusion | How to Find the Root Cause |
| --- | --- | --- |
| `docker ps` does not show container after program exits | Assuming the container was deleted | Run `docker ps -a`; check `State`, `ExitCode`, `docker logs`, and `--rm` flag |
| Edited a file in a container, recreated it, and changes vanished | Confusing writable layer with image or volume | Check `Mounts` in `docker inspect ...`; determine if file was in writable layer or mount |
| Removed container yet volume disk usage did not shrink | Assuming volume lifecycle depends on container | Run `docker volume ls` and `docker system df -v`; check if data is still needed before removing volume |
| Container cannot call API by service name | Assuming all containers resolve each other automatically | Check both containers share a user-defined network, alias, internal port, and app listening address |
| Opened `localhost:8080` on laptop yet app does not load | CLI is controlling a remote Engine | Check `docker context show`, network/ports on daemon host, and firewall/routing |
| Rebuilds take too long despite minor source changes | Cache invalidated or pruned; Dockerfile input ordering suboptimal | Inspect `COPY` steps, build args, builder, `.dockerignore`, and build logs |
| Disk full yet deleting containers barely frees space | Data remains in images, volumes, or build cache | Run `docker system df -v`, analyze large objects, and pick targeted cleanup policies |
| Updated image in registry yet running container still uses old version | Confusing tag with existing process/container | Check image digest, pulls, deployment policy, and container recreation process |

### Questions to Ask Before Taking Action

1. **Which Docker Engine** is the CLI pointing to? Could I be targeting dev, staging, or production by mistake?
2. Am I operating on an **image, container, network, volume, or cache**?
3. Is this object currently **referenced by other objects**?
4. Does the data I need to keep reside in the **writable layer, a volume, a bind mount, or an external system**?
5. Will the command change **process state, connectivity, data, cache**, or multiple things at once?

## 11. Implications for Optimization, Security, and Deployment

Distinguishing objects is more than naming conventions:

- **Build optimization:** place least-frequently changing steps earlier in Dockerfiles, use BuildKit cache deliberately, and avoid invalidating cache with overly broad build contexts. Cache speeds up CI yet consumes disk space, requiring cleanup policies.
- **Reproducible deployments:** use trusted images, manage tags/digests, publish via registries, and ensure builders deliver images where deployments actually pull from.
- **Persistent storage:** use volumes or external storage for data that must outlive container replacement; backup and restore remain separate responsibilities.
- **Network segmentation:** pick appropriate networks, restrict published ports, and control inter-service access. Do not publish ports to the host just so containers on the same network can call each other.
- **Runtime security:** limit container privileges, use read-only mounts where suitable, and avoid mounting the Docker socket carelessly into containers since it can grant control over the Engine.
- **Supply chain security:** verify image sources, dependencies, build pipelines, and secrets. Never embed credentials in image layers, build arguments, command history, or shared caches; use proper BuildKit secret/SSH mounts.
- **Resource control:** cap CPU, memory, and disk usage using supported mechanisms; volumes and build cache still consume disk even when apps are stopped.

## 12. Self-Check Questions

1. **How many containers can one image create?** Multiple containers can be created from the same image; each gets its own lifecycle, state, and writable layer.
2. **Does stopping a container delete files written to its writable layer?** Normally no; stop/start on the same container keeps the writable layer. Deleting and recreating the container does not keep the old writable layer.
3. **Does deleting a container delete a named volume?** No, unless a separate volume lifecycle action runs. Named volumes persist until explicitly deleted or cleaned by appropriate management procedures.
4. **Why can two containers on the same network call each other without `-p`?** Because they have direct connectivity over the network and can use names/aliases in user-defined networks; `-p` is for publishing ports to the host.
5. **Is build cache a place to store user state?** No. It is data to accelerate builds and can be pruned. Business data requires storage mechanisms with proper lifecycles and backups.
6. **Does clearing build cache make running images and containers disappear?** Normal cache pruning collects build cache data, not containers. Still, read command scope carefully and check the active builder before running.
7. **Do `docker image ls` and `docker buildx du` answer the same question?** No. One lists images in the Engine, while the other inspects cache disk usage for supporting builders.

**Remember:** **images** provide the template for creating containers; **containers** manage execution instances; **networks** provide connectivity; **volumes** keep data independent of the container writable layer; and **build cache** speeds up image creation. When errors occur or you need to reclaim resources, identify the right object and its lifecycle before modifying or deleting anything.
