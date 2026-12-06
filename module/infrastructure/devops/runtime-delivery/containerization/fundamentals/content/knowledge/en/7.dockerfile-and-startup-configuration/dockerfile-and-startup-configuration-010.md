# Setting USER, File Permissions, and COPY with the chown Option

## Context and Objectives

A Dockerfile does more than package source code and dependencies into an image. It also defines the user identity that runs the application and the ownership of files in the filesystem. Two key directive groups here are **USER** and **COPY --chown**.

USER sets the default user and group for subsequent RUN commands during the build, as well as the default process identity when the container starts via CMD or ENTRYPOINT. COPY --chown sets the owner and owning group for files or directories copied into the image. Properly combining these two directives enables the application to run with least privilege, read necessary files, and write data to the intended directories.

Switching to an unprivileged user without preparing directory permissions can prevent the application from reading configuration, writing logs, or creating temporary files. Conversely, leaving the application running as root or granting overly broad write permissions increases the potential impact on the container filesystem and mounted volumes if the application is compromised.

This lesson belongs to the **Writing Dockerfiles and Startup Configuration** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle.

After this lesson, learners will be able to:

- Explain how USER affects build commands and running container processes.
- Distinguish users/groups inside an image from accounts on the host.
- Understand UID/GID ownership and Linux filesystem read, write, and execute permissions.
- Use COPY --chown to set owner and group as files are copied into the image.
- Distinguish user/group names from numeric UID/GID in the chown option.
- Design a Dockerfile that creates directories and sets permissions for non-root application execution.
- Identify common permission errors with image files and bind mounts.
- Apply the least privilege principle across multi-stage images and deployment environments.

## USER in a Dockerfile

### USER sets the execution identity

The USER instruction takes the form:

    USER <user>[:<group>]
    USER <UID>[:<GID>]

Examples:

    USER app
    USER app:app
    USER 10001
    USER 10001:10001

USER sets the default user and group for subsequent RUN instructions in the current stage, as well as the default identity when the container executes CMD or ENTRYPOINT. Without USER in a stage, the default is normally root.

Example:

    FROM alpine:3.20

    RUN addgroup -S app && adduser -S -G app app
    USER app

    RUN id

The final RUN command executes as `app` rather than `root`. When a container is created from this image without overriding the user at runtime, the default process also runs as user `app`.

USER does not create a user. The referenced user or group must already exist or be supported by the runtime appropriately. When using names, user/group information is typically looked up from the account database in the image filesystem, such as `/etc/passwd` and `/etc/group`. With numeric UID/GID, looking up names in those files is not required to resolve the IDs.

### USER is scoped per stage

In a multi-stage Dockerfile, each stage maintains its own configuration state. USER set in a build stage does not automatically become the USER of the final stage if the final stage starts with a different FROM instruction.

Example:

    FROM golang:1.24 AS build
    WORKDIR /src
    COPY . .
    RUN go build -o /out/server ./cmd/server

    FROM alpine:3.20
    COPY --from=build /out/server /usr/local/bin/server
    USER 10001:10001
    ENTRYPOINT ["/usr/local/bin/server"]

The final stage sets its own USER. That is where you must verify the identity of the deployed process. Do not assume that running the builder as non-root automatically makes the application in the final image run as non-root.

### USER does not change file ownership

USER only switches the execution identity. It does not automatically chown existing files, modify file modes, or grant write access to directories.

Example:

    FROM alpine:3.20

    RUN addgroup -S app && adduser -S -G app app
    COPY config.yaml /app/config.yaml
    USER app

If a file copied by default belongs to root and the directory or file does not grant read access to group/other, user `app` may fail to read it. Similarly, if `/app` belongs to root without suitable write permissions, the `app` application cannot create files inside it.

Design ownership and modes for each path the application uses. Switching to a non-root USER is one step; preparing file and directory permissions is the necessary accompanying step.

## Users, groups, UIDs, and GIDs in Linux

### The identity used by the kernel is UID/GID

Linux uses numeric identifiers to enforce filesystem access checks:

- **UID (user ID):** numeric identifier of the user owning a process or file.
- **GID (group ID):** numeric identifier of the primary or supplementary group of a process/file.
- **Owner:** UID owning the inode.
- **Group owner:** GID owning the inode.

Names like `app` or `developers` are human-readable labels mapped to UID/GID via account databases. The kernel performs permission checks based on numeric IDs and the groups held by the process.

