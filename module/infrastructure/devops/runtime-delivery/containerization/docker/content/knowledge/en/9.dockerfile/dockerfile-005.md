# RUN to Create Image Content and CMD to Declare the Default Command

## 1. Two instructions that look like commands but execute at two different times

In a Dockerfile, both `RUN` and `CMD` can contain a program name or shell command. However, they serve **two different stages** in the Docker application lifecycle:

- **`RUN` performs work during the image build.** It is typically used to install libraries, compile code, create directories, or prepare files required in the image filesystem. When the build step finishes, the builder persists the resulting filesystem changes into the image.
- **`CMD` declares the default command or arguments when creating and running a container from the image.** It is image configuration; the specified program does not execute during `docker build`. Docker uses this configuration when `docker run` starts a container, unless overridden by the user or corresponding settings.

Short example:

```dockerfile
FROM alpine:3.20
WORKDIR /app

# Runs at docker build: creates a file inside the image.
RUN printf 'Content created at build time\n' > /app/message.txt

# Default declaration: runs only when a container starts.
CMD ["cat", "/app/message.txt"]
```

After building, the image contains `/app/message.txt`, but **no container is running `cat` yet**. When running the image, Docker creates a container and runs `cat /app/message.txt`. The command prints the contents and exits; the container stops too because its main process exited.

```mermaid
flowchart TD
    A["Dockerfile: FROM, WORKDIR, RUN, CMD"] --> B["docker build"]
    B --> C["RUN executes in build environment"]
    C --> D["Image: filesystem layers + Config.Cmd"]
    D --> E["docker run IMAGE"]
    E --> F["Docker Engine creates container"]
    F --> G["Runs default command from CMD, unless overridden"]
    G --> H["Process runs and exits / serves workload"]
```

Connection to Docker architecture: the Dockerfile describes how to **package the application**, the image is the distributable artifact, and the container provides the runtime environment with resources, networking, and runtime data. Distinguishing `RUN`/`CMD` accurately helps produce reproducible images, optimize layers, and avoid confusion when troubleshooting deployments.

## 2. Comparison table of `RUN` and `CMD`

| Criterion | `RUN` | `CMD` |
|---|---|---|
| Active phase | During **image build** | During **container run** |
| Purpose | Create or transform image contents | Declare default startup command/arguments |
| Program execution time | Builder executes RUN step unless matching cache is reused | Runtime executes final command resolved from CMD/ENTRYPOINT or override |
| Filesystem changes | Can produce filesystem diffs saved in image | CMD itself **neither runs commands** nor creates filesystem diffs at build time |
| Information stored in image | Filesystem results and build history record | Configuration metadata `Config.Cmd` (and related history record) |
| Number of occurrences | Multiple RUNs allowed; each step contributes to building the filesystem | Multiple CMDs allowed, but only the **last CMD** takes effect in a Dockerfile |
| Overridable at run time? | Results are already baked into the image, unaffected by args after IMAGE | CMD can be replaced with `docker run IMAGE COMMAND [ARG...]` |
| Standard output | Usually appears in **build logs** | Runtime process output goes to terminal/logging subsystem per configuration |
| Caching | Can be reused by BuildKit, so it does not necessarily re-run on every build | Configuration metadata, not a runnable build step to cache |
| Typical uses | Install dependencies, compile binaries, prepare assets, create users/dirs | Run web servers, workers, CLI tools, or supply default args |

Two common points of confusion:

1. `RUN` can execute a long-running command, yet **that process does not stay alive as a service** once the builder finishes the step. To serve requests, the main program must be started at runtime.
2. `CMD` looks like a command in the Dockerfile, but is **configuration data** for the startup command; `docker build` does not run the program inside CMD to verify the app works.

## 3. How does `RUN` modify an image?

Look at:

```dockerfile
FROM alpine:3.20
WORKDIR /app
RUN mkdir -p /app/data
RUN printf 'hello\n' > /app/data/greeting.txt
RUN chmod 644 /app/data/greeting.txt
```

During the build, the builder runs RUN steps in a build environment whose filesystem reflects prior steps. Remaining changes after a step are recorded in the image output. In this example, the image has `/app/data` and `greeting.txt` with appropriate permissions.

Key characteristics to remember:

