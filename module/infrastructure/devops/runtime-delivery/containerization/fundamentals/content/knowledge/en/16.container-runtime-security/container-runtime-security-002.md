# Running Applications as a Non-Root User in an Image

In the **Container Runtime Security and Privilege Reduction** chapter, a core principle is running application processes under an account without root privileges inside the container. Many images default to running as root if the Dockerfile does not declare another user. When an application is exploited, the privileges of the compromised process directly affect the scope of damage an attacker can cause.

In **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, containers provide mechanisms for packaging and isolating processes, but a container does not automatically turn every process into a low-privilege user. Image authors must create an application account, set proper permissions on writable directories, and declare the default user with the `USER` directive. At deployment time, you must also inspect UID/GID settings, bind mounts, volumes, capabilities, and runtime configurations to ensure the process actually runs with the intended privileges.

## 1. Why Should Applications Not Run as Root?

In Linux, root is the user with UID 0. Root has very broad administrative privileges within the bounds allowed by the kernel and isolation mechanisms. If an application process runs as root and is exploited, an attacker may have greater ability to:

- Modify or delete files that a root process has permission to access.
- Alter application configuration files and data.
- Spawn processes or change runtime state.
- Access resources mounted into the container if permissions allow.
- Abuse capabilities still granted to the process.
- Exploit kernel vulnerabilities or weak container configurations to attempt breaking out of isolation boundaries.

Running under a dedicated UID/GID for the application reduces filesystem access privileges and limits what a process can do when compromised. This is a defense layer following the principle of **least privilege**: each process has only the permissions required to perform its job.

### 1.1. Container Root Is Not Host Root in All Configurations

In a standard Docker configuration, UID 0 inside a container is typically mapped to host root in a manner depending on the runtime and user namespaces. Mechanisms such as user namespace remapping or rootless Docker can map container UIDs to unprivileged UIDs on the host.

However, you should not rely on this as a reason to run applications as root. A root process inside a container still holds extensive privileges within its namespace, can modify root-owned files, access granted resources, and use retained capabilities. If the container has sensitive mounts or broad capabilities, the consequences can be more severe.

Running applications as a non-root user reduces privileges directly inside the container and adds a layer of protection independent of how the daemon maps UIDs.

### 1.2. Non-Root Containers and Rootless Docker Are Different Concepts

Two concepts are frequently confused:

| Concept | Meaning |
|---|---|
| Non-root process in a container | The application process has a non-zero UID inside the container |
| Rootless Docker | The Docker daemon and containers run under an unprivileged host account, without requiring a traditional root daemon |
| User namespace remapping | UIDs/GIDs inside the container are mapped to a different UID/GID range on the host |

You can run a non-root process on a standard Docker daemon. You can also run a root container inside rootless Docker; that UID 0 is still bounded by the daemon's unprivileged identity on the host. These mechanisms can be combined, but they address different layers of risk.

## 2. Which User Does a Dockerfile Run as by Default?

If a Dockerfile does not declare `USER`, the container usually runs as root according to the base image's default. For example:

~~~dockerfile
FROM alpine:3.20

WORKDIR /app
COPY app.sh /app/app.sh
CMD ["sh", "/app/app.sh"]
~~~

If the `alpine` image is not configured with a different `USER`, the startup process will run as root. You can verify this:

~~~bash
docker run --rm example/app:1.0 id
~~~

The output typically looks like:

~~~text
uid=0(root) gid=0(root)
~~~

To set the default user, use the `USER` directive:

~~~dockerfile
USER 10001:10001
~~~

From this directive onward, runtime instructions such as `CMD` and `ENTRYPOINT` execute as UID 10001 and GID 10001, unless container creation settings override the user.

### 2.1. Which Stages Does USER Affect?

`USER` in a Dockerfile sets the default user and group for subsequent build commands as well as the image's runtime configuration. Pay attention to the ordering:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S app && adduser -S -G app app

WORKDIR /app
COPY app.sh /app/app.sh

USER app

CMD ["sh", "/app/app.sh"]
~~~

`RUN` instructions appearing before `USER` still execute under the build stage's current user, usually root. After `USER app`, subsequent `RUN` commands also run as `app`. Therefore, installing system packages, creating users, and setting permissions should be done before switching to the application user, or handled via appropriate mechanisms if the build needs elevated privileges.