You can check process identity inside a container using:

    id
    id app
    cat /etc/passwd
    cat /etc/group

Sample `id` output may show:

    uid=10001(app) gid=10001(app) groups=10001(app)

Numeric IDs are what the kernel uses for permission checks. User/group names may differ across images even when numeric IDs match.

### rwx permissions

Basic permissions on Linux files and directories are normally represented in three groups:

- Owner: permissions for the owning UID.
- Group: permissions for the owning GID.
- Other: permissions for remaining users/groups.

For regular files:

- `r` allows reading file contents.
- `w` allows modifying file contents.
- `x` allows executing the file, provided format and other conditions allow it.

For directories:

- `r` allows listing entry names.
- `w` allows creating, deleting, or renaming entries when related permission conditions are met.
- `x` allows traversing/searching the directory, meaning accessing entries inside when their names are known.

Example:

    drwxr-x---  app app  /app
    -rw-r-----  app app  /app/config.yaml
    -rwxr-x---  app app  /app/bin/start.sh

User `app` can traverse and write into `/app`, read `config.yaml`, and execute `start.sh`. Members of group `app` have read/traverse access according to the mode; other users have no corresponding access.

### File permissions are not the same as directory permissions

To read a file, a process normally needs traverse (`x`) permission on every parent directory and read (`r`) permission on the file. To create a new file, the process needs write (`w`) and traverse (`x`) permissions on the containing directory. Granting write access only on an existing file does not guarantee an application can replace the file by writing a temporary file and renaming it.

For instance, an application writing `/var/lib/app/state.db` typically needs write and traverse access on `/var/lib/app`. If the file exists yet the directory denies creating or renaming entries, atomic update patterns will fail.

When diagnosing `permission denied`, inspect the entire path, not just the target file:

    namei -l /var/lib/app/state.db
    ls -ld /var /var/lib /var/lib/app
    ls -l /var/lib/app/state.db

Not every image ships `namei`. You can use `ls` and `stat` or equivalent tools in a debug environment.

## COPY --chown

### Setting ownership immediately when copying

COPY accepts the `--chown` option:

    COPY --chown=<user>:<group> <src> <dest>

Example:

    COPY --chown=app:app ./config/ /app/config/

Copied files and directories receive the specified owner and group at the destination. Without `--chown`, content copied into a Linux image typically receives UID/GID `0:0` (`root:root`).

COPY --chown creates files with the desired ownership directly during the copy step. This is usually cleaner than copying files as root and running an extra `chown -R` command in a subsequent layer.

### Using user/group names

Example:

    FROM alpine:3.20

    RUN addgroup -S app && adduser -S -G app app
    WORKDIR /app
    COPY --chown=app:app ./src/ /app/src/
    USER app

When using user/group names, the builder needs to resolve those names in the target filesystem's account database, typically `/etc/passwd` and `/etc/group`. Therefore, the user and group must be created before the `COPY --chown` step if names are used.

A common mistake is placing `COPY --chown=app:app` before `adduser`/`addgroup`. When the builder cannot locate the requested names in the image stage, the build fails.

### Using numeric UID/GID

Numeric IDs can be specified:

    COPY --chown=10001:10001 ./src/ /app/src/

Numeric form does not require name lookups in `/etc/passwd` or `/etc/group`. This is particularly useful for minimal images lacking user-management utilities or full account databases.

However, using numeric IDs requires the Dockerfile author to know which ID is reserved for the application and ensure related files and directories are created with the same ID. If the image includes `/etc/passwd`, adding the corresponding user lets in-container tools display a friendly name.

Avoid arbitrarily mixing names and numbers in the same expression. Consistently use `user:group` or `UID:GID` to avoid resolution errors and confusion.

### When omitting the group

You can specify an owner without stating a group:

    COPY --chown=10001 ./app/ /app/

When the group is omitted, the group is determined according to Dockerfile builder rules and corresponding account info. When predictable results are desired, explicitly specify both UID and GID or both user and group.

### Combining COPY --from with --chown

COPY can pull files from another stage:

    FROM golang:1.24 AS build
    WORKDIR /src
    COPY . .
    RUN go build -o /out/server ./cmd/server

    FROM alpine:3.20
    RUN addgroup -S -g 10001 app && adduser -S -D -H -u 10001 -G app app
    COPY --from=build --chown=10001:10001 /out/server /usr/local/bin/server
    USER 10001:10001
    ENTRYPOINT ["/usr/local/bin/server"]

