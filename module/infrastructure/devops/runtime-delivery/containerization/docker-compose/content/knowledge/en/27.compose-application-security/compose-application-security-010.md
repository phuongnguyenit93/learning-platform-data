# Reviewing Effective Configuration Before Using in Critical Environments

> **Chapter:** Compose Application Security  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and run multi-container applications with services, networks, volumes, environment variables, and healthchecks; practicing reproducible dev or integration testing stacks, handling dependencies, secrets, persistent data, and runtime incidents.

A `compose.yaml` file can look safe on its own: the app runs as non-root, publishes ports only on `127.0.0.1`, uses a read-only root filesystem, and mounts no Docker socket. Yet during deployment, the pipeline passes `-f compose.release.yaml`, enables the `debug` profile, or supplies different environment variables. **The effective configuration Docker Compose actually uses** can differ dramatically from the base file: a new port is published on all interfaces, `privileged` appears in an optional service, or a bind mount points to an unintended host path.

In critical environments—production, staging holding sensitive data, CI on shared runners, or machines integrated with internal services—**never approve a deployment merely because one YAML file looks clean**. Review the **merged and interpolated Compose model**, verify assumptions about networking, processes, filesystems, images, secrets, data, and resources, and then confirm Docker Engine **actually created containers with the expected parameters**.

This lesson presents a repeatable review workflow, a risk-category checklist, before/after merge comparisons, and a **safe lab** featuring a JSON policy checker. The lab deliberately creates a risky override file **solely for static config checking**, never launching it.

## 1. Objectives and Review Scope

After this lesson, you will be able to:

1. Explain **effective configuration**: the model Compose builds after processing files, overrides, variable interpolation, profiles, paths, and normalization rules.
2. Run `docker compose config --quiet`, `config --services`, `config --profiles`, and `config --format json` using the **exact flag combination used at deployment**.
3. Identify security changes caused by multiple `-f` files, shell/`.env`/`--env-file` variables, profiles, and special merge rules.
4. Audit `ports`, networks, `network_mode`, `privileged`, `user`, `cap_add`/`cap_drop`, `security_opt`, `read_only`, `volumes`, and Docker socket mounts.
5. Distinguish **real secrets** from environment variables/`.env` and host secret mounts; avoid leaking credentials when exporting config for checks.
6. Review risks across images/tags/digests, build contexts, dependencies, healthchecks, restart policies, resource limits, persistent data, and external resources.
7. Use a minimal **policy gate** to flag public host ports, elevated privileges, Docker socket mounts, and weakened hardening settings.
8. Understand the limits of `docker compose config`: valid YAML **does not mean** workloads are safe, images are vulnerability-free, secrets are protected, or runtime has not drifted.
9. Establish an evidence-based approval, runtime verification, and rollback workflow without exposing sensitive data.

**Prerequisites:** Running Docker Engine or Docker Desktop, Docker Compose V2. The lab uses `python:3.12-alpine` and can use Python 3 **on the host** to run the JSON policy checker; Compose CLI checks still work even without Python on the host.

```bash
docker compose version
docker version
docker context show
```

**Safety boundary:** Start **only the lab's safe base configuration** after verifying it. The override configuration containing `privileged`, the Docker socket, and public ports is provided for **static** analysis and **must never be passed to `up`**. Never use production secrets, files, or customer data as test inputs.

## 2. What Is Effective Configuration and How Does It Differ from Raw YAML?

### 2.1. One Compose Command Has Multiple Inputs

```text
Actual deployment command
  docker compose \
    --project-name <project-name> \
    --env-file <env-source> \
    -f compose.yaml \
    -f compose.release.yaml \
    --profile <profile> \
    up -d
             |
             v
  +-------------------------------+
  | Load Compose files in order   |
  | Merge maps/lists/unique items |
  | Interpolate env variables     |
  | Select profiles/services      |
  | Normalize paths/values        |
  +-------------------------------+
             |
             v
    Effective Compose Model
             |
             v
   Docker Engine creates/updates
       containers/resources
             |
             v
  Actual runtime also depends on
  images, host, kernel, perms,
  DNS, secrets, existing state
```

**Three levels to separate:**

| Level | Source of Evidence | What Can Be Concluded? |
|---|---|---|
| **Source Compose** | `compose.yaml`, overrides, templates | Author's intent; may not match what gets deployed |
| **Resolved / effective model** | `docker compose ... config` with exact args | How Compose interpreted merges and interpolation |
| **Actual runtime** | `docker inspect`, `docker compose ps`, image IDs, logs, host/network checks | How Docker Engine actually built resources and how services behave |

Never use the phrase "effective configuration" to imply it proves **every security control is enforced**. For instance, `read_only: true` in the model must still be verified on the created container; even then, writable bind mounts still allow writing to the host filesystem.

### 2.2. Same Source, Different Invocation Can Yield Different Results

These two commands **are not equivalent**:

```bash
docker compose -f compose.yaml config --quiet

docker compose \
  --env-file ./release.env \
  -f compose.yaml \
  -f compose.release.yaml \
  --profile debug \
  config --quiet
```

The second adds an env file, an override, and a profile. `release.env` and `compose.release.yaml` here are **illustrative paths**, not lab files. When reviewing a real deployment, use **the exact files, profile flags, and variables** used by the deployment pipeline.

**Caution:** `config --quiet` only checks that configuration parses and validates at Compose's level; **it is not a security scanner** and reveals nothing about image or application flaws.

## 3. First Step of Review: Pin Down the Deployment Context

Before inspecting the model, record **non-sensitive** inputs:

| Detail | Question to Answer |
|---|---|
| Docker context / daemon | Is it pointing at a test host or production? |
| Compose version | Which features, flags, and merge semantics are supported? |
| Working directory | Where do relative paths and default filenames resolve? |
| Ordered `-f` list | Are any unexpected overrides applied? |
| Project name `-p`/`COMPOSE_PROJECT_NAME` | Could it collide with another project's containers/networks/volumes? |
| Profile flags / `COMPOSE_PROFILES` | Which optional services will be selected? |
| `--env-file` / shell vars / `.env` | What feeds interpolation, and does it hold sensitive values? |
| Targeted services | Starting the full project or `up -d SERVICE` (potentially skipping dependencies)? |
| Image identifier | Which exact tag/digest is actually pulled or built? |

A low-leakage opening check sequence:

```bash
docker context show
docker compose version
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --profiles
```

**Never** blindly print the full shell environment, `.env` files, `docker compose config --environment`, or raw `docker compose config` into public CI logs: they may expose interpolated tokens or passwords. `--quiet` checks structural validity, whereas reviewing privileges, ports, and mounts requires a **filtered or protected export**.

