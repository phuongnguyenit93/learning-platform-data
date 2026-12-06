# Reviewing a Container Configuration for Permissions, Resources, and Operability

A team brings an API into Docker Compose. The app returns HTTP 200, so the configuration gets marked "fine." Yet on closer inspection, the container runs as `root`, sets `privileged: true`, bind-mounts the host Docker socket, publishes ports across every interface, lacks CPU/memory/PID limits, rotates no logs, and defines no healthcheck. If a dependency gets exploited, blast radius can extend far beyond the API process. If the app hits an infinite loop or request flood, it can starve co-located workloads; if the process hangs without answering HTTP while staying alive, `docker ps` keeps reporting `Up` and restart policies do nothing.

Conversely, another team "hardens" containers by slapping `read_only: true`, `cap_drop: [ALL]`, and tiny memory limits across every container without checking write paths, privileged ports, or actual runtime needs. Services refuse to start or crash repeatedly under OOM. **A sound configuration is not the one packing the most security flags; it is the right set of controls matching functional requirements, backed by runtime test evidence and sustainable operations.**

This lesson sits in the **End-to-End Practice** chapter of the Docker module, connecting Docker Engine, images, containers, Dockerfiles/BuildKit, networking, volumes, resource constraints, healthchecks, logging, Compose, security, and deployment incidents. The goal is learning to **evaluate a configuration against risk and runtime reality**, apply controlled fixes, verify empirically, and write reports clear enough for peers to audit.

> **Safety scope:** Dangerous configurations shown for analysis are **strictly for reading and scoring — never deploy them**. The hands-on exercise runs a Python HTTP app **with zero real data**, no Docker socket mount, no elevated privileges, loopback-only publishing, and dedicated lab resource names. Never experiment against a production daemon.

## Learning Objectives

After completing this lesson, you will be able to:

1. Identify **attack surface**, operational goals, trust boundaries, and configuration ownership before making changes.
2. Read Docker Compose YAML and distinguish **declared values**, **resolved configs**, and **actual runtime `HostConfig`/`State`**.
3. Assess permissions: user/UID/GID, `privileged`, Linux capabilities, seccomp/AppArmor/SELinux, `no-new-privileges`, PID/network namespaces, and the Docker socket.
4. Inspect filesystems: `read_only`, `tmpfs`, bind mounts, named volumes, write permissions, and data lifecycles.
5. Audit ports, DNS, bridge networks, service reachability, sensitive data, image provenance, and supply-chain risks.
6. Evaluate CPU, memory/swap, PIDs, ulimits, storage, log rotation, quotas, and exhaustion failure modes.
7. Evaluate healthchecks, startup/readiness, restart policies, PID 1, signal handling, graceful shutdown, logging, and observability.
8. Explain why `Up` differs from `healthy`, why a proper probe goes beyond "pinging a port," and why `unhealthy` **does not automatically** trigger container restarts on standard Docker Engine.
9. Run a hardened Python HTTP container in a sandbox via Dockerfile/Compose and verify it with `docker compose config`, `docker inspect`, `docker stats`, and HTTP/health probes.
10. Build prioritized findings tables specifying evidence, operational impact, fixes, acceptance criteria, and rollback plans.
11. Separate safe dev/test adjustments from production changes demanding backups, change windows, canaries, and recovery readiness.
12. Reason through special cases such as stateful databases, privileged sidecars, GPU workloads, Docker Desktop/WSL, and remote daemons.

## 1. Ask the Right Question: "Under What Conditions Is This Config Safe Enough and Runnable?"

Asking "Is the container running?" covers only a sliver of reality. Any real review must know:

- **Workload:** HTTP API, batch job, database, proxy, build worker, or monitoring agent?
- **Data:** PII, financial data, credentials, critical volumes, or just health probe responses?
- **Traffic:** local dev localhost, private network, public Internet, or service-to-service traffic?
- **Threats:** app bugs, compromised dependencies, host escape risks, DoS, log flooding, secret leaks, unintended exposure?
- **SLOs:** request rate, p95/p99 latency, uptime, RTO/RPO, graceful degradation/failover?
- **Infrastructure:** standalone Linux Engine, Docker Desktop/WSL 2, remote daemon, rootless Engine, or Swarm — are declared fields actually enforced by that backend?
- **Operator permissions:** who edits Compose/Dockerfiles, invokes the Docker API, reads volumes, views logs, and provisions secrets?
- **Sources of truth:** do YAML in Git, CLI invocations, image digests, and running containers actually match?

A container writing persistent volumes has different requirements than a stateless image. An exporter reading host metrics may require specific exemptions, yet **exceptions must be justified and paired with compensating controls** rather than copy-pasted everywhere.

### Three Questions You Must Never Skip

1. **If the application is compromised**, what can an attacker read or modify?
2. **If the process bugs out or exhausts resources**, how severely does it impact the host and sibling services?
3. **If you must redeploy, update config, or recover**, do you have sufficient health evidence, data backups, logs, and a rollback path?

## 2. Three Review Axes and Scoring Methodology

| Axis | Goal | Control families |
| --- | --- | --- |
| **Permissions & security** | Minimize execution rights and blast radius if compromised | UID/GID, capabilities, namespaces, read-only rootfs, mounts, ports, secrets, image trust |
| **Resources & isolation** | Prevent starving co-located workloads; leave safe headroom | CPU, RAM/swap, PIDs, ulimits, disk, log quotas, backend/VM ceilings |
| **Operability** | Detect faults cleanly, handle lifecycles, diagnose, update, and roll back predictably | healthchecks, startup, PID 1, signals, logs, restarts, deploy evidence, volumes/backups |

Controls reinforce each other without replacing one another: `read_only: true` does not replace memory limits; `mem_limit` does not replace healthchecks; healthchecks do not lock down the Docker socket.

### Sample Finding Severity Levels

| Level | Suggested meaning | Example |
| --- | --- | --- |
| **Critical** | Severe compromise/damage risk in this context; fix before rollout | Untrusted API mounts writable `/var/run/docker.sock` on high-privilege host |
| **High** | Major impact on safety or availability; likely release blocker | Public-facing container sets `privileged` needlessly, hard-coded secrets |
| **Medium** | Worth scheduling promptly depending on operations | Unbounded log size on tight host disk, missing memory limit on variable-load app |
| **Low** | Inconsistency or recommended hygiene improvement | Incomplete OCI traceability labels in lab |
| **Conditional / N/A** | Workload-dependent or mitigated by another control | `read_only` cannot apply blindly to DB writing rootfs without mount redesign |

Severity is never a mechanical CVSS score — it weighs exposure, host privilege, data sensitivity, and existing mitigations. **Never rate every checklist deviation "Critical"**; document realistic impact and exploitation prerequisites.

### Closure Criteria

A finding closes only once backed by:

- **Before-fix** evidence of the issue.
- A change with rationale, owner, and expected impact.
- **After-fix** evidence from both resolved config **and** live runtime.
- Functional, health, performance, and rollback verification.
- Documented exceptions / residual risk if full remediation isn't feasible.

## 3. Scope Diagram: YAML Is Not Runtime Reality

```mermaid
flowchart TD
    G["Git: Dockerfile / Compose / CI policy"] --> C["docker compose config: resolved model"]
    C --> D["docker compose up / Engine API"]
    D --> R["Runtime container HostConfig + State"]
    R --> O["Application: health / logs / metrics / data"]
    I["Registry: image tag/digest / base layers"] --> D
    S["Host/VM: cgroups / kernel / storage / network"] --> R
    T["External DB / secrets / identity"] <--> R
    O --> A["Acceptance & rollback evidence"]
```

Three things commonly confused:

- **Declared file:** Compose file sets `mem_limit: 256m`.
- **Resolved config:** `docker compose config` reveals active env interpolation, profiles, and overrides.
- **Actual runtime:** `docker inspect` exposes applied `HostConfig.Memory`, running container image ID, mounts, networks, and live `State`.

Editing YAML without recreating containers leaves the old runtime **still running stale settings**. `docker compose restart` does not automatically update every image, limit, user, or mount field.

## 4. Read-Only Runtime Snapshot Before Modifying Anything

Before touching production, confirm where the CLI points:

```bash
docker context show
docker context ls
docker version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}} cpus={{.NCPU}} mem={{.MemTotal}}'
docker compose version
```

Inside an authorized Compose directory:

```bash
docker compose ls
docker compose config --services
docker compose config --images
docker compose ps --all
```

Against an **exact container ID**:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} image={{.Image}} user={{.Config.User}} state={{.State.Status}}'

docker inspect CONTAINER_ID \
  --format 'privileged={{.HostConfig.Privileged}} rootfs_ro={{.HostConfig.ReadonlyRootfs}}'

docker inspect CONTAINER_ID \
  --format 'caps_add={{json .HostConfig.CapAdd}} caps_drop={{json .HostConfig.CapDrop}} secopts={{json .HostConfig.SecurityOpt}}'

docker inspect CONTAINER_ID \
  --format 'limits mem={{.HostConfig.Memory}} cpus_nano={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}'

docker inspect CONTAINER_ID \
  --format 'ports={{json .NetworkSettings.Ports}} mounts={{json .Mounts}}'

docker inspect CONTAINER_ID \
  --format 'restart={{json .HostConfig.RestartPolicy}} log={{json .HostConfig.LogConfig}}'
```

These commands mainly **read metadata**. Exact fields vary by Engine/version; `CapDrop` showing `null` does not imply all capabilities were dropped. On Docker Desktop or remote Engines, host/cgroup numbers describe the Linux VM or remote daemon host, not the CLI laptop.

### Protecting Sensitive Data in Audit Evidence

Full `docker inspect` or `docker compose config` dumps can expose environment variables, paths, internal topology, or credentials. Extract strictly the needed audit fields and **never paste unredacted full dumps** into public issues.

## 5. Case Study: A Configuration Riddled With Red Flags

Below is **mock YAML strictly for review — never execute it** on any daemon:

```yaml
# READ-ONLY REVIEW SAMPLE; INTENTIONALLY DANGEROUS CONFIG.
services:
  api:
    image: example.invalid/team/api:latest
    user: "0:0"
    privileged: true
    pid: host
    network_mode: host
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - ./:/app:rw
    environment:
      DEBUG: "true"
      APP_PASSWORD: "FAKE_EXAMPLE_NOT_A_SECRET"
    restart: always
    logging:
      driver: json-file
