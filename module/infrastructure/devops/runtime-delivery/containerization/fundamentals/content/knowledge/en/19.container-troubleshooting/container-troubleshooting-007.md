# Missing Commands When Using Minimal or Distroless Base Images

Containers built on minimal base images often lack the full shell, package manager, and administrative utilities found on a standard Linux machine. `Distroless` images go further by intentionally stripping shells and nearly all interactive tools from the runtime filesystem, keeping only the language runtime and libraries needed to execute the application. Consequently, familiar commands such as `sh`, `bash`, `ls`, `ps`, `curl`, `cat`, or `apt` may not exist inside the container.

Seeing `command not found` in these environments does not necessarily mean the container is broken. The image may simply be built as designed for a small footprint and reduced attack surface. You must distinguish between a command absent from the image, a command present but omitted from `PATH`, a file lacking execute permissions, a missing interpreter or dynamic loader, a CPU architecture mismatch, and shell invocation mistakes. Each scenario requires a different diagnostic approach.

In the **Common Container Troubleshooting** chapter, learners practice analyzing errors from image configuration, runtime state, and running processes. This material belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners package and run images while managing networking, storage, resources, security, and deployment lifecycles.

## 1. Why Do Minimal Base Images Lack Familiar Commands?

A container image is not a full desktop or server Linux installation. It only needs to supply the filesystem, libraries, runtime, and executables required by the workload. Image authors intentionally strip components that do not serve the running application.

Common image families:

| Image Family | Characteristics | Tools Typically Included |
|---|---|---|
| Full distribution | Close to a complete Linux userspace | Shell, package manager, core utilities, admin tools |
| Slim/minimal | Removes docs, caches, and unneeded packages | May keep a shell and some tools, though incomplete |
| Alpine | Uses `musl` libc and BusyBox in common builds | BusyBox applets, `sh`, `apk`; lacks many GNU utilities by default |
| Distroless | Keeps only the runtime and required libraries | Usually no shell or package manager |
| Scratch | Empty base layer | Only files explicitly copied into the image |

Never infer exact installed tools solely from a tag name. A `slim` image may lack `curl`; an Alpine image may have `sh` without `bash`; a `distroless` image may contain only the application binary and runtime libraries.

### 1.1. Why Does Distroless Remove the Shell?

Shells and admin tools help during troubleshooting, yet they also increase the number of executables, libraries, and parsers exposed to vulnerabilities. A smaller runtime image can:

- Reduce the number of packages requiring security patching.
- Shrink the attack surface if the application is compromised.
- Reduce image size and transfer times.
- Make clear which executables are strictly needed to run the workload.
- Limit an attacker's ability to probe or pivot using preinstalled tools ("living off the land").

In exchange, operators cannot assume `docker exec -it app sh` will open a shell. Observability must come from the Docker host, application telemetry, or a separate debug environment.

### 1.2. Distroless Still Runs Applications Normally

A container does not need a shell to run an executable. The runtime launches the process declared in the image or container run configuration. For example, a Java `distroless` image invokes the JVM directly:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/orders.jar"]
~~~

Docker executes `java` with those arguments. No `/bin/sh -c` wrapper is needed when using exec form. The Java process still receives signals, logs to `stdout`/`stderr`, and runs normally.

## 2. Distinguishing Different `command not found` Errors

The exact error depends on where the command was invoked and which component failed to locate the executable.

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `/bin/sh: curl: not found` | Shell exists, yet `curl` is not installed | Check installed packages and image contents |
| `exec: sh: executable file not found in PATH` | Docker cannot find the `sh` executable | Check whether the image includes a shell and inspect `PATH` |
| `exec: /bin/bash: no such file or directory` | `/bin/bash` path does not exist | Verify the exact path and image family |
| `No such file or directory` despite visible file | Missing interpreter or dynamic loader | Check shebang, ELF interpreter, and libraries |
| `Permission denied` | File lacks execute permission, `noexec` mount, or policy block | Check mode, mount options, and security policies |
| `Exec format error` | Binary wrong architecture or unsupported format | Check image and binary architectures |
| `command not found` only inside a script | Script's `PATH`, shebang, or environment differs from terminal | Inspect the script and execution environment |

Before installing extra tools, determine whether the failure came from the Docker CLI, a shell inside the container, the entrypoint, a script, or the application itself.

### 2.1. The Shell Reports `command not found`

