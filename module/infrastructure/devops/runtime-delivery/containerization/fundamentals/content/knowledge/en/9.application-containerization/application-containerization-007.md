# Identifying Temporary Directories and Application Paths Requiring Write Permissions

In the chapter **Preparing Applications to Run Properly in Containers**, applications must be configured to write data only to clearly defined locations. When containers run with a read-only filesystem, an unprivileged user, or separately mounted volumes, improper write paths can cause the application to fail on startup, fail to create caches, or lose data when the container is replaced.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on classifying temporary directories, persistent application data, and paths requiring write permissions; then mapping them to the writable layer, tmpfs, bind mounts, or volumes.

After this lesson, learners will be able to:

- Distinguish temporary directories, caches, logs, stateful data, and configuration files.
- Identify paths an application may need to write to at run time.
- Understand the roles of TMPDIR, /tmp, /var/tmp, /run, /var/cache, and application data directories.
- Set owner, group, and permissions appropriate for the UID/GID running the application.
- Prepare a Dockerfile to create writable directories and run as an unprivileged user.
- Configure --read-only, --tmpfs, bind mounts, and volumes according to data lifecycle.
- Troubleshoot permission errors and verify application operation with a read-only root filesystem.

## 1. Why Must Write Paths Be Identified Before Packaging?

Applications are typically developed on personal machines with broad write permissions. When running in a container, the filesystem, user, and mounts may differ from the development environment:

- The image provides shared filesystem layers in read-only mode.
- The container typically has its own writable layer, but data inside it is tied to the container's lifecycle.
- The application may run under a non-root UID/GID.
- Some deployments set the root filesystem to read-only.
- Specific directories may be mounted from the host, a volume, or tmpfs, obscuring content already in the image.

If the application attempts to write to a path without permission, the operating system returns errors such as Permission denied or Read-only file system. Errors may surface at startup, upon receiving the first request, or only when a rarely used feature is exercised.

Before creating the image, answer three questions:

1. What types of data does the application need to write?
2. How long does each type of data need to persist, and must it survive container removal?
3. Which UID/GID does the process run under, and which mount grants write permissions to that path?

Proper classification helps avoid writing durable data into temporary locations while minimizing write access on the application's filesystem.

## 2. Classifying Data by Lifecycle

Not every file created by an application has the same storage requirements. They can be divided into the following groups:

| Data Type | Examples | Suitable Lifecycle | Common Location |
|---|---|---|---|
| Temporary files | In-flight upload files, intermediate files | Short, deletable after operation | /tmp, dedicated temp directory, or tmpfs |
| Runtime state | PID files, Unix sockets, runtime session info | Tied to process or run | /run or dedicated runtime directory |
| Cache | Package cache, computation cache | Regenerable | /var/cache or cache mount |
| Logs | Application logs, audit logs | Collected per policy | stdout/stderr or volume/log service |
| Stateful data | Database files, user files, business data | Must survive container replacement | Volume or external storage service |
| Configuration | Config files, public certificates | Usually read-only, varies by environment | Image or read-only mount |
| Secrets | Tokens, private keys, passwords | Provisioned per environment and revocable | Secret manager or secret mount |

A useful principle is: **regenerable data should be treated as temporary; business data that must persist must have storage with a lifecycle independent of the container**.

Do not write databases, user files, or critical data into the writable layer expecting them to survive container replacement. Likewise, do not use persistent volumes for every temporary file, as that can accumulate unnecessary data.

## 3. Common Temporary Directories on Linux

### /tmp

/tmp is the standard location for temporary files. Applications, libraries, or system tools may use it to create intermediate files, sockets, or short-lived content.

Common characteristics:

- Multiple users may need to create files in this directory.
- Directory permissions are typically 1777: all users can create files, while the sticky bit prevents users from deleting or renaming another user's files.
- Data may be cleaned up according to OS or runtime environment policy.
- Never assume files in /tmp survive restarts or subsequent container creations.

In a container, /tmp may reside on the writable layer if not mounted separately. You can mount tmpfs at /tmp so temporary data lives in the host/VM memory and is not written to the writable layer in the usual way.

### /var/tmp

/var/tmp is typically meant for temporary files that may need to persist longer than /tmp. However, exact cleanup policies depend on the OS and how the image is configured.

In a container, /var/tmp does not automatically become persistent storage either. If the directory sits on the writable layer, data is still lost when the container is removed. If the application needs files to survive container replacement, mount a volume or use an appropriate storage system.

### /run

