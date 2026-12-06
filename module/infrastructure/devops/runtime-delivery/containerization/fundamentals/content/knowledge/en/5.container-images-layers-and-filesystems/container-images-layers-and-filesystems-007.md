# OverlayFS, Copy-Up, and the Impact of the First Write Operation

## Context and Objectives

Container images are typically built from multiple filesystem layers. Image layers are shared across many containers and are generally kept read-only. When creating a container, the container engine must provide a writable filesystem for the application process without modifying the original image content. On Linux, a common way to accomplish this is **OverlayFS**.

OverlayFS is a Linux union filesystem. It merges one or more read-only directories with a writable directory to present a unified filesystem view. When a container reads a file from the image, it can read directly from the read-only layer. When a container needs to modify a file located in a read-only layer, OverlayFS typically performs a **copy-up** operation: bringing that file into the writable layer before applying changes.

This mechanism allows image layers to remain intact and reusable while giving each container its own writable region. However, the first write to a large file can incur substantial copy overhead, even if the application modifies only a tiny portion of the file. Understanding OverlayFS and copy-up helps learners explain writable layer disk usage, first-write latency, differences between reads and writes, and why volumes should be chosen for persistent data.

This lesson belongs to the **Container Image Structure, Layers, and Filesystems** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle.

After this lesson, learners can:

- Describe the roles of `lowerdir`, `upperdir`, `workdir`, and `merged` in OverlayFS.
- Explain file lookup order and how OverlayFS merges directories.
- Describe copy-up when an object in a lower layer needs modification.
- Distinguish data copy-up from metadata-only copy-up.
- Explain the impact of the first write on latency, I/O, and writable layer capacity.
- Distinguish new files, files already in the upper layer, and files only in lower layers.
- Understand whiteouts and opaque directories when deleting or hiding lower-layer content.
- Practice observing container filesystem changes using engine tooling.

## What Is OverlayFS?

OverlayFS is a Linux filesystem that presents multiple directories as a single merged directory tree. Instead of copying all image layer contents into a new directory every time a container is created, the system merges read-only layers with a dedicated writable region.

In typical container usage, image layers form the lower layers. Each container has a separate upper layer. OverlayFS exposes the merged view to processes inside the container.

An OverlayFS mount can be visualized as follows:

    lowerdir(s)  - read-only filesystem layers
         |
         +-------------------+
                             |
    upperdir    - writable layer
         |                   v
         +--------------> OverlayFS
    workdir     - internal working area
                             |
                             v
                         merged
                    merged filesystem
                             |
                             v
                     container process

Key components:

- **lowerdir:** one or more directories holding underlying content. In containers, these are usually read-only image layers. Multiple `lowerdir` directories can be stacked in priority order.
- **upperdir:** directory holding writable changes. For containers, this is typically the container's dedicated writable layer.
- **workdir:** internal directory used by OverlayFS for operations such as preparing and committing copy-up. `workdir` must lie on the same filesystem as `upperdir`.
- **merged:** mount point providing the unified directory tree to the application. Container processes see `merged` as their filesystem.

Without an `upperdir`, OverlayFS can be mounted read-only. When a container needs write access, the engine configures an appropriate `upperdir` and `workdir`.

### Lookup Order

When a path is accessed, OverlayFS prioritizes content in `upperdir`. If the path is not found in `upperdir`, the system searches `lowerdir` layers in priority order.

Example:

    lowerdir (image layers)
      /etc/app.conf       version from image
      /usr/bin/app        binary from image
      /var/lib/app/       default data

    upperdir (container writable layer)
      /etc/app.conf       modified version
      /tmp/session        new file created by application

    merged (view inside container)
      /etc/app.conf       served from upperdir
      /usr/bin/app        served from lowerdir
      /var/lib/app/       served from lowerdir
      /tmp/session        served from upperdir

The application accesses `merged` without knowing which layer supplies a file. If the same path exists in both `upperdir` and `lowerdir`, the `upperdir` version takes precedence. If it exists only in `lowerdir`, the application reads from `lowerdir` until an operation requires creating a copy in `upperdir`.

### Directory Merging

OverlayFS can merge contents of directories sharing the same path in `upperdir` and `lowerdir`. A directory appearing in `merged` can include some entries from `upperdir` and others from `lowerdir`.