If a container has a shell and you run:

~~~bash
docker exec app sh -c 'curl http://localhost:8080/health'
~~~

the shell reports `curl: not found` if `curl` is missing or its directory is absent from `PATH`. This indicates a missing utility inside the container; the Docker daemon and application may still be healthy.

If you only need to test the app from the host, run `curl` on the host or via an external probe. You do not need to add `curl` to the production image.

### 2.2. Docker Cannot Find the Executable to Run

The command:

~~~bash
docker exec -it app sh
~~~

asks Docker to spawn `sh` inside the container. If the image has no shell, Docker fails reporting executable not found. `docker exec` does not inject a shell or download packages into the container.

You can invoke executables that do exist directly:

~~~bash
docker exec app java -version
docker exec app /app/bin/healthcheck
~~~

This works only if the executable is present, accessible under permissions, and the container is in a state allowing `exec`.

### 2.3. Shell Builtins Are Not Standalone Executables

Commands such as `cd`, `export`, `alias`, or `ulimit` are shell builtins. Docker cannot execute them as standalone binaries:

~~~bash
docker exec app cd /app
~~~

Even if the image has a shell, this fails because no standalone `cd` binary exists. When a shell exists, invoke it explicitly:

~~~bash
docker exec app sh -c 'cd /app && pwd'
~~~

On `distroless` without a shell, replace the action with an existing executable or an external tool. Never assume arbitrary command strings can be passed directly to `docker exec`.

## 3. Inspecting Image Configuration Before Debugging

Identify which image, command, and user the container actually uses. The following Docker CLI commands run from the host and require no shell inside the image.

### 3.1. Identifying Container and Image

~~~bash
docker ps -a
docker inspect app
~~~

Extract key fields:

~~~bash
docker inspect -f 'image={{.Config.Image}} path={{.Path}} args={{json .Args}} user={{.Config.User}}' app
~~~

Also inspect entrypoint, command, and `PATH` configuration:

~~~bash
docker inspect -f 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}} env={{json .Config.Env}}' app
~~~

Environment output can contain sensitive data if image or container settings were mishandled. Never paste raw output into public logs.

### 3.2. Inspecting Image Metadata

~~~bash
docker image inspect example/orders-api:1.0
docker image history --no-trunc example/orders-api:1.0
~~~

`image inspect` reports OS, architecture, `Config.User`, `Entrypoint`, `Cmd`, and `Env`. `history` shows build steps, though it is not a full filesystem manifest and does not guarantee a given binary exists in the final layer.

If the container uses a mutable tag, check the image ID and digests to ensure you are inspecting the exact artifact:

~~~bash
docker inspect -f 'imageID={{.Image}}' app
docker image inspect -f 'id={{.Id}} digests={{json .RepoDigests}}' example/orders-api:1.0
~~~

### 3.3. Checking Status and Logs

~~~bash
docker inspect -f 'status={{.State.Status}} exit={{.State.ExitCode}} error={{.State.Error}}' app
docker logs --timestamps app
~~~

`docker logs` reads `stdout`/`stderr` captured by the logging driver. If the app writes exclusively to log files, use its logging mechanism or extract files via `docker cp` where appropriate.

## 4. Checking `PATH` and Executables

`command not found` can mean the executable is absent from the image or present outside `PATH`.

If the container includes a shell:

~~~bash
docker exec app sh -c 'printf "%s\n" "$PATH"'
docker exec app sh -c 'command -v java'
~~~

`command -v` is a shell utility for resolving commands. If no shell exists, use `docker inspect` to view configured environment variables or inspect the filesystem from the host.

### 4.1. Invoking by Absolute Path

If you know where the binary resides, invoke it directly:

~~~bash
docker exec app /usr/bin/java -version
~~~

If the absolute path works while the short name fails, check `PATH`. `PATH` can differ across the image config, entrypoint scripts, `docker exec`, and the application's own environment.

### 4.2. Do Not Rely on `which` or `whereis`

`which`, `whereis`, and `find` may also be absent from minimal images. When they are missing:

- Use `docker inspect` to check configuration.
- Use `docker cp` to retrieve files for inspection.
- Use external diagnostic tools against the same filesystem or data.
- Use an appropriate debug image if an interactive shell and utilities are needed.

Avoid installing a full toolset into production images solely to look up an executable.

## 5. Errors from Missing Shebang or Interpreter

