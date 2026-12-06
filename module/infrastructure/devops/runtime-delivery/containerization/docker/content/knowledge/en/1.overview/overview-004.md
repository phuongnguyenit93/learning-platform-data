# From Source Code to Image and Serving Process Inside a Container

## 1. How Does an Application Flow Through Docker?

When deploying a service, source code is only the starting point. The service also needs a runtime version, libraries, startup configuration, a filesystem, and a process that actually handles incoming requests. Docker helps **package the runtime environment into an image** and **launch the image as a container** with configured networking, resources, and access permissions.

Overall flow:

```mermaid
flowchart LR
    A["Source code + config files"] --> B["Dockerfile + build context"]
    B --> C["Docker build / BuildKit"]
    C --> D["Image: layers + config"]
    D --> E["Docker Engine creates container"]
    E --> F["Main process (PID 1)"]
    F --> G["Service listens on port inside container"]
    G --> H["Client accesses via published port"]
```

Distinguish two points in time:

- **Build time:** Docker reads the Dockerfile and build context, executes the required instructions, and produces an image. The result is an artifact that can be stored, tagged, transferred via a registry, and reused.
- **Run time:** Docker Engine creates a container from the image, sets up the filesystem and isolation, applies the runtime configuration, and launches the application process. Only then can the service receive requests.

One image can be used to create multiple independent containers. Conversely, a container can be stopped or removed while the image remains intact. A successful build **does not prove** the service starts successfully; a container in the `running` state **does not prove** the application responds to requests properly.

## 2. Four Objects to Identify

| Object | Contains or represents | Key takeaway |
|---|---|---|
| **Source code / build context** | Application files, Dockerfile, resources needed for the build | `.dockerignore` restricts which files are sent in the build context. |
| **Image** | Read-only filesystem layers and metadata: default command, environment variables, user, declared ports, etc. | A tag like `demo/web:1.0` is a reference name that can be repointed to another image; to identify exact content, use a digest. |
| **Container** | Instance created from an image, with its own config, ephemeral writable filesystem, networking, and lifecycle | Removing a container typically destroys data stored only in the container's writable layer. |
| **Serving process** | Executable running inside the container, such as a Python web server | When the main process exits, the container stops; to serve HTTP, the application must actively listen on a port. |

On Linux, containers use OS mechanisms such as **namespaces** to isolate process/network visibility and **cgroups** to track or limit resources. Containers still share the kernel of the Linux machine running Docker Engine; a container is not inherently a separate virtual machine. When running Linux containers on Docker Desktop for Windows or macOS, the Linux kernel runs inside a virtualized environment managed by Docker Desktop.

## 3. End-to-End Example: A Minimal HTTP Service

We will run a service that returns JSON. The example uses only the Python standard library to focus on the path from source code to a running process without installing extra packages.

Create a `python-web-demo` directory containing:

```text
python-web-demo/
├── app.py
├── Dockerfile
└── .dockerignore
```

### 3.1. Writing the Source Code `app.py`

```python
import json
import signal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


should_stop = False


def request_stop(signum, frame):
    global should_stop
    should_stop = True


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            payload = {"status": "ok"}
        elif self.path == "/":
            payload = {"message": "Xin chao tu Docker!"}
        else:
            self.send_error(404, "Not found")
            return

        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    server.timeout = 0.5
    print("Listening on 0.0.0.0:8080", flush=True)

    try:
        while not should_stop:
            server.handle_request()
    finally:
        server.server_close()
        print("Server stopped", flush=True)
```

The source code exhibits three important behaviors:

1. `GET /` returns JSON, while `GET /health` provides a basic health check endpoint; other paths return `404`.
2. The server listens on **`0.0.0.0:8080` inside the container**. `0.0.0.0` represents all network interfaces within the container's network namespace. If it listens only on the container's `127.0.0.1`, requests arriving via a host-published port will normally fail to reach the service.
3. The process catches `SIGTERM`/`SIGINT`, exits the request loop, and closes the server. This demonstrates cooperating with `docker stop`. In a production service, you also need to manage in-flight connections and shutdown timeouts.

### 3.2. Declaring Packaging with `Dockerfile`

```dockerfile
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY --chown=10001:10001 app.py ./app.py

USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).close()"

CMD ["python", "app.py"]
```

