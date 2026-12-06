# Mounting Files or Directories in Read-Only Mode

Containers often need to read configuration, certificates, resource files, or input data managed outside the image. Bind mounts allow bringing a file or directory from the host machine into the container's filesystem. When mounted in read-only mode, the application can use the data but cannot write changes through that mount. This is a useful way to protect configuration, input data, and shared directories from unintended writes.

Read-only mode has a specific scope: it applies to the declared mount. It does not automatically make the container's entire root filesystem read-only, does not prevent the host or another container from writing to the same source data, and does not replace file ownership, file access permissions, or other security mechanisms. You must clearly distinguish a read-only mount from a read-only root filesystem, and also check any nested submounts underneath.

In the chapter **Data Storage with Volumes, Bind Mounts, and tmpfs**, learners explore how to provide data to containers and manage storage lifecycles. This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice packaging, running, and securing containers, as well as managing networking, storage, resources, and deployment lifecycles.

## 1. What is a bind mount?

A bind mount maps an existing path on the host to a path inside the container. The source path resides on the filesystem of the machine running Docker Engine; the target path is where the container sees the data.

Example:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-service:1.0
~~~

In this example:

- `/srv/orders/config` is the source directory on the host.
- `/etc/orders` is the target path inside the container.
- `readonly` requires the mount to be read-only from the container's perspective.
- The application can read configuration files in `/etc/orders`, but cannot write changes through that mount.

Bind mounts are useful when data needs to be managed independently of the image, such as per-environment configuration, public CA certificates, template files, input data, or static content directories.

### 1.1. Bind mounts obscure existing contents at the target path

When mounting a directory onto a path that already contains content in the image, the contents at the target path are obscured while the mount is active. The files still reside in the image layer, but are not visible through the mount point.

For example, an image has the file `/etc/orders/default.yaml`, but the container mounts a host directory onto `/etc/orders`. In that case, the application sees the content from the host; `default.yaml` in the image is obscured if the host directory does not contain a corresponding file.

This often causes confusion when an application reports missing files after mounting. Check the contents of the source directory and select an appropriate mount target. If you only need to replace a single configuration file, mounting that exact file to the exact target file can reduce the scope of obscuration.

## 2. Mounting a directory in read-only mode

To mount a directory read-only, use the `readonly` or `ro` option in the mount syntax. Example:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-service:1.0
~~~

The application can read files in `/etc/orders`, traverse directories, and open files according to granted permissions. Operations to create, delete, rename, or write file contents through the mount will be rejected by the kernel with a read-only filesystem error or equivalent error.

You can use the short volume syntax:

~~~bash
docker run --rm \
  -v /srv/orders/config:/etc/orders:ro \
  example/orders-service:1.0
~~~

The `:ro` part sets the bind mount to read-only mode. Neither example makes the source directory on the host read-only. Other users or processes on the host can still modify the data if host permissions allow.

### 2.1. Use --mount or -v?

Docker supports both `--mount` and `--volume` (abbreviated `-v`) syntaxes. Both syntaxes can create read-only bind mounts, but they handle nonexistent source paths differently:

| Characteristic | --mount | -v or --volume |
|---|---|---|
| Mount type declaration | Explicitly states `type=bind` | Infers bind mount from the host path |
| Read-only | Uses `readonly` or `ro` | Uses `:ro` suffix |
| Nonexistent source | Fails with an error by default | May automatically create the source directory |
| Option extensibility | Clear key-value syntax | Concise, readable syntax |
| Suitable for | Deployment scripts needing path error control | Short commands or familiar configurations |

For production configurations, `--mount` is usually clearer and avoids accidentally creating host directories when a path is mistyped. When using `-v`, if the source path is wrong, Docker can create an empty directory and mount it into the container; the application then reports missing configuration when the real cause is an incorrect source path.

### 2.2. Checking the source path

With `--mount type=bind`, the source must exist on the machine running Docker Engine. If the directory or file does not exist, the command usually fails instead of automatically creating the source.

Check before running:

~~~bash
test -d /srv/orders/config
test -f /srv/orders/config/app.yaml
~~~

