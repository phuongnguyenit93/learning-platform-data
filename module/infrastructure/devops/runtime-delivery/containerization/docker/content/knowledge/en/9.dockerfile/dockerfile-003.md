# WORKDIR and Working Paths in Subsequent Instructions

`WORKDIR` in a Dockerfile **sets the current working directory in the image's filesystem**. After this instruction, Docker uses the selected directory to run `RUN` commands, resolve **relative destinations** for `COPY` and `ADD`, and serve as the default working directory for processes launched via `CMD` or `ENTRYPOINT`. A `WORKDIR` line is usually short, yet a wrong path can cause an image to build successfully while the application fails to find files at runtime.

Example:

```dockerfile
FROM python:3.13-alpine
WORKDIR /srv/web
COPY index.html ./index.html
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

Here, `COPY` places the file at **`/srv/web/index.html` inside the image**. When the container starts, Python runs with `/srv/web` as its current working directory; because `http.server` serves the current directory by default, it can return that HTML page.

This lesson belongs to the **Dockerfile** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Understanding `WORKDIR` clearly helps you package applications with Dockerfiles and BuildKit, handle cases where Docker Compose overrides runtime configuration, prepare multi-stage builds with proper paths, manage filesystem permissions, and troubleshoot container runtime errors.

## 1. What does WORKDIR do?

Basic syntax:

```dockerfile
WORKDIR /absolute/path
WORKDIR relative/path
```

Key principles:

1. `WORKDIR` sets the current working directory for **subsequent Dockerfile instructions** that use a working directory.
2. If the path does not yet exist, the builder **creates the necessary directories**, even if no `RUN` or `COPY` follows.
3. It is a **Dockerfile instruction**, not a `cd` command sent to a shell. It updates the resulting image's working directory configuration.
4. `WORKDIR` can appear multiple times. An absolute path selects a new location; a relative path is appended to the current working directory.
5. In multi-stage builds, each `FROM` starts a stage with its own base configuration; `WORKDIR` from an earlier stage **does not automatically carry over** to a new stage.

Distinguish these three path concepts:

| Path | Where is it located? | Example |
| --- | --- | --- |
| Current directory on host | Where the terminal runs `docker build` | `/home/dev/project` |
| Build context | File source the builder is permitted to read at build time | The `.` at the end of `docker build -t demo .` |
| `WORKDIR` in image | Cwd of build steps and default of container | `/srv/web`, `/app` |

`WORKDIR /app` **does not change the terminal directory on the host** to `/app`; it affects only the image and container filesystem/execution context.

## 2. Absolute paths, relative paths, and multiple WORKDIR instructions

### 2.1. Absolute paths

```dockerfile
FROM alpine:3.21
WORKDIR /workspace
RUN pwd
```

Output of `RUN pwd` during the build:

```text
/workspace
```

The leading `/` makes the path absolute within the image's Linux filesystem, **not an absolute directory on the machine running the Docker command**.

### 2.2. Relative paths chain onto the previous WORKDIR

```dockerfile
FROM alpine:3.21
WORKDIR /workspace
WORKDIR services
WORKDIR api
RUN pwd
```

The directory changes sequentially to:

```text
/workspace
/workspace/services
/workspace/services/api
```

Because `services` and `api` lack a leading `/`, they are appended to the current working directory. Conversely, adding `WORKDIR /tmp` sets the working directory to **`/tmp`**, not `/workspace/services/api/tmp`.

### 2.3. Why declare an absolute WORKDIR early?

A base image may already define a `WORKDIR`. For example:

```dockerfile
FROM some-base:version
WORKDIR project
COPY . .
```

If the base image already has a current working directory of `/opt`, the result becomes `/opt/project`. When upgrading base image versions, the default directory might change and lead to an unexpected `COPY` destination.

A clearer approach:

```dockerfile
FROM some-base:version
WORKDIR /opt/project
COPY . .
```

For every stage in a Linux-container Dockerfile, pick an easily recognizable absolute path to minimize dependence on base image metadata.

### 2.4. Environment variables in WORKDIR

```dockerfile
FROM alpine:3.21
ENV APP_HOME=/opt/demo
WORKDIR $APP_HOME/src
RUN pwd
```

`RUN pwd` prints `/opt/demo/src`. Dockerfiles support expanding **previously declared environment variables** in `WORKDIR`. Use clearly defined variables; variable expansion follows Dockerfile builder rules, not a host shell's `cd` operation.

## 3. Instructions affected by WORKDIR

| Instruction | How WORKDIR affects it | Example with `WORKDIR /app` |
| --- | --- | --- |
| `RUN` | Build commands run in the current working directory | `RUN pwd` prints `/app` |
| `COPY` | Relative destinations resolve against WORKDIR | `COPY main.py ./` places `/app/main.py` |
| `ADD` | Relative destinations resolve against WORKDIR | `ADD config.txt ./` places `/app/config.txt` |
| `CMD` | Runtime container process receives it as default cwd | `CMD ["python", "main.py"]` looks for `main.py` from `/app` if relative |
| `ENTRYPOINT` | Main startup process receives it as default cwd | `ENTRYPOINT ["./server"]` runs `/app/server` |
| Subsequent `WORKDIR` | Can append relative paths | `WORKDIR lib` becomes `/app/lib` |

`WORKDIR` does not make all paths in a Dockerfile relative to it; **standard `COPY` source paths come from the build context**, not from WORKDIR.

### 3.1. RUN cd does not persist to the next RUN

```dockerfile
FROM alpine:3.21
WORKDIR /app
RUN pwd
RUN cd /tmp && pwd
RUN pwd
```

The `pwd` calls print in order:

```text
/app
/tmp
/app
```

`cd /tmp` changes the directory of the **shell running inside that single RUN instruction**, without updating WORKDIR metadata. At the next `RUN`, the builder starts a new process with the declared working directory.

To change cwd for all subsequent steps, write `WORKDIR /tmp`. To operate in another directory for just one step, `RUN cd /tmp && command` remains suitable.

### 3.2. CMD and ENTRYPOINT execute at runtime

```dockerfile
FROM python:3.13-alpine
WORKDIR /srv/app
COPY main.py ./
CMD ["python", "main.py"]
```

`CMD` **does not run `main.py` at build time**. It stores the default command for when Docker creates/runs a container. At that point, the Python process gets `/srv/app` as its initial cwd.

Similarly, with:

```dockerfile
WORKDIR /opt/app
ENTRYPOINT ["./server"]
```

the relative path `./server` is resolved from `/opt/app`. Use `ENTRYPOINT ["/opt/app/server"]` to specify an absolute executable path when needed. Even with an absolute executable path, **relative files opened by the application itself** still depend on cwd.

An application can also call `chdir` after starting; `WORKDIR` sets only the **initial value**, rather than permanently locking cwd for every process.

## 4. COPY: source from build context, destination from WORKDIR

```mermaid
flowchart LR
    H["Project directory on host<br/>build context"] -->|"COPY source: index.html"| B["Docker builder"]
    W["WORKDIR /srv/web<br/>in image"] -->|"COPY destination: ./index.html"| B
    B --> I["Image<br/>/srv/web/index.html"]
    I --> R["Container<br/>default cwd /srv/web"]