A clear Dockerfile typically performs filesystem preparation steps as root, transfers ownership to the application account, and sets `USER` near the end of the runtime stage.

## 3. Creating a Dedicated User and Group for the Application

You should not use shared accounts like root or accounts with broad administrative privileges across multiple workloads. Creating a dedicated user and group for the application clarifies file ownership and limits access.

You can use a fixed UID/GID, such as `10001`, so ownership remains predictable across builds. The UID/GID should be chosen so it does not conflict with existing accounts in the image and aligns with deployment environment policies.

### 3.1. Debian or Ubuntu Base Images

Example:

~~~dockerfile
FROM debian:bookworm-slim

RUN groupadd --system --gid 10001 app \
    && useradd --system \
       --uid 10001 \
       --gid app \
       --home-dir /nonexistent \
       --no-create-home \
       --shell /usr/sbin/nologin \
       app

WORKDIR /app
COPY app.jar /app/app.jar

RUN install -d -o 10001 -g 10001 /var/lib/app /var/log/app

USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

In this example:

- `groupadd` creates the `app` group with GID 10001.
- `useradd` creates the `app` user with UID 10001 and primary group `app`.
- `--no-create-home` avoids creating an unnecessary home directory.
- `/usr/sbin/nologin` restricts using this account for system shell logins.
- `install -d` creates directories and sets owner/group at creation time.
- `USER 10001:10001` sets the default identity when the container runs.

The `nologin` shell name and path may vary across distributions. For minimal or distroless images, a shell or full passwd file may not exist; in such cases, choose a user creation method compatible with the base image.

### 3.2. Alpine Base Images

Alpine uses different account management utilities:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app

WORKDIR /app
COPY app.sh /app/app.sh

RUN install -d -o 10001 -g 10001 /var/lib/app /var/log/app

USER 10001:10001

CMD ["/bin/sh", "/app/app.sh"]
~~~

The `-S`, `-D`, `-H`, and `-G` options of `adduser`/`addgroup` follow Alpine BusyBox semantics. Do not copy `useradd` commands verbatim from Debian to Alpine or vice versa.

### 3.3. Fixed UID/GID or Environment-Assigned?

A fixed UID/GID helps ensure:

- Files in volumes have consistent owners.
- Bind mount permissions are easy to set up beforehand.
- Backup/restore workflows preserve metadata easily.
- Reproducible image builds have a stable application identity.

Some platforms assign dynamic UIDs or require images to run with an arbitrary UID. In that case, the image must not depend on a specific username or assume the UID is always `10001`. The design must rely on group permissions, writable directories, or platform permission mechanisms.

Do not choose UID 0 to work around file permission conflicts. Adjust ownership, group, or mount permissions to match the deployment model.

## 4. Granting Filesystem Permissions Before Switching to USER

A common reason an application fails to run after switching to non-root is that directories requiring writes are still owned by root and do not permit writes by the application user.

Incorrect example:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S app && adduser -S -G app app

WORKDIR /app
COPY app.jar /app/app.jar

USER app
CMD ["java", "-jar", "/app/app.jar"]
~~~

If the application needs to create files in `/app`, but the directory was created by root without write permissions for `app`, the application may fail with `Permission denied`.

### 4.1. Grant Write Permissions Only to Required Paths

Example:

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && install -d -o 10001 -g 10001 /app /var/lib/app /var/log/app /tmp/app

WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar

USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The `/app`, `/var/lib/app`, `/var/log/app`, and `/tmp/app` directories belong to the application user. Other system directories can remain root-owned and read-only.

Do not use `chmod -R 777 /app` to fix permission errors. Mode `777` allows any user to read, write, and execute depending on file type, increasing the risk of unintended file modification or content injection.

### 4.2. Using COPY --chown

Docker supports setting owner/group when copying files into an image:

~~~dockerfile
COPY --chown=10001:10001 app.jar /app/app.jar
COPY --chown=10001:10001 config/ /app/config/
~~~

You can use user/group names if they already exist in the image when `COPY` is executed:

~~~dockerfile
COPY --chown=app:app app.jar /app/app.jar
~~~

