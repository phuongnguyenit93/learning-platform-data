# Pre-Deployment Docker Compose Configuration Review

> **Chapter:** Runtime Configuration  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Audience:** Developers, DevOps, DevSecOps, platform/SRE, container configuration change reviewers.  
> **Scope:** Evaluating Compose files and merged configurations before Docker Compose deployment; linking decisions with image/SBOM, registry, secrets, host, runtime monitoring, and incident response.

Docker Compose lets you describe multiple services, networks, volumes, and secrets using YAML. This configuration is not merely "how to run the application": it also determines what privileges a container has, which ports it binds to, which host paths it can see, how credentials are used, and whether it can exhaust host resources. A change of just a few lines in Compose can widen the attack surface far more than modifying application code.

**Core message:** Review the **source files**, **environment variable sets**, **override/profile files**, **final resolved Compose configuration**, and the **actual Docker host environment**. Passing syntax validation does not prove a workload is safe.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the boundary of responsibilities between the Compose file, Docker Engine, container image, Linux kernel/host, registry, and network infrastructure.
2. Determine the configuration that will **actually be deployed** when using multiple `-f` files, profiles, environment variables, and Compose defaults.
3. Detect critical risks: `privileged`, `network_mode: host`, `pid: host`, mounting the Docker socket, broad host bind mounts, running as root, excessive `cap_add`, disabling seccomp/AppArmor/SELinux, and unintended port exposure.
4. Recommend non-root configurations, `cap_drop`, `security_opt`, `read_only`, tmpfs, need-based volume/bind mounts, and explicit permissions.
5. Review secrets/config/env provisioning to avoid tokens ending up in YAML, repositories, `docker compose config` output, or container images.
6. Design network segmentation, ingress/egress restrictions, healthchecks, restart policies, resource limits, and secure logging.
7. Verify image digests, registry provenance, `build` context, and the risks of mutable tags.
8. Practice reviewing a **hypothetical** Compose file, classify risks, produce justified fixes, and perform validation **without launching the workload**.
9. Build CI/CD gates, approval checklists, deployment evidence, and runbooks for handling exceptions and anomalies.

## 1. Threat Model: Which Security Boundaries Can Compose Open?

### 1.1. Component Breakdown

```mermaid
flowchart LR
  S["Source repo / Compose YAML"] --> M["Compose merge + interpolation"]
  ENV["Environment / profiles / overrides"] --> M
  M --> E["Docker Engine / runtime"]
  IMG["Registry image by digest"] --> E
  E --> C["App container"]
  E --> N["Container networks + ports"]
  E --> V["Host paths + volumes"]
  HOST["Kernel / daemon / host policy"] --> E
  C --> LOG["Logs / telemetry / response"]
```

**Assets to protect:**

- Registry credentials, database passwords, API keys, and signing identities.
- Source code, package caches, host filesystem, and Docker daemon API.
- Production/customer data on volumes, databases, and logs.
- Internal networks, backend databases, and cloud metadata/host services.
- CPU/RAM/PIDs/disk/inodes and host availability.
- Integrity of images/SBOMs/signatures and deployment configuration.

**Adversaries or failure conditions:**

- An attacker capable of executing code inside a container after exploiting an app.
- A maliciously altered dependency or image.
- Someone with permission to edit Compose files or environment overrides without host admin privileges.
- A compromised CI runner or lack of trust domain separation.
- Accidental misconfiguration: exposing ports to the Internet, mounting secrets, or running privileged.

A Compose file is **input executed by Docker Engine**. If an actor is allowed to run `docker compose up` against a rootful Docker daemon with high privileges, that actor can gain significant control over the host, even if some services in the file set `user`. Compose review cannot substitute for Docker socket access control, kernel patching, or host hardening.

### 1.2. Areas to Review

| Area | Key Question | Risk Example |
|---|---|---|
| Image/build | Is it the exact approved artifact? | Mutable `latest` tag, build context contains secrets |
| Identity/privileges | Under which UID/capabilities does the process run? | `privileged: true`, root, `SYS_ADMIN` |
| Host integration | Which host paths/devices/sockets does the container see? | Binding `/:/host`, `docker.sock` |
| Network | Who accesses the service, and where can the service connect? | `ports: ["5432:5432"]` exposing DB |
| Secrets | Where do credentials live and how are they injected? | Tokens in `environment` or Git |
| Availability | Can one service exhaust CPU/RAM/PIDs/disk? | No resource limits, unrotated logs |
| Lifecycle | Does the service become ready, restart, and shut down properly? | Confusing `depends_on` with health |
| Change control | Which overrides/profiles are used in production? | Prod override enabling debug/host ports |
| Verification | Do the release and runtime match the review? | CI validates A while host runs file B |

### 1.3. How Compose Differs from Kubernetes and Swarm

Compose is a tool for describing/operating multi-container workloads, not a Kubernetes admission controller, and does not automatically provide all scheduler/orchestrator guarantees. Some keys under `deploy` depend on the implementation and execution mode. Do not copy Kubernetes policies such as `securityContext` or `PodSecurity` verbatim onto Compose; inspect the actual Compose fields and Docker Engine.

Different Compose implementations may interpret resource/deploy, networking, or secrets attributes differently. Record the exact Docker Compose plugin/Engine version in your evidence and verify the mechanism **as deployed** rather than relying solely on YAML examples.

### 1.4. What Should a Reviewer NOT Do?

- Do not run `docker compose up` or `down -v` on an unfamiliar environment just to review.
- Do not use `docker system prune` or delete volumes to "clean up before testing".
- Do not extract production secrets just to print `docker compose config` into a ticket.
- Do not disconnect networks or alter permissions on a production host to prove a finding.
- Do not assume Compose defaults or Docker Desktop match a Linux production Engine.

## 2. Understanding the Exact Compose File That Will Be Applied

### 2.1. Compose Specification and Files

The main file is usually named `compose.yaml` or `docker-compose.yml`. A deployment may combine multiple files:

```bash
docker compose -f compose.yaml -f compose.production.yaml config --quiet
```

This is a **configuration validation/normalization** command; it does not create containers. `--quiet` avoids printing the resolved config to stdout, which is appropriate when sensitive environment variables are present, though it **does not make the operation completely secret-safe**: Compose may still read config files/variables on the machine. Run it only in an authorized workspace without shell tracing enabled.

An actual deployment may also include:

- `--env-file path` to supply variables for interpolation.
- `--profile profile-name` to enable services belonging to a profile.
- Override files, such as `compose.local.yaml`, `compose.production.yaml`.
- Shell/CI runner environment variables.
- Project name, working directory, Docker Engine context.

Reviewing a single file is insufficient if the deployment command uses any of the remaining sources.

### 2.2. Merging and Overrides Can Change Meaning

Example of two files:

```yaml
# compose.yaml — conceptual illustration only
services:
  api:
    image: registry.example.invalid/team/api:reviewed
    read_only: true
    ports:
      - "127.0.0.1:8080:8080"
```

```yaml
# compose.production.yaml — changes requiring review
services:
  api:
    read_only: false
    ports:
      - "0.0.0.0:8080:8080"
```

**Never assume** that the second file's `ports` list always replaces the first file's list completely, or that the result has only one binding. Compose merge rules have special behavior for certain lists/unique resources and depend on syntax/version. Inspect the **resolved config** to know how many port bindings exist in the end. If both local and public bindings remain, the service can still be unintentionally exposed.

### 2.3. Environment Variables and Interpolation

Example:

```yaml
services:
  api:
    image: "registry.example.invalid/team/api:${IMAGE_TAG:?IMAGE_TAG_REQUIRED}"
    ports:
      - "${BIND_IP:-127.0.0.1}:8080:8080"
```

The `IMAGE_TAG` or `BIND_IP` variables can come from the shell/CI/`--env-file` according to interpolation rules. If `BIND_IP=0.0.0.0` is set in production, the exact same base file produces different network exposure. The `:?` syntax causes Compose to error when the variable is missing or empty; this only guarantees presence, not a safe value.

**Distinctions:**

- `.env` / `--env-file` typically provides variables for Compose **interpolation**.
- `env_file:` under a service injects variables **into the container environment**.
- `environment:` inside a service provides/overrides variables for the container according to precedence rules.
- `secrets:` is a secret mount/file mechanism distinct from environment variables.

Do not treat `.env` as a secure secret store just because its filename starts with a dot. It can contain plaintext. Also do not assume every variable in `.env` is automatically passed into the container: verify how the file and service references are actually used.

### 2.4. Profiles Create Multiple Effective Configurations

```yaml
services:
  api:
    image: registry.example.invalid/team/api:reviewed
  debug:
    image: registry.example.invalid/team/debug:lab
    profiles: ["debug"]
    privileged: true
```

The `debug` profile may not run in default mode, but it is activated if someone passes `--profile debug` or sets the corresponding profile environment variable. Reviewers must inspect **all permitted deployment paths**, not only a default command. A highly privileged debug profile inside the same production file is a configuration governance risk even if normally disabled.

### 2.5. Process for Determining the Resolved Configuration

1. Record the exact CLI version, Engine/context, project directory, and deploy command from the pipeline.
2. List the `-f` files in their exact order.
3. Identify `--env-file`, shell environment, and all required interpolation values.
4. List profiles permitted in staging/production.
5. Run `docker compose ... config --quiet` in an authorized test environment; fix parse/validation errors.
6. If you need to inspect the exact resolved output, write the config to a **permission-protected** temporary file, **do not push it to Git/tickets/logs**, and delete it per policy.
7. Cross-check resolved services, port bindings, volume mounts, runtime flags, image references, secrets, and resource limits against the checklist.
8. Lock checksums/evidence for the source files and deployment invocation; verify CI runs that exact combination.

### 2.6. Handling Configurations with Secrets During Review

A plain `docker compose config` command can render resolved `environment`/`env_file` contents and secret paths/metadata. Therefore:

- In pull requests, safe placeholder/dummy environments can be used to validate syntax/shape.
- Production secret values must not be printed in consoles or pipeline artifacts solely for review.
- Run secret scanning across source YAML/`env_file` and the Docker build context.
- Do not take screenshots of resolved configs containing credentials.
- If resolved evidence must be retained, apply verified redaction and time-bound access controls.

## 3. Quick Review Table: Catch Critical Risks First

Prioritize the following configurations before checking style/formatting:

| Compose Pattern | Risk | Review Guidance |
|---|---|---|
| `privileged: true` | Expands devices/capabilities, can break isolation | Reject by default; require a strongly justified exception |
| `pid: host`, `ipc: host` | Accesses host namespaces | Remove unless an approved special requirement exists |
| `network_mode: host` | Bypasses normal network namespace, changes port isolation | Check justification and host firewall; prefer dedicated networks |
| Mount `/var/run/docker.sock` | Container can control daemon and host | Do not mount; use tightly ACL'd remote API/proxy if truly needed |
| Mount `/:/host`, `/etc`, `/root` | Exposes sensitive host paths | Narrow scope/use volumes; verify read-only and path ownership |
| `cap_add: [SYS_ADMIN]` | Broad privileged capabilities | Remove; if a capability is needed, justify each one individually |
| `security_opt: [seccomp=unconfined]` | Disables syscall filtering layer | Keep approved default/custom seccomp profile |
| `security_opt: [apparmor=unconfined]` | Reduces LSM isolation | Keep appropriate policy profile |
| `user: "0"` or omitted | Process may run as root via image default | Verify image USER; prefer non-root UID/GID |
| Bind host port `"8080:8080"` | May listen on all host interfaces | Verify if public exposure is required; bind localhost when appropriate |
| DB port `"5432:5432"` | Exposes database to host/network | Remove `ports`; use an internal network where appropriate |
| Credentials in `environment` | Can leak via config/inspect/logs | Use secret store/Compose secrets or workload identity |
| `image: ...:latest` | Artifact can change uncontrollably | Pin digest / approved immutable artifact |
| `read_only: false` and broad RW mounts | Ransomware/data tampering/persistence | Read-only rootfs; grant writable paths only as needed |
| No resource limits | One container can exhaust CPU/RAM/PIDs | Add limits and verify on Engine/Compose version |
| `logging` without retention | Disk/inodes may fill up | Configure engine-appropriate log driver/rotation |

**Decisive point:** A file without these dangerous strings can still be unsafe. For example, an image defaulting to `USER root`, a bind mount injected via an env variable, or a weakly configured Docker daemon can create equivalent risks. You must review the **resolved config and image metadata**, not just grep for keywords.

## 4. Identity, Linux Capabilities, and Isolation

### 4.1. Image `USER` vs. Runtime `user`

- `USER` in a Dockerfile sets the image's default user.
- `user: "10001:10001"` in Compose instructs the runtime to launch the process with that UID/GID, if the image/entrypoint supports it.
- `user: "0"` or `root` can override a non-root choice in the image.
- UID 10001 inside the container may map differently on the host depending on user namespaces/rootless Engine.

Example:

```yaml
services:
  api:
    image: registry.example.invalid/team/api@sha256:REPLACE_WITH_VALID_DIGEST
    user: "10001:10001"
```

The UID/GID is an example; you must verify file ownership, CA trust, temp dirs, sockets, database connectivity, and app behavior. **Non-root inside a container does not mean a rootless Docker Engine**; the two control layers serve separate roles.