```

Do not assume `example.invalid` exists; this is a conceptual audit artifact. Never wire it into real CI "to see if it starts," because `privileged` plus the Docker socket expose sweeping host control.

### Initial Observations

| Red flag | Category | Risk |
| --- | --- | --- |
| `image: ...:latest` | Supply chain | Mutable tag drifts; weakens artifact audit and rollback |
| `user: "0:0"` | Permissions | Runs app as container UID 0 needlessly |
| `privileged: true` | Permissions | Broadly unlocks capabilities, devices, and LSM bypasses |
| `pid: host` | Namespaces | Exposes host PID namespace to workload, weakening isolation |
| `network_mode: host` | Network | Shares host network stack, losing bridge port isolation |
| Docker socket mount | Host control | Grants daemon API access; commonly host-equivalent power |
| Bind mount `./:/app:rw` | Filesystem | Lets app mutate host source tree relative to Compose path |
| `APP_PASSWORD` in YAML/env | Secrets | Real credentials leak into Git, config, and `inspect` |
| Missing CPU/memory/PID caps | Resources | Unbounded blast radius on leaks or traffic spikes |
| `restart: always` with no healthcheck | Operability | Masks crash loops; hung HTTP while alive goes undetected |
| Uncapped log options | Storage | Unbounded logs can exhaust disk unless daemon rotates globally |
| No lifecycle/backup evidence | Operability | Recovery across image, config, or data shifts unproven |

Never assume slapping random flags fixes everything. First determine **which paths the app writes, which port it binds, which capabilities it genuinely needs, and its measured CPU/memory peaks**.

## 6. Findings Table: From Bad Config to Verifiable Remediation

| ID | Reference severity | Finding | Proposed fix | Acceptance evidence |
| --- | --- | --- | --- | --- |
| F-01 | Critical | Writable Docker socket on public-facing app | Remove mount; introduce narrowly scoped intermediate API if genuinely required | `inspect .Mounts` shows no socket |
| F-02 | High | `privileged: true` | Remove; add strictly justified individual capability/device if needed | `HostConfig.Privileged=false`, smoke tests pass |
| F-03 | High | App runs as root | Switch to non-privileged UID/GID and align write-path ownership | `Config.User`, runtime `id`, write tests |
| F-04 | High/Medium | `pid: host` and host networking | Use default isolated namespaces; publish explicit port/interface | `PidMode`, `NetworkMode`, port mapping |
| F-05 | High | Password embedded in YAML | Move to secret manager/runtime secret; purge from repo history | Absent from Git/config/image; auth tests |
| F-06 | Medium | Source tree mounted RW | Remove in production; mount purposeful data dirs (`:ro` where read-only) | Actual mounts/permissions |
| F-07 | Medium | No memory/CPU/PID budgets | Set limits from peak measurements; test OOM/throttling | `HostConfig` + load test / SLOs |
| F-08 | Medium | Missing healthcheck | Add lightweight bounded probe matching app semantics | `State.Health.Status` and HTTP checks |
| F-09 | Medium | No log rotation cap | Use `local` or rotated `json-file`; ship logs centrally | `LogConfig` and disk growth checks |
| F-10 | Medium | Mutable tag | Pin release digest, verify registry/signature and metadata | Image digest/release manifest |
| F-11 | Conditional | Uncontrolled restart policy | Pick `on-failure`/`unless-stopped` tailored to workload | `RestartCount`, exit codes, runbook |
| F-12 | Conditional | No rollback/data plan | Document image/config/data compatibility and restore workflow | Staging rollback/restore drill |

These severities **assume a production API handling untrusted input**. Disposable single-use sandboxes weigh risks differently, yet handing out the Docker socket or `privileged` needlessly remains indefensible.

## 7. Permissions: `USER`, Compose `user`, and UID/GID

A Dockerfile can set:

```dockerfile
USER 10001:10001
```

Compose can override:

```yaml
services:
  api:
    user: "10001:10001"
```

Runtime inspection:

```bash
docker inspect CONTAINER_ID --format '{{.Config.User}}'
docker exec CONTAINER_ID id
```

**Key nuances:**

- Running non-root shrinks in-container privileges and limits file-modification/exploit paths.
- Container UID 10001 **does not automatically share** host UID 10001 identity/permissions across user-namespace setups.
- Rootless Docker Engine, `userns-remap`, and "running non-root inside the container" are **distinct mechanisms**.
- For bind mounts and volumes, align UID/GID and permissions cleanly on **targeted directories** instead of defaulting to `chmod -R 777`.
- An app wanting port 80 or specific hardware access might need adjusted ports or capabilities — never escalate the entire service to root just for one port.

### When Dropping Root Breaks Startup

Don't blindly remove `USER`. Inspect file ownership, startup scripts, bind ports, cache paths, cert stores, and volume permissions. For instance, bind the web app to port 8080 inside the container and publish host port 80 via port mapping or a controlled reverse proxy.

**Good evidence:** actual UID/GID, explicit list of writable paths, functional smoke test, and zero over-broad volume writes.

## 8. `privileged` and Linux Capabilities: Drop Broad Rights, Grant Only What's Needed

Linux capabilities break root's monolithic powers into fine-grained privileges. Docker grants a default subset; flags like:

```yaml
cap_drop:
  - ALL
cap_add:
  - NET_BIND_SERVICE
```

strip all default capabilities and restore only specific needed ones. Even then, **not every container needs `NET_BIND_SERVICE`**: an API listening on port 8080 needs zero low-port capabilities.

### Capabilities and Flags Requiring Strict Scrutiny

| Mechanism | Typical risk | When justified |
| --- | --- | --- |
| `privileged: true` | Far broader than a single capability; weakens device/LSM/namespace barriers | Rare deeply reviewed infra containers |
| `CAP_SYS_ADMIN` | Very broad host/kernel-sensitive capability | Tightly justified special tooling, never normal apps |
| `CAP_NET_ADMIN` | Alters network interfaces, routes, and firewalls in namespace | Controlled networking utilities |
| `CAP_SYS_PTRACE` | Inspects/debugs sibling processes | Scoped profiler/debugger containers |
| `CAP_DAC_OVERRIDE` | Bypasses certain filesystem DAC permission checks | Never use to paper over wrong file ownership |
| `NET_BIND_SERVICE` | Binds privileged ports (<1024) | Apps bound to low ports (prefer port mapping where viable) |
| `cap_drop: [ALL]` | Blocks unneeded capabilities | Great baseline for standard apps; verify functionally |

Check active config:

```bash
docker inspect CONTAINER_ID \
  --format 'privileged={{.HostConfig.Privileged}} add={{json .HostConfig.CapAdd}} drop={{json .HostConfig.CapDrop}}'
```

**Never assume `cap_drop: [ALL]` prevents every escape**: kernel bugs, host mounts, Docker API exposure, LSM configs, and supply-chain compromises still carry independent risks.

## 9. `no-new-privileges`, seccomp, AppArmor/SELinux, and Namespaces

Compose configuration:

```yaml
security_opt:
  - no-new-privileges:true
```

Where supported by Engine/kernel, `no-new-privileges` prevents processes from elevating privileges via setuid/setgid binaries or file capabilities. It is a defense-in-depth layer — **it never replaces** running non-root, dropping capabilities, or scoping mounts.

### OS-Level Defense Layers

- **seccomp**: filters system calls per profile; Docker ships a strong default platform profile. Never disable it with `seccomp=unconfined` as a quick troubleshooting hack.
- **AppArmor** (selected Linux distros): Mandatory Access Control profiles; not enabled on every host.
- **SELinux** (selected distros): label/type enforcement; bind mounts may require explicit labeling (`:z`/`:Z` or policy labels) matching host policy.
- **Namespaces**: PID, network, mount, IPC, user — giving each container scoped OS views.
- **Rootless Docker / `userns-remap`**: shifts daemon/container UID mappings; never infer host isolation merely from `user: "10001"`.
- **Device mappings**: pass specific device nodes under policy rather than opening all host devices.

### Red-Flag Security Overrides

```yaml
# Always inspect carefully before approving any of these:
security_opt:
  - seccomp=unconfined
pid: host
network_mode: host
ipc: host
privileged: true
```

Each line lowers an isolation boundary or widens access; **never deploy them mechanically**. Special system utilities needing an exemption require documented justification, compensating controls, an owner, and an expiration review.

## 10. The Docker Socket and Host Mounts: An Especially Dangerous Gateway

`/var/run/docker.sock` exposes the Docker Engine API Unix socket on many Linux hosts. Anything allowed to call that daemon API can spin up containers, mount host directories, and manipulate images, volumes, and networks — effectively granting host-root-equivalent power.

```yaml
# ANTI-PATTERN for web applications:
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

**Even mounting the socket `:ro` does not make the Docker API read-only**: clients can still send write/create HTTP requests over a Unix socket. Application containers should **never mount the Docker socket**.

When CI or management tooling genuinely requires Docker API operations:

- Gate requests through an intermediate API enforcing fine-grained authn/authz.
- Isolate it away from public-facing and secret-bearing workloads.
- Run minimal-scope isolated builders/runners.
- Audit all API calls and secure credentials/transport.
- Evaluate rootless daemons, remote builders, or dedicated job platforms.

Arbitrary host bind mounts like `/:/host` or `/etc:/host-etc` similarly widen blast radius; always review **source, target, RW/RO mode, propagation, and ownership**.

## 11. Filesystems: `read_only` vs Volumes, Bind Mounts, and `tmpfs`

Example:

```yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,noexec,size=32m
```

`read_only: true` renders the container's root filesystem read-only, while **not automatically making mounted volumes or bind mounts read-only**. An RW mount at `/data` stays writable whenever permissions and drivers allow.

| Storage type | Purpose | What to audit |
| --- | --- | --- |
| Image layers | Immutable code, binaries, configs | Must hold no secrets or runtime state |
| Writable rootfs layer | Ephemeral spills when `read_only` is unset | Hides logs/caches; lost on recreate |
| Named volume | Data outliving container recreates | Driver, permissions, backups, encryption, quota |
| Bind mount | Explicit host sources/configs/data | Host path, RW/RO, propagation, SELinux, file locks |
| Tmpfs | Ephemeral/sensitive temp files | RAM budget, cap, mount flags, wiped on stop |
| External DB/object store | Decoupled persistent state | Credentials, network, RPO/RTO, consistency |

### When Apps Need Write Paths

- Route `/tmp`, caches, and PID/socket files to bounded `tmpfs` where appropriate.
- Route uploads and database state to backed-up volumes or external storage with least-privilege permissions.
- Mount config/TLS cert files read-only.
- Emit application logs to stdout/stderr or a log shipper instead of piling unbounded files into rootfs.
- `read_only` plus `noexec` tmpfs can break **scripts or tools expecting other write paths or executing from `/tmp`**. Fix write paths intentionally rather than disabling `read_only` immediately.

**Tmpfs consumes RAM**, not "free unlimited disk"; filling tmpfs drives cgroup memory consumption and host pressure.

## 12. Networking and Ports: Publish Strictly to the Intended Audience

Compose mapping:

```yaml
ports:
  - "8080:8080"
```

normally binds host port 8080 across all interfaces per daemon config, potentially exposing the service beyond the host wherever firewalls/routes allow.

For local-only lab access:

```yaml
ports:
  - "127.0.0.1:18085:8080"
```

Meaning:

- Host binds solely IPv4 loopback `127.0.0.1`, keeping LAN/WAN interfaces unexposed.
- 18085 is the host port; 8080 is the container port.
- The container app must still listen on `0.0.0.0:8080` **inside its container** so forwarded host traffic arrives; listening only on container `127.0.0.1` blocks published ports.
- Docker Desktop, Windows firewalls, remote daemons, and local proxies add topology caveats; never rely on a loopback mapping alone as a production perimeter if software forwards traffic externally.