In CI environments or deployment scripts, verify the path type, contents, and read permissions before creating the container. This helps catch file-vs-directory mix-ups or incorrect paths earlier.

## 3. Mounting a single file in read-only mode

You can mount a single configuration file onto a file path inside the container:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/orders/config/app.yaml,dst=/etc/orders/app.yaml,readonly \
  example/orders-service:1.0
~~~

The application reads `/etc/orders/app.yaml` from the source file on the host. Write, truncate, or content replacement operations through this mount are disallowed.

Example with `-v` syntax:

~~~bash
docker run --rm \
  -v /srv/orders/config/app.yaml:/etc/orders/app.yaml:ro \
  example/orders-service:1.0
~~~

### 3.1. Source and target must match in type

When mounting a file, the source path must be a file and the target path must match a file location inside the container. If the target path is a directory or Docker creates a directory because the source was misdeclared with `-v` syntax, the application may receive a different structure than expected.

For file mounts, use `--mount` and verify the source file exists before running. Check the image to see whether the parent directory at the target path already exists. Do not mount a file onto a directory where the application expects a configuration file.

### 3.2. Updating files on the host can affect the application

A bind mount reflects data from the source path on the host. If an operator updates the source file, the container may see the new content depending on how the application opens and reads files. Some applications only read configuration at startup, so a reload or restart is needed to apply changes.

If the host replaces a file by writing a new file and performing an atomic rename, a single-file mount may continue referencing the old inode instead of switching to the new file at that path. Behavior depends on the file update method and filesystem. For configuration needing controlled updates, test the file replacement method and the application's reload mechanism; mounting the entire configuration directory is often easier for managing file versions in many cases.

## 4. Read-only mount vs. read-only root filesystem

Docker has a `--read-only` option to make the container's root filesystem read-only. This has a broader scope than an individual read-only mount.

Combined example:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-service:1.0
~~~

In this example:

- `--read-only` makes the container's root filesystem read-only.
- `/tmp` is a dedicated tmpfs provided for the application to write temporary data.
- `/etc/orders` is a read-only bind mount containing configuration.
- Other writable paths need to be explicitly designed and mounted.

If the application needs to write logs, caches, PID files, or working data, identify the exact locations and provide dedicated volumes or tmpfs. Do not switch the entire root filesystem to writable just to fix one temporary directory when a narrower writable mount can be provided.

### 4.1. Scope matrix

| Configuration | Root Filesystem | Config Mount | Other Data Mounts |
|---|---|---|---|
| Read-only bind mount | Writable by default | Read-only | Per separate configuration |
| `--read-only` | Read-only | Per mount configuration | Per mount configuration |
| `--read-only` with read-only bind | Read-only | Read-only | Must explicitly declare writable mounts if needed by the app |

A read-only root filesystem does not automatically make all bind mounts read-only. A separate mount can still be configured writable if the runtime allows it. Conversely, a read-only bind mount does not prevent the application from writing to other locations in the root filesystem if the root filesystem remains writable.

### 4.2. Providing temporary writable space with tmpfs

If the application needs to write temporary data that does not need to persist after the container stops, tmpfs can be suitable:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-service:1.0
~~~

tmpfs resides in host memory via the kernel mechanism and may use swap depending on system configuration. tmpfs data disappears when the mount or container ends; do not use it for data that needs long-term persistence.

## 5. File access permissions still apply

A read-only mount controls write capability through the mount, but does not automatically grant read permission. Processes inside the container must still pass Unix permission checks, ACLs, and host security policies.

For example, a file has mode `0600` and is owned by UID `1000` on the host. If the application in the container runs under a different UID, it may not be able to read the file even though the mount is `readonly`. Similarly, directories require execute permission for a process to traverse the path.

Check permissions on the host:

~~~bash
ls -ld /srv/orders/config
ls -l /srv/orders/config
stat /srv/orders/config/app.yaml
~~~

Run the application with the matching UID/GID:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-service:1.0
~~~

Do not change permissions to `0777` merely to work around permission denied errors. Grant minimal read and directory traverse permissions for the application's actual UID/GID.

### 5.1. User namespaces and UID/GID mapping