The file is fetched from the build stage and assigned owner/group according to the `--chown` value in the target stage. File ownership from the source stage is not guaranteed to be preserved automatically; `--chown` lets you enforce the desired ownership in the final image.

This is especially helpful when the build stage runs as root while the runtime application must run under an unprivileged UID.

## How do COPY --chown and RUN chown differ?

There are two common ways to change ownership.

Approach 1: set ownership during COPY:

    COPY --chown=10001:10001 ./app/ /app/

Approach 2: COPY first, then change ownership in a RUN step:

    COPY ./app/ /app/
    RUN chown -R 10001:10001 /app/

The second approach adds an extra build step. In the layered image model, files from the COPY layer remain in the earlier layer; the subsequent RUN layer records ownership metadata changes in the image filesystem. For large file sets, this can increase image size or duplicate data across layers depending on the builder and optimizations.

COPY --chown is usually the direct choice when target ownership is known upfront. RUN chown remains necessary when ownership is determined during the build, depends on build-time scripts, or modifies files generated by a RUN command.

Avoid running `chown -R` across the entire filesystem indiscriminately. Only adjust ownership on paths the application needs to use.

## Designing a non-root Dockerfile

A Dockerfile pattern can be organized into these steps:

1. Select a suitable base image.
2. Create the user/group with deterministic UID/GID.
3. Create application and data directories.
4. COPY files with appropriate owner/group.
5. Set required modes for executables and config files.
6. Switch USER to the unprivileged user.
7. Launch the application using exec form.

Example:

    FROM alpine:3.20

    RUN addgroup -S -g 10001 app \
        && adduser -S -D -H -u 10001 -G app app \
        && install -d -o 10001 -g 10001 /app \
        && install -d -o 10001 -g 10001 /var/lib/app

    WORKDIR /app

    COPY --chown=10001:10001 ./app/ /app/
    COPY --chown=0:0 ./config/default.yaml /etc/app/default.yaml

    USER 10001:10001

    ENTRYPOINT ["/app/server"]

In this example:

- User `app` has UID 10001 and group `app` has GID 10001.
- `/app` and `/var/lib/app` belong to `app` so the application can write required data.
- The default config file belongs to `root:root`; the application only needs read access.
- USER switches the running process to UID/GID 10001.
- ENTRYPOINT uses exec form so the application becomes the main process and receives signals properly.

If the application needs to write to another directory, create and grant permissions specifically on that directory. Avoid making the entire root filesystem writable by every user.

### Separating read-only files from writable directories

An image typically holds several kinds of content:

| Content | Commonly considered ownership/mode | Reason |
|---|---|---|
| Application binary | `root:root`, `0755` or minimal suitable mode | Application user only needs to execute it |
| Default config file | `root:root`, `0644` or stricter | Application only needs to read it |
| Startup script | `root:root`, `0755` if execution needed | Prevents application user from modifying executable scripts |
| Upload directory | `app:app`, restricted write access | Application needs to create files |
| Runtime data directory | `app:app`, restricted write access | Stores application state |
| Secret file | Restricted read access per secret mechanism | Prevents unrelated users from reading |

These are guiding examples. Actual modes and ownership should reflect application requirements, volume mounts, and environment security policies.

## COPY --chmod and execute permissions

COPY can combine `--chmod` to set file modes:

    COPY --chown=0:0 --chmod=755 ./entrypoint.sh /usr/local/bin/entrypoint.sh

In this example, the file belongs to `root:root` with mode `0755`. An unprivileged user can execute the file provided parent directories allow traversal.

For read-only configuration:

    COPY --chown=0:0 --chmod=640 ./config.yaml /etc/app/config.yaml

Mode `0640` allows owner read/write and group read; others have no access. If the application runs as user `app`, the process group must be configured appropriately to read the file. Otherwise, choose mode `0644` for non-sensitive content, or set a specific group/permission.

COPY --chmod and COPY --chown address two distinct aspects:

- `--chown` sets owner and group.
- `--chmod` sets permission bits.

A file with the right owner but restrictive mode bits can still trigger `permission denied`. Conversely, overly permissive modes are not a safe choice merely because the application needs to read the file.

## Ownership in multi-stage builds