### Never Confuse `EXPOSE` With `ports`

`EXPOSE 8080` in a Dockerfile merely documents the intended container port; it **publishes nothing** to the host. Compose `expose` likewise stays internal to networks and differs from `ports`.

### Auditing Internal Communication

- Services sharing a Compose bridge network resolve each other via **service name and container port** — no need to publish DB/cache ports to the host.
- Never apply `network_mode: host` simply to cover up calling `localhost` across containers.
- Review outbound egress when workloads handle sensitive data or fetch dependencies.
- Docker bridge networks do not replace application authentication/ACLs; design real network segmentation.

## 13. Image Provenance, Secrets, and CI/CD Belong in Scope

A hardened Compose file pulling an unvetted image or one baked with tokens in build layers is still insecure.

### Image Checks

- Which registry/trust domain supplies the image? Does it have an owner, SBOM, and CVE scan?
- Does production pin **fully qualified digest references** to stop tag drift?
- Does the Dockerfile use BuildKit `RUN --mount=type=secret` rather than `ARG TOKEN` / `ENV PASSWORD`?
- Does the image default to non-root and pass tests against its exact target platform and digest?
- Does `.dockerignore` strip credentials and stray source artifacts from build contexts?
- Did CI verify signatures/provenance under policy and log a release/rollback manifest?

### Separate Build-Time and Runtime Secrets

```text
Build-time token -> CI secret store -> BuildKit secret mount -> dependency fetch
                          |                   |
                   never echoed/logged    never baked in layers

Runtime credential -> secret manager / Swarm secret / protected mount
                          |
                   app reads at runtime; rotated/audited separately
```

Compose `environment` values appear in `docker inspect .Config.Env`; `env_file` merely loads values and **does not turn env vars into a secure secret store**. Use proper secret mounts/managers, restrict file/volume ACLs, and keep credentials out of source repos.

### Lab vs Production Base Tags

Our upcoming lab uses `python:3.12-alpine` for accessibility; production must pin verified digests, track platform variants, and enforce scanning/patching policies. Never fabricate placeholder 64-hex digests in runnable lab Compose files.

## 14. CPU: Quotas, Shares/Weight, and Real Demand

Apps humming along at idle can saturate CPU under concurrency. Yet setting `cpus: 0.1` merely "to save money" or bumping `cpus` arbitrarily to cure database-induced timeouts solves nothing.

| Mechanism | Purpose | Note |
| --- | --- | --- |
| `cpus: 0.50` / `--cpus=0.5` | Caps average CPU time near 0.5 logical CPUs | Can trigger CFS throttling, spiking p95/p99 |
| `cpu_shares` / weight | Relative weight during CPU contention | Not a hard cap when host is idle |
| `cpuset` | Pins execution to specific CPU IDs | Controls scheduling affinity, not quota size |
| Scheduler CPU reservations (Swarm) | Placement budget hint | Not an exclusive hardware or latency guarantee |
| VM vCPU budget | Total CPUs visible to Docker Desktop / remote VM | Containers cannot exceed the host/VM ceiling |

### Initial Inspection

```bash
docker stats --no-stream CONTAINER_ID
docker inspect CONTAINER_ID \
  --format 'nano_cpus={{.HostConfig.NanoCpus}} quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}}'
```

On Linux cgroup v2 when authorized:

```bash
docker exec CONTAINER_ID cat /sys/fs/cgroup/cpu.max
docker exec CONTAINER_ID cat /sys/fs/cgroup/cpu.stat
```

`cpu.stat` tracks cumulative `nr_throttled` and `throttled_usec`; **take deltas over a matching load window** instead of treating lifetime totals as instantaneous rates.

### CPU Review Questions

- Did you measure baseline p95/p99, throughput, and CPU before picking limits?
- Is the app single-threaded or multi-threaded? Does it run JIT/GC/background workers?
- Is there reasonable burst headroom without starving siblings?
- Does `docker info .NCPU` reflect a constrained VM rather than laptop hardware?
- Were limits verified via both `inspect` and representative load testing?
- If throttling degrades p99, is there a plan to resize limits or bound concurrency?

**Never use CPU% alone to claim spare capacity.** A container averaging 50% host-equivalent CPU can already be heavily throttled against a 0.5-CPU quota.

## 15. Memory: Hard Limits, Working Set, GC, and OOM

Docker `mem_limit` / `--memory` constrains container RAM via Linux cgroup/backend mechanics; exact behavior depends on kernel, cgroup version, and swap settings.

Example:

```yaml
services:
  api:
    mem_limit: 256m
```

### What to Audit

- **Peak memory** under real traffic, not idle RSS.
- Runtime heap/GC, native memory, thread stacks, and caches.
- Potential memory leaks or unbounded in-memory queues.
- Memory reservations/limits aligned to avoid host overcommit.
- Swap budget (`memswap`), disk pressure, and tail latency effects if swap is active.
- Docker Desktop/WSL VM RAM ceiling, page cache, and co-located containers.
- `OOMKilled`, restart counts, and error rates once traffic hits ceilings.

Read-only checks:

```bash
docker inspect CONTAINER_ID \
  --format 'mem={{.HostConfig.Memory}} memswap={{.HostConfig.MemorySwap}} oom={{.State.OOMKilled}}'

docker stats --no-stream CONTAINER_ID
```

With cgroup v2 access:

```bash
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.current
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.max
docker exec CONTAINER_ID cat /sys/fs/cgroup/memory.events
```

`OOMKilled=false` never guarantees absence of memory pressure: GC thrashing, reclaim, and swap stall apps long before OOM hits. Conversely, overly tight caps trap healthy apps in crash loops.

### Selecting Sound Limits

Base memory caps on **observed working set plus burst headroom** from representative load tests while safeguarding the host — never pick numbers simply because "256 MiB feels safe." Our small Python lab uses 256 MiB appropriately, yet copying that blindly onto Java microservices or databases invites trouble.

## 16. PIDs, Process/Thread Counts, and `ulimits`

An app can break before hitting 100% CPU or OOM if it spawns runaway processes/threads or exhausts file descriptors.

### PIDs Limit

```yaml
services:
  api:
    pids_limit: 64
```

Linux `pids` cgroups normally count **kernel tasks** (including threads), not merely top-level processes. A Java service spawning dozens of worker threads easily needs far more than 64.

Inspection:

```bash
docker inspect CONTAINER_ID \
  --format 'pids_limit={{.HostConfig.PidsLimit}}'
docker stats --no-stream CONTAINER_ID
```

Too low a cap blocks thread/worker creation; test under concurrency and inspect error logs.

### File Descriptors and `ulimits`

```yaml
services:
  api:
    ulimits:
      nofile:
        soft: 1024
        hard: 2048
```

`nofile` caps open file descriptors per process, including sockets. Size it to expected concurrent connections and open files — while noting **raising limits indefinitely never fixes descriptor leaks**.

### Why Pair PIDs Limits With Memory Limits?

Thousands of threads inflate thread-stack RAM and context-switching overhead. PIDs limits stop runaway task explosions while memory limits cap total RAM footprint — tackling two distinct failure modes.

## 17. Disk, Writable Layers, Volumes, I/O, and Unenforced Quotas

CPU and memory limits leave most disk usage uncapped. Containers consume disk via:

- `stdout`/`stderr` captured by the logging driver.
- Caches/temp files written into writable rootfs layers.
- Persistent data inside named volumes.
- Host paths via bind mounts.
- Volume plugins / network storage.
- Local image stores and BuildKit build caches.

```bash
docker system df -v
docker ps --size
docker volume ls
```

Note each command's scope: `docker ps --size` reports writable layer size, **excluding named volumes**; `docker system df` doesn't cover arbitrary host bind paths. On Linux hosts, check `df -h` / `df -i` on the actual daemon host/VM rather than guessing from a remote laptop.

### Disk Exhaustion Scenarios

- `ENOSPC` from full blocks or **exhausted inodes**.
- Massive `docker logs` from missing log rotation.
- Unbounded growth inside local database volumes.
- Accumulated build caches and uncleaned images.
- Apps silently writing generated files into rootfs writable layers.
- Host bind mounts residing on a different filesystem from Docker's root dir.

### Disk Review Checklist

- Are container logs rotated with size/file caps or shipped off-host?
- Do data volumes have backups, encryption, and capacity alerts?
- Should rootfs writes move into bounded tmpfs or purposeful volumes?
- Can the storage backend sustain peak IOPS and `fsync` latency?
- Is monitoring tracking **both disk space and inodes** on the Engine host/VM?
- Do cleanup/retention jobs identify owners cleanly instead of blindly running `docker system prune -a`?

**Never assume `--storage-opt size` works across every storage driver/platform**; verify filesystem quota compatibility on your exact backend.

## 18. Logging: Observable Without Filling the Host Disk

Silent workloads make incidents opaque; chatty workloads without rotation fill disks and knock down monitoring itself.

Logging drivers differ in storage, rotation, and retrieval. On local Engines, the `local` driver includes built-in rotation, and `json-file` supports size/file bounds too.

Example:

```yaml
services:
  api:
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

**Verify:**

```bash
docker inspect CONTAINER_ID \
  --format '{{json .HostConfig.LogConfig}}'

docker logs --tail 50 --timestamps CONTAINER_ID
```

`docker logs` works seamlessly with `local`/`json-file`, yet external log drivers/collectors vary. **Application log files** written inside `/app/logs` or a named volume **are never rotated by Docker's container log driver**.

### Logging Checklist

- Do structured logs include timestamps, severity, and request/trace IDs?
- Are logs free of secrets and PII (with redaction enforced)?
- Are `max-size`/`max-file` rotation caps active on recreated containers?
- Are logs shipped centrally with incident alerting?
- Does disk/quota monitoring cover the actual log backend?
- Are sensitive request bodies/tokens kept out of logs?
- Can engineers still read logs after a crash or container recreation?

**Never clear disk space by deleting a production data volume.**

## 19. Healthchecks: `Up` Is Not `healthy`

A process can stay alive while HTTP hangs completely. Periodic healthchecks reflect **defined health criteria**.

Example:

```yaml
healthcheck:
  test:
    - CMD
    - python
    - -B
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2).close()"
  interval: 10s
  timeout: 3s
  retries: 3
  start_period: 5s
```

Docker runs the probe **inside the container**. Using the Python standard library avoids assuming `curl`/`wget` exist inside minimal Alpine images.

### Inspect Health State

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}'
```

Configured probes report `starting`, `healthy`, or `unhealthy`; containers without probes omit `State.Health`.

### Healthcheck Is Not Complete Readiness

- **Liveness:** Is the process alive/recoverable?
- **Readiness:** Can the instance serve traffic given critical dependencies?
- **Startup:** Has warm-up, migration, or initialization completed?

Docker Engine offers a single healthcheck slot rather than three distinct probe APIs like some orchestrators. Balance depth carefully: probing deep DB queries can flip an entire fleet `unhealthy` during brief DB slowness, while merely checking PID existence misses application deadlocks.

