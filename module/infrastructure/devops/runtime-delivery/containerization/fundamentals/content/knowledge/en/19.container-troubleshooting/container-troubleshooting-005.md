# Container Exiting Immediately Due to Startup Command, Arguments, or Missing Dependencies

In the **Common Container Troubleshooting** chapter, a newly created container transitioning straight into the `Exited` state often leads operators to assume Docker Engine is broken. In reality, the container may have run exactly as designed: the runtime created the environment, started the main process, and that process finished. A container lives for the lifetime of its main process; once that process exits, the container stops and records an exit code.

Within **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, you must trace the chain from the image, `ENTRYPOINT`/`CMD` configuration, container-creation commands and arguments, down to the executable, interpreter, libraries, environment variables, filesystem, and required application dependencies. A minor mismatch—such as a filename, path, quotation mark, execute permission, CPU architecture, or missing shared library—can cause the process to exit immediately. Effective diagnosis starts with the container's state and logs, then checks the effective command and runtime environment layer by layer.

## 1. Understanding Immediate Container Exit Correctly

A container is not a virtual machine running background services indefinitely. A container is a group of processes launched by the runtime inside namespaces and cgroups. When the process designated as the main process exits, the runtime records the container's status and exit code.

Example:

~~~bash
docker run --name short-job alpine:3.20 echo "finished"
docker ps -a --filter name=short-job
~~~

`echo` prints a message and exits cleanly. The container enters the `Exited` state with exit code `0`. This is normal behavior for a one-off task.

Conversely, a web server must keep running to accept requests. If the server process exits right after startup, the container stops even though the image built and the container created cleanly.

### 1.1. Distinguishing Container States

| State | Meaning | What to Check |
|---|---|---|
| Created | Container has been created but not started yet | Check configuration and command before starting |
| Running | Main process is running | Check logs, health, and metrics |
| Exited (0) | Process terminated with success code | Confirm whether the app is supposed to be a one-off job |
| Exited (non-zero) | Process reported an error or was terminated abnormally | Read exit code, logs, and status |
| Restarting | Runtime is attempting restarts per restart policy | Investigate root cause and restart count |
| Dead | Runtime cannot manage the container normally | Inspect daemon and runtime events |

An `Exited` container is not automatically an error. Migration jobs, batch tasks, or check commands finish and exit `0`. What matters is whether the state matches the container's intended role.

### 1.2. Containers Stay Alive Through the Main Process

A server image must run its process in the foreground. Example:

~~~dockerfile
FROM nginx:alpine
CMD ["nginx", "-g", "daemon off;"]
~~~

Nginx is instructed not to daemonize so the main process stays in the foreground. If a startup script launches a server in the background and then exits itself, the container exits as soon as the script finishes.

Never use an infinite `sleep` command to mask a failing application process. Keep the actual server or worker as the main process, or use a deliberate process supervisor when a container genuinely manages multiple processes.

### 1.3. Distinguishing Exited, Unhealthy, and Restarting

Health checks and process state are two separate signals:

- `Exited` means the main process has ended.
- `Running` means the main process still exists.
- `Unhealthy` means the health check failed past its configured threshold.
- `Restarting` means the runtime is restarting the container per policy.

An `unhealthy` container can still be `Running`. Standalone Docker Engine does not automatically restart a container merely because its health check turns `unhealthy`; restart policies primarily react when the container process exits. Orchestrators may handle health status differently.

Therefore, do not substitute health status for inspecting exit codes and process state.

## 2. Initial Diagnostic Workflow

When a container exits immediately, collect evidence before removing or recreating it. Basic order:

1. Identify the exact container and image.
2. Check status, exit code, finish timestamp, and `OOMKilled`.
3. Read process `stdout`/`stderr`.
4. Inspect the actual command, entrypoint, and arguments.
5. Check the executable, script file, interpreter, and permissions.
6. Check dependencies, libraries, and architecture.
7. Check environment variables, working directory, mounts, and user.
8. Test in a controlled debug environment.
9. Fix the configuration or image at the source, then recreate the container.
10. Verify the process enters the desired state and document the root cause.

### 2.1. Listing Stopped Containers

~~~bash
docker ps -a
~~~

To avoid truncated IDs and view the full command:

~~~bash
docker ps -a --no-trunc
~~~

Filter by name:

~~~bash
docker ps -a --filter name=api
~~~

With Compose:

~~~bash
docker compose ps --all
~~~

Do not rush to run `docker rm` or `docker compose down` before saving needed details. Removing a container destroys its state, metadata, and part of the forensic evidence.

### 2.2. Inspecting Detailed Status with `inspect`

~~~bash
docker inspect api
~~~

Compact output:

~~~bash
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} Error={{.State.Error}} OOMKilled={{.State.OOMKilled}} StartedAt={{.State.StartedAt}} FinishedAt={{.State.FinishedAt}} RestartCount={{.RestartCount}}' api
~~~

Key fields:

- `State.Status`: current status.
- `State.ExitCode`: exit code of the main process.
- `State.Error`: runtime error recorded, if any.
- `State.OOMKilled`: whether Docker marked the container as killed by OOM.
- `State.StartedAt` and `FinishedAt`: start and exit timestamps.
- `RestartCount`: number of times the container has restarted.

Exit codes must be interpreted alongside logs and `State.Error`. You cannot conclude the root cause from an exit code alone.

### 2.3. Reading Logs

~~~bash
docker logs api
~~~

Limit lines and include timestamps:

~~~bash
docker logs --timestamps --tail 200 api
~~~

Fetch logs within a time window:

~~~bash
docker logs --since 10m api
~~~

