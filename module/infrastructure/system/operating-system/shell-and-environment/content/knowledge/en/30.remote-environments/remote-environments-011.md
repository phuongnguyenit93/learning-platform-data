# Distinguishing host, container, and inner application environments

A single `echo $PATH` command can yield three different outputs depending on whether it runs in the host terminal, in a shell opened with `docker exec`, or inside the application process serving requests. Same project, same command name, yet **different processes, namespaces, filesystem views, working directories, environments, and access permissions** produce very different behavior. Knowing **"which environment am I in?"** is essential for reliable automation, especially across SSH, containers, CI, and remote systems.

The lesson **"Distinguishing host, container, and inner application environments"** belongs to the **Remote Environments** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. The module focuses on mastering shells, paths, quoting, environment variables, I/O, pipelines, exit codes, scripts, processes, and `PATH`, distinguishing Bash from PowerShell for safe, testable automation. Here we examine **environment boundaries when an application runs inside a container on a host or VM**, independent of any single language or orchestration product.

**After this lesson, you will be able to:**

- Distinguish **host OS**, **container runtime**, **container**, **application process**, and **diagnostic shell**.
- Explain why `PATH`, environment variables, working directory, PID, hostname, IP addresses, and visible paths inside can differ from outside.
- Distinguish **container images**, **container instances**, **volumes/bind mounts**, runtime config, and app-generated data.
- Understand Linux namespaces, cgroups, capabilities, UID/GID, and the gap between resource isolation and true security.
- Use SSH, Docker, and Kubernetes to **inspect the right context** without assuming every terminal shares one environment.
- Trace a request from host port, through container networking, to the application port.
- Determine configuration from shell/SSH, container specs, entrypoints, and actual environment inside the **exact process**.
- Diagnose "works on host yet fails in container", "shell sees variable yet app misses it", and "file edited yet app stays stale".
- Recognize limits of `docker exec`, `kubectl exec`, shell profiles, root inside containers, and mounted secrets.
- Perform **read-only** checks and know when explicit authorization is required before making changes.
- Design automation scripts with documented context, identity, status, output, and rollback.

## 1. What are the three distinct environment layers?

In the foundational model, three entities must be kept separate:

1. **Host:** the operating system and platform providing physical/virtual resources: CPU, RAM, kernel, network interfaces, disks, accounts, policies, and runtime.
2. **Container:** one or more processes running with **partially isolated views** of filesystem, networking, PIDs, hostname, and resources per runtime configuration. In common Linux containers, containers share the **host/VM Linux kernel** rather than booting their own kernel.
3. **Application inside the container:** the specific process executing business logic; it has its own environment, current working directory, arguments, user credentials, open file descriptors, lifetime, and application config.

A shell opened with `docker exec` or `kubectl exec` is **another process inside the same container**, **not the application process itself**. Information from that shell is useful yet does not always mirror the running app identically.

### 1.1. Mental model diagram

~~~text
Physical machine / cloud VM / node (HOST)
  |
  +-- Host kernel, filesystem, processes, networks, users, policies
  |
  +-- Container runtime / orchestration agent
        |
        +-- Container A
        |    +-- Container filesystem view + mounted files
        |    +-- Container network/PID/user context as configured
        |    +-- PID 1 / entrypoint process
        |         +-- Application process (may be PID 1 itself)
        |    +-- Optional diagnostic shell process
        |
        +-- Container B
             +-- Separate filesystem/process context
             +-- Another application / sidecar (if configured)
~~~

In Docker Desktop on macOS/Windows, the kernel-level "Linux container host" is actually a **Linux virtual machine** managed by Docker Desktop, not the Windows/macOS kernel directly. In Kubernetes, a **Pod** can hold multiple containers sharing a network namespace and select resources; the diagram shows the simpler case.

### 1.2. Systems can have more than one host layer

~~~text
User's laptop
   |
   +-- SSH -> remote Linux VM
          |
          +-- Container runtime -> Linux container
                 |
                 +-- Application process
~~~

When an operator says "on the host", clarify **which host**: the laptop, the VM reached over SSH, the Kubernetes node, or Docker Desktop's underlying Linux VM. "Host" is always relative to the **layer under discussion**.

### 1.3. "Environment" is a combination of many attributes

There is no single `ENVIRONMENT` variable holding everything. A process has:

| Component | Example |
| --- | --- |
| Executable and arguments | `/usr/local/bin/server --port 8080` |
| Process environment | `PORT=8080`, `PATH=...` |
| Current working directory | `/app` |
| Filesystem/mount view | `/app`, `/data`, `/run/secrets` |
| Network namespace | IP interfaces, routing, loopback |
| Process/IPC namespace | Visible PIDs, shared memory |
| User identity/permissions | UID/GID, Windows token, capabilities |
| Resource constraints | CPU/memory limits, open-file limits |
| Runtime/language config | JVM options, Python venv, app settings |
| Security policy | SELinux/AppArmor/seccomp, ACLs, orchestrator policies |

A diagnostic statement like "wrong environment" becomes actionable when it names **which component, which context, and which process**.

## 2. Host: bare metal, virtual machines, and nodes

In operating systems, the host is the environment managing resources and creating containers/processes. It may be **bare metal**, a **virtual machine**, or a cluster **node**.

### 2.1. The host is not necessarily the laptop where you type

~~~text
Local terminal     SSH session       Container exec shell
on laptop      ->  on remote VM   ->  inside container
~~~

Three terminal windows can show nearly identical prompts while `pwd`, `hostname`, `id`, `$HOME`, `PATH`, and files differ completely. A terminal is a **UI**, not proof of execution location.

### 2.2. What does the host OS manage?

- Kernel and system calls exposed to processes.
- Filesystem/device drivers, networking stack, and resource scheduling.
- Accounts, groups, security policies, and privileges.
- Non-containerized host processes and host-managed container processes.
- Container runtime and launcher/scheduler services where installed.

A container does not substitute for host administrator authority. When editing host files or service configs, verify exact location and permissions; **never treat `sudo` or root as the default cure for mismatched environments**.

### 2.3. Virtual machines vs. containers

| Perspective | Virtual machine (VM) | Standard Linux container |
| --- | --- | --- |
| Kernel | VM typically boots its own guest kernel | Shares the host/VM Linux kernel |
| OS userland | Isolated inside guest OS | Isolated via image filesystem and namespaces |
| Unit of execution | Guest OS with processes/services | Process group under container runtime |
| Isolation | Hypervisor and VM boundary | Namespaces/cgroups/security policies |
| Boot/entrypoint | OS boot + services | Process entrypoint/container init |
| Operational overhead | Often heavier in resources/boot time | Often leaner, though not universally |

Never assume containers are "insecure" or VMs are "always secure": actual security depends on configuration, kernel, runtime, privileges, mounts, vulnerabilities, and operations.

### 2.4. What processes does the host see?

Under standard Linux PID namespaces, the host sees container processes under **host PIDs**, whereas inside the container the same process has a **different PID**. Host and container do not share the same PID numbering.

### 2.5. "Restarting the host" has a massive blast radius

Restarting a host/VM stops all containers and services on it, unlike restarting one container or application process. When diagnosing, pick actions with the **narrowest authorized scope**, starting with read-only checks.

## 3. Container: process isolation, not a miniature VM

Standard Linux containers rely on namespaces, cgroups, mount layers, security profiles, and a runtime. Fundamentally, a container is **a way of running processes with resource boundaries and isolated views**.

### 3.1. Container image vs. container instance

- **Image:** immutable description of filesystem layers and metadata/defaults (executables, entrypoint, default env).
- **Container instance:** running/created entity instantiated from an image with runtime config: networking, mounts, env overrides, resource limits, and live state.
- **Application:** the process executing inside that instance—either the main process or a child spawned by the entrypoint.

Two instances from the **exact same image** can receive different environments, volumes, and ports, behaving differently despite sharing an image.

### 3.2. Image defaults are not the final runtime environment

~~~text
Image defaults (e.g. ENV MODE=summary)
   |
   +-- runtime configuration overrides (e.g. MODE=verbose)
         |
         +-- entrypoint/wrapper may transform environment
               |
               +-- application receives process environment
~~~

An `ENV` line in a Dockerfile does not guarantee the application reads that value: the launcher can override it, an entrypoint can change it, or the app can prioritize config files or CLI flags.

### 3.3. Not every container includes a shell

Distroless or minimal images may omit `/bin/sh`, `bash`, `ls`, `ps`, and package managers. `docker exec container sh` failing with no shell found **does not mean the container is broken**. Rely on observability, debug images, or organization-approved debug workflows.

### 3.4. Containers do not automatically isolate every namespace

Runtimes can configure host networking, host PID namespace, privileged mode, or broad host mounts. Isolation depends entirely on spec; never infer from the label "container" that filesystem/network/process namespaces are always separate.

### 3.5. Container restarts do not fix images

Files modified inside an instance's writable layer vanish when that instance is **recreated**, even if they survived simple restarts of the same instance. Durable config and data require clear separation across images, declarative runtime config, volumes, external stores, and app state.

## 4. Inner application: processes are what actually receive environment

Inside a container, the app may be PID 1 or a child of a shell/wrapper/supervisor.

~~~text
Container
  |
  +-- PID 1: /entrypoint.sh
        |
        +-- PID 7: language runtime (application)
              |
              +-- worker process
~~~

PIDs here are **illustrative only**, not real or fixed values.

### 4.1. Every process has its own environment

When created, an application receives a **copy of its launcher's environment** plus overrides. Running `export PORT=9000` in a diagnostic shell spawned **after the app started** never updates the running app's environment.

### 4.2. Applications may override or ignore environment variables

An app might read `PORT` only at startup, prefer `--port` over env, or load settings from files/remote config servers. Some re-read files per request; others read once. Thus "env looks right" never proves **effective application config**.

### 4.3. PID 1 holds special responsibilities

In Linux containers, PID 1 handles signal delivery and zombie reaping specially. If a shell wrapper fails to forward `SIGTERM` or omit `exec` where appropriate, the app may miss shutdown signals.

### 4.4. Console output is not every log source

Apps may write to stdout/stderr, container files, journald, sockets, or remote telemetry. `docker logs` reflects streams collected per the container logging driver; it does not guarantee every internal log file or sidecar log appears there.