| Instruction | Role in this example |
|---|---|
| `FROM` | Uses a base image that already includes Python and the standard library; Docker pulls the base image if not present locally. |
| `ENV` | Disables `.pyc` file creation and flushes Python logs immediately for easier observation via `docker logs`. |
| `WORKDIR` | Sets `/app` as the default working directory for subsequent steps and at runtime. |
| `COPY` | Copies `app.py` from the build context into the image filesystem and sets a specific owner UID/GID. |
| `USER` | Runs the application under a non-`root` UID/GID; ensure the app has permissions for any files and directories it uses. |
| `EXPOSE` | Records metadata that the application expects to use port `8080/tcp`; **does not open the port on the host**. |
| `HEALTHCHECK` | Periodically runs a check command inside the container; repeated failures can transition health status to `unhealthy`. |
| `CMD` | Specifies the default command to start the application, using **exec form** (JSON array) so Python receives signals directly. |

There is no `RUN pip install` here because the application uses only the standard library. For projects with external dependencies, installation steps appear in the Dockerfile and library versions should be pinned to minimize variation across builds. The `python:3.13-slim` tag illustrates version selection, yet tag contents can still change over time; for workflows requiring strict reproducibility, pin base images by **digest** while updating digests periodically for security patches.

### 3.3. Narrowing the Build Context with `.dockerignore`

```dockerignore
.git
.env
.venv
__pycache__/
*.pyc
*.log
```

Run the build command inside the `python-web-demo` directory: the `.` in the command is the **build context path**, not the image name. The Dockerfile can only `COPY` files visible to the builder in that context. Excluding unnecessary files reduces data transferred to the builder and lowers the risk of accidentally baking sensitive files into the image. Never write passwords/tokens directly in the Dockerfile or use `ARG`/`ENV` to pass build-time secrets; when build-time secrets are required, use BuildKit's secret mount mechanism.

## 4. Build: Turning a Dockerfile into an Image

```bash
docker version
docker build -t demo/python-web:1.0 .
docker image ls demo/python-web
docker image inspect demo/python-web:1.0
```

When running `docker build`, the Docker CLI communicates with Docker Engine/the builder; BuildKit (in modern Docker) evaluates the build graph, resolves the base image, executes instructions, reuses cache where valid, and outputs an image. The output consists of layered filesystem contents and image configuration. Depending on the instruction and builder, not every Dockerfile line creates a new filesystem layer; for instance, `CMD`, `USER`, and `EXPOSE` primarily set metadata.

Read the build logs to identify which steps hit the cache (`CACHED`) and which re-ran. When you modify `app.py`, the next build invalidates the `COPY` step and subsequent dependent steps, while earlier base layers can be reused. For applications with large dependencies, order `COPY` and dependency installation steps so editing application code does not force reinstalling all dependencies.

`demo/python-web:1.0` is a **local tag** pointing to the newly built image; assigning a name and tag does not upload the image to a registry. To distribute it to another machine, tag and push it to a configured registry and have the target host pull the image. In CI/CD, an image digest is generally a more reliable identifier than a tag for immutable deployments.

To inspect a specific image artifact, check `docker image inspect` (`Id`, `Config`, `RootFS`, etc.) and `docker image history demo/python-web:1.0`. These commands examine the built artifact without creating or running a container.

## 5. Run: From Image to a Serving Process

```bash
docker run -d --rm --name python-web -p 127.0.0.1:8080:8080 --memory 256m --cpus 1 demo/python-web:1.0
docker ps
docker logs python-web
```

Parameter breakdown:

- `-d`: runs detached from the terminal; the application process **still runs in the foreground inside the container**.
- `--name python-web`: assigns an easily referenced container name.
- `--rm`: automatically deletes the container after it stops (the image is not deleted).
- `-p 127.0.0.1:8080:8080`: maps `host IP : host port : container port`. Here the service is published only on the host's loopback address, which is appropriate for local testing. Using `-p 8080:8080` typically publishes on multiple/all host interfaces depending on configuration, so network access must be considered.
- `--memory 256m --cpus 1`: applies resource limits to illustrate runtime control; these limits do not become part of the image.

Docker Engine performs several tasks when executing that command: locates the selected image, creates a writable filesystem layer for the container, applies isolation and network settings, sets up port publishing, and launches the default command `python app.py`. In lifecycle terms, `docker run` can be understood as creating and then starting a container (`docker create` followed by `docker start`) in one command.