If the container is in a restart loop, examine logs from recent runs as well. Use the options supported by your Docker CLI and active logging driver.

`docker logs` reads `stdout` and `stderr` captured by the logging driver. If the application writes logs exclusively to files inside the container, `docker logs` may show nothing useful. In that case, check log paths, mounts, and logger configuration.

### 2.4. Keeping the Container for Investigation

Avoid `--rm` during initial diagnostic runs when you need to inspect the container after it exits:

~~~bash
docker run --name api-debug example/api:1.0
~~~

Once the process exits, the container remains available for `inspect` and `logs`. With `--rm`, Docker deletes the container on exit, which is convenient for short tasks but removes the object you need to inspect.

Never remove a production container before collecting its logs, exit code, `inspect` metadata, and related details.

## 3. Reading and Interpreting Exit Codes

An exit code is an integer returned by the main process to the operating system. By convention, `0` represents success, while non-zero values indicate an error or special status defined by the program.

| Common Exit Code | Common Interpretation | What to Verify |
|---:|---|---|
| 0 | Process terminated successfully | Should this be a one-off job or a long-running server? |
| 1 | General error reported by app or shell | Read logs and application messages |
| 2 | Syntax or usage error in many commands | Check arguments and usage |
| 126 | Command found by shell but cannot be executed | Check permissions, filesystem mount, and format |
| 127 | Command not found in shell | Check name, `PATH`, and image |
| 128+n | Terminated by signal `n` under common shell convention | Verify signal and how runtime recorded it |
| 137 | Usually corresponds to SIGKILL (128+9) | Check `OOMKilled`, kill actions, and host events |
| 139 | Usually corresponds to SIGSEGV (128+11) | Check crashes, native libraries, and core dumps |
| 143 | Usually corresponds to SIGTERM (128+15) | Check who sent the signal and shutdown behavior |

These are common conventions, not a universal mapping for every application. Programs can choose their own exit codes; runtimes, shells, or wrappers can also alter them.

### 3.1. Exit Code 0 Yet Container Still Exits

Example:

~~~bash
docker run --name report-job alpine:3.20 sh -c 'echo report generated'
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' report-job
~~~

`echo` finishes normally, so the container transitions to `Exited (0)`. If the goal was a batch job, this is expected.

If the goal was an API server, check why the command only performed a brief action and exited. The Dockerfile might have the wrong `CMD`, a script might not invoke the server, or the server might have backgrounded itself.

### 3.2. Exit Code 1 or 2

Exit code `1` is usually too generic to deduce a cause. An app may return `1` for missing config, database connection failure, or an unhandled exception.

Exit code `2` often appears when a command receives invalid arguments or prints usage. Read `stderr` and run the command with help/usage flags in a compatible environment if possible.

Example:

~~~bash
docker logs --tail 100 api
~~~

If logs show `"unknown option"`, `"missing argument"`, or a usage banner, compare the effective command against what the application supports.

### 3.3. Exit Codes 126 and 127

`126` usually indicates the shell found the command but could not execute it. Possible causes:

- File lacks execute permission.
- Filesystem is mounted with `noexec`.
- Interpreter in the shebang does not exist.
- Invalid executable format.
- Active user lacks permission to access the file or parent directories.

`127` usually indicates the shell could not find the command. The executable name may be wrong, a package may be missing, `PATH` may omit the binary's directory, or the command only existed in the build stage.

Both codes are strong hints to inspect the command and filesystem, though you still must read the specific error message.

### 3.4. Exit Code 137 and OOM

`137` typically means the process received `SIGKILL`. The OOM killer can send `SIGKILL` when a cgroup or host runs out of memory, but an operator or orchestrator can also send `kill -9`.

Check:

~~~bash
docker inspect --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}' api
~~~

On Linux, you may need to inspect kernel logs or cgroup memory events. Exit `137` alone does not prove OOM. If `OOMKilled` is `true`, investigate memory usage, memory limits, parent cgroups, and workload at the time of failure.

### 3.5. Exit Code 143

`143` usually corresponds to `SIGTERM`. A container can exit with `143` when an operator runs `docker stop`, Compose stops a project, an orchestrator replaces an instance, or the host shuts down.

If the process receives `SIGTERM` and exits cleanly, that is not a startup error. If the container exits immediately after deployment, check deployment events and signal timing to distinguish an application self-exit from the platform replacing the container.

## 4. ENTRYPOINT and CMD Determine the Startup Command

Docker images can define `ENTRYPOINT` and `CMD`. Both instructions combine to form the default command when a container starts.

### 4.1. CMD Provides Default Command or Arguments

Example:

~~~dockerfile
FROM alpine:3.20
CMD ["echo", "hello"]
~~~

Running the image without a command executes `echo hello`. If you run:

~~~bash
docker run --rm example/hello:1.0 echo "custom command"
~~~

the provided command overrides the default `CMD`.

### 4.2. ENTRYPOINT Defines the Main Executable

Example:

~~~dockerfile
FROM alpine:3.20
ENTRYPOINT ["echo"]
CMD ["hello"]
~~~

The default command is `echo hello`. When passing arguments:

~~~bash
docker run --rm example/echo:1.0 "container started"
~~~

the new arguments are appended to `ENTRYPOINT`, producing `echo "container started"`.

This is useful when designing an image as a dedicated executable. However, understand how arguments combine to avoid accidentally passing invalid flags.

### 4.3. ENTRYPOINT and CMD Combination Table

| Dockerfile | Effective Default Command |
|---|---|
| Only `CMD ["app", "--serve"]` | `app --serve` |
| `ENTRYPOINT ["app"]`, `CMD ["--serve"]` | `app --serve` |
| `ENTRYPOINT ["app", "--mode"]`, `CMD ["prod"]` | `app --mode prod` |
| Only `ENTRYPOINT ["app"]` | `app` |

