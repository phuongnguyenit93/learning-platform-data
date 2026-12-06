# Inspecting Minimal Containers Without a Shell or Diagnostic Tools

Many production images are built using `FROM scratch`, *distroless* base images, or minimal distributions. They may contain only the application binary and essential data, **without `/bin/sh`, `bash`, `ps`, `curl`, `netstat`, or a package manager**. Consequently, the familiar `docker exec -it app sh` fails even while the application runs normally.

To inspect such containers, distinguish two approaches: **observing from the outside through Docker Engine** versus **running tools inside the container's filesystem/namespaces**. `docker inspect`, `docker logs`, `docker top`, `docker stats`, and `docker events` operate through the Docker API and do not require a shell inside the application image. When you genuinely need network or process utilities, you can run a **separate diagnostic container** with tightly controlled privileges and sharing scope.

This lesson belongs to the **Inspection and Logs** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It is an essential skill for operating Docker Engine, images, and containers, diagnosing network/volume issues, controlling resources, securing images and supply chains, and troubleshooting Dockerfile, BuildKit, and Compose deployments.

## 1. Why Do Minimal Images Lack a Shell?

A container image does not need a full Linux distribution. It only needs the files and metadata required by the runtime to start the target process, along with the application's actual dependencies.

| Image Type | Typical Contents | Shell / Tool Availability |
| --- | --- | --- |
| General-purpose base image, e.g., Ubuntu/Debian | Shell, system libraries, and common utilities | Usually includes a shell; not guaranteed to have every diagnostic tool |
| Alpine | Minimal environment with BusyBox and compatible libraries | Usually includes `/bin/sh`, though many advanced utilities are absent |
| Distroless | Language runtime and libraries required by the app, stripped of extras | Many production variants omit shells and package managers |
| `scratch` | Empty base layer; contains only what the Dockerfile explicitly copies in | No shell, system utilities, or CA certificates unless added |
| Custom stripped image | Curated application artifacts | Depends on image contents; never guess solely from name/tag |

Common goals for minimal images include shrinking artifact size, reducing components that may introduce vulnerabilities, limiting built-in tools, and keeping dependencies explicit. However:

- **Fewer files do not equal absolute security**: kernel, runtime, container privileges, mounts, networking, and application code still require controls.
- **Omitting a shell does not stop someone who controls the Docker daemon**: administrators with daemon access can use powerful APIs and runtime configurations.
- **Having no `sh` does not mean having no process**: the container runs the executable declared via `ENTRYPOINT` or `CMD`.
- **Images may not be purely "static"**: an application can still depend on shared libraries, dynamic linkers, CA certificates, timezone data, or config files even without a shell. Missing dependencies can prevent startup.

The key lesson is that **image minimalism changes how you observe**, rather than eliminating your ability to diagnose.

## 2. Diagnostic Model: Control Plane vs. Inside the Container

```mermaid
flowchart LR
    O["Operator"] --> CLI["Docker CLI"]
    CLI --> API["Docker Engine API"]
    API --> I["inspect / ps / top / stats / events"]
    API --> LOG["Logging driver → docker logs"]
    API --> R["Application container<br/>minimal image, no shell"]
    O -->|when needed and authorized| T["Separate utility container"]
    T -->|"intentionally shares<br/>network namespace"| R
```

Most initial investigative questions can be answered **without `exec`**.

| What You Need to Know | Preferred Tool | Requires Shell in App Image? |
| --- | --- | --- |
| Does the container exist; is it running or stopped? | `docker ps -a`, `docker inspect` | No |
| Startup command, user, env, restart policy? | `docker container inspect` | No |
| What did the app print to stdout/stderr? | `docker logs` | No |
| What exit code did PID 1 return; was it OOM? | `docker inspect .State` | No |
| Current CPU/RAM usage? | `docker stats` | No |
| Container processes viewed from host? | `docker top` | No |
| Which networks and published ports are attached? | `docker inspect`, `docker port` | No |
| Which volumes or bind mounts exist? | `docker inspect .Mounts`, `docker volume inspect` | No |
| Lifecycle history (create/start/die/restart)? | `docker events` (within retained buffer) | No |
| Probe HTTP from the same network namespace? | Utility container using `--network container:<name>` | No, though requires a separate utility image |
| Read a file from the container filesystem? | `docker cp` if the path exists | No |
| Inspect libraries, processes, or sockets inside namespaces? | Suitable diagnostic tools or authorized debug session | May require extra permissions/namespaces |

