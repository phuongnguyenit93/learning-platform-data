# Preparing the Target Host, Registry, Configuration, Data, and Access Permissions

A team packaged their Spring Boot application into a Docker image and ran it successfully with `docker compose up` on a laptop. They prepared to deploy it to a Linux host serving customers. However, on the target host, port 443 was already in use by another reverse proxy; the deployment account could not pull the private image; the bind mount directory only existed on the laptop; the database lived in a named volume on the old host; the configuration file containing passwords was stored alongside the repository; and nobody knew how to restore the data if a migration failed.

An image **that builds and runs** does not mean the target environment **is ready to receive it**. Dangerous deployment failures often lie at the boundary between the Docker Engine, the registry, runtime configuration, host resources, access permissions, and persistent data. Thoroughly preparing all of these components is a prerequisite for a deployment that is **properly targeted, verifiable, and recoverable**.

This lesson belongs to the **Deployment and Recovery** chapter in the Docker module, connecting knowledge of Docker Engine, images/containers, networks, volumes, Dockerfile, BuildKit, Compose, resource limits, supply-chain security, and troubleshooting. The focus is on the **pre-deployment preparation phase**: identifying the target host, verifying registry access, providing configs/secrets, protecting data, and defining permissions for humans, pipelines, and container processes.

**After this lesson**, learners will be able to build a preflight checklist for host/registry/config/data/IAM; distinguish between the client host and daemon host; verify digests and platforms; prepare secrets/volumes with appropriate permissions; define backups, restores, and RPO/RTO; deploy with stop conditions; and prepare rollback/DR before the application actually changes.

> **Rule:** Do not start with `docker compose up -d`. Start with evidence showing **which artifact will run, on which Docker Engine, with what configuration/data, controlled by which identity**, along with stop conditions and recovery paths.

## 1. Five Input Contracts of a Deployment

A real deployment requires at least five compatible contracts:

1. **Target host:** hostname, Docker context, OS/architecture, Engine/Compose, disk, CPU/RAM, and network.
2. **Registry/image:** registry/namespace, publisher, tag/digest, platform, registry authentication, and pull capability.
3. **Runtime configuration:** Compose model, environment, configs, secrets, DNS, TLS, host/container ports, and resource limits.
4. **Data:** volumes, bind mounts, ownership, database schema, backup/restore, and migrations.
5. **Permissions:** who can build/push/pull/deploy/restore, Docker API/socket permissions, and the app's UID/capabilities.

~~~mermaid
flowchart TB
    R["Release request + risk profile"] --> HOST["Target host / Engine / capacity"]
    R --> IMG["Registry / image digest / platform"]
    R --> CFG["Config / secrets / network / TLS"]
    R --> DATA["Volumes / backup / migration"]
    R --> IAM["IAM / Docker API / runtime permissions"]
    HOST --> G{"Sufficient preflight evidence?"}
    IMG --> G
    CFG --> G
    DATA --> G
    IAM --> G
    G -->|"No"| HOLD["HOLD: do not deploy"]
    G -->|"Yes"| PLAN["Deployment plan + rollback + approval"]
    PLAN --> DEPLOY["Controlled deployment"]
    DEPLOY --> TEST["Verify health, data, business logic"]
    TEST -->|"Fail"| REC["Recover per runbook"]
~~~

`docker info` cannot know whether the database has been backed up; `docker compose config` does not automatically verify image signatures; `docker image inspect` does not prove that secret files are protected. You need **evidence from multiple tools and accountable owners**.

### 1.1. Risk Levels by Environment

| Environment | Risk | Key Preparation Requirements |
|---|---|---|
| Dev laptop | Machine-dependent ports/configs, test data | Host loopback and no prod secrets |
| CI/CD runner | Credential exposure, build context, tokens | Credential scope, ephemeral secrets, provenance |
| Staging | Configuration drift, production-like data | Test the exact digest and migration rehearsal |
| Production | SLA, PII, transactions, HA | Approval, backup restore test, least-privilege permissions |
| Docker Engine managing DB/CI | Managing sensitive infrastructure | Isolation, audit, disk/backup, and recovery |
| DR site | Mismatched state/config/keys | Registry artifacts, backups, and DNS cutover |

An environment labeled `staging` can still be sensitive if it contains production data or credentials.

### 1.2. Sample Deployment Record

~~~yaml
release_id: REL-2026-EXAMPLE
service: payment-api
environment: production
business_owner: payments-team
target:
  docker_context: prod-app-01
  expected_engine_name: prod-app-01
  platform: linux/amd64
artifact:
  image: registry.example.com/payments/api
  digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
config_revision: change-12345
secrets_source: approved-secret-manager
data:
  database_schema_version: 18
  backup_reference: VERIFIED_BACKUP_ID
approval:
  decision: HOLD
  change_id: CHG-2026-EXAMPLE
rollback:
  previous_digest: sha256:REPLACE_WITH_VERIFIED_PREVIOUS_DIGEST
  owner: oncall-team
~~~

This is a **sample record, not real evidence**. Keep `decision: HOLD` until all required conditions pass; never put tokens/passwords directly into the record. The digests above are non-pullable placeholders.

## 2. Understanding Client Host, Daemon Host, Registry, and Where Data Lives

~~~mermaid
flowchart LR
    LAP["Laptop / CD runner<br/>Docker CLI + Compose files"] -->|"SSH / mTLS"| D["Target host<br/>Docker Engine"]
    REG["Private registry"] -->|"Pull image manifest/layers"| D
    D --> CT["Containers / images / networks"]
    D --> VOL["Host disks / Docker volumes / bind mounts"]
    CT --> DB["Database / external services"]
    SEC["Secret manager / PKI"] -.->|"Provide secrets via IAM"| CT
    USER["Users"] --> ING["Ingress / TLS / firewall"]
    ING --> CT
~~~

- Compose YAML and `.env` are typically read and interpolated **by the Compose CLI on the machine running the command**.
- The Engine API and containers operate **on the target daemon host**, even when the Docker context points over SSH.
- **Runtime bind mounts** reference the filesystem seen by the **daemon host**. They do not synchronize a path from your laptop to the server.
- Named volumes belong to a specific Engine/volume driver. The same name on two hosts can represent two completely different datasets.
- An image in a local Engine is not automatically present on a remote Engine even if the tag name is identical.
- Published ports belong to the host providing the Engine's network path, not automatically your laptop.
- A build context can be sent from the client to the BuildKit builder; this is different from a runtime bind mount.

### 2.1. Verifying the Engine Before Any State-Changing Command

~~~bash
docker context ls
docker context show
docker version
docker info --format 'engine={{.Name}} os={{.OperatingSystem}} arch={{.Architecture}}'
~~~

For production, explicitly specify the endpoint in every command:

~~~bash
# SAMPLE — replace the context with a real authorized name from inventory.
docker --context prod-app-01 info \
  --format 'engine={{.Name}} os={{.OperatingSystem}} arch={{.Architecture}}'
~~~

**Do not rely on the context name alone.** Verify the hostname/name and official inventory. Running `compose down --volumes` on the wrong context can destroy data just as easily as running it directly on the target host; there is no "safety shield because it ran from a laptop."

## 3. Target Host Preflight: OS, Docker Engine, and Operational Capacity

### 3.1. Host Checklist

| Category | What to Check | Why It Matters |
|---|---|---|
| OS/kernel | Linux distro, kernel, supported cgroups | Engine/feature/security behavior differs |
| Docker Engine | Version, daemon status, API compatibility | Compose, network, and storage support |
| Docker CLI/Compose | `docker version`, `docker compose version` | Parsers/flags may differ |
| Architecture | `linux/amd64`, `linux/arm64` | Image needs a matching platform manifest |
| Rootless/rootful | Socket, user namespace, cgroup/net limitations | Permissions differ |
| Disk/inodes | Free space/growth capacity/quotas | Pulling layers, logs, DB, and rollback images |
| CPU/RAM | Baseline/peak/spare capacity | OOM, throttling, downtime |
| Clock/CA | NTP, trusted root CA, cert validity | Registry TLS, auth, and secrets |
| Host access | SSH/mTLS, bastion, Docker socket permissions | Identity and authorization |
| Fault domain | Host, AZ, hypervisor, storage | Evaluating HA and disaster recovery |

Observational Docker commands:

~~~bash
docker version
docker compose version
docker info
docker system df
~~~

These **do not prove** that sufficient physical resources or filesystem disk quotas remain. `docker info` can display sensitive metadata; restrict sharing full logs.

On an authorized Linux host:

~~~bash
uname -a
df -h
df -i
free -h
~~~

Run these commands on the **right host**. With Docker Desktop, the Engine runs inside a Linux VM/WSL and has additional VM CPU/RAM/disk limits. Setting `mem_limit` on a container does not increase physical RAM.

