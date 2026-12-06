# Recovering Applications from Verified Images, Configurations, and Data Backups

A Docker host suffered a disk failure after running an ordering service for months. The operations team had `compose.yaml` in Git, a `company/api:latest` tag in the registry, and a `data.tar.gz` file from the previous week. They reinstalled Docker Engine, ran `docker compose up -d`, and saw the container `Up`. Yet the API could not read the data, several orders were lost, the image version differed from what ran before the outage, and configuration pointed to a test database. A running container **does not mean the application was properly recovered**.

Reliable recovery must reconstruct the **three core inputs**: **(1) the exact approved image artifact, (2) the exact versioned configuration and environment dependencies, and (3) data backed up at a consistent recovery point and verified restorable**. Afterward, verify business logic, security constraints, data integrity, and traffic routing against clear RPO/RTO targets. An image alone does not hold all data; a Docker volume alone does not describe the full application.

This lesson belongs to the **Deployment and Recovery** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, applying Docker Engine, containers/images, storage, networking, Dockerfile/BuildKit, Compose, resource controls, and supply-chain security to design and rehearse an **evidence-backed restore procedure**.

After this lesson, learners will be able to:

1. List all assets required to reconstruct a containerized application.
2. Distinguish raw byte backups, application-consistent backups, integrity checks, and **restore tests**.
3. Select the exact image ID/digest, config revision, volume/DB recovery point, and secret/certificate versions.
4. Understand RPO/RTO, recovery points, write freezes, crash consistency, and PITR.
5. Stand up a recovery candidate **on a new volume and Compose project** without overwriting the source.
6. Verify checksums, ownership, schemas, record counts, readiness, and business behavior before shifting traffic.
7. Design rollback, access controls, backup retention, and incident runbooks for Docker/Compose/Swarm.

## 1. How Does "Recovery" Differ from "Restarting"?

When a container exits, `docker start` can resume the same container object. When an entire host is lost, no container state, writable layer, or local volume remains to restart. You must **reconstruct** the service from trusted sources.

| Action | When Used | Solves Data Loss? |
| --- | --- | --- |
| `docker restart` | Process needs restart; Engine/container intact | No |
| `docker compose up -d` | Reconciles project from available config and image | Does not restore data automatically |
| Pull/load exact image | Restores app filesystem/dependencies from artifact | Does not restore databases/volumes |
| Restore volume or database | Restores state at recovery point | Requires consistency verification |
| Restore secrets/configs/network | Rebuilds proper operating environment | Does not replace data backups |
| Test then shift traffic | Returns recovered system to service | Must satisfy business and security criteria |

**Pragmatic definition:** recovery is complete when the service runs the **right version, right configuration, acceptable verified data, passes business transactions, and serves traffic as planned**—not merely when Docker reports `running` or `healthy`.

## 2. Three Pillars and Hidden Dependencies

```mermaid
flowchart TD
    INCIDENT["Host loss / data corruption / failed release"] --> PLAN["Select recovery point and isolated environment"]
    PLAN --> IMG["Verified immutable image artifact"]
    PLAN --> CFG["Matching Compose/config/secrets"]
    PLAN --> DATA["Verified consistent data backup"]
    IMG --> RESTORE["Stand up recovery candidate"]
    CFG --> RESTORE
    DATA --> RESTORE
    RESTORE --> CHECK["Image ID + config + data integrity + business checks"]
    CHECK --> DECIDE{"Recovery gates passed?"}
    DECIDE -->|No| HOLD["Keep isolated, investigate/pick new recovery point"]
    DECIDE -->|Yes| ROUTE["Controlled traffic cutover"]
    ROUTE --> MON["Monitor, keep rollback, close incident"]
```

The three pillars also depend on supporting foundations:

- Compatible Docker Engine, runtime, and kernel.
- Reachable registry, backup storage, and trusted signing keys.
- Networking/IPAM, TLS, firewalls, DNS, and load balancers.
- External databases, queues, object storage, cloud IAM, and KMS.
- Volume drivers, UID/GID, filesystem permissions, and encryption keys.
- Schema migrations, message formats, and cross-service API contracts.
- Monitoring, auditing, and operator permissions in the recovery environment.

If you have both image and backup yet **decryption keys or the secret backend are unreachable**, the system still cannot recover.

## 3. RPO and RTO Govern Backup Strategy

Two standard metrics:

- **RPO — Recovery Point Objective:** maximum time window of data loss acceptable to the business.
- **RTO — Recovery Time Objective:** maximum acceptable time to restore functionality after an incident.

Illustrative example:

```text
Incident occurred:       15:00
Last consistent snapshot: 14:30
Service restored:        15:20

Up to ~30 minutes of updates lost without log replay
Recovery duration ~20 minutes in this example
```

These are **observed** numbers, not proof targets were met. If RPO requires 5 minutes, a 30-minute-old backup **fails** even if its tar checksum is intact. If RTO requires 10 minutes, pulling images over a slow link for 40 minutes fails too.

| Expectation | Backup/Recovery Considerations |
| --- | --- |
| Dev/lab accepting data loss | Periodic snapshots, manual steps |
| Low-transaction app, hourly RPO | Scheduled consistent backups + off-site copies |
| Critical database, minute-level RPO | Base backups + transaction/WAL logs/PITR or replication |
| Service requiring short RTO | Standby, warm infra, pre-pulled artifacts, automation |
| Service unable to pause writes long | DB-integrated online-consistent snapshots, app coordination |
| Recovery after ransomware | Immutable/offline backups, clean recovery host, key isolation |

**RPO/RTO must be measured through drills**, not just stated in operational docs.

## 4. Inventory: Where Does Data Live in Docker?

```text
Docker image layers      → Code, runtime, static assets
Container writable layer → Ephemeral state of a single container
Named volume             → Persistent data outside writable layer
Bind mount               → Real path on the Docker host
Tmpfs                    → RAM-backed data, lost on container stop/recreate
External DB/queue        → State living outside Docker Engine
Registry/object storage  → Image artifacts, backups, and secrets per external system
```

| Category | Assets to Protect | Common Mistake |
| --- | --- | --- |
| Image artifact | Digest/manifest, architecture, layers, provenance | Recording only `:latest` tag |
| Dockerfile/source | Build instructions and commit | Assuming newest source rebuilds the exact old image |
| Compose file | Services, networks, volumes, ports, healthchecks | Backing up base file only, missing overrides/profiles |
| Config | Feature flags, endpoints, schema contracts | Restoring a new image with old config |
| Secrets/keys | DB credentials, TLS certs, KMS keys | Backing up config while losing decryption keys |
| Named volume | Uploaded files, DB files, queues, search indexes | Running `docker compose down -v` during restore |
| Bind mount | Host directory outside Docker-managed data | Backing up only `/var/lib/docker` |
| External database | Tables, WAL, schemas, roles | Backing up an empty Docker named volume instead of the DB |
| Network state | Port allocations, DNS, firewalls, ingress routes | Shifting traffic immediately upon seeing `healthy` |

**Container writable layers must never be the sole home for important data.** If a pre-incident workload wrote there, recovery may require container/image forensic export; never treat `docker image save` as a backup of container writable state.

## 5. Recovery Manifest: An Inventory Specifying All Inputs

Maintain a **recovery manifest** documenting every asset needed for a recovery point. Formal example:

```yaml
application: orders-api
environment: production
recovery_point_utc: "2026-11-30T07:30:00Z"
source_commit: "REPLACE_WITH_VERIFIED_GIT_SHA"
image:
  ref: "registry.example.com/team/orders@sha256:REPLACE_WITH_DIGEST"
  platform: "linux/amd64"
  expected_image_id: "sha256:REPLACE_WITH_IMAGE_ID"
configuration:
  compose_revision: "REPLACE_WITH_VERIFIED_GIT_SHA"
  profile: "production"
  config_bundle_sha256: "REPLACE_WITH_CONFIG_HASH"
data:
  kind: "application-consistent-database-backup"
  backup_id: "REPLACE_WITH_BACKUP_ID"
  checksum_sha256: "REPLACE_WITH_BACKUP_HASH"
  wal_end_lsn: "REPLACE_WITH_ACTUAL_DB_LSN_IF_USED"
security:
  secret_references: "recorded in protected secret manager, not here"
  backup_encryption_key_ref: "restricted-kms-key-reference"
validation:
  restore_drill: "record date, result and approver"
```

All `REPLACE_WITH_*` values **are placeholders**, not a valid manifest. Never put passwords, private keys, or access tokens in public manifests.

