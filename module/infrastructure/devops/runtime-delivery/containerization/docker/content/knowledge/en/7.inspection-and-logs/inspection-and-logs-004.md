# Running Diagnostic Commands with `docker exec`

When a container is running yet the application returns errors, operators need to know which processes are active, which config files are loaded, whether the service listens on the expected port, and whether data is mounted at the right path. **`docker exec`** lets you run a **new process inside a running container**, using that container's runtime environment for direct inspection. It is an essential tool during the observation and diagnostics phase of Docker Engine operations.

This lesson belongs to the **Inspection and Logs** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Knowing how to run inspection commands supports working with images, containers, networks, volumes, Dockerfiles, BuildKit, and Compose, while verifying configuration, permissions, resource limits, deployment issues, and operational fault symptoms. Examples focus on **Linux containers** and use clearly named test resources only.

## 1. What Does `docker exec` Actually Do?

Basic syntax:

```bash
docker exec [OPTIONS] CONTAINER COMMAND [ARG...]
```

The Docker CLI sends a request to the **currently selected Docker Engine**. The Engine coordinates with the container runtime to launch an additional process **inside the container's namespaces, filesystem, and runtime context**. That process shares the relevant execution environment, without replacing the main process and without creating a new container.

```mermaid
flowchart LR
    CLI["Docker CLI: docker exec"] --> ENG["Docker Engine"]
    ENG --> RT["Container runtime"]
    RT --> MAIN["Running container"]
    MAIN --> P1["Main process / PID 1"]
    MAIN --> P2["New process: COMMAND"]
    MAIN --> FS["Filesystem and mounts"]
    MAIN --> NET["Network namespace"]
    P2 --- FS
    P2 --- NET
```

For example, an Nginx container has a main process serving HTTP. `docker exec` can launch `nginx -t` to test configuration syntax while the main Nginx server continues serving traffic.

```bash
docker exec web nginx -t
```

This command assumes a **running** container named `web` and an image containing the `nginx` binary.

**Tools to distinguish:**

| Tool | Target and Mechanism | When to Use |
| --- | --- | --- |
| `docker exec` | Starts an additional process inside a running container | Inspecting files, processes, DNS, app configuration |
| `docker run` | Creates and runs a **new container** from an image | Testing an image, creating an isolated environment |
| `docker start` | Starts an already-created container that is stopped | Bringing an existing container back to running state |
| `docker attach` | Attaches terminal to standard streams of the main/existing container process | Directly observing or interacting with the existing process |
| `docker logs` | Reads output stored or exposed by the logging driver | Viewing stdout/stderr history of the container |
| `docker inspect` | Reads metadata and configuration recorded by Docker Engine | Checking mounts, network, image ID, environment, state |
| `docker top` | Lists container processes from Docker/host view | Inspecting processes even when the image lacks `ps` |

`docker exec` **does not re-run the image's `ENTRYPOINT`/`CMD`**. It only executes the specified command as a new process. That process can run only while the container remains active; if the container's main process exits and the container stops, the `exec` session no longer has a live environment to continue.

## 2. Selecting the Right Container Before Executing

A single Docker CLI can target a local Engine or a remote Engine via context. A container name like `api` might exist on multiple Engines. Therefore, before running diagnostic commands, verify the **daemon, container, and state**:

```bash
docker context show
docker ps
docker ps -a
docker inspect --format \
  'name={{.Name}} id={{.Id}} status={{.State.Status}}' \
  web
```

`docker ps` lists only running containers, whereas `docker ps -a` includes stopped ones. `docker exec` requires the container to be in a state capable of running a new process, normally `running`; containers that are `exited`, `created`, `dead`, or `paused` cannot be inspected like a normally running container.

To target a remote Engine for a single command:

```bash
docker --context staging ps
docker --context staging exec web nginx -t
```

The `staging` context name is illustrative; it must exist and point to an authorized Engine. `docker exec` executes the command **on the target daemon/container**, not locally on your laptop. Consequently, files, networking, mount paths, and binaries inside the target container may differ completely from the CLI host.

