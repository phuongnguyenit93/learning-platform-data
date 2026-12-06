# Checking Configuration, Ports, Volumes, and Limits Before Launch

Before launching a container, verify that the image is the right version, the configuration is fully rendered, host ports do not conflict, volumes point to the right data with proper access permissions, and CPU, memory, and process limits fit within host capacity. Valid YAML syntax alone does not guarantee a container can run safely: environment variables may interpolate to empty strings, ports may accidentally bind to all interfaces, volumes may mount the wrong directory, and overly low memory limits can trigger an immediate OOM kill at startup.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on the preflight step before launch: checking configuration, ports, volumes, and resource limits to catch discrepancies before workloads receive traffic or write data.

## 1. Purpose of the preflight step

Preflight is a systematic check immediately before creating or launching a container. Its goal is to answer:

- Which image will the container run—are the digest and platform correct?
- Has Docker Compose merged configuration files and environment variables properly?
- Are secrets supplied through an appropriate mechanism?
- Which ports are published, on which interfaces are they bound, and are they already occupied?
- Which volumes are mounted, do sources exist, and are read/write modes correct?
- Does the process have the right UID/GID and data access permissions?
- Are CPU, memory, PID, ulimit, and other limits appropriate for the workload?
- Are health checks, dependencies, restart policies, and logging properly configured?
- Do any settings inadvertently grant privileged mode, host namespaces, or sensitive mounts?

Preflight goes beyond syntax checking. It verifies the final configuration Docker will receive, actual host resources, and prerequisites required for the application to start.

## 2. Overview of layers to inspect

~~~text
Configuration sources
Dockerfile / Compose / env / secrets
              |
              v
   Render and validate config
              |
       +------+------+
       |      |      |
       v      v      v
     Image   Ports  Volumes
       |      |      |
       +------+------+
              |
              v
       Resource limits
              |
              v
   Security and dependencies
              |
              v
      Preflight decision
         /        \
        v          v
      PASS        FAIL
        |          |
        v          v
    Create/run  Fix config
~~~

Proceed in order from static configuration to host resource checks before creating the container. If any critical condition fails, stop before the workload can write data or receive traffic.

## 3. Confirming the right Docker context and host

First, determine which daemon the Docker CLI is talking to:

~~~bash
docker context show
docker context ls
docker version
docker info
~~~

The Docker CLI may connect to a local daemon, a remote daemon, or Docker Desktop. A free port on a user's workstation does not mean that port is free on the remote host. Bind mount paths are also interpreted relative to the daemon's environment, not necessarily the machine running the CLI.

Record:

- Docker context and endpoint.
- Docker Engine version.
- Operating system and architecture.
- Storage driver.
- Cgroup driver and cgroup version.
- Docker Root Dir.
- Default runtime.

When deploying to a remote host, all port, filesystem, disk capacity, and resource checks must be performed on the host running the daemon.

## 4. Identifying the image and artifact to launch

Do not rely solely on mutable tags like latest. Confirm the image reference, tag, digest, and platform.

List local images:

~~~bash
docker image ls
~~~

Inspect metadata:

~~~bash
docker image inspect example/api:1.4.2
~~~

Inspect key fields:

~~~bash
docker image inspect --format \
  'id={{.Id}} os={{.Os}} arch={{.Architecture}} user={{.Config.User}} entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}}' \
  example/api:1.4.2
~~~

If deploying by digest:

~~~bash
docker pull registry.example.com/team/api@sha256:0123456789abcdef
~~~

The digest in the example must be replaced with the verified digest from the registry. Using digests ties test results, scans, and deployments to the same immutable artifact.

Check the platform:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
docker info
~~~

Confirm the image provides a manifest for the host's platform or the selected platform. An architecture mismatch can prevent the process from starting even if pull and create succeed.

## 5. Checking the rendered Docker Compose configuration

Compose can pull configuration from multiple sources:

- compose.yaml or docker-compose.yml.
- Environment-specific override files.
- .env files for variable interpolation.
- Shell environment variables.
- Separately declared secrets/configs.
- Enabled profiles at runtime.

Inspect the final configuration:

~~~bash
docker compose config
~~~

If using multiple files:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

If enabling a profile:

~~~bash
docker compose --profile production config
~~~

The config command outputs the Compose model after merging and interpolation. It helps catch:

- Wrong service names or images.
- Undeclared variables.
- Incorrect port mappings.
- Wrong volume sources/targets.
- Resource limits not rendering as expected.
- Override files overwriting production settings.
- Profiles causing needed services not to be enabled.