### 3.2. Estimating Resources Before Pulling and Recreating

You must budget simultaneously for:

- New image layers, old layers/images for rollback, and registry cache.
- Container writable layers, JSON/journald logs, and rotation.
- Data volumes, DB temp/WAL, backups/snapshots, and migrations.
- App v1 **and** app v2 if using blue-green or start-first.
- Java heap as well as metaspace, native memory, thread stacks, and page cache.
- CPU peaks, PID/file descriptors, and network bandwidth to the registry/DB.
- Replica counts, auto-restart, and capacity when a host fails.

A container in the `Up` state does not prove there is enough RAM to start an additional v2 instance. Recoverability depends on headroom and fault domains, not just `docker stats` at a single point in time.

### 3.3. Checking Image Architecture

~~~bash
# Only query authorized registries.
docker buildx imagetools inspect \
  registry.example.com/payments/api:RELEASE_TAG
~~~

The syntax is a sample; you need a real repo/tag, the Buildx plugin, and registry access. Verify that the manifest/index includes the right OS/architecture variant—do not assume an AMD64 image will run natively on ARM64. Emulation has limitations and overhead and must be designed/tested beforehand.

### 3.4. Rootless Engine and Host-Level Security

Rootless Docker reduces some daemon privileges but has different limitations regarding cgroups, networking/ports, and storage. A rootful Engine exposes a socket/API with very high host-management privileges. Document the mode in use, SELinux/AppArmor/seccomp, user namespaces, firewalls, and who is allowed to operate Docker; **do not switch daemon modes on release day** just to work around a permissions error.

## 4. Network Preflight: Required Connectivity Paths

~~~mermaid
flowchart TD
    ADMIN["CLI / CI"] -->|"SSH / mTLS"| ENG["Docker Engine"]
    ENG -->|"HTTPS / DNS / auth"| REG["Registry"]
    CLIENT["Real clients"] --> IN["Ingress / LB / TLS"]
    IN -->|"Host port / service network"| APP["App container"]
    APP -->|"DNS/TLS/secrets"| DEP["DB / broker / dependencies"]
    APP -->|"Logs / metrics"| OBS["Observability"]
    ENG -->|"Network/credentials"| BK["Backup destination"]
~~~

| Path | What to Check | Evidence |
|---|---|---|
| CI → Engine | SSH host key or mTLS CA/SAN, VPN/bastion, ACL | Engine identity matches |
| Engine → Registry | DNS, HTTPS, authentication, proxy, egress | Pull exact digest |
| Client → Ingress | Public DNS, TLS, inbound ACL, LB health | Smoke test from real client path |
| Ingress → API | Container name/IP, listener/bind, port | HTTP endpoint/health |
| App → DB | Private DNS, port, TLS, credentials | Integration probe without leaking secrets |
| App → Log/metrics | Endpoint, permissions, retention | Logs/metrics tied to the release |
| Backup → Storage | Route, key, quota/bandwidth | Backup + restore test |

### 4.1. Distinguishing Published Host Ports from Container Ports

~~~yaml
services:
  api:
    image: example/api:version
    ports:
      - "127.0.0.1:18088:8080"
~~~

Host loopback 18088 forwards to **container port 8080**. Another service on the same user-defined Compose network usually calls `api:8080`; `localhost` inside a container is always **that container's own** loopback, not automatically another API or DB container.

If the target machine is a remote Engine, the published port `127.0.0.1:18088` belongs to the **remote host**, not the laptop's localhost.

### 4.2. Do Not Weaken Security to Fix Networking

- Do not expose plaintext Docker API TCP `2375` over the network.
- Do not disable firewalls/cloud security groups or TLS verification to "test."
- Do not publish APIs on all interfaces if only ingress/loopback is needed.
- Do not mount the Docker socket into a web container to debug.
- Check IPv4/IPv6, DNS, and proxy environment variables when errors occur only in one location.
- With Docker Desktop, account for VM/WSL port forwarding; with a remote Engine, inspect the right host.

Registry, DB, and ingress certificates can fail due to an invalid CA, wrong SAN, or clock skew. Fix **certificates/trust/clocks** according to PKI instead of disabling verification.

## 5. Registry and Image: Source, Digest, and Pull Permissions

### 5.1. Identifying the Final Artifact

~~~text
registry.example.com/payments/api:2.7.0
registry.example.com/payments/api@sha256:<64-hex-digest>
~~~

The `<64-hex-digest>` string is a placeholder. For critical production workloads, the release record needs the **real registry/repository@sha256 digest**, because tags can be mutated if the registry allows it. The Image ID in the local Engine is the hash of the image config, **not automatically identical** to the registry manifest/index digest.

Record the registry hostname, namespace/repository, publisher identity, human-readable tag, approved digest, OS/architecture, and corresponding attestations/scans.

### 5.2. Images Must Have a Trusted Source and Digest-Bound Evidence

- Registry/publisher is permitted by policy; do not rely solely on the `official` name or pull count.
- Source commit and CI builder/provenance map to the exact image digest.
- Signature is verified using a trust anchor established **in advance** from an independent source.
- SBOM, CVE/EOL, secret scan, and license review are sufficiently fresh and match the target platform.
- Do not use an `amd64` image report as evidence for `arm64` if software/layers differ.
- Have a quarantine/revocation process if a signing key or publisher is compromised.
- Have an approval record; missing evidence does not automatically become PASS.

### 5.3. Logging In to the Registry with Least Privilege

~~~bash
docker login registry.example.com
~~~

For CI/CD, use short-lived/pull-only repository-scoped tokens and a credential helper/secret manager. `--password-stdin` pattern:

~~~bash
# PSEUDOCODE: SECRET_PROVIDER_COMMAND does not exist; replace with
# an internal provider that does not print secrets to logs or command history.
SECRET_PROVIDER_COMMAND | docker login registry.example.com \
  --username CI_PULL_IDENTITY --password-stdin
~~~

**Do not run verbatim.** Tokens should be passed from a protected secret manager without echoing to the terminal/logs. If the Docker client does not use a credential store, `~/.docker/config.json` may store auth material in decodable base64; base64 **is not secure encryption**.

| Identity | Should Have | Should Not Have |
|---|---|---|
| CI builder | Push to the specific repo/release path | Registry-wide admin |
| CD runner | Pull approved images | Push/overwrite production tags |
| Security verifier | Read manifest/signature/SBOM | Permission to modify artifacts |
| Developer | Pull/test sandbox images | Push to production repository |
| Registry admin | Manage access/retention with audit | Admin token in app runtime |

### 5.4. Availability to Pull Images During Recovery

Verify registry HA, DNS/TLS, egress, quotas/rate limits, retention, approved mirrors, and the ability to pull **both the new digest and the rollback digest**. Mirrors may require re-verifying the final digest/artifact if syncing alters content. Never substitute a `latest` image from an arbitrary source just because the primary registry is down.

Once authorized and holding a real digest:

~~~bash
# IMAGE_REF and TARGET_CONTEXT are authorized values, not literals.
docker --context TARGET_CONTEXT pull IMAGE_REF
~~~

`pull` downloads the manifest/layers to the target Engine without running the application entrypoint, though it uses network/disk and can mutate the local image store. Do not pull unfamiliar images onto production just to "inspect."

## 6. Build Once, Promote the Exact Tested Artifact

~~~mermaid
flowchart LR
    SRC["Reviewed source commit"] --> CI["BuildKit / CI build"]
    CI --> DIG["Image digest + platform"]
    DIG --> TEST["Functional tests / security scans"]
    TEST --> SIGN["Signature / attestation + approval"]
    SIGN --> REG["Publish/promote exact artifact"]
    REG --> CD["Deploy approved digest"]
    CD --> ACT["Verify actual running image"]
~~~

Rebuilding separately for staging and production can produce different digests due to base images, dependencies, build metadata, or toolchains. **Build once, promote validated artifact** preserves the link between source, tests, approval, and production.

If a rebase/rebuild/mirror changes the artifact digest, you must **re-evaluate the final artifact** instead of treating the old image's report as valid evidence.

### 6.1. Evaluating the Dockerfile Before Promotion

- Multi-stage builds to avoid carrying toolchains/caches into the final runtime when appropriate.
- Base image has reviewed version/EOL/digest and platform.
- Non-root UID/GID with least-privilege permissions.
- No copying of `.env`, registry tokens, SSH keys, or build secrets into layers.
- BuildKit secret mounts instead of `ARG PASSWORD` for build-time credentials.
- Proper `ENTRYPOINT`/`CMD` and `SIGTERM`/graceful shutdown handling.
- Temp/log paths compatible with a read-only rootfs.
- JVM heap/native memory within cgroup limits.
- Application-meaningful healthcheck/readiness, not just a loopback port check.
- Artifact includes required SBOM/provenance/scan evidence.

