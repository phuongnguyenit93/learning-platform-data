# Slow Builds or Applications Due to Cache, Bind Mount I/O, or CPU Throttling

> **Chapter:** Common Container Troubleshooting

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. Container performance is affected across multiple layers: Docker build cache and build-tool caches, the I/O path between host and container across bind mounts, and CPU limits enforced by cgroups.

When an image build takes too long or an application runs slowly, raising CPU or wiping all caches right away rarely addresses the true cause. You must identify which phase is slow, measure CPU and I/O, verify whether caches are actually reused, evaluate where mounted data resides, and read cgroup throttling counters. Only then should you change one factor at a time and re-measure to pinpoint where gains come from.

This lesson explains how to distinguish three problem groups: caches accelerating or slowing builds, bind mounts adding I/O latency, and CPU throttling forcing processes to wait for quota. Examples use Docker CLI and Compose; cgroup inspection focuses on Linux hosts while noting differences when Docker runs inside Docker Desktop or WSL 2.

## 1. Distinguishing Three Symptom Groups

First, identify which operation is slow:

- **Slow image build:** the build command spends excessive time on one or more instructions, re-downloads dependencies repeatedly, transfers a huge context, or fails to reuse layer caches.
- **Slow file reads/writes in the app:** startup, module imports, source access, database files, or file watchers lag when data traverses a bind mount.
- **CPU-bound application slowness:** high request latency, low throughput, or growing worker backlogs while the cgroup hits CPU quota limits or the host lacks CPU capacity.

A single container can suffer from multiple factors simultaneously. For example, a Node.js app mounting an entire repository from a host drive, scanning tens of thousands of files at startup, while capped at 0.5 CPU. Startup time then reflects metadata I/O overhead, CPU throttling, and uncached dependencies combined.

| Symptom | Suggestive Clues | Starting Tools |
|---|---|---|
| Repeated builds stay very slow | Dependency-install layers rerun even when only source changed | Build output, `buildx` plain progress |
| Large build context | Context transfer takes long or context size is huge | `.dockerignore`, build logs |
| App slow on heavy file access | High I/O wait or metadata ops, especially over bind mounts | `iostat`, `pidstat`, comparing bind mount vs. volume |
| High CPU% and rising throttling | Cgroup exhausts quota across many periods | `docker stats`, `cpu.stat`, `cpu.max` |
| Low CPU% yet app still slow | Possibly waiting on I/O, locks, dependencies, or tiny quota | PSI, I/O metrics, application tracing |
| Slow startup after every recreate | Caches sit in writable layer or unpersisted volume | Volume mappings, startup logs, cache locations |

Never conclude from a single metric snapshot. Establish a baseline, run the identical workload under identical conditions, and compare multiple samples.

## 2. Establishing a Baseline Before Optimizing

Record enough detail to repeat measurements:

1. Exact build command, Dockerfile, build context, and active builder.
2. Image tag/digest, cache status, and duration of each build step.
3. CPU limit settings, host CPU count, and replica count.
4. Bind mounts, named volumes, host paths, and read/write modes.
5. Startup time, request latency, throughput, error rate, and queue depth.
6. Docker Engine/Desktop version, host OS, and WSL environment if applicable.

Check running containers:

```bash
docker ps
docker stats --no-stream
```

Extract mount config and CPU limits for a container:

```bash
docker inspect api-service
```

Or print selected fields:

```bash
docker inspect --format \
  'Image={{.Config.Image}} CPUQuota={{.HostConfig.CpuQuota}} CPUPeriod={{.HostConfig.CpuPeriod}} NanoCpus={{.HostConfig.NanoCpus}} Mounts={{json .Mounts}}' \
  api-service
```

Save measurements alongside timestamps. Changing CPU limits, volume types, and build caches all at once makes it impossible to know which change helped.

## 3. How Docker Build Cache Works

Docker builds images from Dockerfile instructions. Each instruction produces or uses a layer, and the builder can reuse prior results when relevant inputs have not changed.