Output may include sensitive environment values. Do not paste full output into tickets or public logs if it contains passwords, tokens, or secrets. Use inspection checks that mask sensitive data when sharing.

## 6. Checking environment variables and interpolation

Compose supports variable interpolation such as:

~~~yaml
services:
  api:
    image: example/api:1.4.2
    environment:
      APP_MODE: production
      DATABASE_HOST: db.internal
~~~

Common interpolation forms include required variables, defaults when unset, and defaults when empty. Use required-variable syntax so Compose fails early when essential configuration is missing rather than silently passing empty strings into the app.

Interpolated variables come from shell environment variables and .env files according to Compose rules. Do not assume a service's env_file also supplies every Compose interpolation variable.

Check required variables before deployment. Verify rendered values without exposing secrets.

Do not pass secrets as build args or environment variables when a proper secret mechanism exists. Environment values can be read via Docker inspect by anyone with daemon access.

## 7. Checking secrets and sensitive configuration files

Before launching, confirm:

- Secrets come from an approved secret manager or secret management mechanism.
- Secret files exist on the host/secret provider with proper permissions.
- Each container receives only the secrets needed for that service.
- No secrets are committed to repositories or build contexts.
- No secrets are written into command lines, Dockerfile layers, or logs.
- Credential rotation and revocation procedures exist.

With Compose secrets:

~~~yaml
services:
  api:
    image: example/api:1.4.2
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

The app must read the secret from the mounted path, typically under /run/secrets. Behavior and protection levels depend on the Compose/platform implementation; file-based Compose secrets are not equivalent to every feature of an orchestrator's secret manager.

Verify the source file exists, process read permissions are valid, and secrets are never printed while debugging.

## 8. Checking port mappings

A port mapping takes the form:

~~~text
HOST_IP:HOST_PORT:CONTAINER_PORT
~~~

Example:

~~~yaml
services:
  api:
    image: example/api:1.4.2
    ports:
      - "127.0.0.1:8080:8080"
~~~

In this example, port 8080 on host loopback is forwarded to port 8080 in the container. The app inside the container must listen on an appropriate address, typically 0.0.0.0 within the container's network namespace.

If you specify:

~~~yaml
ports:
  - "8080:8080"
~~~

Docker typically publishes on all applicable host addresses. This can make the service reachable from unintended interfaces depending on firewalls and the network environment.

Before publishing, determine:

- Which clients need access to the service.
- Whether access should be localhost-only, private network, or Internet.
- Which host IPs are allowed to bind.
- Whether the host port is already used by another service.
- Whether firewalls/security groups allow the traffic.
- Whether a reverse proxy or ingress already handles TLS/auth.

Do not publish a port merely because the app has EXPOSE in its Dockerfile. EXPOSE is metadata and does not automatically open a port on the host.

## 9. Detecting port conflicts before launch

On a Linux host:

~~~bash
ss -ltnp
ss -lunp
~~~

Check containers currently publishing ports:

~~~bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
~~~

On Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen
~~~

If a port is already in use:

1. Identify the process or container owning the port.
2. Determine whether that service needs to keep running.
3. Choose a different host port or adjust the topology.
4. Check firewalls and reverse proxies after changing.

Do not stop a process just because it holds a port without first identifying its owner and impact.

## 10. Distinguishing container ports and host ports

A container has its own network namespace in bridge mode. The app listens on a port inside the container, while the host port is published for external client access.

Example:

~~~yaml
ports:
  - "127.0.0.1:8081:8080"
~~~

Clients on the host connect to 127.0.0.1:8081; Docker forwards traffic to port 8080 inside the container.

If the app only binds 127.0.0.1:8080 inside the container, traffic forwarded to the container interface may fail to reach that socket. Application configuration usually needs to bind 0.0.0.0:8080.

Verify after the container starts:

~~~bash
docker port api
docker inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

Do not confuse the port the application listens on with the published host port.

## 11. Checking exposure and protocols

Publishing a port does not provide TLS, authentication, or authorization. Before launch:

- Determine whether the service handles sensitive data or operations.
- Place authentication/authorization in the app or gateway.
- Terminate TLS at the appropriate connection boundary.
- Restrict bound host IPs and firewall rules.
- Avoid exposing admin, debug, or metrics ports to the Internet.
- Do not use host networking if a bridge/user-defined network meets requirements.

If a reverse proxy sits in front of the app, typically publish only the proxy port and keep backends on a private network. Avoid publishing every internal port directly.

