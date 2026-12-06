# Reading Support Boundaries Instead of Assuming Every Property Works Identically

> **Chapter:** Platform Differences  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks. Practicing building reproducible development or integration testing stacks, handling dependencies, secrets, persistent data, and runtime incidents.

A team writes `compose.yaml` containing `deploy.resources.limits.memory`, `depends_on` waiting on `service_healthy`, `secrets`, `network_mode: host`, and several bind mounts. `docker compose config --quiet` returns exit code 0. The team concludes: "Every property is supported and behaves identically across Ubuntu, Docker Desktop Windows/macOS, CI runners, Docker Swarm, and every machine with Docker."

That conclusion **lacks sufficient evidence**. Being **syntactically valid**, **accepted by the implementation**, **enforced by the runtime**, and actually **achieving the operational goal** are four different levels of evidence. The Docker Compose Specification describes the declarative model; the Docker Compose CLI/plugin implements a set of behaviors; and the Docker Engine, operating system, kernel, drivers, CPU architecture, Docker Desktop backend, or another orchestrator ultimately determine many capabilities at runtime.

For instance, `read_only: true` may be accepted by Compose while the app still writes into a **writable mounted volume**. A parsed `mem_limit` does not prove the kernel enforces a hard limit if the runtime lacks the right controller. `host.docker.internal` working on Docker Desktop does not mean it exists automatically on every Linux Docker Engine. And `deploy` in the Compose model does not guarantee a deployment command in another tool interprets all semantics identically.

The guiding principle throughout this lesson is: **read exact support boundaries, verify actual versions and backends, inspect the effective configuration, cross-check container/runtime state, and test behavior with small controlled probes.** Never use "works on my machine" or "valid YAML" as sole evidence for deploying critical environments.

## 1. Lesson Objectives and Scope

After this lesson, you will be able to:

1. Distinguish **Compose Specification**, **Docker Compose V2 implementation**, **Docker Engine/runtime**, **host/VM/kernel**, and **application**.
2. Determine supportability via documentation, version requirements, command help, Docker context, resolved config, and runtime evidence.
3. Interpret `docker compose config --quiet` accurately: **model validation**, not proof every field is runtime-enforced or achieves its intended effect.
4. Recognize areas prone to differences: `deploy.resources`, `mem_limit`, `depends_on`, healthchecks, `profiles`, `secrets`/`configs`, bind mounts, networking, `security_opt`, `platform`, `build`, and Compose Watch.
5. Distinguish `docker compose up` on Docker Engine from `docker stack deploy`/Swarm and other tools reading similar file formats.
6. Verify features using **the exact combination of files, variable sources, profiles, project, and Docker context** used at deployment.
7. Build a **feature → assumption → evidence → limitation → GO/NO-GO decision** matrix usable in CI/CD.
8. Run a safe two-service Linux lab collecting evidence for healthchecks, dependencies, read-only rootfs, UID, and memory limits.
9. Explain why differences among native Linux, Docker Desktop, rootless, cgroups, CPU architectures, and network drivers can make a valid configuration behave differently.
10. Propose fallbacks or architectural changes when a required feature is **unsupported or unverifiable**.

**Prerequisites:** Docker Engine/Docker Desktop with Linux containers and Docker Compose V2; registry access to pull `python:3.12-alpine` if not cached. The lab uses Bash on Linux/macOS/WSL, with PowerShell instructions for Windows. Run the lab only on an **authorized test Docker daemon**, never on remote production or machines holding critical data.

```bash
docker compose version
docker version
docker context show
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}} Name={{.Name}}'
```

Commands in this lesson apply to modern Docker Compose V2 unless explicitly noted as examples for other tools or environments. **Do not infer support from OS names or the Compose file `version:` number.** Actual support can vary by CLI version, daemon, Desktop backend, host policy, and implementation.

## 2. Four Layers of "Supported"

### 2.1. Layer 1 — Does the Specification Define That Field?

The **Compose Specification** defines the model of services, networks, volumes, configs, secrets, and other attributes. It is the reference for understanding:

- What a declared key means.
- Which data types/formats are valid.
- How merging, interpolation, and profiles take effect.
- Whether consistency constraints exist between two ways of declaring something.
- Which functions depend on the backend/implementation.

A field appearing in the Compose Specification **does not guarantee** every tool accepting Compose files implements its full functionality. Specs and implementations evolve over time; an older version may reject a recently added key.

### 2.2. Layer 2 — How Does the Current Implementation Parse and Handle It?

**Docker Compose V2** (`docker compose`) differs from:

- Legacy Docker Compose V1 (`docker-compose`, deprecated).
- `docker stack deploy` in Docker Swarm mode.
- Third-party Compose-compatible tools or other orchestration backends.

Different tools may accept similar-looking YAML yet **differ in supported fields, deployment rules, and CLI commands**. Read docs for **the exact tool and exact version**; never blindly carry an assertion about `docker compose up` over to `docker stack deploy`.

### 2.3. Layer 3 — Can the Docker Engine/Backend/Kernel/Driver Apply It?

A field understood by Docker Compose still depends for its runtime effect on:

- Docker Engine/API version and Linux/Windows containers mode.
- Linux kernel, cgroup v1/v2, rootless/userns-remap.
- Docker Desktop Linux VM and its file-sharing/port-forwarding mechanisms.
- Network/storage drivers, SELinux/AppArmor, swap controllers.
- CPU architecture, image platform, and container runtime.
- Privileges of the user/CI runner calling Docker and host policies.

For example, `mem_limit: 256m` should be verified via `docker inspect .HostConfig.Memory` and cgroups when needed, **not merely because YAML parsed**.

### 2.4. Layer 4 — Does the Application Achieve the Required Behavior?

A passing `healthcheck` does not prove the app can serve business requests, authenticate to the database, use the right secret, or meet SLOs. `depends_on` waiting on DB healthy does not guarantee migrations finished or the app reconnects if the DB later restarts. Published `ports` do not ensure an endpoint is secure, since firewalls, reverse proxies, and auth sit partly outside the Compose model.

### 2.5. Multi-Layer Verification Flow

```text
Operational requirement: "Service must not receive traffic until ready"
                         |
                         v
   [A] Does the Compose Specification define healthcheck/depends_on?
                         |
                         v
   [B] Does this Docker Compose VERSION accept/interpret it properly?
                         |
                         v
   [C] Does Docker Engine create the healthcheck and track health status?
                         |
                         v
   [D] Do the probe and app genuinely distinguish ready vs not ready?
                         |
                 PASS / FAIL / INSUFFICIENT EVIDENCE
```

Decision rule: **never promote "PASS at layer A/B" into "PASS at layer C/D" by guesswork**.

## 3. How Far Does "Valid YAML" Go?

### 3.1. `docker compose config --quiet` Is Useful Yet Bounded

```bash
docker compose -f compose.yaml config --quiet
```

This command validates and processes the Compose model using the current implementation, reporting errors when invalid within Compose's validation scope. It catches indentation errors, unsupported fields/types, missing interpolation variables, and certain config conflicts.

However, `config --quiet` **does not**:

- Create containers or confirm suitable images exist.
- Guarantee bind-mount sources actually exist on the Docker daemon host.
- Prove the kernel enforces CPU/RAM/swap limits.
- Verify secret files hold valid contents/owners/rotations.
- Prove healthchecks reflect business readiness.
- Guarantee DB/broker/network reachability.
- Certify containers as secure or images CVE-free.
- Turn a Compose project into a multi-host scheduler.

### 3.2. Inspect the **Resolved** Configuration

Example:

```yaml
services:
  web:
    image: "${APP_IMAGE:?APP_IMAGE required}"
    ports:
      - "${BIND_IP:-127.0.0.1}:${PORT:-18099}:8000"
```