Avoid calling `docker exec` merely to retrieve metadata already exposed by `docker inspect`; checking configuration first often eliminates unnecessary commands inside the container.

## 3. Interactive Mode: `-i`, `-t`, and `-it`

Two common flags:

- `-i` or `--interactive`: keeps **stdin** open so input can be sent to the process.
- `-t` or `--tty`: allocates a **pseudo-TTY** for the process.
- `-it`: combines both, typically used to open an interactive shell inside the container.

Examples:

```bash
# Open an interactive shell in a container that has /bin/sh
docker exec -it web sh

# Same goal when the image includes Bash
docker exec -it web bash
```

`bash` is **not always present**. Minimal Alpine-based images usually include `sh` without `bash`; distroless or `scratch` images may contain no shell at all.

| Invocation | Suitable Scenario | Characteristics |
| --- | --- | --- |
| `docker exec web ls /` | One-off command requiring no input | No TTY allocated; script-friendly |
| `docker exec -i web sh` | Piping commands/scripts via stdin | Keeps stdin open without allocating a TTY |
| `docker exec -t web ...` | Program requires a TTY without interactive stdin | May fail if the caller environment has no terminal |
| `docker exec -it web sh` | Operator interacting manually through a shell | Type commands and see results interactively |
| `docker exec -d web COMMAND` | Run the new process detached in the background | Does not wait for or directly stream output like normal commands |

**In CI/CD or log-capture pipelines**, avoid `-t` unless a terminal is genuinely needed: a pseudo-TTY can alter output formatting, merge stdout/stderr, and fail with `the input device is not a TTY` in non-interactive runners.

Inside a shell, run `exit` to terminate the **newly spawned shell**, not the entire container:

```sh
exit
```

Do not confuse this with `docker attach`: with `attach`, you connect to the existing main container process, so typing control sequences or sending signals may affect the main process depending on terminal and Docker CLI settings.

## 4. Lab: Inspecting Nginx with `docker exec`

The exercise below creates a dedicated Nginx container solely for practice, then uses `exec` to inspect the service, config files, and internal network connectivity.

**Prerequisites:** Docker Engine or Docker Desktop supporting Linux containers, CLI access, and ability to pull `nginx:alpine`. Before starting, verify no important container is already named `exec-lab`.

### Step 1. Create the Container

```bash
docker run -d \
  --name exec-lab \
  nginx:alpine

docker ps --filter "name=^/exec-lab$"
```

`-p` is unnecessary because we will test HTTP connectivity **from inside the container**; this example publishes no host ports. `nginx:alpine` includes Nginx, BusyBox, and `sh`, which fit the lab steps. Contents may vary slightly by image tag and version pulled.

### Step 2. List Running Processes

```bash
docker exec exec-lab ps
docker top exec-lab
```

The first command runs `ps` **inside the container**, showing PIDs from its own namespace. The second asks Docker Engine to list container processes; output numbering and columns may differ and do not depend on `ps` existing in the image. Use both when debugging to distinguish the main Nginx process from workers.

### Step 3. Inspect Nginx Files and Configuration

```bash
docker exec exec-lab ls -l /etc/nginx
docker exec exec-lab nginx -t
docker exec exec-lab cat /etc/nginx/nginx.conf
```

`nginx -t` validates configuration syntax and access to referenced files; a successful check **only proves the configuration test passed**, not that external clients can reach the service.

Exercise caution before printing full production config files: some files contain credentials or sensitive paths. In real operations, read only what you need and avoid pasting sensitive contents into shared logs.

### Step 4. Test HTTP from Inside

```bash
docker exec exec-lab wget -qO- http://127.0.0.1:80/
```

This sends an HTTP request from the **container's network namespace** to Nginx listening internally. Receiving the default HTML confirms Nginx serves HTTP on the container's loopback interface.

**Do not conclude** that external users on the host can reach the site: this lab has not published any `-p` ports, and external reachability still depends on Docker networks, DNS, routing, firewalls, and reverse proxies.

### Step 5. Open a Shell for Manual Inspection

```bash
docker exec -it exec-lab sh
```

Inside the shell:

```sh
pwd
id
ls -l /usr/share/nginx/html
exit
```