```

Suppose the project directory is:

```text
web-project/
├── Dockerfile
├── index.html
└── assets/
    └── style.css
```

Dockerfile:

```dockerfile
FROM python:3.13-alpine
WORKDIR /srv/web
COPY index.html ./
COPY assets/ ./assets/
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

Standing inside `web-project` and running `docker build -t demo-web:1.0 .`, the trailing `.` points the **build context** to the project directory. Sources `index.html` and `assets/` are resolved from that context.

| Instruction | Source on host/build context | Destination in image |
| --- | --- | --- |
| `COPY index.html ./` | `web-project/index.html` | `/srv/web/index.html` |
| `COPY assets/ ./assets/` | `web-project/assets/` | `/srv/web/assets/` |
| `COPY index.html renamed.html` | `web-project/index.html` | `/srv/web/renamed.html` |
| `COPY index.html /tmp/index.html` | `web-project/index.html` | `/tmp/index.html` |

Key points:

- Normal `COPY` **sources** reside in the build context; the builder respects `.dockerignore`.
- Relative **destinations** resolve against `WORKDIR`; absolute destinations starting with `/` do not depend on `WORKDIR`.
- A trailing `/` on the destination and whether the source is a file or directory follow specific rules. To create a target directory holding contents, write the destination path clearly, such as `./assets/`.
- `WORKDIR` **does not allow `COPY` to read arbitrary files outside the build context**.

### 4.1. Understanding COPY . . properly

```dockerfile
WORKDIR /app
COPY . .
```

The **first** `.` is the source (build context contents); the **second** `.` is the destination, resolved relative to `WORKDIR /app`. Files are placed into `/app` inside the image, not `/app` on the host.