Example:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
RUN npm run build
CMD ["node", "dist/index.js"]
```

If only files in `src/` change, the builder can reuse all steps before `COPY src/`, including the dependency-installation layer. If `package-lock.json` changes, copying manifests and `npm ci` are invalidated, causing downstream steps to rerun.

Cache keys depend on the instruction and the inputs evaluated by the builder—such as copied file contents, build arguments, mounts, or source states depending on instruction and builder type. Never assume identical Dockerfile lines alone guarantee layer reuse.

### 3.1. Ordering Instructions to Preserve Cache

Place stable inputs earlier and frequently changing source files later:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
RUN npm run build
```

If `COPY . .` precedes `RUN npm ci`, any unignored edit in the context invalidates the copy layer and forces dependency installation to rerun. Separating manifests/lockfiles first stabilizes the dependency cache.

Ordering must match your app. If install scripts need extra config files or workspace manifests, copy all of them before running the package manager. In monorepos, the dependency graph may span multiple nested manifests and lockfiles.

### 3.2. Shrinking the Build Context

An oversized context increases packaging, transfer, and checksum computation time. Exclude unneeded build files via `.dockerignore`.

Example:

```gitignore
.git
node_modules
coverage
tmp
*.log
.env
.env.*
dist
```

Do not copy this list blindly into every project. If your Dockerfile copies a host-built `dist/` folder, do not ignore it. If it needs sample config files, keep them; pass real secrets through proper secret mounts rather than the build context.

When build logs show lengthy context-loading times, inspect:

- Local dependency directories like `node_modules/`, `.venv/`, or `.gradle/`.
- Stale build outputs and test coverage directories.
- Repository metadata like `.git/` when unneeded for building.
- Log files, IDE caches, and temp files.
- Secrets, private certificates, and local data outside the artifact.

Smaller contexts speed transfers and reduce the risk of leaking sensitive data to the builder.

## 4. Recognizing Cache Hits and Cache Misses in Build Logs

Use plain progress to see which instructions re-execute:

```bash
docker build --progress=plain -t orders-api:dev .
```

With `buildx`:

```bash
docker buildx build --progress=plain \
  --tag orders-api:dev \
  .
```

BuildKit marks reused steps as `CACHED`. When a step is uncached, inspect that instruction and any inputs modified upstream.

Common causes of cache misses:

- Contents of files in `COPY` or `ADD` changed.
- Instruction text or ordering changed.
- A build argument referenced by that step changed.
- Base image updated or builder resolved different inputs.
- Cache was pruned or a fresh builder lacks prior cache.
- A step depends on unstable inputs or external state.

If the package manager re-downloads dependencies on every build, check whether the manifest/lockfile copy layer hit cache. If the app compile step reruns while dependency install hits cache, that is normal when source code changed.

### 4.1. Distinguishing Build Cache from Package Manager Cache

At least two distinct caches exist:

- **Docker layer cache:** stores instruction outputs for builder reuse.
- **Package manager cache:** stores package archives or metadata so subsequent installs skip network downloads.

A dependency-install layer can be invalidated while the package manager cache still survives if using a cache mount. Conversely, if the Docker layer itself hits cache, the package manager does not run at all.

BuildKit supports cache mounts to persist tool caches across builds without baking them into the final image:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci

COPY src/ ./src/
RUN npm run build
```

Cache mounts require a BuildKit-capable builder and matching Dockerfile syntax. Caches can be evicted, so never treat them as mandatory persistent storage or sole application data. `npm ci` still installs strictly per the lockfile; the cache simply avoids re-downloading packages where valid.

Example with `apt`:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Cache mount settings must respect package manager and base image semantics. Never clear or retain caches arbitrarily in ways that corrupt package metadata.

## 5. When to Use `--no-cache` and When Not To

`--no-cache` forces the builder to re-execute steps instead of reusing Docker layer cache:

```bash
docker build --no-cache --progress=plain -t orders-api:debug .
```

Use it to verify a build reproduces cleanly from scratch, investigate suspicious cached output, or test package updates. It slows builds and forces package managers to re-fetch dependencies.

`--no-cache` does NOT:

- Widen the context root.
- Restore files excluded by `.dockerignore`.
- Fix invalid `COPY` paths.
- Update a digest-pinned base image automatically.
- Automatically wipe package manager cache mounts.
- Speed up a running application.

`--pull` instructs the builder to check/fetch the base image for the active reference:

```bash
docker build --pull -t orders-api:debug .
```

If the Dockerfile pins an old digest, `--pull` still retrieves that exact digest. To pick up new patches, deliberately update the base image reference, rebuild, and retest.

Avoid making `--no-cache` the default for routine builds. Keep controlled caching for speed, reserving clean builds for targeted verification.

## 6. Managing Builder Cache and Shared Caches

View builder cache size:

```bash
docker buildx du
```

Some environments use the classic builder command:

```bash
docker builder du
```

Availability and syntax vary by Docker version. If unsupported, check the active builder and CLI/Engine versions.

Prune cache:

```bash
docker buildx prune
```

Or:

```bash
docker builder prune
```

Pruning discards reusable cache and slows subsequent builds. Never run broad prunes on shared builders without knowing which workloads or pipelines rely on that cache. When freeing space, preview scope and use filters aligned with environment policy.

## 7. Bind Mounts and the I/O Path

A bind mount attaches a specific host path to a container path.

Example:

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/src",target=/app/src \
  node:22-alpine \
  ls -la /app/src
```