`exit` closes only the shell you opened. Verify the container is still running:

```bash
docker ps --filter "name=^/exec-lab$"
```

### Step 6. Clean Up

```bash
docker stop exec-lab
docker rm exec-lab
```

Stop with graceful timeout and remove **only the test container**. Never run bulk-removal commands with broad filters on hosts running real services.

## 5. Changing User, Working Directory, and Environment Variables for a Single Command

`docker exec` offers options that modify the **context of the inspection process**, not the configuration of the entire container.

### 5.1. `--user` or `-u`

By default, an `exec` process runs as the user Docker configured for the container unless overridden. You can specify a UID, username, or `UID:GID`:

```bash
# Observe the default identity of an inspection process
docker exec exec-lab id

# Specify root explicitly for the inspection command
docker exec --user 0 exec-lab id
```

The second example merely demonstrates how the flag works and is **not a recommendation to escalate privileges casually in production**. Even when the main process runs non-root, anyone authorized to control the Docker daemon can often perform privileged operations inside containers. Actual effective permissions still depend on user namespaces, capabilities, filesystem permissions, seccomp, and runtime settings.

If you are checking application file permissions, test with the UID/GID the application actually uses. Running diagnostic commands as UID 0 can mask permission errors hit by the application process.

### 5.2. `--workdir` or `-w`

Sets the initial working directory for the new process:

```bash
docker exec --workdir /usr/share/nginx/html exec-lab pwd
docker exec -w /usr/share/nginx/html exec-lab ls -l
```

The path must exist and be accessible to the process. This option does not change the working directory of the running Nginx process; it affects only the `pwd`/`ls` process launched by `exec`.

### 5.3. `--env` or `-e`

Sets additional or overridden environment variables **for the new process**:

```bash
docker exec --env DIAG_MODE=1 exec-lab printenv DIAG_MODE
```

Expected output is `1`. `DIAG_MODE` is not injected back into the main Nginx process and does not alter the container's creation-time environment variables.

In supporting Docker CLI versions, `--env-file` can also pass variables to an exec process. Whether using `-e` or env files, never pass passwords or tokens directly in commands recorded in shell history or monitoring tools when proper secret management exists.

### 5.4. Which Command Owns Which Flags?

```bash
docker exec --user 0 --workdir /tmp --env DEBUG=1 exec-lab sh
```

Here `--user`, `--workdir`, and `--env` are parsed by the Docker CLI **before the container name**. `sh` after the container name is the **program inside the container**. These flags do not alter the user, working directory, or environment of the Docker daemon or the container as a whole.

Do not place Docker CLI flags after the program name expecting the CLI to apply them to the Engine; they will instead be passed as arguments to the target program.

## 6. When You Need Pipes, Redirection, or Command Chains

The Docker CLI does not automatically provide a shell to interpret `|`, `>`, or `&&` inside the container. For example:

```bash
docker exec exec-lab ps
```

executes a program directly. If you add a pipe on your host terminal:

```bash
docker exec exec-lab ps | grep nginx
```

then `grep` runs **on the host** (assuming the host has `grep`), while `ps` runs in the container. That works for filtering output, but be aware of the execution boundary.

To run pipes and redirection **inside the container**, invoke a shell inside the container:

```bash
docker exec exec-lab sh -c 'ps | grep nginx'
docker exec exec-lab sh -c 'ls -l /etc/nginx > /tmp/nginx-files.txt'
docker exec exec-lab cat /tmp/nginx-files.txt
```

These commands assume the image contains `sh` and `grep`. The redirect writes `/tmp/nginx-files.txt` to the **container's writable filesystem**; the file persists across `stop/start` of that container, but is not guaranteed to survive container deletion and recreation unless placed on a volume or bind mount.

Quoting rules differ across Bash, PowerShell, and Windows CMD. When writing cross-platform automation scripts, clearly identify which shell layer interprets special characters (host vs. container) and test quoting—especially around `$`, single/double quotes, and paths with spaces.