`COPY . .` can pull unnecessary files like `.git`, caches, logs, artifacts, and even secrets into the image if not properly excluded. Use `.dockerignore`, prefer selective copying, and pass secrets using builder-supported secret mechanisms. **Never copy a secret into a layer and then `RUN rm` it in a later layer**, as data may remain in the earlier layer.

### 4.2. Dockerfile path different from build context path

If you run from the parent directory:

```bash
docker build -f web-project/Dockerfile -t demo-web:1.0 .
```

the context is the parent directory. Consequently, `COPY index.html ./` looks for `index.html` **at the parent context root**, not automatically inside the Dockerfile's directory. If the file only exists in `web-project`, the build may report `not found`.

The right command to use `web-project` as the context:

```bash
docker build -f web-project/Dockerfile -t demo-web:1.0 web-project
```

The `-f` flag sets the **Dockerfile location**, while the trailing argument chooses the **build context**. `WORKDIR` does not alter this rule.

## 5. Hands-on: verifying WORKDIR at build time and runtime

Prerequisites: Docker Engine running, permission to run Docker CLI, Python image compatible with Linux containers, and host port `18080` free.

### Step 1. Create a small project

```text
workdir-demo/
├── Dockerfile
└── index.html
```

Contents of `index.html`:

```html
<!doctype html>
<html lang="en">
  <head><meta charset="utf-8"><title>WORKDIR demo</title></head>
  <body><h1>Page served from /srv/web</h1></body>
</html>
```

Contents of `Dockerfile`:

```dockerfile
FROM python:3.13-alpine
WORKDIR /srv/web
COPY index.html ./index.html
RUN pwd && test -f ./index.html
EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

In this example, `RUN pwd` confirms cwd during build, and `test -f` confirms the file landed in the right place. `EXPOSE` is descriptive port metadata; `-p` is needed to publish from the host.

### Step 2. Build and inspect the image

Inside `workdir-demo`:

```bash
docker build -t workdir-demo:1.0 .
docker image inspect -f 'WorkDir={{.Config.WorkingDir}}' workdir-demo:1.0
```

Expected output:

```text
WorkDir=/srv/web
```

If the builder uses cache, `RUN pwd` might not re-execute; image metadata still reports the final WORKDIR.

### Step 3. Create a container and check cwd

```bash
docker run -d \
  --name workdir-demo \
  -p 127.0.0.1:18080:8000 \
  workdir-demo:1.0

docker container inspect -f 'WorkDir={{.Config.WorkingDir}}' workdir-demo
docker exec workdir-demo python -c 'import os; print(os.getcwd())'
```

Expected results of the last two checks:

```text
WorkDir=/srv/web
/srv/web
```

`docker exec` creates a **new process** inside the container, so the Python command checks that exec process's cwd; if the web server changed its own cwd after startup, that output does not guarantee the web server process's current cwd matches.

### Step 4. Send an HTTP request and collect logs

```bash
curl -fsS http://127.0.0.1:18080/
docker logs --tail 20 workdir-demo
```

If using a remote daemon, port `18080` belongs to the **host running the Docker daemon**, not necessarily the CLI machine. Choose the right target address. The HTML response proves Python is serving content from the selected directory at runtime.

Clean up the container after the lab:

```bash
docker rm -f workdir-demo
```

The `workdir-demo:1.0` image remains for the next examples.

## 6. Overriding WORKDIR when creating a container

### 6.1. Docker run --workdir / -w

Even though the image stores `/srv/web`, you can pick a different working directory **for a single container**:

```bash
docker run --rm --workdir /tmp workdir-demo:1.0 \
  python -c 'import os; print(os.getcwd())'
```

Output:

```text
/tmp
```

The `python -c ...` command after the image name replaces the default `CMD` in this example. `-w /tmp` overrides cwd when creating the container, **without modifying the Dockerfile or original image**. Without `-w`, the container uses the `/srv/web` default.

### 6.2. Docker exec --workdir

If the container from section 5 is still running, you can run:

```bash
docker exec --workdir /tmp workdir-demo \
  python -c 'import os; print(os.getcwd())'
```

This returns `/tmp`. This option applies only to the **new exec process**; it does not change the cwd of the application process, the image, or the original working directory configuration. If the container was deleted after section 5, recreate it before running this example.

### 6.3. Docker Compose working_dir

Example `compose.yaml`:

```yaml
services:
  web:
    image: workdir-demo:1.0
    working_dir: /tmp
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /srv/web
    ports:
      - "127.0.0.1:18081:8000"