If Docker uses user namespace remapping or rootless mode, the UID/GID seen inside the container may be mapped to a different UID/GID on the host. A file owned by UID `10001` inside the container does not necessarily correspond to UID `10001` on the host.

When a mount is read-only, writes are blocked at the mount level, but read permissions still depend on UID/GID mapping, mode bits, ACLs, and host policies. If you encounter permission denied, check the process's actual user, user namespace configuration, and permissions on the source path.

### 5.2. SELinux and security labels

On hosts with SELinux enabled, standard Unix permissions may not be enough. The SELinux label of the source file or directory must allow the container to read the data. Docker supports relabel options such as `z` or `Z` in bind volume syntax in some environments.

Relabel options can change labels on the host; do not add them indiscriminately to shared or system directories. Follow the platform's SELinux policy and only relabel data dedicated to the container. `readonly` mode does not automatically bypass an SELinux denial.

## 6. Submounts and nested mounts inside the source directory

A source directory on the host may contain another mount point. For example, `/srv/data` has a child filesystem mounted at `/srv/data/archive`. When bind mounting `/srv/data` into a container, behavior for submounts depends on recursive bind configuration and the kernel.

By default, bind mounts may include submounts recursively. Setting the parent mount as `readonly` does not always guarantee every nested submount underneath also becomes read-only across all kernel versions.

With Docker supporting the `bind-recursive` option, you can require submounts to also be read-only:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/data,dst=/data,readonly,bind-recursive=readonly \
  example/data-reader:1.0
~~~

Recursive read-only mode requires Linux kernel 5.12 or later. On older kernels, there is no guarantee submounts can be remounted read-only as requested; depending on Docker version and how mounts are configured, the operation may fail or submounts may retain their own state. Check the kernel version and Docker documentation in use.

Common `bind-recursive` values in Docker include:

| Value | Meaning |
|---|---|
| `enabled` | Includes submounts with default recursive behavior |
| `disabled` | Does not bring submounts into the bind mount |
| `writable` | Includes submounts and retains their writable state |
| `readonly` | Includes submounts and requires them to be read-only |

Do not choose `writable` when the goal is to protect the entire data tree from writes. If the source contains submounts, decide explicitly whether they need to be brought into the container and inspect each mount point after startup.

### 6.1. Inspecting nested mounts

On a Linux host, you can inspect related mounts with:

~~~bash
findmnt -R /srv/data
~~~

Inside the container, check the mount table:

~~~bash
cat /proc/self/mountinfo
~~~

Tools displaying mount state can differ between host and container. Confirm both the parent mount and submounts, especially when the container reads data spanning multiple filesystems or nested volumes.

## 7. Configuring read-only mounts with Docker Compose

Compose supports declaring bind mounts in short or long syntax. The short syntax can use the `:ro` suffix:

~~~yaml
services:
  orders:
    image: example/orders-service:1.0
    volumes:
      - ./config:/etc/orders:ro
~~~

The long syntax clearly expresses source, target, and the `read_only` attribute:

~~~yaml
services:
  orders:
    image: example/orders-service:1.0
    volumes:
      - type: bind
        source: ./config
        target: /etc/orders
        read_only: true
        bind:
          create_host_path: false
~~~

`create_host_path: false` tells Compose not to automatically create the source directory if it does not exist yet. This option helps catch misconfigurations earlier. Verify that your Compose version supports this attribute.

### 7.1. Mounting a single configuration file

~~~yaml
services:
  orders:
    image: example/orders-service:1.0
    volumes:
      - type: bind
        source: ./config/app.yaml
        target: /etc/orders/app.yaml
        read_only: true
        bind:
          create_host_path: false
~~~

When mounting a file, the source must be an existing file and the target must be the file path expected by the application. If the target is obscured by another mount or the parent directory does not match, the application may fail to start.

### 7.2. Combining with a read-only root filesystem

~~~yaml
services:
  orders:
    image: example/orders-service:1.0
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - type: bind
        source: ./config
        target: /etc/orders
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: orders-data
        target: /var/lib/orders

volumes:
  orders-data:
~~~