A script can exist with execute permission yet still report `not found` if its shebang interpreter is absent from the image.

Example script:

~~~sh
#!/bin/bash
echo "starting"
~~~

If the image lacks `/bin/bash`, running the script fails reporting a missing file or interpreter. Sometimes the error appears as `No such file or directory` even though the script file exists.

Inspect the first line in an environment with tools:

~~~bash
head -n 1 start.sh
~~~

If the image lacks `head`, extract the file with `docker cp` or check the source on the host.

### 5.1. Shebangs with Absolute Paths

Shebangs usually specify the interpreter explicitly:

~~~sh
#!/bin/sh
~~~

or:

~~~python
#!/usr/bin/env python3
~~~

In the second case, both `/usr/bin/env` and `python3` must exist, and `PATH` must include Python's directory. `distroless` images typically omit these unless intentionally added.

### 5.2. CRLF in Scripts

Scripts saved with CRLF line endings can attach a carriage return to the interpreter path. The kernel then searches for an interpreter ending in CR and reports it missing.

Check on the host:

~~~bash
file start.sh
sed -n '1,3l' start.sh
~~~

Convert to LF before building:

~~~bash
sed -i 's/\r$//' start.sh
~~~

In repositories, configure `.gitattributes` to preserve LF endings for shell scripts. Never blindly run line-ending conversions on binary files.

## 6. Missing Dynamic Loaders or Native Libraries

An ELF executable may exist yet fail to launch because its required dynamic loader is absent from the image. The kernel may return `No such file or directory`, misleading operators into thinking the executable itself is missing.

For example, a binary built on a `glibc` system placed into a `musl`-based Alpine image may request an unavailable loader path. Similarly, a required shared-object library may have been left out of the runtime image.

In a debug environment with tools available, inspect:

~~~bash
file /app/server
readelf -l /app/server
ldd /app/server
~~~

`readelf -l` reveals the ELF interpreter. Use `ldd` cautiously and only on trusted binaries; never run `ldd` on untrusted executables in sensitive environments.

### 6.1. Differences Between `glibc` and `musl`

Alpine typically uses `musl` libc, whereas many Linux binaries target `glibc`. A `glibc` binary may expect a dynamic loader or symbols absent from Alpine. Never assume a `glibc` binary runs on Alpine simply because the CPU architecture matches.

Solutions:

- Build the application on a base image compatible with the runtime.
- Use static linking where appropriate after evaluating trade-offs.
- Choose a runtime image providing the required libc and libraries.
- Copy needed runtime libraries from the build stage in a controlled manner.
- Test the final image, not just the build stage.

### 6.2. Do Not Copy a Binary Alone and Forget Dependencies

A binary copied from a builder stage into `scratch` or `distroless` may still require shared libraries, CA certificates, timezone data, or runtime assets. A clean build does not guarantee runtime dependencies are present.

Identify dependencies in the build stage, inventory required libraries, and verify them in the final image. For runtime-managed languages like Java, Node.js, or .NET, copy the matching runtime or select a base image that bundles it.

## 7. Architecture and Execute Permission Errors

### 7.1. CPU Architecture Mismatch

An image or binary may be built for `amd64` while running on an `arm64` host, or vice versa. In some setups Docker supports QEMU/`binfmt` emulation, though not all hosts configure it and performance varies.

Check:

~~~bash
docker image inspect -f '{{.Os}}/{{.Architecture}}' example/orders-api:1.0
docker version
docker info
~~~

If you have access to the binary in a debug environment:

~~~bash
file /app/server
~~~

Publish multi-platform manifests and build/pull for the right platform. Specify platforms explicitly when needed:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 -t example/orders-api:1.0 .
~~~

Ensure the Buildx builder and dependencies support all chosen targets.

### 7.2. Missing Execute Permission

A file may exist without the execute bit:

~~~bash
chmod 755 /app/healthcheck
~~~

Run `chmod` in the build stage or on source files as appropriate. If the file is bind-mounted from the host, host permissions and filesystem options apply as well.

### 7.3. Mounts with `noexec`

A directory mounted with `noexec` blocks direct binary execution from that mount. If the executable resides on a bind mount or volume, check mount options and host policies. Never strip `noexec` from a hardened mount just to make a command work; bake the executable into the image or place it in an authorized location by design.

## 8. Dockerfiles and Shell Form in Minimal Images