For example, if `lowerdir` has:

    /etc/app/
      app.conf
      defaults.conf

and `upperdir` has:

    /etc/app/
      local.conf

then `merged` can show `app.conf`, `defaults.conf`, and `local.conf`. Creating a matching directory in `upperdir` does not mean its entire subtree from `lowerdir` must be copied up.

This highlights an important difference between directory copy-up and file copy-up. When a lower directory needs metadata updates or a new child entry, OverlayFS can create the corresponding directory in `upperdir`. Child files can still be read from `lowerdir` until those files themselves require copy-up.

## What Is Copy-Up?

**Copy-up** is the process by which OverlayFS creates a copy of an object from a lower layer in the upper layer so modifications can occur in the writable layer. This protects read-only layer contents and gives each container isolated state.

For regular files, when an operation requires modifying a file in `lowerdir`, OverlayFS normally copies the file up to `upperdir` first. Then writes, truncations, permission changes, or metadata updates happen on the `upperdir` copy.

For example, an image has `/etc/app.conf` in `lowerdir`. The container starts and only reads the file. When the application edits `/etc/app.conf`, OverlayFS creates a copy in `upperdir` and applies the new content. From that point on, the path in `merged` points to the `upperdir` copy.

Basic copy-up flow:

    1. Application opens file in merged
                   |
                   v
    2. OverlayFS finds file exists only in lowerdir
                   |
                   v
    3. Operation requires modifying the file
                   |
                   v
    4. OverlayFS creates needed parent directories in upperdir
                   |
                   v
    5. Copies file and metadata to upperdir
                   |
                   v
    6. Applies changes to the upperdir copy
                   |
                   v
    7. Subsequent accesses use the upperdir copy

Copy-up is transparent to the application. Processes keep operating on paths in `merged`; they never invoke a separate copy command.

### When Does Copy-Up Occur?

Copy-up can be triggered by operations that alter data or metadata of a lower object. Examples:

- Opening a file for writing and modifying it.
- Writing data to a file.
- Truncating a file.
- Changing permissions or ownership via `chmod`/`chown`.
- Updating metadata that must be persisted in the writable layer.

A read-only operation normally does not require copy-up. Reading a large file from `lowerdir` does not automatically copy the entire file to `upperdir`.

Exact copy-up timing depends on the operation type, kernel version, and enabled OverlayFS features. For hands-on work, distinguish pure reads from operations requiring writes or metadata updates.

### New Files vs. Files Already in upperdir

Not every write triggers copy-up:

| State prior to write | Common behavior |
|---|---|
| File exists only in `lowerdir` | Copies up file to `upperdir`, then applies modification |
| File already exists in `upperdir` | Writes directly to the `upperdir` copy |
| File does not exist in any layer | Creates new file directly in `upperdir` |
| Lower directory needs a new entry | Creates matching directory in `upperdir`; does not necessarily copy entire directory contents |

Thus, an application writing logs to a new file under `/var/log` typically does not copy up files from the image. Conversely, if an application modifies a large configuration file packaged inside the image, the first write can trigger copying that file up.

## Impact of the First Write Operation

### Cost Can Scale with File Size

In standard data copy-up mode, OverlayFS copies the lower file to upper before applying changes. Writing a single byte at the beginning of a 500 MiB file can force the system to read and write nearly the entire file size instead of writing just one byte.

Examples:

- A 4 KiB file in `lowerdir` edited for the first time: copy overhead is usually small.
- A 100 MiB file in `lowerdir` edited for the first time: can generate noticeable read/write I/O.
- A 2 GiB file in `lowerdir` edited for the first time: can cause visible latency and `upperdir` space growth, even though the application's edit is tiny.

This reflects OverlayFS's standard file-level copy-on-write cost, rather than copying only modified blocks as some people might assume.

### First-Write Latency

The first write can be slower than subsequent writes because the system must:

1. Locate the source file in `lowerdir`.
2. Create matching parent directories in `upperdir` if needed.
3. Copy data and metadata.
4. Update internal OverlayFS structures.
5. Perform the write requested by the application.

Once copy-up finishes, the file resides in `upperdir`. Subsequent writes operate directly on the `upperdir` copy and do not repeat the full copy-up process for that same file.

Actual latency also depends on lower filesystem read speed, upper filesystem write speed, file size, page cache, I/O load, storage type, and OverlayFS mount options.