### Keep Probes Lightweight

- Keep probe HTTP timeout comfortably shorter than check interval.
- Never scan entire tables or perform business writes in `/healthz`.
- Keep secrets/tokens out of probe arguments, logs, and outputs.
- Suppress verbose probe stdout/stderr and avoid side effects.
- Configure `start_period` for cold starts without making it infinite to hide faults.

**Important:** Standalone Docker Engine/Compose **does not restart containers automatically simply because health turns `unhealthy`**. Restart policies watch process exits; automatic replacement of unhealthy tasks belongs to explicit orchestrator health policies or external automation.

## 20. Restart Policies Act on Process Exits, Not Root Causes

Compose setting:

```yaml
services:
  api:
    restart: unless-stopped
```

Docker Engine supports `no`, `on-failure[:max-retries]`, `always`, and `unless-stopped`, each following specific rules around daemon restarts and manual stops.

### Tailoring Policy by Workload

| Workload | Policy to consider | Risk if misconfigured |
| --- | --- | --- |
| Long-running API | `unless-stopped` or orchestrator policy | Crash loops mask outages without alerts |
| One-shot migration/job | Do not restart blindly; let job runner check exit code | Retries can re-run unsafe migrations |
| Idempotent queue worker | Supervised restart with backoff & poison-message handling | Retrying bad messages triggers side effects |
| Database | Align with replication, storage, and recovery runbook | Restarts cannot cure state corruption |
| Local dev app | `no` / `unless-stopped` matching workflow | Restarts unexpectedly after manual stops |

`restart: on-failure:3` helps catch transient startup blips, yet stopping after 3 failures may violate HA expectations for core services. No single policy fits every workload.

Inspection:

```bash
docker inspect CONTAINER_ID \
  --format 'restart={{json .HostConfig.RestartPolicy}} count={{.RestartCount}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
```

### Never Rely on Restarts to "Self-Heal" Everything

When a process stays running while HTTP hangs, `restart: always` sees no exit to trigger on. Pair health probes with metrics, alerts, and runbooks governing restart vs rollback without destroying diagnostic evidence.

## 21. PID 1, Signal Handling, and `stop_grace_period`

When stopping a container, Docker delivers the stop signal (usually `SIGTERM`) to PID 1 and waits a grace period before `SIGKILL`. If PID 1 drops or ignores signals, in-flight requests get severed and buffers fail to flush.

Example:

```yaml
services:
  api:
    init: true
    stop_grace_period: 20s
```

`init: true` injects a lightweight init PID 1 that **forwards signals and reaps zombie processes**. Yet it **does not implement `SIGTERM` handling inside your application** — the app must still close listeners, finish or cleanly abort in-flight work, flush state, and exit.

### Shell Form vs Exec Form

```dockerfile
# Exec form: Python runs directly as target process (when init is unused).
CMD ["python", "-B", "/app/app.py"]

# Shell form: launches via /bin/sh -c, risking swallowed signals.
CMD python -B /app/app.py
```

Shell wrappers often sit at PID 1 without forwarding `SIGTERM` unless `exec` is used explicitly. Prefer exec form or an entrypoint script ending with `exec "$@"`.

### Maintenance / Recreate Checks

- Does readiness fail early so load balancers drain traffic away?
- Does `stop_grace_period` exceed request timeouts/transaction flushes without stalling rollouts endlessly?
- Does PID 1 forward `SIGTERM` and reap `SIGCHLD`?
- Were restarts/recreates verified in staging **without wiping volumes**?
- Do logs/events capture signals, exit codes, OOMs, and health transitions?

Our upcoming Python lab is a simple HTTP demo; it **cannot replace** testing graceful shutdown against production DBs and queues.

## 22. Startup Dependencies and Service Discovery

Many Compose stacks pair apps with databases or caches. `depends_on` expresses startup relationships; short form alone never guarantees dependency **readiness**.

Conceptual example:

```yaml
services:
  api:
    depends_on:
      db:
        condition: service_healthy
  db:
    image: postgres:17
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser"]
      interval: 5s
      timeout: 3s
      retries: 5
```

This **is not a deployable stack**: the database lacks volumes, credentials, backups, network security, and migrations. Where supported, `depends_on.condition: service_healthy` gates startup on dependency health, **yet does not replace** app-side reconnects, backoff, circuit breakers, or HA recovery if the DB drops later.

Never expose `5432` to the Internet so containers in Compose can connect; use **service names and container ports** over shared private networks.

## 23. Special Risks for Volumes, Backups, and Data Permissions

Reviewing a database container takes far more than `user: 10001`, `mem_limit`, and `healthcheck`:

- Does the named volume reside on the intended Docker daemon/host?
- Do UID/GID and filesystem permissions match the DB process?
- Are backups transaction-consistent, encrypted, and restore-tested?
- How does the `local` volume driver migrate or back up across nodes?
- Is database state accidentally landing in the container's writable layer?
- When enabling `read_only`, are genuine DB write paths backed by explicit RW mounts?
- Could log, WAL, or archive growth exhaust disk or inodes?
- Are forward/backward schema migrations aligned with RPO/RTO?
- Can older application images read post-migration data on rollback?

`docker volume inspect` reveals drivers and mountpoints — **it proves neither backup existence nor data integrity**.

### Pitfall of Auditing Filesystem Flags Blindly

A container can keep its rootfs `read_only` while mounting `/var/lib/app` read-write. That **is completely appropriate** for stateful persistence when permissions, backups, and quotas are in place. Blindly demanding "every mount must be read-only" breaks databases; categorize paths into **read-only config/code, ephemeral temp, and persistent state**.

## 24. Local Compose, Swarm, and Docker Desktop Enforce Fields Differently

- `docker compose up` manages services on one Engine endpoint, not a multi-node Swarm cluster.
- `deploy.resources` fields follow scheduler/Compose-version rules; on local Compose, verify actual Engine enforcement via `docker inspect`.
- `docker stack deploy` follows Swarm service semantics; not every local Compose field behaves identically.
- Docker Desktop/WSL runs Linux containers inside a backend VM whose CPU/RAM ceiling can sit well below physical laptop specs.
- Rootless Engines, user namespaces, and LSM enforcement vary across platforms; YAML alone proves none of them.
- Remote CLI contexts report remote daemon stats under `docker info`, not your local laptop.

### Portable Review Method

1. Record Compose, Engine, OS, and backend versions.
2. Inspect the resolved Compose model.
3. Inspect runtime `HostConfig`/`State` plus host/kernel/cgroup metrics.
4. Execute functional, load, and health checks on the actual target platform.
5. Flag any fields **ignored or unsupported by the runtime** as `N/A` or `FAIL` rather than marking PASS from YAML.

## 25. Lab Design: Audit Config First, Verify Runtime Second

We deploy a minimal Python HTTP server to verify user/capabilities, read-only rootfs, tmpfs, CPU/RAM/PID limits, loopback ports, healthchecks, logging rotation, and signal handling — **without real apps or credentials**.

```mermaid
flowchart LR
    C["Host curl / browser"] -->|"127.0.0.1:18085"| P["Docker loopback port"]
    P --> S["Python HTTP 8080"]
    H["Docker healthcheck"] -->|"/healthz"| S
    M["docker inspect/stats/logs"] --> S
    T["/tmp bounded tmpfs"] --- S
    R["read-only rootfs"] --- S
    E["Docker Engine/VM cgroups"] --- S
```

### Prerequisites and Scope

- Run strictly on an **authorized sandbox Docker Engine**; never test on production daemons.
- Linux containers, Docker Compose V2, CLI access, and ability to pull `python:3.12-alpine` if uncached.
- 256 MiB memory headroom, small image disk space, and free loopback port `18085` (or pick another consistently).
- Ensure no existing Compose project `e2e-audit-015`, image `local/e2e-audit-015:reviewed`, or resources labeled `training.scope=e2e-audit-015` belong to others; rename if colliding instead of overwriting.
- Create files inside a **fresh directory** free of production code/data.
- Commands assume Linux/macOS/WSL Bash; adapt variable assignment and quoting on PowerShell.
- Never publish on `0.0.0.0`, mount the Docker socket, or use `--privileged` / host networking.

If your context targets a **remote daemon**, `127.0.0.1` binds the **remote daemon's loopback**, potentially unreachable from your laptop. Use a local sandbox for HTTP checks or test directly from the remote host rather than exposing `0.0.0.0` as a shortcut.

## 26. Lab Preflight: Confirm Exact Daemon and Zero Collisions

```bash
docker context show
docker version
docker compose version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}} cpus={{.NCPU}} mem={{.MemTotal}}'

docker compose ls
docker ps -a --filter 'label=training.scope=e2e-audit-015'
docker image inspect local/e2e-audit-015:reviewed
```

`No such image` from `docker image inspect` is expected before building. If the tag already exists, **do not overwrite it**; choose a new namespace.

Inside a clean sandbox directory:

```bash
mkdir e2e-container-audit-015
cd e2e-container-audit-015
pwd
```

If `mkdir` says the folder already exists, pick a fresh name instead of wiping it. Create `app.py`, `Dockerfile`, and `compose.yaml`.

## 27. `app.py`: A Small Endpoint to Verify Health and Signals

Create `app.py` inside the lab directory:

```python
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status, body = 200, b"healthy\n"
        elif self.path == "/":
            status, body = 200, b"docker-review-lab-ok\n"
        else:
            status, body = 404, b"not-found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        # Avoid logging URLs, queries, or potentially sensitive headers.
        print("http_request_finished", flush=True)


server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)


def shutdown_handler(signum, frame):
    # shutdown() must be invoked from a DIFFERENT thread than serve_forever().
    print("shutdown_requested", flush=True)
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGTERM, shutdown_handler)

try:
    print("serving_on_8080", flush=True)
    server.serve_forever(poll_interval=0.2)
finally:
    server.server_close()
    print("server_stopped", flush=True)
```

Explanation:

- HTTP server binds `0.0.0.0:8080` **inside the container** so host port forwarding reaches it.
- `/healthz` returns 200 when the HTTP server actively serves requests.
- `/` returns a fixed smoke-test body.
- `log_message` avoids emitting raw HTTP URLs or queries into logs.
- `SIGTERM` triggers an orderly shutdown on a separate thread so `HTTPServer.shutdown()` avoids deadlocking.
- Zero databases, user storage, or outbound connections needed.
- Strictly a **demo**, not a replacement for production servers with TLS, auth, backpressure, and full request draining.

## 28. `Dockerfile`: Non-Root Execution

Create `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

LABEL training.scope="e2e-audit-015"
LABEL org.opencontainers.image.description="Docker configuration audit lab"

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080

CMD ["python", "-B", "/app/app.py"]
```

Design choices:

- Uses only Python standard library — zero `pip install` steps or build tokens.
- `USER 10001:10001` and `COPY --chown` keep runtime non-root.
- `-B` / `PYTHONDONTWRITEBYTECODE` disables `.pyc` writes.
- Exec-form `CMD` avoids intermediate shell signal swallowing.
- `EXPOSE` documents metadata without publishing host ports.
- No writable host mounts or unneeded OS admin tools.