Dockerfiles support shell form and exec form for `CMD`, `ENTRYPOINT`, and `RUN`, each behaving differently.

### 8.1. Shell Form

Example:

~~~dockerfile
CMD java -jar /app/orders.jar
~~~

Shell form executes via the image's default shell, such as `/bin/sh -c` on Linux. If the image lacks a shell, container startup fails.

Shell-form `ENTRYPOINT` suffers from the same issue:

~~~dockerfile
ENTRYPOINT java -jar /app/orders.jar
~~~

With `distroless` or `scratch`, never assume `/bin/sh` exists.

### 8.2. Exec Form

Example:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/orders.jar"]
~~~

Exec form instructs the runtime to launch the executable directly with its arguments. It requires no shell to parse command strings and delivers signals directly to the application as PID 1.

This is typically the right choice for minimal runtime images.

### 8.3. `RUN` Also Needs a Shell When Using Shell Form

In a Dockerfile:

~~~dockerfile
RUN apt-get update && apt-get install -y curl
~~~

Docker runs shell-form `RUN` via the build stage's shell. If the stage's base image lacks `/bin/sh` or the package manager, the build fails immediately.

Separate a tool-rich build stage from a minimal runtime stage:

~~~dockerfile
FROM debian:bookworm-slim AS build
WORKDIR /src
RUN apt-get update && apt-get install -y --no-install-recommends build-essential
COPY . .
RUN make

FROM gcr.io/distroless/base-debian12
COPY --from=build /src/out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
~~~

Illustrative example: the build stage includes a shell and toolchain; the runtime stage receives only the binary and needed dependencies. Pick the `distroless` variant matching your binary and library needs.

### 8.4. When a Shell Is Needed to Chain Commands

You cannot pass shell syntax such as pipes, redirects, variable expansion, or `&&` inside exec form and expect Docker to interpret them:

~~~dockerfile
CMD ["echo", "hello", "&&", "echo", "world"]
~~~

This passes `&&` as a literal argument to `echo`; it does not chain two commands. When shell features are truly required, the image must include a shell:

~~~dockerfile
CMD ["/bin/sh", "-c", "echo hello && exec java -jar /app/orders.jar"]
~~~

For `distroless`, encapsulate startup logic inside a dedicated launcher executable or the application itself. Do not add a shell merely for command chaining when exec form suffices.

## 9. Diagnosing from the Docker Host When Containers Lack a Shell

Many observational tasks do not require `sh`, `bash`, `ps`, or `curl` inside the image.

| Need | Host Command |
|---|---|
| List containers | `docker ps -a` |
| Inspect config and state | `docker inspect app` |
| Read `stdout`/`stderr` logs | `docker logs app` |
| List processes | `docker top app` |
| View resource usage | `docker stats app` |
| View lifecycle events | `docker events --filter container=app` |
| View image metadata | `docker image inspect IMAGE` |
| View layer history | `docker image history --no-trunc IMAGE` |
| Copy files to host | `docker cp app:/app/config.yaml ./config.yaml` |

### 9.1. Viewing Processes with `docker top`

~~~bash
docker top app
~~~

Docker CLI queries the daemon for the container's process list, which helps when `ps` is absent from the image. Output varies by host OS and runtime; it does not replace detailed thread inspection or profiling tools.

### 9.2. Viewing Logs Without `cat`

~~~bash
docker logs --timestamps --tail 200 app
~~~

When applications write to `stdout`/`stderr`, `docker logs` reads them directly from the host. If an app writes only to container files, locate the path from app config or extract via `docker cp` where appropriate.

### 9.3. Copying Files to the Host

~~~bash
docker cp app:/app/config.yaml ./config.yaml
~~~

`docker cp` operates through the Docker daemon and requires no `cp` binary inside the container. It works on running or stopped containers as long as the file exists in the container filesystem. Protect copied files as they may contain secrets.

## 10. Using a Separate Debug Container

When you need a shell, `ps`, `curl`, `strace`, or other diagnostic utilities, launch a separate debug container with those tools. This keeps production images small and avoids installing packages into live containers.

Select the debug container matching your OS, architecture, libc, and inspection needs. BusyBox or Alpine suffices for basic checks; specialized tools may require an organization-built and scanned debug image.

### 10.1. Sharing the Network Namespace

To inspect a running container's network namespace:

~~~bash
docker run --rm -it \
  --network container:app \
  nicolaka/netshoot
~~~

The debug container shares `app`'s network namespace, letting you inspect interfaces, routes, and connections in that namespace using tools inside the debug image. Ensure the debug image is trusted and authorized.

This does not share the target's filesystem or PID namespace; it shares only the declared network namespace.

### 10.2. Sharing the PID Namespace

To inspect processes inside the container's PID namespace:

~~~bash
docker run --rm -it \
  --pid=container:app \
  busybox:1.36 \
  sh
~~~

The debug container joins `app`'s PID namespace. BusyBox `ps` can see processes in that shared namespace, subject to `/proc` setup and permissions. This does not automatically share the target's mount namespace or root filesystem.

### 10.3. Sharing Volumes Read-Only

To inspect data in named volumes or mounts shareable via `--volumes-from`:

~~~bash
docker run --rm -it \
  --volumes-from app:ro \
  busybox:1.36 \
  sh
~~~

`--volumes-from app:ro` attaches `app`'s declared volumes to the debug container read-only. This does not expose `app`'s entire root filesystem. Bind mounts and volumes still follow their own configuration, permissions, and runtime behavior.

### 10.4. Deliberately Sharing Multiple Namespaces

You can combine network and PID namespaces:

~~~bash
docker run --rm -it \
  --network container:app \
  --pid=container:app \
  busybox:1.36 \
  sh
~~~

Share only the namespaces required for the task. A debug container gains broader visibility into the workload; avoid doing this with untrusted containers or in production without reviewing permissions and data exposure.

### 10.5. Debug Containers Do Not Automatically See the Target Root Filesystem

A BusyBox debug container does not see a `distroless` container's merged root filesystem merely by sharing PID or network namespaces. To inspect files inside the target root filesystem:

- Use `docker cp` to retrieve specific files.
- Use `docker export` to dump the container's merged filesystem for host analysis.
- Use platform-supported debug tooling capable of entering mount namespaces.
- Build a debug variant containing the same app artifacts plus utilities in a test environment.

Never attach mount namespaces or host root arbitrarily just to obtain a shell. Actions like `nsenter` require high host privileges and must follow administrative procedures.

## 11. Inspecting the Filesystem from the Host

### 11.1. Using `docker cp`

Retrieve a file:

~~~bash
docker cp app:/app/server ./server
docker cp app:/etc/ssl/certs/ca-certificates.crt ./ca-certificates.crt
~~~

Retrieve a directory:

~~~bash
docker cp app:/app/config ./config-copy
~~~

`docker cp` requires no executables inside the image. Protect retrieved data and delete local copies after investigation per policy.

### 11.2. Using `docker export`

Export a container's merged filesystem:

~~~bash
docker export app -o app-rootfs.tar
mkdir -p app-rootfs
tar -xf app-rootfs.tar -C app-rootfs
~~~

`docker export` archives the container filesystem. Contents of volume mounts are not exported as part of the container filesystem; mount points may appear empty or omit live volume data. Never use `export` to back up volumes.

Archives may hold configs, credentials, or sensitive runtime data. Store and inspect them with restricted access.

### 11.3. Using `docker save` to Inspect Image Layers

~~~bash
docker save -o app-image.tar example/orders-api:1.0
mkdir -p app-image
tar -xf app-image.tar -C app-image
~~~

`docker save` exports the image with metadata and layers, letting you inspect which files each layer added. Unlike `docker export`, it operates on images and preserves layer structure. Choose the right tool for your question.

## 12. Using the `debug` Variant of Distroless

Some `distroless` repositories provide a `:debug` tag containing BusyBox and basic utilities. Debug tags help reproduce bugs needing a shell or tools, provided you pick the matching family and closest version to the runtime image.

Illustrative Dockerfile:

~~~dockerfile
FROM gcr.io/distroless/base-debian12:debug AS debug
WORKDIR /app
COPY --from=build /out/server /app/server
ENTRYPOINT ["/busybox/sh"]

FROM gcr.io/distroless/base-debian12
COPY --from=build /out/server /app/server
USER 65532:65532
ENTRYPOINT ["/app/server"]
~~~

Exact tags, BusyBox paths, and contents depend on the image repository and version. Check the image's documentation rather than hardcoding paths.

A `:debug` variant is not a production image. It adds utilities, altering the attack surface and package inventory. Never deploy `:debug` tags just to bypass a missing-command error.

