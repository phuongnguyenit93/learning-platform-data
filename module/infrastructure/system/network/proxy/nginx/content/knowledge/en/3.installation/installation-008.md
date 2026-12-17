# Running Nginx in a Container and the Role of `daemon off` Mode

## 1. Context and Objectives

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy, covering virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. When moving Nginx from a traditional Linux server into a container, beyond HTTP configuration you also need to understand **main process lifecycle**, **PID 1**, **stop signals**, **network ports**, **logging**, and **filesystem**.

The focus of this lesson: why Nginx container images typically start with the command:

```bash
nginx -g 'daemon off;'
```

By the end of this lesson, learners will be able to accurately explain `daemon off`, run Nginx with Docker, connect Nginx to a backend container via Compose, inspect processes, and troubleshoot basic deployment issues.

Examples use Docker Engine/Desktop and the `nginx:stable-alpine` image. This is a tag for learning; in production deployments, select and pin versions/digests according to organizational policies.

## 2. How Does Nginx Run in the Background on Traditional Machines?

With native Nginx installations on Linux, Nginx's default daemon mode is `on`. When running the `nginx` command, Nginx typically detaches from the terminal to run in the background. A service manager like `systemd` can take responsibility for managing and monitoring the service lifecycle.

```text
Terminal / service manager
          |
          +--- runs nginx command
                        |
                        +--- Nginx master runs in background
                                  |
                                  +--- worker 1
                                  +--- worker 2
                                  +--- ...
          |
          +--- launch command can exit
               while master keeps running
```

Container runtimes, however, typically determine container status based on the **main process** they launch. If the `nginx` command detaches into a daemon and the initial command process exits, the container can transition to `exited`, causing processes inside the container to be terminated.

Therefore, the container-appropriate startup approach is keeping Nginx in the **foreground**, meaning the main Nginx process does not daemonize itself.

## 3. What Does `daemon off` Do and Not Do?

The command:

```bash
nginx -g 'daemon off;'
```

consists of three parts:

| Component | Effect |
| --- | --- |
| `nginx` | Launches the Nginx program |
| `-g` | Passes a global-scope configuration directive from the command line |
| `daemon off;` | Prevents Nginx from detaching into background daemon mode |

The trailing semicolon is part of Nginx configuration syntax. `daemon` belongs in the **main** context, never inside `server` or `location`.

With `daemon off`, the master process still exists and can spawn workers according to `worker_processes`. It does not disable the master–worker architecture, does not disable reverse proxying, caching, WebSockets, or TLS, and does not reduce Nginx to single-threaded execution.

```mermaid
flowchart TB
  D["Container runtime<br/>tracks main process"]
  M["Nginx master<br/>foreground"]
  W1["Worker 1<br/>handles requests"]
  W2["Worker 2<br/>handles requests"]
  H["Helper processes if any<br/>cache manager / loader"]
  D --> M
  M --> W1
  M --> W2
  M --> H
```

**Three easily confused options:**

| Mechanism | Who Controls It? | Meaning |
| --- | --- | --- |
| `daemon off` | Nginx | Nginx does not background itself |
| `docker run -d` | Docker CLI | Container runs detached; user's terminal is returned immediately |
| `master_process off` | Nginx | Changes master–worker architecture, mainly for debugging/development |

`docker run -d` **does not require** `daemon on`. Docker can detach from the user's terminal while Nginx continues running in the foreground **inside the container**.

Do not use `master_process off` as a substitute for `daemon off`: that alters the process execution model rather than providing the mechanism needed to keep a container alive.

## 4. PID 1 and Why `exec` Matters

Inside a Linux container, the first process in the PID namespace normally holds **PID 1**. The container runtime relies on this main process to determine when the container exits and where to send lifecycle signals. PID 1 also carries special responsibilities regarding signal handling and reaping child processes.

Modern official Nginx images typically use an entrypoint script to run setup steps and then hand execution over to Nginx. The typical command is:

```dockerfile
CMD ["nginx", "-g", "daemon off;"]
```

Startup flow:

```text
docker run nginx:stable-alpine
        |
        v
ENTRYPOINT /docker-entrypoint.sh
        |
        | prepare environment if configured
        v
exec nginx -g 'daemon off;'
        |
        v
Nginx master (main process / PID 1)
        |
        +--- worker processes
```

`exec` causes the shell to be **replaced** by the Nginx process. Signals from the runtime can then reach the Nginx master directly, and the exit code observed by the runtime reflects the Nginx process.