With `BIND_IP=0.0.0.0`, the effective configuration differs from the loopback default. When using multiple `-f` files, an override can add `ports`, enable `privileged`, attach mounts, or swap images.

To inspect:

```bash
# Illustrative only: files must exist in the corresponding repository.
docker compose \
  --env-file env/staging.env \
  -f compose.yaml \
  -f compose.staging.yaml \
  --profile integration \
  config --quiet
```

The audit command must use **the exact file list in order, env sources, profiles, project, and context** used during deployment. Never review only the base file and then deploy with an uninspected override.

### 3.3. Never Print the Full Resolved Config If Secrets Exist

`docker compose config` or `config --format json` can reveal interpolated environment values, internal paths, or sensitive data. `config --environment` can print interpolation variable sources on screen. In CI:

- Use `config --quiet` for structural checks without printing values.
- Use `config --images` or **field-scoped** checks when only image names are needed.
- If a policy scanner needs JSON, pass it through a protected channel and **do not print raw output to logs**.
- Never embed real passwords/tokens into docs or learning examples.

## 4. Process for "Reading Support Boundaries" Before Using an Attribute

### 4.1. Record the Full Environment Identity

```bash
docker context show
docker version
docker compose version
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}} CPUs={{.NCPU}} Mem={{.MemTotal}}'
```

Record in change notes: client OS, Docker Engine version, Compose V2 version, Docker context/daemon, Linux/Windows container mode, architecture, Docker Desktop/backend/rootless if applicable, relevant cgroup/drivers, and active network/storage drivers. Do not save credentialed endpoints or dump full environments into logs.

### 4.2. Read Authoritative Documentation in Order

1. **Compose Specification:** meaning/boundaries of the key in the model.
2. **Docker Compose CLI/reference + release notes:** from which version a command/option is supported, and any caveats.
3. **Docker Engine/driver docs:** how fields map to API/`HostConfig` and what kernel, storage, or networking prerequisites exist.
4. **Docker Desktop/WSL/macOS/Windows docs:** which features forward across the VM/backend and their constraints.
5. **Other orchestrator docs:** if not using `docker compose up`, read the target tool's docs directly; never assume Compose behavior.
6. **Runtime evidence:** run a small test workload on the target platform, inspect state, and measure behavior.

### 4.3. Check Command Help Rather Than Relying on Habit

```bash
docker compose --help
docker compose config --help
docker compose up --help
docker compose run --help
docker compose watch --help
```

If a command/flag does not exist or errors on the active version, **do not substitute a flag from another tool**. Online docs may describe a newer feature absent from an older CI runner; lock/upgrade the version or design a fallback.

### 4.4. Explicitly State the Support Level

| Review status | Meaning |
|---|---|
| **SUPPORTED + VERIFIED** | Docs match implementation/version and target runtime tests pass |
| **SUPPORTED, NOT VERIFIED** | Documented/expected support yet no evidence on the target host |
| **SUPPORTED WITH CONDITIONS** | Works only under specific versions, OSes, drivers, privileges, or modes |
| **NOT SUPPORTED** | Docs/CLI/runtime confirm the required feature is absent |
| **UNKNOWN** | Insufficient evidence; never default to assuming "supported" |
| **FALLBACK APPROVED** | An alternative design meets the same requirement and has been tested |

For critical functions such as data protection, host networking, security isolation, or failover, **UNKNOWN means NO-GO**, not "let's start it and see if it errors."

## 5. Reading Support Matrices Properly: Which Environment and Which Operation?

### 5.1. Do Not Mix Three Types of Questions

| Question | Example | Where to find the answer |
|---|---|---|
| **Syntax** | Does `mem_limit` accept `256m`? | Compose Specification / `config` |
| **Implementation** | Does this Docker Compose V2 version have `watch`/`--wait`? | Compose version/help/release notes |
| **Runtime/behavior** | Does the kernel enforce the hard limit? | Engine capabilities, HostConfig, cgroups, test probe |

These columns are not equivalent. Many deployment incidents occur because a team checked only the first column.

### 5.2. Overview Matrix to Know **What Needs Verification**

| Property group | Potentially constrained by | Required evidence |
|---|---|---|
| `deploy.resources` / `mem_limit` / `cpus` | Compose implementation, Engine, cgroups, swap, deployment mode | Resolved config + HostConfig + cgroup/metrics |
| Conditional `depends_on` | Compose implementation/version, real healthcheck, deploy command | Help/docs + container timeline + exit/status |
| `healthcheck` | Executable inside image, kernel/runtime, probe semantics | `docker inspect .State.Health` + logs + app test |
| `profiles` | Compose model/service targeting and invocation | `config --profiles`/`--services` with exact args |
| `secrets` / `configs` | Local file source, backend mount, permissions/rotation | Runtime mount, user read access, secret owner/policy |
| `ports` / `network_mode` | Linux/Desktop/Windows, drivers/IPv6, remote daemon | `PortBindings` + reachability/firewall |
| `volumes` / bind mounts | Daemon host filesystem, Desktop sharing, SELinux/rootless | Resolved source + `.Mounts` + actual read/write |
| `privileged` / `cap_add` / `security_opt` | Linux/Windows, kernel, host policy/rootless | HostConfig, process capabilities, targeted testing |
| `platform` / images | OS/architecture manifests, runtime emulation | Image manifest + local OS/Arch + binary test |
| `build` / `pull_policy` | Compose version, Buildx/BuildKit, registry, network | Resolved model, build logs, image digest |
| `develop.watch` | Compose version, watcher/file sharing, project layout | Version/help + sync/rebuild smoke test |
| Scale / rolling / failover | Single Engine vs multi-node orchestrator | Replica count, node placement, node-loss/rollout test |

**This is a verification-guidance matrix, not a claim that every feature does or does not exist on a given OS.** Support is evaluated against the version and environment of the system in use.

## 6. `deploy.resources`, `mem_limit`, and Resources: Passing YAML Is Not Enough

### 6.1. Two Ways to Express Limits

```yaml
services:
  worker:
    image: example/worker:demo
    mem_limit: 512m
    mem_reservation: 256m
    cpus: 0.50
```

```yaml
services:
  worker:
    image: example/worker:demo
    deploy:
      resources:
        limits:
          memory: 512M
          cpus: "0.50"
        reservations:
          memory: 256M
```

These are **two illustrative examples**; there is no `example/worker:demo` image for the lab. `mem_limit`/`mem_reservation` are service-level properties; `deploy.resources` lives in the Compose Deploy Specification. Across backends/implementations, how `deploy` is applied can vary or be incomplete. Never conclude `deploy` is always ignored or always enforced on **every** Compose V2 setup based solely on experience with one version.

### 6.2. When Using Both, Keep Them Consistent

If declaring both `mem_limit` and `deploy.resources.limits.memory`, values must be **consistent** per the Compose Specification. Never set two conflicting hard limits hoping "one platform reads key A and another reads key B" — that creates policy ambiguity.

**Read implementation docs to pick one primary declaration style**, then verify runtime on the target platform itself. In many local Docker Compose V2 setups, resource constraints map down to Docker Engine; do not treat that behavior as a promise for every Compose-compatible tool.

### 6.3. Soft Reservation Does Not Pre-Allocate RAM

`mem_reservation: 256m` or deploy-layer reservations do not mean the OS locks 256 MiB of physical RAM exclusively for the service. Hard limits, soft reservations, scheduling requests, and actual usage have distinct meanings depending on platform.

When doing capacity planning, ask: does the platform have a scheduler using reservations for placement? Does the container receive a cgroup hard limit? Does the host/VM have sufficient headroom?