Open a browser at `http://127.0.0.1:8080/` and `http://127.0.0.1:8080/health`, or run:

```bash
curl http://127.0.0.1:8080/
curl http://127.0.0.1:8080/health
```

In Windows PowerShell 5.1, you can replace `curl` with `Invoke-WebRequest http://127.0.0.1:8080/health` (or use `curl.exe`). The expected response from `/health` is `{"status": "ok"}`. Receiving that response verifies process startup, HTTP listening, and traffic traversing the published port.

### 5.1. Path of an HTTP Request

```mermaid
sequenceDiagram
    participant C as Browser / curl
    participant H as Host:127.0.0.1:8080
    participant N as Container network
    participant P as Python PID 1
    C->>H: GET /health
    H->>N: Forward to container:8080 via -p
    N->>P: TCP + HTTP request
    P-->>N: HTTP 200, JSON
    N-->>H: Response
    H-->>C: {"status":"ok"}
```

`localhost` on the **host** and `localhost` inside the **container** are not the same network namespace. Docker establishes the path from the host port to the container port when `-p` is specified; the application must still listen on the right address and port **inside the container**. `EXPOSE 8080` in a Dockerfile only expresses intent and does not replace `-p`.

### 5.2. Why Does the Main Process (PID 1) Matter?

A container lives as long as the **main process** launched by Docker. Inside the container's PID namespace, that process typically holds PID 1; outside on the host, it has a different PID. In the example Dockerfile, the exec-form `CMD ["python", "app.py"]` makes Python the main process directly rather than wrapping it inside a shell.

When running `docker stop python-web`, Docker sends a termination signal (usually `SIGTERM`) to the main process, waits for a grace period, and may force-kill it if it has not exited. Therefore, the application should handle signals, stop accepting new work, close resources, and exit within the allowed timeout. Using an inappropriate shell form or launching a background process via `command &` and letting the shell exit can break signal handling and container lifecycle behavior.

A container can hold multiple processes, but you must cleanly manage the main process and any child processes. `docker ps` reports container state; `docker top python-web` shows the associated processes from the Docker host perspective. `docker logs` displays output written by the application to stdout/stderr through the configured logging driver.

### 5.3. Checking Live Status

```bash
docker ps
docker top python-web
docker logs --tail 30 python-web
docker inspect python-web
```

In `docker inspect`, inspect `State.Status`, `State.ExitCode`, `State.Health`, `Config.Cmd`, `HostConfig.PortBindings`, and `NetworkSettings` according to your diagnostic needs. Because the Dockerfile declared `HEALTHCHECK`, the health state can transition through `starting`, `healthy`, or `unhealthy`. The `running` state only proves the main process has not exited; `healthy` indicates the check succeeded as currently defined. The `/health` endpoint in this example only proves the HTTP server responds, not that all dependencies of a real application are ready.

## 6. Does Changing Source Code Automatically Update a Container?

Suppose you change the message in `app.py` to `"Ban phat hanh moi"`. The running container still runs the content packaged into the image from the earlier launch. To update using an image-based workflow:

```bash
docker build -t demo/python-web:1.1 .
docker stop python-web
docker run -d --rm --name python-web -p 127.0.0.1:8080:8080 --memory 256m --cpus 1 demo/python-web:1.1
```

Then query `/` again. These are three distinct operations: **build new version → stop/remove old container → create new container from new image**. `docker restart python-web` merely restarts the existing container and its current filesystem; it does not switch to a newly rebuilt image. When a system needs to replace multiple replicas without service interruption, an appropriate deployment/orchestration mechanism is required; the commands above illustrate a single practice container.

Files created at runtime reside in the container's writable layer and are lost when the container is removed unless stored externally. Therefore, durable data such as databases and uploaded files require volumes or appropriate storage services. An image should describe what is needed to run the application; you should not rely on manual edits inside a live container.

## 7. Common Errors in the Build → Run → Serve Chain