## 7. Compose Configuration: Interpolation vs. Runtime Environment

### 7.1. Three Distinct Layers of Values

1. **Interpolation:** The Compose CLI reads `${APP_IMAGE}` or `${HOST_PORT}` when rendering `compose.yaml`.
2. **Container environment:** Values in the service's `environment:` or `env_file:` present when the process runs.
3. **File-based config/secret:** File contents mounted into the container via volumes/configs/secrets depending on the backend.

Example:

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be approved}"
    ports:
      - "127.0.0.1:${HOST_PORT:-18088}:8080"
    environment:
      SPRING_PROFILES_ACTIVE: "production"
      LOG_LEVEL: "INFO"
~~~

`APP_IMAGE` is used by Compose to choose the image and **does not automatically appear** as an environment variable inside the container. `SPRING_PROFILES_ACTIVE` is part of the runtime environment. `HOST_PORT` is the **host port** and does not make the app change its port 8080 listener.

### 7.2. `.env` Differs from Service `env_file`

Compose's `.env` file supplies variables **for interpolating the Compose model**, not for automatically injecting every variable in the file into the container.

~~~dotenv
APP_IMAGE=registry.example.com/payments/api@sha256:REPLACE_WITH_REAL_DIGEST
HOST_PORT=18088
~~~

Whereas:

~~~yaml
services:
  api:
    env_file:
      - ./config/api.runtime.env
~~~

provides the container environment from the specified file, with Compose precedence and file path semantics. `docker compose --env-file ...` is a source for **interpolation**, not identical to service `env_file:`. Multiple precedence levels exist across shell, Compose `environment`, `env_file`, and image `ENV`; verify both **interpolation precedence** and **runtime precedence** against documentation.

### 7.3. Fail-Fast Instead of Accepting Empty Variables

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Approved image digest required}"
    environment:
      APP_ENV: "${APP_ENV:?Select deployment environment}"
~~~

The `:?` syntax requires the variable to exist and be non-empty. It **does not verify** that the digest belongs to an allowed registry/publisher or that `APP_ENV` is an allowed value; separate CI policy checks are needed.

### 7.4. Rendering the Model Without Deploying

~~~bash
docker compose config --quiet
docker compose config --images
docker compose config --services
docker compose config --volumes
~~~

`config --quiet` checks structure and model validity per the parser; it **does not** check backups, image signatures, host bind paths, or application readiness. `config --images` lists references for review; it does not prove an artifact is safe.

**Warning:** `docker compose config` and `config --environment` can print sensitive env values. Use `--quiet`/narrow lists in CI and redact when sharing evidence.

## 8. Configs and Secrets Need Clear Sources, Permissions, and Lifetimes

### 8.1. Classify Instead of Putting Everything in `environment`

| Data | Usually Suitable Mechanism | Limitations |
|---|---|---|
| Ports, log levels, non-sensitive feature flags | Config/environment | Inspectable and versioned |
| Non-secret configuration files | Read-only bind mount/config | Correct source/owner/path |
| DB passwords, API tokens, private keys | Secrets/secret manager, restricted-permission files | Do not commit/print in logs |
| Registry pull tokens | CI credential helper/secret store | Do not grant to the app |
| Docker admin SSH keys/mTLS client keys | IAM/PKI vault | Daemon privilege; do not mount into app |
| Public CA certificates | Trusted config | Must have valid source and rotation |
| Database data | Volumes/DB/backup | Do not treat as config files |

### 8.2. Compose Secret Example

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Approved image required}"
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: "/run/secrets/db_password"

secrets:
  db_password:
    file: ./secrets/db-password.txt
~~~

The file `./secrets/db-password.txt` must be provisioned securely and **never committed to Git**. The process/app must support reading `/run/secrets/db_password` (or use a reviewed entrypoint); Docker does not force Java libraries to read every `*_FILE` variable.

**Important:** In local Compose, file-based secrets do not automatically have all the security properties of Raft-managed **Swarm secrets**. Source files still require host/client permission and lifecycle controls; never assume they are encrypted at rest in the same way. With external secret managers, verify IAM/network/availability.

### 8.3. Rules Before Provisioning Secrets

- Provision per **release and environment**; do not use staging credentials for prod.
- Runtime identity reads only needed secrets, not the entire secret store.
- Do not put secrets in Dockerfile `ARG`/`ENV`, images, history, or CI stdout.
- Do not pass DB passwords via CLI arguments where they can leak in process listings/history.
- Have rotation/expiry and compromise revocation procedures.
- Check file/owner/mount permissions, SELinux/AppArmor, and container paths.
- If a new secret is incompatible with app v1, rollback requires a secret versioning plan.
- Do not paste context exports containing TLS private keys into tickets.

### 8.4. Local Compose and Swarm Are Two Different Models

Docker Compose manages containers on a single Engine; Swarm services/stacks have their own secrets/configs management and manager quorum mechanisms. A YAML defining `secrets` can have different semantics depending on backend/version. Do not infer that `docker compose up` on one Engine automatically enables Raft encryption or provides RBAC like a dedicated secret manager.

## 9. Identity and Permissions: Who Can Do What?

| Identity | Reasonable Scope | Avoid |
|---|---|---|
| Developer/CI | Build/test images, push to assigned repo | Production Docker socket |
| CD deployer | Deploy exact digest per change approval | Registry-wide admin and all hosts |
| Registry pull account | Read allowlisted images | Push/delete |
| Runtime app UID | Read configs, write to specific data/temp paths | Root/privileged, Docker socket |
| Backup operator | Back up/restore storage in assigned scope | Uncontrolled access to all volumes |
| Platform admin | Manage Engine/network under audit | Perpetual shared credentials |

**The Docker socket/API on a rootful Engine typically grants privileges nearly equivalent to host root.** Do not add users to the `docker` group if they only need to view logs without an appropriate authorization layer. For a remote Engine, SSH must verify host keys and user/socket permissions; TCP must use **mutual TLS (mTLS) authenticating both client and server**, firewalls/VPNs, and credential management—never expose a plaintext daemon to the Internet.

### 9.1. Runtime Hardening to Verify on the Image Itself

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Approved digest required}"
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=64m
    pids_limit: 128
    mem_limit: 512m
~~~

This is a **sample baseline**: it does not guarantee any arbitrary Java/Node/Python app will run immediately. Test temp paths, file permissions, memory overhead, capabilities, and logging. Do not drop constraints or add `privileged: true` just because startup failed.

### 9.2. UID/GID and the Host Filesystem

`user: "10001:10001"` does not automatically grant ownership of files in a bind mount; **daemon host** owner/mode/ACL/SELinux labels still apply. You need to know:

- The app's UID/GID, host file ownership, and required read/write access.
- Read-only config vs. writable data paths, temp/cache/log directories.
- User namespace/rootless Docker and Docker Desktop VM file sharing.
- Never `chmod -R 777` production data to fix permission errors.
- Never `chown` an entire DB volume without backups/owner mapping.

**Separate the identity authorized to deploy Docker from the process running inside the container**: the deployer may need high Engine privileges, whereas the app process usually does not and should not receive them.

## 10. Inventorying Data Before Creating a New Container

### 10.1. The Writable Layer Is Not the Place for Important Data

A container's writable layer can vanish when the container is removed/recreated. Any application with data that must survive an image replacement must use a **named volume, bind mount, external database/storage**, or an appropriate persistence mechanism.

~~~mermaid
flowchart LR
    OLD["App container v1"] -.->|"Previously used"| VOL["Named volume / host bind"]
    NEW["App container v2"] -->|"Will use"| VOL
    VOL --> HOST["Daemon host storage / volume driver"]
    HOST --> BACKUP["Restore-tested backup"]
    NEW --> DB["External database"]
    DB --> DBBACKUP["DB-consistent backup"]
~~~

Before deploying, document the **data source**, **owner**, **driver**, **mount target**, **permissions**, **schema**, and **recovery plan**. Never just write "Docker saves the volume automatically."

### 10.2. Comparing Storage Types

| Type | How Source Is Resolved | Preparation Issues |
|---|---|---|
| Named volume | Engine/volume driver on target host | Same-named volume on another host may lack data |
| Bind mount | Actual path on **daemon host** | Missing path, wrong file/dir type, UID/GID, SELinux |
| tmpfs | Runtime memory | Lost when container stops/recreates |
| Remote DB | Database server/cluster | TLS/IAM, network, schema, migration, backup |
| Object storage | Separate API/storage | Credentials, versioning, retention, consistency |
| Distributed volume driver | Driver/plugin/storage backend | Plugin health, mount semantics, failover testing |

Do not assume Docker Swarm/Compose automatically synchronizes local named volumes between hosts. Moving a workload to another machine using the same local volume name can result in different or empty data.

### 10.3. Inspecting Volumes with Read-Only Commands