### 4.2. Linux Capabilities

Root inside a container typically has a reduced set of capabilities compared to host root, but can still pose risks if the service or mounts are abused. Prefer dropping all capabilities and adding back only what is strictly needed:

```yaml
services:
  api:
    cap_drop:
      - ALL
    # cap_add: ["NET_BIND_SERVICE"] # Consider only if forced to bind a low port.
```

For simplicity, apps should listen on high ports like 8080/8443, avoiding the need for `NET_BIND_SERVICE`. `cap_drop: [ALL]` must be tested for compatibility with the image/entrypoint. Never add `SYS_ADMIN`/`NET_ADMIN` just because of an unanalyzed startup error.

### 4.3. Preventing Privilege Escalation via `exec`

```yaml
services:
  api:
    security_opt:
      - no-new-privileges:true
```

The `no-new-privileges` control restricts processes from gaining additional privileges through exec/setuid under Linux mechanisms. It **does not** replace non-root, capability minimization, seccomp, AppArmor/SELinux, user namespaces, or kernel patching.

### 4.4. Seccomp, AppArmor, SELinux

| Control | Role | Common Review Mistakes |
|---|---|---|
| Seccomp | Restricts syscalls | Disabling with `seccomp=unconfined` to make an app run |
| AppArmor | Profile-based process/file/network access policy | Using `apparmor=unconfined` in production |
| SELinux | Mandatory access control and labeling | Disabling labels globally or ignoring volume relabeling |
| Capabilities | Splits root privileges | Adding `SYS_ADMIN` due to "permission denied" |
| User namespaces/rootless | Reduces mapped privilege between container and host | Assuming `user: 10001` enables a rootless daemon |

Keep host-managed default profiles, use specific reviewed profiles if needed, and verify kernel/distro support. For bind mounts on SELinux hosts, `:z`/`:Z` syntax can trigger relabeling; evaluate carefully since unintended host relabeling is risky. Do not use `privileged` as a generic "permission fix".

### 4.5. Host Namespace Modes Must Be Treated as Exceptions

```yaml
# PATTERN NOT RECOMMENDED FOR REGULAR APPS
services:
  probe:
    network_mode: host
    pid: host
    ipc: host
    privileged: true
```

Each field carries its own risk. If a host monitoring agent requires special namespaces, separate it into a dedicated deployment with independent review, trusted image/signer, minimal permissions, and audit monitoring. Do not put a privileged agent inside an application Compose file merely for operational convenience.

### 4.6. User Namespaces, Docker Socket, and Daemon

If the Compose client can control a rootful Docker daemon over a local/remote socket, running a non-root service does not limit **the client's own** authority over the daemon. Binding the Docker socket into a container also lets code inside call the daemon API; **mounting the socket as `:ro` does not make the Docker API read-only**. Socket API read/write permissions depend on the daemon/authorization layer.

Use in-container Docker control only with an approved proxy/authorization architecture and threat model—never grant it by default to ordinary apps/services.

## 5. Filesystem, Bind Mounts, Volumes, and Host Devices

### 5.1. Four Storage Types to Distinguish

| Type | Role | Review Focus |
|---|---|---|
| Image filesystem | Artifacts from image layers, with a writable container layer by default | No unnecessary secrets/caches; whether rootfs can run read-only |
| Named volume | Docker-managed data with lifecycle independent of the container | Ownership, backup, retention, encryption, access permissions |
| Bind mount | Maps a host path into the container | Host path, SELinux/AppArmor, read/write, path traversal, symlinks |
| tmpfs | Temporary data in a memory-backed filesystem | Size, mode, owner, memory pressure, lost when container stops |

A read-only root filesystem does **not** automatically make named volumes or bind mounts read-only. Each mount must have its own permissions and scope; host-mounted secrets/data can still be exposed if the container has read access.

### 5.2. Mounts to Block or Escalate

```yaml
# BAD CONFIGURATION, FOR REVIEW ONLY — DO NOT DEPLOY.
services:
  api:
    volumes:
      - "/:/host"
      - "/var/run/docker.sock:/var/run/docker.sock"
      - "/etc:/host-etc:rw"
```

Risks:

- Mounting `/:/host` exposes broad host resources to the container, enabling data theft/tampering.
- The Docker socket typically grants daemon control; even with `:ro`, a client can still issue mutating API calls over the Unix socket if the daemon permits them.
- Mounting `/etc`/`/root`/`/home` can leak credentials, host configs, or SSH keys.
- Relative-path bind mounts can point elsewhere if the working directory or CI checkout changes; resolve to absolute paths before reviewing.
- Shared named volumes mounted across multiple services can create data channels and expand blast radius.

### 5.3. Choose Narrow, Read-Only Mounts Whenever Possible

```yaml
services:
  api:
    read_only: true
    volumes:
      - type: bind
        source: ./config/public
        target: /app/config
        read_only: true
      - type: volume
        source: api-data
        target: /var/lib/api
    tmpfs:
      - /tmp:size=33554432,mode=1777
volumes:
  api-data:
```

This example is illustrative; verify:

- `./config/public` resolves to the right directory and contains no secrets or out-of-scope symlinks.
- The container process has the appropriate UID/GID to read config files and write to the volume.
- How much space `/tmp` needs, whether mode 1777 is required, and whether mount options are appropriate.
- `api-data` has an owner, retention, backup, and cleanup policy.
- Only volumes that truly need writes are writable; prefer separating uploads/business data onto durable storage.

Parsing behavior and tmpfs options depend on the Compose/Engine version; inspect the resolved config and test in a lab environment.

### 5.4. Read-Only Root Filesystem

```yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp:size=33554432
    cap_drop: [ALL]
```

When enabling `read_only`:

1. Identify all paths the application needs to write to: `/tmp`, cache, uploads, PID files, Unix sockets, logs.
2. Redirect logs to stdout/stderr, and cache/temp files to a quota-bounded volume/tmpfs.
3. Grant writable mounts only for permitted data.
4. Run smoke tests covering startup, graceful shutdown, healthchecks, and error paths.
5. Verify the service does not "self-modify" using root/privileged permissions.

If an app fails because it needs to write to `/var/cache/app`, do not disable `read_only` globally right away; grant a dedicated mount and verify permissions. A read-only rootfs does not stop modifications to RW volumes or data exfiltration over the network.

### 5.5. Short Syntax vs. Long Syntax

Examples equivalent in intent (verify against your Compose version):

```yaml
services:
  api:
    volumes:
      - "./config/public:/app/config:ro"
      - type: bind
        source: ./certs/public-ca
        target: /etc/ssl/certs/custom
        read_only: true
```

Short syntax is concise but can obscure details such as creating the source path if missing. Long syntax describes bind mount options more explicitly across Compose implementations. Reviewers should inspect the resolved source path, permissions, symlinks, actual existence, and directory creation behavior; do not approve a bind mount simply because the path "looks safe".

### 5.6. Mounting Secrets and Configuration

Do not mount a `.env` file containing database passwords into the web root or source directory. For non-sensitive config, use `configs` or `:ro` bind mounts of reviewed files. For secrets, prefer a secret manager/Compose secrets, and carefully review lifecycle and host permissions.

**Hard truth:** Standalone Compose using local file-based secrets generally lacks the storage/distribution guarantees of a secret manager or Kubernetes encrypted Secrets. The source file may still sit in plaintext on the host and be readable by anyone with Docker daemon access. Choose the mechanism based on your deployment architecture.

### 5.7. Devices, GPUs, and Other Runtime Sockets

Any `devices`, `device_cgroup_rules`, `gpus`, or mounts of host sockets such as Podman/Docker/containerd, DBus, kubelet, or cloud agents require separate review. A container with device access can break out of normal application scope.

Do not grant devices/capabilities for performance without a real need and audit. If GPU/accelerator access is required, consult the platform's driver/plugin and security guidance, mapping only the minimum required devices/capabilities.

### 5.8. Named Volumes Do Not Automatically Have Backups

`docker compose down -v` can **delete named volumes** managed by the project (depending on definition and context). Never include this command in a generic production "lab cleanup" runbook. A safe strategy requires:

- Volume inventory and classification (cache, temporary, durable business data).
- Backup, retention, and restore testing.
- Encryption/mount permissions, storage driver, and host access policy.
- A decommissioning plan that avoids losing DBs/uploads.

## 6. Secrets, Configs, Environment, and Docker Build Context

### 6.1. Where Credentials Easily Leak

| Location | Issue |
|---|---|
| `environment: DB_PASSWORD=...` in Compose | Secret sits in Git/file/rendered config, visible via container inspect |
| `env_file: .env.production` | Plaintext file easily committed/uploaded; contents enter container env |
| Dockerfile `ARG`/`ENV` | Can leak in image config/history/build metadata/logs |
| RW bind mount of secrets directory | App or attacker in container can modify/steal secrets |
| `docker compose config` output | Resolved environment values can be printed to stdout/logs |
| `docker compose run -e TOKEN=...` | Command history/process arguments/CI logs can capture secret |
| Debug logging `printenv` / config dumps | Exposes passwords/tokens in log collectors/tickets |
| Docker socket mount | Can access containers/env/volumes via daemon API |

### 6.2. Anti-Pattern Example

```yaml
# DO NOT DEPLOY
services:
  api:
    image: example.invalid/api:latest
    environment:
      DB_PASSWORD: "example-password"
      API_TOKEN: "example-token"
    env_file:
      - .env.production
```

Do not try to "secure" secrets by Base64-encoding them, converting YAML to JSON, or disguising variable names. Base64 is not encryption. Minimize putting secrets in environment variables, as env vars can be read via debug/inspect/crash diagnostics depending on system permissions.

### 6.3. File-Based Compose Secrets (If Supported by Platform)

```yaml
services:
  api:
    image: registry.example.invalid/team/api@sha256:REPLACE_WITH_VALID_DIGEST
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password
```

This assumes the application supports the `DB_PASSWORD_FILE` convention and reads its value from the file. Compose does not automatically give `*_FILE` variables secret-aware behavior; that logic belongs to the app or image entrypoint.

Points to review:

- Source `./secrets/db_password` is not in Git, the build context, or CI artifacts.
- The host path is created, permissioned, and protected via a secret manager/automation.
- The secret is mounted only into services that need it, not into every service.
- The app does not log the file content or copy the secret to a writable volume.
- Rotation semantics: replacing the source file does not mean every process reloads the new secret automatically; verify app reload/rollout behavior.
- Standalone Compose secrets do not necessarily provide built-in encryption at rest or rotation like a dedicated secret manager.

### 6.4. Distinguishing `configs` and `secrets`

`configs` distributes non-confidential configuration; it can be mounted read-only. Do not use `configs` for private keys or tokens out of convenience. A public CA certificate file can be a config, whereas a private key must be managed as a secret.

### 6.5. Safe Environment Interpolation

Example requiring an image digest variable:

```yaml
services:
  api:
    image: "registry.example.invalid/team/api@sha256:${APP_IMAGE_DIGEST:?APP_IMAGE_DIGEST_REQUIRED}"
```

This is a template; the variable must contain a valid SHA-256 hash matching the registry manifest, not an arbitrary string. Validation must verify format and artifact identity; interpolation syntax alone does not guarantee a trustworthy digest.

For non-sensitive values like `APP_ENV=production`, `environment` is fine. For database passwords, use secret mounts/integrations. If an application only supports environment secrets, evaluate the tradeoff and restrict env permissions/visibility per policy; do not claim it is equivalent to a secret file.

### 6.6. Secrets and Compose `build`

If Compose includes `build:`:

- Keep secret files out of the build context.
- Maintain a proper `.dockerignore` and secret scanning.
- Never pass secrets via `build.args` as they can leak via metadata/history/logs.
- Use BuildKit secret/SSH mounts for build steps needing private packages per Docker guidance.
- BuildKit secret mounts do not protect against a script intentionally writing the secret into build outputs/cache/logs.
- Do not hand registry push credentials to a Dockerfile `RUN`; registry login/push belongs on a trusted CI runner.

### 6.7. Rotation and Audit

A securely delivered secret that is never rotated remains a risk. Every secret reference should document:

| Attribute | Required Details |
|---|---|
| Owner | Responsible team/app |
| Consumer | Which service/container uses it |
| Scope | Which repository/database/API actions |
| Issuer/store | Secret manager, cloud IAM, file backend |
| TTL/expiry | Short-lived token or static secret with rotation schedule |
| Reload | App hot reload, restart, or recreate |
| Revoke | Who revokes the token and verifies effectiveness |
| Audit | Who accessed the secret, when, and the outcome |

Never copy secret values into the inventory. On secret exposure, rotate/revoke first; merely deleting YAML or hiding logs does not revoke a leaked credential.

## 7. Ports, Networks, Service Discovery, and Egress

### 7.1. `ports` Is Not `expose`

```yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8080"
  database:
    expose:
      - "5432"
```

- `ports` publishes a container port to a **host** address/port.
- `expose` documents internal ports and **does not publish to the host**; on a user-defined Docker network, services can connect by service name and app port even without `expose`, depending on network policy.
- Binding `127.0.0.1` restricts to host IPv4 loopback per implementation, though you should check Docker Engine version and host networking behavior; do not treat it as application access control.
- Short form `"8080:8080"` typically publishes on all interfaces by Docker default, not just localhost.