/run typically holds runtime data such as PID files, Unix sockets, service state, or information valid only for the current boot/run. On many Linux systems, the host's /run is a temporary filesystem, but inside a container this location depends on the image and runtime mount configuration.

Do not assume /run in every container is already mounted as tmpfs. Inspect the actual mounts. Files in /run are generally not business data requiring backup.

### /var/cache

/var/cache is typically meant for caches managed by applications or packages. Caches improve speed but can usually be regenerated.

If a cache is large, it can be placed on a dedicated volume with a cleanup policy or use a cache mount during build time. Avoid letting caches grow unboundedly in the container's writable layer.

### Dedicated Application Temporary Directory

An application may use a dedicated directory such as /var/tmp/myapp, /tmp/myapp, or a path configured via TMPDIR.

Example:

~~~dockerfile
ENV TMPDIR=/tmp/myapp
RUN install -d -o 10001 -g 10001 -m 0700 /tmp/myapp
~~~

When the application runs as an unprivileged user, ensure that user has permission to create files in the directory. If the directory serves only one application user, mode 0700 may be more appropriate than the broad permissions of /tmp.

## 4. Environment Variables Controlling Temporary Directories

Many runtimes and libraries use environment variables to determine where temporary files are created:

- TMPDIR is commonly used by many Unix programs and libraries.
- TMP and TEMP are common in certain runtimes or cross-platform tools.
- Some frameworks have separate settings for upload temp, cache, or intermediate files.

Not every program honors the same environment variables. Check the runtime, framework, and libraries your application uses.

Dockerfile example:

~~~dockerfile
ENV TMPDIR=/tmp/app-tmp
RUN install -d -o 10001 -g 10001 -m 0700 /tmp/app-tmp
~~~

If the temporary directory is mounted using tmpfs at run time, the mount must target the exact path /tmp/app-tmp. Otherwise, the application may continue writing to the path on the writable layer.

When using tmpfs, choose a size sufficient for the workload. If temporary files exceed the limit, write operations can fail. Data in tmpfs also consumes memory resources of the container environment.

## 5. Identifying Paths the Application Needs to Write To

To find paths needing write permissions, inspect the application feature by feature rather than looking only at the Dockerfile.

Common places to examine:

- File upload or export directories.
- Framework, runtime, or package cache directories.
- Directories for temporary files created during request processing.
- Log directories if the application writes logs to files.
- Directories containing embedded databases or stateful data.
- Runtime directories holding sockets, PID files, or lock files.
- Home directory if libraries write configs, caches, or credentials there.
- Current working directory if the application uses relative paths.

You can inspect in the development environment:

~~~bash
grep -R -nE '(/tmp|/var/tmp|/var/cache|/var/lib|/run|HOME|TMPDIR)' .
~~~

This search command is only an initial hint; paths may be generated dynamically or configured from environment variables. Check logs, runtime documentation, and test features that write files.

A practical approach is running the application with a read-only filesystem in a test environment. When a feature attempts to write to an unauthorized location, the error surfaces clearly. Then add the right mount or adjust the path.

## 6. Directory Ownership and Permissions

Linux controls file access based on UID, GID, mode bits, and additional mechanisms like ACLs. A directory existing does not mean the application process can write to it.

### UID and GID

A container can run its process using a user declared in the Dockerfile:

~~~dockerfile
USER 10001:10001
~~~

UID 10001 and GID 10001 are example numeric user/group identifiers. The image does not strictly need a matching username in /etc/passwd for the kernel to enforce file permissions based on UID/GID, though some applications need to look up a username or home directory and may require creating the user/group in the image.

Directory ownership must match the actual user running the process. If the directory belongs to root and only grants write permission to the owner, a UID 10001 process cannot create files there.

### Mode Bits

Basic permissions:

- r permits reading.
- w permits writing file contents; for directories, write combined with execute permits creating, deleting, or renaming entries.
- x permits executing files; for directories, permits traversing and accessing entries when permissions allow.

Commonly used modes:

| Mode | Common Meaning |
|---|---|
| 0755 | Owner read/write/execute; group and others read/execute |
| 0750 | Owner full access; group read/execute; others no access |
| 0700 | Owner only |
| 0770 | Owner and group have access |
| 1777 | Any user can create files; sticky bit restricts deleting others' files |

Do not set 0777 on every directory simply to avoid permission errors. Grant least privilege to the UID/GID or group that actually needs access.

### Creating Directories with Explicit Owner and Mode

Directories can be prepared in the Dockerfile:

~~~dockerfile
RUN install -d \
    -o 10001 \
    -g 10001 \
    -m 0750 \
    /var/lib/myapp \
    /var/log/myapp
~~~

The install -d command creates directories and sets owner, group, and mode. Ensure the command executes at a stage that has permission to change ownership, usually before switching to an unprivileged user.

Another approach uses mkdir and chown:

~~~dockerfile
RUN mkdir -p /var/lib/myapp /var/log/myapp \
    && chown -R 10001:10001 /var/lib/myapp /var/log/myapp \
    && chmod 0750 /var/lib/myapp /var/log/myapp
~~~

Avoid running chown -R across the entire filesystem or large unnecessary directories. Change ownership only on paths the application needs to write to.

## 7. Designing a Dockerfile for an Application Running as an Unprivileged User

A Dockerfile can create required writable directories first, then switch to an unprivileged user:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY --chown=0:0 . /app

RUN install -d -o 10001 -g 10001 -m 0750 \
    /var/lib/myapp \
    /var/log/myapp \
    /tmp/myapp

ENV HOME=/home/myapp
ENV TMPDIR=/tmp/myapp

RUN install -d -o 10001 -g 10001 -m 0750 /home/myapp

USER 10001:10001
CMD ["python", "app.py"]
~~~

In the example:

- Application code in /app is owned by root and does not need to be modified at run time.
- Stateful data is written to /var/lib/myapp.
- Log files, if the application truly must write files, are placed in /var/log/myapp.
- Application temporary files are placed in /tmp/myapp.
- The home directory is explicitly declared.
- The process runs as UID/GID 10001.

If the application writes logs to stdout/stderr, the separate log directory can be omitted and handled by the log collection system. The final configuration must reflect the application's actual behavior.

### Using COPY --chown

COPY --chown sets owner/group for copied files:

~~~dockerfile
COPY --chown=10001:10001 ./public /app/public
~~~

This is useful when the application needs to read or write a directory copied into the image. However, avoid granting the application write access to all source code unnecessarily. Application code and runtime data should be separated into distinct paths.

## 8. Running with a Read-Only Root Filesystem

The --read-only option sets the container's root filesystem to read-only mode:

~~~bash
docker run -d \
  --name app \
  --read-only \
  myapp:1.0
~~~

The application may still need to write data. In that case, supply writable mounts for the exact paths needed.

Example:

~~~bash
docker run -d \
  --name app \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

In the example:

- The container's root filesystem is read-only.
- /tmp is a size-limited tmpfs with permissions suitable for a shared temp directory.
- /var/lib/myapp is a volume that can persist data across container replacements.

If the application needs to write to /run, /var/cache/myapp, or another path, determine its lifecycle clearly and mount an appropriate tmpfs or volume. Do not make the entire root filesystem writable just because a library needs to create temporary files.

A read-only root filesystem helps limit unexpected modifications and reduces the ability to write files in system paths. It does not automatically protect data on volumes or bind mounts; those mounts still need their own permissions and security policies.

## 9. Choosing tmpfs, Writable Layer, Bind Mount, or Volume

Each storage mechanism has a different lifecycle and management model:

| Mechanism | Characteristics | Suitable For |
|---|---|---|
| Writable layer | Tied to container; changes lost when container is removed | Experimentation or temporary data not needing retention |
| tmpfs | Stored in host/VM memory; not persistent across appropriate lifecycle boundaries | Temporary files, short-lived sensitive data, runtime scratch |
| Bind mount | Maps a specific host path into the container | Development source code, host-managed files, fixed-path data |
| Named volume | Docker manages lifecycle and storage location | Application data needing to survive container replacements |

### Writable Layer

The writable layer is convenient because no mounts need to be declared. However, data is tied to the container. If the container is removed and recreated from the image, changes in the old layer do not carry over to the new container.

### tmpfs

tmpfs is suited for temporary data. Data is usually stored in memory and does not persist like long-lived volume data. tmpfs size should be capped; if the application creates large files, account for memory consumption and the risk of running out of space.

Example:

~~~bash
docker run --rm \
  --tmpfs /tmp/app-tmp:rw,nosuid,nodev,size=128m,uid=10001,gid=10001,mode=0700 \
  myapp:1.0
~~~

The mount path must match TMPDIR or the path the application actually uses. If the application needs to execute binaries from the temp directory, the noexec option will cause that operation to fail; add noexec only when compatible with the application.

### Bind Mount

A bind mount takes a path from the host:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

Processes inside the container access data at /var/lib/myapp, while actual data resides at /srv/myapp-data on the host. Host UID/GID and permissions must allow the container's UID/GID to access it.