### 6.4. Verify Enforcement

On a container created in an authorized environment:

```bash
docker inspect --format \
  'memory_bytes={{.HostConfig.Memory}} cpu_quota={{.HostConfig.CpuQuota}} cpu_period={{.HostConfig.CpuPeriod}}' \
  CONTAINER_ID
```

`HostConfig.Memory` shows the hard memory limit Docker configured for the container. To verify deeper enforcement, inspect cgroups v1/v2 and runtime stats on an authorized host. Never starve a host of RAM just to "prove" a limit; use lightweight, safe checks and documentation.

### 6.5. Swap and Container Platforms

`memswap_limit` typically expresses memory-plus-swap limits under Linux Docker Engine semantics when supported; actual capability depends on host swap and accounting. In Docker Desktop, Linux containers live inside a backend VM whose budget differs from the laptop's physical RAM.

**Never take numbers in the Compose model as proof** that swap works or will prevent OOMs. Inspect HostConfig/cgroups, the Docker Desktop backend, and host policies.

## 7. `depends_on`, Healthchecks, and Startup Conditions

### 7.1. Shorthand Does Not Mean "Ready"

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      - db
```

This expresses startup ordering, yet **does not prove the DB is ready for SQL queries**. The container may be running while the database is still recovering, initializing schemas, or not yet listening.

### 7.2. Long Syntax and `service_healthy`

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 5s
      retries: 10
```

This is an **illustrative fragment**, lacking PostgreSQL bootstrap configs and not runnable standalone. In Docker Compose supporting these semantics, `api` waits for `db` to reach healthy status per its defined probe.

**What still needs to be understood:**

- `pg_isready` tests database connection readiness, not full migrations, schemas, or authorization.
- The probe must invoke an executable actually present in the image.
- `service_healthy` gates startup ordering; it does not ensure the app **automatically reconnects** if the DB restarts later.
- `docker stack deploy` and other orchestrators **do not by default** enforce `depends_on` conditions like Docker Compose V2.

### 7.3. `service_completed_successfully` for Init Jobs

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      migrate:
        condition: service_completed_successfully

  migrate:
    image: example/migrate:demo
    command: ["migrate", "up"]
    restart: "no"
```

Intent: wait for an init/migration job to **exit 0**, rather than merely `running` or `healthy`. Requires an implementation supporting this condition. Moreover, migrations must be idempotent, follow schema compatibility rules, and avoid uncontrolled concurrent execution across releases.

### 7.4. `restart: true` Under `depends_on` Is Not a Restart Policy

In `depends_on` long syntax, some Compose versions support `restart: true` so **Compose actively restarts the dependent** after certain **Compose-driven** dependency updates/restarts. It **does not mean** the container runtime automatically restarts the app whenever the DB crashes or hits OOM.

Similarly, `required: false` on a dependency is version-gated. Before using it, consult docs/versions; never rely on `version: "3"` or copy recent snippets unverified.

### 7.5. Unhealthy Does Not Automatically Trigger Docker Restart Policies

A `running (unhealthy)` container still has a live process. Docker `restart: always`/`unless-stopped` policies generally trigger on **container process exit**, not merely on an unhealthy status. If readiness-based recovery is needed, build separate application/lifecycle/controller/alerting mechanisms.

## 8. `profiles` and Service Selection Are Not Security Isolation

### 8.1. An Optional Service

```yaml
services:
  web:
    image: python:3.12-alpine

  debug:
    image: alpine:3.20
    profiles: ["debug"]
```

Profiles select which services join the model/command per invocation. When `debug` is not enabled, the `debug` service normally stays excluded from default startup. However, operators can still **enable the profile or target it directly**.

### 8.2. Distinguish Listing from Activating

```bash
docker compose -f compose.yaml config --profiles
docker compose -f compose.yaml config --services
docker compose --profile debug -f compose.yaml config --services
```

These commands are **samples** for a repo containing a `debug` profile, not the lab later in this lesson. `config --profiles` lists declared profile names; it **does not mean every profile is active**. `--services` depends on the current model/invocation.

### 8.3. Cross-Profile Dependencies

If a service in profile A depends on a service existing only in profile B, the model may be invalid or fail to run when a profile selection leaves the dependency inactive. Test **every real profile combination** in CI, not just the default set.

Profiles are **not** RBAC, firewalls, sandboxes, secret isolation, or a guarantee that a debug service can never be started in production. Review every service reachable by real pipelines, including optional ones.

## 9. `secrets` and `configs`: Same Name, Different Mechanisms Across Backends

### 9.1. Local Compose: Host Secret Files Must Be Protected

```yaml
services:
  api:
    image: example/api:demo
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

This is an illustrative fragment; **do not create or use real passwords in the lab**. Local Compose can expose secrets to containers via file mounts like `/run/secrets/db_password`. Creating host files, managing ownership/permissions/backups, and rotation remain operational responsibilities.

**Never conclude "secrets are centrally encrypted" just because the YAML says `secrets:`.** Swarm secrets, secret managers, and cloud secret providers have different mechanisms, lifecycles, and permissions than local Compose file-backed secrets.

### 9.2. `configs` and Mounted File Metadata

```yaml
services:
  api:
    image: example/api:demo
    configs:
      - source: api_config
        target: /app/config.yaml
        uid: "103"
        gid: "103"
        mode: 0440

configs:
  api_config:
    file: ./config/api.yaml
```

This example **must not be assumed** to guarantee the container sees UID 103, GID 103, and mode 0440 on every host. In local Docker Compose with `file` sources, file-backed configs can be implemented via bind mounts, where `uid`/`gid`/`mode` **are not necessarily enforced as expected**. Some of these constraints are explicitly noted in Compose Specification docs for local implementations.

If an app requires exact permissions on configs/secrets, you must:

1. Check docs for the exact backend/Compose version.
2. Inspect the mount and `stat` the file **inside the container**.
3. Verify the actual process UID/GID can read the file.
4. Never use `chmod 777` or broad secret mounts as a workaround.
5. Switch to another config/secret distribution mechanism if requirements cannot be met.

### 9.3. `external: true` Does Not Auto-Create Resources

An `external` secret/network/volume references a resource outside the project. If it does not exist on the target backend or the user lacks access, deployment fails even though the model parses cleanly.

**Manage lifecycle and ownership** of external resources independently; never assume identically named resources on two daemons share the same data or permissions.

## 10. Bind Mounts, Named Volumes, and Filesystem Limits

### 10.1. Bind Sources Live Where the Docker Daemon Can Access Them

```yaml
services:
  web:
    image: python:3.12-alpine
    volumes:
      - type: bind
        source: ./fixtures
        target: /fixtures
        read_only: true
        bind:
          create_host_path: false
```

On local Linux Engine, `./fixtures` is resolved by Compose from the base path and the daemon normally accesses that host directory. On Docker Desktop macOS/Windows, file sharing/WSL integration must deliver the source to the Linux VM. On a remote daemon, the client does not auto-upload files from the laptop. Some Compose implementations reject relative bind paths when targeting non-local runtimes, aligning with the specification's rules.

### 10.2. Short Syntax Risks Auto-Creating Missing Sources

```yaml
volumes:
  - ./config:/app/config:ro
```

With short syntax, Compose may create a host directory when the source is missing to preserve legacy behavior. A path typo can silently create an **empty directory**, masking a file baked into the image and causing hard-to-diagnose app errors.

Long syntax `bind.create_host_path: false` reduces that risk. Still, flag support and filesystem permissions must be checked per implementation; `config --quiet` does not verify the real source exists on the daemon.