All of these commands require **Docker API access**, which can grant broad administrative power on hosts running a rootful Docker Engine. Never expose `docker.sock` to regular applications merely for reading logs or diagnostics.

## 3. Lab: Building and Running a Truly Shell-Less Container

This lab uses **Go and a multi-stage Dockerfile**. The build stage holds the compiler; the runtime stage uses `scratch` containing only a Go binary built without C library dependencies. The container serves HTTP on port `8080` and writes startup logs to stdout/stderr.

Prerequisites: Docker Engine running, Docker CLI permissions, registry access to pull base images if not cached, and free port `18080` on the host. In Docker Desktop, select **Linux containers**.

### 3.1. Write the Go Program

Create directory `shellless-demo/` with two files:

```text
shellless-demo/
├── Dockerfile
└── main.go
```

Contents of `main.go`:

```go
package main

import (
    "log"
    "net/http"
)

func main() {
    mux := http.NewServeMux()

    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("ok\n"))
    })

    mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        _, _ = w.Write([]byte("hello from scratch\n"))
    })

    log.Println("listening on :8080")
    log.Fatal(http.ListenAndServe(":8080", mux))
}
```

The application never invokes shell commands; it starts an HTTP server and logs via the `log` package. `/healthz` provides an HTTP endpoint verifiable from outside the container.

### 3.2. Create the Multi-Stage Dockerfile

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY main.go .
RUN CGO_ENABLED=0 GOOS=linux go build \
    -trimpath -ldflags="-s -w" -o /out/server main.go

FROM scratch
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

In this Dockerfile:

- The `build` stage provides the Go toolchain and compilation environment.
- `CGO_ENABLED=0` compiles a Go binary without C-runtime dependencies for standard-library code like this example.
- The final stage starts `FROM scratch`, so it **inherits no `/bin/sh`, `ps`, `curl`, or package manager** from the build stage.
- `USER 65532:65532` sets a non-root UID/GID for the process. No entry in `/etc/passwd` is needed unless the program explicitly looks up usernames.
- `EXPOSE 8080` is descriptive metadata; publishing ports on the host still requires `-p`.
- Exec-form `ENTRYPOINT` launches the binary directly without needing a shell to parse commands.

This is a simple HTTP service. Real services needing HTTPS, complex DNS, timezones, or native libraries must package the corresponding certificates, data, or libraries. Never assume `scratch` works for every program simply by changing `FROM`.

### 3.3. Build and Run

Inside the directory holding both files:

```bash
docker build -t shellless-demo:1.0 .

docker run -d \
  --name shellless-demo \
  --restart=no \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  -p 127.0.0.1:18080:8080 \
  shellless-demo:1.0
```

`--read-only`, `--cap-drop=ALL`, and `--security-opt=no-new-privileges` illustrate privilege reduction for apps that need no filesystem writes. In real deployments, verify filesystem write needs and required privileges first; these flags do not guarantee every workload runs unchanged.

Test HTTP from the host:

```bash
curl -fsS http://127.0.0.1:18080/healthz
# Expected: ok

curl -fsS http://127.0.0.1:18080/
# Expected: hello from scratch
```

If Docker daemon runs on a **remote host**, published ports bind on the **daemon host**, not necessarily the local Docker CLI machine. Verify your Docker context and target address before hitting `localhost`.

### 3.4. Try `exec` for a Shell and Observe the Expected Error

```bash
docker exec -it shellless-demo sh
```

On the `scratch` image you just built, Docker typically fails with:

```text
exec: "sh": executable file not found in $PATH
```

Or with an explicit path:

```bash
docker exec shellless-demo /bin/sh
```

This can fail with "no such file or directory." **That error belongs to trying to launch `sh` inside the container**—it does not mean the HTTP server died. Verify:

```bash
docker ps --filter "name=shellless-demo"
docker logs --tail 20 shellless-demo
curl -fsS http://127.0.0.1:18080/healthz
```

If `docker exec` instead reports `container is not running`, the situation is different: the container stopped, so inspect `docker ps -a`, `.State.ExitCode`, and logs.

**Additional note:** "no such file or directory" when launching an executable that *does exist* can indicate a missing dynamic loader/shared library, wrong CPU architecture, or a missing interpreter in a `#!` shebang. Never assume every such message simply means "no shell."

## 4. Checking State, Processes, and Resources Without `exec`

### 4.1. Reading Configuration and State via `inspect`

```bash
docker container inspect -f \
  'Name={{.Name}} Status={{.State.Status}} Running={{.State.Running}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}' \
  shellless-demo

docker container inspect -f \
  'Image={{.Config.Image}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} User={{.Config.User}}' \
  shellless-demo

docker container inspect -f \
  'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} Privileged={{.HostConfig.Privileged}}' \
  shellless-demo
```

`.State.Status` distinguishes `running`, `exited`, or `restarting`. `.State.ExitCode` should be interpreted only after the main process has exited; `0` while running **does not prove a job succeeded**. `.State.OOMKilled` aids memory-exhaustion diagnosis, though it should be correlated with metrics, events, and resource limits.

For this sample app, `.Config.Entrypoint` shows `/server` and `.Config.User` reflects the declared UID/GID; those are Docker's recorded runtime settings and **do not replace checking effective process permissions when needed**.

### 4.2. Viewing Processes via Docker Engine

```bash
docker top shellless-demo
```

`docker top` returns container processes from Docker daemon/host data. It **does not run `ps` inside the image**, so `/bin/ps` is unnecessary.

You can see PID 1 and any child processes. Columns and UID/PID formatting vary by host OS and runtime. On Docker Desktop, the Linux daemon and processes live inside a VM; `docker top` still works via the Docker API, though VM-side PIDs do not correspond directly to Windows/macOS host PIDs.

### 4.3. Viewing Resources Without `top` Inside the Container

```bash
docker stats --no-stream shellless-demo

docker container inspect -f \
  'MemoryLimit={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' \
  shellless-demo
```

`docker stats --no-stream` takes a single sample of CPU, RAM, network, and I/O usage. `inspect` shows **configured limits**. Never confuse point-in-time usage with configured limits or multi-hour average performance. Actual cgroup data and accounting vary across Docker and host versions.

### 4.4. Viewing Lifecycle Events

```bash
docker events --since 10m --filter container=shellless-demo
```

This shows events such as `create`, `start`, `die`, or `destroy` if still within the daemon's history buffer. It is an **event stream**, not a permanent audit log. To correlate across replacement deployments, record the container ID rather than relying solely on container names.

### 4.5. Viewing Logs and Completion Status

```bash
docker logs --timestamps --tail 50 shellless-demo
docker logs --follow --tail 20 shellless-demo
```

The Go application logs `listening on :8080` to stderr. The Docker logging driver collects it when configured appropriately. **You do not need `cat` or `tail` inside the image** to read log streams.

For long-running background containers, `docker wait shellless-demo` **blocks until the container stops**, making it unsuitable for readiness checks. Once a container stops, `docker wait` returns the main process exit code, whereas `curl /healthz` or application-level healthchecks test HTTP readiness.

## 5. Diagnosing Networking Without Adding Tools to Production Images

An HTTP app may log "listening" yet remain unreachable. The fault could lie in the bind interface, port, DNS, routing, policies, firewall, or unready service. Check from two independent angles:

1. **From the host or an external client** to verify the path to the published IP/port.
2. **From a utility container sharing the network namespace** to test networking from close to the application's perspective.

### 5.1. Inspecting Network Metadata and Published Ports

```bash
docker container inspect -f '{{json .NetworkSettings.Networks}}' shellless-demo
docker container inspect -f '{{json .NetworkSettings.Ports}}' shellless-demo
docker port shellless-demo
```

`.NetworkSettings.Ports` shows bindings tracked by Docker Engine, and `docker port` provides a concise summary. Even when published, this **does not prove the server is listening or that firewalls allow traffic**.

With `docker run -p 127.0.0.1:18080:8080` on Linux, the app must listen on an appropriate address inside the container (such as `:8080`); binding exclusively to `127.0.0.1:8080` **inside the container** prevents host port forwarding from reaching it under normal bridge networking.

### 5.2. Using a Utility Container Sharing the Network Namespace

While `shellless-demo` is running, execute:

```bash
docker run --rm \
  --network container:shellless-demo \
  busybox:1.36 \
  wget -qO- http://127.0.0.1:8080/healthz
```

What this diagnostic command does:

- `busybox:1.36` supplies BusyBox's `wget`; **the `shellless-demo:1.0` application image stays untouched**.
- `--network container:shellless-demo` places the utility container inside the app container's **network namespace**, so both share the exact same loopback and network interfaces.
- `127.0.0.1:8080` here reaches the server inside the **shared network namespace**, not host port `18080`.
- `--rm` cleans up the utility container once the command exits without touching the app container.
- Only the **network namespace** is shared; the helper **does not gain access to the app's filesystem, PID namespace, environment, or process list**.

If this probe succeeds while external requests to the published port fail, investigate host port bindings, routing, firewalls, and the client network path. If the helper also fails to connect, investigate which port the server binds to, whether it is crashing/restarting, and application logs.

**Limits and permissions:** `--network container:...` depends on platform and network mode; not all Docker Desktop, rootless, policy, or runtime configurations permit it. Helper images must come from trusted sources pinned by version/digest per organizational policy. Sharing a network namespace lets the helper observe or connect to internal services reachable by the app container, so run it only within authorized bounds.

### 5.3. When the Application Runs in Docker Compose

Compose services typically join one or more project networks. Two common check methods:

- Launch a utility container on the **same Docker network** and query the service via Compose DNS, e.g., `http://api:8080/healthz`.
- To probe loopback inside **one specific container**, use `--network container:<container-id>` when supported by the runtime.

Example with a known network `myproject_default` and service `api`:

```bash
docker run --rm --network myproject_default \
  busybox:1.36 wget -qO- http://api:8080/healthz
```

`myproject_default` and `api` are illustrative; verify real network and service names via `docker network ls`, `docker network inspect`, and `docker compose ps`. Joining the "same Docker network" **differs** from sharing the "same network namespace": the same network gives separate interfaces/IPs with service DNS, whereas sharing a namespace shares loopback and interfaces directly.

## 6. Inspecting Files, Images, and Mounts Without `ls` or `cat` Inside the Container

### 6.1. Copying Files Out with `docker cp`

Docker Engine executes `docker cp` directly against the container filesystem, **without needing `cp`, `tar`, or a shell in the image**.

For the built Go app containing `/server`:

```bash
docker cp shellless-demo:/server ./server-from-container
```

`./server-from-container` is written on the CLI host. The command can fail if the file does not exist inside the container or the caller lacks Docker API or local write permissions. `docker cp` works on running containers and often on stopped containers **that have not been removed**.

Restrict this to **specific non-sensitive files** needed to verify artifacts or collect evidence. Never casually copy all of `/etc`, environment dumps, private keys, or user-data directories to a personal laptop. Files copied while an app actively writes may be inconsistent; use dedicated procedures when consistent snapshots are required.

If a file resides in a **mounted volume**, Docker exposes it through the container's filesystem namespace; inspect `.Mounts` to identify the real storage backing it instead of assuming it came from the image.