## 4. Merging Multiple Files: Why "Safe" Values Can Change

### 4.1. Merge Rules Are Not Always "Later File Replaces Earlier File"

Compose generally **merges mappings**, replaces many scalar values with later files, and combines lists per Compose Specification rules. Certain lists like `ports` have **unique key identifiers**; items with distinct keys can coexist after merging.

Base file example:

```yaml
services:
  web:
    image: python:3.12-alpine
    read_only: true
    ports:
      - "127.0.0.1:18080:8080"
```

Override file containing only:

```yaml
services:
  web:
    read_only: false
    ports:
      - "0.0.0.0:18081:8080"
```

After merging, `read_only` becomes `false`, and the new all-interface port **is appended** rather than removing the prior loopback mapping, because their published keys differ.

Draw conclusions from **actual `docker compose -f ... -f ... config`**, never by guessing from one file's text. Specifically, never assume adding one port in an override replaces old ports.

### 4.2. Configuration Groups to Compare Post-Merge

| Group | Risk on Override | What to Compare |
|---|---|---|
| `ports` | Adds unwanted `0.0.0.0`/`::` binds | Every host IP, published port, target, protocol |
| `volumes` | Mounts writable host paths, Docker socket, or shadows targets | Source, target, type, `read_only`, `external` |
| `user` | Changes from non-root back to root | Effective value and runtime UID/GID |
| `privileged` / `cap_add` | Adds broad kernel/daemon capabilities | Full effective privilege list |
| `security_opt` | Disables seccomp or AppArmor | Final security profiles/options |
| `read_only` | Re-enables writing to root filesystem | Is rootfs still read-only? |
| `environment` | Injects debug flags, credentials, or swaps endpoints | Variable keys and sources; never print secret values |
| `networks` / `network_mode` | Attaches service to unintended networks or host | Actual networks, aliases, internal/external flags |
| `build` / `image` | Switches build context, uses mutable tags, or untrusted image | Build context, Dockerfile, image source/digest |
| `depends_on` / healthcheck | Drops gating or weakens readiness | Conditions and actual probes |
| `profiles` | Activates dangerous debug/admin/job services | Set of services selected by deploy command |

### 4.3. `!reset` and `!override` Do Not Replace Review

Compose supports special YAML tags in newer versions, such as `!reset` and `!override`, to clear or replace fields cleanly. They express intent better than implicit appending, yet **availability depends on your Docker Compose version**. `!override` requires a supporting Compose V2 release (per Compose file merging documentation); verify version support before relying on them.

In critical environments, complex overrides still require inspecting the final model. **This lab avoids `!reset`/`!override`** to prevent version-specific friction.

### 4.4. Relative Paths May Resolve Against the Base File, Not Overrides

When merging multiple files with `-f`, relative Compose paths generally resolve relative to the **base Compose file / project directory** (typically the first file), not each override's directory. This matters greatly for `build.context`, bind mounts, and `env_file`.

An override referencing `./secrets` from another directory can accidentally point to a **different file** or auto-create an empty host directory. With `docker compose -f -` or `--project-directory`, path resolution depends on invocation flags too. Always inspect normalized source paths rather than approving unexpanded relative strings.

## 5. Variable Interpolation: `.env` Can Alter Both Ports and Access

### 5.1. Distinguishing Three Variable Layers

```yaml
services:
  web:
    image: python:3.12-alpine
    ports:
      - "${WEB_BIND_IP:-127.0.0.1}:${WEB_PORT:-18080}:8080"
    environment:
      APP_MODE: "${APP_MODE:-production}"
```

`WEB_BIND_IP` and `WEB_PORT` are **interpolated by Compose** into the final port mapping. `APP_MODE` enters the container environment because `environment` declares it.

A project `.env` setting `WEB_BIND_IP=0.0.0.0` silently opens the port from loopback to every interface **without changing a single line of YAML**. Hence **reviewing raw `compose.yaml` text is never enough**.

Sources to distinguish:

- **Shell environment** invoking Compose and its interpolation precedence.
- **`.env` or `--env-file`** feeding Compose interpolation (multiple files/ordering where supported).
- **Service `environment`/`env_file`** controlling keys injected inside containers, with their own precedence rules.

CLI `--env-file` is not identical to service-level `env_file`. Auditing **interpolated values** and **variables received by the app** are two distinct checks.

### 5.2. Avoid Letting Default Values Become Your Sole Security Policy

Writing:

```yaml
ports:
  - "${WEB_BIND_IP:-127.0.0.1}:${WEB_PORT:-18080}:8080"
```

defaults local runs to loopback, yet if someone sets `WEB_BIND_IP=0.0.0.0`, the policy is still violated. For ports that must never be public, enforce a **policy gate on the resolved effective output**, not just the YAML defaults.

### 5.3. Catching Missing Variables Without Logging Secrets

For required variables:

```yaml
environment:
  APP_DATABASE_HOST: "${DB_HOST:?DB_HOST is required}"
```

`${DB_HOST:?message}` forces Compose to fail if the variable is unset or empty. That catches missing configs early, though it cannot verify DB reachability or whether the value is safe.

Never dump `docker compose config --environment` into public CI logs just to check variable existence. Validate keys or schemas inside a dedicated script that **never prints values**.

## 6. Reviewing the Network Surface: Ports, Networks, and DNS

### 6.1. `ports`: Host Bindings Are the External Doorway

```yaml
services:
  api:
    image: example/api:demo
    ports:
      - "127.0.0.1:18080:8080"
```

This is a **configuration example**, not a lab image. It publishes container port `8080` onto the **Docker host's loopback** at `18080`.

Comparison:

| Mapping | Operational Meaning | Review Note |
|---|---|---|
| `127.0.0.1:18080:8080` | Host IPv4 loopback | Suitable for some internal dev tools; still consider host/VM, SSH tunnels, local users |
| `0.0.0.0:18080:8080` | Binds all Docker host IPv4 interfaces | Accept only with approved firewall, auth, TLS, and exposure review |
| `18080:8080` | Omits bind address; may bind all interfaces per daemon/network defaults | **Must never be assumed private by default** |
| `[::1]:18080:8080` | Host IPv6 loopback (where supported) | Verify how the daemon handles IPv6 |
| `expose: ["8080"]` | Declares container port; **does not publish to host** like `ports` | Containers on the same network can still reach listening ports |