~~~bash
docker volume ls
docker volume inspect APP_DATA_VOLUME
docker compose config --volumes
~~~

`APP_DATA_VOLUME` is a placeholder. `inspect` reports driver/options/mountpoint, **not backup status or data consistency**. Use the right Docker context: a remote daemon's volume does not live on your laptop's filesystem.

### 10.4. Using External Volumes to Prevent Accidental Creation

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Approved image required}"
    volumes:
      - type: volume
        source: app_data
        target: /var/lib/app

volumes:
  app_data:
    external: true
~~~

`external: true` requires the volume to be provisioned outside the Compose project. If missing, Compose errors out rather than creating a new project-managed volume. This helps **fail closed** in production, though it **does not create backups or check data integrity**.

If critical data is kept in a Compose-managed named volume, maintain a dedicated lifecycle/runbook and **never run `docker compose down --volumes` in routine deploy/rollback procedures**.

### 10.5. Bind Mounts: Do Not Auto-Create a Directory Instead of a Config File

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Image required}"
    volumes:
      - type: bind
        source: /srv/payments/config/application.yml
        target: /run/config/application.yml
        read_only: true
        bind:
          create_host_path: false
~~~

Where Compose/runtime supports `create_host_path: false`, this requires the source path to already exist rather than auto-creating a missing path. This catches typos before a container starts misconfigured. The file `/srv/payments/config/application.yml` must exist **on the daemon host**, with the right file type, contents, owner/mode, and security labels.

Be careful with Windows/macOS Docker Desktop and remote Docker Engines: paths are translated/shared per their respective backends. Do not assume `./config` on a laptop becomes the server's file when Compose targets a remote daemon.

### 10.6. Write Permissions, Mount Points, and Java Apps

If an app runs as UID 10001 while `/var/lib/app` is owned by root without write permissions, `Permission denied` can occur. Preparation procedure:

1. Identify the UID/GID the app will run under.
2. Check existing data volumes and current permissions.
3. Verify the mount target/driver matches the actual path the app writes to.
4. Evaluate ACL/SELinux/AppArmor/rootless/user namespaces.
5. If ownership must change, ensure backups exist and perform a **scoped** migration/`chown`.
6. Verify app read/write behavior in a lab/test environment under the real identity.
7. Never `chmod 777` and never use root/privileged as the default workaround.

### 10.7. Disk Persistence and Disk-Full Incidents

When disk fills up, Docker pull/extract can fail, DB WAL writes can stall, container logs can grow unchecked, and old images may be evicted—destroying rollback options. Budget **space for the new release, old release, logs, and temporary backups**, configure disk/inode alerts, and plan capacity expansion.

Never run `docker system prune -a --volumes` to free space in production, as it can destroy volumes that appear unused at that moment but are still needed for recovery.

## 11. Backups Must Be Consistent and Restorable

### 11.1. Two Different Types of Backups

**Configuration/orchestration backup:** Compose files, release records, Docker context policy (without arbitrarily storing private keys), image digests, IaC, network/port plans, certificates/config revisions, and IAM permissions.

**Business data backup:** Database snapshots/dumps/WAL, named volumes, bind mounts, object storage state, offsets, event logs, and system encryption keys.

A backup of `compose.yaml` does not restore a database; a volume copy does not recreate access policies or registry credentials.

### 11.2. RPO and RTO Shape the Backup Strategy

- **RPO (Recovery Point Objective):** Maximum acceptable data loss window, e.g., 5 minutes.
- **RTO (Recovery Time Objective):** Target time to restore service availability, e.g., 30 minutes.

If a DB is backed up only every 24 hours without WAL/binlog/replication, it **cannot prove** it meets a 5-minute RPO. If a backup takes 3 hours to download/restore, it is unlikely to meet a 30-minute RTO even if the backup file exists.

### 11.3. Backing Up Regular App Data vs. Databases

For a volume containing only static files/assets where **writes have stopped**, you can back up via snapshot/copy/archive and verify checksums/restore. For an actively writing PostgreSQL/MySQL instance, **tarring the volume directly while the DB is live** can produce an inconsistent backup.

Use engine-appropriate procedures:

- Logical dumps or physically consistent backups.
- Quiesce/transaction checkpoints or DB-coordinated filesystem snapshots.
- WAL/binlog/PITR when low RPO is required.
- Backup encryption, retention, and off-host/cross-AZ copies.
- Restore tests in an isolated environment verifying row counts/checksums/business integrity.
- Version compatibility and key recovery procedures.

**A backup job reporting SUCCESS is not enough:** you must prove the data can be **restored** and actually used by the app.

### 11.4. Backup/Restore Checklist

| Question | Required Evidence |
|---|---|
| Which data does the latest backup cover? | Volume/DB identifier, timestamp, and size |
| How is application consistency ensured? | DB backup/snapshot method |
| Is the backup on the same host or off-host? | Storage location and failure domain |
| Is the file still readable/decryptable? | Checksum, key access, restore rehearsal |
| How long does restore take? | RTO test on realistic data size |
| What is the maximum potential data loss? | Measured RPO and transaction log coverage |
| Who can restore/delete backups? | IAM, approval, and audit |
| Does the backup contain sensitive data? | Encryption/retention/secure disposal |
| Do schema/secrets/configs need to be restored together? | Release-compatible recovery plan |

Never use real sensitive data as drill data on personal laptops or in public CI artifacts.

## 12. Database Migrations Cannot Be Automatically Rolled Back via Image

### 12.1. Schema and Artifact Are Two Separate States

~~~mermaid
flowchart TD
    PRE["Preflight + approval"] --> BK["DB-consistent backup + restore test"]
    BK --> COMP["Check schema compatibility / migration plan"]
    COMP --> MIG["Controlled migration"]
    MIG --> NEW["New image release"]
    NEW --> TEST["Business + data integrity checks"]
    TEST -->|"Pass"| CLOSE["Monitor and close change"]
    TEST -->|"Fail"| DEC["Decide app rollback / schema repair / restore"]
    DEC --> REST["Recovery within RPO/RTO and approval"]
~~~

A migration that drops columns or transforms data can make app v1 **incompatible** even if operators revert to image v1. Image rollback, config rollback, and data restore must be evaluated **separately**.

### 12.2. Expand–Migrate–Contract

For systems needing minimal downtime, consider:

1. **Expand:** add new columns/indexes/schema compatible with the old app.
2. **Migrate:** backfill/process data safely, testing both old and new apps as needed.
3. **Deploy:** switch the app using an appropriate rollout/traffic strategy.
4. **Contract:** drop legacy components **in a later release** once confirmed unused.

Not every migration fits this pattern, but it helps avoid a new release forcing the DB into a state that cannot roll back. Verify transactions/idempotency/locks and real data volumes.

### 12.3. Mandatory Migration Worksheet

| Item | Question |
|---|---|
| Current/new schema | Which version, and which applications use it? |
| Breaking nature | Additive or destructive? |
| Mixed-version | Can app v1 and v2 access the DB simultaneously? |
| Volume/load | How long will the migration take on the real dataset? |
| Permissions | Who is authorized to change the schema? |
| Backup | Which backup exists, and has restore been tested? |
| Partial failure | Is the migration idempotent/transactional, or does it need repair? |
| Rollback | App-only rollback or data restore? |
| Side effects | Can emitted events/external writes be undone? |

If a migration requires downtime, schedule a maintenance window and business communication; do not claim zero downtime just because Docker supports restart policies.

## 13. Sample Compose Template for a Prepared Deployment

This is a **reference template with placeholders**, not a Compose file runnable verbatim. Its goal is to show how the five input contracts map into the runtime model; each real service must supply application-specific image/ports/health/permissions.

~~~yaml
name: payment-api
services:
  api:
    image: "${APP_IMAGE:?Full approved digest is required}"
    pull_policy: always
    user: "10001:10001"
    restart: unless-stopped

    ports:
      - "127.0.0.1:${HOST_PORT:-18088}:8080"

    environment:
      APP_ENV: "production"
      APP_CONFIG_PATH: "/run/config/application.yml"
      APP_SECRET_PATH: "/run/secrets/db_password"

    volumes:
      - type: bind
        source: "${APP_CONFIG_DIR:?Approved config dir required}/application.yml"
        target: "/run/config/application.yml"
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: app_data
        target: /var/lib/app

    secrets:
      - db_password

    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=64m
    pids_limit: 128
    mem_limit: 512m
    stop_grace_period: 30s

volumes:
  app_data:
    external: true

secrets:
  db_password:
    file: "${APP_SECRET_FILE:?Provide secure source path}"
~~~

### 13.1. Assumptions That Must Be Proven

