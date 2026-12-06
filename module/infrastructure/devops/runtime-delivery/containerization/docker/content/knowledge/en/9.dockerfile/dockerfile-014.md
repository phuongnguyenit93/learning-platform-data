# Building Your First Image with docker build and Inspecting the Resulting Container

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **Dockerfile**, **build context**, **image**, and **container**; explain why a successful build does not automatically mean the application runs successfully.
- Write a small Dockerfile, package an application with `docker build`, name the image using `--tag`, and read build steps/cached layers.
- Run a container from the new image with `docker run`, map ports, and verify HTTP responses, logs, processes, status, and runtime configuration.
- Use `docker image ls`, `docker image inspect`, `docker ps`, `docker logs`, `docker exec`, `docker port`, and `docker container inspect` purposefully.
- Understand why editing source files or rebuilding the same tag **does not automatically update an already-running container**, and how to roll out a new version.
- Diagnose common beginner errors: wrong build context, `COPY` missing files, unreachable daemon, port conflicts, app binding loopback only, or containers exiting immediately.

## 1. Journey map: from project directory to running application

A `docker build` command tells the builder to read a Dockerfile and files from the **build context** to produce an **image**. An image is an immutable template of filesystem layers and configuration. When `docker run` executes, Docker Engine creates a **container** from that image with its own process and runtime settings.

~~~mermaid
flowchart LR
    A["Project directory<br/>Dockerfile, index.html, .dockerignore"] --> B["docker build -t first-web:1.0 ."]
    B --> C["Image store<br/>first-web:1.0"]
    C --> D["docker run<br/>container first-web-c1"]
    D --> E["HTTP server in container<br/>0.0.0.0:8080"]
    F["Browser / curl on host"] -->|"127.0.0.1:18080"| D
    G["docker image inspect"] --> C
    H["docker ps / logs / inspect / exec"] --> D
~~~

Workflow sequence to remember:

| Step | Primary commands | Question answered |
| --- | --- | --- |
| Prepare | Create `Dockerfile`, app files, and `.dockerignore` | Which sources will the builder receive? |
| Build | `docker build -t first-web:1.0 .` | Was the image created successfully? |
| Inspect image | `docker image ls`, `docker image inspect` | Is the image in Docker Engine and what config does it carry? |
| Run | `docker run -d --name ... -p ... IMAGE` | Was the container created and is its process running? |
| Verify results | `docker ps`, `docker logs`, `curl`, `docker exec` | Is the application actually serving requests? |
| Update | Edit source → rebuild → create new container | Why hasn't the running version changed yet? |
| Clean up | `docker stop`, `docker rm`, `docker image rm` | Reclaim only lab resources without deleting unrelated items? |

> Core point: **Build creates an image; run creates and starts a container.** Success in those two steps still must be confirmed via logs and a real request to the application.

## 2. Preparing Docker Engine and choosing the right environment

This lab uses a Docker Engine running **Linux containers**. That can be Docker Engine on Linux or Docker Desktop using its Linux backend. You need the Docker CLI, permission to access the daemon, connectivity to pull the base image the first time, and a free host port `18080`.

Check first:

~~~bash
docker version
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
~~~

- `docker version` shows both client and server sections when connected to the daemon. Seeing only the client version does not prove the Engine is running.
- `docker context show` displays the active context name; run `docker context ls` to see available contexts.
- `docker info` actively queries the daemon and confirms `OSType=linux` for this lab.

**Docker context warning:** If your CLI points to a remote staging/production daemon, `docker build` and `docker run` act on that Engine. Use a **local Engine or authorized lab environment**, never run practice labs on production. With Buildx, the selected builder can even differ from the default endpoint; `docker buildx ls` helps when multiple builders exist.

### Reading preflight errors

| Symptom | Check first |
| --- | --- |
| `docker: command not found` | Install Docker CLI and check `PATH`. |
| `Cannot connect to the Docker daemon` | Is the daemon/Desktop running, and are context/`DOCKER_HOST` right? |
| `permission denied ... docker.sock` | Does your account have permission to access the Docker socket? |
| `OSType=windows` | Switch to the Linux containers backend or use a Linux host. |
| Base image pull fails on TLS/proxy/DNS | Check networking and registry access configuration on the builder/Engine. |