Store manifests **separately under appropriate access controls**, ideally with tamper protection/signatures so they cannot be altered alongside the backup files.

## 6. Images: Why Tags Are Insufficient to Recover the Exact Release

Image tags like:

```text
orders-api:latest
orders-api:prod
orders-api:1.8
```

can be overwritten to point to another image. `docker pull orders-api:prod` post-incident **does not prove** those were the bytes running pre-incident.

Instead, identify artifacts by their approved **registry digest**:

```text
registry.example.com/team/orders@sha256:<VERIFIED_DIGEST>
```

A local Engine image ID takes `sha256:...` form and identifies the image configuration; **registry manifest digest and local image ID are not always equal**, especially for multi-platform manifests. Record the right identifier for each purpose.

Observational commands:

```bash
docker image inspect IMAGE_REF --format '{{.Id}}'
docker image inspect IMAGE_REF --format '{{json .RepoDigests}}'
docker image inspect IMAGE_REF --format '{{.Os}}/{{.Architecture}}'
```

### Controlling Platforms

A multi-platform image reference points to a manifest list/index, from which the node pulls the manifest matching its CPU/OS. If the recovery host uses a different architecture, verify the exact platform and binary compatibility. Having an image for the wrong architecture **is not successful recovery**.

## 7. Two Strategies for Preserving Image Artifacts

### A. Managed Registry

- Push release images by commit ref and record immutable digests.
- Enforce retention policies keeping images needed for rollback/DR.
- Secure registry permissions and TLS certificates.
- Enforce scans, SBOMs, signatures, and provenance per policy.
- Plan for registry outages, auth/KMS dependencies, and reachability from the recovery site.

### B. Image Archives When the Registry Is Unreachable

Within authorized scope:

```bash
docker image save -o image-backup.tar VERIFIED_IMAGE_REF
```

When restoring:

```bash
docker image load -i image-backup.tar
```

`docker image save/load` preserves image layers, tags, and platform content per Engine and supported flags. The archive **excludes** named volumes, databases, Docker networks, container writable layers, and runtime secrets—never treat it as a full-host backup.

After `load`, re-verify the **image ID, manifest, and platform** against the recorded manifest; an archive checksum is only one integrity layer.

**Note:** an archive signed/hashed and encrypted per policy is safer than a loose tar file, provided you protect the checksum manifest and signing trust roots separately.

## 8. Does Rebuilding from Dockerfile Replace Image Backups?

Not necessarily.

A Dockerfile can contain:

```dockerfile
FROM python:3.12-alpine
RUN pip install some-package
COPY . /app
```

If base tags or package repositories change, building today can yield a different artifact than yesterday. Even with an identical source commit, toolchains, build args, network dependencies, and timestamps alter outputs.

For reliable image reconstruction:

1. Pin base digests and dependency versions/hashes.
2. Record Dockerfile frontend, BuildKit/buildx versions, and target platforms.
3. Record **non-sensitive** build args and clean source context.
4. Generate provenance/attestations/SBOMs and verify signatures.
5. Publish centrally and retain **the exact tested artifact**.
6. Maintain an air-gapped restore strategy if the registry goes offline.

**In an emergency incident, using a pre-verified image artifact introduces far fewer variables than rebuilding fresh from the Internet.**

## 9. Configuration: Part of Recoverable State

Even with the exact image, wrong configuration can connect the app to the wrong database or expose traffic on unintended ports.

Preserve accurately:

- `compose.yaml` and all override files used at deploy time.
- Exact `-f` list, project name, profiles, and `--project-directory`.
- **Non-sensitive** env interpolation values, feature flags, and service endpoints.
- Ports, networks, volumes, and path mappings.
- Resource limits, restart policies, healthchecks, and stop grace periods.
- Read-only mounted configuration files.
- External dependencies and secret **references** (never raw secret values in plain docs).
- Certificate/trust-store versions and connection settings.
- Logging policies, locale/timezone, and startup ordering where critical.

A Git checkout of Compose **is not always enough**: operators may pass `-f compose.prod.yaml`, `--env-file`, CLI overrides, or out-of-band configs.

### How to Inspect

```bash
docker compose -f compose.yaml -f compose.prod.yaml config
```

This prints the model interpolated against the caller's environment. Because it can expose secrets/env values, **never post raw output into public tickets**. During recovery, use a secured bundle matched against the manifest rather than an arbitrary shell environment.

## 10. Secrets and Keys Require Dedicated Recovery Plans

Secrets may live in:

- Docker Swarm secrets or an external secret manager.
- CI/CD variable stores.
- Cloud IAM/KMS/Vault.
- TLS certificate/key pairs.
- Database credential/rotation stores.
- Encryption keys used to decrypt backups.
- Object storage access policies.

An **encrypted** backup is only recoverable if you still possess the **key material or KMS access at recovery time**.

Principles:

1. Never store secrets in Git `compose.yaml`, image `ENV`, Dockerfile `ARG`, or public backup manifests.
2. Record **secret IDs/versions/paths** in access-controlled documentation.
3. Maintain break-glass procedures, multi-person approvals, and audits.
4. Identify which secrets must **rotate post-incident**, especially after suspected host compromise.
5. Never restore revoked or invalid credentials.
6. Verify TLS certificate hostnames/SANs and trust chains at the recovery site.
7. Before cutover, confirm the candidate accesses dependencies under **least privilege**.

**Never work around missing secrets by disabling TLS verification or running privileged containers.**

## 11. Volume Data: Consistency Matters More Than Having a Tar File

A command such as:

```bash
docker run --rm \
  -v my-volume:/data:ro \
  -v "$PWD/backups:/backups" \
  busybox:1.36 \
  tar -czf /backups/data.tar.gz -C /data .
```

copies files, yet **does not guarantee a consistent backup** if an app or database is actively writing.

Consider a database updating mid-copy:

```text
T1: Copy data file A
T2: Database commits transaction and writes WAL
T3: Copy WAL file in newer state
```

The copied files may represent **no single valid transactional point in time**. A matching checksum proves only that the archive didn't change after checksum creation—not that the database files inside can recover.

### Consistency Levels

| Level | Meaning | When Used |
| --- | --- | --- |
| File copy while app writes | Collection of files, potentially skewed in time | Only if app/docs explicitly support it |
| Crash-consistent snapshot | Equivalent to filesystem state after sudden power loss | DB supports crash recovery paired with WAL |
| Application-consistent snapshot | App flushes/quiesces at transaction boundaries | Critical stateful data |
| DB-native logical backup | Engine-consistent dump per snapshot semantics | Selective schema/table/record recovery |
| Physical backup + WAL/binlog | Base backup plus transaction logs to replay to a point | Low RPO / PITR where DB supports it |

**Never treat a generic `tar` command as safe for hot backups of arbitrary databases.**

## 12. Quiesce and Snapshot: Intentional Write Pauses

For small data apps that tolerate a brief pause:

```text
Block or drain write requests
  ↓
Wait for in-flight transactions/jobs to finish
  ↓
Stop writer cleanly
  ↓
Create snapshot/file archive
  ↓
Record checksum + recovery point
  ↓
Restart writer and verify
```

Once the app process stops, data files stop changing from that app; still verify **no other writer** accesses the volume or external storage.

For large databases unable to tolerate downtime, instead of stopping the app entirely, use:

- Database-native backup/dump tools.
- Filesystem/block snapshots integrated with DB quiesce hooks.
- Standby backup replicas with log shipping.
- WAL/binlog archiving.
- PITR targeting a specific timestamp or transaction ID.

Exact choice depends on PostgreSQL, MySQL, MongoDB, Redis, and topology. Never assume an arbitrary snapshot is transactionally consistent.

## 13. RPO Must Tie to Timestamps, LSNs, and Log Coverage

Suppose a system has:

```text
Full backup: 2026-11-29 00:00 UTC
WAL archive: continuous through 2026-11-30 12:56 UTC
Incident:    2026-11-30 13:00 UTC
```

With PITR supported and an unbroken log chain through 12:56, recovery can get much closer than the previous night's full backup. Yet if a single WAL segment is missing, you may be **unable to recover to the expected point**.

Record:

- Snapshot ID and corresponding transaction/LSN.
- Recovery target time/LSN.
- Log chain completeness and database timeline/history.
- Replication lag and checkpoint markers.
- Timezone/clock synchronization.
- Consistency boundaries across multiple stores (DB, object storage, queues).