```

`working_dir: /tmp` overrides the image's default cwd for the container created by Compose. `command` explicitly instructs Python to serve `/srv/web` via `--directory`, because the runtime cwd is now `/tmp`. Without `--directory /srv/web`, Python would serve `/tmp` and `index.html` in `/srv/web` would no longer be the default page.

Verify with:

```bash
docker compose config
docker compose up -d
docker compose ps -q web
```

Take the container ID of the `web` service and run `docker container inspect -f '{{.Config.WorkingDir}}' ID` to see `/tmp`. **Editing a Compose file does not automatically update an existing container**; apply/recreate the deployment appropriately.

## 7. WORKDIR and COPY --from in multi-stage builds

Each `FROM` starts a build stage with the configuration of the **new base image**. `WORKDIR` in the build stage does not automatically become WORKDIR in the runtime stage.

Example Go project with `go.mod`, `go.sum`, and source code in `cmd/server`:

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/server ./cmd/server

FROM scratch AS runtime
WORKDIR /srv/app
COPY --from=build /out/server ./server
USER 65532:65532
ENTRYPOINT ["./server"]
```

| Stage | WORKDIR | Meaning |
| --- | --- | --- |
| `build` | `/src` | All `RUN` steps and relative COPY destinations in the build stage start from `/src` |
| `go build -o /out/server` | Running at `/src` | Artifact is written to the **absolute path** `/out/server` |
| `runtime` | `/srv/app` | `COPY --from=build /out/server ./server` puts the binary at `/srv/app/server` |
| `ENTRYPOINT ["./server"]` | Runtime cwd `/srv/app` | Runs executable from relative path `./server` |

With `COPY --from=build`, the **source is resolved from the root filesystem of the `build` stage**, not from the `runtime` stage's WORKDIR; hence `/out/server` is used above. The destination `./server` still resolves against the current stage's WORKDIR of `/srv/app`.

A common mistake is writing `COPY --from=build server ./server` expecting Docker to grab `/src/server` automatically because the build stage had `WORKDIR /src`. Use explicit **absolute source paths** for artifacts passed between stages.

With `scratch`, the binary must run without needing a shell or missing loaders/shared libraries. `CGO_ENABLED=0` suits pure-Go examples; real applications may also need CA certificates, timezones, or other runtime resources. Having no shell **does not invalidate WORKDIR**: the executable still receives the runtime-configured cwd.

## 8. Filesystem permissions and mounts related to WORKDIR

### 8.1. Creating a directory does not guarantee write permission

`WORKDIR` can create a missing directory, but **does not automatically ensure the runtime user can write to it**.

```dockerfile
FROM alpine:3.21
WORKDIR /app
USER 65532:65532
CMD ["sh", "-c", "echo data > output.txt"]
```

If `/app` was created with ownership and mode that do not grant write access to UID `65532`, the command can fail with `Permission denied`.

More explicit permissions setup:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /app && chown 65532:65532 /app
WORKDIR /app
USER 65532:65532
CMD ["sh", "-c", "echo data > output.txt"]
```

You can use `COPY --chown=UID:GID` for files copied into the image, while checking **parent directory permissions** if the application must create new files. In production, restrict writable paths and avoid `chmod 777` just to "make it work."

### 8.2. WORKDIR is not a volume

`WORKDIR /app` **does not create a named volume** and does not make data persistent. Files written to the container's writable layer can be lost when the container is removed and recreated.

Example separate data mount:

```bash
docker run -d \
  --name app-with-data \
  --mount type=volume,source=app-data,target=/app/data \
  my-app:1.0