- `RUN` can create files, change permissions, install packages, and run compilers. **Filesystem results are retained**, whereas the process producing them does not persist after the build.
- `RUN` commands do not re-execute in production containers on every start. If an action must happen on every startup, it belongs in the application/entrypoint runtime logic, not a build-time RUN step.
- `RUN` steps can be served from cache. On a cache hit, the builder does not re-execute the command during the current build.
- Special BuildKit mounts, such as cache mounts and secret mounts, have separate lifecycles. Not all temporary data present during RUN is written into the resulting filesystem layer.

### 3.1. RUN creates filesystem changes; CMD is primarily metadata

Modern Docker images store the filesystem as change layers alongside configuration metadata like `Cmd`, `Env`, `WorkingDir`, and `User`. `RUN` can produce a filesystem layer containing data. `CMD` normally modifies only metadata, so its entry in `docker history` shows size 0.

Never assert "every Dockerfile instruction always creates a separate filesystem layer": metadata instructions like `CMD` create no filesystem diff, and layer emission also depends on the builder/frontend. `RUN` commands that leave no net filesystem change may also produce an empty diff.

### 3.2. Deleting a file in a later RUN does not reclaim data from an earlier RUN

```dockerfile
FROM alpine:3.20
RUN dd if=/dev/urandom of=/tmp/build-data.bin bs=1M count=5
RUN rm /tmp/build-data.bin
CMD ["echo", "ready"]
```

In the final merged image filesystem, the file appears deleted. However, the 5 MiB written to the filesystem layer in the earlier RUN may still belong to the image. The later delete layer only hides the file. This bloats image size and is especially dangerous if the deleted file contained secrets.

Handle temporary files in the **same step that creates them** when they should not be retained:

```dockerfile
FROM alpine:3.20
RUN dd if=/dev/urandom of=/tmp/build-data.bin bs=1M count=5 \
    && rm /tmp/build-data.bin
CMD ["echo", "ready"]
```

At the end of the RUN step, no temporary file remains to commit to the layer. In real projects, balance caching strategy and multi-stage builds rather than blindly cramming everything into one giant RUN.

## 4. `CMD` does not create files in the image at build time

Given this Dockerfile:

```dockerfile
FROM alpine:3.20
CMD ["sh", "-c", "printf 'runtime\n' > /tmp/result.txt"]
```

Running `docker build` **does not create** `/tmp/result.txt` in the image. The shell command runs only when a container starts from the image without overriding CMD. `/tmp/result.txt` then lives inside that container's writable layer, unless `/tmp` is mounted differently.

One way to verify is to run a container, let CMD create the file and exit, then inspect from a **fresh** container:

```bash
docker build -t demo/runtime-file:1 .
docker run --rm demo/runtime-file:1
docker run --rm demo/runtime-file:1 sh -c \
  'test ! -f /tmp/result.txt && echo "New container does not have old file"'
```

In the second run, `sh -c ...` after the image name **replaces the default CMD**. Thus, `result.txt` from the first container does not appear in the new container. This example assumes `/tmp` is not mounted to a shared volume and the base image has no pre-existing file of the same name.

This difference explains why:

- Data created in `RUN` can be read by multiple containers created from the same image.
- Data written by CMD/the app into **each container's** writable layer does not enter the image and is normally lost when the container is removed.
- Persistent runtime data requires volumes, bind mounts, or external storage services.
- `docker restart` does not re-run `RUN`. It restarts the main process of **that same container** using the configuration saved at container creation.

## 5. Shell form and exec form of `RUN`/`CMD`

Both instructions support **shell form** and **exec form**, yet their timing semantics still differ.

### 5.1. Shell form

```dockerfile
FROM alpine:3.20

# RUN: builder executes via default shell.
RUN echo "created during build" > /app.txt

# CMD: shell is invoked when container runs.
CMD echo "container started" && cat /app.txt
```

On Linux, shell form normally executes via `/bin/sh -c`. Operators like `&&`, `|`, `>`, and `$VARIABLE` are processed by the shell in the corresponding context:

- For `RUN`, that is the **build environment**, including `ARG`, `ENV`, and the filesystem at that build step.
- For `CMD`, that is the **container runtime environment**, including runtime environment variables, mounts, and startup configuration.

Shell form for CMD can introduce an intermediate shell between Docker and the application process. If that shell stays PID 1 without forwarding signals properly, the service may fail to receive `SIGTERM` as expected.

### 5.2. Exec form