Using numeric UID/GID reduces dependency on `/etc/passwd` and `/etc/group` in certain minimal images. If names are used, the builder must be able to resolve the user/group names in the target stage.

`COPY --chown` avoids running a separate `chown` command after copying, while making the intended ownership explicit in the Dockerfile.

### 4.3. Do Not Make the Entire Filesystem Writable

Applications usually only need write access to a few paths:

| Path | Typically Appropriate Permissions |
|---|---|
| Application binary or JAR | Read-only, and execute if needed |
| Packaged configuration files | Read-only |
| Application data directory | Read/write for the application user |
| Log directory | Read/write if the application writes log files here |
| Cache or temp directory | Read/write with appropriate limits |
| System directories | Not writable by the application unless necessary |

Separating runtime data from binaries makes it easier to switch the image to a read-only root filesystem and reduces the risk of an application modifying its own code or configuration at runtime.

## 5. Placing USER in the Right Spot in a Dockerfile

A practical Dockerfile typically follows this order:

1. Select the base image.
2. Install necessary dependencies.
3. Create the application group and user.
4. Create runtime directories.
5. Copy artifacts and configurations with appropriate ownership.
6. Set necessary file permissions.
7. Declare `USER`.
8. Declare `ENTRYPOINT` or `CMD`.

Example:

~~~dockerfile
FROM eclipse-temurin:21-jre

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home app \
    && install -d -o 10001 -g 10001 /app /var/lib/app

WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar

ENV APP_HOME=/app

USER 10001:10001

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

`USER` is placed after steps requiring administrative privileges. Afterward, the Java process runs by default under UID/GID 10001.

`EXPOSE` only documents the port the application is expected to listen on. It does not alter user privileges and does not publish ports to the host.

### 5.1. USER by Name or UID/GID

You can declare:

~~~dockerfile
USER app
~~~

or:

~~~dockerfile
USER 10001:10001
~~~

Using a name makes the Dockerfile easier to read, but depends on the user/group existing in the image. Using numeric UID/GID suits minimal images and arbitrary UID environments, though an application may still need a user entry in `/etc/passwd` to determine its home directory or display a username.

If the application calls `getpwuid`, reads `HOME`, or needs to resolve the username, ensure the image provides an appropriate account entry. Merely having a UID in kernel credentials does not mean every user-space library will find a username.

### 5.2. USER Can Specify a Group

The syntax:

~~~dockerfile
USER 10001:10001
~~~

sets both the UID and primary GID. If only a UID is declared:

~~~dockerfile
USER 10001
~~~

the default group may depend on the image's user database. For clear behavior and predictable file permission control, specify both UID and GID when designing images that require deterministic ownership.

Supplementary groups can be configured at runtime or via platform-appropriate mechanisms. Do not assume an extra group in `/etc/group` is always applied as expected if the runtime alters the process user/group.

## 6. Multi-Stage Builds Still Need USER in the Runtime Stage

In a multi-stage build, the build stage may need compilers, package managers, and higher privileges to install dependencies. The runtime stage should contain only the artifacts needed to run and a low-privilege user.

Example:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /src
COPY pom.xml .
COPY src ./src
RUN mvn -B package -DskipTests

FROM eclipse-temurin:21-jre

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home app \
    && install -d -o 10001 -g 10001 /app

WORKDIR /app
COPY --from=build --chown=10001:10001 /src/target/app.jar /app/app.jar

USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The build stage can run as root to install build tools. The important point is that the runtime stage sets a non-root `USER` and receives only the needed artifacts. Do not assume a `USER` declared in the build stage automatically applies to a new runtime stage; every `FROM` starts a new stage with its own configuration.

### 6.1. Copy Only Necessary Artifacts to Runtime

Multi-stage builds prevent carrying compilers, package managers, source code, and build credentials into the runtime image. Combined with a non-root user, the runtime image has fewer tools and fewer privileges, reducing the attack surface.

If configuration files, certificates, or runtime libraries are needed, explicitly copy them from the appropriate stage and set proper ownership. Do not copy the entire build directory if it contains caches, tokens, or unnecessary files.

## 7. Running Non-Root with Bind Mounts and Volumes

File permissions in a container are checked based on the file's UID/GID and mode/ACL. When mounting data from the host into a container, the source file's UID/GID may not match the application user.

