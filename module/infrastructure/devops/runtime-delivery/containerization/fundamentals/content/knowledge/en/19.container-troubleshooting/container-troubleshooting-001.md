# Troubleshooting Workflow from Build to Pull, Create, and Run

When a container fails to run, error messages can appear at multiple points: during image build, while pulling the image from a registry, when creating the container, or when starting the process inside it. Each stage relies on different components of Docker Engine and the operating system. By identifying the failing stage first, operators can narrow the inspection scope, collect the right evidence, and avoid making unrelated configuration changes.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. This lesson establishes a diagnostic workflow across the image and container lifecycle, from build, pull, create, to start/run, along with inspection commands and how to interpret their results.

## 1. Viewing the Lifecycle by Stage

A typical Docker deployment workflow consists of:

~~~text
Dockerfile + build context
          |
          v
        BUILD
          |
          v
       IMAGE
          |
          +----------------------+
          |                      |
          v                      v
   PUSH to registry       PULL from registry
                                 |
                                 v
                              IMAGE
                                 |
                                 v
                              CREATE
                                 |
                                 v
                         Created container
                                 |
                                 v
                               START
                                 |
                                 v
                        Process in container
                                 |
                     +-----------+-----------+
                     |                       |
                     v                       v
                  RUNNING                  EXITED
~~~

Each command has a distinct role:

| Command | Stage | Primary Result |
|---|---|---|
| docker build | Build | Builds an image from a Dockerfile and build context |
| docker pull | Pull | Downloads image manifests and layers |
| docker create | Create | Creates a container from an image and configuration |
| docker start | Start | Starts an already-created container |
| docker run | Pull if needed, create, and start | Executes the sequence of operations to run a container |

Note that `docker run` is a high-level command that combines multiple steps. When it fails, you must determine whether it stopped at pull, create, or start. You can separate the steps using `docker pull`, `docker create`, and `docker start` to pinpoint the exact failure point.

## 2. Start by Identifying the Status and Error Message

Before modifying any configuration, record:

- The exact command executed, including all options.
- The working directory and Dockerfile name if building.
- The image name, tag, and digest if available.
- The Docker Engine and Docker CLI versions.
- The operating system, CPU architecture, and cgroup version if the issue is runtime-related.
- The failure timestamp, exit code, and the full first error message.
- The container ID, image ID, and logs if the container was already created.

Baseline inspection commands:

~~~bash
docker version
docker info
docker context show
docker ps -a
docker image ls
~~~

`docker version` reports the client and server versions. `docker info` provides daemon configuration, storage driver, runtime, cgroup driver/version, and environment limits. `docker context show` confirms which daemon the CLI is sending commands to; failures sometimes happen because an operator is targeting the wrong Docker context.

Do not delete containers, images, or volumes immediately upon seeing an error. First collect `inspect`, `logs`, `events`, and current state to preserve evidence.

## 3. Determining Whether the Error Belongs to Build, Pull, Create, or Run

Error messages usually indicate the stage:

| Symptom | Stage to Check First |
|---|---|
| Dockerfile parse error, failed to solve, checksum, or COPY failed | Build |
| denied, unauthorized, manifest unknown, TLS, or connection timeout | Pull/push registry |
| Conflict, invalid mount config, port is already allocated | Create |
| OCI runtime create failed, exec format error, permission denied | Start/runtime |
| Container starts and immediately exits, application exception | Process run |
| Container running but requests time out or health is unhealthy | Application, network, dependency, or health check |

A single error string can appear across multiple layers. For example, `permission denied` can occur while reading the build context, mounting a volume during create, or opening a device/file while the process runs. Rely on the exact error line and the moment it occurs, not just the error name alone.

## 4. Diagnosing the BUILD Stage

Build uses the Dockerfile, build context, builder, cache, base image, and dependency sources. A build failure may be caused by Dockerfile syntax, paths, read permissions, networking, registry access, architecture, or commands inside a build step.

### 4.1. Verify the Correct Dockerfile and Build Context

Command:

~~~bash
docker build -t example/api:dev .
~~~

The trailing dot specifies the current directory as the build context. If the Dockerfile is in a different location:

~~~bash
docker build -f docker/Dockerfile -t example/api:dev .
~~~

Common mistakes:

- The Dockerfile does not exist or has a case mismatch.
- The build context is set to the wrong directory.
- `COPY` or `ADD` references a file outside the build context.
- The file is excluded from the context by `.dockerignore`.
- The user runs the build from an unexpected working directory.

Check files and context:

~~~bash
pwd
ls -la
find . -maxdepth 2 -type f
~~~

On PowerShell:

~~~powershell
Get-Location
Get-ChildItem -Force
Get-ChildItem -Recurse -File | Select-Object -First 100 FullName
~~~

Paths in `COPY`/`ADD` are resolved relative to the build context, not arbitrarily from the directory containing the Dockerfile. If a file lies outside the context, choose an appropriate context or adjust the build layout.

### 4.2. Check .dockerignore

The `.dockerignore` file excludes files from the build context. An overly broad pattern can prevent files needed by `COPY` from being sent to the builder.

Example:

~~~text
*
!src/
!pom.xml
~~~

With this configuration, files not explicitly allowed may be excluded. If the Dockerfile needs `COPY README.md` while that file is ignored, the build can fail reporting that the source was not found.

Inspect it:

~~~bash
cat .dockerignore
~~~

Only un-ignore files that are genuinely needed. Do not include `.env` files containing secrets, private keys, `.git` directories, or sensitive artifacts in the build context unnecessarily.

### 4.3. Read Build Logs Step by Step

Run the build with clearer output:

~~~bash
docker build --progress=plain -t example/api:debug .
~~~

With Buildx:

~~~bash
docker buildx build --progress=plain -t example/api:debug .
~~~

Find the first step that failed, not just the final line. Subsequent lines may only be downstream consequences of an earlier error.

Examples:

| Message | Possible Cause |
|---|---|
| failed to calculate checksum | Source file does not exist, is ignored, or cannot be read by the builder |
| COPY failed: file not found | Wrong context or wrong path |
| RUN command returned non-zero | Build command inside the image failed |
| no space left on device | Out of disk space or inodes in builder storage |
| failed to resolve source metadata | Could not retrieve base image metadata |
| network timeout | DNS, proxy, firewall, or registry/mirror issue |
| exec format error in a build step | Binary/script incompatible with architecture or bad shebang |

### 4.4. Check the Base Image and Architecture

A Dockerfile may have a `FROM` pointing to a nonexistent image, an incorrect tag, or an unreachable registry.

Inspect the manifest:

~~~bash
docker buildx imagetools inspect alpine:3.20
~~~

Check the host architecture:

~~~bash
docker info
~~~

Build for a specific platform:

~~~bash
docker buildx build --platform linux/amd64 -t example/api:amd64 .
~~~

If building on ARM while the image or binary only exists for `amd64`, verify emulation support, build platform, and target platform. Do not assume every `RUN` command in a Dockerfile will execute natively on the target platform.

### 4.5. Check Dependency and Package Repository Errors

`RUN` instructions can fail because a package repository is unreachable, a package was renamed, metadata is stale, or a version is no longer in the repository.

Example:

~~~dockerfile
RUN apt-get update && apt-get install -y curl
~~~

If `apt-get update` fails, inspect DNS/TLS/repository signature errors before altering package names. Do not disable package signature verification just to make a build pass quickly.

For Alpine:

~~~dockerfile
RUN apk add --no-cache curl
~~~

For RPM-based images:

~~~dockerfile
RUN dnf install -y curl && dnf clean all
~~~

Ensure the repository matches the base image and distribution version.

### 4.6. Check Build Secrets and Build Arguments

Build args are used to pass parameters, but you should not use `ARG` or `ENV` to embed passwords or tokens into an image. Values can appear in metadata, history, or build logs depending on how they are used.

BuildKit supports secret mounts:

~~~bash
docker build \
  --secret id=npmrc,src=.npmrc \
  -t example/api:dev .
~~~

In the Dockerfile:

~~~dockerfile
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
~~~

If the build cannot read the secret, verify the source file, secret ID, and `RUN --mount` syntax. Do not copy secrets into a layer just as a temporary workaround.

### 4.7. Check the Cache and Builder

Caching can cause a build to reuse stale results or mislead operators about which step actually executed. Try building without cache when you need to verify:

~~~bash
docker build --no-cache --progress=plain -t example/api:debug .
~~~

Do not wipe the entire builder cache without first checking disk usage or root cause. Inspect the builder:

~~~bash
docker buildx ls
docker buildx inspect
docker builder du
~~~

If the builder is remote or containerized, failures can occur inside the builder environment rather than on the daemon running production containers.

## 5. Diagnosing the PULL Stage

Pull fetches the image manifest and layers from a registry. Failures typically involve authentication, repository permissions, name/tag errors, manifest/platform mismatches, DNS/TLS/proxy issues, registry rate limits, or disk space.

### 5.1. Verify the Image Reference

An image reference typically has the form:

~~~text
[registry[:port]/][namespace/]repository[:tag]
~~~

Example:

~~~text
registry.example.com/team/api:1.4.2
~~~

If no registry is specified, Docker typically defaults to Docker Hub. If no tag is specified, the default tag is usually `latest`, which can cause the wrong version to be pulled.

Double-check:

- Registry hostname and port.
- Namespace/organization.
- Repository name.
- Tag or digest.
- Letter case in the repository path.

### 5.2. Registry Authentication and Access Permissions

Log in:

~~~bash
docker login registry.example.com
docker pull registry.example.com/team/api:1.4.2
~~~

Common messages:

| Message | Likelihood |
|---|---|
| unauthorized | Not authenticated or token expired |
| denied | Authenticated account lacks pull permission |
| repository does not exist | Wrong repository name or private repository is not visible |
| no basic auth credentials | CLI has no matching credential for the registry |

Do not pass passwords/tokens directly on the command line or paste them into tickets. Use interactive `docker login` or an appropriate credential helper/store. In CI, use pipeline secrets and a service account with least-privilege pull permissions.

### 5.3. Check Tag, Manifest, and Digest

A `manifest unknown` error usually indicates that the requested tag or manifest does not exist in the repository. Verify the name/tag and release source.

Inspect the manifest:

~~~bash
docker manifest inspect registry.example.com/team/api:1.4.2
~~~

Or using Buildx:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

Tags can move. When you must guarantee the exact artifact, pull by digest:

~~~bash
docker pull registry.example.com/team/api@sha256:0123456789abcdef
~~~

The digest in the example must be replaced with the real digest from your registry or verified manifest.

### 5.4. Platform Errors Without a Matching Manifest

The message `no matching manifest for linux/arm64/v8` can occur when the registry does not have an image manifest for the requested platform.

Check the list of supported platforms:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
~~~

If the image only supports `linux/amd64` while the host is ARM64, options include:

- Publishing a multi-platform image that includes the required architecture.
- Selecting an image tag that supports the target platform.
- Using emulation if the workload and environment support it.
- Building the image for the target platform.

Do not use `--platform` to mask incompatible binaries. You must verify that every executable inside the image can run on the target.

### 5.5. DNS, Proxy, TLS, and Firewall

Pull can fail before the registry even returns a manifest:

- DNS does not resolve the hostname.
- Proxy is not configured for the Docker daemon.
- Firewall blocks HTTPS traffic.
- TLS certificate is untrusted or expired.
- Host clock skew causes the certificate to appear not yet valid or expired.
- Registry mirror is unreachable.

Check DNS and connectivity from the host:

~~~bash
nslookup registry.example.com
curl -Iv https://registry.example.com/v2/
~~~

The `/v2/` endpoint may return `200` or `401` depending on authentication; a `401` response is not necessarily a network failure. It indicates the server responded and requires authentication.

The Docker daemon may use a different proxy configuration than your current shell. If `curl` succeeds in the terminal while `docker pull` fails, check the daemon/service proxy configuration rather than just terminal environment variables.

Do not disable TLS verification or mark a registry as insecure just to bypass certificate errors. Fix CA trust, hostname, certificate chain, or registry configuration properly.

### 5.6. Rate Limits and Storage Space

Registries can limit request counts or bandwidth. Check response codes, `retry-after` headers, and registry messages. Logging in can change the applicable quota.

If pull reports `no space left on device`, inspect the filesystem hosting the Docker data root:

~~~bash
docker info
df -h
df -i
docker system df
~~~

Running out of inodes can trigger errors even when free bytes remain. Do not immediately run a broad `prune`; first identify which images, containers, and volumes are in use and what data can be safely removed.

## 6. Diagnosing the CREATE Stage

Create initializes container metadata and runtime configuration based on the image and options such as environment variables, command, ports, networks, mounts, user, capabilities, and resource limits. A container can be created without being started yet.

Isolate the step:

~~~bash
docker create --name api-debug \
  -p 8080:8080 \
  example/api:1.4.2
~~~

If `create` fails, focus on container configuration and host resources rather than application logs.

### 6.1. Container Name Conflicts

A `Conflict` message can appear when the container name is already in use, even if the old container is in the `exited` state.

Check:

~~~bash
docker ps -a --filter name=api-debug
~~~

If the old container must be kept, use a different name. If confirmed safe to remove the old container:

~~~bash
docker rm api-debug
~~~

Do not delete a container before checking its mounts or important data. Data in its writable layer will be lost when the container is removed.

### 6.2. Port Conflicts

Errors such as `port is already allocated` or `bind: address already in use` indicate that the host port is already used by another process or container.

Check running containers:

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
~~~

On Linux:

~~~bash
ss -ltnp
~~~

On Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen
~~~

Choose a different host port or stop the service holding the port after identifying its owner. Example:

~~~bash
docker create --name api-debug -p 8081:8080 example/api:1.4.2
~~~

Here `8081` is the host port and `8080` is the container port. Ensure the application actually listens on port `8080` inside the container.

### 6.3. Bind Mount and Volume Errors

Errors such as `invalid mount config`, `bind source path does not exist`, or `permission denied` usually relate to the source path, mount type, or filesystem permissions.

Check the source path on the host:

~~~bash
ls -ld /srv/app/config
findmnt -T /srv/app/config
~~~

Example read-only mount:

~~~bash
docker create --name api-debug \
  --mount type=bind,source=/srv/app/config,target=/app/config,readonly \
  example/api:1.4.2
~~~

Distinguish between:

- Bind mounts, which use a specific path on the host.
- Named volumes, which are managed by Docker.
- `tmpfs`, which stores temporary data in memory.

On Windows/macOS with Docker Desktop, the source path must be shared or inside an allowed mount location. Filesystem permissions and path mapping can differ from native Linux.

When using `--mount`, Docker typically errors out if the source path does not exist. With `-v` syntax, in some cases Docker automatically creates the host directory, causing the mount to succeed while the application fails to find the expected files.

### 6.4. Checking Networks and DNS During Create

If a nonexistent network is specified, container creation can fail:

~~~bash
docker network ls
docker network inspect app-net
~~~

Create the network if needed:

~~~bash
docker network create app-net
~~~

If the container uses network aliases, static IPs, or an external network in Compose, verify that the network and subnet are valid and do not overlap existing routes.

### 6.5. Checking User, Capabilities, and Security Options

Settings such as `user`, read-only rootfs, `cap-drop`, `seccomp`, AppArmor/SELinux, and device mappings can prevent a container from being created or started on a specific host.

Check the image user:

~~~bash
docker image inspect example/api:1.4.2
~~~

Review the create options used. If permission errors appear at start, do not immediately enable `privileged`. Identify which file, device, or system call is being denied and adjust the required UID/GID, group, capability, or policy.

## 7. Diagnosing the START and RUN Stages

Once the container is created, `start` instructs the runtime to launch the process according to `Entrypoint` and `Cmd`. Failures can occur during runtime setup or inside the application itself.

Isolate the step:

~~~bash
docker start api-debug
docker ps -a --filter name=api-debug
~~~

If the container transitions to `exited`, collect the exit code, `logs`, and `inspect` output before making changes.

### 7.1. Reading Status and Exit Code

