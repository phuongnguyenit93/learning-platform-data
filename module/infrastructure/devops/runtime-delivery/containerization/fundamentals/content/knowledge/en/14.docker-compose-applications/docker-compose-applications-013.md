# Running Multi-Container Applications with Docker Compose

## Setting Resource Limits or Restart Policies and Verifying Actual Container Configuration

Docker Compose allows declaring resource limits and restart policies per service in the Compose file. These settings govern how containers are constrained in CPU, memory, and process count, and how the runtime reacts when a process exits. After deployment, you must verify the configuration actually applied to running containers, because the Compose file on disk may have changed while existing containers continue running with older settings.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Docker Compose organizes containers into an application; inspecting resource limits, restart policies, and runtime state helps operate applications reliably, catch unapplied settings, and troubleshoot incidents with evidence.

### 1. Declaring Resources per Service

Each service can have its own resource limits. Common attributes include:

| Attribute | Meaning | Primary Impact |
|---|---|---|
| `cpus` | Maximum CPU capacity a container can use, in CPU units | Container may be throttled when exceeding quota |
| `mem_limit` | Hard memory limit | Exceeding the limit can trigger an OOM kill |
| `mem_reservation` | Soft/advisory memory reservation | Helps host/runtime handle memory pressure where supported |
| `cpu_shares` | Relative CPU weight during contention | Not a hard core cap |
| `cpuset` | Set of CPU cores the container is permitted to run on | Restricts execution placement; does not express aggregate quota |
| `pids_limit` | Maximum tasks/processes inside the container | Prevents a container from spawning excessive processes |

Example configuration for an API and a worker:

```yaml
services:
  api:
    image: example/orders-api:1.0
    cpus: 1.50
    mem_limit: 768m
    mem_reservation: 256m
    pids_limit: 256

  worker:
    image: example/orders-worker:1.0
    cpus: 0.75
    mem_limit: 512m
    mem_reservation: 128m
    pids_limit: 128
```

In this example, the API has higher CPU and memory limits than the worker. These numbers are illustrative; measure workload profiles, host capacity, and concurrency before setting production limits.

### 2. Distinguishing CPU Limit, CPU Shares, and CPU Set

These three CPU settings address different goals:

- `cpus` caps the CPU time a container can consume within a period. For instance, `cpus: 1.5` corresponds roughly to a limit of one and a half CPUs.
- `cpu_shares` sets relative weight when multiple containers contend for CPU. Higher values receive higher relative priority under contention, without guaranteeing a fixed CPU share or imposing a hard cap.
- `cpuset` pins container execution to specific logical CPUs, such as `"0-2"`. This can help workloads needing affinity, though it requires understanding CPU topology and host allocation.

Example:

```yaml
services:
  api:
    image: example/orders-api:1.0
    cpus: 1.50
    cpu_shares: 1024
    cpuset: "0-3"
```

If only `cpu_shares` is set, a container can still consume plenty of CPU when the host is idle. When a hard ceiling is required, use `cpus` or matching quota settings. When setting `cpuset`, verify that the listed CPUs exist and avoid accidentally crowding multiple critical workloads onto the same core set.

### 3. Memory Limit and Reservation

`mem_limit` is the container's hard memory limit. When a process exceeds the memory permitted by its cgroup, the kernel may invoke OOM handling and kill one or more processes in the cgroup. The container may exit or the application may degrade depending on which process is killed and runtime policy.

`mem_reservation` is a soft level used as reservation/scheduling guidance depending on platform support. It does not replace `mem_limit` and does not guarantee the host can always supply that memory under system-wide pressure.

Example:

```yaml
services:
  api:
    image: example/orders-api:1.0
    mem_reservation: 256m
    mem_limit: 1g
```

An application may use less than 1 GiB depending on workload and host pressure; a 256 MiB reservation does not mean the container always consumes 256 MiB. For a JVM, account for heap, metaspace, thread stacks, direct buffers, and native memory; setting heap equal to the entire memory limit easily leads to OOM kills.

### 4. Limiting Process Count with `pids_limit`

`pids_limit` caps the number of tasks a container can create. On Linux, threads also count toward the PID cgroup limit. This limit protects the host against runaway processes or threads caused by bugs, misconfiguration, or abnormal load.

```yaml
services:
  worker:
    image: example/worker:1.0
    pids_limit: 200
```