Example container running as UID 10001:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --mount type=bind,source=/srv/app-data,target=/var/lib/app \
  example/app:1.0
~~~

If `/srv/app-data` on the host is owned by root and writable only by root, the UID 10001 process inside the container cannot write to it. Docker does not automatically change the owner of a bind mount to the user inside the image.

### 7.1. Preparing Permissions on the Host

On a Linux host, an administrator can create the directory and set the appropriate owner:

~~~bash
sudo install -d -o 10001 -g 10001 /srv/app-data
~~~

Or use groups and ACLs according to host policy. Do not `chmod 777` a data directory just to get the container running.

With Docker Desktop on Windows or macOS, bind mounts pass through Docker Desktop's filesystem-sharing layer. POSIX permissions and UID/GID mappings can differ from a direct Linux host. Verify behavior on the actual platform and choose a compatible permission approach.

### 7.2. Named Volumes and Initial Ownership

Named volumes are managed by Docker. When an empty volume is mounted onto a directory that already has contents inside the image, Docker typically initializes the volume by copying the existing contents at the mount point, unless copying is disabled. The ownership metadata of initialized data can affect whether a non-root user can write.

Example:

~~~bash
docker volume create app-data

docker run --rm \
  --mount type=volume,source=app-data,target=/var/lib/app \
  example/app:1.0
~~~

If the volume was created earlier and contains files owned by a different UID/GID, the application user may not be able to write to it. You need an explicit volume permission initialization process, a controlled init step, or appropriate group permissions.

### 7.3. Do Not Rely on a Root Entrypoint Running chown Every Time

Some images run their entrypoint as root, `chown` the entire data directory, and then drop privileges to the application user. While this may be necessary in some cases, it has drawbacks:

- The initial process still holds root privileges.
- Recursive `chown` on large volumes slows down startup.
- It may not work in rootless mode or user namespaces.
- It can fail on filesystems that do not allow ownership changes.
- It increases entrypoint complexity.

Prefer preparing ownership during the build or in a volume provisioning step. Use a high-privilege init process only when truly required, limit the scope of operations, and drop privileges before starting the main application.

## 8. Writing Data to Runtime Directories

A non-root application needs a clear list of writable paths:

- Data directory.
- Cache directory.
- Temporary directory.
- Runtime socket or PID directory if needed by the application.
- Log directory if not logging to stdout/stderr.

Environment variables can specify paths:

~~~dockerfile
ENV APP_DATA_DIR=/var/lib/app
ENV TMPDIR=/tmp/app

RUN install -d -o 10001 -g 10001 /var/lib/app /tmp/app

USER 10001:10001
~~~

Applications should write data into permitted directories rather than attempting to write to `/`, `/usr`, `/etc`, or binary directories.

### 8.1. Use stdout and stderr for Logs

In containers, the standard pattern is writing logs to stdout/stderr for the runtime to collect. This avoids needing write permissions to log files inside the image and decouples logs from the container's filesystem.

If the application must write log files, mount a dedicated log directory and grant minimal permissions. There is no need to grant the application user write access to all of `/var/log` if it only needs one subdirectory.

### 8.2. Temporary Directory

Many runtimes default to `/tmp`. If the root filesystem is set to read-only, `/tmp` may also be unwritable unless a tmpfs or dedicated writable mount is provided.

You can create a dedicated temporary directory and grant permissions:

~~~dockerfile
RUN install -d -o 10001 -g 10001 /tmp/app
ENV TMPDIR=/tmp/app
~~~

If supported by the environment, mount a `tmpfs` onto the temp path for short-lived temporary data. Account for the tmpfs size in the memory budget and understand that data is lost when the container stops.

## 9. Combining Non-Root with a Read-Only Root Filesystem

Running non-root is one layer of protection. You can further reduce write privileges by setting the root filesystem to read-only when supported by the runtime.

Example:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m \
  --tmpfs /run:rw,noexec,nosuid,nodev,size=16m \
  --user 10001:10001 \
  example/app:1.0
~~~

The container can only write to mounts configured to allow writes. The application must be designed not to write to other paths in the root filesystem.

### 9.1. Audit All Write Paths Before Enabling Read-Only

Some applications write to:

- PID files in `/run`.
- Caches in `/var/cache`.
- Temporary files in `/tmp`.
- Log files in `/var/log`.
- Runtime files in the working directory.

Before enabling read-only mode, identify these paths and create dedicated writable mounts. Do not disable read-only entirely if only one directory needs write access.

### 9.2. Read-Only Does Not Replace Non-Root

A root process inside a read-only container still has root privileges over writable mounts and other operations permitted by its capabilities. Conversely, a non-root process can still modify files in directories granted write permissions.

Combining non-root, a read-only root filesystem, minimal capabilities, and explicitly permissioned mounts creates stronger defense in depth.

## 10. Running Applications on Unprivileged Ports

On Linux, binding to ports below 1024 typically requires an appropriate capability, usually `CAP_NET_BIND_SERVICE`. A non-root application may encounter an error when trying to listen on port 80 or 443 inside the container.

A usually simpler solution is to have the application listen on a higher port, such as `8080`, and publish the host port as needed:

~~~bash
docker run -d \
  --name web \
  -p 8080:8080 \
  example/web:1.0
~~~

If the host needs to receive traffic on port 80, map host port 80 to container port 8080:

~~~bash
docker run -d \
  --name web \
  -p 80:8080 \
  example/web:1.0
~~~

The process inside the container still binds only to 8080. Docker handles port mapping at the network layer.

Another option is granting specifically `CAP_NET_BIND_SERVICE` if the application truly must bind a low port inside the container. Do not grant full root privileges or all capabilities just to solve a single port binding.

## 11. Entrypoints and Scripts Must Be Non-Root Compatible

An image might declare a non-root `USER`, yet its entrypoint assumes it runs as root. For example, a script calling `apt-get`, editing `/etc`, running `chown`, or writing to system directories will fail.

### 11.1. Do Not Install Packages at Container Startup

Package installation should be performed during the image build process. The runtime container should already contain the required dependencies. Installing packages at startup both requires elevated privileges and makes startup times unpredictable.

### 11.2. Use exec Form So the Process Receives Signals

Example entrypoint:

~~~sh
#!/bin/sh
set -eu

echo "Starting application"
exec java -jar /app/app.jar
~~~

The `exec` command replaces the shell with the Java process, allowing the main process to receive signals like `SIGTERM` directly. If the script runs a command without `exec`, the shell may remain as PID 1 and signal handling must be carefully designed.

The script needs appropriate execute and read permissions:

~~~dockerfile
COPY --chmod=0555 entrypoint.sh /usr/local/bin/entrypoint.sh
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

`COPY --chmod` is supported in compatible Dockerfile frontend versions. If the version does not support it, set the mode during the build stage with `chmod` before switching to the non-root user.

### 11.3. Avoid sudo and su in Containers

Do not install `sudo` just so the application process can elevate its own privileges. If the entrypoint must perform a privileged init step, design that step explicitly, limit its actions, and drop privileges before running the application. The simplest runtime image is one where the main process starts as non-root from the beginning and never needs privilege elevation.

## 12. Overriding the User at Runtime

`USER` in the Dockerfile is the image default, but whoever creates the container can override it.

Docker CLI:

~~~bash
docker run --rm \
  --user 20002:20002 \
  example/app:1.0 \
  id
~~~

Docker Compose:

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
~~~

Runtime overrides are useful when an environment has specific UID/GID requirements. However, if the overridden user differs from the UID/GID prepared inside the image, the application might fail to read files or write to volumes.

### 12.1. Inspecting the Effective User

You can inspect the user configured in the image:

~~~bash
docker image inspect --format '{{.Config.User}}' example/app:1.0
~~~

Inspect the user configured on the container:

~~~bash
docker inspect --format '{{.Config.User}}' api
~~~

And inspect the actual process identity:

~~~bash
docker exec api id
~~~

If the container lacks `id` or a shell, check `/proc/1/status` or use a compatible diagnostic tool. Distinguish between the user configured on the image/container and the actual identity after the entrypoint or application changes its own UID.

### 12.2. Do Not Assume Runtime Overrides Are Always Safe

A platform may allow operators to override the user. If a deployment manifest accidentally sets the user to `0`, the runtime configuration overrides the image's non-root intent. Check policies and deployment configurations to prevent unintended root execution.