When overriding the command at runtime, distinguish overriding `CMD` from overriding `ENTRYPOINT`. Passing a command after the image name usually replaces `CMD` or becomes arguments to the configured `ENTRYPOINT`.

### 4.4. Overriding ENTRYPOINT When Debugging

Docker CLI provides `--entrypoint`:

~~~bash
docker run --rm --entrypoint /bin/sh example/app:1.0
~~~

This replaces the default executable with a shell. Only use it if the image actually contains `/bin/sh` and the environment permits it.

For `distroless` or `scratch` images, no shell exists. Use a separate debug image or host-side filesystem inspection tools instead; never conclude an image is broken merely because it lacks a shell.

### 4.5. Checking Command Configuration in Image and Container

Inspect image configuration:

~~~bash
docker image inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} Workdir={{.Config.WorkingDir}} User={{.Config.User}}' example/app:1.0
~~~

Inspect container configuration:

~~~bash
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' api
~~~

`Path` and `Args` show the executable and arguments Docker recorded for the container. Cross-check them against the Dockerfile, Compose file, and runtime overrides.

## 5. Shell Form vs. Exec Form

Dockerfiles support two common ways of writing `CMD` and `ENTRYPOINT`.

### 5.1. Exec Form

Exec form uses a JSON array:

~~~dockerfile
CMD ["node", "server.js"]
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Advantages:

- Executes the binary directly without wrapping in a shell.
- Arguments are passed explicitly.
- Does not require a shell inside the image.
- Application process typically becomes PID 1 inside the container if no wrapper is used.
- Signals from the runtime reach the main process directly.

Exec form does not expand shell environment variables automatically. Example:

~~~dockerfile
CMD ["sh", "-c", "echo $APP_MODE"]
~~~

Here the shell is invoked explicitly, so the shell expands `APP_MODE`. Writing `CMD ["echo", "$APP_MODE"]` passes the literal string `$APP_MODE` to `echo` without expansion.

### 5.2. Shell Form

Shell form uses a plain string:

~~~dockerfile
CMD node server.js
~~~

On Linux, Docker executes it via the image's default shell, usually `/bin/sh -c`. This allows shell expansion, pipelines, and shell operators, but can make the shell PID 1 or prevent signals from reaching the application as intended unless `exec` is used.

Example:

~~~dockerfile
CMD echo "mode=$APP_MODE" && node server.js
~~~

The shell expands environment variables and chains commands. If `node server.js` exits or fails to start, the container exits as well.

### 5.3. Mistake Using Variables in Exec Form

Wrong:

~~~dockerfile
CMD ["node", "$APP_SCRIPT"]
~~~

Docker does not expand `$APP_SCRIPT` because no shell runs. Node receives `$APP_SCRIPT` literally as the script filename.

Invoke a shell explicitly if needed:

~~~dockerfile
CMD ["sh", "-c", "exec node \"$APP_SCRIPT\""]
~~~

Or better, if the script is fixed:

~~~dockerfile
CMD ["node", "server.js"]
~~~

Only use a shell when expansion or shell logic is needed. If the command can be expressed in exec form, that form is generally cleaner.

### 5.4. Signals and PID 1

PID 1 inside a container is responsible for handling signals and reaping child processes like an init process. If a shell acts as PID 1 and runs the application as a child without forwarding signals properly, `docker stop` may fail to shut down the app cleanly.

Use `exec` inside shell wrappers:

~~~sh
#!/bin/sh
set -eu
exec /app/server --config /etc/app/config.yml
~~~

`exec` replaces the shell process with the application. This lets the application receive signals directly and ensures its exit code is surfaced accurately.

If a container genuinely needs to manage multiple child processes, consider a lightweight init or dedicated supervisor. Never start background daemons and let the shell exit.

## 6. Wrong or Missing Arguments

The command may exist while its arguments are invalid. Applications often exit immediately when:

- A required argument is missing.
- An unsupported flag is passed.
- A flag value has an invalid format.
- A config path does not exist.
- Two options conflict.
- An environment variable used to construct arguments is empty or malformed.
- A script parses arguments differently than how Docker passes strings.

Example:

~~~bash
docker run --name api example/api:1.0 --port
~~~

If the app expects a value after `--port`, it may print usage and exit. Read the logs to check expected syntax.

### 6.1. Distinguishing One String from Multiple Arguments

With exec form:

~~~dockerfile
CMD ["app", "--port", "8080", "--mode", "production"]
~~~

Each JSON element is a separate argument.

Do not write:

~~~dockerfile
CMD ["app --port 8080"]
~~~

In that case, Docker looks for an executable literally named `app --port 8080` instead of running `app` with arguments. The result is usually `command not found` or failure to launch.

### 6.2. Quoting and Whitespace

When invoking `docker run` from a shell, multiple parsing layers occur:

1. The host shell parses the command you type.
2. Docker CLI receives the arguments already split by the host shell.
3. Docker passes the command and arguments into the container.
4. If using shell form or `sh -c`, the shell inside the container parses once more.

Quotes must be placed at the proper layer. A string containing spaces must be quoted so the host shell does not split it into extra arguments unintentionally.

Example:

~~~bash
docker run --rm alpine:3.20 sh -c 'printf "%s\n" "hello container"'
~~~

Do not pass a shell command string as a single argument if the executable inside the container is not a shell.

### 6.3. Shell Scripts Parsing Arguments

Scripts should validate required arguments and report clear errors:

~~~sh
#!/bin/sh
set -eu

if [ "$#" -lt 1 ]; then
  echo "Usage: start.sh CONFIG_PATH" >&2
  exit 2
fi

CONFIG_PATH="$1"

if [ ! -r "$CONFIG_PATH" ]; then
  echo "Cannot read config: $CONFIG_PATH" >&2
  exit 1
fi

exec /app/server --config "$CONFIG_PATH"
~~~

Validating inputs early makes logs explain the exact cause rather than letting the application crash deeper with a cryptic message.

## 7. Executable Does Not Exist or Is Not in PATH

A common failure occurs when a Dockerfile invokes an executable not installed in the runtime image.

Example:

~~~dockerfile
FROM alpine:3.20
CMD ["bash", "start.sh"]
~~~

Alpine does not include `bash` by default. If only `/bin/sh` exists, `bash` exits with `not found` and exit code `127`.

Three ways to fix:

- Rewrite the script to be POSIX `sh`-compatible and invoke `/bin/sh`.
- Install `bash` in the runtime image if the application genuinely requires it.
- Choose a base image containing the needed shell and dependencies.

Do not install extra packages just to work around a failure solvable by using the compatible shell already present.

### 7.1. Checking PATH

An executable may exist yet sit outside the container's `PATH`.

A Dockerfile can declare:

~~~dockerfile
ENV PATH="/opt/app/bin:/usr/local/bin:/usr/bin:/bin"
~~~

When invoking a command by short name, the shell or runtime searches `PATH`. Using an absolute path eliminates `PATH` ambiguity:

~~~dockerfile
ENTRYPOINT ["/opt/app/bin/server"]
~~~

Verify the effective `PATH` via `inspect` or a compatible debug command. Never assume the host `PATH` matches the image's `PATH`.

### 7.2. Incorrect Working Directory

When commands use relative paths, behavior depends on `WorkingDir`:

~~~dockerfile
WORKDIR /app
CMD ["node", "server.js"]
~~~

If `server.js` is not inside `/app`, Node reports module not found. Check:

~~~bash
docker image inspect --format '{{.Config.WorkingDir}}' example/app:1.0
docker inspect --format 'Path={{.Path}} Args={{json .Args}}' api
~~~

Relative paths inside scripts also resolve from the active working directory, not necessarily from the script file's directory.

### 7.3. Mounts Shadowing Files in the Image

A bind mount or volume attached to a directory existing in the image hides the image's original contents in that directory.

For example, the image contains `/app/server`, yet Compose mounts an empty host directory onto `/app`. When the container runs, the image's `server` file is no longer visible at that path, and the command fails with `not found`.

Check mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Compare `Source` and `Destination` against executable paths, configs, and working directory. A misplaced mount can obscure the entire application artifact.

## 8. Script Lacks Execute Permission or Has Wrong Shebang

A script file may exist yet still fail to run.

### 8.1. Execute Permission

If the Dockerfile uses:

~~~dockerfile
ENTRYPOINT ["/app/entrypoint.sh"]
~~~

the file must have execute permission. Set permissions during build:

~~~dockerfile
COPY --chmod=0555 entrypoint.sh /app/entrypoint.sh
~~~

Or:

~~~dockerfile
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod 0555 /app/entrypoint.sh
~~~

If the runtime user lacks traverse permission on parent directories or read permission on the file, the command also fails. Check mode, owner, and group of both the file and every directory along the path.

### 8.2. Shebang Pointing to a Missing Interpreter

The first line of a script identifies the interpreter:

~~~sh
#!/bin/sh
~~~

If the image lacks `/bin/sh`, the kernel cannot run the script via its shebang. Similarly, a script with:

~~~sh
#!/usr/bin/env bash
~~~

requires both `/usr/bin/env` and `bash` in `PATH`.

Minimal images may omit shells, `env`, and package managers. For `distroless` runtime images, use a compiled binary directly as `ENTRYPOINT` or build an image with the needed interpreter.

### 8.3. CRLF in Scripts

Scripts created on Windows may use CRLF line endings. In some cases, the trailing carriage return on the shebang line causes the kernel to look up a malformed interpreter path, producing errors like `/bin/sh^M: not found` or `bad interpreter`.

Normalize line endings to LF in the repository or during build. For example, in Git:

~~~gitattributes
*.sh text eol=lf
~~~

When using PowerShell or Windows editors, verify the file's line endings. Do not confuse a CRLF error with a missing shell package.

### 8.4. Script Missing a Shebang

When executing a script directly without a shebang, behavior differs between interactive shells and runtime execution. Add a shebang matching an interpreter present in the image, or invoke the interpreter explicitly:

~~~dockerfile
ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]
~~~

Explicit invocation still requires `/bin/sh` to exist and the script file to be readable.

## 9. Missing Shared Libraries or Dynamic Loader

An executable may exist with execute permission yet still fail due to missing runtime libraries.

For example, a binary compiled on one distribution and placed into an Alpine image may require `glibc`, whereas Alpine uses `musl` libc. Dynamically linked binaries need both the dynamic loader and the shared libraries provided by the runtime image.

### 9.1. Common Symptoms

Error messages may look like:

- `error while loading shared libraries: libxyz.so: cannot open shared object file`
- `No such file or directory` even though the executable is clearly present
- `symbol lookup error`
- `version GLIBC_x.y not found`
- `failed to load shared library` or native module errors

`"No such file or directory"` does not always mean the main executable is missing. The kernel may be unable to locate the dynamic loader declared in the ELF interpreter or a script's shebang interpreter.

### 9.2. Inspecting Binary Dependencies

In a compatible Linux debug environment, run:

~~~bash
ldd /app/server
~~~

Output shows resolved shared libraries or `not found` entries. Only run `ldd` on trusted binaries; for untrusted binaries, prefer static ELF inspection tools like `readelf`.

Check the ELF interpreter:

~~~bash
readelf -l /app/server
~~~

Look for the `INTERP` entry to see which dynamic loader the binary requires. If that loader is absent from the runtime image, the binary cannot start even if all other shared libraries exist.

### 9.3. Build and Runtime Must Be Compatible

Key principles:

- Build and runtime should share the same distro/libc family when native dependencies exist.
- Never assume a binary built against `glibc` will run on `musl`.
- Copy required runtime shared libraries if absent from the base image.
- Match CPU architecture between artifacts and runtime.
- Test native addons inside the final image, not only inside the build stage.

Never copy arbitrary libraries from the host into an image. Libraries depend on ABI, loader, symbol versions, and transitive libraries. Pick a compatible base image or build artifacts specifically for the intended runtime.

## 10. Wrong Architecture or Executable Format

A container image may be built for a different architecture than the host/runtime—for instance, an image containing `linux/amd64` binaries running on `linux/arm64`.

Common symptoms are `exec format error` or abnormal startup crashes.

Check image platform:

~~~bash
docker image inspect --format 'OS={{.Os}} Architecture={{.Architecture}} Variant={{.Variant}}' example/app:1.0
~~~

Check host platform:

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

For multi-architecture images, Docker selects the matching manifest on pull. When building custom images, specify target platforms and configure builds accordingly.

Example building for Linux ARM64:

~~~bash
docker buildx build --platform linux/arm64 -t example/app:arm64 .
~~~

For multiple architectures:

~~~bash
docker buildx build --platform linux/amd64,linux/arm64 -t example/app:latest .
~~~

Running foreign-architecture binaries may require emulation such as QEMU and proper Buildx configuration. Emulation slows execution and may not behave identically to native hardware. Test on the target platform whenever performance or native dependencies matter.

## 11. Missing Runtime Dependencies

A successful build does not prove the runtime image holds all dependencies. An application may compile or bundle in the build stage yet still require at startup:

- Shared libraries.
- Runtime interpreters such as Java, Node.js, or Python.
- Native modules or plugins.
- CA certificates for TLS verification.
- Timezone database or locale data.
- Default configuration files.
- External executables invoked as subprocesses.
- DNS/NSS configuration.
- Writable temp or data directories.

### 11.1. Runtime Missing Java, Node, or Python

Example Dockerfile:

~~~dockerfile
FROM alpine:3.20
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

This image lacks a Java runtime, so `java` does not exist. Choose a base image with a compatible JRE or copy the runtime in a supported way.

Likewise, Node apps need the `node` executable and production dependencies; Python apps need the interpreter, packages, and shared libraries required by extensions.

### 11.2. Missing Executables Called from a Script

An entrypoint may launch yet invoke a utility absent from the image:

~~~sh
#!/bin/sh
set -eu
envsubst < /etc/app/template.conf > /etc/app/app.conf
exec /app/server
~~~

If `envsubst` does not exist, the script aborts at that line and never starts the server. Decide whether the utility is truly necessary or if the logic belongs in the application or build stage.

### 11.3. Missing CA Certificates

If the app makes HTTPS requests and the trust store lacks the required CA certificates, startup may fail while checking endpoints or fetching external config.

Messages usually mention `certificate verify failed` or `unknown authority`. Inspect the trust store and internal CAs. Never disable TLS verification as a quick fix.

### 11.4. External Dependencies Not Ready Yet

An application may exit immediately if connecting to a database, message broker, or external API fails on the first attempt. This is not a command or missing-binary bug, yet it manifests as an immediate startup exit.

Check:

- Dependency hostname and port.
- DNS inside the container network.
- Injected credentials and secrets.
- TLS certificates.
- Startup ordering and readiness.
- Application timeout and retry policies.

Server applications should generally implement bounded retries or proper readiness handling when dependencies are temporarily unavailable. Avoid infinite crash loops with unclear logs.

## 12. Required Environment Variables and Configuration

Applications often read environment variables for ports, config paths, database URLs, or secrets. If a required variable is missing, the application may exit immediately during config validation.

Example requiring `APP_MODE`:

~~~bash
docker run --name api example/api:1.0
~~~

If `APP_MODE` has no default and the app treats it as mandatory, startup fails.

Pass the variable:

~~~bash
docker run --name api -e APP_MODE=production example/api:1.0
~~~

Or use an env file:

~~~bash
docker run --name api --env-file ./api.env example/api:1.0
~~~

Never expose real secrets in shell commands or shared logs. Use proper secret mechanisms and mask sensitive values in diagnostic reports.

### 12.1. Empty Variables Differ from Unset Variables

Applications may distinguish among:

- An undeclared variable.
- A variable declared with an empty string.
- A variable set with an invalid format.

Check variable presence and values in a way that avoids leaking secrets. For credentials, record only `"injected"` or `"missing"` rather than printing values to terminals or logs.

### 12.2. Missing Config Files or Files Shadowed by Mounts

Applications may look for files at absolute or relative paths. If a Dockerfile uses `COPY` to place a config file inside the image yet Compose mounts a volume over that same directory, the file is hidden.

Inspect `Mounts` via `docker inspect` and compare source and destination. Verify the file exists and is readable by the runtime user. If the image lacks a shell, use a compatible debug container or inspect the filesystem from the host.

## 13. Working Directory, User, and Permissions

The command may be right while failing to read files or write required directories.

### 13.1. Working Directory

Dockerfile:

~~~dockerfile
WORKDIR /app
CMD ["node", "server.js"]
~~~

If `server.js` is not in `/app`, the command can exit with `module not found`. Verify the file was copied into the right stage and exact path.

### 13.2. Insufficient User Permissions

An image running non-root may have a log or data directory still owned by `root` without write access for the application user. The app can exit when creating PID files, caches, or logs.

Inspect `Config.User`, effective UID/GID, and file permissions. Grant permissions only to directories requiring write access; never run `chmod 777` across the entire image.

### 13.3. Read-Only Root Filesystem

If a container runs with a read-only root filesystem, apps writing to `/tmp`, `/run`, or the working directory will fail. Mount dedicated writable locations such as `tmpfs` or volumes for those paths.

Do not remove read-only rootfs outright if only one directory needs writes. Identify the exact path and provide a targeted mount.

## 14. Docker Compose Can Override Image Commands

In Compose, `command` and `entrypoint` fields override image defaults.

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    command: ["--port", "8080", "--mode", "production"]
~~~

If the image's `ENTRYPOINT` is the application executable, `command` becomes arguments passed to `ENTRYPOINT`.

Compose can also declare its own `entrypoint`:

~~~yaml
services:
  api:
    image: example/api:1.0
    entrypoint: ["/app/start.sh"]
    command: ["--port", "8080"]
~~~

When investigating, check both the resolved Compose config and the actual created container configuration.

### 14.1. `command` Does Not Automatically Run in a Shell

In Compose, `command` does not automatically execute inside the image's default shell the way Dockerfile shell form does. When shell expansion or pipelines are required, invoke a shell explicitly:

~~~yaml
services:
  worker:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "echo starting; exec sleep 3600"]
~~~

Writing a string containing shell variables without invoking a shell leaves variables unexpanded. Prefer list form to separate arguments unambiguously.

### 14.2. Checking Resolved Compose Configuration

~~~bash
docker compose config
~~~

This shows the configuration after variable interpolation and Compose file merging. Note that output may contain interpolated sensitive values. Never share unredacted output; avoid printing or saving real credentials in tickets and logs.

Check status and logs:

~~~bash
docker compose ps --all
docker compose logs --timestamps --tail 200 api
~~~

If a service is scaled, identify the specific container instance failing.

### 14.3. Compose `depends_on` Does Not Guarantee Dependency Readiness

Short-form `depends_on` mainly controls startup order. A database container may already be `Running` before it is ready to accept connections. The API can attempt to connect too early and exit.

Declare a `healthcheck` and `service_healthy` condition:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy

  database:
    image: postgres:17
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
~~~

Even when Compose waits for health checks at startup, the application must still handle mid-lifecycle dependency drops. Health checks do not replace in-app retries and timeouts.

## 15. Restart Policies Can Mask Root Causes

Restart policies like `always` or `on-failure` cause Docker to restart a container automatically after the process exits. If the command is wrong or a dependency is missing, the container cycles repeatedly through `Running`, `Exited`, and `Restarting`.

Example:

~~~bash
docker run -d --restart=on-failure:5 --name api example/api:1.0
~~~

When a container restarts, check:

~~~bash
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}' api
docker logs --timestamps --tail 200 api
~~~

A restart policy cannot fix a bug. It only dictates whether the runtime tries again. When an app fails rapidly, restarts increase load, flood logs, and hinder debugging.

### 15.1. Backoff and Restart Loops

Docker uses an increasing delay between consecutive restarts. Still, the container keeps repeating the failure until a stop condition is reached or an operator intervenes.

Do not just stare at `Restarting` and repeatedly run `docker restart`. Locate the first failure in logs, `inspect`, and image configuration.

### 15.2. When Is Restarting Appropriate?

Restarts help recover from transient failures where a fresh startup can succeed. For persistent configuration errors, bad commands, missing binaries, or missing files, restarts repeat the same failure.

Fix the image, command, environment, or dependency, then recreate the container from the corrected configuration. Never treat restart policies as a root-cause fix.

## 16. Other Special Causes

### 16.1. Applications Daemonizing Themselves

A server may fork a background daemon and let its wrapper exit. Docker sees PID 1 exit and stops the container. Configure the server to run in the foreground, or use `exec` in the entrypoint so the main process stays alive.

### 16.2. Script Exiting After Setup Commands

Example:

~~~sh
#!/bin/sh
mkdir -p /var/lib/app
echo "initialized"
~~~

The script finishes and exits. If used as a server container's `ENTRYPOINT`, the container exits too. Add the foreground server launch command, or reserve init scripts for one-off jobs.

### 16.3. Port Binding Failures

An app can exit if its port is already bound within the container's network namespace or its bind config is invalid. Read logs for `address already in use` or `permission denied`.

Do not confuse host-published ports with internal container listener ports. Because separate containers have separate network namespaces, two containers listening on port `8080` internally normally do not conflict with each other.

### 16.4. Overwritten Files or Missing Volumes

An empty volume mounted onto a directory containing artifacts hides files copied into the image. A misconfigured mount path can also keep the app from finding config files or binaries.

Use `inspect` to review `Mounts` and see what is shadowed. Separate immutable binary directories from mounted data directories to prevent mix-ups.

### 16.5. Resource Limits and OOM

Too low a memory limit can trigger an OOM kill right at startup, especially for runtimes allocating initial heaps or native memory. Inspect `OOMKilled`, memory limits, cgroup events, and host memory pressure.

Low CPU limits usually slow startup down rather than causing immediate exits. However, overly short startup timeouts or health checks can trigger cascading failures. Trace the original error in logs and events.

### 16.6. Runtime or Host Stopping the Container