| Declaration | Pre-Deploy Condition |
|---|---|
| `APP_IMAGE` | Real registry/repository@sha256 digest; trust/scans pass |
| `pull_policy: always` | Pull allowed, network/registry available; digest still must be approved |
| `user: "10001:10001"` | App image and volume/config have proper read/write permissions |
| `127.0.0.1:HOST_PORT:8080` | Appropriate ingress/TLS exists; host port is free |
| Bind `APP_CONFIG_DIR` | **Daemon host** path has the file with right version/permissions |
| `app_data external` | Volume exists on the right Engine/driver and is backed up |
| Secret file | Provisioned via trusted channel, never in Git |
| `read_only + tmpfs` | App writes only to intended temp/data paths; health/probe tests pass |
| `mem_limit / pids_limit` | Sufficient resources under peak load and rollback |
| `stop_grace_period` | App handles SIGTERM/graceful stop and traffic draining |

**There is no universal `healthcheck` for every Java app.** Before a real release, add a probe provided by the app and verify readiness from ingress as well. If the endpoint requires auth, design the probe so it does not expose credentials.

### 13.2. Interpolation Does Not Replace Validation

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config --images
docker compose config --volumes
~~~

With the model above, `config --quiet` may require the variables to be supplied; that **does not prove** the bind path on the remote Engine or the external volume exists. Preflight must verify the actual host/registry/storage/IAM.

### 13.3. Do Not Confuse Local Compose with Swarm

`docker compose up` creates containers on the selected Engine. `docker stack deploy` deploys services into Docker Swarm with a different set of supported attributes and requires managers/quorum. Do not assume all `pull_policy`, local secrets, and newer Compose model features behave identically in Stack deploy. If using Swarm, plan placement, registry auth distribution, manager quorum, and multi-host volumes separately.

## 14. Reviewing Permissions, Network, and Data Under Least Privilege

### 14.1. Security Boundaries During Deployment

~~~mermaid
flowchart LR
    DEV["Developer"] -->|"Review source"| CI["CI build identity"]
    CI -->|"Scoped push"| REG["Registry"]
    CD["CD identity"] -->|"Pull+deploy approved digest"| ENGINE["Docker Engine"]
    ENGINE --> APP["Non-root app UID"]
    APP --> DATA["Scoped data volume"]
    APP --> SEC["Only service-owned secrets"]
    ADMIN["Platform admin"] -->|"Host/rootful daemon admin"| ENGINE
~~~

CI, CD, and the runtime app **do not need the same credentials or permissions**. Limit the blast radius so a compromised repo does not give an attacker read access to production volumes/secrets.

### 14.2. Tasks Requiring Separate Owners

| Task | Accountable Owner | Evidence |
|---|---|---|
| Allow registry/publisher | Security/platform | Trust policy |
| Push release artifact | CI identity | Build/provenance/signature |
| Pull/deploy image | CD/deployment identity | Change approval and audit |
| Provision config/secrets | Platform/secret owner | Config version and access log |
| Create volume/path/backup | Storage/DB operator | Backup + restore test |
| DB migration | DBA/application owner | Migration plan and validation |
| Change firewall/DNS/TLS | Network/PKI owner | ACL/cert/route approval |
| Restore data | Incident/DB owner | RPO/RTO and restore log |

One account may hold multiple roles in small environments, but **who owns which permission** should still be documented without granting perpetual shared credentials.

### 14.3. Do Not Broaden Permissions to Bypass Startup Errors

Improvised fixes to avoid:

~~~text
chmod -R 777 /srv/production-data
docker run --privileged ...
mount /var/run/docker.sock into an application container
open unauthenticated Docker API TCP 2375
publish a database on 0.0.0.0 without a firewall
disable TLS verification for registry/DB
switch to a registry admin token when a pull-only token fails
~~~

The list above describes **anti-patterns**. Fix the wrong UID/GID, path, TLS, registry scope, and policy with the proper owner—do not escalate privileges and leave them open.

## 15. Preflight Phase: PASS / HOLD / REJECT Outcomes

### 15.1. Gates Cannot Be Replaced by "Testing in Production"

| Gate | Pass Condition | When Missing/Wrong |
|---|---|---|
| Target identity | Context and actual Engine match inventory | HOLD |
| Host capacity | Disk/CPU/RAM/port/VM policy sufficient | HOLD |
| Image | Digest/platform, signature/evidence, and registry policy pass | HOLD/REJECT |
| Registry auth | Pull-only identity, TLS, and network work | HOLD |
| Configuration | Model rendered, reviewed, no missing vars/secrets | HOLD |
| IAM/runtime | User/caps/mounts/network approved | HOLD/REJECT |
| Data | Correct volume/path/owner/schema, not accidentally empty | HOLD |
| Backup | Consistent backup exists, restore tested per policy | HOLD |
| Migration | Compatibility and rollback/repair plan exist | HOLD |
| Release | Smoke/end-to-end tests and approver present | HOLD |
| Recovery | Old release/digest/config/secrets and data strategy ready | HOLD |

**APPROVED only when mandatory gates pass.** An image running in development does not waive verifying the right production Engine/data/secrets.

### 15.2. Separating Three Verification Phases

**Phase 1 — Read config/metadata:** `docker info`, `docker compose config --quiet`, `docker volume inspect`, manifest info, access review. Creates no containers/volumes.

**Phase 2 — Controlled connectivity and permission checks:** registry pull in an appropriate environment, DNS/ingress/DB tests in staging, verifying config path/secret availability, backup restore rehearsal. May create artifacts/cache/test workloads.

**Phase 3 — Approved deploy:** create/recreate containers, migrations, traffic switch, and rollback on failure. Execute only after authorized owners confirm scope/timing.

Do not treat Phase 1 PASS as proof that Phases 2 and 3 will succeed automatically.

## 16. Preparing the Deployment Flow and Post-Change Verification

### 16.1. Sample Deployment Sequence

~~~mermaid
flowchart TD
    INIT["Release ticket + exact digest"] --> H["Host/context/network/capacity preflight"]
    H --> G["Registry + image/security approval"]
    G --> CFG["Render config + provision secret"]
    CFG --> DATA["Volume/data integrity + backups + migration plan"]
    DATA --> TEST["Staging smoke + recovery rehearsal"]
    TEST --> APPROVE{"Approval + change window?"}
    APPROVE -->|"No"| HOLD["HOLD"]
    APPROVE -->|"Yes"| PULL["Pull approved digest on target"]
    PULL --> DEPLOY["Apply scoped changes"]
    DEPLOY --> VERIFY["Verify running digest, health, logs, business"]
    VERIFY -->|"Fail"| ROLLBACK["Rollback/restore per runbook"]
    VERIFY -->|"Pass"| MON["Monitor + close change"]
~~~

Preparation must finish **before** `up -d` or a migration becomes the pipeline's final action. Do not "assume space is left," pull a new image, and only then check disk space.

### 16.2. State-Changing Commands Have Different Effects

| Command | Effect to Know |
|---|---|
| `docker compose config --quiet` | Parses/validates model; creates no containers |
| `docker compose config --images` | Lists image references; does not run images |
| `docker compose pull` | Pulls images to the Engine; does not recreate services |
| `docker compose up -d` | Creates/recreates/starts containers per model |
| `docker compose restart` | Restarts existing containers; **does not** apply new env/port mappings like recreate |
| `docker compose down` | Stops/removes project containers and networks; preserves named volumes by default |
| `docker compose down --volumes` | Can remove project-managed volumes; risk of data loss |
| `docker volume rm` / `prune` | Deletes data/storage per command scope; not a way to "debug networking" |
| `docker compose logs` / `ps` | Observes state; does not modify the application |
| `docker inspect` | Reads metadata; does not verify business logic |

`down` can also cause downtime for a single-replica application. Do not promise that `up -d` gives zero-downtime rolling updates. Reducing disruption requires blue-green/canary/HA proxy/ingress or an appropriate orchestration platform and capacity.

### 16.3. Post-Deploy Must Verify the **Actual Artifact**

Do not just check the tag in the Compose file; compare the **running container against the approved digest** and appropriate Image ID/reference via Engine/registry metadata. Note that a container's `.Image` is typically the image configuration hash, **not the registry manifest/index digest**; retain the mapping from approved digest → pulled image → running container ID for accurate evidence.

Check concurrently:

- Correct Docker Engine and Compose project.
- Correct image/digest/platform/config version.
- Health/readiness from a proxy or real client, not just the container's local healthcheck.
- Database queries/migrations and write permissions on the right data path.
- Logs/metrics/traces and resource consumption.
- TLS/ingress, DNS, ports, network ACLs, and authentication.
- Backup/recovery remains valid after the change.
- No orphaned old-project containers or unintentionally still-valid old secrets.

## 17. Rollback and Recovery Must Be Prepared Like a Second Release

### 17.1. Artifacts and Configuration of the Previous Release

Record:

- Image digest v1, pull location, and security revalidation results if required.
- Compose revision v1 along with **non-sensitive** variable values and links to secret versions.
- Host/volume/path layout v1 and user/group permissions.
- DNS/ingress/load balancer routes and feature flag states.
- DB schema/backup compatibility and migration reversal or restore plan.
- Monitoring/smoke tests to verify whether rollback succeeded.
- Authorized decision maker for rollback vs. continue-forward.

An old image that previously worked may **no longer be safe** due to CVEs/EOL/key compromise; weigh security policy when choosing rollback.

### 17.2. App Rollback Does Not Mean DB Restore

| Failed Change | Recovery That May Be Needed | Notes |
|---|---|---|
| Buggy image logic, unchanged schema | Redeploy digest v1 | Check CVEs and data compatibility |
| Wrong runtime config | Restore config revision and recreate | Do not expose secret values |
| Expired/revoked secret | Provision/rotate right secret | Do not hard-code tokens |
| Schema-breaking DB migration | Repair/restore per DBA plan | Image rollback is insufficient |
| Corrupted/deleted volume | Restore data from valid backup | Cannot be solved with `docker build` |
| Total host failure | DR Engine + volumes + registry + IAM + DNS | Local volumes do not auto-move hosts |
| Registry outage | Approved cache/mirror | Do not use arbitrary tags/sources |

### 17.3. Stop Conditions and Post-Recovery Evidence

Halt the rollout and trigger the runbook when encountering:

- Containers continuously restarting/OOMing or failing readiness within threshold.
- Business error counts/latency breaching canary/production SLOs.
- Failed DB migration or detected data inconsistency.
- Bind mount pointing to an unexpectedly empty directory/volume.
- Registry artifact/digest mismatch against the record.
- Missing or exposed secret/TLS/identity.
- Disk/capacity dropping below safe thresholds.
- Application unable to gracefully stop or unverified rollback path.

After rollback/restore, verify **business requests**, actual data, performance, logs, and audit records. Never close an incident simply because `docker compose ps` shows `Up`.

## 18. Lab A — Read-Only Preflight Worksheet on an Authorized Docker Engine

**Goal:** identify the target Engine, versions, Docker resources, volumes, and image list **without** pulling, creating, or deleting containers.

**Prerequisites:** Docker CLI/Compose plugin, an authorized lab or staging Engine. Do not use production as a testbed without authorization. If the Engine is not running or you lack permission, stop at reading the sample outputs.

### 18.1. Verify Target Identity

~~~bash
docker context ls
docker context show
docker version
docker compose version
docker info --format 'engine={{.Name}} os={{.OperatingSystem}} arch={{.Architecture}}'
~~~

Write down:

~~~text
Target context: [fill in]
Expected Engine identity: [fill in from inventory]
Observed Engine name: [fill in from docker info]
OS / architecture: [fill in]
Engine version / Compose version: [fill in]
Target identity conclusion: PASS / HOLD
~~~

If the Engine name differs from the record, **HOLD** rather than switching to another context by guesswork.

### 18.2. Check Storage/Capacity Within Authorized Scope

~~~bash
docker system df
docker volume ls
docker network ls
docker image ls
~~~

These commands are mostly read-only, but output can reveal internal workload/registry names. Do not print `docker inspect` of containers holding env secrets or copy full logs to public places.

If you have SSH access to the Linux lab host:

~~~bash
df -h
df -i
free -h
~~~

Compare host disk against Docker image usage; free space in the image store does not mean volume storage has sufficient space. With Docker Desktop, also check VM disk/resource limits.

### 18.3. Calculate Whether Room Remains for Rollback

Hypothetical data:

~~~text
VM/host free space: 12 GiB
New v2 image requires: 3 GiB
Logs and temp during release window: 2 GiB
Temporary backup/migration: 5 GiB
Minimum policy buffer: 4 GiB
Total needed: 14 GiB
~~~

12 GiB is less than 14 GiB → **HOLD** even if `docker compose config` passes. Do not run prune arbitrarily to make room; expand capacity, relocate temporary backups per plan, or reduce scope at the design level.

### 18.4. Target Host Readiness Scorecard

| Gate | Evidence | PASS/HOLD |
|---|---|---|
| Engine identity | `docker info .Name` matches inventory | ... |
| Platform | OS/arch supported by image | ... |
| Engine/Compose version | Within support matrix | ... |
| Disk/inodes | Sufficient for release + rollback + backup buffer | ... |
| CPU/RAM/PIDs | Capacity and limits appropriate | ... |
| Registry reachability | Network/DNS/TLS within policy | ... |
| Ingress/egress | Firewall/ports/TLS approved | ... |
| Backup & restore | Restore test still valid | ... |

The lab is complete when you have **a clear status table**, not necessarily all gates PASS. Recording HOLD at the right time is a good result.

## 19. Lab B — Testing Compose Interpolation Without Creating Containers

**Goal:** observe the difference between the rendered config file and container runtime; catch missing variables or unsuitable host ports before running `up`.

Create the two files **only in your own dedicated lab directory**, not inside this module directory. The sample uses a public image to analyze configuration, **does not treat the image as production-ready**, and the lab **does not pull/run the image**.

### 19.1. File `compose.lab.yaml`

~~~yaml
name: deploy-preflight-lab
services:
  demo:
    image: "${APP_IMAGE:?Choose a lab image reference}"
    command: ["sh", "-c", "echo demo-ready"]
    user: "10001:10001"
    ports:
      - "127.0.0.1:${LAB_HOST_PORT:-18088}:8080"
    environment:
      APP_MODE: "${APP_MODE:?APP_MODE required}"
      SERVER_PORT: "8080"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
~~~

This sample is for **rendering the model**, not guaranteeing that the `busybox` image runs an HTTP server on port 8080. `ports` is a publish request and does not create a listener.

### 19.2. File `.env.lab`

~~~dotenv
APP_IMAGE=busybox:1.36
LAB_HOST_PORT=18088
APP_MODE=lab
~~~

Contains no secrets. In real deployments, `APP_IMAGE` must be a vetted digest; do not use this mutable tag as a production pattern.

### 19.3. Render Without Running

~~~bash
docker compose --env-file .env.lab -f compose.lab.yaml config --quiet
docker compose --env-file .env.lab -f compose.lab.yaml config --images
docker compose --env-file .env.lab -f compose.lab.yaml config --services
~~~

Expected:

~~~text
config --quiet: exit code 0 if YAML/variables are valid
config --images: busybox:1.36
config --services: demo
~~~

No containers are created. If no Docker Engine is running, some `config` commands can still process local files depending on plugin behavior; do not infer that they checked the target Engine or registry permissions.

### 19.4. Fail-Fast Drill

Remove the `APP_MODE=lab` line from `.env.lab` (in the lab file) and re-run `config --quiet`. With `${APP_MODE:?APP_MODE required}`, Compose should report an error for the missing/empty variable. That is the **desired outcome**: blocking before deploy.

Restore the line, then suppose an operator sets `LAB_HOST_PORT=443` without checking port conflicts/ingress. `config --quiet` can still PASS because it **does not prove port 443 on the real host is free**. Conclusion: a passing parse does not replace host/network preflight.

### 19.5. End-of-Lab Questions

- Does `APP_IMAGE` automatically appear in the container environment? **No**, unless explicitly declared.
- Does `.env.lab` automatically become a secret store? **No**.
- Does having `ports` make the app automatically listen on port 8080? **No**.
- Does `config --quiet` check registry tokens or signatures? **No**.
- Does `LAB_HOST_PORT` change the app's port inside the container? **No**; the container still references port 8080 in the mapping.
- If a remote context is selected, which machine do bind paths and host ports belong to? The **daemon host**, not automatically the laptop.

## 20. Lab C — Backing Up and Restoring a **Test** Volume Without Production Data

**Goal:** distinguish an Engine volume from proving it can be restored. The lab creates **three distinctly named volumes** on an authorized lab Engine: one data volume, one tar backup volume, and one restore volume. All three reside on the **same Engine**, so **this lab does not prove off-host DR**.

**Prerequisites:** run only on a lab Engine, never production; permission to create volumes and run the permitted `busybox:1.36` image. Before running, verify no volume with the same name belongs to another app. If not allowed to create volumes, complete this as a paper exercise.

### 20.1. Check for Non-Conflicting Names

~~~bash
docker context show
docker volume ls
docker volume inspect preflight-lab-data-v1
docker volume inspect preflight-lab-backup-v1
docker volume inspect preflight-lab-restored-v1
~~~

If `inspect` reports not found, that is the expected pre-lab state. **If a name already exists, stop and choose three different lab names**—do not overwrite or delete it.

### 20.2. Create Test Volumes and a Dummy Data File

~~~bash
# ONLY ON AN AUTHORIZED LAB ENGINE.
docker volume create preflight-lab-data-v1
docker volume create preflight-lab-backup-v1