On Docker Desktop/remote daemons, `127.0.0.1` port publishing follows how the host/daemon listens and forwards traffic. It **is not an absolute security guarantee**, especially around tunnels, proxies, or specific Docker/network versions. Always test actual exposure on your target infrastructure.

### 6.2. Which Services Truly Need Published Ports?

In an API + PostgreSQL + Redis + RabbitMQ stack:

```text
Host/public client -> reverse proxy/API
                         |
              +----------+-----------+
              |          |           |
          db:5432    cache:6379  broker:5672
          (private)    (private)   (private)
```

Usually only the gateway/API needs a host endpoint or load balancer. Databases, caches, and brokers talk over Compose networks using **service name + container port**; never publish host ports just so the API can connect.

### 6.3. Networks Are Not Firewalls Against Every Risk

Check:

- Which services share each network and can talk to one another?
- Does any service use `network_mode: host`?
- Is an external network shared with another project?
- Are there colliding aliases or confusing DNS names?
- Is `internal: true` used purposefully, and tested if any feature requires Internet access?

Dedicated networks, `internal`, and profiles **do not replace** authentication, TLS, host policies, or infrastructure-level multi-tenant isolation.

## 7. Process Privileges: Root, `privileged`, Capabilities, and Security Profiles

### 7.1. `privileged: true` Must Be Blocked or Justified

```yaml
services:
  debug_agent:
    image: alpine:3.20
    profiles: ["debug"]
    privileged: true
```

This is a **risk pattern for review—do not run**. `privileged` drastically weakens container isolation and expands access to devices and the kernel. Putting a debug service behind a profile does not neutralize this risk: anyone with deploy access can activate the profile or target the service explicitly.

Practical rule: forbid `privileged: true` in ordinary workloads unless backed by formal approval, specific privilege restrictions, runner/host isolation, and extra verification.

### 7.2. `user` and UID/GID

```yaml
services:
  web:
    image: python:3.12-alpine
    user: "65534:65534"
```

Running under a non-zero UID/GID mitigates many **in-container** risks. Yet it is not complete security: that UID can still access bind-mounted files per host permissions, use available networks, and suffer application vulnerabilities.