On Linux, Docker daemon access can grant broad host administration privileges. Never blindly set socket permissions to `777` to bypass errors. On Docker Desktop, check the running backend; on remote Engines, check permissions and network paths to the daemon.

## 3. Creating a minimal project with one web page

To focus on the Dockerfile and build lifecycle, we use **Python's built-in HTTP server**. No web frameworks, package managers, or complex source code are needed.

Create a new directory structured as:

~~~text
first-docker-build/
├── Dockerfile
├── index.html
└── .dockerignore
~~~

The directory name is illustrative. The three blocks below must be saved as **three separate files** inside that same directory. On Linux/macOS, use an editor or `mkdir -p first-docker-build`; on Windows, create the folder/files in VS Code or File Explorer.

### 3.1. File `index.html`

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>First Docker build</title>
</head>
<body>
  <h1>Docker build succeeded - V1</h1>
  <p>This page is packaged inside a Docker image.</p>
</body>
</html>
~~~

This file provides content served by the HTTP server; at build time, `COPY` puts its bytes into the image. The filename `index.html` must match exactly, especially on case-sensitive filesystems.

### 3.2. File `Dockerfile`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /site
COPY index.html ./index.html

USER 10001:10001
EXPOSE 8080

CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/site"]
~~~

This Dockerfile suffices to build and run the lab on a Python Alpine image containing `python`. `python:3.12-alpine` is a **reference tag**, not an immutable pinned digest; production needs base image lifecycle and patch management.

Line-by-line explanation:

| Instruction | Role in example | Key points |
| --- | --- | --- |
| `# syntax=docker/dockerfile:1` | Selects stable Dockerfile frontend syntax supported by BuildKit. | Not a shell directive; requires backend support. |
| `FROM python:3.12-alpine` | Selects base image with Python on Alpine Linux. | Builder may pull base image; tag can move over time. |
| `WORKDIR /site` | Sets working directory for later instructions and runtime default. | Relative destinations in `COPY` resolve from here. |
| `COPY index.html ./index.html` | Copies file from build context into `/site/index.html`. | File must be inside context and not ignored. |
| `USER 10001:10001` | Runs default command under non-root UID/GID. | Reduces process privileges; served files must be readable. |
| `EXPOSE 8080` | Records metadata that app expects to listen on TCP 8080. | **Does not publish port to host.** |
| `CMD ["python", ...]` | Default command when container runs without overrides. | JSON/exec form avoids an unnecessary shell wrapper. |

Python `http.server` is used **strictly for learning and testing**, not as a hardened production web server. Port 8080 avoids requiring privileged port-binding capabilities when running non-root.

### 3.3. File `.dockerignore`

~~~dockerignore
.git
.env
.env.*
*.log
__pycache__/
.venv/
node_modules/
~~~

`.dockerignore` keeps unneeded files out of the build context. For this lab, only `index.html` and `Dockerfile` are needed; exclude credentials, dev environments, logs, or dependency folders from images.

**Do not treat `.dockerignore` as a secrets management system.** Even when files are ignored, you still must protect secrets across CI, build flags, repositories, and runtime. Ignoring a file needed by `COPY` will make the build fail.

## 4. Understanding `docker build` and the trailing dot

Change into the project directory containing `Dockerfile` and `index.html`:

~~~bash
cd first-docker-build
docker build -t first-web:1.0 .
~~~

General syntax:

~~~text
docker build [OPTIONS] PATH | URL | -
~~~

In the lab command:

- `docker build`: requests creating an image from a Dockerfile.
- `-t first-web:1.0`: assigns a local **repository/tag** to the output. This names it locally and does not push to a registry.
- `.`: **sets the build context to the current directory**, where the Dockerfile and application file reside.

By default, the builder reads `Dockerfile` from the context unless you specify one with `-f`/`--file`.

~~~bash
# Still uses current directory as context, while naming Dockerfile explicitly
docker build --file Dockerfile --tag first-web:1.0 .
~~~

**Common confusion:** `-f path/to/Dockerfile` selects only the build instructions file; it **does not change the build context**. With `docker build -f docker/Dockerfile .`, `COPY index.html ...` still searches in context `.`, not automatically in `docker/`.