| Symptom | Possible cause | Verification and resolution |
|---|---|---|
| Build fails with `COPY ... not found` | Running build from the wrong directory, file outside context, or excluded by `.dockerignore` | Check the `.` location and `.dockerignore` rules; ensure `app.py` is inside the build context. |
| Image builds, but container exits immediately | Broken `CMD`, missing file/permissions, application exits, or port bind error | Check `docker ps -a`, `docker logs <container>`, and `State.ExitCode`; try running in the foreground to see errors. With `--rm`, the container may already be deleted, removing its logs/inspect state. |
| Container is `running` but HTTP is unreachable | Forgot `-p`, wrong port mapping, app binds only `127.0.0.1` inside container, or host port blocked/in use | Compare `docker run` arguments, `docker ps`, the address the app binds to, and logs. |
| HTTP responds, but health shows `unhealthy` | Wrong endpoint, failing check command, slow startup, or timeout too short | Query `/health`, inspect `State.Health.Log`; separate app bugs from healthcheck command issues. |
| Edited code, but old content still appears | Forgot to rebuild the image, or still running a container created from the old image | Rebuild, verify which image is running, and recreate the container; check tag/digest. |
| `Permission denied` writing files | App runs as non-root, but directory or volume does not grant write permission to that UID | Choose a writable path and set ownership at build/deploy time; do not default back to root just to bypass errors. |
| Container stops under load | Exceeded RAM/CPU limit, process crash, or external probe triggered restart | Check `docker inspect` (`State.OOMKilled`, exit code), logs, CPU/RAM usage, and app behavior. Standalone Docker Engine `HEALTHCHECK` does not automatically restart containers. |

When you need to preserve a failing container for diagnosis, run it **without `--rm`**, then inspect with `docker ps -a`, `docker logs`, and `docker inspect`. Avoid leaking API keys or sensitive data into logs while gathering evidence.

## 8. Placing This Knowledge in a Real-World Deployment Workflow

In production projects, the workflow typically adds steps before and after this hands-on exercise:

```mermaid
flowchart TD
    A["Commit source code"] --> B["Test application"]
    B --> C["Build image"]
    C --> D["Inspect image and dependencies"]
    D --> E["Push to registry"]
    E --> F["Deploy by selected tag/digest"]
    F --> G["Container running + healthcheck"]
    G --> H["Observe logs, metrics, errors"]
    H --> I["Update version / rollback if needed"]
```

Principles you can apply immediately:

- **Repeatable builds:** pin dependency versions, control base images, keep secrets out of images, structure Dockerfiles for effective caching, and consider multi-stage builds when compilation is required.
- **Small, sufficient images:** copy only runtime artifacts; exclude `.git`, dev caches, and credentials. Regularly review and update base images.
- **Least privilege:** run as non-root when supported; at runtime add CPU/RAM limits, read-only filesystems, dropped capabilities, and appropriate network policies.
- **Externalized configuration:** pass service addresses, runtime modes, and settings via proper runtime mechanisms; deliver secrets through a secret manager rather than baking them into image layers or logs.
- **Observability:** log to stdout/stderr, define healthchecks reflecting actual requirements, verify readiness before routing traffic, and handle shutdown signals to reduce failed requests.
- **Intentional data handling:** distinguish image filesystem, container writable layer, and volumes; plan backup/restore for data that must persist.

Once finished with the example, stop and clean up the container with:

```bash
docker stop python-web
```

Because `--rm` was set, Docker removes the container upon stopping; the `demo/python-web:1.0` and `demo/python-web:1.1` images remain until you explicitly remove them.

## 9. Knowledge Self-Check

1. Why is the service URL still unreachable right after `docker build` finishes? Distinguish the builder's job from Docker Engine's job at runtime.
2. If a Dockerfile specifies `EXPOSE 8080` but `docker run` omits `-p`, what happens when accessing it from the host?
3. After editing `app.py`, why does `docker restart` on the old container not update the HTTP response?
4. In `-p 127.0.0.1:8080:8080`, which network scopes do the two `8080` ports belong to? Why must the app listen on `0.0.0.0` inside the container?
5. What signal does the main process receive on `docker stop`? Why is exec form helpful for `CMD`?
6. If an API returns `200` on `/health` while its database connection is broken, is `healthy` sufficient proof that the system is ready to serve? How should the check be adjusted?

After this lesson, you can accurately trace the boundaries among **source code**, **build**, **image**, **container**, and **serving process**, and know how to inspect each stage when a Docker deployment does not behave as expected.
