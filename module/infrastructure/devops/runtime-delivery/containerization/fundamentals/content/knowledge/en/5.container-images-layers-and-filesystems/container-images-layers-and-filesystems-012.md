# Observing Filesystem Changes with `docker diff`

When a container runs, an application may create new files, modify configuration, write logs, or delete files shipped inside the image. The `docker diff` command lets operators inspect which paths have changed in the container's filesystem relative to the original image. It is a useful tool for seeing where a container writes data, catching unexpected runtime modifications, and preparing image packaging workflows.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study images, layers, runtimes, and how a container's filesystem is assembled from image layers plus a dedicated writable layer. Understanding `docker diff` connects copy-on-write concepts with hands-on observation while distinguishing data living in the writable layer from data stored via volumes or bind mounts.

## 1. What Is `docker diff` Used For?

The `docker diff` command displays filesystem changes recorded by Docker inside a container's writable layer compared to the initial filesystem provided by the image. Basic syntax:

```bash
docker diff CONTAINER
```

`CONTAINER` can be a container name or ID. Example:

```bash
docker diff web
```

The output is a list of paths paired with a symbol describing the change type. `docker diff` only reports paths that were added, changed, or deleted; it does not produce a content patch like `git diff`, does not show modified lines inside files, and does not identify which process made the change.

This command is useful when:

- Identifying which runtime files or configs an application wrote inside the container.
- Finding manual changes applied via `docker exec`.
- Investigating why a container's writable layer is growing.
- Inspecting a container before deciding whether to build a new image with `docker commit` or update the Dockerfile.
- Distinguishing container filesystem changes from data stored in volumes or bind mounts.

## 2. Meaning of the `A`, `C`, and `D` Symbols

Each line in the output starts with a single symbol:

| Symbol | Name | Meaning |
|---|---|---|
| `A` | Added | Path added to the writable layer relative to the original image |
| `C` | Changed | Path modified relative to its initial state |
| `D` | Deleted | Path present in the original filesystem that was deleted in the writable layer |

Example output:

```text
A /opt/app
A /opt/app/runtime.conf
C /etc
C /etc/os-release
D /etc/alpine-release
```

This reads as follows:

- `/opt/app` and `/opt/app/runtime.conf` are newly created paths.
- `/etc/os-release` was modified.
- `/etc/alpine-release` existed in the image and was deleted inside the container.
- `/etc` may also appear as `C` because directory metadata changes when child entries are added, modified, or deleted.

Symbols describe filesystem state, not the importance of a change. Both a critical configuration file and a temporary scratch file can appear as `A` or `C`.

## 3. Why Does a Container Have a Writable Layer?

Images are built from filesystem layers. Image layers are treated as a read-only base when creating a container. Every container normally receives a dedicated writable layer layered on top of the image layers. When a process inside the container creates, edits, or deletes files in the root filesystem, those changes go into this writable layer.

```mermaid
flowchart TB
    subgraph Container
        W[Container-specific writable layer<br/>added files, modified files, whiteouts]
        I1[Image layer 2<br/>application and libraries]
        I2[Image layer 1<br/>base filesystem]
        W --> I1
        I1 --> I2
    end
    W --> V[ docker diff observes changes in the writable layer ]
```

Separating the writable layer allows multiple containers created from the same image to modify their filesystems independently. Adding a file in one container does not alter the base image layers or any other container's writable layer.

### 3.1. Copy-on-Write When Editing Files

With OverlayFS-based storage drivers such as `overlay2`, image layers serve as lower layers and the writable layer acts as the upper layer. When a process modifies a file existing only in a lower layer, the storage driver typically performs copy-up: the file content is brought up to the upper layer before changes are written. The original file in the lower layer stays untouched.

When deleting a file that exists in a lower layer, OverlayFS uses a whiteout mechanism to hide that file from the container's merged view. `docker diff` represents this deletion with the `D` symbol and the corresponding path.