### What does the Docker CLI send to the builder?

Docker builds from a **build context** containing files the builder is permitted to access. With modern BuildKit, transfer can be optimized to files actually needed, yet the source boundary remains the chosen context plus any explicitly declared named/remote contexts.

Here, `COPY index.html ./index.html` reads `first-docker-build/index.html`. You cannot arbitrarily `COPY ../secrets.txt` outside the context boundary. If a file resides elsewhere, redesign the context or use a named build context rather than opening your entire home directory.

## 5. Reading output and distinguishing a successful build from a successful run

With BuildKit enabled, output looks roughly like:

~~~text
[+] Building ...
 => [internal] load build definition from Dockerfile
 => [internal] load metadata for docker.io/library/python:3.12-alpine
 => [internal] load .dockerignore
 => [internal] load build context
 => [1/2] FROM docker.io/library/python:3.12-alpine
 => [2/2] COPY index.html ./index.html
 => exporting to image
 => => naming to docker.io/library/first-web:1.0
~~~

This is an **abbreviated illustration**, not fixed output; builder version, backend, and cache state alter steps/labels. Instructions such as `WORKDIR`, `USER`, `EXPOSE`, and `CMD` update metadata or snapshots rather than each necessarily emitting a separate filesystem layer.

For more verbose logs:

~~~bash
docker build --progress=plain -t first-web:1.0 .
~~~

When the build succeeds:

1. The builder creates an image with contents and default config.
2. Docker stores/tags the image per your active image store/builder.
3. **No container starts automatically just because the build succeeded.**
4. You cannot conclude the HTTP server works, ports are open, or the page content is right until you run and test it.

Seeing `CACHED` means the builder reused previously computed step results via caching. It does not mean wrong sources were ignored; still, when verifying source edits, check files in context and contents of the built image.

### `--pull` vs. `--no-cache`

~~~bash
# Ask builder to check for an updated base image matching the tag
docker build --pull -t first-web:1.0 .

# Ask builder not to reuse cached build steps
docker build --no-cache -t first-web:1.0 .
~~~

`--pull` tries to pull a newer base image matching the reference; `--no-cache` disables step caching during the build. **`--no-cache` does not mean refreshing the base image** unless you also pull. Avoid passing both flags blindly on every build, as they slow builds and increase registry traffic.

## 6. Inspecting the newly built image before running

Before `docker run`, confirm the image exists in Docker Engine:

~~~bash
docker image ls first-web
docker image inspect first-web:1.0
~~~

Extract key fields with Go templates:

~~~bash
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' first-web:1.0
docker image inspect --format 'User={{.Config.User}} Workdir={{.Config.WorkingDir}}' first-web:1.0
docker image inspect --format 'Cmd={{json .Config.Cmd}} ExposedPorts={{json .Config.ExposedPorts}}' first-web:1.0
docker image inspect --format 'Layers={{json .RootFS.Layers}}' first-web:1.0
~~~

Fields to verify:

| Field | Expected from Dockerfile | Notes |
| --- | --- | --- |
| `Config.User` | `10001:10001` | Default identity; overridable at runtime. |
| `Config.WorkingDir` | `/site` | Working directory, not a host mount. |
| `Config.Cmd` | `python -m http.server ...` command | Default config; does not prove process started. |
| `Config.ExposedPorts` | Contains `8080/tcp` | Metadata only, **not a host port mapping**. |
| `Os` / `Architecture` | Matches selected image variant | If different from host, check platform compatibility. |
| `Id` / `RootFS.Layers` | Image ID and layer DiffID list | Image ID differs from container ID and registry manifest digest. |

`docker image inspect` examines the **image**, whereas `docker container inspect` examines the **configuration and state of an existing container**. Never confuse `Config.ExposedPorts` with `HostConfig.PortBindings` on a container.

## 7. Running a container from the image with `docker run`

On a **local Docker Engine dedicated to the lab**, run:

~~~bash
docker run -d \
  --name first-web-c1 \
  --publish 127.0.0.1:18080:8080 \
  --restart no \
  first-web:1.0
~~~

In PowerShell, to avoid line-continuation syntax, run the single-line equivalent:

~~~powershell
docker run -d --name first-web-c1 --publish 127.0.0.1:18080:8080 --restart no first-web:1.0
~~~