### 10.3. Named Volumes Are Not Folders Next to the YAML

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data: {}
```

This structural snippet lacks DB bootstrap config. Named volumes are managed by Docker volume drivers; location and data-transfer capabilities depend on the Docker daemon/backend. On Docker Desktop, volumes typically reside inside the Linux VM/backend; on remote hosts, they belong to the remote daemon/driver.

Named volumes make declarations more portable than hardcoding laptop paths, yet **do not make state automatically portable across hosts**. `down --volumes` can delete data; never use it as a casual troubleshooting step.

### 10.4. SELinux, Bind Propagation, and Filesystem Flags

Options like SELinux `z`/`Z`, propagation modes, read-only mounts, and file-sharing consistency can face constraints from the Linux kernel, Desktop backend, rootless mode, or storage drivers. Never relabel system directories to "fix permissions" without host policy approval.

On hosts without SELinux, relabel flags may not carry the same meaning as on SELinux hosts. On Docker Desktop, file-sharing behavior is not equivalent to every native Linux filesystem. **Read platform docs and verify an actual mount**, rather than expecting filesystem flags to share universal semantics.

## 11. Networking: `ports`, Host Mode, DNS, and IPv6

### 11.1. Port Publishing Is More Than a Pair of Numbers

```yaml
services:
  api:
    image: example/api:demo
    ports:
      - "127.0.0.1:18109:8000"
```

This is a syntax example. It tells Docker to publish container port `8000` on loopback host port `18109`. However, "host" is wherever the daemon/network backend provides the endpoint:

- Local Linux Engine: Linux host.
- Docker Desktop: Desktop forwards the endpoint from the Linux backend/VM to the Windows/macOS host per supported mechanisms.
- Remote Docker context: endpoint sits on the **remote daemon host**, not automatically opened on the CLI laptop.

`"18109:8000"` is not loopback-only by default. Omitting the host IP can publish more broadly per daemon defaults/bind behavior; check `HostConfig.PortBindings`, firewalls, and actual access policies.

### 11.2. `network_mode: host` Has Platform Constraints

```yaml
services:
  collector:
    image: example/collector:demo
    network_mode: host
```

On Linux Engine, host networking uses the Linux host's network namespace per driver semantics. On Docker Desktop Windows/macOS, the daemon runs in a Linux VM, and host networking may be supported only when **enabled in a supporting version**, with limitations compared to native Linux.

Do not add `ports` expecting host networking to behave like bridge mode; in host mode, port publishing works differently from bridge mode. Always check docs/versions before designing specialized monitoring agents or proxies.

### 11.3. `host.docker.internal` Is Not Universal Service DNS

Docker Desktop usually supplies `host.docker.internal` so containers can reach services on the host. On Linux Docker Engine, this hostname is **not automatically present** across all configurations.

An option when supported by Linux Engine/Compose:

```yaml
services:
  client:
    image: python:3.12-alpine
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

This is an illustrative fragment; also inspect network mode, host gateway, firewalls, and **which address the host service binds**. If the API connects to Compose database service `db` on the same network, use `db:5432`, not `localhost` or `host.docker.internal`.

### 11.4. `internal: true`, IPv6, and Drivers Do Not Guarantee Total Security

`networks.*.internal` creates an internal network per driver/backend support; **it is not a guarantee that containers cannot reach other resources through other interfaces, mounts, or services**. IPv6, DNS, driver options, and Desktop networking can differ from native Linux.

For strict isolation, verify network interfaces/routes, egress behavior, firewalls, and service access controls. Never use `network_mode: host` as a quick workaround for application DNS issues.

## 12. Linux Privileges, `security_opt`, Rootless, and Windows Containers

### 12.1. Linux-Specific Options Cannot Be Assumed Across All OSes

```yaml
services:
  api:
    image: python:3.12-alpine
    user: "65534:65534"
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    read_only: true
    pids_limit: 128
```

These properties relate to Linux process/security/container isolation when running Linux containers. Docker Engine, kernel, rootless mode, and host security profiles govern the details. In Windows containers, Linux capabilities, seccomp, and certain path/process semantics **have no direct equivalent**.

### 12.2. Inspect Outcomes, Not Just YAML Keys

For a created Linux container:

```bash
docker inspect --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}} pid_limit={{.HostConfig.PidsLimit}}' \
  CONTAINER_ID
```

Verify against specific security requirements:

- What UID/GID does the process actually run under?
- With a read-only rootfs, which mounts remain writable?
- Were `cap_add`/`cap_drop` and `security_opt` applied to the exact container?
- Do rootless/user namespaces affect source file/device permissions?
- Are host SELinux/AppArmor/seccomp profiles enabled and enforced?

**Important:** Mounting the Docker socket `/var/run/docker.sock` into a workload (even read-only) can grant control over the Docker API if socket permissions allow. Never mount the socket to work around builder/CI limits without reviewing privileges.

### 12.3. `privileged: true` Is Not an All-Purpose Fix Switch

If a service fails with `Permission denied` on Docker Desktop or Linux, enabling `privileged` introduces severe risks while still **failing to fix** missing source paths, wrong network routing, or wrong image architectures. Diagnose the cause via logs/inspect, then grant least privilege.

## 13. Image OS/Architecture, `platform`, and Emulation

### 13.1. Same Tag Can Pick Different Images by Architecture

```text
python:3.12-alpine (manifest/index)
  |
  +-- linux/amd64 -> manifest and image config for x86_64
  |
  +-- linux/arm64 -> manifest and image config for ARM64
```

An x86_64 Linux server and an Apple Silicon Mac can pull **the same tag** while selecting two platform-specific manifests. Local image IDs may differ despite sharing the same release index digest. Never take differing IDs as proof one machine built wrongly.

### 13.2. Confirm Platform Support

```bash
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}}'
docker buildx imagetools inspect python:3.12-alpine
```

`imagetools inspect` reads registry manifests when Buildx/network/registry access exists; platform availability depends on the publisher. For a local image:

```bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' python:3.12-alpine
```

`docker image inspect` reports the local image's platform, **not every manifest under that tag on the registry**.

### 13.3. `platform: linux/amd64` Is Conditional

```yaml
services:
  api:
    image: example/api:release
    platform: linux/amd64
```

On ARM64, this line may require suitable emulation, carrying performance/compatibility constraints. Without emulation or compatible images/binaries, containers may fail with `exec format error` or manifest resolution errors.

Do not force `platform` across an entire project to patch a single image. Prefer multi-platform images tested on every supported architecture. For production, verify **image digest/index, per-platform manifests, and runtime behavior**.

### 13.4. Buildx and the Compose Build Specification

`build` describes build inputs, yet executing multi-arch builds, caching, build-time secrets, or attestations depends on BuildKit/Buildx, versions, and builders. A runner supporting `docker compose build` does not automatically possess the capability to push multi-platform image indexes.

When deployments only need approved images, prefer `image: repo@sha256:...` and omit `build` from production Compose models. Never rebuild differently per environment assuming staging builds prove production artifacts.

## 14. `build`, `pull_policy`, and `develop.watch`: Syntax Does Not Guarantee Workflow

### 14.1. `image` and `build` Serve Different Stages

```yaml
services:
  api:
    build:
      context: .
    image: local/api:dev
```

Suitable for local development, yet if staging/prod pipelines run `docker compose up --build` from varying sources, artifacts can diverge. An `image` tag does not turn a build into an immutable artifact.

### 14.2. `--no-build` Does Not Forbid Pulls