### 4.5. "Application healthy" differs from "container running"

A living container process does not guarantee the app serves requests cleanly. Use application-level health checks, readiness/liveness probes (when available), exit codes, metrics, and functional tests.

## 5. Comparing host, container, and application process

| Question | Host / node | Container instance | Application process |
| --- | --- | --- | --- |
| Linux kernel | Owns/runs host kernel | Usually shares the same kernel | Calls kernel via API/ABI |
| Visible filesystem | Host root/mount view | Root filesystem and mounts provided by runtime | Uses current mount namespace's view |
| `PATH` | Belongs to a specific host process | Default supplied by runtime/image for container processes | Actual value received by launcher/app |
| Environment | No single shared env across all processes | Spec/image/runtime builds process env at launch | Per-process key-value map |
| Current working directory | Per process | `WORKDIR`/runtime sets default | Actual runtime CWD, changeable via `chdir` |
| PID | PID in host namespace | PID in container namespace when isolated | Own PID in active namespace |
| Network loopback | Host namespace `127.0.0.1` | Container namespace loopback when isolated | Uses app's assigned network namespace |
| Ports | Host listeners, published ports, firewalls | Container listeners and port mappings | Whether app actually binds sockets |
| Hostname | Host namespace/process hostname | Container-specific hostname if set | Value visible from UTS namespace |
| Permissions | Host accounts, groups, policies | Configured UID/GID/capabilities/namespace policy | Actual process credentials/ACLs |
| CPU / memory | Node resources and policies | Subject to cgroups/resource limits | App consumes resources within bounds |
| Persistence | Host disks/mounts per policy | Writable layer and volumes | State in memory/files/databases |
| Lifecycle | OS/node/service lifetime | Runtime/orchestrator manages instance | Entrypoint, supervisor, signals, exit |

**Important:** this table describes a typical Linux container setup and **does not claim** every runtime isolates all namespaces or that any host has a single global `PATH`/`HOME`.

### 5.1. Writing a precise diagnostic statement

Instead of: "Wrong PATH."

Say: "The node's SSH shell sees `/usr/local/bin`, yet the application process in container instance A lacks that directory in `PATH`; inspect the image/runtime config and the app's startup script."

The second statement specifies **scope**, **evidence source**, **affected target**, and **next verification step**.

### 5.2. Never use environment variables to prove kernel or privileges

`HOSTNAME`, `USER`, `HOME`, and `PATH` are process data strings. They can be spoofed or modified, while actual identity/security context is enforced by the OS. A container's runtime-assigned hostname also never proves physical node identity.

## 6. Host shell, container shell, and app process are three contexts

Distinguish who drives the *terminal* from which process runs the *command*.

~~~text
You type in a local terminal
   |
   +-- Local shell -> local command
   |
   +-- ssh user@remote -> remote shell/command
   |
   +-- docker exec <container> <program> -> new process in container context
   |
   +-- kubectl exec <pod> -c <container> -- <program>
   |                      -> new process in selected container
   |
   +-- Already-running application process -> separate state
~~~

### 6.1. Read-only example from host Bash

~~~bash
# Read-only commands for the current shell; never use as proof for other apps.
printf 'Host shell PID=%s\n' "$$"
printf 'Shell PATH=%s\n' "$PATH"
printf 'Working dir=%s\n' "$PWD"
id
uname -s
~~~

These describe **the current shell process**, not container applications. `uname -s` inside a Linux container still returns `Linux` because of the shared kernel; that is not evidence you are on the host.

### 6.2. SSH to a node differs from `exec` into a container

`ssh user@remote` starts a remote process under the SSH server's account/launcher context. `docker exec` spawns an additional process inside a container's context. If a remote node runs containers, SSH **does not enter the container automatically**.

### 6.3. Shell profiles do not apply to every application

Interactive SSH accounts may source `~/.bashrc`, whereas Docker entrypoints often execute binaries directly and services skip login shells. Variables in user profiles **do not automatically exist** inside app processes.

### 6.4. A diagnostic shell may lack application tools

An image lacking Bash, `curl`, or `ps` cannot run those tools inside the container. Installing debug packages into live production containers alters state and introduces risk; prefer logs, metrics, existing app commands, or organization-approved debug containers.

## 7. Docker `run`, `exec`, `inspect`, `logs`: which question does each answer?

These Docker commands are **syntax examples only**, not instructions to run on production machines. Verify the active Docker context/daemon, authorization, and target before querying. Read commands can expose sensitive configs or secrets in logs, so run only in permitted environments.

| Task | Command template | Meaning |
| --- | --- | --- |
| Check active context | `docker context show` | Which daemon/context Docker CLI targets |
| List running containers | `docker ps` | Status/IDs/names on selected daemon |
| Inspect container metadata | `docker inspect CONTAINER` | Runtime config/metadata; potentially sensitive |
| View runtime-collected logs | `docker logs CONTAINER` | Log streams captured per logging driver |
| Spawn a **new process** to inspect | `docker exec CONTAINER env` | Environment of the new exec process |
| Create a new instance from image | `docker run IMAGE ...` | Mutating action, not read-only diagnostics |
| Change lifecycle/restart | `docker restart CONTAINER` | Mutating lifecycle action, requires authorization |

### 7.1. `docker exec` is not "logging into the running app"

~~~bash
# Example only; do not execute without Docker authorization:
# docker exec my-container sh -c 'pwd; printf "%s\n" "$PATH"'
~~~

This spawns a **new `sh` process** in the container. It does not inspect live in-memory environment or custom working directory changes inside the running application process. If `sh` is missing from the image, it fails.

### 7.2. Which environment does an `exec` process get?

In standard Docker setups, `docker exec` spawns the new process inside the container context using the container's configured env (plus any `-e` overrides), **without copying runtime env changes made inside PID 1's memory**. If the app mutated variables in memory, an exec shell does not see them.

### 7.3. Metadata does not equal effective application config

`docker inspect` reveals environment, mounts, networking, and process settings at container creation. Yet the app may prefer CLI flags, config files, remote config, runtime state, or post-startup overrides. **A valid spec never proves the app applied those values.**

### 7.4. Limits of `docker logs`

An app writing to an internal container file without forwarding to stdout/stderr will not appear in `docker logs`. Different logging drivers also change behavior. Know the app's log sinks and any log-shipping sidecars.

### 7.5. Docker daemon/context may target another host

On developer laptops, the `docker` CLI can point to Docker Desktop's VM, a remote Docker host, or another context. Before sensitive operations, confirm daemon/context and container ID rather than assuming local terminal commands act locally.

## 8. Environment: where are variables set and when are they read?

Suppose an application expects `APP_MODE=production`:

~~~text
Developer local shell: APP_MODE=debug
        |
        +-- Docker CLI / compose / orchestration manifest
              |
              +-- Container spec: APP_MODE=production
                    |
                    +-- Entrypoint process receives production
                          |
                          +-- Application may receive production
                                |
                                +-- App may prefer --mode or config file
~~~

The question to verify is not "is `APP_MODE` set on my laptop?", but **what does the actual app process receive and what is its configuration precedence contract?**

### 8.1. Dockerfile `ENV` only provides defaults

An image may declare:

~~~dockerfile
# Illustrative image design; do not build in this lab.
ENV APP_MODE=summary
WORKDIR /app
~~~

At container creation, runtime can override `APP_MODE`, and the entrypoint can modify it further. `WORKDIR` sets a default working directory, yet the app can still `chdir` or be overridden by the launcher.

### 8.2. Runtime environment differs from local shell variables

~~~bash
# Illustrative syntax only; never run without a trusted image:
# docker run --rm --env APP_MODE=production IMAGE
~~~

This supplies **environment at container creation**. Having `APP_MODE` on the host shell does not guarantee the container gets it; `--env APP_MODE` (copying from client env if supported) and `--env APP_MODE=value` (explicit assignment) have distinct semantics—verify your CLI version.

### 8.3. Diagnostic shells edit their own env, not the running app's

~~~sh
# If authorized to open a shell inside the container:
APP_MODE=debug
export APP_MODE
# Only this shell and subsequent children see the new value.
~~~

Running PID 1/application processes **never update automatically**. Orchestrators apply new config via **lifecycle restarts/recreations**.

### 8.4. Having an env key does not prove the app reads it

One app reads `APP_MODE`, another reads `MODE`, `--mode`, or `settings.json`. There is no universal naming standard. Check the app's contract, inspect effective config, and record source precedence.

### 8.5. Never dump full environments to debug secrets

`env`, `printenv`, `Get-ChildItem Env:`, or `docker inspect` can expose tokens. In production environments, check only specific required key names, report **present/absent** or non-sensitive metadata where possible, and obey access/logging policies.

## 9. `PATH` and executables: working on the host does not mean present in the container

`PATH` is process data used for command lookup per runtime/shell rules. Host, container, and app can all hold different `PATH` values.

### 9.1. Why does a command work on the host yet report not found in a container?

- Binary installed on the host yet **absent from the image**.
- Binary exists in the image yet sits outside the process's `PATH`.
- Executable path is right yet dynamic libraries or interpreter are missing.
- File lacks execute permissions or mount enforces `noexec`.
- Architecture/ABI mismatch (incompatible image/app/platform).
- Container user lacks read/execute rights on directory or file.
- Command was a host shell builtin or alias, **not a real binary** in the image.

### 9.2. Bash aliases do not enter containers

~~~bash
# Host interactive shell might have:
alias mytool='/home/user/bin/mytool'
~~~

Aliases belong only to that shell instance. They do not enter exported environment, cross the Docker CLI, or materialize `mytool` inside containers.

### 9.3. `PATH` affects security

If a privileged app/container searches a directory writable by untrusted users first, a counterfeit binary can be executed. Use absolute trusted paths for sensitive commands, enforce image digests/signatures per policy, and minimize privileges.

### 9.4. Containers may lack package managers entirely

Distroless images may contain only the runtime/app and its libraries. Never demand `apt install` inside running production containers to "fix PATH" without considering build pipelines, reproducibility, and security. Fix it cleanly in managed image builds/configs.

### 9.5. Windows, WSL, and Linux containers use different `PATH` syntax

Windows `PATH` separates entries with `;`, Linux with `:`. `C:\Tools` is a Windows path and never turns automatically into `/usr/bin` or `/mnt/c/Tools`. WSL/interop may translate paths under specific config, yet never assume all processes share path syntax.