**Note:** using `docker exec` to modify files in a running container should only be an intentional diagnostic step. Manual config edits inside a container can disappear when recreated and cause production to drift from approved Dockerfiles, Compose files, or IaC.

## 7. `docker exec` for Inspecting Processes, Networking, and Volumes

Beyond Nginx, the commands below illustrate common inspection groups; replace `CONTAINER` with a real ID/name and confirm the image includes the binary.

| Goal | Example | How to Interpret |
| --- | --- | --- |
| Check current user | `docker exec CONTAINER id` | UID/GID of the inspection process; does not prove every process's identity |
| Process list | `docker exec CONTAINER ps` | PIDs visible from inside the container |
| Check hostname | `docker exec CONTAINER hostname` | Hostname in the container's UTS namespace |
| View DNS resolvers | `docker exec CONTAINER cat /etc/resolv.conf` | Resolver config read by container processes |
| View mount info | `docker exec CONTAINER cat /proc/self/mountinfo` | Mounts seen by the new process |
| View UID mapping | `docker exec CONTAINER cat /proc/self/uid_map` | Identity mapping of the process |
| Inspect data directory | `docker exec CONTAINER ls -ld /data` | Permissions/visibility of `/data` |
| Test internal endpoint | `docker exec CONTAINER wget -qO- http://127.0.0.1:8080/` | Whether the app responds on loopback/port inside the container (if `wget` exists) |
| View cgroup | `docker exec CONTAINER cat /proc/self/cgroup` | Cgroup path visible, not a full report of all limits |

Network diagnostics require separating two directions:

- **Inside the container:** requests to container `127.0.0.1` verify internal listeners; querying service names verifies DNS across containers on the right Docker network.
- **From the host or outside:** inspect published ports, firewalls, routes, proxies, and load balancers. Use `docker port CONTAINER`, `docker inspect`, or host network tools; `docker exec` alone is insufficient.

Volume checks follow the same rule: `docker exec ... ls /data` only proves the container sees that path. To know whether it is a **named volume, bind mount, or container writable layer**, verify:

```bash
docker inspect --format '{{json .Mounts}}' CONTAINER
```

Volume permission errors can involve UID/GID, mount options, rootless/user namespaces, LSM policies, and host filesystem types.

## 8. Minimal Containers Without a Shell or Diagnostic Tools

A common error:

```text
exec: "bash": executable file not found in $PATH
```

This may simply mean the image **does not include Bash**. Try `sh` when appropriate:

```bash
docker exec -it CONTAINER sh
```

However, many production images deliberately omit shells, package managers, and utilities like `ps`, `curl`, or `wget` to reduce maintenance footprint and attack surface. Avoid modifying production images solely to add diagnostic tools when lower-impact options exist.

Alternatives depending on the environment:

1. **Prefer external observation:** `docker inspect`, `docker logs`, `docker top`, `docker stats`, `docker events`, healthchecks, and telemetry.
2. **Execute binaries already in the image:** if the image has no shell but ships an application binary with a status/check subcommand, run `docker exec CONTAINER /path/to/app healthcheck`.
3. **Debug with platform-supported tooling:** some Docker environments offer `docker debug` or dedicated debug utilities with their own toolset; check support, permissions, and policies before use.
4. **Reproduce in an equivalent debug environment:** spin up a test container from an appropriate image or staging environment with diagnostic tools, avoiding unnecessary access to sensitive data.

You cannot `docker exec` a program that **does not exist in the container filesystem/runtime**; the Docker CLI does not automatically download or install binaries. `docker exec -it ... bash` failing does not mean Docker Engine or namespaces are broken.

## 9. Limits and Risks of Using `docker exec`

`docker exec` is powerful, yet it has real operational impact on a running application. A command meant only as a check can consume CPU, memory, file descriptors, or DB connections, or mutate state.

### 9.1. Diagnostic Commands Consume the Container's Resources

An additional process typically runs within the container's resource controls. Running `find` across a massive directory tree, `grep` over multi-gigabyte log files, or a tool spawning child processes can spike CPU/memory, cause timeouts, or hit cgroup limits. During an OOM investigation, avoid launching heavy debug tools inside a container already starved for memory.