An app spanning a database and object storage may have **an order committed in the DB whose attachment wasn't copied yet**. Differing RPOs across stores cause skew; design reconcilable recovery points.

## 14. Backup Integrity vs. Authenticity vs. Restorability

Three distinct properties:

1. **Integrity:** bytes haven't changed unexpectedly (e.g., SHA-256 matches a trusted manifest).
2. **Authenticity:** artifact originated from the right source without unauthorized tampering (via signatures, ACLs, provenance, trusted storage).
3. **Restorability:** archive unpacks, imports, boots, passes data checks, and supports business transactions in a recovery environment.

```text
valid checksum
       ≠
archive contains right data
       ≠
database opens cleanly
       ≠
application serves business requests
```

An attacker can alter **both the backup file and its checksum file** if both sit in the same unprotected location. Store signed manifests/checksums in immutable storage under independent access controls.

### Recommended Verification Chain

```text
Checksum/signature
     ↓
Archive parse/manifest inspection
     ↓
Restore into isolated environment
     ↓
DB-native integrity/consistency tests
     ↓
App readiness + sample data + synthetic transaction
     ↓
RPO/RTO measurement + audit evidence
```

## 15. Inspecting Archives Without Risking the Host

For a trusted-process archive:

```bash
sha256sum data.tar.gz
tar -tzf data.tar.gz
```

`tar -tzf` lists contents without extracting. Check for:

- Unexpected paths such as parent-directory traversal (`..`).
- Symlinks/hardlinks pointing outside the target directory.
- Missing files, stripped permissions, or unexpected file counts.
- Sensitive data that does not belong in the backup.
- Archive mismatch against recovery point / backup ID.
- Abnormal uncompressed size risking disk exhaustion.

**Never extract an untrusted archive into `/`, `/var/lib/docker`, an admin's home directory, or a production volume.** Target a fresh volume/path, inspect permissions, and use tools mitigating path traversal.

`gzip -t` or `tar -tzf` checks only archive framing/CRCs, **never DB consistency or cryptographic signatures**.

## 16. Secure Backup Architecture: 3-2-1 and Least Privilege

The 3-2-1 rule serves as a baseline design goal:

- 3 copies of data (including the live copy).
- 2 distinct storage media or failure domains.
- 1 off-site copy isolated from the incident environment.

Against ransomware, add **immutable/offline copies**, separated delete permissions, layered defenses, and an independent recovery account.

### Avoid "Self-Destructing" Backups

If a production host keeps both the database volume and `backups/` on the same disk, losing that disk destroys **both source and copy**. This lab uses a local folder solely to teach the procedure; production requires real replication, off-site storage, and retention.

### Access Controls

- Backup jobs read required data, **without automatic permission to delete all backups**.
- Restore jobs write only to the **recovery target**, never overwriting production by default.
- Secret/key retrievals are audited and time-bounded.
- Store hashes/signatures where attackers cannot alter them alongside archives.
- Encrypt sensitive backups at rest and in transit.
- Align retention with legal, privacy, and business policies, including secure disposal at expiry.

## 17. In-Place vs. Isolated Recovery

| Approach | Advantage | Risk |
| --- | --- | --- |
| Overwrite old volume | Uses fewer resources | Destroys incident forensics and rollback path |
| New volume on same Engine | Easy data comparison; preserves source | Host remains a single shared failure domain |
| New environment on separate VM/host | Proves real disaster recovery | Requires independent networking, secrets, images, storage |
| Warm standby / failover site | Short RTO | Complex and higher ongoing cost |
| Restore replica / PITR | Potentially low RPO | Requires DB-native procedures and log chains |

**Prefer recovering into a new target** to:

1. Preserve forensic evidence of the broken environment.
2. Avoid overwriting potentially salvageable data.
3. Compare record counts and hashes side by side.
4. Test the candidate without taking live traffic.
5. Cut over under control with a rollback option.
6. Bound the blast radius of a bad archive or config.

If only one host exists and two copies cannot coexist, schedule a maintenance window and external backups before touching production.

## 18. Docker Volume Names and Compose Project Names

A Compose project creates named volumes like `project_data`. If the project name changes at a recovery site, `docker compose up` can silently create **a brand-new empty volume**, making the app boot as if data vanished.

Example:

```yaml
volumes:
  records:
    name: restorelab-recovered
```

Explicit volume name `restorelab-recovered` stays decoupled from project-derived naming.

### Inspect Before Running `up`

```bash
docker volume ls
docker volume inspect EXPECTED_VOLUME
docker compose config
```

**Never treat the mere existence of a volume name as proof the right data is inside.** Verify file lists, content hashes, record counts, ownership, and DB-native validation.

### Prohibited Arbitrary Volume Deletions

```bash
docker compose down -v
docker volume prune
docker system prune --volumes
```

are never routine restore steps and can wipe data worth saving. When cleaning up labs, delete only the exact verified lab names no longer running workloads.

## 19. UID/GID, SELinux, ACLs, and Readability of Restored Data

Backup archives preserve numeric UIDs/GIDs from the old host, while a newer image may run under another UID.

Example:

```text
Files in backup:  UID 10001, GID 10001
App container:    USER 10001:10001
Recovery mount:   volume root owned by UID 0
```

The app might read existing files yet fail to create new ones if directory ownership blocks writes.

Verify:

- Numeric UID/GID of both process and restored files.
- Directory traversal permissions.
- POSIX ACLs, SELinux/AppArmor labels, and xattrs.
- Rootless Docker / user namespace UID mappings.
- Shared volume driver / NFS ownership semantics.
- Read-only mounts during the verification phase.
- Encryption/filesystem feature support and symlink behavior.

**Never fix errors with `chmod -R 777`, `--privileged`, or blind `chown -R` on a production volume.** When restoring into a new volume, apply minimal ownership fixes for the intended owner only after verifying the archive and impact.

## 20. Host, Network, and Resource Compatibility

Restoring the exact same image onto a different Engine can still fail:

| Factor | What to Compare |
| --- | --- |
| OS/CPU platform | `linux/amd64`, `linux/arm64`, system libraries |
| Docker Engine/runtime | API and containerd/kernel compatibility |
| Cgroup version/driver | Memory/CPU/PID limits |
| Storage driver/filesystem | OverlayFS, inodes/space, volumes |
| Docker Desktop vs. Linux Engine | VM/host mount paths, data lifecycles |
| Rootless vs. rootful | Permissions, ports, cgroup delegation |
| Networking | Docker subnets, DNS, firewalls, TLS, ingress |
| External services | DB, queues, object storage, certificate trust |
| Compose plugin | Version/merge behavior, healthchecks |

An app starting cleanly does not prove it handles production load. Test egress, ingress, resource headroom, and real integrations on the recovery candidate.

## 21. General Recovery Runbook: Prepare and Isolate

Before acting, confirm:

1. **Incident scope:** total host loss, data corruption, lost image, or misconfiguration?
2. **Target:** isolated restore onto a new VM/project/volume, or maintenance window?
3. **Recovery point:** approved RPO, timestamp/LSN, cross-store alignment.
4. **Artifacts:** image digest/archive, config bundle, data backup, checksums/signatures.
5. **Security:** trusted backup source, decryption keys, secret rotations, operator permissions.
6. **Dependencies:** DNS/TLS, storage drivers, network policies, DB/queues.
7. **Capacity:** disk/RAM/CPU enough to decompress, replay logs, and run old/new side by side.
8. **Rollback:** preserve old state, old routing target, and backup chain.
9. **Approval:** who authorizes max data loss, route shifts, and resuming DB writes?
10. **Evidence:** timestamps, commands executed, hashes, and test results.

```mermaid
flowchart TD
    B["Incident + RPO/RTO"] --> I["Isolate and preserve evidence"]
    I --> A["Select consistent image/config/backup"]
    A --> V{"Verify signature/hash/compatibility?"}
    V -->|No| STOP["Do not restore; investigate source"]
    V -->|Yes| N["Create new recovery target"]
    N --> R["Restore data + image + config"]
    R --> T["Health + data + transaction checks"]
    T --> G{"Gates passed?"}
    G -->|No| STOP2["Keep traffic on old system / offline"]
    G -->|Yes| C["Controlled cutover"]
    C --> M["Monitor SLO + rollback window"]
```

## 22. Lab: Recovering from Image, Config, and Backup on a Dedicated Engine

We build a small API using **Python's standard library** and Docker Compose, persisting records in a **named volume**. Then we:

1. Build a versioned image and export an image archive.
2. Create a separate config file mounted read-only.
3. Write sample records and verify data.
4. **Stop the writer** before backing up the volume.
5. Create `data.tar.gz`, back up config, and generate checksum manifests.
6. **Preserve the original volume untouched**; restore into a **new** volume.
7. Start a recovery Compose project on a **different port in read-only mode**.
8. Compare checksums and confirm the API returns the exact records.
9. Evaluate cutover policy and clean up only lab resources.

### Safety Conditions

- Run only on a dedicated Linux Docker Engine/test VM you fully control, holding no other production/CI workloads.
- Docker CLI, Compose plugin, POSIX shell, `curl`, `sha256sum`, and `diff` available.
- Able to pull `python:3.12-alpine` and helper `busybox:1.36`.
- Host ports `18150` and `18151` free.
- Names `restorelab-primary`, `restorelab-recovered`, `restorelab-main`, `restorelab-verify`, and `restorelab/app:release-001` unused by others.
- `$PWD` points to the **authorized Docker host** (bind mounts resolve on the daemon host, not a remote client).
- Sufficient disk space for image archives and data snapshots.
- No real credentials, customer data, or production secrets.
- Every state-modifying command targets **this isolated lab only**. Never run `volume rm`, `system prune`, or `compose down -v` on hosts with critical data.

**Without a dedicated VM, stop after the reading/design portion.** A new named volume alone does not isolate you across a shared Docker Engine serving others.

## 23. Lab Directory Layout

Create a new directory:

```text
restorelab/
├── Dockerfile
├── app.py
├── compose.yaml
├── .dockerignore
├── config/
│   └── settings.json
└── backups/
    └── (artifacts generated during the lab)
```

In the lab directory on a POSIX shell:

```bash
mkdir -p config backups
```

Exclude `backups` from the Docker build context. `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
backups/
__pycache__/
*.pyc
```

`backups/` in this lab demonstrates local storage on the same host. **Production must never store its sole backup in the same failure domain as source data.**

## 24. Separately Versioned Configuration: `config/settings.json`

Contents:

```json
{
  "schema_version": 1,
  "id_prefix": "order-",
  "max_records": 1000
}
```

The app rejects data violating `schema_version`, `id_prefix`, or `max_records`. Keep secrets out of this JSON; it represents non-sensitive config archived alongside the release.

On POSIX labs running as UID `10001`, ensure the **non-sensitive** JSON file is readable:

```bash
chmod 755 config
chmod 644 config/settings.json
```

For real secrets, never grant world-read permissions; use least-privilege UID mounts or a supported secret provider. These `chmod` commands apply strictly to **credential-free lab files**.

## 25. Python App: `app.py` Separating Readiness from Data

`app.py` provides:

- `GET /live`: HTTP process is running.
- `GET /ready`: config is valid and all records parse cleanly.
- `GET /version`: release ID.
- `GET /records`: restored records and count.
- `POST /records`: creates a record when **not in read-only recovery mode**.
- Zero external packages, no real DB—lab-only.

```python
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA = Path("/data/records.jsonl")
CONFIG_PATH = Path("/etc/restorelab/settings.json")
RELEASE = os.environ.get("APP_RELEASE", "release-001")
READ_ONLY = os.environ.get("APP_READ_ONLY", "0") == "1"
LOCK = threading.RLock()

CONFIG = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
if CONFIG.get("schema_version") != 1:
    raise ValueError("unsupported config schema")
if not isinstance(CONFIG.get("id_prefix"), str):
    raise ValueError("invalid id_prefix")
if not isinstance(CONFIG.get("max_records"), int):
    raise ValueError("invalid max_records")

# Create empty file only if missing and running in writable primary mode.
if not DATA.is_file() and not READ_ONLY:
    DATA.write_text("", encoding="utf-8")


def load_records():
    if not DATA.is_file():
        raise FileNotFoundError("records file missing")
    result = []
    seen = set()
    for line in DATA.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if not isinstance(item, dict):
            raise ValueError("invalid row")
        identifier = item.get("id")
        amount = item.get("amount")
        if not isinstance(identifier, str):
            raise ValueError("invalid id")
        if not identifier.startswith(CONFIG["id_prefix"]):
            raise ValueError("unexpected id prefix")
        if identifier in seen:
            raise ValueError("duplicate id")
        if type(amount) is not int or amount < 0:
            raise ValueError("invalid amount")
        seen.add(identifier)
        result.append(item)
    if len(result) > CONFIG["max_records"]:
        raise ValueError("record count exceeds config")
    return result


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        data = (
            json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n"
        ).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/live":
            return self.reply(200, {"live": True})
        if path == "/version":
            return self.reply(200, {"release": RELEASE})
        if path in ("/ready", "/records"):
            try:
                with LOCK:
                    records = load_records()
            except (OSError, ValueError, TypeError, KeyError):
                return self.reply(503, {"ready": False})
            if path == "/ready":
                return self.reply(200, {"ready": True})
            return self.reply(
                200,
                {"release": RELEASE, "count": len(records), "records": records},
            )
        return self.reply(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/records":
            return self.reply(404, {"error": "not found"})
        if READ_ONLY:
            return self.reply(403, {"error": "recovery is read-only"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > 1024:
                return self.reply(413, {"error": "body out of range"})
            item = json.loads(self.rfile.read(size))
            identifier = item["id"]
            amount = item["amount"]
            if not isinstance(identifier, str):
                raise ValueError("invalid id")
            if not identifier.startswith(CONFIG["id_prefix"]):
                raise ValueError("invalid prefix")
            if type(amount) is not int or amount < 0:
                raise ValueError("invalid amount")
            with LOCK:
                records = load_records()
                if any(x["id"] == identifier for x in records):
                    return self.reply(409, {"error": "duplicate id"})
                if len(records) >= CONFIG["max_records"]:
                    return self.reply(409, {"error": "limit reached"})
                with DATA.open("a", encoding="utf-8") as stream:
                    stream.write(
                        json.dumps(item, sort_keys=True, ensure_ascii=False)
                        + "\n"
                    )
                    stream.flush()
                    os.fsync(stream.fileno())
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
            return self.reply(400, {"error": "invalid request"})
        return self.reply(201, {"created": identifier})


if __name__ == "__main__":
    print(f"boot {RELEASE} read_only={READ_ONLY}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

### Limitations of This Example

- Stores JSON Lines, **not a transactional database**.
- `LOCK` serializes threads **within one process**; unsafe for multi-host/multi-process concurrent writers.
- `fsync` illustrates flushing a file, not replacing transaction logs, replication, or backup consistency.
- `/ready` scans the whole file because the lab dataset is tiny; in production **never scan the entire DB on every probe**.
- JSONL can leave partial lines on sudden power loss, requiring detection and recovery rules.
- No authentication/TLS; binds strictly to test VM loopback.
- `APP_READ_ONLY=1` combined with a read-only volume mount provides two layers keeping recovery checks from mutating data.

**Real applications must use DB-native backup/restore and domain controls; never use this JSONL lab as production storage.**

## 26. Packaging a Specific App Image

`Dockerfile`:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

This runs as non-root UID 10001. The lab volume must receive proper ownership **before** the app creates the data file.

In real systems:

- Pin `FROM` by approved digest.
- Verify base image/platform, SBOM, and vulnerabilities.
- Never place secrets in image/config layers.
- If swapping images for recovery, check schema/runtime compatibility.
- Ensure `/data` permissions match rather than using `--privileged`.

## 27. Compose: Same Definition, Two Separate Projects and Volumes

`compose.yaml`:

```yaml
services:
  api:
    image: ${APP_IMAGE:-restorelab/app:release-001}
    environment:
      APP_RELEASE: ${APP_RELEASE:-release-001}
      APP_READ_ONLY: ${APP_READ_ONLY:-0}
    ports:
      - "127.0.0.1:${APP_PORT:-18150}:8080"
    volumes:
      - "records:/data:${DATA_ACCESS_MODE:-rw}"
      - type: bind
        source: ${CONFIG_FILE:-./config/settings.json}
        target: /etc/restorelab/settings.json
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).close()"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 10s
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    pids_limit: 64
    mem_limit: 128m
    networks:
      - internal

networks:
  internal:
    driver: bridge

volumes:
  records:
    name: ${DATA_VOLUME:-restorelab-primary}
