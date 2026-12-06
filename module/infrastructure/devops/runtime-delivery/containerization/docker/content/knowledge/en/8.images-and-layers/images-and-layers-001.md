# Immutable Images vs. Container Writable Layers

You create two containers from the same Docker image. In the first container, you edit a configuration file and create a new file. When you open the second container, those changes do not appear. Then, you stop and restart the first container: the changes are still there. However, if you remove the first container and create another container from the old image, those changes disappear.

This is the core behavior of Docker: **an image's content layers are immutable**, whereas each regular container has its own **writable container layer** sitting on top of the image layers. Docker presents them as a unified filesystem to processes inside the container. Distinguishing between these layers explains how Docker saves disk space, reuses images, builds with Dockerfile/BuildKit, and preserves data with volumes when deploying applications.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **image**, **image layer**, **container**, **writable layer**, and **volume** by function and lifecycle.
- Describe how a union filesystem displays files from read-only layers and the writable layer, as well as the *copy-on-write* principle.
- Explain why modifying or deleting files inside a container does not alter the underlying image and does not directly affect other containers.
- Predict which data is preserved after `docker stop`, `docker start`, `docker restart`, `docker rm`, and recreating containers with Compose.
- Verify changes using `docker diff`, `docker image history`, `docker inspect`, and simple experimental commands.
- Choose a writable layer, named volume, or bind mount for the right purpose; recognize impacts on performance, image size, and security.

## 1. Docker Images Contain Immutable Content Layers

An **image** is the artifact used to create containers. In addition to configuration such as the startup command, default environment variables, and working directory, an image typically references multiple **filesystem layers** containing changes created during the build process.

Example:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
COPY app.sh /usr/local/bin/app.sh
CMD ["/bin/sh", "/usr/local/bin/app.sh"]
```

Conceptual interpretation:

1. `FROM` selects the filesystem layers of the Alpine base image.
2. `RUN apk add ...` creates filesystem changes containing the installed package.
3. `COPY app.sh ...` adds application content.
4. `CMD` records default command metadata; **not every Dockerfile instruction creates a new filesystem layer**.

Once an image has been built, **the image's content layers are not modified in place** by running containers. A new build can reuse layers whose content has not changed and create new layers for changed parts. The new image can share many layers with the previous image.

The structure can be visualized as follows:

```text
                 Image: app:1.0
       +-----------------------------+
       | Layer C: /usr/local/bin/app |
       +-----------------------------+
       | Layer B: libraries / packages |
       +-----------------------------+
       | Layer A: Alpine base image  |
       +-----------------------------+
           Read-only image layers
```

Each layer represents a set of filesystem changes, not necessarily a full copy of the entire underlying filesystem. Layers are identified and verified by content in the image distribution format. Docker can share layer data across multiple images/containers using the same content rather than duplicating the entire image for each run.

### Understanding "Immutable" Accurately

- The content of **a specific layer** is determined by its data; creating a container does not modify that layer.
- An **image identified by digest** represents the corresponding artifact content. Digests can be used to deploy the exact released artifact.
- A **tag** such as `app:latest` or `app:1.0` is only a reference name and **can be reassigned** to another image. A tag change does not mean old layers were edited in place.
- An image's default configuration can be overridden with container runtime parameters without changing the image.

Therefore, the statement "images are immutable" refers to **the built image/layer content**, not that a tag name always points to that exact same content forever.

## 2. Each Container Has Its Own Writable Layer on Top of the Image

When creating a Linux container from an image, Docker uses an appropriate storage system to present the read-only image layers together with a separate writable layer as a **unified filesystem view**. The application process sees a root directory `/` from which it can read files from the image and, by default, create/modify/delete files in permitted locations.

```mermaid
flowchart TB
    I["Immutable image: layers A → B → C"]
    I --> X["Container X"]
    I --> Y["Container Y"]
    X --> WX["Writable layer X"]
    Y --> WY["Writable layer Y"]
    WX --> VX["Filesystem seen by process X"]
    WY --> VY["Filesystem seen by process Y"]