```dockerfile
FROM alpine:3.20
RUN ["sh", "-c", "echo created-at-build > /message.txt"]
CMD ["cat", "/message.txt"]
```

Exec form is a **JSON array with double quotes**. The first element identifies the executable; subsequent elements are arguments. Docker does not invoke a shell automatically, so needing `>` in the RUN example requires specifying `sh -c` explicitly.

Example without shell expansion:

```dockerfile
ENV MESSAGE=hello
CMD ["echo", "$MESSAGE"]
```

`echo` receives the literal string `$MESSAGE`. If an application needs values from environment variables, have the application read them directly; if a shell is needed, invoke the shell explicitly and manage quoting and signals carefully.

### 5.3. Comparing both forms for the same goal

| Goal | Shell form | Exec form |
|---|---|---|
| Create a file at build time | `RUN echo hi > /a.txt` | `RUN ["sh", "-c", "echo hi > /a.txt"]` |
| Run a program at runtime | `CMD python app.py` | `CMD ["python", "app.py"]` |
| Chain commands at runtime | `CMD echo start && ./app` | `CMD ["/bin/sh", "-c", "echo start && exec ./app"]` |
| Read variable via shell | `CMD echo "$MODE"` | `CMD ["/bin/sh", "-c", "echo \"$MODE\""]` |

For long-running services, **exec-form CMD** is usually cleaner because the program can receive signals directly from Docker without an intermediate init/shell wrapper. This still does not replace implementing proper shutdown handling inside the application.

## 6. Self-contained lab: RUN prepares content, CMD runs HTTP server

In this example, we build **a Docker image whose HTML content is generated at build time**. When running a container, CMD starts an HTTP server to serve that content.

Create a `run-cmd-demo` directory containing a single file:

```text
run-cmd-demo/
└── Dockerfile
```

Dockerfile contents:

```dockerfile
FROM python:3.13-slim

WORKDIR /app

# Build time: create content that the server will serve.
RUN mkdir -p /app/public \
    && printf 'Hello from RUN inside image\n' > /app/public/index.html

# Runtime: use a non-root user.
USER 10001:10001

# Metadata declaring the port the app expects to listen on.
EXPOSE 8080

# Only default command configuration; does not run at build time.
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/app/public"]
```

Breakdown:

1. `FROM` picks a base image with Python installed. Tag `3.13-slim` is for this example; in CI/CD requiring reproducibility, pin versions/digests in a controlled manner.
2. `WORKDIR /app` sets the working directory and creates it if absent.
3. `RUN` creates `/app/public/index.html`. This build artifact is present inside the image before any container runs.
4. `USER 10001:10001` sets the runtime default to a non-root UID/GID; files created in RUN remain readable under default permissions.
5. `EXPOSE 8080` declares the intended port. It **does not publish** the port on the Docker host.
6. `CMD` selects Python's HTTP server. Only when a container starts at runtime without overriding CMD does the server begin listening.

This standard-library server demonstrates RUN/CMD and is not a production web server: it lacks TLS, authentication, application healthchecks, or dedicated graceful-shutdown handling.

### 6.1. Build the image and observe output

Open a terminal in `run-cmd-demo`:

```bash
docker build --progress=plain -t demo/run-cmd:1 .
```

`.` is the **build context** path. The builder reads the Dockerfile in the context and executes required steps. In the build log, you will see `RUN mkdir -p ... && printf ...` execute or hit cache if built previously.

**No HTTP server is listening on port 8080 merely because the build succeeded.** CMD is metadata for containers created later.

Inspect the image:

```bash
docker image ls demo/run-cmd
docker history --no-trunc demo/run-cmd:1
docker image inspect demo/run-cmd:1 \
  --format 'Cmd={{json .Config.Cmd}} User={{.Config.User}}'
```

`history` typically shows the RUN record that created the file and the CMD record with 0 filesystem size; `inspect` prints the exact saved CMD array. `CREATED BY` formatting may vary by builder.

### 6.2. Prove RUN created the file even without starting the server

```bash
docker run --rm demo/run-cmd:1 cat /app/public/index.html
```

Expected output:

```text
Hello from RUN inside image
```

Here, `cat /app/public/index.html` after the image name **replaces the entire CMD** because the image defines no separate ENTRYPOINT. Docker does not start the HTTP server. `cat` reads the file, proving `RUN` packaged that content into the image.

### 6.3. Run the default command to serve HTTP