**Production vs lab:** `python:3.12-alpine` is mutable; production requires pinning verified digests alongside SBOMs and CVE scans. Never fabricate 64-hex placeholder digests into lab files.

## 29. `compose.yaml`: Target Reviewed Configuration

Create `compose.yaml`:

```yaml
name: e2e-audit-015

services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: local/e2e-audit-015:reviewed

    labels:
      training.scope: "e2e-audit-015"

    ports:
      - "127.0.0.1:18085:8080"

    user: "10001:10001"
    privileged: false
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true

    tmpfs:
      - /tmp:rw,nosuid,noexec,size=32m

    init: true
    cpus: 0.50
    mem_limit: 256m
    pids_limit: 64
    ulimits:
      nofile:
        soft: 1024
        hard: 2048

    restart: unless-stopped
    stop_grace_period: 15s

    healthcheck:
      test:
        - CMD
        - python
        - -B
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2).close()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s

    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
```

### What Does Each Control Achieve?

| Control | Purpose | Trade-off / condition |
| --- | --- | --- |
| `user: 10001:10001` | Runs app non-root | Write paths must match ownership |
| `privileged: false`, `cap_drop: ALL` | Drops kernel capabilities | Specific workloads may justify narrow exceptions |
| `no-new-privileges` | Blocks exec privilege escalation | Does not replace seccomp/LSM/identity |
| `read_only` | Blocks writes to rootfs | App must write strictly into tmpfs/volumes |
| `tmpfs /tmp` | Bounded RAM-backed scratch space | Uses RAM and wipes on stop |
| `cpus: 0.50` | Caps CPU consumption | May throttle latency under burst load |
| `mem_limit: 256m` | Protects host RAM | Triggers OOM if app footprint exceeds cap |
| `pids_limit: 64` | Stops thread/process floods | Too small for heavy multi-threaded runtimes |
| `ulimits.nofile` | Bounds open FDs/sockets | Breaks high concurrency if sized too low |
| `init` and `stop_grace_period` | Forwards signals, reaps zombies, grants stop time | App still needs `SIGTERM` handler |
| `healthcheck` | Timeout-bounded HTTP endpoint check | Standalone Engine won't auto-restart `unhealthy` |
| `logging.local` | Caps/rotates container stdout/stderr | Does not manage app file logs inside volumes |
| Host loopback port | Avoids exposing across all interfaces | Suitable for lab/dev or local reverse proxy |
| `restart: unless-stopped` | Restarts on crashes per policy | Crash loops still need alerting and investigation |

**Never treat this file as a universal template for every app.** Values like `cpus: 0.50` and `256m` are demo baselines; `read_only`, `noexec`, PIDs, and FD caps must always be tested against real workloads. Production also adds HTTPS/auth, secret managers, backups, pinned digests, deployment observability, and policies.

## 30. Validate Syntax, Compose Model, and Scope Before Building

Once `app.py`, `Dockerfile`, and `compose.yaml` exist inside the lab folder:

```bash
docker compose -f compose.yaml -p e2e-audit-015 config --quiet
docker compose -f compose.yaml -p e2e-audit-015 config --services
docker compose -f compose.yaml -p e2e-audit-015 config --images
```

`config --quiet` confirms Compose parses the YAML model, yet **proves neither Engine enforcement nor app startup**. `config --images` reveals resolved image references.

### Pre-Build Safety Checks

- Docker context targets your intended local sandbox.
- `local/e2e-audit-015:reviewed` and project `e2e-audit-015` belong to nobody else.
- Port 18085 is unused on the host (`docker ps` shows only Docker ports, missing native host listeners).
- Build pulls only the base image and leaks no real secrets.
- Lab directory holds only authorized demo files.
- Remember `docker compose config` can print interpolated env values; never publish raw production output unchecked.

**On config errors:** fix YAML syntax or version mismatches from the exact error message — never toggle `privileged` or host networking to appease a parser.

## 31. Build and Launch in Sandbox

```bash
docker compose -f compose.yaml -p e2e-audit-015 build web
docker compose -f compose.yaml -p e2e-audit-015 up -d web
docker compose -f compose.yaml -p e2e-audit-015 ps --all
```

These commands **create images, containers, and networks** on the selected daemon — they are write actions, not read-only checks. Never run against production.

### Observe Startup and Health

```bash
docker compose -f compose.yaml -p e2e-audit-015 ps --all

docker compose -f compose.yaml -p e2e-audit-015 logs \
  --timestamps --tail 50 web
```

Health typically shows `starting` briefly before shifting to `healthy`. Don't treat initial `starting` right after `up` as an error. If it flips `unhealthy`, inspect logs, resolved config, and `.State.Health.Log`.

### When Startup Fails

| Symptom | First check | Avoid |
| --- | --- | --- |
| Port already allocated | Host process holding 18085, Compose port binding | Opening all host interfaces blindly |
| Image pull failure | Registry, DNS, proxy, CA certs, context | Disabling TLS verification |
| `Permission denied` reading code | `COPY` ownership, UID/GID, file mode | Switching straight to `root`/`privileged` |
| `Read-only file system` | Which path the app writes; configure tmpfs/volume | Disabling `read_only` without checking |
| `unhealthy` | Probe URL/timeout, app listening, Python logs | Deleting healthcheck to tidy status |
| `OOMKilled`/restarting | Working set vs host RAM vs `mem_limit` | Raising memory infinitely on shared hosts |
| Thread/PID creation failure | `pids_limit`, `ulimits`, worker threads | Stripping all production limits |
| Port unreachable on launch | App bind address and host-port mapping | Blindly switching to `network_mode: host` |

## 32. Test HTTP From the Exact Host Path

On a local sandbox daemon with port 18085 free:

```bash
curl -fsS http://127.0.0.1:18085/
curl -fsS http://127.0.0.1:18085/healthz
```

Expected:

```text
docker-review-lab-ok
healthy
```

On Windows PowerShell when not using Bash:

```powershell
(Invoke-WebRequest -Uri http://127.0.0.1:18085/healthz -UseBasicParsing).Content
```

`curl` in Windows PowerShell may alias to `Invoke-WebRequest`; use syntax matching your shell.

If HTTP fails:

1. Check `docker compose ps --all` for exit code, status, and health.
2. Read `docker compose logs --tail 50 web` for `serving_on_8080`.
3. Check `docker compose port web 8080` under the right project.
4. Confirm the app binds `0.0.0.0:8080` inside the container.
5. Check host firewall, Docker Desktop forwarding, or remote contexts.
6. Do not blindly change `ports` to `0.0.0.0` before locating the root cause.

## 33. Runtime Review: Verify `HostConfig` Instead of Trusting YAML

In Bash:

```bash
CID="$(docker compose -f compose.yaml -p e2e-audit-015 ps -q web)"
test -n "$CID"
```

Then against the **exact container ID**:

```bash
docker inspect "$CID" \
  --format 'user={{.Config.User}} privileged={{.HostConfig.Privileged}} ro={{.HostConfig.ReadonlyRootfs}}'

docker inspect "$CID" \
  --format 'caps_add={{json .HostConfig.CapAdd}} caps_drop={{json .HostConfig.CapDrop}}'

docker inspect "$CID" \
  --format 'security_opt={{json .HostConfig.SecurityOpt}} init={{.HostConfig.Init}}'

docker inspect "$CID" \
  --format 'mem_bytes={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}} pids_limit={{.HostConfig.PidsLimit}}'

docker inspect "$CID" \
  --format 'restart={{json .HostConfig.RestartPolicy}} logs={{json .HostConfig.LogConfig}}'

docker inspect "$CID" \
  --format 'ports={{json .NetworkSettings.Ports}} mounts={{json .Mounts}} tmpfs={{json .HostConfig.Tmpfs}}'

docker inspect "$CID" \
  --format '{{if .State.Health}}health={{.State.Health.Status}}{{else}}health=not-configured{{end}}'
```

### Expected Outcomes Where Engine Supports Controls

- `user=10001:10001`, `privileged=false`, `ro=true`.
- `caps_drop` includes `ALL`; `security_opt` includes `no-new-privileges`, without `seccomp=unconfined`.
- `mem_bytes` equals `268435456` bytes (256 MiB), `pids_limit=64`.
- `nano_cpus` or CPU quota/period reflects ~0.5 logical CPUs depending on backend.
- `logs` shows driver `local` with rotation options.
- `ports` shows host IP `127.0.0.1`, never `0.0.0.0`.
- `tmpfs` mounts `/tmp` with matching options.
- `health` settles on `healthy`.
- `init` is true if supported by backend.

**Never mark PASS just because YAML declares a field while runtime ignored it.** Exact field names or `null` representations vary across Engines. If a platform does not enforce a control, mark `N/A` or `FAIL` per requirements with supporting evidence.

### Daemon Security Info

```bash
docker info --format '{{json .SecurityOptions}}'
```

This reveals Engine/host security capabilities, yet **never proves** seccomp/AppArmor/SELinux profiles match every workload — evaluate container configs alongside host policy.

## 34. Runtime Review: UID, Write Boundaries, and Capabilities

Run inside your verified lab container:

```bash
docker exec "$CID" id

docker exec "$CID" sh -c 'grep "^CapEff:" /proc/1/status'
```

Non-root containers dropping capabilities should hold zero unneeded effective capabilities, though exact `CapEff` values depend on kernel, `init` PID 1, and namespaces. **`HostConfig.CapDrop` proves config intent; inspecting kernel process status verifies enforcement.**

### Verify Rootfs Is Non-Writable

```bash
docker exec "$CID" sh -c '
  if touch /app/audit-should-not-write 2>/dev/null; then
    rm -f /app/audit-should-not-write
    echo FAIL_APP_DIRECTORY_WRITABLE
    exit 1
  else
    echo PASS_APP_DIRECTORY_WRITE_BLOCKED
  fi
'
```

Expect `PASS_APP_DIRECTORY_WRITE_BLOCKED`. Because the app runs non-root, write rejection could stem from **file ownership or read-only rootfs**; confirm `read_only` specifically via `docker inspect .HostConfig.ReadonlyRootfs=true` rather than trusting `touch` alone.

### Verify Bounded `tmpfs` Remains Writable

```bash
docker exec "$CID" sh -c '
  printf "probe" > /tmp/e2e-audit-015-probe
  test "$(cat /tmp/e2e-audit-015-probe)" = "probe"
  rm -f /tmp/e2e-audit-015-probe
  echo PASS_TMPFS_WRITABLE
'
```

This creates and removes a test file **solely inside the lab container's `/tmp` tmpfs**. If it fails, inspect mount options, mode, UID, and user settings — never escalate to root or `chmod` host dirs.

### Never Attack the Kernel to Test Isolation

Do not run `mount`, `modprobe`, raw socket scans, or syscall fuzzers on real hosts trying to probe caps/seccomp. Inspect metadata, runtime identity, functional behavior, and host security profiles instead.