```

Two containers **read the same** underlying image layers but have separate writable areas:

| Operation | Container X | Container Y | Original Image |
| --- | --- | --- | --- |
| Read an existing file from the image | Sees original content if not overwritten | Sees original content if not overwritten | Unchanged |
| Create `/tmp/x.txt` | New file appears in writable layer X | Does not appear automatically | Unchanged |
| Modify existing `/etc/example.conf` | X sees the modified version | Y still sees the original version | Unchanged |
| Delete an existing file from the image | X no longer sees the file | Y still sees the file | File remains in the image |
| Remove container X | Writable layer X is removed with the container | Does not affect Y | Unchanged |

**Key point:** the "writable layer" belongs to **a specific container**, not a new layer automatically appended to the base image. A container can create many modified files in its writable layer, yet the image it launched from remains unchanged.

### Is a Process Allowed to Write Everywhere?

No. A regular container's root filesystem is combined with a writable layer, but Unix permissions, the running user account, filesystem attributes, read-only mounts, and security policies still determine whether an operation succeeds.

For example, `USER 10001` in a Dockerfile does not automatically have permission to modify `/etc` or root-owned directories. The fact that a container has a writable layer **does not mean** every path is writable for every user.

## 3. Copy-on-Write: Writing Only What Needs to Change

In many Linux environments using storage mechanisms based on **OverlayFS/overlay2**, image layers are read-only *lower layers*, and the container's writable part is the *upper layer*. The system exposes a *merged view* to processes inside the container.

```text
             Process inside container
                       |
                       v
           +-------------------------+
           | Merged filesystem /     |  <- Unified view
           +-------------------------+
           | Upper: writable layer   |  <- Container-specific changes
           +-------------------------+
           | Lower C: app files      |
           | Lower B: dependencies   |  <- Read-only image layers
           | Lower A: base image     |
           +-------------------------+
```

When reading an unmodified file, the system can retrieve its content directly from the lower layers. When a file that only resides in a lower layer needs to be modified, the system can **copy-up** that file into the upper layer before applying the changes. Afterward, the container sees the version in the upper layer; other containers continue using the image's version.

This mechanism is commonly called **copy-on-write (CoW)**: sharing existing content until a write occurs, then storing differences in a writable location.

### Creating a New File

The application runs:

```bash
echo "request completed" > /var/tmp/result.txt
```

The new file is stored in the container's writable layer (unless the path belongs to another mount). The image and other containers sharing the image do not have this new file.

### Modifying a File Already in the Image

Suppose the image contains `/app/config.txt` with content `mode=default`. The container runs:

```bash
printf 'mode=debug\n' > /app/config.txt
```

If the file belongs to a lower layer, the modification may trigger a copy-up to the writable layer; the new version obscures the old version in the container's view. The image still contains the `mode=default` version.

Depending on the storage driver, the operation's cost may exceed the actual bytes modified: **the first copy-up may copy the entire file**. Therefore, databases that rewrite large files should generally not place data on the writable layer if consistent performance and durability are required.

### Deleting a File Already in the Image

Suppose `/app/old.txt` exists underneath. The container runs:

```bash
rm /app/old.txt
```

With OverlayFS, the operation may be represented by a *whiteout* in the upper layer to **hide** the file in the lower layer. The file disappears from the container's view, but **the bytes belonging to the old image layer are not reclaimed**.

This is why a Dockerfile with steps such as:

```dockerfile
RUN curl -o /tmp/big-package.tar.gz https://example.invalid/big-package.tar.gz
RUN rm /tmp/big-package.tar.gz
```

can still produce a large image: the file is added in an earlier layer and then hidden in a later layer. These two lines are for illustration only; the URL is not a downloadable endpoint. When actually building images, download/process/remove temporary files within **the same `RUN` step** (when appropriate) or use multi-stage builds to copy only the necessary result into the final image.

> **Scope of the model:** the lower/upper/whiteout concepts above describe how OverlayFS commonly works on Linux. Docker also has other storage drivers and snapshotters; internal paths and execution mechanics may vary. The principle learners need to grasp is that **image layers are shareable, and runtime changes belong to the container or its data mounts**.

## 4. Data Lifecycle: Stopping, Restarting, Removing, and Recreating

There is an important difference between **restarting an existing container** and **removing and creating a new container from an image**.

| Action | Container's Writable Layer | Original Image |
| --- | --- | --- |
| `docker stop demo` | Still remains, because the container has not been removed | Unchanged |
| `docker start demo` | Reused; written files may still remain | Unchanged |
| `docker restart demo` | Stops and restarts **the same container**; writable layer is preserved | Unchanged |
| `docker rm demo` | Discarded along with the container | Unchanged |
| `docker run --rm ...` | Automatically removed when the container exits | Unchanged |
| `docker run IMAGE` again | The new container receives a new writable layer | Still the same image if the reference has not changed |
| `docker compose up --force-recreate` | Replaces the container with a new one; the old writable layer is gone | The image does not necessarily change |
| `docker compose down` | Removes project containers; their writable layers are lost | The image still exists |

Docker can retain a stopped container along with data in its writable layer. However, **this is not a durable storage mechanism that can be relied upon for production**: a recreate operation, container removal, or instance replacement in infrastructure can lose that data.

This explains the question: "I wrote data to `/app/data` during testing, why did it disappear on deploy?" If `/app/data` only lived on the old container's writable layer, creating a new container from the image does not automatically carry over the written data.

## 5. Hands-On: Two Containers Sharing an Image with Different Written Data

This section uses Linux containers and standard Docker commands. You need a working Docker Engine or Docker Desktop able to pull `alpine:3.21` on first use. Example commands use Bash/WSL syntax; in PowerShell you can enter single-line commands.

### Step 1. Create an Image with a Default File

Create a lab directory and a `Dockerfile`:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /work && printf 'mode=default\n' > /work/config.txt
CMD ["sleep", "3600"]
```