With bind mounts, container reads and writes traverse the host filesystem or the container platform's file-sharing layer. On native Linux, both share the host kernel and filesystem. On Docker Desktop, containers run inside a Linux VM, so bind mounts traverse a host-to-VM sharing mechanism. Characteristics and overhead depend on OS, filesystem, Docker Desktop version, and path type.

Workloads sensitive to bind-mount overhead:

- Package managers scanning and reading thousands of small files.
- Runtimes importing many modules during startup.
- Bundlers or compilers stat-ing and watching large file trees.
- File watchers monitoring massive directories.
- Databases or apps performing many synchronous small-file writes onto a bind mount.
- Test suites creating and deleting numerous temporary files.

Not every bind mount is slow. Mounting a small config file or lightly accessed source tree can be completely fine. Measure the actual workload instead of guessing purely from mount type.

## 8. Distinguishing Bind Mounts, Named Volumes, and Container Filesystems

| Storage Type | Data Location | Common Use Cases |
|---|---|---|
| Writable layer | Container writable layer | Temp files, data tied to container lifecycle |
| Bind mount | Explicit path on host | Source code, configs, or files edited directly on host |
| Named volume | Managed by Docker | Database data, dependency caches, data surviving recreate |

Named volumes are particularly helpful when an app touches many small files that do not require direct host editing. On Docker Desktop, Docker-managed volumes can bypass part of the host-VM sharing overhead compared to bind mounts, depending on architecture and version.

Example named volume for application data:

```bash
docker volume create orders-data

docker run -d \
  --name orders-db \
  --mount type=volume,source=orders-data,target=/var/lib/orders \
  postgres:16
```

Bind mounts fit when developers edit source on the host and expect live updates inside the container. Named volumes fit internal state like database files or dependency caches. Never switch database storage from a bind mount to a volume without a backup, migration, and verification plan.

## 9. Optimizing Bind Mounts for Development Environments

A dev configuration can bind-mount source code while keeping dependencies inside a named volume:

```yaml
services:
  api:
    image: node:22-alpine
    working_dir: /workspace
    command: sh -c "npm ci && npm run dev"
    volumes:
      - .:/workspace
      - node_modules:/workspace/node_modules
    ports:
      - "3000:3000"

volumes:
  node_modules:
```

In this setup:

- Source code is bind-mounted so developers edit on the host.
- `node_modules` sits inside a named volume, preventing host `node_modules` from replacing container dependencies.
- The named volume preserves dependencies across container recreations.
- When the lockfile changes, rerun the dependency installation step appropriately.

Running `npm ci` on every container start still reinstalls dependencies and slows startup. Consider isolating dependency installation to controlled runs, pre-baking into a dev image, or checking lockfile changes first—never skipping reinstalls when the lockfile actually changes.

### 9.1. Mount Only Necessary Directories

Avoid bind-mounting an entire home directory or huge repository if the app only needs source code and a couple of configs:

```yaml
services:
  api:
    volumes:
      - ./src:/workspace/src
      - ./config:/workspace/config:ro
```

Mount configs read-only if the app does not modify them. Reducing shared file counts cuts metadata scans and prevents containers from accidentally modifying source files.

