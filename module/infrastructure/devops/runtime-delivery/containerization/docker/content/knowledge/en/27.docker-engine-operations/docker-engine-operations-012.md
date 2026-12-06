# Backing Up Configurations, Application Data, and Testing Recovery Plans

## 1. The Problem: Having the Image Does Not Mean You Can Restore the System

An application running on Docker Engine may be deployed via Docker Compose with three services: API, PostgreSQL, and Redis. One day the host suffers a disk failure. The ops team provisions a new host, pulls the images, and runs `docker compose up -d`. The containers come up, yet the database has zero user data, old connection keys are missing, a fresh empty volume was created, and the reverse proxy configuration is wrong. **Running containers do not mean the system has been restored.**

Docker makes packaging processes and recreating environments easier, yet data and state reside in **many different places**:

- Declarative files: `compose.yaml`, Dockerfiles, override files, proxy configs, scripts, and runtime configuration.
- Sensitive values: database credentials, TLS keys, API tokens, registry credentials, or secret manager references.
- Image artifacts: source commits, lockfiles, image digests, SBOMs, and provenance.
- Data on **named volumes, bind mounts, external storage drivers, databases, and object storage**.
- State outside Docker: DNS, load balancers, certificates, firewalls, host networking, cloud resources.
- Recovery metadata: backup manifests, checksums, retention rules, encryption keys, and runbooks.

If you only run `docker save` on images, you **have no database backup**. If you only copy `/var/lib/docker` while the Engine is running, you **do not have a guaranteed application-consistent backup**. If you store dumps without ever testing a restore, you have not proven those backups meet recovery time objectives.

This lesson belongs to the **Docker Engine Operations** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`: covering Docker Engine, images, containers, networks, volumes, Dockerfiles, BuildKit, Compose, resource governance, supply-chain security, and operational troubleshooting.

After this lesson, you will be able to:

1. Classify **configurations, artifacts, durable data, secrets, and system state** needed for recovery.
2. Define appropriate **RPO/RTO** targets instead of merely scheduling a `tar` cron job.
3. Distinguish **named volumes, bind mounts, container writable layers, database dumps, filesystem snapshots, and provider backups**.
4. Understand consistency for actively written data; know when to use **quiescing**, snapshots, or application-native backup tools.
5. Back up Compose/Engine configs safely without putting credentials into Git, resolved config files, or logs.
6. Create a `tar` backup of a write-stopped stateless volume and restore it into a **new volume** to verify.
7. Run PostgreSQL `pg_dump`/`pg_restore` on test data and explain how it differs from PITR/WAL backups.
8. Protect backups with **encryption, access controls, checksums, retention, and offsite/immutable copies**.
9. Design a **restore drill** from a clean environment, checking data integrity, health/readiness, and business errors.
10. Write an incident runbook for failed backups, missing decryption keys, misattached volumes, or inconsistent restored data.

## 2. Recovery Is a Process, Not a Copy Script

### 2.1 RPO and RTO Answer Two Different Questions

**Recovery Point Objective (RPO)** is the maximum acceptable data loss measured in time. If RPO is 15 minutes, the organization needs backup/replication mechanisms allowing recovery to a point no older than that target during an incident, depending on failure scenarios and real guarantees.

**Recovery Time Objective (RTO)** is the target duration to restore service to required operational levels after an incident. RTO includes detection, decision-making, infrastructure provisioning, decrypting/downloading backups, restoring, verifying, and cutting over traffic—not just archive extraction time.

Illustrative target examples:

| Workload | Target RPO | Target RTO | Strategy to evaluate |
| --- | --- | --- | --- |
| Stateless API | Near 0 for managed code/config | Minutes to hours per SLO | Git/config versioning, registry digests, automated deploy |
| Single lab database | 24 hours | Hours | Daily logical dump, periodic restore tests |
| Critical transactional data | 15 minutes or tighter | 30–60 minutes or as required | Continuous/WAL/PITR backups, HA, restore drills, monitoring |
| Reconstructible cache | Cache loss acceptable | Warm-up duration | Restart/repopulate; backing up cache not necessarily required |
| Uploads/object storage | Per user-data requirements | Per app SLO | Versioning, provider backups/snapshots, object verification |

These numbers are **illustrative choices**, not mandatory standards. If database backups run nightly while RPO requires 15 minutes, **that schedule fails the objective**. If a dump takes hours to decompress/restore, a few-minute RTO is equally unrealistic.

### 2.2 Defining Incident Scope

| Scenario | What can be lost | Recovery approach |
| --- | --- | --- |
| Single container removed | Writable layer, container metadata; volumes may remain | Recreate from image/config; verify mounted data |
| Named volume deleted/corrupted | Data inside the volume | Restore volume/database from valid backup |
| Docker host fails | Local images, containers, networks, volumes, daemon config | New host + configs + registry + data backups |
| Registry or CI unreachable | Cannot pull deployment artifacts | Registry resilience, verified artifact retention/export per policy |
| Logical DB corruption/wrong writes | Data validly modified/deleted technically | PITR/versioning/point-in-time backups, business reconciliation |
| Credentials lost/exposed | Connection failures or unauthorized access | Secret recovery/rotation, key custody, and auditing |
| Region/provider outage | Multiple hosts, object stores, or backups affected together | Offsite/cross-region copies and recovery validation |

**Backups do not replace high availability.** HA reduces downtime when components fail; backups restore data or configuration after loss or corruption. Replication can **propagate accidental deletions or corrupted data**, so never treat a synchronous replica as an independent backup.

### 2.3 Multi-Layer Recovery Model

```mermaid
flowchart TD
    INCIDENT["Host/data outage"] --> PLAN["Pick restore point per RPO and runbook"]
    PLAN --> HOST["New host/Engine/network and permissions"]
    HOST --> CONF["Compose, daemon, proxy, TLS references"]
    CONF --> ART["Pull/rebuild images by approved digest"]
    ART --> DATA["Restore volume/DB/object data"]
    DATA --> SECRETS["Re-inject secrets via secure channel"]
    SECRETS --> START["Start services in dependency order"]
    START --> CHECK["Health, integrity, business smoke tests"]
    CHECK --> CUTOVER["Cut over traffic + monitor"]
```

Actual order can vary by workload; for instance, the DB must recover before the API receives traffic. **What matters is that every layer has its own recovery source and verification step.**

## 3. Mapping Assets Before Choosing a Backup Method

### 3.1 Container Filesystems Span Distinct Areas

A Docker container typically involves:

- **Read-only image layers:** built from Dockerfile/registry, rebuildable/pullable from managed artifacts.
- **Container writable layer:** changes outside mounts; normally lost when the container is removed.
- **Named volumes:** managed by Engine/volume drivers, existing independently of containers.
- **Bind mounts:** pointing to filesystem paths on the host/daemon.
- **tmpfs:** memory-only, never treated as a durable backup source.
- **External storage:** NFS/cloud block/file volumes, database services, object storage, secret managers.

```mermaid
flowchart LR
    IMAGE["Image read-only layers"] --> CONT["Container runtime"]
    WR["Writable layer"] --> CONT
    VOLUME["Named volume"] --> CONT
    BIND["Host path bind mount"] --> CONT
    TEMP["tmpfs"] --> CONT
    EXT["External DB/object store"] --> APP["Application"]
    CONT --> APP
    GIT["Git + deployment manifests"] -.->|"Recreate"| CONT
    BACKUP["Backup sets"] -.->|"Restore separately"| VOLUME
    BACKUP -.-> BIND
    BACKUP -.-> EXT
