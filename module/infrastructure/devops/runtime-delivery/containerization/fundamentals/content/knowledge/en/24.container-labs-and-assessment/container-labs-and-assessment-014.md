# Assessment Explaining Isolation Boundaries and Risks of a Given Container Configuration

## 1. Assessment Objectives

Containers package and run applications with isolated filesystems, processes, networking, and resource limits. However, the strength of that isolation depends directly on runtime configuration. A container running with dedicated namespaces, restricted capabilities, and a controlled filesystem maintains a vastly different boundary than a container granted `privileged` mode, host namespaces, a mount of the host root directory, and access to the Docker socket.

This assessment asks learners to read a Docker Compose configuration, identify which isolation mechanisms remain intact and which have been shared or relaxed, explain impact paths to the host, and propose mitigations. The focus is on understanding a container's *actual* boundaries rather than merely recognizing option names.

This lesson belongs to the **Comprehensive Hands-On Labs and Fundamental Competency Assessment** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and practice building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Assessing configurations ties these concepts together to determine the real privileges a container process holds on the host.

After completing this lesson, learners will be able to:

- Distinguish containers from virtual machines and identify the kernel a container uses.
- Explain the roles of PID, network, mount, IPC, UTS, user, and cgroup namespaces.
- Distinguish namespaces from cgroups: view isolation vs. resource limits.
- Interpret `privileged`, `cap_add`, `user`, `pid`, `network_mode`, `security_opt`, and `volumes`.
- Assess the risks of sharing host PID/network namespaces.
- Identify the impact of bind-mounting the host root and the Docker socket.
- Explain the risks of secrets in environment variables and writable filesystems.
- Propose configurations for least privilege, resource limits, and data protection.
- Use the Docker CLI to verify actual runtime settings instead of relying solely on Compose files.
- Present findings backed by evidence, risk severity, and remediation controls.

## 2. Container Isolation Boundaries

### 2.1. Containers Share the Host Kernel

Containers do not boot a separate kernel. On Linux, container processes run on the host's Linux kernel and are isolated using kernel mechanisms such as namespaces, cgroups, capabilities, seccomp, LSMs, and filesystem mounts.

Traditional virtual machines run a dedicated guest kernel on virtualized hardware provided by a hypervisor. Because containers share the host kernel, a kernel vulnerability or overly permissive configuration can weaken the boundary between container and host.

~~~mermaid
flowchart TB
    subgraph VM["Virtual Machine Model"]
        V1["Guest application"] --> V2["Guest user space"]
        V2 --> V3["Guest kernel"]
        V3 --> V4["Hypervisor"]
        V4 --> V5["Hardware"]
    end
    subgraph CT["Linux Container Model"]
        C1["Application A"] --> C3["Shared Linux Kernel"]
        C2["Application B"] --> C3
        C3 --> C4["Host hardware"]
        C5["Namespaces, cgroups, capabilities, LSM"] -. "Enforce policy" .-> C3
    end
~~~

Containers still provide meaningful boundaries when configured properly. However, a container should never be treated as a VM with an isolated kernel, nor should every process inside a container be assumed completely cut off from the host.

### 2.2. Namespaces Isolate Views

Namespaces provide isolated views of specific resource groups for processes. Key namespaces include:

| Namespace | Isolated View | Example |
|---|---|---|
| PID | Process tree and PIDs | Container processes get their own PID 1 |
| Network | Interfaces, routes, ports, network stack | Container has its own network namespace |
| Mount | Mount tree and filesystem mounts | Container sees its own root filesystem |
| IPC | System V IPC and POSIX message queues | Separates IPC communication spaces |
| UTS | Hostname and domain name | Container has its own hostname |
| User | UID/GID and user mappings | Container `root` can map to a non-root host UID |
| Cgroup | View of cgroup hierarchy | Process sees its own cgroup namespace when enabled |

Namespaces change only the scope of resources a process can see or manage. They do not impose CPU, RAM, or process-count quotas; that role belongs to cgroups and related policies.

### 2.3. Cgroups Manage Resources

Control groups (cgroups) allow the kernel to organize, meter, and limit resource usage for process groups. Depending on kernel version, cgroup version, and runtime, cgroups can control:

- CPU quotas or CPU allocation weights.
- Memory and out-of-limit behavior.
- Process/thread counts via the `pids` controller.
- Block device I/O when supported by controller and driver.
- Usage metrics and statistics.

Without configured limits, a container can consume most host resources up to whatever the host permits. Separate namespaces do not prevent a process from spawning excessive threads, allocating vast RAM, or saturating CPU continuously.

### 2.4. Capabilities Partition Root Privileges

Linux capabilities split traditional monolithic root privileges into finer-grained permissions, for example:

- **`CAP_NET_ADMIN`:** manage network configurations.
- **`CAP_SYS_ADMIN`:** very broad set of privileges spanning many kernel administrative operations.
- **`CAP_SYS_PTRACE`:** perform `ptrace` and inspect/control processes subject to other controls.
- **`CAP_CHOWN`:** change file ownership.
- **`CAP_SETUID` and `CAP_SETGID`:** change process UID/GID.

Docker typically drops many capabilities from default containers and retains a restricted subset. `cap_add` grants additional privileges; `cap_drop` removes privileges. Never grant `SYS_ADMIN` or `NET_ADMIN` simply to silence an undiagnosed error.

### 2.5. Additional Defense Layers

| Mechanism | Role |
|---|---|
| Seccomp | Filters system calls a process may invoke |
| AppArmor/SELinux | Enforces mandatory access control policies |
| `no-new-privileges` | Prevents processes from escalating privileges via setuid/file capabilities on `exec` |
| Read-only root filesystem | Restricts writes to the container's root filesystem |
| User namespace/remapping | Maps container UID/GIDs to different host IDs |
| Device restrictions | Limits device nodes accessible to the container |
| Resource limits | Caps impact on CPU, memory, PIDs, and I/O |

These mechanisms complement each other. No single setting replaces an entire defense-in-depth model.

## 3. Configuration to Evaluate

Suppose the operations team receives the following Compose file in a Linux environment running a rootful Docker Engine:

~~~yaml
services:
  api:
    image: example.internal/orders-api:latest
    container_name: orders-api
    user: "0:0"
    privileged: true
    pid: host
    network_mode: host
    cap_add:
      - SYS_ADMIN
      - NET_ADMIN
      - SYS_PTRACE
    security_opt:
      - seccomp:unconfined
      - apparmor:unconfined
    environment:
      APP_ENV: production
      DB_HOST: 10.20.0.15
      DB_PASSWORD: example-lab-password
    volumes:
      - /:/host:rw
      - /var/run/docker.sock:/var/run/docker.sock
      - ./orders-data:/var/lib/orders
    restart: unless-stopped
~~~

This is an illustrative configuration intentionally packed with risks for assessment purposes. Never deploy this configuration on a real machine or in an environment containing important data.

### 3.1. Assumed Context

- Docker Engine runs on a Linux host with a rootful daemon.
- The API application only needs to serve requests and connect to a database over the network.
- Business data needs to be written to a dedicated data directory.
- The application has no need to administer host networking, read host processes, access hardware devices, or control the Docker daemon.
- The database password in the example is a dummy value illustrating how secrets are passed.

If business requirements differ, the assessor must specify exactly which requirement genuinely demands special privileges and why. Never assume every granted privilege is necessary merely because the current configuration declares it.

## 4. Analysis of Each Risky Setting

### 4.1. `privileged: true`

**`privileged: true`** directs Docker to create the container with very broad privileges. On Linux Docker Engine, this mode grants a substantially expanded set of capabilities, allows access to many host devices, and relaxes default protections such as seccomp, AppArmor, or device restrictions depending on the environment.

Impact:

- Processes hold far more kernel privileges than a typical application needs.
- A vulnerability in the application can serve as a foothold for host administrative actions.
- Default device limits and security profiles are weakened.
- It becomes difficult to demonstrate least-privilege compliance.

`privileged` does not turn a container into a VM or mean the process has automatically escaped the container. However, it drastically lowers protective barriers and magnifies consequences if the app or a dependency is exploited.

Remediation: remove `privileged`; grant only specific capabilities or specific devices if a verified requirement exists. Standard APIs rarely need `privileged`.

### 4.2. `user: "0:0"`

This runs the main process as UID 0 and GID 0 inside the container. On a rootful daemon without user namespace remapping, container UID 0 generally maps directly to host `root` at the user-ID layer.

Do not conclude that `root` inside a container automatically holds full host root power: namespaces, capabilities, seccomp, LSMs, and mounts can still restrict operations. Nevertheless, when combined with `privileged`, the Docker socket, or a writable host root bind mount, running as UID 0 makes errors far more severe.

Remediation:

- Run with an unprivileged UID/GID, such as **`10001:10001`**.
- Grant read/write permissions only on required data directories.
- Consider user namespace remapping or rootless mode where appropriate.
- Verify the image supports non-root execution and runtime directories have proper permissions.

### 4.3. `pid: host`

The container shares the host's PID namespace. Processes can view the host process tree in PID space and interact with other processes within Linux permission limits.

Risks:

- Exposes host process names, command lines, and process metadata.
- Increases visibility and targeting of sensitive host processes.
- Combined with `CAP_SYS_PTRACE`, can broaden debugging or process interference capabilities subject to ptrace, UID, and LSM controls.
- Breaks the expectation that container processes only see processes belonging to that container.

`pid: host` does not automatically permit arbitrary actions against every process; effective access still depends on UID, capabilities, ptrace policy, and other controls. Still, typical APIs have no reason to share the host PID namespace.

Remediation: remove `pid: host` and keep a separate PID namespace. If host monitoring is required, use a dedicated least-privilege agent with purpose-built metrics interfaces.

### 4.4. `network_mode: host`

The container uses the host's network namespace instead of its own. On Linux, container processes can use host interfaces, IP addresses, routes, and ports subject to granted permissions.

Risks:

- The application can bind ports directly on the host.
- Dedicated container network namespace isolation is lost.
- Internal services listening only on host loopback become reachable from the container.
- Port conflicts between host services and container workloads.
- Combined with `CAP_NET_ADMIN`, can allow modifying host network settings if remaining controls allow.

With host network mode, Docker does not perform bridge-style port mapping. Do not rely on `ports` directives to restrict published addresses once host network mode is selected.

Remediation: use the default bridge or a Compose-managed user-defined network. Publish only necessary ports, restrict host bindings to appropriate interfaces, and omit `NET_ADMIN` unless the app administers networking.

### 4.5. `cap_add: SYS_ADMIN, NET_ADMIN, SYS_PTRACE`

These capabilities expand process privileges:

| Capability | Related Privileges | Risk in Configuration |
|---|---|---|
| `SYS_ADMIN` | Broad kernel administration, mounts, and namespace operations depending on context | Greatly expands attack surface |
| `NET_ADMIN` | Modify interfaces, routes, firewalls, and network settings within allowed namespace | Can affect host networking when paired with host network and matching rights |
| `SYS_PTRACE` | Perform `ptrace` subject to other controls | Increases ability to inspect or tamper with processes |

`SYS_ADMIN` is widely considered overly broad and should be avoided for normal applications. If a feature genuinely requires a capability, pinpoint the exact system call and operation, test in isolation, and grant only the minimum privilege.

Remediation: start with **`cap_drop: [ALL]`**, then add back only capabilities backed by documented proof of necessity. A typical web API needs none of these three capabilities.

### 4.6. `seccomp:unconfined` and `apparmor:unconfined`

**`seccomp:unconfined`** disables the default seccomp profile for the container. Processes can invoke more system calls than allowed under the default filter profile.

**`apparmor:unconfined`** disables the AppArmor profile for the container on hosts supporting AppArmor. Without an LSM profile, an important defense layer is removed.

Risk rises when the application or a library is exploited, as the process faces fewer restrictions when invoking kernel interfaces or accessing resources.

Remediation:

- Remove `unconfined` settings.
- Retain Docker's default seccomp profile unless there is a specific, justified exception.
- Apply an AppArmor/SELinux profile suited to the workload.
- Inspect kernel/LSM logs if legitimate operations are denied.
- Avoid disabling entire protection layers merely to make a command work.

### 4.7. Bind Mount `/:/host:rw`

Mounts the host root `/` directory into `/host` inside the container in read-write mode. This brings virtually the entire host filesystem tree into the container's view.

Risks:

- The application can read host configuration files, metadata, and data allowed by filesystem permissions.
- When running rootful, `privileged`, and UID 0, processes can modify or delete critical files.
- Can access data of other workloads, system configs, or host-stored credentials.
- An accidental write can damage the host.

A separate mount namespace does not rescue this setup: the container still has its own mount namespace, yet the bind mount explicitly projects the host filesystem tree into that namespace.

Remediation: remove the `/` mount. Mount only dedicated data directories, such as a named volume at `/var/lib/orders`. If configuration files are needed, mount only specific files read-only. Never mount the entire host root into an API container.

### 4.8. Mounting `/var/run/docker.sock`

The Docker socket exposes access to the Docker Engine API. Anyone able to access the socket can instruct the daemon to create, run, or remove containers and manipulate images, networks, and volumes with the daemon's privileges.

On a rootful daemon, controlling the Docker socket generally equates to very high control over the host. A process can ask the daemon to launch a new container with a host root bind mount or privileged flags. Thus, mounting the Docker socket is a major privilege-escalation path.

Risks:

- A compromised app can control the Docker daemon.
- Can spawn new containers with higher privileges.
- Can read or modify daemon volumes, images, and networks.
- Can disrupt other workloads on the same host.

Remediation:

- Never mount the Docker socket into business applications.
- If Docker control is needed, isolate it into a dedicated management service with authentication, authorization, and a narrow API.
- Use a socket proxy only when you understand exact allowed APIs; a proxy does not automatically make the daemon safe.
- Consider rootless daemons and workload-scoped permissions.