**Key point:** Publishing to loopback is still reachable by other processes on the same host, SSH tunnels, reverse proxies, or special network configurations. Combine with host firewall, authentication, and threat modeling.

### 7.2. Network Segmentation

```yaml
services:
  api:
    networks:
      - frontend
      - backend
  database:
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

Intended pattern:

- `api` receives traffic from frontend/reverse proxy and connects to `database` over `backend`.
- `database` sits only on `backend` with no `ports` published.
- `internal: true` requests that the network restrict external connectivity per the Docker network driver/Engine semantics.

**Limitations:** A service attached to both `frontend` and `backend` becomes a pivot path if compromised. `internal: true` does not replace a host firewall, application auth, or granular network policy. An internal network may also block egress needed for updates/telemetry; test real traffic paths.

### 7.3. The Default Network Is a Shared Project Network

If no networks are specified, Compose typically creates a default network for the project, allowing services to communicate with one another. Thus, not publishing a database port does not mean **other containers in the project** are blocked from reaching the database.

Actively design networks around trust boundaries, audit which services attach to which networks, and restrict DB accounts per application.

### 7.4. Host Network Bypass

```yaml
# PATTERN TO ESCALATE, DO NOT DEPLOY BY DEFAULT
services:
  api:
    network_mode: host
```

`network_mode: host` alters network isolation and port publication; with host networking, a service can bind host ports directly and Compose `ports` does not behave the same as in bridge networking. Review the host firewall, listeners, network ACLs, cloud security groups, and other services on the host. Prefer bridge/user-defined networks whenever feasible.

### 7.5. Service DNS and Aliases

Services on the same Compose network typically reach each other via DNS by service name. Never hard-code container IPs because they change on recreate. Aliases or network sharing requiring review:

- Colliding aliases can route traffic to an unintended service.
- `extra_hosts` can alter hostname resolution.
- `dns`/`dns_search` can send queries through untrusted resolvers.
- `network_mode: service:...` shares a network namespace, altering boundaries between containers.

Do not treat a DNS name as service authentication. Use TLS/mTLS or app-level auth for sensitive data.

### 7.6. Ingress/Egress Review

| Flow | What to Verify | Risk Mitigation |
|---|---|---|
| Internet → reverse proxy | Public ports, TLS, rate limits, auth, WAF if needed | Expose only the proxy; never expose DB |
| Proxy → API | Network attachment, service DNS, exact port | Dedicated network; only required listeners |
| API → DB | Host, port, credentials, TLS, DB user privilege | Backend network, DB auth, least privilege |
| API → Internet | Target domains/IPs, metadata endpoints | Egress policy/firewall/proxy at supporting layer |
| Monitoring → Service | Are metrics/debug endpoints sensitive? | Bind internally and require auth/TLS |
| CI/host → Docker daemon | Who controls containers? | RBAC/host access; never share socket |

Docker Compose `networks` primarily define membership/drivers—they are **not** a granular L3/L4 policy system like Kubernetes NetworkPolicy. When strict egress/ingress allowlisting is needed, add external host firewalls, proxies, or network controls.

### 7.7. IPv4 and IPv6

Review hostnames, interface bindings, IPv6 listeners, reverse proxies, and host firewalls. A rule that only checks `0.0.0.0` can miss `::` or other port-publishing mechanisms. Check actual host listeners and external network paths in an authorized environment.

## 8. Resource Limits, Logs, and Preventing Resource Exhaustion

### 8.1. Look Beyond CPU and RAM

A container can degrade availability through:

- Memory exhaustion/OOM.
- CPU starvation.
- Fork bombs/PID exhaustion.
- Disk/inodes from logs, temp files, or uploads.
- Excessive file descriptors/sockets.
- Docker daemon/build cache or volume growth.
- Connection pool exhaustion or retry storms against the database.

Compose reviews should establish a resource budget per host and per service, not just `mem_limit`.

### 8.2. Resource Limit Example

```yaml
services:
  api:
    mem_limit: 256m
    cpus: "0.75"
    pids_limit: 128
    ulimits:
      nofile:
        soft: 1024
        hard: 4096
```

This is an example for a lightweight service, not a universal quantitative recommendation. Actual enforcement of resource controls depends on the Compose implementation, Docker Engine, Linux cgroups, host support, and deployment mode. If `deploy.resources` is used alongside `mem_limit`/`cpus`, understand consistency requirements and verify **effective limits** after creating the container in a lab.

### 8.3. Regarding `deploy.resources`

```yaml
services:
  api:
    deploy:
      resources:
        limits:
          cpus: "0.75"
          memory: 256M
        reservations:
          memory: 64M
```

The Compose Specification defines `deploy`, but reservation/limit enforcement can vary across Compose versions, Engines, and deployment modes. **Do not rely on YAML alone** to conclude the host enforces limits. In a lab, use inspect/metrics to check cgroups and resource usage. In production reviews, record the version and actual enforcement behavior.

### 8.4. Logging and Retention

Example for a Docker logging driver that supports these options:

```yaml
services:
  api:
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

This is one **option**, not a guarantee that every host uses `json-file` or supports identical options. If the platform uses `local`, `journald`, Fluentd, syslog, or remote logging, adjust to match the driver. Check:

- Log rotation/retention/quotas.
- No passwords, access tokens, private keys, or full env logged.
- Audit logs cannot be modified/deleted by the app.
- Sufficient application/security events collected for investigation.
- Sensitive logs protected by RBAC and retention policy.

### 8.5. Restart Policies and Failure Loops

```yaml
services:
  api:
    restart: unless-stopped
    stop_grace_period: 30s
    init: true
```

- Restart policies control behavior on process exit or daemon restart, but **do not fix application bugs**.
- `init: true` helps handle signals and reap zombie processes in certain workloads.
- `stop_grace_period` gives the app time to shut down/flush state and should align with database/drain behavior.

If a service crashes repeatedly due to memory limits or permissions, a restart loop can mask the incident and increase load. Ensure alerts, orchestrator backoff, and rollback procedures are in place.

### 8.6. Monitoring Ephemeral Storage

`read_only: true` plus tmpfs/volumes does not eliminate all disk risks:

- Named volumes can fill up.
- Log drivers still write on the host.
- Uploads/DB state can grow continuously.
- Image layers and build cache consume separate disk space.
- tmpfs uses memory and can trigger OOM if unbounded.

Set alerts for CPU/RAM/PIDs, disk/inodes, per-volume usage, log growth, and Docker daemon health. Never clean production volumes with `down -v` or broad prunes.

## 9. Image Identity, Builds, and Supply-Chain Gates

### 9.1. Tags Are Not Immutable Artifacts

```yaml
# NOT RECOMMENDED FOR PRODUCTION
services:
  api:
    image: registry.example.invalid/team/api:latest
```

A tag can point to a different digest after a new push. To know the exact bytes deployed, reference an approved digest or use a release system that signs/pins digests.

```yaml
services:
  api:
    image: registry.example.invalid/team/api@sha256:REPLACE_WITH_REAL_DIGEST
```

Replace the placeholder with the real digest of the corresponding manifest. With a multi-platform OCI index, understand the relationship between the index digest and per-platform manifests, check which host architecture runs the image, and ensure SBOMs/scans cover that platform.

### 9.2. Compose Does Not Automatically Verify Signatures or SBOMs

Pinning an image digest in Compose controls artifact identity, but **does not prove a trusted signer**. The pipeline should:

1. Verify source provenance/build workflow.
2. Generate an SBOM for the final image and relevant platforms.
3. Scan for vulnerabilities/secrets/misconfigurations with an up-to-date DB per policy.
4. Verify signatures/attestations from an approved signer.
5. Record gate results tied to the digest.
6. Grant deploy permission only after approval.
7. Verify the actual host pulls/runs that exact digest.

A container can use a signed image and still be dangerous if Compose grants `privileged`, mounts a host socket, or exposes a DB port.

### 9.3. `build:` in Production Compose

```yaml
# REQUIRES SEPARATE REVIEW
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: registry.example.invalid/team/api:release
```

If a production file contains `build:`, the reviewer must determine whether the deployment command builds on the host or only pulls a released image. Source paths/build contexts can change; building locally on a production host can bypass pipeline SBOM, scanning, signing, and approval gates.

The sound approach is to build/test/scan/sign in trusted CI and deploy the **approved digest**, rather than rebuilding ad hoc on production servers. If building on the host is genuinely required, govern supply chain, secrets, and provenance equivalently.

### 9.4. Pull Policies and Host Caching

`pull_policy` and CLI flags can affect when Compose pulls an image while image layers are cached on the host. Digest pinning reduces drift but does not replace re-scanning when new advisories emerge. Never treat "container started successfully" as proof that a new image was vetted.

### 9.5. Image Labels and Metadata

Include non-secret metadata for:

- Source repository/commit.
- Build ID, dependency/SBOM reference.
- Version/release owner, support lifecycle.
- Base image digest and maintainer contact.

Never store API keys, passwords, or private URLs with credentials in labels; image metadata can be read by anyone able to pull/inspect the image.

## 10. Healthchecks, Startup Order, and Lifecycle

### 10.1. `depends_on` Alone Does Not Guarantee Readiness

```yaml
services:
  api:
    depends_on:
      database:
        condition: service_healthy
  database:
    image: registry.example.invalid/team/db@sha256:REPLACE_WITH_REAL_DIGEST
    healthcheck:
      test: ["CMD", "/app/check-database"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 20s
```

This snippet only works if the real image contains the `/app/check-database` executable and supports the command. Never copy healthchecks from another image without checking. `depends_on` with `service_healthy` can make Compose wait for the dependency to become healthy during startup as supported by the Compose version; it **does not** guarantee the dependency stays healthy afterward, does not replace application retry/backoff/reconnection logic, and is not HA.

### 10.2. Designing Security-Meaningful Healthchecks

A good healthcheck:

- Tests the minimum functionality actually needed to serve traffic.
- Uses reasonable intervals/timeouts/retries to avoid self-DoS from excessive probing.
- Does not call endpoints that return secrets or debug metadata.
- Does not pass passwords/tokens in command arguments visible in inspect/process lists.
- Does not depend on curl/wget if minimal images lack them.
- Does not use `test: ["CMD-SHELL","..."]` vulnerable to command injection from untrusted variables.
- Distinguishes liveness and readiness per platform; a single Compose healthcheck does not provide full Kubernetes probe semantics.

### 10.3. Startup Order Is Not Authorization

A service starting after the database does not mean the database only accepts connections from that service. Require DB user authentication, TLS where appropriate, network segmentation, and credential scoping. `depends_on` is a lifecycle dependency, not a firewall.

### 10.4. Restarts, Stops, and Volumes

When reviewing `restart`, `stop_grace_period`, `init`, `stop_signal`, and volumes, ask:

- If the service crashes, could a restart loop overload the backend?
- Does the app handle SIGTERM/graceful shutdown and flush state properly?
- Could data be lost during container recreation?
- On node/daemon reboot, do services start according to the intended policy?
- Does an unhealthy healthcheck automatically restart the service? Not automatically like Kubernetes liveness; verify Engine/Compose behavior and monitoring.
- Are there backups/restores for stateful volumes?

### 10.5. Logs Should Reflect Root Causes

Never set `privileged: true` when a healthcheck fails. Read redacted logs and check image command/user/mounts/resources/DNS/connectivity. Permission errors usually indicate missing writable paths or mismatched UID/GID; elevating privileges hides the symptom while introducing severe risk.

## 11. Change Review with Profiles, Overrides, and Deployment Environments

### 11.1. One Configuration Can Have Multiple Deployment Paths

```text
Repo:
  compose.yaml
  compose.dev.yaml
  compose.production.yaml
  .env.example

Commands (sample):
  developer: docker compose -f compose.yaml -f compose.dev.yaml up
  staging:   docker compose -f compose.yaml -f compose.production.yaml --profile staging up
  prod:      docker compose -f compose.yaml -f compose.production.yaml up
```

**Review all permitted production paths.** If a developer profile contains a privileged debug container, ensure it cannot be accidentally activated on a production runner or bypass policy.

### 11.2. Locking Deployment Inputs

In a change request, record:

1. Commit SHA containing the Compose files and related Dockerfiles.
2. Exact list of `-f` files in order.
3. Allowed profile names and the conditions enabling them.
4. Environment schema and required non-secret variables.
5. Image digests/platforms deployed, plus signature/SBOM/scan references.
6. Docker Compose plugin/Engine version and Docker context.
7. Changes to mounts/networks/ports/privileges/resources.
8. CI check results, approvers, and rollback plan.

### 11.3. Signs of Configuration "Drift"

- A production host has an untracked `compose.override.yaml` outside Git.
- Same command but different `COMPOSE_PROFILES` environment variable.
- A bind address variable changed from `127.0.0.1` to `0.0.0.0`.
- Dev uses `.env`, CI uses a variable store, prod uses different shell exports.
- An image tag points to a new digest without a change request.
- A Docker Engine upgrade alters networking/resource/cgroup behavior.
- Direct hotfixes to Compose on the host without updating source.
- Restarting containers via standalone `docker run` outside Compose management.

Drift detection must compare actual runtime config/app identity against the approved baseline, not just YAML text.