```

Seeing a file inside a container does not reveal where it lives. A path like `/var/lib/postgresql/data` can be a volume, bind mount, or writable layer depending on config. Always inspect **actual mounts**.

### 3.2 Minimum Inventory Table

| Component | Source location | Needs backup? | Approach |
| --- | --- | --- | --- |
| `compose.yaml`, overrides, Dockerfile | Version-controlled repository | Yes: config history + approved deploy state | Git and configuration snapshots |
| Lockfiles, migration scripts | Repository/artifacts | Yes | Git/tag/commit, artifact integrity |
| Production images | Registry by digest | Maintain recoverability | Registry retention/replication, rebuild from source, export if needed |
| PostgreSQL data | Named volume or DB service | **Yes** | DB-aware dumps/physical backups/PITR |
| User uploads | Bind mount, volume, or object store | **Yes** | File backups/versioning/snapshots where supported |
| Redis cache | Cache or business persistence | Depends on requirements | Rebuild cache or app-aware backups |
| TLS private keys | Secret store/certificate system | **Yes or secure re-issuance** | Encrypted secret backup/re-issuance |
| Docker daemon config | Host/automation | Yes if customized | Versioned infra config + file permissions |
| Container writable layer | Container local | **Should not hold important data** | Move data to volumes then back up |
| Docker networks | Engine/project runtime | Usually recreated | Compose/infra config, address/permission references |
| Logs/audits | Log store, host volumes | Per compliance/forensics | Centralized logs + separate retention |

### 3.3 Never Rely Solely on Volume Names

Compose normally prefixes resources with the project name unless `name:` or `external: true` is used. Thus `db_data` in YAML may exist as `orders-prod_db_data`, yet guessing names is risky across multiple environments or project names.

Within authorized scope, verify:

```bash
docker context show
docker compose config --services
docker compose ps -a
docker volume ls
```

For a verified container ID:

```bash
docker inspect --format '{{json .Mounts}}' <verified-container-id>
```

`<verified-container-id>` is a placeholder; do not type angle brackets literally into the shell. Mount output can expose sensitive host paths. **Never print raw `docker inspect` or full `docker compose config` into public channels**, as container environments and Compose interpolation may contain secrets.

### 3.4 Know Where Data Is Actually Written

A clean mount list alone is not enough. An application might:

- Write uploads to `/app/uploads` without a mounted volume, landing in the writable layer.
- Write migration logs or database WALs to a path outside `PGDATA`.
- Store sessions in Redis with persistence disabled.
- Read secrets in `/run/secrets` from host files outside app data backups.
- Write temporary files in `/tmp` that need no recovery.
- Persist data externally to SaaS or a managed database.

**Inventory critical data by business function, then cross-check mounts.** Never start by backing up every directory inside a container without understanding what it holds.

## 4. Consistency: Backing Up Changing Files Differs from Copying Files

### 4.1 Crash-Consistent vs. Application-Consistent

A **crash-consistent backup** captures state equivalent to a sudden power cut at one instant. An atomic filesystem snapshot supports crash-consistent recovery, though applications may still rely on WAL/journal replay.

An **application-consistent backup** captures data coordinated with the application to satisfy its invariants: committed transactions, flushed journals, synchronized related files, or a logically consistent snapshot from a DB backup tool.

Examples:

- An upload directory where **all writes stopped** can be backed up at the file level.
- A live PostgreSQL instance processing transactions needs **`pg_dump`, a physical backup tool, PITR/WAL, or a DB-coordinated snapshot**.
- A SQLite database in WAL mode spans multiple files; copying a live `.db` file can miss recent transactions. Prefer SQLite's backup API or controlled checkpoint/writer shutdown.
- An app writing both files and a DB simultaneously needs a **cross-source consistency point**.

### 4.2 Why Is `tar` While a Container Writes Insufficient?

Suppose a container continuously updates `orders.json` in a named volume. Running:

```bash
# Illustrative only; DOES NOT guarantee an application-consistent backup.
tar -czf backup.tar.gz /path/to/live-data
```

can read files at **different points in time**: file A before a transaction, file B mid-transaction. If files mutate while `tar` reads, the archive may represent no valid application state at all.

Choose one of the appropriate strategies:

1. **Quiesce:** stop writers and flush data, then back up.
2. **Application backup API:** produce consistent snapshots/dumps while running.
3. **Coordinated filesystem/storage snapshots:** atomic at volume/LUN level, paired with DB/multi-volume consistency plans.
4. **Replication/WAL/PITR:** controlled recovery to a chosen point in time.
5. **Workload-level export:** export records/objects through APIs with defined consistency guarantees.

### 4.3 Stopping a Container Does Not Automatically Prove All Data Flushed

`docker compose stop` sends a stop signal per Engine mechanics, allows a grace period, and force-kills if exceeded. If the app ignores `SIGTERM`, holds in-memory write queues, or flushes asynchronously, data may still be incomplete.

Before file-based backups:

- Stop accepting new requests/jobs and pause consumers if needed.
- Wait for in-flight transactions/queue jobs to finish.
- Flush and close files/DBs via application mechanisms.
- Confirm processes exited cleanly or snapshots completed cleanly.
- Record backup timestamp and verified record/version counts.

Never use `docker kill` routinely to "stop files from changing."

### 4.4 Multi-Volume and Multi-Service Consistency

An app may write metadata to PostgreSQL and upload files to object storage/bind volumes. Backing up metadata at 10:00 and uploads at 10:15 can leave DB rows pointing to missing files or vice versa upon restore.

You need:

- Coordinated transaction cutovers or write freezes across both sources if required.
- Consistency-group snapshots across volumes where supported by storage.
- Backup sets recording **restore point** metadata for each source.
- Reconciliation procedures matching DB records against object keys/file checksums.
- Explicit acceptable drift bounds aligned with RPO and business tolerance.

**A backup set is useful only if related data sources reconcile into a valid state.**

## 5. Backing Up Compose, Dockerfiles, and Deployment Sources

### 5.1 What Should Be Saved?

To rebuild and redeploy the application, version-control:

- `compose.yaml` and environment-specific `compose.*.yaml` overrides.
- Dockerfiles, `.dockerignore`, build scripts, dependency manifests/lockfiles.
- Reverse proxy configs, non-secret app configs, monitoring/alerting rules.
- Image references **by digest**, target platforms, source commits, and release tags.
- References to named/external volumes, networks, and host paths.
- `healthcheck`, resource limits, restart policies, users/capabilities.
- Pipeline/IaC scripts configuring hosts, firewalls, DNS, storage, and schedulers.
- Database schema migrations and release procedures.
- Access mechanisms for registries, certificate authorities, and secret managers.

**Git plus approved tags/commits** work well for declarative files, yet do not capture **live environment drift**: manual overrides, runtime env files, or temporary hotfixes absent from the repo.

### 5.2 Never Print Interpolated Configs Containing Credentials

Running:

```bash
# Not recommended to save this output in unsafe locations.
docker compose config > resolved-compose.yaml
```

can expand environment values from `environment`, `env_file`, or interpolation straight into the file depending on Compose usage, potentially leaking passwords, tokens, or internal topology.

When only syntax validation is needed:

```bash
docker compose config --quiet
```

Use full output only inside authorized environments with proper handling/re-encryption of sensitive data. **Never treat configuration backups as an excuse to write plaintext secrets into unprotected artifacts.**

### 5.3 Storing Secrets Differs from Storing Configs

Secrets may reside in:

- Managed secret managers/KMS/HSM.
- File-backed Compose secrets on the host.
- Docker Engine/Swarm or other storage backends.
- CI/CD environments or runtime identity providers.

Runbooks must document **how to re-provision/rotate secrets**, access controls, and decryption key locations—**never paste raw secret values** into Markdown/READMEs or manifests.

If file-backed secrets must be backed up, **encrypt them and restrict read access**. An encrypted backup without its decryption/recovery key is **unrestorable**. Conversely, backing up keys alongside data without access separation defeats encryption.

### 5.4 Sample Configuration Manifest (No Secrets)

```yaml
service: orders-api
environment: production
source_revision: <verified-git-commit>
compose_files:
  - compose.yaml
  - compose.prod.yaml
compose_project: orders-prod
images:
  api: registry.example.invalid/team/api@sha256:<verified-digest>
  db: postgres:17@sha256:<verified-digest>
platforms:
  - linux/amd64
volumes:
  - logical: db_data
    actual_volume: orders-prod_db_data
backup_policy:
  rpo: "<approved-objective>"
  rto: "<approved-objective>"
secret_sources:
  - "managed-secret-reference-only"