## 13. UID/GID, Supplementary Groups, and Volume Permissions

Linux checks file permissions primarily based on UID, GID, supplementary groups, and file mode/ACLs. Usernames are merely labels looked up from the user database; the kernel operates on numeric IDs.

Example file on the host:

~~~text
-rw-r----- 1 10001 20001 4096 app.db
~~~

A process with UID 10001 can read/write via owner permissions. A process with a different UID belonging to group 20001 can read via group permissions, but cannot write because the group only has `r--`.

If the container needs to read data via a group, you can add a supplementary group at runtime through supported mechanisms:

~~~bash
docker run --rm \
  --user 10002:10002 \
  --group-add 20001 \
  example/app:1.0
~~~

This is only effective if the mounted filesystem and platform actually honor the corresponding group ID. With NFS, CIFS, Docker Desktop, or user namespace remapping, permissions may involve additional mapping rules.

### 13.1. Umask

`umask` determines which permission bits are masked out when an application creates new files or directories. For example, `umask 0027` typically creates files with at most `0640` permissions and directories with at most `0750` if the application requests mode `0666` and `0777` respectively.

It can be set in the entrypoint:

~~~sh
umask 027
exec /app/server
~~~

Do not use `umask 000` to make all files broadly accessible. Choose a `umask` based on the group of processes that need to share data.

### 13.2. Running with an Arbitrary UID

Some platforms assign a non-fixed UID when running containers. Images can be designed so that:

- Application files are readable by all users expected to run them.
- Data directories have an appropriate group and controlled group-write permissions.
- The application does not depend on a specific username or fixed home directory.
- The entrypoint does not require a specific UID.
- The runtime grants supplementary groups or volume permissions according to platform policy.

Do not solve arbitrary UID support by running `chmod -R 777` across the entire image. Restrict permissions by group and only on directories that need write access.

## 14. Non-Root in Kubernetes

When an image runs in Kubernetes, `securityContext` can specify the runtime UID/GID and control the root filesystem.

Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-api
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
  containers:
    - name: api
      image: example/catalog-api:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: app-data
          mountPath: /var/lib/app
  volumes:
    - name: app-data
      emptyDir: {}
~~~

In this example:

- `runAsNonRoot` requires the container to run as a non-root user.
- `runAsUser` and `runAsGroup` set the process UID/GID.
- `fsGroup` can cause volumes to receive appropriate group permissions depending on the volume type and driver.
- `allowPrivilegeEscalation: false` prevents the process from gaining privileges through certain mechanisms.
- `readOnlyRootFilesystem` makes the root filesystem read-only.
- `capabilities.drop: [ALL]` drops default-granted Linux capabilities within this configuration scope.

Kubernetes may refuse to start the container if `runAsNonRoot` is set while the image specifies root or cannot safely determine a non-root identity. Declare the UID explicitly and verify the image.

### 14.1. fsGroup Does Not Apply Identically to Every Volume

The effect of `fsGroup` depends on the volume type and CSI driver. Some volumes have ownership adjusted by kubelet; some drivers support `fsGroup` delegation; some storage types do not allow changing ownership. Do not assume `fsGroup` always `chown`s all volume data immediately when a Pod starts.

Check the storage driver's documentation and verify actual permissions inside the container. For large volumes, recursive ownership changes can slow down startup.

## 15. Combining Non-Root with Other Privilege-Reduction Measures

Non-root is foundational, but does not replace other runtime security measures.

You can combine:

- Dropping unnecessary Linux capabilities.
- Disabling privilege escalation.
- Using a read-only root filesystem.
- Mounting data read-only when possible.
- Using `tmpfs` for appropriate temporary data.
- Enabling an appropriate seccomp profile.
- Using AppArmor or SELinux according to the environment.
- Limiting memory, CPU, and PIDs.
- Not mounting the Docker socket into applications unless needed.
- Restricting the networks and secrets a service can access.

Docker CLI example:

~~~bash
docker run -d \
  --name api \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m \
  --memory=512m \
  --pids-limit=128 \
  example/api:1.0
~~~

This configuration must be tested with the application. If the application needs a specific capability, write path, or syscall, grant only what is required instead of stripping all protections.

## 16. Verifying an Image Actually Runs as Non-Root