### 4.9. Bind Mount `./orders-data:/var/lib/orders`

This is a relative bind mount from host directory `orders-data` into `/var/lib/orders` inside the container. It is writable because no read-only option is set.

A bind mount can be valid when data must live at a specific host directory, yet requires verifying:

- Where Compose resolves the source path.
- Directory owner, group, and permissions.
- Whether the directory contains sensitive data or files outside the app's scope.
- Backups, retention, and filesystem capacity.
- Whether the app genuinely needs write access or only read access.

If the data represents application state that must survive recreates, a named volume may be easier to manage. If using a bind mount, specify an explicit path and restrict host access permissions.

### 4.10. Secrets in Environment Variables

`DB_PASSWORD` is declared directly in `environment`. Values may appear in deployment configs, `inspect` metadata, or process environments depending on execution and access permissions.

Risks:

- Secret leaks via Compose files, repositories, or CI logs.
- Users with `inspect` permissions can read environment configuration.
- Secrets can be printed into logs if an application or script dumps its full environment.
- Harder to rotate secrets when hardcoded in multiple locations.

Remediation:

- Use a secret manager or platform-appropriate secrets mechanism.
- In Compose, use protected secret files or externally managed secret sources.
- Have the application read secrets from mounted runtime files when supported by the image.
- Restrict file read permissions and never log secrets.
- Rotate credentials if committed or exposed.

File-based Docker Compose secrets are mounted as files inside the container; actual protection and integration depend on implementation. Do not treat a secret file stored inside a repository as safe merely because the service declares `secrets`.

## 5. Resource Risks: Missing Cgroup Limits

The example configuration declares no CPU, memory, or PID limits. The runtime may still place processes in cgroups for organization, but without configured quotas/limits, the workload can consume excessive host resources.

### 5.1. CPU

Processes can saturate CPU continuously, raising latency for neighboring workloads. CPU limits must align with core counts and load patterns. In Compose, `cpus` sets a clear relative quota for a service.

### 5.2. Memory

Without memory limits, a process can allocate RAM until the host runs short. With a memory limit, a container exceeding the cap can be OOM-killed. Pick a limit matching working set, cache, and peak load; setting limits too low causes restarts or request failures.

### 5.3. PIDs

Unbounded process counts allow an application or dependency to spawn excessive processes/threads, exhausting host PIDs or starving other workloads. `pids_limit` caps processes/tasks within the cgroup per runtime/kernel capabilities.

### 5.4. I/O and Disk Capacity

I/O limits depend on kernel, cgroup version, storage driver, and underlying devices; verify actual support. Cgroups do not automatically enforce disk quotas on named volumes or bind mounts; filesystem capacity must be monitored and managed through separate storage controls.

### 5.5. Resource Risks in the Given Configuration

| Resource | Setting | Potential Consequence |
|---|---|---|
| CPU | No explicit quota | One workload monopolizes CPU |
| Memory | No explicit memory limit | Host runs out of RAM; OOM affects other processes |
| PID | No `pids_limit` | PID exhaustion or runaway process creation |
| I/O | No policy stated | I/O contention with neighboring workloads |
| Disk | Writable bind mount with no configured quota | Data/logs grow until filesystem fills |

## 6. Summary of Intact vs. Relaxed Boundaries

| Mechanism | Status in Configuration | Assessment |
|---|---|---|
| PID namespace | Shared with host via `pid: host` | Loss of isolated process view |
| Network namespace | Shared with host via `network_mode: host` | Loss of isolated network stack |
| Mount namespace | Separate namespace remains, but `/` bind mount injects host root | Filesystem boundary severely weakened |
| User namespace | No remapping declared; rootful daemon assumed | UID 0 likely maps to host `root` |
| IPC namespace | `ipc: host` not declared | Typically remains separate by default |
| UTS namespace | `uts: host` not declared | Typically remains separate by default |
| Cgroup namespace | Depends on config/runtime | Cannot be concluded solely from Compose snippet |
| Cgroup limits | No CPU/memory/PID limits declared | Lacks explicit resource caps |
| Capabilities | `privileged` and broad `cap_add` | Process privileges heavily expanded |
| Seccomp | `unconfined` | Default system-call filtering disabled |
| AppArmor | `unconfined` | AppArmor profile disabled if host supports it |
| Docker daemon API | Docker socket mounted | Container has path to control daemon |
| Host filesystem | `/` mounted read-write | Processes can access host filesystem tree |
| Secrets | Password in `environment` | Elevated exposure via config/`inspect`/logs |