last_restore_drill: "<verified-date>"
```

Digests and system names above are **illustrative placeholders**, not a runnable deployment. Manifests should hold **references and versions**, never keys or passwords. Even registry/host/project names can be sensitive, so control access.

## 6. Backing Up Docker Engine and Host Configurations

### 6.1 Configurations That Vary Across Hosts

On Linux Docker Engine, areas to inventory depending on setup:

- `/etc/docker/daemon.json` if used.
- Systemd units/drop-ins configuring the Docker daemon/service.
- Rootless Docker daemon config and user-level service settings if running rootless.
- CLI-managed Docker contexts and endpoints/certificates per permissions.
- Registry trust certificates, proxies, firewall rules, and network policies.
- Volume plugin configs, storage/NFS mounts, and cloud credentials via secret managers.
- Host OS/kernel, cgroup mode, filesystem drivers, disk layout.
- DNS, load balancers, port publishing, and external networks.
- Backup agents, log rotation, monitoring, security policies, and auto-updates.

Paths vary by OS, packaging, and Docker Desktop. **Never assume every install can be restored by copying one directory.**

### 6.2 `/var/lib/docker` Is Not a Shortcut for Safe Backups

On many rootful Linux Engines, `/var/lib/docker` is the default `data-root`, yet it varies with custom `data-root`, rootless mode, or Docker Desktop VM backends. This directory holds internal state across storage drivers, image metadata, container state, build cache, and volumes.

**Never run `cp -a /var/lib/docker` or `tar` on `data-root` while the daemon/containers are running and call it a consistent, portable, supported backup.** Metadata may be mid-update; filesystem drivers, mountpoints, kernel/OS versions, and plugin states have their own rules.

To protect an entire host, use **host/VM/image backups or provider/storage snapshots** with proper stop/quiesce procedures. Even with system snapshots, maintain **independent application backups** for logical recovery and restore testing.

### 6.3 Inspecting Configuration on the Target Host

Read-only inspection commands in an authorized environment:

```bash
docker context show
docker version
docker info
docker volume ls
docker network ls
```

`docker info` shows `data-root`, storage driver, cgroups, and rootless settings depending on version. Output exposes internal infrastructure details and should never be posted raw publicly.

Never rely solely on current network/volume names: your runbook must know how to **recreate or reattach resources properly**, including filesystem permissions, SELinux labeling, UID/GID, and storage encryption/mount options.

### 6.4 Host Recovery Is More Than Reinstalling the Daemon

A fresh host may have:

- A different CPU architecture (`amd64` vs. `arm64`).
- Different kernel/cgroups/storage driver.
- Incompatible Docker Engine and Compose versions.
- Missing host file paths or different permissions.
- Unconfigured firewalls, proxies, DNS, and registry trust.
- Data disks not yet mounted properly.
- Missing TLS keys, secret manager access, or registry pull credentials.

Restore drills should time the full path **from a clean host to a serving application**, not just installing the Docker package.

## 7. Named Volumes and Bind Mounts: Backups Must Match Workload Semantics

### 7.1 Engine/Driver-Managed Named Volumes

Example:

```yaml
services:
  api:
    image: example/api:dev
    volumes:
      - app_data:/var/lib/app

volumes:
  app_data: {}
```

`app_data` is the **logical volume name** in Compose. The Engine may create a volume prefixed with the project name. With `external: true`, volume lifecycle and ownership sit outside the Compose project.

A named volume survives removing an individual container, **yet is not immune to `down --volumes`, `docker volume rm`, storage corruption, or host loss**.

Never infer from a volume existing that a backup exists.

### 7.2 Bind Mounts Are Paths on the Docker Daemon Host

Example:

```yaml
services:
  api:
    image: example/api:dev
    volumes:
      - type: bind
        source: ./uploads
        target: /srv/uploads
```

Locally, relative source paths resolve per Compose rules; on a remote Docker Engine, paths mount from the **daemon host**. A backup script running on your laptop could back up a **completely different directory** than the host storing real data.

Document:

- Resolved path on the real host.
- Access permissions/owner/ACLs and SELinux labels if any.
- Filesystem type and snapshot capabilities.
- Symlinks, nested mounts, or sparse files.
- Active writers.
- Whether the backup tool preserves metadata and handles changing files safely.

### 7.3 External Docker Volume Drivers

A volume may be backed by NFS, cloud block storage, or a plugin. In those cases:

- Backups may need to run via the **provider's snapshot/API**.
- A Docker helper container reading through a mount may not capture consistent or efficient snapshots.
- The storage backend may require unmount/freeze/quiesce.
- Volume IDs/provider metadata must be captured in the backup manifest.
- Recovery may require recreating the volume in a compatible region/zone.
- Encryption keys and volume attach permissions are mandatory dependencies.

Never delete or format a volume when Docker fails to mount it; it may be production data not yet attached properly.

### 7.4 Never Store Critical State in the Writable Layer

If an app writes to `/app/data` without a volume mount in Dockerfile/Compose, data sits in the container writable layer and is easily lost on recreation.

`docker commit` can capture part of a container's filesystem changes into a new image, yet **excludes mounted volume contents** and is not recommended for backing up databases or live apps. It also harms reproducibility, risks baking in secrets, and creates no consistent restore point.

**Right design:** put durable data on explicit storage backed by appropriate backup mechanisms; keep images as rebuildable/pullable artifacts.

## 8. Database Backups Require Database-Aware Tools

### 8.1 PostgreSQL: Logical Dumps Differ from Physical Backups

A **logical dump** via `pg_dump` exports schema and data of **one database** using PostgreSQL's consistent snapshot mechanism. It works well for many backup/migration scenarios, yet:

- Does not automatically back up cluster-wide roles and global objects.
- Does not enable point-in-time recovery between dumps.
- Restoring very large datasets can be slow.
- Extensions, roles, ownership, and privileges may need pre-provisioning.
- Restore version and client/server compatibility must be tested.
- Concurrent schema/DDL changes still need coordination.

**Physical backups + continuous WAL archiving/PITR** restore an entire cluster to a specific point in time under tighter RPOs. They require dedicated base backup configuration, WAL retention, restore commands, and recovery testing; a nightly `pg_dump` cannot replace PITR if you must recover to minutes before an incident.

### 8.2 Never Raw-Copy `PGDATA` While PostgreSQL Is Writing

Contraindicated example:

```bash
# DO NOT treat as a consistent PostgreSQL backup while DB is running.
docker run --rm -v db_data:/data -v "$PWD:/backup" busybox \
  tar -czf /backup/pgdata.tar.gz -C /data .
```

The archive can capture files at inconsistent times, mismatched WAL/checkpoints, or partially written files. **Never use this pattern to restore a production database.**

For physical backups, use PostgreSQL-supported tools like `pg_basebackup`/dedicated backup tools or snapshots coordinated per DB and storage provider documentation.

### 8.3 Backups Must Cover More Than Tables

For critical databases, inventory:

- Databases/schemas/tables, indices, and sequences.
- Roles, grants, ownership, extensions, and tablespaces if needed.
- WAL/transaction logs and recovery timelines if using PITR.
- DB server config/tuning and connection restrictions.
- Certificate/secret references and encryption keys.
- Replication topology, backup tool config, and retention.
- Business invariants: row counts, reconciliations, foreign-key/referential integrity.
- Compatibility between database versions and app schema migrations.

`pg_dumpall --globals-only` can export roles/globals in some PostgreSQL setups, yet its output **can contain sensitive password hashes**; protect it strictly. Never put it into Git or public logs.

### 8.4 Other Databases Need Their Own Approaches

- **MySQL/MariaDB:** logical dumps or hot backup tools with consistent snapshot/transaction support.
- **MongoDB:** replica-set/cluster backups accounting for oplog consistency, topology, and version.
- **SQLite:** backup API or proper stop/checkpoint procedures—never raw-copying an active WAL-mode file.
- **Redis:** if data matters, configure RDB/AOF persistence, backups, and consistency per version/design.
- **Managed DBs:** provider backups/PITR with verified permissions and retention; never treat checking "automatic backups" as sufficient without a restore test.

**Never use one generic `tar` command for every database just because they all live in Docker volumes.**

## 9. Storing Backups: Copies Must Stay Readable and Secure

### 9.1 The 3-2-1 Rule Is a Starting Point

A widely used baseline:

- **3 total copies of data** (including the live primary copy).
- Across **2 different media types or storage environments** as applicable.
- At least **1 copy offsite / in an independent fault domain**.

Stronger protection adds **immutable/air-gapped copies**, object locks, ransomware defenses, and periodic checks. The 3-2-1 rule **does not guarantee** RPO/RTO by itself; backup frequency, replication lag, and restore speed must still be measured.

### 9.2 Store Backups in the Right Fault Domain

If the Docker host and `/backup` directory sit on the **same physical disk**, a disk failure destroys both live data and backups. If both sit in the same cloud account with broad delete permissions, one compromised credential can wipe all copies.

Choose storage locations by threat model:

- Fast local backups for quick recovery from minor mistakes.
- Offsite/cross-account/cross-region copies to survive host/site loss.
- Immutable retention or separation of delete rights from backup writers.
- Encryption at rest and in transit.
- Job monitoring, checksum verification, and restore drills.

### 9.3 Protect Secrets Inside Backups

Database or volume backups can hold hashed passwords, tokens, PII, private keys, and customer records. Therefore:

- Enforce encryption at rest with controlled key management.
- Use TLS/secure channels when transferring backups.
- Enforce RBAC/least privilege across backup writers, readers, restore operators, and audits.
- Never print secrets to consoles or CI logs.
- Never paste backups into repos, chat, or public tickets.
- Enforce retention and deletion per data policies.
- Manage decryption keys **separately from backup data** with succession plans if an operator is unavailable.

**Checksums prove a file did not corrupt accidentally**, while **encryption and access controls** protect confidentiality. Signatures/authenticated encryption from trusted sources verify authenticity; checksums alone do not stop an attacker from replacing both the archive and its checksum.

### 9.4 Pair Artifacts with a Backup Manifest

A backup set can record metadata:

```yaml
backup_id: "orders-prod-<timestamp>-<unique-id>"
source_engine_context: "<recorded-context>"
compose_project: orders-prod
application_revision: "<git-commit>"
image_digests:
  api: "<verified-registry-digest>"