Build the image:

```bash
docker build -t layer-lab:1.0 .
docker image history layer-lab:1.0
```

`docker image history` displays build history entries along with estimated sizes, useful for seeing which lines created content. Note that history is not a per-file listing of the image, and some entries may be metadata-only.

### Step 2. Create Two Containers from the Same Image

```bash
docker run -d --name layer-a layer-lab:1.0
docker run -d --name layer-b layer-lab:1.0

docker exec layer-a cat /work/config.txt
docker exec layer-b cat /work/config.txt
```

Initially both containers print:

```text
mode=default
```

They use the same image layers, but Docker has created two separate writable layers.

### Step 3. Modify a File and Create a New File in One Container

```bash
docker exec layer-a sh -c \
  "printf 'mode=custom-a\n' > /work/config.txt; printf 'only-a\n' > /work/extra.txt"

docker exec layer-a cat /work/config.txt
docker exec layer-a cat /work/extra.txt
docker exec layer-b cat /work/config.txt
```

Expected results:

- `layer-a` reads `mode=custom-a` and also has `/work/extra.txt`.
- `layer-b` still reads `mode=default` and does not have `/work/extra.txt`.
- Image `layer-lab:1.0` still contains `mode=default`.

Read directly from a new container to verify:

```bash
docker run --rm layer-lab:1.0 cat /work/config.txt
```

The command still returns `mode=default`. This is direct proof that runtime changes do not modify the image.

### Step 4. Inspect Filesystem Differences with `docker diff`

```bash
docker diff layer-a
docker diff layer-b
```

`docker diff` lists filesystem paths that have been **A** (added), **C** (changed), or **D** (deleted) relative to the container's original filesystem, depending on storage driver capabilities. For `layer-a`, you may see lines like:

```text
C /work
C /work/config.txt
A /work/extra.txt
```

Actual output may differ in order or detail. If `layer-b` has no changes in its writable layer yet, the output may be empty.

`docker diff` **does not replace** tools for inspecting volumes and bind mounts; changes inside mounted areas may belong to a data source outside the writable layer and are not represented as container layer changes.

### Step 5. Stop/Start Preserves the Writable Layer

```bash
docker stop layer-a
docker start layer-a
docker exec layer-a cat /work/config.txt
```

The result is still `mode=custom-a`: you restarted **the same container**, so its writable layer still exists.

### Step 6. Remove Containers and Create a New One

After recording the results, clean up exactly the two lab containers:

```bash
docker rm -f layer-a layer-b
docker run --rm layer-lab:1.0 cat /work/config.txt
```

The new container prints `mode=default` again. The old writable layers of `layer-a` and `layer-b` were removed with the containers; the original image is unchanged.

If you want to observe that *deleting a file does not delete the file from the image*, you can run a separate test:

```bash
docker run -d --name layer-delete layer-lab:1.0
docker exec layer-delete rm /work/config.txt
docker diff layer-delete
docker rm -f layer-delete
docker run --rm layer-lab:1.0 cat /work/config.txt
```

`docker diff` may display `D /work/config.txt` for the container that deleted the file, yet the new container still sees the default content.