Explanation:

- `-d`: runs in detached mode; CLI prints the container ID.
- `--name first-web-c1`: assigns a recognizable name rather than an auto-generated one.
- `--publish 127.0.0.1:18080:8080`: maps **host loopback 18080** to **container TCP 8080**.
- `--restart no`: disables auto-restarts on exit so failures are easy to observe; also the default if omitted.
- `first-web:1.0`: the image used to **create the new container**.

Because we bound host port `18080`, anyone on the machine running the local Docker Engine can visit `http://127.0.0.1:18080` if networking and forwarding work. Binding `127.0.0.1` avoids exposing it across all interfaces unintentionally; it **does not replace firewalls, access control, or hardening**. Some older Docker configurations behave differently for port publishing, so production always needs verification.

### Why must Python bind `0.0.0.0` inside the container?

In the Dockerfile, the server runs:

~~~text
python -m http.server 8080 --bind 0.0.0.0 --directory /site
~~~

Here `0.0.0.0` is the **listening address inside the container's network namespace**. If the server binds only `127.0.0.1` **inside the container**, requests arriving through Docker port publishing on the container's network interface usually cannot reach the service. Host `127.0.0.1:18080` and the container's internal listening address are **two separate layers**.

> `EXPOSE 8080` only documents the intended port. **`--publish ...` on `docker run` creates the host port mapping.** A web server must actually listen inside the container for that mapping to work.

## 8. Checking status, logs, and HTTP responses

Never assume a container is healthy simply because `docker run -d` printed an ID. Even if the process crashes immediately, `run` can still create the container and return an ID.

### 8.1. Status and port mapping

~~~bash
docker ps --filter name=first-web-c1
docker ps -a --filter name=first-web-c1
docker port first-web-c1
~~~

Expected `docker ps` output shows `Up ...` and `127.0.0.1:18080->8080/tcp`. If missing from `docker ps` yet visible in `docker ps -a`, inspect `STATUS` or `State` to see why it exited.

### 8.2. Testing with an actual HTTP request

On Linux/macOS or WSL with `curl`:

~~~bash
curl -i http://127.0.0.1:18080/
~~~

On Windows PowerShell, to avoid the `curl` alias in some PowerShell versions:

~~~powershell
curl.exe -i http://127.0.0.1:18080/
~~~

A valid response includes:

~~~text
HTTP/1.0 200 OK
Content-type: text/html

<!doctype html>
...
<h1>Docker build succeeded - V1</h1>
...
~~~

This is illustrative output; exact headers depend on Python version, OS, and client. **Checking the HTTP status and V1 body** proves the app serves the exact file packaged into the image.

### 8.3. Reading application logs

~~~bash
docker logs --tail 20 first-web-c1
docker logs --timestamps --tail 20 first-web-c1
~~~

`python -m http.server` writes request logs to stderr, which Docker captures alongside stdout via the logging driver. After running `curl`, logs show the request to `/` and status 200.

If an app writes logs only to internal files rather than stdout/stderr, `docker logs` may stay empty. Inspect the logging driver and app log routing rather than assuming "the container did nothing."

### 8.4. Inspecting PID, UID, and live files inside the container

~~~bash
docker top first-web-c1
docker exec first-web-c1 id
docker exec first-web-c1 cat /site/index.html
docker exec first-web-c1 sh -c 'pwd; ls -l /site'
~~~

- `docker top` lists running HTTP server processes.
- `id` confirms runtime UID/GID is `10001:10001`.
- `cat /site/index.html` confirms the file is in the **image/container filesystem**, rather than mounted from the host.
- `pwd`/`ls` checks working directory and read permissions.

`docker exec` requires a running container containing the requested tools. On distroless images without a shell or `cat`, observe via approved external tooling; never install debugging tools into production images just for lab checks.

## 9. Inspecting runtime config with `docker container inspect`

This bridges the Dockerfile to the **actual created container**:

~~~bash
docker container inspect first-web-c1
~~~

Filter key fields:

~~~bash
docker container inspect --format 'Name={{.Name}} Status={{.State.Status}} Running={{.State.Running}} Exit={{.State.ExitCode}}' first-web-c1
docker container inspect --format 'ImageID={{.Image}} ConfigImage={{.Config.Image}}' first-web-c1
docker container inspect --format 'User={{.Config.User}} Cmd={{json .Config.Cmd}}' first-web-c1
docker container inspect --format 'Ports={{json .HostConfig.PortBindings}}' first-web-c1
docker container inspect --format 'Started={{.State.StartedAt}} PID={{.State.Pid}}' first-web-c1
~~~

| Field | What to understand |
| --- | --- |
| `State.Status` / `State.Running` | Whether the container is currently running or exited. |
| `State.ExitCode` | Exit code once stopped; while running, does not predict future failures. |
| `Image` | Exact image ID used to create the container. |
| `Config.Image` | Image reference name at creation; may still name a tag later overwritten by a rebuild. |
| `Config.User` | Configured runtime user. |
| `HostConfig.PortBindings` | Container port bindings, distinct from image `EXPOSE` metadata. |
| `State.Pid` | PID seen by the Linux daemon/host or Docker Engine VM. |

`State.Running=true` only means the main process is alive. It **does not prove the HTTP endpoint is healthy**. An app can be deadlocked, listening on the wrong port, or returning HTTP 500s while the container stays running. Always test both **HTTP requests** and app logs.

### Which check proves real health?

For this lab, `curl -i` verifying V1 content is a direct test. For real services, implement proper health/readiness endpoints, metrics, monitoring, and dependency checks. Dockerfile `HEALTHCHECK` is separate from `EXPOSE`; it does not appear automatically just because an app listens on a port.

## 10. Editing index.html, rebuilding, and understanding image immutability

**Key experiment:** Editing a source file on the host **does not alter bytes already copied into an image**. Rebuilding the same tag also does not replace the filesystem or process of an old container.

### Step 1 — Keep the old container running

Before editing, confirm:

~~~bash
docker image inspect --format '{{.Id}}' first-web:1.0
docker container inspect --format '{{.Image}}' first-web-c1
~~~

Both values match right after creation: container `first-web-c1` was created from the image ID currently tagged `first-web:1.0`.

### Step 2 — Update index.html to V2

In `index.html` inside the build context, update the heading:

~~~html
<h1>Docker build succeeded - V2</h1>
~~~

Change only that line in your HTML file without altering other structure. After saving, this command **still returns V1** because the old container serves the file copied into the old image:

~~~bash
curl -i http://127.0.0.1:18080/
~~~

### Step 3 — Rebuild the same tag

~~~bash
docker build -t first-web:1.0 .
docker image inspect --format '{{.Id}}' first-web:1.0
docker container inspect --format '{{.Image}}' first-web-c1
~~~

When `index.html` changed and the builder used it, the new image gets a **different image ID**. Tag `first-web:1.0` now points to the newly built image, while **container `first-web-c1` still references the old image ID**.

Never reuse a fixed tag like `1.0` carelessly across changing builds in production: use clear versioned release tags, track digests, and preserve rollback capability. Reusing the same tag here is purely for the experiment.

### Step 4 — Start a second container from the new image

~~~bash
docker run -d \
  --name first-web-c2 \
  --publish 127.0.0.1:18081:8080 \
  --restart no \
  first-web:1.0
~~~

Inspect both:

~~~bash
docker ps --filter name=first-web-c
curl -i http://127.0.0.1:18080/
curl -i http://127.0.0.1:18081/
docker container inspect --format 'c1 image={{.Image}}' first-web-c1
docker container inspect --format 'c2 image={{.Image}}' first-web-c2
~~~

On Windows PowerShell, use `curl.exe` instead of `curl` if needed. Expected observations:

| Container | Host port | Content | Image ID |
| --- | --- | --- | --- |
| `first-web-c1` | 18080 | V1 | ID from first build |
| `first-web-c2` | 18081 | V2 | ID from second build |

This clearly demonstrates image/container immutability per creation. **Old containers are never auto-upgraded merely because a tag is reassigned.** Replacing a real service container requires draining traffic, creating the new container, shifting traffic, and keeping rollback ready.

## 11. Cleaning up lab resources accurately

Once finished verifying both versions:

~~~bash
# Stop both lab containers
docker stop first-web-c1 first-web-c2

# Remove containers once stopped
docker rm first-web-c1 first-web-c2