Do not just read a Dockerfile and conclude the image is secure. Inspect the built image, the created container, and the running process.

### 16.1. Inspecting Image Configuration

~~~bash
docker image inspect --format '{{.Config.User}}' example/app:1.0
~~~

If the output is empty, the image does not declare a default user; Docker typically defaults to root. If the output is a UID/GID or username, that is the user configured in the image.

### 16.2. Inspecting the Container

~~~bash
docker inspect --format '{{.Config.User}}' app
docker exec app id
~~~

`Config.User` shows the user configured for the container. `id` shows the identity of a newly exec'd process in the container. If the entrypoint changes the UID of the main process, check PID 1 instead of relying solely on an exec'd process.

### 16.3. Inspecting PID 1

On a Linux container with procfs:

~~~bash
docker exec app sh -c 'grep -E "^(Uid|Gid):" /proc/1/status'
~~~

The `Uid` and `Gid` fields show the real, effective, saved, and filesystem IDs of PID 1. For the main process, a non-zero effective UID is important evidence that the application is running as non-root.

If the image lacks a shell or `grep`, use an appropriate observation tool or inspect from the host by PID and namespace. Do not add a shell to a production image just for debugging.

### 16.4. Checking Write Permissions

Run a write test in a data directory the application needs to use:

~~~bash
docker exec app sh -c 'touch /var/lib/app/permission-test'
~~~

If it succeeds, the current user has write permission at that path. If it fails, check mounts, owner, group, mode, ACLs, and UID/GID mappings. Remove the test file afterward if no longer needed.

Do not only test `/tmp` and conclude the entire application has sufficient permissions. Test the actual runtime directories the application needs.

## 17. Common Errors When Migrating Applications to Non-Root

**Application fails to start after adding USER.** The binary, JAR, script, or working directory may not be readable. Check file owner and mode.

**Permission denied when writing data.** The directory is still owned by root, or a volume/bind mount has mismatched UID/GID. Grant proper permissions to the writable path.

**Cannot bind port 80.** A non-root process lacks the capability to bind low ports. Use a higher internal port like 8080 and publish the appropriate host port, or grant the minimal capability if truly required.

**Entrypoint invokes a package manager or chown.** The script assumes it is running as root. Move installation steps into the build stage and prepare permissions before switching `USER`.

**Cannot find HOME or username.** The image may only have a numeric UID or lack a passwd entry. Create an appropriate account entry or configure `HOME` explicitly if needed by the application.

**Volume works on dev machines but fails in production.** UID/GID, NFS, CSI driver, user namespaces, or host filesystems differ. Check permissions in the actual deployment environment.

**Container runs as root even though the image declares non-root.** The runtime or orchestrator may be overriding the user. Check Docker Compose `user`, `docker run --user`, and Kubernetes `securityContext`.

**Read-only root filesystem breaks the application.** The application is writing to `/tmp`, `/run`, or system directories. Provide dedicated writable mounts for required paths.

**Does not receive signals on stop.** The shell entrypoint does not use `exec`, or the main process does not handle signals. Use exec form and verify shutdown behavior.

**Using chmod 777 to fix permission errors.** Overly broad permissions expand the write surface. Use minimal UID/GID, groups, ACLs, and modes.

## 18. Workflow for Converting an Image to Non-Root

When hardening an existing image, follow these steps in order:

1. Identify the main process, entrypoint, and all initialization scripts.
2. List all files and directories the application needs to read or write.
3. Create a dedicated user/group with an appropriate UID/GID.
4. Grant minimal ownership and mode on runtime directories.
5. Use `COPY --chown` for artifacts and files that should belong to the application user.
6. Set `USER` before `ENTRYPOINT`/`CMD` in the runtime stage.
7. Adjust the application port so low-port binding privileges are not required if possible.
8. Check bind mounts, named volumes, and UID/GID on the host.
9. Remove unnecessary root operations from the entrypoint.
10. Test with a read-only root filesystem and minimal capabilities.
11. Build the new image and check `Config.User`.
12. Run the container and verify the effective UID/GID of PID 1.
13. Test read/write functionality, health checks, signals, and shutdown.
14. Verify the runtime/orchestrator does not override the user back to root.
15. Document the UID/GID, write paths, and volume requirements in deployment documentation.