### 9.2. Do Not Shadow Critical Image Contents

Mounting a directory onto a path that already holds files in the image hides those image files for the duration of the mount. For example, mounting an empty host directory onto `/app/node_modules` hides dependencies installed in the image.

If modules vanish after enabling a bind mount, check whether a mount target shadowed image-built content. Use a dedicated named volume for dependencies or narrow the mount target.

### 9.3. File Watchers and Polling

Some watchers rely on filesystem events propagated from the host through the sharing layer. When events do not arrive reliably, tools fall back to polling. Polling scans files periodically, adding I/O and CPU load, especially on large repositories.

If a dev server lags:

- Check how many files the watcher monitors.
- Exclude `node_modules`, build outputs, and generated folders from the watcher.
- Prefer native file events where reliably supported.
- Enable polling only when required, tuning intervals reasonably.
- Store dependencies in a named volume if appropriate.
- Compare responsiveness when source lives in the WSL 2 Linux filesystem vs. shared Windows drives.

On WSL 2, files inside the Linux distro filesystem exhibit different I/O behavior than paths accessed via `/mnt/c` or Windows mounts. Measure in your real environment and follow Docker Desktop/WSL guidance for your version.

## 10. Measuring I/O Instead of Guessing

Useful Linux host utilities:

```bash
iostat -xz 1
```

Displays periodic block device stats. Watch latency, queue depth, and utilization; high device utilization alone does not prove a specific container caused it.

```bash
pidstat -d 1
```

Tracks per-process I/O if `sysstat` is installed.

```bash
vmstat 1
```

Observes run queues, memory, swap, and host-wide I/O wait.

```bash
docker stats --no-stream api-service
```

Correlate with application metrics to see which requests stall. If needed, run small lab read/write tests across mount types to compare:

- Host bind mount.
- Named volume.
- Internal container filesystem.
- WSL filesystem path when using Docker Desktop/WSL.

Never run destructive write benchmarks against production data directories or live volumes. Use temporary directories and representative workloads, noting file sizes, counts, concurrency, and page-cache state.

## 11. What Is CPU Throttling?

Cgroups cap how much CPU a group of processes may consume. Docker configures CPU limits via `--cpus`, `--cpu-quota`, `--cpu-period`, or equivalent Compose fields.

Example:

```bash
docker run -d \
  --name api-limited \
  --cpus=0.5 \
  orders-api:2.4
```

A `0.5` CPU cap is typically enforced via CFS bandwidth quota per period. Once processes in the cgroup consume their quota before the next period starts, the kernel throttles them until the new period. Throughput drops and latency spikes even while the host has idle CPU capacity at other moments.

CPU throttling differs from high CPU usage:

- CPU usage measures CPU time consumed.
- Throttling reflects the cgroup being paused because its quota ran out.
- CPU pressure measures tasks waiting for CPU due to quota or host contention.
- CPU weight/shares govern relative priority under contention, not hard caps like quotas.

## 12. Observing CPU with `docker stats` and `inspect`

Monitor a container:

```bash
docker stats api-limited
```

Take a single sample:

```bash
docker stats --no-stream api-limited
```

`docker stats` displays CPU percentage and memory usage. It does not directly display CFS throttled period counts, and CPU% is not the percentage of time requests spent stalled.

Inspect CPU settings:

```bash
docker inspect --format \
  'NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} Cpuset={{.HostConfig.CpusetCpus}}' \
  api-limited
```

Fields equal `0` when unset. `NanoCpus` expresses CPU allowance in billionths of a CPU; `CpuQuota` and `CpuPeriod` specify explicit quota and period; `CpusetCpus` pins allowed CPUs. Cross-check against live cgroup files and parent cgroups.

In Compose, resource limit syntax depends on Compose mode and deployment target. Example for supporting setups:

```yaml
services:
  api:
    image: orders-api:2.4
    cpus: 0.5
```

Inspect runtime state after deployment with `docker inspect`, because Compose files are declarative inputs while the runtime config is what the kernel enforces.

## 13. Reading `cpu.stat` in cgroups v2