## 35. Resource Review: Verify Limits Without Stressing the Host

```bash
docker stats --no-stream "$CID"

docker inspect "$CID" \
  --format 'mem={{.HostConfig.Memory}} pids={{.HostConfig.PidsLimit}} cpus={{.HostConfig.NanoCpus}}'
```

`CPU %`, `MEM USAGE`, and `PIDS` in `docker stats` measure **current usage**, not peak enforcement under pressure.

### What You Can Safely Confirm Here

- CPU quota, memory, and PIDs limits exist and match declared values.
- Idle CPU%/RAM remain small and app health stays `healthy`.
- Zero `OOMKilled`, unexpected restarts, or health failures occur during checks.
- Basic HTTP requests succeed under limits.
- Logs and metrics are accessible to operators.

### What This Lab **Cannot** Conclude

- That 256 MiB suffices for a production Java app.
- That p95/p99 stays healthy under 1,000 RPS on 0.5 CPUs.
- That `pids_limit: 64` fits arbitrary thread/worker counts.
- That host disk or VM RAM avoids bottlenecks under multi-service load.
- That swap, I/O schedulers, or cgroup PSI behave identically across platforms.

For load acceptance, test in **staging** using rate-bounded tools and full telemetry — never launch fork bombs, OOM floods, disk-fillers, or CPU burn tests on shared hosts.

## 36. Operational Lifecycle: Stop Signals, Logs, and Health History

Inside the sandbox, inspect logs:

```bash
docker compose -f compose.yaml -p e2e-audit-015 logs \
  --timestamps --tail 60 web

docker inspect "$CID" \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{else}}no-probe-history{{end}}'
```

Health logs capture recent probe stdout/stderr; in production, avoid dumping raw output if misbehaving probes print secrets.

### Optional Sandbox Stop/Start Test

Run only on your disposable lab container holding **no important data**:

```bash
docker compose -f compose.yaml -p e2e-audit-015 stop web

docker compose -f compose.yaml -p e2e-audit-015 logs \
  --timestamps --tail 40 web

docker compose -f compose.yaml -p e2e-audit-015 up -d web
docker compose -f compose.yaml -p e2e-audit-015 ps --all
```

When signal handling works, logs show `shutdown_requested` and `server_stopped`. `stop_grace_period` allows clean exit before force-kill, though this tiny lab doesn't prove production DB/HTTP request draining.

**Never run stop/up drills on production single-replica services solely to test healthchecks**, as doing so causes downtime.

### Inspect Restarts and OOM

```bash
CID="$(docker compose -f compose.yaml -p e2e-audit-015 ps -q web)"
docker inspect "$CID" \
  --format 'restarts={{.RestartCount}} state={{.State.Status}} oom={{.State.OOMKilled}}'
```

Unexpected restart spikes demand log, exit-code, and resource investigation — never assume `restart: unless-stopped` cured the root cause.

## 37. Cleanup: Remove Strictly Lab-Created Resources

Before deleting anything, verify ownership labels:

```bash
CID="$(docker compose -f compose.yaml -p e2e-audit-015 ps -q web)"
test -n "$CID"

docker inspect "$CID" \
  --format '{{index .Config.Labels "training.scope"}}'

docker image inspect local/e2e-audit-015:reviewed \
  --format '{{index .Config.Labels "training.scope"}}'
```

Both must print:

```text
e2e-audit-015
```

If either label mismatches or belongs to someone else, **abort cleanup**.

Only once confirmed this is your lab:

```bash
docker compose -f compose.yaml -p e2e-audit-015 down
```

This removes project containers and networks cleanly; **never add `-v`**. Even though this lab has no named volumes, avoiding `-v` builds safe habits for real systems.

Optionally remove **only the local lab image** once unreferenced:

```bash
docker image rm local/e2e-audit-015:reviewed
```

If Engine reports the image is in use, **never pass `--force`**. Files `app.py`, `Dockerfile`, and `compose.yaml` stay in your practice folder; delete them only intentionally after verifying paths.

**Never run** `docker system prune`, `docker volume prune`, `docker builder prune`, or remove the Python base image to tidy up one lab — other projects may depend on them.

## 38. Acceptance Matrix: More Than "Container Runs"

Collect evidence across every control from the exact same build/config/daemon run. Expected values below are **illustrative expectations**, not measurements from your machine.

| Group | Criterion | Evidence | Expected |
| --- | --- | --- | --- |
| Identity | Non-root UID/GID | `docker exec id`, `inspect .Config.User` | `10001:10001` |
| Privilege | Not `privileged` | `inspect .HostConfig.Privileged` | `false` |
| Capabilities | Drop defaults | `inspect CapDrop` | `ALL` |
| Privilege escalation | No privilege gain on exec | `inspect SecurityOpt` | `no-new-privileges` |
| Root filesystem | Rootfs non-writable | `inspect ReadonlyRootfs` + write check | `true`, write blocked |
| Tmpfs | Bounded scratch dir | `HostConfig.Tmpfs` + write check | `/tmp`, 32 MiB, writable |
| Process | PIDs budget | `inspect PidsLimit` | `64` |
| CPU | Quota active | `inspect NanoCpus` / quota+period | ~0.5 CPU |
| Memory | Hard limit active | `inspect Memory` | 256 MiB |
| Ulimits | Bounded FDs | `HostConfig.Ulimits` | `nofile` soft/hard |
| Network | Loopback-only host port | `NetworkSettings.Ports` | `127.0.0.1:18085` |
| Logging | Log rotation configured | `HostConfig.LogConfig` | `local` driver, size/count |
| Health | Endpoint responding | `curl` + `State.Health` | 200, `healthy` |
| Lifecycle | `init`/stop window | `HostConfig.Init`, `stop_grace_period`, SIGTERM log | Policy applied, clean stop |
| App correctness | Smoke check | HTTP `/` | `docker-review-lab-ok` |
| Recreate | Live build matches config | Image ref/ID + config + app check | Consistent |
| Cleanup | External data untouched | Labels, project scope | Lab resources only |
| Residual risk | Docker VM/host/registry | Context, Engine, image tag/scan | Limitations documented clearly |

**Two separate approval bars:** `Lab PASS` proves a demo config works in sandbox; `Approved for production` demands security policy alignment, supply-chain proof, realistic load testing, backup/restore drills, deploy/rollback verification, and operational monitoring.

## 39. Findings Report: Evidence, Impact, and Ownership

Recommended finding template:

```text
REVIEW_ID:
Date/time UTC:
Reviewer and workload owner:
Environment / Docker context / daemon:
Image repository + digest / platform:
Dockerfile and Compose revision:
Container / Compose project ID:

Control ID:
Observed config value:
Observed runtime value:
Evidence source and timestamp:
Threat or failure scenario:
Affected data/host/service:
Severity and rationale:
Recommended change:
Functional/performance impact:
Owner and due date:
Exception / compensating controls:
Change and rollback plan:
Retest result:
Final decision: PASS / FAIL / CONDITIONAL / N/A
```

### Example Grounded Finding

```text
ID: F-01
Workload: Internet-facing API (hypothetical)
Issue: Docker socket bind-mounted writable into container.
Evidence: Runtime .Mounts contains /var/run/docker.sock
Risk: App compromise can escalate to full Engine/host control.
Decision: FAIL, block production deploy.
Remediation: Remove socket; move required Docker calls to a narrowly scoped API service.
Validation: .Mounts shows no socket + app smoke tests pass.
Owner: Platform/security.
Rollback: Revert to previously approved release/config if app breaks,
          without re-enabling the socket in production absent formal
          exception approval and compensating controls.
```

### Why Document the Impact of Every Fix?

Flipping on `read_only` can break file uploads; capping `pids_limit` at 64 can choke a Java thread pool. Fixing static checklists without functional verification **trades security risk for self-inflicted downtime**. Pair every recommendation with functional verification and rollback steps.

## 40. CI Gate: Catch Red Flags Before Build and Deploy

A CI pipeline can combine:

1. Compose syntax/model validation.
2. Service-type-specific policy enforcement.
3. Dockerfile, image, and CVE scanning.
4. Runtime-limit smoke runs on a sandbox runner.
5. Verification of health, config, image identity, and functional behavior.
6. Promoting solely tested image digests with saved evidence/approvals.

### Sample Policy Gate Using `jq` (When Available on CI Runner)

```bash
# Run on lab project Compose source; never log full resolved config if secrets exist.
docker compose -f compose.yaml -p e2e-audit-015 config --quiet

docker compose -f compose.yaml -p e2e-audit-015 config --format json |
  jq -e '
    .services.web as $w
    | ($w.privileged == false)
      and ($w.read_only == true)
      and ($w.user == "10001:10001")
      and (($w.cap_drop // []) | index("ALL") != null)
      and (($w.security_opt // []) | index("no-new-privileges:true") != null)
      and ($w.pids_limit == 64)
      and ($w.mem_limit != null)
      and ($w.cpus != null)
      and (($w.ports // []) | length == 1)
      and (($w.ports // []) | all(.host_ip == "127.0.0.1"))
  '
```

This is a **lab-specific resolved-config check**; older Compose releases may omit `--format json` and `jq` may be absent. Production systems should use established policy engines/schemas against normalized JSON models.

### Limits of Static Gates

- Checking YAML fields without reading live Engine runtime creates false assurance.
- `mem_limit != null` does not confirm the limit suffices under real load.
- `user == "10001:10001"` is **our lab convention**, not a universal UID requirement.
- Compose merges overrides, profiles, and env files — check the **final effective deployment config**, not one isolated file.
- Never dump resolved JSON to CI logs if plaintext env secrets appear; pipe cleanly without printing.
- A rule checking only `services.web` misses sibling services — production gates must audit **every service**.
- Static PASS never substitutes for Engine, host, network, and registry audits.
- Digest checks must verify runtime image IDs/indexes/provenance matching each artifact class.

**Policies must stay context-aware:** a stateful DB mounting a controlled RW data volume must not fail a naive rule banning RW mounts, and a monitoring daemon needing a specific capability needs an approved time-bound exception rather than hiding behind lax global policies.

## 41. Decision Matrix When Findings Surface

| Finding | Priority action | Post-fix verification |
| --- | --- | --- |
| Unjustified Docker socket, `privileged`, or host PID | Block deploy / strip privileges | App functionality, runtime mounts/flags |
| Needless root user | Switch UID/GID and fix path ownership | Health, startup, write checks |
| Secrets in `ENV`/YAML | Move to secret store; rotate exposed creds | Auth, secret redaction, audit |
| Mutable image tags, unverified registry | Pin and verify digest | Pull/deploy/rollback from exact digest |
| Missing CPU/memory/PIDs limits | Profile workload, set limits with headroom | p95/p99, throughput, OOM/throttling |
| Writable rootfs and sprawling temp files | `read_only` + bounded tmpfs/volumes | Write paths, disk footprint |
| Unbounded logs | Rotation + central log shipping | Burst logging, disk alerts |
| Missing healthcheck | Add semantically sound bounded probe | Healthy/unhealthy scenarios |
| Restart policy masking crash loops | Alert on exits/root cause, tune policy | `RestartCount`, on-call runbook |
| Slow shutdown / dropped requests | `SIGTERM` handler, `init`, stop grace | Graceful stop / rolling deploy test |
| Unbacked-up volumes | Backups, restore drills, RPO/RTO | Isolated restore + integrity checks |
| Undersized host VM | Capacity planning and backend tuning | CPU steal, memory/disk pressure |