## 10. Filesystem: three identical path strings can be three different files

`/app/config.json` is just **a string**. Which file it resolves to depends on the process's **filesystem view** and working directory.

~~~text
HOST:
  /srv/project/config.json

CONTAINER A:
  /app/config.json          (in image or volume)
  /data                     (volume mount)

CONTAINER B:
  /app/config.json          (different instance, possibly different contents)
~~~

Editing `/srv/project/config.json` on the host updates what the container sees **only if a matching mount/sync exists** and the app reloads appropriately.

### 10.1. Image layers, writable layers, bind mounts, and volumes

| Storage type | Basic behavior | Watch out for |
| --- | --- | --- |
| Image layers | Built/pulled with the image | Rebuild/redeploy to update baseline |
| Instance writable layer | Per-instance changes via storage driver | Lost when instance is recreated |
| Bind mount | Maps host path into container | Direct host resource access; permission coupling |
| Named volume | Runtime-managed persistent storage | Lifecycle independent of container; backup policies needed |
| tmpfs/ephemeral mount | Lifecycle-scoped temporary contents | Lost on stop/recreate |
| External DB/object storage | Outside container filesystem | Needs separate auth/network/consistency |

### 10.2. Bind mounts are not one-time file copies

Bind-mounting a host directory into `/app/config` shares the underlying filesystem view. Still, **file-watch events, atomic replacements, caching, and app reload behavior** depend on OS, runtime, and app. Never assume edits reflect instantaneously inside the app.

### 10.3. Mounts can shadow image contents

An image contains `/app/defaults.json`, yet runtime mounts a directory onto `/app`. Image contents at that path are **hidden from the container process** by the mount. Inspecting the image vs. inspecting the running instance will show different files.

### 10.4. Container files do not automatically exist at the same path on the host

`/var/log/app.log` inside a container does not guarantee `/var/log/app.log` exists on the host. Verify mount sources/destinations or logging mechanisms. Never modify host files assuming identical paths refer to container files.

### 10.5. Relative paths and working directories

An image may declare `WORKDIR /app`, runtime can override it, and the app can call `chdir`. `./config.json` resolves against **the actual process's cwd**—neither the Dockerfile location nor a shell wrapper's path determines it.

### 10.6. Permissions on mounted files

Mounts expose resources governed by the underlying filesystem's security domain, mount options, UID/GID mappings, and ACLs. Container UID 1000 cannot automatically write to host files owned by UID 2000. Never resort to `chmod 777` by habit.

## 11. Networking: `localhost`, ports, and service addresses

A frequent error: a containerized app tries connecting to `localhost:5432` expecting a database on the host or another container.

**`localhost` means the loopback of the network namespace the process inhabits.** When a container has its own network namespace, `127.0.0.1` points back to **that container**, not the host or sibling containers.

### 11.1. Three-layer network diagram

~~~text
Client outside host
        |
        v
Host: published port 8080
        |
    NAT/proxy/routing according to runtime
        |
        v
Container: app listens at 0.0.0.0:3000
        |
        v
Application process accepts connection
~~~

A container can `EXPOSE 3000` in its image yet have **no published host port**. `EXPOSE` is metadata/intent; it does not automatically open external host access.

### 11.2. Binding `127.0.0.1` vs. `0.0.0.0`

- App binds `127.0.0.1:3000`: normally accepts loopback traffic solely within its own network namespace.
- App binds `0.0.0.0:3000`: listens on all available IPv4 interfaces inside its namespace.
- Runtime publishing, routing, and firewalls still decide whether host/remote clients can reach that listener.

Never switch bindings to `0.0.0.0` unconditionally: wider exposure increases risk. Choose bind addresses and port exposure intentionally per network policy.

### 11.3. "Container port" differs from "host port"

**Illustrative** Docker CLI example:

~~~bash
# Do not run without an authorized image and permission:
# docker run --rm -p 127.0.0.1:8080:3000 trusted-image
~~~

In standard Docker syntax, `8080` is the host published port and `3000` is the container port. Prefix `127.0.0.1` binds host IPv4 loopback in supporting setups; routing, firewalls, IPv6, and runtime settings still require verification.

### 11.4. Container-to-container communication normally uses service names

In Docker Compose/Kubernetes, DNS/service discovery lets apps reach services by **service name**. Using `localhost` to reach another container is usually a mistake—except inside a **single Kubernetes Pod**, where containers share a network namespace so `localhost` between Pod containers works. Never turn one special case into an absolute rule.

### 11.5. Host network mode changes the rules

When a container shares the host network namespace, `localhost` behaves differently than in isolated containers, and port publishing/namespace rules change per runtime/platform. Always check the active network mode before diagnosing.

### 11.6. DNS, firewalls, network policies, and applications

Connection failures can stem from an unstarted service, wrong bind interface, broken DNS, missing routes, host firewalls, Kubernetes NetworkPolicy, TLS, or credentials. Never assume "container can ping host" implies TCP application requests will succeed.

## 12. Identity and privileges: is container root equal to host root?

The answer depends on user namespaces, capabilities, runtime mode, mounts, policies, and container creation settings.

### 12.1. UID/GID is interpreted in context

A process seeing `id -u` return `0` inside a container might:

- Map via user namespaces to an unprivileged UID on the host.
- Hold only a restricted subset of Linux capabilities.
- Be blocked by seccomp, SELinux/AppArmor, mount flags, or a read-only root filesystem.
- Conversely, pose major host risk if run privileged or with sensitive host mounts.

Therefore `root inside container` neither automatically equals **full host root** nor guarantees **complete isolation**.

### 12.2. File ownership across mounts

If host files are owned by a different UID/GID than the container process, writes fail. Distinguish the **displayed numeric UID** from actual mappings, group memberships, ACLs, and policies. Running `chown` on a mount mutates host data directly; never use it as an exploratory test.

### 12.3. Running non-root reduces risk

Running apps as unprivileged users with minimal capabilities, read-only root filesystems, and minimal mounts shrinks attack surface. Still, a non-root process can still read any secret mounted/injected for it and perform network actions allowed to it.

### 12.4. Docker socket and host control

Mounting the Docker daemon socket into a container effectively grants substantial control over the Docker daemon and host depending on daemon mode/config. **Never treat that socket as harmless.** Grant access strictly per policy with filtering/authorization, never to untrusted containers.

### 12.5. SSH user differs from service account / container UID

An SSH `ops` user on the node, container UID 1000, and app service account can be three distinct identities. Being able to read a file as the SSH user **does not prove** the container app can read it.

### 12.6. OS identity differs from application authorization

A process at UID 1000 can still enforce OAuth/JWT/RBAC toward clients. OS rights and application authorization are two separate layers; a valid OS environment never replaces application authentication/authorization.

## 13. Namespaces, cgroups, and security boundaries

Standard Linux containers combine **multiple isolation mechanisms**. Knowing each type avoids misinterpreting diagnostics.

| Mechanism | What is typically isolated / limited |
| --- | --- |
| Mount namespace | Mount points / filesystem view |
| PID namespace | Visible process IDs and process tree |
| Network namespace | Network interfaces, routing tables, loopback, sockets |
| UTS namespace | Hostname / domainname |
| IPC namespace | System V IPC, POSIX message queues where supported |
| User namespace | User/group ID mappings and capability scope |
| Cgroup namespace | Cgroup path visibility |
| cgroups | Accounting/limits on CPU, memory, PIDs, resources |
| Capabilities | Fine-grained split of root privileges |
| Seccomp | System call filtering |
| SELinux/AppArmor | Mandatory access control when enabled |
| Mount flags | Read-only, `noexec`, `nosuid`, related policies |

Not every runtime enables all mechanisms identically. A container may share host PID/network, use its own cgroup namespace, or run privileged depending on its spec.

### 13.1. Namespaces do not create a new VM kernel

`uname -r` inside a Linux container reflects the underlying host/VM Linux kernel version. Never infer the container's distribution/userland from kernel version; userland might be Alpine, Debian, or distroless atop the exact same kernel.

### 13.2. CPU/memory limits are resource policies

An app querying host APIs may see total node CPU/RAM rather than cgroup limits depending on runtime and OS. An app can get **OOMKilled** even when the host has plenty of free RAM if the container cgroup hits its limit. Distinguish **node free memory** from **cgroup memory limit/usage**.

### 13.3. Never call containers an absolute security boundary

Container isolation limits visibility and access, yet the kernel is shared, and privileged modes, host mounts, or runtime flaws can weaken boundaries. Untrusted workloads require hardening, patching, least privilege, and extra isolation per threat model.

### 13.4. Container limits can overlap

In Kubernetes, Pod/container limits, node pressure, namespace quotas, and OS settings interact. Never treat one `memory limit` field as a complete model of process lifecycle.

## 14. Entrypoint, PID 1, signals, and application lifecycle

Containers typically launch via `ENTRYPOINT`/`CMD` or equivalent runtime configuration.

### 14.1. Exec form vs. shell form in Dockerfiles

~~~dockerfile
# Exec form: JSON array; shell does not parse arguments by default.
ENTRYPOINT ["/app/server"]
CMD ["--port", "3000"]
~~~

~~~dockerfile
# Shell form: inserts an intermediate shell per Dockerfile semantics.
# Illustrative only; do not use to change this environment.
ENTRYPOINT /app/server --port 3000
~~~

This difference affects signal forwarding, quoting, and the process tree. Exec form passes explicit arguments cleanly; shell form can leave a shell at PID 1 that fails to forward signals properly unless designed to.

### 14.2. Shell wrappers can use `exec`

~~~sh
#!/bin/sh
# Entrypoint illustration; run only with trusted binaries and inputs.
# Brief config/logging prep...
exec /app/server --port 3000
~~~

Here `exec` **replaces the shell process** with the server, keeping PID and signals clean. Do not use `exec` if the wrapper must perform post-exit cleanup after the server finishes; decide based on the lifecycle contract.

### 14.3. `SIGTERM` and graceful shutdown

When runtime/orchestrator requests termination, the app should catch the signal/trigger, stop taking new work, drain in-flight tasks within the deadline, and exit cleanly. Runtime may force-kill after the grace period; never promise `finally` blocks always execute on hard kills.