In this example, the root filesystem and configuration directory are read-only. The data volume remains mounted with default write permissions so the application can store persistent data; tmpfs provides temporary writable space. If the volume data only needs to be read, you can declare the volume mount with `read_only: true`.

## 8. Read-only with named volumes

Read-only mode is not limited to bind mounts. Named volumes can also be mounted read-only:

~~~bash
docker run --rm \
  --mount type=volume,src=shared-config,dst=/etc/shared,readonly \
  example/config-reader:1.0
~~~

Named volumes are managed by Docker and are typically used for data persisting across container lifecycles. When data from a volume only needs to be read, mounting it `readonly` prevents the application from writing through that mount.

However, another container can mount the same volume in writable mode, and host administrative processes can also alter data in the storage area. Read-only only restricts the current container's mount; it does not turn the volume into an immutable data store.

## 9. What does a read-only mount protect, and what does it not protect?

A read-only mount helps protect the integrity of source data against writes originating through the mount inside the container. For example, an application with a bug that mistakenly writes to a config file will receive an error instead of modifying host contents.

It does not provide confidentiality. Processes can still read any contents permitted by file permissions. If sensitive data needs protection from reading, control who can mount and read the data, use a secret manager, and restrict users and filesystem permissions.

It also does not protect the source from:

- Users or processes with write permissions on the host.
- Another container mounting the same source in writable mode.
- Another writable mount pointing to the same data.
- Administrators or privileged processes capable of modifying mounts or filesystems.
- Other write channels that do not pass through the read-only mount.

Therefore, a read-only mount is a write-control layer inside a container, not a system-wide immutability mechanism.

### 9.1. Privileged containers and mount administration capabilities

Normally, an unprivileged container cannot arbitrarily remount a bind mount as writable. However, a container with special privileges—such as `--privileged` or mount administration capabilities within an applicable scope—can alter isolation assumptions. Never grant `--privileged` or `CAP_SYS_ADMIN` merely so an application can access files.

If a workload needs to protect important data, combine read-only mounts with non-privileged user configuration, dropping unnecessary capabilities, seccomp, and host policies. At the same time, protect the data source on the host with filesystem permissions and administrative procedures.

### 9.2. One read-only mount does not make another mount read-only

Suppose the same source directory `/srv/config` is mounted into `/etc/config` as `readonly`, but is also mounted into `/mnt/config` with write access. Processes can modify the data through the writable path if filesystem permissions allow. Therefore, inventory all mounts pointing to the same source and overlapping paths.

Similarly, a subdirectory mounted separately in writable mode can create a write path into the data tree even if the parent directory is `readonly`. Inspect the entire mount table instead of checking only a single mount point.

## 10. Verifying the mount is actually read-only

After the container starts, inspect the runtime configuration instead of trusting only the deployment command.

### 10.1. Viewing mount details with docker inspect

~~~bash
docker inspect -f '{{range .Mounts}}{{println .Source .Destination .RW}}{{end}}' orders
~~~

The mount's `RW` field is typically `false` when read-only and `true` when writable. Check the right container and the right destination; a container can have multiple mounts with different modes.

### 10.2. Checking mount options inside a Linux container

~~~bash
docker exec orders cat /proc/self/mountinfo
~~~

The mount table provides mount point details and related options. You can use `findmnt` if the image includes that tool:

~~~bash
docker exec orders findmnt /etc/orders
~~~

In the output, verify the `ro` status and any related submounts. The `mountinfo` output structure is quite detailed; do not simply search for the string `ro` anywhere without identifying the exact mount line.

### 10.3. Testing a write operation in a test environment

You can verify the application cannot write to the mount by running a test in a test environment:

~~~bash
docker exec orders sh -c 'touch /etc/orders/.readonly-check'
~~~

This command is expected to fail when the mount is truly read-only and the process has no other write path to the same data. If the command succeeds, stop testing and review mount configuration, nested mounts, and special container privileges. Only perform write tests on permitted test paths; if the command succeeds unexpectedly, remove the test file and investigate before deploying.

Do not run write tests on real configuration files. Checking with `docker inspect` and `mountinfo` is usually sufficient to verify the configuration without altering data.