### Small, Measurable Change Discipline

- Change one control group at a time whenever possible — avoid tweaking resource caps, networking, and images simultaneously.
- Establish baseline metrics, health, data correctness, and abort thresholds first.
- Use canaries/change windows in production with clear owners and rollback paths.
- If a hardening fix exposes functional breakage, never re-open dangerous privileges just to score a quick PASS; craft a compatible fix or documented exception.

## 42. Scenario A: App Is `Up` Yet `unhealthy`

Symptom: `docker ps` reports `Up`, Docker Health reports `unhealthy`, and HTTP requests time out. `restart: unless-stopped` doesn't fix it.

**Investigation:**

1. Inspect the healthcheck command, timeout, `start_period`, and `.State.Health.Log`.
2. Check app logs, p95 latency, thread pools, and DB dependencies.
3. Inspect container CPU throttling, memory pressure, and network routes.
4. Check whether the probe is too heavy, self-DoSing, or coupled to a flaky external service.
5. If the app is genuinely wedged, follow incident runbooks for controlled restart/rollback within SLAs rather than deleting the probe.

**Lesson:** Healthchecks report defined health signals, while standard restart policies react to process exits. Automating unhealthy task replacement demands dedicated monitoring or orchestrator policies.

## 43. Scenario B: Non-Root + `read_only` Prevents App Startup

Symptom: logs report `Permission denied` or `Read-only file system` right after enabling `USER` / `read_only`.

**Investigation:**

- Exactly which files/dirs does the app write? Caches, temp files, PIDs, sockets, certs, uploads?
- Do image/runtime UID/GIDs match directory ownership?
- Is the target a genuine RW mount (`RW=true`), or strictly the read-only rootfs?
- Are `tmpfs` size/mount modes (watch `noexec`!) and RAM headroom right?
- Do Docker Desktop/Windows file shares impose different permission semantics than native Linux?

**Verified remediation:** separate read-only configs/code, bounded `tmpfs` scratch space, and backed-up persistent volumes with exact ownership/modes. Never fall back to `privileged: true` or host-wide `chmod -R 777`.

## 44. Scenario C: CPU%, Memory, and PIDs Look Low While p99 Spikes

Symptom: API p99 latency shoots up while `docker stats` displays 30% CPU, low RAM, and few PIDs.

**Never conclude the container "has plenty of spare CPU."**

- With a `cpus: 0.5` quota, 30% host-normalized CPU can mask single-threaded hot loops or heavy burst throttling.
- The app may be stalled waiting on DB/queue locks, network/TLS/DNS, or volume I/O.
- Host/VM contention may exist outside the container's cgroup.
- Queuing inside connection or thread pools won't always raise aggregate CPU%.

**Differentiating evidence:** `cpu.stat` throttling deltas, host PSI/steal metrics, request tracing, DB pool waits, disk I/O latency, and network timings captured over the same p95/p99/RPS window. Blindly inflating limits is ungrounded guesswork.

## 45. Scenario D: Logs Fill the Disk Despite Container Memory Limits

Symptom: host/VM hits `No space left on device` while app RAM stays normal.

**Investigation:**

- Inspect logging drivers (`json-file`/`local`), `max-size`/`max-file`, and daemon defaults.
- Check whether the app writes log files into a volume or rootfs — Docker log rotation **ignores app-written files**.
- Inspect writable layers, BuildKit caches, image layers, and named volumes.
- Run `df -h` / `df -i` on the **exact daemon host/VM**, not a CLI laptop.
- Check remote log shippers or registry/retention backlogs.

Never run `docker system prune -a --volumes`, wipe arbitrary volumes, or kill the daemon before identifying what data matters. Locate growth sources, contain them, back up first, and clean up strictly by owner.

## 46. Scenario E: Adding `privileged` to Silence Network or Volume Errors

Symptom: an app fails binding a port or writing a bind mount; an engineer flips `privileged: true` and the error vanishes.

**Why is this an alarming anti-pattern?**

- `privileged` masks underlying capability, UID/GID, SELinux, or AppArmor bugs while massively expanding attack surface.
- Low-port binding often just needs shifting container listen port >1024 or narrowly adding `NET_BIND_SERVICE`.
- Filesystem failures trace to host ownership, `:ro` mounts, rootfs `read_only`, or SELinux labels.
- DNS/TCP errors need route, publish, or listener fixes — never host network or `privileged` hacks.

**Proper fix:** uncover the real syscall, permission, path, or network contract, grant least-privilege access, re-verify functionally, and document any truly unavoidable exception.

## 47. Common Misconceptions Table

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "YAML sets `read_only`, so runtime is definitely read-only." | **False** | Must inspect the live container after Compose recreate |
| "Non-root inside containers equals rootless Docker Engine." | **False** | Distinct identity and isolation layers |
| "`privileged` merely adds a couple capabilities." | **False** | Opens far broader capabilities, devices, and LSM bypasses |
| "`cap_drop: ALL` guarantees host escape is impossible." | **False** | Sockets, kernels, mounts, and app flaws still introduce risk |
| "Mounting `docker.sock:ro` makes the Docker API read-only." | **False** | Unix socket permissions do not restrict Docker HTTP API verbs |
| "`ENV PASSWORD` hides passwords inside containers." | **False** | Exposed in image config and `docker inspect` |
| "`EXPOSE` publishes ports to the Internet." | **False** | Metadata only, unlike host `ports` |
| "`ports: 8080:8080` binds only localhost." | **False** | Defaults to binding all host interfaces per daemon config |
| "`read_only` turns RW named volumes read-only." | **False** | Mounts retain their own RW/RO mode and permissions |
| "A 32 MiB `tmpfs` uses no RAM." | **False** | Backed by memory and charged to memory pressure |
| "50% CPU in stats means half capacity remains." | **False** | Can already be capped/throttled at a 0.5-CPU quota |
| "`mem_limit` guarantees exclusive reserved RAM." | **False** | It is a ceiling, not a dedicated reservation |
| "`pids_limit` counts processes only, not threads." | **False** | Kernel pids cgroup counts tasks including threads |
| "`docker stats BLOCK I/O` measures disk latency." | **False** | Does not replace storage queue/fsync latency metrics |
| "Docker log rotation caps log files inside volumes." | **False** | Applies only to stdout/stderr via the container logging driver |
| "Container `Up` means the HTTP service is ready." | **False** | Requires real readiness probes and app checks |
| "`unhealthy` causes Compose to auto-restart containers." | **False** | Standalone restart policies act on process exits |
| "`init: true` gives apps graceful shutdown automatically." | **False** | Apps must still catch `SIGTERM`, flush, and exit cleanly |
| "`docker compose restart` picks up new image/user/limits." | **False** | Needs `up` to recreate and apply config changes |
| "One static CI gate proves production security." | **False** | Needs runtime, host, backend, ops, and SLO verification |
| "Task `Running` proves DB data is intact." | **False** | Requires functional and data-integrity verification |
| "`docker compose down -v` is harmless cleanup." | **Dangerously false** | Removes declared volumes and persistent data |
| "Every service should use 256 MiB RAM / 64 PIDs." | **False** | Must match measured app, runtime, and load profiles |
| "Running as root so the app starts is optimal." | **Unfounded** | Fix exact ownership, ports, or capabilities instead |
| "Tag `latest` suffices for rollback." | **False** | Needs immutable digests and release manifests |
| "Docker Desktop sees all host laptop RAM." | **Not guaranteed** | Constrained by Linux VM/backend ceilings |
| "Read-only rootfs blocks all container writes." | **False** | Tmpfs, volumes, and bind mounts still permit writes per mode |
| "Passing the lab means production SLOs are met." | **False** | Needs realistic load, security, backup, and HA validation |

## 48. Self-Check Exercises and Comprehensive Review Challenge

**Exercise 1 — Three-axis model.** An API runs smoothly at idle with no `mem_limit`, runs as root, and lacks a healthcheck. Classify findings across permissions, resources, and operability, and list pre-fix evidence to capture.

**Exercise 2 — YAML vs runtime.** You added `read_only: true` and `user: "10001:10001"` to Compose, yet the container still runs old settings. Which commands diagnose this and how do you redeploy safely?

**Exercise 3 — Privileged.** An app needing no hardware devices specifies `privileged: true`. Why is this a far bigger red flag than granting one specific capability?

**Exercise 4 — Socket.** An API mounts `/var/run/docker.sock:/var/run/docker.sock:ro`. Can you consider the Docker API read-only? What safer architecture should replace it?

**Exercise 5 — UID and userns.** An app sets `USER 10001`; does that prove the daemon runs rootless and host files are safe? What else must you check?

**Exercise 6 — Ports.** An app listens on container port 8080. Compare `ports: ["8080:8080"]` vs `ports: ["127.0.0.1:18085:8080"]` in exposure.

**Exercise 7 — Privileged ports.** A non-root web server fails binding container port 80. Give two less-privileged alternatives to `privileged: true`.

**Exercise 8 — Volumes.** A database must write `/var/lib/postgresql/data`. Should you ban RW mounts so `read_only: true` looks clean? What design fits better?

**Exercise 9 — Tmpfs.** With read-only rootfs and a 32 MiB `/tmp` tmpfs, what happens if an app writes 300 MiB to `/tmp`? Why isn't tmpfs unlimited disk?

**Exercise 10 — CPU.** A `cpus: 0.5` container shows ~50% CPU under load while p99 climbs. Can you conclude CPU isn't saturated? Which metrics resolve it?

**Exercise 11 — Memory.** A container has zero OOMs yet heavy GC pauses and high latency. Does `OOMKilled=false` rule out memory pressure?

**Exercise 12 — PIDs.** A JVM runs 180 worker threads under `pids_limit: 64`. Why does this "hardening" break the app even with free CPU and RAM?

**Exercise 13 — File descriptors.** An API serves 1,500 concurrent sockets under `nofile.soft=1024`. What symptoms appear and what data guides resizing?

**Exercise 14 — Healthchecks.** A healthcheck only runs `pgrep java` and stays passing while the JVM's thread pool deadlocks. Design a better probe and explain the trap of heavy DB dependency probes.

**Exercise 15 — Unhealthy.** Docker reports `unhealthy` while PID 1 stays alive. Does `restart: unless-stopped` restart the container?

**Exercise 16 — PID 1.** A Dockerfile uses shell-form `CMD python app.py`. When `docker stop` waits out the timeout and sends `SIGKILL`, what do you inspect before blindly raising `stop_grace_period`?

**Exercise 17 — Logs.** A container configures `logging: {driver: local, ...}`, yet `/data/app.log` on a named volume grows unbounded. Why doesn't Docker log rotation stop it?