### 14.4. PID 1 and zombie reaping

On Linux, PID 1 holds special responsibility for orphaned/exited children. An app spawning multiple children without waiting on them may need a lightweight init wrapper or explicit reaping code. "Container running" never guarantees zero zombies or resource leaks.

### 14.5. Readiness vs. liveness

- **Liveness:** should the process/container be restarted because it stopped functioning properly?
- **Readiness:** should traffic be routed to this instance yet?
- **Startup:** is the app still booting and needing extra initialization time?

Kubernetes provides corresponding probes; misconfiguration causes restart loops or premature traffic. Never use health checks as a substitute for verifying permissions, config, and business data.

## 15. Kubernetes: node, namespace, Pod, container, and application

Kubernetes adds an orchestration layer. A **Kubernetes namespace** groups API resources, completely distinct from **Linux kernel namespaces** isolating process views. Conflating them leads to wrong diagnostics and wrong authorization scope.

~~~text
Kubernetes cluster
  +-- Node A (Linux host/VM)
  |    +-- Pod X (Kubernetes namespace: payments)
  |          +-- Container app -> Application process
  |          +-- Container sidecar -> Proxy/agent process
  +-- Node B
       +-- Pod Y (Kubernetes namespace: analytics)
             +-- Container app -> Another application
~~~

### 15.1. Pod does not mean single container

A Pod holds one or more containers co-scheduled on a node sharing a **network namespace** and select resources. Containers in the same Pod can connect to each other's listeners via `localhost`. However, **they do not share root filesystems, environments, or PID namespaces by default**.

### 15.2. Kubernetes namespaces are not complete security sandboxes

Kubernetes namespaces scope resource names; RBAC, quotas, admission policies, and NetworkPolicies also apply. Being in the same namespace does not imply shared OS users, tokens, file permissions, or network access. Kernel namespaces belong to the OS/container layer.

### 15.3. Pod IP, Service DNS, and Node IP

- Pod IP: bound to a Pod instance and changes when the Pod is replaced.
- Service DNS/ClusterIP: stable discovery/routing abstraction over endpoints per selectors/config.
- Node IP: machine/node address, distinct from the application's IP.
- Ingress/Gateway: external traffic routing layer per configuration.

Never hardcode Pod IPs when apps must survive rollouts/recreations.

### 15.4. Sidecars share `localhost` yet not environment

An app container and sidecar in the same Pod normally share `localhost` networking; each receives only the environment and mounts specified in its own container spec. Even sharing a volume does not automatically expose secrets mounted exclusively into the app container.

### 15.5. PID namespaces inside a Pod

Containers in the same Pod **do not share a process namespace by default**. `shareProcessNamespace` can alter whether one container sees another's processes. Not seeing the app PID via `ps` inside a sidecar does not prove the app died.

## 16. `kubectl`: verifying the right cluster, Pod, and container

`kubectl` may point to a **different cluster/context** than expected. Before diagnosing, confirm context, namespace, Pod, and container name.

### 16.1. Read-only metadata command patterns

~~~bash
# Examples; use only when authorized to access the cluster:
# kubectl config current-context
# kubectl get pods -n example
# kubectl get pod POD -n example -o wide
# kubectl logs POD -n example -c APP_CONTAINER
~~~

Metadata and logs can still contain sensitive data. Never paste raw output into unauthorized tools or channels.

### 16.2. `exec` spawns a new process in the selected container

~~~bash
# Syntax pattern; never run on production without authorization:
# kubectl exec -n example POD -c APP_CONTAINER -- /bin/sh -c 'pwd'
~~~

`-c` selects the container in multi-container Pods; `--` separates `kubectl` flags from the command inside. The image might lack `/bin/sh`. `kubectl exec` is not the currently running app process itself.

### 16.3. Reading env in an `exec` shell is not reading the app process

`kubectl exec ... env` reads the environment of that newly spawned exec process. The app launched by entrypoint at startup may have altered its environment/cwd or loaded separate config. For effective app config, prefer redacted app diagnostics, logs/health/metrics, and authoritative config sources.

### 16.4. Current logs differ from restarted instance logs

Kubernetes logs accept flags for selecting containers and prior crashed instances/time windows (per tool/version). During `CrashLoopBackOff`, current output can differ from previous container logs. Track lifecycle and restart counts instead of relying on a single log snippet.

### 16.5. `describe` is metadata, not complete app state

`kubectl describe pod` exposes image, env references, mounts, events, and probes for diagnostics, without proving the app applied those files/env cleanly. It can also expose internal details; read strictly within authorized scope.

### 16.6. Never inspect Secret contents just to "test"

`kubectl get secret ...` can expose credentials despite being read-only. This lesson never asks to read Secret contents; prefer checking references/mounts/non-secret error metadata or policy-compliant redaction.

## 17. ConfigMaps, Secrets, volumes, and config updates

In Kubernetes, apps receive configuration via env literals, `envFrom`, `valueFrom` referencing ConfigMaps/Secrets, volume mounts, container flags/commands, or app-specific stores.

### 17.1. Environment is a snapshot at process creation

Updating a ConfigMap value injected via environment **does not update variables in running app processes**. Normally a controlled Pod recreation/rollout is required so new processes pick up updated values.

### 17.2. Projected volumes can update with latency

Kubernetes updates ConfigMap/Secret projected volumes asynchronously, subject to kubelet sync intervals, watches, caching, and mount configuration. Updates are never instantaneous. Mounts using `subPath` generally **do not receive automatic updates** like regular projected volumes.

### 17.3. File updates do not mean the app reloads automatically

~~~text
ConfigMap/Secret source changed
       |
       v
Projected file changed?       (may take time / may not for subPath)
       |
       v
Application re-read file?     (only if designed to)
       |
       v
Effective runtime setting changed?
~~~

An app may read config once at startup, cache it, or watch files. Knowing whether changes take effect requires checking the app's reload contract, signals, endpoints, or rollout requirements.

### 17.4. Base64 in Secrets is not encryption

Secret manifests encode data in base64, which is **encoding**, not encryption. Security relies on RBAC, etcd encryption-at-rest, node security, logs, rotation, and how workloads consume secrets. Never decode/print secret values to "test" in labs.

### 17.5. Volumes mount per container

A Pod defines volumes, yet which container sees which path depends on each container's `volumeMounts`. Sidecars do not automatically see secrets mounted solely in the app container. Even when mounted, file permissions/UIDs can block reads.

### 17.6. Avoid manual edits inside production containers

In declarative environments, the source of truth is the reviewed manifest/chart/controller and config/secret store. Using `kubectl exec` to patch files in a live instance is lost on rollout/recreate and causes state drift.

## 18. Windows, WSL, and Docker Desktop: the "host" may be a Linux VM

The rule that Linux containers share a Linux kernel still holds—even on a Windows or macOS laptop where Linux containers actually run inside a **Linux backend VM**.

### 18.1. Docker Desktop on Windows/macOS

~~~text
Windows/macOS desktop
    |
    +-- Docker Desktop integration
          |
          +-- Linux VM/backend (Linux kernel)
                |
                +-- Linux container
                       +-- Application
~~~

`uname -r` inside a Linux container reports the Linux backend VM's kernel; it neither means the container has its own isolated kernel nor that Windows/macOS turned into Linux.

### 18.2. WSL is a distinct context from Windows PowerShell

WSL 2 runs a Linux environment inside a lightweight VM. WSL Bash uses Linux paths/process environments, whereas Windows PowerShell uses Windows paths and Windows tokens/environments. Interop/mounts bridge them, yet **never assume** `C:\Tools`, `/mnt/c/Tools`, and `/usr/local/bin` are interchangeable paths.

### 18.3. Windows containers differ from Linux containers

Windows containers use Windows kernel/compatibility models with process isolation or Hyper-V isolation depending on configuration. Never apply `/proc`, Linux capabilities, PID 1, or Bash assumptions blindly to Windows containers. Pick diagnostics matching Windows and the container base image.

### 18.4. Windows services do not read user PowerShell profiles

A Windows service runs with its own service account, launcher, working directory, and process environment. Setting `$env:PORT=9000` in an interactive PowerShell window never updates an already-running service.

### 18.5. Bind mounts via Desktop/WSL differ from native Linux mounts

File sharing, path translation, file-watch events, permissions, and caching behave differently across a backend VM vs. host-native bind mounts. Apps relying on hot reload or strict ownership must be tested on the exact target platform/version.

### 18.6. Diagnostic selection table

| System under inspection | Verify first |
| --- | --- |
| Linux host/node | Kernel, userland, runtime/daemon/context |
| Cloud VM | Exact VM/node hosting the workload? |
| WSL2 | Is the process Windows or Linux guest? |
| Docker Desktop | Which Linux backend/VM/context? |
| Windows container | Which Windows base image and isolation mode? |
| Kubernetes | Which cluster, namespace, node, Pod, and container? |

## 19. Which configuration actually takes effect?

An application pulls configuration from many sources, with **no universal global precedence** like "host beats container" or "container beats app".

~~~text
Image defaults
      |
Runtime / Pod spec environment and arguments
      |
Entrypoint / startup script adjustments
      |
Application options, config file, remote config, internal defaults
      |
      v
Effective setting inside application at this time
~~~

### 19.1. Host environment does not automatically override container environment

Host shell having `APP_TIMEOUT=10` does not mean runtime forwards it. Container specs may pass `APP_TIMEOUT=30` or omit it altogether. Verify the launcher and the target process's actual environment.

### 19.2. Application CLI flags and environment follow app-defined precedence

One app prefers `--port` over `PORT`; another prefers config files, remote control planes, or forced policy. Never guess precedence simply by looking outside-in. **Read the config contract of the running application.**

### 19.3. File edits while the process caches old values

If an app loads config once at startup, updating a projected ConfigMap/mounted path will not change in-memory settings. Some apps offer reload signals/APIs; others require workload restarts. Verify **when the app re-reads** before acting.

### 19.4. Three observation views do not replace each other

| Observation source | Tells you | Does not guarantee |
| --- | --- | --- |
| Container spec/inspect | Runtime config at instance creation | Values the app parsed or changed post-startup |
| `docker exec ... env` | Environment of a new exec process | Live environment of another app PID |
| `kubectl exec ... env` | Environment of an exec process in chosen container | Secrets/state inside the already-running app |
| Application diagnostic endpoint | Effective settings the app reports | Complete config coverage or safe secret exposure |
| Mounted config file | Bytes currently visible on the mount | Whether the app reloaded that file |
| CI/local shell env | Variables inside that exact shell/runner process | What child processes/containers actually received |