### 11.4. Classifying Overrides

| Override | When Potentially Valid | When Escalation Is Required |
|---|---|---|
| Local source bind mount | Personal dev environment | Production mounting entire repo RW |
| Localhost debug port | Isolated lab | Production public debug endpoint |
| `privileged`/host namespace | Dedicated agent with separate threat model | Web/DB app running privileged to bypass errors |
| Writable volume | Required app state with backups | Mounting host root or `docker.sock` |
| Env flags | Non-secret app behavior | Plaintext secrets or disabling auth |
| Resource increase | Per capacity plan | Unbounded limits starving the host |
| Extra profile | Approved jobs/migrations | Debug/admin service enabled by default profile |

### 11.5. Security Review Only Applies to the Final Configuration

If `compose.yaml` has `read_only: true` while `compose.production.yaml` overrides it to `false`, the decision must be based on the merged config. Conversely, if a base file contains debug settings unused in production, you still must check who can activate that profile, though you should not claim the service runs privileged in production if production never enables it.

## 12. Reference Compose Template for Review

### 12.1. Example Architecture

The example includes:

- `proxy` receiving traffic **on host loopback** to connect with an external reverse proxy/ingress (if any).
- `api` able to reach both `frontend` and `backend`, with no host ports published.
- `database` placed only on the internal `backend`, with no host ports published.
- `api` and `database` using a file-based database password secret.
- Images referencing digest placeholders; in practice, replace with approved digests.

No real images, secret sources, or runtimes are created in this lesson. The template is a **reference architecture for review**—it cannot be run directly until digests are replaced and healthchecks, image users, data paths, resource limits, and approved secret provisioning are verified.

### 12.2. Illustrative File

```yaml
name: security-lab

services:
  proxy:
    image: registry.example.invalid/team/proxy@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    ports:
      - target: 8080
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
    networks:
      - frontend
    tmpfs:
      - /tmp:size=33554432,mode=1777
    mem_limit: 128m
    cpus: "0.50"
    pids_limit: 64
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 3s
      retries: 3
    depends_on:
      api:
        condition: service_healthy
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  api:
    image: registry.example.invalid/team/api@sha256:REPLACE_WITH_REAL_DIGEST
    user: "10001:10001"
    read_only: true
    cap_drop: [ALL]
    security_opt:
      - no-new-privileges:true
    environment:
      DB_HOST: database
      DB_PORT: "5432"
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - frontend
      - backend
    tmpfs:
      - /tmp:size=33554432,mode=1777
    mem_limit: 256m
    cpus: "0.75"
    pids_limit: 128
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 3s
      retries: 3
    depends_on:
      database:
        condition: service_healthy
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

  database:
    image: registry.example.invalid/team/database@sha256:REPLACE_WITH_REAL_DIGEST
    # USER/capabilities/read_only to be selected after inspecting the real DB image.
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - type: volume
        source: db-data
        target: /var/lib/database
    networks:
      - backend
    mem_limit: 512m
    cpus: "1.00"
    pids_limit: 128
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 20s
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  db-data:

secrets:
  db_password:
    file: ./secrets/db_password
```

### 12.3. Reading the Template Properly

**Intentional design choices:**

- `proxy` publishes on host loopback; `api` and `database` declare no `ports`.
- `database` attaches only to internal `backend`.
- `proxy`/`api` drop capabilities, run non-root, and use a read-only rootfs.
- Writable temp data goes into tmpfs; `database` uses a dedicated named volume.
- Passwords are not literal values in `environment`.
- Healthchecks use a hypothetical in-image executable without embedded credentials.
- Logging includes sample rotation.
- Images pin digest placeholders; real workflows require signing/scanning/verification.

**Items to complete before deploying:**

1. Valid real digests, signed/SBOM'd/scanned and matching target platforms.
2. Does the app have the healthcheck executable and actually read `DB_PASSWORD_FILE`?
3. Which data path `/var/lib/database` and UID/GID does the database image support? Can read-only rootfs and `cap_drop` be enabled?
4. Do volumes have backup/encryption/owner/retention? Are host secret files protected and rotated?
5. Is public ingress needed beyond loopback? If so, what reverse proxy/TLS/auth/firewall sits in front?
6. Have resource limits been capacity-tested and verified as enforced by the Engine?
7. Does `api` egress through `frontend` fit the threat model?
8. Do service startup/shutdown meet availability and recovery requirements?

**Never label a file a "secure production config" just because it contains many security flags.** If the image is incompatible, the secret mechanism is weak, or the host Docker socket is exposed, the overall deployment remains insecure.

### 12.4. "Reference" vs. "Ready-to-Launch Configuration"

When studying, do not copy placeholder manifests into production. Safe examples avoid **accidentally including real credentials** in documentation; hence digests and executables are hypothetical. Practical exercises start with **static review and config validation using non-secret placeholders**, then test reviewed images only inside an authorized sandbox lab.

## 13. Anti-Pattern Detection Exercise: An Intentionally Flawed Compose File

### 13.1. Flawed Sample to Read, Not Run

```yaml
# INSECURE EXAMPLE — DO NOT RUN docker compose up.
services:
  web:
    image: registry.example.invalid/team/web:latest
    user: "0:0"
    privileged: true
    pid: host
    cap_add:
      - SYS_ADMIN
    security_opt:
      - seccomp=unconfined
      - apparmor=unconfined
    ports:
      - "8080:8080"
      - "9000:9000"
    volumes:
      - "/:/host"
      - "/var/run/docker.sock:/var/run/docker.sock:ro"
      - "./:/app:rw"
    environment:
      API_TOKEN: "EXAMPLE_DO_NOT_USE"
      DEBUG: "true"
    mem_limit: 0
    logging:
      driver: json-file

  database:
    image: postgres:16
    ports:
      - "5432:5432"
    environment:
      POSTGRES_PASSWORD: "EXAMPLE_DO_NOT_USE"
    volumes:
      - "./db-data:/var/lib/postgresql/data:rw"

  inspector:
    image: registry.example.invalid/team/diagnostics:latest
    network_mode: host
    profiles: ["debug"]
```

This sample uses **dummy** credentials, a `.invalid` registry hostname, and tags unsuitable for real environments. It is written for learning risk identification, not for deployment. `mem_limit: 0` may be invalid or meaningless depending on the implementation; reviewers should recommend values based on capacity rather than testing on a shared host.

### 13.2. Analysis of 24 Common Issues

| # | Issue | Review Level | Why |
|---|---|---|---|
| 1 | `privileged: true` | Block/Escalate | Overly broad host privileges |
| 2 | `user: "0:0"` | Must fix | Process runs as root |
| 3 | `pid: host` | Block/Escalate | Shares host PID namespace |
| 4 | `cap_add: SYS_ADMIN` | Block/Escalate | Privileged capability |
| 5 | `seccomp=unconfined` | Block/Escalate | Disables syscall filtering |
| 6 | `apparmor=unconfined` | Block/Escalate | Disables LSM profile |
| 7 | `ports "8080:8080"` | Needs review | Binds without specifying host IP |
| 8 | `ports "9000:9000"` | Block if debug | May expose admin/debug endpoint |
| 9 | `/:/host` | Block/Escalate | Exposes host filesystem to container |
| 10 | Docker socket `:ro` | Block/Escalate | Read-only mount does not block Docker API |
| 11 | `./:/app:rw` | Must fix | RW source mount enables tampering/persistence |
| 12 | Literal `API_TOKEN` | Block | Secret in YAML/environment |
| 13 | `DEBUG=true` | Needs review | Debug mode increases exposure/log data |
| 14 | `mem_limit: 0` | Must fix | Missing budget can cause resource exhaustion |
| 15 | Logging lacks retention | Must fix | Host disk/inodes can fill up |
| 16 | Database port published | Block if unneeded | Exposes database to host |
| 17 | Literal database password | Block | Secret in YAML/env |
| 18 | Database RW host bind | Needs review | Ownership, backup, permissions, symlinks |
| 19 | Tags `latest`/`postgres:16` | Must fix | No digest pinning, supply-chain drift |
| 20 | Debug profile host network | Block/Escalate | Profile could be activated in production |
| 21 | Missing appropriate resource/pids limits | Needs review | CPU/RAM/PIDs/DoS |
| 22 | Missing healthchecks | Needs review | No readiness signal / hard to operate |
| 23 | No frontend/backend network separation | Needs review | Broad default project network |
| 24 | No separation between release build and deployment | Needs review | Missing pipeline evidence/provenance |

Not every item requires the same fix: for example, a `:ro` bind mount can be suitable for public config, whereas `docker.sock:ro` remains especially dangerous. Prioritize by threat model, service reality, and policy, with clear rationale.

### 13.3. Expected Review Output

| Field | Example |
|---|---|
| Finding ID | COMPOSE-SEC-001 |
| File/service/field | compose.yaml / web / privileged |
| Severity | Critical (per internal policy) |
| Evidence | `privileged: true` in resolved config |
| Risk | Host compromise if container is exploited |
| Required change | Remove privileged; replace with evidence-backed least privilege |
| Owner | Application/Platform team |
| Verification | Config review + runtime inspect in sandbox |
| Exception | If any, approver and expiry |

Every issue must trace back to the **resolved configuration** and be verified after remediation—never write vague notes like "harden container".

## 14. Lab A — Review and Validate Configuration **Without Deploying**

### 14.1. Objective

Lab A uses only Compose files **containing no real secrets**, pulls no images, and creates no containers. Learners will:

1. Recognize that an insecure config can still be syntactically valid.
2. Check Compose files using the CLI in config-read-only mode.
3. Observe how interpolation, overrides, and profiles affect the effective configuration.
4. Record issues, severity, evidence, owner, and post-fix verification steps.
5. Distinguish a validation tool PASS from a security review PASS.

**Prerequisites:** A matching Docker Compose v2 plugin / Compose Specification is available in your assigned VM/lab, but **do not use a production Docker daemon/registry**. Do not run `up`, `run`, `build`, `pull`, `down`, or `prune` during this static lab.

### 14.2. Hypothetical Source File

Save the following example in a separate lab directory as `compose.review.yaml`. It contains no real tokens and is not a production manifest:

```yaml
name: compose-review-lab
services:
  api:
    image: busybox:1.36
    user: "0:0"
    privileged: true
    ports:
      - "8080:8080"
    volumes:
      - "./review-data:/data:rw"
    environment:
      APP_MODE: "debug"
    command: ["sh", "-c", "sleep 3600"]
  database:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    ports:
      - "5432:5432"
```

Both images are placeholders for the parser lab, not verified-safe images. The configuration **intentionally contains security flaws** and must not be run. `review-data` is a hypothetical path name; do not create it for deployment.

### 14.3. Validate Syntax Without Printing Resolved Config

```bash
docker compose version
docker compose -f compose.review.yaml config --quiet
```

Syntax validation can PASS even though `privileged: true`, root execution, and public ports remain present. This is precisely why security policy/linting is required.

If your Compose version rejects a flag or reports YAML errors, record the version and error type; do not elevate host privileges or start containers to "see if it works" in a static lab.

### 14.4. Build a Findings Table

| Field | Expected Result |
|---|---|
| api.privileged | FAIL — overly broad privileges |
| api.user | FAIL — root |
| api.ports | REVIEW/FAIL — binds all interfaces |
| api.volumes | REVIEW — RW bind and relative path |
| api.image | REVIEW — tag not digest-pinned |
| api.environment | REVIEW — debug; no password in fixture |
| api.cap_drop | REVIEW — missing capability hardening |
| api.security_opt | REVIEW — missing explicit no-new-privileges |
| api.read_only | REVIEW — missing read-only rootfs |
| api.resources | REVIEW — missing memory/PID budgets |
| database.ports | FAIL — database published to host |
| database.network | REVIEW — no backend isolation |
| database.image | REVIEW — tag not digest-pinned |
| services.healthcheck | REVIEW — missing health/operational design |

Not every linter finding is a provable vulnerability; assign severity based on threat model and policy. For example, a sample running `sleep` does not strictly need read-only volumes, but the goal is practicing risk checks on realistic Compose patterns.

### 14.5. Remediate Each Group Without "Security Downgrades"

Remediation guidance:

- Remove `privileged` and root user; add `cap_drop: [ALL]` and `no-new-privileges`.
- Publish only proxy/API if required; default to `127.0.0.1` binding in the lab.
- Do not publish the database port; attach the database to a dedicated backend network.
- Use policy-governed named volumes instead of broad RW bind mounts for stateful apps.
- Use `read_only: true` + narrow tmpfs/writable data paths.
- Select approved image digests in real deployments.
- Add resource budgets, image-compatible healthchecks, and log retention.

**Functional testing** is what determines control compatibility. `docker compose config --quiet` does not prove a non-root process will start successfully or that volume ownership is correct.

### 14.6. Test Interpolation Changes with Safe Fixtures

Sample:

```yaml
services:
  proxy:
    image: busybox:1.36
    ports:
      - "${BIND_IP:-127.0.0.1}:8080:8080"
    command: ["sh", "-c", "sleep 3600"]
```

When `BIND_IP` is unset, the intent is loopback. If a runner sets `BIND_IP=0.0.0.0`, it becomes public. Learners can use **non-sensitive dummy variables** to inspect config, without running `up`:

```bash
# Run in the lab VM Bash shell only after saving the file properly.
BIND_IP=127.0.0.1 docker compose -f compose.bind.yaml config --quiet
BIND_IP=0.0.0.0 docker compose -f compose.bind.yaml config --quiet
```

`--quiet` does not display the difference; to compare, learners may view rendered output only if the file contains no credentials and is run inside a private lab terminal, never saved to public CI logs/tickets.

### 14.7. Negative Test for the Validator

Introduce invalid YAML in a separate copy (such as broken indentation), then run `config --quiet`. The result must be nonzero/error and must not be ignored by CI. In production pipelines, distinguish:

- **VALIDATION_PASS:** YAML/Compose schema/interpolation valid.
- **VALIDATION_FAIL:** Syntax/semantic/variable error.
- **SECURITY_REVIEW_PASS:** Policies and exceptions approved.
- **RUNTIME_VERIFIED:** Effective controls/behavior tested after deployment in a test environment.

These four labels must never be used interchangeably.

## 15. Lab B — Policy-as-Code to Catch Compose Flaws in CI

### 15.1. Why Linters Supplement Rather Than Replace Reviewers

Automated rules quickly block `privileged`, Docker socket mounts, or public database ports. However:

- They cannot tell what default UID an image uses without inspecting image metadata.
- They do not know whether a public port is protected by a reverse proxy/firewall.
- They do not know whether a secret file is encrypted/managed by a secret manager.
- They cannot automatically detect every symlink/mount source or host-specific behavior.
- They do not prove real host AppArmor/SELinux/cgroup enforcement.

Therefore, policy checks are an **automated gate layer**, not a final safety verdict.

### 15.2. Inputs to the Policy Engine

Recommended flow in a **lab VM with dummy variables only**:

```text
Reviewed Compose source + allowed profiles + dummy environment
       |
       v
docker compose ... config --format json
       |
       v
Policy checker (read-only JSON; DO NOT print secret values)
       |
       v
Warnings/errors with service, field, rule ID
```

In production, never store or render resolved JSON containing production secrets into artifacts or logs. You can combine redacted source YAML checks with structured output stripped of sensitive fields, or run policy checks inside an isolated, access-controlled CI environment.

### 15.3. Python Checker for the Lab

Learners may save the following script as `review_compose.py` in their practice directory. Lesson authors **do not create scripts/files outside the assigned Markdown/YAML** and do not execute code. The script uses the Python 3 standard library, reads normalized Compose JSON from stdin, and prints **rule IDs only**, never environment values.

```python
#!/usr/bin/env python3
"""Policy demo: Compose normalized JSON -> findings; does not deploy."""
import json
import re
import sys

try:
    doc = json.load(sys.stdin)
except (ValueError, UnicodeError) as exc:
    print("ERROR:INVALID_JSON_INPUT", type(exc).__name__)
    sys.exit(2)

services = doc.get("services")
if not isinstance(services, dict) or not services:
    print("ERROR:NO_SERVICES")
    sys.exit(2)

findings = []

def report(severity, service, rule):
    # Do not print env values or Docker auth config.
    findings.append((severity, service, rule))

def volume_source(item):
    if isinstance(item, dict):
        return str(item.get("source") or "")
    # For Linux short syntax in lab fixtures only.
    return str(item).split(":", 1)[0]

def is_public_port(item):
    if isinstance(item, dict):
        ip = str(item.get("host_ip") or "0.0.0.0")
        return ip not in {"127.0.0.1", "::1"}
    value = str(item)
    return not (value.startswith("127.0.0.1:") or
                value.startswith("[::1]:"))

for name, svc in sorted(services.items()):
    if not isinstance(svc, dict):
        report("ERROR", name, "INVALID_SERVICE")
        continue

    if svc.get("privileged") is True:
        report("CRITICAL", name, "PRIVILEGED")
    if str(svc.get("pid", "")) == "host":
        report("CRITICAL", name, "HOST_PID")
    if str(svc.get("ipc", "")) == "host":
        report("CRITICAL", name, "HOST_IPC")
    if str(svc.get("network_mode", "")) == "host":
        report("CRITICAL", name, "HOST_NETWORK")

    caps = {str(c).upper() for c in (svc.get("cap_add") or [])}
    if caps & {"SYS_ADMIN", "SYS_MODULE", "DAC_READ_SEARCH"}:
        report("CRITICAL", name, "DANGEROUS_CAP_ADD")
    drops = {str(c).upper() for c in (svc.get("cap_drop") or [])}
    if "ALL" not in drops:
        report("REVIEW", name, "CAP_DROP_NOT_ALL")

    opts = {str(x).lower() for x in (svc.get("security_opt") or [])}
    if "seccomp=unconfined" in opts or "apparmor=unconfined" in opts:
        report("CRITICAL", name, "LSM_OR_SECCOMP_UNCONFINED")
    if "no-new-privileges:true" not in opts:
        report("REVIEW", name, "NO_NEW_PRIVILEGES_NOT_SET")

    if str(svc.get("user") or "") in {"0", "0:0", "root"}:
        report("HIGH", name, "EXPLICIT_ROOT_USER")
    elif not svc.get("user"):
        report("REVIEW", name, "VERIFY_IMAGE_DEFAULT_USER")
    if svc.get("read_only") is not True:
        report("REVIEW", name, "ROOTFS_NOT_READ_ONLY")

    for mount in svc.get("volumes") or []:
        source = volume_source(mount)
        raw = str(mount)
        if "docker.sock" in raw or "containerd.sock" in raw:
            report("CRITICAL", name, "RUNTIME_SOCKET_MOUNT")
        if source in {"/", "/etc", "/root", "/var/run"}:
            report("CRITICAL", name, "SENSITIVE_HOST_BIND")
        if isinstance(mount, dict):
            if mount.get("type") == "bind" and not mount.get("read_only"):
                report("REVIEW", name, "WRITEABLE_BIND_MOUNT")
        elif ":rw" in raw or raw.count(":") == 1:
            report("REVIEW", name, "POSSIBLE_WRITEABLE_BIND")

    if svc.get("devices") or svc.get("device_cgroup_rules"):
        report("HIGH", name, "DEVICE_ACCESS_REVIEW")

    # A public port may be valid for a proxy; do not auto-approve.
    for port in svc.get("ports") or []:
        if is_public_port(port):
            report("HIGH", name, "HOST_PORT_NOT_LOOPBACK")

    env = svc.get("environment") or {}
    keys = (env.keys() if isinstance(env, dict) else
            [str(e).split("=", 1)[0] for e in env])
    for key in keys:
        if (re.search(r"(PASSWORD|TOKEN|SECRET|PRIVATE_KEY)", str(key),
                      re.IGNORECASE) and not str(key).endswith("_FILE")):
            report("HIGH", name, "POSSIBLE_SECRET_IN_ENV")
            break

    image = str(svc.get("image") or "")
    if image and "@sha256:" not in image:
        report("REVIEW", name, "IMAGE_NOT_DIGEST_PINNED")
    if not svc.get("mem_limit") and not (svc.get("deploy") or {}).get("resources"):
        report("REVIEW", name, "MEMORY_BUDGET_NOT_DECLARED")
    if not svc.get("pids_limit"):
        report("REVIEW", name, "PIDS_LIMIT_NOT_DECLARED")

for severity, service, rule in findings:
    print(f"{severity}:{service}:{rule}")

blockers = {"CRITICAL", "HIGH", "ERROR"}
if any(severity in blockers for severity, _, _ in findings):
    sys.exit(1)
print("POLICY_DEMO_NO_BLOCKING_FINDINGS")
```

**Intentional limitations of this checker:**

1. Configurations granting privileges via other fields can still slip through. Scanners must be expanded per your threat model.
2. Missing `user` is only REVIEW because the image may define a non-root USER.
3. Public host port bindings on a reverse proxy may be justified; rules need managed allowlists.
4. `seccomp=unconfined`/AppArmor checks use simple string matching and do not cover every version/syntax.
5. Presence of `mem_limit`/`pids_limit` does not guarantee kernel enforcement.
6. A named volume source is not a host bind path; inspect `type`/mount metadata.
7. The script does not check image signatures, SBOMs, CVEs, user namespaces, SELinux labels, file permissions, or secret contents.
8. Never use this script as a complete policy to declare production secure.

### 15.4. Running the Checker in the Lab

If your environment has Compose CLI and Python, and **only with dummy files containing no real secrets**:

```bash
docker compose -f compose.review.yaml config --format json \
  | python3 review_compose.py
```

The command may return exit code 1 due to blocking rules; **that is expected** for the intentionally insecure file. If Compose normalization fails, Python will fail to parse JSON and exit 2; real pipelines should use shell `pipefail`/exit-code handling so Compose errors are never ignored.

If tools are unavailable, learners can apply the rules manually to the YAML in Section 13. Do not install a new Docker daemon or elevate host privileges just to finish the static exercise.

### 15.5. Expected Output from the Flawed File

You should see at least:

```text
CRITICAL:api:PRIVILEGED
HIGH:api:EXPLICIT_ROOT_USER
HIGH:api:HOST_PORT_NOT_LOOPBACK
HIGH:database:HOST_PORT_NOT_LOOPBACK
REVIEW:api:ROOTFS_NOT_READ_ONLY
REVIEW:database:ROOTFS_NOT_READ_ONLY
REVIEW:api:IMAGE_NOT_DIGEST_PINNED
REVIEW:database:IMAGE_NOT_DIGEST_PINNED
```

Output order and service names depend on whether you use `compose.review.yaml` from Section 14 or `INSECURE EXAMPLE` from Section 13. The output above assumes the Section 14 lab file with `api` and `database`. The checker will also emit additional REVIEW flags.

### 15.6. Negative Tests

In a copy of the lab file (without affecting production):

1. Remove `privileged: true` and verify `PRIVILEGED` disappears while other warnings remain.
2. Change the host port to `127.0.0.1:8080:8080`; note that localhost does not equal authenticated.
3. Add `read_only: true` and an appropriate tmpfs; linter warnings drop, though app runtime compatibility is not yet proven.
4. Use `image@sha256:<approved_real_digest>`; signature/provenance review is still required.
5. Set `environment: API_TOKEN: EXAMPLE` in the fixture; verify the checker catches the sensitive variable name.
6. Create a backend network and remove database `ports`; verify whether frontend can still reach DB over the real network.
7. Add an override file that turns `privileged` back on; verify the pipeline scans the **effective config**, not just the base file.

### 15.7. Evidence to Submit

Learners submit:

- Dummy source config and list of overrides/profiles.
- Docker Compose/Engine versions (if applicable).
- Pre-fix findings list and rationale.
- Remediated Compose file (lab only, not production).
- Validation/scan outputs from tools or justified manual analysis.
- Items that remain unverified due to missing image/host/runtime access.

Never submit secrets, resolved `docker compose config` containing production env, Docker auth configs, or outputs containing tokens.

## 16. Integrating Compose Review into CI/CD and Change Approval

### 16.1. Recommended Gate Pipeline

```mermaid
flowchart TD
  A["PR: Compose + overrides + env schema"]
  B["Source checks + secret scan"]
  C["Resolve effective configs in safe CI context"]
  D["Schema validation + policy-as-code"]
  E["Image digest + SBOM/CVE + signature/provenance"]
  F{"Pass or approved scoped exception?"}
  G["Block / review owner"]
  H["Staging deploy + runtime verification"]
  I["Production approval + deploy exact artifact"]
  J["Post-deploy audit, monitoring, drift detection"]
  A --> B --> C --> D --> E --> F
  F -->|"No"| G
  F -->|"Yes"| H --> I --> J
```

This reference pipeline does not apply verbatim to every organization. However, at minimum you need **syntax/semantic validation**, **security policy**, **image trust**, **secret hygiene**, **runtime verification**, and **audited approval** for production changes.

### 16.2. Findings That Must Be Blocked or Escalated

| Finding | Default | When May an Exception Be Considered? |
|---|---|---|
| `privileged: true` in app | Block | Host agent with threat model, owner, monitoring, least feasible privileges |
| Bind Docker socket | Block | Reviewed proxy/API authorization; never mount socket directly into apps |
| RW host root bind | Block | Almost never appropriate for apps; redesign architecture |
| `seccomp=unconfined`/`apparmor=unconfined` | Block | Specialized profile with evidence, security-approved |
| Public DB/debug port | Block | Only with explicit admin justification, firewall/TLS/auth, and tight scope |
| Plaintext secret in Git/Compose | Block + handle secret exposure | Never use an exception instead of rotating a leaked token |
| Unknown-source image or floating tag | Block in release | Time-bound policy exception if artifact identity is proven otherwise |
| Missing memory/PID limits | Review/fail per policy | Special workloads needing capacity plan and host enforcement |
| Read-only rootfs not enabled | Review | Document required writable paths and hardening plan |
| Missing healthcheck | Review | One-shot jobs with lifecycle distinct from long-running services |

Never label a genuinely risky configuration as a "false positive" just to pass it. If a risk must be accepted, use a scoped exception with owner, expiry, and mitigations.

### 16.3. CI Must Check the Exact Deploy Invocation

Suppose production runs:

```bash
docker compose -f compose.yaml -f compose.production.yaml \
  --profile worker config --quiet
```