```

**Note:** Compose field support depends on plugin/runtime versions; check `docker compose version` and `docker compose config` beforehand. `read_only: true` makes the root filesystem read-only; `/data` remains writable when mounted `rw` or read-only when `ro`.

### Why Two Project Names?

- Primary: `docker compose -p restorelab-main ...`.
- Recovery: `docker compose -p restorelab-verify ...`.

Project names separate containers and networks. **Volume name is pinned explicitly via `DATA_VOLUME`** so recovery never accidentally grabs another project's default volume.

`CONFIG_FILE` selects only a **non-secret config file** for the lab. Production must manage secrets separately and verify exact file sets and overrides.

## 28. Lab Step 1: Verify Engine and Build the Image

On the authorized Docker Engine VM:

```bash
docker context show
docker version
docker compose version
```

If Docker context targets a remote daemon or Docker Desktop with differing host bind paths, **do not run lab steps until you confirm which machine resolves mount paths**.

Build the image:

```bash
docker build --pull \
  -t restorelab/app:release-001 \
  .
```

`--pull` fetches the latest base at build time; it does not make base tags immutable. The lab's primary artifact is the **built image**, which we will archive and record by image ID.

Record image identity:

```bash
docker image inspect restorelab/app:release-001 \
  --format 'id={{.Id}} platform={{.Os}}/{{.Architecture}}'
```

**Never leak `docker image inspect` output into uncontrolled public artifacts** when real secrets exist. This lab contains no secrets.

## 29. Lab Step 2: Create the Volume and Grant Minimal Write Ownership

Before creating, confirm `restorelab-primary` **does not already contain data**:

```bash
docker volume inspect restorelab-primary
```

If the volume exists and ownership is unclear, **stop and pick a new lab name**. Never delete it just to free the name.

Create the volume:

```bash
docker volume create restorelab-primary
```

Initialize ownership for UID 10001 in the lab:

```bash
docker run --rm --network none \
  --mount type=volume,src=restorelab-primary,dst=/data \
  busybox:1.36 \
  sh -c 'chown 10001:10001 /data'
```

**Warning:** run this `chown` only on the **fresh lab volume**. Never run it on production DB volumes, and never use `chmod 777` to bypass ownership.

## 30. Lab Step 3: Start Primary and Create Sample Data

Preflight config:

```bash
docker compose -p restorelab-main config
```

Start container:

```bash
docker compose -p restorelab-main up -d
```

Observe:

```bash
docker compose -p restorelab-main ps
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18150/ready
```

The app created an empty `records.jsonl` inside the new volume. If the healthcheck fails, inspect `docker compose logs api`, ownership, and config files—do not back up a broken app.

### Create Two Dummy Records

```bash
curl --fail --show-error \
  -H 'Content-Type: application/json' \
  -X POST \
  --data '{"id":"order-001","amount":100}' \
  http://127.0.0.1:18150/records
```

```bash
curl --fail --show-error \
  -H 'Content-Type: application/json' \
  -X POST \
  --data '{"id":"order-002","amount":250}' \
  http://127.0.0.1:18150/records
```

Verify:

```bash
curl --fail --show-error \
  http://127.0.0.1:18150/records
```

Expect `count: 2` with matching IDs and amounts. Repeating the same POST returns HTTP `409` to block duplicate IDs.

### No Sensitive Data

These IDs and amounts are **synthetic lab fixtures**, not real customer orders. Never load real customer data into labs to "test backups."

## 31. Lab Step 4: Record Pre-Backup Baseline

Record the built image ID:

```bash
docker image inspect \
  --format '{{.Id}}' \
  restorelab/app:release-001
```

Inspect runtime container state:

```bash
docker inspect \
  "$(docker compose -p restorelab-main ps -q api)" \
  --format 'imageID={{.Image}} status={{.State.Status}}'
```

Inspect mounts:

```bash
docker inspect \
  "$(docker compose -p restorelab-main ps -q api)" \
  --format '{{json .Mounts}}'
```

Verify:

- Container Image ID matches the expected image artifact.
- `/data` mount actually points to **named volume `restorelab-primary`**.
- Config file is mounted read-only at the exact path.
- App returns record count 2.
- Published port binds only to loopback 18150.

`docker inspect` can reveal env vars/paths; never post full production output to public issues.

## 32. Lab Step 5: Stop the Writer for a Consistent Backup

The lab app has one writer. Stop it before copying:

```bash
docker compose -p restorelab-main stop api
```

Confirm:

```bash
docker compose -p restorelab-main ps -a
```

Proceed only once the API container is `Exited` and **no other writer attaches to the volume**. The resulting tar snapshot captures a stable file state for this lab.

**Never treat "stop every DB container" as the sole production backup procedure.** Real databases require flushes, backup hooks, and log archiving. If your app runs queue workers, cron jobs, or secondary writers, stop or quiesce them in safe order too.

### Lab RPO

The recovery point is **right after the two records were written and the app stopped**, before tarring. No writes occur afterward, so the backup captures the exact pre-stop state.

## 33. Lab Step 6: Export Image, Config, and Volume Snapshot

Inside `restorelab`:

```bash
mkdir -p backups
```

### A. Export Built Image Artifact

```bash
docker image save \
  -o backups/app-release-001.tar \
  restorelab/app:release-001
```

Record expected image ID:

```bash
docker image inspect \
  --format '{{.Id}}' \
  restorelab/app:release-001 \
  > backups/image-id.txt
```

### B. Back Up Non-Secret Configuration

```bash
cp compose.yaml backups/compose.yaml
cp config/settings.json backups/settings.json
```

Configuration is pinned to these specific files; in real systems, archive the **exact overrides, env-file references, and versions** used at release time. Never export plaintext secrets into artifact folders.

### C. Back Up the Quiesced Named Volume

```bash
docker run --rm --network none \
  --mount type=volume,src=restorelab-primary,dst=/data,readonly \
  --mount type=bind,src="$PWD/backups",dst=/backup \
  busybox:1.36 \
  sh -c 'cd /data && tar -czf /backup/data-001.tar.gz .'
```

The helper **mounts the source volume read-only** and writes the archive to the host backups folder. On remote Docker daemons, `$PWD/backups` resolves on the daemon host, not automatically your laptop.

### D. Record Hash of the Business Data File Itself

```bash
docker run --rm --network none \
  --mount type=volume,src=restorelab-primary,dst=/data,readonly \
  busybox:1.36 \
  sha256sum /data/records.jsonl \
  > backups/records.sha256
```

Hashing the JSONL file lets you compare restored bytes directly **in addition to the tar archive checksum**. Real DBs require DB-native integrity checks and manifests/LSNs.

## 34. Lab Step 7: Build the SHA-256 Manifest and Inspect the Archive

From the project directory:

```bash
sha256sum \
  backups/app-release-001.tar \
  backups/image-id.txt \
  backups/compose.yaml \
  backups/settings.json \
  backups/data-001.tar.gz \
  backups/records.sha256 \
  > backups/SHA256SUMS
```

Verify:

```bash
sha256sum -c backups/SHA256SUMS
```

Expect `OK` for every file. Now inspect archive structure using a helper container:

```bash
docker run --rm --network none \
  --mount type=bind,src="$PWD/backups",dst=/backup,readonly \
  busybox:1.36 \
  tar -tzf /backup/data-001.tar.gz
```

Expected output:

```text
./
./records.jsonl
```

Do not extract if the archive lists unexpected paths, suspicious symlinks, or out-of-scope files. For our lab JSONL archive, this short listing is clean evidence.

### Limits of `SHA256SUMS`

SHA-256 proves bytes match the list, yet if an attacker modifies **both the archive and `SHA256SUMS`**, this check still prints OK. Production requires **signed manifests/trusted stores, immutability, ACLs, and backup audits**. File hashes are necessary, not sufficient.

## 35. Lab Step 8: Protect Primary and Choose a New Recovery Target

The golden rule: **never restore over `restorelab-primary`**.

Verify the recovery volume does not already exist:

```bash
docker volume inspect restorelab-recovered
```

If it already exists, **stop and choose another recovery name**—never delete existing data.

Create the fresh target volume:

```bash
docker volume create restorelab-recovered
```

### Right Write Direction

```text
Source: restorelab-primary   (untouched)
Backup: data-001.tar.gz      (read-only)
Target: restorelab-recovered (new volume)
```

**If any restore script tries to delete `restorelab-primary`, stop and review immediately.** The goal is proving recovery without destroying original evidence.

## 36. Lab Step 9: Restore Archive into an Empty Volume

First re-verify the checksum manifest:

```bash
sha256sum -c backups/SHA256SUMS
```

Restore inside a network-isolated helper container:

```bash
docker run --rm --network none \
  --mount type=volume,src=restorelab-recovered,dst=/data \
  --mount type=bind,src="$PWD/backups",dst=/backup,readonly \
  busybox:1.36 \
  sh -eu -c '
    test -z "$(ls -A /data)"
    tar -tzf /backup/data-001.tar.gz
    tar -xzf /backup/data-001.tar.gz -C /data
    test -f /data/records.jsonl
    chown 10001:10001 /data
    chown 10001:10001 /data/records.jsonl
  '