### 19.5. Configuration needs provenance

A clean report records `APP_PORT=3000 (source: command-line)`, `APP_MODE=production (source: container env)`, and `CONFIG_VERSION=7`. Avoid printing tokens; for secrets report only **present/missing** or secret-store aliases per policy.

### 19.6. Reproducibility needs more than an image tag

Image digest/version, runtime env/args, mounts, published ports, working directory, identity, resource limits, and config sources all shape behavior. A mutable image tag alone never proves you are reproducing the exact same build.

## 20. Four questions to ask before every diagnostic command

To avoid acting on the wrong target, answer four questions:

1. **What am I controlling?** Local laptop, remote VM, Docker daemon/context, or Kubernetes cluster?
2. **Where will this command run?** Local shell, remote host, new exec process inside a container, or the live app process?
3. **What will it observe?** That specific process's env, filesystem view, network namespace, app state, or orchestrator spec?
4. **What are the permissions and impact?** Read-only metadata vs. creating/restarting/deleting/altering config? Could it leak secrets?

### 20.1. Classifying commands by execution location

| Action pattern | Primary executing process | Data/context inspected |
| --- | --- | --- |
| `pwd` in host Bash | Host shell | Host shell's CWD |
| `ssh user@host 'pwd'` | Remote command under SSH account | Remote command's CWD |
| `docker ps` | Docker CLI calling local/remote API | Container metadata on chosen daemon |
| `docker exec X pwd` | New process inside X | Default CWD of exec process |
| `kubectl get pod` | `kubectl` client calling Kubernetes API | Pod object in active cluster/context |
| `kubectl exec POD -- pwd` | New process inside chosen container | Exec process's CWD |
| `curl SERVICE_URL` from inside container | HTTP client process inside container | That namespace's network/DNS |
| App health endpoint | Application process responding | App state per endpoint contract |

Sometimes `ssh ... docker exec ...` crosses **multiple layers**: local shell parse → SSH remote command → remote shell → Docker CLI/daemon → container exec process. Quoting, environment, and privileges differ at every layer.

### 20.2. Verify scope before running state-changing commands

Before `docker restart`, `kubectl rollout restart`, editing mounts, or deleting volumes, verify context, target ID, namespace, permissions, and blast radius. None of these exercises require state-changing commands.

### 20.3. Same PID number does not identify the same process

A process inside a container may be PID 1, hold a different PID on the host, while another container also has a PID 1. For correlation/logging, pair container/Pod identity, namespace, start time, and process identity—never just a bare PID.

### 20.4. "What the shell sees" is not "what the app does"

A fresh shell may read different files due to cwd, env, or user differences. Application logs/diagnostics show what config the app uses; OS inspection shows process views and permissions. Combine evidence rather than substituting one for the other.

## 21. Lab 1 — Identifying your current shell/process (read-only)

This lab runs safely in an authorized personal environment **without Docker, SSH, Kubernetes, root, or Administrator rights**. It trains you never to confuse shell state with machine-wide state.

### 21.1. Bash/Linux/Unix-like

~~~bash
printf 'Shell PID: %s\n' "$$"
printf 'Shell CWD: %s\n' "$PWD"
printf 'HOME present: %s\n' "${HOME+x}"
printf 'PATH present: %s\n' "${PATH+x}"
printf 'PATH length: %s\n' "${#PATH}"
id
uname -s
~~~

`HOME present` and `PATH present` report **whether the variables are set** without dumping full values that may reveal internal paths. `id` shows the current process's credentials per OS mechanics, not the privileges of other apps or containers.

### 21.2. PowerShell on Windows

~~~powershell
"PowerShell process PID: $PID"
"Current location: $(Get-Location)"
"Process PATH exists: $(Test-Path -LiteralPath 'Env:PATH')"
"OS: $([System.Environment]::OSVersion.Platform)"

# Never print full environments or credentials.
~~~

`$PID` is the PowerShell session's PID—not an app service or container PID. `Get-Location` also does not report another independent process's cwd.

### 21.3. Lab comparing parent/child without altering machine environment

~~~bash
(
  export DEMO_CONTEXT='subshell-only'
  printf 'Inside subshell: %s\n' "$DEMO_CONTEXT"
)

printf 'Outside subshell: %s\n' "${DEMO_CONTEXT-unset}"
~~~

If `DEMO_CONTEXT` was unset beforehand, the outer shell prints `unset`. Changes in a subshell do not flow back into the parent shell, just as a running application does not absorb variables set inside an independent diagnostic shell.

### 21.4. Observation sheet

| Item | What to record |
| --- | --- |
| Executing process | Which terminal shell, which PID? |
| OS/kernel | Windows, Linux, macOS, or WSL? |
| CWD | Which path, belonging to which process? |
| Environment | Are `PATH`/`HOME` set, without printing secrets? |
| Identity | Which OS account/user token owns this process? |
| Conclusion scope | Current shell only—do not extrapolate to whole workloads |

**Do not use these lab results to infer host, container, and app share paths or permissions.** Every observation belongs strictly to one process.

## 22. Lab 2 — Reading Docker metadata at the right layer (optional, non-mutating)

Perform only with an **authorized Docker context**, a lab container **you own**, and metadata read permissions. Never run `docker run` or touch production containers here.

### 22.1. Confirm daemon/context first

~~~bash
# Read-only; run only if authorized:
# docker context show
# docker ps --format '{{.ID}}\t{{.Names}}\t{{.Status}}'
~~~

`docker ps` queries whichever daemon Docker CLI targets. If context points to a remote node, output does not show laptop containers. IDs/names can be sensitive; avoid sharing logs carelessly.

### 22.2. Inspect runtime config without printing env/secrets

~~~bash
# Docker Go template formatting examples; query lab containers only:
# docker inspect --format '{{.Config.WorkingDir}}' LAB_CONTAINER
# docker inspect --format '{{.State.Status}}' LAB_CONTAINER
# docker inspect --format '{{.HostConfig.NetworkMode}}' LAB_CONTAINER
~~~

Metadata fields can vary slightly by platform/version. Printing **raw full JSON** from `docker inspect` can expose secret env vars, mounts, and endpoints; this example intentionally selects non-sensitive fields.

### 22.3. Inspect a fresh exec process without calling it the app process

~~~bash
# When LAB_CONTAINER includes sh and exec is permitted:
# docker exec LAB_CONTAINER sh -c 'printf "cwd=%s\n" "$PWD"; id'
~~~

Output shows cwd/identity of the **newly spawned `sh` process**, not necessarily the live app process's post-startup cwd or environment.

### 22.4. Selectively check image/entrypoint

~~~bash
# Illustrative authorized metadata queries:
# docker inspect --format '{{.Config.Entrypoint}}' LAB_CONTAINER
# docker inspect --format '{{.Config.Cmd}}' LAB_CONTAINER
~~~

These show the instance's entrypoint/cmd spec, **not proof** the app parsed flags into effective settings or passes health checks.

### 22.5. Source tracking sheet

| Evidence | Scope |
| --- | --- |
| Docker context name | Target daemon |
| Container ID/status | Instance on that daemon |
| `Config.WorkingDir` | Runtime configured default |
| `Config.Entrypoint`/`Cmd` | Startup configuration |
| `HostConfig.NetworkMode` | Network integration mode |
| `docker exec ... pwd` | New exec process |
| Application logs/health | App state per endpoint contract |

After this lab, you should clearly distinguish **which facts belong to the spec**, **which belong to a fresh exec process**, and **which require app-level diagnostics**.

## 23. Lab 3 — Reading Kubernetes metadata without accessing secret values

Without an authorized lab cluster, simply **read and analyze command templates** without deploying workloads. On an approved cluster, read-only templates include:

~~~bash
# Run only when authorized and after verifying context/namespace:
# kubectl config current-context
# kubectl get pods -n training -o wide
# kubectl get pod NAME -n training -o jsonpath='{.spec.nodeName}'
# kubectl get pod NAME -n training -o jsonpath='{.status.phase}'
~~~

### 23.1. Phase and readiness differ

`Running` phase indicates the Pod is bound to a node and at least one container is running/starting; it does not mean the app is ready for traffic. Check container statuses, readiness conditions, and the app's health contract.

### 23.2. Specify container names in multi-container Pods

~~~bash
# Do not execute without permission:
# kubectl get pod NAME -n training -o jsonpath='{.spec.containers[*].name}'
# kubectl logs NAME -n training -c app --tail=20
~~~

If logs contain tokens or customer data, **never share them externally**. Reading a sidecar's logs by mistake can trick you into thinking "the app stopped logging".

### 23.3. When must you check the node?

When recreated, a Pod may be scheduled onto a different node; node-local host paths from the old node will be absent. Always inspect the Pod's actual **`nodeName`** rather than SSH'ing into the wrong node.

### 23.4. Namespace is part of resource identity

A Pod named `api-123` can exist across multiple Kubernetes namespaces; always specify context and namespace together. Identical names never prove identical Pods, images, or configs.

### 23.5. Never expose Secret contents via diagnostics

Do not read `Secret.data`, tokens, or full environments in labs. For missing mounts/references, inspect allowed metadata/events and report redacted error summaries.

## 24. Lab 4 — Simulating three layers on paper without Docker/Kubernetes

An analytical exercise to highlight boundaries without running services. Given this hypothetical system:

~~~text
Remote Linux VM host:
  process shell PATH = /usr/local/bin:/usr/bin:/bin
  host file          = /srv/data/report.txt
  host TCP port      = 8080 (published)

Container instance:
  image APP_MODE     = default
  runtime APP_MODE   = production
  root filesystem    = /app, /usr/bin, /tmp
  bind mount         = host /srv/data -> container /data (read-only)
  working directory  = /app
  network namespace  = bridge network
  application port   = 3000

Application process:
  executable         = /app/server
  CLI flag           = --mode summary
  cwd                = /app
  binds              = 0.0.0.0:3000
  config precedence  = CLI > env > image default
~~~

### 24.1. Questions per boundary