| Command | Primary meaning | What it does not prove |
|---|---|---|
| `docker compose build` | Builds images from `build` when configured | Image is tested/approved |
| `docker compose up --build` | Requests build before starting | Matches staging/prod digest |
| `docker compose up --no-build` | Skips building service images during `up` | No image pull occurred, or tag stayed unchanged |
| `docker compose pull` | Pulls images from registry per model | Image passed security approval |
| `docker compose config --images` | Prints effective image references | Running container matches exact digest |

`pull_policy` offers options per Compose Specification/implementation to control pull timing, yet **does not turn mutable tags into immutable ones**. When exact artifacts are required, lock by approved registry digest and verify at runtime.

### 14.3. Compose Watch Depends on Version and Dev Workflow

`develop.watch` and `docker compose watch` sync/rebuild source in development when supported by the Compose V2 implementation. Version, file-sharing/backend, rules/actions, and process reloading still require verification.

Conceptual example:

```yaml
services:
  api:
    build: .
    develop:
      watch:
        - action: sync
          path: ./src
          target: /app/src
        - action: rebuild
          path: ./Dockerfile
```

This is a **fragment** needing a real Dockerfile/source. Never use it as a production artifact-distribution mechanism or assume every Compose-compatible implementation supports Watch.

## 15. `restart`, Stop Behavior, Health, and Schedulers

### 15.1. Docker Restart Policies Belong to the Daemon's Container

```yaml
services:
  api:
    image: example/api:demo
    restart: unless-stopped
    stop_grace_period: 30s
```

`restart: unless-stopped` is enforced by Docker Engine on its active host/daemon. It cannot move a container to host B if host A loses power. `stop_grace_period` sets the wait window when stopping a process; the app still must handle `SIGTERM`/shutdown cleanly.

`healthcheck` evaluates container health, yet Docker restart policies **do not by default restart containers solely for being unhealthy**. Never equate running, healthy, and ready states.

### 15.2. Scaling on One Daemon Differs from Multi-Node Orchestration

```bash
docker compose up -d --scale worker=3
```

When a service supports scaling (no fixed `container_name` or host-port conflict), Docker Compose can launch three containers **on the same Docker Engine**. This command does not provide:

- Multi-node scheduling and host-failure rescheduling.
- Autoscaling by CPU/RPS/queue depth.
- Rolling updates with cross-host availability budgets/traffic splitting.
- Data replication for databases/volumes.

### 15.3. Read Docs for **the Exact Deployment Command**

`docker compose up` uses the Compose V2 implementation targeting Docker Engine. `docker stack deploy` uses **Swarm mode** with a different feature set and semantics; certain keys like `depends_on` are not used for Compose-style startup ordering. Kubernetes also does not natively read full Compose files as a deployment contract.

**Never say "Docker supports this feature" without specifying local Docker Compose V2, Swarm, Kubernetes, or which backend.**

## 16. Safe Lab: Observing from Model to Runtime

### 16.1. Lab Objectives

The lab uses two services, `web` and `probe`, **with no database, data volumes, bind mounts, secrets, Docker socket, or privileged mode**:

- `web`: Python HTTP API returning JSON at `/facts` and `/ready`. Includes `healthcheck`, `mem_limit: 128m`, non-root UID, read-only rootfs, cap-drop, and loopback port.
- `probe`: one-shot job under profile `check`, using `depends_on: condition: service_healthy` and calling the API via service DNS `web:8000`.

The goal is collecting **five types of evidence**: Compose parses the model, Docker creates containers, resource/security fields are accepted, healthcheck reaches healthy, and the probe's request succeeds. If a host/backend lacks support for an attribute, the lab pinpoints **which layer failed**.

The lab **does not trigger OOM kills**, intentionally use host networking, delete volumes, or touch remote production. Any unsupported flag/attribute is a fact to record, **not an invitation to enable `privileged` or tweak kernels on shared machines**.

### 16.2. Directory Structure and Setup

```text
compose-support-contract-lab/
  compose.yaml
```

**Bash** on Linux/macOS/WSL:

```bash
mkdir -p compose-support-contract-lab
cd compose-support-contract-lab
```

**PowerShell** on Windows:

```powershell
New-Item -ItemType Directory -Force compose-support-contract-lab
Set-Location compose-support-contract-lab
```

Create only `compose.yaml` in this new lab folder. Other examples in this lesson using `example/...` images are **illustrative fragments**, not files to run alongside the lab.

### 16.3. Complete `compose.yaml` File

```yaml
name: compose-support-contract-lab

services:
  web:
    image: python:3.12-alpine
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    mem_limit: 128m
    environment:
      LAB_LABEL: "${LAB_LABEL:-local}"
    command:
      - python
      - -B
      - -u
      - -c
      - |
        import json
        import os
        import platform
        import socket
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/ready":
                    payload = {"ready": True}
                elif self.path == "/facts":
                    payload = {
                        "service": "web",
                        "container_os": platform.system(),
                        "architecture": platform.machine(),
                        "uid": os.getuid(),
                        "container_host": socket.gethostname(),
                        "label": os.environ.get("LAB_LABEL", "missing"),
                    }
                else:
                    self.send_error(404, "Not Found")
                    return
                data = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        print("WEB_READY", flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    healthcheck:
      test:
        - CMD
        - python
        - -B
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 3s
    ports:
      - "127.0.0.1:${LAB_PORT:-18109}:8000"
    restart: "no"
    stop_grace_period: 10s

  probe:
    image: python:3.12-alpine
    profiles: ["check"]
    user: "65534:65534"
    read_only: true
    cap_drop: [ALL]
    depends_on:
      web:
        condition: service_healthy
    command:
      - python
      - -B
      - -c
      - |
        import json
        import urllib.request

        with urllib.request.urlopen("http://web:8000/facts", timeout=5) as res:
            facts = json.load(res)
        assert facts["service"] == "web", facts
        assert facts["container_os"] == "Linux", facts
        assert facts["uid"] == 65534, facts
        print("PROBE_PASS", json.dumps(facts), flush=True)
    restart: "no"
```

**Design intent:**

| Configuration | What the lab observes |
|---|---|
| `image: python:3.12-alpine` | Can a platform-compatible Linux image be pulled/run? |
| `healthcheck` on `web` | Does runtime store and execute probes to `/ready`? |
| `depends_on.service_healthy` on `probe` | Does Compose wait for dependency healthy on one-shot jobs? |
| `profiles: [check]` | Optional job excluded from default `up web` |
| `user`, `read_only`, `cap_drop` | Process permissions/`HostConfig` on Linux runtime |
| `mem_limit: 128m` | Does runtime receive the expected hard memory limit? |
| `ports: 127.0.0.1:...` | Host port publishing and bridge networking/forwarding |
| `LAB_LABEL` | Interpolated runtime env; changing model vs applying runtime are separate steps |

The container has no writable bind mounts or volumes. Python runs with `-B` to avoid writing `__pycache__`, and the HTTP server only replies and logs to stdout. No isolation-breaking options like `privileged`, `pid: host`, or Docker socket are declared.

## 17. Running the Lab in Verification Order, Not Just One `up`

### 17.1. Step 1 — Engine/Compose Preflight

```bash
docker context show
docker compose version
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}} Name={{.Name}}'
docker compose -p support-contract-lab -f compose.yaml config --quiet
docker compose -p support-contract-lab -f compose.yaml config --services
docker compose -p support-contract-lab -f compose.yaml config --profiles
```

GO conditions: `OSType=linux`, permitted local/Desktop test daemon, model parses cleanly, `config --profiles` lists `check`, and current Compose V2 supports the lab's fields. If anything reports unknown/unsupported or wrong backend, **stop before running** and record the failing version/field.