This is the common conceptual model for copy-on-write. Specific internal storage layout depends on the Engine's storage driver or snapshotter; operators should rely on Docker interfaces rather than assuming every host uses an identical directory layout.

### 3.2. Each Container Has Its Own Writable Layer

Suppose two containers `web-a` and `web-b` are both created from `nginx:alpine`:

```bash
docker run -d --name web-a nginx:alpine
docker run -d --name web-b nginx:alpine
```

If you only edit a file inside `web-a`, that change belongs to `web-a`'s writable layer. `docker diff web-a` displays the modified path; `docker diff web-b` does not show that change because `web-b` has its own separate writable layer.

When a container is removed, its writable layer is deleted along with the container's lifecycle. To retain data long-term, store it in an appropriate volume or bind mount instead of relying on the container's ephemeral writable layer.

## 4. Hands-On Practice: Observing Changes with `docker diff`

The example below uses a lightweight Alpine image to launch a test container:

```bash
docker run -d --name fs-demo alpine sh -c 'sleep 1d'
```

Initial check:

```bash
docker diff fs-demo
```

If the container has not written changes to its writable layer yet, output may be empty. Special files injected by the Engine or mounted externally do not necessarily show up as writable-layer changes.

### 4.1. Adding New Files

Create a directory and file inside the container:

```bash
docker exec fs-demo sh -c 'mkdir -p /opt/lab && printf "hello container\n" > /opt/lab/message.txt'
```

Inspect changes:

```bash
docker diff fs-demo
```

Illustrative output:

```text
A /opt
A /opt/lab
A /opt/lab/message.txt
```

Docker may list parent directories created to hold the new file as well. Exact output depends on which directories already existed beforehand.

### 4.2. Modifying an Existing Image File

Alpine includes `/etc/os-release`. Append a line to the file:

```bash
docker exec fs-demo sh -c 'printf "\n# changed in container\n" >> /etc/os-release'
```

Run again:

```bash
docker diff fs-demo
```

Output may contain:

```text
C /etc
C /etc/os-release
```

`C` indicates the path changed relative to the image. The command does not show which lines were added. To read the current contents, run:

```bash
docker exec fs-demo cat /etc/os-release
```

To compare against the original image content, launch a separate temporary container from the same image or extract the original file to diff against. Do not treat `docker diff` as a file content diff tool.

### 4.3. Deleting an Existing Image File

Delete `/etc/alpine-release`:

```bash
docker exec fs-demo rm /etc/alpine-release
```

Check:

```bash
docker diff fs-demo
```

Output may include:

```text
D /etc/alpine-release
```

This indicates a file present in the original image filesystem was deleted from the container's view. With OverlayFS, the kernel uses a whiteout to mask the lower-layer file without altering the underlying layer.

### 4.4. Reviewing Output and Cleaning Up the Test Container

You can combine inspection commands into a short workflow:

```bash
docker diff fs-demo
docker inspect fs-demo
docker logs fs-demo
docker rm -f fs-demo
```

`docker diff` inspects filesystem changes; `docker inspect` provides container metadata and configuration; `docker logs` reads output captured by the logging driver. These three commands answer different questions. After practicing, remove the container to free its writable layer.

## 5. What `docker diff` Can and Cannot Observe

The most important rule when reading output is understanding the command's scope. `docker diff` reflects changes in the container's filesystem belonging to its writable layer. It is not an inventory of all data used by the application.

| Data location | Does `docker diff` show changes? | Appropriate inspection method |
|---|---|---|
| Files created in the container's root filesystem | Yes | `docker diff`, `docker exec`, `docker cp` |
| Files in the root filesystem that were modified | Yes | `docker diff`, then read the file to inspect contents |
| Existing image files that were deleted | Yes | `docker diff` |
| Data inside a named volume | Does not reflect changes inside the volume | Inspect volume via an appropriate container or volume tools |
| Data inside a bind mount | Does not reflect changes inside the mounted host directory | Check the path directly on the host |
| Data inside a `tmpfs` mount | Outside normal writable layer | Inspect the mount while the container is running |
| Environment variables, command, or runtime config | No | `docker inspect` |
| Log contents stored outside root filesystem by logging driver | Not necessarily | `docker logs` and inspect logging driver |