**1. Which path does the app read the report from?** Per the described mount mapping, `/data/report.txt`, not directly `/srv/data/report.txt`. The read-only mount blocks container writes per mount policy without changing the host file's permissions.

**2. What is the effective app mode?** Under the **assumed contract CLI > env > default**, `summary` from `--mode` overrides runtime `production`. That precedence is app-specific, not universal.

**3. Which host port do external clients connect to?** Published host port `8080` forwards to container port `3000`. Reachability still depends on DNS, firewalls, routing, TLS, and app health.

**4. Will a process inside the container calling `localhost:8080` reach the host listener?** No. `localhost` inside an isolated container resolves within its own network namespace; host-published `8080` does not automatically appear on container loopback.

**5. If the host has `curl`, does the container definitely have `curl`?** No. The container's root filesystem/`PATH` is separate; the app image may omit `curl`.

**6. Does running `export APP_MODE=debug` in a new exec shell update the running app?** No. It modifies only that shell and its future children, never the separate app process.

**7. Can the app write to `/data/report.txt`?** With the read-only bind mount described, no via that mount; host ACLs and runtime policy also govern access.

**8. If an SSH shell sees `APP_MODE=default`, does the running app use `default`?** No. The SSH shell and container app are distinct processes, aside from the app's CLI flag override.

### 24.2. Translating simulated exercises into real incidents

Gather evidence strictly in order: right host/daemon/context → right container/Pod → container mounts/network/args → process/app effective config → operation status/exit/logs. Never mutate images, mounts, or permissions on an initial hunch.

## 25. Quick troubleshooting table for common symptoms

Identical symptoms can stem from **different layers**. Use this table as an investigation starting point, not a single-cause conclusion.

| Symptom | Suspected boundary | First check |
| --- | --- | --- |
| Command works on host, "not found" in container | Image/PATH/permissions | Is the binary in the container; which process's `PATH`? |
| Container shell has variable, app ignores it | Process env/app config | Fresh exec shell vs. app PID; precedence and startup time |
| SSH'd into node, cannot find `/app` | Host vs. container mounts | Which image/mount holds the file? |
| Edited file on host, app keeps old config | Bind mount/caching/reload | Right mount? Does the app re-read/reload? |
| File present in Docker image vanishes at run | Volume/bind mount shadowing path | Does mount destination collide with image path? |
| Container hits permission denied on volume | UID/GID/ACLs/mount options | Process identity, mappings, and read-only flags |
| `id -u` is 0 yet syscalls fail | Capabilities/seccomp/MAC | User namespaces, policies, and runtime mode |
| App reachable only inside container | Bind interface/port publish | Does app bind `127.0.0.1` or `0.0.0.0`? |
| `localhost` cannot reach sibling DB container | Network namespace | Service names, Pod boundary, real endpoint |
| Host port 8080 unresponsive | Publish/firewall/app health | Target port, listener, routing, firewalls |
| Pod Running yet requests fail | App readiness/business state | Container readiness, logs/health/metrics |
| `kubectl exec` lands in wrong service | Context/namespace/container | Cluster, namespace, Pod, `-c` |
| Sidecar cannot see app process | PID namespace | Is `shareProcessNamespace` enabled? |
| New Pod on different node misses file | Node-local host path/storage | Node scheduling and volume persistence |
| ConfigMap edited, app env unchanged | Startup snapshot | Pod recreate/rollout policy |
| Mounted ConfigMap updated, app stays stale | App caching/reload | Mount mtime/projection and app re-read |
| Secret mount missing | Spec/permissions/projected volume | References/keys/mount metadata without reading secret |
| `docker exec` reports missing `sh` | Minimal/distroless image | Does image include a shell? Use other observability |
| Docker Desktop container kernel differs from Windows | Backend VM | Linux VM/context; do not infer from laptop OS |
| CI container runs different image than laptop | Image tag/digest | Pin version/digest and platform architecture |
| App OOMs despite free host RAM | Cgroup memory limit | Container limits and OOM events |
| Container killed yet grandchild lingers | Process tree/namespace | Entrypoint/PID 1/supervisor behavior |
| `docker logs` missing app lines | Logging sink/driver | Does app write to stdout/stderr? |
| SSH user can read file, service cannot | Identity/token/mounts | App UID/GID/service account |
| Container restart loses edited file | Writable layer/recreation | Volume mounts vs. ephemeral layer |
| Windows service misses new variable | Process environment | Service launcher/account and restart protocol |

### 25.1. Verifying "the right process" with three anchors

To confirm you are inspecting the right context, verify three anchors per workflow:

1. **Control target:** host/node, Docker daemon/context, Kubernetes cluster/namespace.
2. **Execution target:** container ID/Pod/container name, plus process/PID/start time when relevant.
3. **Specific resource:** path/mount, network endpoint, environment key, config file, or socket.

Output from `docker exec env` establishes anchors 1–2 only for a **new exec process**; it does not directly establish the live application process's state.

### 25.2. Never substitute "plausible-looking" output for real proof

`hostname` can be customized, `USER` is an environment string, and shell prompts can be anything. Never infer identity or host solely from prompts, hostnames, or text variables; rely on authoritative metadata/OS checks.

### 25.3. Interpreting "Connection refused" carefully

Normally indicates no listener or a refused connection on that target endpoint at that moment, without distinguishing whether the app never started, bound the wrong interface, or has wrong port mapping. "Timeout" can mean routing, firewalls, or overload. Always ground conclusions in topology, DNS, and network layers.

### 25.4. Check all log sinks

Apps may log to stderr in a sibling sidecar, write to mounted files, or push remote telemetry. Seeing nothing in `docker logs` means neither "zero errors" nor "stdout/stderr capture failed".

## 26. Reproducible, non-destructive investigation procedure

A good runbook separates **observation** from **mutating intervention**.

### 26.1. Phase 1 — Define target and boundaries

1. Identify the failing application and specific feature/endpoint.
2. Identify local/remote host, VM, or Kubernetes cluster.
3. Identify Docker context/namespace/Pod/container and timestamp.
4. Identify the app process, command/args, and process age/restart count.
5. Separate the container instance from image/version/digest.
6. Record authoritative config sources: image, env refs, file mounts, control plane.
7. Verify your permissions and the app process's identity/permissions.

### 26.2. Phase 2 — Gather read-only evidence

8. Inspect runtime/orchestrator status and events in the exact context.
9. Check health/readiness and recent errors within a bounded time window.
10. Inspect process environment **safely**, without dumping secrets.
11. Inspect app paths/cwd via approved diagnostics rather than guessing from a new shell.
12. Inspect mounts, read-only flags, and file availability in the right container.
13. Inspect listeners, network mode, DNS/service endpoints per policy.
14. Check outputs, errors, and exit codes of real operations when authorized.
15. Check CPU/memory/PID limits and OOM/restart events.
16. Reconcile app effective settings against runtime config and source of truth.

### 26.3. Phase 3 — Form and test hypotheses

17. State **one** concrete hypothesis: "file X is shadowed by a mount" instead of "Docker is broken".
18. Identify at least one observation capable of falsifying the hypothesis.
19. Assess blast radius of any fix: single app, Pod, container, or whole node?
20. Assess durability: if recreated, does the config change survive?
21. Prepare rollback and verify authorization/approval before changing anything.

### 26.4. Phase 4 — Verify after approved change

22. Apply the smallest change in the authoritative source of truth.
23. Monitor status/health/logs/metrics and test real business functionality.
24. Confirm no stale old process still holds old state/ports/volumes.
25. Document root cause and reproduction steps for the exact version/platform.
26. Update the runbook so future verification avoids printing secrets.

This runbook is a **recommended flow**, not a rigid script for every system. In critical production outages, follow your organization's incident response process first.

### 26.5. Redacted diagnostic report template

~~~text
incident_id: example-001
observation_time: <UTC timestamp captured at runtime>
launcher_context: approved-remote-node
orchestrator: Kubernetes / Docker / none
namespace: <if applicable>
pod_container: <approved identifier>
application_version: <verified version>
image_digest: <verified digest if available>
process_identity: <safe, non-secret identifier>
working_directory_source: application diagnostic / spec
path_issue: <observed, verified>
network_issue: <observed, verified>
status_exit_reason: <verified value>
secret_values: omitted
root_cause: <evidence-based conclusion>
rollback_plan: <approved change process>
~~~

This is a **template**, not a real system report. Never fabricate IPs, versions, usernames, or statuses as evidence.

## 27. Security and trust boundaries of remote environments

Containers package and isolate pieces of execution environments, yet **never replace authorization workflows**. Every diagnostic command on a host or inside a container runs under a specific security context.

### 27.1. Docker daemon access carries wide power

The Docker daemon manages containers, mounts, and host resources. Users granted daemon control gain significant influence over the host depending on daemon mode/config. Never grant daemon access just so someone can "check env" when limited observability solves the task.

### 27.2. Privileged containers and host mounts are sensitive decisions

Settings like privileged mode, host PID/network, mounting the Docker socket, or mounting the host root filesystem weaken isolation or expose the host. Never toggle them as blanket fixes for `Permission denied`.

### 27.3. Secrets in environments, files, and logs

- Secret environment variables can be inherited by children and read via debuggers/logs/metadata per permissions.
- Projected secret files can be read by any process with file permissions.
- Logs/tracebacks can expose URLs with credentials, request headers, or configs.
- Image build layers can retain accidentally copied secrets.
- Shell history can record tokens passed on command lines.

Prefer approved secret injection/identity mechanisms, narrow scopes, redaction, rotation, and audits. Never paste full `env` or `docker inspect` output into public tickets.

### 27.4. Verify binary and image trust

Container images carry digests, signatures, and provenance; mutable tags like `latest` do not pin content. During incidents, record verified versions/digests and never run unreviewed images copied blindly from online examples.

### 27.5. Mounting untrusted config files into privileged apps

Even syntactically valid files can point to malicious plugins, executables, output paths, or endpoints. Validate keys/values and provenance, enforce ownership/ACLs/mount policies, and never auto-load untrusted shell config via `source` or `Invoke-Expression`.

### 27.6. Never treat container root as omnipotent or harmless

User namespace mappings, capabilities, seccomp, and MAC restrict root. Conversely, poorly configured root/privileged containers can wield dangerous host power. Neither "container root equals full host admin" nor "container root is completely harmless" holds universally.