## 12. Checking volume types and source paths

Compose supports multiple mount types:

| Type | Purpose | Pre-launch checks |
|---|---|---|
| Bind mount | Attaches a specific host path | Source path, ownership, ACLs, SELinux labels |
| Named volume | Docker-managed persistent data | Volume name, driver, lifecycle, owner |
| tmpfs | Temporary in-memory data | Capacity, mount options, non-persistence |
| Volume plugin | External storage | Driver, endpoint, credentials, and availability |

Bind mount example:

~~~yaml
services:
  api:
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
~~~

Relative source paths are resolved per Compose rules and config/project location. Verify actual paths on the Docker daemon's host, especially with remote contexts or Docker Desktop.

Named volume:

~~~yaml
services:
  api:
    volumes:
      - app-data:/var/lib/app

volumes:
  app-data:
~~~

Inspect existing volumes:

~~~bash
docker volume ls
docker volume inspect app-data
~~~

Do not confuse named volumes with bind mount directories. Named volumes have lifecycles managed by Docker; deleting a volume can cause persistent data loss.

## 13. Checking bind mount source paths

Before launch, confirm:

- The source path exists on the host.
- The path points to the intended directory or file.
- There are no typos or unexpected path resolutions.
- The filesystem is mounted and ready.
- The Docker daemon user can access the source if required by the environment.
- The path does not point to an empty directory auto-created by mount syntax.

On Linux:

~~~bash
ls -ldn /srv/app/config /srv/app/data
findmnt -T /srv/app/data
df -h /srv/app/data
df -i /srv/app/data
~~~

With -v syntax, a non-existent source path may in some cases be auto-created as a directory. --mount syntax usually throws an error if a bind source path does not exist. Choose appropriate syntax and verify sources beforehand.

## 14. Checking volume access permissions

Identify the UID/GID the process will use:

~~~bash
docker image inspect --format '{{.Config.User}}' example/api:1.4.2
~~~

If Compose overrides user, check the final config:

~~~bash
docker compose config
~~~

Check source owner/group and mode:

~~~bash
stat -c '%u:%g %a %n' /srv/app/data
namei -l /srv/app/data
getfacl -p /srv/app/data
~~~

On Linux, the kernel checks numeric UID/GID. Usernames inside the container do not automatically map to host usernames. Consider supplementary groups, ACLs, SELinux/AppArmor, and user namespace mapping if enabled.

Do not use chmod 777 or run the app as root to bypass preflight checks. Choose the necessary UID/GID, groups, or ACLs and test with the exact process identity.

## 15. Checking read-only and read-write mounts

Config data, certificates, and read-only files should be mounted read-only whenever possible:

~~~yaml
services:
  api:
    volumes:
      - ./config:/app/config:ro
      - app-data:/var/lib/app
~~~

The app-data volume remains writable; config is mounted read-only. This reduces the risk of a compromised app modifying host configuration.

Verify:

~~~bash
docker inspect --format '{{json .Mounts}}' api
~~~

Besides read-only mounts, you can enable a read-only root filesystem:

~~~yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
~~~

Applications need to write to designated paths such as data volumes or tmpfs. Check all runtime paths such as caches, PID files, temporary files, and logs before enabling read_only.

## 16. Checking existing data and mount-shadowing risks

Mounting onto a path inside a container shadows the image's contents at that target path for the duration of the mount.

For example, an image contains default files in /app/config, but you bind-mount an empty host directory onto /app/config. The app may fail to find those files even though they exist in the image layer.

Before launch:

- Inspect source path contents.
- Confirm the exact target path.
- Check whether the mount shadows needed default files.
- Check if a volume already exists from a previous deployment.
- Identify data needing migration or backup before changing mounts.

With a new named volume, Docker may copy pre-existing image data into the volume per default initialization behavior. Existing volumes retain their own data. Do not assume each container recreation re-initializes the volume from the image.

## 17. Checking volume capacity and filesystems

Before running write-heavy workloads, check capacity and inodes:

~~~bash
df -h /srv/app/data
df -i /srv/app/data
docker system df
~~~

Inspect backing filesystems:

~~~bash
findmnt -T /srv/app/data
lsblk -o NAME,MAJ:MIN,TYPE,SIZE,FSTYPE,MOUNTPOINTS
~~~

For NFS/CIFS or volume plugins, check capacity, quotas, and availability on the storage server. Free space on the host does not guarantee sufficient quota on a remote volume.

For databases, queues, or write-intensive apps, determine:

- Current data size.
- Expected growth rate.
- Space reserved for logs, indexes, WAL, and temporary files.
- Storage quotas or limits.
- Backup and retention policies.

Do not use Docker image cleanup or volume prune to resolve disk exhaustion without verifying which data is safe to delete.

## 18. Checking CPU limits

CPU limits are commonly expressed as quota/period or equivalent CPU count. In Compose, you can configure:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    cpus: 1.5
~~~

Or use other CPU attributes depending on Compose Specification and platform:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    cpu_period: 100000
    cpu_quota: 150000
~~~

A quota of 150000 per 100000 period corresponds to roughly 1.5 CPUs' worth of time per period, if supported by the kernel/controller.

Verify the final config with docker compose config and inspect the container after creation. Do not look only at initial YAML values.

Overly low CPU limits can slow startup, time out health checks, or prevent the app from meeting throughput targets. Balance CPU reservations/weights and hard limits for the workload, and check host CPU capacity.

## 19. Checking memory limits and reservations

A memory limit is a hard cap on cgroup memory usage allowed for the workload. Exceeding it can trigger the kernel OOM killer.

Compose example:

~~~yaml
services:
  api:
    image: example/api:1.0
    mem_limit: 1g
    mem_reservation: 512m
~~~

Field names and semantics may depend on Compose version, deploy mode, and engine. Verify with docker compose config, docker inspect, and actual cgroups.

When choosing a memory limit, account for:

- Application heap or runtime memory.
- Native memory, thread stacks, and buffers.
- Cache and page cache charged to the cgroup by the kernel.
- Sidecar/helper processes, if any.
- Startup peaks, migrations, and warm-up.
- Number of concurrent replicas on the same host.

Setting the limit equal to average usage is usually insufficient. Include headroom for peaks and verify OOM behavior.

## 20. Checking host memory and total budget

Inspect the host:

~~~bash
free -h
docker stats
docker info
~~~

Evaluate the total budget:

~~~text
Memory available for workload
  = Host memory
  - OS and daemon
  - Existing workloads
  - Headroom for peaks and operations
~~~

The sum of container memory limits can exceed physical RAM if the system overcommits. That does not mean every container can simultaneously consume up to its limit.

If multiple services start simultaneously, startup peaks can trigger OOM even when steady-state usage is lower. Consider limiting concurrency, start ordering, and resource headroom.

## 21. Checking PID limits and ulimits

Applications may spawn multiple processes/threads and open file descriptors or sockets. PID limit:

~~~yaml
services:
  worker:
    image: example/worker:1.0
    pids_limit: 200
~~~

Ulimits can be configured:

~~~yaml
services:
  api:
    image: example/api:1.0
    ulimits:
      nofile:
        soft: 4096
        hard: 8192
~~~

Before launch, check:

- Maximum workers/processes for the app.
- Concurrent threads and connections.
- File descriptors needed for sockets, logs, and data files.
- Host and cgroup process limits.
- Ulimits accepted by the Docker daemon/runtime.

Overly low limits can cause fork errors, inability to spawn threads, EMFILE, or connection rejections. Overly high limits can allow a single workload to exhaust host resources.

## 22. Checking I/O and storage constraints

If containers have block I/O limits or weights, verify:

- The device path matches the actual block device backing the volume.
- Kernel and cgroup controllers support them.
- The volume resides on that device.
- BPS/IOPS suffice for startup, recovery, and normal workloads.
- Weights behave meaningfully under actual contention.

Do not apply I/O limits based solely on mount point names. Identify devices with findmnt and lsblk on the host.

For databases, overly low I/O limits can slow recovery, WAL flushes, checkpoints, or health checks. Check latency and queue depth alongside throughput.

## 23. Checking restart policies and health checks

Restart policies govern how Docker handles a container when its main process exits:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
~~~

Common policies include no, on-failure, always, and unless-stopped. Choose according to service lifecycle and operational workflow.

Health check:

~~~yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s
~~~

Confirm the healthcheck executable exists in the image and can run under the container's user. The start period should allow initialization time without being long enough to mask readiness failures.

Unhealthy does not mean the process exited. Restart policies usually react to process exits, not automatically restarting containers merely because health status becomes unhealthy.

## 24. Checking dependencies and startup order

A service may depend on a database, cache, message broker, or service discovery. Compose can declare dependencies:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy

  database:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 10s
      timeout: 5s
      retries: 5
~~~

depends_on with the healthy condition coordinates startup in Compose, but does not replace application retry logic. Dependencies can still disconnect after the API has started.