**Exercise 18 — Disk.** `docker system df` looks tiny while the host disk is nearly full. Which non-image storage consumers should you investigate?

**Exercise 19 — Registry.** A team deploys `image:latest` and wants to roll back cleanly to yesterday's release. Which artifacts/metadata should they have saved beforehand?

**Exercise 20 — Compose vs Swarm.** A policy checks only `deploy.resources` in YAML and declares local containers CPU/RAM-capped. Where is the flaw?

**Exercise 21 — Docker Desktop.** A laptop has 32 GiB RAM while its Docker Desktop Linux VM has a smaller ceiling. Why doesn't `mem_limit: 8g` automatically give the app 8 GiB?

**Exercise 22 — Lab verification.** Name at least six runtime checks proving our lab configuration is hardened, plus one thing the lab **cannot** prove about production.

**Exercise 23 — Exception governance.** A monitoring agent legitimately needs `NET_ADMIN` or host namespace access while the web API does not. How do you manage both services safely?

**Exercise 24 — Finding report.** Write a finding for a writable Docker socket mount specifying severity, evidence source, impact, owner, remediation, acceptance test, and rollback.

**Exercise 25 — Availability hit.** Post-hardening, an app keeps restarting due to a tight memory cap. Should you remove all limits, or what process fixes it properly?

**Exercise 26 — Health vs data.** A container shows `healthy` and HTTP 200 while a migration silently corrupted/lost rows. Why doesn't a healthcheck prove data correctness, and what checks do?

**Exercise 27 — Gate completeness.** A CI gate checks `privileged=false` and `read_only=true` and passes the release. Why are additional gates needed for images, secrets, networks, and hosts?

**Exercise 28 — Cleanup hazards.** Someone wants to run `docker compose down -v` and `docker system prune -a` after the lab to "keep things clean." What unintended damage can occur?

### Comprehensive Exercise: Audit This Config Without Running It

Read this intentionally under-controlled YAML (strictly a review exercise):

```yaml
# DO NOT RUN. REVIEW EXERCISE INPUT ONLY.
services:
  billing:
    image: example.invalid/internal/billing:latest
    user: root
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /srv/billing/data:/data:rw
    ports:
      - "8090:8090"
    environment:
      API_TOKEN: "FAKE_DO_NOT_USE"
    restart: always
```

Build a table with at least 10 rows using these columns:

| Control | Finding | Risk level with rationale | Evidence to collect | Proposed change | Acceptance test |
| --- | --- | --- | --- | --- | --- |
| User identity | ... | ... | ... | ... | ... |
| Docker socket | ... | ... | ... | ... | ... |
| Image trust | ... | ... | ... | ... | ... |

Never answer "just add `cap_drop`" for every row. For `/srv/billing/data`, clarify whether it holds persistent state or shouldn't be mounted; if DB state, require backups, ownership, and RPO/RTO rather than blindly deleting the mount. `API_TOKEN` is a **dummy** string; on real systems any exposed credential must be rotated.

## 49. Answer Key and Grading Criteria

1. Root is a permission risk; missing limits are a resource risk; missing healthchecks are an operability risk. Gather resolved config, runtime `HostConfig`/`State`, logs, SLOs, and data context before changing anything.
2. Run `docker compose config` plus `docker inspect` on `.Config.User` and `.HostConfig.ReadonlyRootfs`. Apply `docker compose up -d` under a change plan to recreate, then re-inspect and test; `restart` is insufficient.
3. `privileged` unlocks broad capabilities, devices, and LSM/isolation bypasses; strip it and grant strictly reviewed minimal capabilities/devices if genuinely needed.
4. No. Mounting `:ro` never turns the Docker API read-only. Drop the socket mount and use a scoped management API/service/isolated runner if needed.
5. No. Container user and rootless/`userns-remap` are independent; inspect Engine `SecurityOptions`, host namespaces, mounts, and runtime UID/GID.
6. Omitting host IP can bind all interfaces depending on daemon config; `127.0.0.1:18085:8080` constrains host exposure to IPv4 loopback where appropriate.
7. Bind container port >1024 and forward host port 80 via proxy/port mapping, or consider `NET_BIND_SERVICE` only if strictly required and reviewed.
8. No. Combine a read-only rootfs with a dedicated RW named volume/mount scoped to the DB path, backed by ownership rules, backups, quotas, and data lifecycle governance.
9. `tmpfs` enforces a size cap; exceeding it fails writes while counting toward memory accounting/pressure. It is not infinite disk.
10. No. 50% can saturate a `0.5`-CPU quota. Inspect `cpu.stat` throttling deltas, effective quota, host/VM pressure, and concurrent p95/p99/RPS.
11. No. GC pauses, swap, reclaim, and page cache pressure slow apps long before OOM; inspect heap/native/GC metrics alongside cgroup memory/PSI.
12. Kernel PIDs cgroups count threads as tasks; 64 falls below JVM thread pools, failing thread/process creation.
13. "Too many open files" errors on accept/connect/file opens; inspect live FD usage, connection concurrency, leaks, and OS limits before adjusting `nofile`.
14. Use an HTTP probe checking an actual bounded app/critical path with short timeouts; over-deep DB checks risk marking whole fleets unhealthy and triggering alert storms.
15. Not under standard Docker Engine restart policies: `unhealthy` is not a process exit. Use dedicated monitoring, orchestrator rules, or runbooks.
16. Check whether signals reach the app, inspect PID 1/shell trees, `SIGTERM` handlers, request/transaction durations, `init`, and stop timeouts rather than raising grace blindly.
17. Docker logging drivers capture stdout/stderr; log files written inside volumes require separate in-app/sidecar rotation and retention.
18. Named volumes, bind mounts, host files, journald, build caches, registry/image storage, and inode limits — measure on the actual daemon host/VM.
19. Full `repository@digest`, platform/index, source/CI run, release manifest, deployed runtime image/config, and registry retention/rollback checks.
20. Local Compose vs Swarm semantics and versions vary; always inspect live `HostConfig`/cgroups on the target Engine rather than trusting YAML.
21. VM memory ceilings sit outside container limits. Container caps never create extra RAM for hosts/VMs; check working set, VM budget, and host pressure.
22. Runtime checks: `User`, `Privileged`, `CapDrop`, `SecurityOpt`, `ReadonlyRootfs`/`Tmpfs`, `Memory`/`NanoCpus`/`PidsLimit`, `Ports`, `LogConfig`, `Health`, and HTTP smoke tests. The lab cannot prove production load/SLOs, HA data survival, or absolute host security.
23. Separate service roles: grant the monitoring agent strictly justified capability/namespace exemptions with ownership, monitoring, and compensating controls while keeping the API least-privilege.
24. See F-01: High/Critical based on exposure, runtime mount evidence, daemon-control risk, mount removal, smoke tests, owner/approval/rollback.
25. Gather logs, OOM status, and metrics; profile working set in staging; raise limits with measured headroom and retest — never strip all limits or take production down blindly.
26. A 200 probe only shows one check endpoint answered; run DB integrity checks, migration validation, functional tests, and backup/restore evidence.
27. Must verify image digests/provenance/CVEs, secrets/env, ports/mounts/networks, seccomp/daemon backends, and runtime + SLOs to avoid false assurance.
28. `down -v` destroys persistent volumes; `prune -a` deletes sibling workloads' images/caches/resources. Clean strictly by verified lab owner/names/labels.

### Grading Guidance for the Review Exercise

A solid table must flag at least: mutable image tag, root user, `privileged`, Docker socket, RW host bind mount, all-interface port publish, environment token, missing resource limits, missing healthcheck, missing log rotation/observability, and missing recovery/data plan. Every row must specify **expected runtime evidence** (never fabricating live host inspects), concrete impact, owner, and regression checks.

Strong responses distinguish **YAML-inferred risk** from **runtime-verified risk**, prioritize clearly, protect real data, and tailor limits to workload needs rather than stamping one rigid profile everywhere.

## 50. References

- [Docker Docs – Docker Engine security](https://docs.docker.com/engine/security/): Docker Engine security model and isolation boundaries.
- [Docker Docs – Rootless mode](https://docs.docker.com/engine/security/rootless/): rootless Engine operation and limitations.
- [Docker Docs – User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): host UID mapping vs container user.
- [Docker Docs – Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): seccomp filtering and default profiles.
- [Docker Docs – AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): Mandatory Access Control on supporting hosts.
- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU, memory, and swap limits.
- [Docker Docs – Compose services reference](https://docs.docker.com/reference/compose-file/services/): `user`, `cap_drop`, `security_opt`, `read_only`, `pids_limit`, `healthcheck`, and `logging`.
- [Docker CLI – docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): validating and resolving Compose models.
- [Docker CLI – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): reconciling and recreating containers when configs change.
- [Docker Docs – Container logging](https://docs.docker.com/engine/logging/configure/): logging drivers, defaults, and configuration.
- [Docker Docs – Local logging driver](https://docs.docker.com/engine/logging/drivers/local/): file caps and log rotation.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths, permissions, and mount modes.
- [Docker Docs – Volumes](https://docs.docker.com/engine/storage/volumes/): persistent storage and volume lifecycles.
- [Docker Docs – Publishing container ports](https://docs.docker.com/engine/network/port-publishing/): network exposure when publishing ports.
- [Dockerfile reference – USER](https://docs.docker.com/reference/dockerfile/#user): Dockerfile user identity.
- [Dockerfile reference – HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): image healthcheck semantics.
- [Docker CLI – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): live runtime `HostConfig`/`State`.
- [Docker CLI – docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): CPU, memory, network/block I/O, and PIDs usage.
- [Docker CLI – docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signals and grace timeouts.
- [Docker Docs – Build best practices](https://docs.docker.com/build/building/best-practices/): image builds, minimal images, and supply-chain hygiene.
- [Linux kernel documentation – cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): controllers and kernel resource accounting.

## Conclusion

**Reviewing a container configuration never stops at valid YAML or an HTTP 200 response.** A complete review establishes all three axes: **least privilege** (user/capabilities/namespaces/mounts/secrets), **well-bounded resources** (CPU, memory, PIDs, FDs, I/O/disk/logs), and **verifiable operability** (health, signals, restarts, logs, data protection, rollouts, and rollbacks).

Our hands-on lab walked a minimal HTTP app from Dockerfile/Compose to a live container configured with a loopback port, non-root UID, read-only rootfs, bounded tmpfs, dropped capabilities, CPU/memory/PIDs/FD budgets, healthcheck, rotated logging, and stop grace. Above all, always **cross-check resolved Compose models against live `HostConfig`/`State`**, back up controls with smoke tests, and investigate when limits or permissions fail — never slap one rigid "hardening" template blindly onto every workload.

In production, keep findings backed by severity, rationale, and owners; roll changes through staging and canaries; validate SLOs and data integrity; lock down registry digests, secrets, and volumes; and maintain tested recovery paths. **The goal is shrinking blast radius while keeping systems operable**, not chasing checklist scores by starving limits, handing out reckless privileges, or wiping data to silence errors.