A bind mount can obscure content already present at the destination path in the image. If the image pre-creates /var/lib/myapp with owner 10001, mounting a host directory owned by root onto it can change the application's write permissions. Prepare the source directory's owner/mode on the host.

### Named Volume

A named volume has a lifecycle independent of containers:

~~~bash
docker volume create myapp-data
docker run -d \
  --name app \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

Volumes are appropriate for data that must survive container replacements. However, ownership inside the volume must still match the user running the application. Plan backups, restores, migrations, and retention for important data.

## 10. Permissions When Mounting Volumes and Bind Mounts

A common mistake is creating a directory with owner 10001 in the Dockerfile, but then mounting a volume or bind mount onto that exact path at run time. The mount can hide the image's contents at the destination path, and access permissions depend on the mounted data.

With bind mounts:

- Check owner/group of the host directory.
- Compare against the container process's UID/GID.
- Check mode bits, ACLs, and host security policies.
- Do not assume a username inside the container has the same UID as that username on the host.

With named volumes:

- A new volume may be initialized from the image directory's contents depending on Docker behavior and mount options.
- An existing volume with data preserves its current owner/mode.
- Do not assume Docker automatically resets permissions to match Dockerfile USER on every volume mount.
- A dedicated permission initialization step may be needed, while avoiding running containers with broader root privileges than necessary just to change ownership.

In rootless Docker or user namespace remapping environments, container UID/GID may map to a different UID/GID on the host. When troubleshooting permissions, examine both the identity inside the container and how the runtime maps it to the host.

## 11. Home Directory and Runtime Configuration Files

Many libraries write caches or configuration into the home directory. If a Dockerfile switches to an unprivileged user without creating a home directory or setting HOME, the application may:

- Fail to locate a home path.
- Fail to create caches or config files.
- Write to an unintended default location.
- Fail when a library attempts to create subdirectories.

Example:

~~~dockerfile
RUN install -d -o 10001 -g 10001 -m 0750 /home/myapp
ENV HOME=/home/myapp
USER 10001:10001
~~~

If the application does not need to write to home, HOME can be set to a read-only location or caches configured into a separate directory. Do not grant write permission across all of /home or /root merely to resolve a single library error.

Secrets and credentials should be supplied via appropriate runtime or platform mechanisms, not stored in the image's home directory. If the application needs sensitive config files, use a secret mount or secret manager and restrict read permissions.

## 12. Logs and Diagnostic Data

In containers, the simplest way to collect logs is writing to stdout and stderr. The Docker logging driver or orchestration platform can collect these streams.

If the application is forced to log to files:

- Choose a dedicated log directory.
- Grant write permissions to the exact UID/GID.
- Define rotation and size limits.
- Mount a volume or use a log collector if files must be preserved.
- Avoid writing logs into the source code directory or a read-only root filesystem.

Crash dumps, profiles, or trace files must also be classified. Some files are only needed during an investigation; others must be retained for post-mortem analysis after the container stops. Choose tmpfs, volumes, or artifact collection mechanisms accordingly.

## 13. Hands-On: Running an Application with Controlled Write Paths

Suppose an application needs to:

- Read code from /app.
- Create temporary files in /tmp/myapp.
- Write business data in /var/lib/myapp.
- Run under UID/GID 10001.

Illustrative Dockerfile:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY --chown=0:0 . /app

RUN install -d -o 10001 -g 10001 -m 0700 /tmp/myapp \
    && install -d -o 10001 -g 10001 -m 0750 /var/lib/myapp

ENV TMPDIR=/tmp/myapp
ENV APP_DATA_DIR=/var/lib/myapp

USER 10001:10001
CMD ["python", "app.py"]
~~~

Build the image:

~~~bash
docker build -t myapp:1.0 .
~~~

Run with a read-only root filesystem and data mounts:

~~~bash
docker volume create myapp-data
docker run -d \
  --name myapp \
  --read-only \
  --tmpfs /tmp/myapp:rw,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

In a real environment, ensure the myapp-data volume has write permissions matching UID/GID 10001. If the volume already exists with incorrect ownership, handle data and permissions through a safe procedure before running the application.

Verify the user and paths:

~~~bash
docker exec myapp id
docker exec myapp sh -c 'printf test > "$TMPDIR/probe"'
docker exec myapp sh -c 'printf test > "$APP_DATA_DIR/probe"'
~~~