```bash
docker run -d --rm --name run-cmd-web \
  -p 127.0.0.1:8080:8080 \
  demo/run-cmd:1
docker ps --filter name=run-cmd-web
docker logs run-cmd-web
curl http://127.0.0.1:8080/
```

Expected HTTP response:

```text
Hello from RUN inside image
```

Here:

- Docker uses the image's CMD to start `python -m http.server ...`.
- Python listens on `0.0.0.0:8080` inside the container's network namespace.
- `-p 127.0.0.1:8080:8080` publishes the container port to host loopback for local testing.
- The `RUN` command **is not re-executed** when starting this container.

On Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; use `curl.exe http://127.0.0.1:8080/` or `Invoke-WebRequest`. Multi-line commands use `\` line continuation per POSIX shells (Linux/macOS); in PowerShell, write them on one line.

Once done observing:

```bash
docker stop run-cmd-web
```

Because `--rm` was set, the container is removed once stopped; `demo/run-cmd:1` remains. If the container fails to start due to port/name conflicts, check `docker ps -a` and host ports before retrying. With `--rm`, container logs/metadata vanish on stop, so temporarily omit `--rm` when debugging failures.

### 6.4. Override CMD without rebuilding

```bash
docker run --rm demo/run-cmd:1 python --version
docker run --rm demo/run-cmd:1 sh -c 'pwd && ls -l /app/public'
```

Both commands start containers from the **same image**, overriding CMD to run a different program. Image files stay untouched. Running `docker restart` on a previously created container does not change its CMD; to change the startup command, create a new container with the desired override.

## 7. When an image has both `ENTRYPOINT` and `CMD`

A Dockerfile can set the main executable with `ENTRYPOINT` and use `CMD` for **default arguments**.

```dockerfile
FROM python:3.13-slim
ENTRYPOINT ["python", "-m", "http.server"]
CMD ["8000", "--bind", "0.0.0.0"]
```

If you run:

```bash
docker run --rm demo/http-entry:1
```

Docker combines exec-form ENTRYPOINT and CMD into the effective program invocation:

```text
python -m http.server 8000 --bind 0.0.0.0
```

If you pass arguments after the image name:

```bash
docker run --rm demo/http-entry:1 9000 --bind 0.0.0.0
```

Docker **replaces the entire default CMD** with `9000 --bind 0.0.0.0`, then appends that list to the exec-form ENTRYPOINT. There is no mechanism that replaces only `8000` while retaining the rest of the old CMD.

Note: these two commands using `demo/http-entry:1` only illustrate the semantics of the second Dockerfile; to run them, save the Dockerfile and build the image first. Foreground servers run until stopped with `Ctrl+C`, `docker stop`, or equivalent.

If an image has only `CMD` and no `ENTRYPOINT`, `docker run IMAGE [COMMAND] [ARG...]` replaces the whole default command. To replace the image's ENTRYPOINT executable, pass `docker run --entrypoint PROGRAM IMAGE ARG...`; this is a Docker flag placed before `IMAGE`.

**Design takeaway:** `RUN` prepares required image contents; `ENTRYPOINT` keeps the executable fixed; `CMD` provides a default command or argument set so operators can easily override it at runtime.

## 8. Caching and RUN ordering affect build speed

BuildKit and modern Docker builders can use caching to skip re-running steps whose inputs haven't changed. Therefore, "RUN executes at build time" means **RUN belongs to the build phase**, while the builder may reuse cached step outputs rather than re-running them on every build.

Typical Python project with dependencies:

```dockerfile
FROM python:3.13-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
CMD ["python", "app.py"]
```

Placing `COPY requirements.txt` and `RUN pip install` before `COPY app.py` lets the builder reuse the package-install cache when only application code changes, as long as dependencies and related inputs remain identical.

Reversing this to `COPY . .` before installing dependencies causes small source edits to invalidate the package installation cache far more often.

### 8.1. Caching does not mean commands re-run to refresh external data

With:

```dockerfile
RUN apt-get update && apt-get install -y ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

On a cache hit, the builder skips hitting the network or package manager. You therefore need a strategy to update base images, lock/control dependencies, and intentionally refresh caches when patches are needed. `docker build --no-cache` forces build steps to re-evaluate, though it does not replace managing package sources and pinning base images.

Package-install `RUN` commands should generally combine update/install/cleanup in the **same step** so stale package caches aren't left in an earlier layer. Depending on platform, BuildKit also supports `RUN --mount=type=cache` to reuse build caches without baking the entire cache into the final filesystem layer.