Do not conclude that IPC, UTS, or cgroup namespaces are shared with the host if the configuration does not state it. Assessors must distinguish stated facts from assumptions needing verification.

## 7. Analyzing Impact Paths and Incident Scenarios

### 7.1. API Application Exploited

Suppose an endpoint suffers from a command-execution vulnerability. An attacker can run commands under the container's process privileges. When configured with `privileged`, the Docker socket, a host root bind mount, and UID 0, the process gains multiple paths toward host resources.

~~~mermaid
flowchart TD
    A["Vulnerability in API"] --> B["Command execution in container"]
    B --> C["Access Docker socket or host mount"]
    C --> D["Instruct Docker daemon to launch workload / edit host files"]
    D --> E["Impact host and other workloads"]
~~~

This is a risk model, not a claim that every exploit succeeds automatically. Actual feasibility depends on rootful/rootless daemon mode, socket permissions, user namespaces, LSMs, filesystems, and host controls.

### 7.2. Exposed Secrets

If a process can read environment variables, debug logs, or diagnostics endpoints, the database password can leak. Combined with the Docker socket and host mounts in the same container, the blast radius can extend well beyond a single database credential.

Mitigations:

- Never hardcode secrets.
- Restrict `inspect` and container access permissions.
- Use secret files/managers.
- Never log environment variables or secrets.
- Rotate credentials if exposure is suspected.

### 7.3. Host Processes Observed or Targeted

`pid: host` exposes host processes to container view. `CAP_SYS_PTRACE` expands debugging/ptrace capability, subject to remaining controls. Combined with elevated privileges and disabled LSMs, the risk to sensitive processes grows.

Mitigations: keep a separate PID namespace, omit `SYS_PTRACE`, and use controlled host monitoring metrics/logs/APIs.

### 7.4. Host Network Exposed

Host networking shares the host's network namespace. Services bound only to host loopback become reachable from container processes. The application can also bind host ports and cause conflicts.

Mitigations: use bridge networks, publish only exact ports, enforce firewalls and network segmentation, and grant network admin privileges only when truly needed.

### 7.5. Host or Neighboring Workloads Impacted by Resource Exhaustion

An anomalous request or buggy loop can spawn processes, allocate RAM, or consume CPU continuously. Missing cgroup limits raise the risk of host-wide disruption.

Mitigations: enforce CPU/memory/PID limits, request timeouts, queue bounds, concurrency caps, monitoring, and platform autoscaling.

## 8. Mitigated Configuration for the API Application

The example below illustrates a tighter configuration for a typical API. Adjust UIDs, data paths, secret sources, and resource limits to match your actual application.

~~~yaml
services:
  api:
    image: example.internal/orders-api:1.0
    user: "10001:10001"
    init: true
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      APP_ENV: production
      DB_HOST: db
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - orders-data:/var/lib/orders
    mem_limit: 512m
    cpus: 1.0
    pids_limit: 128
    restart: unless-stopped

volumes:
  orders-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Key highlights:

- No `privileged`.
- No host PID or host network namespace sharing.
- No extra capabilities granted without justification.
- Retains default seccomp and host/runtime LSM profiles.
- Runs non-root.
- Read-only root filesystem; `/tmp` is a dedicated `tmpfs`.
- Mounts only a named volume for application data.
- No Docker socket or host root mounts.
- Port published on loopback in the example; adjust to an appropriate interface if external traffic is required.
- Enforces memory, CPU, and PID limits.
- Supplies password via secret file and expects the app to read `DB_PASSWORD_FILE`.

`read_only: true` does not make every mount read-only. The `orders-data` named volume remains writable, and `/tmp` `tmpfs` accepts writes as configured. If the app needs additional writable cache or runtime directories, declare dedicated `tmpfs` or volumes for those exact paths.

File-based Docker Compose secrets are typically mounted as read-only files inside the container by Compose. Protect source files on the host and never commit real secrets to repositories.

## 9. Verifying Actual Runtime Configuration

A Compose file is merely an input. The runtime may apply defaults, overrides, or other configurations. After deploying a safe lab stack, inspect the actual container.

### 9.1. Inspecting Rendered Compose Configuration

~~~bash
docker compose config
~~~

Check `privileged`, `pid`, `network_mode`, `cap_add`, `security_opt`, `user`, `volumes`, `secrets`, and resource limits. Never place real secrets in shared output or CI logs.

### 9.2. Inspecting Container Configuration

~~~bash
docker inspect orders-api
~~~

Extract specific fields:

~~~bash
docker inspect orders-api --format '{{.HostConfig.Privileged}}'
docker inspect orders-api --format '{{.HostConfig.PidMode}}'
docker inspect orders-api --format '{{.HostConfig.NetworkMode}}'
docker inspect orders-api --format '{{json .HostConfig.CapAdd}}'
docker inspect orders-api --format '{{json .HostConfig.CapDrop}}'
docker inspect orders-api --format '{{json .HostConfig.SecurityOpt}}'
docker inspect orders-api --format '{{json .Mounts}}'
docker inspect orders-api --format '{{.HostConfig.Memory}}'
docker inspect orders-api --format '{{.HostConfig.NanoCpus}}'
docker inspect orders-api --format '{{.HostConfig.PidsLimit}}'
~~~

Field names or formatting may vary across Docker versions. Verify actual settings on the running daemon.

### 9.3. Inspecting Processes and Namespaces

On a Linux host, check the container's host PID and namespace links:

~~~bash
docker inspect --format '{{.State.Pid}}' orders-api
lsns
~~~

Take the host PID from `inspect`, then compare `/proc/<pid>/ns/*` of the container process with appropriate host processes. Matching namespace inodes indicate shared namespaces. Host permissions are required to read this data.

### 9.4. Checking Cgroups

On Linux, inspect the process's cgroup:

~~~bash
cat /proc/<pid>/cgroup
~~~

Cgroup v2 usually displays a unified hierarchy. Read matching controller files in the cgroup filesystem to inspect `memory.max`, `cpu.max`, `pids.max`, or applied runtime values. Exact paths depend on systemd, the cgroup driver, and host configuration.

### 9.5. Observing Resource Usage

~~~bash
docker stats orders-api
~~~

`docker stats` reports current usage; it does not replace configured limits. Compare observed metrics against configured memory limits, CPU quotas, and PID limits.

## 10. Assessment Questions

Re-read the configuration in Section 3 and answer the following questions. Each answer must cite evidence from a configuration field, the related Linux mechanism, potential consequences, and mitigations.

### Question 1 — Kernel Boundary

Does the container in the configuration have its own kernel? If not, what consequences arise if the application is exploited?

### Question 2 — PID and Network

What views do `pid: host` and `network_mode: host` alter? State at least two operational or security risks for each option.

### Question 3 — Process Privileges

Analyze the combination of `user: "0:0"`, `privileged: true`, and the three added capabilities. Why can these options not be evaluated in complete isolation?

### Question 4 — Host Mount

How does bind-mounting `/:/host:rw` alter filesystem boundaries? Name two types of host data or resources that could be impacted.

### Question 5 — Docker Socket

Why can mounting `/var/run/docker.sock` into the API create a path to control the host? Walk through a plausible impact scenario if the API is exploited.

### Question 6 — Secrets

Across which surfaces can secrets in `environment` leak? Propose a secure way to inject and rotate credentials.

### Question 7 — Cgroups

Which resource limits are missing from the configuration? Explain the impact of CPU, memory, and PID exhaustion on neighboring workloads.

### Question 8 — Remaining Protections

Which namespaces may still remain separate under the given configuration? Why is it important to state what cannot be concluded instead of labeling every namespace host-shared?

### Question 9 — Remediation Priorities

Pick the top five changes to make first before deploying this API application. Justify your ordering based on impact and risk reduction.

### Question 10 — Verification

List at least five commands or evidence sources used to verify the actual runtime configuration after deployment.

## 11. Grading Rubric

Suggested total points: 100.

| Criterion | Points | Passing Requirement |
|---|---:|---|
| Understanding containers and kernels | 10 | Accurately explains that containers share the host kernel |
| Namespaces | 20 | Analyzes PID, network, mount, without inferring undeclared namespaces |
| Capabilities and `privileged` | 15 | Explains impact of `privileged`, UID 0, and added capabilities |
| Host mounts and Docker socket | 20 | Identifies both high-severity host access paths |
| Secrets and data | 10 | Identifies secret exposure surfaces and protection controls |
| Cgroups and resources | 10 | Identifies missing CPU, memory, and PID limits |
| Mitigations | 10 | Proposes a configuration suited for a standard API |
| Verification evidence | 5 | Lists appropriate commands and `inspect` fields |

Performance tiers:

- **90–100:** Accurately analyzes mechanisms, highlights interactions between privileges, prioritizes fixes clearly, and specifies verification evidence.
- **75–89:** Identifies most risks and proposes sensible mitigations; misses a few details on mechanism interactions.
- **60–74:** Understands primary flags but confuses namespaces with cgroups or leaves impact paths unclear.
- **Below 60:** Merely lists flags without explaining consequences, or proposes mitigations that miss root causes.

## 12. Reference Answers and Explanations

### Question 1 — Kernel Boundary