~~~bash
docker ps -a
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} error={{.State.Error}} oom={{.State.OOMKilled}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' \
  api-debug
~~~

An exit code is only a signal; it does not explain the cause by itself. Common conventions:

| Exit Code | Common Interpretation |
|---:|---|
| 0 | Process exited successfully |
| 1 | General application error |
| 2 | Invalid argument usage or syntax error per application |
| 126 | Command found but cannot be executed |
| 127 | Command not found |
| 137 | Process terminated by SIGKILL; possibly due to OOM or manual kill |
| 139 | Possibly SIGSEGV |
| 143 | Possibly SIGTERM |

Exact meaning depends on the program and how the shell/runtime translates signals into exit codes. For instance, exit `137` does not prove OOM by itself; check `OOMKilled`, kernel logs, and events.

### 7.2. Reading Logs

~~~bash
docker logs --timestamps --tail=200 api-debug
~~~

Follow logs:

~~~bash
docker logs -f api-debug
~~~

If logs are empty:

- The application may write logs to a file instead of `stdout`/`stderr`.
- The process may have exited before initializing its logger.
- The container may have failed before the process started.
- The logging driver or log configuration may affect readability.

Prefer configuring applications to log to `stdout`/`stderr` so the Docker logging driver can collect them. If logging to files, mount a volume and manage rotation, permissions, and disk space.

### 7.3. Checking Entrypoint and Cmd

Docker uses `Entrypoint` and `Cmd` to determine the startup process. Inspect the image:

~~~bash
docker image inspect --format \
  'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}} workdir={{.Config.WorkingDir}} user={{.Config.User}}' \
  example/api:1.4.2
~~~

Inspect the container:

~~~bash
docker inspect --format \
  'path={{.Path}} args={{json .Args}}' \
  api-debug
~~~

Common causes:

- `Entrypoint` points to a nonexistent file.
- The script lacks the executable bit.
- The shebang points to an interpreter missing from the image.
- The file uses CRLF line endings, causing the shell to report an interpreter error.
- `WorkingDir` does not exist or the application assumes a different directory.
- A `CMD` override unintentionally replaces required arguments.

You can try overriding the command to diagnose if the image includes a shell:

~~~bash
docker run --rm --entrypoint sh example/api:1.4.2 -c 'pwd; ls -la'
~~~

Distroless images may have no shell. In that case, use a compatible debug image, filesystem analysis tools, or a purpose-built diagnostic image. Do not modify production images by casually installing a shell.

### 7.4. Exec Format Error

This error commonly appears when a binary does not match the CPU architecture or a script has an invalid shebang.

Check the image platform:

~~~bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' example/api:1.4.2
docker info
~~~

Inspect the binary in an environment with tools available:

~~~bash
file /path/to/app
~~~

Build for the right target platform or publish a multi-platform manifest. If using a script, check the first line, interpreter, and line endings.

### 7.5. Permission Denied at Application Runtime

Possible causes:

- The process runs as a UID/GID without read/write permission to the file.
- A bind mount has a different owner/group than the container user.
- A script lacks the execute bit.
- The root filesystem is read-only.
- SELinux/AppArmor blocks access.
- Seccomp or capabilities disallow a system call.
- Device cgroups or device node permissions block device access.

Check the user:

~~~bash
docker inspect --format '{{.Config.User}}' api-debug
~~~

Check mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' api-debug
~~~

Do not use `chmod 777` or `privileged` as a first resort. Identify the required UID/GID and permissions and fix them with minimal scope.

### 7.6. OOM and Resource Limits

A container can be killed by the kernel when exceeding its memory limit. Check:

~~~bash
docker inspect --format \
  'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} memory={{.HostConfig.Memory}}' \
  api-debug
~~~

Check resource usage:

~~~bash
docker stats api-debug
~~~

On Linux, check kernel logs if permitted:

~~~bash
dmesg -T
~~~

If `OOMKilled` is `true`, review the memory limit, working set, heap, caches, worker count, and child processes. Raising the limit may help, but investigate leaks or application configuration first.

CPU throttling can make an application slow or time out even while the container remains `running`. Inspect CPU quota/period, CPU usage, and cgroup `cpu.stat` if CPU limits are suspected.

### 7.7. Container Running but Application Not Serving

The `running` state only indicates that the main process is still alive. It does not prove the application is ready to handle requests.

Check:

- Is the application listening on the right address and port?
- Is the host port published properly?
- Are health checks passing?
- Do DNS and network connectivity to dependencies work?
- Are the database, queue, or external APIs ready?
- Are TLS certificates, secrets, and environment variables valid?

Check ports:

~~~bash
docker port api-debug
docker inspect --format '{{json .NetworkSettings.Ports}}' api-debug
~~~

Check health:

~~~bash
docker inspect --format '{{json .State.Health}}' api-debug
~~~

If health status is `unhealthy`, read the health check logs and compare them against the process state. Health check commands run inside the container, so any referenced binary or shell must exist in the image.

## 8. Using inspect to View the Final Configuration

`docker inspect` is a critical checkpoint because runtime configuration can differ from initial expectations due to defaults, overrides, or Compose merging.

~~~bash
docker inspect api-debug
~~~

Key sections to inspect:

| Section | Contents |
|---|---|
| Config | Entrypoint, Cmd, Env, User, WorkingDir, Healthcheck |
| State | Status, ExitCode, Error, OOMKilled, StartedAt, FinishedAt |
| HostConfig | Port bindings, mounts, restart policy, resource limits, security options |
| NetworkSettings | Networks, IP addresses, port mappings |
| Mounts | Source, destination, read/write |
| Image | Image ID/digest used |

Filter specific fields:

~~~bash
docker inspect --format \
  'image={{.Image}} status={{.State.Status}} user={{.Config.User}} workdir={{.Config.WorkingDir}}' \
  api-debug
~~~

`inspect` output may contain sensitive environment variables or paths. Share only the necessary fields and redact secrets before adding output to a ticket.

## 9. Using events to Reconstruct the Failure Sequence

Docker `events` records state changes such as `create`, `start`, `die`, `oom`, `destroy`, and `pull`.

~~~bash
docker events --since 30m
~~~

Filter by container:

~~~bash
docker events --filter container=api-debug
~~~

Events help confirm whether a container was created, started, died, or killed by OOM. This is especially useful when failures happen in automated pipelines and operators cannot observe them live.

Events do not replace application logs. Events describe occurrences in Docker Engine, whereas logs contain output written by the process.

## 10. Checking the Docker Daemon and Runtime

If multiple containers fail during create/start simultaneously, the cause may lie in the Docker daemon, `containerd`, the OCI runtime, the storage driver, or the host kernel.

Check:

~~~bash
docker info
docker version
~~~

On Linux using systemd:

~~~bash
systemctl status docker
journalctl -u docker --since "30 minutes ago"
~~~

Depending on the version, `containerd` has its own service logs:

~~~bash
systemctl status containerd
journalctl -u containerd --since "30 minutes ago"
~~~

Do not restart the daemon immediately upon seeing a single container failure. Restarting can disrupt running workloads and lose diagnostic evidence. First determine whether the issue affects multiple containers and relates to the daemon, or is isolated to one image/application.

## 11. Checking Storage and Filesystem

Create or start errors can stem from the Docker storage driver, backing filesystem, inodes, or disk space.

~~~bash
docker info
docker system df
df -h
df -i
~~~

Symptoms:

- `no space left on device`: disk space or inodes may be exhausted.
- `read-only file system`: filesystem remounted read-only or mount option disallows writes.
- `overlay mount failed`: issue with storage driver, backing filesystem, or kernel.
- `device or resource busy`: mount/namespace or process still holding the resource.

Inspect the Docker Root Dir and the filesystem hosting it. Do not manually delete overlay directories or metadata inside the Docker data root. Use the Docker CLI and proper maintenance procedures.

## 12. Checking Networking After the Container Starts

If the process is running but unreachable:

~~~bash
docker network ls
docker network inspect app-net
docker inspect --format '{{json .NetworkSettings.Networks}}' api-debug
~~~

Check from inside the container if tools exist:

~~~bash
docker exec api-debug getent hosts database
docker exec api-debug sh -c 'cat /etc/resolv.conf'
~~~

If the image lacks a shell or `getent`, run a temporary debug container on the same network or use available diagnostic tools.

Common causes:

- Containers are not on the same user-defined network.
- Using IP addresses instead of service names when IPs change.
- Incorrect or unreachable DNS resolver.
- Application binds only `127.0.0.1` inside the container instead of `0.0.0.0`.
- Host firewall or network policy blocks traffic.
- Port mapping direction `host:container` is reversed.
- Dependency is not yet healthy or ready.

## 13. Checking Environment and Application Configuration

An application may start and immediately exit due to missing environment variables, wrong dependency URLs, or unmounted secrets.

List configured variable names without printing sensitive values:

~~~bash
docker inspect --format '{{range .Config.Env}}{{println (index (split . "=") 0)}}{{end}}' api-debug
~~~

If you must inspect values, do so only in an authorized environment and never paste secrets into logs or tickets.

Common issues:

- Required variable was not passed.
- Env file was not loaded.
- Compose interpolated a variable to an empty string.
- Variable name typo or case mismatch.
- Secret path does not exist or cannot be read by the process.
- Dependency URL, hostname, or port is wrong.

Compare the runtime configuration against application documentation and a known-working environment.

## 14. Checking Health Checks and Restart Loops

Containers with a restart policy can repeat start/exit cycles. Check:

~~~bash
docker ps -a
docker inspect --format \
  'restart={{.HostConfig.RestartPolicy.Name}} count={{.RestartCount}} state={{.State.Status}} exit={{.State.ExitCode}}' \
  api-debug
~~~

Inspect logs and events over time:

~~~bash
docker logs --timestamps --tail=200 api-debug
docker events --filter container=api-debug --since 15m
~~~

A restart loop is usually a symptom, not the root cause. Look for the first failure causing the process to exit: missing config, unavailable dependency, failed migration, permission error, OOM, or application bug.

Health checks do not automatically restart a container solely for being `unhealthy` in all configurations. Restart policies primarily react to process exit; distinguish `unhealthy` from `exited`.

## 15. Isolating a Container to Reproduce the Failure

When unsure whether an error comes from the image or deployment configuration, run the container with a minimal configuration:

~~~bash
docker run --rm --name api-minimal example/api:1.4.2
~~~

Then add options incrementally:

1. Environment variables.
2. Network.
3. Volumes/mounts.
4. Port bindings.
5. User/group and security options.
6. Resource limits.
7. Health check or restart policy.

When the failure appears after a specific addition, focus on what was just added. This reduces the number of variables while isolating the issue.

If you need to keep the container for inspection after the process exits, omit `--rm`:

~~~bash
docker run --name api-debug example/api:1.4.2
docker inspect api-debug
docker logs api-debug
~~~

Remove the container once evidence has been saved and you confirm no data in the writable layer is needed:

~~~bash
docker rm api-debug
~~~

## 16. Using docker create and start to Split Errors from docker run

`docker run` performs pull (if needed), create, and start. You can split them:

~~~bash
docker pull example/api:1.4.2
docker create --name api-debug example/api:1.4.2
docker inspect api-debug
docker start api-debug
docker logs api-debug
~~~

Interpretation:

- Pull fails: check registry, auth, manifest, network, and storage.
- Create fails: check container config, ports, mounts, networks, and resources.
- Start fails: check OCI runtime, user, capabilities, mounts, devices, and kernel.
- Start succeeds but process exited: check entrypoint, command, config, and application logs.
- Process running but unready: check health, network, and dependencies.

Splitting the commands ties the error to the exact stage and preserves container metadata when needed.

## 17. Decision-Tree Troubleshooting Workflow

~~~text
Docker command fails
        |
        v
Did the error happen at build?
   | Yes
   v
Dockerfile / context / ignore / RUN / base image / builder
   |
   +-- No
        |
        v
Did the error happen at pull?
   | Yes
   v
Reference / auth / permission / manifest / platform / DNS / TLS
   |
   +-- No
        |
        v
Was the container created?
   | No
   v
Create config / name / port / mount / network / resource
   |
   +-- Yes
        |
        v
Did the container start?
   | No
   v
Runtime / namespace / security / filesystem / device
   |
   +-- Yes
        |
        v
Is the process still running?
   | No
   v
Exit code / logs / entrypoint / env / permission / OOM
   |
   +-- Yes
        |
        v
Is the app healthy and reachable?
   | No
   v
Health check / port / DNS / network / dependency / resource
~~~

## 18. Isolation Example: Build Succeeds but Pull Fails

Suppose:

~~~bash
docker build -t registry.example.com/team/api:1.4.2 .
docker push registry.example.com/team/api:1.4.2
~~~

The build succeeds, but the deployment host runs:

~~~bash
docker pull registry.example.com/team/api:1.4.2
~~~

and receives `unauthorized`.

Workflow:

1. Verify the registry, repository, and tag are correct.
2. Run `docker login` against the right registry.
3. Confirm the account has pull permission on the repository.
4. Check the credential helper or CI secret.
5. Retry the pull and record the response.

Do not rebuild the image to fix a pull authentication error. An already-built image is not the cause when the registry denies access.

## 19. Isolation Example: Pull Succeeds but Create Fails

Suppose:

~~~bash
docker pull example/api:1.4.2
docker create --name api -p 8080:8080 example/api:1.4.2
~~~

Create reports that port `8080` is already in use.

Workflow:

1. Check `docker ps` to identify any container publishing that port.
2. Check host sockets using `ss` or the OS networking tool.
3. Identify the service owning the port.
4. Choose a different host port or update the existing service configuration.
5. Recreate the container and inspect the port mapping.

Do not modify the Dockerfile or image, as the issue lies in host port configuration.

## 20. Isolation Example: Create Succeeds but Start Fails

Suppose a container is created, but `start` reports `permission denied` when opening a mounted file:

~~~bash
docker inspect api-debug
docker start api-debug
docker logs api-debug
~~~

Workflow:

1. Inspect `Mounts` to identify the host source and container destination.
2. Check owner, group, mode, and ACLs on the source path.
3. Check `Config.User` to see the container UID/GID.
4. Check SELinux/AppArmor if enabled on the host.
5. Try a read-only mount if the application only needs read access.
6. Adjust ownership/group or policy on the specific path.

Do not enable `privileged` or run `chmod 777` across entire host directories to bypass the error.

## 21. Isolation Example: Container Runs and Immediately Exits

Suppose:

~~~bash
docker run -d --name api example/api:1.4.2
docker ps -a
~~~

The container is in the `exited` state with exit code `1`.

Workflow:

1. Read `docker logs --timestamps api`.
2. Inspect `State.Error`, `ExitCode`, and `OOMKilled`.
3. Check `Entrypoint`, `Cmd`, `Env`, `User`, and `WorkingDir`.
4. Verify dependencies, database URL, and secrets.
5. Run a diagnostic command if the image supports it.
6. Reproduce with a minimal configuration and add parts incrementally.

Do not raise the restart policy to hide a process exit error. Find the first failure and fix it.

## 22. Collecting a Minimal Evidence Bundle for a Ticket

An incident report should contain enough information for someone else to reproduce it:

| Evidence | Command or Source |
|---|---|
| Docker client/server | `docker version` |
| Daemon config | `docker info` |
| Docker context | `docker context show` |
| Image reference | Pull/build command and `image inspect` |
| Container state | `docker ps -a`, `docker inspect` |
| Exit code/OOM | `State` in `inspect` |
| Application logs | `docker logs` |
| Runtime events | `docker events` |
| Port mapping | `docker port` and `NetworkSettings` |
| Mounts | `Mounts` in `inspect` |
| Storage | `docker system df`, `df -h`, `df -i` |
| Host daemon logs | `journalctl` or OS logs |

Record timestamps, timezone, host/daemon context, and image digest. Mask tokens, passwords, secrets, personal data, and sensitive environment variables before sharing.

## 23. Quick Diagnostic Commands by Stage

~~~bash
# Build
docker build --progress=plain -t example/api:debug .

# Pull
docker login registry.example.com
docker pull registry.example.com/team/api:1.4.2

# Create
docker create --name api-debug -p 8081:8080 example/api:1.4.2
docker inspect api-debug

# Start
docker start api-debug

# Runtime evidence
docker ps -a
docker logs --timestamps --tail=200 api-debug
docker inspect api-debug
docker events --filter container=api-debug --since 15m
docker stats api-debug
~~~

Run commands step by step and record the first stage that fails. Do not blindly execute the entire sequence if an earlier step has already errored.

## 24. When to Use exec vs. When to Use a Debug Container

If the container is running and includes a shell:

~~~bash
docker exec -it api-debug sh
~~~

You can check:

- Processes and file descriptors.
- Configuration files and permissions.
- DNS resolver.
- Routes and dependency connectivity.
- Environment visible to the process.

Not every image includes a shell or utilities like `curl`, `ping`, or `nslookup`. For distroless images, use a compatible debug image on the same network or an ephemeral debug mechanism supported by the platform. Do not add debug tools into production images just for a temporary incident.

If the container has exited, `docker exec` cannot run. Use `logs`, `inspect`, `image inspect`, or create a new debug container with an appropriate command override.

## 25. Distinguishing Docker Engine Errors from Application Errors

| Symptom | Likely Layer |
|---|---|
| Daemon unresponsive, multiple Docker commands time out together | Docker Engine/service/socket/context |
| Pulling multiple images times out | DNS/proxy/firewall/registry/network |
| Multiple containers fail to mount the same filesystem | Host storage/kernel/driver |
| One specific image always fails with `exec format error` | Platform or binary inside the image |
| Container creates fine but app exits with a stack trace | Application or configuration |
| Container running but dependencies time out | Network, DNS, dependency readiness |
| Multiple containers hit OOM simultaneously | Host memory pressure or parent cgroup limit |

Layering helps assign ownership cleanly: image/build team, registry/platform team, host/container runtime team, or application team.

## 26. Actions to Avoid Without Evidence

- Do not run `docker system prune -a` or delete volumes out of guesswork.
- Do not manually delete files inside the Docker Root Dir.
- Do not enable `privileged` to bypass every permission error.
- Do not disable TLS verification just to pull from a registry.
- Do not run broad `chmod 777` on host directories.
- Do not increase memory/CPU limits before checking OOM, throttling, and actual usage.
- Do not restart the Docker daemon without evaluating impact on other workloads.
- Do not swap a production image tag to `latest` as a test.
- Do not delete a container before collecting logs, `inspect`, and required data.

Cleanup, recreation, or restart actions can destroy evidence or disrupt other services. Perform them only after understanding the blast radius and ensuring critical data is protected.

## 27. End-of-Session Troubleshooting Checklist

An incident should only be closed when:

- The first failing stage has been identified.
- The reproduction command and error message have been recorded.
- The relevant image digest and container ID have been noted.
- The error has been classified as build, registry, create, runtime, or application.
- Effective configuration has been verified with `inspect`.
- `logs`/`events` and exit/OOM state have been reviewed if the container ran.
- The root cause has been determined or open hypotheses documented.
- The minimal necessary fix has been applied.
- The stage has been re-tested and confirmed successful.
- Subsequent stages and application health have been verified.
- Impact on workloads, volumes, and host has been assessed.
- Runbooks or alerts have been updated to prevent recurrence.

## Conclusion

Effective Docker troubleshooting starts by identifying whether the command failed at build, pull, create, or start/run. Build failures require inspecting the Dockerfile, context, `.dockerignore`, builder, base image, and dependencies; pull failures require checking the image reference, authentication, manifest, platform, DNS, TLS, and storage; create failures require checking names, ports, mounts, networks, and runtime options; start/run failures require inspecting the OCI runtime, entrypoint, user, permissions, resources, logs, exit codes, and dependencies. Splitting `docker run` into `pull`, `create`, and `start`, combined with `inspect`, `logs`, `events`, and host metrics, enables evidence-based isolation, targeted fixes at the right layer, and minimal unrelated changes.