If the limit is reached, creating new processes or threads can fail—for instance with `EAGAIN` or a similar runtime error. Do not set the limit so low that the application cannot spawn required thread pools, subprocesses, or monitoring processes. Observe actual workloads and leave headroom.

### 5. Using `deploy.resources` per the Compose Deploy Specification

The Compose Specification includes `deploy.resources` to declare limits and reservations:

```yaml
services:
  api:
    image: example/orders-api:1.0
    deploy:
      resources:
        limits:
          cpus: "1.50"
          memory: 768M
          pids: 256
        reservations:
          cpus: "0.25"
          memory: 256M
```

The `deploy` section targets deployment and scheduler attributes. Exact support depends on the Compose implementation, version, and target platform. Modern Docker Compose supports several resource fields locally, yet you should not assume every `deploy` field carries identical meaning across standalone Docker Engine and Swarm.

For local Compose, service-level attributes such as `cpus`, `mem_limit`, `mem_reservation`, and `pids_limit` express intent directly. If using `deploy.resources`, verify with `docker compose config`, `docker inspect`, and actual cgroup values. When declaring both `mem_limit`/`cpus` and `deploy.resources.limits` on the same service, keep values consistent and aligned with schema support; avoid conflicting duplicate settings.

A reservation is not a hard limit. In Swarm, the scheduler uses reservations to decide whether a node has capacity for a task. In local Compose, a reservation does not guarantee the host has exclusively carved out dedicated physical RAM/CPU for the container.

### 6. Configuring a Service Restart Policy

Compose supports the `restart` field to specify how the runtime handles a container when its process exits:

| Value | Behavior |
|---|---|
| `"no"` | Do not restart container automatically when process exits; default value |
| `always` | Always attempt to restart when container stops; on daemon restart, container is also started per policy |
| `on-failure` | Restart when container exits with a non-zero exit code |
| `on-failure:N` | Restart on failure, up to the specified retry count |
| `unless-stopped` | Restart when container stops, unless explicitly stopped by an operator and kept stopped |

Example:

```yaml
services:
  api:
    image: example/orders-api:1.0
    restart: unless-stopped

  migration:
    image: example/orders-migration:1.0
    restart: "no"

  worker:
    image: example/orders-worker:1.0
    restart: "on-failure:5"
```

Long-running services like an API or worker can use appropriate restart policies. One-off migration jobs generally should not restart indefinitely; the pipeline or operator decides when to rerun after fixing errors.

A restart policy does not replace health checks, readiness, or monitoring. A process can keep running without serving requests; restart policies react only to exit/stop conditions.

### 7. Distinguishing `restart` from `deploy.restart_policy`

Service-level `restart` is the standard setting for containers managed by local Docker Compose. `deploy.restart_policy` belongs to the Deploy Specification and is primarily used in scheduler models such as Swarm:

```yaml
services:
  worker:
    image: example/orders-worker:1.0
    deploy:
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
        window: 120s
```

Attributes like `condition`, `delay`, `max_attempts`, and `window` describe deployment-level restart behavior. Do not automatically treat them as exact equivalents to `restart: on-failure:3` across every Compose runtime. Check your target platform and implementation before relying on these fields.

Do not declare both mechanisms without a clear reason. Having two different policies can cause confusion when sharing the same Compose file between local development and Swarm.

### 8. Restarting a Container vs. Recreating a Container

This distinction is vital when updating a Compose file:

- `docker compose restart`: stops and starts existing containers again. It does not recreate containers from updated Compose settings.
- `docker compose up -d`: creates or updates services; if configuration or images changed in a way requiring recreation, Compose replaces containers to apply them.
- `docker compose up -d --force-recreate`: forces container recreation even when Compose detects no required change.
- `docker compose stop` and `start`: stops/starts previously created containers while preserving their existing container configuration.

For instance, editing `mem_limit` in `compose.yaml` and running `docker compose restart api` does not apply the new limit. You must run `docker compose up -d api` so Compose updates the container to the new configuration; use `--force-recreate` when forcing replacement.

Before recreating services with volumes, verify which data lives in named volumes, bind mounts, or the writable layer. Recreating a container does not delete named volumes, whereas `down -v` or volume removal commands can destroy persistent data.

### 9. Sample Compose File: Resources, Restart, and Healthcheck