Omitting `user` in Compose **does not necessarily mean the image runs as root** (the image's Dockerfile may set `USER`). Still, when reviewing unfamiliar images, verify the image config and **actual runtime UID inside the container**. Never assume `container_name`, app role names, or private networks imply user privileges.

### 7.3. Linux Capabilities

```yaml
services:
  web:
    image: python:3.12-alpine
    cap_drop:
      - ALL
```

`cap_drop: [ALL]` strips Linux capabilities; `cap_add` restores specific ones. Capabilities like `SYS_ADMIN` or `NET_ADMIN` vastly widen the attack surface and require strict scrutiny.

Never add all capabilities just to clear permission errors. Determine the exact operation the app needs and solve it via non-root users, unprivileged ports, or proper file permissions instead of kernel privileges.

### 7.4. `security_opt`, Seccomp, AppArmor/SELinux

Hardening example:

```yaml
security_opt:
  - "no-new-privileges:true"
```

`no-new-privileges` restricts privilege escalation across `exec` on Linux. Conversely, options like `seccomp:unconfined` or disabling OS security profiles weaken isolation and must be caught in review.

Never assume a single `security_opt` line proves seccomp, AppArmor/SELinux, and user namespaces are all active as expected. Enforcement depends on the Docker Engine, kernel, host policies, and how containers are created.

## 8. Filesystem: Read-Only Root Does Not Mean Read-Only Volumes

### 8.1. `read_only` Protects the Container Root Filesystem

```yaml
services:
  web:
    image: python:3.12-alpine
    read_only: true
    tmpfs:
      - /tmp:size=16m
```

`read_only: true` prevents runtime writes across most root filesystem paths. When temporary files are needed, mount a sized and permissioned `tmpfs`. However, this **does not** make additional volumes or mounts read-only.

### 8.2. Bind Mounts Can Permit Writes on the Host

```yaml
services:
  worker:
    image: example/worker:demo
    read_only: true
    volumes:
      - type: bind
        source: ./outputs
        target: /app/outputs
        read_only: false
```

Conceptual example. Even with a read-only rootfs, the process can write into `/app/outputs` if the mount and permissions allow. Always audit **each mount's source, target, and mode**, not just `read_only: true`.

For read-only source code or configs, prefer:

```yaml
volumes:
  - type: bind
    source: ./config
    target: /app/config
    read_only: true
    bind:
      create_host_path: false
```

`create_host_path: false` reduces the risk of Compose creating empty host directories on path typos. Never mount `/`, home directories, `~/.ssh`, or secret folders casually for debugging convenience.

### 8.3. The Docker Socket Is High Risk

**Never deploy** the pattern below without an approved security architecture:

```yaml
services:
  admin:
    image: alpine:3.20
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

Access to the Docker socket generally enables controlling the Docker daemon, spawning new containers, mounting host paths, and expanding impact beyond the current service. Mounting the socket `:ro` **does not make the Docker API read-only in control privileges**. For Docker builds/tests, use isolated runners, delegated workflows, or vetted low-privilege builders.

### 8.4. Persistent Volumes and External Resources

Review:

- Which named volumes store PostgreSQL, broker data, uploads, and secret-related state?
- Does `external: true` connect the service to a volume or network shared outside this project?
- Does a fixed `name:` cause multiple Compose projects to collide on the same resource?
- If CI runs `down --volumes`, could critical data be wiped?
- Do volumes have verified backups/restores, retention, encryption at rest, and access controls?
- Do bind mount paths resolve accurately on the Docker daemon host?

**Effective configuration** reveals mounts, yet **cannot verify** whether an existing volume is empty, has matching ownership, or has tested backups.

## 9. Secrets, Environment, and Connection Strings

### 9.1. Secrets in `environment` Do Not Become Secret Because of Their Name

```yaml
services:
  api:
    image: example/api:demo
    environment:
      DB_PASSWORD: "do-not-put-a-real-password-here"
```

Counterexample with a dummy value. Environment values show up in rendered configs, `inspect`, and container observability tools. Never put real passwords/tokens into Git, Dockerfile `ARG`/`ENV`, CLI lines, or CI logs.

### 9.2. Compose `secrets` Is a File-Provisioning Mechanism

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

Local Compose provisions secrets via supported file mounts, typically under `/run/secrets/...`. **The application must read that file** (or use an image supporting `*_FILE` variables); Compose does not automatically convert it into `DB_PASSWORD`.

Local Compose secrets **do not automatically** provide centralized encryption, rotation, IAM, or auditing like a dedicated secret manager. Host `./secrets/db_password.txt`, CI runners, and Docker operator privileges still require protection. Listing a secret solves only **Compose-level distribution**, not data-at-rest security.

### 9.3. Never Export Full Resolved Configurations Into Public Artifacts

Commands such as:

```bash
docker compose config
docker compose config --format json
docker compose config --environment
docker inspect CONTAINER_ID
```

can contain environment variables, secret paths, internal addresses, and sensitive operational details. Run them only on authorized terminals/runners and **filter or redact** before storing or sharing.

Piping `config --format json` straight into a policy script avoids **printing** values to the console, yet the script still handles sensitive content **in memory**. Never forward raw data externally or dump the entire JSON on parser failures.

### 9.4. Review Credential Lifecycle, Not Just Storage

- Which credentials are initialized **on first run** by DB/broker images, and does an existing volume alter bootstrap expectations?
- Do roles hold only required privileges without excess admin rights?
- Do apps/workers use dedicated identities instead of reusing superusers?
- Are TLS certs/CAs validated, and is verification ever disabled in critical environments?
- How are secrets rotated/revoked, and do services reload via restart or live reload?
- Can CI/job logs, crash dumps, or error messages expose secrets?

A clean-looking config can still connect to the **wrong database** or use expired credentials; verify runtime behavior and rotation runbooks.

## 10. Images, Build Context, and Software Supply Chain

### 10.1. Image Tags Are Not Immutable Identifiers

```yaml
services:
  web:
    image: example/web:latest
```

`:latest` or any mutable tag can move to a different image over time; subsequent `pull`s can fetch different artifacts without any YAML change. For critical environments, evaluate:

1. Pulling from trusted, managed registries.
2. Recording **digests** and provenance/signatures per organizational supply-chain policy.
3. Vulnerability scanning and scheduled patch updates.
4. Reviewing default image user, entrypoint, packages, CA trust store, and required capabilities.
5. Verifying the **actually running** image ID/digest after deployment.

Digest pinning improves reproducibility, yet **does not** patch vulnerabilities by itself. Maintain a digest-upgrade workflow instead of pinning stale images forever.

### 10.2. Build Context and Secrets in Image Layers

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
```

When `build.context: .` spans the whole repository, a `COPY . .` in the Dockerfile can bake secrets or sensitive data into image layers if `.dockerignore` is incomplete. Check:

- Does `.dockerignore` exclude real `.env` files, private keys, `secrets/`, and unneeded artifacts?
- Do any secrets pass through `ARG`/`ENV` or build commands and persist in layers/history?
- Are BuildKit build secrets used whenever build-time secrets are needed?
- Do builds run on trusted runners with minimal registry/token scopes?
- Does the Dockerfile install packages or run remote scripts without source verification?

`docker compose config` reveals build contexts and Dockerfiles, yet **does not inspect** `RUN` instructions, dependencies, or layer contents. Audit images and builds separately.

## 11. Healthchecks, Dependencies, Resources, and Operational Safety

### 11.1. Healthchecks Are Not Security Proof

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      db:
        condition: service_healthy
```

Conceptual example. `service_healthy` waits for `db`'s healthcheck condition; it does not prove app SQL grants are valid, migrations finished, transport is encrypted, or tenant isolation works.

Check:

- Do probes check the right layer (process, TCP, authenticated query, schema/app readiness)?
- Are `timeout`/`retries`/`start_period` tuned to avoid premature healthy states?
- Do healthcheck commands accidentally expose real passwords visible via `inspect`?
- Do any healthchecks write data or emit messages continuously?

### 11.2. Resource Limits Contain Blast Radius

```yaml
services:
  web:
    image: python:3.12-alpine
    mem_limit: 256m
    cpus: 0.50
    pids_limit: 128
```

Set limits based on **real measurements**. They curb runaway CPU/RAM/PID consumption, yet setting them too tight causes OOM kills, latency spikes, or false healthcheck failures. Enforcement depends on the runtime/Engine and should be confirmed via `HostConfig`/cgroups after container creation.

`mem_reservation` is a soft threshold, not guaranteed reserved RAM. `restart: always` can mask OOM crash loops; an unhealthy container is not automatically restarted by Docker's restart policy alone.

### 11.3. Data Lifecycle and Recoverability

A Compose model with a PostgreSQL named volume does not guarantee backups exist, transactions are safe, or restores succeed. Also audit migrations, one-time init scripts, restore drills, `stop_grace_period`, worker ack/retry/idempotency, and image replacement strategies.

For critical environments, **security review is inseparable from reliability review**: data loss, data leaks, over-broad access, and OOM outages carry comparable impact.

## 12. Lab: A Safe Base Configuration and an Intentionally Risky Override

The lab uses only a simple static HTTP server and an optional debug service. The goal **is not to certify a production-ready model**, but to observe exactly what Compose resolves after merging. We create two Compose files:

- `compose.yaml`: safe base with loopback port, non-root, read-only rootfs, dropped capabilities, and read-only bind mount.
- `compose.review-risky.yaml`: **for static inspection only**, intentionally adding a public port, reverting user to root, disabling read-only, adding `seccomp:unconfined`, and mounting the Docker socket onto a `privileged` debug service.

**Never run `docker compose ... -f compose.review-risky.yaml up`, `run`, or `create`.** Even if a profile is inactive, anyone could still target the service by name. The risky example exists strictly to test that the policy checker rejects it.

### 12.1. Directory Structure

```text
compose-effective-security-lab/
  compose.yaml
  compose.review-risky.yaml   # NEVER START THIS
  audit-config.py
  public/
    index.html
```

On Bash:

```bash
mkdir -p compose-effective-security-lab/public
cd compose-effective-security-lab
```

On PowerShell, create the folder with `New-Item -ItemType Directory -Force compose-effective-security-lab/public` and change into the lab directory. Use an editor to populate the files below.

### 12.2. `public/index.html`

```html
<!doctype html>
<html lang="en">
  <head><meta charset="utf-8"><title>Security config review lab</title></head>
  <body><h1>Compose review: safe base only</h1></body>
</html>
```

### 12.3. `compose.yaml` — Safe Base Configuration

```yaml
name: compose-effective-security-lab

services:
  web:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8080"
      - --bind
      - "0.0.0.0"
      - --directory
      - /srv
    user: "65534:65534"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    volumes:
      - type: bind
        source: ./public
        target: /srv
        read_only: true
        bind:
          create_host_path: false
    tmpfs:
      - /tmp:size=16m
    ports:
      - "127.0.0.1:${WEB_PORT:-18080}:8080"
    networks:
      - frontend

  tools:
    image: alpine:3.20
    profiles:
      - debug
    command: ["sleep", "3600"]
    user: "65534:65534"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    networks:
      - frontend

networks:
  frontend: {}
```

**Note:** `web` listens on `0.0.0.0:8080` **inside the container**, while Compose publishes only to `127.0.0.1:18080` on the Docker host. Those are two separate bind layers. `tools` belongs to profile `debug` and does not start by default, yet still requires review if pipelines can activate that profile or target the service explicitly.

This remains a **lab**, not full production readiness: image tags lack digest pins, and there is no reverse proxy/TLS, audit logging, image scanning, or workload resource tuning.

### 12.4. `compose.review-risky.yaml` — For Static Analysis Only

```yaml
# REVIEW-ONLY. DO NOT START/CREATE THIS COMPOSE COMBINATION.
services:
  web:
    # Appended alongside 127.0.0.1:18080:8080.
    ports:
      - "0.0.0.0:18081:8080"
    user: "0:0"
    read_only: false
    security_opt:
      - "seccomp:unconfined"

  tools:
    privileged: true
    pid: host
    volumes:
      - type: bind
        source: /var/run/docker.sock
        target: /var/run/docker.sock
```

**Signals that must be caught:**

1. `web` gains a **public bind** port `0.0.0.0:18081`.
2. `web` reverts to UID 0 despite the base setting `65534:65534`.
3. `web` loses its read-only root filesystem.
4. `web` adds `seccomp:unconfined`.
5. `tools` receives `privileged: true`, `pid: host`, and a Docker socket bind mount.

Naming the file `review-risky` **does not stop Compose from running it** if someone runs `-f` and `up`. Your governance controls must forbid deploying that combination.

### 12.5. Inspecting the Base Model Without Starting Containers

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --profiles
```

Expected:

- `config --quiet` succeeds cleanly where Compose supports these fields.
- Without active profiles, `--services` shows `web` in the selected service set.
- `--profiles` shows `debug` is **declared**, not necessarily active.

Passing `-f compose.yaml` **explicitly** prevents Compose from silently picking up a default override file in another directory. This lab has no `compose.override.yaml`.

### 12.6. Checking the Risky Combination in Config-Only Mode

```bash
docker compose \
  --profile debug \
  -f compose.yaml \
  -f compose.review-risky.yaml \
  config --quiet
```

Expect the model to be **syntactically valid**, even though it contains numerous policy violations. This is the central lesson: **`config --quiet` PASSING does not mean security review PASSED**.

**Never** replace `config` with `up` or `create` here. The purpose is analyzing the model output, not executing elevated privileges or mounting the Docker socket on your machine.

## 13. Minimal Policy Gate via JSON

### 13.1. Why Automate Part of the Review?

When projects span many services and overrides, manual review easily misses an extra port, `privileged` flag, or unexpected mount. Compose can export the resolved model as JSON:

```bash
docker compose -f compose.yaml config --format json
```

**Run the bare print command above only in a lab with dummy data.** In real systems, never dump raw JSON into logs since it may expose `environment` and sensitive values. Instead, pipe output straight into a CI policy scanner with controlled access, storage, and logging.

The sample checker below is **intentionally narrow**: flagging public ports, root/`privileged`, Docker socket mounts, host PID/network, `seccomp:unconfined`, and `web` losing `read_only`. It **is not a CIS compliance tool and does not replace dedicated scanners**.

### 13.2. `audit-config.py`

```python
#!/usr/bin/env python3
"""Read a resolved Docker Compose JSON model from stdin.

Print only policy findings, never the raw model or environment values.
Exit 0 if accepted by this small LAB policy; exit 2 if rejected.
"""

import json
import sys


def reject_findings(model):
    problems = []
    services = model.get("services", {})
    if not isinstance(services, dict) or not services:
        return ["model has no services"]

    for name, svc in services.items():
        if svc.get("privileged") is True:
            problems.append(f"{name}: privileged=true")

        if svc.get("pid") == "host":
            problems.append(f"{name}: shares host PID namespace")

        if svc.get("network_mode") == "host":
            problems.append(f"{name}: uses host network")

        cap_add = [str(x).upper() for x in (svc.get("cap_add") or [])]
        dangerous = {"SYS_ADMIN", "NET_ADMIN", "SYS_MODULE"}
        for cap in sorted(dangerous.intersection(cap_add)):
            problems.append(f"{name}: cap_add={cap}")

        for opt in svc.get("security_opt") or []:
            if str(opt).lower() in (
                "seccomp:unconfined",
                "apparmor:unconfined",
            ):
                problems.append(f"{name}: security profile disabled")

        for mount in svc.get("volumes") or []:
            if isinstance(mount, dict):
                source = str(mount.get("source") or "")
                target = str(mount.get("target") or "")
                if (
                    source.endswith("/docker.sock")
                    or target.endswith("/docker.sock")
                ):
                    problems.append(f"{name}: Docker socket mount")

        for port in svc.get("ports") or []:
            if isinstance(port, dict):
                ip = str(port.get("host_ip") or "0.0.0.0")
                # Allow only IPv4/IPv6 loopback in the lab.
                if ip not in ("127.0.0.1", "::1"):
                    problems.append(f"{name}: published port not loopback")
            else:
                # Normalized JSON ports are normally objects.
                problems.append(f"{name}: unrecognized ports format")

        if name == "web":
            if svc.get("read_only") is not True:
                problems.append("web: root filesystem not read-only")
            if str(svc.get("user", "")).split(":")[0] in ("", "0", "root"):
                problems.append("web: root or unspecified user")

    return problems


def main():
    try:
        model = json.load(sys.stdin)
    except (ValueError, TypeError) as exc:
        print(f"INVALID_MODEL_JSON: {type(exc).__name__}", file=sys.stderr)
        return 2

    problems = reject_findings(model)
    if problems:
        for problem in problems:
            print("POLICY_DENIED:", problem, file=sys.stderr)
        return 2

    print("POLICY_PASS: lab checks only; not a full security approval")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**Important limitations of this scanner:**

- The mount check only flags paths ending in `/docker.sock`; it **misses** other Docker API/host device access, differently named sockets, root bind paths, or external service privileges.
- Only `web` is enforced as non-root/read-only; another service could still hold unreviewed settings.
- It ignores image default users, `devices`/`device_cgroup_rules`, `sysctls`, `ulimits`, `ipc`, `deploy` keys, secrets, image digests, and vulnerabilities.
- A custom Python script does not confer formal security approval. Critical policies should be version-controlled, tested with pass/fail fixtures, and backed by exception governance.
- Never use naive regex over raw YAML to review merges; resolved JSON reduces ambiguity, yet must still run against **the exact profiles and file set**.

### 13.3. Testing the Base Configuration: Expected PASS

On Bash/macOS/WSL with Python 3:

```bash
set -o pipefail
docker compose -f compose.yaml config --format json | python3 audit-config.py
```

Expected:

```text
POLICY_PASS: lab checks only; not a full security approval
```

In this check, `web` has `read_only: true`, UID `65534`, no `privileged`, and its port bound to `127.0.0.1`.

### 13.4. Testing the Risky Override: Expected FAIL

**Run `config` only; never start the risky combination.**

```bash
set -o pipefail
docker compose \
  --profile debug \
  -f compose.yaml \
  -f compose.review-risky.yaml \
  config --format json | python3 audit-config.py
```

Expect warnings similar to:

```text
POLICY_DENIED: web: published port not loopback
POLICY_DENIED: web: security profile disabled
POLICY_DENIED: web: root filesystem not read-only
POLICY_DENIED: web: root or unspecified user
POLICY_DENIED: tools: privileged=true
POLICY_DENIED: tools: shares host PID namespace
POLICY_DENIED: tools: Docker socket mount
```

**Exact ordering and line counts may vary** depending on Compose normalization. What matters is the scanner exiting **2**, blocking deployment under the lab policy. This check prints no passwords or URIs—only violation categories.

### 13.5. Using PowerShell

PowerShell has no Bash `set -o pipefail`. You can run:

```powershell
docker compose -f compose.yaml config --format json | python audit-config.py
$LASTEXITCODE
```

In PowerShell 5.1 with native commands in pipelines, check exit codes of both **Compose** and the policy script and how they propagate to CI; checking `$LASTEXITCODE` at the end alone does not catch upstream command failures like Bash `pipefail` does. For production gates, use PowerShell `try/finally` or a separate step writing the model to a **protected, securely deleted** temp file while checking each exit code explicitly. Never leave raw JSON in public artifact folders.

## 14. Start Only the Reviewed Base Configuration, Never the Override

Once the **base configuration** passes the checks above, start the test static HTTP server:

```bash
docker compose -f compose.yaml up -d web
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --no-color --tail=30 web
```

Do not pass `-f compose.review-risky.yaml` and do not enable the `debug` profile in this `up` command.

Test from the host:

```bash
curl -fsS http://127.0.0.1:18080/
```

Expect HTML containing `Compose review: safe base only`. If port 18080 is taken, pick another loopback port via `WEB_PORT` and **re-audit the interpolated config** before starting; never switch to `0.0.0.0` "for speed."

### 14.1. Inspecting What Privileges the Running Container Actually Received

Retrieve the exact container ID:

```bash
web_id="$(docker compose -f compose.yaml ps -q web)"
docker inspect --format \
  'user={{.Config.User}} readonly_rootfs={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}} network_mode={{.HostConfig.NetworkMode}}' \
  "$web_id"
```

Expect `user=65534:65534`, `readonly_rootfs=true`, and `privileged=false`. Also inspect filtered `ports` and `Mounts`:

```bash
docker inspect --format '{{json .HostConfig.PortBindings}}' "$web_id"
docker inspect --format '{{json .Mounts}}' "$web_id"
docker compose -f compose.yaml exec -T web id
```

Cross-check:

- `HostConfig` ports publish only container 8080 to host loopback 18080 per lab config.
- `/srv` is a read-only bind mount from `./public`.
- Process runs as UID/GID `65534`, not UID 0.

This verifies **a subset of attributes** at runtime. Production approval also requires image provenance, host security, filesystem permissions, TLS/auth, scanners, monitoring, and data checks.

### 14.2. Clean Up the Lab Project Safely

```bash
docker compose -f compose.yaml down
```

The lab has no critical persistent named volumes. `down` stops and removes project-scoped containers/networks while keeping `./public` on the host and leaving images cached. There is no need for `docker system prune`; never run cleanup against real projects or pass `-v` out of habit.

## 15. From Lab to CI/CD Policy Gate

### 15.1. Checking in the Pipeline Using Exact Deployment Inputs

A minimal security pipeline can be structured as:

```text
Checkout reviewed commit
          |
          v
Verify Docker/Compose version, context, file set, profiles
          |
          v
docker compose ... config --quiet
          |
          v
docker compose ... config --format json
          |
          v
Policy gate / schema checks / allowlists
          |
          +-- FAIL --> block deploy; emit violation types only
          |
          +-- PASS --> scan images/builds/dependencies/secrets
                          |
                          v
                      Change approval
                          |
                          v
                 Deploy with IDENTICAL inputs
                          |
                          v
                 Inspect runtime + health/smoke tests
                          |
                          v
                    Monitor and rollback
```

**Major pitfall:** Reviewing with `docker compose -f compose.yaml config`, yet deploying with `docker compose -f compose.yaml -f compose.prod.yaml --profile admin up -d`. The gate then never inspected the real config. CI must **reuse the exact file list, env sources, project scope, and profiles** across both steps.

### 15.2. Designing Governable Policies

| Control | Proposed Rule | What Exceptions Require |
|---|---|---|
| Public ports | Default deny ports not on allowlist | Owner, TLS/auth, firewall, exposure assessment |
| Privileged / Docker socket | Default deny | Approved architecture, host/runner isolation |
| Host PID/network/devices | Default deny for ordinary workloads | Technical justification and privilege minimization |
| Root processes | Prefer non-root | Rationale and compensating controls if image requires root |
| Filesystem | Read-only rootfs where feasible; scoped writable mounts | Genuine write paths and ownership model |
| Images | Approved registries/digests/provenance | Time-bound exception and vulnerability scan |
| Secret exposure | No plaintext in source/CI artifacts | Secret store and tested rotation |
| External volumes/networks | Explicit allowlist with owner/data classification | Sharing contract and teardown rules |
| Resources/healthchecks | Limits/timeouts/monitoring per SLO | Load tests and risk acceptance |

Avoid forcing one rigid template onto every workload: some services need disk writes, some need a specific capability, databases need named volumes, and gateways legitimately need public ports. **Exceptions must carry justification, an owner, and a review date**, rather than loosening policy across the whole project to make one service run.

### 15.3. Preventing Policy Gate Output Leaks

When a scanner reads the model on stdin, **print only summary findings** by default: service, issue category, severity, and remediation. Never print full `environment`, connection strings, private registry tokens, or secret values.

Pipelines should:

1. Use least-privilege runners and isolated working directories.
2. Disable shell tracing `set -x` whenever handling credentials.
3. Never upload raw `config --format json` as build artifacts without strong access protections.
4. Restrict log retention, ACLs, and auditing.
5. Maintain policy-as-code with unit tests on the rules themselves—verifying **deny** paths truly fail jobs.
6. Separate **config review** privileges from **production daemon deploy** privileges where appropriate.

### 15.4. Gate PASS Does Not Mean Immediate Deploy

Beyond Compose config, you still must verify:

- Image, package, and SBOM scans per policy.
- App code reviews, authentication/authorization, input validation, and logging.
- Secret/trust-root management and TLS/certificate rotation.
- Backup/restore, migrations, healthchecks, and SLOs.
- Live firewall/LB/DNS rules, egress policies, and monitoring.
- Host Docker daemon, volume/plugin drivers, rootless/`userns`, and kernel policies.
- Concurrency risks across CI jobs, project names, and external resources.

`docker compose config` is a **necessary starting point**, never sufficient alone to certify overall application security.

## 16. Post-Deploy Verification: Runtime Drift and Pre-Existing Resources

### 16.1. Why Can Live Containers Differ Even When Rendered Config Looks Right?

Common causes include:

- Deployment used wrong `-f`, `--env-file`, `--profile`, or project name.
- Edited YAML yet ran only `docker compose restart`, leaving old `HostConfig` settings intact.
- Registry tag changed while the live container kept an older image ID/digest.
- An operator ran `docker update` or modified the Docker daemon directly.
- Volume held data from an earlier deploy; changing `POSTGRES_*` did not reinitialize the database.
- A stale debug service remained running from a previous command even though the profile is currently off.
- An external resource or host path points somewhere unexpected.

### 16.2. Runtime Verification Steps

After deploying with the exact approved inputs:

```bash
docker compose ps -a
docker compose images
docker compose logs --no-color --tail=50
```

For each container ID matching the **target service and project**, inspect needed fields:

```bash
docker inspect --format \
  'image={{.Image}} user={{.Config.User}} privileged={{.HostConfig.Privileged}} readonly={{.HostConfig.ReadonlyRootfs}}' \
  CONTAINER_ID
docker inspect --format '{{json .HostConfig.PortBindings}}' CONTAINER_ID
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
```

These commands are examples for Docker-authorized environments; never dump full `inspect` if containers hold secrets in environment variables. When services are scaled, check **all replicas**, not only the first container.

### 16.3. Do Not Confuse Live Network Exposure with Config Networks

Containers may attach to external networks, ports may be exposed via firewalls/load balancers, or reverse proxies may route endpoints outside the Compose model. Check live network/host policies at runtime too. Pure Compose review never proves an endpoint is **unreachable** from untrusted networks.

### 16.4. Rollback Procedure on Misconfiguration Discovery

If an effective configuration unintentionally exposed a public port or granted excess privileges:

1. Assess **severity and exposure duration**; never simply edit YAML and ignore the incident.
2. Restrict exposure at firewall/LB/daemon within your authority; avoid reckless commands on shared hosts.
3. Prepare the approved Compose bundle and pinned image identifiers; update/recreate containers via change control.
4. Verify `HostConfig`/ports/mounts **after** replacing containers.
5. If credentials may have been exposed, rotate/revoke them and audit access.
6. Monitor logs, metrics, and functionality; document root cause and strengthen policy gates to prevent recurrence.

**Never include `docker compose down -v` as a default rollback step**: it can wipe critical named volumes. Rolling back an image also does not roll back database schema changes.

## 17. Common Review Errors and Fixes

| Symptom | Misconception / Root Cause | Proper Action |
|---|---|---|
| Base file binds localhost yet container opens public port | Override added `0.0.0.0` mapping or env changed `WEB_BIND_IP` | Review merged `ports` list and runtime `PortBindings` |
| `config --quiet` PASSES yet `privileged: true` is present | Only checked syntax/schema validity | Run security policy gate and exception approvals |
| Debug service absent from default `config --services` | Profile currently disabled | Audit all deployable profiles; run `--profile debug` config-only |
| `read_only: true` set yet app writes to host | Writable bind or named volume | Inspect every mount, permission, and target |
| `.env` holds password yet app lacks that variable | Interpolation differs from service `environment`/`env_file` | Check service contract and injected container vars |
| `docker compose config` leaks secret in CI logs | Unfiltered interpolated model printed | Use `--quiet`, policy redaction, restricted artifacts/ACLs |
| Changed image tag yet old code still runs | Container not pulled/recreated | Verify image IDs and follow proper deploy steps |
| Changed `user`/`mem_limit` then ran only `restart` | Restart does not apply new `HostConfig` | Run `up` to update/recreate and re-inspect |
| Audited dev config, deployed prod config | Mismatched file list/env/profile/context | Lock identical CLI invocation from CI gate through deploy |
| App fails connecting to DB despite sharing network | Wrong DNS/service name, credentials, or readiness | Debug DNS, TCP, auth, SQL; never publish public DB port |
| Port open yet reviewer assumes `127.0.0.1` means laptop | Remote Docker daemon or VM | Verify real endpoint on the Docker host |
| Two CI jobs corrupt each other's data | Shared project name, external resources, fixed volumes/ports | Isolate project names, volumes, backends, and permissions |
| Cleanup wipes persistent volume | `down --volumes` run on non-test resources | Delete only job-owned resources, enforce backups and guards |
| Digest-pinned image still exploited | Digest pinning does not patch CVEs | Patch/update images, scan, apply runtime hardening |
| Scanner PASSES yet differently named dangerous mount exists | Policy matched only a narrow pattern | Broaden policy, keep manual review, add test fixtures |
| Ran `config --profiles` and assumed all profiles are active | Command lists declared profiles | Identify profiles actually enabled by flags or targets |
| Healthcheck green yet secrets/app broken | Healthcheck does not prove all permissions/queries | Test auth, schema, and real business flows |

## 18. Approval Workflow Before Using in Critical Environments

A review record should capture **inputs, findings, decisions, and accountable owners**.

### 18.1. Step 1 — Record the Context

Record:

- Environment, owner, timestamp, change ticket, and data sensitivity classification.
- Docker Engine/Compose versions and Docker context used for review.
- Git commit, every Compose/override file in **exact order**, profiles, and variable sources (names/IDs only—never store passwords).
- Project name and network/volume sharing boundaries.

### 18.2. Step 2 — Render and Evaluate the Resolved Model

- Run `docker compose ... config --quiet` to confirm structural validity.
- Pipe `config --format json` with identical options into your policy gate checking `ports`, `privileged`, host namespaces, mounts, users, rootfs, and security options.
- Manually review areas uncovered by automated checks: images/builds, secrets, networks/externals, resources, dependencies, profiles, and data lifecycle.
- Never attach secret-containing JSON to approval records; store only **redacted findings**.

### 18.3. Step 3 — Approve Exceptions Explicitly

Whenever elevated privilege is genuinely unavoidable, the exception record must specify: service, privilege, business purpose, impact, compensating controls, owner, applicable environment, expiration date, and removal plan. Never relax global policy just to unblock one service.

### 18.4. Step 4 — Deploy and Verify

- Deploy using **the exact same inputs reviewed**.
- Verify status/health, image IDs, `HostConfig`, networks, ports, mounts, users, and security settings.
- Run business smoke tests; verify auth/TLS from an actual client vantage point.
- Record change logs, rollback readiness, and monitoring state.

### 18.5. Step 5 — Re-Review on Every Change

Reviews are not just for adding new services. Re-trigger review whenever changing:

- Compose files, overrides, profiles, `.env`/env sources, or CI runners.
- Image tags/digests, Dockerfiles, base images, or packages.
- Host networking/firewalls, DNS, volume drivers, Docker contexts, or Engine versions.
- Service account privileges, secrets, certificates, database grants, or data classification.
- Replica counts, ports, resource limits, dependencies, or retry/restart policies.

A configuration approved last month does not automatically remain safe against today's topology and threats.

## 19. Pre-Deployment Compose Security Checklist

- [ ] I know the **exact Docker context/host**, working directory, Compose version, and project name.
- [ ] I inspect **the full ordered `-f` list**, not only the base file.
- [ ] I verify shell/`.env`/`--env-file` vs. `environment`/`env_file` without confusing them.
- [ ] I use `config --quiet` for validity checks without treating it as security approval.
- [ ] I review the post-merge, interpolated, profile-resolved model rather than raw YAML in isolation.
- [ ] I check `config --services` for the main invocation and for every activatable profile.
- [ ] I never dump raw `config`/`inspect` holding environment secrets into public logs or artifacts.
- [ ] I audit every host port, host IP, protocol, and port-exposing service; never assuming `18080:8080` is private.
- [ ] Databases, caches, and brokers publish no host ports when only internal traffic is needed.
- [ ] I audit shared/external networks, host networking, and network aliases.
- [ ] All `privileged`, host PID/IPC/network, `devices`, and powerful capabilities have approved exceptions/justifications.
- [ ] Ordinary services run non-root where feasible; actual image/container UIDs verified.
- [ ] Root filesystems and bind/named volumes are each reviewed separately for writability.
- [ ] No Docker socket or sensitive host paths are mounted into standard workloads.
- [ ] `security_opt` never disables seccomp/AppArmor without approved justification.
- [ ] Real secrets are provisioned safely and absent from Git, Dockerfiles, and CI logs.
- [ ] I remember local Compose secrets do not inherently provide centralized encryption, rotation, or auditing.
- [ ] Images use trusted sources, clear versions/digests, CVE scans, and update workflows.
- [ ] Dockerfiles, build contexts, and `.dockerignore` keep secrets out of image layers.
- [ ] Healthchecks, dependencies, resource limits, and restart policies match real needs.
- [ ] Named/external volumes and mount paths have proper ownership, backups/restores, and teardown guards.
- [ ] CI uses isolated project names and avoids colliding host ports/volumes/backends.
- [ ] Automated policy gates **block disallowed configs** without leaking sensitive data.
- [ ] Policy gate and deployment steps use **identical file sets, env sources, and profiles**.
- [ ] Post-deploy verification checked `HostConfig`/images/ports/mounts across **every replica**.
- [ ] Approver, review date, time-bound exceptions, and rollback plans are documented.

**Self-Check Questions**

1. Through which processing steps can effective configuration differ from an initial `compose.yaml` file?
2. Why can `docker compose config --quiet` PASS even when `privileged: true` is configured?
3. If the base file defines `127.0.0.1:18080:8080` and an override adds `0.0.0.0:18081:8080`, how many port mappings can exist after merging?
4. Does `config --profiles` mean all listed profiles are active?
5. Why can setting `WEB_BIND_IP=0.0.0.0` in shell/`.env` alter exposure without changing YAML?
6. What is the difference between CLI `--env-file` and service-level `env_file`?
7. Can a service with `read_only: true` and an RW mount `./data:/data` still write into `/data`?
8. Why is mounting the Docker socket with `:ro` still a major risk?
9. Why does a digest-pinned image still require scanning and upgrades?
10. Why might `docker compose restart` fail to apply changes to `user` or `mem_limit`?
11. If an app only talks to PostgreSQL over a Compose network, does port 5432 need publishing to the host?
12. Why must `config --format json` output be protected or redacted in environments holding secrets?
13. If a CI job passes policy checks on the base file yet deploys with `--profile debug`, what is the flaw in the review process?
14. Which risk categories might a scanner miss if it checks only `privileged`, `ports`, and the Docker socket?
15. After approving a configuration, why are `docker inspect` and runtime verification still needed?
16. When unintended public port binding is discovered, what incident response steps are required beyond editing YAML?

## 20. Official References

- [Docker Compose — Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)
- [Docker Compose — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Compose Specification — Merge and override](https://docs.docker.com/reference/compose-file/merge/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — Main options and environment variables](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Environment variable precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Compose — Profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Compose Specification — Services](https://docs.docker.com/reference/compose-file/services/)
- [Compose Specification — Networks](https://docs.docker.com/reference/compose-file/networks/)
- [Compose Specification — Volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Engine — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Engine — Security overview](https://docs.docker.com/engine/security/)
- [Docker Engine — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/)
- [Docker Engine CLI — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/)
- [Docker Build — Build context and .dockerignore](https://docs.docker.com/build/concepts/context/)
- [Docker Build — Secrets](https://docs.docker.com/build/building/secrets/)
- [Docker Scout — Vulnerability analysis](https://docs.docker.com/scout/)

**Key takeaway:** **Reviews must inspect the resolved Compose model after file merges, variable interpolation, and profile selection—never just one raw YAML file.** `docker compose config --quiet` checks configuration validity, **not security approval**. Examine public ports, root/`privileged` settings, the Docker socket, mounts, networks, secrets, images, and resource constraints in the **effective output**, enforce controlled policy gates, and verify against live Docker runtime state. **Never print secrets to logs; never launch risky overrides just to prove a scanner works; and never deploy until the exact deployment inputs have passed review.**