# Remove lab image tag (does not necessarily remove all shared layers)
docker image rm first-web:1.0
~~~

If you skipped creating `first-web-c2`, target only containers you **actually created**. Check first:

~~~bash
docker ps -a --filter name=first-web-
docker image ls first-web
~~~

Un-tagged old image IDs may remain in the Engine if referenced or cached. **No `docker system prune -a` is needed here**: its scope is broad and can wipe unreferenced images needed by other workloads or builds.

The `first-docker-build/` directory on your machine is **not deleted** by those Docker commands; keep it for practice or delete it manually when done. Removing images does not delete the Dockerfile or HTML file in the build context.

## 12. Container lifecycle and relation to build results

Related commands serve different purposes:

| Command | Primary outcome | Key notes |
| --- | --- | --- |
| `docker build -t NAME .` | Builds a new image or uses cache; tags result. | Does not run a container. |
| `docker create NAME` | Creates a stopped container. | Has container ID, no running app process yet. |
| `docker run NAME` | Creates and starts a new container from an image. | May conflict with existing container names/ports. |
| `docker start CONTAINER` | Starts a **previously created** container again. | Does not pull in a rebuilt image tag. |
| `docker stop CONTAINER` | Asks main process to stop gracefully, then force-kills after timeout. | Grace period depends on config. |
| `docker restart CONTAINER` | Stops then starts the **exact same container**. | Does not recreate container from a rebuilt image. |
| `docker rm CONTAINER` | Deletes the container. | Loses writable-layer data not stored in volumes. |
| `docker image rm IMAGE` | Untags/deletes image when unreferenced. | Does not automatically delete running containers from it. |

**Common mistake:** Rebuilding `first-web:1.0` and running `docker restart first-web-c1` **does not upgrade** `first-web-c1` to the new image. Containers remain pinned to their creation-time image ID; restarting reuses that container's filesystem and configuration.

## 13. Build context, cache, and optimizing your first build

Even tiny apps can build slowly if the context is huge or Dockerfile instructions are poorly ordered.

### 13.1. Why keep the build context clean?

~~~text
project/
├── Dockerfile
├── index.html
├── .dockerignore
├── .git/           # should ignore
├── .env            # never put in image
└── node_modules/   # unneeded for lab
~~~

If `docker build -t first-web:1.0 .` runs from an **unintended parent directory**, the builder receives an overly broad context and `COPY index.html` fails to match the expected file. Always check the **trailing path of the build command**, not only the Dockerfile.

### 13.2. Caching works on relevant inputs

On the first build, the builder pulls the base image and runs instructions. On subsequent builds, if the base image, Dockerfile, sources, and inputs checked by BuildKit haven't changed, steps hit cache.

Editing `index.html` from V1 to V2 invalidates `COPY` so new bytes are packaged; unaffected earlier steps reuse cache. That is why multi-dependency Dockerfiles copy **manifests/lockfiles** first, install dependencies, and copy source code last rather than running `COPY . .` upfront.

### 13.3. Inspecting image history and size

~~~bash
docker image ls first-web
docker image history first-web:1.0
docker system df
~~~

Additional notes:

- `docker image history` displays build/metadata history and relative sizes.
- `docker system df` reports usage across images, containers, volumes, and build cache.
- Layers can be shared across images; never add up every image's `SIZE` line to estimate total disk consumption.

**Smaller is not automatically safer.** Prioritize trusted base images, pin versions/digests per policy, keep secrets out, and install only needed dependencies.

## 14. Using Compose for the same lab

Docker Compose lets you declare build and runtime settings for a service in one file. Using the same `Dockerfile` and `index.html` in the project directory, create `compose.yaml`:

~~~yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: first-web:1.0
    ports:
      - "127.0.0.1:18080:8080"
    restart: "no"
~~~

Run when **no old lab container is occupying port 18080**:

~~~bash
docker compose -f compose.yaml config
docker compose -f compose.yaml up -d --build
docker compose -f compose.yaml ps
docker compose -f compose.yaml logs --tail 20 web
~~~

Verify HTTP via `curl` as before. When finished:

~~~bash
docker compose -f compose.yaml down
~~~

Equivalences:

- `build.context: .` matches the trailing context in `docker build ... .`.
- `docker compose up -d --build` builds the image and creates/starts the service.
- `ports` corresponds to `docker run -p`.
- `docker compose down` stops/deletes resources managed by the Compose project; it is **not `docker image rm`**.

Compose does not erase image/container fundamentals: even with one Dockerfile, building and running remain two distinct logical phases.

## 15. Symptom-based troubleshooting

| Symptom | Common cause | Verification and fix |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Docker Engine/Desktop stopped, wrong context, or missing socket permissions. | Check `docker version`, `docker context show`, `docker info`; fix daemon connection/permissions per policy. |
| `failed to read dockerfile` or `Dockerfile: no such file` | Running build in wrong directory or wrong `-f` path. | Check cwd, filename, `--file` path, and context. |
| `COPY ... not found` or `failed to calculate checksum` | File outside build context, wrong casing, or excluded by `.dockerignore`. | Inspect directory tree and trailing context argument in `docker build`. |
| Pulling `python:3.12-alpine` fails | Registry, network, proxy, DNS, TLS, rate limits, or auth. | Read pull error; fix connectivity and registry auth without disabling TLS recklessly. |
| `exec format error` | Image/binary mismatches OS/architecture or bad executable format. | Check `docker image inspect`, host platform, and build config. |
| `bind: address already in use` | Host port 18080 already held by another program/container. | Check `docker ps` and host port tools; pick another host port or free the right process. |
| Container created then exits immediately | Bad CMD, missing file, missing dependency, or permission error. | Check `docker ps -a`, `docker logs`, `docker inspect .State.ExitCode`. |
| `docker exec` says cannot exec container | Container stopped or lacks requested executable. | Check `docker ps -a`; inspect `docker logs` or debug via an appropriate image. |
| `curl localhost:18080` fails on laptop despite running container | CLI uses remote context so port sits on remote host; or app/mapping mismatch. | Check `docker context show`, `docker port`, server bind address, firewall, and routing. |
| Container running yet HTTP returns errors | App not ready, wrong content, wrong bind address, or runtime bug. | Check `docker logs`, `docker exec`, test request from host/container per policy. |
| Edited `index.html` yet page still shows V1 | Container uses old image; rebuilding hasn't recreated container. | Compare container `.Image` with image `.Id`; recreate per workflow. |
| `docker run --name ...` says name already in use | Old stopped container still exists. | Run `docker ps -a`, pick a new name or stop/remove the old container. |
| `docker image rm` says image is in use | Container or another tag/image still references it. | Find referencing container; never add `-f` before knowing the impact. |
| Very slow build or oversized image | Huge context, heavy base image, poor cache order, or junk files. | Tune `.dockerignore`, check `docker image history` and `docker system df`; optimize Dockerfile. |

### 6-step diagnostic workflow

1. **Right environment?** Check `docker context show` and `docker info`. If using remote builders, check the selected builder.
2. **Right build context?** Check the trailing `docker build` path, Dockerfile, and `.dockerignore`.
3. **Does the image exist?** `docker image ls` and `docker image inspect`.
4. **What state is the container in?** `docker ps -a` and `docker container inspect`.
5. **Is the app serving properly?** `docker logs`, `docker port`, HTTP request, and content verification.
6. **Is the right version deployed?** Compare the new tag's image ID against the running container's image ID and decide on recreate/rollback.

Never start troubleshooting with `docker rm -f` or `docker system prune -a` before saving logs and confirming which container failed. A small debugging misstep can cause data loss if a container holds state in its writable layer or an attached volume.

## 16. Reproducibility and security for your first build

Even though this lab only serves static HTML, build these habits from day one:

| Area | Controlled practice |
| --- | --- |
| **Base image** | Pick trusted sources, use explicit tags and pin digests for reproducibility; apply security patches regularly. |
| **Secrets** | Never `COPY` tokens, private keys, `.env` with secrets, or place tokens in `ARG`/`ENV` even if deleted in a later layer. |
| **Runtime privileges** | Run non-root when feasible; verify read/write permissions and never default to `--privileged`. |
| **Build context** | Keep context narrow, maintain `.dockerignore`, never send your whole home directory to the builder. |
| **Network exposure** | Understand `EXPOSE` is metadata and `-p` publishes; expose only needed host interfaces and ports. |
| **Verification** | Build succeeds → inspect image → run → verify endpoints/logs → only then mark ready for further rollout. |
| **Release** | Use structured version tags, track image digests, SBOMs, vulnerability scans, and provenance/signatures per org policy. |
| **Recovery** | Retain ability to roll back to a prior image ID/digest rather than relying on mutable tags. |