These check commands require a shell in the image. If the runtime image lacks a shell, use dedicated diagnostic tools or add a debug target with the necessary utilities. Do not add a shell to the production image solely for a one-off check.

Verify data persists across container replacement:

~~~bash
docker rm -f myapp
docker run -d \
  --name myapp \
  --read-only \
  --tmpfs /tmp/myapp:rw,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 \
  --mount type=volume,src=myapp-data,dst=/var/lib/myapp \
  myapp:1.0
~~~

Files in /var/lib/myapp reside on a named volume and can survive container replacement. Files in /tmp/myapp belong to tmpfs and are not treated as durable data.

## 14. Methodology for Debugging Permission Errors

When an application reports Permission denied or Read-only file system, check in order:

1. Read logs to identify the exact path being written to.
2. Identify the actual UID/GID of the process.
3. Inspect owner, group, and mode of the target directory.
4. Check whether the path is a mount point and whether the mount is read-only or read-write.
5. Determine whether the data should be temporary or persistent.
6. Check TMPDIR, HOME, working directory, and framework configuration.
7. Check user namespaces, rootless mode, ACLs, or security policies if standard permissions appear valid.
8. Re-run the exact failing feature after changing configuration.

Useful diagnostic commands:

~~~bash
docker inspect --format '{{.Config.User}}' myapp
docker inspect --format '{{json .Mounts}}' myapp
docker exec myapp id
docker exec myapp ls -ld /tmp /tmp/myapp /var/lib/myapp
docker exec myapp printenv HOME TMPDIR APP_DATA_DIR
~~~

`docker exec` commands only work when the container is running and the image contains the corresponding tools. If the container has stopped, use `docker inspect`, `docker logs`, or create an appropriate debug environment.

## 15. Common Misconceptions

**"Containers have a writable layer, so applications can write anywhere."** Write access still depends on owner, permissions, mounts, and read-only filesystem settings.

**"/tmp is always preserved across restarts."** /tmp holds temporary data. Data can be cleaned up or lost when the container is removed, especially when mounted with tmpfs.

**"/var/tmp is always a persistent volume."** Directory names do not determine data lifecycle. If located in the writable layer, data remains tied to the container.

**"Setting USER is enough for the application to run."** Home directories, temp directories, and writable paths must be prepared with appropriate owner/mode before switching users.

**"COPY --chown makes subsequently mounted volumes have the same owner."** COPY --chown only sets ownership for files in the image. Bind mounts or volumes carry their own data and can obscure content at the destination path.

**"Using chmod 777 is a safe fix for permissions."** Broad permissions for all users increase risk. Grant permissions only to the required UID/GID or group.

**"--read-only prevents the application from writing any data."** The root filesystem is read-only, while mounts configured as read-write such as tmpfs or volumes remain writable.

**"tmpfs is a place to store long-term data."** tmpfs suits temporary data and consumes memory resources. Data requiring retention must go on volumes or durable storage systems.

## 16. Comprehension Check

Explain or walk through the following scenarios:

1. An application runs as UID 10001 but cannot create files in /var/lib/app. Which directory attributes should be checked?
2. An application writes temporary upload files to /tmp, then moves them to /var/lib/app. Which mechanisms should mount these two paths if upload files are only needed during processing while final data must persist?
3. The Dockerfile creates /var/lib/app with owner 10001, but running with a host bind mount onto the same path causes permission denied. Why?
4. Why must TMPDIR match the mounted tmpfs path?
5. An application runs fine with a writable root filesystem but fails with --read-only. How do you identify which paths still require write access?
6. A container is removed and recreated. Which data remains in a named volume and which data is lost if stored only in the writable layer or tmpfs?
7. When using rootless Docker or user namespace remapping, why can the UID/GID visible inside the container differ from the owner seen by the host?
8. Why should chmod 777 not be applied across the entire application directory to fix permission errors?

## 17. Takeaways

- Classify temporary files, runtime state, caches, logs, and business data by lifecycle before selecting write paths.
- /tmp, /var/tmp, /run, and /var/cache serve different purposes; directory names do not themselves dictate data persistence.
- Check TMPDIR, HOME, working directory, and runtime/framework-specific settings to locate where the application writes files.
- UID/GID, owner, group, mode, and mount options must allow the right application user to write to the right path.
- Create directories and set owner/mode in the Dockerfile before switching to an unprivileged user; grant only the minimum required write permissions.
- Use tmpfs for temporary data, volumes for data that must persist, and bind mounts when the host manages the source path.
- --read-only locks the root filesystem while read-write mounts remain writable; verify permissions and data lifecycles for every mount.