> **Lab boundary:** the commands above create, remove, and build images/containers in your current Docker environment. Only run them in a lab environment and use the exact names `layer-a`, `layer-b`, `layer-delete` to avoid affecting containers you need to keep.

## 6. Volumes and Bind Mounts: Data Outside the Container Writable Layer

The writable layer is suitable for temporary container state, such as files generated during processing that can be lost when the container is replaced. Data that must persist across deployments—such as databases, user files, or other stateful data—typically needs to be placed in **volumes or external storage**.

Common ways to store data:

| Storage Method | Where Does Data Live? | Persists After `docker rm`? | Appropriate Use Case |
| --- | --- | --- | --- |
| Writable layer | Storage of a specific container | **No** | Temporary files, runtime changes not needing persistence |
| Named volume | Data area managed by Docker, separate from the container | **Usually yes**, until the volume is removed | Database files, state that must survive recreation |
| Bind mount | A path on the machine running the daemon mounted into the container | **Yes**, data follows the host path | Source code during development, host-managed config/data files |
| tmpfs mount | Runtime memory, not stored on image layers | **No**, lost when unmounted/container stops | Sensitive temporary data or short-lived data |

With Docker Desktop, bind mount paths may be shared/forwarded from the host into the Linux VM. With a remote daemon, the bind mount path belongs to the machine **running the daemon**, not automatically to the laptop running the Docker CLI.

### An Independent Volume Experiment

Create a new volume, write data using the first container, and read it back from a second container:

```bash
docker volume create lab-persist

docker run --rm -v lab-persist:/persist alpine:3.21 \
  sh -c 'printf "saved-in-volume\n" > /persist/note.txt'

docker run --rm -v lab-persist:/persist alpine:3.21 \
  cat /persist/note.txt
```

Even though both containers used `--rm` and were both removed, the second read still sees `saved-in-volume` because the data lives in a **named volume**, not in the first container's writable layer.

Inspect the volume:

```bash
docker volume inspect lab-persist
```

Clean up the lab volume once you are sure you no longer need its contents:

```bash
docker volume rm lab-persist
```

Note that `docker rm` does not mean `docker volume rm`. Named volumes are usually managed separately; when working with Compose, `docker compose down -v` can remove volumes declared by the project and cause data loss. **Only use `-v` when you intentionally want to delete the corresponding data.**

### Mounts Can Obscure Existing Image Content

When mounting a bind mount at `/app/data`, the mounted filesystem becomes visible at that path; existing files in the image underneath may be **obscured** while the mount is present. For an empty named volume, Docker has a mechanism to copy existing content from the image path into the volume upon mount creation under default conditions; exact behavior depends on mount type and configuration.

Therefore, "the container cannot see files that are in the image" is sometimes a matter of **a mount obscuring the path**, rather than the image being altered or missing a layer.

## 7. Commands for Observing Images and Writable Layers

Docker provides tools at multiple levels of observation:

| Command | What Do You See? | Limitations |
| --- | --- | --- |
| `docker image ls` | Images referenced by repository/tag, image ID, and overall size | Does not show per-container private data |
| `docker image inspect IMAGE` | Image metadata, configuration, ID, and some layer info | Not a listing of all files |
| `docker image history IMAGE` | History of build instructions and estimated sizes | Does not always map one-to-one with filesystem layers |
| `docker container inspect CONTAINER` | Container metadata, base image, mounts, storage driver, and config | Internal paths vary by platform |
| `docker diff CONTAINER` | Paths added/changed/deleted in the container filesystem | Not a copy of file contents; does not track changes inside mounts as writable layer changes |
| `docker ps --size` | Writable layer size (`SIZE`) and virtual size if reported | Does not equal absolute physical disk usage |
| `docker system df -v` | Disk space Docker uses for images, containers, local volumes, and build cache | Data can be shared; simply summing numbers easily double-counts |

Observation example while `layer-a` still exists:

```bash
docker image inspect --format '{{.Id}}' layer-lab:1.0
docker inspect --format '{{.Image}}' layer-a
docker inspect --format '{{.GraphDriver.Name}}' layer-a
docker ps --size
docker system df -v
```

`.GraphDriver.Name` may show `overlay2` on a corresponding Linux host, while another system may use a different storage driver/snapshotter. Do not treat internal paths returned by `docker inspect` as a stable API for applications to manipulate directly.