Migrate workloads one at a time and test in a staging environment before rolling out broadly. Permission errors often appear in overlooked paths such as caches, uploads, temp, or runtime directories.

## 19. Lab: Creating an Image That Runs as a Dedicated User

This lab creates a simple Alpine image, creates an `app` account, and verifies the process runs with a non-zero UID. Docker Engine or Docker Desktop is required.

### 19.1. Create the Dockerfile

~~~dockerfile
FROM alpine:3.20

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && install -d -o 10001 -g 10001 /app /var/lib/app

WORKDIR /app

COPY --chown=10001:10001 app.sh /app/app.sh
RUN chmod 0555 /app/app.sh

USER 10001:10001

CMD ["/bin/sh", "/app/app.sh"]
~~~

### 19.2. Create the Application Script

~~~sh
#!/bin/sh
set -eu

echo "Application identity:"
id

echo "Write test:"
date > /var/lib/app/started-at.txt
cat /var/lib/app/started-at.txt

exec sleep 3600
~~~

### 19.3. Build the Image

~~~bash
docker build -t nonroot-lab:1.0 .
~~~

### 19.4. Check the Default User

~~~bash
docker image inspect --format '{{.Config.User}}' nonroot-lab:1.0
~~~

The expected output is UID/GID `10001:10001` or the corresponding identity configured in the image.

### 19.5. Run the Container and Verify PID 1

~~~bash
docker run -d --name nonroot-lab nonroot-lab:1.0
docker logs nonroot-lab
docker exec nonroot-lab id
docker exec nonroot-lab sh -c 'grep -E "^(Uid|Gid):" /proc/1/status'
~~~

The output must show that the application process has a non-zero effective UID. The `started-at.txt` file must be created in `/var/lib/app`.

### 19.6. Attempt to Write to an Unpermitted Path

~~~bash
docker exec nonroot-lab sh -c 'touch /root/should-fail'
~~~

This command is expected to fail because the application user lacks write permission to `/root`. This is the desired least-privilege behavior.

### 19.7. Clean Up the Container

~~~bash
docker rm -f nonroot-lab
~~~

The lab image can be kept for further experiments or removed according to environment cleanup policies.

## 20. Checklist for Running Non-Root Applications

- [ ] Runtime Dockerfile declares a `USER` other than UID 0.
- [ ] User/group have UID/GID appropriate for the environment.
- [ ] Root is not used simply to avoid handling permissions.
- [ ] Binaries, JARs, scripts, and config files are readable by the application user.
- [ ] Only required runtime directories are granted write permissions.
- [ ] `COPY --chown` or an equivalent ownership mechanism is used properly.
- [ ] Entrypoint does not require a package manager, `sudo`, or unnecessary runtime `chown`.
- [ ] Process binds to an unprivileged port if possible.
- [ ] Bind mounts and named volumes have appropriate UID/GID, group, and mode.
- [ ] `chmod 777` is not used to work around permission errors.
- [ ] `HOME`, passwd entry, and supplementary groups are handled if needed by the application.
- [ ] Arbitrary UID support has been tested if required by the platform.
- [ ] Read-only root filesystem can be enabled with dedicated mounts for write paths.
- [ ] Unnecessary capabilities have been dropped.
- [ ] Runtime or orchestrator does not override user back to root.
- [ ] Effective UID/GID of PID 1 has been verified.
- [ ] Read/write operations, health checks, signals, and shutdown have been tested.
- [ ] No secrets or sensitive data are written into image layers.

## 21. Conclusion

Running applications as a non-root user restricts process privileges directly inside the container. The Dockerfile must create a dedicated user/group, prepare ownership for binaries and runtime directories, and then declare `USER` in the application runtime stage. For multi-stage builds, `USER` must be set in the runtime stage; a user in the build stage does not automatically carry over to a new stage.

At deployment time, check UID/GID on bind mounts and volumes, writable directory permissions, application ports, entrypoints, and runtime configurations that might override the user. Combining non-root execution with a read-only root filesystem, minimal capabilities, properly permissioned mounts, and verification of effective UID/GID reduces the blast radius when an application suffers a vulnerability. An image truly runs as non-root only when the main process has a non-zero UID identity and still operates with the minimal set of privileges required.