Before launch:

- Verify service dependencies are declared and on the right networks.
- Verify service DNS names.
- Verify credentials and secrets.
- Check that health checks actually reflect needed readiness.
- Does the app implement retry/backoff and reconnect handling?

## 25. Checking security options before launch

Inspect options that elevate privileges:

- privileged.
- network_mode: host, pid: host, ipc: host, or host cgroup namespace.
- devices and device_cgroup_rules.
- cap_add and cap_drop.
- security_opt.
- Read-write bind mounts of host paths.
- Docker socket or host filesystem mounts.
- user and user namespaces.

For standard services, prefer:

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
~~~

Add capabilities, devices, or host namespaces only when specifically technically justified. Check mount and data permissions before launch.

## 26. Checking logging before launch

Applications should write logs to stdout/stderr or use an appropriate logging driver. Confirm:

- Logs do not contain passwords, tokens, or secrets.
- Log rotation or size limits are configured.
- The logging driver works on the daemon.
- The log destination has sufficient disk space.
- File write permissions exist if the app writes separate log files.

Example local log limits:

~~~yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
~~~

Driver names and options must be verified against the Docker Engine. Unrotated logs can fill the host filesystem.

## 27. Reviewing a complete Compose configuration

Example service with clear preflight setup:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    user: "10001:10001"
    environment:
      APP_MODE: production
      DATABASE_HOST: db.internal
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
      - app-data:/var/lib/app
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    cpus: 1.5
    mem_limit: 1g
    mem_reservation: 512m
    pids_limit: 200
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s
    networks:
      - app-net

volumes:
  app-data:

networks:
  app-net:
    driver: bridge
~~~

This is an illustrative configuration. Resource and health check fields must be verified against the Compose/Engine version in use. Source ./config must exist in the daemon's environment; UID 10001 must have read access; volume data directories must be properly initialized; host port 8080 must be free and bound only to loopback as required.

Render the configuration:

~~~bash
docker compose config
~~~

If the configuration is wrong, fix the source YAML or environment variables and re-render before launching.

## 28. Preflight ports, volumes, and resources using host commands

On a Linux host, an initial check suite:

~~~bash
# Docker daemon and context
docker context show
docker version
docker info

# Listening ports
ss -ltnp
ss -lunp

# Space and inodes
df -h
df -i

# Filesystem and block devices
findmnt -T /srv/app/data
lsblk -o NAME,MAJ:MIN,TYPE,SIZE,FSTYPE,MOUNTPOINTS

# Ownership and permissions
stat -c '%u:%g %a %n' /srv/app/data
namei -l /srv/app/data

# Existing containers and volumes
docker ps -a
docker volume ls
docker network ls
~~~

These commands are a starting point. Run them on the exact Docker daemon host and substitute actual workload paths.

## 29. Creating the container first without starting to inspect config

With the Docker CLI, you can separate create from start:

~~~bash
docker pull example/api:1.4.2
docker create --name api-preflight \
  --publish 127.0.0.1:8080:8080 \
  --mount type=bind,source=/srv/app/config,target=/app/config,readonly \
  --mount source=app-data,target=/var/lib/app \
  --cpus 1.5 \
  --memory 1g \
  --pids-limit 200 \
  --user 10001:10001 \
  example/api:1.4.2
~~~

After create:

~~~bash
docker inspect api-preflight
docker inspect --format '{{json .HostConfig.PortBindings}}' api-preflight
docker inspect --format '{{json .Mounts}}' api-preflight
docker inspect --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}} {{.HostConfig.PidsLimit}}' api-preflight
~~~

Only if the configuration is correct, start it:

~~~bash
docker start api-preflight
~~~

If create failed, fix ports, mounts, resources, or options before retrying. If create succeeded but start fails, inspect runtime, user, entrypoint, and host policies.

## 30. Checking status after launch

After starting, confirm:

~~~bash
docker ps
docker ps -a
docker logs --timestamps --tail=200 api-preflight
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} health={{if .State.Health}}{{.State.Health.Status}}{{end}}' \
  api-preflight
~~~

Check ports:

~~~bash
docker port api-preflight
~~~

Check resources:

~~~bash
docker stats --no-stream api-preflight
~~~

Check mounts:

~~~bash
docker inspect --format '{{json .Mounts}}' api-preflight
~~~

Verify application readiness via health checks or test requests from the proper network/client. A container in the running state does not guarantee the service is ready.

## 31. Detecting dangerous configurations before launch