```

This is an illustrative command requiring `my-app:1.0` to exist and be configured appropriately. Mounting a volume/bind mount onto a path can **hide existing image contents** at that path. If you bind-mount an empty host directory onto **all of `/app`**, the program previously `COPY`ed into `/app` may become invisible at runtime.

When suspecting a mount is hiding files, check:

```bash
docker container inspect -f '{{.Config.WorkingDir}}' CONTAINER_NAME
docker container inspect -f '{{json .Mounts}}' CONTAINER_NAME
```

A path that is both WORKDIR and a mount target must be inspected through the **merged runtime filesystem**, not just build-time image layer contents.

## 9. Common path errors and troubleshooting

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| `RUN pwd` differs from expected | Inherited WORKDIR or chained relative WORKDIR | Read all WORKDIR instructions, use an absolute path at stage start |
| `COPY file.txt ./` reports `not found` | Source not in build context, or excluded by `.dockerignore` | Check trailing arg of `docker build` and context structure |
| Image builds but `CMD` cannot find file | File is at another destination or runtime overrides cwd | Inspect `.Config.WorkingDir`, `.Config.Cmd`, and file paths |
| After `RUN cd /tmp`, next RUN returns to `/app` | `cd` only applies to the shell in the previous RUN | Use `WORKDIR /tmp` to change for subsequent steps |
| `WORKDIR app` created in unexpected spot | Base image set cwd to something other than `/` | Change to `WORKDIR /app` |
| `COPY --from` cannot find output | Mistook previous stage source as relative to WORKDIR | Use absolute source like `/out/server` |
| Writing file in cwd fails with `Permission denied` | Directory exists but runtime UID/GID lacks write permission | Check owner/mode, `USER`, `COPY --chown` |
| File exists in image but missing at runtime | Bind mount or volume shadows the path | Check container `.Mounts` |
| Edited Compose `working_dir` with no visible change | Old container not recreated, or wrong Compose project/context | Compare `docker compose config` and inspect actual container |
| `docker exec -w` shows different cwd from app | Exec overrides cwd only for the new process | Inspect the right process being diagnosed |
| Changing WORKDIR invalidates build cache | Destination path or execution context for later steps changed | Read BuildKit output, order instructions sensibly |

### Quick inspection command set

```bash
docker context show
docker image inspect -f 'ImageWorkDir={{.Config.WorkingDir}}' workdir-demo:1.0

docker container inspect -f \
  'ContainerWorkDir={{.Config.WorkingDir}} Image={{.Config.Image}} User={{.Config.User}}' \
  CONTAINER_NAME

docker container inspect -f '{{json .Mounts}}' CONTAINER_NAME
docker logs --tail 100 CONTAINER_NAME
```

`docker image inspect` reads image metadata, while `docker container inspect` reads the **actual instance configuration** which may have been overridden. Inspect output reflects metadata stored by Docker Engine; to determine which files the app actually reads, combine it with logs and targeted tests.

When a step fails, answer in order: **(1) is the source in context, stage, image, or mount? (2) is the destination absolute or relative to WORKDIR? (3) is the path used at build time or runtime?** This breakdown avoids misdirected fixes to `COPY`, `WORKDIR`, `-w`, mounts, or permissions.

## 10. Knowledge check

1. **What is the final cwd after `WORKDIR /app` then `WORKDIR src`?** `/app/src`, because `src` is a relative path.
2. **Does `WORKDIR /app` then `WORKDIR /tmp` become `/app/tmp`?** No. An absolute path sets cwd to `/tmp`.
3. **Does `WORKDIR` create missing directories?** Yes; however, write permission still depends on owner, mode, and user.
4. **After `RUN cd /tmp`, will a new `RUN pwd` print `/tmp`?** No, if WORKDIR is still `/app`.
5. **In `COPY index.html .`, where is the source `index.html` looked up from?** The build context root, not WORKDIR inside the image.
6. **Does `COPY --from=build /out/server ./server` use two WORKDIRs?** The absolute source `/out/server` belongs to the build stage's filesystem; the destination `./server` is relative to the current stage's WORKDIR.
7. **Does `docker run -w /tmp IMAGE ...` modify the image?** No, it only overrides the working directory of the created container.
8. **Does `WORKDIR /app` turn `/app` into a volume?** No; you must mount dedicated storage when persistent data is needed.
9. **A file exists in the image, but the container doesn't see it—what should you check?** Whether a mount shadows that directory, and whether the runtime working directory was overridden.
10. **Why declare an absolute WORKDIR in each stage?** It avoids relying on base image cwd and yields predictable paths.

## References

- [Docker Docs – Dockerfile WORKDIR](https://docs.docker.com/reference/dockerfile/#workdir): syntax and scope of WORKDIR.
- [Docker Docs – Dockerfile COPY](https://docs.docker.com/reference/dockerfile/#copy): source rules from build context and destination rules.
- [Docker Docs – Build context](https://docs.docker.com/build/concepts/context/): contents accessible during build.
- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating stages and copying artifacts.
- [Docker Docs – docker run](https://docs.docker.com/reference/cli/docker/container/run/): the `--workdir` flag at runtime.
- [Docker Docs – Compose working_dir](https://docs.docker.com/reference/compose-file/services/#working_dir): overriding cwd for a Compose service.

**Mental model:** `WORKDIR` sets the **working directory inside the image**, affecting `RUN`, relative destinations of `COPY`/`ADD`, and the initial cwd of `CMD`/`ENTRYPOINT`. **Normal COPY sources are always resolved from the build context**; multi-stage builds need per-stage WORKDIRs; Docker CLI and Compose can override cwd at runtime. When errors occur, separate host, context, image, container, and mount paths, then verify with `inspect` and a concrete test.