Compare two wrapper scripts:

```sh
#!/bin/sh
# Does not ensure Nginx replaces the shell:
nginx -g 'daemon off;'
```

```sh
#!/bin/sh
# Hands over execution without keeping a shell layer in front:
exec nginx -g 'daemon off;'
```

In the first example, depending on the shell and launch method, the shell may remain in front of Nginx, complicating signal delivery and forwarding. **`daemon off` does not automatically guarantee Nginx is PID 1** if another wrapper or supervisor sits in front.

You can inspect metadata of a pulled image:

```bash
docker image inspect nginx:stable-alpine \
  --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'
```

This command prints the `ENTRYPOINT`/`CMD` of the specific image Docker is using; do not assume every image named Nginx on the market uses the exact same declarations.

## 5. Practice 1: Running the Nginx Web Server in a Container

### Step 1 — Check Docker

```bash
docker version
docker info
```

The practice machine needs a Docker CLI able to talk to Docker Engine/Desktop. If `docker info` reports connection or daemon permission errors, resolve the environment before running containers.

### Step 2 — Pull the Image and Run

```bash
docker pull nginx:stable-alpine

docker run -d \
  --name nginx-demo \
  -p 127.0.0.1:8080:80 \
  nginx:stable-alpine
```

Explanation:

- `-d`: Docker detached mode; command returns control to the terminal.
- `--name nginx-demo`: container name for easier inspection.
- `-p 127.0.0.1:8080:80`: publishes TCP port 8080 on the **host's loopback** to TCP port 80 inside the container; intended for local testing, limiting access from other machines.
- `nginx:stable-alpine`: image containing Nginx and container-appropriate default command.

When using an image that already defaults to `nginx -g 'daemon off;'`, there is no need to repeat that command in `docker run`. You can verify via `docker image inspect` as shown earlier.

### Step 3 — Observe HTTP, Processes, and Logs

```bash
docker ps --filter name=nginx-demo
curl -i http://127.0.0.1:8080/
docker top nginx-demo
docker logs --tail 50 nginx-demo
```

Expect `curl` to return HTTP `200` with Nginx's default page. `docker top` shows processes inside the container, usually the Nginx master and workers. With a standard image handing execution over via `exec`, the Nginx master becomes the main process.

You can check what status the runtime reports:

```bash
docker inspect nginx-demo \
  --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}}'
```

Status `running` indicates the main process is alive. It **does not prove the HTTP application or backend is healthy**; test endpoints separately.

### Step 4 — Stop and Clean Up the Lab

```bash
docker stop nginx-demo
docker rm nginx-demo
```

`docker stop` sends the configured stop signal and waits for a grace period; afterward the runtime may force-terminate the process if it has not exited. `docker rm` removes the stopped container without deleting the pulled image.

## 6. What Happens If You Forget `daemon off`?

Suppose a custom Dockerfile overrides the image command:

```dockerfile
FROM nginx:stable-alpine
CMD ["nginx"]
```

When the command omits `daemon off`, Nginx can fall back to its default daemon mode. The initial command process exits after spawning the background process, causing the container runtime to see the main process exit and transition the container to `exited`.

This is the error commonly described as **"Nginx container starts and immediately exits"**. The fix for a custom image is:

```dockerfile
CMD ["nginx", "-g", "daemon off;"]
```

At the same time, ensure the `ENTRYPOINT` or final wrapper uses `exec` properly.

**Not every immediate exit is caused by daemon mode.** Configuration syntax errors, occupied ports, missing TLS files, read/write permission errors, entrypoint failures, and runtime errors can all make Nginx stop. Check:

```bash
docker ps -a
docker inspect nginx-demo \
  --format '{{.State.Status}} {{.State.ExitCode}}'
docker logs nginx-demo
```

These inspection commands assume the container has that exact name and still exists; if it was removed or named differently, substitute the appropriate name.

## 7. Configuring Nginx via Bind Mount

Running Nginx in a container does not require editing `nginx.conf` inside the running container. The common practice is managing configuration on the host and mounting it into the image as a read-only file.

In many official Nginx images, the main config at `/etc/nginx/nginx.conf` includes `/etc/nginx/conf.d/*.conf`. Verify the actual paths using `nginx -T` on the image you are using.

Create `default.conf` on the host machine:

```nginx
server {
    listen 80;
    server_name _;

    location / {
        default_type text/plain;
        return 200 "Nginx dang chay trong container\n";
    }
}
```

Then run in the directory containing `default.conf`, using Bash on Linux/macOS:

```bash
docker run -d \
  --name nginx-configured \
  -p 127.0.0.1:8080:80 \
  --mount type=bind,source="$(pwd)/default.conf",target=/etc/nginx/conf.d/default.conf,readonly \
  nginx:stable-alpine
```

In PowerShell on Windows, supply an absolute source file path using Windows/PowerShell syntax instead of Bash's `$(pwd)` expression. The source file must exist and be shared/accessible by Docker Desktop. Do not run two containers simultaneously publishing host `127.0.0.1:8080`; stop the previous lab container before running the new example.

Validate and reload:

```bash
docker exec nginx-configured nginx -t
docker exec nginx-configured nginx -T
docker exec nginx-configured nginx -s reload
curl -i http://127.0.0.1:8080/
```

- `nginx -t`: validates syntax and accessibility of essential resources.
- `nginx -T`: prints the entire effective configuration; note that output may contain internal details.
- `nginx -s reload`: tells the master to re-read valid config and transition old/new workers.
- Reloading Nginx does not mean recreating the container.

If you edit a bind-mounted file on the host and reload has no effect, inspect the file seen by the container via `nginx -T`. Some editors save files by replacing the inode, leaving a **single-file** bind mount pointing to the old inode; in that case, recreate the container or mount the parent directory instead.

When finished:

```bash
docker stop nginx-configured
docker rm nginx-configured
```

## 8. Practice 2: Nginx Reverse Proxying to Another Backend Container

In an architecture where Nginx acts as a reverse proxy, a crucial point is that **`127.0.0.1` inside the Nginx container points only to that container itself**, not to the backend container or host. Each container normally has its own network namespace.

With Docker Compose, services sharing a default network can reach each other by **service name** via Docker's DNS. Let's use two Nginx containers: one as `proxy` and one acting as `backend` serving the default page.

Create the structure:

```text
nginx-compose-lab/
├── compose.yaml
└── default.conf
```

Contents of `compose.yaml`:

```yaml
services:
  proxy:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./default.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      - backend
    stop_signal: SIGQUIT
    stop_grace_period: 30s

  backend:
    image: nginx:stable-alpine
    expose:
      - "80"
```

Contents of `default.conf` for the `proxy` service:

```nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://backend:80;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

The backend uses the Nginx image's default page. Service `proxy` receives requests on container port 80 and sends them to `backend:80` over the Compose network. `expose` declares the internal serving port; the backend does not need `ports` for the proxy to call it.

Test inside the lab directory:

```bash
docker compose up -d
docker compose ps
curl -i http://127.0.0.1:8080/
docker compose logs --tail 50 proxy
docker compose logs --tail 50 backend
```

```mermaid
flowchart LR
    C["Client: localhost:8080"]
    P["Host 8080 -> proxy container :80"]
    N["Nginx reverse proxy"]
    D["Docker DNS: backend"]
    B["Backend container :80"]
    C --> P --> N
    N -. "Resolve service name" .-> D
    N -->|"HTTP"| B
    B -->|"HTTP response"| N
    N --> C
```

Clean up:

```bash
docker compose down
```

Default `depends_on` mainly orders container startup; it **does not guarantee the backend is ready to serve HTTP**. In real applications, define health checks and wait/retry policies suited to the backend.

Furthermore, with `proxy_pass http://backend:80;` containing a static hostname, Nginx normally resolves the name when loading configuration. If the backend is recreated and gets a new IP, Nginx may need a reload or a DNS re-resolution mechanism appropriate to your version and upstream setup. Do not assume Nginx automatically re-queries Docker DNS on every request.

## 9. Stop and Reload Signals for Nginx in Containers

When the runtime stops a container, it sends a signal to the main process. That is why how PID 1 is structured directly affects Nginx shutdown and reload.

| Signal | Meaning When Received by Nginx Master | Scenario |
| --- | --- | --- |
| `SIGTERM` or `SIGINT` | Fast shutdown | Request immediate process termination |
| `SIGQUIT` | Graceful shutdown | Allow workers a chance to finish in-flight requests |
| `SIGHUP` | Reload configuration | Switch config with graceful worker transition |
| `SIGUSR1` | Reopen log files | Log rotation operation |

Examples for a running `nginx-demo` container:

```bash
# One reload option:
docker exec nginx-demo nginx -s reload

# Or, when the Nginx master is the main process:
docker kill --signal=HUP nginx-demo

# One stop option with a graceful timeout:
docker stop --signal=SIGQUIT --timeout=30 nginx-demo
```