Certain configurations require careful review:

| Configuration | Risk | How to check |
|---|---|---|
| Publish 0.0.0.0 or omit host IP | Service may open on all interfaces | Confirm clients and firewalls |
| Publish admin ports | Admin interface exposure | Bind loopback/private network only or use a gateway |
| Mount / or /var/run/docker.sock | Broad privileges over host/daemon | Remove unless specifically required |
| Read-write bind mount of broad host directory | App can alter data outside scope | Narrow source and use read-only where possible |
| privileged | Broadened capabilities/device access | Replace with minimal capabilities/devices |
| No memory limit on shared host | One workload can create severe memory pressure | Set budgets and monitor |
| Overly low CPU quota | Startup and health checks may time out | Measure workload and adjust |
| Unlimited logs | Logs can fill disk | Configure rotation |
| Unsuitable restart policy | Restart loops or hard-to-stop services | Choose policy per operations |

Not every item in the table is always wrong. Understand the technical need, access scope, and mitigations before accepting them.

## 32. Common preflight errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Compose config reports empty variable | Missing shell variable or .env | Declare required variables and re-render |
| Image tag does not match release | Using moving tag or wrong tag | Verify digest |
| Port is already allocated | Host port in use by another process/container | Identify owner, pick another port |
| Service unreachable from host | App binds loopback inside container or wrong mapping | Check listen address and port mapping |
| Bind source path does not exist | Wrong path or path on another host | Verify on daemon host |
| Permission denied on volume | UID/GID, ACL, LSM, or server policy | Check numeric owner, groups, ACLs, and policies |
| Volume contains old data | Named volume already existed | Inspect and back up before migration |
| Container OOM killed on start | Low memory limit or startup peak | Measure peak and adjust budget |
| Health check timeout | Slow startup, wrong command, or missing binary | Verify healthcheck and start period |
| Cannot create threads/processes | PID limit or ulimit too low | Check process needs and limits |
| Disk full right after start | Rapidly growing logs, temp, or written data | Check filesystem, rotation, and quotas |
| Compose field ignored/unsupported | Version/platform unsupported | Check Compose/Engine and inspect result |

## 33. Pre-launch preflight checklist

### Image and configuration

- Confirmed the right Docker context and daemon host.
- Confirmed image, tag/digest, architecture, and source registry.
- Checked Entrypoint, Cmd, User, and WorkingDir.
- Rendered Compose config with correct override files, profiles, and environment.
- Required variables are non-empty and properly interpolated.
- Secrets are supplied via an appropriate mechanism and not exposed in logs.

### Ports and networking

- Identified which clients need access to the service.
- Host IP and host port bound to the proper scope.
- Port is not occupied by another process/container.
- Container port matches the address/port the app listens on.
- Firewalls, reverse proxies, and TLS reviewed.
- No unintended admin or debug ports published.

### Volumes and filesystems

- Source paths and target paths are accurate.
- Clearly distinguished bind mounts, named volumes, tmpfs, and plugin volumes.
- Checked owner/group, UID/GID, supplementary groups, and ACLs.
- Considered SELinux/AppArmor and user namespaces if used by the host.
- Read-only/read-write matches intended use.
- Assessed whether mounts shadow image data.
- Capacity, inodes, quotas, and backups meet requirements.

### Resources and runtime

- CPU limit/weight fits the workload.
- Memory limit provides headroom for startup peaks.
- PID limit and ulimits suffice for processes/threads/file descriptors.
- I/O constraints do not slow startup or recovery.
- Health checks have the required binary and suitable initialization time.
- Restart policy fits operational procedures.
- Dependencies and network readiness confirmed.

### Security and operations

- Privileged mode or host namespaces not enabled unnecessarily.
- Docker socket or broad host paths not mounted unnecessarily.
- Unprivileged user and restricted capabilities used.
- Logging has rotation and contains no secrets.
- Observation, rollback, and data handling plans exist.
- Final configuration inspected or verified with equivalent commands.

## Conclusion

Pre-launch checks catch misconfigurations early and reduce risks to the host or data. Verify the right Docker context and image digest, render Compose config with all variables and overrides, inspect ports by host interface and conflicts, verify volume sources/targets along with UID/GID/ACLs/LSMs, and size CPU, memory, PIDs, ulimits, and I/O to the workload. After create, inspect port bindings, mounts, and resource limits before starting; after start, verify logs, health, ports, and resource usage. A container should receive traffic and write data only once critical preflight conditions are confirmed.