Each stage has its own filesystem and configuration. One stage can run build tools as root, produce artifacts in `/out`, and then the runtime stage copies artifacts into the final image with the desired ownership and mode.

Example:

    FROM golang:1.24 AS build
    WORKDIR /src
    COPY . .
    RUN CGO_ENABLED=0 go build -o /out/api ./cmd/api

    FROM scratch AS runtime
    COPY --from=build --chown=65532:65532 /out/api /api
    USER 65532:65532
    ENTRYPOINT ["/api"]

A `scratch` image lacks a shell or traditional user database. Numeric UID/GID can still serve as the process identity, and numeric `COPY --chown` needs no user/group name lookup. However, the application must satisfy other runtime needs itself—such as CA certificates, timezone data, or writable directories if required.

If the application needs a writable directory, create or provide it appropriately. In a `scratch` image, you can create the directory in the build stage and copy it with the desired ownership, or rely on a volume/bind mount prepared at runtime.

## USER and write permissions in container runtime

USER in the image sets the default identity. Operators can override the identity at runtime, for example:

    docker run --user 20000:20000 my-app:1.0

Then the process runs as UID/GID `20000:20000` instead of the USER declared in the image. If application directories only grant access to UID 10001, the new process may fail to read or write those paths.

Verify runtime settings like `--user`, `user` in Compose, or the orchestrator's security context. Never inspect only the Dockerfile while ignoring deployment configuration.

In Kubernetes, `securityContext.runAsUser` and `runAsGroup` can override the image's default identity. `fsGroup` can affect volume permissions depending on the volume type and how the runtime/kubelet handles it. These fields must align with the UID/GID and ownership created in the image.

### USER does not control bind mount permissions

When mounting a host directory into a container:

    docker run --rm \
      --user 10001:10001 \
      -v "$PWD/data:/var/lib/app" \
      my-app:1.0

access is checked by the kernel against the host filesystem after accounting for UID/GID mappings, user namespaces, modes, ACLs, and relevant security policies. `COPY --chown` inside the image does not change the ownership of a host directory bind-mounted onto that path.

For instance, the image may have `/var/lib/app` owned by UID 10001, while the host `data` directory belongs to UID 1000 and denies writes to UID 10001. The application will still encounter `permission denied`. Prepare host directory permissions appropriately or use managed volumes with suitable permissions.

Rootless containers and user namespaces can map container UID/GID values to different host IDs. Thus, the ID seen inside the container is not always identical to the ID seen on the host. Verify actual mappings and effective permissions rather than merely comparing user names.

## Common errors and troubleshooting

### Build fails because user/group is not found

The cause is usually `COPY --chown` using names before the user/group exists in the target stage.

Fixes:

- Create the user/group before `COPY --chown`.
- Or use numeric UID/GID when the target IDs are known.
- Verify the target stage, especially when `COPY --from` pulls artifacts from another stage.

### Application cannot read configuration files

Check file owner, group, mode, and traverse permissions on parent directories:

    id
    ls -l /etc/app/default.yaml
    ls -ld /etc /etc/app

If the application only needs read access, grant minimal read access to the appropriate user or group. There is no need to chown config files to the application user if policy keeps them owned by root and read-only.

### Application cannot create files

Verify whether the containing directory grants write and traverse permissions to the running UID/GID. If the application writes files by creating a temporary file and renaming it, the directory itself generally needs write and traverse permissions, not merely write permission on the destination file.

Create the directory with explicit ownership in the Dockerfile:

    RUN install -d -o 10001 -g 10001 /var/lib/app

### COPY --chown does not fix volume permission errors

`COPY --chown` only affects files copied into the image. When a volume or bind mount overlays the same path, the mount's contents and permissions govern that path. Check ownership, modes, ACLs, and user namespace mapping on the volume/host.

### Process runs as root despite USER in Dockerfile

Runtime settings may have overridden the user, or an entrypoint/supervisor may spawn child processes under another identity if permitted. Check:

    docker inspect --format '{{.Config.User}}' my-app
    docker exec my-app id
    docker top my-app

`Config.User` shows the container's configured user; `id` reveals the identity of the exec session process. If the entrypoint switches users, inspect the process tree and actual startup configuration.

### File is executable yet fails to run

Having the `x` bit is not enough. You also need traverse permissions on parent directories, an existing interpreter if it is a script, a compatible binary format, and a filesystem not mounted with `noexec`. Check the shebang, interpreter path, binary architecture, and directory permissions.