Combined example for an API and worker:

```yaml
services:
  api:
    image: example/orders-api:1.0
    ports:
      - "8080:8080"
    environment:
      APP_ENV: production
    cpus: 1.50
    mem_limit: 768m
    mem_reservation: 256m
    pids_limit: 256
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s

  worker:
    image: example/orders-worker:1.0
    environment:
      APP_ENV: production
    cpus: 0.75
    mem_limit: 512m
    mem_reservation: 128m
    pids_limit: 128
    restart: on-failure:5
```

Healthcheck tracks health status evaluated by Docker via the declared command. It does not automatically restart a container solely for turning `unhealthy`; restart policies react to stopped/exited processes per their conditions. If automatic recovery is needed when healthchecks fail while the process stays alive, use suitable monitoring or orchestration.

In this example, `/app/healthcheck` must exist and be executable inside the image. Never assume every image includes `curl` or a shell; package a purposeful health endpoint or client instead.

### 10. Validating Merged and Interpolated Compose Files

Before deploying, validate syntax and view the configuration after Compose merges `-f` files, applies overrides, and interpolates variables:

```bash
# Validate syntax only without printing contents
docker compose config --quiet

# List services after parsing files
docker compose config --services

# Display the resolved configuration
docker compose config
```

`docker compose config` helps inspect values after merging and interpolation, though output may expose environment values or sensitive settings depending on how they are declared. Never paste full output into public CI logs, tickets, or chats. `docker compose config --environment` prints variables used for interpolation; run it only in controlled environments.

`config` output reflects the configuration Compose commands will use. It does not prove running containers were created from that version of the file. To inspect actual runtime settings, inspect containers with `docker inspect` and cgroup metrics.

### 11. Checking Service and Container Status

Compose commands show which services are running, exited, or restarting:

```bash
# List services/containers
docker compose ps

# Include stopped containers
docker compose ps --all

# Get container ID of a service
docker compose ps -q api

# View recent logs
docker compose logs --tail=100 api

# Follow live logs
docker compose logs --follow api

# View processes inside containers
docker compose top api
```

`docker compose ps` shows status and port mappings. `docker compose logs` helps investigate startup failures or OOM-related messages from the application or runtime. `docker compose top` shows running processes in the service, though it does not replace checking cgroup limits.

### 12. Inspecting Container Configuration with `docker inspect`

`docker inspect` reads configuration and state of created containers. Obtain the container ID with `docker compose ps -q api`, then inspect specific fields:

```bash
# Get container ID
docker compose ps -q api

# Inspect restart policy and restart count
docker inspect --format \
  'Restart={{.HostConfig.RestartPolicy.Name}} MaxRetry={{.HostConfig.RestartPolicy.MaximumRetryCount}} Count={{.RestartCount}}' \
  <container-id>

# Inspect memory and CPU limits
docker inspect --format \
  'Memory={{.HostConfig.Memory}} MemoryReservation={{.HostConfig.MemoryReservation}} NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} PidsLimit={{.HostConfig.PidsLimit}}' \
  <container-id>

# Inspect current state
docker inspect --format \
  'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Restarting={{.State.Restarting}}' \
  <container-id>
```

Numeric values in `docker inspect` are typically expressed in low-level units such as bytes or nanocpus. For example, `Memory=805306368` equals 768 MiB; `NanoCpus=1500000000` equals 1.5 CPUs. If a field reads `0` or `null`, that specific limit may not be set via that field; cross-check CPU quota/shares and actual runtime limits.

Avoid dumping all of `.Config.Env` or full JSON inspect output to logs because container environments may hold tokens, passwords, or sensitive info. Use `--format` to select only non-secret fields you need to verify.

### 13. Checking Live Resource Usage with `docker stats`

`docker inspect` reports container configuration; `docker stats` reports live consumption:

```bash
# Monitor all containers
docker stats

# Check only containers belonging to the api service
docker stats --no-stream $(docker compose ps -q api)
```

Typical columns include CPU %, memory usage/limit, network I/O, block I/O, and process count. These are point-in-time observations, not configuration definitions. A container using 200 MiB does not mean its memory limit is 200 MiB.

To interpret accurately:

- Compare memory usage against memory limit to assess headroom.
- Check CPU throttling if the app feels sluggish even when CPU usage looks modest.
- Watch process/thread counts when thread- or subprocess-creation errors appear.
- Observe trends over time instead of concluding from a single sample.
- Combine application, host, and cgroup metrics to separate resource starvation from logic bugs.