`docker stop` sends `SIGTERM` and then `SIGKILL` after the grace period if the process hasn't exited. Host shutdowns, daemon restarts, or orchestrator replacements also terminate containers.

Check timestamps, events, and system logs to see what initiated the stop. Exit codes `143` or `137` alone do not prove the app crashed on its own.

## 17. Debugging Images Without a Shell

Minimal or `distroless` images may lack `sh`, `bash`, `ls`, `cat`, and package managers. Running:

~~~bash
docker exec -it api sh
~~~

fails because no shell exists. This is not evidence that the container is broken.

Options:

- Read `docker logs` and `docker inspect` from the host.
- Use `docker image inspect` and `docker history` for metadata.
- Use `docker create` followed by `docker cp` to extract files from an unstarted container.
- Use a compatible debug image sharing the same network or volumes.
- Use image/layer analysis tools in the pipeline.
- Use ephemeral debug containers if supported by the platform.

Example creating a container without starting it:

~~~bash
docker create --name inspect-files example/app:1.0
docker cp inspect-files:/app/server ./server-copy
docker rm inspect-files
~~~

`docker create` leaves the container in `Created` state. `docker cp` retrieves files without needing the app to run. Watch out for sensitive data in copied files and clean up the temporary container afterward.

Do not inject a shell or debugger into production images just for one-off troubleshooting. Maintain a separate debug image built from the same source and base runtime if needed.

## 18. Distinguishing Build Errors from Runtime Errors

A passing image build only proves the Dockerfile steps completed. It does not prove the runtime command is valid or that runtime dependencies exist.

| Stage | Symptom | Where to Check |
|---|---|---|
| Build | `docker build` fails | Build output, `RUN` commands, context, build dependencies |
| Create | `docker create` fails | Image metadata, container config, daemon errors |
| Start | Container exits immediately after start | `ENTRYPOINT`/`CMD`, arguments, executable, runtime dependencies |
| Application startup | App launches then exits | Logs, config, dependencies, application exceptions |
| Runtime operation | App runs briefly then exits | Logs, signals, OOM, health, host, dependencies |
| Health check | Container `Running` but `unhealthy` | Healthcheck command, endpoint, startup time |

An image can contain the right binary yet lack a shared library. The build stage has compilers and packages while the runtime stage only copies the binary. Missing a required library still yields a green build, yet the binary fails to launch.

## 19. Scenario-Based Investigation Examples

### 19.1. Container Exits with Exit Code 0

Command:

~~~bash
docker run --name web alpine:3.20 echo ready
~~~

Observation:

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' web
docker logs web
~~~

Cause: `echo` finished cleanly. If testing an image, this is expected. If intending to run a web server, the Dockerfile or command only ran a short task.

Fix: run the server command in the foreground, such as a suitable HTTP server for the image.

### 19.2. Container Exits with Exit Code 127

Command:

~~~dockerfile
FROM alpine:3.20
CMD ["bash", "start.sh"]
~~~

Logs indicate `bash` does not exist. The Alpine base image typically omits `bash`.

Fix: use `/bin/sh` if the script is POSIX-compatible, or install `bash` if genuinely required. Rebuild and test the command.

### 19.3. Container Exits with Exit Code 126

Suppose the entrypoint exists without the execute bit:

~~~dockerfile
COPY entrypoint.sh /app/entrypoint.sh
ENTRYPOINT ["/app/entrypoint.sh"]
~~~

If file permissions disallow execution by the runtime user, `permission denied` occurs.

Fix:

~~~dockerfile
COPY --chmod=0555 entrypoint.sh /app/entrypoint.sh
~~~

Also check the user, parent directory permissions, and filesystem mounts.

### 19.4. Container Exits Due to Missing Shared Library

A binary built on a `glibc` distro runs on Alpine/`musl`. Logs report missing loader or library.

Fix: use a compatible runtime image, compile against the runtime's libc, or bundle shared libraries properly. Verify with `readelf`/`ldd` in an appropriate environment and test the final image.

### 19.5. Container Exits Due to Missing Environment Variable

The app requires `DATABASE_URL`, which was not injected. Logs report missing required config.

Fix: inspect Compose config and runtime environment; ensure variables are passed without printing credentials to logs. Deliver secrets securely.

### 19.6. Container Exits When Database Is Not Ready

The API starts before the database, fails its initial connection, and exits.

Fix: configure health checks and dependency conditions, plus retry/backoff logic inside the app. Verify DNS, ports, credentials, and database logs.

### 19.7. Container Exits After Server Backgrounds Itself

The entrypoint launches a server with a daemonize flag, and the script exits. Docker sees the main process exit and stops the container.

Fix: run the server in the foreground or use `exec` to transfer PID 1 to the server. Never add an infinite `sleep` to keep the container alive.

## 20. Hands-On Lab: Finding Command and Dependency Errors

This lab creates intentional failures to practice inspecting status, exit codes, and logs. Run locally; never use lab images as real services.

### 20.1. Missing Command Error

~~~bash
docker run --name lab-command alpine:3.20 bash -c 'echo hello'
~~~

Alpine does not include `bash` by default. Inspect:

~~~bash
docker ps -a --filter name=lab-command
docker inspect --format 'Exit={{.State.ExitCode}} Error={{.State.Error}}' lab-command
docker logs lab-command
~~~

Retry with the available shell:

~~~bash
docker run --rm alpine:3.20 /bin/sh -c 'echo hello'
~~~

Compare outputs and explain why the first failed while the second succeeded.

### 20.2. Missing Argument Error

~~~bash
docker run --name lab-args alpine:3.20 /bin/sh -c 'test -n "$1" || exit 2' sh
~~~