In addition, Docker can store image layers as data shared among multiple containers. Hence, the image size shown in `docker image ls` or the `virtual size` column does not mean each container occupies that many extra bytes on disk.

## 8. Why Should the Writable Layer Not Store Production Data?

There are four main risk categories:

**Lifecycle:** the writable layer depends on the container; removing, recreating, or replacing the container during deployment deletes that data. With autoscaling, instance replacement, or rolling updates, you cannot rely on a single container existing forever.

**Performance:** depending on the storage driver and workload type, copy-up, frequent writes, and metadata operations can introduce overhead. A database writing heavily to large files or performing high-frequency I/O is usually better suited for a volume or dedicated storage service.

**Recoverability:** backing up a container's writable layer is not a recommended data procedure. Volumes or external storage systems can be administered with clear backup, snapshot, restore, permission, and migration policies.

**Shareability:** two containers do not automatically see changes in each other's writable layers. If data needs to be shared, you must design an appropriate volume/network/service and manage concurrent data access, rather than expecting the image to sync automatically.

An example in Compose:

```yaml
services:
  database:
    image: postgres:17
    environment:
      POSTGRES_PASSWORD: change-me-in-lab
    volumes:
      - pg-data:/var/lib/postgresql/data

volumes:
  pg-data:
```

This is an **illustrative configuration for learning environments**—do not use the example password above in production; pass secrets through an appropriate mechanism. Database data is written to the `pg-data` volume, separate from the writable layer. When the container is replaced, the volume can be reattached to use the old data, provided the data format and database version are compatible.

## 9. How Do Immutable Images Relate to BuildKit, Cache, and Security?

### 9.1. Layer Caching Speeds Up Builds

BuildKit and image build mechanisms reuse the results of build steps when the corresponding inputs have not changed. Example:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY . .
CMD ["node", "server.js"]
```

Copying manifests before source code allows the dependency installation step to be cached when only application code changes. A change at one step can cause subsequent dependent steps to rebuild.

**Build cache and runtime writable layers are two different concepts:** cache helps create images; the writable layer holds container changes after creation. `docker build` does not look for changes inside running containers to update the original image.

### 9.2. "Deleting Secrets in a Later Layer" Does Not Remove Secrets from the Image

Unsafe example:

```dockerfile
FROM alpine:3.21
COPY secret.txt /tmp/secret.txt
RUN rm /tmp/secret.txt
```

The file is deleted from the final filesystem seen by the container, but **its content can still remain in an earlier layer of the image** and can be recovered from the image. Therefore, do not put secrets into the Docker build context/image, even if you intend to delete them immediately afterward.

Use `.dockerignore` to exclude sensitive files from the build context where appropriate, and use **BuildKit secret mounts** when a build command genuinely needs access to a secret. Runtime secrets should be provided through proper secret management and access controls, not hardcoded in the Dockerfile.

### 9.3. New Builds Do Not Modify Old Images

When you update a base image or application code and rebuild, you obtain an image with new content. In a release workflow, record the tested image digest and deploy the exact same digest across staging/production, because tags can be reassigned.

This immutability supports traceability and rollback of **application code**. However, rolling back an image **does not automatically roll back data** written in volumes or databases. Schema migrations and data require separate compatibility/recovery strategies.

### 9.4. Does `docker commit` "Modify an Image"?

`docker commit` creates a **new image** from the changed state of a container's filesystem along with appropriate metadata; this command **does not modify the original layers** and normally does not include data inside mounted volumes in the new image.

This can be a useful tool to save state for investigation or experimentation. For production workflows, a Dockerfile with locked dependencies and a controlled CI/BuildKit build are generally easier to reproduce, inspect, and audit than manually modifying a container and running `commit`.

## 10. Can the Root Filesystem Writable Layer Be Disabled?

Docker supports running a container's root filesystem in **read-only** mode. This reduces the chance of a process accidentally modifying system files or writing unintended data into the container layer.

Example using the image built in the hands-on section:

```bash
docker run --rm --read-only layer-lab:1.0 cat /work/config.txt
```

Reading the file still works. Conversely, the command below is expected to **fail** because it tries to create a file in a read-only root filesystem:

```bash
docker run --rm --read-only layer-lab:1.0 \
  sh -c 'echo new > /work/new.txt'