data_sources:
  - name: postgresql
    mode: "logical-pg-dump"
    restore_point: "<verified-snapshot-time>"
  - name: uploads
    mode: "quiesced-file-backup"
    restore_point: "<verified-snapshot-time>"
checksums:
  - file: "appdb.dump"
    sha256: "<recorded-sha256>"
encryption:
  method: "<approved-method>"
  key_reference: "<secure-key-reference-not-key-material>"
rpo_target: "<approved-RPO>"
rto_target: "<approved-RTO>"
verification: "<result-and-date>"
```

Do not treat this manifest as sufficient if the backup file is corrupted or its decryption key is lost. Every field represents evidence to verify when planning a restore.

## 10. Verification Levels: A File Existing Does Not Mean You Can Restore

### 10.1 Four Verification Levels

| Level | Check | What it does NOT prove yet |
| --- | --- | --- |
| **Job succeeded** | Backup process exits 0, object created | Whether contents are complete and consistent |
| **Artifact integrity** | Checksum/signature, size, archive readability | Whether the app/DB can actually restore |
| **Technical restore** | Restores into isolated volume/DB/host, process starts | Whether business data is logically valid |
| **Business restore** | Queries, data invariants, API/worker smoke tests, reconciliation | Untested failure scenarios or real-scale RPO/RTO |

A mature backup program builds confidence progressively across all four levels, anchored by periodic **restore drills**.

### 10.2 Safe Integrity Checks

For an archive named `lab-data.tar.gz`:

```bash
sha256sum backups/lab-data.tar.gz > backups/lab-data.tar.gz.sha256
sha256sum -c backups/lab-data.tar.gz.sha256
tar -tzf backups/lab-data.tar.gz
```

These commands detect file corruption and verify the archive can be listed. **Never extract an untrusted archive directly onto a critical filesystem**, as tar files can contain symlinks or traversal paths. When restoring, verify origin, signatures/checksums, entry paths, and extract into an isolated volume/environment.

### 10.3 Restoring to a Different Environment Is Stronger Proof

**In-place restores** risk destroying original data. During drills:

- Create a **new volume** with a distinct name.
- Create a **new database** or separate DB instance.
- Use non-production networks/ports.
- Omit production credentials for test apps unless required.
- Check row counts, sample records, and access permissions.
- Record actual restore duration and any failure causes.

## 11. Lab A — Back Up a Stateless Named Volume and Restore to a New Volume

**Objective:** Demonstrate backing up a volume with **no active writers** and restoring **into a separate volume** without overwriting the original. No databases or secrets are used.

**Prerequisites:** Docker Engine running Linux containers with functional Compose CLI plugin; ability to pull `busybox:1.36`; POSIX shell on a **local** Docker Engine host; permission to create volumes/containers and write `./backups`. On Docker Desktop, bind mounts require Desktop/VM file sharing permissions. If the CLI points to a remote Engine, bind mount paths belong to the **daemon host**, not automatically your laptop.

### 11.1 Create an Isolated Lab Project

Structure:

```text
engine-backup-lab-012/
├── compose.yaml
├── .gitignore
└── backups/
```

Before creating, confirm **no project/volume** collides with `engine-backup-lab-012` or `engine-backup-lab-012_data` on the Engine. If a collision exists, pick unique unused names and update all lab commands consistently. Never touch production Docker or delete existing data.

Create `compose.yaml`:

```yaml
name: engine-backup-lab-012

services:
  writer:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - lab_data:/data
    restart: "no"

volumes:
  lab_data:
    name: engine-backup-lab-012_data
```

The fixed volume name is **only to make the lab easy to inspect**. In production/shared Engines, govern volume names by project/owner and prevent collisions.

Create `.gitignore`:

```gitignore
backups/
.env
.env.*
secrets/
*.dump
*.tar.gz
*.sha256
```

Run inside the lab directory:

```bash
mkdir -p backups
docker context show
docker compose version
docker compose config --quiet
docker volume inspect engine-backup-lab-012_data
```

Before the first `up`, `docker volume inspect` is expected to report **not found** on a fresh lab. That non-existence is a **collision check**, not an error to fix by deleting any volume.

### 11.2 Create Dummy Data in the Volume

```bash
docker compose up -d writer
docker compose ps
docker compose exec -T writer sh -c \
  'printf "%s\n" "record-001:fixture" "record-002:fixture" > /data/records.txt'
```

`writer` runs no database; it simply keeps a container alive for `exec` writes. Once the command finishes, data resides in the named volume.

Verify by reading non-sensitive lab data:

```bash
docker compose exec -T writer cat /data/records.txt
```

Expected output:

```text
record-001:fixture
record-002:fixture
```

This output is illustrative; the lesson author did not execute Docker directly.

### 11.3 Stop the Writer Before Backing Up

```bash
docker compose stop writer
docker compose ps -a
```

Crucial step: **no lab process is still writing to the volume**. For real workloads, stopping a container does not guarantee app-consistency if it runs a DB with specialized journaling/flushing; use workload-appropriate tools.

### 11.4 Back Up the Volume via a Read-Only Helper Container

From the **lab directory**, on a POSIX shell and local Engine:

```bash
docker run --rm \
  --mount type=volume,source=engine-backup-lab-012_data,target=/data,readonly \
  --mount "type=bind,source=$PWD/backups,target=/backup" \
  busybox:1.36 \
  sh -ec 'cd /data && tar -czf /backup/lab-data.tar.gz .'
```

Explanation:

- The new helper container mounts the source volume **read-only** at `/data`.
- The host `backups` directory is mounted to receive the archive file.
- `tar` runs while `writer` is stopped.
- `--rm` removes only the helper container when finished; it **does not delete the volume**.
- The archive holds files from the volume root, without manifests/checksums beyond what we generate separately.
- Never add `--privileged` or mount the Docker socket for simple file backups.

If host paths contain commas or Docker bind-mount syntax/versions differ, adjust quoting/mount config; never guess paths when targeting a remote Docker Engine.

### 11.5 Verify Artifact Before Restoring

```bash
test -s backups/lab-data.tar.gz
tar -tzf backups/lab-data.tar.gz
sha256sum backups/lab-data.tar.gz > backups/lab-data.tar.gz.sha256
sha256sum -c backups/lab-data.tar.gz.sha256
```

`test -s` confirms non-zero size. `tar -tzf` verifies listability. `sha256sum -c` checks content against the recorded hash. None of these prove the data is usable until a **test restore** succeeds.

In production, encrypt and ship the artifact offsite, record a manifest, and restrict read access; the lab contains only dummy fixtures.

### 11.6 Create a Fresh Restore Volume

Confirm `engine-backup-lab-012_restored` **does not exist yet**. If it already exists and belongs to someone else, pick another name—never delete or overwrite.

```bash
docker volume inspect engine-backup-lab-012_restored
docker volume create engine-backup-lab-012_restored
```

`inspect` should report not found for a brand-new volume. When restoring, target a **new destination volume** to avoid corrupting the original.

### 11.7 Extract Backup into the New Volume

```bash
docker run --rm \
  --mount type=volume,source=engine-backup-lab-012_restored,target=/restore \
  --mount "type=bind,source=$PWD/backups,target=/backup,readonly" \
  busybox:1.36 \
  sh -ec 'cd /restore && tar -xzf /backup/lab-data.tar.gz'