If CI only validates `compose.yaml`, it can miss an override that exposes ports or a profile containing a privileged service. You must:

1. Enumerate all **permitted** deployment combinations.
2. Record exact `-f` order and profiles rather than guessing from filenames.
3. Use an appropriate dummy environment to validate interpolation.
4. Run policy checks on the resolved configuration of every combination.
5. Verify the deploy runner/production uses the exact approved source/inputs.
6. Prevent unreviewed "debug overrides" from appearing after approval.

### 16.4. Source Scan, Policy Scan, and Runtime Audit Are Three Separate Layers

| Layer | Examples | Catches | Cannot Catch Alone |
|---|---|---|---|
| Source lint/secret scan | Semgrep/gitleaks/equivalent | Literal secrets, dangerous YAML patterns | Effective merge/context |
| Config policy | Conftest/OPA, Trivy config, Checkov, custom rules | Privileged, mounts, public ports, resource fields | Image default UID, host enforcement |
| Image security | Trivy/Grype/SBOM/signature | CVEs/image misconfigs/artifact trust | Compose host mounts/ports |
| Staging runtime audit | Docker inspect, network/permission smoke tests | Effective flags/mounts/ports and app behavior | Security of all future runtime states |
| Continuous monitoring | SIEM/runtime telemetry/drift | Config drift, suspicious behavior | All unknown latent vulnerabilities |

Choose tools according to need; a scanner's name does not guarantee coverage. Different tools have different rules, defaults, and versions, so pin versions, update rules, and record policy snapshots.

### 16.5. Separating Responsibilities Across Build, Release, and Host

A build pipeline should not hold full access to a production Docker daemon just to test Compose. Separate roles:

- Developer: edits Compose source, addresses PR feedback.
- Security reviewer: approves risks/exceptions and policy rules.
- Build identity: builds/tests/scans/signs candidate artifacts in a CI sandbox.
- Release identity: approves/promotes verified digests.
- Deployment operator/GitOps: deploys per approved changes.
- Host platform owner: manages Docker daemon socket, Linux host, firewall, and backups.

Anyone able to talk to a rootful Docker daemon wields significant host power; limit blast radius with management RBAC, SSH/daemon API controls, appropriate operational groups, and isolated runners.

### 16.6. Do Not Print Secrets to Prove CI Passed

Artifact evidence should retain:

- Hash/commit of Compose source and overrides.
- Docker Compose/Engine versions.
- Profile names and environment variable list (names, not secret values).
- Policy engine version/ruleset revision.
- Sanitized findings with service/field/rule ID.
- Image digests/SBOM references/signature attestations.
- Approval/exception IDs and timestamps.

Never store resolved configs containing production `environment`/`env_file` values, raw Docker auth, private keys, or database passwords in job logs or PR comments.

### 16.7. Protecting the Policy Itself

If the Compose author can also modify the CI policy and suppress all findings in the same PR, the gate loses its value. Controls include:

- Keeping policies/rulesets in a separate repository or enforcing CODEOWNERS/mandatory review.
- Requiring independent review for changes to suppression/exception logic.
- Setting expiration dates on exceptions and alerting on expiry.
- Using protected branches/environments for CI workflows.
- Blocking scanner bypasses or ignoring failures via `|| true` in release pipelines.
- Storing policy versions and immutable evaluation results alongside release evidence.

## 17. Post-Deployment Verification in Sandbox/Staging

### 17.1. Passing `compose config` Still Does Not Prove Enforcement

Successfully normalized YAML does not prove:

- The image's default USER is non-root.
- The kernel enforces seccomp/AppArmor/SELinux/cgroup limits.
- The root filesystem is actually read-only.
- Ports listen only on the intended interface or are blocked by the host firewall.
- Mount source paths/permissions are correct.
- The app passes healthchecks after startup.
- The container runtime uses the exact image digest.

Runtime checks should be executed in an authorized staging/sandbox environment, **not** in production outside a change window.

### 17.2. Safe Observation Commands in an Authorized Environment

```bash
# Read-only status; does not create or remove containers.
docker compose -f compose.yaml -f compose.staging.yaml ps
docker compose -f compose.yaml -f compose.staging.yaml ps -q api
```

Using the container ID retrieved in staging:

```bash
# ID retrieved from the api service deployed in the sandbox.
CID=$(docker compose -f compose.yaml -f compose.staging.yaml ps -q api)
docker inspect --format '{{.Config.User}}' "$CID"
docker inspect --format '{{.HostConfig.Privileged}}' "$CID"
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' "$CID"
docker inspect --format '{{.HostConfig.NetworkMode}}' "$CID"
docker inspect --format '{{.HostConfig.PidMode}}' "$CID"
docker inspect --format '{{.HostConfig.Memory}}' "$CID"
docker inspect --format '{{.HostConfig.PidsLimit}}' "$CID"
docker inspect --format '{{json .HostConfig.CapDrop}}' "$CID"
docker inspect --format '{{json .HostConfig.SecurityOpt}}' "$CID"
```

These commands read **selected** metadata, avoiding printing full `docker inspect` output since inspect objects can contain environment secrets and mount paths. Output remains internal metadata requiring protection. Do not run without service access and staging authorization.

### 17.3. Checking Actual Network Exposure

On a Linux sandbox host with granted observation permissions:

```bash
# Inspect host listeners; do not probe IPs outside lab scope.
ss -lnt
docker compose -f compose.yaml -f compose.staging.yaml port api 8080
```

`docker compose port` requires the service to actually publish the port and be in a suitable state. If the service does not publish the port, the command may return no binding—which may be the desired secure state. Combine with firewall/host security groups and network inventory to verify access paths for both IPv4 and IPv6.

### 17.4. Verifying UID, Caps, Rootfs, and Writable Paths

Build a test plan:

1. Under what UID/GID does the container process run?
2. Are any capabilities present outside the allowlist?
3. Is rootfs actually mounted read-only?
4. Can the app write properly to `/tmp` and allowed cache/data paths?
5. Is the app denied when attempting to write to read-only paths? (test with harmless operations, touching no secrets).
6. Are there no Docker sockets, host root binds, or unneeded devices?
7. When the app fails at startup, did no one add `privileged` to bypass tests?

`docker exec` can help inspect inside a sandbox, but distroless images may lack a shell and some actions can mutate state. Build smoke tests into the application/image or observe via the Engine; never use "the image has no shell" as an excuse to raise privileges or install debuggers into production images.

### 17.5. Resource Enforcement and Failure Behavior

- Use `docker stats`/cgroup metrics to verify memory/CPU limits behave properly.
- Test PID limits and request concurrency via safe load testing in staging.
- Observe OOM/restart behavior and healthcheck states.
- Verify tmpfs/mount quotas, volume growth, and log rotation.
- Verify restarts do not wipe persistent data or cause services to keep stale credentials.

Never run fork bombs, network floods, or stress tests on shared hosts. Capacity tests require an owner, defined load levels, and a rollback plan.

### 17.6. Verifying Image Digests and Registry Evidence

Before/after rollout:

1. Record the signed/scanned digest in the release record.
2. Retrieve the image ID/digest actively used by the container runtime.
3. Compare image reference/platform against the vetted artifact.
4. Confirm no local rebuilds occurred outside the pipeline.
5. Check for volume/port/privilege drift after restarts/recreations.
6. Establish re-scan/rebuild triggers when vulnerability DBs or base advisories update.

### 17.7. Signs to Halt a Rollout

- A container has `privileged`, host PID/network, or `docker.sock` outside approved exceptions.
- A database/debug port appears publicly on the host.
- Tokens leak via configs, logs, or inspect evidence.
- The image digest does not match the signed release.
- Healthchecks fail or the service cannot start non-root.
- Resource limits are unenforced or cause OOM loops.
- Bind sources resolve to sensitive out-of-scope host paths.

When detected, stop the rollout, preserve evidence, open an incident/change issue, and restore the approved version. Never delete volumes to "reset" before classifying the data.

## 18. Troubleshooting: Why Do Config and Reality Diverge?

### 18.1. Symptom Matrix

| Symptom | Possible Cause | Appropriate Action |
|---|---|---|
| `config --quiet` PASSES but scanner reports privileged | Valid syntax but security risk | Remove privileged or register owner-approved exception |
| CI PASSES, production exposes public DB port | Different override file, profile, env, or Docker context | Record exact invocation; safely inspect resolved prod config |
| App cannot write logs/cache | Read-only rootfs, missing writable path, wrong UID/GID | Use stdout/stderr and scoped tmpfs/volumes |
| Non-root fails with permission denied | File owner/mode or bind mount SELinux label | Fix narrow image/volume permissions; never enable root/privileged |
| Container hits OOM | Memory limit too small or memory leak | Capacity test, tune limits, check metrics |
| CPU throttled | Budget too low or noisy neighbor | Measure usage/limits, adjust per SLO |
| Healthcheck unhealthy | Missing probe command, wrong URL, or app not ready | Verify image/probe/timeout and dependencies |
| `depends_on` fails to handle mid-run DB drops | Handles startup ordering/health only per implementation | App retries/reconnection and monitoring |
| Database exposed on network | `ports` bound to all interfaces or host network | Remove host port; use network isolation and firewall |
| `expose` added but connectivity unchanged | `expose` is not a firewall/publish rule | Check network membership and app auth |
| `internal: true` breaks app Internet access | Network blocks desired egress | Split networks; add approved proxy/egress path |
| `:ro` Docker socket still risky | Socket API does not become read-only | Remove mount or use authorized proxy |
| Secret appears in config output | `environment`/`env_file` contains plaintext | Rotate if leaked, move to secret store, redact |
| Secret file updated but app uses old value | App doesn't reload; Compose secret lifecycle differs | Controlled reload/recreate workflow |
| Image tag drift | Mutable tag or different pull policy | Pin/verify digest; rebuild/rollout per release |
| Service ignores expected profile | Different `COMPOSE_PROFILES`/CLI or service dependencies | Verify exact command/profile/overrides |
| Resource limits ineffective | Docker/Compose version, cgroup support, deploy semantics | Inspect `HostConfig`/cgroups in sandbox |
| Duplicate ports after merge | Merge rules preserve both old and new bindings | Review resolved ports; fix override syntax |
| Unexpected bind path | Relative path/symlink/workdir/override | Resolve source on host; check owner/perms |
| `docker compose down -v` wipes data | Misunderstood volume lifecycle | Restore backup; add change/safety policy |
| SELinux AVC denials | Bind labeling or differing container policy | Inspect audit/policy and mount labels; never disable globally |
| Image has CVEs despite "hardened" Compose | Runtime flags do not patch dependencies | Patch base/dependencies; scan new image |

### 18.2. Decision Flowchart

```mermaid
flowchart TD
  A["Anomaly detected"]
  B{"Did Compose parse/merge succeed?"}
  C["Check YAML, variables, overrides, profiles"]
  D{"Does effective config violate policy?"}
  E["Fix Compose or manage exception"]
  F{"Does runtime match config?"}
  G["Check Docker context, image digest, inspect/host policy"]
  H["Assess app, secrets, network, resources, logs"]
  I["Re-test staging then record evidence"]
  A --> B
  B -->|"No"| C --> I
  B -->|"Yes"| D
  D -->|"Yes"| E --> I
  D -->|"No"| F
  F -->|"No"| G --> I
  F -->|"Yes"| H --> I
```

### 18.3. Evidence to Collect When Drift Is Detected

| Category | Collect |
|---|---|
| Source/config | Compose commit, override names/order, profiles, env schema |
| Tooling | Compose CLI version, Engine version, Docker context |
| Artifact | Image digest/platform, SBOM, signature/provenance |
| Runtime flags | UID/GID, privileged, cap add/drop, seccomp/LSM, read-only rootfs |
| Host integration | Port bindings, network attachments, volumes, devices |
| Runtime health | Health states, restart counts, OOM, CPU/RAM/PIDs |
| Audit | Who changed config, deploy time, CI approval, incidents |

Never attach full resolved configs or inspect JSON if they might contain secret values; store redacted evidence sufficient for reviewers to verify without leaking credentials.

## 19. Real-World Scenarios to Practice Decision-Making

### Scenario A — Database Port Accidentally Made Public

A team adds `ports: ["5432:5432"]` so developers can conveniently connect to Postgres. When deployed to production, Docker publishes the port on the host's public interface, and a firewall in one environment does not block it.

**Root cause:** Mistaken belief that `ports` is needed for the internal API to reach the DB. On a user-defined network, the API reaches the DB by service name and container port without publishing a host port.

**Remediation:** Remove the DB host port, isolate onto a backend network, restrict DB users/passwords, enable TLS where appropriate, and check actual listeners/firewalls. For admin access, use an approved bastion/tunnel/service access path instead of opening ports directly.

### Scenario B — `:ro` Docker Socket Mount

A debug service mounts `/var/run/docker.sock:/var/run/docker.sock:ro`. The reviewer assumes `:ro` only permits viewing container status.

**Root cause:** `:ro` controls filesystem mounts; requests over the Unix socket to the Docker daemon can still perform mutating operations depending on daemon/authorization settings. Socket access on rootful Docker can carry very high privileges.

**Remediation:** Remove the socket mount. If visibility is needed, use a metrics exporter or an API proxy with dedicated ACLs/authorization and a minimal API surface. Test permissions in a sandbox and never let ordinary apps control the daemon.