## 11. Common errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Application reports file not found after mounting directory | Bind mount obscures existing contents in the image | Check source directory and target; mount the exact file or directory needed |
| Container sees an empty directory | Used `-v` with wrong or nonexistent source, so Docker created a directory | Use `--mount`, verify source before running |
| Application cannot read file | UID/GID, mode bits, ACL, or SELinux disallow reading | Check process user and host permissions |
| Application fails to write file | Mount is `readonly` or root filesystem is `readonly` | Identify where writes are needed; provide a dedicated volume/tmpfs if appropriate |
| Subdirectory is still writable | Submount was not switched to read-only or another writable mount exists | Check `findmnt` and `bind-recursive` |
| File replaced on host, but app still reads old content | App holds an open file descriptor or file mount points to old inode | Reload/restart or mount the directory and update per procedure |
| Compose automatically creates source directory | Used short syntax or default `create_host_path` | Use long syntax with `create_host_path: false` when supported |
| Container can read data it should not see | Read-only does not restrict read permissions | Narrow the source, file permissions, and who is allowed to mount |

## 12. Example read-only configuration deployment

Suppose the `orders-service` application needs to read two configuration files from the host and write operational data to a named volume. The root filesystem does not need writes, but the application needs `/tmp` to create temporary files.

Docker Compose:

~~~yaml
services:
  orders:
    image: example/orders-service:1.0
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - type: bind
        source: ./config
        target: /etc/orders
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: orders-data
        target: /var/lib/orders
    restart: unless-stopped

volumes:
  orders-data:
~~~

This design has three areas with distinct purposes:

- The image root filesystem is read-only, helping prevent unintended modifications.
- The `/etc/orders` directory is read-only, holding configuration managed outside the image.
- `/var/lib/orders` is a writable named volume for storing application data.
- `/tmp` is a tmpfs for temporary data and is discarded when the container stops.

Before deploying, ensure the `config` directory exists and UID/GID `10001` has read permission on the files. The named volume needs to be initialized with appropriate write permissions. If the application writes logs to stdout/stderr, there is no need to provide a separate log directory inside the container.

## 13. Read-only mount design workflow

1. Identify which files or directories the application only needs to read.
2. Identify the exact source path on the host or named volume.
3. Choose a target path that does not obscure necessary contents in the image.
4. Use `--mount` with `readonly` to explicitly declare the mount type and access mode.
5. Verify the source exists and is the correct type (file/directory) before running.
6. Check UID/GID, mode bits, ACLs, and SELinux so the application can read.
7. Check submounts, overlapping mounts, and other writable paths.
8. If the application needs to write, provide a dedicated volume or tmpfs at the right location.
9. Use `docker inspect` and `mountinfo` to verify the actual mounts.
10. Test in a production-like environment and document the configuration.

## 14. Pre-release checklist

- Mount source has the correct path and exists on the Docker Engine machine.
- Files are mounted to file targets; directories are mounted to appropriate directory targets.
- Mount is declared `readonly` or `:ro`.
- Essential default files in the image are not accidentally obscured.
- Application runs under a UID/GID with read permissions to the data.
- SELinux or ACLs do not block legitimate access.
- Submounts are handled as required and supported by the kernel.
- No other writable mount opens a write path to the same data.
- Read-only root filesystem is evaluated separately from read-only mounts.
- Necessary writable areas are provided via narrow-scoped volumes or tmpfs.
- No sensitive data is mounted beyond application needs.
- `docker inspect` and `mountinfo` confirm the intended state.

## 15. Concluding principles

Mounting files or directories in read-only mode limits a workload's write access to data provided from outside the image. Use `--mount` with `readonly` or `-v` with the `:ro` suffix; verify source, target, and read permissions; and check submounts and other writable paths. When you need to restrict the entire container filesystem, combine `--read-only` and provide separate volumes or tmpfs for locations that genuinely need writes.

A read-only mount protects data from writes through that mount in a standard container. It does not make data confidential, does not prevent the host or another container from modifying the source, and does not replace filesystem permissions or other isolation mechanisms. Good design combines narrow mounts, non-privileged users, least-privilege read permissions, and runtime configuration checks before release.