```

Because the archive was created and verified by **this lab itself**, we extract it directly. For external backups, verify trust, entries, symlinks, and ownership to prevent tar path traversal, and extract only inside isolated environments/volumes.

### 11.8 Compare Data from the Restored Volume

```bash
docker run --rm \
  --mount type=volume,source=engine-backup-lab-012_restored,target=/data,readonly \
  busybox:1.36 \
  sh -ec 'test -s /data/records.txt && cat /data/records.txt'
```

Expect to see the two fixture lines. For stronger verification, compare per-file checksums between source and restored volumes while writers are stopped:

```bash
docker run --rm \
  --mount type=volume,source=engine-backup-lab-012_restored,target=/data,readonly \
  busybox:1.36 \
  sha256sum /data/records.txt
```

You have now proven **the archive extracts into a fresh volume** and sample files are readable. This is a **technical restore drill for file data**, not yet a test of database transactions, real app permissions, or production RTO.

### 11.9 Clean Up Lab Without Deleting Wrong Data

When done experimenting and after confirming names belong solely to you:

```bash
docker compose down
```

Default `down` keeps the source named volume. To delete the lab volumes, explicitly confirm both the **source and restored volume names** before deleting by exact name. **Never use `docker volume prune` or `docker compose down --volumes` on a shared Engine to "tidy up"**, as they can hit retained data.

Keeping both volumes and the backup for further recovery practice is completely fine. Never treat cleanup as mandatory without confirmed ownership.

## 12. Lab B — PostgreSQL Logical Backup and Restore into Another Test Database

**Objective:** Instead of raw-copying `PGDATA`, use **`pg_dump -Fc`** while PostgreSQL is running, then **`pg_restore`** into a **new** database to verify.

**Scope:** Lab PostgreSQL only with dummy data. The restored DB lives **inside the same lab PostgreSQL instance** for ease of testing; this is **not a full disaster recovery drill**, as it does not prove recovery across host/PG cluster failure.

### 12.1 File Layout

```text
engine-pg-backup-lab-012/
├── compose.pg.yaml
├── backups/
├── secrets/
│   └── db_password.txt
└── .gitignore
```

Create a dummy password strictly inside the lab directory:

```bash
mkdir -p backups secrets
printf '%s\n' 'pg-lab-fixture-not-a-real-password-012' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Never use real passwords. Create `.gitignore`:

```gitignore
backups/
secrets/
.env
.env.*
*.dump
```

### 12.2 Compose File for PostgreSQL

Create `compose.pg.yaml`:

```yaml
name: engine-pg-backup-lab-012

services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 3s
      timeout: 2s
      retries: 15
      start_period: 5s
    restart: "no"
    networks:
      - backend

networks:
  backend: {}

volumes:
  pg_data:
    name: engine-pg-backup-lab-012_data

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Do not publish PostgreSQL ports to the host. In this lab, `POSTGRES_USER=appuser` creates a user with superuser privileges on the fresh cluster per official PostgreSQL image behavior; **production must separate backup/restore/admin roles and database permissions under least privilege**.

### 12.3 Start DB and Wait for Healthy

```bash
docker context show
docker compose -f compose.pg.yaml config --quiet
docker compose -f compose.pg.yaml up -d db
docker compose -f compose.pg.yaml ps
```

Wait until DB reports `healthy` before loading data. `pg_isready` tests whether the DB accepts probe connections; **it does not prove app credentials or all schemas are valid**.

### 12.4 Create a Table and Fixture Data

Use `docker compose exec -T` to pipe SQL via standard input from a POSIX shell:

```bash
docker compose -f compose.pg.yaml exec -T db sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; exec psql -v ON_ERROR_STOP=1 -U appuser -d appdb' <<'SQL'
CREATE TABLE IF NOT EXISTS public.records (
    id integer PRIMARY KEY,
    note text NOT NULL
);
INSERT INTO public.records (id, note)
VALUES (1, 'backup-fixture-012')
ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;
SQL
```

- `ON_ERROR_STOP=1` makes `psql` fail with a non-zero exit code on SQL errors.
- Data `backup-fixture-012` is non-sensitive.
- `PGPASSWORD` is read from the secret file inside the container; it lives in the process environment during execution, so avoid dumping `env`/`docker inspect` or enabling shell tracing (`set -x`). In production, use `PGPASSFILE`/secret managers per `libpq` best practices with strict access control.
- To support repeatable runs, `INSERT` uses `ON CONFLICT` to avoid duplicate-key failures on re-runs.

### 12.5 Create Custom-Format Logical Backup on the Host

From the lab directory:

```bash
docker compose -f compose.pg.yaml exec -T db sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; exec pg_dump -U appuser -d appdb -Fc --no-owner --no-acl' \
  > backups/appdb.dump
```

Explanation:

- `pg_dump -Fc` creates a custom-format logical archive.
- `-T` disables pseudo-TTY on `docker compose exec` so it **does not corrupt binary stdout**.
- `> backups/appdb.dump` writes the backup stream to a host CLI file; suitable for local labs.
- `--no-owner --no-acl` keeps the example restore independent of original ownership/grants; in production, explicitly decide how to preserve roles/grants.
- Backups can run live while PostgreSQL serves traffic, using `pg_dump`'s snapshot consistency.
- Dumps are sensitive assets just like the database itself; the lab uses dummy data only. **Never put production backups in Git/chat/logs.**

If shell/CI errors mid-stream, an empty or truncated file may remain on disk. Always check the **command exit code** and verify the archive before recording backup success.

### 12.6 Verify File and Archive Contents Technically

```bash
test -s backups/appdb.dump
sha256sum backups/appdb.dump > backups/appdb.dump.sha256
sha256sum -c backups/appdb.dump.sha256
docker compose -f compose.pg.yaml exec -T db pg_restore --list \
  < backups/appdb.dump
```

`pg_restore --list` reads the table of contents from the custom-format archive without executing a restore. It never replaces a **restore drill**; an archive can list cleanly yet fail restoring specific objects due to permissions, extensions, or version mismatches.

### 12.7 Restore into a New Database

Before running, confirm `appdb_restore` does not exist. Never target a production database name or pass `--clean` to wipe original data in the lab.

Create the test database:

```bash
docker compose -f compose.pg.yaml exec -T db sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; exec createdb -U appuser appdb_restore'
```

Restore:

```bash
docker compose -f compose.pg.yaml exec -T db sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; exec pg_restore -U appuser -d appdb_restore --no-owner --no-acl --exit-on-error' \
  < backups/appdb.dump
```

`--exit-on-error` stops the restore immediately on any SQL error; if it fails, **do not consider the database restored**. In production, pre-configure extensions/roles/privileges, check version compatibility, and tune transaction/parallel-jobs/ownership flags per your restore plan.

### 12.8 Verify Restored Data

```bash
docker compose -f compose.pg.yaml exec -T db sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; exec psql -U appuser -d appdb_restore -At -c "SELECT id, note FROM public.records ORDER BY id;"'
```

Expected output:

```text
1|backup-fixture-012
```

After a restore test, verify row counts, schemas, indices, constraints, and real application queries where applicable. This lab holds one single-row table; **you cannot extrapolate multi-TB production restore RTO from it**.

### 12.9 Why Does This Backup Still Not Meet All Goals?

- `pg_dump` of `appdb` does not automatically include cluster-wide roles/globals across all setups.
- Does not protect data in object stores, other volumes, or secrets.
- Provides no PITR between dumps.
- Testing inside the same instance does not simulate host/zone loss.
- Tiny dataset does not reflect production restore throughput, index rebuilds, or disk needs.
- A backup may predate a schema migration; older/newer app images may be incompatible without a coordinated recovery plan.

### 12.10 Clean Up Lab

```bash
docker compose -f compose.pg.yaml down
```

Default `down` retains the named volume. **Never run `down --volumes` while data still needs verification.** When ready to tear down a dedicated lab project completely, verify the exact Engine, project name, volume ID, backup artifacts, and ownership before deleting.

## 13. Full-System Recovery in Controlled Order

### 13.1 Starting on a Brand-New Host

A solid runbook works **without relying on an operator's memory**:

1. Confirm the incident, blast radius, RPO/RTO, and approved restore point.
2. Freeze writes on any still-running source if needed to avoid split-brain state.
3. Verify backup set, manifest, checksums/signatures, and **decryption keys**.
4. Provision the host/VM/network and patched Docker Engine with matching platform/storage.
5. Re-apply daemon/host config, registry trust, firewalls/proxies/DNS, and mounts.
6. Fetch exact Compose/config versions and known-good image digests.
7. Provision **new or verified-empty** target volumes/external storage.
8. Restore DBs with DB-native tools; restore uploads/volumes per aligned consistency set.
9. Inject runtime secrets via protected channels and verify file/process permissions.
10. Start dependencies in order, then apps/workers; block public traffic until ready.
11. Verify integrity, schema versions, record counts, and authorized sample transactions.
12. Cut over traffic/DNS/load balancers upon incident commander approval.
13. Monitor metrics and log exact timeline, data-loss window, issues, and lessons learned.

**Never start the entire stack and expose public ports before the DB finishes restoring** if the app could auto-initialize bad seed data into an empty database.

### 13.2 Redeploying Images Requires Exact Digest and Platform

If the registry still holds the artifact:

```yaml
services:
  api:
    # Placeholder: supply the approved digest.
    image: registry.example.invalid/team/api@sha256:<approved-manifest-digest>