## Hands-on lab

The goal is to build an image with an unprivileged user, set ownership for source and config, and verify permissions inside the container.

### Step 1: Create project structure

    app/
      server.sh
    config/
      app.conf
    Dockerfile

Contents of `app/server.sh`:

    #!/bin/sh
    set -e
    echo "running as:"
    id
    echo "configuration:"
    cat /etc/app/app.conf
    echo "writing data:"
    echo "started" >> /var/lib/app/state.log
    cat /var/lib/app/state.log
    exec sleep 3600

Contents of `config/app.conf`:

    mode=lab
    message=hello-container

### Step 2: Write the Dockerfile

    FROM alpine:3.20

    RUN addgroup -S -g 10001 app \
        && adduser -S -D -H -u 10001 -G app app \
        && install -d -o 10001 -g 10001 /app \
        && install -d -o 10001 -g 10001 /var/lib/app \
        && install -d -o 0 -g 10001 /etc/app

    COPY --chown=10001:10001 --chmod=755 app/server.sh /app/server.sh
    COPY --chown=0:10001 --chmod=640 config/app.conf /etc/app/app.conf

    USER 10001:10001
    WORKDIR /app
    ENTRYPOINT ["/app/server.sh"]

The script belongs to UID 10001 and has execute permissions. The config file belongs to `root` and group `app` with mode `0640` so user `app` can read via group membership. `/var/lib/app` belongs to `app` so the application can write `state.log`.

### Step 3: Build and run

    docker build -t user-permission-lab:local .
    docker run -d --name user-permission-lab user-permission-lab:local

Inspect:

    docker logs user-permission-lab
    docker exec user-permission-lab id
    docker exec user-permission-lab ls -l /app /etc/app /var/lib/app

The application should run with UID/GID 10001, read the config, and create `state.log`.

### Step 4: Attempt writing to a restricted directory

    docker exec user-permission-lab sh -c 'touch /etc/app/should-fail'

The command should fail because `/etc/app` belongs to root and user `app` lacks write access. This is the expected outcome of least-privilege design: the application only reads config and writes data into `/var/lib/app`.

### Step 5: Override user at runtime

    docker run --rm --user 20000:20000 user-permission-lab:local

The process may fail to read the config file or write data depending on mapping and group permissions. Observe the error message and compare it with the default run. Overriding USER must be paired with compatible ownership design.

### Step 6: Clean up

    docker rm -f user-permission-lab

The image can be kept for further practice; remove the image only when no longer needed.

## Permission design checklist for Dockerfiles

- Determine a fixed user/group or UID/GID for the application.
- Create the user/group before using names in `COPY --chown`.
- Use numeric UID/GID when minimal images lack `/etc/passwd` or `/etc/group`.
- Set USER in the final runtime stage; never assume the build stage's USER carries over.
- Create writable directories with proper owner/group before switching to a non-root USER.
- Use `COPY --chown` to assign ownership during file copy.
- Use `COPY --chmod` to set needed modes rather than granting broad permissions out of habit.
- Keep binaries and immutable configs owned by root if the application only needs read/execute access.
- Place frequently changing data in volumes or bind mounts with suitable permissions.
- Check whether `--user` or `securityContext` overrides the image's USER.
- Account for UID/GID mapping when running rootless or with user namespaces.
- Verify permissions along the entire path, including parent directories and mount points.

## Key takeaways

USER sets the default execution identity for subsequent RUN instructions and CMD/ENTRYPOINT processes in the current stage. USER does not create accounts, change file ownership, or grant access permissions. Therefore, when moving an application to non-root, you must create the user/group, prepare directories, and set permissions on the files the application needs to read, write, or execute.

COPY --chown sets the owner and group of files copied into the image. Using user/group names requires account entries in the target filesystem; using numeric UID/GID requires no name lookup. Combine `--chown` with `--chmod` to define both ownership and mode. Setting permissions at COPY time is typically cleaner than copying first and running `chown -R` in a later layer.

Permissions inside an image do not automatically dictate permissions on bind mounts or volumes. The runtime can override USER, and rootless/user namespaces can map IDs differently between container and host. Always inspect actual identities, ownership, modes, ACLs, and mounts when troubleshooting permission denied errors; grant only the minimum permissions needed for each path the application uses.