docker run --rm \
  --mount type=volume,source=preflight-lab-data-v1,target=/data \
  busybox:1.36 sh -c 'printf "release-test-data\n" > /data/check.txt'
~~~

There are no passwords, databases, personal data, or production host paths in this lab. `docker run` creates and removes a temporary container **without deleting the named volume**.

### 20.3. Archive Data Where **Writes Have Stopped**

~~~bash
docker run --rm \
  --mount type=volume,source=preflight-lab-data-v1,target=/data,readonly \
  --mount type=volume,source=preflight-lab-backup-v1,target=/backup \
  busybox:1.36 sh -c 'cd /data && tar -czf /backup/data.tar.gz .'
~~~

No active writer is running, so the test file is consistent at a simple level. For live PostgreSQL/MySQL/Redis in production, **do not use this simple tar command as a database-consistent backup**.

### 20.4. Restore to a **Different** Volume Without Overwriting Source Data

~~~bash
docker volume create preflight-lab-restored-v1

docker run --rm \
  --mount type=volume,source=preflight-lab-backup-v1,target=/backup,readonly \
  --mount type=volume,source=preflight-lab-restored-v1,target=/restore \
  busybox:1.36 sh -c 'cd /restore && tar -xzf /backup/data.tar.gz'
~~~

Verify:

~~~bash
docker run --rm \
  --mount type=volume,source=preflight-lab-restored-v1,target=/restore,readonly \
  busybox:1.36 cat /restore/check.txt
~~~

Expected output:

~~~text
release-test-data
~~~

**Key takeaway:** having a backup file is not enough; you must be able to restore it and verify the exact data. The test backup volume still lives **on the same Engine/storage fault domain**; if the host is lost, the backup can be lost too. Production requires off-host/off-site copies, encryption, retention policies, and restore rehearsals.

### 20.5. Scoped Lab Resource Cleanup

Only after verifying all three volumes were **created by you**, no container is using them, and evidence no longer needs to be kept:

~~~bash
# CLEANUP SAMPLE — explicitly confirm the three lab volume names.
docker volume rm preflight-lab-data-v1 \
  preflight-lab-backup-v1 preflight-lab-restored-v1
~~~

**Do not run `docker volume prune` or `docker compose down --volumes` to clean up the lab.** Removing volumes deletes their data; on shared Engines, always verify context and scope.

## 21. Lab D — Tabletop: Deciding Whether a Release Can Enter Production

**Scenario:** a team has a Java v2 image. The private registry is reachable from CI, but the production host has not been issued a pull token. The image tag `2.7.0` is not pinned by digest. The production host is nearly out of disk, with 5 GiB left. The database schema migration renames a column, so v1 rollback may fail. The named volume `db-data` exists on the staging host but has not been seen on production. Compose bind-mounts `./config/application.yml`, yet the CLI runs from a laptop targeting a remote Engine. The team's `.env` file holds the real DB password with no secret management; the app runs as root because the non-root UID cannot write to the log directory.

### 21.1. Evaluating Each Contract

| Gate | Available Evidence | Reasonable Decision |
|---|---|---|
| Target identity | Engine hostname/context not yet verified | HOLD |
| Host capacity | 5 GiB, excluding layers/backup/rollback | HOLD |
| Image identity | Tag only, no digest/verification | HOLD |
| Registry auth | Production host lacks pull identity | HOLD |
| Config/bind path | Source path not verified on daemon host | HOLD |
| Secret | DB password in `.env` and workflow unprotected | HOLD/REJECT per policy |
| Runtime UID | App cannot run non-root; root used as workaround | HOLD |
| Data volume | Only staging volume exists; prod data unclear | HOLD |
| DB migration | No backward-compatibility/restore plan | HOLD |
| Rollback | V1 may not work with new schema | HOLD |

**Sample conclusion:** do not deploy. Open issues/tickets for each owner rather than resolving it with `compose up -d` or copying passwords directly into YAML.

### 21.2. Minimum Remediation Steps Learners Should Propose

1. Verify the exact Docker context and production host inventory.
2. Check disk/capacity and image cache/rollback space.
3. Verify publisher, manifest digest/platform, and supply-chain evidence.
4. Provision a **pull-only** identity in production via a credential store/runner.
5. Move secrets into an approved mechanism and rotate the password if exposed.
6. Provision the config file at the right **daemon host** path or appropriate configs.
7. Identify the real DB/volume, DB-consistent backup, and restore test.
8. Design an expand–contract migration or data recovery plan.
9. Fix UID/GID/write-path permissions under least privilege.
10. Render the Compose model, test on staging with the exact artifact, and only then consider approval.

### 21.3. Sample Decision Record

~~~yaml
release: payment-api-v2
target_engine_verified: false
image_digest_verified: false
registry_pull_ready: false
configuration_reviewed: false
secrets_provisioned_securely: false
volumes_and_data_verified: false
backup_restore_tested: false
migration_rollback_compatible: false
runtime_permissions_reviewed: false
business_smoke_tested: false
decision: HOLD
approver: NOT_ASSIGNED
~~~

This is not a real policy engine. **Self-reported user booleans do not replace verified evidence** from CI/registry/backup/PKI/owners.

## 22. Preflight Failure Table and Investigation Guide

| Symptom | Common Failure Class | Appropriate Action |
|---|---|---|
| `Cannot connect to Docker daemon` | Context, socket, daemon service, SSH/mTLS | Verify Engine/identity/socket instead of arbitrary chmod |
| `permission denied /var/run/docker.sock` | User lacks Engine permissions | IAM/authorization review; do not broadly grant the docker group |
| `unauthorized: authentication required` on pull | Registry credentials/scope | Pull-only token, credential helper, expiry |
| `denied: requested access` | Repository/scope not permitted | Check registry path and IAM |
| `manifest unknown` | Wrong tag/digest/reference or deleted artifact | Cross-check release record |
| `no matching manifest for linux/arm64` | Image does not support platform | Build/publish right platform; do not assume emulation |
| `x509: certificate signed by unknown authority` | Invalid CA/trust chain | Manage valid CA; do not disable TLS |
| `no space left on device` | Disk or inodes full | Capacity plan, inspect Docker df/host disk, do not prune blindly |
| `bind: address already in use` | Host port conflict | Check process/port/ingress, choose port per policy |
| `bind source path does not exist` | Missing bind mount source on daemon host | Provision right path/owner; do not auto-create empty dirs |
| `permission denied` on volume | UID/GID/ACL/SELinux/readonly | Review ownership and write paths |
| Config file only exists on laptop | Remote Engine bind semantics | Provision host path or use suitable configs/secrets |
| `compose config` PASSES but app crashes | Parser does not check runtime logic | Logs, health, resource limits, secrets, DB |
| `OOMKilled` / exit 137 | Memory/limit/native JVM/host pressure | Metrics, heap/native sizing, limits/capacity |
| Container healthy but client fails | Ingress/DNS/bind/port/proxy | Probe along the real client path |
| DB empty after recreate | Different volume name/path/Engine | Stop writes, inspect inventory/restore; do not migrate blindly |
| Migration fails mid-way | Schema incompatibility/lock/transaction | DBA runbook, stop rollout, backup evidence |
| Rollback to old image fails to run | DB/config/secret version no longer fits | Schema/config recovery plan, not just swapping image |
| Pull succeeds but container won't start | Runtime UID, mounts, secrets, command | Inspect/logs of the exact artifact |
| Private registry outage | Network/availability/retention/rate limit | Approved mirror/cache; do not skip verification |

**Never fix the first error by granting root/privileged permissions or deleting volumes.** Record the root cause, change one component at a time, re-test the business path, and preserve the ability to revert.

## 23. Ready-to-Use Deployment Preparation Checklist

### 23.1. Host and Engine

- [ ] Docker context/host identity is exact and has an accountable owner.
- [ ] OS/architecture/Engine/Compose match and are within the support matrix.
- [ ] Disk/inodes/CPU/RAM/PIDs suffice for the new release, old release, and backups.
- [ ] Docker data-root, log rotation, and VM quotas checked.
- [ ] Firewall/VPN/SSH/mTLS/TLS/DNS/clock operational.
- [ ] Published ports/ingress/reverse proxy have no conflicts and no over-exposure.
- [ ] Out-of-band host recovery access exists if Docker daemon or network fails.

### 23.2. Image and Registry

- [ ] Registry/publisher/repository trusted and identity verified.
- [ ] Full image digest and OS/platform recorded in the release record.
- [ ] Image tested/scanned with provenance/signature/SBOM/CVE/license per policy.
- [ ] Registry TLS/DNS/egress pass; pull-only token has proper scope/expiry.
- [ ] **Rollback digest** is pullable via an approved registry/mirror.
- [ ] CI does not rebuild production artifacts outside the promotion flow.