### Scenario C — Non-Root Yet Still Privileged

Compose defines `user: "10001:10001"` alongside `privileged: true`. The team claims running non-root suffices to mitigate all risks.

**Analysis:** Non-root user is one layer, whereas `privileged` expands capabilities/devices and weakens isolation; the two fields do not cancel each other out. Rootless Engine is also a separate consideration.

**Remediation:** Remove `privileged` and unnecessary capabilities; apply no-new-privileges/seccomp/LSM; verify permissions and health in a sandbox.

### Scenario D — Production Override Opens a Port While CI Only Checks Base

`compose.yaml` binds `127.0.0.1:8080`; an override switches to a public port or retains an extra binding. CI only scans the base file and reports PASS.

**Root cause:** Reviewing the wrong inputs; Compose merge has specific rules for ports/lists. A "safe base file" is insufficient if the effective config differs.

**Remediation:** Have CI resolve the exact `-f` chain, profiles, and env; validate final host IPs/ports; record the deployment invocation and enable drift detection.

### Scenario E — `docker compose config` Leaks a Token

A pipeline prints the resolved config for debugging. The file contains `environment: API_TOKEN: ...` injected from a CI secret. The token appears in public build logs.

**Root cause:** The `config` command renders values and can output secrets; log masking is not foolproof across transformed strings.

**Remediation:** Revoke/rotate the exposed credential, audit log viewers/retention, migrate to a secret store, stop printing resolved values, and store only redacted evidence. Never just delete a log line and consider the incident closed.

### Scenario F — Healthcheck "Unhealthy" in a Distroless Image

A service moves to distroless while its healthcheck still invokes `curl`. The image lacks `curl`, so Compose marks it unhealthy even though the API works.

**Root cause:** The probe command depends on a binary absent from the runtime image.

**Remediation:** Use an application/image-embedded healthcheck executable or suitable check mechanism; test before release. Never casually add a shell or `curl` to a production image just to turn healthchecks green.

### Scenario G — Resource Limits Not Enforced

The file defines `deploy.resources.limits.memory`, but the production Docker Engine/Compose implementation does not apply it as expected. The container consumes excessive RAM and triggers a host OOM.

**Root cause:** Trusting YAML without verifying runtime/cgroup enforcement and support.

**Remediation:** Use fields supported by your implementation, inspect `HostConfig.Memory` and cgroups in staging, and maintain metrics/alerts and a capacity plan.

### Scenario H — Deleting Volumes During Cleanup

A runbook contains `docker compose down -v` to "reset" services. A production environment loses the named volume holding DB state.

**Root cause:** Failing to separate temporary caches from persistent data and failing to guard destructive commands.

**Remediation:** Halt operations, preserve evidence, and restore backups per incident procedures. Fix runbooks, block destructive commands in critical environments, label stateful volumes, and test restores.

### Scenario I — `internal: true` Breaks Egress

The API attaches only to an `internal` backend network; after deployment it cannot reach an external identity provider and healthchecks fail.

**Root cause:** Network segmentation blocked legitimate egress—not a password error.

**Remediation:** Classify traffic, add an approved egress path/proxy or properly scoped network, and protect internal APIs with auth. Never enable `network_mode: host` as a quick fix.

### Scenario J — `latest` Tag Runs Different Builds Across Hosts

Two servers share a Compose file with `image: app:latest`; one host uses an older cache while the other pulls a new digest.

**Root cause:** Mutable tags and pull/cache behavior cause artifact drift, breaking SBOM/scan alignment and complicating rollbacks.

**Remediation:** Pin approved image digests; verify actual runtime `imageID`/platform, CI release provenance, and rollout/rollback records.

### Scenario K — Read-Only Rootfs Yet App Still Writes Unintended Data

A container sets `read_only: true` but mounts `/data` RW from the host, and an exploited process alters files on that mount.

**Root cause:** Read-only rootfs does not apply to RW bind/named volumes. Rootfs hardening does not automatically protect business data.

**Remediation:** Restrict mounts to necessary paths, owners/GIDs, and permissions; maintain backups, audits, app authorization, and network containment. If only reads are needed, set `read_only: true` on the mount.

### Scenario L — Debug Profile Accidentally Run in Production

A debug service in the `debug` profile has host networking and elevated caps. A deployment script sets `COMPOSE_PROFILES=debug` in the production environment.

**Root cause:** CI reviewed only the default config, missing profile allowlists and environment drift.

**Remediation:** Separate debug Compose files from production paths, protect environment variables/CI workflows, enforce policy across allowed profiles, and audit deployment invocations.

### Scenario M — SELinux Blocks a Bind Mount

On an SELinux-enforcing host, a non-root app cannot read a file even though POSIX permissions look valid. The team wants to disable SELinux or switch to `privileged`.

**Root cause:** Mount labels/contexts and policy forbid access.

**Remediation:** Check audit/AVC logs in a sandbox to identify the required path and labeling; use proper relabeling options while avoiding broad context changes on sensitive paths. Never disable host-wide LSM to bypass a single mount issue.

### Scenario N — Confusing Rootless with Compose `user`

A team configures `user: "10001"` and claims the runtime is completely rootless, yet the Docker daemon still runs rootful with an open socket.

**Root cause:** Confusing container process identity with the Docker Engine privilege model.

**Remediation:** Evaluate host daemon/rootless mode, socket permissions, user namespaces, and the Linux kernel; keep non-root apps alongside other hardening controls without misrepresenting the control.

## 20. Self-Assessment Exercises

### Exercise 1 — Distinguish Source vs. Effective Configuration

An application uses `compose.yaml` and `compose.production.yaml`. The base file sets `read_only: true`; the override changes it to `false`. Describe:

1. Why reviewing the base file alone is insufficient.
2. The command to validate the exact combination without deploying.
3. What evidence proves production uses the exact same files/profiles/env.
4. How CI should fail if the effective config lacks `read_only`.

**Hint:** Use `docker compose -f ... -f ... config --quiet` to validate, then run policy checks on normalized config with redacted/dummy env.

### Exercise 2 — Prioritize 10 Anti-Patterns

Pick 10 issues from the table in Section 13. Rank them by severity on a rootful production host and explain how ranking depends on the threat model. A single strict ordering is not required, but explain why Docker socket, `privileged`, and host root binds are typically critical.

### Exercise 3 — Non-Root and Capabilities

A service runs as root to bind port 80 and write to `/var/log/app`. Propose changes to run as UID 10001 on port 8080 behind a reverse proxy, log to stdout, and apply `cap_drop: [ALL]` plus no-new-privileges. List tests proving the app still works.

### Exercise 4 — Read-Only Docker Socket

Explain why `/var/run/docker.sock:/var/run/docker.sock:ro` does not guarantee read-only Docker API access. Design an architecture to observe containers without mounting the socket directly into the app; detail authorization, logging, and API restrictions.

### Exercise 5 — Classify Filesystem Paths

An application needs to:

- Read `/app/config/public.yaml`.
- Write temporary files to `/tmp/uploads`.
- Persist DB data long-term.
- Write operational logs.
- Read a database password.

Select `:ro` bind mounts, tmpfs, named volumes/PVCs, stdout/stderr, and secret mounts appropriately; document owners, quotas, backups, and rotation.

### Exercise 6 — Ports and Networks

An API, database, and reverse proxy share the default network, and the DB publishes host port 5432. Design frontend/backend networks, remove the DB port, and bind only the proxy to loopback or public per policy. Explain why `expose` is not a firewall.

### Exercise 7 — Debug Profile

A `debug` profile includes `privileged: true` and `network_mode: host`. Define when it may run, who may enable it, how CI enumerates allowed combinations, and how to separate debug deployments from production.

### Exercise 8 — Secret Management

```yaml
services:
  api:
    environment:
      DB_PASSWORD: EXAMPLE_NOT_REAL_PASSWORD
      REGISTRY_TOKEN: EXAMPLE_NOT_REAL_TOKEN
```

Identify where these two values could leak, rewrite the sample using `secrets:` or a secret manager, and explain the difference between standalone Compose secret files and orchestrator/cloud secret management.

### Exercise 9 — Validate Docker Compose

In a lab, create `compose.review.yaml` and run only `docker compose config --quiet`. Conclude why valid YAML can still allow `privileged: true`. List at least five required policy-as-code rules and test a negative scenario.

### Exercise 10 — Image Integrity

Compose uses `image: app:latest`. Propose a workflow covering digest pinning, image index/platform checks, SBOMs, vulnerability scans, signatures/provenance, and runtime `imageID`. Explain why digest pinning without a rebuild/patch cadence is still insufficient.

### Exercise 11 — Cgroups and Availability

A service declares resource limits under `deploy`, yet the host still OOMs. Build a plan to inspect Compose/Engine versions, cgroup v2 support, runtime `HostConfig`/cgroups, and workload metrics. Do not run stress tests on production hosts.

### Exercise 12 — Functional Healthcheck

A distroless image has no shell or `curl`. Propose a healthcheck using an app executable/endpoint, design interval/timeout/retries, and explain why `depends_on` does not handle long-term reconnection.

### Exercise 13 — Secret Leak Incident Response

A CI job printed a resolved Compose config containing a token. Write a runbook covering detection, revocation/rotation, viewer auditing, log deletion/expiry per policy, pipeline remediation, artifact protection, and verifying the old credential no longer works.

### Exercise 14 — Review an Override Like an Attacker

As a reviewer, you see a PR changing just two lines in an override: setting `network_mode: host` on a monitoring service and binding `./data:/data:rw`. Formulate at least eight questions covering host networking, data paths, ownership, profiles, permissions, effective merge, auditing, and rollback.

### Exercise 15 — Write a Conditional Approval Report

Using the insecure file in Section 13, write a security review report including:

- BLOCK/CONDITIONAL PASS verdict.
- Critical/high findings with service, field, evidence, and owner.
- Remediation plan and migration impacts.
- Items to test in a sandbox.
- Profile/override names, env schema, and Docker context.
- Image digests and scan/signature/provenance refs.
- Any exceptions requiring approver, expiry, and compensating controls.
- Final release/rollback criteria.

**Requirement:** Never mark PASS simply because a linter ran without error; never include real secrets in the report.

## 21. Comprehensive Pre-Deployment Checklist

Use this checklist for each **actual** deployment combination: exact Compose files, overrides, profiles, environment, and Docker context. Any `Not Applicable` item requires a rationale—never auto-mark it PASS.

### 21.1. Scope and Effective Configuration

- [ ] Deployment/app/platform owners identified.
- [ ] Exact command, project directory, Docker context, and Compose/Engine versions locked.
- [ ] All `-f` files listed in exact order; any untracked overrides outside Git detected.
- [ ] Allowed production profiles allowlisted; debug/maintenance profiles cannot be enabled arbitrarily.
- [ ] `--env-file`/interpolation schema and default values reviewed.
- [ ] Effective configuration validated with `config --quiet` in a safe environment.
- [ ] Final merged configuration policy-scanned, not just the base file.
- [ ] Resolved configs containing real credentials are not printed/attached to logs/tickets.
- [ ] Commit/hash of Compose sources and deployment invocation captured to prevent drift.

### 21.2. Image and Supply Chain

- [ ] Every service uses an approved image from a trusted registry.
- [ ] Images are digest-pinned / immutable releases per policy, not arbitrary floating tags.
- [ ] Multi-platform digests and actual host platforms understood; SBOM/scans cover the right target.
- [ ] Images have matching SBOMs, vulnerability/secret scans, and provenance/signatures.
- [ ] If `build:` is present, confirmed whether production builds locally or not.
- [ ] Build context and `.dockerignore` contain no secrets, private keys, or sensitive test data.
- [ ] Build secrets do not pass through Dockerfile `ARG`/`ENV`.
- [ ] Rebuild workflow exists when new CVEs affect base/dependencies.

### 21.3. Process Identity and Privileges

- [ ] Image default USER inspected; services run non-root where compatible.
- [ ] No `privileged: true` outside approved exceptions.
- [ ] No unjustified `pid: host`, `ipc: host`, or `network_mode: host`.
- [ ] No `userns_mode: host` or user namespace options disabling isolation outside policy.
- [ ] Capabilities minimized; `cap_drop: [ALL]` and minimal `cap_add` where feasible.
- [ ] No `SYS_ADMIN`, `SYS_MODULE`, or other dangerous capabilities outside exceptions.
- [ ] `no-new-privileges` applied where appropriate.
- [ ] Seccomp/AppArmor/SELinux not unreasonably disabled; profiles match the host.
- [ ] No uncontrolled access to the Docker daemon/socket.
- [ ] No devices, GPUs, or host IPC/PID namespaces granted merely to work around permission errors.

### 21.4. Filesystem and Host Integration

- [ ] Rootfs is read-only where possible; all required writable paths documented.
- [ ] No mounting of `/`, `/etc`, `/root`, SSH directories, or Docker socket into apps.
- [ ] Bind mounts resolved on host; symlinks, owner, mode, and SELinux labels checked.
- [ ] Public configs use `read_only`; secrets directories are not mounted RW wholesale.
- [ ] Named volumes have classification, ownership, backup/restore, and retention.
- [ ] Tmpfs has appropriate size/mode; never used for data requiring persistence.
- [ ] Containers cannot modify code, config, or deployment files unnecessarily.
- [ ] No `down -v` or broad prune commands in production runbooks.