```

`test -z "$(ls -A /data)"` enforces an **empty** destination volume, halting rather than mixing old and new files.

`chown` adjusts **only the new lab volume** for app UID 10001; always verify archive trust/permissions before extracting. Never extract untrusted archives. Production restores must handle ownership, ACLs, xattrs, SELinux, and storage drivers per policy.

### Why `--network none` on the Helper?

Extracting a local archive into a local volume needs zero network access; `--network none` reduces risk if a helper were abused to exfiltrate data. It does not make a malicious archive safe—VM isolation and trusted artifacts remain essential.

## 37. Lab Step 10: Compare Bytes Before Booting the App

Hash the newly restored file:

```bash
docker run --rm --network none \
  --mount type=volume,src=restorelab-recovered,dst=/data,readonly \
  busybox:1.36 \
  sha256sum /data/records.jsonl \
  > backups/recovered-records.sha256
```

Diff against the source volume hash:

```bash
diff -u \
  backups/records.sha256 \
  backups/recovered-records.sha256
```

**No output from `diff` and exit code 0** confirms identical hashes and JSONL bytes.

### Matching Hashes Are Still Not Complete Recovery

- The file might have been corrupted **before the backup ran**.
- A required business record could still be missing.
- Config version might be incompatible.
- A real DB archive could lack indexes or metadata.
- The backup could violate RPO.
- The incident could involve compromised secrets or image artifacts.

Therefore, the next step is **starting the app against the recovery target and verifying data-reading logic**.

## 38. Lab Step 11: Load the Image Archive and Verify Image ID

On the lab Engine:

```bash
docker image load -i backups/app-release-001.tar
```

Because the image already resides in the local Engine, this **rehearses import mechanics** rather than full recovery after total image-store loss. True disaster recovery testing must run on a **separate clean VM/Engine** authorized for drills, transferring the bundle over a secure channel.

Compare image ID against the recorded manifest:

```bash
expected_id="$(cat backups/image-id.txt)"
actual_id="$(
  docker image inspect \
    --format '{{.Id}}' \
    restorelab/app:release-001
)"

if [ "$expected_id" != "$actual_id" ]; then
  echo "BLOCK: image ID does not match verified artifact" >&2
  exit 1
fi

echo "PASS: image ID matched"
```

**Why not just check the tag?** Tags can be reassigned; Image ID checks the local image config/content identity. Production also requires signatures/provenance and registry manifest digests, particularly for multi-platform releases.

## 39. Lab Step 12: Start the Read-Only Recovery Project

Use the **backed-up Compose definition**, backed-up config file, a new project name, and a different port:

```bash
APP_IMAGE=restorelab/app:release-001 \
APP_RELEASE=release-001 \
APP_PORT=18151 \
DATA_VOLUME=restorelab-recovered \
DATA_ACCESS_MODE=ro \
APP_READ_ONLY=1 \
CONFIG_FILE=./backups/settings.json \
docker compose -p restorelab-verify config
```

Inspect the rendered model: volume must be `restorelab-recovered`, config source `./backups/settings.json`, port loopback `18151`, and app in read-only mode.

Once confirmed:

```bash
APP_IMAGE=restorelab/app:release-001 \
APP_RELEASE=release-001 \
APP_PORT=18151 \
DATA_VOLUME=restorelab-recovered \
DATA_ACCESS_MODE=ro \
APP_READ_ONLY=1 \
CONFIG_FILE=./backups/settings.json \
docker compose -p restorelab-verify up -d
```

**Note:** inline shell environment variables apply to **that single command** in POSIX shells. Running `docker compose -p restorelab-verify ps` afterward without those variables may trigger default interpolation warnings while still listing containers. For any command that **reconciles, creates, modifies, or deletes**, pass the exact same file/env/project inputs so you never touch the wrong resources.

The recovery app mounts the data volume `ro` and sets `APP_READ_ONLY=1`: two layers preventing verification from mutating restored data.

## 40. Lab Step 13: Verify Health, Version, and Records

Check container status by project name:

```bash
docker compose -p restorelab-verify ps -a
```

Probe the app on the **recovery host port**:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18151/live
```

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18151/ready
```

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18151/version
```

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18151/records
```

Expect `ready: true`, `release: release-001`, and `count: 2` with IDs `order-001`/`order-002` and amounts 100/250.

### Negative Test: Writes Must Be Rejected During Recovery Verification

```bash
curl --include --max-time 3 \
  -H 'Content-Type: application/json' \
  -X POST \
  --data '{"id":"order-003","amount":999}' \
  http://127.0.0.1:18151/records
```

Expect HTTP **403**. This safe negative check proves the recovery environment **refuses writes**. Never send test POST requests to real production APIs.

### Evidence to Record

| Check | What It Proves |
| --- | --- |
| `SHA256SUMS` passes | Bundle files match manifest unchanged |
| Image ID matches manifest | Image artifact matches recorded local ID |
| Config file SHA-256 matches | Candidate config came from exact backup |
| JSONL file hash matches source | Data bytes restored identically to snapshot |
| `/ready=200` | App parses restored data under current schema/config |
| `/version=release-001` | App matches recorded release |
| `/records` returns exact 2 rows | Sample business records readable |
| `POST` returns 403 | Recovery verification permits no writes |
| Recovery port differs from primary | Does not collide with original traffic endpoint |

**This lab does not validate backups on an independent host.** Real systems need restore drills on a separate failure domain including external dependencies.

## 41. Lab Step 14: Preserve Source, Restart Primary, and Clean Up Scoped Resources

Because primary stopped for backup, confirm the recovery app does not share its volume, then restart primary:

```bash
docker compose -p restorelab-main start api
```

Verify:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18150/records
```

Expect primary still holds `count: 2`.

### Clean Up the Recovery Project

Without deleting volumes:

```bash
docker compose -p restorelab-verify down
```

Running `down` removes the recovery project's containers and network while leaving explicit named volume `restorelab-recovered` intact. Before deciding to remove it, **confirm it is strictly the new lab volume, no longer needed for evidence/backup, and used by no container**.

**Never run**:

```bash
docker compose down -v
docker volume prune
docker system prune --all --volumes
```

in a production recovery runbook. They sweep broadly and can destroy rollback paths.

### Should You Delete Primary?

No. Keep the primary volume, project, and backup bundle to verify **no original data was overwritten during the drill**. The VM owner can remove them manually once lab exercises conclude; all deletions should stay strictly scoped.

## 42. Going Deeper: Rehearsing on a Brand-New Host

The same-Engine lab verifies the `archive → new volume → app` logic. A real **disaster recovery drill** should run on a fresh VM/Engine:

1. Provision a VM from managed infrastructure-as-code.
2. Install supported Docker Engine/Compose versions.
3. Transfer the **signed/encrypted bundle** over a protected channel.
4. Verify signatures/hashes with an independent trusted key.
5. Load the image archive and verify image ID/platform.
6. Restore Compose/configs/secrets **scoped to the recovery environment**.
7. Create fresh volumes and restore data without mixing old state.
8. Run DB-native integrity checks or app-level validations.
9. Confirm inbound/outbound networking, TLS, DNS, and dependencies.
10. Execute synthetic transactions against the isolated endpoint.
11. Measure RPO/RTO and log every remaining manual step.
12. Never switch production DNS/LB during a drill without formal change approval.

**Goal:** if the production site disappears completely, recovery needs zero secrets or configs that lived exclusively on the lost host.

## 43. Supply-Chain Security During Recovery

Recovery is a high-risk moment when operators may rush to pull stale or unverified artifacts.

### Images

- Verify digests and signatures/provenance per policy.
- Verify image platform and base/CVE risks.
- Never pull `:latest` assuming it matches the old release.
- If a critical CVE exists, weigh **restoring the verified release** vs. **patching immediately**—never swap images without a data compatibility plan.

### Configuration and Secrets