The container has no separate kernel. It uses the host's Linux kernel; namespaces and cgroups provide isolated views, limits, and accounting for processes. If exploited, the process can still invoke kernel system calls within allowed boundaries. `privileged`, `seccomp:unconfined`, `apparmor:unconfined`, host mounts, and the Docker socket heighten the potential impact of vulnerabilities.

### Question 2 — PID and Network

`pid: host` shares the PID namespace, allowing container processes to see host processes. Risks include leaking process metadata and enabling targeting or `ptrace` of processes when other permissions permit.

`network_mode: host` shares the network namespace, putting the container on the host's network stack. Risks include binding host ports directly, reaching host loopback-only services, and losing network namespace segmentation. Under host networking, bridge-style port mapping does not apply.

### Question 3 — Process Privileges

`user: "0:0"` runs processes with UID/GID 0 inside the container. On a rootful daemon without user remapping, UID 0 usually maps directly to host `root`. `privileged: true` grants broad privileges and relaxes many restrictions. `SYS_ADMIN`, `NET_ADMIN`, and `SYS_PTRACE` further extend administrative, networking, and ptrace powers.

These options interact. For example, `NET_ADMIN` carries far greater impact when paired with host networking; `SYS_PTRACE` is far riskier alongside the host PID namespace; and UID 0 with `privileged` amplifies the damage of a writable host root mount or Docker socket.

### Question 4 — Host Mount

`/:/host:rw` projects the host's root filesystem tree into the container with write access. Processes can read and modify files subject to effective permissions, which is especially hazardous alongside rootful `privileged` mode. Impacted resources include OS configs, other workloads' data, credentials, system directories, and runtime files. The mount namespace still exists yet does not block access to the bind-mounted tree.

### Question 5 — Docker Socket

The Docker socket is the control interface for the Docker daemon. With a rootful daemon, API access typically grants sweeping host control. If the API is exploited, an attacker can invoke the Docker API to launch another container mounting the host root or running privileged workloads, affecting the host. Never mount the socket into business APIs.

### Question 6 — Secrets

Environment variables can leak via `inspect`, Docker daemon access, process environment dumps, or application debug logs. Move secrets to a secret manager or protected secret file; restrict read permissions, avoid logging secrets, never commit real files, and rotate credentials upon suspected exposure.

### Question 7 — Cgroups

The configuration omits CPU quotas, memory limits, and `pids_limit`. CPU exhaustion drives up latency; memory exhaustion can trigger OOM and impact the host; PID exhaustion prevents other processes from spawning processes or threads. Set appropriate `cpus`, `mem_limit`, and `pids_limit` and monitor with `docker stats`.

### Question 8 — Remaining Protections

The mount namespace may remain separate yet is compromised by the host root bind mount. IPC and UTS are not declared host-shared, so they typically stay separate by default. Cgroup namespace behavior depends on runtime/kernel/config; the snippet alone lacks sufficient data to conclude. Distinguish declared options from platform defaults and verify directly on the host.

### Question 9 — Remediation Priorities

A sensible priority order:

1. Remove the Docker socket and host root `/` mounts because they open massive host access/control paths.
2. Remove `privileged`, `pid: host`, `network_mode: host`, and unnecessary broad capabilities.
3. Switch the process to non-root and apply `cap_drop: ALL`, adding back only justified privileges.
4. Restore seccomp/LSM profiles, add `no-new-privileges`, and enable a read-only root filesystem.
5. Remove secrets from `environment`, scope data mounts properly, and set CPU/memory/PID limits.

Order can vary by environment and threat model. What matters is eliminating direct host-control paths first, then narrowing privileges and tightening data/resource controls.

### Question 10 — Verification

Useful commands include:

~~~bash
docker compose config
docker inspect orders-api
docker inspect orders-api --format '{{.HostConfig.Privileged}}'
docker inspect orders-api --format '{{.HostConfig.PidMode}}'
docker inspect orders-api --format '{{.HostConfig.NetworkMode}}'
docker inspect orders-api --format '{{json .HostConfig.CapAdd}}'
docker inspect orders-api --format '{{json .HostConfig.SecurityOpt}}'
docker inspect orders-api --format '{{json .Mounts}}'
docker inspect orders-api --format '{{.HostConfig.Memory}}'
docker inspect orders-api --format '{{.HostConfig.PidsLimit}}'
docker stats orders-api
~~~

On a Linux host, supplement with `/proc/<pid>/ns/*`, `lsns`, and `/proc/<pid>/cgroup`. Never place outputs containing secrets or sensitive host details into public reports.

## 13. Common Misconceptions to Avoid

### 13.1. Containers Are Always Safe Because They Have Namespaces

Namespaces isolate only specific views. Permissions, mounts, the kernel, capabilities, LSMs, seccomp, and cgroups all shape the real boundary.