For the expected example of `label: local` and host port 18109, check that the shell does **not already export** `LAB_LABEL`/`LAB_PORT` overriding defaults. In a lab-dedicated terminal, you can run `unset LAB_LABEL LAB_PORT` (Bash) or `Remove-Item Env:LAB_LABEL, Env:LAB_PORT -ErrorAction SilentlyContinue` (PowerShell). The new lab folder should also have no stray `.env` file. If intentionally keeping set variables, inspect the resolved model and use **effective values**, not claiming defaults still apply.

Do not assume `--services` by default lists every optional service as one that will start: factor in active profiles. And `config --profiles` **lists declared profile names**, not proving they are enabled.

### 17.2. Step 2 — Start Only Service `web`

```bash
docker compose -p support-contract-lab -f compose.yaml up -d web
docker compose -p support-contract-lab -f compose.yaml ps -a
docker compose -p support-contract-lab -f compose.yaml logs --no-color --tail=30 web
```

Expect one running `web` container logging `WEB_READY`. Initially health status may show `starting`; re-check `ps` until `healthy`. If port 18109 is busy, change the **loopback host port** via `LAB_PORT` and use that exact port for HTTP calls; never switch to `0.0.0.0` as a workaround.

**Bash:** `export LAB_PORT=18110`; **PowerShell:** `$env:LAB_PORT = "18110"`. When changing variables after container creation, run `up` so Compose evaluates recreating against the new model; `restart` alone does not apply new port mappings.

### 17.3. Step 3 — Check the API from the Docker Host

**Bash/Linux/macOS/WSL:**

```bash
curl -fsS http://127.0.0.1:18109/ready
curl -fsS http://127.0.0.1:18109/facts
```

**PowerShell:**

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18109/ready"
Invoke-RestMethod -Uri "http://127.0.0.1:18109/facts"
```

Example `/facts` response (hostname/architecture vary by environment):

```json
{
  "service": "web",
  "container_os": "Linux",
  "architecture": "x86_64",
  "uid": 65534,
  "container_host": "<container-id>",
  "label": "local"
}
```

In Docker Desktop Linux mode, `container_os` still typically reads `Linux`. On Apple Silicon, architecture may be `aarch64`. If the context is a remote Docker daemon, the laptop's `127.0.0.1` is **not** the remote endpoint; that is why the lab requires a local/Desktop context.

### 17.4. Step 4 — Run the Optional Probe and Prove Service DNS

```bash
docker compose -p support-contract-lab -f compose.yaml --profile check run --rm probe
```

Expected:

```text
PROBE_PASS {"service": "web", "container_os": "Linux", ...}
```

Probe calls `http://web:8000` **inside the Compose network**; it uses neither host port 18109 nor `localhost` to reach `web`. It declares `depends_on: condition: service_healthy`, so a supporting Compose implementation checks the dependency's status before starting `probe` per the model.

**Scope of evidence:** Because `web` was already healthy from Step 2, one passing probe **proves connectivity and the active path**, yet does not by itself prove Compose **actually waited** when the dependency started unhealthy. To prove startup gating under harder conditions, design an isolated, controlled fault/delay test with timestamps; never induce failures on a shared host.

`run --rm` deletes the one-shot container on completion without deleting `web`. If commands/healthchecks are unsupported or fail, record the error before cleaning up.

### 17.5. Step 5 — Inspect Runtime: Compare Fields Against Intent

**Bash:**

```bash
cid="$(docker compose -p support-contract-lab -f compose.yaml ps -q web)"
test -n "$cid"

docker inspect --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}} hard_memory_bytes={{.HostConfig.Memory}}' \
  "$cid"

docker inspect --format '{{json .HostConfig.PortBindings}}' "$cid"
docker inspect --format '{{json .State.Health}}' "$cid"
docker stats --no-stream "$cid"
```

**PowerShell:**

```powershell
$cid = docker compose -p support-contract-lab -f compose.yaml ps -q web
docker inspect --format 'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}} hard_memory_bytes={{.HostConfig.Memory}}' $cid
docker inspect --format '{{json .HostConfig.PortBindings}}' $cid
docker inspect --format '{{json .State.Health}}' $cid
docker stats --no-stream $cid
```

On a Linux Docker Engine supporting resource constraints, expect:

```text
user=65534:65534 readonly=true privileged=false hard_memory_bytes=134217728
```

`134217728 bytes = 128 MiB`. If `HostConfig.Memory=0` or another value appears, **hard limit enforcement is not confirmed**. Inspect warnings, daemon/kernel/Compose versions, and cgroups. `docker stats` shows **instantaneous usage**, not sole evidence of OOMs or peak usage.

Health output typically shows `Status: healthy` after the probe passes. If `Health` is absent/null, check how the image/runtime/Compose created the container; never assume an app is "healthy" solely because host HTTP returns 200.

### 17.6. Step 6 — Distinguish Model Changes from Runtime Changes

Without secrets, change only one non-sensitive lab label:

**Bash:**

```bash
export LAB_LABEL=reviewed
docker compose -p support-contract-lab -f compose.yaml config --quiet
docker compose -p support-contract-lab -f compose.yaml restart web
curl -fsS http://127.0.0.1:18109/facts
```

**PowerShell:**

```powershell
$env:LAB_LABEL = "reviewed"
docker compose -p support-contract-lab -f compose.yaml config --quiet
docker compose -p support-contract-lab -f compose.yaml restart web
Invoke-RestMethod -Uri "http://127.0.0.1:18109/facts"
```

Expect the label inside the container **to remain `local`** after `restart` because Compose normally restarts **the existing container**, without recreating it from the new environment. Wait for `web` to become healthy if querying immediately after restart fails.

If you changed `LAB_PORT` from the default in Step 2, replace 18109 in this step with your published port. When analyzing results, use `docker inspect` to avoid confusing a CLI variable change with the running container's configuration.

To apply the model change, run:

```bash
docker compose -p support-contract-lab -f compose.yaml up -d web
```

Compose can recreate the container because its service configuration changed. Query `/facts` again; expect `label: reviewed`. This demonstrates why **a changed `docker compose config` does not prove the runtime is already running the new config**.

### 17.7. Step 7 — Scoped Lab Cleanup Without Deleting External Resources

```bash
docker compose -p support-contract-lab -f compose.yaml down
docker compose -p support-contract-lab -f compose.yaml ps -a
```

This keeps the `image` in local cache unless Docker prunes it and leaves the learning directory intact on the host. The lab creates no named volumes. Never run `docker system prune`, `down -v` on real stacks, or alter Docker Desktop resource settings just to "make an exercise pass."

## 18. Recording Support Evidence per Platform

### 18.1. Sample Evidence Table to Fill Out

| Property/requirement | Model evidence | Runtime evidence | Interpretation |
|---|---|---|---|
| `healthcheck` | `config` has `healthcheck.test` | `inspect .State.Health` | Created and has status; still needs business-readiness tests |
| `depends_on.service_healthy` | Resolved dependency model | Startup/probe timeline | One PASS probe alone cannot prove all wait scenarios |
| `mem_limit: 128m` | Resolved `mem_limit` | `HostConfig.Memory=134217728` + cgroups if needed | Container received hard limit per HostConfig |
| `read_only: true` | Resolved `read_only` | `ReadonlyRootfs=true` and mounts | Rootfs is read-only, yet individual mounts must be checked separately |
| `user: 65534` | Resolved `user` | `Config.User`, `id` if available | Process identity configured; file permissions still need checking |
| Loopback `ports` | Resolved `host_ip`/published port | `PortBindings` + request/firewall | Host endpoint works per backend |
| `profiles: [check]` | `config --profiles` | Optional probe runs only when selected | Profiles alone provide no security isolation |
| `LAB_LABEL` | Post-interpolation model | HTTP `/facts` after recreate | Model changes must be applied to runtime |