- Never copy secrets off a potentially compromised host.
- Use authorized, audited secret managers/KMS.
- Protect TLS trust stores, DB credentials, and backup decryption keys.
- Give every recovery candidate least-privilege networking—never open public ports to "test faster."
- Restrict permissions to alter DNS/LB/registries and trigger rollbacks.

### Backups

- Restore only from trusted immutable stores at approved recovery points.
- Scan backups where appropriate (malware/secret leakage), **never replacing DB consistency checks**.
- Inspect archive manifests before extracting; never mount/extract untrusted bytes on production hosts.
- Verify in read-only mode in isolated environments.
- Audit who decrypted/accessed data and how long clones persist.

**A valid backup can still hold data tampered with prior to the backup timestamp.** When intrusion is suspected, choose a recovery point *before compromise*, run forensics, and rotate credentials.

## 44. Traffic Cutover Sequence to the Recovered Instance

Only after the candidate passes gates:

```mermaid
flowchart TD
    VERIFY["Image + config + data + app checks pass"] --> DECISION{"RPO/RTO, security, and owner approve?"}
    DECISION -->|No| HOLD["Keep candidate isolated"]
    DECISION -->|Yes| DRAIN["Freeze writes / verify replication gap"]
    DRAIN --> ROUTE["Controlled LB/DNS/ingress switch"]
    ROUTE --> TEST["Synthetic transaction via ingress"]
    TEST --> PASS{"SLO and data pass?"}
    PASS -->|No| ROLLBACK["Route rollback if data compatibility permits"]
    PASS -->|Yes| OBSERVE["Monitor, keep rollback window"]
```

**A recovery built from an older backup lacks writes created after the recovery point.** Before cutover, confirm:

- Are any old writers still active, risking **split-brain**?
- Can WAL/events replay to shrink data loss?
- How will client-ACKed requests missing from recovery be handled?
- Should the system enter read-only mode for reconciliation?
- Does the restored app's schema handle any newly arrived data?
- How quickly can LB/DNS/proxies update and roll back?
- Could client retries generate duplicate transactions?

**Never allow both primary and restored instances to write simultaneously to diverging copies without proper replication/leader election.**

## 45. Does Post-Recovery Rollback Differ from Image Rollback?

Yes. Reverting to an older image does not roll back DB/data. Once a restored instance accepts new writes, routing back to the old primary can drop those new writes or create two divergent histories.

| Scenario | Rollback Feasible? | Conditions |
| --- | --- | --- |
| Candidate stayed read-only, took no traffic | Usually simple | Shut down candidate or keep for investigation |
| Shifted read traffic only, zero writes | Can revert route to primary | Primary remains healthy and meets SLO |
| Candidate accepted writes | Complex | Requires reconcile/replay/merge and choosing authority |
| Destructive DB schema migration | Image rollback may be blocked | Backups, expand–contract, or safe reverse migration |
| Restored from overly old snapshot | Risk of data loss | RPO approval and log replay |
| Ransomware/data corruption | Never revert to compromised primary | Forensics, clean restore, secret rotation |

**Rollback plans must separate "reverting routes/images" from "reverting data".** Never promise complete recovery solely because a reverse proxy switches upstreams quickly.

## 46. Docker Compose, Swarm, and Multi-Node Data

### Single-Host Compose

- Supports one or more Compose projects, networks, and volumes.
- `docker compose up -d` creates an **empty volume** if the named volume doesn't exist yet.
- `docker compose down` behaves differently from `down -v`.
- `depends_on` and Docker healthchecks do not restore DBs or shift external traffic.
- Host failover must be built **outside standalone Compose**.

### Docker Swarm

- Swarm schedules service tasks across nodes.
- Overlay networks provide connectivity, **never automatic replication of local named volumes**.
- Swarm secrets/configs and routing mesh are managed separately; back up and restore cluster state via official procedures.
- A new `Running` task does not prove it mounted the right data volume and schema.
- If manager quorum/cluster state is lost, never blindly run `swarm init` on an unverified node, which can break continuity and create conflicts.

### Kubernetes or Other Platforms

PVC/snapshot/secret/controller models have distinct semantics; never swap `docker volume create`/`docker compose up` commands directly without adapting runbooks. This lesson covers **Docker Engine/Compose/Swarm** rather than assuming another control plane.

## 47. Database Recovery: Unskippable Checks

For PostgreSQL (conceptual example), `pg_dump` and `pg_restore` differ from filesystem snapshots. A logical backup flow typically runs:

```text
Healthy database instance
→ pg_dump matching version/roles/privileges
→ Store archive + DB version + checksum
→ Restore into a fresh DB on an isolated instance
→ Verify schemas, constraints, indexes, row counts
→ App-level transactions and cutover policy
```

Check:

- Database engine/version compatibility.
- Roles, permissions, extensions, collations.
- Large objects, sequences, triggers, stored procedures.
- Physical backup/WAL consistency for PITR.
- Point-in-time target/LSN and unbroken log chain.
- Cross-database/table/shard consistency.
- Connection strings and TLS credentials.
- Application schema migration history.
- Post-restore query performance (optimizer statistics/indexes).

**Never instruct copying a live PostgreSQL/MySQL data directory with plain `tar` and calling it a valid online backup.** Use DB-native tools and runbooks tested on the exact engine version.

## 48. Post-Recovery Monitoring and Measuring Real RTO

| Signal | What to Monitor |
| --- | --- |
| Docker/Compose | Healthy containers, no unexpected recreations, exact image IDs |
| API | HTTP 2xx/4xx/5xx, p95/p99 latency, request timeouts |
| Database | Connection health, query errors, integrity, replication lag |
| Queue/events | Unacked messages, duplicate processing, event replay gaps |
| Storage | Volume mounts, disk/inodes, I/O latency, checksum sampling |
| Security | Valid secrets/TLS, image digest/signatures, audit anomalies |
| Recovery process | Start/end timestamps, manual steps, blockers, restore rate |
| User-facing | Synthetic transactions via real ingress/LB |
| Business | Order counts/reconciliation, inventory/payment invariants |

RTO ends when the business **can actually serve required requests**, not when `docker compose up` returns exit 0. RPO measures **recovered data vs. expected state**, not the tar file's timestamp.

Keep a long enough observation window before closing the incident and decommissioning the old system.

## 49. Troubleshooting: Restore Ran, Yet Data Is Wrong

| Symptom | Possible Cause | Next Check |
| --- | --- | --- |
| Right image tag, different behavior | Tag moved, different platform | Digest/image ID and manifest |
| Docker reports `No such image` | Registry down, missing archive | `image save/load` and auth |
| `docker compose up` creates empty data | Wrong project/volume name | `docker volume inspect`, config model |
| Data files exist yet DB won't boot | Inconsistent backup, missing WAL | DB-native recovery logs |
| Backup tar checksum OK yet business rows missing | Recovery point too old, missing logs | RPO/LSN and transaction audits |
| Permission denied on `/data` | Mismatched UID/GID/ACL/SELinux | `docker inspect .Mounts`, ownership |
| App ready yet requests hit DB errors | Wrong connection string/secrets | Protected config/dependency checks |
| API reads fine yet cannot write | Volume mounted `ro` or ACL | Check intended promotion mode |
| Service runs wrong CPU binary | Platform mismatch | OS/architecture manifests |
| Certificate validation fails | Missing/rotated CA or hostname | TLS chain/SAN and secret versions |
| Restore extremely slow | Disk/IO/network/compression bottleneck | Resource metrics and archive size |
| Volume restore missing files | Archive path/permission mismatch | `tar` listing and file count |
| Healthcheck passes yet count wrong | Shallow probe | Business data checks |
| Candidate returns 200 yet LB returns 502 | Firewall/network/DNS/port error | Probe from LB network |
| Recovery project collides with primary | Same project/ports/volume names | Compose config and resource inventory |
| Restored app writes to production DB | Config/env drift | Fail closed, network isolation |
| Registry cache exists yet release image gone | Confused build cache with image | Artifact retention policy |
| Duplicate records post-cutover | Retries/replays lack idempotency | DB/event reconciliation |
| Backup key lost | KMS/secret manager unrecoverable | Key escrow / break-glass procedures |
| Backup tampered by ransomware | Trusted manifest altered too? | Signatures/immutable backups/forensics |
| Restore test breaches RTO | Too many manual steps, huge archive | Automation, capacity, warm standby |
| Cluster has tasks yet empty volume | Swarm task rescheduled to another node | Volume driver/replication design |