### 13.2. Root Inside a Container Is Always Host Root

Not always. User namespace remapping and rootless mode can map UID/GIDs differently. On a rootful daemon without remapping, however, UID 0 generally aligns with host `root`; `privileged` mode and host mounts escalate risk further.

### 13.3. Having Cgroups Means Resources Are Already Limited

Runtimes can use cgroups merely to organize and meter processes. Unless explicit limits are configured, never assume CPU, memory, or PIDs are appropriately capped.

### 13.4. A Separate Mount Namespace Means Host Filesystem Access Is Impossible

A bind mount can inject a host directory into the container. The mount namespace boundary remains, yet the container sees the granted mount. Access depends on permissions, user mapping, mount flags, and other protection layers.

### 13.5. The Docker Socket Is Just an Ordinary Socket File

The socket is the daemon control plane. Socket access can equate to very high administrative control on a rootful host. Never expose the socket to untrusted workloads.

### 13.6. A Read-Only Root Filesystem Protects All Data

`read_only` makes only the container's root filesystem read-only. Volumes, bind mounts, and `tmpfs` can remain writable depending on configuration. Audit each mount and its permissions individually.

## 14. Container Configuration Assessment Workflow

When reviewing a Compose file or `docker run` command, follow this process:

1. **Identify the environment:** Linux host or Docker Desktop, rootful or rootless daemon, whether user namespace remapping is enabled.
2. **Inspect special privileges:** `privileged`, `cap_add`, `devices`, `security_opt`, and `user`.
3. **Inspect namespace modes:** `pid`, `network`, `ipc`, `uts`, `user`, and cgroup namespaces if set.
4. **Inspect mounts:** sources, destinations, read/write modes, propagation, and volume types.
5. **Inspect runtime control paths:** Docker socket, containerd socket, or management APIs.
6. **Inspect secrets:** environment variables, files, secret managers, and read permissions.
7. **Inspect resource policies:** CPU, memory, PID, I/O, and disk quotas.
8. **Inspect network exposure:** published ports, host mode, network segmentation, and firewalls.
9. **Map against application needs:** every special privilege must tie back to a concrete requirement.
10. **Prioritize remediations:** strip broad host permissions, reduce privileges, and constrain data and resources.
11. **Verify at runtime:** use `compose config`, `inspect`, `stats`, and host namespace/cgroup checks.
12. **Document exceptions:** state rationale, owner, scope, expiration, and monitoring controls for any retained privilege.

## 15. Isolation Boundary Review Checklist

Before approving a container configuration, confirm:

- The container shares the host kernel and the threat model accounts for shared-kernel risks.
- `privileged` is disabled unless an approved special requirement exists.
- PID, network, IPC, and UTS namespaces are not unintentionally shared with the host.
- `/` and sensitive host directories are not mounted.
- The Docker socket is not mounted into business applications.
- Processes run non-root wherever possible.
- `cap_drop: ALL` is applied and only verified required capabilities are added.
- Seccomp and AppArmor/SELinux are not casually disabled.
- `no-new-privileges` is enabled where appropriate.
- The root filesystem is read-only, opening only needed writable areas.
- Secrets are not hardcoded in Compose files or images.
- Volumes and bind mounts define explicit sources, destinations, owners, and retention.
- CPU, memory, and PID limits fit the workload.
- Ports are published only on necessary interfaces.
- Logging, monitoring, and image update processes are in place.
- Runtime config has been verified via `inspect`.
- Any security exceptions document justification, owner, and review date.

## 16. Conclusion

A container's isolation boundary emerges from multiple cooperating mechanisms. Namespaces scope views of processes, networking, mounts, IPC, UTS, and users; cgroups organize and cap resources; capabilities, seccomp, AppArmor/SELinux, and user mappings govern allowed actions. Because containers share the host's Linux kernel, privilege and mount settings directly determine security posture.

The evaluated configuration relaxed several boundaries simultaneously: `privileged`, UID 0, host PID, host networking, broad capabilities, `seccomp`/`AppArmor` `unconfined`, a writable host root bind mount, and the Docker socket. Secrets sat in `environment`, while CPU, memory, and PID limits were omitted. Together, these settings create substantial impact paths to the host and neighboring workloads.

For standard APIs, drop unneeded host privileges, run non-root, keep dedicated namespaces, drop capabilities, preserve default security profiles, mount only scoped data directories, manage secrets separately, and enforce resource limits. Finally, verify actual runtime settings via `compose config`, Docker `inspect`, `stats`, and host namespace/cgroup inspection. A thorough assessment always distinguishes observed facts, environmental assumptions, and items requiring further verification.