```

During recovery, the manifest digest must match the target platform and the release compatible with the restored database schema. Never pull an unknown `latest` tag and attach it to an old database restore.

If the registry is lost, rebuild from pinned source/lockfile/base digests or load managed image exports. `docker image save`/`load` transfers images between environments, yet **never replaces backing up volumes, Compose configs, secrets, attestations, or multi-arch variants**. Verify artifacts per policy rather than trusting a tar file blindly.

### 13.3 Recovering Networking and Service Discovery

Compose can recreate project networks from valid configs. However:

- External networks must already exist or be recreated under separate ownership.
- Host firewalls/load balancers/VPNs/DNS do not come from `compose.yaml`.
- Hardcoded IPs easily break when containers/networks are recreated.
- Published host ports may collide with other services.
- TLS certificates/trust stores may need re-issuance.
- A laptop's Docker context may point to the wrong Engine during recovery.

Prefer service DNS names on Docker networks over dynamic IPs, and keep host/network configs in IaC.

### 13.4 Recovering Secrets and UID/GID Ownership

Post-restore, database/upload files may exist on disk yet fail non-root app reads/writes due to different UID/GID ownership or modes on the new host. Also, TLS keys and tokens may have rotated since the backup was taken.

Required checks:

- Verify ownership/modes/ACLs/SELinux labels on volumes and bind mounts.
- Treat the secret manager as the source of truth for active credentials.
- If restoring old secrets, assess expiry/rotation and access controls.
- Never run `chmod -R 777` just to get the app running.
- Check the actual runtime UID/GID of the process, not just the user name in the image.

### 13.5 Restore First, Migrate Schemas Per Release Plan

If the restored DB backup sits on an older schema version while a newer app image expects new columns, execute a **controlled migration step** post-restore with backups/rollbacks/safety checks. Never let multiple app replicas race running DDL at startup.

If restoring to an older point in time while external systems hold newer objects/messages, perform business reconciliation to avoid reprocessing or broken references.

## 14. Automation: Backup Jobs Require Monitoring and Evidence

### 14.1 What Does a Production Backup Job Need?

Whether orchestrated via cron, systemd timers, CI/CD, Kubernetes CronJobs, or managed backup services, define:

- Source/destination identities, access permissions, and Docker context.
- Backup type: logical/full/incremental/snapshot/WAL.
- Frequency aligned with RPO and low-traffic windows.
- Locking/concurrency control to prevent overlapping runs or overwrites.
- Timeouts, bounded retries, and retry failure behavior.
- Verification of exit status, artifact integrity, and remote upload.
- Encryption, access controls, retention, and immutable copies.
- Backup manifests, checksums, and logs free of data/secrets.
- Alerts when jobs fail to run, finish incomplete, or fail restore tests.
- Scheduled restore drills and measured RTOs.

### 14.2 Never Rely Solely on Exit Code 0

Sample pipeline:

```text
01 Preflight: context/owner/storage/DB health
02 Quiesce if filesystem backup requires write-free state
03 Create backup via workload-aware tool
04 Verify file/manifest and checksums
05 Encrypt + upload to protected backup store
06 Verify remote object and retention policy
07 Resume writers if quiesced
08 Log metadata, update last_good_backup
09 Schedule periodic restore drills
```

If local file creation passes yet remote upload fails, never mark "system backup succeeded" while the offsite copy is missing. If a job fails after pausing writers, ensure an automated/incident path **resumes writes or alerts immediately** so the system does not stay frozen indefinitely.

### 14.3 Measure Real RTO Instead of Estimating from GB Size

A 500 GB backup restores faster or slower depending on network throughput, decompression, storage IOPS, DB index rebuilds, decryption, permission setup, and validation—plus host/mount/key provisioning and traffic cutover.

During restore drills, record:

```text
drill_id: <unique-id>
scenario: <host-loss | deleted-volume | logical-corruption>
restore_point_time: <timestamp>
backup_verified: PASS
new_environment_ready: <timestamp>
data_restore_complete: <timestamp>
application_ready: <timestamp>
business_verification: PASS
observed_rpo: <measured-value>
observed_rto: <measured-value>
gaps_found: <list-and-owner>
```

These fields are a template, not real measurements. **Only an actual restore rehearsal yields real numbers to compare against targets.**

### 14.4 Retention and Backup Lifecycle

Policies typically combine daily/weekly/monthly copies, PITR/WAL windows, and long-term legal/business retention. Ensure you:

- Define what happens if backup jobs fail for a week.
- Keep WAL retention unbroken across PITR chains.
- Confirm both recent and older backups remain decryptable with active keys.
- Avoid giving the same identity permission to both create and delete immutable copies.
- Govern delete/tombstone events, auditing, and storage costs.
- Test restoring from multiple historical points, not only the newest snapshot.

## 15. Restore Drills: Test Functionality, Not Just "Service Up"

### 15.1 Minimum Acceptance Test Matrix

| Layer | Question | Evidence |
| --- | --- | --- |
| Host/Engine | Is the Docker daemon up and storage mounted properly? | `docker info`, mounts, disk capacity |
| Config | Are Compose files/profiles/projects/networks right? | Versioned config, `config --quiet` |
| Image | Do containers run digests/versions matching the restore point? | Registry digests + runtime image IDs |
| Data | Did archives/DBs restore completely without corruption? | Checksums, DB queries/integrity checks |
| Secrets | Can apps read current credentials without logging them? | Auth smoke tests, secret manager audit |
| Health | Do dependencies/apps report ready under real conditions? | Health/readiness endpoints |
| Business | Can users read/write sample data preserving invariants? | Integration/smoke tests and reconciliations |
| Operations | Are alerting, logs, and backup schedules running again? | Monitoring dashboards, test alerts |
| RPO/RTO | Did measured data loss and recovery time meet targets? | Incident/drill timeline |

`docker compose ps` showing `Up` proves only that a process is running at some level. A DB can run with an **empty database**, and an app can return `200 /health` while user data is wrong or missing.

### 15.2 Data Tests to Include

- Count records and reconcile against pre-incident baselines.
- Verify uploaded files/objects match DB records.
- Check migrations/schema versions, foreign keys, and unique constraints.
- Execute read/write transactions using **fixture** data in isolation.
- Reconcile queue offsets, idempotency keys, and scheduled jobs.
- Verify timezones, character encodings, and collations across host/DB moves.
- Verify user permissions, ACLs, and TLS connections.
- Test whether stale caches/sessions trigger application errors.

Never use real production customer data in public tests or expose it in logs; restore drills must follow data-governance and controlled-environment policies.

### 15.3 Chaos/Failure Injection Only in Authorized Environments

Planned exercises worth rehearsing:

- Losing the API container while its data volume remains.
- Restoring a DB dump into a fresh DB instance.
- Feeding a truncated archive to confirm validation fails cleanly.
- Simulating a backup missing an external volume to catch incomplete inventories.
- Simulating temporary unavailability of decryption keys to test key-escrow runbooks.
- Restoring onto a host with different UID/GIDs to test filesystem permissions.
- Simulating an unreachable registry to exercise artifact retention plans.
- Testing large datasets to measure real restore throughput.

**Never delete production volumes, host disks, or real backups for chaos drills.** Use dummy data, isolated resources, and approved cleanup workflows.

## 16. Security Risks During Backup and Restore

### 16.1 Backups Often Represent the Largest Sensitive Data Copy

A DB dump holds entire customer datasets; file archives hold secrets, sessions, and uploaded documents. Overly broad backup read permissions create a major **exfiltration path** if placed in public buckets or unprotected CI artifacts.

Controls:

- Encryption with separated key management.
- Read-restricted backup operators; elevated restore rights granted only when needed.
- Backup credentials with short TTLs/rotation; never put tokens in Dockerfile `ARG`/`ENV`.
- Object storage bucket policies, versioning/immutability, and auditing.
- Separate backup storage from logs so dumps never leak into log stores.
- Assess privacy/compliance rules before cross-region replication.

### 16.2 Docker Engine Privileges Are Extremely High

Anyone controlling the Docker Engine can run containers mounting host paths/volumes, inspect environments, or alter host filesystems. Backup/restore automation must never run with Docker socket credentials inside untrusted PR jobs.

Never mount `/var/run/docker.sock` into web apps just to trigger HTTP-based backups. Use trusted backup agents/runners with auditing and role-based access control.

### 16.3 Inspect Archives Before Extracting

A tar archive can contain:

- Path traversals like `../...`.
- Symlinks pointing outside the restore directory.
- Unexpected ownership/permission bits.
- Special files or tampered content from untrusted sources.

When restoring external archives:

1. Verify origin, signatures/checksums, and backup ownership.
2. Inspect the manifest and entry list (`tar -t`).
3. Extract into an **isolated, empty** target environment/volume.
4. Restrict helper container privileges; never use `--privileged`.
5. Inspect modes, UID/GIDs, and extracted paths.
6. Promote data to serving environments only after verification.

### 16.4 Restores Can Reintroduce Old Vulnerabilities

An image or host backup from six months ago may run EOL base images, packages, or Docker Engine versions with known CVEs. **Restoring availability** and **restoring securely** are twin requirements.

Post-restore, verify:

- Image digests and provenance; rebuild/pull compatible patched releases where possible.
- DB/storage provider versions within support policies.
- Whether secrets must rotate after the incident.
- Whether OS/Engine packages and firewall rules remain compliant.
- Whether backed-up data/schemas match patched images.

Never upgrade schemas or major runtime versions recklessly mid-incident before confirming data recoverability.

## 17. Common Incidents and How to Diagnose Them

| Symptom | Possible cause | Controlled remediation |
| --- | --- | --- |
| `docker compose up` succeeds yet database is empty | Restored only images/configs, skipped DB data restore | Check volume/DB target; restore from right backup |
| Tar backup file exists yet fails extraction | Truncated/corrupt archive, wrong tool/encryption | Verify checksum/signature, try alternate copy, run drill |
| `pg_dump` exited 0 yet `pg_restore` fails | Missing roles/extensions/privileges or version mismatch | Restore to fresh DB; inspect `pg_restore --exit-on-error` logs |
| Backed up `PGDATA` while DB ran; restore fails | Inconsistent snapshot | Switch to DB-aware backup/PITR; stop copying live files |
| Missing data despite volume mounted | Backed up wrong volume/project/context | Check mounts, project labels, and source manifest |
| `docker volume inspect` cannot find volume | Project name changed, external volume, or wrong host | Confirm Engine, Compose name, and real volume name |
| Writable-layer data vanished after recreate | No volume mounted at app write path | Redesign persistent storage and back up properly |
| Daemon runs yet app gets permission errors | UID/GID, modes, SELinux labels, or path mismatch | Fix exact permissions/mounts; never blind `chmod 777` |
| Restoring into live production volume loses data | Restored in-place before verifying | Restore to new volume, verify, cut over after approval |
| DB restored cleanly yet app fails | Schema/image version mismatch | Check restore point, schema history, migration plan |
| App returns `200 /health` yet business flows fail | Shallow health probe; missing data/secrets/downstream | Test deep readiness and business invariants |
| Backup lived on the same failed host disk | Missing offsite copy | Build backup store in separate fault domain; verify uploads |
| Cannot restore because decryption key is lost | Untested key custody/recovery plan | Enforce key management, escrow/rotation, and restore drills |
| Backup too old for RPO | Insufficient schedule or silent job failures | Review RPO, increase cadence/PITR, fix alerting |
| Restore takes far too long | Network/disk I/O, data size, DB rebuild, missing host | Measure real RTO, optimize, pre-provision if needed |
| `docker compose config` leaked passwords to logs | Full resolved config expanded interpolation/`env_file` | Use `config --quiet` for validation; rotate leaked secrets |
| Backup job log printed DB connection URL | CLI/script logged secrets via `argv`/`xtrace` | Restrict logs, use secret files/managers, rotate |
| Backup has named volume yet misses uploads | Inventory omitted bind mounts/object stores | Build complete data map and multi-source backup sets |
| Two workers double-process jobs post-restore | Stale queue offsets/locks and consumer states | Drain, reconcile, enforce idempotency, verify jobs |
| `docker image save` restore still lacks user data | Image export excludes volumes | Back up data separately with DB-aware tools |
| `docker commit` lacks database | DB resides on mounted volume | Never treat `commit` as a data backup |
| `docker compose down --volumes` wiped data | Flag deleted named/anonymous volumes | Never use in production; restore from approved backup |
| Restored archive contains weird symlinks/paths | Untrusted or tampered backup | Verify signatures, inspect entries, extract in isolation |
| Overlapping backup jobs overwrote artifacts | Static filename, missing lock/unique ID | Use unique backup IDs, atomic publish, job locks |
| Storage snapshot holds inconsistent data | Missing quiesce / DB coordination | Use consistency groups, WAL/recovery validation |
| Registry down so old image cannot be pulled | Missing retention/replication or build inputs | Keep digest inventory, artifact backups, verified rebuilds |
| Restoring on `arm64` with `amd64`-only image | Missing architecture variant | Match platforms, build/push, and test target arch |
| Backup checksum matches yet data is wrong | Backup captured bad state before hashing | Run restore drills and business checks, not hashes alone |
| Post-restore logs lack incident timeline | Logging lacked independent retention | Centralized logging/auditing per retention policy |
| Month-old backup uses rotated credentials | Stale secret references or expired certs | Inject current secrets; verify auth and rotation |
| Lab cleanup deleted another team's volumes | Colliding project/volume names or broad `prune` | Check owner, context, IDs; avoid wide deletes |

### 17.1 Ordered Investigation Procedure

1. Confirm the active **Docker context/host**.
2. Reconcile **Compose project**, file sets, profiles, and service names.
3. Inspect containers and **actual mounts**.
4. Verify backup set ID, timestamp, checksum, encryption key, and restore point.
5. Check whether the data source **was quiesced/backed up with an appropriate tool**.
6. Restore to a **new target** without overwriting.
7. Verify permissions, image/schema versions, secrets, and networking.
8. Test health/readiness and business logic.
9. Measure actual RPO/RTO; record errors, owners, and remediations.

Never delete volumes or run `docker system prune` just because a restore command failed.

## 18. Sample Operations Team Runbook

### 18.1 Roles and Decision Gates

| Stage | Suggested owner | Output evidence |
| --- | --- | --- |
| Detection | SRE / On-call | Incident ID, impact, start time |
| Data triage | DB / App owner | Source of data loss, viable restore point |
| Backup selection | Backup operator | Manifest, checksum, decryption key access |
| Environment prep | Platform / Infra | Verified host/Engine/volumes/networks |
| Data restore | DB / Storage owner | Restore logs, integrity check results |
| App recovery | Release owner | Right digests, configs, secrets, startup order |
| Business verification | App / QA owner | Smoke tests, data reconciliation |
| Cutover | Incident commander | Approval to open traffic |
| Post-incident | Security / SRE | Actual RPO/RTO, RCA, follow-ups, audit |

### 18.2 Short Drill Checklist Runbook

```text
[ ] 1. Confirm incident and declare restore scope
[ ] 2. Verify Engine/project/data inventory; prevent split-brain writes
[ ] 3. Select verified backup set; confirm point in time
[ ] 4. Verify decryption permissions and offsite artifact access
[ ] 5. Create isolated target environment/volumes/DBs
[ ] 6. Restore DB with DB-native tool; file volumes per consistency plan
[ ] 7. Verify image digests, config versions, and migrations
[ ] 8. Inject current secrets; check UID/GID, paths, TLS, DNS
[ ] 9. Start dependencies first, apps/workers second; hold public traffic
[ ] 10. Health/readiness + data invariants + business smoke tests PASS
[ ] 11. Cutover approved; monitor and record RPO/RTO
[ ] 12. Document root cause, gaps found, and improvement plan
```

### 18.3 When Is a Drill Considered Passing?

It passes when:

- Restored from a **real managed backup**, not freshly seeded dummy data.
- A **new or isolated** host/volume/database ran cleanly from the backup.
- Data, permissions, schemas, images, and runtime behavior all passed checks.
- Measured RPO/RTO met targets and were recorded.
- Backup encryption keys/secret recovery did not rely on a single individual.
- Any gaps have assigned owners and remediation deadlines.
- Zero production disruption or sensitive data leakage occurred during the drill.

**Fails** if you only have a "backup success" log, never ran a restore, or services report `Up` yet users cannot access the required data.

## 19. Pre- and Post-Backup Checklists

### Backup Design

- [ ] Agreed RPO/RTO per workload and failure scenario.
- [ ] Inventoried Compose, Engine/host configs, images, volumes, bind mounts, DBs, object storage, and secrets.
- [ ] Confirmed critical data does not reside solely in container writable layers.
- [ ] Assigned **application-consistent** or approved consistency methods per data source.
- [ ] Designed multi-source consistency and aligned snapshot points.
- [ ] Encrypted backups and separated fault domains from primary storage.
- [ ] Managed decryption/recovery keys separately with backup custodians.
- [ ] Implemented backup manifests, checksums, versioning, retention, and immutable copies where needed.
- [ ] Kept credentials out of images, build args, Git, and CI logs.
- [ ] Ensured Docker Engine/volume plugin/network configs are reproducible on a new host.
- [ ] Recorded image digests/lockfiles/source revisions to restore exact versions.

### During Backup Execution

- [ ] Job targets the exact Docker context/project/volume ID.
- [ ] Writers quiesced or backup tool provides matching consistency.
- [ ] Locking prevents two backup jobs from overwriting the same artifact.
- [ ] Exit code 0 verified alongside non-empty backup file.
- [ ] Archive/checksum/metadata verified.
- [ ] Remote/offsite upload completed with confirmation evidence.
- [ ] Zero secrets or private data printed to logs.
- [ ] Writers resumed safely if paused.
- [ ] Failed jobs trigger alerts rather than silently marking success.
- [ ] Retention and backup catalog updated.

### During Restore

- [ ] Verified incident, goal, restore point, and approver.
- [ ] Verified backup authenticity before decrypting/extracting.
- [ ] Restored to **new** volume/DB/host during drills.
- [ ] Avoided blind `prune`/`down --volumes` when fixing mount errors.
- [ ] Verified DB roles/extensions/schemas/globals.
- [ ] Verified UID/GID, ACLs, SELinux, bind paths, and external networks.
- [ ] Re-injected valid runtime credentials; verified TLS and registry access.
- [ ] Confirmed image platform/digest matches restored schema.
- [ ] Verified healthchecks, smoke tests, and data reconciliation.
- [ ] Measured and recorded actual RPO/RTO.
- [ ] Executed approved traffic cutover and post-cutover monitoring.
- [ ] Completed postmortem and backup/restore improvement backlog.

## 20. Self-Check Questions

1. **Why is `docker image save` not an application data backup?** It exports image artifacts per CLI scope without named volumes, bind mounts, or live database state.
2. **When a container is removed, is its named volume always deleted?** No, lifecycles are normally separate; yet volumes can still be deleted by other commands or lost in host failures.
3. **Should container writable layers store critical user data?** No; easily lost on recreate and hard to back up consistently.
4. **How does RPO differ from RTO?** RPO caps acceptable data loss in time; RTO caps service restoration time.
5. **Can a single daily backup meet a 15-minute RPO?** Usually no without WAL/PITR/replication/more frequent backups.
6. **Does a successfully created tar file prove you can restore?** No; requires integrity checks and a restore drill.
7. **Why is running `tar` directly on a running PostgreSQL volume unreliable?** Files/WALs are read across different instants without guaranteeing a DB-consistent snapshot.
8. **What is the difference between crash-consistent and application-consistent?** One reflects state after a sudden crash; the other coordinates with the app to preserve application invariants.
9. **When is `pg_dump` appropriate?** For PostgreSQL logical backups within tool limits after evaluating version, roles, size, and RPO.
10. **Does `pg_dump` of one database automatically back up cluster-wide roles?** No.
11. **Why does PITR require a different mechanism than daily `pg_dump`?** Recovering to arbitrary timestamps between dumps requires physical base backups and an unbroken WAL chain.
12. **What does `pg_restore --exit-on-error` provide?** Fails explicitly on SQL errors instead of continuing and misleading operators into thinking restore succeeded.
13. **Why restore into a new DB/volume during drills?** Protects original data and provides an environment for comparison.
14. **Is `docker compose down --volumes` dangerous for databases?** Yes; it can delete data volumes within command scope.
15. **How may an external volume need to be backed up?** Via storage provider/plugin APIs with matching consistency, attach mechanics, and credentials.
16. **What must you check on a bind mount before backing up?** Real host path, permissions, symlinks, filesystem, writer status, and daemon source.
17. **Why never copy `/var/lib/docker` while the daemon is running?** Metadata/layers/volume state are mutating and driver-dependent, offering no consistency or portability guarantee.
18. **Do Docker Desktop and rootless Engine always use `/var/lib/docker`?** No; `data-root`/VMs/layouts differ.
19. **Why never store plaintext `docker compose config` in CI?** Interpolated output can expose secrets.
20. **Why store image digests in backup manifests?** To rebuild/deploy the exact version compatible with restored data/schemas.
21. **Is a `latest` image guaranteed compatible with an older backup?** No; runtime, schema, ABI, or migrations may have changed.
22. **Why maintain registry mirrors or artifact retention?** To recover even when the primary registry or build pipeline is unavailable.
23. **Do checksums encrypt data?** No; they verify integrity.
24. **What happens if a backup is encrypted yet the key is lost?** It may be impossible to decrypt/restore; you need a key-recovery plan.
25. **Does replication replace backups?** No; accidental deletions and logical corruption replicate too.
26. **Why maintain offsite/immutable copies?** Reduces exposure to host/site failures, ransomware, or accidental deletion within the same admin domain.
27. **Is a restore drill passing if containers just come up `Up`?** No; verify data, schemas, secrets, API/business logic, and RPO/RTO.
28. **When backing up both DB and uploads, what bug is common?** Unsynchronized restore points causing DB rows and files to mismatch.
29. **Why never use `chmod -R 777` to fix permission errors post-restore?** It grants excessive access; fix exact UID/GID/ACL/mount labels instead.
30. **If an app processes queues, what must be checked upon restore?** Message offsets, idempotency, active consumers, locks, and duplicate processing.
31. **What causes a backup job to exit 0 yet fail offsite readiness?** Remote upload/verification incomplete, or missing artifacts/metadata.
32. **Why record actual restore durations?** Only real measured durations prove whether RTO is achievable.
33. **Should you delete production data to rehearse recovery?** No; use isolated environments and approved resources.
34. **Why are backups a high-value data-exposure surface?** They centralize copies of data, secrets, and customer records.
35. **What must a recovery runbook handle outside Docker?** Hosts, filesystems, networking/DNS, TLS, registries, secrets, provider storage, monitoring, and traffic cutover.
36. **What matters most after a restore?** Proving **the service works properly with consistent data** at the restore point within RPO/RTO—not just seeing running containers.

**Remember:** **Docker images, deployment configurations, and application data are separate layers requiring separate backup and recovery.** Inventory every location where data is written; define RPO/RTO; save Compose/Dockerfile/host configs and image digests; use database-aware backups or coordinated snapshots rather than raw-copying live volumes; encrypt, store offsite copies, and protect keys; and above all **restore into a fresh environment and verify data, schemas, secrets, permissions, networking, health, and business logic**. A backup only proves its worth when **your team has demonstrated it can recover from it within acceptable data-loss and time budgets**.