### 8.2. If CMD changes, does RUN need to re-run?

Suppose an image has `CMD ["python", "app.py"]` and you edit it to `CMD ["python", "-u", "app.py"]`. This change is primarily in **metadata**; if prior steps still match the cache, the builder can usually reuse the filesystem built by RUN/COPY. The image ID may change because configuration changed, without rebuilding every filesystem layer.

For already-deployed images, editing a Dockerfile and rebuilding **does not automatically alter commands of running containers**. You must create a new container or use Compose/orchestrator rollout/recreate workflows.

## 9. Common errors from misusing RUN or CMD

| Symptom | Common cause | How to verify/fix |
|---|---|---|
| Build succeeds but no web server runs | `CMD` does not run at build time | Start a container with `docker run`, check logs and published ports |
| Build hangs at `RUN python app.py` | Running an infinite server inside a build step | Move the serving command to `CMD`/`ENTRYPOINT`; use RUN only to prepare the image |
| Container exits immediately | CMD runs a one-shot command like `echo`/`cat`, or app crashes | Check `docker ps -a`, `docker logs`, and `State.ExitCode` |
| File from RUN exists, but files created at runtime vanish in new container | Runtime files lived in the old container's writable layer | Use volumes/bind mounts for persistent data |
| `CMD ["echo", "$PORT"]` prints literal `$PORT` | Exec form does not perform shell variable expansion | Read env in app or invoke shell explicitly |
| `CMD ["python app.py"]` fails with executable not found | Entire string treated as one executable name | Write `CMD ["python", "app.py"]` |
| Multiple CMDs written, only the last one runs | Only the final CMD in a Dockerfile takes effect | Consolidate needed commands or pair ENTRYPOINT/CMD properly |
| `docker run IMAGE --port 9000` fails | Image does or doesn't define ENTRYPOINT differently than assumed | Inspect `Config.Entrypoint`/`Config.Cmd`; verify override behavior |
| Image stays large despite `RUN rm` of downloaded archive | Bytes persist in the earlier filesystem layer | Delete in the same RUN step or use multi-stage builds |
| RUN does not re-execute on rebuild | Cache hit | Check BuildKit logs and cache rules; bust cache only when genuinely needed |
| Image CMD updated, yet running container uses old command | Container locked configuration at creation time | Recreate container from new image |
| Permission denied when CMD writes files | Runtime `USER` differs from file owner/permissions created in RUN | Verify build-time permissions and runtime user/mounts; avoid running root casually |

### 9.1. Useful inspection commands

```bash
# Inspect build history, distinguishing RUN from metadata instructions.
docker history --no-trunc demo/run-cmd:1

# Inspect command configuration stored in the image.
docker image inspect demo/run-cmd:1 \
  --format 'Cmd={{json .Config.Cmd}} Entrypoint={{json .Config.Entrypoint}}'

# Inspect processes/logs of a running container.
docker ps -a
docker logs run-cmd-web
docker inspect run-cmd-web \
  --format 'Path={{.Path}} Args={{json .Args}} Status={{.State.Status}}'
```

The last two container commands work only while `run-cmd-web` still exists. Because the earlier example used `--rm`, stopping the container deletes it, so `logs`/`inspect` on that container name will no longer work. When investigating errors, omit `--rm` to preserve evidence.

## 10. Security and reliability when writing RUN/CMD

RUN and CMD affect security at **two different stages**:

- **Build time:** RUN can download software from the network, execute scripts, install dependencies, or accidentally leak credentials into layers/logs. Restrict download sources, pin dependencies, update base images, and scan built artifacts.
- **Runtime:** CMD starts a process with privileges, networking, and filesystem access defined by the container config. Run non-root when feasible, restrict capabilities/mounts, set resource limits, and ensure apps bind the intended interfaces/ports.

Example of what **not** to do to store secrets in a Dockerfile:

```dockerfile
# Example to avoid: sensitive values may persist in metadata/layers.
ENV API_KEY=do-not-put-real-secrets-here
RUN echo "$API_KEY" > /app/key.txt
```