When a build genuinely needs secrets for a package manager, use **BuildKit secret mounts** instead of putting secrets in the Dockerfile. This lab needs no secrets and no Docker socket mount inside the container.

## 17. Self-check questions

**Question 1.** Does `docker build -t first-web:1.0 .` start an HTTP server?

*Hint:* No. Building creates an image; you must use `docker run` or an equivalent deployment tool to create/start a container.

**Question 2.** In the build command, what does the trailing `.` represent?

*Hint:* The current directory as the build context, from which the builder reads non-ignored files within context boundaries.

**Question 3.** A Dockerfile declares `EXPOSE 8080`. After building, is the app automatically reachable at `http://localhost:8080` on the host?

*Hint:* No. EXPOSE only sets metadata; at container creation you must publish ports for host access, and the app must listen on the right address.

**Question 4.** Why does the Dockerfile use `USER 10001:10001` and port 8080?

*Hint:* To practice running processes as non-root. Port 8080 avoids privileged port requirements; you still verify permissions and other runtime protections.

**Question 5.** `docker image inspect` shows the image has the right `CMD`, yet `docker ps` shows no container. What does that mean?

*Hint:* An image is only a package; either no container was created yet or it exited. Check `docker ps -a` and logs for details.

**Question 6.** You update `index.html` to V2 and run `docker build -t first-web:1.0 .`. Why does `first-web-c1` still serve V1?

*Hint:* The existing container remains attached to the image ID used when it was created. Reassigning a tag never updates an existing container's filesystem; create a new container.

**Question 7.** Does `docker restart first-web-c1` after rebuilding upgrade its image?

*Hint:* No. Restart reuses the existing container. To change images, recreate the container via an appropriate workflow.

**Question 8.** Host port `18080` is already occupied; where should you change the port if the containerized app still listens on 8080?

*Hint:* Pick another host port, e.g., `127.0.0.1:18082:8080`, without needing to change the app's internal container port unless required.

**Question 9.** Your Docker CLI is using a remote context `staging` and you run `docker run -p 18080:8080 ...`. Why might browsing `127.0.0.1:18080` on your laptop fail to show the page?

*Hint:* Published ports open on the host running the `staging` Docker Engine; a context does not automatically tunnel application ports back to your laptop.

**Question 10.** Why check both `docker logs` and an HTTP request instead of relying solely on status `Up`?

*Hint:* `Up` only proves the main process is alive, not that the service is ready or serving valid responses.

## 18. Summary and next steps

The minimal workflow to remember is: **prepare Dockerfile and context → `docker build -t` → `docker image inspect` → `docker run -d -p` → `docker ps`/`logs`/`exec`/`inspect` → verify HTTP → scoped cleanup**. Each command answers a distinct question: was the image built right, is the container running, what is its runtime config, and can users actually reach the app?

The single most important takeaway of this lab is that **an image is not a container**. Editing source code, rebuilding, or moving tags never updates already-created containers automatically. In real Docker/Compose deployments, use controlled release/recreate workflows and verify behavior after every change. Mastering this first step builds the foundation for BuildKit, multi-stage builds, network/volume management, image optimization, and secure supply chain operations.

## Official References

- [Docker Docs — docker image build](https://docs.docker.com/reference/cli/docker/image/build/): build syntax, context, and flags.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `WORKDIR`, `COPY`, `USER`, `EXPOSE`, and `CMD`.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): context types and `.dockerignore`.
- [Docker Docs — Docker build overview](https://docs.docker.com/build/concepts/overview/): role of the builder and BuildKit.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): creating containers, detached mode, port publishing.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): runtime state, image ID, and runtime configuration.
- [Docker Docs — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/) and [docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/): inspecting running applications.
- [Docker Docs — Compose file build specification](https://docs.docker.com/reference/compose-file/build/): build context and Dockerfile in Compose.