### 14. Verifying Cgroup Limits Inside Containers

Docker enforces resource controls through Linux cgroups. On cgroup v2 systems, common files include:

| File | Meaning |
|---|---|
| `/sys/fs/cgroup/memory.max` | Hard memory limit; `max` means unlimited at that cgroup |
| `/sys/fs/cgroup/memory.current` | Memory currently charged to the cgroup |
| `/sys/fs/cgroup/cpu.max` | CPU quota and period; `max` denotes no hard quota |
| `/sys/fs/cgroup/cpu.stat` | Usage and throttling statistics |
| `/sys/fs/cgroup/pids.max` | Maximum task/process limit |
| `/sys/fs/cgroup/pids.current` | Current task/process count |

You can inspect inside the container if the image includes a shell and permission to read the cgroup filesystem:

```bash
docker compose exec api sh -c '
  printf "memory.max="; cat /sys/fs/cgroup/memory.max
  printf "memory.current="; cat /sys/fs/cgroup/memory.current
  printf "cpu.max="; cat /sys/fs/cgroup/cpu.max
  printf "pids.max="; cat /sys/fs/cgroup/pids.max
  printf "pids.current="; cat /sys/fs/cgroup/pids.current
'
```

In cgroup v2, `cpu.max` uses `quota period` format—for instance, `150000 100000` represents a 1.5 CPU quota. `max 100000` means no hard CPU quota at that cgroup level. Cgroup v1 uses a different directory tree and filenames such as `memory.limit_in_bytes` or `cpu.cfs_quota_us`; do not assume v2 paths apply everywhere.

Minimal containers may lack a shell or mount cgroup filesystems differently. In those cases, use `docker inspect`, `docker stats`, or host-side diagnostic tools. Cgroups can also be nested across levels; effective limits depend on parent cgroups and host configuration.

### 15. Reading Restart Counts and Investigating Restart Loops

When a container restarts repeatedly, inspect status and logs:

```bash
docker compose ps --all
docker compose logs --tail=200 api
docker inspect --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}} Error={{.State.Error}}' \
  <container-id>
```

Common causes:

- Application exits with non-zero exit code due to missing config or startup failure.
- Process is OOM-killed because `mem_limit` is too low or there is a memory leak.
- Entrypoint or command finishes and exits while a restart policy keeps restarting it.
- Dependency is unready and the application lacks proper retry/backoff.
- Misconfigured healthcheck; remember that `unhealthy` status alone does not trigger restart policies.
- New image or command introduces a bug after container recreation.

Do not inflate restart counts by manually restarting repeatedly before gathering logs and exit states. With a deterministic config error, restarting only repeats the same crash. Fix the root cause, verify configuration, and then redeploy.

### 16. Modifying Resources or Restart Policies and Applying Changes

A controlled update procedure:

1. Edit resource or restart fields in the Compose file.
2. Validate syntax and interpolation with `docker compose config --quiet`.
3. Check running services and current container IDs via `docker compose ps`.
4. Run `docker compose up -d <service>` so Compose applies changes and recreates containers when needed.
5. To force recreation, run `docker compose up -d --force-recreate <service>`.
6. Retrieve the new container ID and recheck `.HostConfig`, restart policy, and cgroup values.
7. Monitor logs, `docker stats`, health status, and application behavior after updating.

Example:

```bash
docker compose config --quiet
docker compose up -d api
docker compose ps api
docker inspect <new-container-id>
docker stats --no-stream <new-container-id>
```

Never use `docker compose restart` to apply YAML resource changes. That command simply restarts the existing container with its previously created settings. When configuration changes, Compose must recreate the container.

### 17. Verifying Actual Configuration Without Exposing Secrets

Compose can interpolate variables from the shell, `.env`, or specified files. Commands that print resolved configuration can expose sensitive values if secrets are passed as environment variables.

Prefer inspecting targeted fields:

```bash
# Validate Compose file without printing the entire config
docker compose config --quiet

# Retrieve only restart policy and resource settings
docker inspect --format \
  'Restart={{.HostConfig.RestartPolicy.Name}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}}' \
  <container-id>

# View current resource usage
docker stats --no-stream <container-id>
```