### 12.1. Keep Application Artifacts Identical

For meaningful debugging, the debug image must use the same binary, non-sensitive config, and runtime dependencies as the production image. If the debug variant differs in libc, base OS, or libraries, bugs may disappear or behave differently.

Build both runtime and debug targets from the same build stage, tag commits and versions clearly, and scan both artifacts. Never embed production secrets into debug images.

## 13. When Should Tools Be Added to an Image?

Not every tool must be stripped from an image. Decisions depend on runtime functionality and operational needs.

| Need | Typically Appropriate Approach |
|---|---|
| App needs a startup shell script | Use a base image with a shell or write a compiled launcher binary |
| Health check probes an endpoint | Use a bundled healthcheck binary or an external probe |
| Only need to read logs | Log to `stdout`/`stderr` and use `docker logs` |
| Need to view processes | Run `docker top` from the host |
| Need deep network diagnostics | Run a debug container sharing the network namespace |
| Need to inspect files | Use `docker cp` or filesystem export |
| Frequent in-runtime diagnostics needed | Include minimal, vetted, scanned tools in the image |
| Temporary debugging needed | Use a separate debug image or debug environment |

If a tool is a genuine runtime dependency, including it in the runtime image makes sense. If it is only used during development or incident investigation, keeping it in build or debug stages preserves a minimal runtime footprint.

## 14. Health Checks Must Not Depend on Missing Tools

A common mistake is writing a health check with `curl` on an image lacking `curl`:

~~~dockerfile
HEALTHCHECK CMD curl -f http://localhost:8080/health || exit 1
~~~

Without `curl`, the health check always fails even while the app serves traffic normally. Choose one of these approaches:

- Use a dedicated healthcheck binary built into the image.
- Use a tool confirmed to exist in the exact image.
- Let the orchestrator/platform perform HTTP/TCP probes externally.
- Expose an endpoint or readiness mechanism through the app itself.

Example using a standalone executable:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["/app/healthcheck"]
~~~

`/app/healthcheck` must exist, be executable, match the architecture, and have its dependencies. Docker health checks do not provide a shell or `curl` automatically.

### 14.1. Readiness and Liveness Are Different Questions

A liveness check determines whether the process is healthy enough to keep running. Readiness determines whether the app is ready to serve traffic. An executable health check can distinguish both depending on endpoints and logic.

Never use `ps` or PID existence alone to declare an application ready. A process can be alive while initializing, disconnected from its database, or unable to serve requests.

## 15. Practical Scenarios

### 15.1. `docker exec app sh` Fails on Distroless

Symptom:

~~~text
exec: "sh": executable file not found in $PATH
~~~

Analysis:

- The image contains no shell.
- The container may still be running the app normally.
- `docker exec` requires an actual executable inside the image.

Remediation:

~~~bash
docker inspect app
docker logs --tail 100 app
docker top app
~~~

For network inspection, use a debug container sharing the network namespace. For files, use `docker cp`. Never rebuild the production image with `bash` merely for a temporary shell session.

### 15.2. Health Check Reports `unhealthy` Due to Missing `curl`

Symptom: the container runs, yet health status turns `unhealthy`; health check logs report `curl` not found.

Analysis:

- Docker executes the health check inside the container environment.
- The health check references an executable missing from the image.
- The check result does not reflect actual application health.

Remediation:

- Replace the health check with an executable bundled or built with the app.
- Or use external probes if supported by the platform.
- Re-verify with `docker inspect` and health check logs.

### 15.3. Startup Script Exists Yet Fails to Execute

Symptom: Docker reports `no such file or directory` for `/app/start.sh`.

Check:

- Does the file genuinely exist inside the image?
- Does the shebang target (`/bin/sh` or `/bin/bash`) exist?
- Does the file have CRLF line endings?
- Does the file have the execute bit?
- Is the filesystem mounted `noexec`?

On `distroless` images, replace shell scripts with a compiled launcher binary or invoke the application directly in exec form.

### 15.4. Binary Exists in the Image Yet Fails to Start

Symptom: the executable path exists, yet the kernel returns `No such file or directory` or `Exec format error`.

Check from a build/debug environment:

- ELF interpreter and dynamic loader.
- Shared library dependencies.
- CPU architecture.
- File format and execute permission.