### Writable Layer Space Growth

Copy-up creates a copy inside `upperdir`. Consequently, the writable layer can grow substantially after a small write to a large file.

For instance, an image holds a 700 MiB default data file. Every container created from the image has its own `upperdir`. If three containers all modify that file, each container may create its own copy-up in its writable layer. The original image layer remains shared and unmodified.

This explains why:

- An image can remain compact and shared across many containers.
- Writable layer size can grow when applications modify files shipped in the image.
- Multiple containers modifying the same large file can produce multiple independent copies.
- Removing a container discards data stored solely in that container's writable layer.

### I/O Amplification and Performance

If an application routinely modifies large files packaged inside an image, copy-up overhead can increase I/O and delay startup or first-request handling. The impact is more pronounced for workloads with many large files, slow storage, or multiple containers performing copy-up concurrently.

Once a file is in `upperdir`, subsequent writes avoid repeating copy-up, though they still incur normal filesystem I/O. Copy-up also does not mean all writes are slow; the cost is concentrated on the initial transition of a file from lower to upper.

## Metadata-Only Copy-Up and the metacopy Feature

OverlayFS offers a `metacopy` option on supported kernels. When enabled, certain operations that modify only metadata of a lower file can create a metadata-only entry in `upperdir` without copying the entire file data yet.

For example, when changing only mode or ownership, `metacopy` can record the needed metadata in `upperdir` while leaving file data in `lowerdir`. When an operation later needs to modify file contents, the data is copied up at that time.

Distinguish between:

- **Data copy-up:** both file data and metadata are copied to `upperdir`.
- **Metadata-only copy-up:** metadata is copied to `upperdir`, while data continues to be read from `lowerdir` until file contents need modification.

`metacopy` is not a default mode you can assume is active everywhere. It depends on the kernel, mount options, and container storage driver. Kernel version compatibility and metadata storage behavior must also be considered when managing images or `upperdir`.

Do not conclude that enabling `metacopy` eliminates all first-write costs. It can defer data copying during metadata-only updates; once the application modifies file contents, data copy-up still occurs.

## Deleting Files and Whiteouts

OverlayFS must represent deletion of a file in `lowerdir` without altering `lowerdir`. To accomplish this, OverlayFS uses a **whiteout**.

If an application deletes `/etc/app.conf` while the file exists only in `lowerdir`, OverlayFS cannot erase the original file. Instead, it creates a whiteout in `upperdir` marking that the matching lower entry must be hidden in the merged view.

Result:

    lowerdir:
      /etc/app.conf
      /etc/defaults.conf

    upperdir:
      whiteout for /etc/app.conf

    merged:
      /etc/defaults.conf

A whiteout is internal OverlayFS metadata, not a regular data file visible to the application. Its underlying filesystem representation may use a special character device or extended attributes depending on configuration and format.

### Opaque Directories

When a directory in `upperdir` is marked opaque, entries with the same path in `lowerdir` are hidden from the merged view. This is useful when representing a replaced directory state without creating individual whiteouts for every child file.

For example, `lowerdir` contains:

    /var/lib/app/
      old.db
      cache/
      state.json

`upperdir` has `/var/lib/app` marked opaque containing:

    /var/lib/app/
      new.db

`merged` shows only `new.db` in that directory. Lower entries such as `old.db`, `cache`, and `state.json` are obscured.

Whiteouts and opaque directories are mechanisms for recording deletions or masking lower contents in a merged filesystem. They do not alter the original image layers.

## OverlayFS in Container Images and Writable Layers

In container engine configurations using OverlayFS, image layers are stacked as `lowerdir`. When a container is created, the engine prepares a dedicated `upperdir` and `workdir` for that container and mounts the merged view for the process to use.

Simple model:

    Image
    +-------------------------+
    | Layer 3 (read-only)     |
    | Layer 2 (read-only)     |  lowerdir
    | Layer 1 (read-only)     |
    +-------------------------+
                |
                v
    Container writable layer   upperdir
                |
                v
          OverlayFS merged
                |
                v
         Container process

Multiple containers can share read-only image layers. Each container has its own writable layer. Thus, changes inside container A do not change the files container B sees from the base image.

Not every container engine or operating system uses OverlayFS. Engines may use other snapshotters or storage drivers depending on platform and configuration. When analyzing performance or storage paths, verify the environment's actual storage driver.