These commands are **independent actions**; do not run them sequentially if the container has already stopped. Specifically, `docker kill` does not imply "graceful": without specifying a signal, default behavior differs from `HUP` or `QUIT`.

In Compose, you can declare:

```yaml
stop_signal: SIGQUIT
stop_grace_period: 30s
```

on the `proxy` service as shown earlier. When stopping, Nginx gets a chance to finish active requests; after the grace period expires, the runtime can still force termination. For WebSockets, large file uploads, or long-lived connections, choose the grace timeout based on actual workloads.

If a wrapper holds PID 1 without `exec` or signal forwarding, `SIGHUP`/`SIGQUIT` may fail to reach Nginx as intended. Inspect the main process rather than just adding `daemon off` to the command.

## 10. Logs and Troubleshooting

In traditional installations, Nginx typically writes `access_log` and `error_log` to files. Container runtimes collect stdout/stderr so operators can use `docker logs` or centralized logging systems.

Official Nginx images typically preconfigure log paths as symlinks to stdout/stderr. In custom configurations you can specify explicitly:

```nginx
access_log /dev/stdout;
error_log  /dev/stderr warn;
```

**`daemon off` does not automatically redirect logs to stdout/stderr**: it only changes foreground execution state. If an image or config writes logs to another file, `docker logs` may show no access logs even while Nginx is handling requests.

Inspection tools:

```bash
docker compose ps
docker compose logs --tail 100 proxy
docker compose exec proxy nginx -t
docker compose exec proxy nginx -T
docker compose exec proxy sh -c 'cat /proc/1/comm'
```

On Linux, `/proc/1/comm` shows the process name of PID 1 inside the container's PID namespace. If it is `nginx`, the master usually holds the main process role; if it is `sh` or a supervisor, check signal forwarding.

| Symptom | Check First | Common Causes |
| --- | --- | --- |
| Container exits immediately | `docker ps -a`, exit code, `docker logs` | Daemonized, config error, port/permission/TLS file issue |
| Running yet `curl` fails | Port mapping, `listen`, host firewall | Bound to wrong host/port, Nginx not listening on expected port |
| `502 Bad Gateway` when proxying | Proxy logs and backend state | Wrong service name, IP, port, protocol, or backend not ready |
| `504 Gateway Timeout` | Upstream latency and timeouts | Slow backend or network failing to finish exchange |
| `nginx -t` fails | Reported file and line message | Directive in wrong context, missing file/volume, insufficient permissions |
| `docker logs` shows no requests | `access_log`, stdout/stderr, log driver | Logging disabled or writing to a separate file |
| Reload does not change behavior | `nginx -T`, mounted file, container receiving traffic | File inode replaced, reload failed, or requests hitting a different container |
| Cannot reach backend via `127.0.0.1` | Proxy's network namespace | Loopback points to proxy itself, not backend |

Minimal images may omit `curl`, `ss`, `ps`, or `ping`; missing tools do not mean the service is broken. You can run a diagnostic container on the same network when permitted, or run checks from the host.

## 11. Volumes, Permissions, TLS, and Advanced Features

### Filesystem and Persistent Data

When a container is deleted and recreated, data written to the container's writable layer can be lost. Therefore:

- Bake static assets into the image or attach volumes/bind mounts to the appropriate `root` directory.
- Use a volume for `proxy_cache_path` if you want on-disk cache preserved across container recreations.
- Mount configurations and certificates in a controlled manner; do not bake private keys into public images.
- Grant proper permissions on cache, temp, log, and certificate directories for the user Nginx actually runs as.

`daemon off` **does not manage cache persistence**. The cache manager and loader belong to Nginx's disk caching mechanism, whereas whether data survives container recreation depends on filesystems/volumes.

### Ports and Execution Privileges

Port mapping `-p 8080:80` means the host receives on 8080 while **Nginx must still `listen 80` inside the container**. If you change it to `listen 8080;`, update port publishing accordingly.

Non-root images or configurations may require Nginx to listen on an unprivileged port such as 8080 and move PID/cache/temp paths where that user has write access. Running as a non-root user while retaining settings that require root privileges can cause startup failures. On Linux, rules for ports below 1024 also depend on capabilities and kernel/runtime settings, so verify in the target environment.

Do not mount the Docker socket into ordinary Nginx containers. If dynamic templating or secrets management is needed, prefer mechanisms provided by the deployment platform and restrict access privileges.

### TLS, Upstreams, and Multiple Containers