### 18.2. Repeat Checks Across Other Systems

Keep **the exact same Git commit/Compose model** and collect separate evidence for:

- Local/production-like Linux Engine.
- Docker Desktop macOS on Intel or Apple Silicon.
- Docker Desktop Windows Linux containers backend.
- WSL2 Docker integration if the team uses WSL.
- Linux CI runners, Docker-in-Docker, or remote Docker daemons.
- Swarm/managed orchestration if using a **different deployment tool**.

Do not run labs on hosts without authorization. Collect evidence from authorized operators or run inside a test environment.

### 18.3. Which Differences Are Acceptable?

| Difference | Acceptable when | Must investigate when |
|---|---|---|
| `architecture=x86_64` vs `aarch64` | Multi-platform image and tests pass on both | Binary/native dependency supports only one platform |
| Bind source path displays differently | Right workspace, read-only, equivalent data | Source empty/wrong location/wrong permissions |
| Daemon reports different CPU/RAM | Resource budget suffices for goal | Missing hard limits or OOM breaks tests |
| Different port-forwarding mechanics | Intended endpoint reachable and policy intact | Unexpected public ports or wrong remote endpoint |
| Different probe timestamps/hostnames | Normal runtime variance | Code relies on fixed hostnames or skewed clocks |
| `HostConfig.Memory` mismatch | Only when that property is **not mandatory** and has clear fallback | Mandatory memory limit for workload isolation |

**Never lower acceptance criteria after seeing a test fail.** If a mandatory requirement is unsupported by a backend, record NO-GO or choose a different architecture.

## 19. Integrating the Support Contract with CI/CD

### 19.1. Version and Backend Gates

A pipeline can follow:

```text
Checkout release commit + approved Compose files
                 |
                 v
Record Compose/Engine versions, context, platform
                 |
                 v
Verify required features / version gates
                 |
                 v
Compose config --quiet + resolved model policy
                 |
            +----+----+
            |         |
          FAIL       PASS
            |         |
          NO-GO       v
                 Deploy to target-backend sandbox
                      |
                      v
                  Inspect runtime
                      |
                      v
                  Behavior tests
                      |
                +-----+-----+
                |           |
             FAIL         PASS
                |           |
               NO-GO     Approve/Promote
```

A config gate does not replace a runtime gate. If staging/production differs in architecture, Docker version, or security profile, test on the real target platform before promoting.

### 19.2. Minimal Guard Example on a Linux Runner

```bash
#!/usr/bin/env bash
set -euo pipefail

# Run only in an authorized pipeline/daemon.
test "$(docker info --format '{{.OSType}}')" = "linux" || {
  echo "NO-GO: Linux containers required" >&2
  exit 2
}

docker compose -p support-contract-ci -f compose.yaml config --quiet
docker compose -p support-contract-ci -f compose.yaml up -d web

# Gather evidence without printing the full environment.
cid="$(docker compose -p support-contract-ci -f compose.yaml ps -q web)"
test -n "$cid"
docker inspect --format '{{.HostConfig.Memory}}' "$cid"
```

This is a **guard snippet inside a controlled pipeline**, not a standalone lab script. In real CI, also include:

- A `trap` to clean up the project even if tests fail/abort, preserving exit codes.
- Timeouts waiting for healthchecks/tests to finish.
- Failing when `HostConfig` values violate policy (e.g. memory bytes).
- Unique project names per job to prevent host-port collisions.
- Never giving build/test runners access to a production Docker daemon.
- Never enabling `privileged`/host networking to bypass limitations.

### 19.3. Comparing Version Strings Alone Is Insufficient

`Docker Compose vX.Y` helps gate features, yet a capability can also require:

- A newer Docker Engine API.
- Specific Linux kernel/cgroup controllers.
- BuildKit/buildx plugins or image platform manifests.
- Enabled Docker Desktop backend features.
- Daemon privileges and host policies.

**Sensible order:** version/docs → model → runtime inspect → behavior tests. If a required safety control cannot be proven by the backend, never declare PASS simply because a version number looks "new enough."

## 20. Common Errors When Misjudging Support Scope

| Symptom | Wrong assumption | Verification action |
|---|---|---|
| `config --quiet` PASSES yet resource limit absent | "Parser PASS = kernel limit active" | `HostConfig.Memory`, cgroups, Engine/controller docs |
| `deploy.resources` present yet container ignores expectations | "Every backend handles `deploy` identically" | Read implementation docs + `HostConfig` |
| `depends_on` present yet app errors on DB | "Container started = DB ready" | Healthchecks, SQL readiness, app retries |
| Dependent app fails after DB restarts | "`depends_on` auto-reconnects at runtime" | App connection/retry code, lifecycle semantics |
| `unhealthy` container fails to restart | "Healthcheck triggers restart policy" | `State.Health`, exit status, and restart policy docs |
| `service_completed_successfully` unrecognized | "Every Compose release has this condition" | Version/Compose Specification, CLI behavior |
| `required: false` does nothing | "Feature has no version gate" | Docs/release notes for exact Compose version |
| `config --profiles` lists `debug` yet it doesn't run | "Listed profile means active" | `--profile`/service invocation targeting |
| Secret file mounted with wrong mode/UID | "`uid`/`gid`/`mode` always enforced identically" | Local file-backed config/secret docs, `stat` inside container |
| `external` volume missing | "Compose auto-creates external resources" | List/inspect volume/network on exact daemon |
| Empty bind source in DinD CI | "Job container and daemon share filesystem" | Exact daemon path, shared workspace, long syntax |
| Mac/Windows mounts slow or miss files | "Desktop filesystem = native Linux" | Desktop sharing, WSL paths, runtime `.Mounts` |
| Container fails pull on Apple Silicon | "Every tag ships an ARM64 image" | Registry manifests/platforms, emulation support |
| `host.docker.internal` fails on Linux | "Desktop name exists on every Engine" | `extra_hosts`/host-gateway and network/firewall |
| `network_mode: host` differs on Desktop | "Host mode is identical across all OSes" | Engine/Desktop docs and feature enablement |
| Port runs on remote daemon yet laptop can't connect | "CLI localhost = daemon localhost" | Docker context/host, SSH tunnel/firewall |
| Rootfs read-only yet app writes | "`read_only` applies to all mounts" | `HostConfig.ReadonlyRootfs` and each `RW` mount |
| `restart` ignores new environment | "restart = recreate/re-resolve model" | Use `up` with new config, inspect runtime |
| `--scale` creates 3 containers on 1 host | "Multi-host HA achieved" | Host/node placement and failure domains |
| `docker stack deploy` ignores Compose behaviors | "Every Docker tool shares identical semantics" | Swarm-specific docs/support contract |
| CI passes yet prod fails due to OS | "Linux/Windows containers are interchangeable" | `docker info OSType`, image/platform, and commands |
| Build/Watch flag reports unknown | "Online docs = already installed on my machine" | Compose V2 version/help/upgrade plan |

## 21. When to Redesign Instead of Forcing Support

### 21.1. Never Solve Limitations by Weakening Security

If a mounted file cannot be read, never default to `privileged: true` or mounting `/var/run/docker.sock`. If Docker Desktop does not run host networking like Linux, do not open every host port. If cgroup memory controllers are missing, never drop hard limits in multi-tenant CI without risk evaluation.

The right response is **picking a requirement-equivalent fallback** or changing backends:

| Requirement | When original feature falls short | Direction to consider |
|---|---|---|
| Host-path-independent config files | Bind path missing/differs on daemon | Config/secret provisioning; bake non-secret configs into image |
| Portable persistent data | Local named volume exists only on host A | Storage/DB replication or backup/restore |
| Mandatory CPU/RAM enforcement | Runtime lacks cgroup limit enforcement | Switch to runner/host/backend with supporting controllers |
| Health-aware rollouts | Compose startup ordering is insufficient | App retries/readiness + appropriate LB/controller |
| Multi-host HA | Single-daemon Compose does not reschedule | Orchestrator/managed platform and data-plane HA |
| Native architecture | Image is amd64-only on arm64 host | Build/publish multi-platform; test ARM64 |
| Cross-Desktop/CI dev hot reload | Bind sharing watchers lag | Compose Watch, sync, image-based tests |
| Secret rotation and auditing | Local Compose file secrets fall short | Secret manager with IAM/rotation/monitoring |
| Privileged host integration | Docker socket or host networking too risky | Isolated agent/builder with narrow privileges |

### 21.2. Do Not Force Every Environment to Be Byte-Identical

A Linux production server, an Apple Silicon Mac laptop, and a Windows WSL dev host **do not need** identical file paths, identical local image config IDs, or identical VM memory limits. They must satisfy **key behavioral contracts**: working APIs, protected data, effective security controls, adequate resource limits, passing tests, and traceable release artifacts.

Intentional differences must be **documented and tested**, never hidden behind unreviewed overrides.

## 22. Handover Checklist for a Compose Model with Clear Support Boundaries

- [ ] Clearly distinguish **Compose Specification**, **Docker Compose V2 implementation**, and **Docker Engine runtime**.
- [ ] Recorded Docker Compose version, Engine version, Docker context, `OSType`, and architecture.
- [ ] Do not infer feature sets from the top-level `version:` YAML key; it does not replace checking the implementation.
- [ ] Read docs for **the exact deployment command**: `docker compose up`, `docker stack deploy`, or another orchestrator.
- [ ] Verified feature-specific version requirements rather than assuming latest online docs apply to older CLIs.
- [ ] Confirmed `-f` files in exact order, `--env-file`, shell vars, profiles, and project name.
- [ ] Distinguished `config --quiet` parse PASS from runtime enforcement.
- [ ] Know not to print `config --environment` or full resolved JSON containing secrets to public CI logs.
- [ ] Verified `deploy.resources`/`mem_limit`/`cpus` and effective cgroups on target.
- [ ] Do not treat `mem_reservation` as pre-allocated RAM.
- [ ] Checked `depends_on`, healthchecks, init job completion, and app reconnection independently.
- [ ] Do not expect `unhealthy` to trigger Docker restarts by default.
- [ ] Know profiles only select services and are not security boundaries.
- [ ] Verified sources/ownership/lifecycles of configs, secrets, and external resources.
- [ ] Do not assume file-backed config `uid`/`gid`/`mode` are enforced identically across all backends.
- [ ] Do not confuse a host bind path with files uploaded from Docker CLI to the daemon.
- [ ] Checked mount source/target/RW and Desktop file sharing/SELinux where applicable.
- [ ] Distinguished container/host ports and Docker Desktop/remote context networking.
- [ ] Do not rely on `host.docker.internal` or `network_mode: host` behaving identically across OSes.
- [ ] Verified Linux/Windows containers mode and matching `amd64`/`arm64` images.
- [ ] Understand build/pull/watch carry separate implementation, builder, registry, and version prerequisites.
- [ ] Do not treat `--no-build` as proof an image is approved.
- [ ] Distinguished container restarts/local scaling from multi-host rescheduling.
- [ ] Built a **SUPPORTED/CONDITIONAL/UNKNOWN/NOT SUPPORTED** table with matching evidence.
- [ ] Used safe labs/canaries on the right platform without destructive testing on shared hosts.
- [ ] Compared runtime inspect/behavior against goals and documented exceptions, fallbacks, or NO-GOs.
- [ ] Assigned an owner responsible for re-verifying after Compose/Engine/Desktop upgrades.

**Self-Check Questions**

1. Why does `docker compose config --quiet` PASSING not prove `mem_limit` is enforced by the kernel?
2. How do the Compose Specification and the Docker Compose V2 implementation differ?
3. What causes an attribute understood by the CLI to fail to execute as expected at runtime?
4. Why must `docker compose up` and `docker stack deploy` be distinguished?
5. Is `version: "3"` in Compose YAML enough to prove which features work?
6. How does `mem_reservation` differ from hard limits and scheduler placement requests?
7. Does `depends_on: condition: service_healthy` guarantee the app reconnects if the DB dies?
8. When is `service_completed_successfully` used? What support conditions must be checked?
9. Why does `config --profiles` listing `debug` not prove `debug` is running?
10. Are local Compose `secrets` automatically a centrally encrypted and rotated secret manager?
11. Why must `uid`/`gid`/`mode` on file-backed configs be verified at runtime?
12. Why does the laptop's `./fixtures` not automatically exist on a remote Docker daemon?
13. Is `host.docker.internal` automatically provided on every Linux Engine?
14. How can `network_mode: host` on Docker Desktop differ from native Linux?
15. Why can an image for Apple Silicon have a different local image ID than Linux amd64?
16. Why does `read_only: true` not mean every bind/named volume is read-only?
17. If you change `LAB_LABEL` and run only `docker compose restart`, what stays unchanged?
18. In the lab, what level of configuration does `HostConfig.Memory=134217728` prove? What else must be checked for strict enforcement?
19. Why does a single `PROBE_PASS` not automatically prove startup gating across all dependency states?
20. If a mandatory feature is `UNKNOWN` on the production backend, what is the safe decision?

## 23. Official References and Conclusion

- [Compose Specification — Overview](https://docs.docker.com/reference/compose-file/)
- [Compose Specification — Services](https://docs.docker.com/reference/compose-file/services/)
- [Compose Specification — Deploy](https://docs.docker.com/reference/compose-file/deploy/)
- [Compose Specification — Build](https://docs.docker.com/reference/compose-file/build/)
- [Compose Specification — Develop](https://docs.docker.com/reference/compose-file/develop/)
- [Compose Specification — Profiles](https://docs.docker.com/reference/compose-file/profiles/)
- [Compose Specification — Configs](https://docs.docker.com/reference/compose-file/configs/)
- [Compose Specification — Secrets](https://docs.docker.com/reference/compose-file/secrets/)
- [Compose Specification — Merge](https://docs.docker.com/reference/compose-file/merge/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Compose — Profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Compose — Watch](https://docs.docker.com/compose/how-tos/file-watch/)
- [Docker Compose — Production](https://docs.docker.com/compose/how-tos/production/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Engine — Host networking](https://docs.docker.com/engine/network/drivers/host/)
- [Docker Engine — Security](https://docs.docker.com/engine/security/)
- [Docker Engine — Swarm stack deploy](https://docs.docker.com/engine/swarm/stack-deploy/)
- [Docker Desktop — Networking](https://docs.docker.com/desktop/features/networking/)
- [Docker Desktop — WSL 2](https://docs.docker.com/desktop/features/wsl/)
- [Docker Build — Multi-platform](https://docs.docker.com/build/building/multi-platform/)
- [Docker CLI — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker CLI — docker info](https://docs.docker.com/reference/cli/docker/system/info/)
- [Compose Specification source](https://github.com/compose-spec/compose-spec)

**Remember:** An attribute "being in YAML" is merely a **declaration**. Knowing whether it works requires cross-checking **specification → implementation/version → backend/kernel/driver → runtime and application behavior**. `docker compose config --quiet` catches model errors yet does not replace `docker inspect`, cgroup/network/filesystem checks, and smoke tests. For mandatory controls covering resources, security, secrets, data, or high availability, **insufficient evidence means NO-GO**, never a reason to assume every platform behaves identically.