### 27.7. Network reachability does not imply authorization

A containerized app reaching a service endpoint does not mean the service authorized it; an open firewall port does not mean API authentication succeeded. Verify TLS, app identity, service accounts, secrets, and authorization policies separately.

### 27.8. Read-only commands still carry information disclosure risk

`kubectl get pod`, `docker inspect`, and `docker logs` can expose infrastructure topology, mounts, image references, internal URLs, and data. "Read-only" means non-mutating, **not safe to share freely**.

### 27.9. Dev and production need different policies

Labs may open interactive shells for learning; production should favor metrics, app health endpoints, redacted logs, approved debug modes, and declarative config. Never install package managers/debug tools into live production containers without planning and authorization.

### 27.10. Notes when running commands over SSH

`ssh remote 'sh -c ...'` crosses local and remote parsers that may differ. Mixing untrusted data into command strings risks command injection. Use clear argument boundaries/documented protocols, shell-accurate quoting, and avoid multi-layer dynamic command building.

## 28. Realistic scenarios: spotting confused boundaries

### 28.1. Scenario A — SSH shell variable differs from app process

An operator SSHs into the host, runs `export APP_MODE=debug`, and calls `docker exec container env`. The app keeps running in `production`.

**Analysis:** `export` updated only the SSH shell/children; container exec/app processes maintain separate environments. `docker exec` also does not mutate PID 1. Check runtime env config and effective app settings instead of restarting blindly before confirming cause.

### 28.2. Scenario B — Host has binary, container lacks it

`curl` works on the host, yet a distroless image returns `curl: not found`.

**Analysis:** containers have separate filesystems and `PATH`s without `curl`. The app itself can still be completely healthy. Use approved diagnostics or debug images instead of installing packages into live production containers.

### 28.3. Scenario C — Port published properly yet app binds `localhost`

The containerized app listens on `127.0.0.1:3000` in its isolated namespace, host publishes `8080:3000`, yet external clients fail to connect.

**Analysis:** port forwarding cannot force a socket bound exclusively to container loopback to receive cross-interface traffic. Inspect listeners, namespaces, firewalls, and policies; assess network exposure before changing bind addresses.

### 28.4. Scenario D — Host file edited, app retains stale data

A bind mount maps a host file into the container; the user edits the host file, yet the app keeps using old config.

**Analysis:** could be wrong mount source, shadowed path, atomic-replace/file-watch quirks, or startup-only caching in the app. Inspect raw bytes and the app's reload contract rather than running `cat` once.

### 28.5. Scenario E — Pod rescheduled onto a different node

An app previously read a file from Node A's host directory. When recreated on Node B, the file is missing.

**Analysis:** node-local paths are not distributed persistent storage. Use an appropriate distributed storage/config source, controlled placement constraints, and backup/rollout policies.

### 28.6. Scenario F — Sidecar pings `localhost` yet misses app process

In one Kubernetes Pod, a sidecar reaches the app via `localhost:3000`, yet `ps` inside the sidecar shows no app PID.

**Analysis:** Pod containers share a network namespace, not a PID namespace by default. That is no proof the app died.

### 28.7. Scenario G — ConfigMap edited yet env stays stale

Updating a ConfigMap succeeds, yet an app reading `APP_MODE` via `envFrom` keeps its old value.

**Analysis:** a running process's environment does not live-sync. Pod recreation/rollout per policy is normally required; never run `kubectl exec export ...` expecting to patch the running app.

### 28.8. Scenario H — Container root denied access to mount

`id -u` returns `0`, yet writing to a mount fails.

**Analysis:** read-only mount, user namespace mapping, host ACLs, MAC, capabilities, or filesystem policy. Never enable privileged mode or open permissions globally before checking operation and resource.

### 28.9. Scenario I — Docker Desktop vs. Linux backend VM

A Windows PowerShell user runs a Docker Desktop Linux container and sees `uname -r` report Linux.

**Analysis:** the Linux container shares the backend VM's Linux kernel. Neither assume that Linux process runs on the Windows kernel nor pass raw Windows paths into the container without mount translation.

### 28.10. Scenario J — Container stays Running yet app rejects traffic

The Pod/instance is alive, yet health checks/requests fail.

**Analysis:** an alive process does not guarantee readiness or working business logic. Inspect health contracts, listeners, dependencies, startup state, resource limits, and exit/status signals rather than restarting the node blindly.

## 29. Self-check exercises and answers

Exercises assume **standard Linux container setups** unless noted otherwise. Real systems may use special configs (host networking, privileged mode, shared PID namespaces), so always read conditions carefully.

### Exercise A — What are the three layers?

**Question:** Distinguish host, container instance, and application process.

**Answer:** Host provides OS/kernel, resources, and runtime; container instance is a process environment created by the runtime with mounts/namespaces/config; application process is the running program with its own env, argv, cwd, UID, state, and lifecycle.

### Exercise B — Whose kernel does a Linux container use?

An Alpine-based Linux image runs on Docker Desktop for Windows.

**Answer:** The Linux container uses the Linux kernel of the Desktop-managed backend Linux VM/host, not the Windows kernel directly. Alpine is a userland/image, not a separate kernel.

### Exercise C — SSH to host vs. `docker exec`

An operator SSHs into a VM and runs `pwd`, then runs `docker exec container pwd`.

**Answer:** The first inspects the remote SSH shell process's cwd; the second inspects the new exec process's cwd inside the container. They need not match.

### Exercise D — Does `docker exec` alter app environment?

An exec shell inside the container runs:

~~~sh
APP_MODE=debug
export APP_MODE
~~~

**Answer:** No. Only that exec shell and its subsequent children are affected; the already-running app process sees no change.

### Exercise E — Host file path vs. container path

Host file `/srv/data/items.json` is bind-mounted into the container at `/data`.

**Question:** Which path should the in-container app open?

**Answer:** In the container's mount view, `/data/items.json` (assuming valid mount/source). `/srv/data/items.json` is a host path absent inside the container.

### Exercise F — Mount shadowing image contents

An image contains `/app/default.json`, yet runtime mounts an empty directory at `/app`.

**Answer:** Image content at `/app` is shadowed by the mount. Do not assume the file "disappeared from the image" simply because the container cannot see it.

### Exercise G — How persistent is a container's writable layer?

A user edits a file directly inside a running container and then recreates the instance from the image.

**Answer:** Edits in the old instance's writable layer are lost in the new instance; use images, config stores, or volumes intentionally. Restarting and recreating do not have identical effects.

### Exercise H — Where does `localhost` point?

An app in an isolated-network container calls `127.0.0.1:5432` to reach Postgres on the host.

**Answer:** Loopback points to the container's namespace, not the host; use platform-configured endpoints/routing rather than assuming `localhost` reaches the host.

### Exercise I — Published port vs. container port

A runtime publishes host `8080` to container `3000`.

**Answer:** Host/remote clients connect to host port 8080 per policy; the app inside the container listens on port 3000 in its container network namespace. Connectivity also depends on listeners, firewalls, and routing.

### Exercise J — Two containers in a Kubernetes Pod

**Question:** Can two containers in the same Pod use `localhost` to connect to each other? Do they see each other's PIDs by default?

**Answer:** Normally they share a network namespace so `localhost` reaches each other's listeners; **they do not share PID namespaces by default**. `shareProcessNamespace` is required to see sibling PIDs.

### Exercise K — Kubernetes namespace vs. Linux namespace

**Question:** Are they the same concept?

**Answer:** No. Kubernetes namespaces organize/scope API resources; Linux namespaces isolate kernel resource views per process.

### Exercise L — ConfigMap edited yet app env stays the same

An app gets `APP_MODE` from a ConfigMap via `envFrom`, then the ConfigMap is updated.

**Answer:** Running app processes do not update because environment was snapshot at process creation. Pod recreation/rollout per procedure is normally needed.

### Exercise M — Mounted ConfigMap updated, app stays stale

An app reads its config file once at startup and caches it. Kubelet updates the projected volume.

**Answer:** The file on disk updated yet the app never re-read it. Check app reload support or restart per policy. With `subPath`, mounted files do not receive automatic projected updates at all.

### Exercise N — Are Secrets visible to every container in a Pod?

A Secret is mounted solely in the app container. Does a sibling sidecar automatically see it?

**Answer:** No. Mounts/env are declared per container; sharing a Pod/network does not share filesystems or secrets.

### Exercise O — Container root

`id -u` returns `0`, yet writing to a mount is denied.

**Answer:** Read-only mount, host ACLs, UID mapping, capabilities, or security policy. Container root is not full host admin; never casually enable privileged mode or wide `chmod`.

### Exercise P — Cgroup memory

The host has free RAM yet the container app gets OOMKilled.

**Answer:** The container hit its own cgroup memory limit, distinct from total node RAM. Check resource limits/usage and OOM events.

### Exercise Q — Inspecting env vs. effective mode

`docker inspect` shows `APP_MODE=production`, app logs `summary`, and the CLI flag is `--mode summary`.

**Answer:** If the app prioritizes CLI over env, effective mode is `summary`. `inspect` shows runtime spec only, never application precedence rules.

### Exercise R — `docker logs` shows no errors

An app writes logs to a file inside the container without forwarding to stdout/stderr.

**Answer:** `docker logs` will not see them. Identify logging sinks/drivers and read permissions instead of concluding "no errors occurred".

### Exercise S — `docker exec` lacks Bash

`docker exec app bash` reports not found.

**Answer:** Minimal images may omit Bash. Use approved alternative diagnostics instead of concluding the container is broken.

### Exercise T — Windows/Linux `PATH`

A Windows host has `C:\Tools` in `PATH`, yet the Linux container cannot find that executable.

**Answer:** `PATH` syntax, filesystems, and executable ABIs differ; never use host Windows paths directly inside Linux containers. Provide platform-matched images/runtimes/mounts.

### Exercise U — Does Running mean Ready?

Pod phase is `Running`, yet app health checks fail.

**Answer:** Do not route traffic to the instance solely because it is `Running`. Readiness is a separate gate governed by the app health contract.

### Exercise V — Read-only bind mount

A container mounts `/data` read-only while the app opens a file for writing.

**Answer:** Denied even at UID 0 due to mount/security policy. Never try broad `chmod` to "fix" it.