### 23.3. Config/Secrets and Permissions

- [ ] Compose files/project/profiles/`--env-file` match the planned deploy.
- [ ] `docker compose config --quiet` and image/volume/service lists are valid.
- [ ] Every env/config value has a clear source, owner, revision, and precedence rule.
- [ ] Passwords/tokens/private keys are absent from images/Git/logs/CLI arguments.
- [ ] Secrets are provisioned/rotated per environment and the app reads the right file/path.
- [ ] Runtime UID/GID, capabilities, read-only/tmpfs, and mounts tested.
- [ ] No `privileged`, Docker socket, host network/PID, or unnecessary host mounts.
- [ ] Deploy, registry pull, secret provider, and DB admin identities have distinct scopes/audits.

### 23.4. Data and Recovery

- [ ] Volume/bind mount has the right Engine, path, driver, owner, data type, and is not accidentally empty.
- [ ] Data retention, backups, and restore rehearsal have evidence.
- [ ] RPO/RTO achievable given data size and backup method.
- [ ] Migration/schema compatibility and rollback/repair plan approved.
- [ ] Old image digest/config/secrets/ingress versions remain recoverable.
- [ ] Capacity reserved for rollback/blue-green if required by strategy.
- [ ] Stop conditions, rollback approver, and escalation timing defined.

### 23.5. Post-Release Verification

- [ ] Actual running image/container matches the approved release artifact.
- [ ] Health/readiness and real client business requests pass.
- [ ] Database and volumes read/written properly with no data loss or inconsistency.
- [ ] TLS/DNS/network/ingress and auth operate within scope.
- [ ] Logs/metrics/alerts active with no secret leakage.
- [ ] Backups and rollback remain usable after the change.
- [ ] Release record logs digest, target, config revision, data state, and approvers.

**Rule:** A mandatory gate still at `UNKNOWN` is not `PASS`. Transition it to HOLD/REJECT per policy rather than "trying it in production" as a substitute for preflight.

## 24. Comprehensive Exercise and Self-Assessment Questions

**Context:** a Spring Boot app runs on a remote Docker Engine using Compose. The team wants to release v3, change the database schema, and move configs to secrets. The Docker host is Linux/ARM64, while CI only builds an AMD64 image; the registry is private and only CI has a push token. The host has 6 GiB of disk left; the new v3 image is 3 GiB, v2 must be kept for rollback, and a temporary DB backup needs 4 GiB. The Compose file uses a `./config/application.yml` bind mount, secrets sit in `.env`, and the container runs as root to write `/var/log/app`. The database is a named volume on an old host with no restore test; target RPO is 15 minutes and target RTO is 1 hour. The team wants to run `docker compose up -d` immediately because of a deadline.

### 24.1. Evidence-Chain Exercise

| Step | What the Learner Must Resolve | Why It Matters |
|---|---|---|
| 1 | Check target Engine/arch | ARM64 needs a matching artifact |
| 2 | Check manifest index and digest | Do not use a mismatched AMD64 tag |
| 3 | Evaluate disk for v2+v3+backup | Insufficient buffer |
| 4 | Provision registry pull-only token | Do not use CI push token for runtime |
| 5 | Render exact Compose files/env | Catch missing vars and host ports |
| 6 | Provision config on daemon host | Laptop `./config` may not exist remotely |
| 7 | Remove password from exposed `.env` | Rotation and secret manager |
| 8 | Fix UID/GID and writable dirs | Do not use root as a blanket workaround |
| 9 | Inventory named volume/driver | Data does not auto-move between hosts |
| 10 | Choose DB-consistent backup and restore | Live DB tar can corrupt data |
| 11 | Check 15m/1h RPO/RTO | Backup/restore method must meet targets |
| 12 | Design expand–migrate–contract schema | V2 and v3 remain rollback-capable |
| 13 | Propose ingress/TLS/ports | Do not expose arbitrary public ports |
| 14 | Document stop conditions and approvers | Do not release on gut feeling |
| 15 | Create rollback/DR plan | Not just changing an image tag |
| 16 | Prove post-deploy health/data | Up differs from business ready |

### 24.2. Reference Answer Direction

**HOLD** the release until there is an ARM64 image with a verified digest, enough disk space, proper secret/registry IAM, and a data/restore plan. Provision permissions and paths on the **right host** without exposing plaintext Docker APIs or using root/privileged to mask errors. Database backups must be consistent with evidence meeting RPO/RTO; migrations must not break v2 rollback without a data restore plan.

### 24.3. Quick Questions

- **Is an image that runs on a laptop guaranteed to run on an ARM64 host?** No; platform must be checked.
- **Does `docker compose config --quiet` check registry tokens?** No.
- **Does Dockerfile `EXPOSE 8080` publish a port?** No.
- **Is the `latest` tag a reliable artifact identity?** No; it can be mutable.
- **Does a digest replace signature/provenance/CVE review?** No.
- **If you have a private registry, are all images automatically safe?** Not yet.
- **Should a CI push token be handed to the production deployer?** No; use a properly scoped pull-only credential.
- **Does `.env` automatically enter the container?** No; Compose interpolation and runtime env are distinct.
- **Does service-level `env_file` imply secret encryption?** No.
- **Can `docker compose config` expose env values?** Yes; avoid logging sensitive output.
- **Is a local Compose secret automatically like a Swarm encrypted secret?** No.
- **On a remote Docker Engine, does a bind path belong to the laptop or the daemon host?** The daemon host.
- **Do same-named named volumes on two hosts necessarily hold the same data?** Not guaranteed.
- **Does `external: true` create automatic backups?** No.
- **Is running as root in a container the best way to fix permissions?** No.
- **Are rootful Docker socket permissions generally very high?** Yes.
- **Does a cgroup limit increase host RAM?** No.
- **Does tarring a DB volume while writes occur guarantee consistency?** No.
- **Does having a backup file mean RTO is met?** Not yet; a restore test is required.
- **Does rolling back an image automatically undo schema migrations?** No.
- **Does `docker compose restart` apply new env/ports like recreate?** No.
- **Is `docker compose down --volumes` safe for DB volumes?** It should not be used in routine rollbacks.
- **Does host-publishing `127.0.0.1` allow Internet access by default?** No, per loopback-only intent.
- **Does a healthy healthcheck replace end-to-end tests?** No.
- **When a mandatory gate is UNKNOWN, what should you do?** HOLD/REJECT per policy; never default to PASS.
- **What does recovery documentation need besides the old image digest?** Config, secrets, schema/data backups, access/ingress, and owners.
- **When is a deployment considered successful?** When the right artifact runs on the right Engine, app/DB/network serve requirements, and rollback/monitoring are in place.

**Conclusion:** **Preparing the target host, registry, configuration, data, and access permissions is an evidence-backed control chain before creating any container**, not a few lines of `docker compose up`. The host must have adequate resources and the right architecture, the Engine must match its identity, the image must be digest-pinned and pulled from a trusted/IAM-controlled registry, configs/secrets must have clear sources/versions and least privilege, and volumes/DBs must have consistent backups plus migration/restore plans. A release is ready only when mandatory gates pass, deployment blast radius is bounded, and rollback/DR are prepared for **both artifacts and data**.

## Official References

- [Docker Docs — Docker Engine overview](https://docs.docker.com/engine/): daemon architecture and Docker Engine operations.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): selecting and verifying local/remote Engines.
- [Docker Docs — Docker Compose production](https://docs.docker.com/compose/how-tos/production/): deploying Compose for production environments.
- [Docker Docs — Compose config CLI](https://docs.docker.com/reference/cli/docker/compose/config/): parsing/merging/interpolation and checking the final model.
- [Docker Docs — Compose environment interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `.env`, `--env-file`, and precedence.
- [Docker Docs — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): service `env_file` and runtime environment.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): declaring and consuming secrets in Compose.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): persistence, volume lifecycle, and backup/restore.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): daemon host paths and file permissions.
- [Docker Docs — Docker login](https://docs.docker.com/reference/cli/docker/login/): registry auth, credential helpers, and keychains.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM in the build chain.
- [Docker Docs — Security](https://docs.docker.com/engine/security/): daemon administrative privileges and runtime boundaries.
- [Docker Docs — Runtime resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): memory/CPU/cgroups, OOM, and limits.
- [Docker Docs — Networking and published ports](https://docs.docker.com/engine/network/): network topology and ingress.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): SDLC controls and artifact provenance.

Docker Engine, Docker Desktop, Docker Compose, Buildx, registries, and storage drivers evolve across versions and environments. In real practice, **verify against version-specific documentation, use your organization's inventory/credentials/approvals, and rehearse recovery in an isolated environment**; never treat a single successful `config` command or an `Up` container as sole proof that a deployment is safe and recoverable.