### The Writable Layer Is Not for Durable Data

The writable layer fits temporary changes during a container's lifecycle, such as scratch files or transient runtime state. If data must survive container deletion and recreation, use a volume or bind mount.

Example:

    # Data stays only in the writable layer
    docker run -d --name app-temp nginx:alpine

    # Data lives in a separately managed volume
    docker volume create app-data
    docker run -d --name app-persistent -v app-data:/var/lib/app nginx:alpine

When a container is removed, its writable layer is discarded along with the container's lifecycle. Volumes have independent lifecycles and can be attached to other containers. Bind mounts use host-managed directories.

## Key Considerations When Deploying OverlayFS

### Requirements for upperdir and workdir

OverlayFS imposes requirements on the underlying filesystem. In standard configurations, `upperdir` and `workdir` must reside on the same filesystem. The filesystem hosting upper must support features OverlayFS expects, including extended attributes and kernel-compatible directory entry characteristics.

If storage configuration fails these requirements, OverlayFS mounts may fail or certain features may misbehave. Do not place `upperdir` on a filesystem merely because it can store ordinary files; consult kernel documentation and container engine requirements.

### Ownership and Extended Attributes

Copy-up must preserve relevant metadata such as mode, ownership, timestamps, and extended attributes within supported limits. Internal OverlayFS attributes are also used to mark whiteouts, opaque directories, or `metacopy` states.

File ownership inside a container also relates to user namespaces and how the engine maps UID/GID values. If a file in `upperdir` shows a different UID on the host, that may result from user namespace mapping rather than a copy-up bug.

### Multiple Lower Layers

An image can have many lower layers. OverlayFS stacks them in priority order; entries in higher layers obscure matching paths in lower layers. The maximum supported number of `lowerdir` entries and how layers are grouped depend on the kernel and storage driver.

Adding excessive layers or poorly structured layers can increase metadata management overhead and lookup complexity. Image builds should order steps cleanly, discard unnecessary files, and avoid creating layers containing large temporary data.

### Advanced Options

OverlayFS provides mount options that affect data and metadata handling, such as:

- **metacopy:** enables metadata-only copy-up in supported cases.
- **redirect_dir:** supports representations for certain directory rename operations.
- **index:** supports tracking and managing certain file/hard-link relationships across layers.
- **xino:** handles inode numbers consistently across the merged filesystem.
- **volatile:** relaxes certain data synchronization guarantees, suitable only for explicitly designed scenarios.

These are kernel-level features. Container engines may enable or configure them depending on version and storage policy. Never alter storage mount options for hosts running active containers without understanding compatibility requirements and data consequences.

## Hands-On Practice: Observing Copy-Up

The following lab creates an image containing a large file in a read-only layer, then runs two containers: one that only reads the file, and one that modifies a single byte. The goal is to observe changes in the writable layer.

### Step 1: Create an Image with a Large Data File

Create a Dockerfile:

    FROM alpine:3.20
    RUN dd if=/dev/zero of=/large.bin bs=1M count=128
    CMD ["sh", "-c", "sleep 3600"]

Build the image:

    docker build -t overlay-lab:local .

`/large.bin` is created during the build and thus resides in an image layer. When a container runs from this image, the file initially comes from `lowerdir`.

### Step 2: Run a Read-Only Workload Container

    docker run -d --name overlay-read overlay-lab:local
    docker exec overlay-read sh -c 'dd if=/large.bin of=/dev/null bs=1M'
    docker diff overlay-read

The `dd` command reads the entire file without altering its contents. Assuming no other process writes to the filesystem, `/large.bin` does not require copy-up simply from being read.

Remove the test container:

    docker rm -f overlay-read

### Step 3: Run a Container and Perform a First Write

    docker run -d --name overlay-write overlay-lab:local
    docker exec overlay-write sh -c 'printf X | dd of=/large.bin bs=1 seek=0 conv=notrunc'
    docker diff overlay-write

The `dd` command writes one byte at the start of the file while leaving the rest untouched. Because the file initially exists only in `lowerdir`, modifying its content normally triggers copy-up to `upperdir` before updating that byte. `docker diff` will show `/large.bin` as a changed file.

Clean up:

    docker rm -f overlay-write

### Step 4: Observe and Interpret

Compare the two cases:

| Operation | Expected result |
|---|---|
| Reading `/large.bin` in container `overlay-read` | No copy-up needed for read-only access; file continues being served from `lowerdir` |
| Writing one byte to `/large.bin` in container `overlay-write` | File is copied up from `lowerdir` to `upperdir` in standard mode, then the byte is updated |
| Creating a new file in `/tmp` | File is created directly in `upperdir` |
| Writing again to a copied-up file | Writes directly to `upperdir` without repeating full-file copy-up |

You can use `docker diff` to observe container-level filesystem changes. While it does not measure exact copied-up bytes or I/O duration, it confirms which paths were modified.

If using Podman, perform the equivalent steps with `podman run`, `podman exec`, and `podman diff`. Results depend on the storage driver configured for Podman.

### Step 5: Measuring Performance Impact

To observe first-write overhead, run repeated tests on the same storage type and compare:

- Time to read a large file without writing.
- Time for the first write to a file residing only in `lowerdir`.
- Time for subsequent writes to a file already in `upperdir`.
- Writable layer size before and after copy-up.

Use fresh containers from the same image for fair comparisons. Testing a second write inside the same container targets a file that has already been copied up, so results will no longer represent a first write.

Measured results depend on kernel page cache, storage speed, file size, system load, and OverlayFS options. Never generalize performance across every environment from a single measurement.

## Reducing Copy-Up Overhead in Containerized Applications

You can limit copy-up impact through thoughtful image design and data placement:

1. **Avoid modifying large files packaged inside images unless necessary.** If the application needs to update data files, place them in a volume or bind mount.
2. **Separate mutable configuration from the image.** Use environment variables, mounted config files, or appropriate config/secret mechanisms.
3. **Place frequently written data on volumes.** Databases, uploads, logs, and caches have separate lifecycles and belong on dedicated storage.
4. **Create new files in writable directories instead of editing large template files.** If initial seed data is needed, keep templates in the image and initialize runtime data inside a volume as appropriate.
5. **Keep image layers lean.** Do not bundle build caches, logs, temp files, or large runtime datasets into release images.
6. **Evaluate workloads with large files.** Measure copy-up and I/O on real storage before tuning options.

Copy-up does not always need to be avoided. For small config files or transient state files, the cost is typically negligible. What matters is identifying large files that get modified right at container startup or independently modified by many containers.

## Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| OverlayFS copies the entire image when creating a container | OverlayFS merges lower layers with an upper layer; full image copying is unnecessary |
| Every write copies the file up again | Copy-up occurs when a lower object needs modification; once in `upperdir`, later writes use the upper copy |
| Writing one byte copies only one byte | In standard data copy-up mode, the entire lower file can be copied before modification |
| Reading a lower file also triggers copy-up | Pure reads normally do not require copy-up |
| Editing a file in a container changes the image | Changes go to the container's `upperdir`; lower image layers stay read-only |
| Deleting a lower file deletes image data | OverlayFS writes a whiteout to hide the lower file in the merged view |
| Creating an upper directory copies the entire lower subtree | Directories can merge; child files are copied up only when needed |
| The writable layer is for long-term data storage | The writable layer follows the container lifecycle; persistent data belongs in volumes or bind mounts |
| `metacopy` eliminates all copy-up costs | `metacopy` can defer data copying on metadata-only changes; editing content still triggers data copy-up |

## Key Takeaways

OverlayFS merges read-only `lowerdir` layers with a writable `upperdir`, uses `workdir` for internal operations, and presents a `merged` view to processes. In containers, image layers typically serve as `lowerdir` while the container's dedicated writable layer acts as `upperdir`.

When a file existing only in `lowerdir` needs modification, OverlayFS normally copies the file up to `upperdir` before applying edits. Consequently, the first write to a large file can cause latency, I/O, and writable layer growth proportional to the file's size. Subsequent writes target the `upperdir` copy and do not repeat copy-up. Read-only operations do not trigger copy-up; new files are created directly in `upperdir`. Whiteouts and opaque directories represent deletions or hide lower contents without modifying original image layers.

To minimize overhead and protect data, store frequently updated data in volumes or bind mounts, keep image layers read-only, and inspect your engine's actual storage driver. When analyzing performance, always distinguish a first write to a lower-layer file from subsequent writes to a file already residing in `upperdir`.