### 6.2. Inspecting Mounts Recorded by Docker

```bash
docker container inspect -f '{{json .Mounts}}' shellless-demo
docker container inspect -f '{{json .HostConfig.Mounts}}' shellless-demo
```

In this lab, no volumes or bind mounts were attached, so output is empty. In production systems, `.Mounts` reveals `Type`, `Source`, `Destination`, and `RW`. On Docker Desktop, source paths may live inside the VM or host-sharing layer. Inspect persistent data in the **actual volume or storage backend**, never relying on the container writable layer for durable storage.

To inspect contents of an existing **named volume** when the app image lacks a shell, run an authorized helper container mounting the volume read-only:

```bash
docker run --rm \
  --mount type=volume,source=example-data,target=/mnt/data,readonly \
  busybox:1.36 ls -la /mnt/data
```

This **assumes an existing named volume** `example-data`. Depending on invocation, Docker can auto-create a missing volume, so verify beforehand with `docker volume inspect example-data` when inspecting production volumes. Using `readonly` avoids accidental writes while still controlling who can read potentially sensitive volume contents.

### 6.3. Viewing Filesystem Changes and Image Metadata

```bash
docker diff shellless-demo

docker image inspect shellless-demo:1.0 \
  --format 'OS={{.Os}} Arch={{.Architecture}} Entrypoint={{json .Config.Entrypoint}} User={{.Config.User}}'

docker image history shellless-demo:1.0
```

- `docker diff` lists writable filesystem layer changes (`A`, `C`, `D`); **it omits changes inside mounted volumes**.
- `docker image inspect` shows image metadata and platform fields **without requiring a shell in the image**.
- `docker image history` helps trace image build steps, though it does not replace provenance checks, SBOMs, or vulnerability scanning across layers.

`docker export` can dump a container filesystem for offline inspection when strictly necessary, though it produces huge archives, may include sensitive data, and **excludes mounted volume data contrary to common expectations**. For routine diagnostics, prefer `inspect`, `logs`, targeted `docker cp`, and tightly scoped helpers.

## 7. Advanced Debugging Options

### 7.1. `docker debug` When Supported by Your Environment

Some Docker environments provide **Docker Debug**, which opens a diagnostic session with an external toolset for inspecting minimal images and containers. Check **availability, version, and permissions** in your target environment:

```bash
docker debug --help
```

If installed and permitted, read its documentation to understand how it attaches to containers/images and which filesystems, networks, or processes it accesses. Never assume every plain Linux Docker Engine ships `docker debug` or that permissions and behavior match across Docker Desktop and remote hosts.

**Core idea:** an external debug toolset lets you inspect minimal images without baking shells into released images. Still, debug sessions can entail elevated privileges, so record who ran them, access scope, and diagnostic findings.

### 7.2. Defining a Dedicated Debug Build Target

In the multi-stage Dockerfile from Section 3, you can add a **separate debug stage** at the end of the Dockerfile instead of altering the production runtime stage:

```dockerfile
FROM alpine:3.21 AS debug
RUN apk add --no-cache curl
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

You can then explicitly build that target:

```bash
docker build --target debug -t shellless-demo:debug .
```

The `debug` stage includes Alpine and extra tools, while the earlier production stage holds only the binary. In real CI pipelines, **always pass `--target`** when a Dockerfile has multiple terminal stages so you never accidentally ship the debug stage as production. Naming the main runtime stage `FROM scratch AS production` and building `--target production` makes intent explicit.

A debug image differs in filesystem and dependencies from production, so **it cannot guarantee every production failure reproduces identically**. Use it to isolate app bugs and test hypotheses, then re-verify on the true production artifact. Never deploy a debug image to production just for a shell unless formally approved with assessed impact.

### 7.3. Inspecting Namespaces with Host Tools

On Linux, administrators can use system tools such as `nsenter`, `strace`, eBPF utilities, or cgroup monitors to inspect container namespaces and processes. These require strong host privileges and depend on kernel support, security profiles, and daemon setup.

**Never start by enabling `--privileged`, mounting the host root filesystem, or mounting the Docker socket.** Exhaust Docker API observations and low-privilege network checks first; escalate only when needed, under proper administrative authorization, tight scope, and clear cleanup steps.

In Kubernetes, **ephemeral containers** via `kubectl debug` are an orchestrator-level alternative subject to RBAC/policies and runtime support—distinct from standalone Docker Engine CLI usage.

## 8. Troubleshooting by Symptom

| Symptom | Possible Cause | Priority Action |
| --- | --- | --- |
| `docker exec -it app sh` reports executable not found | Image has no shell or not in `PATH` | Check `docker inspect .Config.Entrypoint` and logs; do not assume container is dead |
| `docker exec app /bin/sh` reports `no such file or directory` | Missing shell; sometimes missing dynamic loader/interpreter or wrong arch | Inspect image contents, executable, and platform |
| `docker exec` reports container is not running | Main process exited or container never started | `docker ps -a`, `.State`, `docker logs` |
| Container running yet logs are empty | App does not print to stdout/stderr, buffers logs, or uses different driver | `HostConfig.LogConfig`, logger config, app state |
| Host port published yet HTTP requests time out | Server bound wrong interface/port, network/firewall, or external issue | `docker port`, `NetworkSettings`, namespace-sharing helper, host request |
| Network-sharing helper still cannot reach localhost | Server listens on wrong port, crashing/restarting, or wrong namespace | `docker ps`, `logs`, inspect ports and command |
| `docker top` shows process yet app returns 500 | Process is alive but failing business logic | Inspect logs by request ID, health/readiness, dependencies |
| Container exited with `137` | `SIGKILL` from OOM, `docker kill`, or stop timeout | `State.OOMKilled`, events, cgroup/memory metrics, action history |
| Changed Compose config yet inspect shows old values | Container not recreated, wrong project/context, or overrides | `docker compose config`, `docker compose ps -q`, container ID |
| `docker cp` cannot find file | Wrong path, mount masks contents, or file not yet created | `inspect .Mounts`, image history, paths in Dockerfile |
| Cannot reach service via Compose DNS | Helper on wrong network or wrong service name | Inspect networks and service aliases; verify Docker network |
| Helper sees no app processes | Shared only network namespace, not PID namespace | Use `docker top`; share PID namespace only when explicitly needed and authorized |
| Debug image works while `scratch` image fails | Missing library, CA certs, `/etc/passwd`, config, or runtime path | Inspect exit/logs and check dependencies of copied binary |

### 8.1. Low-Impact Investigation Sequence

Recommended order when a minimal image fails:

1. **Confirm target:** `docker context show` and exact container ID to avoid checking the wrong host or instance.
2. **Observe lifecycle:** `docker ps -a`, `docker inspect .State`, `.RestartCount`, `.Config.Entrypoint`.
3. **Read logs:** `docker logs --timestamps --tail 100`, checking driver if empty.
4. **Check resources:** `docker top`, `docker stats --no-stream`, memory/PID/CPU limits, and OOM flags.
5. **Check networking:** inspect networks/ports, probe URL from host; use a helper only when narrowing hypotheses.
6. **Check filesystem/mounts:** inspect mounts, `docker diff`, and `docker cp` specific files when appropriate.
7. **Controlled deep diagnostics:** debug target, dedicated debug tools, or host-level methods if existing evidence is insufficient.

At each step, record **timestamps, container ID, image ID/digest, context, exact queries, and key results**. When tags move or Compose recreates containers, names/tags alone do not prove you are examining the same artifact and instance.

## 9. Designing Applications for Observability Even Without a Shell

A minimal production image remains easy to operate when **observability is built in**:

- **Emit structured logs to stdout/stderr** with timestamps, severity, service version, request/trace IDs, and error codes; omit secrets and unnecessary PII.
- **Expose readiness/liveness or health endpoints** verifiable externally. With `scratch`, never use `HEALTHCHECK CMD-SHELL` assuming a shell exists. If declaring Docker `HEALTHCHECK` in an image, execute an actual binary designed to return proper exit codes.
- **Handle `SIGTERM` and graceful shutdown** so containers stop and restart cleanly while logging outcomes.
- **Declare ports, user, working directory, volumes, and resource limits clearly** and verify them with `docker inspect` after deployment.
- **Track images and binaries by immutable versions/digests**, running tests and supply-chain scans in build pipelines.
- **Separate durable state from the writable layer**, placing critical state in volumes or managed services with tested backup/restore workflows.
- **Prepare out-of-band debug runbooks**: trusted helper images, least-privilege roles, network/namespace guidelines, and evidence retention rules.

Minimalism need not sacrifice diagnosability. The goal is exposing operational signals through stable interfaces: Docker APIs, logs, metrics, tracing, and health probes.

## 10. Knowledge Check

1. **A `scratch` container has no `sh`. Does `docker logs` still work?** Yes, if Docker Engine and the logging driver capture stdout/stderr from the process; `docker logs` does not invoke `sh` inside the image.
2. **`docker exec -it app sh` fails saying no shell was found. Is the container definitely broken?** No. Check `docker ps -a`, `.State`, and application probes.
3. **Why does `docker top app` still return processes when `ps` is absent from the image?** The Docker daemon reads process information at the host/runtime layer and returns it via the API.
4. **What does `--network container:app` give a helper container?** Shared network namespace, including loopback and interfaces; it does not share filesystems, environment variables, or the PID namespace.
5. **If the helper reaches `127.0.0.1:8080` yet the host cannot reach the published port, which layer should you inspect?** Host port bindings, network path, NAT/firewalls, and client-side endpoints.
6. **Does `docker cp` require the `cp` command inside the container?** No. Docker Engine performs the copy directly.
7. **Why shouldn't you bake `curl`, a shell, and debug agents into production images just for a one-off investigation?** It alters the deployed artifact and dependency set and can widen the attack surface; separate observability and helper options exist.
8. **A `scratch` image runs on Host A yet fails on Host B. What should you check?** Image vs. host platform/architecture, entrypoint, permissions, binary dependencies, mounts, networking, logs, and runtime state.
9. **Does omitting a shell prevent anyone from manipulating the container?** No. Docker daemon/host access and runtime permissions still govern what operations are possible.
10. **Why can't `docker wait` test readiness of a long-running web server?** `docker wait` blocks until the container exits; readiness requires functional probes or health checks.

### Cleaning Up the Lab Environment

Once you confirm `shellless-demo` was created by this lab:

```bash
docker rm -f shellless-demo
docker image rm shellless-demo:1.0
```

If you also built `shellless-demo:debug`, remove it separately once finished diagnosing. Never delete images, containers, or volumes potentially used by other services; verify IDs and Docker context scope first.

## References

- [Docker Docs – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): container metadata, configuration, and state.
- [Docker Docs – docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): reading logs from stdout/stderr.
- [Docker Docs – docker container top](https://docs.docker.com/reference/cli/docker/container/top/): viewing processes via Docker Engine.
- [Docker Docs – docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): monitoring CPU/RAM and resource metrics.
- [Docker Docs – docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/): copying files without needing `cp` in the image.
- [Docker Docs – docker container run](https://docs.docker.com/reference/cli/docker/container/run/): runtime namespace and networking flags.
- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating build and runtime stages.
- [Docker Docs – Docker Debug](https://docs.docker.com/reference/cli/docker/debug/): capabilities and prerequisites when using supported debug tooling.

**Mental model:** **Having no shell** is purely a property of the image filesystem. **Observe through Docker Engine first** (`inspect`, `logs`, `ps`, `top`, `stats`, `events`), then attach a **separate utility container** if network probes are needed, or extract files via `docker cp` when appropriate. This keeps production images lean, produces verifiable investigative evidence, and avoids disturbing live serving processes.