### 9.2. Do Not Escalate Privileges by Default

`docker exec --privileged` can alter privilege boundaries for the exec process when supported by the runtime; `docker exec -u 0` requests running as root UID inside the container. Never use these as your first diagnostic step. Start with read-only commands under the application's own user and verify the permissions granted to the container.

Users with access to the Docker daemon can control containers, read mounts, or affect the host when the daemon runs privileged without restrictions; therefore, **permission to run `docker exec` must be governed as sensitive administrative access**.

### 9.3. Do Not Treat Containers as Servers for Persistent Manual Edits

Changes made via `docker exec`, such as editing a config file in the writable layer, are not reflected in the Dockerfile, Compose file, or source image. When the container is deleted or recreated, manual fixes vanish. For permanent fixes, update source code or managed configuration, rebuild the image when needed, and deploy through your standard pipeline.

Volume data has an independent lifecycle and can be permanently altered if `exec` writes into a mount. Reading or writing production volumes should follow backup and access-control procedures.

### 9.4. An Empty Success Does Not Prove Service Health

`docker exec CONTAINER true` exiting `0` proves only that `/bin/true` can run in that container. It does not prove the API serves requests, the database is healthy, or the service is ready behind a load balancer. Combine healthchecks, application logs, readiness endpoints, and metrics.

## 10. Troubleshooting Common Errors

| Symptom / Error | Possible Cause | Where to Check |
| --- | --- | --- |
| `container ... is not running` | Container `exited`, never started, or is restarting | `docker ps -a`, `docker inspect .State`, `docker logs` |
| `Container ... is paused` | Container processes are frozen | Check status; `docker unpause` if authorized, then inspect |
| `executable file not found in $PATH` | Missing binary or command not in `PATH` | Inspect image contents and available tools; use full path if valid |
| `bash: not found` or similar | Minimal image only has `sh` or no shell at all | Try `sh`, run binary directly, or use external debug tools |
| `permission denied` reading a file | Executing user lacks permissions, read-only mount, or LSM restriction | `id`, file permissions, `.Mounts`, `--user`, security profile |
| `the input device is not a TTY` | Running `-t` in CI/pipeline without a compatible terminal | Omit `-t` when interactive terminal is not needed |
| Command inside `exec` exits non-zero | In-container tool failed, not necessarily a Docker Engine failure | Read stderr, exit code, and meaning from that tool |
| `docker exec` hangs | Command waiting on stdin, I/O, network, or resources | Check `-i`, main command, `docker stats`, tool timeouts, logs |
| Command ran on the wrong container | Wrong Docker context/Engine or container name | `docker context show`, `docker ps`, inspect ID |
| HTTP check succeeds inside container, fails from host | Port not published, firewall, route, proxy, or listener address | Check `docker port`, `docker inspect`, networking, host test |
| `docker exec` cannot see expected data | Wrong path, volume unmounted, permissions, or wrong environment | Inspect `.Mounts`, `pwd`, `ls`, UID/GID, context |
| Main process exits during `exec` | Secondary process lifecycle depends on container staying alive | Inspect exit code, `docker events`, and PID 1 logs |

### Checking Command Exit Codes

Non-interactive commands return the exit code of the program executed inside the container:

```bash
docker exec exec-lab nginx -t
```

In Bash, check `echo $?` immediately afterward; in PowerShell, check `$LASTEXITCODE`. A non-zero exit code can come from an application/syntax/permission failure or a failure to spawn the process inside the container; read the error message to distinguish them.

When using `-d`, Docker detaches the process, so you do not get synchronous stdout/stderr or the program's exit code as in normal foreground execution. For health checks and automation requiring clear results, prefer non-detached mode.

## 11. `docker exec` in Docker Compose

Compose manages containers by **project** and **service name**. To run an inspection command on a service:

```bash
docker compose ps
docker compose exec web nginx -t
```

This assumes the Compose project is running and has an Nginx service named `web`. In Compose, you reference the **service** rather than the generated container name.

Interface differences:

- `docker exec` targets a specific container by ID or name.
- `docker compose exec` resolves the container for a service in the active Compose project.
- In many Compose versions, `docker compose exec` **allocates a TTY by default**; pass `-T` to disable TTY allocation in scripts/CI when needed.
- If a service has multiple replicas, `--index` selects a specific instance depending on your Compose version.

Examples:

```bash
docker compose exec -T web nginx -t
docker compose exec -T web cat /etc/nginx/nginx.conf
```

Run this only when the service exists and is running; `docker compose exec` does not create or start a stopped service. When Compose config changes, `exec` does not update existing containers; run `docker compose up` as appropriate to recreate the service if needed.

With a remote Docker context, both `docker exec` and Compose exec operate against the **selected Docker Engine**. Always verify the endpoint before touching staging or production environments.

## 12. Diagnostic Workflow for a Failing Container

Suppose a web app returns HTTP 502 from a reverse proxy while Docker reports the container as `running`. A low-impact investigation sequence gathers evidence safely:

```mermaid
flowchart TD
    A["Verify Docker context and container ID"] --> B["docker ps / inspect: status, image, mounts, network"]
    B --> C["docker logs: application errors and timestamps"]
    C --> D{"Can commands run inside container?"}
    D -->|Yes| E["docker exec: processes, config, listeners, DNS, files"]
    D -->|No| F["docker top / stats / inspect / telemetry"]
    E --> G["Test internal endpoint; cross-check host and proxy"]
    F --> G
    G --> H["Identify root cause, fix source config, and redeploy"]
```

How to apply it:

1. **Confirm target:** `docker context show`, `docker ps`, container ID, and environment.
2. **Inspect state:** `docker inspect` to verify `running` status, exit code, health, published ports, networks, and mounts.
3. **Read logs:** `docker logs --timestamps --tail 100 CONTAINER` if supported by the logging driver.
4. **Inspect from inside:** `docker exec CONTAINER ...` using read-only commands such as `ps`, `id`, `nginx -t`, `cat /etc/resolv.conf`, or a localhost probe if available.
5. **Cross-check externally:** check networking, routing, port publishing, reverse proxies, certificates, or dependencies according to the architecture.
6. **Remediate under change control:** fix the Dockerfile, Compose file, config, or upstream dependency; recreate containers when image/runtime changes are needed instead of patching manually via `exec`.
7. **Verify after fix:** healthchecks, logs, metrics, real requests, and resource usage.

`docker exec` gives you a view **directly inside the container**, but it does not replace observing the system from the Engine, host, and end-user perspectives.

## 13. Knowledge Check

1. How does `docker exec` differ from `docker run` and `docker attach`?
2. Why can `docker exec CONTAINER sh` fail even when the container is running normally?
3. What do `-i`, `-t`, and `-it` mean? Why shouldn't `-it` always be used in CI?
4. Does `docker exec --user 0 CONTAINER id` switch the container's main process to root?
5. What scope of the container do `--workdir` and `--env` affect?
6. In `docker exec CONTAINER ps | grep nginx`, does `grep` execute on the host or inside the container? How do you run the pipe inside?
7. Does a successful `http://127.0.0.1:80` request via `docker exec` prove that external hosts can reach Nginx?
8. Is `docker exec CONTAINER ls /data` enough to prove `/data` is backed by a named volume? What else should you check?
9. Why can editing a config file via `docker exec` be lost when the container is recreated?
10. When a distroless image has no shell, what other ways can you gather diagnostic information?
11. Why should you verify the Docker context/daemon before running `docker exec` in a multi-host environment?
12. In Compose, how does `docker compose exec -T web ...` differ from `docker exec` in target selection and TTY behavior?
13. If `docker exec CONTAINER true` returns `0`, can you conclude the application is completely healthy?
14. Can a heavy diagnostic command push a container past its CPU or memory limits? Why?

**Key takeaway:** `docker exec` runs **an additional process inside a running container** to inspect the filesystem, processes, network, and application configuration. Select the right Engine/container, know when `-i`/`-t` are appropriate, scope `--user`/`--workdir`/`--env` accurately, favor low-impact commands, and cross-check findings with `docker inspect`, `docker logs`, metrics, and live service behavior.