### 21.5. Secrets and Environment

- [ ] No secrets/passwords/tokens hard-coded in Compose source.
- [ ] `.env`/`env_file` treated as plaintext unless backed by verifiable protection controls.
- [ ] Sensitive values supplied via secret manager, Compose secrets, or appropriate integrations.
- [ ] Only services requiring a secret receive it; rotation/revocation designed.
- [ ] Host secret sources excluded from Git, build contexts, and CI artifacts.
- [ ] Docker/Compose debug logs do not print secrets or env dumps.
- [ ] Container inspect/diagnostics access controlled; evidence redacted.
- [ ] Signing or registry admin credentials never reused as runtime application secrets.

### 21.6. Network and Service Discovery

- [ ] Only proxy/ingress services declare truly needed host ports.
- [ ] Databases, caches, admin, and debug services do not publish public ports by default.
- [ ] Host IPs explicit; both IPv4 and IPv6 listeners verified.
- [ ] `expose` is not mistaken for a firewall.
- [ ] Services attached to networks by trust boundary; default network reviewed.
- [ ] `internal` networks have an egress plan; legitimate functionality unbroken.
- [ ] DNS/`extra_hosts`/network aliases reviewed when modified.
- [ ] Host firewalls, security groups, reverse proxies, TLS, and auth configured at their respective layers.

### 21.7. Resources, Health, and Availability

- [ ] CPU/memory/PID budgets defined, or exceptions/capacity rationales documented.
- [ ] Engine/cgroups verified as enforcing resource constraints in staging.
- [ ] Log rotation/retention configured alongside rules prohibiting secret logging.
- [ ] Data uploads, DB volumes, and temp storage have quotas/monitoring.
- [ ] Healthchecks match the real image without relying on nonexistent commands.
- [ ] `depends_on` is not treated as a retry or HA solution.
- [ ] Restarts, stop signals, grace periods, and recovery behavior tested.
- [ ] Monitoring alerts on OOM, restart loops, disk/inodes, and unexpected listeners.

### 21.8. CI/CD, Release, and Evidence

- [ ] Policy/linter rulesets versioned and independently reviewed.
- [ ] Scanner/policy failures never ignored via `|| true` or empty reports.
- [ ] Insecure profiles/overrides blocked even when the default configuration is clean.
- [ ] Candidate image scans/signatures match the deployed digest.
- [ ] Staging verified runtime UID, privileges, caps, rootfs, mounts, ports, and resources.
- [ ] Exceptions carry owner, approver, and expiry—no permanent suppressions.
- [ ] Production rollout follows change approval with a non-destructive rollback plan.
- [ ] Post-deploy checks verify `imageID`/digest, port, and privilege drift.
- [ ] Re-review schedule set for Docker Engine/Compose/image/host/kernel/policy changes.

### 21.9. Sample Release Decision Matrix

| Result | When to Use | Action |
|---|---|---|
| **BLOCK** | Unresolved `privileged`/socket/secret leak/public DB or critical policy violation | Do not deploy; fix and re-test |
| **NEEDS_REVIEW** | Unknown image USER, mount scope, healthcheck compatibility, or effective limits | Assign owner, gather evidence; do not auto-mark PASS |
| **CONDITIONAL_APPROVAL** | Authorized exception with explicit expiry and mitigations | Deploy within scope; monitor and review at expiry |
| **PASS_CONFIGURATION** | Schema, merge, and static policy checks pass | Proceed to staging runtime verification |
| **PASS_RUNTIME** | Runtime behavior, privileges, ports, mounts, and resource enforcement pass | Approve release per release process |

Never merge `PASS_CONFIGURATION` and `PASS_RUNTIME` into a single "secure" label. Security also depends on image contents, host patching, registry identity, app auth, and continuous monitoring.

## 22. Frequently Asked Questions

**1. Does `docker compose config --quiet` check security?**

No. It validates/resolves configuration (depending on version/flags), without evaluating risks like `privileged`, host sockets, missing secrets management, or public DB ports. Policy-as-code and independent review are required.

**2. Can a syntactically valid Compose file declare `privileged: true`?**

Yes. Syntactic validity does not mean safe. Organizational policy decides whether to block or escalate this field.

**3. Is reviewing only `compose.yaml` enough?**

Not if production adds `-f` overrides, profiles, `--env-file`, shell variables, or a different context. You must review the effective config of the **exact deploy invocation**.

**4. Why can `ports: ["8080:8080"]` be dangerous?**

Because a host bind without an explicit IP can publish on every interface depending on Engine behavior. Publish only necessary ports, specify host IPs explicitly, and inspect actual listeners/firewalls.

**5. Does `expose` make a port safer?**

`expose` is not a firewall. Containers on the same user-defined network can usually reach each other on application ports even without `expose`. Use network segmentation and authentication.

**6. Does `read_only: true` protect named volumes too?**

No. A container's root filesystem can be read-only while named volumes and bind mounts remain writable. Configure each mount individually and protect app data separately.

**7. Should we mount the Docker socket `:ro` for monitoring?**

Never consider `:ro` safe. Unix sockets can still accept impactful API calls. Use an approved metrics/proxy mechanism with authorization or avoid mounting it.

**8. Does `user: "10001"` make Docker Engine rootless?**

No. It sets the container process UID. Rootless Docker/Podman involves daemon/user namespaces and the host privilege model, which must be configured separately.

**9. Is `cap_drop: [ALL]` enough to replace checking `privileged`?**

No. Verify `privileged`, LSM/seccomp, host namespaces, devices, mounts, and daemon access. Each control mitigates a distinct set of capabilities.

**10. Why does an app fail after enabling a read-only rootfs?**

The app may need to write to tmp/cache/PID/socket/upload paths. Grant narrow writable tmpfs/volumes and fix owner/mode; never disable hardening globally just to bypass the error.

**11. Are environment variables safer than secret files?**

Not inherently. Env can leak via inspect, debug endpoints, process diagnostics, and config rendering. Secret files also carry host plaintext and lifecycle risks; choose mechanisms per your threat model and secret manager.

**12. Does Compose `secrets:` encrypt secrets at rest?**

Do not assume so for standalone Compose. If the source is a plaintext local file, it must be protected on the host, unlike dedicated secret managers or orchestrators with encryption mechanisms.

**13. Does `depends_on` guarantee the DB stays healthy?**

No. It helps with startup ordering/conditions per version, but apps still need retry/reconnection logic and monitoring if the DB fails after startup.

**14. Should we use `network_mode: host` to reduce latency?**

Only after benchmarks/architecture prove it is necessary and firewall, port bindings, and host attack surface are reviewed. For normal apps, user-defined networks are safer and easier to govern.

**15. Does Docker Compose always enforce `deploy.resources`?**

Never assume so. Semantics depend on Compose implementation, Docker Engine, cgroups, and deployment mode. Verify effective resource limits on the actual runtime.

**16. Does pinning an image digest solve all CVEs?**

No. Digest pinning guarantees artifact identity, but that artifact can still contain CVEs. Maintain SBOMs/scans, refresh bases/dependencies, and release updated digests when fixes land.

**17. I scanned the image and found 0 CVEs; is Compose safe now?**

Not yet. Image scanners typically do not assess host ports, `privileged`, Docker sockets, bind mounts, secret exposure, or the host kernel. Perform Compose config review and runtime checks.

**18. What happens if logging has no retention?**

Container logs can fill host disk/inodes and disrupt services. Set limits/rotation per driver, monitor usage, and avoid logging secrets.

**19. Why not run `docker compose down -v` for lab cleanup in production?**

The `-v` flag can delete volumes holding critical data. Clean up only verified lab objects; production requires backups, retention, and change control.

**20. How do we verify Compose actually hardened the runtime?**

After static validation, deploy to a controlled sandbox/staging environment, inspect targeted fields (without printing env secrets), test network/permission/resource behavior, verify image digests, and monitor logs/metrics.

**21. Is a service needing a public port automatically a policy failure?**

Not necessarily. A reverse proxy/ingress may need a public listener, but it requires a threat model, firewall, TLS, authentication, rate limiting, and approval. Public database/debug ports should normally be blocked.

**22. Can linting replace a security reviewer?**

No. Linters catch patterns without understanding image nuances, host context, data classification, or business controls. Combine automation, owner review, runtime verification, and exception governance.

## 23. References and Further Learning

For real implementations, check your exact Docker Compose plugin, Docker Engine, OS, and registry versions. Examples in this lesson use placeholder images/digests or **intentionally insecure configurations for learning**, not production-ready deployments.

### 23.1. Docker Compose Specification and CLI

- [Docker Compose file reference](https://docs.docker.com/reference/compose-file/): syntax and service-level options.
- [Docker Compose services](https://docs.docker.com/reference/compose-file/services/): `privileged`, `user`, `cap_drop`, `security_opt`, `ports`, `volumes`, `healthcheck`.
- [Docker Compose networks](https://docs.docker.com/reference/compose-file/networks/): user-defined/internal networks.
- [Docker Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): named volumes and lifecycle.
- [Docker Compose secrets](https://docs.docker.com/reference/compose-file/secrets/): secret declarations and service grants.
- [Docker Compose build specification](https://docs.docker.com/reference/compose-file/build/): `build`, contexts, args, and build behavior.
- [Docker Compose deploy specification](https://docs.docker.com/reference/compose-file/deploy/): resource/deploy attributes and semantics.
- [Docker Compose CLI: config](https://docs.docker.com/reference/cli/docker/compose/config/): validation/normalization/config output.
- [Docker Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): activation and service profiles.
- [Docker Compose interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): environment variables and precedence.
- [Docker Compose merge](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): override/merge rules across multiple files.

### 23.2. Docker Engine and Security Controls

- [Docker Engine security](https://docs.docker.com/engine/security/): isolation, daemon, and security model.
- [Docker Engine rootless mode](https://docs.docker.com/engine/security/rootless/): reducing daemon/container privileges.
- [Docker seccomp](https://docs.docker.com/engine/security/seccomp/): syscall filtering and default profile.
- [Docker AppArmor](https://docs.docker.com/engine/security/apparmor/): profile-based access controls.
- [Docker resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory and kernel enforcement.
- [Docker logging configuration](https://docs.docker.com/engine/logging/configure/): logging drivers/rotation.
- [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host path security and permissions.
- [Docker tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/): memory-backed temporary storage.
- [Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): runtime metadata; avoid printing sensitive data.

### 23.3. Security Benchmarks and Supply Chain

- [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker): reference controls for Docker host/daemon/image/container.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): container hardening.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): provisioning/storing/rotating secrets.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): risk management for images, registries, runtimes, and hosts.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): manifests, digests, layers, and multi-platform identity.
- [SLSA](https://slsa.dev/): build provenance and artifact integrity.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): policy-as-code.
- [Conftest](https://www.conftest.dev/): policy-driven configuration testing.
- [Trivy](https://trivy.dev/): image, IaC/misconfiguration, and SBOM scanning by version.
- [Checkov](https://www.checkov.io/): rule-based IaC/Compose misconfiguration scanning.

### 23.4. Key Terms to Remember

| Term | Brief Meaning |
|---|---|
| Effective/resolved Compose config | Configuration after merge/interpolation/profiles for a specific invocation |
| Rootless Engine | Daemon/runtime running with reduced host privileges, distinct from process `user` |
| Capability | Granular Linux privilege group that can be granted or dropped |
| Seccomp | Syscall filtering |
| AppArmor/SELinux | Mandatory access control |
| Bind mount | Mapping a host path into a container |
| Named volume | Docker-managed storage with an independent lifecycle |
| Docker socket | Daemon control API; host control risk |
| Host port publishing | Exposing a container port onto the host |
| Network segmentation | Dividing networks along trust boundaries |
| Image digest | Immutable identifier of a manifest/OCI artifact |
| Build provenance | Evidence of source/build identity and how an artifact was produced |
| Healthcheck | Application status signal; does not replace retry/HA logic |
| Policy-as-code | Versioned, tested, automated security rules |
| Drift detection | Identifying divergence between running state and the approved baseline |

## Summary

Pre-deployment Docker Compose review does not stop at checking valid YAML. Reviewers must determine the **final configuration** across source files, overrides, profiles, environment variables, and Docker context; then assess process privileges/capabilities, host namespaces, Docker sockets, mounts, secrets, port publishing, networks, resources, health, logging, and image provenance.

**The highest-impact flaws** typically involve `privileged`/host sockets, sensitive host bind mounts, public database/debug ports, secrets in environment variables or logs, unvetted mutable images, and overly broad host/daemon privileges. Controls such as non-root, `cap_drop`, `no-new-privileges`, read-only rootfs, segmented networks, scoped secrets, and resource limits must be tested for compatibility and **verified at runtime**—not merely declared in a Compose file.

A sound DevSecOps workflow creates an auditable feedback loop: **PR → resolve config → static/policy/secret scan → verify image digest/SBOM/signature → staging runtime tests → approval → production rollout → monitoring/drift detection**. Mark PASS only when evidence genuinely satisfies requirements; if gaps remain unverified, keep the status at REVIEW/BLOCK or use a time-bound exception with an owner and compensating controls.