### 5.1. Why Do Volumes and Bind Mounts Not Appear?

Volumes and bind mounts are attached at specific paths inside a container. When a process writes files at a mount point, data goes to the corresponding volume or host directory. It is not written to the container's writable layer, so `docker diff` does not report those writes as writable-layer changes.

Example creating a container with a named volume:

```bash
docker volume create app-data
docker run -d --name volume-demo \
  -v app-data:/var/lib/app \
  alpine sh -c 'mkdir -p /var/lib/app && echo data > /var/lib/app/state.txt && sleep 1d'
```

Run:

```bash
docker diff volume-demo
```

Files inside `/var/lib/app` are not listed as writable-layer changes because that path is a mount point. To see how mounts are configured:

```bash
docker inspect --format '{{json .Mounts}}' volume-demo
```

To read data inside the volume, use a temporary container mounting the same volume:

```bash
docker run --rm -v app-data:/data alpine cat /data/state.txt
```

After practicing, clean up the container and volume if the data does not need to be kept:

```bash
docker rm -f volume-demo
docker volume rm app-data
```

For bind mounts, inspect the source directory directly on the host. Never infer that data does not exist merely because `docker diff` omits the mount path.

### 5.2. Docker-Managed Files

Certain paths such as `/etc/hosts`, `/etc/hostname`, or `/etc/resolv.conf` may be supplied by the Engine via mount mechanisms or special management. How they appear in filesystem inspection depends on platform and configuration. When a path is absent from `docker diff`, check container mounts and settings before concluding the application wrote nothing.

## 6. Combining `docker diff` with Other Inspection Commands

Each Docker command has its own scope. Combining them helps determine where changes originated and how to handle them.

| Command | Question answered |
|---|---|
| `docker diff CONTAINER` | Which paths in the writable layer were added, modified, or deleted? |
| `docker inspect CONTAINER` | Which image, mounts, runtime config, and state does the container use? |
| `docker exec CONTAINER ...` | What are the current contents inside the container? |
| `docker cp CONTAINER:/path ./local-path` | Can a file be copied from the container to the host for inspection? |
| `docker top CONTAINER` | Which processes are running inside the container? |
| `docker logs CONTAINER` | What did the application write to stdout/stderr collected by the logging driver? |
| `docker stats CONTAINER` | How are resources being consumed by the container? |

Example investigation workflow when suspecting an application edited a configuration file:

```bash
# View filesystem changes
docker diff web

# Check image, state, and mounts
docker inspect web

# Read the current file
docker exec web cat /etc/nginx/nginx.conf

# Copy the file to the host for archiving or comparison
docker cp web:/etc/nginx/nginx.conf ./nginx.conf.container
```

If a file resides in a volume, `docker cp` can still read content at the mount point while the container exists, though verifying the data source should rely on mount details from `docker inspect`.

## 7. `docker diff` and the Container Lifecycle

`docker diff` reads filesystem changes of an existing container. The container may be running or stopped, as long as it has not been removed. If the container is running, the application may keep writing files while inspection runs; output therefore reflects a point in time and can change immediately afterward.

When you need a stable state to inspect:

1. Stop or pause the workload following appropriate procedures.
2. Run `docker diff` to retrieve the list of changes.
3. Use `docker inspect` to identify mounts and the base image.
4. Read or copy the files that need inspection.
5. Decide whether changes belong in a Dockerfile, inside a volume, or should be discarded.

Removing a container with `docker rm` discards its writable layer. Copy out or back up any needed data before removing the container.

### 7.1. `docker diff` Does Not Create a New Image