### Exercise W — Docker Desktop host kernel

On macOS, a Linux Docker container reports a Linux kernel.

**Answer:** The container uses the backend VM's Linux kernel; it did not install its own independent kernel.

### Exercise X — Host networking

A container uses the host network namespace. Is `localhost` still isolated like bridge networking?

**Answer:** No under host networking: the host network namespace is shared. Re-evaluate port exposure and security policies.

### Exercise Y — Shell profiles and services

A user edits `~/.bashrc` and restarts a containerized app that does not launch login Bash.

**Answer:** No guarantee the app sees variables from that user Bash profile. Pass configuration via image/runtime/entrypoint/app contracts.

### Exercise Z — Choosing the right evidence

An operator has `docker exec env` and an app diagnostic endpoint reporting effective mode.

**Answer:** A contracted app diagnostic endpoint is better suited to reveal which mode the app actually applied; `docker exec env` describes only a new exec process. Still check reliability, caching, and correlate with metadata.

### 29.1. True/False table

| Statement | True/False | Reason |
| --- | --- | --- |
| "Linux containers always have their own kernel" | False | Typically share host/VM kernel |
| "Host always means the laptop you type on" | False | May be VM/node/backend |
| "Image and container instance are identical" | False | Instance adds runtime config/state |
| "`docker exec` shell is the app process itself" | False | Exec spawns a separate process |
| "Exporting a variable in SSH updates running apps" | False | Environment is per-process |
| "If the host has a binary, the image has it too" | False | Separate filesystems |
| "Identical path strings always name the same file" | False | Distinct mount views |
| "Bind mounts copy files once" | False | Live filesystem mapping, not just a copy |
| "Writable layer persists across recreate" | False | Instance state can be lost |
| "`localhost` is the namespace's loopback" | True | Scoped to active network namespace |
| "Publishing a port forces apps to bind all interfaces" | False | App listener binding is separate |
| "`EXPOSE` publishes ports externally" | False | Metadata/intent only |
| "Containers in one Pod share networking" | True | Pod network model |
| "Containers in one Pod share PID namespace by default" | False | Requires explicit option |
| "Kubernetes namespace equals Linux namespace" | False | Distinct conceptual layers |
| "Container root is always host admin" | False | Mappings/policies/capabilities limit it |
| "Non-root containers are automatically completely safe" | False | Still hold permissions/secrets |
| "OOM can occur despite free host RAM" | True | Cgroup memory limits |
| "ConfigMap env live-syncs" | False | Startup environment snapshot |
| "Updated config files force apps to reload" | False | App-dependent |
| "`docker exec env` proves in-memory app config" | False | Separate exec process |
| "Pod Running proves app Ready" | False | Readiness is separate |
| "`docker logs` captures all app file logs" | False | Depends on logging sink |
| "Docker Desktop Linux can use a backend VM" | True | Depends on OS/backend |
| "Read-only commands have zero disclosure risk" | False | Metadata/logs can be sensitive |
| "Fixing declarative source of truth beats patching instances" | True | Survives reconcile/recreate |

## 30. Checklist for identifying host, container, and application accurately

- [ ] Do I recognize this module addresses **OS/shell environments**, not just one language's config?
- [ ] Have I identified which local laptop, remote host, VM, and node are involved?
- [ ] Do I know which daemon/context the Docker CLI targets?
- [ ] For Kubernetes, have I identified the exact cluster, namespace, Pod, and container?
- [ ] Do I distinguish "Kubernetes namespace" from "Linux kernel namespace"?
- [ ] Do I distinguish image, container instance, and application process?
- [ ] Do I avoid treating the Dockerfile as the complete effective runtime config?
- [ ] Do I separate environments of host shell, container exec shell, and app process?
- [ ] Do I remember environment is per-process, not a globally live-synced table?
- [ ] Do I avoid assuming `export` in a new shell updates an already-running app?
- [ ] Do I know which process is entrypoint/PID 1 and which runs business logic?
- [ ] Do I distinguish host PIDs from container-namespace PIDs?
- [ ] Do I avoid treating `docker exec` or `kubectl exec` as "logging into the existing app process"?
- [ ] Have I verified whether the app prioritizes env, flags, or config files?
- [ ] Do I understand an app may cache config in memory after a file changes?
- [ ] Do I know ConfigMap env updates normally require Pod recreation?
- [ ] Do I know projected ConfigMap/Secret mounts update asynchronously or skip `subPath`?
- [ ] Do I avoid treating Secret base64 as encryption?
- [ ] Do I avoid printing secrets from env, inspect, logs, or API resources while debugging?
- [ ] Do I know the authoritative source of truth (image/spec/config store)?
- [ ] Do I distinguish host file paths from the container filesystem view?
- [ ] Have I verified bind mount sources/destinations and mount flags?
- [ ] Do I know mounts can shadow files baked into images?
- [ ] Do I know an instance's writable layer can be lost on recreate?
- [ ] Do I avoid assuming a volume is automatically backed up and protected?
- [ ] Do I distinguish a shell's working directory from the app process's cwd?
- [ ] Do I know `WORKDIR` in an image does not stop an app from calling `chdir`?
- [ ] Do I avoid assuming host `PATH` exists inside containers?
- [ ] Do I avoid relying on host shell aliases inside containers?
- [ ] Have I verified the image has matching binaries/interpreters/dependencies for OS/architecture?
- [ ] Do I distinguish a Linux container's kernel from its image userland/distribution?
- [ ] Do I know Linux containers on Docker Desktop can run inside a backend VM?
- [ ] Do I distinguish Windows PowerShell, WSL Bash, Linux containers, and Windows containers?
- [ ] Do I avoid applying Linux `/proc` diagnostics blindly to Windows containers?
- [ ] Do I identify the network namespace before interpreting `localhost`?
- [ ] Do I distinguish host port, container port, app bind address, and published port?
- [ ] Do I know `EXPOSE` in an image does not publish ports?
- [ ] Do I avoid switching app bindings to `0.0.0.0` without assessing network exposure?
- [ ] Do I know containers in one Kubernetes Pod share networking by default, not PIDs?
- [ ] Do I use service discovery/DNS instead of hardcoding Pod IPs when durability matters?
- [ ] Do I avoid treating ping success as proof HTTP/TLS/application auth works?
- [ ] Have I checked UID/GID/capabilities and permissions of the **actual process**?
- [ ] Do I avoid treating container root as full host admin or absolute isolation?
- [ ] Do I avoid enabling privileged mode/host mounts to "fix errors" before finding root cause?
- [ ] Have I checked UID mapping, ACLs, and read-only mounts on `Permission denied`?
- [ ] Do I recognize the broad power of Docker socket/control-plane credentials?
- [ ] Do I understand cgroup limits differ from total node RAM/CPU?
- [ ] Do I know container Running differs from app Ready/healthy?
- [ ] Have I accounted for signal forwarding, PID 1, graceful shutdown, and zombie reaping?
- [ ] Do I avoid restarting an entire host for an issue confined to one process/container?
- [ ] Do I use contracted health checks/logs/metrics for the exact instance and time window?
- [ ] Do I avoid dumping logs containing tokens/customer data externally?
- [ ] Do I verify Docker/Kubernetes context before any state-changing command?
- [ ] Do I prioritize read-only, narrow-scope, authorized diagnostics?
- [ ] Can I distinguish metadata-reading commands from resource-creating/restarting/deleting commands?
- [ ] Do I record context, container/PID, working directory, config source, and timestamp in evidence?
- [ ] Have I tested hypotheses with falsifiable observations?
- [ ] Do I have a rollback/recreate/reload plan before changing configuration?
- [ ] Do I verify real business outcomes instead of trusting Pod/container Running alone?
- [ ] Do I have a runbook to identify environments reliably without guessing next time?

### 30.1. Key questions per layer

| Layer | Questions to answer |
| --- | --- |
| Host / VM / node | Which OS/kernel, which daemon/context, which identity and resources? |
| Container / Pod | Which image, mounts, namespaces, network, runtime args/env, quotas, and security settings? |
| App process | Effective PID/argv/cwd/env, loaded files, listeners, user permissions, and health? |
| Diagnostic shell | Where was the process created; does it share context with the app? |
| Automation caller | Targeting the right system? Are exit/status/outputs checked properly? |

### 30.2. "Context statement" template before diagnosing

~~~text
I am operating from:
  local shell -> SSH to remote node -> Docker/Kubernetes API

I am observing:
  container instance / Pod container: <verified>
  target application process: <verified>
  resource: <file path / network endpoint / env key / service>
  source of evidence: <spec / exec process / app diagnostic / logs>
  timestamp: <actual timestamp>
  privilege level: <authorized, scoped>

What I know:
  <concrete evidence, containing no secrets>

What I cannot conclude yet:
  <effective app config / mount state / permissions / health, if unverified>

Next step:
  <read-only, minimal-scope check>
~~~

### 30.3. Five quick rules to remember

1. **Host does not equal container.** The host/VM/node supplies kernel and resources; containers hold runtime-configured views and settings.
2. **Container does not equal application process.** Each process has its own environment, cwd, credentials, arguments, and state.
3. **Diagnostic shell does not equal target process.** `docker exec`/`kubectl exec` spawns a new process; it does not carry the app's in-memory state.
4. **Same name does not mean same resource.** `localhost`, `/app/config`, `PATH`, and PIDs all depend on context/namespace.
5. **Observe first, change second.** Verify context, permissions, config source, exit/logs/health, and impact before making approved changes.

**Conclusion:** when working in **remote environments**, always distinguish **the host (host/node/VM)**, **the container/Pod**, and **the inner application process**. Linux containers normally share the host/VM kernel while isolating filesystem, PID, network, user, and resource views; the application process retains its own `PATH`, environment, cwd, permissions, config, and lifecycle. A shell opened via SSH, `docker exec`, or `kubectl exec` is an observational process/context and is not guaranteed to reflect the live app's full state. To automate Bash/PowerShell and operate safely, verify the **exact cluster/daemon/host, container, process, and resource**, separate startup config from effective runtime state, respect port/mount/permission boundaries, protect secrets, and intervene only with evidence and a rollback plan. That is the foundation for diagnosing, deploying, and reproducing issues without confusing environments or accidentally expanding privileges.