On Linux hosts running cgroups v2, the unified hierarchy is typically mounted at `/sys/fs/cgroup`. Find the container's host PID:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' api-limited)
cat /proc/$PID/cgroup
```

The unified line usually looks like:

```text
0::/system.slice/docker-<container-id>.scope
```

The path after `0::` locates the container's cgroup in the hierarchy. After identifying the mountpoint and path, read:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.max
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.stat
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.pressure
```

Example `cpu.max`:

```text
50000 100000
```

This grants 50,000 microseconds of CPU quota per 100,000-microsecond period (0.5 CPU average). If the first field is `max`, no CPU quota is enforced at that level.

Example `cpu.stat`:

```text
usage_usec 184250000
user_usec 153000000
system_usec 31250000
nr_periods 12000
nr_throttled 3400
throttled_usec 87500000
```

Common fields:

- `usage_usec`: total CPU time consumed.
- `user_usec`: user-mode CPU time.
- `system_usec`: kernel-mode CPU time.
- `nr_periods`: elapsed quota periods.
- `nr_throttled`: periods during which throttling occurred.
- `throttled_usec`: recorded throttled duration in microseconds.

Exact fields depend on kernel version; inspect the live files on your host.

### 13.1. Computing Deltas Over Time

Counters in `cpu.stat` are cumulative. Take two samples separated by a time window and compute:

```text
Delta periods = periods_sample_2 - periods_sample_1
Delta throttled = throttled_sample_2 - throttled_sample_1
Throttled period ratio = Delta throttled / Delta periods × 100%
```

Example:

| Counter | Sample 1 | Sample 2 |
|---|---:|---:|
| `nr_periods` | 1000 | 1600 |
| `nr_throttled` | 100 | 340 |
| `throttled_usec` | 2,000,000 | 9,000,000 |

During this sampling window:

- Delta periods = `600`.
- Delta throttled = `240`.
- Throttled period ratio = `40%`.
- Delta throttled time = `7,000,000` microseconds.

This ratio reflects throttled periods per cgroup counters, not the percentage of requests slowed down. Correlate with CPU usage, p95/p99 latency, throughput, queue depth, and runnable thread counts.

### 13.2. Reading CPU Pressure

If the kernel exposes PSI for cgroups:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.pressure
```

Example:

```text
some avg10=12.50 avg60=8.20 avg300=4.10 total=18300000
```

`some` indicates at least one task stalled waiting for CPU. `avg10`, `avg60`, and `avg300` report average stall percentages over those intervals; `total` tracks cumulative stall microseconds.

CPU pressure can stem from host contention or `cpuset` constraints, not solely quotas. If `nr_throttled` climbs alongside PSI, quota is likely part of the cause. If PSI climbs without throttling increasing, inspect host load, `cpuset`, and neighboring cgroups.

## 14. cgroups v1 Metric Differences

Under cgroups v1, the CPU controller typically exposes:

| File | Meaning |
|---|---|
| `cpu.cfs_quota_us` | CPU quota per period |
| `cpu.cfs_period_us` | Period length |
| `cpu.stat` | `nr_periods`, `nr_throttled`, `throttled_time` |
| `cpu.shares` | Relative CPU weight |
| `cpuacct.usage` | Total CPU time, typically in nanoseconds |

Find controller paths from `/proc/PID/cgroup` and matching mountpoints with `findmnt -t cgroup`. `cpu` and `cpuacct` may live in separate hierarchies.

Example:

```bash
cat CPU_CGROUP_PATH/cpu.cfs_quota_us
cat CPU_CGROUP_PATH/cpu.cfs_period_us
cat CPU_CGROUP_PATH/cpu.stat
```

## 15. Determining Whether CPU Throttling Is the Primary Cause

Combine multiple signals:

| Signals | Likely Assessment | Next Step |
|---|---|---|
| High CPU%, rising throttling, rising latency | Quota may be too low for load | Check `cpu.max`, raise quota cautiously or optimize CPU work |
| Low average CPU%, rising throttling | Tight quota or bursty workload burns quota early | Check quota/period, concurrency, and fine-grained samples |
| High CPU%, flat throttling | CPU heavily utilized without hitting quota | Check host capacity and CPU pressure |
| High CPU pressure, flat throttling | Host CPU contention or `cpuset` limit | Inspect host load, `cpuset`, and peer workloads |
| Low CPU%, low PSI, high latency | Likely I/O, locks, or downstream dependency | Measure I/O and trace inside application |

Never raise CPU limits just to make CPU% look lower. If the bottleneck is bind-mount I/O or a database, adding CPU will not cut request latency and may overload downstream services.

## 16. Timing Builds Stage by Stage

Run `--progress=plain` and time each instruction. Analysis workflow:

1. Identify the first step taking significant time.
2. Classify it: network download, dependency install, compilation, context transfer, or tests.
3. Verify whether the step hits cache on subsequent builds.
4. Change one small input to verify which layers invalidate.
5. Re-measure after reordering the Dockerfile or adding cache mounts.

If slow at `RUN npm ci`, check networking, package manager caches, and lockfiles. If slow at `COPY . .` or loading context, check context size and `.dockerignore`. If slow compiling, inspect builder CPU quota, worker concurrency, and host resources.

BuildKit builders may run inside separate containers or VMs depending on the driver. The runtime app's CPU limit is not necessarily the builder's CPU limit. When builds crawl, inspect the builder/host resources rather than reading `docker stats` on an application container.

## 17. Lab: Comparing Bind Mounts vs. Named Volumes

Goal: compare the same multi-file read workload across both mount types in a test environment.

Create a host directory containing many small files:

```bash
mkdir -p io-lab/files
for n in $(seq 1 2000); do
  printf 'sample-%s\n' "$n" > "io-lab/files/file-$n.txt"