The command intentionally omits the checked argument and returns exit code `2`. Inspect logs and `inspect` to confirm.

Retry with an argument:

~~~bash
docker run --rm alpine:3.20 /bin/sh -c 'test -n "$1" || exit 2; echo "$1"' sh config.yml
~~~

### 20.3. Script Permission Error

Create a script without execute permission, then invoke it directly via `ENTRYPOINT` in a lab Dockerfile. Build and run to observe `permission denied`. Fix with `COPY --chmod` or `chmod` in the build stage.

Never alter production source files or permissions during practice.

### 20.4. Missing Runtime File Error

Create a lab Dockerfile copying a script into `/app` while setting the command to `/missing/start.sh`. The build succeeds, yet the container exits on start.

Use logs and `inspect` to identify the bad path. Fix the command or `COPY` path, rebuild, and re-run.

### 20.5. Mount Shadowing Files

Create an image containing `/app/config.yml`, then mount an empty host directory onto `/app`. Observe the app failing to find its config file. Inspect `Mounts`.

Adjust the mount to target a dedicated data directory rather than shadowing artifacts and configs.

### 20.6. Clean Up the Lab

~~~bash
docker rm -f lab-command lab-args
~~~

Remove other lab containers by exact name. Never delete volumes or containers unrelated to the lab.

## 21. Safe Remediation Workflow

When a container exits immediately in a real environment:

1. Record container ID, image tag/digest, host, and timestamp.
2. Collect `State`, `ExitCode`, `Error`, `OOMKilled`, `RestartCount`, and timestamps.
3. Save logs before removing the container.
4. Identify the effective command, `Path`, `Args`, `Entrypoint`, `Cmd`, and `WorkingDir`.
5. Compare the container configuration with the Dockerfile and Compose file used.
6. Check the executable, interpreter, `PATH`, permissions, and architecture.
7. Check shared libraries and runtime dependencies.
8. Verify environment variables, secret presence, and configuration files.
9. Check whether mounts shadow files or alter permissions.
10. Check UID/GID and filesystem permissions.
11. Check OOM, signals, restart policy, and dependency readiness.
12. Create a controlled debug build if needed, keeping the production image intact for comparison.
13. Fix the root cause in the Dockerfile, Compose file, or application configuration.
14. Build and publish the new image through the pipeline, then recreate the container.
15. Verify state, logs, health, and application functionality.

### 21.1. Prefer Traceable Source Changes

Never edit files directly inside a running container's filesystem, turning a fix into an unreproducible transient state. Fix the Dockerfile, source code, Compose file, or deployment manifest at the source. Record the image digest and configuration used so issues remain reproducible.

### 21.2. Protect Data and Secrets

Logs, `inspect` output, environment variables, and config files can hold credentials or sensitive information. Before sharing findings:

- Mask passwords, tokens, connection strings, and private keys.
- Never paste the full environment if you only need to confirm whether one variable exists.
- Never copy production data volumes into unapproved debug environments.
- Restrict access to dumps and logs.
- Clean up debug containers and sensitive artifacts per procedure.

### 21.3. Avoid Infinite Restarts

If a container exits repeatedly, stop the loop during investigation by reducing or pausing restarts per operational procedures. Collect logs and state from a single reproducible run, fix the issue, and restart. In production, weigh availability impacts before changing restart policies.

## 22. Immediate-Exit Troubleshooting Checklist

- [ ] Identified the exact container by ID and name.
- [ ] Checked status, exit code, `State.Error`, and timestamps.
- [ ] Checked `OOMKilled` and `RestartCount`.
- [ ] Read `stdout`/`stderr` via `docker logs`.
- [ ] Preserved the container for investigation before collecting evidence.
- [ ] Checked effective `ENTRYPOINT`, `CMD`, `Path`, and `Args`.
- [ ] Distinguished exec form, shell form, and command overrides.
- [ ] Verified arguments, quoting, and environment variables.
- [ ] Verified executable, `PATH`, `WorkingDir`, and file mounts.
- [ ] Checked execute bit, shebang, interpreter, and line endings.
- [ ] Checked dynamic loader, shared libraries, and libc compatibility.
- [ ] Verified image and host architectures.
- [ ] Verified runtime dependencies, CA certificates, and config files.
- [ ] Checked UID/GID, permissions, and read-only filesystems.
- [ ] Checked Compose `command`/`entrypoint` overrides and dependency readiness.
- [ ] Distinguished `Exited`, `unhealthy`, and `Restarting`.
- [ ] Checked signals, OOM, and restart policies.
- [ ] Fixed the bug at the Dockerfile/Compose/config source and rebuilt.
- [ ] Confirmed the new container runs as intended without leaking secrets in logs.

## 23. Conclusion

Immediate container exits normally mean the main process finished, though the underlying cause may lie in commands, arguments, executables, interpreters, shared libraries, environment variables, mounts, permissions, or external dependencies. Exit codes give clues, yet must be read alongside `State`, logs, `OOMKilled`, timestamps, and effective configuration. Specifically, exit `0` can be valid for a one-off job; `126`/`127` point toward execution or command issues; `137`/`143` require investigating signals and OOM rather than jumping to conclusions.

A reliable workflow preserves the container, gathers `inspect` and `logs`, verifies effective `Path`/`Args` and `ENTRYPOINT`/`CMD`, and inspects the executable, dependencies, and environment step by step. After fixing the Dockerfile, Compose file, or application configuration at the source, rebuild and recreate the container, then verify process state, logs, and actual behavior. This keeps fixes reproducible and prevents continuous restarts from hiding failures.