`docker diff` only observes changes. It neither alters the base image nor saves changes as a new image.

`docker commit` can create a new image from changes in the writable layer:

```bash
docker commit web my-web:snapshot
```

However, committing excludes contents of volumes or bind mounts from the new image. A committed image also does not replace a reproducible build pipeline. In stable deployment workflows, move necessary changes into a Dockerfile, build scripts, or version-controlled configuration.

`docker diff` helps discover what changed; `docker commit` snapshots the writable layer into an image; a Dockerfile describes how to build an image reproducibly. These three operations serve distinct purposes.

## 8. Using `docker diff` Output to Improve Images

During application development or operations, `docker diff` can uncover changes that should not live inside production containers.

For instance, if output routinely includes:

```text
A /tmp/session-cache
A /var/log/app
C /etc/app/config.yaml
```

identify the purpose of each path:

- Temporary caches can be placed in an appropriate temp location or a separate mount if sharing is needed.
- Logs can be written to stdout/stderr for collection by the logging driver, or stored in a volume if operational requirements call for log files.
- Application configuration should be managed via the image, environment variables, configs/secrets, or config mounts as required.

Not every change is a bug. Some applications must write caches or runtime data. The objective is understanding where data is written and selecting a storage location matching its lifecycle.

### 8.1. Where Should Different Data Live?

| Data type | Usually suitable location | Reason |
|---|---|---|
| Binaries, libraries, immutable application files | Image layers | Versionable and uniformly deployable |
| Environment-specific configuration | Environment variables, config, or secret mounts | Varies per environment without rebuilding images |
| Data surviving container recreation | Named volumes or external storage services | Independent of container writable layers |
| Host-managed data or data needing direct host access | Controlled bind mounts | Shared path between host and container |
| Caches or temporary files | Writable layer, `tmpfs`, or cache volume depending on needs | Chosen based on loss tolerance, capacity, and performance |
| Application logs | stdout/stderr or dedicated logging system | Centralized collection and management |

`docker diff` is an observational aid, not a tool that decides optimal storage placement on its own. Evaluate durability, backup, sharing, and permission requirements before choosing where data should reside.

## 9. Limitations and Caveats When Interpreting Output

- Output shows only paths and change types, without diff content or modification history.
- The command does not identify the process, user, or exact timestamp that caused a change.
- Data inside volumes, bind mounts, and other mounts is not reflected as writable-layer changes.
- A directory path can appear because directory metadata changed when child entries were added or deleted.
- Output while a container is running may shift as the application continues writing to the filesystem.
- Container configuration changes such as environment variables, networking, CPU/memory limits, or restart policies are not filesystem changes and must be inspected with `docker inspect`.
- Writable layer implementation details depend on the storage driver or snapshotter; never manipulate Docker internal data directories directly in place of management APIs.
- Once a container is removed, its writable layer can no longer be queried; back up needed data prior to removal.

## 10. Key Takeaways

- `docker diff CONTAINER` lists filesystem changes in the writable layer relative to the original image.
- `A` stands for added, `C` for changed, and `D` for deleted.
- Image layers provide a read-only foundation; each container normally has a separate writable layer.
- Copy-on-write prevents container modifications from altering base image layers.
- Contents of volumes, bind mounts, and `tmpfs` mounts are not reported as writable-layer changes.
- `docker diff` does not show file contents, produce patches, or identify which process caused changes.
- Combine `docker diff`, `docker inspect`, `docker exec`, `docker cp`, and `docker logs` for thorough troubleshooting.
- Writable layers are removed with their containers; long-lived data should reside in volumes or appropriate storage systems.
- Use observations to fold necessary changes back into Dockerfiles or reproducible configuration.

Once you clearly understand the scope of `docker diff`, you can pinpoint which files changed inside a container, verify whether data lives in the writable layer or a dedicated mount, and choose storage and packaging approaches suited to the application's lifecycle.