If Nginx performs TLS termination, it needs `listen 443 ssl;`, certificate and private key readable inside the container, plus matching port mapping/firewall 443 rules. If TLS terminates at an upstream load balancer/CDN, Nginx may receive HTTP or HTTPS depending on architecture. Trust headers like `X-Forwarded-Proto`/`X-Forwarded-For` only from explicitly identified trusted proxies.

When load balancing across multiple backend containers, Nginx uses `upstream`/`proxy_pass`, while requiring designs for backend IP changes, retries, and health checks. For WebSocket, the proxy must handle Upgrade headers and long timeouts; for gRPC, HTTP/2 and `grpc_pass` are needed per protocol design. Shared memory zones for `limit_req` are maintained per Nginx instance: multiple replicas do not automatically share counters.

These features operate independently of whether Nginx daemonizes; `daemon off` is a process lifecycle setting, not a load balancing, authorization, or caching mechanism.

## 12. Scenario Exercises

**Scenario 1 — Detached vs. foreground.** You run `docker run -d nginx:stable-alpine`. Do you need to enable `daemon on` so Nginx "runs in the background"?

*Suggested answer:* No. Docker `-d` only detaches the CLI from your terminal. Nginx stays in the foreground inside the container thanks to `daemon off`.

**Scenario 2 — Container exits immediately.** A custom image has `CMD ["nginx"]`; the container becomes `exited` seconds later. Provide two inspection steps and one fix.

*Suggested answer:* Check logs/exit code and `nginx -t` to rule out config errors. If Nginx is daemonizing, switch to exec-form `CMD ["nginx", "-g", "daemon off;"]`; confirm the entrypoint uses `exec`.

**Scenario 3 — `daemon off` is set, yet signals still do not reach Nginx.** The entrypoint runs a shell wrapper that starts Nginx. Explain the issue.

*Suggested answer:* Foreground Nginx is not necessarily PID 1. If the wrapper neither uses `exec` nor forwards signals, the runtime may only send signals to the shell. Fix the wrapper with `exec nginx -g 'daemon off;'` or use a suitable init/supervisor.

**Scenario 4 — Wrong upstream address.** `proxy_pass http://127.0.0.1:3000;` in the `proxy` service returns `502`, while the backend runs on the `api` service in Compose.

*Suggested answer:* The proxy's loopback differs from the backend. Try `proxy_pass http://api:3000;` when both services share a network and the backend actually listens on port 3000. Check DNS, port, and logs.

**Scenario 5 — Website reachable only from the host.** With mapping `127.0.0.1:8080:80`, another machine cannot reach `http://host-ip:8080`.

*Suggested answer:* The host only publishes on its loopback interface, suited for a local lab. To expose publicly, redesign bind addresses, firewall, TLS, and access controls per deployment requirements.

**Scenario 6 — Reload shows no new configuration.** You edit `default.conf` on the host, run `nginx -s reload` successfully, yet responses do not change.

*Suggested answer:* Use `nginx -T` to inspect what Nginx actually loaded; check whether the bind mount still points to an old file inode replaced by the editor, whether the right container receives traffic, and whether caching keeps responses unchanged.

**Scenario 7 — Empty logs.** The container is `running` and HTTP returns `200`, yet `docker logs` shows no access logs.

*Suggested answer:* Check whether `access_log` is disabled and whether logs write to stdout/stderr. `daemon off` does not configure logging by itself.

## 13. Key Takeaways

1. **`daemon off` keeps the Nginx master in the foreground** so the container runtime does not mistakenly think the app exited due to daemonization.
2. **`docker run -d` only detaches the terminal**, and does not conflict with foreground execution inside the container.
3. **`exec` and PID 1** let Nginx receive signals and return proper exit codes; `daemon off` alone cannot fix a broken wrapper.
4. **Host ports, container ports, and internal DNS** govern which backend Nginx connects to. `127.0.0.1` inside the proxy container is the proxy container itself.
5. **Logging, volumes, TLS, caching, WebSocket, gRPC, and security** must be configured per real requirements; these features are not enabled merely by `daemon off`.

### Official References

- [NGINX — Core module: `daemon`](https://nginx.org/en/docs/ngx_core_module.html#daemon).
- [NGINX — Controlling nginx (signals)](https://nginx.org/en/docs/control.html).
- [Docker — Dockerfile reference: CMD and ENTRYPOINT](https://docs.docker.com/reference/dockerfile/).
- [Docker — Publishing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/).
- [Docker — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/).