done
```

Create a named volume:

```bash
docker volume create io-lab-data
```

Copy sample data into the volume using a one-off container:

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/io-lab/files",target=/source,readonly \
  --mount type=volume,source=io-lab-data,target=/target \
  alpine:3.20 \
  sh -c 'cp -R /source/. /target/'
```

Measure listing/reading via the bind mount:

```bash
time docker run --rm \
  --mount type=bind,source="$(pwd)/io-lab/files",target=/data,readonly \
  alpine:3.20 \
  sh -c 'find /data -type f -exec cat {} \; >/dev/null'
```

Measure the same workload on the named volume:

```bash
time docker run --rm \
  --mount type=volume,source=io-lab-data,target=/data,readonly \
  alpine:3.20 \
  sh -c 'find /data -type f -exec cat {} \; >/dev/null'
```

Repeat each run a few times, noting environment and run order. Results vary substantially across native Linux, Docker Desktop, and WSL 2, and initial runs reflect cold page cache. This is an intra-environment comparison lab, not a universal benchmark.

Clean up after confirming the test data is no longer needed:

```bash
docker volume rm io-lab-data
rm -rf io-lab
```

Only run cleanup against the exact lab path created above. Never substitute real data directories.

## 18. Lab: Observing CPU Throttling

Run a CPU-bound workload inside a quota-limited test container:

```bash
docker run -d --name cpu-lab \
  --cpus=0.5 \
  alpine:3.20 \
  sh -c 'while :; do :; done'
```

Observe CPU:

```bash
docker stats --no-stream cpu-lab
```