Avoid these actions in shared terminals or logs:

- `docker compose config` when output may contain interpolated secrets.
- Unrestricted `docker inspect` output if `.Config.Env` holds credentials.
- `docker compose exec service env` or `printenv` dumping the entire environment.
- Printing secret files or command lines containing tokens into CI logs.

If you need to check a non-sensitive variable, query that single key through the application or a controlled check tool. For secrets, inspect only metadata/status such as "file exists", "readable", "configured", or secret manager version/reference—never print the secret value.

### 18. Resource Limits and Restart Policies Do Not Replace Health or Readiness

Resource limits govern how much capacity a container may consume. Restart policies react when a container stops under specified conditions. Healthchecks evaluate container health. Orchestrator readiness determines whether an instance should receive traffic. These are separate mechanisms.

Examples:

- API suffers CPU throttling while the process stays alive: restart policies will not intervene; monitor latency and CPU metrics.
- API gets OOM-killed: container exits and restart policies may relaunch it; raise/tune memory limits or reduce memory usage.
- Healthcheck reports `unhealthy` while the process continues running: Docker Compose does not auto-restart solely based on this status.
- Database is not ready yet: application can retry without reaching readiness rather than crash-looping.

In local Compose, healthchecks help surface status and gate service dependencies when using `depends_on` with `condition: service_healthy` on supporting Compose versions. They do not replace application error checking or guarantee automated recovery.

### 19. Common Issues

| Symptom | Possible Cause | Investigation / Resolution |
|---|---|---|
| Edited `mem_limit` yet container keeps old limit | Ran only `docker compose restart` | Run `docker compose up -d` to recreate and verify with `docker inspect` |
| CPU never exceeds lower threshold even on idle host | CPU quota or `cpuset` constraint | Check `NanoCpus`, `CpuQuota`, `CpuPeriod`, `cpuset`, and cgroups |
| High CPU usage exceeds expected share | `cpu_shares` is a relative weight, not a hard cap | Use `cpus` when a hard limit is required |
| Container shows `OOMKilled` | Memory limit too low or app uses too much RAM | Check `.State.OOMKilled`, memory stats, and cgroup usage |
| Worker fails to spawn threads/processes | `pids_limit` set too low | Check `PidsLimit`, `pids.current`, and concurrency requirements |
| Container restarts continuously | Process exiting, bad config, or OOM | Check exit code, logs, restart count, and OOM state |
| Container unhealthy yet does not restart | Healthcheck is not a restart policy | Use proper monitoring/orchestration or fix the app |
| `deploy.resources` does not behave as expected | Compose implementation/platform differs in support | Check `docker compose version`, `config` output, and `docker inspect` |
| `docker compose config` leaks credentials | Output prints interpolated environment values | Do not share output; use `--quiet` and selective inspect formats |
| YAML settings mismatch running container | Container has not been recreated | Compare Compose config with `docker inspect`, then run `up -d` |

### 20. Operational Checklist

- [ ] Set CPU, memory, and PID limits based on measured workloads with headroom.
- [ ] Distinguish CPU hard limits, CPU shares, and CPU sets.
- [ ] Understand that `mem_reservation` does not replace `mem_limit`.
- [ ] Choose restart policies matching long-running services versus one-off jobs.
- [ ] Distinguish service-level `restart` from platform-specific `deploy.restart_policy`.
- [ ] Do not expect `docker compose restart` to apply new YAML settings.
- [ ] Validate Compose config before deploying.
- [ ] Check status and container IDs with `docker compose ps`.
- [ ] Verify applied resource/restart settings with `docker inspect`.
- [ ] Monitor live consumption with `docker stats` and cgroup metrics.
- [ ] Diagnose restart loops via logs, exit codes, `OOMKilled`, and `RestartCount`.
- [ ] Never dump environments, secrets, or full inspect/config outputs into logs.
- [ ] After updates, confirm the container was recreated and new settings took effect.

Docker Compose allows declaring resource limits and restart policies per service, yet settings in the file are merely inputs when creating containers. To know what limits and policies the system actually runs with, cross-check resolved Compose configuration with `docker inspect`, cgroups, and `docker stats`. When changing resource or restart behavior, recreate the service with `docker compose up -d`, inspect the new container, and monitor post-deploy state; doing so catches unapplied settings, resource exhaustion, and restart loops early.