### On Errors, Never Change Multiple Places at Once

1. Verify **exact Docker context, image ref/digest, Compose project, and volume name**.
2. Verify checksums/signatures and archive manifest.
3. Read Docker logs, health, cgroups, and networking.
4. Check data hashes and DB-native consistency.
5. Compare config/secret references and dependency addresses.
6. Modify **only the recovery target**, never corrupting source or backups.
7. Re-run tests and update the decision log.

## 50. Mistakes That Leave You Unrecoverable Despite "Having a Backup"

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Recording only image tags | Mutable tag points elsewhere | Record digests/image IDs + provenance |
| Backing up only images | Missing DBs and volumes | Inventory state and data backups |
| Backing up volumes while DB writes | Skewed/inconsistent copy | DB-native/application-consistent backups |
| Storing backups on the same disk | Host failure wipes both | Off-site/immutable storage |
| Omitting configs/secret refs | Restored app hits wrong dependencies | Versioned configs + key recovery |
| Checksum and archive altered together | False "OK" | Signed manifests, ACLs/immutable stores |
| Never testing restores | Unreadable/corrupt archive discovered too late | Scheduled drills |
| Restoring over source volume | Destroys forensics and rollback | New target, read-only verification |
| Changing Compose project name unchecked | Creates empty new volume | Explicit volume names + `inspect` |
| Shifting traffic on `running` alone | User-facing errors | Readiness + synthetic transactions |
| Ignoring RPO/LSN | Data loss exceeds tolerance | Approved recovery point |
| Allowing both old and new to write | Split-brain | Single writer / fencing |
| Rolling back image after destructive DDL | Old app cannot read data | Expand–contract / migration plan |
| Backups lack decryption keys | Unreadable data | KMS/key recovery drills |
| Using `down -v` or `prune` | Deletes state needed for recovery | Strictly scoped cleanup |
| Copying `/var/lib/docker` hot | Corrupt daemon/volume metadata | DB-native backups / official restore |
| Ignoring platform differences | Image won't run on recovery host | Multi-platform artifact inventory |
| Testing only `curl localhost` | External LB/network broken | End-to-end ingress probes |
| Not tracking image/config/data mapping | Unknown compatible bundle | Recovery manifest with commit/digest/LSN |

## 51. Pre-Recovery Checklist

| Item | Required Details |
| --- | --- |
| Incident type and blast radius | Data loss, host failure, compromise, or deploy bug |
| Owner/approval | Who signs off on RPO, RTO, and cutover |
| Isolated target | New VM/project/volume; no accidental overwrites |
| Image | Approved digest/archive, platform, and signature |
| Config | Exact Compose/overrides/env reference versions |
| Secrets | Key retrieval/rotation plan, TLS, and IAM |
| Data | Application-consistent snapshot/DB backup + recovery point |
| Logs | Complete WAL/binlog chain if using PITR |
| Integrity | Hashes and trusted signed manifest |
| Availability | Reachable backup store, registry/KMS, network |
| Capacity | CPU/RAM/disk enough to unpack/replay and verify |
| Permissions | UID/GID, ACL/SELinux, rootless mappings |
| Security | Scanners, isolation, clean trusted recovery host |
| Compatibility | DB engine/schema, runtime, image architecture |
| Rollback | Old state intact; writers properly fenced |
| Evidence | Timestamps, commands, and audit log |

**Never extract into a production volume while doubting artifact trust, backup consistency, or the recovery target.**

## 52. Post-Candidate Acceptance Checklist

| Check | Evidence |
| --- | --- |
| SHA256/signature | Archive/config/image identities match |
| Image identity | Digest or image ID matches manifest |
| Runtime | Exact Engine/platform/Compose project |
| Volume | Exact name, mount path, mode, ownership |
| Config | Exact version, dependency endpoints, non-secret flags |
| Secrets | Right references/versions, least privilege |
| Data | File hashes, DB consistency, record counts |
| Schema | Migration state and app version compatibility |
| Readiness | `/ready` reflects real data and dependencies |
| Business | Synthetic transactions and reconciliation |
| Network | API reachable from ingress/LB network |
| RPO | Data no older than approved recovery point |
| RTO | Measured restore duration meets target |
| Security | No compromised credentials or untrusted artifacts |
| Writes | Candidate read-only pre-approval; single writer on promote |
| Rollback | Route and data consistency plans verified |
| Monitoring | 5xx, latency, CPU/memory, DB errors, audit |
| Documentation | Manifest, evidence, operator actions, follow-up fixes |

**Recovery is complete** only when **right image + right config + right data + right business logic + target time** are all verified and traffic changes are approved.

## 53. Self-Check Questions

1. Why does a successful `docker compose up -d` not prove an application recovered properly?
2. What are the three indispensable inputs in this lesson's restore workflow?
3. Does a Docker image archive include named volumes or container writable layers?
4. How do RPO and RTO differ in meaning?
5. Why does a 30-minute-old tar backup fail a 5-minute RPO even with a valid checksum?
6. Why is the `latest` tag insufficient as a release identifier?
7. Are registry manifest digests and local image IDs always equal?
8. When restoring onto ARM64 instead of AMD64, what must you verify?
9. Why might rebuilding the same Dockerfile not produce an identical image?
10. Which metadata should a recovery manifest store?
11. Why does storing a backup and its checksum file in the same place fail to guarantee authenticity?
12. How do integrity, authenticity, and restorability differ?
13. Why can tarring a volume while a database writes produce an inconsistent backup?
14. How does a crash-consistent snapshot differ from an application-consistent backup?
15. When are DB-native logical backups or PITR needed?
16. How do WAL/LSN and target times help meet RPO?
17. What happens to PITR if a WAL segment is missing?
18. Why distinguish writable layers, volumes, bind mounts, and external DBs?
19. Which config elements are commonly missed when backing up only `compose.yaml`?
20. Why must secret/key references be protected and rehearsed separately?
21. Why must plaintext database passwords never go into backup manifests?
22. Why restore into a new volume instead of overwriting the source volume?
23. How can changing a Compose project name make data appear to "vanish"?
24. Why should `docker compose down -v` never be the default recovery command?
25. What errors can UID/GID mismatches cause post-restore?
26. Why can SELinux, ACLs, and rootless mappings affect restored files?
27. What data does this lab use to simulate a stateful workload?
28. Why must the primary volume receive UID 10001 ownership before starting the app?
29. What does `/ready` check in the lab?
30. Why should production `/ready` probes never scan the entire dataset?
31. Why stop the writer before creating `data-001.tar.gz` in the lab?
32. Which two different aspects do archive checksums and `records.sha256` verify?
33. Even when `sha256sum -c` passes, why must you still extract and boot the app?
34. Why run `tar -tzf` before extracting?
35. What mistake does the non-empty-volume negative test guard against?
36. Why is `--network none` on the restore helper still insufficient to trust an unknown-origin archive?
37. How did the lab verify the loaded image matched the exact artifact?
38. Why does running `docker image load` on the same Engine not prove recovery from total host loss?
39. How do setting `DATA_VOLUME` and a separate recovery project isolate primary?
40. Why run the recovery candidate with `DATA_ACCESS_MODE=ro` and `APP_READ_ONLY=1`?
41. Which `/records`, `/ready`, and `/version` outputs must match before promotion?
42. Why does rolling back traffic not roll back database writes?
43. How does split-brain happen if both primary and restored candidate accept writes?
44. When are expand–contract schema migrations needed?
45. Why does Docker Swarm's overlay network not replicate local volumes?
46. If a new recovery host cannot reach KMS, can encrypted backups recover?
47. Which metrics verify the recovered app actually serves users?
48. Why measure RTO up to business transaction completion rather than Docker `healthy`?
49. When ransomware is suspected, why are pre-compromise recovery points and secret rotation essential?
50. What evidence should a good restore drill record so future recoveries are more reliable?

**Remember:** **Docker recovery is not just restarting containers**. Reliable recovery requires **the exact digest/ID image artifact, exact versioned configs and secret references, and a consistent verified data backup**, tied together in a recovery manifest protecting RPO/RTO. Distinguish checksums, authenticity, and restore tests; **never equate a readable archive with valid business data**. **Restore into a new volume/project, verify image/config/data, and test in read-only mode before taking traffic.** Preserve original state for forensics, enforce a single writer, protect rollback capability, and measure outcomes from the user perspective. **Recovery succeeds only when application, data, security, and SLOs are proven by real evidence**, not merely `docker ps` or a backup file existing on disk.