```

If the application needs a writable temporary directory, you can provide a dedicated `tmpfs`:

```bash
docker run --rm --read-only --tmpfs /tmp layer-lab:1.0 \
  sh -c 'echo temporary > /tmp/note.txt; cat /tmp/note.txt'
```

When the container stops, `tmpfs` data is not persisted like volume data. In Compose this can be declared as:

```yaml
services:
  app:
    image: layer-lab:1.0
    read_only: true
    tmpfs:
      - /tmp
```

This is a useful hardening layer, but it **does not mean the container is completely immutable or incapable of changing data**: writable volumes/bind mounts can still exist, and the application can still mutate data over the network. Combine this with least-privilege user permissions, mount controls, capabilities, networking, and secret management.

## 11. Common Misconceptions

| Statement | True or False? | Explanation |
| --- | --- | --- |
| "When a container writes a file, the image is modified." | **False** | By default, changes belong to the container's writable layer or a mount |
| "Two containers from the same image always have the same runtime data." | **False** | Each container has its own writable layer; only the initial image state is shared |
| "Stopping and restarting the same container deletes all newly created files." | **False** | The writable layer is typically preserved across `stop/start` of the same container |
| "Removing and recreating a container from the image keeps files in the old writable layer." | **False** | The new container gets a new writable layer |
| "Deleting a file in a later layer shrinks the image by the exact size of the file." | **False** | The file in the lower layer may only be hidden; bytes in the old layer still exist |
| "A volume is a layer of the image." | **False** | A volume is a separate storage area mounted into the container |
| "Running with `--read-only` means data cannot be written anywhere." | **False** | Data can still be written to volumes or `tmpfs` with appropriate permissions |
| "The `latest` tag permanently identifies the same image." | **False** | A tag can change targets; digests identify the exact artifact |
| "`docker commit` modifies the original image." | **False** | It creates a new image from the container's filesystem changes |
| "Even if a container is removed, its logs/files can definitely be recovered from the image." | **False** | The image does not contain runtime data from a removed container |

## 12. Self-Check Exercises and Operational Scenarios

**Scenario A.** Two containers `api-a` and `api-b` are created from the same image digest. `api-a` writes `/app/cache.json`, and `api-b` does not see the file. How would you explain this in terms of writable layers? If a shared cache is needed, how should it be redesigned?

**Scenario B.** A container undergoes `docker restart` and `/work/user.txt` remains intact. After `docker compose up --force-recreate`, the file is lost. Identify the difference in container lifecycle and where data is stored.

**Scenario C.** A Dockerfile downloads a 200 MB package in the first `RUN` step, then deletes it with `RUN rm` in the next step. Why can the image still be large? How can the build be reorganized or use a multi-stage build?

**Scenario D.** A team wants to put a password into a Dockerfile, use it in `RUN`, and delete it on the next `RUN` line. Where is the problem? Describe a solution using BuildKit secret mounts and build context controls.

**Scenario E.** An application is updated from image A to image B. The system must preserve database data while allowing application rollback. How would you distinguish managing image digests from managing schemas and volumes?

### Guided Answers

1. **A:** `api-a`'s runtime file resides in its own writable layer; to share data, a properly configured volume or a cache/storage service designed for multiple clients is needed.
2. **B:** `restart` keeps the same container and writable layer; `force-recreate` replaces the instance so the old writable layer is not carried over. Data needing persistence must be placed outside the writable layer.
3. **C:** Deleting in a later layer only hides files from earlier layers; group temporary operations in a single step or copy only final artifacts from a build stage.
4. **D:** Secrets can persist in earlier layers, cache, or build metadata/logs; avoid putting them in the image, use BuildKit secrets and credential management policies.
5. **E:** The image digest identifies the code and dependency version; volumes/databases have their own data lifecycle and must be backed up, migrated, and checked for compatibility before rolling back.

## Key Takeaways

**An image is an immutable content foundation for creating multiple containers; the writable layer is each container's individual runtime changes.** Copy-on-write allows image data to be shared without duplicating the entire filesystem for each container. Stop/start preserves the writable layer of **the same container**, whereas removing/recreating a container loses changes that lived only in that layer.

When building and operating applications, use Dockerfile/BuildKit to produce reproducible images, use digests to identify release artifacts, place data that must persist into volumes or appropriate storage systems, and check the effects of every mount. These principles help optimize disk usage, improve supply chain safety, and prevent data loss during deployment or troubleshooting.