Deleting `/app/key.txt` in a later RUN can still leave data in the earlier layer. Supply build-time secrets without committing them into the image, such as via BuildKit secret mounts:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
CMD ["echo", "build completed"]
```

Here the secret is temporarily mounted into the RUN environment and is not committed into the resulting filesystem layer, unless the command explicitly writes or prints it. The builder/CI must provide the secret via a secure channel; still review logs and access policies. `ARG` and `ENV` are not suitable places to store secrets.

With CMD, avoid passing tokens/passwords directly on the command line because arguments can leak via process listings, Docker metadata, or observability systems. Supply runtime configuration with proper permissions, and ensure the application handles stop signals cleanly to prevent data loss during deploy/rollback.

## 11. RUN and CMD in multi-stage builds, BuildKit, and Compose

A multi-stage Dockerfile can use `RUN` to build the program in the **build stage**, while the final stage uses `CMD` or `ENTRYPOINT` to run the artifact:

```dockerfile
FROM golang:1.23 AS builder
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server .

FROM alpine:3.20
COPY --from=builder /out/server /usr/local/bin/server
USER 10001:10001
CMD ["/usr/local/bin/server"]
```

This is a structural example; real projects must verify binary compatibility with target architecture/runtime and pin dependency versions. `RUN go build` runs only during the build stage, while `CMD ["/usr/local/bin/server"]` takes effect only when creating a container from the final image. Multi-stage builds eliminate shipping compilers/source/build tools inside the runtime image.

In Docker Compose, `build:` specifies how to build the image, while `command:` can **override CMD** when creating the container:

```yaml
services:
  web:
    build: .
    command: ["python", "-m", "http.server", "9000", "--bind", "0.0.0.0", "--directory", "/app/public"]
    ports:
      - "127.0.0.1:8081:9000"
```

This example assumes the Compose file uses the lab's Dockerfile. Compose `command` overrides CMD so the web server serves on port 9000; Docker Engine publishes it to host port 8081. Changing `command` does not re-run `RUN`. Whenever the Dockerfile, source, or dependencies change, rebuild the image and recreate containers per your release workflow.

## 12. Self-check questions

1. Why does `docker build` succeed for a Dockerfile containing `CMD ["python", "app.py"]` without any HTTP server actively listening yet?
2. How do `RUN mkdir -p /app/data` and `CMD ["mkdir", "-p", "/app/data"]` differ in execution timing, where data is stored, and whether it is shared across containers?
3. Why does `RUN apk add ...` belong at build time, while the request-serving app belongs in runtime CMD/ENTRYPOINT?
4. If a Dockerfile has three `RUN` instructions and two `CMD` instructions, which ones take effect in the final image?
5. With exec-form CMD, why doesn't `CMD ["echo", "$MODE"]` automatically print the value of the `MODE` environment variable?
6. When running `docker run demo/run-cmd:1 cat /app/public/index.html`, does Docker use the default CMD to start the HTTP server or what command does it run?
7. Why can a file created in a first `RUN` and deleted in a second `RUN` still occupy space in the image?
8. Does editing CMD in a Dockerfile and running `docker build` automatically change the command of a running container?
9. When an image has an exec-form ENTRYPOINT, what do arguments after IMAGE in `docker run` replace? How does Docker combine them with ENTRYPOINT?
10. How do you distinguish RUN output in build logs from stdout/stderr of the application started by CMD?
11. Why shouldn't passwords be embedded in RUN, ENV, or CMD, even if you plan to delete temporary files in a later step?
12. In Compose, does `command` affect CMD or the filesystem output of RUN?

### Reference answers

- **Q1–3:** RUN runs at build time to produce artifacts and files needed in the image; CMD merely declares the default command Docker launches when running a container.
- **Q4–5:** Each RUN contributes to building the filesystem; only the final CMD takes effect. Exec form does not automatically invoke a shell to expand variables.
- **Q6–7:** `cat` after IMAGE replaces CMD on an image with no ENTRYPOINT; files in an earlier layer still exist even if hidden/deleted in a later layer.
- **Q8–9:** Existing containers do not automatically change commands when an image changes. With exec-form ENTRYPOINT, runtime args replace the entire CMD and get appended to ENTRYPOINT.
- **Q10–12:** Build logs and runtime logs come from separate phases; secrets must be managed per phase. Compose `command` overrides runtime config, not contents already built by RUN.

Once you firmly distinguish **RUN creating the image filesystem** from **CMD declaring how a container starts**, you can design maintainable, space-efficient Dockerfiles, prevent build-data leaks, and diagnose startup failures accurately.