Rebuild for a compatible platform or choose a runtime image providing the required loader and libraries.

## 16. Systematic Diagnostic Workflow

1. Record the verbatim error, command executed, and where the failure occurred.
2. Confirm the Docker context, container ID, image ID, and container status.
3. Check `Entrypoint`, `Cmd`, `User`, `Env`, and `Path` via `docker inspect`.
4. Identify the image family: full, slim, Alpine, `distroless`, or `scratch`.
5. Confirm whether the target executable actually resides in the image.
6. Check `PATH` and test an absolute path if possible.
7. If the file exists, inspect execute permission, shebang, line endings, and interpreter.
8. If a binary still fails to run, inspect architecture, dynamic loader, and shared libraries.
9. Use `docker logs`, `docker top`, `docker stats`, and `docker events` to observe from the host.
10. When a shell or tools are needed, launch a separate debug container sharing only necessary namespaces or volumes.
11. To inspect the root filesystem, use `docker cp` or export appropriately.
12. Fix the Dockerfile, entrypoint, or health check; rebuild and test the final image.

## 17. Common Errors and Remedies

| Error | Cause | Remedy |
|---|---|---|
| `sh` or `bash` missing | Minimal/`distroless` image | Use exec form, existing executables, or a debug container |
| `curl`/`wget` missing | Network tools omitted | Probe from host or debug image; omit from runtime unless needed |
| `apt`/`apk` missing | No package manager or different distro | Install dependencies in the appropriate build stage |
| Command present in image yet not found | Directory missing from `PATH` | Use absolute path or fix `PATH` |
| Script fails despite existing | Missing interpreter, CRLF, or missing execute bit | Check shebang, line endings, and mode |
| Binary reports `No such file or directory` | Missing ELF loader or dependency | Check ELF interpreter and shared libraries |
| Binary reports `Exec format error` | Wrong architecture or format | Build for target platform or use multi-platform images |
| Health check always `unhealthy` | Health check invokes missing tool | Use an existing executable or external probe |
| `docker exec` fails on shell builtin | Builtin is not a standalone binary | Run via shell if present, or use an executable |
| Debug container cannot see target files | Shared PID/network namespace only, not rootfs | Use `docker cp`, volume mounts, or appropriate debug tooling |

## 18. Image Design Principles for Operability

- Use exec form for `ENTRYPOINT` and `CMD` in minimal runtime images.
- Never write health checks depending on `curl`, `wget`, shells, or `ps` unless present in the image.
- Write application logs to `stdout`/`stderr` or integrate with a logging driver.
- Expose health/readiness endpoints with clear semantics.
- Keep production images restricted to required runtime dependencies.
- Use tool-rich build stages paired with minimal runtime stages.
- Maintain separate debug variants when interactive tools are needed.
- Keep binaries, libc, loaders, and architectures compatible.
- Never mount the Docker socket or host root just for debugging.
- Record image digests, commands, users, and runtime configs for reproducible investigations.

## 19. Pre-Release Checklist

- Identified the exact executables and interpreters required by the container.
- `ENTRYPOINT`/`CMD` match the image; no shell assumed where absent.
- Health checks invoke verified executables present in the final image.
- Binaries match target architecture, loader, and shared libraries.
- Scripts have valid shebangs, LF line endings, and execute permissions.
- `PATH` verified or commands use absolute paths.
- Runtime image requires no package manager for operation.
- Logs, state, and processes are observable from the Docker host.
- Separate, security-vetted debug image/toolbox available if needed.
- Debug containers share only required namespaces and volumes.
- `:debug` tags are never used as production images.
- `privileged`, host root mounts, or Docker socket mounts are never granted merely to work around missing tools.

## 20. Concluding Principles

Minimal and `distroless` images often omit shells, package managers, and standard admin commands. `command not found` therefore frequently reflects image design, `PATH`, or the invoked executable rather than a broken application. Distinguish shell errors, `docker exec` errors, missing interpreters, dynamic loaders, libraries, execute permissions, and binary architectures.

When a container has no shell, you can still diagnose from the Docker host via `inspect`, `logs`, `top`, `stats`, `events`, and `cp`. When interactive tools are required, run a separate debug container sharing only necessary namespaces or volumes, keeping in mind it does not automatically see the target's root filesystem. Keep runtime images minimal, favor exec form, avoid health checks relying on absent tools, and test final images on target platforms.