Retrieve the host PID and inspect cgroup membership:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' cpu-lab)
cat /proc/$PID/cgroup
```

On a cgroups v2 host, locate the container's cgroup directory and read `cpu.max`, `cpu.stat`, and `cpu.pressure`. Wait briefly, read `cpu.stat` again, and compute deltas for `nr_periods`, `nr_throttled`, and `throttled_usec`.

Stop and remove the lab:

```bash
docker rm -f cpu-lab
```

Never run busy CPU loops on production hosts or shared machines. Even when capped, the workload burns CPU and can affect neighboring processes.

## 19. Optimizing Based on Confirmed Root Cause

### 19.1. If Build Cache Is Not Being Reused

- Order the Dockerfile to copy manifests/lockfiles before source code.
- Keep dependency lockfiles and use reproducible install commands.
- Use `.dockerignore` to shrink the context and exclude irrelevant files.
- Use BuildKit cache mounts for package managers where appropriate.
- Check base image references, build arguments, and cache backends.
- Configure `cache-to`/`cache-from` in CI for ephemeral builders.
- Reserve `--no-cache` for diagnostics or clean-build verification.

### 19.2. If Bind Mounts Are the Bottleneck

- Mount only needed source subdirectories rather than entire drives.
- Keep heavy dependencies inside named volumes or dev images.
- Use volumes for databases and data needing consistent I/O.
- Exclude dependency/build-output directories from file watchers.
- Verify source placement on Docker Desktop/WSL.
- Mount immutable configs read-only.
- Avoid running benchmarks or heavy databases on bind mounts when better storage options exist.

### 19.3. If CPU Throttling Is the Bottleneck

- Verify quota and period in runtime/cgroup settings.
- Correlate throttling deltas with latency and throughput.
- Optimize algorithms, serialization, logging, and busy loops.
- Tune concurrency to avoid excessive runnable threads.
- Increase CPU quota if host capacity allows and metrics justify it.
- Consider scaling replicas for stateless apps if dependencies have spare headroom.
- Re-measure after every single change.

Never increase quota, replicas, and concurrency all at once without measuring. More replicas can easily overload databases or downstream services.

## 20. Misconceptions to Avoid

- **Build cache is not application cache.** Layer caching speeds builds; runtime app caches have separate lifecycles and semantics.
- **`--no-cache` does not fix a bad context.** Files outside the context or excluded by `.dockerignore` still cannot be copied.
- **Pulling a base image does not replace running containers.** Containers must be rebuilt/recreated from the new image.
- **Bind mounts are not always slow.** Overhead depends on filesystem, OS, workload, and platform.
- **Named volumes are not backups.** Volume data still requires backup/restore and lifecycle policies.
- **Mounts can shadow image contents.** Check mount targets if dependencies disappear after mounting.
- **CPU% alone does not show throttling.** Inspect `cpu.stat` and quotas in cgroups.
- **CPU weight is not a hard cap.** Weights govern relative shares under contention.
- **Counters are cumulative.** Compute deltas over time rather than comparing raw totals across containers of different ages.
- **CPU pressure can come from host contention.** Do not blame every stall on container quota.
- **Builders and apps can live in different cgroups.** Measure the specific slow process.
- **One measurement is never enough.** Repeat under identical data, workload, and cache states.

## 21. Checklist for Investigating Slow Builds or Applications

### Build

- [ ] Recorded build command, Dockerfile, context, and builder.
- [ ] Inspected plain progress to pinpoint slow instructions.
- [ ] Identified cache hits vs. cache misses per layer.
- [ ] Verified `COPY` ordering of manifests, lockfiles, and source.
- [ ] Checked context size and `.dockerignore`.
- [ ] Checked package manager caches and cache mounts.
- [ ] Checked base image, build arguments, and cache backends.
- [ ] Kept `--no-cache` tests separate from standard builds.

### Bind Mounts and I/O

- [ ] Listed mount sources, targets, and modes via `docker inspect`.
- [ ] Identified host filesystem and Docker Desktop/WSL environment if used.
- [ ] Measured a representative read/write workload.
- [ ] Compared bind mounts against named volumes under identical conditions.
- [ ] Checked file watchers, polling settings, and watched file counts.
- [ ] Verified mounts do not shadow image dependency directories.
- [ ] Confirmed persistent data sits on proper backed-up volumes.

### CPU

- [ ] Checked CPU limits and `cpuset`.
- [ ] Read `docker stats` and runtime configuration.
- [ ] Located host PID and cgroup path.
- [ ] Read `cpu.max`/`cpu.stat` or equivalent cgroups v1 files.
- [ ] Computed throttling deltas across multiple samples.
- [ ] Read CPU PSI if available.
- [ ] Correlated latency, throughput, queue depth, and host load.
- [ ] Re-measured after adjusting quota or concurrency.

## 22. Conclusion

Slow builds should be analyzed through layer caching, package manager caches, Dockerfile ordering, and build context size. Slow file-heavy applications should be traced through bind-mount I/O paths—especially on Docker Desktop and WSL 2—where named volumes often suit dependencies and high-churn internal data. CPU throttling must be confirmed via cgroup quotas and counters rather than guessed from CPU percentages alone.

Establish a baseline, change one variable at a time, and re-measure on the identical workload. This discipline cleanly separates cache misses, I/O bottlenecks, and CPU quotas while preventing premature cache wipes, over-provisioning, or unsafe mount swaps.
